"""One tiny Veo test clip on Vertex via REST (API key + explicit project path). 4 s, Fast, 720p."""
import base64, os, sys, time
from pathlib import Path
import httpx
from dotenv import load_dotenv
ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
KEY = os.environ["VERTEX_API_KEY"]
PROJECT, LOC = "psychic-kite-516510-f7", "us-central1"
BASE = f"https://{LOC}-aiplatform.googleapis.com/v1/projects/{PROJECT}/locations/{LOC}/publishers/google/models"
prompt = ("Vertical 9:16. A tired Indian office worker at his desk slowly lifts a mug that says MONDAY, "
          "sighs and says: 'Ah yes. My favourite day.' Office ambience. Slow dolly in. Cinematic.")
body = {"instances": [{"prompt": prompt}], "parameters": {"aspectRatio": "9:16", "durationSeconds": 4,
        "resolution": "720p", "sampleCount": 1, "generateAudio": True}}
out = ROOT / "output" / "veo_test.mp4"
models = sys.argv[1:] or ["veo-3.1-fast-generate-001", "veo-3.1-lite-generate-001", "veo-3.0-fast-generate-001"]
with httpx.Client(timeout=60) as h:
    for m in models:
        r = h.post(f"{BASE}/{m}:predictLongRunning", params={"key": KEY}, json=body)
        if r.status_code != 200:
            print(m, "->", r.status_code, r.text[:300]); continue
        name = r.json()["name"]; print(m, "-> started"); t = time.time()
        while True:
            time.sleep(10)
            p = h.post(f"{BASE}/{m}:fetchPredictOperation", params={"key": KEY}, json={"operationName": name}).json()
            if p.get("done"): break
            if time.time() - t > 480: print("timeout"); sys.exit(1)
        if "error" in p: print(m, "-> error", str(p["error"])[:300]); continue
        vids = p["response"].get("videos") or []
        if not vids: print(m, "-> no video (filtered?)", str(p["response"])[:300]); continue
        out.write_bytes(base64.b64decode(vids[0]["bytesBase64Encoded"]))
        print(m, f"-> VIDEO OK in {time.time()-t:.0f}s ->", out); break
