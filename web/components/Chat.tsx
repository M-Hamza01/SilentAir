"use client";
import { useEffect, useRef, useState } from "react";
import Spectrogram from "./Spectrogram";
import { Band, Cfg, Health, PRESET_BANDS, Rx, encode, kHz, play, sleep, stopPlayback } from "@/lib/radio";
import { DATA_BYTES, MAX_CHUNKS, ackFrame, dataFrame, newId, parse, split } from "@/lib/proto";

export interface Msg { id: string; mid: string; dir: "out" | "in"; text: string; done: number; total: number; t: number;
  status: "sending" | "sent" | "delivered" | "failed" | "receiving" | "received" }
export type Ev = "sent" | "acked" | "retry" | "recv";
const PRESETS = ["OK", "Yes", "No", "Help", "Where?", "On my way"];
const ACK_WAIT = 30000;
const TICK: Record<Msg["status"], string> = { sending: "Sending…", sent: "Awaiting ACK", delivered: "✓✓ Delivered", failed: "✗ Failed", receiving: "Receiving…", received: "" };
const meta = (m: Msg) => [TICK[m.status], m.total > 1 && m.done < m.total ? `${m.done}/${m.total} chunks` : ""].filter(Boolean).join(" · ");

export default function Chat({ cfg, setCfg, h, onEvent, suspended = false }: { cfg: Cfg; setCfg: (cfg: Cfg) => void; h: Health | null; onEvent: (e: Ev, snr?: number) => void; suspended?: boolean }) {
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [draft, setDraft] = useState(""), [err, setErr] = useState("");
  const [phase, setPhase] = useState<"starting" | "listen" | "tx" | "nomic" | "off">("starting");
  const [level, setLevel] = useState(0), [snr, setSnr] = useState<number | null>(null);
  const cfgRef = useRef(cfg), rx = useRef<Rx | null>(null), chain = useRef<Promise<unknown>>(Promise.resolve());
  const gen = useRef(0), listenOn = useRef(true), [listening, setListening] = useState(true); // gen: bumped by Stop to cancel pending sends
  const txBusy = useRef(0), waiters = useRef(new Map<string, (v: boolean) => void>());
  const inbox = useRef(new Map<string, { parts: (string | null)[]; id: string }>()), finished = useRef(new Map<string, number>());
  const end = useRef<HTMLDivElement>(null), loaded = useRef(false);
  cfgRef.current = cfg;

  useEffect(() => { try { setMsgs(JSON.parse(localStorage.getItem("silentair.history") ?? "[]")); } catch {} loaded.current = true; }, []);
  useEffect(() => { if (loaded.current) localStorage.setItem("silentair.history", JSON.stringify(msgs.slice(-200))); end.current?.scrollIntoView({ block: "end" }); }, [msgs]);

  useEffect(() => { // microphone + continuous decode loop
    listenOn.current = listening;
    if (!listening || suspended) { setPhase("off"); return; }
    const r = new Rx(); let dead = false;
    r.start(cfg).then(() => { if (!dead) { rx.current = r; setPhase("listen"); } else r.stop(); }).catch(() => { if (!dead) setPhase("nomic"); });
    const meter = setInterval(() => setLevel(r.level), 250);
    const loop = setInterval(async () => {
      if (txBusy.current) return;
      const d = await r.tryDecode(cfgRef.current);
      if (dead || !d || !d.ok || txBusy.current) return;
      const sig = r.peak; r.clear(); handle(d.text, d.snr_db, sig, d.band);
    }, 4000);
    return () => { dead = true; rx.current = null; clearInterval(meter); clearInterval(loop); r.stop(); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cfg.mic, listening, suspended]);

  const transmit = (frame: string, rep?: number, band = cfgRef.current.band) => {
    const g = gen.current;
    const run = async () => {
      if (g !== gen.current) throw new Error("Stopped");
      const r = rx.current; txBusy.current++; setPhase("tx"); if (r) r.paused = true;
      try { const x = await encode(frame, { ...cfgRef.current, band }, rep); if (g !== gen.current) throw new Error("Stopped"); await play(x); await sleep(400); }
      finally { if (r) { r.clear(); r.paused = false; } txBusy.current--; setPhase(rx.current ? "listen" : listenOn.current ? "nomic" : "off"); }
    };
    const p = chain.current.then(run, run); chain.current = p.catch(() => {}); return p;
  };

  function stopTx() {
    gen.current++; stopPlayback();
    waiters.current.forEach((w) => w(false)); waiters.current.clear();
    setMsgs((all) => all.map((m) => (m.dir === "out" && (m.status === "sending" || m.status === "sent") ? { ...m, status: "failed" } : m)));
  }

  function handle(text: string, snrs: number[], sig: number, band: Band) {
    const room = cfgRef.current.room, f = parse(text, room); if (!f) return;
    const s = snrs.length ? Math.max(...snrs) : undefined; if (s !== undefined) setSnr(s);
    if (f.t === "A") { const k = f.mid + f.i, w = waiters.current.get(k); if (w) { waiters.current.delete(k); w(true); } return; }
    onEvent("recv", s);
    // wait for the sender to finish its repeat copies, else our ACK lands while its mic is still paused
    const g = gen.current;
    void (async () => { await rx.current?.quiet(sig); if (g === gen.current) await transmit(ackFrame(room, f.mid, f.i), 1, band); })().catch(() => {});
    if (Date.now() - (finished.current.get(f.mid) ?? 0) < 300000) return; // duplicate retry: re-ACKed only
    let box = inbox.current.get(f.mid);
    if (!box) { box = { parts: Array(f.n).fill(null), id: `in-${f.mid}-${Date.now()}` }; inbox.current.set(f.mid, box); }
    box.parts[f.i] = f.data;
    const got = box.parts.filter((p) => p !== null).length, full = got === f.n, b = box;
    const m: Msg = { id: b.id, mid: f.mid, dir: "in", text: full ? b.parts.join("") : "…", done: got, total: f.n, t: Date.now(), status: full ? "received" : "receiving" };
    setMsgs((all) => (all.some((x) => x.id === b.id) ? all.map((x) => (x.id === b.id ? { ...m, t: x.t } : x)) : [...all, m]));
    if (full) { finished.current.set(f.mid, Date.now()); inbox.current.delete(f.mid); }
  }

  async function send(raw: string) {
    const text = raw.trim(), parts = split(text); if (!text) return;
    if (!parts) { setErr(`Too long (max ${MAX_CHUNKS * DATA_BYTES} bytes) or a character is over ${DATA_BYTES} bytes.`); return; }
    setErr(""); setDraft("");
    const mid = newId(), id = `out-${mid}-${Date.now()}`, room = cfgRef.current.room;
    const set = (p: Partial<Msg>) => setMsgs((m) => m.map((x) => (x.id === id ? { ...x, ...p } : x)));
    setMsgs((m) => [...m, { id, mid, dir: "out", text, status: "sending", done: 0, total: parts.length, t: Date.now() }]);
    const g = gen.current;
    for (let i = 0; i < parts.length; i++) {
      let ok = false;
      for (let a = 0; a < 3 && !ok && g === gen.current; a++) {
        if (a) onEvent("retry");
        set({ status: "sending" });
        try { await transmit(dataFrame(room, mid, i, parts.length, parts[i])); } catch (e) { set({ status: "failed" }); if (g !== gen.current) return; setErr(e instanceof TypeError ? "Can't reach the server. Is the backend running?" : String((e as Error).message)); return; }
        onEvent("sent"); set({ status: "sent" });
        ok = await new Promise<boolean>((res) => { const k = mid + i; waiters.current.set(k, res);
          setTimeout(() => { if (waiters.current.get(k) === res) { waiters.current.delete(k); res(false); } }, ACK_WAIT); });
      }
      if (g !== gen.current || !ok) { set({ status: "failed" }); return; }
      onEvent("acked"); set({ done: i + 1 });
    }
    set({ status: "delivered" });
  }

  const label = { starting: "Starting mic…", listen: "Listening", tx: "Transmitting", nomic: "Mic unavailable (send only)", off: "Listening stopped" }[phase];
  const sending = phase === "tx" || msgs.some((m) => m.dir === "out" && (m.status === "sending" || m.status === "sent"));
  const bytes = new TextEncoder().encode(draft).length, max = MAX_CHUNKS * DATA_BYTES;
  return (
    <div className="chat">
      <div className="chat-frequency">
        <label>Send frequency
          <select value={cfg.band} disabled={sending} onChange={(e) => setCfg({ ...cfg, band: e.target.value })}>
            {[...new Set([...PRESET_BANDS, cfg.band])].map((band) => <option key={band} value={band}>{kHz(h, band) || band}</option>)}
          </select>
        </label>
        <p className="dim">Automatically receives all six preset ranges and your selected custom range. Use the same room code. For a custom range, select it on both devices in Settings.</p>
      </div>
      <div className="bar">
        <span className={`status ${phase}`} role="status"><i />{label}</span>
        <span className="stat"><span className="dim">Mic</span><span className="meter" role="meter" aria-label="Microphone level" aria-valuenow={Math.round(Math.min(100, level * 900))}><i style={{ width: `${Math.min(100, level * 900)}%` }} /></span></span>
        <span className="stat"><span className="dim">Last SNR</span><b>{snr === null ? "–" : `${snr.toFixed(0)} dB`}</b></span>
        <span className="ctl">
          <button className="btn ghost" onClick={() => setListening((v) => !v)}>{listening ? "Stop listening" : "Start listening"}</button>
          <button className="btn danger" disabled={!sending} onClick={stopTx}>Stop sending</button>
        </span>
      </div>
      <div className="msgs">
        {msgs.length === 0 && <div className="empty"><b>No messages yet</b>
          <p className="dim">Open SilentAir on a second laptop with the same room code, choose a send frequency, then say hi. Each frame takes about 8–16 s of airtime.</p></div>}
        {msgs.map((m) => (
          <div key={m.id} className={`bub ${m.dir} ${m.status}`}>
            <div>{m.text}</div>
            {m.total > 1 && m.done < m.total && m.status !== "failed" && <span className="prog"><i style={{ width: `${(m.done / m.total) * 100}%` }} /></span>}
            <small>{new Date(m.t).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}{meta(m) && ` · ${meta(m)}`}</small>
          </div>))}
        <div ref={end} />
      </div>
      <Spectrogram />
      <div className="presets" aria-label="Quick replies">{PRESETS.map((p) => <button key={p} className="chipbtn" onClick={() => send(p)}>{p}</button>)}</div>
      {err && <p className="err" role="alert">{err}</p>}
      <form className="composer" onSubmit={(e) => { e.preventDefault(); void send(draft); }}>
        <input value={draft} aria-label="Message" placeholder="Type a message…" onChange={(e) => setDraft(e.target.value)} />
        <span className={`count ${bytes > max ? "err" : "dim"}`} title="UTF-8 bytes used">{bytes}/{max}</span>
        <button className="btn" disabled={!draft.trim() || bytes > max}>Send</button>
      </form>
    </div>
  );
}
