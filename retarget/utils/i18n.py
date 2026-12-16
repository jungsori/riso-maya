# -*- coding: utf-8 -*-
"""
utils/i18n.py — 다국어(한국어 · English · 日本語). RISO Rig의 i18n.py와 같은 구현.
· 언어 optionVar를 RISO와 공유한다 — 한쪽에서 바꾸면 두 도구가 같이 바뀐다.

· 열쇠는 지금의 한국어 문장 그대로다. 코드의 문자열을 tr("…")로 감싸기만 하면 되고,
  번역이 없으면 한국어가 그대로 나온다(안전).
· 변수가 든 문장은 tr("{n}개 생성", n=n)처럼 자리표시를 쓴다.
· 고른 언어는 Maya optionVar("RigBuilder_Language")에 저장한다. Maya 환경설정
  (userPrefs.mel)에 들어가서 Maya를 껐다 켜도 유지되고, 씬 파일과는 무관하다.
  환경변수는 건드리지 않는다.
· 번역표: i18n_en.py, i18n_ja.py — {한국어 문장: 번역}.
"""

# 언어 상태(무슨 언어인지·저장·읽기)는 세 도구가 공유한다 — riso_rig/common/language.py.
# 이 파일은 자기 번역표(i18n_en·i18n_ja)와 tr()만 맡는다.
from ...common.language import (  # noqa: F401  — 예전 이름 그대로 쓰는 코드를 위해 다시 내보냄
    DEFAULT, LANGUAGES, OPTION_VAR, get_language, reset_cache, set_language)

_tables = {}


def _table(code: str) -> dict:
    if code not in _tables:
        try:
            if code == "en":
                from . import i18n_en as m
            elif code == "ja":
                from . import i18n_ja as m
            else:
                m = None
            _tables[code] = dict(getattr(m, "STRINGS", {}) or {}) if m else {}
        except Exception:  # noqa: BLE001
            _tables[code] = {}
    return _tables[code]


def tr(text: str, **kw) -> str:
    """text(한국어 문장)를 지금 언어로. 번역이 없으면 한국어 그대로. kw는 {자리표시}에 채운다."""
    lang = get_language()
    s = text if lang == DEFAULT else _table(lang).get(text, text)
    if kw:
        try:
            return s.format(**kw)
        except Exception:  # noqa: BLE001 — 번역문 자리표시가 어긋나도 원문으로
            return text.format(**kw)
    return s
