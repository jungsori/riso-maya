# -*- coding: utf-8 -*-
"""RISO 탭의 저장 위치와 '리그가 바뀌었는지' 판단 (순수 Python).

저장 규칙(C1 합의):
- 기본 위치는 레퍼런스된 리그 파일 옆 `{리그 파일 이름}.riso_picker.json`.
- 탭을 만들 때 그 파일이 있으면 불러오고, 없으면 riso_ 속성으로 자동 생성.
- 저장은 사용자가 명시적으로 할 때만.
"""
from __future__ import absolute_import

import os

SUFFIX = ".riso_picker.json"


def default_json_path(rig_file):
    """리그 파일 경로 → 피커 JSON 경로. 리그 파일을 모르면 None."""
    if not rig_file:
        return None
    base, _ext = os.path.splitext(rig_file)
    return base + SUFFIX


def check(doc, rig):
    """피커 문서가 리그와 어긋난 이유 목록. 비어 있으면 최신.
    ("version", 문서에 기록된 버전, 리그 버전) · ("new", 피커에 없는 컨트롤 수)"""
    reasons = []
    saved = (doc.extra.get("riso") or {}).get("version")
    if saved is not None and str(saved) != str(rig.version):
        reasons.append(("version", str(saved), str(rig.version)))
    targets = set()
    for item in doc.all_items():
        targets.update(item.targets)
    new = [n for n in rig.all_controls() if n not in targets]
    if new:
        reasons.append(("new", len(new)))
    return reasons
