import math
import pathlib
import re
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "vision"))
from aim import DEG_US, MID_US, wrap
from arm import ArmError, ROW, US_NOW, joint


class FakeLink:
    def __init__(self, fine=True, us=1665):
        self.sent = []
        self.fine = fine
        self.us = us
        self.stuck = False
        self.dead = False

    def row(self):
        deg = (self.us - 2930) * 180 / (400 - 2930)
        text = f"  s0 base         PCA CH0  [10..180] xung 2930-400 us, v=90 a=300, lenh={deg:.0f}, xung tho=0, home=90, park=90"
        return text + (f", us={self.us:.0f} [400..2789]" if self.fine else "")

    def status(self):
        if self.dead:
            raise ArmError("Mat ket noi USB voi ESP32")
        line = self.row()
        return {0: joint(ROW.search(line), US_NOW.search(line))}

    def send(self, cmd):
        if self.dead:
            raise ArmError("Mat ket noi USB voi ESP32")
        self.sent.append(cmd)
        m = re.fullmatch(r"([us])0 (-?\d+)", cmd)
        if not m or self.stuck or (m.group(1) == "u" and not self.fine):
            return
        v = int(m.group(2))
        self.us = min(max(v if m.group(1) == "u" else 2930 - v * 2530 / 180, 400), 2789)

    def close(self):
        pass


class Real:
    def __init__(self, axis, phi, side, gain):
        self.axis, self.phi, self.side, self.gain = np.array(axis, float), phi, side, gain

    def spot(self, a, r):
        t = math.radians(self.phi + a)
        return [self.axis[0] + r * math.cos(t), self.axis[1] + r * math.sin(t)]

    def pulse(self, xy):
        d = np.asarray(xy, float) - self.axis
        far = math.hypot(*d)
        a = math.degrees(math.atan2(d[1], d[0]) - math.asin(self.side / far))
        return MID_US + wrap(a - self.phi) * DEG_US * self.gain, far

    def miss(self, aim, xy):
        us, far = self.pulse(xy)
        return abs(math.radians((aim.look(xy)["us"] - us) / DEG_US)) * far
