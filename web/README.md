# SilentAir web app
Terminal 1 (repo root):  python -m pip install -r requirements.txt -r server\requirements.txt
                         python -m uvicorn server.app:app --host 0.0.0.0 --port 8000
Terminal 2 (web\):       npm install   then   npm run dev     -> http://localhost:3000
Second laptop: open http://<host-ip>:3000. Browsers block the mic on plain-http LAN addresses, so in Chrome/Edge open
chrome://flags/#unsafely-treat-insecure-origin-as-secure , add http://<host-ip>:3000 , enable, relaunch.
Use the same room code and band on both laptops.
