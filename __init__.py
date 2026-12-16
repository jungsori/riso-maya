# -*- coding: utf-8 -*-
"""RISO — Maya 리깅 도구 묶음(제작: Sori).

  body_rig/   RISO Body Rig — 스켈레톤 분석·일반화·컨트롤 빌드
  retarget/   RISO Retarget — Mixamo 애니메이션 FBX를 RISO 리그에 굽기
  picker/     RISO Picker   — 애니메이션 피커(RISO 리그의 rig_GRP 속성을 읽음)
  common/     세 도구가 같이 쓰는 것(언어 설정, PySide2·6 호환)
  install/    install_riso.mel — 뷰포트에 끌어다 놓으면 선택한 셸프 탭에 버튼 3개

실행(셸프 버튼이 부르는 것과 같음):
    import riso_rig; riso_rig.show_body_rig()
    import riso_rig; riso_rig.show_retarget()
    import riso_rig; riso_rig.show_picker()

여기서는 아무것도 미리 불러오지 않는다 — 패키지만 가져와도 Maya·Qt가 필요 없게.
"""
from .version import RISO_VERSION, __version__  # noqa: F401


def show_body_rig():
    """RISO Body Rig 창."""
    from .body_rig.ui import rig_builder_ui
    return rig_builder_ui.show()


def show_retarget():
    """RISO Retarget 창."""
    from .retarget.ui import retarget_ui
    return retarget_ui.show()


def show_picker():
    """RISO Picker 창."""
    from . import picker
    return picker.show()
