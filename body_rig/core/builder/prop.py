# -*- coding: utf-8 -*-
"""
core/builder/prop.py — 프랍(무기 자리 · 무기) 컨트롤. CtrlBuilder가 상속하는 믹스인.

Blender판(core/build/parts/fk.py · keys.py · set_ctrls.py)과 같은 규칙:
· 프랍 뼈마다 FK 하나({뼈}_CTRL, 셰이프 cube, 색 하늘색 #00ffff).
· 원래 부모를 따라간다 — 부모가 같은 프랍 안의 뼈면 그 컨트롤, 아니면 원래 스켈레톤 부모
  (스파인 계열은 애드본과 같은 추종 대상). Follow(손 · 몸 · 월드 전환)는 지원하지 않는다.
· Master_Set_CTRL의 CTRL_vis_OnOff 아래 'Prop' 하나로 켜진 프랍 전부를 켜고 끈다(애드본 뒤).
"""
from .common import *  # noqa: F401,F403

PROP_BUCKET = "PROP_GRP"
PROP_SIZE = 0.6                 # 목 길이 단위 배율 — Blender판 FK_SIZE["prop"]
PROP_RGB = (0.0, 1.0, 1.0)      # #00ffff — 애드본(초록)과 구분


def prop_grp_name(comp) -> str:
    return f"prop_{comp.name}_CTRL_GRP"


class PropMixin:
    def _build_prop(self, comp, shapes: dict) -> None:
        joints = [j for j in (comp.joints or []) if cmds.objExists(j)]
        if not joints:
            self._log(tr("건너뜀: 프랍 {p0} — 뼈를 찾지 못했습니다", p0=comp.name))
            return
        key = self._get_section_key(comp)
        neck_unit = self._CTRL_SCALE_X["head_neck"] * self._char_length
        size = PROP_SIZE * neck_unit

        grp = cmds.group(empty=True, name=prop_grp_name(comp))
        cmds.parent(grp, self._get_or_create_bucket_grp(PROP_BUCKET))
        self._created_nodes.append(grp)

        sel = (shapes or {}).get(key)
        if sel is not None and hasattr(sel, "is_per_component") and sel.is_per_component():
            sel = None              # 프랍은 한 칸 셰이프 — 관절별 지정은 아래에서 따로 찾는다

        longs = [cmds.ls(j, long=True)[0] for j in joints]
        ctrl_of = {}                # 뼈(long) → 컨트롤
        for jnt in longs:
            short = jnt.split("|")[-1]
            per = (shapes or {}).get(f"{key}_{short}") if len(longs) > 1 else None
            s = per if (per is not None and per.get_shape()) else sel
            shape_name = (s.get_shape() if s is not None else None) or "cube"
            name = f"{short}_CTRL"
            if cmds.objExists(name):
                name = f"{short}_prop_CTRL"
            ctrl = ControlCurveFactory.create(shape_name, name, size=size, color=17, axis="x")
            self._apply_prop_color(ctrl, key)
            pos = cmds.xform(jnt, q=True, ws=True, t=True)
            rot = cmds.xform(jnt, q=True, ws=True, ro=True)
            top = self._create_offset_hierarchy(ctrl, pos, rot, self._cur_offset)
            cmds.parent(top, grp)
            self._created_nodes.append(ctrl)
            ctrl_of[jnt] = (ctrl, top)

        # 따라가기 — 같은 프랍 안의 부모면 그 컨트롤, 아니면 원래 스켈레톤 부모
        for jnt in longs:
            ctrl, top = ctrl_of[jnt]
            par = (cmds.listRelatives(jnt, parent=True, fullPath=True) or [None])[0]
            if par in ctrl_of:
                self._follow_split(ctrl_of[par][0], top)
            elif par:
                self._follow_split(self._addbone_follow_target(par), top)
            else:
                self._log(tr("프랍 {p0}: 원래 부모를 찾지 못해 따라가기 연결을 건너뜁니다", p0=jnt.split("|")[-1]),
                          level="경고")
            # 뼈 구동 — 위치·회전은 애드본과 같은 방식, 스케일은 컨트롤 그대로
            self._follow_split(ctrl, jnt)
            cmds.connectAttr(f"{ctrl}.scale", f"{jnt}.scale", force=True)
        self._log(tr("빌드: 프랍 {p0} ({p1}개 FK)", p0=comp.name, p1=len(longs)))

    def _apply_prop_color(self, ctrl: str, key: str) -> None:
        """색 선택 칸이 있으면 그 색, 없으면 하늘색(#00ffff)."""
        if self._color_selectors.get(key):
            self._apply_color(ctrl, key, 18)
            return
        for s in cmds.listRelatives(ctrl, shapes=True) or []:
            cmds.setAttr(f"{s}.overrideEnabled", True)
            cmds.setAttr(f"{s}.overrideRGBColors", True)
            cmds.setAttr(f"{s}.overrideColorR", PROP_RGB[0])
            cmds.setAttr(f"{s}.overrideColorG", PROP_RGB[1])
            cmds.setAttr(f"{s}.overrideColorB", PROP_RGB[2])
