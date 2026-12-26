"""Prepares Kaya's drawings for the screen: her face, her closed eyes, her hand, and a depth map.

It enlarges them cleanly and cuts them out of their black background. Everything
that moves (mouth, eyes, brows, head, hair, hand) is done live in ui/face.js.
Usage: python make_face.py <folder with neutral_idle, neutral_blink and shy_idle .png> ui/face
"""
import os
import sys

import cv2
import numpy as np


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def matte(img):
    """See-through background: the near-black that touches the frame's edge, softened."""
    h, w = img.shape[:2]
    dark = (cv2.GaussianBlur(img, (0, 0), 1.2).max(axis=2) < 17).astype(np.uint8)
    dark[int(h * .72):, :] = 0
    _, lab = cv2.connectedComponents(dark)
    edge = np.unique(np.concatenate((lab[0], lab[:, 0], lab[:, -1])))
    back = np.isin(lab, edge[edge > 0]).astype(np.uint8)
    body = cv2.morphologyEx(1 - back, cv2.MORPH_CLOSE, np.ones((21, 21), np.uint8))
    _, lab, stats, _ = cv2.connectedComponentsWithStats(body)
    body = (lab == 1 + np.argmax(stats[1:, 4])).astype(np.float32)
    a = cv2.GaussianBlur(cv2.erode(body, np.ones((5, 5))), (0, 0), 3)
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    a *= smooth(h, h * .80, y) * smooth(0, 46, x) * smooth(w, w - 46, x) * smooth(-6, 44, y)
    return a


def enlarge(img):
    big = cv2.resize(img, None, fx=2, fy=2, interpolation=cv2.INTER_LANCZOS4)
    soft = cv2.GaussianBlur(big, (0, 0), 2.2)
    return cv2.addWeighted(big, 1.45, soft, -.45, 0)


def plain_black(img, a):
    """Her first drawing had purple smudges behind her hair. They become see-through, and hair and cap stay neutral."""
    h, w = img.shape[:2]
    f = img.astype(np.float32)
    soft = cv2.GaussianBlur(f, (0, 0), 3)
    purple = smooth(5, 10, soft[..., 0] - soft[..., 1])
    y, x = np.mgrid[0:h, 0:w] / 2.0
    outside = ((x < 85) & (y > 320)) | ((x > 440) & (y > 195))
    a = a * (1 - cv2.GaussianBlur((cv2.dilate(purple, np.ones((7, 7))) * outside).astype(np.float32), (0, 0), 2))
    g = np.minimum(f[..., 1], f[..., 2])
    k = smooth(1, 5, f[..., 0] - f[..., 1])[..., None]
    return np.clip(f * (1 - k) + np.dstack((g * .92, g * .96, g)) * k, 0, 255).astype(np.uint8), a


def shape(face):
    """How near each part of the drawing is, and which parts are loose hair.
    Red is depth, green is hair. This is what lets a flat drawing turn like a head."""
    h, w = face.shape[:2]
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    ball = lambda cx, cy, rx, ry: np.sqrt(np.clip(1 - ((x - cx) / rx) ** 2 - ((y - cy) / ry) ** 2, 0, 1))
    bump = lambda cx, cy, sx, sy: np.exp(-((x - cx) / sx) ** 2 - ((y - cy) / sy) ** 2)
    skin = (face[..., 2].astype(int) - face[..., 0] > 38).astype(np.uint8)
    skin = cv2.morphologyEx(skin, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    jaw = np.interp(x[0], [100, 122, 148, 185, 222, 250, 285, 330, 366, 384], [230, 330, 384, 432, 480, 486, 474, 440, 402, 330])
    neck = ((skin > 0) & (y > jaw + 2) & (y > 400)).astype(np.float32)
    head = 150 * ball(262, 285, 196, 282)
    z = np.maximum(head, 58 + 26 * smooth(470, 600, y))
    z += 20 * ball(236, 338, 142, 168) * (y < jaw)
    z += 12 * smooth(196, 150, y) * (head > 1)
    ridge = np.exp(-((x - np.interp(y, [280, 366], [204, 222])) / 15) ** 2) * smooth(270, 345, y) * smooth(384, 362, y)
    z += 26 * ridge + 9 * bump(238, 420, 40, 20) + 8 * bump(246, 466, 34, 18) - 9 * bump(160, 300, 30, 20) - 9 * bump(292, 280, 34, 20)
    neck = cv2.GaussianBlur(neck, (0, 0), 4)
    z = z * (1 - neck) + 52 * neck
    z = cv2.GaussianBlur(z.astype(np.float32), (0, 0), 6)
    hair = 1 - cv2.dilate(skin, np.ones((5, 5), np.uint8)).astype(np.float32)
    inside = ((x > 120) & (x < 372) & (y < jaw)) | ((x > 196) & (x < 356) & (y > 400))
    hair[inside] = 0
    hair *= smooth(196, 262, y)
    hair = cv2.GaussianBlur(hair, (0, 0), 7)
    return np.dstack((np.zeros_like(z), hair * 255, np.clip(z, 0, 255))).astype(np.uint8)


def hand(shy):
    """Her hand, cut from the drawing where she touches her hair."""
    h, w = shy.shape[:2]
    line = [(0, 262), (12, 256), (30, 254), (60, 266), (82, 286), (90, 299), (92, 286), (100, 279), (108, 286), (112, 306),
            (107, 345), (103, 385), (93, 430), (81, 455), (60, 475), (45, 502), (30, 545), (16, 592), (8, 640), (0, 640)]
    a = np.zeros((h * 4, w * 4), np.uint8)
    cv2.fillPoly(a, [np.array(line, np.int32) * 4], 255)
    a = cv2.GaussianBlur(cv2.resize(a, (w * 2, h * 2), interpolation=cv2.INTER_AREA).astype(np.float32), (0, 0), 1.1)
    y, x = np.mgrid[0:h * 2, 0:w * 2].astype(np.float32) / 2
    a *= smooth(0, 46, x) * smooth(640, 530, y)
    out = np.dstack((enlarge(shy), a.astype(np.uint8)))
    return out[480:, :240]


def main(src, dst):
    os.makedirs(dst, exist_ok=True)
    read = lambda n: cv2.imread(os.path.join(src, n + ".png"))
    face = read("neutral_idle")
    alpha = cv2.resize(matte(face), None, fx=2, fy=2, interpolation=cv2.INTER_LINEAR)
    save = lambda n, im, q: cv2.imwrite(os.path.join(dst, n + ".webp"), im, [cv2.IMWRITE_WEBP_QUALITY, q])
    big, alpha = plain_black(enlarge(face), alpha)
    save("face", np.dstack((big, (alpha * 255).astype(np.uint8))), 95)
    save("closed", enlarge(read("neutral_blink")), 88)
    save("hand", hand(read("shy_idle")), 92)
    cv2.imwrite(os.path.join(dst, "shape.png"), shape(face))


if __name__ == "__main__":
    main(*sys.argv[1:3])
