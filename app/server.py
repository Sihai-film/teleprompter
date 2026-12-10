# 提词器的电脑端：
#   拍摄页：手机打开 https://<电脑局域网地址>:8443（电脑也能开）
#   控制台：电脑打开 http://127.0.0.1:8080/remote.html
#
# 规则（所有屏幕都按这一套来）：
#   1. 主拍摄设备只有一台。排版、录制都以它为准。
#      - 手机点「开始拍摄」就成为主拍摄设备；电脑拍摄页抢不走在线的手机，只能当跟随屏。
#      - 没有手机在拍时，电脑拍摄页可以当主拍摄设备。
#      - 正在录制时谁都抢不走。主拍摄设备断线/关掉，自动交给还开着的设备（手机优先）。
#   2. 其他所有屏幕（控制台、跟随屏）照抄主拍摄设备排好的每一行，不自己换行。
#   3. 滚动位置 = 主拍摄设备的「第几行」（可以带小数），谁滚都广播给所有屏幕。
#   4. 录制只在主拍摄设备上进行；任何屏幕按录制，按的都是它。
import http.server, ssl, socket, os, sys, functools, datetime, json, threading, time, re, webbrowser, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
# 证书、稿子、访问记录放这里（可用环境变量 TICI_DATA 改位置）
def data_dir():
    if os.environ.get("TICI_DATA"): return os.environ["TICI_DATA"]
    if os.name == "nt": return os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "提词器")
    if sys.platform == "darwin": return os.path.join(os.path.expanduser("~"), "Library", "Application Support", "提词器")
    return os.path.join(os.path.expanduser("~"), ".tici")
CACHE = data_dir()
def desktop_dir():
    # 录像直接存到电脑桌面（桌面被挪到别处时也能找对）
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            d = os.path.expandvars(winreg.QueryValueEx(k, "Desktop")[0])
            if os.path.isdir(d): return d
    except Exception:
        pass
    return os.path.join(os.path.expanduser("~"), "Desktop")
SAVE_DIR = desktop_dir()
os.makedirs(CACHE, exist_ok=True)
os.makedirs(SAVE_DIR, exist_ok=True)
LOG = os.path.join(CACHE, "访问记录.txt")
STATE_FILE = os.path.join(CACHE, "稿子和设置.json")
crt, key = os.path.join(CACHE, "cert.pem"), os.path.join(CACHE, "key.pem")
PHONE_PORT, PC_PORT = 8443, 8080
ONLINE_SEC = 4

