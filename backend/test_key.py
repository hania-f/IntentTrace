import json, os, urllib.request, urllib.error

BASE = "https://generativelanguage.googleapis.com/v1beta/openai"
KEY = os.environ["LLM_API_KEY"]
MODEL = os.environ.get("LLM_MODEL", "gemini-2.5-flash")

def call(path, body=None):
    req = urllib.request.Request(BASE + path, json.dumps(body).encode() if body else None,
        {"Authorization": "Bearer " + KEY, "Content-Type": "application/json"})
    try:
        return json.load(urllib.request.urlopen(req, timeout=30))
    except urllib.error.HTTPError as e:
        print("ERROR", e.code, e.read().decode()[:400]); raise SystemExit

r = call("/chat/completions", {"model": MODEL, "messages": [{"role": "user", "content": "Reply with the word OK"}]})
print("WORKS ->", r["choices"][0]["message"]["content"])