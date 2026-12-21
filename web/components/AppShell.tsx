"use client";
import { useEffect, useState } from "react";
import Chat, { Ev } from "./Chat";
import Intro from "./Intro";
import { Band, Cfg, Health, PRESET_BANDS, Rx, checkRange, decode, defaultCfg, encode, health, kHz, play, sleep } from "@/lib/radio";
import { DATA_BYTES } from "@/lib/proto";

const FRAME_BYTES = 5 + DATA_BYTES; // header + data, see lib/proto.ts

const TABS = ["Chat", "Sound check", "Results", "Settings", "How it works"] as const;
type Stats = { sent: number; acked: number; retry: number; recv: number; snr: number[] };

function SoundCheck({ cfg, setCfg, h }: { cfg: Cfg; setCfg: (c: Cfg) => void; h: Health | null }) {
  const [rows, setRows] = useState<{ band: Band; ok: boolean; got: number; snr: number }[]>([]);
  const [noise, setNoise] = useState<number | null>(null), [busy, setBusy] = useState(false), [msg, setMsg] = useState("");
  async function run() {
    setBusy(true); setRows([]); setMsg("Stay quiet, measuring the noise floor…"); const rx = new Rx(); const out: typeof rows = [];
    try {
      await rx.start(cfg); await sleep(1500); setNoise(rx.level);
      const bands = PRESET_BANDS.includes(cfg.band) ? PRESET_BANDS : [...PRESET_BANDS, cfg.band];
      for (const band of bands) {
        const c = { ...cfg, band, rep: 2 }; rx.clear(); setMsg(`Testing ${kHz(h, band) || band} (${out.length + 1}/${bands.length})…`);
        await play(await encode("NUST-EE353", c, 2)); await sleep(700);
        const d = await decode(rx.snapshot(), c);
        // "no signals lost": both copies of the frame must pass their integrity check
        const got = d.ok_each.filter(Boolean).length;
        out.push({ band, ok: d.ok && got === 2, got, snr: d.snr_db.length ? Math.min(...d.snr_db) : 0 }); setRows([...out]);
      }
      setMsg("Sound check complete.");
    } catch (e) { setMsg("Failed: " + String(e)); } finally { rx.stop(); setBusy(false); }
  }
  const best = [...rows].filter((r) => r.ok).sort((a, b) => b.snr - a.snr)[0];
  return (
    <div className="card">
      <div className="head">
        <div><h2>Sound check</h2><p className="dim">Plays a test frame (both repeats) on each frequency range, including your custom one, through this laptop's own speaker and mic, then shows the ideal range, the one where no copy was lost. Takes about a minute and a half. Set the volume to about 60% first.</p></div>
        <button className="btn" disabled={busy} onClick={run}>{busy ? "Running…" : "Run sound check"}</button>
      </div>
      {msg && <p className="note" role="status">{msg}</p>}
      {noise !== null && <p>Noise floor (RMS) <b>{noise.toFixed(4)}</b> <span className={`tag ${noise > 0.02 ? "bad" : "ok"}`}>{noise > 0.02 ? "Noisy room, expect failures" : "Quiet enough"}</span></p>}
      {rows.length > 0 && <table><thead><tr><th>Band</th><th>Range</th><th>Packets decoded</th><th>SNR</th></tr></thead><tbody>
        {rows.map((r) => <tr key={r.band}><td>{r.band}{best?.band === r.band && !busy && " ★"}</td><td>{kHz(h, r.band)}</td><td><span className={`tag ${r.ok ? "ok" : "bad"}`}>{r.got}/2{r.ok ? " none lost" : ""}</span></td><td>{r.got ? `${r.snr.toFixed(1)} dB` : "–"}</td></tr>)}</tbody></table>}
      {!busy && rows.length > 1 && (best
        ? <div className="rec"><span>Ideal frequency: <b>{kHz(h, best.band)}</b> <span className="dim">({best.band}, {best.snr.toFixed(1)} dB, no packets lost)</span>{cfg.band === best.band && " · already selected"}</span>
            {cfg.band !== best.band && <button className="btn" onClick={() => setCfg({ ...cfg, band: best.band })}>Use {best.band}</button>}</div>
        : <p className="banner">No range delivered every packet. Raise the volume, move closer, or reduce background noise.</p>)}
    </div>
  );
}

