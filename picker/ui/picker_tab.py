# -*- coding: utf-8 -*-
"""탭 하나의 상태. 탭은 사용자가 직접 만들고, 네임스페이스를 고르면 그 네임스페이스의
RISO 리그를 찾아 연결합니다(리그가 없으면 직접 버튼을 만드는 빈 판)."""
from __future__ import absolute_import

import itertools
import os

from ..core.model import PickerDocument

_STATE_IDS = itertools.count(1)


def new_state_id():
    return next(_STATE_IDS)

class PickerTab(object):
    def __init__(self, namespace="", doc=None, path=None):
        self.doc = doc or PickerDocument.new()
        self.namespace = namespace or ""
        self.path = path            # 저장 위치(RISO 피커는 리그 파일 옆 기본 경로)
        self.dirty = False
        self.page_index = 0
        self.rig = None             # 이 네임스페이스의 RisoRig(없으면 None)
        self.missing = False        # RISO 피커인데 리그가 장면에 없음(언로드·삭제)
        self.unsupported = False    # 더 새로운 RISO 버전
        self.stale = []             # riso.sync.check 결과
        self.default_name = ""      # Picker1, Picker2 … (창이 정해 줌)
        self.custom_name = None     # 사용자가 바꾼 탭 이름
        # 피커 전용 되돌리기: [(문서 JSON, 페이지, 상태 번호)]. 저장 여부는 상태 번호로 판단
        self.undo = []
        self.redo = []
        self.state_id = new_state_id()
        self.saved_id = self.state_id

    @property
    def is_riso(self):
        """RISO 리그에 연결됐거나, RISO 리그로 만든 피커인지."""
        return self.rig is not None or bool(self.doc.extra.get("riso"))

    def display_name(self):
        """탭 이름: 사용자 이름 > 네임스페이스 > (직접 연 파일) 파일 이름 > 기본 이름."""
        if self.custom_name:
            return self.custom_name
        if self.namespace:
            return self.namespace
        if self.path and not self.is_riso:
            return os.path.splitext(os.path.basename(self.path))[0]
        return self.default_name

    def title(self, tr=None):
        return self.display_name() + (" *" if self.dirty else "")
