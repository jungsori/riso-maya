# -*- coding: utf-8 -*-
"""장면에서 RISO 리그를 찾습니다 (Maya 의존).

- rig_GRP : riso_rig 표식이 있는 노드. 네임스페이스마다 하나.
- Deform  : riso_deform 표식이 있는 그룹. 같은 네임스페이스의 리그에 묶습니다.
네임스페이스는 콜론 없이('c1', 'a:b') 다룹니다 — 피커의 다른 부분과 같은 표기입니다.
"""
from __future__ import absolute_import

import maya.cmds as cmds

from ..core import naming
from . import reader

MARK = "riso_rig"
DEFORM_MARK = "riso_deform"


def _read_attrs(node):
    out = {}
    for attr in cmds.listAttr(node, userDefined=True) or []:
        if attr.startswith(reader.PREFIX):
            try:
                out[attr] = cmds.getAttr("%s.%s" % (node, attr))
            except (RuntimeError, ValueError):
                pass
    return out


def _marked(mark):
    nodes = cmds.ls("*." + mark, recursive=True, objectsOnly=True, long=True) or []
    return naming.unique(nodes)


def find_rigs():
    """→ [RisoRig] (네임스페이스 이름순). 표식이 없으면 빈 목록."""
    deforms = {}
    for node in _marked(DEFORM_MARK):
        ns = naming.namespace_of(node)
        deforms.setdefault(ns, []).append(reader.RisoDeform(node, ns, _read_attrs(node)))

    rigs = []
    for node in _marked(MARK):
        ns = naming.namespace_of(node)
        rig = reader.parse(_read_attrs(node), namespace=ns, node=node)
        rig.deforms = deforms.get(ns, [])
        rigs.append(rig)
    rigs.sort(key=lambda r: r.namespace)
    return rigs


def find_rig(namespace):
    """해당 네임스페이스의 리그. 없으면 None. 같은 네임스페이스에 둘 이상이면 첫 번째."""
    namespace = (namespace or "").strip(":")
    for rig in find_rigs():
        if rig.namespace == namespace:
            return rig
    return None


def rig_file(node):
    """리그 노드가 레퍼런스면 그 파일 경로(복사 번호 없이), 아니면 None."""
    try:
        if not cmds.referenceQuery(node, isNodeReferenced=True):
            return None
        return cmds.referenceQuery(node, filename=True, withoutCopyNumber=True)
    except RuntimeError:
        return None
