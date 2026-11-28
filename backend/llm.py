"""Step 5: the only place that talks to Claude.

The LLM interprets intent and phrases hints; it never sees or edits the trace logic.
Every validated response is cached in cache.json (keyed by sha256 of the prompt),
so repeated inputs are instant and deterministic.
"""
import hashlib
import json
import os
import re
import threading
import urllib.error
import urllib.request

from checks import CHECK_DESCRIPTIONS, validate_checks

# Free / other providers: set LLM_BASE_URL (OpenAI-compatible), LLM_API_KEY, LLM_MODEL.
# If LLM_BASE_URL is empty, falls back to the Anthropic API (ANTHROPIC_API_KEY).
PROVIDER_URL = os.getenv("LLM_BASE_URL", "").rstrip("/")
MODEL = os.getenv("LLM_MODEL") or os.getenv("INTENTTRACE_MODEL") or ("llama3.1" if PROVIDER_URL else "claude-sonnet-5-5")
API_URL = os.getenv("ANTHROPIC_BASE_URL", "https://api.anthropic.com").rstrip("/") + "/v1/messages"
CACHE_PATH = os.getenv("INTENTTRACE_CACHE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache.json"))
TIMEOUT = int(os.getenv("LLM_TIMEOUT", "60"))

_lock = threading.Lock()
_cache = None


class LLMError(Exception):
    pass


# ---- cache -------------------------------------------------------------------
def _get_cache():
    global _cache
    if _cache is None:
        try:
            with open(CACHE_PATH) as f:
                _cache = json.load(f)
        except (OSError, ValueError):
            _cache = {}
    return _cache


def _save():
    tmp = CACHE_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(_cache, f, indent=1)
    os.replace(tmp, CACHE_PATH)


# ---- transport ---------------------------------------------------------------
def _call_openai_compat(system, prompt):
    """Gemini / Groq / OpenRouter / Ollama: all speak the OpenAI chat-completions format."""
    body = {"model": MODEL, "max_tokens": int(os.getenv("LLM_MAX_TOKENS", "2048")), "temperature": 0,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}
    headers = {"Authorization": "Bearer " + os.getenv("LLM_API_KEY", "none"),
               "content-type": "application/json", "User-Agent": "intenttrace/1.0"}
    req = urllib.request.Request(PROVIDER_URL + "/chat/completions", json.dumps(body).encode(), headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            data = json.load(r)
        return data["choices"][0]["message"]["content"] or ""
    except urllib.error.HTTPError as e:
        raise LLMError("HTTP %s: %s" % (e.code, e.read().decode(errors="replace")[:300]))
    except Exception as e:
        raise LLMError("API call failed: %s" % e)


def _call_api(system, prompt):
    if PROVIDER_URL:
        return _call_openai_compat(system, prompt)
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        raise LLMError("ANTHROPIC_API_KEY is not set")
    body = {"model": MODEL, "max_tokens": 800, "temperature": 0, "system": system,
            "messages": [{"role": "user", "content": prompt}]}
    headers = {"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
    for attempt in (0, 1):
        req = urllib.request.Request(API_URL, json.dumps(body).encode(), headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                data = json.load(r)
            return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        except urllib.error.HTTPError as e:
            detail = e.read().decode(errors="replace")[:300]
            if attempt == 0 and e.code == 400 and "temperature" in detail:
                body.pop("temperature")  # some models reject it: retry without
                continue
            raise LLMError("HTTP %s: %s" % (e.code, detail))
        except Exception as e:
            raise LLMError("API call failed: %s" % e)


def _ask(system, prompt, parse):
    """Cached call. `parse(text)` must return a JSON-able result or raise ValueError."""
    key = hashlib.sha256(("%s\n%s\n%s" % (MODEL, system, prompt)).encode()).hexdigest()
    cache = _get_cache()
    if key in cache:
        return cache[key]
    feedback, last = "", None
    for _ in range(2):  # one retry, telling the model what was wrong
        text = _call_api(system, prompt + feedback)
        try:
            result = parse(text)
            break
        except ValueError as e:
            last = e
            feedback = "\n\nYour previous reply was rejected (%s). Reply with ONLY the JSON array." % e
    else:
        raise LLMError("invalid LLM output: %s" % last)
    with _lock:
        cache[key] = result
        _save()
    return result


def _json_array(text):
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        data = json.loads(text)
    except ValueError:
        a, b = text.find("["), text.rfind("]")
        if a < 0 or b <= a:
            raise ValueError("not valid JSON")
        try:
            data = json.loads(text[a:b + 1])
        except ValueError:
            raise ValueError("not valid JSON")
    if not isinstance(data, list):
        raise ValueError("expected a JSON array")
    return data


def _numbered(code):
    return "\n".join("%3d | %s" % (i, l) for i, l in enumerate(code.splitlines(), 1))


# ---- public API ----------------------------------------------------------------
def intent_to_checks(code, intent):
    """Map intent -> list of {"name","params"} from the checks library ([] if none apply)."""
    catalog = "\n".join("- %s: %s" % (n, d) for n, d in CHECK_DESCRIPTIONS.items())
    system = "You turn a programmer's intent into executable checks. Reply with ONLY a JSON array."
    prompt = (
        "Available checks (use ONLY these names):\n%s\n\n"
        "Python code:\n%s\n\nIntent: %s\n\n"
        "Return ONLY a JSON array like [{\"name\": \"...\", \"params\": {...}}]. "
        "Use at most 3 checks, only ones the intent implies, and exact variable names that appear in the code. "
        "If no check applies, return []." % (catalog, _numbered(code), intent))
    return _ask(system, prompt, lambda t: validate_checks(_json_array(t), code)[:3])


def _parse_hints(text):
    hints = _json_array(text)
    if len(hints) != 4 or not all(isinstance(h, str) and h.strip() for h in hints):
        raise ValueError("need exactly 4 non-empty strings")
    if any("```" in h for h in hints):
        raise ValueError("hints must not contain code blocks")
    return [h.strip() for h in hints]


def make_hints(code, intent, failing_check, failing_step, line, state_summary, culprit_line=None):
    """Return exactly 4 progressively revealing hints (list of str)."""
    lines = code.splitlines()
    src = lines[line - 1].strip() if line and 0 < line <= len(lines) else ""
    origin = ("The line where the problem originates (computed from the trace) is line %d.\n" % culprit_line
              if culprit_line else "")
    system = "You are a debugging tutor. Reply with ONLY a JSON array of exactly 4 strings."
    prompt = (
        "A student's code fails an automated check on its execution trace.\n\n"
        "Code:\n%s\n\nStudent's intent: %s\n\n"
        "Failed check: %s - %s\nFailing trace step: %d, executing line %s: `%s`\n%s"
        "State at that step: %s\n\n"
        "Write 4 hints as a JSON array of 4 strings. Rules:\n"
        "- Hint 1 only says roughly where (step / area of the code). Do not say what is wrong.\n"
        "- Hint 2 points to the variable or pointer to inspect, without saying what is wrong.\n"
        "- Hint 3 explains the bug in plain words.\n"
        "- Hint 4 suggests how to fix it in words (a short expression is fine). "
        "NEVER output full corrected code or code blocks.\n"
        "The trace is the source of truth; do not contradict it. Plain text, at most 2 sentences per hint."
        % (_numbered(code), intent, failing_check, CHECK_DESCRIPTIONS.get(failing_check, ""),
           failing_step, line, src, origin, state_summary))
    return _ask(system, prompt, _parse_hints)