import math

import numpy as np

OBJ_H = 50.0
SIDES = {"tru_vuong": 4, "luc_giac": 6, "tam_giac": 3, "tru_tron": 0, "cau": 0}
PERIOD = {"tru_vuong": 90.0, "luc_giac": 60.0, "tam_giac": 120.0}
OBJ_R = {"tru_tron": 12.5, "tru_vuong": 17.7, "luc_giac": 14.6, "tam_giac": 17.8, "cau": 23.0}
TRAY_L = 208.7
TRAY_W = 49.6
TRAY_H = {"khit": 17.0, "rong": 30.9}
SLOT_X = {"cau": -79.2, "tam_giac": -28.3, "luc_giac": 12.5, "tru_vuong": 50.6, "tru_tron": 86.9}
SLOT_Y = {"khit": {"cau": -0.9, "tam_giac": -5.1, "luc_giac": -0.9, "tru_vuong": -0.8, "tru_tron": -0.9},
          "rong": {"cau": -0.1, "tam_giac": -4.5, "luc_giac": -0.2, "tru_vuong": -0.2, "tru_tron": -0.2}}
SLOT_ROT = {"tam_giac": 90.0, "luc_giac": 0.0, "tru_vuong": 45.0}
SLOT_R = {"khit": {"cau": 18.3, "tam_giac": 19.7, "luc_giac": 15.8, "tru_vuong": 19.8, "tru_tron": 13.8},
          "rong": {"cau": 21.4, "tam_giac": 21.9, "luc_giac": 17.1, "tru_vuong": 20.8, "tru_tron": 14.7}}
FLOORS = {"khit": (5.0,), "rong": (5.0, 19.0)}
KIND_NAMES = {"khit": "khay khít", "rong": "khay rộng"}


def ring(n, r, deg=0.0, count=48):
    k = n or count
    a = math.radians(deg) + 2 * np.pi * np.arange(k) / k
    return np.stack([np.cos(a), np.sin(a)], 1) * r


def rect(length, width):
    x, y = length / 2.0, width / 2.0
    return np.array([[-x, -y], [x, -y], [x, y], [-x, y]])
