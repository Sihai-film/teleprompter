# 生成两个发布包，输出到 dist/：
#   teleprompter-windows-vX.zip：自带 Python 3.12 嵌入版，解压双击 启动提词器.bat
#   teleprompter-mac-vX.zip   ：用系统自带 python3，双击 启动提词器.command
# 需要的素材放在 build_cache/（或用环境变量 TICI_BUILD_CACHE 指定）：
#   python-3.12.*-embed-amd64.zip（python.org 的 Windows embeddable package）
import os, sys, shutil, zipfile, glob, stat

VERSION = "1.0.0"
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.environ.get("TICI_BUILD_CACHE") or os.path.join(HERE, "build_cache")
DIST = os.path.join(HERE, "dist")
APP_FILES = ["server.py", "index.html", "remote.html", "qrcode.js"]
DOCS = ["README.md", "LICENSE", "CHANGELOG.md", "使用说明.txt"]
TOP = "提词器"   # 压缩包里的顶层文件夹名

def text(path, nl):
    s = open(path, encoding="utf-8").read().replace("\r\n", "\n")
    return s.replace("\n", nl).encode("utf-8")

def add_bytes(z, arc, data, mode=0o644):
    info = zipfile.ZipInfo(arc, date_time=(2026, 12, 11, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    info.create_system = 3                      # unix，Mac 解压时才认可执行权限
    info.external_attr = (stat.S_IFREG | mode) << 16
    z.writestr(info, data)

def common(z, nl_txt):
    for f in DOCS:
        add_bytes(z, TOP + "/" + f, text(os.path.join(HERE, f), nl_txt if f.endswith(".txt") else "\n"))
    for f in APP_FILES:
        add_bytes(z, TOP + "/app/" + f, open(os.path.join(HERE, "app", f), "rb").read())

os.makedirs(DIST, exist_ok=True)

# ---------- Windows ----------
py_zip = sorted(glob.glob(os.path.join(CACHE, "python-3.12*-embed-amd64.zip")))
assert py_zip, "build_cache 里缺 Python 嵌入版，见文件开头说明"
SKIP = {"sqlite3.dll", "_sqlite3.pyd", "python.cat", "_decimal.pyd", "_lzma.pyd", "_bz2.pyd", "pyexpat.pyd",   # 用不到的，省体积
        "_elementtree.pyd", "_msi.pyd", "_wmi.pyd", "winsound.pyd", "_multiprocessing.pyd", "_asyncio.pyd", "_overlapped.pyd", "_zoneinfo.pyd", "_uuid.pyd"}
bat = text(os.path.join(HERE, "启动提词器.bat"), "\r\n")
assert bat.count(b"\n") == bat.count(b"\r\n"), "bat 必须是 CRLF"
win = os.path.join(DIST, "teleprompter-windows-v%s.zip" % VERSION)
with zipfile.ZipFile(win, "w", zipfile.ZIP_DEFLATED) as z:
    common(z, "\r\n")
    add_bytes(z, TOP + "/启动提词器.bat", bat)
    with zipfile.ZipFile(py_zip[0]) as s:
        for n in s.namelist():
            if n.endswith("/") or n in SKIP: continue
            add_bytes(z, TOP + "/app/python/" + n, s.read(n))

# ---------- Mac ----------
cmd = text(os.path.join(HERE, "启动提词器.command"), "\n")
assert b"\r" not in cmd, "command 必须是 LF"
mac = os.path.join(DIST, "teleprompter-mac-v%s.zip" % VERSION)
with zipfile.ZipFile(mac, "w", zipfile.ZIP_DEFLATED) as z:
    common(z, "\n")
    add_bytes(z, TOP + "/启动提词器.command", cmd, 0o755)

for p in (win, mac):
    print("打好了：%s（%.1f MB）" % (p, os.path.getsize(p) / 1048576))
