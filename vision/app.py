import argparse
import json
import math
import pathlib
import subprocess
import threading
import traceback
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import cv2
import numpy as np

from aim import AXIS_Z, Turner, click_goal, pick_goal, place_goal, us_deg
from dataset import Dataset
from draw import draw_aim, draw_plan, render, semantic
from denoise import Denoise, LEVELS as DENOISE_LEVELS
from markers import Markers, camera_shift, move_marks, draw as draw_markers, drop as drop_markers, inside as in_region
from basectl import BaseFollow, base_angle, draw_base
from bg import Background, arm_mask
from blocks import Finder
from camera import Camera
from decide import Decider, tray_gap
from seg import find_objects
from shapes import NAMES, SHAPES, add_faces, classify, face_rescue, split_from_samples
from track import Tracker
from slots import TrayLearner, TrayWatch, foreground_trays, in_trays, not_tray, occupancy, remember_fits, slot_objects, trust_slot_shapes
from tray import TRAY_TYPES, Trays, orient, split_tray, tray_pose
from trayfit import TrayEye

HERE = pathlib.Path(__file__).resolve().parent
CFG_PATH = HERE / "config.json"
PAGE_PATH = HERE / "web.html"
MODEL_PATH = HERE / "models" / "shapes-seg.pt"
BG_CACHE = HERE / "data" / "bg_cache.npz"
TRAY_PINS = HERE / "data" / "tray_pins.npz"
DEFAULT_CFG = {"camera": 0, "width": 1920, "height": 1080, "thr": 0.8, "min_area": 400, "tray_min_area": 15000,
               "sphere_min_px": 70, "tray_type": "auto", "seg_mode": "bg", "bg_thr": 10.0, "shadow": 0.7, "bg_adapt": True,
               "yolo_conf": 0.5, "exposure": 0, "denoise": 0, "bright_only": False, "ignore_arm": False,
               "base_axis": None, "base_ref": None, "base_follow": False, "base_flip": False, "aim": None}
UVC_TOOL = HERE / "tools" / "uvc_ctl"
EXPOSURES = (0, 5000, 10000, 20000, 30000)
MAX_CAMS = 5
PROBE_WAIT_S = 2.0
PICK_TOL = 6.0
MOVED_FRAMES = 10
REF_W = 1280
REUSE_PX = 0.8
REUSE_AREA = 0.02
COVER_FRAC = 0.3
SEG_MODES = ("model", "bg", "dark", "yolo")
NO_MARKS = "Chưa thấy đủ 4 mã trên bàn"


def load_cfg(path):
    cfg = dict(DEFAULT_CFG)
    if path.exists():
        try:
            cfg.update(json.loads(path.read_text(encoding="utf-8")))
        except ValueError:
            pass
    return cfg


def save_cfg(path, cfg):
    path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


def set_exposure(us):
    if not UVC_TOOL.exists():
        return "chưa build vision/tools/uvc_ctl"
    args = ["ae_mode", "8"] if not us else ["ae_mode", "1", "exposure", str(int(us))]
    try:
        r = subprocess.run([str(UVC_TOOL), *args], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError) as e:
        return str(e)
    return None if r.returncode == 0 else (r.stdout.strip().splitlines() or ["lỗi"])[-1]


def camera_names():
    try:
        out = subprocess.run(["system_profiler", "SPCameraDataType", "-json"],
                             capture_output=True, text=True, timeout=15).stdout
        return [c.get("_name", "?") for c in json.loads(out).get("SPCameraDataType", [])]
    except (OSError, ValueError, subprocess.SubprocessError):
        return []


def reuse_fits(objs, prev):
    for o in objs:
        for p in prev:
            if abs(o["cx"] - p["cx"]) < REUSE_PX and abs(o["cy"] - p["cy"]) < REUSE_PX \
                    and abs(o["area"] - p["area"]) < REUSE_AREA * p["area"] and p.get("_fits"):
                o["_fits"] = p["_fits"]
                break


def fit_width(img, w):
    if img.shape[1] <= w:
        return img
    h = int(round(img.shape[0] * w / img.shape[1]))
    return cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)


