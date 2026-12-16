export const FS = 48000;
export type Band = "high" | "ultra";
export interface Cfg { band: Band; rep: number; amp: number; room: string; mic: string }
export const defaultCfg: Cfg = { band: "ultra", rep: 2, amp: 0.65, room: "", mic: "" };
export interface Dec { ok: boolean; text: string; snr_db: number[]; packets: number; level: number }

let ctx: AudioContext | null = null, anMic: AnalyserNode, anPlay: AnalyserNode;
let playing = false;
export function audio() {
  if (!ctx) {
    ctx = new AudioContext({ sampleRate: FS });
    anMic = ctx.createAnalyser(); anPlay = ctx.createAnalyser();
    for (const a of [anMic, anPlay]) { a.fftSize = 2048; a.smoothingTimeConstant = 0.4; }
    anPlay.connect(ctx.destination);
  }
  if (ctx.state === "suspended") void ctx.resume();
  return { ctx, anMic, anPlay };
}
/** Analyser for the live spectrogram: speaker while playing, mic otherwise. */
export const activeAnalyser = () => (ctx ? (playing ? anPlay : anMic) : null);

/** Throws with the backend's `detail` message so the UI can show why a request failed. */
async function check(r: Response) {
  if (r.ok) return r;
  const d = await r.json().catch(() => null);
  throw new Error(d?.detail ?? (r.status >= 500 ? "Backend unavailable. Is the server running?" : `Request failed (${r.status})`));
}

export interface Health { payload_len: number; max_seconds: number; bands: Record<Band, { name: string; f_low: number; f_high: number }> }
export const health = async (): Promise<Health> => (await check(await fetch("/api/health"))).json();
export const kHz = (h: Health | null, b: Band) => (h ? `${h.bands[b].f_low / 1000}–${h.bands[b].f_high / 1000} kHz` : "");

export async function encode(text: string, c: Cfg, rep = c.rep): Promise<Float32Array> {
  const r = await fetch("/api/encode", { method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, band: c.band, rep, amp: c.amp }) });
  return new Float32Array(await (await check(r)).arrayBuffer());
}
export async function decode(x: Float32Array, c: Cfg): Promise<Dec> {
  const r = await fetch(`/api/decode?band=${c.band}&rep=${c.rep}`, { method: "POST",
    headers: { "Content-Type": "application/octet-stream" }, body: new Blob([x as BlobPart]) });
  return (await check(r)).json();
}
export function play(x: Float32Array): Promise<void> {
  const { ctx, anPlay } = audio();
  const b = ctx.createBuffer(1, x.length, FS);
  b.copyToChannel(x as Float32Array<ArrayBuffer>, 0);
  const s = ctx.createBufferSource();
  s.buffer = b; s.connect(anPlay); playing = true;
  return new Promise((res) => { s.onended = () => { playing = false; res(); }; s.start(); });
}
export const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

const MAXS = 26;
/** Microphone ring buffer (echo cancellation / noise suppression / AGC all OFF: they destroy chirps). */
export class Rx {
  paused = false; level = 0; peak = 0;
  private bufs: Float32Array[] = []; private n = 0; private busy = false;
  private node?: ScriptProcessorNode; private src?: MediaStreamAudioSourceNode; private stream?: MediaStream;
  async start(c: Cfg) {
    const { ctx, anMic } = audio();
    this.stream = await navigator.mediaDevices.getUserMedia({ audio: {
      deviceId: c.mic ? { exact: c.mic } : undefined, echoCancellation: false, noiseSuppression: false,
      autoGainControl: false, channelCount: 1 } });
    this.src = ctx.createMediaStreamSource(this.stream);
    this.node = ctx.createScriptProcessor(4096, 1, 1);
    this.node.onaudioprocess = (e) => {
      const d = new Float32Array(e.inputBuffer.getChannelData(0));
      let s = 0; for (let i = 0; i < d.length; i++) s += d[i] * d[i];
      this.level = Math.sqrt(s / d.length);
      if (this.paused) return;
      this.peak = Math.max(this.peak, this.level);
      this.bufs.push(d); this.n += d.length;
      while (this.n > FS * MAXS) this.n -= this.bufs.shift()!.length;
    };
    this.src.connect(anMic); this.src.connect(this.node); this.node.connect(ctx.destination);
  }
  stop() { this.node?.disconnect(); this.src?.disconnect(); this.stream?.getTracks().forEach((t) => t.stop()); }
  clear() { this.bufs = []; this.n = 0; this.peak = 0; }
  seconds() { return this.n / FS; }
  snapshot() {
    const out = new Float32Array(this.n); let o = 0;
    for (const b of this.bufs) { out.set(b, o); o += b.length; }
    return out;
  }
  async tryDecode(c: Cfg, minS = 10): Promise<Dec | null> {
    if (this.busy || this.paused || this.n < FS * minS || this.peak < 0.002) return null;
    this.busy = true;
    try { return await decode(this.snapshot(), c); } catch { return null; } finally { this.busy = false; }
  }
}
