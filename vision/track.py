import math
import time
from collections import Counter, deque

MIN_HITS = 3
MAX_MISS = 6
VOTES = 15
GATE_PX = 25.0
GATE_K = 0.5
SIZE_RATIO = 1.6
SMOOTH_N = 6
MOVE_PX = 3.0
PERIOD = {"tru_vuong": 90.0, "luc_giac": 60.0, "tam_giac": 120.0}
LOCK_S = 3.0
LOCK_GATE_PX = 80.0
LOCK_GATE_K = 1.5
LOCK_MISS_S = 1.0
LOCK_SAME = 0.3
CLASH_N = 8


def mean_angle(values, period):
    k = 2 * math.pi / period
    s = sum(math.sin(k * v) for v in values)
    c = sum(math.cos(k * v) for v in values)
    return (math.atan2(s, c) / k) % period


def vote(shapes):
    c = Counter(s for s in shapes if s)
    if not c:
        return None
    return c.most_common(1)[0][0]


def same_size(a, b):
    x, y = a.get("size", 0.0), b.get("size", 0.0)
    return x <= 0 or y <= 0 or max(x, y) / min(x, y) <= SIZE_RATIO


class Track:
    def __init__(self, tid, obj, now=0.0):
        self.id = tid
        self.obj = obj
        self.hits = 1
        self.miss = 0
        self.seen = now
        self.streak = None
        self.since = now
        self.locked = None
        self.ref = None
        self.merged = False
        self.clash = 0
        self.last = None
        self.votes = deque([obj.get("shape")], maxlen=VOTES)
        self.scores = deque([obj.get("score", 0.0)], maxlen=VOTES)
        self.hist = deque([obj], maxlen=SMOOTH_N)

    def push(self, obj):
        mx = sum(h["cx"] for h in self.hist) / len(self.hist)
        my = sum(h["cy"] for h in self.hist) / len(self.hist)
        if math.hypot(obj["cx"] - mx, obj["cy"] - my) > MOVE_PX:
            self.hist.clear()
        self.hist.append(obj)

    def smooth(self, out):
        out["cx"] = sum(h["cx"] for h in self.hist) / len(self.hist)
        out["cy"] = sum(h["cy"] for h in self.hist) / len(self.hist)
        if all(h.get("mx") is not None for h in self.hist):
            for key in ("fx", "fy", "mx", "my", "bx", "by"):
                out[key] = sum(h[key] for h in self.hist) / len(self.hist)
        period = PERIOD.get(out.get("shape"))
        rots = [h["rot"] for h in self.hist if "rot" in h and h.get("shape") == out.get("shape")]
        if period and rots:
            out["rot"] = mean_angle(rots, period)

    def gate(self, obj):
        if self.locked:
            return max(LOCK_GATE_PX, LOCK_GATE_K * max(self.obj.get("size", 0.0), obj.get("size", 0.0)))
        return max(GATE_PX, GATE_K * max(self.obj.get("size", 0.0), obj.get("size", 0.0)))

    def follow(self, now):
        shape = self.obj.get("shape")
        self.clash = self.clash + 1 if self.locked and self.obj.get("model") and shape and shape != self.locked else 0
        if self.clash >= CLASH_N:
            self.locked, self.ref, self.clash = None, None, 0
            self.votes.clear()
            self.scores.clear()
            self.votes.append(shape)
            self.scores.append(self.obj.get("score", 0.0))
        if self.locked:
            return
        v = vote(self.votes)
        if v is None or v != self.streak:
            self.streak, self.since = v, now
        elif now - self.since >= LOCK_S:
            self.locked = v

    def dist(self, obj):
        base = self.last if self.locked and self.last else self.obj
        return math.hypot(base["cx"] - obj["cx"], base["cy"] - obj["cy"])

    def similar(self, obj):
        if self.locked:
            return True
        a, b = self.obj.get("size", 0.0), obj.get("size", 0.0)
        if a <= 0 or b <= 0:
            return True
        return max(a, b) / min(a, b) <= SIZE_RATIO


class Tracker:
    def __init__(self, min_hits=MIN_HITS, max_miss=MAX_MISS):
        self.min_hits = min_hits
        self.max_miss = max_miss
        self.reset()

    def reset(self):
        self.tracks = []
        self.next_id = 1

    def update(self, objs, now=None, covered=None):
        now = time.monotonic() if now is None else now
        pairs = []
        for i, t in enumerate(self.tracks):
            for j, o in enumerate(objs):
                d = t.dist(o)
                if d < t.gate(o) and t.similar(o):
                    if t.locked:
                        pairs.append((0, d * (LOCK_SAME if o.get("shape") == t.locked else 1.0), i, j))
                    else:
                        pairs.append((1, d, i, j))
        pairs.sort()
        used_t, used_o = set(), set()
        for _, _, i, j in pairs:
            if i in used_t or j in used_o:
                continue
            used_t.add(i)
            used_o.add(j)
            t, o = self.tracks[i], objs[j]
            t.merged = bool(t.locked and t.ref and not same_size(t.ref, o))
            t.obj = o
            t.push(o)
            t.hits += 1
            t.miss = 0
            t.votes.append(o.get("shape"))
            t.scores.append(o.get("score", 0.0))
            t.seen = now
            t.follow(now)
        keep = []
        for i, t in enumerate(self.tracks):
            if i not in used_t:
                t.miss += 1
                if not t.locked:
                    t.streak, t.since = None, now
                elif covered is not None and covered(t.last or t.obj):
                    t.seen = now
            alive = now - t.seen <= LOCK_MISS_S if t.locked else t.miss <= self.max_miss
            if alive:
                keep.append(t)
        for j, o in enumerate(objs):
            if j not in used_o:
                keep.append(Track(self.next_id, o, now))
                self.next_id += 1
        self.tracks = keep
        out = []
        for t in self.tracks:
            if t.hits < self.min_hits or (t.miss and not t.locked):
                continue
            o = dict(t.obj)
            o["id"] = t.id
            o["raw_shape"] = t.obj.get("shape")
            o["shape"] = t.locked or vote(t.votes)
            o["locked"] = bool(t.locked)
            o["held"] = bool(t.miss)
            t.last = o
            o["merged"] = t.merged and not t.miss
            if o["merged"]:
                o["ref"] = t.ref
            elif t.locked and not t.miss:
                t.ref = o
            agree = [s for s, v in zip(t.scores, t.votes) if v == o["shape"]]
            o["score"] = sum(agree) / len(agree) if agree else t.obj.get("score", 0.0)
            t.smooth(o)
            out.append(o)
        out.sort(key=lambda o: o["id"])
        return out
