#!/usr/bin/env python3
# zrcode-gate —— zrcode 访客 AI 挑战门禁（2026-12-25，宗源选方案A）
# stdlib only；仅监听 127.0.0.1:8015；nginx auth_request 对接 /check
import hmac, hashlib, time, random, socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

PORT = 8015
SECRET = open("/opt/zrcode-gate/secret.key", "rb").read().strip()
COOKIE = "zr_gate"
TTL = 24 * 3600
QUESTIONS = [
    ("3 + 4 × 2 等于多少？", ["11"]),
    ("9 × 9 等于多少？", ["81"]),
    ("100 减 37 等于多少？", ["63"]),
    ("8 + 15 等于多少？", ["23"]),
    ("一周有几天？", ["7", "七天"]),
    ("一年有几个月？", ["12", "十二"]),
    ("太阳从哪个方向升起？", ["东", "东方"]),
    ("水的化学式是什么？（如 H2O）", ["h2o"]),
    ("一公斤棉花和一公斤铁，哪个重？", ["一样重", "一样", "相同", "一样重。"]),
    ("48 的一半再减 3 等于多少？", ["21"]),
]
_attempts = {}  # ip -> [window_start, count]

PAGE = """<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>zrcode 访客门禁</title><style>
:root{{--bg:#0d1117;--card:#161b22;--line:#21262d;--fg:#e6edf3;--dim:#8b949e;--accent:#58a6ff}}
*{{margin:0;padding:0;box-sizing:border-box}}
body{{background:radial-gradient(1200px 600px at 50% -10%,#16263a 0%,var(--bg) 55%);color:var(--fg);
font-family:-apple-system,"PingFang SC","Noto Sans SC",sans-serif;min-height:100vh;display:flex;align-items:center;justify-content:center}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:32px;max-width:420px;width:92%}}
h1{{font-size:18px;margin-bottom:8px}} p{{color:var(--dim);font-size:13px;line-height:1.6}}
.q{{margin:20px 0 12px;font-size:16px;line-height:1.5}}
input{{width:100%;padding:10px 12px;border-radius:8px;border:1px solid var(--line);
background:#0d1117;color:var(--fg);font-size:15px}}
button{{width:100%;margin-top:14px;padding:10px;border:0;border-radius:8px;background:var(--accent);
color:#0d1117;font-size:15px;font-weight:600;cursor:pointer}}
.err{{color:#f85149;font-size:13px;margin-top:10px;min-height:18px}}
</style></head><body><div class="card">
<h1>zrcode 访客门禁</h1>
<p>答对下面这道小题即可进入，凭证 24 小时内有效。</p>
<form method="POST" action="/gate/verify">
<div class="q">{q}</div>
<input type="hidden" name="qid" value="{qid}">
<input type="text" name="ans" placeholder="把答案写在这里" autofocus>
<div class="err">{err}</div>
<button type="submit">进入 zrcode</button>
</form></div></body></html>"""


def sign(ts: str) -> str:
    return hmac.new(SECRET, f"zrcode-gate|{ts}".encode(), hashlib.sha256).hexdigest()


def cookie_ok(raw: str) -> bool:
    try:
        ts, sig = raw.split(".", 1)
        if not hmac.compare_digest(sig, sign(ts)):
            return False
        return time.time() - float(ts) <= TTL
    except Exception:
        return False


def limited(ip: str) -> bool:
    w = _attempts.get(ip)
    now = time.time()
    if not w or now - w[0] > 600:
        _attempts[ip] = [now, 1]
        return False
    w[1] += 1
    return w[1] > 20


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _ip(self):
        return self.client_address[0]

    def _send(self, code, body="", headers=()):
        self.send_response(code)
        if body and not any(k.lower() == "content-type" for k, _ in headers):
            self.send_header("Content-Type", "text/html; charset=utf-8")
        for k, v in headers:
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body.encode())))
        self.end_headers()
        if body:
            self.wfile.write(body.encode())

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/check":
            cookies = self.headers.get("Cookie", "")
            raw = ""
            for part in cookies.split(";"):
                if part.strip().startswith(COOKIE + "="):
                    raw = part.strip().split("=", 1)[1]
            if raw and cookie_ok(raw):
                self._send(204)
            else:
                self._send(401, '{"error":"gate required"}')
            return
        if path == "/gate" or path == "/gate/":
            qid = random.randrange(len(QUESTIONS))
            q, _ = QUESTIONS[qid]
            self._send(200, PAGE.format(q=q, qid=qid, err=""))
            return
        self._send(404, "not found")

    def do_POST(self):
        if self.path.split("?")[0] != "/gate/verify":
            self._send(404, "not found")
            return
        if limited(self._ip()):
            self._send(429, "too many attempts")
            return
        length = int(self.headers.get("Content-Length", 0) or 0)
        form = parse_qs(self.rfile.read(length).decode("utf-8", "replace"))
        try:
            qid = int(form.get("qid", ["-1"])[0])
            ans = form.get("ans", [""])[0].strip().lower()
        except Exception:
            qid, ans = -1, ""
        ok = 0 <= qid < len(QUESTIONS) and ans in QUESTIONS[qid][1]
        if not ok:
            q, _ = QUESTIONS[max(qid, 0)]
            self._send(200, PAGE.format(q=q, qid=max(qid, 0), err="答案不对，再想想～"))
            return
        ts = str(int(time.time()))
        token = f"{ts}.{sign(ts)}"
        self._send(302, "", [("Location", "/"), ("Set-Cookie", f"{COOKIE}={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={TTL}")])


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
