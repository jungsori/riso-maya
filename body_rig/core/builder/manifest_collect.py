# -*- coding: utf-8 -*-
"""builder/manifest_collect.py — 빌드가 끝난 뒤 피커용 빌드 내역을 모아 rig_GRP 속성으로 쓴다(ManifestMixin).

원칙(설계 문서 "수집 방법"):
· 이름은 빌드가 정할 때 쓴 함수·값으로만 구한다 — `_get_limb_bone_names`, `_get_limb_guide_prefix`,
  `_resolve_tier_name`, 컴포넌트의 뼈 이름 + 빌드와 같은 접미. 규칙을 따로 베끼지 않는다.
· 두 방향으로 확인한다: 규칙으로 구한 이름 → 장면에 있는지(없으면 missing, 진단 로그),
  장면의 Ctrl_GRP 아래 커브 컨트롤 → 어느 역할에도 안 잡히면 other.
· 지원하지 않는 구조(팔 없는 손 `hand`, 따로 만든 발 `foot`)는 other.
· Deform(Head Lattice 등)이 riso_deform_ctrls로 가진 컨트롤은 other에서 뺀다.
"""

import maya.cmds as cmds

from .common import *  # noqa: F401,F403
from .. import manifest as _mf

try:
    from ....version import RISO_VERSION      # 패키지 최상위 riso_rig/version.py
except Exception:  # noqa: BLE001
    RISO_VERSION = "0.0"

_CTRL_ROOT = "Ctrl_GRP"
_FINGER_WORDS = ("thumb", "index", "middle", "ring", "pinky")


def _short(n):
    return n.split("|")[-1]


