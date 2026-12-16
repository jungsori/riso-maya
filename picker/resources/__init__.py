# -*- coding: utf-8 -*-
"""피커에 같이 들어가는 리소스(기본 배경 SVG 등)."""
import os

RESOURCE_DIR = os.path.dirname(os.path.abspath(__file__))


def path(name):
    """리소스 파일 경로. 이름에 경로 구분자가 있으면 거부합니다(패키지 밖 파일 차단)."""
    if not name or os.path.basename(name) != name:
        return None
    full = os.path.join(RESOURCE_DIR, name)
    return full if os.path.isfile(full) else None