def blank(text, w=1280, h=720):
    img = np.full((h, w, 3), 40, np.uint8)
    cv2.putText(img, text, (40, h // 2), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (200, 200, 200), 2, cv2.LINE_AA)
    return img


def poly_object(points):
    hull = cv2.convexHull(np.array(points, np.float32).reshape(-1, 2))
    m = cv2.moments(hull)
    if len(hull) < 3 or m["m00"] <= 0:
        return None
    x, y, bw, bh = cv2.boundingRect(np.round(hull).astype(np.int32))
    (_, _), (rw, rh), ang = cv2.minAreaRect(hull)
    return {"hull": hull, "cx": m["m10"] / m["m00"], "cy": m["m01"] / m["m00"], "area": m["m00"],
            "angle": ang, "size": max(rw, rh), "box": (x, y, bw, bh)}


class Source:
    def __init__(self, image=None):
        self.image = image
        self.cap = None

    def open(self, index, w, h):
        self.close()
        if self.image is not None:
            return True
        cap = cv2.VideoCapture(index, cv2.CAP_AVFOUNDATION)
        if not cap.isOpened():
            cap.release()
            return False
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
        self.cap = cap
        return True

    def read(self):
        if self.image is not None:
            time.sleep(1 / 15)
            return True, self.image.copy()
        if self.cap is None:
            return False, None
        return self.cap.read()

    def close(self):
        if self.cap is not None:
            self.cap.release()
            self.cap = None


class Engine:
    def __init__(self, cfg, data_dir, image=None, cfg_path=CFG_PATH, bg_image=None, model_path=MODEL_PATH):
        self.cfg = cfg
        self.markers = Markers()
        self.denoise = Denoise()
        self.exp_err = None
        self.bg_marks = None
        self.aligned = 0
        self.bg_saved = False
        self.tray_watch = TrayWatch(path=None if image is not None else TRAY_PINS)
        self.tray_learn = TrayLearner()
        self.base = BaseFollow()
        self.turner = Turner(self.base, cfg["aim"])
        self.cam = Camera()
        self.finder = Finder()
        self.tray_eye = TrayEye()
        self.decider = Decider()
        self.decision = None
        if cfg["seg_mode"] == "model":
            cfg["base_follow"] = False
        self.found_trays = []
        self.model_path = model_path
        self.yolo = None
        self.yolo_err = None
        self.yolo_loading = False
        self.cfg_path = cfg_path
        self.src = Source(image)
        self.fake = image is not None
        self.bg = Background()
        self.tracker = Tracker()
        self.prev_raw = []
        self.track_mode = None
        self.moved_n = 0
        self.relearn_req = False
        self.error = None
        self.bg_image = bg_image
        if bg_image is not None:
            self.bg.set_image(bg_image)
        self.data = Dataset(data_dir)
        self.trays = Trays(data_dir / "trays.json")
        self.split_px = split_from_samples(self.data.samples)
        self.cond = threading.Condition()
        self.lock = threading.Lock()
        self.jpeg = None
        self.seq = 0
        self.snap = {"frame": None, "objs": [], "tray": None, "tray_obj": None, "id": None}
        self.fps = 0.0
        self.status = "Đang mở camera..."
        self.view = "image"
        self.frame_size = (0, 0)
        self.want = cfg["camera"]
        self.cur = None
        self.cams = []
        self.names = []
        self.frozen = None
        self.frozen_id = None

    def publish(self, img):
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if not ok:
            return
        with self.cond:
            self.jpeg = buf.tobytes()
            self.seq += 1
            self.cond.notify_all()

    def mode(self):
        m = self.cfg["seg_mode"]
        if m == "bg" and self.fake and self.bg_image is None:
            return "dark"
        return m

    def load_yolo(self):
        try:
            from yolo_seg import YoloSeg
            self.yolo = YoloSeg(self.model_path)
            self.yolo_err = None
        except Exception as e:
            self.yolo_err = f"Không tải được model: {e}"
        self.yolo_loading = False

    def ensure_yolo(self):
        if self.yolo is not None or self.yolo_loading:
            return self.yolo
        if not self.model_path.exists():
            self.yolo_err = "Chưa có model. Lưu ảnh có nhãn rồi chạy vision/train_yolo.py để huấn luyện."
            return None
        if self.yolo_err is None:
            self.yolo_loading = True
            threading.Thread(target=self.load_yolo, daemon=True).start()
        return None

    def learning(self):
        return self.mode() == "bg" and not self.bg.ready

    def request_relearn(self):
        self.relearn_req = True

    def safe_step(self, frame, frame_id):
        if self.relearn_req:
            self.relearn_req = False
            self.relearn()
        try:
            self.step(frame, frame_id)
            self.error = None
        except Exception as e:
            self.error = f"Lỗi xử lý ảnh: {type(e).__name__}: {e}"
            traceback.print_exc()
            time.sleep(0.2)

    def bg_meta(self):
        return {"camera": self.cur, "w": self.cfg["width"], "h": self.cfg["height"],
                "exposure": self.cfg["exposure"], "denoise": self.cfg["denoise"]}

    def relearn(self, load=False):
        self.bg_marks = None
        self.bg_saved = False
        self.moved_n = 0
        self.tracker.reset()
        self.bg.reset()
        self.reset_model()
        if self.bg_image is not None:
            self.bg.set_image(self.bg_image)
        elif load and not self.fake:
            extra = self.bg.load(BG_CACHE, self.bg_meta())
            if extra is not None:
                self.bg_saved = True
                self.bg_marks = {int(k): np.float32(v) for k, v in extra.get("marks", {}).items()} or None

    def reset_model(self):
        self.finder.reset()
        self.tray_eye.reset()
        self.decider.reset()
        self.decision = None
        self.turner.reset()

    def step_model(self, frame, frame_id, found, roi):
        live = frame_id is None
        now = time.monotonic()
        h, w = frame.shape[:2]
        if self.track_mode != "model":
            self.track_mode = "model"
            self.tracker.reset()
            self.reset_model()
        self.cam.update(found, cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
        quads = [m["pts"] for m in found]
        objs, trays, mask, blind = [], [], np.zeros((h, w), np.uint8), None
        if roi is None or not self.cam.ready:
            blind = NO_MARKS
        else:
            shot = self.finder.look(frame, roi, quads)
            trays = self.tray_eye.update(self.cam, shot, now)
            objs, mask = self.finder.detect(frame, self.cam, roi, quads, [t["hull"] for t in trays], shot)
            if live:
                busy = cv2.resize(((shot.white > 0) | shot.arm).astype(np.uint8), (w, h), interpolation=cv2.INTER_NEAREST)
                objs = self.tracker.update(objs, covered=self.covered(frame, busy, not shot.light))
            for o in objs:
                o["in_tray"], o["slot"] = next((k for k, t in enumerate(trays) if o.get("mx") is not None
                                                and tray_gap(t, o["mx"], o["my"]) < 0), None), None
        if live:
            self.decision = self.decider.update(objs, trays, self.cfg["tray_type"], now, blind, self.turner.why_not)
            if not self.fake and self.cfg["base_follow"]:
                self.turner.follow(self.decision)
        self.found_trays = trays
        with self.lock:
            if self.frozen_id != frame_id:
                return
            self.snap = {"frame": frame, "objs": objs, "tray": None, "tray_obj": None, "id": frame_id, "trays": trays}
            marks = self.data.marks(frame_id) if frame_id else []
        base = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR) if self.view == "mask" else \
            semantic(frame, objs, mask) if self.view == "seg" else frame
        out = render(base, objs, None, marks, trays)
        draw_aim(out, self.cam, self.turner)
        draw_markers(out, found)
        if roi is not None:
            cv2.polylines(out, [np.round(roi).astype(np.int32)], True, (0, 165, 255), 2, cv2.LINE_AA)
        draw_plan(out, self.decision, trays)
        self.publish(out)

    def analyse(self, frame, learn=True, roi=None):
        k = frame.shape[1] / REF_W
        if self.mode() == "yolo":
            y = self.ensure_yolo()
            if y is None:
                return [], None, None, np.zeros(frame.shape[:2], np.uint8)
            objs, mask = y.detect(frame, self.cfg["yolo_conf"], min_area=self.cfg["min_area"] * k * k)
            return objs, self.trays.locate_fixed(self.cfg["tray_type"]), None, mask
        if self.mode() == "bg":
            self.bg.bright = bool(self.cfg["bright_only"])
            self.bg.ignore_arm = bool(self.cfg["ignore_arm"])
            if learn:
                self.bg.feed(frame)
            if not self.bg.ready:
                return [], None, None, np.zeros(frame.shape[:2], np.uint8)
            objs, mask = self.bg.detect(frame, self.cfg["bg_thr"], self.cfg["shadow"], self.cfg["min_area"] * k * k,
                                        learn and self.cfg["bg_adapt"], roi=roi)
            if learn:
                self.moved_n = self.moved_n + 1 if self.bg.moved else 0
        else:
            objs, mask = find_objects(frame, self.cfg["thr"], self.cfg["min_area"] * k * k)
        objs = in_region(objs, roi)
        marks = self.marks()
        mark_ids = {m["id"]: m["pts"] for m in self.markers.found if not m["held"]}
        self.found_trays = self.tray_watch.update(frame, roi, self.cfg["tray_min_area"] * k * k, marks=marks,
                                                  mark_ids=mark_ids)
        if learn and self.mode() == "bg" and self.tray_learn.update(frame, self.bg, self.found_trays, roi,
                                                                    self.cfg["tray_min_area"] * k * k,
                                                                    watch=self.tray_watch, marks=marks):
            self.bg_saved = False
        if self.mode() == "bg":
            foreground_trays(self.found_trays, mask)
        objs = not_tray(objs, self.found_trays)
        objs = slot_objects(objs, self.found_trays)
        tray_obj, objs = split_tray(objs, self.cfg["tray_min_area"] * k * k)
        reuse_fits(objs, self.prev_raw)
        classify(objs, self.cfg["sphere_min_px"] * k, self.split_px and self.split_px * k, frame)
        face_rescue(objs, frame)
        remember_fits(objs, self.found_trays)
        trust_slot_shapes(objs)
        if learn:
            self.prev_raw = objs
        tray = self.trays.locate(tray_obj["hull"], self.cfg["tray_type"]) if tray_obj else \
            self.trays.locate_fixed(self.cfg["tray_type"])
        if self.found_trays and (tray is None or not tray["slots"]):
            tray = self.found_trays[0]
        return objs, tray, tray_obj, mask

    def marks(self):
        quads = [m["pts"] for m in self.markers.found]
        return quads + list((self.bg_marks or {}).values())

    def confirm_trays(self):
        self.tray_watch.confirm()
        return {"ok": True, "msg": "Đã ghi nhận: các khay đang thấy là khay rỗng. Giữ khay yên 3 giây để học vào nền."}

    def aim_cmd(self, q):
        act, t, d = q.get("act"), self.turner, self.decision
        if act in ("axis", "go", "nudge"):
            try:
                x, y, us = (float(q.get(k, 0)) for k in ("x", "y", "us"))
            except ValueError:
                x = y = us = math.nan
            if not math.isfinite(x + y + us):
                return False, "Số gửi lên không đúng"
        if act in ("axis", "go") and not self.cam.ready:
            return False, NO_MARKS
        if act == "axis":
            t.aim.axis = [round(float(v), 1) for v in self.cam.table(self.cam.lift([[x, y]], AXIS_Z))[0]]
            t.aim.fit()
            return True, "Đã đặt tâm trục đế"
        if act == "go":
            with self.lock:
                snap = self.snap
            return t.go(click_goal(self.cam, snap["objs"], snap.get("trays", []), x, y))
        if act == "pick":
            if not (d and d["pick"]):
                return False, "Chưa có vật nào để quay tới"
            t.plan = d
            return t.go(pick_goal(d))
        if act == "place":
            plan = t.plan or d
            if not (plan and plan["place"]):
                return False, "Chưa có ô nào để quay tới"
            self.cfg["base_follow"] = False
            return t.go(place_goal(plan, self.found_trays))
        if act == "nudge":
            if not self.base.nudge(us):
                return False, f"Không quay được đế: {self.base.err}"
            return True, f"Đế ở {self.base.us:.0f} µs ({us_deg(self.base.us):.1f}°)"
        if act == "save":
            if not t.aim.axis:
                return False, "Làm bước 1 trước: bấm tâm trục đế"
            if t.goal is None and d and d["pick"]:
                t.goal = pick_goal(d)
            if t.goal is None:
                return False, "Chưa có vật nào để lưu điểm"
            return t.save()
        if act == "drop":
            return t.aim.drop(q.get("n", ""))
        if act == "clear":
            t.aim.rows = []
            t.aim.fit()
            return True, "Đã xoá hết điểm đã lưu"
        if act == "follow":
            self.cfg["base_follow"] = False
            if q.get("on") != "1":
                return True, "Đã tắt tự quay"
            if t.aim.model is None:
                return False, "Đế chưa hiệu chỉnh, làm bước 1 và 2 trước"
            if self.base.where() is None:
                return False, f"Chưa nối được ESP32: {self.base.err}"
            t.reset()
            self.cfg["base_follow"] = True
            return True, "Đã bật tự quay tới vật"
        return False, "Lệnh đế không hợp lệ"

    def base_cmd(self, q):
        if self.mode() == "model":
            ok, msg = self.aim_cmd(q)
            self.cfg["aim"] = self.turner.aim.dump()
            if not self.fake:
                save_cfg(self.cfg_path, self.cfg)
            return {"ok": ok, "msg": msg, "state": self.state()}
        act = q.get("act")
        try:
            x, y = float(q.get("x", "nan")), float(q.get("y", "nan"))
        except ValueError:
            x = y = float("nan")
        ok, msg = True, ""
        if act == "axis":
            self.cfg["base_axis"] = [round(x, 1), round(y, 1)]
            msg = "Đã đặt tâm trục đế. Bước 2: bấm một điểm trên cánh tay (xa trục một chút)."
        elif act == "dir":
            if not self.cfg.get("base_axis"):
                ok, msg = False, "Bấm tâm trục đế trước"
            else:
                a = self.base.current()
                if a is None:
                    ok, msg = False, f"Không đọc được góc đế từ ESP32: {self.base.err}"
                else:
                    self.cfg["base_ref"] = {"x": round(x, 1), "y": round(y, 1), "angle": a}
                    msg = f"Đã đặt hướng cánh tay ứng với góc đế {a}°. Bấm vào ảnh để thử quay, hoặc bật Theo vật."
        elif act == "go":
            ang = base_angle(self.cfg, x, y)
            if ang is None:
                ok, msg = False, "Chưa hiệu chỉnh đế (bước 1 và 2)"
            else:
                ok = self.base.move(ang)
                msg = f"Quay đế tới {min(max(ang, self.base.lim[0]), self.base.lim[1]):.0f}°" if ok else \
                    f"Không gửi được lệnh: {self.base.err}"
        elif act == "follow":
            self.cfg["base_follow"] = q.get("on") == "1"
            if self.cfg["base_follow"] and self.base.current() is None:
                ok, msg = False, f"Chưa nối được ESP32: {self.base.err}"
        elif act == "flip":
            self.cfg["base_flip"] = q.get("on") == "1"
        elif act == "target":
            try:
                self.base.target = int(q["id"]) if q.get("id") not in (None, "", "0") else None
            except ValueError:
                self.base.target = None
        else:
            ok, msg = False, "Lệnh đế không hợp lệ"
        if not self.fake:
            save_cfg(self.cfg_path, self.cfg)
        return {"ok": ok, "msg": msg, "state": self.state()}

    def covered(self, frame, mask, hue=True):
        def test(o):
            x, y = o.get("fx", o["cx"]), o.get("fy", o["cy"])
            r = max(6, int(0.35 * o.get("size", 40.0)))
            h, w = frame.shape[:2]
            x0, y0, x1, y1 = max(0, int(x) - r), max(0, int(y) - r), min(w, int(x) + r), min(h, int(y) + r)
            if x1 <= x0 or y1 <= y0:
                return False
            hit = arm_mask(frame[y0:y1, x0:x1]) if hue else np.zeros((y1 - y0, x1 - x0), bool)
            if mask is not None and mask.shape[:2] == frame.shape[:2]:
                hit = hit | (mask[y0:y1, x0:x1] > 0)
            return float(hit.mean()) > COVER_FRAC
        return test

    def step(self, frame, frame_id):
        found = self.markers.detect(frame)
        roi = self.markers.region()
        if self.mode() == "model":
            self.step_model(frame, frame_id, found, roi)
            return
        self.bg.use_match = roi is None
        if frame_id is None and self.bg.ready and self.bg_marks:
            H = camera_shift(self.bg_marks, {m["id"]: m["pts"] for m in found if not m["held"]})
            if H is not None:
                self.bg.warp(H)
                self.bg_marks = move_marks(self.bg_marks, H)
                self.aligned += 1
        objs, tray, tray_obj, mask = self.analyse(frame, frame_id is None, roi)
        if self.bg.ready and self.bg_marks is None:
            self.bg_marks = {m["id"]: m["pts"] for m in found if not m["held"]}
        if self.bg.ready and not self.bg_saved and not self.fake and self.bg_image is None and self.mode() == "bg":
            self.bg_saved = True
            try:
                BG_CACHE.parent.mkdir(parents=True, exist_ok=True)
                self.bg.save(BG_CACHE, self.bg_meta(), {"marks": {str(k): np.asarray(v).tolist()
                                                                  for k, v in (self.bg_marks or {}).items()}})
            except OSError:
                pass
        objs = drop_markers(objs, [m["pts"] for m in found] + list((self.bg_marks or {}).values()))
        if self.track_mode != self.mode():
            self.track_mode = self.mode()
            self.tracker.reset()
        if frame_id is None:
            moving = {id(t["item"]) for t in self.found_trays if t.get("moving") and t.get("item") is not None}
            if moving:
                self.tracker.tracks = [t for t in self.tracker.tracks if t.obj.get("tray_key") not in moving]
            objs = self.tracker.update(objs, covered=self.covered(frame, mask))
        add_faces(objs, frame)
        tlist = self.found_trays or [t for t in [tray] if t is not None and t.get("hull") is not None]
        in_trays(objs, tlist)
        occupancy(objs, tlist)
        if frame_id is None and not self.fake:
            self.base.step(objs, self.cfg)
        with self.lock:
            if self.frozen_id != frame_id:
                return
            self.snap = {"frame": frame, "objs": objs, "tray": tray, "tray_obj": tray_obj, "id": frame_id,
                         "trays": self.found_trays}
            marks = self.data.marks(frame_id) if frame_id else []
        if self.view == "mask":
            base = cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)
        elif self.view == "seg":
            base = semantic(frame, objs, mask)
        else:
            base = frame
        out = render(base, objs, tray, marks, self.found_trays)
        draw_base(out, self.cfg, self.base, objs)
        draw_markers(out, found)
        if roi is not None:
            cv2.polylines(out, [np.round(roi).astype(np.int32)], True, (0, 165, 255), 2, cv2.LINE_AA)
        self.publish(out)

    def run(self):
        fails = 0
        t0, n = time.time(), 0
        while True:
            if self.want != self.cur:
                self.cur = self.want
                if not self.src.open(self.cur, self.cfg["width"], self.cfg["height"]):
                    self.status = f"Không mở được camera {self.cur}. Kiểm tra quyền camera hoặc chọn camera khác."
                    with self.lock:
                        self.snap = {"frame": None, "objs": [], "tray": None, "tray_obj": None, "id": None}
                    self.publish(blank(f"Khong mo duoc camera {self.cur}"))
                    time.sleep(1.0)
                    self.cur = None
                    continue
                self.status = "OK"
                if not self.fake:
                    self.exp_err = set_exposure(self.cfg["exposure"])
                self.relearn(load=True)
                fails = 0
            ok, frame = self.src.read()
            frozen = self.frozen
            if frozen is not None:
                self.safe_step(frozen, self.frozen_id)
                time.sleep(0.1)
                continue
            if not ok or frame is None:
                fails += 1
                if fails > 30:
                    self.status = f"Mất hình từ camera {self.cur}, đang mở lại..."
                    self.publish(blank("Mat hinh tu camera"))
                    self.cur = None
                time.sleep(0.03)
                continue
            fails = 0
            self.frame_size = (frame.shape[1], frame.shape[0])
            frame = self.denoise.apply(frame, self.cfg["denoise"])
            self.safe_step(frame, None)
            n += 1
            if time.time() - t0 >= 1.0:
                self.fps = n / (time.time() - t0)
                t0, n = time.time(), 0

    def freeze(self, on):
        with self.lock:
            if on and self.snap["frame"] is not None:
                self.frozen_id = time.strftime("%Y%m%d_%H%M%S")
                self.frozen = self.snap["frame"]
                self.snap = dict(self.snap, id=self.frozen_id)
            elif not on:
                self.frozen = None
                self.frozen_id = None
                self.snap = dict(self.snap, id=None)

    def pick(self, x, y, snap=None):
        if snap is None:
            with self.lock:
                snap = self.snap
        hits = []
        for i, o in enumerate(snap["objs"]):
            d = cv2.pointPolygonTest(o["hull"].astype(np.float32), (float(x), float(y)), True)
            if d >= -PICK_TOL:
                hits.append((o["area"], i, o))
        if hits:
            _, i, o = min(hits, key=lambda h: h[0])
            return {"ok": True, "index": i, "id": o.get("id", i + 1), "shape": o.get("shape")}
        t = snap["tray_obj"]
        if t is not None and cv2.pointPolygonTest(t["hull"].astype(np.float32), (float(x), float(y)), False) >= 0:
            return {"ok": False, "tray": True, "msg": "Đây là khay"}
        return {"ok": False, "msg": "Không có vật ở chỗ bấm"}

    def new_id(self):
        return time.strftime("%Y%m%d_%H%M%S") + f"_{int(time.time() * 1000) % 1000:03d}"

    def label_all(self):
        with self.lock:
            snap = self.snap
        if snap["frame"] is None:
            return {"ok": False, "msg": "Chưa có hình từ camera"}
        kept, unknown = self.data.add_frame(snap["frame"], snap["id"] or self.new_id(), snap["objs"])
        self.split_px = split_from_samples(self.data.samples)
        msg = f"Đã lưu ảnh với {kept} vật"
        if unknown:
            msg += f", bỏ qua {unknown} vật chưa rõ (bấm vào vật để gán tên)"
        elif not kept:
            msg = "Đã lưu ảnh nền trống (không có vật)"
        return {"ok": True, "msg": msg}

    def label(self, body):
        shape = body.get("shape")
        if shape not in SHAPES and shape != "none":
            return {"ok": False, "msg": "Tên hình không đúng"}
        with self.lock:
            snap = self.snap
        if snap["frame"] is None:
            return {"ok": False, "msg": "Chưa có hình từ camera"}
        if shape == "none":
            if not snap["id"]:
                return {"ok": False, "msg": "Dừng hình trước khi xoá nhãn"}
            n = self.data.remove_at(snap["id"], float(body.get("x", -1)), float(body.get("y", -1)))
            self.split_px = split_from_samples(self.data.samples)
            return {"ok": n > 0, "msg": f"Đã xoá {n} nhãn ở chỗ bấm" if n else "Chỗ bấm chưa có nhãn nào"}
        if body.get("poly"):
            obj = poly_object(body["poly"])
            if obj is None:
                return {"ok": False, "msg": "Viền vẽ chưa đủ 3 điểm"}
            k = snap["frame"].shape[1] / REF_W
            classify([obj], self.cfg["sphere_min_px"] * k, self.split_px and self.split_px * k)
        else:
            res = self.pick(float(body.get("x", -1)), float(body.get("y", -1)), snap)
            if not res["ok"]:
                return res
            obj = snap["objs"][res["index"]]
        frame_id = snap["id"] or self.new_id()
        self.data.add(snap["frame"], frame_id, obj, shape)
        self.split_px = split_from_samples(self.data.samples)
        return {"ok": True, "msg": f"Đã lưu mẫu: {NAMES[shape]}"}

    def undo(self):
        s = self.data.undo()
        self.split_px = split_from_samples(self.data.samples)
        if s is None:
            return {"ok": False, "msg": "Chưa có mẫu nào"}
        return {"ok": True, "msg": f"Đã xoá mẫu {NAMES[s['shape']]} vừa gán"}

    def tray_slot(self, body):
        shape, kind = body.get("shape"), body.get("type")
        if shape not in SHAPES:
            return {"ok": False, "msg": "Tên hình không đúng"}
        with self.lock:
            t = self.snap["tray_obj"]
        x, y = float(body.get("x", -1)), float(body.get("y", -1))
        if t is None:
            err = self.trays.teach_fixed(kind, x, y, shape)
            note = " (vị trí cố định trên ảnh)"
        else:
            err = self.trays.teach(kind, t["hull"], x, y, shape)
            note = ""
        if err:
            return {"ok": False, "msg": err}
        self.relocate()
        return {"ok": True, "msg": f"{TRAY_TYPES[kind]}: đã đặt ô {NAMES[shape]}{note}"}

    def relocate(self):
        with self.lock:
            t = self.snap["tray_obj"]
            tray = self.trays.locate(t["hull"], self.cfg["tray_type"]) if t is not None else \
                self.trays.locate_fixed(self.cfg["tray_type"])
            self.snap = dict(self.snap, tray=tray)

    def tray_clear(self, body):
        kind = body.get("type")
        if kind not in TRAY_TYPES:
            return {"ok": False, "msg": "Chưa chọn kiểu khay"}
        self.trays.clear(kind)
        self.relocate()
        return {"ok": True, "msg": f"Đã xoá sơ đồ {TRAY_TYPES[kind]}"}

    def check(self):
        return self.data.evaluate(self.cfg["sphere_min_px"], self.split_px)

    def probe(self):
        found = []
        t = time.time()
        while self.seq == 0 and time.time() - t < 5:
            time.sleep(0.1)
        if self.fake:
            found = [{"index": 0, "w": self.frame_size[0], "h": self.frame_size[1]}]
        else:
            for i in range(MAX_CAMS):
                if i == self.cur:
                    found.append({"index": i, "w": self.frame_size[0], "h": self.frame_size[1]})
                    continue
                cap = cv2.VideoCapture(i, cv2.CAP_AVFOUNDATION)
                if cap.isOpened():
                    end = time.time() + PROBE_WAIT_S
                    while time.time() < end:
                        ok, f = cap.read()
                        if ok and f is not None and f.size:
                            found.append({"index": i, "w": f.shape[1], "h": f.shape[0]})
                            break
                        time.sleep(0.05)
                cap.release()
        self.cams = found
        self.names = camera_names()
        return found

    def state(self):
        with self.lock:
            snap = self.snap
        tray = snap["tray"]
        return {
            "camera": self.want,
            "cams": self.cams,
            "names": self.names,
            "status": self.status if self.error is None else self.error,
            "fps": round(self.fps, 1),
            "size": self.frame_size,
            "thr": self.cfg["thr"],
            "seg_mode": self.mode(),
            "bg_thr": self.cfg["bg_thr"],
            "shadow": self.cfg["shadow"],
            "bg": {"ready": self.bg.ready and not self.relearn_req,
                   "left": self.bg.learn_s if self.relearn_req else round(self.bg.left(), 1), "total": self.bg.learn_s, "fixed": self.fake,
                   "moved": self.bg.ready and self.moved_n >= MOVED_FRAMES, "changed": round(self.bg.changed, 3),
                   "match": None if self.bg.match is None else round(self.bg.match, 2), "aligned": self.aligned},
            "yolo_conf": self.cfg["yolo_conf"],
            "exposure": self.cfg["exposure"],
            "denoise": self.cfg["denoise"],
            "bright_only": self.cfg["bright_only"],
            "ignore_arm": self.cfg["ignore_arm"],
            "exp_err": self.exp_err,
            "yolo": {"model": self.model_path.exists(), "loaded": self.yolo is not None,
                     "loading": self.yolo_loading, "error": self.yolo_err},
            "min_area": self.cfg["min_area"],
            "tray_type": self.cfg["tray_type"],
            "view": self.view,
            "frozen": self.frozen is not None,
            "counts": self.data.counts(),
            "split_px": None if self.split_px is None else round(self.split_px, 1),
            "tray": None if tray is None else {
                "type": tray["type"], "L": round(tray["L"]), "W": round(tray["W"]), "fixed": tray.get("fixed", False),
                "auto": tray.get("auto", False),
                "angle": round(tray["angle"], 1), "slots": {k: [round(v[0], 1), round(v[1], 1)]
                                                            for k, v in tray["slots"].items()}},
            "trays": {k: self.trays.shapes(k) for k in self.trays.data},
            "base": self.base.state(self.cfg),
            "decision": self.decision if self.mode() == "model" else None,
            "table": self.finder.table.state() if self.mode() == "model" else None,
            "aim": self.turner.state(self.decision, snap.get("trays", [])) if self.mode() == "model" else None,
            "lens": {"ready": self.cam.ready, "err": None if self.cam.err is None else round(self.cam.err, 2),
                     "height": round(self.cam.height)},
            "trays_found": [{"L": round(t["L"]), "W": round(t["W"]), "angle": round(t["angle"], 1),
                             "kind": t.get("kind"), "name": t.get("name"), "still": bool(t.get("still")), "sure": bool(t.get("sure", True)),
                             "slot_mm": {k: [round(v[0], 1), round(v[1], 1)] for k, v in t.get("slot_mm", {}).items()},
                             "count": t.get("count", 0), "occupied": t.get("occupied", []),
                             "confirmed": bool(t.get("confirmed")), "covered": bool(t.get("covered")),
                             "pinned": bool(t.get("pinned")),
                             "slot_state": t.get("slot_state", {}), "slot_shape": t.get("slot_shape", {}),
                             "slots": {k: [round(v[0], 1), round(v[1], 1)] for k, v in t["slots"].items()}}
                            for t in snap.get("trays", [])],
            "work_area": self.markers.region() is not None,
            "markers": [{"id": m["id"], "dict": m["dict"], "held": m["held"], "cx": round(m["cx"], 1), "cy": round(m["cy"], 1)}
                        for m in self.markers.found],
            "objects": [{"id": o.get("id", i + 1), "cx": round(o["cx"], 1), "cy": round(o["cy"], 1),
                         "fx": round(o.get("fx", o["cx"]), 1), "fy": round(o.get("fy", o["cy"]), 1),
                         "size": round(o["size"], 1),
                         "shape": o.get("shape"), "score": round(o.get("score", 0.0), 2),
                         "occluded": bool(o.get("occluded")),
                         "locked": bool(o.get("locked")), "held": bool(o.get("held")),
                         "in_tray": o.get("in_tray"), "slot": o.get("slot"),
                         "mm": None if o.get("mx") is None else [round(o["mx"], 1), round(o["my"], 1)],
                         "touch": bool(o.get("touch")), "rot": round(o.get("rot", 0.0), 1)} for i, o in enumerate(snap["objs"])],
        }


class Handler(BaseHTTPRequestHandler):
    engine = None

    def log_message(self, fmt, *args):
        pass

    def send_body(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, obj):
        self.send_body(200, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        eng = self.engine
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path == "/":
            self.send_body(200, PAGE_PATH.read_bytes(), "text/html; charset=utf-8")
        elif url.path == "/stream.mjpg":
            self.stream()
        elif url.path == "/frame.jpg":
            with eng.cond:
                data = eng.jpeg
            if data is None:
                self.send_body(503, b"", "text/plain")
            else:
                self.send_body(200, data, "image/jpeg")
        elif url.path == "/raw.png":
            with eng.lock:
                raw = eng.snap["frame"]
            ok, buf = (False, None) if raw is None else cv2.imencode(".png", raw)
            self.send_body(200 if ok else 503, buf.tobytes() if ok else b"", "image/png")
        elif url.path == "/api/state":
            self.send_json(eng.state())
        elif url.path == "/api/cameras":
            eng.probe()
            self.send_json(eng.state())
        elif url.path == "/api/set":
            self.apply(q)
            self.send_json(eng.state())
        elif url.path == "/api/relearn":
            eng.request_relearn()
            self.send_json(eng.state())
        elif url.path == "/api/freeze":
            eng.freeze(q.get("on") == "1")
            self.send_json(eng.state())
        elif url.path == "/api/pick":
            try:
                self.send_json(eng.pick(float(q.get("x", -1)), float(q.get("y", -1))))
            except ValueError:
                self.send_json({"ok": False, "msg": "Toạ độ không đúng"})
        elif url.path == "/api/tray/empty":
            res = eng.confirm_trays()
            res["state"] = eng.state()
            self.send_json(res)
        elif url.path == "/api/base":
            self.send_json(eng.base_cmd(q))
        elif url.path == "/api/check":
            self.send_json(eng.check())
        else:
            self.send_body(404, b"not found", "text/plain")

    def do_POST(self):
        eng = self.engine
        url = urlparse(self.path)
        try:
            n = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(body, dict):
                raise ValueError
        except ValueError:
            self.send_json({"ok": False, "msg": "Dữ liệu gửi lên không đúng"})
            return
        routes = {"/api/label": eng.label, "/api/label_all": lambda b: eng.label_all(), "/api/undo": lambda b: eng.undo(),
                  "/api/tray/slot": eng.tray_slot, "/api/tray/clear": eng.tray_clear}
        fn = routes.get(url.path)
        if fn is None:
            self.send_body(404, b"not found", "text/plain")
            return
        try:
            res = fn(body)
        except (TypeError, ValueError):
            res = {"ok": False, "msg": "Dữ liệu gửi lên không đúng"}
        res["state"] = eng.state()
        self.send_json(res)

    def apply(self, q):
        eng = self.engine
        try:
            if "camera" in q:
                cam = int(q["camera"])
                if 0 <= cam < MAX_CAMS:
                    eng.cfg["camera"] = cam
                    eng.want = cam
            if "thr" in q:
                eng.cfg["thr"] = min(0.95, max(0.2, float(q["thr"])))
            if "min_area" in q:
                eng.cfg["min_area"] = min(50000, max(20, int(float(q["min_area"]))))
            if "bg_thr" in q:
                eng.cfg["bg_thr"] = min(60.0, max(3.0, float(q["bg_thr"])))
            if "shadow" in q:
                eng.cfg["shadow"] = min(0.98, max(0.3, float(q["shadow"])))
            if "yolo_conf" in q:
                eng.cfg["yolo_conf"] = min(0.95, max(0.1, float(q["yolo_conf"])))
            if "bright_only" in q:
                eng.cfg["bright_only"] = q["bright_only"] in ("1", "true")
            if "ignore_arm" in q:
                eng.cfg["ignore_arm"] = q["ignore_arm"] in ("1", "true")
            if "denoise" in q and int(float(q["denoise"])) in DENOISE_LEVELS:
                eng.cfg["denoise"] = int(float(q["denoise"]))
            if "exposure" in q and int(float(q["exposure"])) in EXPOSURES:
                eng.cfg["exposure"] = int(float(q["exposure"]))
                if not eng.fake:
                    eng.exp_err = set_exposure(eng.cfg["exposure"])
                eng.request_relearn()
        except ValueError:
            return
        if q.get("seg_mode") in SEG_MODES:
            if q["seg_mode"] != eng.cfg["seg_mode"]:
                eng.cfg["base_follow"] = False
            eng.cfg["seg_mode"] = q["seg_mode"]
            if q["seg_mode"] == "yolo" and eng.yolo is None:
                eng.yolo_err = None
        if q.get("tray_type") in ("auto",) + tuple(TRAY_TYPES):
            eng.cfg["tray_type"] = q["tray_type"]
            eng.relocate()
        if q.get("view") in ("image", "mask", "seg"):
            eng.view = q["view"]
        if not eng.fake:
            save_cfg(eng.cfg_path, eng.cfg)

    def stream(self):
        eng = self.engine
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        last = -1
        try:
            while True:
                with eng.cond:
                    eng.cond.wait_for(lambda: eng.seq != last, timeout=2.0)
                    data, last = eng.jpeg, eng.seq
                if data is None:
                    continue
                self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                                 + str(len(data)).encode() + b"\r\n\r\n" + data + b"\r\n")
        except (BrokenPipeError, ConnectionResetError):
            pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--lan", action="store_true")
    ap.add_argument("--image")
    ap.add_argument("--bg")
    ap.add_argument("--model", default=str(MODEL_PATH))
    ap.add_argument("--data", default=str(HERE / "data"))
    ap.add_argument("--config", default=str(CFG_PATH))
    args = ap.parse_args()
    image = None
    if args.image:
        image = cv2.imread(args.image)
        if image is None:
            raise SystemExit(f"Khong doc duoc anh {args.image}")
    cfg_path = pathlib.Path(args.config)
    cfg = load_cfg(cfg_path)
    if image is not None:
        image = fit_width(image, cfg["width"])
    bg_image = None
    if args.bg:
        bg_image = cv2.imread(args.bg)
        if bg_image is None:
            raise SystemExit(f"Khong doc duoc anh nen {args.bg}")
        bg_image = fit_width(bg_image, cfg["width"])
    eng = Engine(cfg, pathlib.Path(args.data), image, cfg_path, bg_image, pathlib.Path(args.model))
    threading.Thread(target=eng.run, daemon=True).start()
    threading.Thread(target=eng.probe, daemon=True).start()
    Handler.engine = eng
    host = "0.0.0.0" if args.lan else "127.0.0.1"
    srv = ThreadingHTTPServer((host, args.port), Handler)
    srv.daemon_threads = True
    print(f"Vision dang chay: mo http://localhost:{args.port}  (Ctrl+C de dung)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
