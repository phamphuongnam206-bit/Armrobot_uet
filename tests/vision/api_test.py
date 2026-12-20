import json
import math
import pathlib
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

fail = 0


def check(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("  FAIL:", msg)


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=10) as r:
        return json.loads(r.read())


def post(path, body):
    req = urllib.request.Request(BASE + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read())


tmp = pathlib.Path(tempfile.mkdtemp())
img, truth, info = synth.scene(21, tray="khit")
cv2.imwrite(str(tmp / "scene.png"), img)
data = tmp / "data"
port = free_port()
BASE = f"http://127.0.0.1:{port}"
cfg_before = (ROOT / "vision" / "config.json").read_bytes() if (ROOT / "vision" / "config.json").exists() else None
proc = subprocess.Popen([sys.executable, str(ROOT / "vision" / "app.py"), "--image", str(tmp / "scene.png"),
                         "--data", str(data), "--config", str(tmp / "config.json"), "--port", str(port)],
                        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
try:
    st = None
    for _ in range(100):
        try:
            st = get("/api/state")
            if st["objects"]:
                break
        except OSError:
            pass
        time.sleep(0.1)
    check(st is not None and len(st["objects"]) == len(truth), f"so vat {st and len(st['objects'])} != {len(truth)}")
    check(st["tray"] is not None and st["tray"]["type"] is None, "chua day khay ma khay da co kieu")
    for tr in truth:
        o = min(st["objects"], key=lambda o: math.hypot(o["cx"] - tr["center"][0], o["cy"] - tr["center"][1]))
        check(o["shape"] == tr["shape"], f"{tr['shape']} nhan thanh {o['shape']}")
    print(f"thay {len(st['objects'])} vat va khay, nhan hinh dung")

    st = get("/api/freeze?on=1")
    check(st["frozen"], "khong dung hinh duoc")
    t0 = truth[0]
    r = get(f"/api/pick?x={t0['center'][0]:.1f}&y={t0['center'][1]:.1f}")
    check(r["ok"] and r["shape"] == t0["shape"], f"bam vao vat: {r}")
    r = get("/api/pick?x=200&y=150")
    check(not r["ok"] and r["msg"] == "Không có vật ở chỗ bấm", f"bam ra giay trang: {r}")
    tc = info["center"]
    r = get(f"/api/pick?x={tc[0]:.1f}&y={tc[1]:.1f}")
    check(not r["ok"] and r.get("tray"), f"bam vao khay: {r}")

    for tr in truth:
        r = post("/api/label", {"x": tr["center"][0], "y": tr["center"][1], "shape": tr["shape"]})
        check(r["ok"], f"gan nhan {tr['shape']}: {r['msg']}")
    r = post("/api/label", {"x": truth[0]["center"][0], "y": truth[0]["center"][1], "shape": truth[0]["shape"]})
    check(r["state"]["counts"][truth[0]["shape"]] == 1, "gan lai cung vat bi tinh 2 lan")
    r = post("/api/label", {"x": 5, "y": 5, "shape": "cau"})
    check(not r["ok"], "gan nhan cho cho trong van nhan")
    r = post("/api/label", {"x": 1, "y": 1, "shape": "hinh_la"})
    check(not r["ok"] and r["msg"] == "Tên hình không đúng", "ten hinh la van nhan")
    cx, cy = 300, 200
    sq = [[cx - 20, cy - 20], [cx + 20, cy - 20], [cx + 20, cy + 20], [cx - 20, cy + 20]]
    r = post("/api/label", {"poly": sq, "shape": "tru_vuong"})
    check(r["ok"], f"gan nhan bang vien ve tay: {r['msg']}")
    r = post("/api/label", {"poly": [[1, 1], [2, 2]], "shape": "tru_vuong"})
    check(not r["ok"], "vien 2 diem van nhan")
    counts = r["state"]["counts"]
    check(sum(v for k, v in counts.items() if k != "images") == len(truth) + 1, f"so mau {counts}")
    r = post("/api/undo", {})
    check(r["ok"] and sum(v for k, v in r["state"]["counts"].items() if k != "images") == len(truth), "hoan tac sai")
    r = post("/api/label", {"x": truth[1]["center"][0], "y": truth[1]["center"][1], "shape": "none"})
    check(r["ok"] and r["state"]["counts"][truth[1]["shape"]] == 0, f"xoa nhan (khong phai vat): {r['msg']}")
    r = post("/api/label", {"x": truth[1]["center"][0], "y": truth[1]["center"][1], "shape": truth[1]["shape"]})
    check(r["ok"], "gan lai sau khi xoa")
    chk = get("/api/check")
    check(chk["total"] == len(truth) and chk["correct"] == len(truth), f"kiem tra mau: {chk}")
    print(f"gan nhan {chk['total']} mau, kiem tra dung {chk['correct']}/{chk['total']}")

    for shape, (x, y) in info["slots"].items():
        r = post("/api/tray/slot", {"type": "khit", "x": x, "y": y, "shape": shape})
        check(r["ok"], f"day o {shape}: {r['msg']}")
    r = post("/api/tray/slot", {"type": "khit", "x": 1200, "y": 100, "shape": "cau"})
    check(not r["ok"] and r["msg"] == "Điểm bấm nằm ngoài khay", f"day o ngoai khay: {r}")
    r = post("/api/tray/slot", {"type": "la", "x": 1, "y": 1, "shape": "cau"})
    check(not r["ok"], "kieu khay la van nhan")
    time.sleep(0.4)
    st = get("/api/state")
    check(st["trays"].get("khit") == sorted(info["slots"]), f"so do khay: {st['trays']}")
    check(st["tray"]["type"] == "khit", "khong nhan ra khay khit sau khi day")
    worst = max(math.hypot(st["tray"]["slots"][k][0] - p[0], st["tray"]["slots"][k][1] - p[1])
                for k, p in info["slots"].items())
    check(worst < 2.0, f"o khay lech {worst:.1f} px")
    print(f"day 5 o khay khit, o lech toi da {worst:.1f} px")

    st = get("/api/freeze?on=0")
    check(not st["frozen"], "khong chay tiep duoc")
    r = post("/api/label_all", {})
    check(r["ok"] and f"{len(truth)} vật" in r["msg"], f"luu ca anh: {r['msg']}")
    check(r["state"]["counts"]["images"] == 2, f"so anh sau khi luu ca anh: {r['state']['counts']['images']}")
    print(f"luu ca anh: {r['msg']}")
    st = get("/api/set?tray_type=rong&thr=0.55")
    check(st["tray_type"] == "rong" and st["thr"] == 0.55, "doi cai dat khong an")
    req = urllib.request.Request(BASE + "/api/label", b"{khong phai json", {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        check(json.loads(resp.read())["ok"] is False, "du lieu hong van nhan")
    with urllib.request.urlopen(BASE + "/frame.jpg", timeout=10) as resp:
        check(resp.headers["Content-Type"] == "image/jpeg" and len(resp.read()) > 10000, "khong lay duoc khung anh")
finally:
    proc.terminate()
    proc.wait(5)

imgs = list((data / "images").glob("*.jpg"))
labels = list((data / "labels").glob("*.txt"))
check(len(imgs) == 2 and len(labels) == 2, f"file anh {len(imgs)}, nhan {len(labels)}")
labels = sorted(labels, key=lambda p: p.stat().st_mtime)
if labels:
    lines = [l.split() for l in labels[0].read_text().splitlines() if l.strip()]
    check(len(lines) == len(truth), f"so dong nhan YOLO-seg {len(lines)} != {len(truth)}")
    check(all(len(l) >= 7 and len(l) % 2 == 1 and l[0] in "01234" for l in lines), "dong nhan khong dung dang: lop + da giac")
    check(all(0 <= float(v) <= 1 for l in lines for v in l[1:]), "toa do YOLO-seg ngoai 0..1")
    check((data / "classes.txt").read_text().split() == ["tru_tron", "tru_vuong", "luc_giac", "tam_giac", "cau"],
          "classes.txt sai")
check(json.loads((data / "trays.json").read_text())["khit"]["slots"].keys() == info["slots"].keys(), "trays.json sai")
cfg_after = (ROOT / "vision" / "config.json").read_bytes() if (ROOT / "vision" / "config.json").exists() else None
check(cfg_before == cfg_after, "chay bang anh tinh ma van ghi config.json")
err = proc.stderr.read().decode(errors="replace")
check("Traceback" not in err, "app bao loi:\n" + err[-1500:])

big = cv2.resize(img, None, fx=2.5, fy=2.5, interpolation=cv2.INTER_CUBIC)
cv2.imwrite(str(tmp / "big.png"), big)
port = free_port()
BASE = f"http://127.0.0.1:{port}"
proc = subprocess.Popen([sys.executable, str(ROOT / "vision" / "app.py"), "--image", str(tmp / "big.png"),
                         "--data", str(tmp / "data2"), "--config", str(tmp / "config2.json"), "--port", str(port)],
                        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
try:
    st = None
    for _ in range(100):
        try:
            st = get("/api/state")
            if st["objects"]:
                break
        except OSError:
            pass
        time.sleep(0.1)
    check(st is not None and st["size"] == [1920, 1080], f"anh lon khong thu ve 1920x1080: {st and st['size']}")
    check(st is not None and len(st["objects"]) == len(truth), f"anh lon: thay {st and len(st['objects'])} vat")
    print(f"anh {big.shape[1]}x{big.shape[0]} thu ve {st['size'][0]}x{st['size'][1]}, thay {len(st['objects'])} vat")
finally:
    proc.terminate()
    proc.wait(5)
img3, truth3, _ = synth.scene(41, tone=0.62, shadow=0.72)
empty3, _, _ = synth.scene(41, shapes=[])
cv2.imwrite(str(tmp / "s3.png"), img3)
cv2.imwrite(str(tmp / "bg3.png"), empty3)
port = free_port()
BASE = f"http://127.0.0.1:{port}"
proc = subprocess.Popen([sys.executable, str(ROOT / "vision" / "app.py"), "--image", str(tmp / "s3.png"),
                         "--bg", str(tmp / "bg3.png"), "--data", str(tmp / "data3"),
                         "--config", str(tmp / "config3.json"), "--port", str(port)],
                        stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
try:
    st = None
    for _ in range(100):
        try:
            st = get("/api/state")
            if st["objects"]:
                break
        except OSError:
            pass
        time.sleep(0.1)
    check(st is not None and st["seg_mode"] == "bg" and st["bg"]["ready"], f"che do tru nen: {st and st['seg_mode']}")
    check(st is not None and len(st["objects"]) == len(truth3), f"tru nen: thay {st and len(st['objects'])} vat, can {len(truth3)}")
    right = 0
    for tr in truth3:
        o = min(st["objects"], key=lambda o: math.hypot(o["cx"] - tr["center"][0], o["cy"] - tr["center"][1]))
        right += o["shape"] == tr["shape"]
    check(right == len(truth3), f"tru nen: nhan dung {right}/{len(truth3)}")
    print(f"tru nen (vat xam co bong, anh nen rieng): thay {len(st['objects'])} vat, dung {right}/{len(truth3)}")
    for _ in range(40):
        get("/api/relearn")
    st = None
    for _ in range(40):
        st = get("/api/state")
        if st["bg"]["ready"] and st["objects"]:
            break
        time.sleep(0.05)
    check(st["bg"]["ready"] and len(st["objects"]) == len(truth3), f"sau 40 lan hoc lai nen: san sang={st['bg']['ready']}, {len(st['objects'])} vat")
    check(st["status"] == "OK", f"app bao loi sau khi hoc lai nen: {st['status']}")
    print(f"bam Nhan dien lai nen 40 lan lien tuc: app van chay, thay {len(st['objects'])} vat")
    r = post("/api/tray/slot", {"type": "rong", "x": 200, "y": 600, "shape": "cau"})
    check(r["ok"] and "cố định" in r["msg"], f"day o co dinh khi khong thay khay: {r['msg']}")
    st = r["state"]
    check(st["tray"] is not None and st["tray"]["fixed"] and st["tray"]["slots"].get("cau") == [200.0, 600.0], f"khay co dinh trong trang thai: {st['tray']}")
    check(st["trays"].get("rong") == ["cau"], f"danh sach o khay rong: {st['trays']}")
    print("tru nen, khay nam trong nen: day o theo vi tri co dinh, hien dung tren trang thai")
    st = get("/api/set?seg_mode=dark&bg_thr=12&shadow=0.65")
    check(st["seg_mode"] == "dark" and st["bg_thr"] == 12 and st["shadow"] == 0.65, f"doi che do: {st['seg_mode']}")
    st = get("/api/set?seg_mode=la&bg_thr=999")
    check(st["seg_mode"] == "dark" and st["bg_thr"] == 60, "gia tri sai phai bi bo qua / kep")
finally:
    proc.terminate()
    proc.wait(5)
err = proc.stderr.read().decode(errors="replace")
check("Traceback" not in err, "app bao loi (tru nen):\n" + err[-1500:])
print("\nKET QUA:", f"{fail} LOI" if fail else "TAT CA DAT")
sys.exit(1 if fail else 0)
