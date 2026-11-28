import json, os, time, urllib.request, urllib.error

BASE = "https://generativelanguage.googleapis.com/v1beta/openai"
KEY = os.environ["LLM_API_KEY"]
MODELS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-lite-latest",
          "gemini-2.5-flash-lite", "gemini-3.5-flash", "gemini-3.8-flash"]

for m in MODELS:
    body = json.dumps({"model": m, "max_tokens": 2048, "messages": [
        {"role": "user", "content": "Reply with ONLY this JSON: [1,2,3]"}]}).encode()
    req = urllib.request.Request(BASE + "/chat/completions", body,
        {"Authorization": "Bearer " + KEY, "Content-Type": "application/json"})
    t = time.time()
    try:
        r = json.load(urllib.request.urlopen(req, timeout=60))
        print("%-28s %5.1fs  %r" % (m, time.time() - t, r["choices"][0]["message"]["content"][:40]))
    except urllib.error.HTTPError as e:
        print("%-28s HTTP %s  %s" % (m, e.code, e.read().decode()[:90].replace("\n", " ")))
    except Exception as e:
        print("%-28s %s" % (m, type(e).__name__))