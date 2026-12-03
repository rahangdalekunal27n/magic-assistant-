"""Magic Assistant helper: serves the page and runs a SAFE list of PC actions.
Only uses Python's standard library. Listens on this PC only (127.0.0.1)."""
import json, os, re, subprocess, sys, threading, time, urllib.parse, urllib.request, urllib.error, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = 8765
FALLBACK_MODELS = ["gemini-3.5-flash-lite", "gemini-3.8-flash"]

# Apps the assistant is allowed to open. Add your own lines here.
APPS = {
    "calculator": "calc.exe", "calc": "calc.exe",
    "notepad": "notepad.exe", "paint": "mspaint.exe",
    "file explorer": "explorer.exe", "explorer": "explorer.exe",
    "task manager": "taskmgr.exe", "settings": "ms-settings:",
    "camera": "microsoft.windows.camera:", "snipping tool": "snippingtool.exe",
    "command prompt": "cmd.exe", "control panel": "control.exe",
    "chrome": "chrome", "edge": "msedge", "word": "winword", "excel": "excel",
    "powerpoint": "powerpnt", "spotify": "spotify:",
}
SITES = {"youtube": "https://www.youtube.com", "google": "https://www.google.com",
         "gmail": "https://mail.google.com", "whatsapp": "https://web.whatsapp.com",
         "instagram": "https://www.instagram.com", "github": "https://github.com",
         "chatgpt": "https://chatgpt.com", "maps": "https://maps.google.com"}

