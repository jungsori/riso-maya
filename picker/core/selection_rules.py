# -*- coding: utf-8 -*-
"""Maya 뷰포트 선택 규칙을 순수 함수로 정리한 모듈.

  수정키 없음  : 교체
  Shift        : 토글 (묶음 버튼은 '전부 선택돼 있으면 빼기, 아니면 나머지 추가')
  Ctrl         : 빼기만
  Ctrl+Shift   : 추가만

plan_selection은 Maya 명령 대신 (동작, 이름 목록) 계획만 돌려줍니다.
실행은 bridge.apply_plan이 맡습니다.
"""
from __future__ import absolute_import

from .naming import unique

REPLACE = "replace"
TOGGLE = "toggle"
REMOVE = "remove"
ADD = "add"

# 버튼 강조 상태
NONE = 0
PARTIAL = 1
FULL = 2


def mode_from_modifiers(shift, ctrl):
    if shift and ctrl:
        return ADD
    if shift:
        return TOGGLE
    if ctrl:
        return REMOVE
    return REPLACE


def plan_selection(mode, targets, current):
    """
    mode    : REPLACE / TOGGLE / REMOVE / ADD
    targets : 해석된(긴 이름) 대상, 클릭 순서대로
    current : 현재 Maya 선택(긴 이름)
    반환    : [("replace"|"add"|"deselect"|"clear", [names]), ...]
    """
    targets = unique(targets)
    cur = set(current)
    if mode == REPLACE:
        return [("replace", targets)] if targets else [("clear", [])]

    missing = [t for t in targets if t not in cur]
    present = [t for t in targets if t in cur]

    if mode == ADD:
        return [("add", missing)] if missing else []
    if mode == REMOVE:
        return [("deselect", present)] if present else []
    if mode == TOGGLE:
        if targets and not missing:
            return [("deselect", targets)]
        return [("add", missing)] if missing else []
    raise ValueError("unknown mode: %r" % (mode,))


def plan_marquee(mode, targets, current):
    """드래그(박스) 선택 계획. Maya 뷰포트 드래그와 같게 Shift는 대상마다 따로 토글합니다
    (선택된 것은 빼고, 안 된 것은 더함). 나머지 수정키는 plan_selection과 같습니다."""
    if mode != TOGGLE:
        return plan_selection(mode, targets, current)
    targets = unique(targets)
    cur = set(current)
    present = [t for t in targets if t in cur]
    missing = [t for t in targets if t not in cur]
    plan = []
    if present:
        plan.append(("deselect", present))
    if missing:
        plan.append(("add", missing))
    return plan


def coverage_state(targets, selected):
    """버튼 강조 상태. selected는 set을 권장합니다."""
    if not targets:
        return NONE
    hit = sum(1 for t in targets if t in selected)
    if hit == 0:
        return NONE
    if hit == len(targets):
        return FULL
    return PARTIAL
