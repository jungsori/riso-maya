# -*- coding: utf-8 -*-
"""core/manifest.py — RISO Picker가 읽는 빌드 내역. rig_GRP 속성 방식(B안).

설계 문서: "RISO Rig 매니페스트 — 피커 연동 계획".
· 별도 노드·JSON 없이 `rig_GRP`에 문자열 속성으로 남긴다. Attribute Editor의 Extra Attributes에서
  사람이 읽을 수 있고, 채널 박스에는 나오지 않는다(키 불가, 잠금).
· 이름 규칙은 RISO 안에서만 동적으로 처리하고(builder/manifest_collect.py), 여기에는 결과 이름만 쓴다.
  피커는 규칙을 몰라도 속성의 이름을 그대로 선택하면 된다.
· 속성 이름은 영문 소문자 + `riso_` 접두. 여러 이름은 띄어쓰기 하나로 구분.
    riso_rig(bool) · riso_version · riso_skeleton_source · riso_hierarchy · riso_up_axis("Z"·"Y")
    riso_parts = "arm_l arm_r leg_l …"
    riso_{부위}_{역할} = "컨트롤 이름들"           예) riso_arm_l_fk, riso_arm_l_pv, riso_spine_ik
    riso_{부위}_switch = "컨트롤.속성"            예) riso_arm_l_switch = "hand_l_Set_CTRL.IKFK"
    riso_{부위}_vis = "Master_Set_CTRL 속성"      예) riso_arm_l_vis = "L_arm"
    riso_finger_{lr}_{손가락}_{역할}              예) riso_finger_l_index_fk
    riso_finger_{lr}_fingers = "thumb index …"     역할을 쓴 손가락 키 목록(키·역할 경계를 위해)
    riso_global_{역할}                            예) riso_global_cog, riso_global_set_parent,
                                                     riso_global_global_scale = "root_CTRL.Global_Scale"
    riso_addbone_groups · riso_addbone_{그룹}_set · riso_addbone_{그룹}_chains · riso_addbone_{그룹}_{사슬}_{fk|ik|switch}
    riso_master_set_attrs · riso_other
· Deform(Head Lattice 등)은 그 Deform 도구의 컨트롤 그룹에 riso_deform(bool) · riso_deform_kind ·
  riso_deform_mode · riso_deform_mesh · riso_deform_ctrls. 그룹을 지우면 같이 사라진다.
"""

RIG_GROUP = "rig_GRP"
PREFIX = "riso_"
ATTR_MARK = "riso_rig"
ATTR_DEFORM_MARK = "riso_deform"
SEP = " "


