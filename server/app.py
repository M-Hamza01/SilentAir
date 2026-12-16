"""SilentAir API: thin wrapper around silentair.build_tx / decode_rx. Run from repo root:
   python -m uvicorn server.app:app --host 0.0.0.0 --port 8000"""
import sys
from pathlib import Path

import numpy as np
from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import silentair as sa  # noqa: E402

app = FastAPI(title="SilentAir API")
MAX_SECONDS = 40


@app.get("/api/health")
def health():
    return {"ok": True, "fs": sa.FS, "payload_len": sa.PAYLOAD_LEN,
            "bands": {k: v["name"] for k, v in sa.BANDS.items()}}


@app.post("/api/encode")
async def encode(req: Request):
    d = await req.json()
    band = d.get("band", "ultra")
    if band not in sa.BANDS:
        raise HTTPException(400, "bad band")
    amp = min(max(float(d.get("amp", 0.65)), 0.05), 0.95)
    rep = min(max(int(d.get("rep", 2)), 1), 3)
    sig, _ = sa.build_tx(str(d.get("text", ""))[: sa.PAYLOAD_LEN], band, amp=amp, repeat=rep)
    return Response(sig.astype("<f4").tobytes(), media_type="application/octet-stream",
                    headers={"X-Sample-Rate": str(sa.FS), "X-Duration": f"{len(sig) / sa.FS:.2f}"})


@app.post("/api/decode")
async def decode(req: Request, band: str = "ultra", rep: int = 2):
    raw = await req.body()
    if band not in sa.BANDS or len(raw) < 4 * sa.FS or len(raw) > 4 * sa.FS * MAX_SECONDS:
        raise HTTPException(400, "bad input")
    x = np.frombuffer(raw[: len(raw) // 4 * 4], dtype="<f4").astype(np.float64)
    r = await run_in_threadpool(sa.decode_rx, x, band, expected_rep=max(1, min(rep, 3)), verbose=False)
    ok = bool(r["ok_combined"])
    return {"packets": int(r["n_packets"]), "ok": ok, "text": r["text"] if ok else "",
            "snr_db": [float(s) for s in r["snr_db"]], "ok_each": [bool(v) for v in r["ok_each"]],
            "level": float(np.sqrt(np.mean(x ** 2)))}
