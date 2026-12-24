import hashlib
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

ROOT = pathlib.Path(__file__).resolve().parents[2]
OTA = ROOT / "firmware" / "tools" / "ota.sh"
fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


class Esp:
    def __init__(self):
        self.build = None
        self.pending = None
        self.got = None
        self.moving = False
        self.tries = 5
        self.chip = 9


ESP = Esp()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, code, body):
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path == "/":
            return self.reply(200, "<html>robot arm</html>")
        if u.path == "/build":
            return self.reply(404, "Not found") if ESP.build is None else self.reply(200, ESP.build)
        if u.path == "/ota":
            if ESP.moving:
                return self.reply(409, "moving")
            if q.get("pw", [""])[0] != "2712":
                ESP.tries -= 1
                return self.reply(403, str(ESP.tries))
            return self.reply(200, "ok")
        return self.reply(404, "Not found")

    def do_POST(self):
        u = urlparse(self.path)
        n = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(n)
        if u.path != "/update" or parse_qs(u.query).get("pw", [""])[0] != "2712":
            return self.reply(403, "0")
        m = re.search(rb"\r\n\r\n(.*)\r\n--", body, re.S)
        ESP.got = m.group(1) if m else b""
        if len(ESP.got) >= 14 and (ESP.got[12] | ESP.got[13] << 8) != ESP.chip:
            return self.reply(400, "chip")
        self.reply(200, "ok")
        stamp = re.search(rb"[A-Z][a-z]{2} [ 0-9][0-9] [0-9]{4} [0-9]{2}:[0-9]{2}:[0-9]{2}", ESP.got)

        def reboot():
            time.sleep(1.5)
            ESP.build = stamp.group(0).decode() if stamp else "?"

        ESP.build = None
        threading.Thread(target=reboot, daemon=True).start()


srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
host = f"127.0.0.1:{srv.server_address[1]}"
tmp = tempfile.TemporaryDirectory()
fw = pathlib.Path(tmp.name) / "firmware.bin"
img = bytearray(os.urandom(300 * 1024))
img[0] = 0xE9
img[12:14] = b"\x09\x00"
stamp = b"Dec 23 2026 09:41:07"
img[5000:5000 + len(stamp) + 2] = b"\0" + stamp + b"\0"
fw.write_bytes(bytes(img))


def run(*args, pw="2712"):
    env = dict(os.environ, OTA_HOST=host, OTA_PW=pw, OTA_WAIT="10")
    r = subprocess.run(["zsh", str(OTA), *args], capture_output=True, text=True, env=env, timeout=60)
    return r.returncode, r.stdout + r.stderr


print("1) Nap dung (ban cu chua co /build)")
code, out = run(str(fw))
print("   " + out.strip().replace("\n", "\n   "))
check(code == 0 and "DA CHAY BAN MOI (build Dec 23 2026 09:41:07)" in out, "nap dung phai bao da chay ban moi")
check("cho ESP32-S3)" in out, "phai bao file cho ESP32-S3")
check(ESP.got is not None and hashlib.sha1(ESP.got).hexdigest() == hashlib.sha1(bytes(img)).hexdigest(),
      "du lieu ESP32 nhan phai khop file")

print("2) Sai mat khau")
ESP.got = None
code, out = run(str(fw), pw="1111")
print("   " + out.strip().splitlines()[-1])
check(code == 1 and "SAI MAT KHAU NAP (con 4 lan thu)" in out and ESP.got is None, "sai mat khau phai dung, khong gui file")

print("3) Tay dang chay")
ESP.moving = True
code, out = run(str(fw))
ESP.moving = False
print("   " + out.strip().splitlines()[-1])
check(code == 1 and "TAY DANG CHAY" in out and ESP.got is None, "tay dang chay phai dung")

print("4) File khong phai firmware")
bad = pathlib.Path(tmp.name) / "anh.bin"
bad.write_bytes(b"\x89PNG....")
code, out = run(str(bad))
print("   " + out.strip().splitlines()[-1])
check(code == 1 and "KHONG PHAI FIRMWARE" in out, "file sai phai bi tu choi")

print("5) File cua ESP32 thuong nap vao S3")
cu = pathlib.Path(tmp.name) / "cu.bin"
raw = bytearray(img)
raw[12:14] = b"\x00\x00"
cu.write_bytes(bytes(raw))
build = ESP.build
code, out = run(str(cu))
print("   " + out.strip().splitlines()[-1])
check(code == 1 and "cho ESP32 thuong)" in out and "FILE BUILD CHO CHIP KHAC" in out and ESP.build == build,
      "file sai chip phai bao ro, ESP32 giu ban cu")

print("6) Khong thay ESP32")
srv.shutdown()
env = dict(os.environ, OTA_HOST="127.0.0.1:9", OTA_PW="2712", OTA_WAIT="5")
r = subprocess.run(["zsh", str(OTA), str(fw)], capture_output=True, text=True, env=env, timeout=90)
print("   " + (r.stdout + r.stderr).strip().splitlines()[-1])
check(r.returncode == 1 and "KHONG THAY ESP32" in r.stdout, "khong co ESP32 phai bao ro")

print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
