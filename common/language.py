# -*- coding: utf-8 -*-
"""세 도구(Body Rig·Retarget·Picker)가 공유하는 언어 설정.

· 언어 코드 ko · en · ja, 저장은 Maya optionVar "RigBuilder_Language"(Body Rig가 처음부터 쓰던 이름).
  Maya 환경설정(userPrefs.mel)에 들어가 Maya를 껐다 켜도 유지되고, 씬 파일과는 무관하다.
· 번역표·tr()은 도구마다 따로 둔다(Body Rig·Retarget: {한국어 문장: 번역}, Picker: 키별 dict).
  여기는 "지금 무슨 언어인가"만 담당한다.
· 각 도구는 창을 열 때 언어를 읽으므로, 한 창에서 바꾸면 이미 열린 다른 창은 다시 열어야 바뀐다.
· 예전 Picker는 "riso_picker_language"에 따로 저장했다 — 공유 값이 아직 없으면 한 번 옮겨 온다.
"""
from __future__ import absolute_import

OPTION_VAR = "RigBuilder_Language"
LEGACY_PICKER_VAR = "riso_picker_language"
DEFAULT = "ko"        # 번역 원문 언어 — 코드의 문장이 한국어라 tr()은 이 언어일 때 번역표를 거치지 않는다
INITIAL = "en"        # 처음 언어 — 아직 고른 적이 없는(optionVar 없음) 사용자는 영어로 시작
LANGUAGES = [("ko", u"한국어"), ("en", u"English"), ("ja", u"日本語")]

_lang = None


def _cmds():
    try:
        import maya.cmds as cmds
        return cmds
    except Exception:  # noqa: BLE001 — Maya 밖(시험)에서도 동작
        return None


def get_language():
    """지금 언어 코드. 처음 부를 때 optionVar에서 읽는다(없으면 INITIAL — 영어)."""
    global _lang
    if _lang is None:
        _lang = INITIAL
        cmds = _cmds()
        if cmds is not None:
            try:
                if not cmds.optionVar(exists=OPTION_VAR) and cmds.optionVar(exists=LEGACY_PICKER_VAR):
                    v = cmds.optionVar(q=LEGACY_PICKER_VAR)          # 예전 Picker 설정을 한 번 옮김
                    if v in dict(LANGUAGES):
                        cmds.optionVar(sv=(OPTION_VAR, v))
                if cmds.optionVar(exists=OPTION_VAR):
                    v = cmds.optionVar(q=OPTION_VAR)
                    if v in dict(LANGUAGES):
                        _lang = v
            except Exception:  # noqa: BLE001
                pass
    return _lang


def set_language(code):
    """언어를 바꾸고 optionVar에 저장한다. 강제 종료돼도 남도록 환경설정을 바로 기록한다."""
    global _lang
    if code not in dict(LANGUAGES):
        code = INITIAL
    _lang = code
    cmds = _cmds()
    if cmds is not None:
        try:
            cmds.optionVar(sv=(OPTION_VAR, code))
            cmds.savePrefs(general=True)
        except Exception:  # noqa: BLE001
            pass


def reset_cache():
    """다음 get_language()에서 optionVar를 다시 읽게 한다(창을 다시 열 때·시험용)."""
    global _lang
    _lang = None
