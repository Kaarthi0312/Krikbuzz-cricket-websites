"""Usage: python loadtest.py https://your-app.onrender.com"""
import asyncio, json, sys, time, urllib.request
import websockets

async def client(url, start, seen):
    async with websockets.connect(url, open_timeout=30) as ws:
        end = time.time() + 20
        while time.time() < end:
            try:
                m = json.loads(await asyncio.wait_for(ws.recv(), end - time.time()))
            except asyncio.TimeoutError:
                break
            if m["type"] == "ball" and m["seq"] > start:
                seen.setdefault(m["seq"], []).append(time.time())

async def main(base):
    matches = json.load(urllib.request.urlopen(base + "/api/matches", timeout=60))["matches"]
    start = next(m["last_seq"] for m in matches if m["id"] == "demo") or 0
    url = base.replace("http", "ws", 1) + f"/ws?matchId=demo&since={start}"
    seen = {}
    await asyncio.gather(*[client(url, start, seen) for _ in range(50)])
    full = [t for t in seen.values() if len(t) == 50]
    print(f"balls seen: {len(seen)}, delivered to all 50: {len(full)}")
    if full:
        print(f"max spread between clients: {max(max(t) - min(t) for t in full) * 1000:.0f} ms")

asyncio.run(main(sys.argv[1].rstrip("/")))