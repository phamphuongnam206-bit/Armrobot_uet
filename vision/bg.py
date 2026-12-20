import json
import time

import cv2
import numpy as np

from seg import CORE_LEVEL, extract

LEARN_S = 10.0
SAMPLES = 20
SCALE = 2
REF_W = 1280
SIGMA_MIN = 0.8
SIGMA_K = 3.0
SHADOW_SPREAD = 0.07
GAIN_STEP = 3
SHIFT_PX = 2
TEXTURE_MIN = 2.0
MATCH_MIN = 0.65
CHANGED_MAX = 0.3
ADAPT_EVERY = 8
ADAPT_ALPHA = 0.15
ADAPT_FG = 0.5
ADAPT_GUARD = 8
BRIGHT_MAX = 0.98
DARK_BG_L = 45.0
ROI_MARGIN = 80
ARM_HUE = (112, 148)
ARM_SAT = 45
ARM_VAL = 50


def to_lab(img):
    return cv2.cvtColor(img.astype(np.float32) / 255.0, cv2.COLOR_BGR2LAB)


def structure(img):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    small = cv2.resize(g, (max(8, g.shape[1] // 4), max(8, g.shape[0] // 4)), interpolation=cv2.INTER_AREA)
    return small - cv2.GaussianBlur(small, (0, 0), 4)


def arm_mask(img):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    return cv2.inRange(hsv, (ARM_HUE[0], ARM_SAT, ARM_VAL), (ARM_HUE[1], 255, 255)) > 0


def pick_scale(width):
    return max(SCALE, round(SCALE * width / REF_W))


def shrink(img, scale):
    h, w = img.shape[:2]
    return cv2.resize(img, (w // scale, h // scale), interpolation=cv2.INTER_AREA)


def envelope(lab, shift):
    k = np.ones((2 * shift + 1, 2 * shift + 1), np.uint8)
    return cv2.erode(lab, k), cv2.dilate(lab, k)


def metric(img, base, thr, shadow, params, blur, bright=False):
    lab = to_lab(img)
    if params is None:
        s = (slice(None, None, GAIN_STEP), slice(None, None, GAIN_STEP))
        gain = float(np.median((lab[..., 0][s] + 1.0) / (base["lab"][..., 0][s] + 1.0)))
        oa = float(np.median((lab[..., 1] - base["lab"][..., 1])[s]))
        ob = float(np.median((lab[..., 2] - base["lab"][..., 2])[s]))
        params = (max(gain, 1e-3), oa, ob)
    gain, oa, ob = params
    light = (lab[..., 0] + 1.0) / gain - 1.0
    a = lab[..., 1] - oa
    b = lab[..., 2] - ob
    lo, hi = base["lo"], base["hi"]
    dl = np.maximum(0.0, np.maximum(light - hi[..., 0], lo[..., 0] - light))
    da = np.maximum(0.0, np.maximum(a - hi[..., 1], lo[..., 1] - a))
    db = np.maximum(0.0, np.maximum(b - hi[..., 2], lo[..., 2] - b))
    t = np.maximum(thr, SIGMA_K * base["sigma"])
    out = np.sqrt(dl * dl + da * da + db * db) / t
    cur = (cv2.GaussianBlur(img.astype(np.float32), (0, 0), blur) + 4.0) / gain
    r = cur / base["rgb"]
    rm = r.mean(axis=2)
    spread = np.abs(r - rm[..., None]).max(axis=2)
    out[(rm < 1.0) & (rm >= shadow) & (spread < SHADOW_SPREAD * rm)] = 0.0
    if bright:
        out[(rm < BRIGHT_MAX) & (base["lab"][..., 0] < DARK_BG_L)] = 0.0
    return out.astype(np.float32), params


class Background:
    def __init__(self, learn_s=LEARN_S, samples=SAMPLES, clock=time.monotonic):
        self.learn_s = learn_s
        self.samples = samples
        self.clock = clock
        self.bright = False
        self.use_match = True
        self.ignore_arm = False
        self.last_small = None
        self.reset()

    def reset(self):
        self.ready = False
        self.t0 = None
        self.next_t = None
        self.frames = []
        self.shape = None
        self.acc = None
        self.sigma = None
        self.small = None
        self.frame = None
        self.params = None
        self.changed = 0.0
        self.match = None
        self.moved = False
        self.tick = 0

    def left(self):
        if self.ready:
            return 0.0
        if self.t0 is None:
            return self.learn_s
        return max(0.0, self.learn_s - (self.clock() - self.t0))

    def feed(self, frame):
        if self.ready:
            if frame.shape == self.shape:
                return True
            self.reset()
        now = self.clock()
        if self.t0 is None or frame.shape != self.shape:
            self.frames = []
            self.t0 = now
            self.next_t = now
            self.shape = frame.shape
        if now >= self.next_t:
            self.frames.append(frame.copy())
            self.next_t += self.learn_s / self.samples
        if now - self.t0 >= self.learn_s and len(self.frames) >= 3:
            self.finish()
        return self.ready

    def finish(self):
        stack = np.stack(self.frames)
        med = np.median(stack, axis=0).astype(np.uint8)
        light = np.stack([to_lab(f)[..., 0] for f in self.frames])
        sigma = np.std(light, axis=0).astype(np.float32)
        self.set_image(med, cv2.GaussianBlur(sigma, (0, 0), 2))

    def set_image(self, img, sigma=None):
        self.acc = img.astype(np.float32)
        self.shape = img.shape
        self.scale = pick_scale(img.shape[1])
        if sigma is None:
            sigma = np.zeros(img.shape[:2], np.float32)
        self.sigma = np.maximum(sigma, SIGMA_MIN).astype(np.float32)
        self.frames = []
        self.build()
        self.ready = True

    def build(self):
        img = shrink(np.clip(self.acc, 0, 255).astype(np.uint8), self.scale)
        lo, hi = envelope(to_lab(img), max(1, SHIFT_PX // self.scale))
        self.small = {"lab": to_lab(img), "lo": lo, "hi": hi, "bgr": img,
                      "rgb": cv2.GaussianBlur(img.astype(np.float32), (0, 0), 0.5) + 4.0,
                      "sigma": shrink(self.sigma, self.scale)}
        self.hp = structure(img)
        self.texture = float(self.hp.std())

    def save(self, path, meta, extra=None):
        np.savez_compressed(path, acc=np.clip(self.acc, 0, 255).astype(np.uint8), sigma=self.sigma.astype(np.float16),
                            meta=json.dumps(meta), extra=json.dumps(extra or {}))

    def load(self, path, meta):
        try:
            with np.load(path) as z:
                if json.loads(str(z["meta"])) != meta:
                    return None
                acc, sigma, extra = z["acc"], z["sigma"].astype(np.float32), json.loads(str(z["extra"]))
        except (OSError, ValueError, KeyError):
            return None
        self.set_image(acc, sigma)
        return extra

    def absorb(self, frame, mask):
        self.acc[mask] = frame.astype(np.float32)[mask]
        self.build()

    def warp(self, H):
        h, w = self.shape[:2]
        self.acc = cv2.warpPerspective(self.acc, H, (w, h), borderMode=cv2.BORDER_REPLICATE)
        self.sigma = cv2.warpPerspective(self.sigma, H, (w, h), borderMode=cv2.BORDER_REPLICATE)
        self.build()

    def adapt(self, frame, out):
        self.tick += 1
        if self.tick % ADAPT_EVERY or self.moved:
            return
        h, w = out.shape
        small = cv2.resize((out > ADAPT_FG).astype(np.uint8), (w // 2, h // 2), interpolation=cv2.INTER_AREA)
        k = np.ones((ADAPT_GUARD + 1, ADAPT_GUARD + 1), np.uint8)
        busy = cv2.dilate((small > 0).astype(np.uint8), k)
        busy = cv2.resize(busy, (self.shape[1], self.shape[0]), interpolation=cv2.INTER_NEAREST) > 0
        free = ~busy
        self.acc[free] += ADAPT_ALPHA * (frame.astype(np.float32)[free] - self.acc[free])
        self.build()

    def score(self, frame, thr, shadow, adapt=False):
        self.frame = frame
        img = shrink(frame, self.scale)
        self.last_small = img
        out, self.params = metric(img, self.small, thr, shadow, None, 0.5, self.bright)
        s = (slice(None, None, GAIN_STEP), slice(None, None, GAIN_STEP))
        self.changed = float(np.mean(out[s] > 1.0))
        self.match = None
        if self.texture > TEXTURE_MIN:
            hp = structure(img)
            den = float(np.sqrt((hp * hp).sum() * (self.hp * self.hp).sum()))
            self.match = float((hp * self.hp).sum()) / den if den > 0 else 0.0
        self.moved = self.changed > CHANGED_MAX or (self.use_match and self.match is not None and self.match < MATCH_MIN)
        if adapt:
            self.adapt(frame, out)
        return out

    def score_crop(self, x0, y0, x1, y1, thr, shadow):
        p = SHIFT_PX + 2
        h, w = self.shape[:2]
        X0, Y0, X1, Y1 = max(0, x0 - p), max(0, y0 - p), min(w, x1 + p), min(h, y1 + p)
        base_img = np.clip(self.acc[Y0:Y1, X0:X1], 0, 255).astype(np.uint8)
        lab = to_lab(base_img)
        lo, hi = envelope(lab, SHIFT_PX)
        base = {"lab": lab, "lo": lo, "hi": hi,
                "rgb": cv2.GaussianBlur(base_img.astype(np.float32), (0, 0), 1.0) + 4.0,
                "sigma": self.sigma[Y0:Y1, X0:X1]}
        out, _ = metric(self.frame[Y0:Y1, X0:X1], base, thr, shadow, self.params, 1.0, self.bright)
        return out[y0 - Y0:y1 - Y0, x0 - X0:x1 - X0]

    def detect(self, frame, thr, shadow, min_area=400, adapt=False, refine=True, roi=None):
        score = self.score(frame, thr, shadow, adapt)
        if self.ignore_arm:
            arm = (arm_mask(self.last_small) | arm_mask(self.small["bgr"])).astype(np.uint8)
            score = score * (1 - cv2.dilate(arm, np.ones((5, 5), np.uint8)))
        if roi is not None:
            keep = np.zeros(score.shape, np.uint8)
            cv2.fillPoly(keep, [np.round(np.asarray(roi, np.float32).reshape(-1, 2) / self.scale).astype(np.int32)], 1)
            r = max(1, int(ROI_MARGIN * frame.shape[1] / 1920 / self.scale))
            keep = cv2.dilate(keep, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1)))
            score = score * keep
        crop = (lambda x0, y0, x1, y1: self.score_crop(x0, y0, x1, y1, thr, shadow)) if refine else None
        return extract(score, 1.0, CORE_LEVEL, min_area, refine, self.scale, crop, frame.shape[:2])