# 每台电脑第一次运行时自己生成一张自签名证书（手机开摄像头必须走 https）。
# 纯 Python 实现（RSA-2048 + SHA256），不依赖 cryptography / openssl。
def make_cert():
    import secrets, hashlib, base64
    def is_prime(n):
        if n < 2: return False
        for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
            if n % p == 0: return n == p
        d, r = n - 1, 0
        while d % 2 == 0: d //= 2; r += 1
        for _ in range(40):
            x = pow(secrets.randbelow(n - 3) + 2, d, n)
            if x in (1, n - 1): continue
            for _ in range(r - 1):
                x = pow(x, 2, n)
                if x == n - 1: break
            else:
                return False
        return True
    def prime(bits):
        while True:
            c = secrets.randbits(bits) | (3 << (bits - 2)) | 1
            if c % 65537 != 1 and is_prime(c): return c
    e = 65537
    while True:
        p, q = prime(1024), prime(1024)
        n = p * q
        if p != q and n.bit_length() == 2048: break
    d = pow(e, -1, (p - 1) * (q - 1))
    # ---- DER ----
    def tlv(tag, body):
        L = len(body)
        ln = bytes([L]) if L < 128 else bytes([0x80 | ((L.bit_length() + 7) // 8)]) + L.to_bytes((L.bit_length() + 7) // 8, "big")
        return bytes([tag]) + ln + body
    def INT(v): return tlv(0x02, v.to_bytes(v.bit_length() // 8 + 1, "big"))
    def SEQ(*xs): return tlv(0x30, b"".join(xs))
    def OID(s):
        a = [int(x) for x in s.split(".")]; out = bytes([a[0] * 40 + a[1]])
        for v in a[2:]:
            enc = [v & 0x7F]; v >>= 7
            while v: enc.insert(0, 0x80 | (v & 0x7F)); v >>= 7
            out += bytes(enc)
        return tlv(0x06, out)
    NULL = b"\x05\x00"
    def UTC(t): return tlv(0x17, t.strftime("%y%m%d%H%M%SZ").encode())
    sha256rsa = SEQ(OID("1.2.840.113549.1.1.11"), NULL)
    name = SEQ(tlv(0x31, SEQ(OID("2.5.4.3"), tlv(0x0C, b"tici.local"))))
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    spki = SEQ(SEQ(OID("1.2.840.113549.1.1.1"), NULL), tlv(0x03, b"\x00" + SEQ(INT(n), INT(e))))
    tbs = SEQ(tlv(0xA0, INT(2)), INT(secrets.randbits(63) | 1), sha256rsa, name,
              SEQ(UTC(now - datetime.timedelta(days=1)), UTC(now + datetime.timedelta(days=3650))), name, spki)
    digest_info = SEQ(SEQ(OID("2.16.840.1.101.3.4.2.1"), NULL), tlv(0x04, hashlib.sha256(tbs).digest()))
    em = b"\x00\x01" + b"\xff" * (256 - len(digest_info) - 3) + b"\x00" + digest_info
    sig = pow(int.from_bytes(em, "big"), d, n).to_bytes(256, "big")
    cert = SEQ(tbs, sha256rsa, tlv(0x03, b"\x00" + sig))
    rsakey = SEQ(INT(0), INT(n), INT(e), INT(d), INT(p), INT(q), INT(d % (p - 1)), INT(d % (q - 1)), INT(pow(q, -1, p)))
    def pem(kind, der):
        b = base64.b64encode(der).decode()
        return ("-----BEGIN %s-----\n" % kind + "\n".join(b[i:i + 64] for i in range(0, len(b), 64)) + "\n-----END %s-----\n" % kind).encode()
    open(crt, "wb").write(pem("CERTIFICATE", cert))
    open(key, "wb").write(pem("RSA PRIVATE KEY", rsakey))
if not (os.path.exists(crt) and os.path.exists(key)):
    make_cert()

def log(line):
    line = datetime.datetime.now().strftime("%H:%M:%S ") + line + "\n"
    sys.stdout.write(line); sys.stdout.flush()
    try: open(LOG, "a", encoding="utf-8").write(line)
    except Exception: pass

# ---------------- 共享状态 ----------------
cond = threading.Condition()
state = {
    "seq": 0,
    "script": None, "settings": {},
    "active": None, "activeDevice": "",          # 主拍摄设备
    "geo": None, "geoVer": 0,                    # 主拍摄设备排好的每一行
    "pos": 0.0, "moveSeq": 0, "fromId": "",      # 滚动位置（主拍摄设备的第几行）
    "cmd": None, "cmdSeq": 0,                    # 录制命令
    "rec": {"recording": False, "recSec": 0},    # 主拍摄设备的录制状态
    "msg": "", "msgSeq": 0,
}
devices = {}   # id -> {"device", "mobile", "last", "since"}
try:
    saved = json.load(open(STATE_FILE, encoding="utf-8"))
    state["script"] = saved.get("script"); state["settings"] = saved.get("settings", {})
except Exception:
    pass
recs = {}                      # 正在接收的录像：name -> {"next": 下一段序号, "size"}
rec_lock = threading.Lock()
def safe_name(n):
    n = os.path.basename(n or "")
    n = re.sub(r'[\\/:*?"<>|]', "_", n)
    return n or ("口播_%d.mp4" % time.time())
frame = {"jpg": None, "seq": 0}
frame_cond = threading.Condition()

def save_state():
    try: json.dump({"script": state["script"], "settings": state["settings"]}, open(STATE_FILE, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception: pass

def bump():
    state["seq"] += 1
    cond.notify_all()

def online(i):
    d = devices.get(i)
    return bool(d) and time.time() - d["last"] < ONLINE_SEC

def set_active(i, why):
    state["active"] = i
    state["activeDevice"] = devices[i]["device"] if i in devices else ""
    state["geo"] = None; state["geoVer"] += 1
    state["rec"] = {"recording": False, "recSec": 0}
    log("主拍摄设备：%s（%s）" % (state["activeDevice"] or "无", why))

def promote_if_needed(allow_desktop=False):
    """主拍摄设备不在了，交给还开着的设备。
    断线（比如手机锁屏几秒）只交给别的手机，不会让电脑突然开摄像头接手；
    主拍摄设备主动点「返回」时，电脑拍摄页也可以接手。"""
    if state["active"] and online(state["active"]):
        return
    cands = [(d["mobile"], d["since"], i) for i, d in devices.items() if online(i) and (allow_desktop or d["mobile"])]
    if cands:
        cands.sort(reverse=True)
        set_active(cands[0][2], "原来那台断开了，自动接手")
    elif state["active"] and allow_desktop:
        set_active(None, "没有设备在拍了")

def public_state():
    s = {k: v for k, v in state.items()}
    s["activeOnline"] = bool(state["active"]) and online(state["active"])
    s["phoneUrls"] = globals().get("PHONE_URLS", [])
    return s

def watchdog():
    last_online = None
    while True:
        time.sleep(1)
        with cond:
            before = state["active"]
            promote_if_needed()
            now_online = bool(state["active"]) and online(state["active"])
            if state["active"] != before or now_online != last_online:
                last_online = now_online
                bump()
threading.Thread(target=watchdog, daemon=True).start()

class Handler(http.server.SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    def log_message(self, fmt, *args):
        if "/api/" in (self.path or ""): return
        log("%s %s" % (self.client_address[0], fmt % args))
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()
    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n) if n else b""
    def json_out(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        p = self.path.split("?")[0]
        if p == "/api/state":
            with cond: return self.json_out(public_state())
        if p == "/api/poll":           # 有变化马上回，没变化最多等 10 秒
            q = urllib.parse.parse_qs(self.path.split("?", 1)[1] if "?" in self.path else "")
            since = int((q.get("since") or ["-1"])[0])
            with cond:
                if state["seq"] == since: cond.wait(10)
                s = public_state()
            return self.json_out(s)
        if p == "/api/events": return self.events()
        if p == "/api/video": return self.mjpeg()
        if p == "/api/rec/file": return self.rec_file()
        if p == "/": self.path = "/index.html"
        return super().do_GET()

    def do_POST(self):
        p = self.path.split("?")[0]
        if p == "/api/frame":
            data = self.body()
            if self.headers.get("X-Id") != state["active"]:
                return self.json_out({"ignored": 1})
            with frame_cond:
                frame["jpg"] = data; frame["seq"] += 1; frame_cond.notify_all()
            return self.json_out({"ok": 1})
        if p == "/api/rec/chunk":      # 边录边传：每秒一小段，按顺序接到文件后面
            q = urllib.parse.parse_qs(self.path.split("?", 1)[1] if "?" in self.path else "")
            name = safe_name((q.get("name") or [""])[0])
            seq = int((q.get("seq") or ["0"])[0])
            data = self.body()
            with rec_lock:
                r = recs.get(name)
                if r is None:
                    if seq != 0:
                        return self.json_out({"error": "unknown recording"}, 404)
                    r = recs[name] = {"next": 0, "size": 0}
                    open(os.path.join(SAVE_DIR, name), "wb").close()
                    log("开始接收录像 %s" % name)
                if seq < r["next"]:
                    return self.json_out({"ok": 1, "dup": 1, "next": r["next"]})   # 重发的，已经有了
                if seq > r["next"]:
                    return self.json_out({"error": "gap", "next": r["next"]}, 409)
                with open(os.path.join(SAVE_DIR, name), "ab") as f:
                    f.write(data)
                r["next"] += 1; r["size"] += len(data)
                return self.json_out({"ok": 1, "next": r["next"]})
        if p == "/api/rec/end":
            msg = json.loads(self.body() or b"{}")
            name = safe_name(msg.get("name") or "")
            with rec_lock:
                r = recs.get(name)
                if r is None:
                    return self.json_out({"error": "unknown recording"}, 404)
                total = int(msg.get("chunks") or 0)
                if r["next"] < total:
                    return self.json_out({"error": "missing", "next": r["next"]}, 409)
                size = r["size"]; del recs[name]
            log("收到录像 %s（%.1f MB，%d 段，完整）" % (name, size / 1048576, total))
            with cond:
                state["msg"] = "已存到电脑：" + name; state["msgSeq"] += 1; bump()
            return self.json_out({"ok": 1, "size": size})
        if p == "/api/upload":
            name = os.path.basename(urllib.parse.unquote(self.headers.get("X-Filename") or ""))
            name = re.sub(r'[\\/:*?"<>|]', "_", name) or ("口播_%d.mp4" % time.time())
            n = int(self.headers.get("Content-Length") or 0)
            with open(os.path.join(SAVE_DIR, name), "wb") as f:
                left = n
                while left > 0:
                    chunk = self.rfile.read(min(1 << 20, left))
                    if not chunk: break
                    f.write(chunk); left -= len(chunk)
            log("收到录像 %s（%.1f MB）" % (name, n / 1048576))
            with cond:
                state["msg"] = "已存到电脑：" + name; state["msgSeq"] += 1; bump()
            return self.json_out({"ok": 1, "name": name})
        if p == "/api/log":
            log("拍摄页报错：" + self.body().decode("utf-8", "replace")[:500])
            return self.json_out({"ok": 1})
        try:
            msg = json.loads(self.body() or b"{}")
        except Exception:
            return self.json_out({"error": "bad json"}, 400)
        i = msg.get("id") or ""
        with cond:
            out = {"ok": 1}
            if p == "/api/hello":          # 拍摄页点了「开始拍摄」
                d = devices.setdefault(i, {"device": msg.get("device") or "设备", "mobile": bool(msg.get("mobile")), "since": 0, "last": 0})
                d["last"] = time.time(); d["since"] = time.time()
                act = state["active"]
                if not act or not online(act) or act == i:
                    ok, why = True, "点了开始拍摄"
                elif state["rec"]["recording"]:
                    ok, why = False, "主拍摄设备正在录制"
                elif d["mobile"]:
                    ok, why = True, "手机点了开始拍摄"
                elif devices.get(act, {}).get("mobile"):
                    ok, why = False, "手机正在拍，电脑只能跟随"
                else:
                    ok, why = True, "点了开始拍摄"
                if ok and act != i: set_active(i, why)
                out = {"role": "main" if state["active"] == i else "follow"}
            elif p == "/api/bye":          # 拍摄页点了「返回」
                devices.pop(i, None)
                if state["active"] == i: promote_if_needed(allow_desktop=True)
            elif p == "/api/beat":         # 每秒一次：我还在；主拍摄设备顺便报录制状态
                if i in devices:
                    devices[i]["last"] = time.time()
                else:
                    devices[i] = {"device": msg.get("device") or "设备", "mobile": bool(msg.get("mobile")), "since": 0, "last": time.time()}
                if i == state["active"] and "recording" in msg:
                    r = {"recording": bool(msg["recording"]), "recSec": int(msg.get("recSec") or 0)}
                    if r == state["rec"]:
                        return self.json_out(out)      # 没变化就不打扰别的屏幕
                    state["rec"] = r
                else:
                    before = state["active"]
                    promote_if_needed()
                    if state["active"] == before:
                        return self.json_out(out)
            elif p == "/api/geo":          # 主拍摄设备发来它排好的每一行
                if i != state["active"]:
                    return self.json_out({"ignored": 1})
                state["geo"] = msg.get("geo"); state["geoVer"] += 1
                state["pos"] = float(msg.get("pos") or 0)
            elif p == "/api/move":         # 任何屏幕滚了
                state["pos"] = float(msg.get("pos") or 0); state["fromId"] = i; state["moveSeq"] += 1
            elif p == "/api/script":
                state["script"] = msg.get("script", ""); state["pos"] = 0; save_state()
            elif p == "/api/settings":
                state["settings"].update(msg.get("settings", {})); save_state()
            elif p == "/api/cmd":          # 录制开关：只有主拍摄设备执行
                state["cmd"] = msg.get("cmd"); state["cmdSeq"] += 1
            else:
                return self.json_out({"error": "unknown"}, 404)
            bump()
            return self.json_out(out)

    def events(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Connection", "keep-alive")
        self.end_headers()
        last = -1
        try:
            while True:
                with cond:
                    if state["seq"] == last: cond.wait(10)
                    s = public_state(); last = state["seq"]
                self.wfile.write(("data: %s\n\n" % json.dumps(s, ensure_ascii=False)).encode())
                self.wfile.flush()
        except Exception:
            pass
        self.close_connection = True

    def rec_file(self):
        # 把录好的视频发回手机（回放 / 保存到手机）。支持拖进度（iPhone 播放视频必须要）。
        q = urllib.parse.parse_qs(self.path.split("?", 1)[1] if "?" in self.path else "")
        name = safe_name((q.get("name") or [""])[0])
        path = os.path.join(SAVE_DIR, name)
        if not os.path.isfile(path):
            return self.json_out({"error": "not found"}, 404)
        size = os.path.getsize(path)
        ctype = "video/mp4" if name.lower().endswith(".mp4") else "video/webm"
        start, end = 0, size - 1
        rng = self.headers.get("Range")
        m = re.match(r"bytes=(\d*)-(\d*)", rng or "")
        if m and size:
            if m.group(1): start = int(m.group(1))
            if m.group(2): end = min(int(m.group(2)), size - 1)
            if not m.group(1) and m.group(2): start, end = max(0, size - int(m.group(2))), size - 1
            self.send_response(206)
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        else:
            self.send_response(200)
        length = max(0, end - start + 1)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if q.get("dl"):
            self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + urllib.parse.quote(name))
        self.end_headers()
        try:
            with open(path, "rb") as f:
                f.seek(start); left = length
                while left > 0:
                    chunk = f.read(min(1 << 20, left))
                    if not chunk: break
                    self.wfile.write(chunk); left -= len(chunk)
        except Exception:
            self.close_connection = True

    def mjpeg(self):
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
        self.end_headers()
        last = -1
        try:
            while True:
                with frame_cond:
                    if frame["seq"] == last: frame_cond.wait(5)
                    jpg, last = frame["jpg"], frame["seq"]
                if not jpg: continue
                self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(jpg))
                self.wfile.write(jpg); self.wfile.write(b"\r\n"); self.wfile.flush()
        except Exception:
            pass
        self.close_connection = True

# ---------------- 两个门：手机走 https，电脑本机走 http ----------------
ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
ctx.load_cert_chain(crt, key)

class Base(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False
    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()
    def handle_error(self, request, client_address):
        pass

class PhoneServer(Base):
    def get_request(self):
        sock, addr = self.socket.accept()
        return ctx.wrap_socket(sock, server_side=True, do_handshake_on_connect=False), addr
    def finish_request(self, request, client_address):
        request.settimeout(60)
        try:
            request.do_handshake()
        except Exception:
            return
        request.settimeout(None)
        super().finish_request(request, client_address)

def is_lan(a):
    try:
        p = [int(x) for x in a.split(".")]
    except Exception:
        return False
    return len(p) == 4 and (p[0] == 192 and p[1] == 168 or p[0] == 10 or p[0] == 172 and 16 <= p[1] <= 31)
def find_ips():
    # 三种办法一起找本机在 Wi-Fi/网线里的地址（只靠一种在有的电脑上找不到）
    found = []
    def add(a):
        if is_lan(a) and a not in found: found.append(a)
    import subprocess
    if os.name == "nt":
        try:   # 1. 问 Windows 每块网卡的地址（最准）
            out = subprocess.run(["powershell", "-NoProfile", "-Command",
                "$c = Get-NetIPConfiguration | Where-Object { $_.NetAdapter.Status -eq 'Up' }; "
                "($c | Where-Object { $_.IPv4DefaultGateway }).IPv4Address.IPAddress; "   # 连着路由器的网卡（Wi-Fi/网线）排前面
                "($c | Where-Object { -not $_.IPv4DefaultGateway }).IPv4Address.IPAddress"],
                capture_output=True, text=True, encoding="mbcs", errors="replace", timeout=8, creationflags=0x08000000).stdout
            for a in out.split(): add(a.strip())
        except Exception:
            pass
    elif sys.platform == "darwin":
        for nic in ("en0", "en1", "en2", "en3"):   # 1. 问 Mac 的 Wi-Fi / 网线网卡
            try:
                add(subprocess.run(["ipconfig", "getifaddr", nic], capture_output=True, text=True, timeout=3).stdout.strip())
            except Exception:
                pass
    try:   # 2. 按电脑名查
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET): add(info[4][0])
    except Exception:
        pass
    for probe in ("192.168.1.1", "10.0.0.1", "172.16.0.1"):   # 3. 看往局域网发包走哪个地址（不真发）
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect((probe, 9)); add(s.getsockname()[0]); s.close()
        except Exception:
            pass
    return found

# ---------------- 防火墙：让同一 Wi-Fi 的手机能连进来 ----------------
def ensure_firewall():
    """Windows 防火墙默认挡住别的设备连进来。检查这个 python 有没有被放行；
    没有就弹一次管理员确认，只给这个 python 加一条「允许进来」，并删掉以前误点「取消」留下的「禁止」。"""
    if os.name != "nt": return
    import subprocess, base64, ctypes
    exe = sys.executable.replace("'", "''")
    def ps(cmd, timeout=20):
        enc = base64.b64encode(cmd.encode("utf-16-le")).decode()
        return subprocess.run(["powershell", "-NoProfile", "-EncodedCommand", enc], capture_output=True, encoding="mbcs", errors="replace",
                              text=True, timeout=timeout, creationflags=0x08000000).stdout.strip()
    check = ("$r = Get-NetFirewallApplicationFilter -Program '%s' -ErrorAction SilentlyContinue | Get-NetFirewallRule -ErrorAction SilentlyContinue | "
             "Where-Object { $_.Enabled -eq 'True' -and $_.Direction -eq 'Inbound' }; "
             "if ($r | Where-Object { $_.Action -eq 'Block' }) { 'block' } elseif ($r | Where-Object { $_.Action -eq 'Allow' }) { 'ok' } else { 'none' }") % exe
    try:
        st = ps(check)
    except Exception as e:
        print("  （检查防火墙失败，跳过：%s）" % e); return
    if st == "ok": return
    print("\n  第一次在这台电脑用：要允许手机连到电脑。马上会弹出一个窗口，请点「是」。")
    fix = ("Get-NetFirewallApplicationFilter -Program '%s' -ErrorAction SilentlyContinue | Get-NetFirewallRule -ErrorAction SilentlyContinue | "
           "Where-Object { $_.Direction -eq 'Inbound' } | Remove-NetFirewallRule; "
           "New-NetFirewallRule -DisplayName '提词器' -Direction Inbound -Action Allow -Program '%s' -Profile Any | Out-Null") % (exe, exe)
    enc = base64.b64encode(fix.encode("utf-16-le")).decode()
    # 用管理员身份跑，等它跑完
    class SEI(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_ulong), ("fMask", ctypes.c_ulong), ("hwnd", ctypes.c_void_p), ("lpVerb", ctypes.c_wchar_p),
                    ("lpFile", ctypes.c_wchar_p), ("lpParameters", ctypes.c_wchar_p), ("lpDirectory", ctypes.c_wchar_p), ("nShow", ctypes.c_int),
                    ("hInstApp", ctypes.c_void_p), ("lpIDList", ctypes.c_void_p), ("lpClass", ctypes.c_wchar_p), ("hkeyClass", ctypes.c_void_p),
                    ("dwHotKey", ctypes.c_ulong), ("hIcon", ctypes.c_void_p), ("hProcess", ctypes.c_void_p)]
    sei = SEI(); sei.cbSize = ctypes.sizeof(SEI); sei.fMask = 0x40   # SEE_MASK_NOCLOSEPROCESS
    sei.lpVerb, sei.lpFile, sei.lpParameters, sei.nShow = "runas", "powershell.exe", "-NoProfile -WindowStyle Hidden -EncodedCommand " + enc, 0
    if not ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(sei)) or not sei.hProcess:
        print("  你点了「否」：手机可能连不上这台电脑。下次重开提词器会再问一次。"); return
    ctypes.windll.kernel32.WaitForSingleObject(ctypes.c_void_p(sei.hProcess), 60000)
    ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(sei.hProcess))
    try:
        print("  已允许手机连接。" if ps(check) == "ok" else "  防火墙好像没改成功，手机连不上的话把这个窗口拍给作者。")
    except Exception:
        pass

if "--no-firewall" not in sys.argv:
    ensure_firewall()
ips = find_ips()
PHONE_URLS = ["https://%s:%d" % (a, PHONE_PORT) for a in ips]

H = functools.partial(Handler, directory=HERE)
try:
    phone_srv = PhoneServer(("0.0.0.0", PHONE_PORT), H)
    pc_srv = Base(("127.0.0.1", PC_PORT), H)
except OSError:
    print("\n  提词器已经在运行了（别的窗口开着），不用再开一个。")
    for u in PHONE_URLS: print("  手机 Safari 输入：" + u)
    print()
    webbrowser.open("http://127.0.0.1:%d/remote.html" % PC_PORT)
    sys.exit(0)

print("\n  ===== 手机 Safari 地址栏输入下面这个（只有这个是给手机的）=====")
if PHONE_URLS:
    for u in PHONE_URLS: print("\n       " + u)
    print("\n     有好几个就一个一个试。第一次会提示「此连接非私人连接」，点「显示详细信息」→「访问此网站」。")
else:
    print("\n     没找到这台电脑在 Wi-Fi 里的地址：请先让电脑连上和手机同一个 Wi-Fi，再关掉这个窗口重开。")
print("  ================================================================")
print("\n  （电脑自己的控制台已自动打开，那个 127.0.0.1 的地址是电脑用的，手机不用管它）")
print("\n  录好的视频会传到：%s" % SAVE_DIR)
print("  关掉这个窗口就停止。\n")
sys.stdout.flush()
threading.Thread(target=phone_srv.serve_forever, daemon=True).start()
if "--no-browser" not in sys.argv:
    webbrowser.open("http://127.0.0.1:%d/remote.html" % PC_PORT)
pc_srv.serve_forever()
