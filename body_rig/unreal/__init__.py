# -*- coding: utf-8 -*-
"""body_rig/unreal — 빌드한 RISO 리그를 언리얼 컨트롤릭 빌드 스크립트(.py) 하나로 내보냅니다.

· rig_export.py        : 리그 데이터 모으기(rig_GRP의 riso_ 속성·장면) → .py 하나로 저장
· riso_unreal_build.py : 언리얼 빌더 원본(틀). 내보낼 때 RIG_DATA 한 줄만 리그 데이터로 바꿉니다.
                         Maya에서는 불러오지 않고 글자로만 읽습니다.
"""
