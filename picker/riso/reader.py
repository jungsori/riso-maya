# -*- coding: utf-8 -*-
"""riso_ 속성 dict → 구조화된 리그 정보 (순수 Python).

원칙(인수인계 문서):
- 역할은 고정 이름 목록으로 정확히 조회합니다. 속성 이름을 잘라 추측하지 않습니다.
- 손가락은 riso_finger_{lr}_fingers 의 키로, Addbone은 _groups / _chains 로 조립합니다.
- 모르는 속성은 무시합니다(속성을 더하는 변경은 riso_version 그대로라서).
- riso_version 앞자리가 SUPPORTED_MAJOR 보다 크면 supported=False.
"""
from __future__ import absolute_import

PREFIX = "riso_"
SUPPORTED_MAJOR = 1          # RISO 1.0.0부터 앞자리 1 — 0.x로 빌드한 예전 리그도 그대로 읽힌다

# 부위 역할(고정 약속). 부위 종류별로 나눌 필요 없이 있으면 읽습니다.
PART_ROLES = ("clavicle", "fk", "ik", "ik_mid", "ik_root", "pv", "set", "twist",
              "finger_anim", "toe", "anim", "neck", "head", "all", "l", "r")
FINGER_ROLES = ("fk", "ik", "pv")


def _names(value):
    return [n for n in (value or "").split() if n]


def version_major(version):
    try:
        return int(str(version).strip().split(".")[0])
    except (TypeError, ValueError):
        return None


class RisoPart(object):
    def __init__(self, pid):
        self.id = pid
        if pid.endswith("_l"):
            self.side = "l"
        elif pid.endswith("_r"):
            self.side = "r"
        else:
            self.side = "c"
        self.kind = pid[:-2] if self.side != "c" else pid
        self.roles = {}       # 역할 -> [이름]
        self.fingers = []     # [(키, {역할: [이름]})]  riso_..._fingers 순서
        self.switch = None    # "컨트롤.속성"
        self.vis = None       # Master_Set 컨트롤의 속성 이름


class RisoChain(object):
    def __init__(self, name):
        self.name = name
        self.fk = []
        self.ik = []
        self.switch = None


class RisoAddboneGroup(object):
    def __init__(self, name):
        self.name = name
        self.set = None
        self.chains = []


class RisoDeform(object):
    def __init__(self, node, namespace, attrs):
        self.node = node
        self.namespace = namespace
        self.kind = attrs.get(PREFIX + "deform_kind") or ""
        self.mode = attrs.get(PREFIX + "deform_mode")
        self.mesh = attrs.get(PREFIX + "deform_mesh") or ""
        self.ctrls = _names(attrs.get(PREFIX + "deform_ctrls"))
        self.version = str(attrs.get(PREFIX + "version") or "")


class RisoRig(object):
    def __init__(self, namespace="", node=""):
        self.namespace = namespace
        self.node = node
        self.version = ""
        self.supported = True
        self.skeleton_source = ""
        self.hierarchy = ""
        self.parts = []           # [RisoPart] riso_parts 순서
        self.globals = {}         # 역할 -> [이름]
        self.global_plugs = {}    # 역할 -> "컨트롤.속성" (global_scale 등)
        self.addbone = []         # [RisoAddboneGroup]
        self.master_set_attrs = []
        self.other = []
        self.deforms = []         # [RisoDeform] 같은 네임스페이스

    def part(self, pid):
        for p in self.parts:
            if p.id == pid:
                return p
        return None

    def all_controls(self):
        """기록된 모든 컨트롤 이름(중복 없이). 시험·점검용."""
        out, seen = [], set()

        def add(names):
            for n in names:
                if n not in seen:
                    seen.add(n)
                    out.append(n)
        for names in self.globals.values():
            add(names)
        for p in self.parts:
            for names in p.roles.values():
                add(names)
            for _key, roles in p.fingers:
                for names in roles.values():
                    add(names)
        for g in self.addbone:
            add([g.set] if g.set else [])
            for c in g.chains:
                add(c.fk)
                add(c.ik)
        add(self.other)
        for d in self.deforms:
            add(d.ctrls)
        return out


def parse(attrs, namespace="", node=""):
    """attrs: {속성 이름: 값} (rig_GRP의 riso_ 속성 전부)."""
    get = lambda key: attrs.get(PREFIX + key)  # noqa: E731
    rig = RisoRig(namespace, node)
    rig.version = str(get("version") or "")
    major = version_major(rig.version)
    rig.supported = major is not None and major <= SUPPORTED_MAJOR
    rig.skeleton_source = get("skeleton_source") or ""
    rig.hierarchy = get("hierarchy") or ""

    # 전역: riso_global_{역할}. 값에 '.'이 있으면 컨트롤.속성
    head = PREFIX + "global_"
    for key in sorted(attrs):
        if not key.startswith(head):
            continue
        role, value = key[len(head):], attrs[key] or ""
        if "." in value:
            rig.global_plugs[role] = value
        else:
            rig.globals[role] = _names(value)

    # 부위
    for pid in _names(get("parts")):
        part = RisoPart(pid)
        for role in PART_ROLES:
            names = _names(get("%s_%s" % (pid, role)))
            if names:
                part.roles[role] = names
        for key in _names(get("%s_fingers" % pid)):
            roles = {}
            for role in FINGER_ROLES:
                names = _names(get("%s_%s_%s" % (pid, key, role)))
                if names:
                    roles[role] = names
            if roles:
                part.fingers.append((key, roles))
        part.switch = get("%s_switch" % pid) or None
        part.vis = get("%s_vis" % pid) or None
        rig.parts.append(part)

    # Addbone
    for gname in _names(get("addbone_groups")):
        group = RisoAddboneGroup(gname)
        group.set = get("addbone_%s_set" % gname) or None
        for cname in _names(get("addbone_%s_chains" % gname)):
            chain = RisoChain(cname)
            chain.fk = _names(get("addbone_%s_%s_fk" % (gname, cname)))
            chain.ik = _names(get("addbone_%s_%s_ik" % (gname, cname)))
            chain.switch = get("addbone_%s_%s_switch" % (gname, cname)) or None
            if chain.fk or chain.ik:
                group.chains.append(chain)
        if group.chains:
            rig.addbone.append(group)

    rig.master_set_attrs = _names(get("master_set_attrs"))
    rig.other = _names(get("other"))
    return rig