def load_cfg():
    cfg, ex = os.path.join(HERE, "config.json"), os.path.join(HERE, "config.example.json")
    if not os.path.exists(cfg) and os.path.exists(ex):
        import shutil; shutil.copy(ex, cfg)  # first run: create your private config
    try:
        with open(os.path.join(HERE, "config.json"), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def run_action(a):
    kind = a.get("action")
    if kind == "open_url":
        u = str(a.get("url", ""))
        if not re.match(r"^https?://", u):
            return "Blocked: only http/https links are allowed."
        webbrowser.open(u); return f"Opened {u}"
    if kind == "youtube_search":
        q = str(a.get("query", ""))
        webbrowser.open("https://www.youtube.com/results?search_query=" + urllib.parse.quote(q))
        return f"Searching YouTube for “{q}”"
    if kind == "web_search":
        q = str(a.get("query", ""))
        webbrowser.open("https://www.google.com/search?q=" + urllib.parse.quote(q))
        return f"Searching Google for “{q}”"
    if kind == "open_app":
        name = str(a.get("name", "")).lower().strip()
        target = APPS.get(name)
        if not target:
            return f"I don't have “{name}” in my allowed apps. Add it to APPS in server.py."
        try:
            if sys.platform.startswith("win"):
                os.startfile(target)
            else:
                return "App launching only works on Windows."
        except OSError:
            os.system(f'start "" "{target}"')
        return f"Opened {name}"
    return str(a.get("reply", "Done."))

def local_parse(text):
    """Works with no API key, for the obvious commands."""
    t = text.lower().strip()
    m = re.match(r"(?:play|search youtube for|youtube search|youtube)\s+(.+)", t)
    if m and t != "youtube": return {"action": "youtube_search", "query": m.group(1)}
    m = re.match(r"(?:open|launch|start|run)\s+(.+)", t)
    if m:
        n = re.sub(r"^(the|my)\s+", "", m.group(1)).strip()
        if n in APPS: return {"action": "open_app", "name": n}
        if n in SITES: return {"action": "open_url", "url": SITES[n]}
    m = re.match(r"(?:google|search for|search)\s+(.+)", t)
    if m: return {"action": "web_search", "query": m.group(1)}
    return None

SYSTEM = ("You control a Windows PC assistant. Reply with ONE JSON object only. Choose:\n"
 '{"action":"open_app","name":"<one of: %s>","reply":"short confirmation"}\n'
 '{"action":"open_url","url":"https://...","reply":"..."}\n'
 '{"action":"youtube_search","query":"...","reply":"..."}\n'
 '{"action":"web_search","query":"...","reply":"..."}\n'
 '{"action":"answer","reply":"your answer, 1-3 sentences"}\n'
 "Use answer for questions or anything you cannot do safely. Never invent apps outside the list.") % ", ".join(sorted(APPS))

def ask_gemini(text, cfg):
    key = cfg.get("gemini_api_key", "")
    models = [cfg.get("model")] + FALLBACK_MODELS
    last = ""
    for model in [m for i, m in enumerate(models) if m and m not in models[:i]]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        body = {"systemInstruction": {"parts": [{"text": SYSTEM}]},
                "contents": [{"role": "user", "parts": [{"text": text}]}],
                "generationConfig": {"responseMimeType": "application/json"}}
        req = urllib.request.Request(url, json.dumps(body).encode(),
              {"Content-Type": "application/json", "x-goog-api-key": key})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                data = json.load(r)
            out = data["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(re.sub(r"^```(?:json)?|```$", "", out.strip()).strip())
        except urllib.error.HTTPError as e:
            last = f"{model}: HTTP {e.code}"
            if e.code in (400, 401, 403): raise RuntimeError("Gemini rejected the API key (check config.json).")
            if e.code == 429: raise RuntimeError("Free quota reached. Wait a minute and try again.")
        except Exception as e:
            last = f"{model}: {e}"
    raise RuntimeError("Gemini request failed (" + last + ")")

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _ok_host(self):
        return self.headers.get("Host", "").split(":")[0] in ("localhost", "127.0.0.1")
    def do_GET(self):
        if not self._ok_host(): return self.send_error(403)
        if self.path == "/api/config":
            c = load_cfg()
            return self._json({"camera": c.get("camera", ""), "language": c.get("language", "en-IN")})
        p = self.path.split("?")[0]
        p = "/index.html" if p == "/" else p
        f = os.path.normpath(os.path.join(HERE, "web", p.lstrip("/")))
        if not f.startswith(os.path.join(HERE, "web")) or not os.path.isfile(f):
            return self.send_error(404)
        data = open(f, "rb").read()
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
    def do_POST(self):
        if self.path == "/api/ping" and self._ok_host():
            global LAST_PING
            LAST_PING = time.time()
            return self._json({"ok": True})
        if not self._ok_host() or self.path != "/api/command": return self.send_error(403)
        try:
            n = int(self.headers.get("Content-Length", 0))
            text = json.loads(self.rfile.read(n))["text"].strip()[:500]
            cfg = load_cfg(); key = cfg.get("gemini_api_key", "")
            act = local_parse(text); source = "built-in"
            if act is None:
                if not key or key.startswith("PASTE"):
                    res = {"reply": "Add your Gemini key to config.json so I can handle this kind of request."}
                    return self._json(res)
                act = ask_gemini(text, cfg); source = "gemini"
            reply = run_action(act)
            if act.get("reply") and act.get("action") not in ("answer", None): reply = act["reply"]
            self._json({"reply": reply, "source": source})
        except Exception as e:
            self._json({"reply": str(e)})
    def _json(self, o):
        b = json.dumps(o).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

LAST_PING = 0.0

def find_browser():
    pf = [os.environ.get(k, "") for k in ("ProgramFiles", "ProgramFiles(x86)", "LocalAppData")]
    paths = [os.path.join(b, r) for r in (r"Google\Chrome\Application\chrome.exe",) for b in pf]
    paths += [os.path.join(b, r) for r in (r"Microsoft\Edge\Application\msedge.exe",) for b in pf]
    return next((p for p in paths if p and os.path.isfile(p)), None)

def open_app_window(url):
    """Fullscreen app window. A private profile + the media flag means Chrome/Edge
    never asks for camera or microphone permission."""
    exe = find_browser()
    if not exe:
        webbrowser.open(url); return
    subprocess.Popen([exe, f"--app={url}", "--start-fullscreen",
        "--user-data-dir=" + os.path.join(HERE, "profile"),
        "--use-fake-ui-for-media-stream", "--autoplay-policy=no-user-gesture-required",
        "--no-first-run", "--no-default-browser-check", "--disable-features=Translate"])

def watchdog():
    """Quit when the app window has been closed."""
    while True:
        time.sleep(3)
        if LAST_PING and time.time() - LAST_PING > 15:
            os._exit(0)

if __name__ == "__main__":
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    print(f"Magic Assistant running at http://localhost:{PORT}")
    threading.Timer(1, lambda: open_app_window(f"http://localhost:{PORT}")).start()
    threading.Thread(target=watchdog, daemon=True).start()
    try: srv.serve_forever()
    except KeyboardInterrupt: pass
