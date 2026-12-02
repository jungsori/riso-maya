# -*- coding: utf-8 -*-
"""RISO 패키지 하나의 버전 — Body Rig·Retarget·Picker가 모두 이 값을 쓴다.
리그의 rig_GRP.riso_version에도 이 값이 들어가고, Picker는 그 앞자리로 호환을 판단한다
(picker/riso/reader.py SUPPORTED_MAJOR — 앞자리를 올릴 때 함께 올릴 것)."""

RISO_VERSION = "1.0.0"
__version__ = RISO_VERSION