class ManifestData(object):
    """부위·역할·컨트롤 이름을 모으고 번호로 바꾼다(순수)."""

    def __init__(self):
        self.globals = {}            # 역할 → 이름
        self.global_attrs = {}       # 역할 → {"ctrl": 이름, "attr": 속성}
        self.parts = []              # [{"id","kind","side","vis","switch","roles":{역할:[이름]}, ...}]
        self._part_by_id = {}
        self.addbone = []            # [{"group","set","chains":[...]}]
        self.master_set_attrs = []
        self.extra_other = []        # 규칙이 일부러 other로 보내는 이름(지원하지 않는 구조 등)

    # ── 모으기 ──
    def set_global(self, role, name):
        if name:
            self.globals[role] = name

    def set_global_attr(self, role, ctrl, attr):
        if ctrl and attr:
            self.global_attrs[role] = {"ctrl": ctrl, "attr": attr}

    def part(self, pid, kind, side="c"):
        p = self._part_by_id.get(pid)
        if p is None:
            p = {"id": pid, "kind": kind, "side": side.lower(), "roles": {}}
            self._part_by_id[pid] = p
            self.parts.append(p)
        return p

    @staticmethod
    def add_role(part, role, names):
        lst = part["roles"].setdefault(role, [])
        for n in names:
            if n and n not in lst:
                lst.append(n)

    @staticmethod
    def set_switch(part, ctrl, attr, fk=0, ik=1):
        part["switch"] = {"ctrl": ctrl, "attr": attr, "fk": fk, "ik": ik}

    @staticmethod
    def set_vis(part, attr):
        if attr:
            part["vis"] = attr

    @staticmethod
    def add_finger(part, finger, role, names):
        f = part.setdefault("fingers", {}).setdefault(finger, {})
        lst = f.setdefault(role, [])
        for n in names:
            if n and n not in lst:
                lst.append(n)

    def addbone_group(self, group, set_ctrl):
        for g in self.addbone:
            if g["group"] == group:
                return g
        g = {"group": group, "set": set_ctrl, "chains": []}
        self.addbone.append(g)
        return g

    # ── 속성으로 바꾸기 ──
    def to_attrs(self, scene_ctrls, exclude=()):
        """scene_ctrls: 장면의 컨트롤 짧은 이름들(순서 유지). exclude: Deform 쪽 컨트롤(other에서 뺌).
        → (attrs{속성 이름: 문자열}, used(역할에 쓰인 이름), missing, other)
        · 장면에 없는 이름은 버리고 missing에 남긴다.  · 어느 역할에도 안 잡힌 장면 컨트롤은 other."""
        present = set(scene_ctrls)
        used, missing, attrs = [], [], {}

        def keep(names):
            out = []
            for n in names:
                if not n:
                    continue
                if n not in present:
                    if n not in missing:
                        missing.append(n)
                    continue
                out.append(n)
                if n not in used:
                    used.append(n)
            return out

        def put(key, names):
            names = keep(names)
            if names:
                attrs[PREFIX + key] = SEP.join(names)
            return names

        for role, name in self.globals.items():
            put("global_" + role, [name])
        for role, v in self.global_attrs.items():
            if keep([v["ctrl"]]):
                attrs[PREFIX + "global_" + role] = "%s.%s" % (v["ctrl"], v["attr"])
        part_ids = []
        for p in self.parts:
            pid, wrote = p["id"], False
            for role, names in p["roles"].items():
                wrote |= bool(put("%s_%s" % (pid, role), names))
            fingers = []                       # 역할을 하나 이상 쓴 손가락 키(빌드가 모은 순서)
            for fname, frs in p.get("fingers", {}).items():
                f_wrote = False
                for role, names in frs.items():
                    f_wrote |= bool(put("%s_%s_%s" % (pid, fname, role), names))
                if f_wrote:
                    fingers.append(fname)
                wrote |= f_wrote
            if not wrote:
                continue
            part_ids.append(pid)
            # 손가락 키 목록 — 키에 밑줄이 있으면(extra_tip 등) 속성 이름만으로는 키·역할 경계가
            # 모호하므로, 피커는 이 목록의 키로 riso_{부위}_{키}_{역할}을 조립해 읽는다
            if fingers:
                attrs[PREFIX + pid + "_fingers"] = SEP.join(fingers)
            sw = p.get("switch")
            if sw and keep([sw["ctrl"]]):
                attrs[PREFIX + pid + "_switch"] = "%s.%s" % (sw["ctrl"], sw["attr"])
            if p.get("vis"):
                attrs[PREFIX + pid + "_vis"] = p["vis"]
        if part_ids:
            attrs[PREFIX + "parts"] = SEP.join(part_ids)
        groups = []
        for g in self.addbone:
            gk, chains = g["group"], []
            set_ok = bool(g.get("set")) and bool(keep([g["set"]]))
            for c in g["chains"]:
                wrote = False
                for role in ("fk", "ik"):
                    wrote |= bool(put("addbone_%s_%s_%s" % (gk, c["name"], role), c.get(role, [])))
                if not wrote:
                    continue
                chains.append(c["name"])
                if c.get("switch") and set_ok:
                    attrs[PREFIX + "addbone_%s_%s_switch" % (gk, c["name"])] = "%s.%s" % (g["set"], c["switch"])
            if chains:
                groups.append(gk)
                attrs[PREFIX + "addbone_%s_chains" % gk] = SEP.join(chains)
                if set_ok:
                    attrs[PREFIX + "addbone_%s_set" % gk] = g["set"]
        if groups:
            attrs[PREFIX + "addbone_groups"] = SEP.join(groups)
        if self.master_set_attrs:
            attrs[PREFIX + "master_set_attrs"] = SEP.join(self.master_set_attrs)
        excl = set(exclude)
        other = [n for n in scene_ctrls if n not in used and n not in excl]
        other += [n for n in self.extra_other if n in present and n not in used and n not in other and n not in excl]
        if other:
            attrs[PREFIX + "other"] = SEP.join(other)
        return attrs, used, missing, other