class ManifestMixin:

    # ── 장면 ──
    def _manifest_scene_ctrls(self):
        """Ctrl_GRP 아래(자신 포함 아님) 커브 셰이프를 가진 transform들의 짧은 이름(겹침 없이, 순서 유지)."""
        if not cmds.objExists(_CTRL_ROOT):
            return []
        shapes = cmds.listRelatives(_CTRL_ROOT, allDescendents=True, type="nurbsCurve", fullPath=True) or []
        out, seen = [], set()
        for s in shapes:
            if cmds.getAttr(s + ".intermediateObject"):
                continue
            t = (cmds.listRelatives(s, parent=True, fullPath=True) or [None])[0]
            if not t:
                continue
            n = _short(t)
            if n not in seen:
                seen.add(n)
                out.append(n)
        return out

    @staticmethod
    def _manifest_pick(cands, present):
        """후보 중 장면에 있는 첫 이름. 하나도 없으면 첫 후보(→ missing으로 보고)."""
        for c in cands:
            if c and c in present:
                return c
        return cands[0] if cands else None

    def _manifest_tier(self, which):
        try:
            return self._resolve_tier_name(which)
        except Exception:  # noqa: BLE001
            return None

    # ── 수집 ──
    def _collect_manifest(self, components):
        """→ (ManifestData, 장면 컨트롤 이름들)."""
        md = _mf.ManifestData()
        scene = self._manifest_scene_ctrls()
        present = set(scene)
        pick = lambda cands: self._manifest_pick(cands, present)  # noqa: E731
        t1, t2 = self._manifest_tier("tier1"), self._manifest_tier("tier2")
        joint_part = {}                     # 팔다리 뼈 짧은 이름 → 부위 id(트위스트·발가락 소속 찾기)
        ms = "Master_Set_CTRL"
        ms_attr = (lambda a: a if (cmds.objExists(ms) and cmds.attributeQuery(a, node=ms, exists=True)) else None)

        # 전역 — 루트·COG·Pelvis(계층 방식마다 이름이 다름: 뼈 이름 / tier 이름 후보)
        for comp in (c for c in components if c.comp_type == "root" and c.joints):
            s = _short(comp.joints[0])
            if comp.notes == "pelvis":
                md.set_global("pelvis", pick([f"{s}_CTRL"]))
                if f"{s}_sub_CTRL" in present:
                    md.set_global("pelvis_sub", f"{s}_sub_CTRL")
            elif comp.notes == "COG":
                base = [b for b in (t2, s) if b]
                md.set_global("cog", pick([f"{b}_CTRL" for b in base]))
                sub = pick([f"{b}_sub_CTRL" for b in base])
                if sub in present:
                    md.set_global("cog_sub", sub)
            else:
                base = [b for b in (t1, s) if b]
                md.set_global("tier1", pick([f"{b}_CTRL" for b in base]))
                sub = pick([f"{b}_sub_CTRL" for b in base])
                if sub in present:
                    md.set_global("tier1_sub", sub)
        if "cog" not in md.globals:         # 빌려온 COG(root–pelvis 계층)
            b = "COG" if (t2 in (None, "Pelvis")) else t2
            if f"{b}_CTRL" in present:
                md.set_global("cog", f"{b}_CTRL")
                if f"{b}_sub_CTRL" in present:
                    md.set_global("cog_sub", f"{b}_sub_CTRL")
        # Set_parent_CTRL은 ControlCurveFactory가 아니라 addbone.py에서 cmds.curve로 직접 만든다(고정 이름)
        for role, name in (("master_set", ms), ("addbone_set", "Addbone_Set_CTRL"), ("set_parent", "Set_parent_CTRL")):
            if name in present:
                md.set_global(role, name)
        for n in [md.globals.get("tier1")] + scene:
            if n and n in present and cmds.attributeQuery("Global_Scale", node=n, exists=True):
                md.set_global_attr("global_scale", n, "Global_Scale")
                break
        if cmds.objExists(ms):
            for a in cmds.listAttr(ms, userDefined=True) or []:
                if cmds.attributeQuery(a, node=ms, attributeType=True) in ("bool", "long", "short", "double", "float"):
                    md.master_set_attrs.append(a)

        # 팔다리 — 빌드 중 저장한 실제 뼈 이름과 Set·PV 접두(_get_limb_*)
        for comp in (c for c in components if c.comp_type == "limb" and c.name in ("arm", "leg")):
            lr, S = comp.side.lower(), comp.side.upper()
            p = md.part(f"{comp.name}_{lr}", comp.name, lr)
            md.set_vis(p, ms_attr(f"{S}_{comp.name}"))
            root, mid, end = self._get_limb_bone_names(comp.name, comp.side)
            for j in (_short(x) for x in comp.joints):
                joint_part[j] = p["id"]
                fore = comp.name == "leg" and any(t in j.lower() for t in ("ball", "toe"))
                if fore and f"{j}_CTRL" in present:
                    md.add_role(p, "toe", [f"{j}_CTRL"])
                else:
                    md.add_role(p, "fk", [f"{j}_FK_CTRL"])
            md.add_role(p, "ik", [f"{end}_IK_CTRL"])
            for role, b in (("ik_mid", mid), ("ik_root", root)):
                if b and f"{b}_IK_CTRL" in present:
                    md.add_role(p, role, [f"{b}_IK_CTRL"])
            pre = self._get_limb_guide_prefix(comp.name, comp.side)
            md.add_role(p, "pv", [f"{pre}_PV_{lr}_IK_CTRL"])
            set_ctrl = f"{pre}_{lr}_Set_CTRL"
            md.add_role(p, "set", [set_ctrl])
            if set_ctrl in present and cmds.attributeQuery("IKFK", node=set_ctrl, exists=True):
                md.set_switch(p, set_ctrl, "IKFK")
            if comp.name == "arm" and f"hand_{lr}_Finger_CTRL" in present:
                md.add_role(p, "finger_anim", [f"hand_{lr}_Finger_CTRL"])
        for comp in (c for c in components if c.comp_type == "limb" and c.name == "clavicle"):
            lr = comp.side.lower()
            p = md.part(f"arm_{lr}", "arm", lr)
            md.add_role(p, "clavicle", [f"{_short(j)}_CTRL" for j in comp.joints])

        def owner_part(jnt):
            """뼈의 위쪽으로 올라가며 처음 만나는 팔다리 뼈의 부위 id."""
            n = jnt
            while n:
                n = (cmds.listRelatives(n, parent=True, fullPath=True) or [None])[0]
                if n and _short(n) in joint_part:
                    return joint_part[_short(n)]
            return None

        # 트위스트·발가락(따로 컴포넌트) — 소속 팔다리를 계층으로 찾음. 없으면 other
        for comp in (c for c in components if c.comp_type in ("twist", "toe") and c.joints):
            names = [f"{_short(j)}_CTRL" for j in comp.joints]
            pid = owner_part(comp.joints[0])
            if pid:
                md.add_role(md.part(pid, pid.split("_")[0], pid.split("_")[-1]),
                            "twist" if comp.comp_type == "twist" else "toe", names)
            else:
                md.extra_other.extend(names)
        # 지원하지 않는 구조 → other
        for comp in (c for c in components if c.comp_type in ("hand", "foot")):
            md.extra_other.extend(f"{_short(j)}_CTRL" for j in comp.joints)

        # 손가락 — FK는 컴포넌트 뼈, IK·PV는 손가락 이름(_FINGER_NAMES)
        for comp in (c for c in components if c.comp_type == "finger"):
            lr, S = comp.side.lower(), comp.side.upper()
            p = md.part(f"finger_{lr}", "finger", lr)
            md.set_vis(p, ms_attr(f"{S}_arm"))
            key = next((w for w in _FINGER_WORDS if w in comp.name.lower()), comp.name.lower())
            md.add_finger(p, key, "fk", [f"{_short(j)}_CTRL" for j in comp.joints])
            for role, n in (("ik", f"{key}_{lr}_IK_CTRL"), ("pv", f"{key}_PV_{lr}_IK_CTRL")):
                if n in present:
                    md.add_finger(p, key, role, [n])
            if f"hand_{lr}_Finger_CTRL" in present:
                md.add_role(p, "anim", [f"hand_{lr}_Finger_CTRL"])

        # 스파인 — FK는 뼈, IK는 spine_NN_IK_CTRL, Set·IKFK
        for comp in (c for c in components if c.comp_type == "spine"):
            p = md.part("spine", "spine", "c")
            md.set_vis(p, ms_attr("Spine"))
            md.add_role(p, "fk", [f"{_short(j)}_FK_CTRL" for j in comp.joints])
            md.add_role(p, "ik", [f"spine_{i:02d}_IK_CTRL" for i in range(1, len(comp.joints) + 3)
                                  if f"spine_{i:02d}_IK_CTRL" in present])
            if "spine_Set_CTRL" in present:
                md.add_role(p, "set", ["spine_Set_CTRL"])
                if cmds.attributeQuery("IKFK", node="spine_Set_CTRL", exists=True):
                    md.set_switch(p, "spine_Set_CTRL", "IKFK")

        # 목·머리, 눈
        for comp in (c for c in components if c.comp_type == "head" and c.joints):
            p = md.part("head", "head", "c")
            md.set_vis(p, ms_attr("Head"))
            names = [f"{_short(j)}_CTRL" for j in comp.joints]
            md.add_role(p, "neck", names[:-1])
            md.add_role(p, "head", names[-1:])
        if "Eye_all_CTRL" in present:
            p = md.part("eye", "eye", "c")
            md.set_vis(p, ms_attr("Eye"))
            md.add_role(p, "all", ["Eye_all_CTRL"])
            for lr in ("l", "r"):
                if f"Eye_{lr}_CTRL" in present:
                    md.add_role(p, lr, [f"Eye_{lr}_CTRL"])

        # Addbone — 빌드와 같은 함수로 그룹·Set·스위치를 정한다(addbone.py):
        #   그룹 키 = _addbone_group_base_name(사슬), 그룹 판정 = _addbone_is_group(같은 키 사슬 수),
        #   Set = 그룹이면 {그룹}_Set_CTRL, 아니면 공용 Addbone_Set_CTRL,
        #   스위치 = Set의 {세부 키}_IKFK (세부 키 = _addbone_subkey — 사슬 이름이 아닐 수 있음).
        #   IK를 끈 사슬은 IKFK 속성이 없으니 스위치만 빠지고 그룹·Set은 그대로.
        extras = [c for c in components if c.comp_type == "extra" and c.joints and getattr(c, "enabled", True)]
        for comp in extras:
            try:
                gk = self._addbone_group_base_name(comp.name)
                same = [c for c in extras if self._addbone_group_base_name(c.name) == gk]
                is_group = self._addbone_is_group(gk, len(same))
                subkey = self._addbone_subkey(comp)
            except Exception:  # noqa: BLE001
                gk, is_group, subkey = comp.name, False, comp.name
            if is_group:                     # 그룹 — 뼈 하나짜리 사슬뿐이면 Set을 안 만드니(addbone.py) Set 없이 그룹만
                group, set_ctrl = gk, (f"{gk}_Set_CTRL" if f"{gk}_Set_CTRL" in present else None)
            else:                            # 단독 사슬 — 공용 Addbone_Set_CTRL
                group, set_ctrl = "addbone_set", ("Addbone_Set_CTRL" if "Addbone_Set_CTRL" in present else None)
            sw = f"{subkey}_IKFK"
            has_sw = bool(set_ctrl) and cmds.attributeQuery(sw, node=set_ctrl, exists=True)
            g = md.addbone_group(group, set_ctrl)
            fk = [f"{_short(j)}_FK_CTRL" for j in comp.joints if f"{_short(j)}_FK_CTRL" in present]
            ik = [n for n in (f"{_short(comp.joints[-1])}_IK_CTRL",) if n in present]
            if not ik:                       # 끝 뼈가 웨이트 없는 끝마디면 IK는 그 앞 뼈 이름
                ik = [f"{_short(j)}_IK_CTRL" for j in reversed(comp.joints) if f"{_short(j)}_IK_CTRL" in present][:1]
            # 스위치는 IK 컨트롤이 있는 사슬에만 — 세부 키가 그룹 단위면 IKFK 속성을 그룹이 같이 쓰므로,
            # IK를 끈 사슬에 기록하면 피커에 쓸모없는 IK/FK 버튼이 생긴다
            g["chains"].append({"name": comp.name, "fk": fk, "ik": ik,
                                "switch": sw if (has_sw and ik) else None})
        return md, scene

    # ── 쓰기 ──
    def _write_rig_manifest(self, components):
        """빌드 끝에서 부른다 — rig_GRP에 riso_ 속성으로. 실패해도 빌드는 성공으로 두고 경고 한 줄."""
        md, scene = self._collect_manifest(components)
        try:
            deform_ctrls = _mf.deform_ctrls_in_scene()
        except Exception:  # noqa: BLE001
            deform_ctrls = []
        attrs, used, missing, other = md.to_attrs(scene, exclude=deform_ctrls)
        src = ""
        try:
            from ..rig_normalizers import RIG_SOURCE_ATTR
            for c in (c for c in components if c.comp_type == "root" and c.joints):
                n = c.joints[0]
                while n:
                    if cmds.attributeQuery(RIG_SOURCE_ATTR, node=n, exists=True):
                        src = cmds.getAttr(f"{n}.{RIG_SOURCE_ATTR}") or ""
                        break
                    n = (cmds.listRelatives(n, parent=True, fullPath=True) or [None])[0]
                if src:
                    break
        except Exception:  # noqa: BLE001
            src = ""
        # 최상위 노드의 업벡터(① 널 또는 ③ root 조인트의 rbUpAxis) → riso_up_axis
        try:
            for c in (c for c in components if c.comp_type == "root" and c.joints):
                n, up = c.joints[0], ""
                while n:
                    if cmds.attributeQuery("rbUpAxis", node=n, exists=True):
                        up = cmds.getAttr(f"{n}.rbUpAxis") or up   # 더 위의 노드가 있으면 그 값(최상위)
                    n = (cmds.listRelatives(n, parent=True, fullPath=True) or [None])[0]
                if up:
                    attrs[_mf.PREFIX + "up_axis"] = up
                    break
        except Exception:  # noqa: BLE001
            pass
        n_attrs = _mf.write_rig_attrs(attrs, RISO_VERSION, src, getattr(self, "_hierarchy_naming", "") or "")
        n_parts = len((attrs.get(_mf.PREFIX + "parts") or "").split())
        n_groups = len((attrs.get(_mf.PREFIX + "addbone_groups") or "").split())
        self._log(tr("피커용 빌드 내역: rig_GRP 속성 {p0}개 — 컨트롤 {p1}개(부위 {p2}개, Addbone 그룹 {p3}개), 기타 {p4}개",
                     p0=n_attrs, p1=len(used), p2=n_parts, p3=n_groups, p4=len(other)))
        if missing:
            self._log(tr("피커용 빌드 내역: 규칙으로 구한 이름 중 장면에 없는 것 {p0}개 — {p1}",
                         p0=len(missing), p1=", ".join(missing[:6])), "진단")
        return attrs