function Results({ s }: { s: Stats }) {
  const avg = s.snr.length ? `${(s.snr.reduce((a, b) => a + b, 0) / s.snr.length).toFixed(1)} dB` : "–";
  const tiles: [string, string | number][] = [["Frames sent", s.sent], ["ACKed", s.acked], ["Retries", s.retry], ["Frames received", s.recv], ["Avg SNR", avg]];
  return (
    <div className="card">
      <h2>This session</h2>
      <div className="tiles">{tiles.map(([k, v]) => <div key={k} className="tile"><span className="dim">{k}</span><b>{v}</b></div>)}</div>
      <h3>Benchmark</h3>
      <p className="dim">Simulated hard channel, 5 frames per band. Reproduce with <code>python milestone_results.py</code>.</p>
      <table><thead><tr><th>Band</th><th>Modem</th><th>Delivered</th><th>TX time</th></tr></thead><tbody>
        <tr><td>high</td><td>Binary FSK</td><td>1/5</td><td>2.7 s</td></tr><tr><td>high</td><td>4-CSK</td><td>1/5</td><td>8.2 s</td></tr>
        <tr><td>ultra</td><td>Binary FSK</td><td>1/5</td><td>2.7 s</td></tr><tr><td>ultra</td><td>4-CSK</td><td><span className="tag ok">3/5</span></td><td>8.2 s</td></tr></tbody></table>
    </div>
  );
}

function Settings({ cfg, setCfg, h }: { cfg: Cfg; setCfg: (c: Cfg) => void; h: Health | null }) {
  const [mics, setMics] = useState<MediaDeviceInfo[]>([]);
  const m = /^(\d+)-(\d+)$/.exec(cfg.band);
  const [custom, setCustom] = useState(!PRESET_BANDS.includes(cfg.band)), [lo, setLo] = useState(m ? m[1] : "9000"), [hi, setHi] = useState(m ? m[2] : "12000");
  const rangeErr = custom ? checkRange(+lo, +hi) : "";
  const applyCustom = (l: string, hh: string) => { if (!checkRange(+l, +hh)) setCfg({ ...cfg, band: `${+l}-${+hh}` }); };
  useEffect(() => { navigator.mediaDevices?.enumerateDevices().then((d) => setMics(d.filter((x) => x.kind === "audioinput"))).catch(() => {}); }, []);
  return (
    <div className="card">
      <h2>Settings</h2>
      <p className="dim">Both laptops must use the same frequency range, repeat count and room code.</p>
      <div className="form">
        <label><span className="lbl">Frequency range</span>
          <select value={custom ? "custom" : cfg.band} onChange={(e) => { const v = e.target.value; setCustom(v === "custom"); if (v !== "custom") setCfg({ ...cfg, band: v }); else applyCustom(lo, hi); }}>
            {PRESET_BANDS.map((b) => <option key={b} value={b}>{kHz(h, b)}{b === "high" || b === "ultra" ? ` · ${b}` : ""}</option>)}
            <option value="custom">Custom…</option></select>
          <small className="dim">Run Sound check to find the ideal range for your room.</small></label>
        {custom && <label><span className="lbl">Custom range (Hz)</span>
          <span className="pair"><input type="number" min={2000} max={22000} step={100} value={lo} onChange={(e) => { setLo(e.target.value); applyCustom(e.target.value, hi); }} aria-label="Low frequency in Hz" />
            <span className="dim">to</span>
            <input type="number" min={2000} max={22000} step={100} value={hi} onChange={(e) => { setHi(e.target.value); applyCustom(lo, e.target.value); }} aria-label="High frequency in Hz" /></span>
          <small className={rangeErr ? "err" : "dim"}>{rangeErr || "Lower ranges are often louder on laptop speakers; higher ones are quieter to hear."}</small></label>}
        <label><span className="lbl">Room code</span><input value={cfg.room} maxLength={16} placeholder="open" onChange={(e) => setCfg({ ...cfg, room: e.target.value })} />
          <small className="dim">Frames from other rooms are ignored.</small></label>
        <label><span className="lbl">Repeat <b>{cfg.rep}×</b></span><input type="range" min={1} max={3} value={cfg.rep} onChange={(e) => setCfg({ ...cfg, rep: +e.target.value })} />
          <small className="dim">More copies are more robust but take longer to send.</small></label>
        <label><span className="lbl">Amplitude <b>{cfg.amp.toFixed(2)}</b></span><input type="range" min={0.2} max={0.95} step={0.05} value={cfg.amp} onChange={(e) => setCfg({ ...cfg, amp: +e.target.value })} />
          <small className="dim">Lower it if the speaker distorts.</small></label>
        <label><span className="lbl">Microphone</span><select value={cfg.mic} onChange={(e) => setCfg({ ...cfg, mic: e.target.value })}>
          <option value="">System default</option>{mics.map((m) => <option key={m.deviceId} value={m.deviceId}>{m.label || "Microphone"}</option>)}</select>
          <small className="dim">The built-in microphone usually works best.</small></label>
      </div>
      <div className="zone">
        <span><b>Chat history</b><br /><small className="dim">Stored in this browser only.</small></span>
        <button className="btn danger" onClick={() => { if (confirm("Delete all messages on this device?")) { localStorage.removeItem("silentair.history"); location.reload(); } }}>Clear history</button>
      </div>
    </div>
  );
}

