# -*- coding: utf-8 -*-
"""한/영/일 문자열. 사용자에게 보이는 한국어 문장은 합니다체로 씁니다.

고른 언어는 Body Rig·Retarget과 공유합니다(optionVar RigBuilder_Language, Maya를 다시 켜도 유지).
"""
from __future__ import absolute_import

from .strings import STRINGS

LANGUAGES = (("ko", u"한국어"), ("en", u"English"), ("ja", u"日本語"))
DEFAULT_LANGUAGE = "en"   # 처음 언어(공유 설정 common/language.INITIAL과 같게)
# 언어 설정은 세 도구가 공유한다(optionVar "RigBuilder_Language"). 예전 "riso_picker_language"는
# 공유 값이 없을 때 한 번 옮겨 온다 — common/language.py.
from ...common import language as _shared


def get_language():
    """지금 언어 — Body Rig·Retarget과 공유(riso_rig/common/language.py)."""
    return _shared.get_language()


def set_language(code):
    if code not in dict(LANGUAGES):
        return
    _shared.set_language(code)


def tr(key, **kwargs):
    entry = STRINGS.get(key)
    if entry is None:
        return key
    text = entry.get(get_language()) or entry.get("en") or key
    if kwargs:
        try:
            return text.format(**kwargs)
        except (KeyError, IndexError):
            return text
    return text
