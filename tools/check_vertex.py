"""Save VERTEX key from a file (arg) into .env, then test Vertex with a tiny free-ish text call."""
import os, re, sys
from pathlib import Path
from dotenv import load_dotenv
ROOT = Path(__file__).resolve().parent.parent
env = ROOT / ".env"
if len(sys.argv) > 1:
    k = Path(sys.argv[1]).read_text().strip()
    t = env.read_text()
    t = re.sub(r"^VERTEX_API_KEY=.*\n?", "", t, flags=re.M).rstrip("\n") + f"\nVERTEX_API_KEY={k}\n"
    env.write_text(t)
    print("saved; prefix", k[:3] + "...", "length", len(k))
load_dotenv(env, override=True)
from google import genai
c = genai.Client(vertexai=True, api_key=os.environ["VERTEX_API_KEY"])
try:
    r = c.models.generate_content(model="gemini-2.5-flash", contents="Reply with exactly: VERTEX_OK")
    print("text:", r.text.strip())
except Exception as e:
    print("text ERROR:", str(e)[:400])
