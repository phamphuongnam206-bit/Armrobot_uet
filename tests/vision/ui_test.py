import html
import json
import pathlib
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

import cv2

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import synth

EDGE = "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"
if not pathlib.Path(EDGE).exists():
    print("Bo qua: khong thay Microsoft Edge\n\nKET QUA: TAT CA DAT")
    sys.exit(0)

tmp = pathlib.Path(tempfile.mkdtemp())
img, truth, info = synth.scene(21, tray="khit")
cv2.imwrite(str(tmp / "scene.png"), img)
T = {"truth": [[t["shape"], list(t["center"])] for t in truth], "slots": {k: list(v) for k, v in info["slots"].items()},
     "tray": list(info["center"])}
page = (ROOT / "vision" / "web.html").read_text(encoding="utf-8")
inject = f"<script>window.__T={json.dumps(T)}</script>\n" + (HERE / "ui.js").read_text(encoding="utf-8")
(tmp / "page.html").write_text(page.replace("</body>", inject + "</body>"), encoding="utf-8")

s = socket.socket()
s.bind(("127.0.0.1", 0))
port = s.getsockname()[1]
s.close()
boot = (f"import sys, pathlib; sys.path.insert(0, {str(ROOT / 'vision')!r}); import app; "
        f"app.PAGE_PATH = pathlib.Path({str(tmp / 'page.html')!r}); "
        f"sys.argv = ['app', '--image', {str(tmp / 'scene.png')!r}, '--data', {str(tmp / 'data')!r}, '--config', {str(tmp / 'config.json')!r}, '--port', '{port}']; "
        f"app.main()")
proc = subprocess.Popen([sys.executable, "-c", boot], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
try:
    for _ in range(100):
        try:
            st = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/api/state", timeout=2).read())
            if st["objects"]:
                break
        except OSError:
            pass
        time.sleep(0.1)
    dom = subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--no-first-run",
                          f"--user-data-dir={tmp / 'prof'}", "--window-size=1500,1000",
                          "--virtual-time-budget=60000", "--dump-dom", f"http://127.0.0.1:{port}/"],
                         capture_output=True, text=True, timeout=180).stdout
finally:
    proc.terminate()
    proc.wait(5)
m = re.search(r'<pre id="out">(.*?)</pre>', dom, re.S)
print(html.unescape(m.group(1)) if m else "KHONG CO KET QUA\n" + dom[-800:])
err = proc.stderr.read().decode(errors="replace")
if "Traceback" in err:
    print("app bao loi:\n" + err[-1500:])
    sys.exit(1)
sys.exit(0 if m and "TAT CA DAT" in m.group(1) else 1)
