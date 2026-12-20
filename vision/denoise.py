import cv2
import numpy as np

LEVELS = {0: None, 1: 0.5, 2: 0.3, 3: 0.15}
MOTION = 25


class Denoise:
    def __init__(self):
        self.acc = None
        self.out = None

    def apply(self, frame, level):
        a = LEVELS.get(level)
        if a is None:
            self.acc = self.out = None
            return frame
        if self.acc is None or self.acc.shape != frame.shape:
            self.acc = frame.astype(np.float32)
            self.out = frame
            return frame
        b, g, r = cv2.split(cv2.absdiff(frame, self.out))
        _, moved = cv2.threshold(cv2.max(cv2.max(b, g), r), MOTION, 255, cv2.THRESH_BINARY)
        cv2.accumulateWeighted(frame, self.acc, a)
        cv2.accumulateWeighted(frame, self.acc, 1.0, mask=moved)
        self.out = cv2.convertScaleAbs(self.acc)
        return self.out
