# -*- coding: utf-8 -*-
"""피커 데이터 모델.

- 대상 이름은 네임스페이스 없이 저장합니다. 실행 시 bridge에서 붙입니다.
- 모르는 키는 extra에 보관했다가 그대로 다시 저장합니다(상위 버전 호환용).
"""
from __future__ import absolute_import

import copy

SCHEMA_VERSION = 1

DEFAULT_COLOR = "#6E7F99"
DEFAULT_SIZE = (64.0, 22.0)
DEFAULT_PAGE_NAME = "Main"

_ITEM_KEYS = ("id", "label", "targets", "pos", "size", "color", "shape", "action", "color_link", "user")
_PAGE_KEYS = ("name", "items", "background")
_DOC_KEYS = ("version", "pages")


def _pair(value, default):
    try:
        return (float(value[0]), float(value[1]))
    except (TypeError, IndexError, ValueError):
        return (float(default[0]), float(default[1]))


def _extra(data, known):
    return dict((k, copy.deepcopy(v)) for k, v in data.items() if k not in known)


class PickerItem(object):
    """피커 버튼 하나."""

    def __init__(self, item_id, label="", targets=None, pos=(0.0, 0.0),
                 size=DEFAULT_SIZE, color=DEFAULT_COLOR, shape="rect",
                 action="select", extra=None, color_link=False, user=False):
        self.id = str(item_id)
        self.label = label or ""
        self.targets = [str(t) for t in (targets or [])]
        self.pos = _pair(pos, (0.0, 0.0))
        self.size = _pair(size, DEFAULT_SIZE)
        self.color = color or DEFAULT_COLOR
        self.shape = shape or "rect"
        self.action = action or "select"
        self.extra = dict(extra or {})
        # True면 버튼 색을 대상 컨트롤(첫 번째)의 실제 색에서 가져옵니다. color는 못 읽을 때 쓰는 대체 색.
        self.color_link = bool(color_link)
        # True면 사용자가 직접 만든 버튼. RISO 피커를 다시 만들어도 옮겨 와서 남깁니다.
        self.user = bool(user)

    def to_dict(self):
        data = copy.deepcopy(self.extra)
        data.update({
            "id": self.id,
            "label": self.label,
            "targets": list(self.targets),
            "pos": [self.pos[0], self.pos[1]],
            "size": [self.size[0], self.size[1]],
            "color": self.color,
            "shape": self.shape,
            "action": self.action,
        })
        if self.color_link:
            data["color_link"] = True
        if self.user:
            data["user"] = True
        return data

    @classmethod
    def from_dict(cls, data):
        return cls(
            item_id=data["id"],
            label=data.get("label", ""),
            targets=data.get("targets", []),
            pos=data.get("pos", (0.0, 0.0)),
            size=data.get("size", DEFAULT_SIZE),
            color=data.get("color", DEFAULT_COLOR),
            shape=data.get("shape", "rect"),
            action=data.get("action", "select"),
            extra=_extra(data, _ITEM_KEYS),
            color_link=bool(data.get("color_link", False)),
            user=bool(data.get("user", False)),
        )


class PickerPage(object):
    """피커 페이지 하나.

    background: 버튼 뒤에 그리는 선택되지 않는 도형 목록(실루엣 등).
      {"type": "circle", "c": [x, y], "r": 30}
      {"type": "line", "p1": [x, y], "p2": [x, y], "width": 22}
      {"type": "rect", "rect": [x, y, w, h], "radius": 26}
    모르는 type은 그리지 않고 그대로 보존합니다.
    """

    def __init__(self, name=DEFAULT_PAGE_NAME, items=None, extra=None, background=None):
        self.name = name or DEFAULT_PAGE_NAME
        self.items = list(items or [])
        self.extra = dict(extra or {})
        self.background = [dict(b) for b in (background or []) if isinstance(b, dict)]

    def find(self, item_id):
        for item in self.items:
            if item.id == item_id:
                return item
        return None

    def remove(self, item_id):
        before = len(self.items)
        self.items = [i for i in self.items if i.id != item_id]
        return len(self.items) != before

    def to_dict(self):
        data = copy.deepcopy(self.extra)
        data.update({"name": self.name, "items": [i.to_dict() for i in self.items]})
        if self.background:
            data["background"] = copy.deepcopy(self.background)
        return data

    @classmethod
    def from_dict(cls, data):
        return cls(
            name=data.get("name", DEFAULT_PAGE_NAME),
            items=[PickerItem.from_dict(i) for i in data.get("items", [])],
            extra=_extra(data, _PAGE_KEYS),
            background=data.get("background") if isinstance(data.get("background"), list) else None,
        )


class PickerDocument(object):
    """피커 파일 하나 전체."""

    def __init__(self, pages=None, extra=None):
        self.pages = list(pages or []) or [PickerPage()]
        self.extra = dict(extra or {})

    @classmethod
    def new(cls):
        return cls([PickerPage()])

    @property
    def current_page(self):
        return self.pages[0]

    def all_items(self):
        for page in self.pages:
            for item in page.items:
                yield item

    def next_item_id(self):
        highest = 0
        for item in self.all_items():
            if item.id.startswith("item_"):
                try:
                    highest = max(highest, int(item.id[5:]))
                except ValueError:
                    pass
        return "item_%04d" % (highest + 1)

    def to_dict(self):
        data = copy.deepcopy(self.extra)
        data.update({
            "version": SCHEMA_VERSION,
            "pages": [p.to_dict() for p in self.pages],
        })
        return data

    @classmethod
    def from_dict(cls, data):
        return cls(
            pages=[PickerPage.from_dict(p) for p in data.get("pages", [])],
            extra=_extra(data, _DOC_KEYS),
        )
