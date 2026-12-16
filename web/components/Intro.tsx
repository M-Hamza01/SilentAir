"use client";
import { useEffect, useRef, useState } from "react";

const W = 960, H = 540, MSG = "NUST-EE353";
const COL = { bg: "#0b0f17", cy: "#22d3ee", mg: "#e879f9", am: "#fbbf24", gr: "#4ade80", rd: "#f87171", dim: "#8b96a8", tx: "#e2e8f0" };
const SYM = [COL.cy, COL.mg, COL.am, COL.gr];
const DUR = [4, 4, 5, 4, 5, 3, 5];
const CAP = [
  "1 · The sender's speaker turns text into near-ultrasonic chirps",
  "2 · Each frame: preamble, pilots, 4-symbol chirp data, postamble",
  "3 · On a spectrogram, every symbol is a differently shaped sweep",
  "4 · Real rooms add noise, echoes and gain collapse",
  "5 · The receiver locks on, calibrates on pilots, and error-corrects",
  "6 · CRC check passes: the message arrives, no Wi-Fi, no Bluetooth",
  "7 · Same noise, same message: chirp keying beats plain binary FSK",
];
const TOTAL = DUR.reduce((a, b) => a + b, 0);
const rnd = (k: number) => { const x = Math.sin(k * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
const SYMS = Array.from({ length: 40 }, (_, i) => Math.floor(rnd(i + 3) * 4));

type C = CanvasRenderingContext2D;
function text(c: C, s: string, x: number, y: number, size = 16, col = COL.tx, al: CanvasTextAlign = "center") {
  c.font = `${size}px ui-monospace, Menlo, Consolas, monospace`; c.fillStyle = col; c.textAlign = al; c.fillText(s, x, y);
}
function laptop(c: C, x: number, y: number, label: string, glow: boolean) {
  c.save(); c.shadowColor = COL.cy; c.shadowBlur = glow ? 24 : 0;
  c.strokeStyle = glow ? COL.cy : COL.dim; c.lineWidth = 3;
  c.strokeRect(x - 90, y - 90, 180, 110); c.beginPath(); c.moveTo(x - 115, y + 36); c.lineTo(x + 115, y + 36);
  c.lineTo(x + 100, y + 20); c.lineTo(x - 100, y + 20); c.closePath(); c.stroke(); c.restore();
  text(c, label, x, y + 66, 14, COL.dim);
}
function chirp(c: C, x: number, w: number, s: number, y0: number, y1: number, alpha = 1) {
  const f = [[0, .5], [.5, 1], [1, .5], [.5, 0]][s]; // visual approximation of the four chirp shapes
  c.globalAlpha = alpha; c.strokeStyle = SYM[s]; c.lineWidth = 3; c.beginPath();
  c.moveTo(x, y1 - (y1 - y0) * f[0]); c.lineTo(x + w, y1 - (y1 - y0) * f[1]); c.stroke(); c.globalAlpha = 1;
}
function panel(c: C, x0: number, y0: number, x1: number, y1: number) {
  c.fillStyle = "#111722"; c.fillRect(x0, y0, x1 - x0, y1 - y0); c.strokeStyle = "#232c3b"; c.strokeRect(x0, y0, x1 - x0, y1 - y0);
  text(c, "19.2 kHz", x0 - 8, y0 + 12, 12, COL.dim, "right"); text(c, "16.4 kHz", x0 - 8, y1, 12, COL.dim, "right");
}

function scene(c: C, k: number, p: number, time: number) {
  if (k === 0) {
    laptop(c, 170, 280, "A · sender", true); laptop(c, 790, 280, "B · receiver", p > 0.6);
    text(c, MSG.slice(0, Math.floor(p * 3.3 * MSG.length)) + (time % 1 < .5 ? "▌" : ""), 170, 250, 18, COL.cy);
    if (p > 0.3) for (let r = 0; r < 6; r++) {
      const d = (time * 150 + r * 90) % 540;
      c.strokeStyle = r % 2 ? COL.mg : COL.cy; c.globalAlpha = Math.max(0, 1 - d / 540) * 0.8; c.lineWidth = 2;
      c.beginPath(); c.arc(250, 270, d, -0.5, 0.5); c.stroke(); c.globalAlpha = 1;
    }
  } else if (k === 1) {
    const segs: [string, number, string][] = [["preamble", 120, COL.am], ...Array.from({ length: 8 }, (_, i) => ["", 18, COL.dim] as [string, number, string]),
      ...Array.from({ length: 24 }, (_, i) => ["", 18, SYM[SYMS[i]]] as [string, number, string]), ["postamble", 90, COL.am]];
    const tot = segs.reduce((a, s) => a + s[1] + 4, 0); let x = (W - tot) / 2; const act = p * segs.length * 1.15;
    segs.forEach((s, i) => { c.fillStyle = s[2]; c.globalAlpha = i < act ? 1 : 0.15; c.fillRect(x, 230, s[1], 70); x += s[1] + 4; });
    c.globalAlpha = 1; text(c, "preamble", 200, 330, 14, COL.am); text(c, "8 pilots", 400, 330, 14, COL.dim);
    text(c, "24 data symbols (4 colours = 2 bits each)", 620, 330, 14, COL.cy); text(c, "postamble", 800, 330, 14, COL.am);
    text(c, "10 bytes + CRC · (10,4) block code · sent twice and soft-combined", W / 2, 420, 14, COL.dim);
  } else if (k === 2 || k === 3) {
    const x0 = 100, x1 = 880, y0 = 90, y1 = 460; panel(c, x0, y0, x1, y1);
    const nz = k === 3 ? Math.min(1, p * 2) : 0, sw = 26, shown = Math.floor((k === 2 ? p : 1) * 30);
    for (let i = 0; i < shown; i++) {
      const x = x0 + 12 + i * sw; chirp(c, x, sw - 4, SYMS[i], y0 + 20, y1 - 20, 1 - nz * 0.35);
      if (nz) { chirp(c, x + 7, sw - 4, SYMS[i], y0 + 24, y1 - 16, 0.35 * nz); }
    }
    for (let i = 0; i < nz * 700; i++) { c.fillStyle = `rgba(148,163,184,${0.25 + rnd(i + 9) * 0.4})`; c.fillRect(x0 + rnd(i) * (x1 - x0), y0 + rnd(i + 500) * (y1 - y0), 2, 2); }
    if (nz) { c.fillStyle = `rgba(11,15,23,${0.55 * nz})`; c.fillRect(x0 + 330, y0, 120, y1 - y0); text(c, "gain collapse", x0 + 390, y0 + 24, 12, COL.rd);
      text(c, `SNR ${(14 - 8 * nz).toFixed(0)} dB · echo +6 ms · drift +300 ppm`, W / 2, 490, 14, COL.rd); }
  } else if (k === 4) {
    c.strokeStyle = COL.dim; c.beginPath(); c.moveTo(80, 190); c.lineTo(880, 190); c.stroke();
    const pk = 80 + p * 800; c.strokeStyle = COL.cy; c.lineWidth = 2; c.beginPath();
    for (let x = 80; x <= pk; x += 3) { const hit = Math.exp(-Math.pow((x - 520) / 6, 2)); c.lineTo(x, 190 - 12 * rnd(x) - hit * 120); } c.stroke();
    if (pk > 520) text(c, "correlation peak: frame locked", 520, 50, 14, COL.cy);
    const flip = new Set([2, 7, 11, 16, 20]), fixed = p > 0.6;
    for (let i = 0; i < 24; i++) {
      const bad = flip.has(i) && !fixed, x = 100 + i * 32; c.fillStyle = bad ? COL.rd : fixed && flip.has(i) ? COL.gr : "#232c3b";
      c.fillRect(x, 320, 26, 40); text(c, bad ? "✗" : String(SYMS[i] & 1), x + 13, 346, 14, COL.tx);
    }
    text(c, "pilots calibrate gain → soft decoding → FEC fixes flipped nibbles", W / 2, 420, 14, COL.dim);
    if (fixed) text(c, "5 errors corrected", W / 2, 300, 14, COL.gr);
  } else if (k === 5) {
    text(c, MSG, W / 2, 270, 56 * Math.min(1, p * 3 + 0.3), COL.cy);
    if (p > 0.4) { c.fillStyle = COL.gr; c.fillRect(W / 2 - 80, 310, 160, 44); text(c, "CRC ✓", W / 2, 340, 22, COL.bg); }
  } else {
    const bars: [string, number, string, string][] = [["Binary FSK", 0.2, COL.dim, "1/5 · 2.7 s"], ["SilentAir 4-CSK", 0.6, COL.cy, "3/5 · 8.2 s"]];
    bars.forEach(([n, v, col, lab], i) => { const x = 300 + i * 260, h = v * 300 * Math.min(1, p * 2);
      c.fillStyle = col; c.fillRect(x, 440 - h, 120, h); text(c, n, x + 60, 470, 14); text(c, lab, x + 60, 430 - h, 14, col); });
    text(c, "frames delivered, ultra band, simulated hard channel", W / 2, 70, 14, COL.dim);
  }
}

export default function Intro({ onDone, embedded = false }: { onDone: () => void; embedded?: boolean }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const [pct, setPct] = useState(0), [cap, setCap] = useState(CAP[0]);
  useEffect(() => {
    const cv = ref.current!, c = cv.getContext("2d")!, t0 = performance.now(); let raf = 0, last = -1;
    const loop = (now: number) => {
      const t = (now - t0) / 1000; if (t >= TOTAL) return onDone();
      let k = 0, acc = 0; while (t >= acc + DUR[k]) acc += DUR[k++];
      c.fillStyle = COL.bg; c.fillRect(0, 0, W, H); scene(c, k, (t - acc) / DUR[k], t);
      if (k !== last) { last = k; setCap(CAP[k]); } setPct((t / TOTAL) * 100); raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop); return () => cancelAnimationFrame(raf);
  }, [onDone]);
  return (
    <div className={embedded ? "intro embedded" : "intro"}>
      <div className="introbar"><i style={{ width: `${pct}%` }} /></div>
      {!embedded && <h1 className="logo">Silent<span>Air</span></h1>}
      <canvas ref={ref} width={W} height={H} role="img" aria-label="Animated explainer of how SilentAir sends text over sound" />
      <p className="cap" aria-live="polite">{cap}</p>
      <button className={embedded ? "btn ghost" : "btn"} onClick={onDone}>{embedded ? "Back to chat" : "Skip intro"}</button>
    </div>
  );
}
