# -*- coding: utf-8 -*-
"""네임스페이스 처리. 컴포넌트 표기(.vtx[0:5])의 ':'는 건드리지 않습니다."""
from __future__ import absolute_import


def _split_node(name):
    node, dot, comp = name.partition(".")
    return node, dot + comp


def strip_namespace(name):
    """'|a:grp|a:ctrl' -> '|grp|ctrl', 'a:b:ctrl' -> 'ctrl'."""
    node, comp = _split_node(name)
    parts = [seg.rsplit(":", 1)[-1] for seg in node.split("|")]
    return "|".join(parts) + comp


def apply_namespace(name, namespace):
    """'|grp|ctrl' + 'ns' -> '|ns:grp|ns:ctrl'. namespace가 비면 그대로."""
    namespace = (namespace or "").strip(":")
    if not namespace:
        return name
    node, comp = _split_node(name)
    parts = [(namespace + ":" + seg) if seg else seg for seg in node.split("|")]
    return "|".join(parts) + comp


def namespace_of(name):
    """노드 이름의 네임스페이스. 없으면 ''."""
    node, _ = _split_node(name)
    leaf = node.split("|")[-1]
    if ":" not in leaf:
        return ""
    return leaf.rsplit(":", 1)[0]


def leaf_name(name):
    """'|grp|ns:ctrl' -> 'ctrl' (버튼 기본 라벨용)."""
    node, _ = _split_node(name)
    return node.split("|")[-1].rsplit(":", 1)[-1]


def unique(names):
    """순서를 유지하며 중복 제거."""
    seen = set()
    out = []
    for name in names:
        if name not in seen:
            seen.add(name)
            out.append(name)
    return out