# ── Maya 동작 ─────────────────────────────────────────────────────────
def _riso_attrs(node):
    import maya.cmds as cmds
    return [a for a in (cmds.listAttr(node, userDefined=True) or []) if a.startswith(PREFIX)]


def delete_rig_attrs(node=RIG_GROUP):
    """node의 riso_ 속성을 모두 지운다(다시 쓰기 전·리그 초기화)."""
    import maya.cmds as cmds
    if not cmds.objExists(node):
        return
    for a in _riso_attrs(node):
        cmds.setAttr("%s.%s" % (node, a), lock=False)
        cmds.deleteAttr(node, attribute=a)


def _add_string(node, name, value):
    import maya.cmds as cmds
    cmds.addAttr(node, longName=name, dataType="string")
    cmds.setAttr("%s.%s" % (node, name), value, type="string")
    cmds.setAttr("%s.%s" % (node, name), lock=True)


def write_rig_attrs(attrs, risoversion, skeleton_source, hierarchy, node=RIG_GROUP):
    """rig_GRP에 판별 속성 + attrs를 새로 쓴다(있던 riso_ 속성은 지우고). → 쓴 속성 수."""
    import maya.cmds as cmds
    if not cmds.objExists(node):
        return 0
    delete_rig_attrs(node)
    cmds.addAttr(node, longName=ATTR_MARK, attributeType="bool", defaultValue=True)
    cmds.setAttr("%s.%s" % (node, ATTR_MARK), lock=True)
    _add_string(node, PREFIX + "version", risoversion or "")
    _add_string(node, PREFIX + "skeleton_source", skeleton_source or "")
    _add_string(node, PREFIX + "hierarchy", hierarchy or "")
    for k in sorted(attrs):
        _add_string(node, k, attrs[k])
    return len(attrs) + 4


def read_rig_attrs(node=RIG_GROUP):
    """{속성 이름: 값} — 시험·점검용."""
    import maya.cmds as cmds
    return dict((a, cmds.getAttr("%s.%s" % (node, a))) for a in _riso_attrs(node))


def write_deform_attrs(group, kind, mode, mesh, ctrls, risoversion):
    """Deform 도구의 컨트롤 그룹에 속성을 쓴다(그룹을 지우면 같이 사라짐)."""
    import maya.cmds as cmds
    if not cmds.objExists(group):
        return
    delete_rig_attrs(group)
    cmds.addAttr(group, longName=ATTR_DEFORM_MARK, attributeType="bool", defaultValue=True)
    cmds.setAttr("%s.%s" % (group, ATTR_DEFORM_MARK), lock=True)
    _add_string(group, PREFIX + "deform_kind", kind)
    cmds.addAttr(group, longName=PREFIX + "deform_mode", attributeType="long", defaultValue=int(mode))
    cmds.setAttr("%s.%s" % (group, PREFIX + "deform_mode"), lock=True)
    _add_string(group, PREFIX + "deform_mesh", mesh or "")
    _add_string(group, PREFIX + "deform_ctrls", SEP.join(ctrls))
    _add_string(group, PREFIX + "version", risoversion or "")


def deform_ctrls_in_scene():
    """riso_deform 표식이 있는 그룹들의 컨트롤 이름(바디 other에서 빼기용)."""
    import maya.cmds as cmds
    out = []
    for g in cmds.ls("*." + ATTR_DEFORM_MARK, objectsOnly=True, recursive=True) or []:
        v = cmds.getAttr("%s.%sdeform_ctrls" % (g, PREFIX)) if cmds.attributeQuery(
            PREFIX + "deform_ctrls", node=g, exists=True) else ""
        out += [n for n in (v or "").split(SEP) if n]
    return out
