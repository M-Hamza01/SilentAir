"use client";
import { useEffect, useRef } from "react";
import { activeAnalyser } from "@/lib/radio";

/** Live scrolling spectrogram, 12-20 kHz, from the mic (listening) or speaker (transmitting). */
export default function Spectrogram({ height = 120 }: { height?: number }) {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const cv = ref.current!, c = cv.getContext("2d")!; let raf = 0; c.fillStyle = "#050810"; c.fillRect(0, 0, cv.width, cv.height);
    const loop = () => {
      const an = activeAnalyser();
      if (an) {
        const d = new Uint8Array(an.frequencyBinCount), lo = 512, hi = 853, h = cv.height;
        an.getByteFrequencyData(d); c.drawImage(cv, -2, 0);
        for (let y = 0; y < h; y++) { const v = d[hi - Math.floor((y / h) * (hi - lo))] / 255;
          c.fillStyle = `hsl(${260 - v * 200},90%,${5 + v * 55}%)`; c.fillRect(cv.width - 2, y, 2, 1); }
      }
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop); return () => cancelAnimationFrame(raf);
  }, []);
  return <canvas ref={ref} className="spec" width={600} height={height} />;
}
