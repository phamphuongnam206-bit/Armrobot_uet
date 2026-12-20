import cv2
import numpy as np

SAME_PX = 2.0
FAR_PX = 200.0


def median_move(old, cur):
    ids = [i for i in old if i in cur]
    if len(ids) < 3:
        return None
    a = np.concatenate([np.asarray(old[i], np.float32).reshape(-1, 2) for i in ids])
    b = np.concatenate([np.asarray(cur[i], np.float32).reshape(-1, 2) for i in ids])
    return float(np.median(np.linalg.norm(a - b, axis=1))), a, b


def marker_map(old, cur):
    got = median_move(old, cur)
    if got is None:
        return False, None
    move, a, b = got
    if move <= SAME_PX:
        return True, None
    if move > FAR_PX:
        return False, None
    H, inl = cv2.findHomography(a, b, cv2.RANSAC, 3.0)
    if H is None or int(inl.sum()) < 12:
        return False, None
    return True, H


def move_pts(pts, H):
    p = np.asarray(pts, np.float32).reshape(-1, 1, 2)
    return cv2.perspectiveTransform(p, H).reshape(-1, 2)
