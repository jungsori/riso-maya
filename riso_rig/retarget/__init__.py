# -*- coding: utf-8 -*-
"""
RISO Retarget — Mixamo 애니메이션 FBX를 RISO Rig로 빌드한 리그의 컨트롤(FK·COG·IK)에 굽는 독립 플러그인.
이 파일은 아무것도 미리 불러오지 않는다(RISO와 같은 규칙 — 패키지만 가져와도 Maya·Qt가 필요 없게).

구조
  core/naming.py    이름 규칙(순수)        core/mathutil.py  계산(순수)
  core/fbxinfo.py   FBX 프레임 속도 읽기(순수, 가져오기 전에)
  core/retarget.py  리타겟 본체(Maya)      ui/retarget_ui.py 창(PySide2·6, 도킹)
  utils/i18n.py     다국어(RISO와 같은 optionVar 공유)

RISO Rig와의 이름 약속(RISO 쪽에서 바꾸면 여기도 함께 고쳐야 한다)
  root_CTRL / COG_CTRL / Master_CTRL / Pelvis_CTRL, {뼈}_FK_CTRL / {뼈}_CTRL,
  foot_l_IK_CTRL · foot_PV_l_IK_CTRL · foot_l_Set_CTRL(손은 hand_…), IKFK(0=FK, 1=IK), Stretch,
  Mixamo ①의 Hips → Pelvis 개명, MIXAMO_BASE_RENAME_MAP(core/naming.py의 _MX_BASE 복사본)
"""

from ..version import __version__  # noqa: F401,E402 — 패키지 하나의 버전(riso_rig/version.py)
