# -*- coding: utf-8 -*-
"""core/game_assets — 게임 에셋(공개된 게임 캐릭터 모델) 스켈레톤 규칙. Blender판과 같은 규칙을 쓴다.

Maya판에서는 게임마다 '순수 계산'(감지 · 정리 계획 · 이름표 · 얼굴 · 프랍)만 이 패키지에 두고,
씬을 바꾸는 일(① 정리 · 바인드 복귀 · 이름 바꾸기)은 따로 한다. 이름은 names.decode로 원래 이름으로
되돌려서 규칙에 넣는다(Maya FBX 임포트가 띄어쓰기 · '+' 등을 FBXASC 코드로 바꾸기 때문).
흐름(소리 결정, 2026-12-22): ①에서 정리와 이름 정리까지 끝내고 ②는 바뀐 이름으로 분석, ③은 일반화만.
"""
from . import genshin, starrail, honkai3, zzz
from .names import decode

PLATFORM = "game"

# (키, 보이는 이름, 모듈) — 보이는 이름은 Blender판과 같다
GAMES = (
    ("GENSHIN", "Genshin", genshin),
    ("STARRAIL", "Honkai: Star Rail", starrail),
    ("HONKAI3", "Honkai Impact 3rd", honkai3),
    ("ZZZ", "Zenless Zone Zero", zzz),
)
# 자동 감지 순서 — 젠존제(Avatar_<Female|Male>_SizeNN_)를 맨 앞, 그다음 Honkai 3rd, Genshin
# (모두 Avatar_로 시작하는 감싸는 뼈가 있어, 좁은 표시부터 본다). 각 감지는 전용 표시 뼈가 있어야만 참.
_DETECT_ORDER = ("ZZZ", "HONKAI3", "GENSHIN", "STARRAIL")


def module_of(key):
    for gk, _label, mod in GAMES:
        if gk == key:
            return mod
    return None


def label_of(key):
    for gk, label, _mod in GAMES:
        if gk == key:
            return label
    return ""


def detect(names):
    """어느 게임 에셋인지(키) 또는 None. names는 Maya 이름이어도 된다(FBXASC 코드를 되돌려서 본다)."""
    names = [decode(n) for n in names]
    for gk in _DETECT_ORDER:
        if module_of(gk).detect(names):
            return gk
    return None
