"""Prepares Kaya's two drawings for the screen: her face, and the same face with closed eyes.

It enlarges them cleanly and cuts them out of their black background. Everything
that moves (mouth, eyes, brows, head, hair) is done live in ui/face.js.
Usage: python make_face.py <folder with neutral_idle.png and neutral_blink.png> ui/face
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


def main(src, dst):
    os.makedirs(dst, exist_ok=True)
    face = cv2.imread(os.path.join(src, "neutral_idle.png"))
    closed = cv2.imread(os.path.join(src, "neutral_blink.png"))
    alpha = cv2.resize(matte(face), None, fx=2, fy=2, interpolation=cv2.INTER_LINEAR)
    rgba = np.dstack((enlarge(face), (alpha * 255).astype(np.uint8)))
    cv2.imwrite(os.path.join(dst, "face.webp"), rgba, [cv2.IMWRITE_WEBP_QUALITY, 92])
    cv2.imwrite(os.path.join(dst, "closed.webp"), enlarge(closed), [cv2.IMWRITE_WEBP_QUALITY, 88])


if __name__ == "__main__":
    main(*sys.argv[1:3])
