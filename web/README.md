# SilentAir web app

A browser front end for the SilentAir modem. The browser records and plays the audio, and the
Python backend (`server/app.py`) encodes and decodes it. Next.js forwards `/api/*` to the backend,
so every laptop talks only to the web server.

## Run

Terminal 1, from the repository root:

```powershell
python -m pip install -r requirements.txt -r server\requirements.txt
python -m uvicorn server.app:app --host 0.0.0.0 --port 8000
```

Terminal 2, from `web\`:

```powershell
npm install
npm run dev
```

Open http://localhost:3000. Set `SILENTAIR_API` if the backend is not on `http://127.0.0.1:8000`.

## Two laptops

On the second laptop, open `http://<host-ip>:3000`. Browsers block the microphone on plain-HTTP
LAN addresses, so in Chrome or Edge open `chrome://flags/#unsafely-treat-insecure-origin-as-secure`,
add `http://<host-ip>:3000`, enable it and relaunch.

Use the same band, repeat count and room code on both laptops. Run **Sound check** first to pick
the band that works best in your room.

## Tests

```powershell
python -m unittest discover -s tests -v
```

The API tests in `tests/test_api.py` cover the health, encode and decode endpoints.
