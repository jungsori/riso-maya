# -*- coding: utf-8 -*-
"""사용자 배경 이미지. 이미지는 피커 JSON 안에 base64로 들어갑니다(경로가 없어 옮겨도 깨지지 않음).

페이지 배경 목록에 이런 항목 하나로 들어갑니다:
    {"type": "image", "format": "png", "name": "bg.png", "data": "<base64>",
     "rect": [x, y, w, h], "opacity": 1.0, "replaced": [원래 배경 항목들]}
'replaced'는 지우면 돌아갈 원래 배경(기본 SVG 등)입니다.
"""
from __future__ import absolute_import

import base64
import os

SIZE_WARN_BYTES = 2 * 1024 * 1024        # 이보다 크면 넣기 전에 한 번 묻습니다
FORMATS = {".png": "png", ".jpg": "jpg", ".jpeg": "jpg"}


def image_entry(page_background):
    """페이지 배경에서 사용자 이미지 항목(없으면 None)."""
    for sh in page_background or []:
        if sh.get("type") == "image":
            return sh
    return None


def fit_rect(img_w, img_h, target):
    """이미지를 target(x, y, w, h) 안에 비율을 지켜 가운데 맞춤 → [x, y, w, h]."""
    tx, ty, tw, th = target
    if img_w <= 0 or img_h <= 0 or tw <= 0 or th <= 0:
        return [tx, ty, max(img_w, 1), max(img_h, 1)]
    k = min(tw / float(img_w), th / float(img_h))
    w, h = img_w * k, img_h * k
    return [round(tx + (tw - w) / 2.0, 2), round(ty + (th - h) / 2.0, 2), round(w, 2), round(h, 2)]


def make_entry(raw, path, rect, replaced, opacity=1.0):
    """이미지 파일 내용(raw bytes) → 배경 항목. replaced: 원래 배경(사용자 이미지는 빼고 보관)."""
    ext = os.path.splitext(path)[1].lower()
    return {
        "type": "image",
        "format": FORMATS.get(ext, ext.lstrip(".") or "png"),
        "name": os.path.basename(path),
        "data": base64.b64encode(raw).decode("ascii"),
        "rect": [float(v) for v in rect],
        "opacity": float(opacity),
        "replaced": [sh for sh in (replaced or []) if sh.get("type") != "image"],
    }


def restore(page_background):
    """사용자 이미지를 지운 배경(원래 배경)."""
    entry = image_entry(page_background)
    if entry is None:
        return list(page_background or [])
    return list(entry.get("replaced") or [])