export default function AppShell() {
  const [tab, setTab] = useState<(typeof TABS)[number]>("Chat");
  const [cfg, setCfg] = useState<Cfg>(defaultCfg), [h, setH] = useState<Health | null>(null), [up, setUp] = useState<boolean | null>(null), [ready, setReady] = useState(false);
  const [stats, setStats] = useState<Stats>({ sent: 0, acked: 0, retry: 0, recv: 0, snr: [] });
  useEffect(() => { try { setCfg({ ...defaultCfg, ...JSON.parse(localStorage.getItem("silentair.cfg") ?? "{}") }); } catch {} setReady(true);
    health().then((x) => { setH(x); setUp(true); }).catch(() => setUp(false)); }, []);
  useEffect(() => { if (ready) localStorage.setItem("silentair.cfg", JSON.stringify(cfg)); }, [cfg, ready]);
  const onEvent = (e: Ev, snr?: number) => setStats((s) => ({ ...s, [e]: s[e] + 1, snr: snr === undefined ? s.snr : [...s.snr, snr] }));
  if (!ready) return null;
  return (
    <div className="shell">
      <header className="top">
        <div className="brand">
          <img src="/icon.svg" alt="" width={32} height={32} />
          <div><h1 className="logo">Silent<span>Air</span></h1><p className="dim">Air-gapped text over sound · no Wi-Fi or Bluetooth</p></div>
        </div>
        <div className="pills">
          <span className={`pill ${up === null ? "" : up ? "ok" : "bad"}`}><i />{up === null ? "Connecting…" : up ? "Backend online" : "Backend offline"}</span>
          <span className="pill">{kHz(h, cfg.band) || cfg.band}</span>
          <span className="pill">Room · {cfg.room || "open"}</span>
        </div>
      </header>
      <nav className="tabs" role="tablist" aria-label="Sections">
        {TABS.map((t) => <button key={t} role="tab" aria-selected={t === tab} className={t === tab ? "on" : ""} onClick={() => setTab(t)}>{t}</button>)}
      </nav>
      {up === false && <p className="banner">Backend offline. From the repo root run <code>python -m uvicorn server.app:app --host 0.0.0.0 --port 8000</code></p>}
      {h && h.payload_len !== FRAME_BYTES && <p className="banner">Version mismatch: the backend carries {h.payload_len}-byte payloads but this app sends {FRAME_BYTES}-byte frames.</p>}
      <main>
        <div hidden={tab !== "Chat"}><Chat cfg={cfg} onEvent={onEvent} /></div>
        {tab === "Sound check" && <SoundCheck cfg={cfg} setCfg={setCfg} h={h} />}
        {tab === "Results" && <Results s={stats} />}
        {tab === "Settings" && <Settings cfg={cfg} setCfg={setCfg} h={h} />}
        {tab === "How it works" && <Intro embedded onDone={() => setTab("Chat")} />}
      </main>
    </div>
  );
}
