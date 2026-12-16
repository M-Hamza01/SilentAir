// Frame = 10 bytes: type(1) room(1) msgid(1) idx(1) [total(1) data(5)] . D = data, A = ack.
const B36 = "0123456789abcdefghijklmnopqrstuvwxyz";
export const DATA_BYTES = 5, MAX_CHUNKS = 35;
const nb = (s: string) => new TextEncoder().encode(s).length;

export const roomTag = (room: string) => {
  const r = room.trim().toLowerCase();
  if (!r) return "0";
  let h = 7;
  for (const ch of r) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return B36[h % 36];
};
export const newId = () => B36[Math.floor(Math.random() * 36)];

export function split(text: string): string[] | null {
  const out: string[] = [];
  let cur = "";
  for (const ch of text) {
    if (nb(ch) > DATA_BYTES) return null;
    if (nb(cur + ch) > DATA_BYTES) { out.push(cur); cur = ""; }
    cur += ch;
  }
  if (cur) out.push(cur);
  return out.length && out.length <= MAX_CHUNKS ? out : null;
}
export const dataFrame = (room: string, mid: string, i: number, n: number, d: string) =>
  `D${roomTag(room)}${mid}${B36[i]}${B36[n]}${d}${"~".repeat(DATA_BYTES - nb(d))}`;
export const ackFrame = (room: string, mid: string, i: number) => `A${roomTag(room)}${mid}${B36[i]}`;

export type Parsed = { t: "A"; mid: string; i: number } | { t: "D"; mid: string; i: number; n: number; data: string };
export function parse(text: string, room: string): Parsed | null {
  if (text.length < 4 || text[1] !== roomTag(room)) return null;
  const mid = text[2], i = B36.indexOf(text[3]);
  if (i < 0) return null;
  if (text[0] === "A") return { t: "A", mid, i };
  const n = B36.indexOf(text[4]);
  if (text[0] !== "D" || n < 1 || i >= n) return null;
  return { t: "D", mid, i, n, data: text.slice(5).replace(/~+$/, "") };
}
