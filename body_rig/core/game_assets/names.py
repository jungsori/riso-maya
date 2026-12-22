# -*- coding: utf-8 -*-
"""core/game_assets/names.py — Maya FBX 임포트가 바꾼 이름 ↔ 원래(게임 FBX) 이름.

Maya 2022 · 2027의 FBX 임포트는 Maya 이름에 못 쓰는 글자를 FBXASC + 세 자리 글자 코드로 바꾼다
(2026-12-22, 소리의 Eula · Aponia · Cipher 덤프로 확인 — 두 버전이 같음).
  'Bip001 L Calf'  → 'Bip001FBXASC032LFBXASC032Calf'   (띄어쓰기 = 032)
  '+FlycloakRootB' → 'FBXASC043FlycloakRootB'          ('+' = 043)
코드를 글자로 되돌리면 Blender판에서 본 이름과 그대로 같다(Eula 204개 모두 일치). 그래서 게임 규칙은
되돌린 이름으로 Blender판과 같은 표를 쓰고, 결과(새 이름)는 Maya 이름 규칙에 맞게 다시 바꿔 쓴다.
"""
import re

_CODE_RE = re.compile(r"FBXASC(\d{3})")
_BAD_RE = re.compile(r"[^A-Za-z0-9_]")


def decode(name):
    """Maya 이름 → 원래 이름(FBXASC 코드를 글자로)."""
    return _CODE_RE.sub(lambda m: chr(int(m.group(1))), name or "")


def encode(name):
    """원래 이름 → Maya에 쓸 수 있는 이름(못 쓰는 글자를 FBXASC 코드로 — 임포트와 같은 규칙).
    RISO가 새로 짓는 이름은 영문 · 숫자 · 밑줄뿐이라 그대로 나온다."""
    return _BAD_RE.sub(lambda m: "FBXASC%03d" % ord(m.group(0)), name or "")


def short(path):
    """Maya 전체 경로의 끝 이름."""
    return (path or "").split("|")[-1]
