# -*- coding: utf-8 -*-
"""
core/builder/addbone.py — 애드본(그룹 · Set_CTRL · FK/IK).
CtrlBuilder가 상속하는 믹스인. 메서드는 원래 ctrl_builder.py에서 그대로 옮겼다
(self로 서로 부르고, 상수 표는 CtrlBuilder 클래스 속성을 self로 찾는다).
"""
from .common import *  # noqa: F401,F403


class AddboneMixin:
    def _addbone_follow_target(self, real_parent):
        """애드본이 따라갈 대상. 부모 스킨 뼈가 스파인 계열(spine·neck·head)이나 pelvis·root면 그 뼈를 움직이는
        원본(조준 널, 없으면 Prt_loc — 그 뼈 orientConstraint의 대상. pelvis는 parentConstraint의 대상 컨트롤)을 돌려준다.
        스킨 뼈를 컨스트레인트 대상으로 쓰면 SSC 뼈의 targetInverseScale을 한 번 더 보정해서
        윗 마디(spine_01 등) 스케일만큼 오프셋이 거꾸로 줄었다 늘었다 했다. 원본 널은 일반
        트랜스폼이라 이 보정이 없다(팔·다리 애드본이 마디 드라이버를 따라가는 것과 같은 원리).
        그 외 뼈이거나 원본을 못 찾으면 스킨 뼈 그대로."""
        if not real_parent:
            return real_parent
        short = real_parent.split("|")[-1]
        fam = {j.split("|")[-1] for c in getattr(self, "_all_components", []) or []
               if c.comp_type in ("spine", "head", "root") for j in (c.joints or [])}
        if short not in fam:
            return real_parent
        ocs = list(dict.fromkeys(cmds.listConnections(
            f"{real_parent}.rotateX", source=True, destination=False,
            type="orientConstraint") or []))
        tgts = (cmds.orientConstraint(ocs[0], q=True, targetList=True) or []) if len(ocs) == 1 else []
        if not ocs:                                     # pelvis·root: 컨트롤이 parentConstraint로 직접 움직임 → 그 컨트롤
            pcs = list(dict.fromkeys(cmds.listConnections(
                f"{real_parent}.rotateX", source=True, destination=False,
                type="parentConstraint") or []))
            tgts = (cmds.parentConstraint(pcs[0], q=True, targetList=True) or []) if len(pcs) == 1 else []
        if len(tgts) == 1 and cmds.objExists(tgts[0]) and cmds.nodeType(tgts[0]) != "joint":
            cache = self.__dict__.setdefault("_addbone_follow_logged", set())
            if short not in cache:
                cache.add(short)
                self._log(tr("Addbone 추종: {p0} 대신 원본 {p1}을 따라감(스파인 계열)", p0=short, p1=tgts[0]))
            return tgts[0]
        self._log(tr("Addbone 추종: {p0}의 원본을 찾지 못해 스킨 뼈를 그대로 따라감", p0=short), level="경고")
        return real_parent
    def _addbone_is_group(self, gk: str, n_members: int) -> bool:
        """애드본 그룹 판정 — 같은 그룹 이름의 체인이 2개 이상이거나,
        UI의 "독립 그룹" 칩으로 켠 단독 체인이면 자기 그룹(자기 Set_CTRL). 아니면
        공용 Addbone_Set_CTRL에 모인다. 그룹/단독을 가르던 모든 곳이 이 함수를 쓴다."""
        return n_members > 1 or gk in (getattr(self, "_addbone_independent", None) or set())

    def _addbone_subkey(self, comp) -> str:
        """체인의 세부 키(UI 대응표 → 없으면 그룹이면 그룹 키, 단독이면 체인 이름)."""
        m = getattr(self, "_addbone_subkey_of", None) or {}
        k = f"extra_{comp.name}_{comp.side}"
        if k in m:
            return m[k]
        gk = self._addbone_group_base_name(comp.name)
        same = [c for c in getattr(self, "_all_components", [])
                if c.comp_type == "extra" and self._addbone_group_base_name(c.name) == gk]
        return gk if self._addbone_is_group(gk, len(same)) else comp.name

    def _add_addbone_subkey_attrs(self, ctrl: str, comps: list, extra_comps: list) -> None:
        """Set_CTRL에 세부 키마다 [ {세부 키}_Set 구분자 → IKFK 묶음 → 회전 속성 ]을
        순서대로 만든다(채널 박스에서 세부 키별로 묶여 보이게).
        IK를 켠 체인이 있으면 IKFK 묶음을, 뼈 2개 이상 체인이 있으면 회전 속성을
        둔다. 둘 다 없으면 구분자도 만들지 않는다."""
        order, by = [], {}
        for c in comps:
            sk = self._addbone_subkey(c)
            if sk not in by:
                order.append(sk)
                by[sk] = []
            by[sk].append(c)
        _ik_on = getattr(self, "_addbone_ik_enabled", {}) or {}
        for sk in order:
            cs = by[sk]
            ik_cs = [c for c in cs if self._addbone_is_ik_capable(c, extra_comps)
                     and _ik_on.get(f"extra_{c.name}_{c.side}", False)]
            _eff = {c.name: addbone_effective_joints(c.joints) for c in cs}
            chains = [c for c in cs if len(_eff[c.name]) >= 2]
            if not ik_cs and not chains:
                continue
            _div = f"{sk}_Set"
            if not cmds.attributeQuery(_div, node=ctrl, exists=True):
                cmds.addAttr(ctrl, longName=_div, attributeType="enum",
                             enumName="------------::")
                cmds.setAttr(f"{ctrl}.{_div}", channelBox=True)
            for comp in ik_cs:
                _b = self._resolve_addbone_ik_attr_base(comp)
                if cmds.attributeQuery(f"{_b}_IKFK", node=ctrl, exists=True):
                    continue
                cmds.addAttr(ctrl, longName=f"{_b}_IKFK", attributeType="double",
                             min=0, max=1, defaultValue=0)
                cmds.setAttr(f"{ctrl}.{_b}_IKFK", keyable=True)
                for _v in ("FK_visibility", "IK_visibility"):
                    cmds.addAttr(ctrl, longName=f"{_b}_{_v}", attributeType="enum",
                                 enumName="Auto:On:Off:")
                    cmds.setAttr(f"{ctrl}.{_b}_{_v}", channelBox=True)
                cmds.addAttr(ctrl, longName=f"{_b}_SS_Intensity", attributeType="double",
                             min=0, max=1, defaultValue=0)
                cmds.setAttr(f"{ctrl}.{_b}_SS_Intensity", keyable=True)
                cmds.addAttr(ctrl, longName=f"{_b}_IK_Stretch_AND_Squash",
                             attributeType="enum", enumName="Both:Stretch:Squash:")
                cmds.setAttr(f"{ctrl}.{_b}_IK_Stretch_AND_Squash", keyable=True)
            if chains:
                self._add_fk_rot_attrs(ctrl, sk, need_mid=any(
                    self._chain_level_count(_eff[c.name]) >= 3 for c in chains))

    def _build_addbone_fk_set_attrs(self) -> None:
        """Addbone FK 체인을 Set_CTRL 속성으로 한꺼번에 돌린다.
        - 체인(뼈 2개 이상)의 FK 컨트롤마다 offset_local 아래 FK_SDK_01을 끼운다
          (단위 변환이라 위치·방향은 그대로). 뼈 1개짜리는 무조건 제외.
        - 그룹(멤버 2개 이상, Set_CTRL 켜짐)은 {그룹}_Set_CTRL에, 그룹이 없는 단독
          체인은 공용 Addbone_Set_CTRL에 체인 이름별로 속성을 둔다:
            {키}_FK_Rx·Ry·Rz(-180~180), {키}_FK_Rx·Ry·Rz_intensity(0.1~3, 1),
            {키}_weight_root·mid·tip(0~1, 0.1·0.3·0.7 — 세 축 공통)
        - 축마다: 회전 × intensity → (X·Y·Z 같은 값) × (root·mid·tip) → 체인 안
          위치로 칸을 골라(i×3//뼈 수) FK_SDK_01.rotate{축}. 좌우 보정 없이 그대로
          (접선 기준 오리엔트라 컨트롤이 이미 맞는 방향)."""
        comps = [c for c in getattr(self, "_all_components", []) if c.comp_type == "extra"]
        if not comps:
            return
        by_group = {}
        for c in comps:
            by_group.setdefault(self._addbone_group_base_name(c.name), []).append(c)
        set_off = getattr(self, "_addbone_group_set_disabled", set())
        # 세부 키 단위 — (Set_CTRL, 세부 키)마다 체인 묶음
        _tg, _order = {}, []
        for gk, cs in by_group.items():
            if self._addbone_is_group(gk, len(cs)):
                if gk in set_off or not cmds.objExists(f"{gk}_Set_CTRL"):
                    continue
                _ctrl = f"{gk}_Set_CTRL"
            elif ADDBONE_SOLO_SET not in set_off and cmds.objExists("Addbone_Set_CTRL"):
                _ctrl = "Addbone_Set_CTRL"
            else:
                continue
            for c in cs:
                if len(addbone_effective_joints(c.joints)) < 2:
                    continue
                _k = (_ctrl, self._addbone_subkey(c))
                if _k not in _tg:
                    _tg[_k] = []
                    _order.append(_k)
                _tg[_k].append(c)
        targets = [(k[0], k[1], _tg[k]) for k in _order]

        def _insert_sdk(joint):
            base = f"{joint.split('|')[-1]}_FK"
            off_local = f"{base}_offset_local"
            if not cmds.objExists(off_local):
                return None
            sdk = f"{base}_SDK_01"
            if cmds.objExists(sdk):
                return sdk
            kids = cmds.listRelatives(off_local, children=True, type="transform",
                                      fullPath=True) or []
            sdk = cmds.group(empty=True, name=sdk, parent=off_local)
            self._created_nodes.append(sdk)
            for k in kids:
                cmds.parent(k, sdk)
            return sdk

        def _attr(node, name, lo, hi, dv):
            if not cmds.attributeQuery(name, node=node, exists=True):
                cmds.addAttr(node, longName=name, attributeType="double",
                             minValue=lo, maxValue=hi, defaultValue=dv)
                cmds.setAttr(f"{node}.{name}", edit=True, keyable=True)

        n_sets, n_sdk = 0, 0
        for set_ctrl, key, chains in targets:
            sdk_chains = []
            for c in chains:
                _pairs = [(j, _insert_sdk(j)) for j in addbone_effective_joints(c.joints)]
                _pairs = [(j, x) for j, x in _pairs if x]
                if len(_pairs) < 2:
                    continue
                # 칸 배정 — 목록 순서가 아니라 체인 뿌리로부터의 깊이로
                # (분기가 있으면 같은 깊이는 같은 칸). 깊이 개수 n으로 root ⌈n/3⌉,
                # tip max(1, ⌊n/3⌋), mid 나머지.
                _js = [j for j, _ in _pairs]
                _lv = self._chain_levels(_js)
                _n = max(_lv) + 1
                _bk = [self._fk_weight_bucket(v, _n) for v in _lv]
                sdk_chains.append(list(zip([x for _, x in _pairs], _bk)))
                n_sdk += len(_pairs)
                self._log(tr("  가중치 배분 {p0}: ", p0=c.name)
                          + " ".join("rmt"[b] for _, b in sorted(zip(_lv, _bk))))
            if not sdk_chains:
                continue
            for ax in "xyz":
                _attr(set_ctrl, f"{key}_FK_R{ax}", -180.0, 180.0, 0.0)
            for ax in "xyz":
                _attr(set_ctrl, f"{key}_FK_R{ax}_intensity", 0.1, 3.0, 1.0)
            _need_mid = any(bk == 1 for ch in sdk_chains for _, bk in ch)
            for nm, dv in (("root", 0.1), ("mid", 0.3), ("tip", 0.7)):
                if nm == "mid" and not _need_mid:
                    continue
                _attr(set_ctrl, f"{key}_weight_{nm}", 0.0, 1.0, dv)
            for ax in "xyz":
                m1 = cmds.shadingNode("multiplyDivide", asUtility=True,
                                      name=f"addbone_{key}_attr_intensity_r{ax}")
                m2 = cmds.shadingNode("multiplyDivide", asUtility=True,
                                      name=f"addbone_{key}_attr_intensity_r{ax}_weight")
                self._created_nodes.extend([m1, m2])
                for ch in "XYZ":
                    cmds.connectAttr(f"{set_ctrl}.{key}_FK_R{ax}", f"{m1}.input1{ch}", force=True)
                    cmds.connectAttr(f"{set_ctrl}.{key}_FK_R{ax}_intensity", f"{m1}.input2{ch}",
                                     force=True)
                    cmds.connectAttr(f"{m1}.output{ch}", f"{m2}.input1{ch}", force=True)
                for ch, nm in zip("XYZ", ("root", "mid", "tip")):
                    if cmds.attributeQuery(f"{key}_weight_{nm}", node=set_ctrl, exists=True):
                        cmds.connectAttr(f"{set_ctrl}.{key}_weight_{nm}", f"{m2}.input2{ch}",
                                         force=True)
                for sdks in sdk_chains:
                    for sdk, bk in sdks:
                        cmds.connectAttr(f"{m2}.output{'XYZ'[bk]}",
                                         f"{sdk}.rotate{ax.upper()}", force=True)
            n_sets += 1
            self._log(tr("Addbone FK 속성: {p0} ← {p1}_FK_Rx·Ry·Rz (체인 {p2}개, 뼈 {p3}개)", p0=set_ctrl, p1=key, p2=len(sdk_chains), p3=sum(len(x) for x in sdk_chains)))
        if n_sets:
            self._log(tr("빌드: Addbone FK 일괄 회전 — 속성 묶음 {p0}개, FK_SDK_01 {p1}개", p0=n_sets, p1=n_sdk))

    def _build_addbone_group_set_ctrls(self, components: list) -> None:
        """이름 패턴이 겹치는 Addbone(예: hair_01_l/hair_02_l/hair_M)을
        _addbone_group_base_name으로 묶어서, 그룹마다 대표 Set_CTRL을
        하나씩 만든다. UI(rig_builder_ui.py)에서 이미 같은 로직으로
        그룹핑해서 셰이프/색깔 선택기를 노출해뒀으므로, 여기서는
        그 선택값(self._shape_selectors/_color_selectors의
        "addbone_group_{그룹명}" 키)을 그대로 읽어서 반영한다.

        위치 계산은 그룹 멤버들의 첫 조인트 월드 위치 평균으로 잡는
        간단한 기본값이다 — 정확한 위치 규칙(예: 고정 리모컨 방식)이
        확정되면 이 부분만 교체하면 된다.

        어트리뷰트는 사전에 제시된 MEL 예시(Addbone_Set
        enum 구분선 + {name}_IKFK 개별 double)를 그대로 따른다 —
        IK 지원 여부와 무관하게 그룹의 모든 멤버에 대해 만든다(사용자
        커스텀 여지를 남기기 위해 조건 없이 항상 생성).
        """
        _extra_comps = [c for c in components if c.comp_type == "extra" and c.joints]
        # Addbone이 하나도 없어도 이 함수는 끝까지 실행된다 — Master_
        # Set_CTRL은 Addbone 유무와 무관하게 항상 만들어져야 하는
        # 컴포넌트라서(실제로 지적된 문제 — 예전엔 여기서
        # 조기 return 해서 Addbone 없는 스켈레톤에서는 Master_Set_CTRL
        # 자체가 아예 안 생겼음). Addbone 전용 로직(그룹/단독 Set_CTRL)
        # 만 아래에서 _extra_comps 유무로 조건부 실행한다.
        _by_group: dict = {}
        if _extra_comps:
            for comp in _extra_comps:
                _gk = self._addbone_group_base_name(comp.name)
                _by_group.setdefault(_gk, []).append(comp)
            _merged = sorted(getattr(self, "_addbone_merge_prefixes", ()) or ())
            if _merged:
                self._log(tr("Addbone 그룹 묶기: {p0} (첫 단어가 같은 그룹을 하나로)", p0=', '.join(_merged)))

        # 개별 Addbone(FK_CTRL)이 들어가는 ADDBONE_GRP와는 별도로,
        # 그룹/단독/Master Set_CTRL들은 Ctrl_GRP 바로 아래 독립된
        # Set_CTRL_GRP에 모은다(확정 계층 구조).
        _bucket = self._get_or_create_bucket_grp("Set_CTRL_GRP")
        neck_unit = self._CTRL_SCALE_X["head_neck"] * self._char_length

        # 이번 호출에서 실제로 만들어진 Set_CTRL 이름 전부(Master
        # 포함) — Set_parent_CTRL 연결선의 CV 극값을 찾을 때 사용.
        _all_set_ctrl_names: list = []

        # Master_Set 기준 위치 — head 위치에서 월드 Ty로 (월드
        # 원점~head 거리)의 30%만큼 띄운 자리(가이드 로케이터 없이
        # 직접 계산). root 컴포넌트를 따로 찾지 않고 월드 원점
        # (0,0,0)을 그대로 기준점으로 쓴다 — 판단 반영.
        _root_pos_ms = [0, 0, 0]
        _head_pos_ms = None
        for _mc in self._all_components:
            if _mc.comp_type == "head":
                _head_pos_ms = cmds.xform(_mc.joints[-1], q=True, ws=True, t=True)
                break

        if _head_pos_ms is not None:
            _rh_dist = sum(
                (a - b) ** 2 for a, b in zip(_root_pos_ms, _head_pos_ms)) ** 0.5
            _master_base_pos = [
                _head_pos_ms[0],
                _head_pos_ms[1] + _rh_dist * 0.3,
                _head_pos_ms[2],
            ]
        else:
            _master_base_pos = [0, 0, 0]

        # Addbone_Set 계열(Addbone_Set_CTRL 자체 + 그룹별 Set_CTRL)의
        # TX 오프셋 규칙 — Master_Set 기준으로 좌우 번갈아 가며 배수가
        # 늘어난다: 1번째 +1칸, 2번째 -1칸, 3번째 +2칸, 4번째 -2칸...
        # 칸(unit) 크기는 캐릭터 스케일에 비례(Set_CTRL 자체 크기의
        # 2.5배) — toe_end 이격 거리와 같은 이유로 절대 고정값은
        # 위험하다(캐릭터 크기가 다르면 겹치거나 너무 멀어짐).
        _slot_unit = 2.5 * (0.8 * neck_unit)

        def _slot_offset_pos(slot_index: int) -> list:
            _multiplier = (slot_index // 2) + 1
            _sign = 1 if slot_index % 2 == 0 else -1
            return [
                _master_base_pos[0] + _sign * _multiplier * _slot_unit,
                _master_base_pos[1],
                _master_base_pos[2],
            ]

        _slot_nodes = {}      # 슬롯 키 → (CTRL, 맨 위 오프셋) — 가장자리 기준 배치용
        _slot_order = []
        if _extra_comps:
            # 슬롯 순서 — Addbone_Set_CTRL(단독 멤버가 있고 Set_CTRL 생성이 켜졌을 때만) 먼저,
            # 그다음 이름 그룹들을 등장 순서 그대로.
            _slot_order = []
            _set_off = getattr(self, "_addbone_group_set_disabled", set())
            if ADDBONE_SOLO_SET not in _set_off and any(
                    not self._addbone_is_group(gk, len(cs)) for gk, cs in _by_group.items()):
                _slot_order.append("addbone_set")
            _slot_order.extend(
                f"addbone_group_{gk}" for gk, cs in _by_group.items()
                if self._addbone_is_group(gk, len(cs)) and gk not in _set_off
                and any(len(addbone_effective_joints(c.joints)) >= 2 for c in cs)
            )
            _slot_pos = {
                _key: _slot_offset_pos(i) for i, _key in enumerate(_slot_order)
            }

            for group_key, comps in _by_group.items():
                if not self._addbone_is_group(group_key, len(comps)):
                    continue
                if all(len(addbone_effective_joints(c.joints)) < 2 for c in comps):
                    # 뼈 1개짜리만 모인 그룹 — 속성을 둘 체인이 없어 Set_CTRL 생략
                    self._log(tr("빌드: Addbone 그룹 {p0} — 체인이 없어 Set_CTRL 생략", p0=group_key))
                    continue
                if group_key in _set_off:
                    # Set_CTRL 생성 꺼짐 — 멤버 IK도 끈다(IK 미지원)
                    for _c in comps:
                        getattr(self, "_addbone_ik_enabled", {})[f"extra_{_c.name}_{_c.side}"] = False
                    self._log(tr("빌드: Addbone 그룹 {p0} — Set_CTRL 생성 꺼짐(FK만, IK 미지원)", p0=group_key))
                    continue

                try:
                    _shape_key = f"addbone_group_{group_key}"
                    # Master_Set 기준 TX 오프셋 슬롯 위치.
                    pos = _slot_pos.get(_shape_key, list(_master_base_pos))

                    _shape_sel = self._shape_selectors.get(_shape_key)
                    shape_name = (_shape_sel.get_shape() if _shape_sel else None) or "circle"
                    _shape_state = (
                        _shape_sel.get_state()
                        if _shape_sel and hasattr(_shape_sel, "get_state")
                        else {}
                    )
                    _is_custom_shape = _shape_state.get("mode") == "custom"
                    # 폴백 컬러 인덱스 17 = Maya 표준 노란색. 실제 hex
                    # 색상은 _apply_color가 self._color_selectors[_shape_key]
                    # 를 내부에서 다시 조회해 RGB로 변환/적용한다(다른
                    # 곳과 동일 패턴) — 선택기가 없으면 이 17(노란색)이
                    # 그대로 유지된다.
                    _color_fallback_index = 17

                    ctrl_name = f"{group_key}_Set_CTRL"
                    if cmds.objExists(ctrl_name):
                        self._log(tr("Addbone 그룹 Set_CTRL: {p0}이 이미 있어 건너뜀", p0=ctrl_name))
                        continue

                    size = 0.8 * neck_unit
                    # 커브 프리셋(skirt·dress·pants·hair)은 정면용으로 바로 세워 만든다
                    # — 아래 -90도 보정도 건너뛴다
                    _is_preset_icon = ControlCurveFactory.is_preset_curve(shape_name)
                    ctrl = ControlCurveFactory.create(
                        shape_name, ctrl_name, size=size, color=_color_fallback_index,
                        axis="front" if _is_preset_icon else "x",
                    )
                    self._apply_color(ctrl, _shape_key, _color_fallback_index)

                    # 셰이프가 프론트뷰 기준으로 보기 좋게 정렬되도록
                    # 로컬 회전 후 프리즈 — Addbone_Set_CTRL(단독)과
                    # 동일한 처리(실제로 지적된 문제 — 이름
                    # 군별 Set_CTRL엔 이 처리가 빠져 있었음). 단, 셰이프가
                    # "사용자 지정"이면 이 보정 자체를 건너뛴다 — 사용자가
                    # 이미 원하는 방향으로 만든 커브에 -90도를 추가로
                    # 강제하면 틀어진다. offset_local이 이미 [0,0,0]
                    # (world-null)으로 생성돼 있으니, 이 경우 CTRL도
                    # 순수 identity 그대로 유지된다.
                    if not _is_custom_shape and not _is_preset_icon:
                        cmds.setAttr(f"{ctrl}.rotateY", -90)
                        cmds.select(ctrl)
                        cmds.makeIdentity(apply=True, translate=False, rotate=True,
                                          scale=False, normal=False)
                    # self._cur_offset은 메인 컴포넌트 루프가 끝난 뒤 마지막
                    # 컴포넌트의 값이 남아있는 상태라(이 함수는 루프 종료
                    # 이후 실행됨) 그대로 쓰면 안 된다 — 고정 기본값 1 사용.
                    _offset_local = self._create_offset_hierarchy(
                        ctrl, pos, [0, 0, 0], 1)
                    self._created_nodes.append(ctrl)
                    if cmds.objExists(_offset_local):
                        cmds.parent(_offset_local, _bucket)
                    _all_set_ctrl_names.append(ctrl)
                    _slot_nodes[_shape_key] = (ctrl, _offset_local)

                    # 세부 키마다 구분자 + IKFK + 회전 속성
                    self._add_addbone_subkey_attrs(ctrl, comps, _extra_comps)
                    self._log(
                        tr("빌드: Addbone 그룹 Set_CTRL — {p0} ({p1}개 멤버: {p2})", p0=ctrl_name, p1=len(comps), p2=', '.join(c.name for c in comps))
                    )
                except Exception as _gse:
                    import traceback
                    self._log(tr("Addbone 그룹 Set_CTRL({p0}) 빌드 실패: {p1}", p0=group_key, p1=_gse))
                    self._log(traceback.format_exc())

            # ── Addbone_Set_CTRL — 그룹으로 안 묶이는 단독 Addbone 전용
            #    공용 창구. Addbone이 하나라도 있으면(그룹 여부 무관)
            #    생성. 위치는 일단 월드 원점 — 위치 계산
            #    스크립트를 완성해서 제공할 예정이라 이 부분만 나중에
            #    교체하면 된다.
            _standalone_comps = [c for gk, cs in _by_group.items()
                                 for c in cs if not self._addbone_is_group(gk, len(cs))]
            if _standalone_comps and ADDBONE_SOLO_SET in _set_off:
                # Set_CTRL 생성 꺼짐 — 이름 그룹과 같은 규칙(FK만, 멤버 IK도 끈다)
                for _c in _standalone_comps:
                    getattr(self, "_addbone_ik_enabled", {})[f"extra_{_c.name}_{_c.side}"] = False
                self._log(tr("빌드: Addbone 그룹 {p0} — Set_CTRL 생성 꺼짐(FK만, IK 미지원)", p0=ADDBONE_SOLO_SET))
                _standalone_comps = []
            try:
                if _standalone_comps and not cmds.objExists("Addbone_Set_CTRL"):
                    _as_shape_key = "addbone_set"
                    _as_shape_sel = self._shape_selectors.get(_as_shape_key)
                    _as_shape_name = (_as_shape_sel.get_shape() if _as_shape_sel else None) or "circle"
                    _as_shape_state = (
                        _as_shape_sel.get_state()
                        if _as_shape_sel and hasattr(_as_shape_sel, "get_state")
                        else {}
                    )
                    _as_is_custom_shape = _as_shape_state.get("mode") == "custom"
                    _as_color_fallback = 17

                    _as_ctrl = ControlCurveFactory.create(
                        _as_shape_name, "Addbone_Set_CTRL", size=0.8 * neck_unit,
                        color=_as_color_fallback,
                        axis="front" if ControlCurveFactory.is_preset_curve(_as_shape_name) else "x",
                    )
                    self._apply_color(_as_ctrl, _as_shape_key, _as_color_fallback)
                    _as_pos = _slot_pos.get("addbone_set", list(_master_base_pos))
                    _as_offset_local = self._create_offset_hierarchy(
                        _as_ctrl, _as_pos, [0, 0, 0], 1)
                    self._created_nodes.append(_as_ctrl)
                    if cmds.objExists(_as_offset_local):
                        cmds.parent(_as_offset_local, _bucket)
                    _all_set_ctrl_names.append(_as_ctrl)
                    _slot_nodes["addbone_set"] = (_as_ctrl, _as_offset_local)

                    # 셰이프가 프론트뷰 기준으로 보기 좋게 정렬되도록
                    # 로컬 회전 후 프리즈. 사전등록 셰이프가 늘어나면
                    # 셰이프마다 이 값이 달라질 수 있다. 사용자 지정
                    # 셰이프는 이 보정을 건너뛰고 world-null(순수
                    # identity) 그대로 유지한다.
                    if not _as_is_custom_shape and \
                            not ControlCurveFactory.is_preset_curve(_as_shape_name):
                        cmds.setAttr(f"{_as_ctrl}.rotateY", -90)
                        cmds.select(_as_ctrl)
                        cmds.makeIdentity(apply=True, translate=False, rotate=True,
                                          scale=False, normal=False)

                    cmds.addAttr(_as_ctrl, longName="Addbone_Set", attributeType="enum",
                                enumName="------------::")
                    cmds.setAttr(f"{_as_ctrl}.Addbone_Set", channelBox=True)
                    # 체인마다 구분자 + IKFK + 회전 속성(체인 자체가 세부 키)
                    self._add_addbone_subkey_attrs(_as_ctrl, _standalone_comps, _extra_comps)
                    self._log(
                        tr("빌드: Addbone_Set_CTRL — 단독 멤버 {p0}개 ({p1})", p0=len(_standalone_comps), p1=', '.join(c.name for c in _standalone_comps))
                    )
            except Exception as _asse:
                import traceback
                self._log(tr("Addbone_Set_CTRL(단독) 빌드 실패: {p0}", p0=_asse))
                self._log(traceback.format_exc())


        # ── Master_Set_CTRL — Addbone 전체 그룹 맨 마지막에 위치.
        #    셰이프는 "master_set" 키(spine_set의 프리셋 목록/기본값을
        #    복사한 독립 키 — spine_Set_CTRL과 라이브로 연결된 게
        #    아니라, Master_Set_CTRL 셰이프를 바꿔도 Spine Set엔
        #    영향 없음)로 관리한다. 색상도 동일하게 "master_set" 색깔
        #    선택기를 읽는다 — 다른 Set_CTRL들과 같은 패턴, 기본값이
        #    노란색(#ffff00)일 뿐 "고정"은 아니라 컬러 피커로 자유롭게
        #    바꿀 수 있다. 개별 컨트롤러 visibility 관리 등 실제 기능
        #    배선은 위치 계산 스크립트와 함께 나중에 이어간다 —
        #    지금은 CTRL 자체만 원점에 생성.
        try:
            if not cmds.objExists("Master_Set_CTRL"):
                _master_shape_sel = self._shape_selectors.get("master_set")
                _master_shape_name = (
                    _master_shape_sel.get_shape() if _master_shape_sel else None
                ) or "cross"
                _master_color_fallback = 17  # 선택기 없을 때 폴백 — Maya 표준 노란색

                # 위치는 함수 상단에서 이미 계산해둔 _master_base_pos
                # (head~root 거리의 30% 위로 띄운 자리)를 재사용한다.
                _master_pos = _master_base_pos

                _master_ctrl = ControlCurveFactory.create(
                    _master_shape_name, "Master_Set_CTRL", size=0.8 * neck_unit,
                    color=_master_color_fallback,
                )
                self._apply_color(_master_ctrl, "master_set", _master_color_fallback)
                _master_offset_local = self._create_offset_hierarchy(
                    _master_ctrl, _master_pos, [0, 0, 0], 1)
                self._created_nodes.append(_master_ctrl)
                if cmds.objExists(_master_offset_local):
                    cmds.parent(_master_offset_local, _bucket)
                _all_set_ctrl_names.append(_master_ctrl)

                # 셰이프가 프론트뷰 기준으로 보기 좋게 정렬되도록
                # 로컬 회전 후 프리즈.
                cmds.setAttr(f"{_master_ctrl}.rotateX", 90)
                cmds.select(_master_ctrl)
                cmds.makeIdentity(apply=True, translate=False, rotate=True,
                                  scale=False, normal=False)

                # Master_Set_offset_local 자체도 전체 프리즈(제공된 구문 그대로 반영 — makeIdentity -apply true
                # -t 1 -r 1 -s 1 -n 0 -pn 0, jointOrient 플래그 없음).
                if cmds.objExists(_master_offset_local):
                    cmds.select(_master_offset_local)
                    cmds.makeIdentity(apply=True, translate=True, rotate=True,
                                      scale=True, normal=0,
                                      preserveNormals=False)

                self._log(tr("빌드: Master_Set_CTRL"))
        except Exception as _mse:
            import traceback
            self._log(tr("Master_Set_CTRL 빌드 실패: {p0}", p0=_mse))
            self._log(traceback.format_exc())

        # 가장자리 기준 배치 — 중심 간격만 같으면 셰이프 폭이
        # 달라(원 1.0, 머리 프리셋 0.55~0.78, necktie 0.33) 보이는 빈 공간이 들쭉날쭉했다.
        # Master_Set부터 슬롯 순서(오른쪽·왼쪽 번갈아)대로 실제 폭을 재서, 가장자리
        # 사이가 컨트롤 크기의 0.5배가 되게 맨 위 오프셋을 옮긴다. 이 함수 안에선
        # 속성 추가만 했고 제약은 뒤 단계에서 걸려서 여기서 옮겨도 안전하다.
        try:
            self._layout_set_ctrls_by_edge(_slot_order, _slot_nodes,
                                           gap=0.5 * (0.8 * neck_unit))
        except Exception as _lye:  # noqa: BLE001
            self._log(tr("Addbone Set 가장자리 배치 실패(중심 간격 그대로): {p0}", p0=_lye), level="경고")

        try:
            self._build_master_set_ctrl_attrs(components)
        except Exception as _msae:
            import traceback
            self._log(tr("Master_Set_CTRL attr 설계 실패: {p0}", p0=_msae))
            self._log(traceback.format_exc())

        # ── Set_parent_CTRL — Master_Set_CTRL과 나머지 Set_CTRL들을
        #    잇는 시각적 연결선(노란 줄). 이번 호출에서 새로 안
        #    만들어졌더라도(이미 존재해서 스킵된 경우) 씬에 실제로
        #    있는 CTRL은 예상 이름으로 다시 확인해서 놓치지 않는다.
        try:
            for _gk, _comps in _by_group.items():
                if self._addbone_is_group(_gk, len(_comps)):
                    _expected = f"{_gk}_Set_CTRL"
                    if (cmds.objExists(_expected)
                            and _expected not in _all_set_ctrl_names):
                        _all_set_ctrl_names.append(_expected)
            for _expected in ("Addbone_Set_CTRL", "Master_Set_CTRL"):
                if (cmds.objExists(_expected)
                        and _expected not in _all_set_ctrl_names):
                    _all_set_ctrl_names.append(_expected)

            def _ctrl_cv_world_positions(ctrl_name):
                _pts = []
                _shapes = cmds.listRelatives(
                    ctrl_name, shapes=True, type="nurbsCurve") or []
                for _shp in _shapes:
                    _n = cmds.getAttr(f"{_shp}.controlPoints", size=True)
                    for _i in range(_n):
                        _pts.append(cmds.xform(
                            f"{_shp}.cv[{_i}]", q=True, ws=True, t=True))
                return _pts

            _min_pt = None
            _max_pt = None
            for _cn in _all_set_ctrl_names:
                if not cmds.objExists(_cn):
                    continue
                for _pt in _ctrl_cv_world_positions(_cn):
                    if _min_pt is None or _pt[0] < _min_pt[0]:
                        _min_pt = _pt
                    if _max_pt is None or _pt[0] > _max_pt[0]:
                        _max_pt = _pt

            if (_min_pt is not None and _max_pt is not None
                    and not cmds.objExists("Set_parent_CTRL")):
                # Master_Set/Addbone_Set 등과 겹치지 않도록, 연결선
                # 전체를 char_length 비례 단위만큼 월드 Ty 아래로
                # 내린다 — 절대 고정값이 아니라 Set_CTRL 크기 기준
                # 비례 거리라 캐릭터 스케일이 달라져도 안전하다.
                _line_y_drop = 1.25 * (0.8 * neck_unit)
                _line_pos = [
                    _master_base_pos[0],
                    _master_base_pos[1] - _line_y_drop,
                    _master_base_pos[2],
                ]

                # TX만 각 극값을 따르고, TY/TZ는 _line_pos(아래로
                # 내린 Master_Set 기준)로 통일한다 — 안 그러면 min/max
                # CV가 서로 다른 TY/TZ를 가질 수 있어서 선이 삐딱하게
                # 나온다(클러스터 + matchTransform -px로도 같은 효과를
                # 낼 수 있지만, 좌표를 이미 들고 있어서 직접 조합하는
                # 게 더 간단).
                _pt0 = [_min_pt[0], _line_pos[1], _line_pos[2]]
                _pt1 = [_max_pt[0], _line_pos[1], _line_pos[2]]
                _curve = cmds.curve(
                    degree=1, point=[_pt0, _pt1], name="Set_parent_CTRL")
                self._created_nodes.append(_curve)
                # 셰이프가 고정된 단순 직선 연결선이라 별도 색상
                # 선택기를 두지 않고, Master_Set_CTRL의 "master_set"
                # 색상 선택을 그대로 따라간다(간단한 구현).
                self._apply_color(_curve, "master_set", 17)

                _sp_offset_local = cmds.group(
                    empty=True, name="Set_parent_CTRL_offset_local")
                cmds.xform(_sp_offset_local, ws=True, t=list(_line_pos))
                self._created_nodes.append(_sp_offset_local)
                # 기본 cmds.parent()는 월드 트랜스폼을 보존하므로,
                # 커브 자체의 시각적 위치(CV 월드 좌표)는 그대로 두고
                # offset_local의 계층상 위치(_line_pos)만 조직적으로
                # 맞춰진다.
                cmds.parent(_curve, _sp_offset_local)
                cmds.parent(_sp_offset_local, _bucket)

                # 피벗을 offset_local(_line_pos) 위치로 맞춘다 —
                # 커브의 CV는 그대로 두고, 회전/스케일 피벗만 조정.
                cmds.xform(_curve, ws=True, pivots=list(_line_pos))

                # Set_parent_CTRL_offset_local 자체도 전체 프리즈
                # (제공된 구문 그대로 반영 — makeIdentity
                # -apply true -t 1 -r 1 -s 1 -n 0 -pn 0, jointOrient
                # 플래그 없음, Master_Set_offset_local과 동일 패턴).
                cmds.select(_sp_offset_local)
                cmds.makeIdentity(apply=True, translate=True, rotate=True,
                                  scale=True, normal=0,
                                  preserveNormals=False)

                # Follow enum attr — "Root:COG:Head:" 하드코딩 대신
                # 계층 네이밍 방식(master_root면 Master/root)과 COG
                # 생성 여부(root-pelvis에서 "빌려온 COG" 옵션을 켰을
                # 때만 COG 항목 포함)에 맞춰 동적으로 구성한다 —
                # Master_Set_CTRL의 COG attr 존재 판정과 완전히 동일한
                # 원칙 재사용. 아직 enum 값에 따라
                # 실제로 부모를 바꾸는 배선(parentConstraint weight
                # 전환)은 이번 단계에 포함하지 않는다 — 나중에 별도로 제공 예정.
                _root_attr, _, _cog_attr, _ = self._resolve_root_cog_attr_names()
                _has_pelvis_fw = any(
                    c.comp_type == "root" and c.notes == "pelvis"
                    for c in components)
                _has_cog_fw = (
                    any(c.comp_type == "root" and c.notes == "COG"
                        for c in components)
                    or (self._pelvis_cog_enabled and _has_pelvis_fw)
                )
                _follow_enum = (
                    f"{_root_attr}:{_cog_attr}:Head:" if _has_cog_fw
                    else f"{_root_attr}:Head:"
                )
                if not cmds.attributeQuery("Follow", node="Set_parent_CTRL", exists=True):
                    cmds.addAttr(
                        "Set_parent_CTRL", longName="Follow",
                        attributeType="enum", enumName=_follow_enum,
                    )
                    cmds.setAttr(
                        "Set_parent_CTRL.Follow", edit=True, keyable=True)

                self._log(
                    tr("빌드: Set_parent_CTRL ({p0}개 Set_CTRL 연결)", p0=len(_all_set_ctrl_names))
                )
        except Exception as _spe:
            import traceback
            self._log(tr("Set_parent_CTRL 빌드 실패: {p0}", p0=_spe))
            self._log(traceback.format_exc())

    def _build_addbone_limb_stretch(self) -> None:
        """팔·다리 마디에 붙은 애드본에 마디 스트레치를 할당한다 — 마디가 늘어나는
        만큼 그 마디에 붙은 애드본도 같이 따라간다. 모든 애드본이 만들어진 뒤 한 번."""
        comps = getattr(self, "_all_components", []) or []
        # 마디 뼈 → (종류, 사이드, 위/아래, 마디 뼈, 다음 뼈)
        segs = {}
        for kind in ("arm", "leg"):
            for side in ("L", "R"):
                r, m, e = self._get_limb_bone_names(kind, side)
                if all(cmds.objExists(x) for x in (r, m, e)):
                    segs[r.split("|")[-1]] = (kind, side, "upper", r, m)
                    segs[m.split("|")[-1]] = (kind, side, "lower", m, e)
        twist_names = {j.split("|")[-1] for c in comps if c.comp_type == "twist"
                       for j in (c.joints or [])}

        def _parent(n):
            return (cmds.listRelatives(n, parent=True, fullPath=True) or [None])[0]

        def _axes(n):
            mm = cmds.xform(n, q=True, ws=True, matrix=True)
            out = []
            for i in range(3):
                v = mm[i * 4:i * 4 + 3]
                ln = math.sqrt(sum(c * c for c in v)) or 1.0
                out.append([c / ln for c in v])
            return out

        shared = {}      # 비율 노드 → (비율² − 1) 출력 플러그
        n_comp = n_jnt = 0
        for comp in comps:
            if comp.comp_type != "extra" or not comp.joints:
                continue
            p = _parent(comp.joints[0])
            # 스파인 계열(spine·neck·head)에 붙은 애드본 — 같은 규칙, 드라이버는 그 뼈의 원본 널,
            # 스트레치는 그 뼈의 로컬 스케일 세 축
            if p and self._addbone_follow_target(p) != p:
                if self._build_addbone_spine_stretch(comp, p, self._addbone_follow_target(p), _axes):
                    n_comp += 1
                    n_jnt += len(comp.joints)
                continue
            if not segs:
                continue
            # 트위스트 뼈에 붙은 애드본(Piao_051 등) — 회전은 그 트위스트 뼈에서
            # 받아 트위스트 비틀림을 같이 받게. 유령 트위스트는
            # 아무것도 연결되지 않아 마디와 같이 움직이니 굳이 쓰지 않는다.
            _tw_parent = None
            _ghost = getattr(self, "_ghost_twist_joints", set())
            while p and (p.split("|")[-1] in twist_names or "twist" in p.split("|")[-1].lower()):
                if _tw_parent is None and p.split("|")[-1] not in _ghost:
                    _tw_parent = p
                p = _parent(p)
            seg = segs.get(p.split("|")[-1]) if p else None
            if not seg:
                continue
            kind, side, which, seg_bone, next_bone = seg
            ratio = self._limb_stretch_ratio(kind, side, which)
            if not ratio:
                continue
            # 마디 축 — 마디 뼈의 축 중 다음 뼈 방향과 가장 나란한 축(하드코딩 없음)
            sp = cmds.xform(seg_bone, q=True, ws=True, t=True)
            npos = cmds.xform(next_bone, q=True, ws=True, t=True)
            d = [b - a for a, b in zip(sp, npos)]
            sax = _axes(seg_bone)
            ax = max(range(3), key=lambda i: abs(sum(x * y for x, y in zip(sax[i], d))))
            u = sax[ax]

            # ① 컨트롤 공간 — 트위스트와 같은 구조(지정):
            #    addbone_X_CTRL_GRP → X_FK_CTRL_GRP → stretch_prtLocal → 첫 offset_local
            #    첫 오프셋이 몸 뼈를 컨스트레인트로 직접 따라가면 prtLocal을 늘이고
            #    줄여도 시작점 위치가 안 바뀐다(위팔을 줄일 때 소매가 안 따라오고,
            #    IK 스트레치가 안 먹던 원인). 그래서 그 컨스트레인트를 지우고
            #    prtLocal 안의 로컬 위치만 갖게 한다 — prtLocal이 마디 축으로
            #    늘고 줄면 시작점도 마디 비율대로 움직인다.
            fk_grp = f"{comp.name}_FK_CTRL_GRP"
            first_off = f"{comp.joints[0].split('|')[-1]}_FK_offset_local"
            if cmds.objExists(fk_grp) and cmds.objExists(first_off):
                for _cn in cmds.listRelatives(first_off, type=(
                        "parentConstraint", "orientConstraint", "pointConstraint"),
                        fullPath=True) or []:
                    cmds.delete(_cn)
                prt = cmds.group(empty=True, name=f"addbone_{comp.name}_stretch_prtLocal")
                self._created_nodes.append(prt)
                prt = cmds.parent(prt, fk_grp)[0]
                cmds.matchTransform(prt, seg_bone)
                cmds.parent(first_off, prt)
                driver = self._limb_twist_driver(kind, side, which) or seg_bone
                self._follow_seg_or_twist(driver, _tw_parent, prt)
                cmds.connectAttr(f"{ratio}.outputX", f"{prt}.scale{'XYZ'[ax]}", force=True)

            # ①-b IK — FK와 같은 구조(지정): IK offset_local도 몸 뼈 직접
            #     추종을 지우고 IK_stretch_prtLocal의 자식으로. prtLocal은 FK와
            #     같은 드라이버·같은 비율.
            ik_off = f"{comp.joints[-1].split('|')[-1]}_IK_offset_local"
            if cmds.objExists(ik_off):
                _ik_par = _parent(ik_off)
                for _cn in cmds.listRelatives(ik_off, type=(
                        "parentConstraint", "orientConstraint", "pointConstraint"),
                        fullPath=True) or []:
                    cmds.delete(_cn)
                prt_ik = cmds.group(empty=True, name=f"addbone_{comp.name}_IK_stretch_prtLocal")
                self._created_nodes.append(prt_ik)
                if _ik_par:
                    prt_ik = cmds.parent(prt_ik, _ik_par)[0]
                cmds.matchTransform(prt_ik, seg_bone)
                cmds.parent(ik_off, prt_ik)
                _drv = self._limb_twist_driver(kind, side, which) or seg_bone
                self._follow_seg_or_twist(_drv, _tw_parent, prt_ik)
                cmds.connectAttr(f"{ratio}.outputX", f"{prt_ik}.scale{'XYZ'[ax]}", force=True)
                # 스플라인 시작점(CurveJnt_01)도 늘어난 공간의 체인 시작점(FK 첫
                # offset_local — prtLocal 안에 고정)을 따라가게. 스플라인 IK 체인은
                # 커브 시작점을 따라가므로 IK 모드의 시작점도 같이 맞춰진다.
                _cj1 = (cmds.ls(f"{comp.name}_CopyBone_IK*_CurveJnt_01") or [None])[0]
                if _cj1 and cmds.objExists(first_off):
                    for _cn in cmds.listRelatives(_cj1, type=(
                            "parentConstraint", "orientConstraint", "pointConstraint"),
                            fullPath=True) or []:
                        cmds.delete(_cn)
                    self._follow_split(first_off, _cj1)

            # ② 바인드 뼈 — 축별 스케일 할당
            if ratio not in shared:
                _sq = cmds.shadingNode("multiplyDivide", asUtility=True,
                                       name=f"{ratio}_addboneSq")
                cmds.connectAttr(f"{ratio}.outputX", f"{_sq}.input1X", force=True)
                cmds.connectAttr(f"{ratio}.outputX", f"{_sq}.input2X", force=True)
                _m1 = cmds.shadingNode("plusMinusAverage", asUtility=True,
                                       name=f"{ratio}_addboneSqMinus1")
                cmds.connectAttr(f"{_sq}.outputX", f"{_m1}.input1D[0]", force=True)
                cmds.setAttr(f"{_m1}.input1D[1]", -1.0)
                self._created_nodes.extend([_sq, _m1])
                shared[ratio] = f"{_m1}.output1D"
            r2m1 = shared[ratio]
            for jnt in comp.joints:
                short = jnt.split("|")[-1]
                w = [sum(x * y for x, y in zip(a, u)) ** 2 for a in _axes(jnt)]
                _mw = cmds.shadingNode("multiplyDivide", asUtility=True,
                                       name=f"{short}_limbStretch_w")
                for c_ in "XYZ":
                    cmds.connectAttr(r2m1, f"{_mw}.input1{c_}", force=True)
                cmds.setAttr(f"{_mw}.input2", *w, type="double3")
                _add = cmds.shadingNode("plusMinusAverage", asUtility=True,
                                        name=f"{short}_limbStretch_plus1")
                cmds.connectAttr(f"{_mw}.output", f"{_add}.input3D[0]", force=True)
                cmds.setAttr(f"{_add}.input3D[1]", 1.0, 1.0, 1.0, type="double3")
                _pw = cmds.shadingNode("multiplyDivide", asUtility=True,
                                       name=f"{short}_limbStretch_sqrt")
                cmds.setAttr(f"{_pw}.operation", 3)
                cmds.connectAttr(f"{_add}.output3D", f"{_pw}.input1", force=True)
                cmds.setAttr(f"{_pw}.input2", 0.5, 0.5, 0.5, type="double3")
                _fin = cmds.shadingNode("multiplyDivide", asUtility=True,
                                        name=f"{short}_limbStretch_scale")
                src = cmds.listConnections(f"{jnt}.scale", source=True,
                                           destination=False, plugs=True) or []
                if src:
                    cmds.connectAttr(src[0], f"{_fin}.input1", force=True)
                else:
                    cmds.setAttr(f"{_fin}.input1", *cmds.getAttr(f"{jnt}.scale")[0],
                                 type="double3")
                cmds.connectAttr(f"{_pw}.output", f"{_fin}.input2", force=True)
                cmds.connectAttr(f"{_fin}.output", f"{jnt}.scale", force=True)
                self._created_nodes.extend([_mw, _add, _pw, _fin])
                n_jnt += 1
            n_comp += 1
            self._log(tr("Addbone 스트레치: {p0} ← {p1}({p2} 마디, 축 {p3}), 뼈 {p4}개 스케일 할당", p0=comp.name, p1=seg_bone.split('|')[-1], p2=tr('위') if which == 'upper' else tr('아래'), p3='XYZ'[ax], p4=len(comp.joints))
                      + (tr(", 회전은 {p0}(트위스트 비틀림)", p0=_tw_parent.split('|')[-1])
                         if _tw_parent else ""))
        if n_comp:
            self._log(tr("빌드: Addbone 팔·다리 스트레치 할당 — 체인 {p0}개, 뼈 {p1}개", p0=n_comp, p1=n_jnt))

    def _build_addbone_spine_stretch(self, comp, bone, driver, _axes) -> bool:
        """스파인 계열 뼈에 붙은 애드본 — 팔·다리 스트레치와 같은 구조.
          addbone_X_CTRL_GRP → X_FK_CTRL_GRP → stretch_prtLocal → 첫 offset_local
        prtLocal: 부모 뼈 방향에 맞춰 두고 그 뼈의 원본 널(driver, 조준 널·Prt_loc)을 parentConstraint로
        따라간다. 스케일은 부모 스킨 뼈의 로컬 scale 세 축을 직결 — 그 뼈가 늘어난 만큼만 오프셋이 밀린다.
        컨스트레인트 대상이 스킨 뼈가 아니라서 SSC 이중 보정(윗 마디 스케일 누수)이 없다.
        뼈 크기: 축 i마다 √(Σₖ wᵢₖ·sₖ²) — wᵢₖ = (애드본 뼈 축 i · 부모 뼈 축 k)². 한 축만 늘이면
        팔·다리 식 √(1 + w(r²−1))과 같다. 기존 스케일 소스(컨트롤)에 곱한다."""
        short_b = bone.split("|")[-1]
        fk_grp = f"{comp.name}_FK_CTRL_GRP"
        first_off = f"{comp.joints[0].split('|')[-1]}_FK_offset_local"
        if not (cmds.objExists(fk_grp) and cmds.objExists(first_off)):
            self._log(tr("Addbone 스파인 스트레치: {p0}의 FK 묶음이 없어 건너뜀", p0=comp.name), level="경고")
            return False

        def _wrap(off, grp_parent, name):
            for _cn in cmds.listRelatives(off, type=(
                    "parentConstraint", "orientConstraint", "pointConstraint"),
                    fullPath=True) or []:
                cmds.delete(_cn)
            prt = cmds.group(empty=True, name=name)
            self._created_nodes.append(prt)
            if grp_parent:
                prt = cmds.parent(prt, grp_parent)[0]
            cmds.matchTransform(prt, bone)
            cmds.parent(off, prt)
            self._created_nodes.append(cmds.parentConstraint(driver, prt, maintainOffset=True)[0])
            cmds.connectAttr(f"{bone}.scale", f"{prt}.scale", force=True)

        _wrap(first_off, fk_grp, f"addbone_{comp.name}_stretch_prtLocal")

        ik_off = f"{comp.joints[-1].split('|')[-1]}_IK_offset_local"
        if cmds.objExists(ik_off):
            _ik_par = (cmds.listRelatives(ik_off, parent=True, fullPath=True) or [None])[0]
            _wrap(ik_off, _ik_par, f"addbone_{comp.name}_IK_stretch_prtLocal")
            _cj1 = (cmds.ls(f"{comp.name}_CopyBone_IK*_CurveJnt_01") or [None])[0]
            if _cj1:
                for _cn in cmds.listRelatives(_cj1, type=(
                        "parentConstraint", "orientConstraint", "pointConstraint"),
                        fullPath=True) or []:
                    cmds.delete(_cn)
                self._follow_split(first_off, _cj1)

        # 부모 뼈 스케일² — 같은 부모 뼈를 쓰는 애드본끼리 공유
        shared = self.__dict__.setdefault("_addbone_spine_sq", {})
        sq = shared.get(short_b)
        if not sq or not cmds.objExists(sq):
            sq = cmds.shadingNode("multiplyDivide", asUtility=True, name=f"{short_b}_addboneScaleSq")
            cmds.connectAttr(f"{bone}.scale", f"{sq}.input1", force=True)
            cmds.connectAttr(f"{bone}.scale", f"{sq}.input2", force=True)
            self._created_nodes.append(sq)
            shared[short_b] = sq
        u = _axes(bone)
        for jnt in comp.joints:
            short = jnt.split("|")[-1]
            a = _axes(jnt)
            _pw = cmds.shadingNode("multiplyDivide", asUtility=True, name=f"{short}_spineStretch_sqrt")
            cmds.setAttr(f"{_pw}.operation", 3)
            cmds.setAttr(f"{_pw}.input2", 0.5, 0.5, 0.5, type="double3")
            self._created_nodes.append(_pw)
            for i, c_ in enumerate("XYZ"):
                w = [sum(x * y for x, y in zip(a[i], u[k])) ** 2 for k in range(3)]
                _vp = cmds.shadingNode("vectorProduct", asUtility=True, name=f"{short}_spineStretch_w{c_}")
                cmds.setAttr(f"{_vp}.operation", 1)
                cmds.setAttr(f"{_vp}.normalizeOutput", 0)
                cmds.connectAttr(f"{sq}.output", f"{_vp}.input1", force=True)
                cmds.setAttr(f"{_vp}.input2", *w, type="double3")
                cmds.connectAttr(f"{_vp}.outputX", f"{_pw}.input1{c_}", force=True)
                self._created_nodes.append(_vp)
            _fin = cmds.shadingNode("multiplyDivide", asUtility=True, name=f"{short}_spineStretch_scale")
            src = cmds.listConnections(f"{jnt}.scale", source=True,
                                       destination=False, plugs=True) or []
            if src:
                cmds.connectAttr(src[0], f"{_fin}.input1", force=True)
            else:
                cmds.setAttr(f"{_fin}.input1", *cmds.getAttr(f"{jnt}.scale")[0], type="double3")
            cmds.connectAttr(f"{_pw}.output", f"{_fin}.input2", force=True)
            cmds.connectAttr(f"{_fin}.output", f"{jnt}.scale", force=True)
            self._created_nodes.append(_fin)
        self._log(tr("Addbone 스파인 스트레치: {p0} ← {p1}(원본 {p2}), 뼈 {p3}개 스케일 할당",
                     p0=comp.name, p1=short_b, p2=driver.split("|")[-1], p3=len(comp.joints)))
        return True

    def _build_addbone_channel_lock(self) -> None:
        """Addbone(extra) 채널 잠금 — IK CTRL은 scale(sx/sy/sz)+v를,
        FK CTRL(체인 전체 관절 각각에 하나씩 생김)은 v만 Lock &
        Hide(잠금+채널박스에서 숨김)로 처리한다(제공된
        예시 그대로 — setAttr -keyable false -channelBox true로
        먼저 채널박스에 노출시킨 뒤, -lock true -keyable false
        -channelBox false로 잠그는 2단계 패턴). Arm/Leg처럼 좌우
        구분이 없는 컴포넌트라 Spine 채널 잠금과 같은 자리(L/R
        루프 밖, 한 번만 실행)에서 호출한다."""
        def _lock_channels(node, channels):
            if not cmds.objExists(node):
                return
            for ch in channels:
                if not cmds.objExists(f"{node}.{ch}"):
                    continue
                cmds.setAttr(f"{node}.{ch}", keyable=False, channelBox=True)
                cmds.setAttr(
                    f"{node}.{ch}", lock=True, keyable=False,
                    channelBox=False)

        _extra_comps = [
            c for c in (getattr(self, "_all_components", []) or [])
            if c.comp_type == "extra" and c.joints]

        _n_ik = _n_fk = 0
        for comp in _extra_comps:
            # IK 컨트롤은 체인 마지막 뼈 이름으로 만들어진다(다른 애드본 함수
            # 전부 같은 규칙). 예전엔 체인 이름으로 찾아서 조용히 건너뛰었다
            # (skirt_side_04_l_IK_CTRL의 스케일·v가 안 잠기던 원인).
            _ik_ctrl = f"{comp.joints[-1].split('|')[-1]}_IK_CTRL"
            if cmds.objExists(_ik_ctrl):
                _lock_channels(_ik_ctrl, ["sx", "sy", "sz", "v"])
                _n_ik += 1

            # FK CTRL은 comp.name(체인 대표 이름) 하나가 아니라,
            # 체인에 속한 관절 전부(comp.joints) 각각에 개별로
            # 생긴다(_build_fk_chain의 "{short}_FK_CTRL" 명명 —
            # 제공된 예시가 skirt_01/02/03 세 개를 다 담고
            # 있던 이유).
            for _jnt in (comp.joints or []):
                _short = _jnt.split("|")[-1]
                _fk_ctrl = f"{_short}_FK_CTRL"
                if cmds.objExists(_fk_ctrl):
                    _lock_channels(_fk_ctrl, ["v"])
                    _n_fk += 1
        self._log(tr("빌드: Addbone 컨트롤 채널 잠금 — IK {p0}개(스케일·v), FK {p1}개(v)", p0=_n_ik, p1=_n_fk))

        # 그룹 Set_CTRL(예: skirt_Set_CTRL — _addbone_group_base_
        # name으로 묶이는 그룹, 멤버 2개 이상)의 TRS+V 전체를 잠근다
        # (제공된 예시 그대로). _build_addbone_group_set_
        # ctrls와 정확히 같은 그룹핑 기준(_addbone_group_base_name)
        # 으로 고유 그룹 키를 뽑아, 멤버가 2개 이상인 그룹에만 적용
        # 한다 — 단독 멤버(1개)는 "Addbone_Set_CTRL"이라는 별도
        # 이름을 쓰므로 이 이름 패턴과 안 맞아 여기서는 제외한다.
        _by_group: dict = {}
        for comp in _extra_comps:
            _gk = self._addbone_group_base_name(comp.name)
            _by_group.setdefault(_gk, []).append(comp)
        _trs_v = ["tx", "ty", "tz", "rx", "ry", "rz", "sx", "sy", "sz", "v"]
        for _gk, _members in _by_group.items():
            if not self._addbone_is_group(_gk, len(_members)):   # 독립 그룹 포함
                continue
            _lock_channels(f"{_gk}_Set_CTRL", _trs_v)

        # 단독 멤버(그룹 아닌, len==1)들이 공유하는 고정 이름
        # "Addbone_Set_CTRL"도 skirt_Set_CTRL과 동일하게 TRS+V
        # 전체를 잠근다. _lock_channels 안에서
        # objExists로 방어하므로 단독 멤버가 하나도 없어 이 노드
        # 자체가 안 만들어진 경우에도 안전하다.
        _lock_channels("Addbone_Set_CTRL", _trs_v)

    def _resolve_addbone_set_ctrl(self, comp) -> str:
        """이 Addbone 컴포넌트가 이름군 그룹에 속하면 그 그룹의
        Set_CTRL({group_key}_Set_CTRL), 단독이면 "Addbone_Set_CTRL"
        을 반환한다 — _build_addbone_group_set_ctrls의 그룹/단독
        분류 로직과 완전히 동일한 원칙("Addbone_Set_CTRL" 하드
        코딩 금지, 실제로 지적된 문제)."""
        _gk = self._addbone_group_base_name(comp.name)
        _all_extra = [
            c for c in getattr(self, "_all_components", [])
            if c.comp_type == "extra" and c.joints
        ]
        _same_group = [
            c for c in _all_extra
            if self._addbone_group_base_name(c.name) == _gk
        ]
        if self._addbone_is_group(_gk, len(_same_group)):
            return f"{_gk}_Set_CTRL"
        return "Addbone_Set_CTRL"

    def _resolve_addbone_ik_null_parent(self, comp) -> str:
        """Addbone IK 관련 널(CopyBone_GRP/CopyBone_IK_offset/
        prt_loc_offset)을 정리해서 넣을 부모 그룹 이름을 반환한다.
        rig_GRP 밑에 Addbone_IK_offset(전역, 한 번만) 신설 — 그 안에,
        이름 그룹에 속한 멤버는 {base}_IK_offset(그룹별로 하나)로
        한 번 더 감싸고, 그룹으로 안 묶이는 단독 멤버는 Addbone_IK_
        offset 바로 밑에 직접 넣는다. 필요한
        그룹이 없으면 이 호출 시점에 새로 만든다."""
        _root = "Addbone_IK_offset"
        if not cmds.objExists(_root):
            _root = cmds.group(empty=True, name=_root)
            self._created_nodes.append(_root)
            if cmds.objExists("rig_GRP"):
                cmds.parent(_root, "rig_GRP")

        _gk = self._addbone_group_base_name(comp.name)
        _all_extra = [
            c for c in getattr(self, "_all_components", [])
            if c.comp_type == "extra" and c.joints
        ]
        _same_group = [
            c for c in _all_extra
            if self._addbone_group_base_name(c.name) == _gk
        ]
        if self._addbone_is_group(_gk, len(_same_group)):
            _grp_name = f"{_gk}_IK_offset"
            if not cmds.objExists(_grp_name):
                _grp_name = cmds.group(empty=True, name=_grp_name)
                self._created_nodes.append(_grp_name)
                cmds.parent(_grp_name, _root)
            return _grp_name
        return _root

    def _resolve_addbone_fk_null_parent(self, comp) -> str:
        """Addbone FK CTRL 관련 그룹(addbone_{comp.name}_CTRL_GRP)을
        정리해서 넣을 부모 그룹 이름을 반환한다. _resolve_addbone_
        ik_null_parent와 완전히 동일한 원칙 —
        ADDBONE_GRP(기존 버킷, rig_GRP 밑) 안에, 이름 그룹에 속한
        멤버는 {base}_CTRL_GRP(그룹별로 하나)로 한 번 더 감싸고,
        그룹으로 안 묶이는 단독 멤버는 ADDBONE_GRP 바로 밑에 직접
        넣는다. 필요한 그룹이 없으면 이 호출 시점에 새로 만든다."""
        _root = self._get_or_create_bucket_grp("ADDBONE_GRP")

        _gk = self._addbone_group_base_name(comp.name)
        _all_extra = [
            c for c in getattr(self, "_all_components", [])
            if c.comp_type == "extra" and c.joints
        ]
        _same_group = [
            c for c in _all_extra
            if self._addbone_group_base_name(c.name) == _gk
        ]
        if self._addbone_is_group(_gk, len(_same_group)):
            _grp_name = f"{_gk}_CTRL_GRP"
            if not cmds.objExists(_grp_name):
                _grp_name = cmds.group(empty=True, name=_grp_name)
                self._created_nodes.append(_grp_name)
                cmds.parent(_grp_name, _root)
            return _grp_name
        return _root

    def _resolve_addbone_ik_attr_base(self, comp) -> str:
        """IK 관련 어트리뷰트(IKFK/FK_visibility/IK_visibility/
        SS_Intensity/IK_Stretch_AND_Squash) 이름에 쓸 기준 이름을
        반환한다. 이 컴포넌트가 이름 그룹에 속하고 그 그룹에서
        "IK 일괄 적용"이 켜져 있으면 그룹 베이스 이름(예: "Bone_
        Hair") 하나로 통합한다. 이름 그룹이 없는 단독 컴포넌트는
        고정 키 "Addbone_Set"의 "IK 일괄 적용"을 대신 확인한다
        (UI의 Addbone_Set 섹션과 동일한 원칙).
        둘 다 아니면 comp.name 그대로 쓴다(그룹 일괄 적용 시 멤버
        수만큼 채널박스에 어트리뷰트가 쌓이는 문제 해결)."""
        # 세부 키 단위 — 같은 세부 키의 체인(좌우 포함)은
        # IKFK·visibility·SS 속성 하나를 공유한다. UI가 대응표를 안 넘긴 경우만
        # 아래 예전 규칙.
        if f"extra_{comp.name}_{comp.side}" in (getattr(self, "_addbone_subkey_of", None) or {}):
            return self._addbone_subkey(comp)
        _gk = self._addbone_group_base_name(comp.name)
        _all_extra = [
            c for c in getattr(self, "_all_components", [])
            if c.comp_type == "extra" and c.joints
        ]
        _same_group = [
            c for c in _all_extra
            if self._addbone_group_base_name(c.name) == _gk
        ]
        _group_ik_enabled = getattr(self, "_addbone_group_ik_enabled", {})
        if self._addbone_is_group(_gk, len(_same_group)):
            if _group_ik_enabled.get(_gk, False):
                return _gk
        elif _group_ik_enabled.get("Addbone_Set", False):
            return "Addbone_Set"
        return comp.name

    def _addbone_group_base_name(self, comp_name: str) -> str:
        """Addbone 그룹 이름 — 모듈 함수 addbone_group_key(UI와 같은 규칙, 한
        곳)를 쓴다. UI의 "그룹 묶기"로 켠 첫 단어(_addbone_merge_prefixes)는
        그 단어로 묶인다. 호출부(Set_CTRL, Master_Set, CTRL_GRP 등)는 그대로."""
        return addbone_group_key(comp_name, getattr(self, "_addbone_merge_prefixes", ()))

    @staticmethod
    def _addbone_is_ik_capable(comp, all_extra_comps) -> bool:
        """rig_builder_ui.py의 동일 이름 메서드와 완전히 같은 로직 —
        이 Addbone(extra) 컴포넌트가 IK를 지원할 수 있는 구조인지
        판정한다. 두 조건을 모두 만족해야 한다:
        1) 2본 이상(단일 뼈는 IK 대상 자체가 아님 — 회전을 풀
           대상이 없음).
        2) 체인의 마지막 뼈 아래에, 다른 Addbone 컴포넌트로 이어지는
           분기가 없어야 한다(트리의 분기점이면 IK 불가).
        Addbone_Set_CTRL/그룹 Set_CTRL의 {comp.name}_IKFK 스위치
        어트리뷰트를 IK 불가능한 단일 조인트 멤버에는 만들지 않기
        위해 사용한다 — 실제로 뒤에 아무 메커니즘도 없는 죽은
        어트리뷰트가 생기는 걸 막는다.
        """
        if len(comp.joints) < 2:
            return False
        last_jnt = comp.joints[-1]
        last_children = cmds.listRelatives(
            last_jnt, children=True, type="joint") or []
        if not last_children:
            return True
        other_first_joints = {
            c.joints[0] for c in all_extra_comps
            if c is not comp and c.joints
        }
        return not any(child in other_first_joints for child in last_children)

    def _get_addbone_anchor_axis(self, jnt: str):
        """addbone(jnt)의 앵커 primary/secondary를 찾는다. 자기 자신이
        자식이 있으면 자기 자식 방향으로 직접 계산하고, 없으면(말단
        addbone) 부모를 계속 타고 올라가면서 "자식이 있어서 계산
        가능한 조상"을 찾아 그 값을 그대로 상속한다 — limb마다(팔은
        upperArm, 다리는 thigh, 몸통은 spine_01처럼) 자기만의 앵커가
        따로 있어서, 이름으로 arm/leg를 억지로 추측하지 않고 실제
        부모 관계를 그대로 타고 올라간다. 루트까지 못 찾으면
        (None, None)."""
        import maya.api.OpenMaya as om

        def _axes(j):
            mat = cmds.getAttr(f"{j}.worldMatrix[0]")
            m = om.MMatrix(mat)
            return {
                "X": om.MVector(m[0], m[1], m[2]).normal(),
                "Y": om.MVector(m[4], m[5], m[6]).normal(),
                "Z": om.MVector(m[8], m[9], m[10]).normal(),
            }

        def _pri_sec(bone, ax):
            up = om.MVector(0, 1, 0)
            dots = {k: abs(bone * v) for k, v in ax.items()}
            pri = max(dots, key=dots.get)
            pri_sign = "+" if (bone * ax[pri]) > 0 else "-"
            rem = {k: v for k, v in ax.items() if k != pri}
            up_dots = {k: up * v for k, v in rem.items()}
            sec = max(rem, key=lambda k: abs(up_dots[k]))
            sec_sign = "+" if up_dots[sec] > 0 else "-"
            return pri_sign + pri, sec_sign + sec

        def _bone_vec(j, exclude=None):
            children = cmds.listRelatives(j, children=True, type="joint") or []
            if not children:
                return None
            candidates = [c for c in children if c != exclude] or children
            p_self = om.MVector(*cmds.xform(j, q=True, ws=True, t=True))
            p_child = om.MVector(*cmds.xform(candidates[0], q=True, ws=True, t=True))
            return (p_child - p_self).normal()

        bone = _bone_vec(jnt)
        if bone is not None:
            _result = _pri_sec(bone, _axes(jnt))
            self._log(tr("Addbone 앵커 {p0}: 자기 자신 체인으로 판정 → primary={p1}, secondary={p2}", p0=jnt, p1=_result[0], p2=_result[1]))
            return _result

        current, prev = jnt, None
        while True:
            parent = cmds.listRelatives(current, parent=True, type="joint") or []
            if not parent:
                self._log(tr("Addbone 앵커 {p0}: 부모 체인 끝까지 갔지만 계산 가능한 조상을 못 찾음 — 판정 불가", p0=jnt), level="경고")
                return None, None
            parent = parent[0]

            # Pelvis는 자기 자식(thigh/tail/addbone 등 여러 갈래)이
            # 아니라 spine_01(COG의 형제)을 따르는 컨벤션이라, 자식
            # 방향으로 계산하면 안 된다 — 이미 확정되어 있는
            # self._spine_axis_key를 그대로 반환한다.
            if parent.split("|")[-1] == "Pelvis" and self._spine_axis_key:
                self._log(tr("Addbone 앵커 {p0}: {p1}(Pelvis) 도달 → spine_01 축 상속 = {p2}", p0=jnt, p1=parent, p2=self._spine_axis_key))
                return self._spine_axis_key

            p_bone = _bone_vec(parent, exclude=(prev if prev else current))
            if p_bone is not None:
                _result = _pri_sec(p_bone, _axes(parent))
                self._log(tr("Addbone 앵커 {p0}: {p1}까지 타고 올라가서 판정 → primary={p2}, secondary={p3}", p0=jnt, p1=parent, p2=_result[0], p3=_result[1]))
                return _result
            prev, current = current, parent

    def _build_addbone_ik_prt_loc(self, comp, joints: list, side_suffix: str) -> None:
        """Addbone IK — Prt_loc 시스템(Leg/Arm과 동일한 원리) +
        관절별 IKFK_Scale_blend + 마무리 정리. 제공된
        MEL 스크립트 반영. 본 개수만큼 전부 for문으로 동적 처리.

        관절마다:
          1) Addbone_{name}_IKFK_Scale_blend_{i} — CopyBone_IK.scale
             ↔ CopyBone_FK.scale을 IKFK로 블렌딩해 실제 뼈 scale에.
          2) {jnt}_prt_loc 로케이터 — 실제 뼈 위치에 매칭, 하나의
             그룹으로 묶어 rig_GRP 밑에.
          3) 그 prt_loc에 CopyBone_IK(가중치=IKFK)와 CopyBone_FK
             (가중치=reverse(IKFK), Visibility 단계에서 이미 만든
             reverse 노드 재사용)를 각각 parentConstraint.
          4) 실제 뼈가 그 prt_loc에 point/orientConstraint.

        마지막으로 내부 인프라(CopyBone_GRP, IK 커브 셋업 그룹,
        prt_loc 그룹) visibility를 숨기고, 기본값(SS_Intensity=1,
        IKFK=1)을 맞춘다.
        """
        _base_names = [self._strip_side_suffix(j.split("|")[-1]) for j in joints]
        _cb_ik_names = [f"{b}_CopyBone_IK{side_suffix}" for b in _base_names]
        _cb_fk_names = [f"{b}_CopyBone_FK{side_suffix}" for b in _base_names]
        _set_ctrl = self._resolve_addbone_set_ctrl(comp)
        _attr_base = self._resolve_addbone_ik_attr_base(comp)
        _ikfk_attr = f"{_set_ctrl}.{_attr_base}_IKFK"
        _reverse = f"Addbone_{comp.name}_reverse{side_suffix}"

        _prt_locs = []
        for i, jnt in enumerate(joints):
            short = jnt.split("|")[-1]
            _cb_ik = _cb_ik_names[i]
            _cb_fk = _cb_fk_names[i]

            # ── 관절별 IKFK_Scale_blend ──
            _sblend = cmds.shadingNode(
                "blendColors", asUtility=True,
                name=f"Addbone_{comp.name}_IKFK_Scale_blend_{i + 1}{side_suffix}")
            self._created_nodes.append(_sblend)
            if cmds.objExists(_ikfk_attr):
                cmds.connectAttr(_ikfk_attr, f"{_sblend}.blender", force=True)
            else:
                self._log(
                    tr("Addbone(IK Prt_loc): {p0}을 찾지 못해 {p1}.blender 연결 건너뜀", p0=_ikfk_attr, p1=_sblend)
                )
            if cmds.objExists(_cb_ik):
                cmds.connectAttr(f"{_cb_ik}.scale", f"{_sblend}.color1", force=True)
            if cmds.objExists(_cb_fk):
                cmds.connectAttr(f"{_cb_fk}.scale", f"{_sblend}.color2", force=True)
            cmds.connectAttr(f"{_sblend}.output", f"{jnt}.scale", force=True)

            # ── Prt_loc 로케이터 ──
            _prt_loc = cmds.spaceLocator(name=f"{short}_prt_loc")[0]
            self._created_nodes.append(_prt_loc)
            cmds.matchTransform(_prt_loc, jnt)
            _prt_locs.append(_prt_loc)

        # ── 전부 하나의 그룹으로 묶어 Addbone_IK_offset 하위 구조
        #    밑에 ──
        cmds.select(_prt_locs, replace=True)
        cmds.group(name=f"{comp.name}_prt_loc_offset")
        _prt_loc_offset = f"{comp.name}_prt_loc_offset"
        self._created_nodes.append(_prt_loc_offset)
        cmds.parent(_prt_loc_offset, self._resolve_addbone_ik_null_parent(comp))

        # ── 관절별 IK/FK parentConstraint(가중치 연결) + 실제 뼈 구동 ──
        for i, jnt in enumerate(joints):
            _prt_loc = _prt_locs[i]
            _cb_ik = _cb_ik_names[i]
            _cb_fk = _cb_fk_names[i]
            _c = None

            if cmds.objExists(_cb_ik):
                _c = cmds.parentConstraint(_cb_ik, _prt_loc, maintainOffset=True)[0]
                self._created_nodes.append(_c)
                if cmds.objExists(_ikfk_attr):
                    cmds.connectAttr(
                        _ikfk_attr,
                        f"{_c}.{_cb_ik.split('|')[-1]}W0", force=True)
            else:
                self._log(
                    tr("Addbone(IK Prt_loc): {p0}을 찾지 못해 {p1} IK 연결 건너뜀", p0=_cb_ik, p1=_prt_loc)
                )

            # FK 대상 — FK 카피본 대신 FK 컨트롤.
            # 카피본은 늘어난 앞 카피본의 자식이라 회전이 틀어질 수 있다.
            _fk_ctrl_src = f"{jnt.split('|')[-1]}_FK_CTRL"
            if cmds.objExists(_fk_ctrl_src):
                _cb_fk = _fk_ctrl_src
            if cmds.objExists(_cb_fk):
                # Maya의 parentConstraint는 이미 컨스트레인트된 오브
                # 젝트에 다시 호출되면 새 노드를 만들지 않고 기존
                # 노드(_c)에 타겟을 추가하는 표준 동작을 한다(제공된 스크립트도 IK/FK 둘 다 같은 노드 이름
                # "..._prt_loc_parentConstraint1"을 참조 — 실제로
                # 같은 노드라는 뜻). _c와 같은 노드면 중복으로 목록에
                # 추가하지 않는다.
                _c2 = cmds.parentConstraint(_cb_fk, _prt_loc, maintainOffset=True)[0]
                if _c2 != _c:
                    self._created_nodes.append(_c2)
                if cmds.objExists(_reverse):
                    cmds.connectAttr(
                        f"{_reverse}.outputX",
                        f"{_c2}.{self._pc_weight_alias(_c2, _cb_fk)}", force=True)
            else:
                self._log(
                    tr("Addbone(IK Prt_loc): {p0}을 찾지 못해 {p1} FK 연결 건너뜀", p0=_cb_fk, p1=_prt_loc)
                )

            _pc = cmds.pointConstraint(_prt_loc, jnt, maintainOffset=True)[0]
            self._created_nodes.append(_pc)
            _oc = cmds.orientConstraint(_prt_loc, jnt, maintainOffset=True)[0]
            self._created_nodes.append(_oc)

        # ── 마무리 — 내부 인프라 숨김 + 기본값 ──
        _limb_label = comp.name[0].upper() + comp.name[1:] if comp.name else "Limb"
        _copybone_grp = f"{_limb_label}_CopyBone_GRP"
        _ik_setup_offset = f"{comp.name}_CopyBone_IK{side_suffix}_offset"
        for _hide_grp in (_copybone_grp, _ik_setup_offset, _prt_loc_offset):
            if cmds.objExists(_hide_grp):
                cmds.setAttr(f"{_hide_grp}.visibility", 0)

        _intensity_attr = f"{_set_ctrl}.{_attr_base}_SS_Intensity"
        if cmds.objExists(_intensity_attr):
            cmds.setAttr(_intensity_attr, 1)
        if cmds.objExists(_ikfk_attr):
            cmds.setAttr(_ikfk_attr, 1)

        self._log(tr("빌드: {p0} Addbone IK Prt_loc 시스템 완료", p0=comp.name))

    def _build_addbone_ik_visibility(self, comp, joints: list, side_suffix: str) -> None:
        """Addbone IK — FK/IK 각각의 visibility를 Auto/On/Off로 제어
        하는 네트워크. 제공된 MEL 스크립트 반영.

        FK visibility(tail_FK_CTRL_GRP.visibility):
          - Off(2): 항상 0
          - Auto(0)/On(1): (1-IKFK) + (On이면 1, 아니면 0)
            → Auto면 IKFK 블렌드를 따라 자동 전환, On이면 IKFK와
              무관하게 항상 보임.

        IK visibility({end}_IK_offset_local.visibility): 동일한
        원리인데 IKFK를 그대로(반전 없이) 사용 — IK는 IKFK가 클수록
        보여야 하므로.

        끝으로, IK offset_local은 실제 부모 뼈(_real_parent, 컨트롤러
        아님 — Addbone FK 체인의 첫 링크와 동일한 원칙)에 parent
        Constraint로 라이브 추적된다.
        """
        _end_short = joints[-1].split("|")[-1]
        _fk_ctrl_grp = f"{comp.name}_FK_CTRL_GRP"
        _ik_offset_local = f"{_end_short}_IK_offset_local"
        _set_ctrl = self._resolve_addbone_set_ctrl(comp)
        _attr_base = self._resolve_addbone_ik_attr_base(comp)
        _fk_vis_attr = f"{_set_ctrl}.{_attr_base}_FK_visibility"
        _ik_vis_attr = f"{_set_ctrl}.{_attr_base}_IK_visibility"
        _ikfk_attr = f"{_set_ctrl}.{_attr_base}_IKFK"

        # 주의 — Set_CTRL과 그 위의 FK_visibility/IK_visibility/IKFK
        # 어트리뷰트는 build() 후처리 단계(_build_addbone_group_
        # set_ctrls, 메인 컴포넌트 루프가 다 끝난 뒤)에서 만들어지는데,
        # 이 함수는 그 루프 "도중"에 이미 호출된다 — 즉 이 시점엔
        # 저 어트리뷰트들이 아직 없다(실제로 겪은 문제 —
        # 예전엔 여기서 조기 return 해서 유틸리티 노드조차 하나도
        # 안 만들어졌음). 그래서 유틸리티 노드는 존재 여부와 무관
        # 하게 항상 만들고, 어트리뷰트 연결만 각각 objExists로 조건부
        # 처리한다(Stretch/Squash 함수와 동일한 원칙).

        # ── reverse(IKFK) — FK visibility 쪽에서 씀 ──
        _reverse = cmds.shadingNode(
            "reverse", asUtility=True, name=f"Addbone_{comp.name}_reverse{side_suffix}")
        self._created_nodes.append(_reverse)
        if cmds.objExists(_ikfk_attr):
            cmds.connectAttr(_ikfk_attr, f"{_reverse}.inputX", force=True)
        else:
            self._log(
                tr("Addbone(IK Visibility): {p0}을 찾지 못해 연결 건너뜀", p0=_ikfk_attr)
            )

        # ── FK visibility 네트워크 ──
        _fk_con1 = cmds.shadingNode(
            "condition", asUtility=True,
            name=f"Addbone_{comp.name}_FK_visibility_con1{side_suffix}")
        _fk_con2 = cmds.shadingNode(
            "condition", asUtility=True,
            name=f"Addbone_{comp.name}_FK_visibility_con2{side_suffix}")
        _fk_pm1 = cmds.shadingNode(
            "plusMinusAverage", asUtility=True,
            name=f"Addbone_{comp.name}_FK_visibility_pm1{side_suffix}")
        for _n_ in (_fk_con1, _fk_con2, _fk_pm1):
            self._created_nodes.append(_n_)

        cmds.setAttr(f"{_fk_con1}.secondTerm", 1)
        cmds.setAttr(f"{_fk_con1}.colorIfTrueR", 1)
        cmds.setAttr(f"{_fk_con1}.colorIfTrueG", 0)
        cmds.setAttr(f"{_fk_con1}.colorIfTrueB", 0)
        cmds.setAttr(f"{_fk_con1}.colorIfFalseR", 0)
        cmds.setAttr(f"{_fk_con1}.colorIfFalseG", 0)
        cmds.setAttr(f"{_fk_con1}.colorIfFalseB", 0)

        cmds.setAttr(f"{_fk_con2}.secondTerm", 2)
        cmds.setAttr(f"{_fk_con2}.colorIfTrueR", 0)
        cmds.setAttr(f"{_fk_con2}.colorIfTrueG", 0)
        cmds.setAttr(f"{_fk_con2}.colorIfTrueB", 0)
        cmds.setAttr(f"{_fk_con2}.colorIfFalseG", 0)
        cmds.setAttr(f"{_fk_con2}.colorIfFalseB", 0)

        if cmds.objExists(_fk_vis_attr):
            cmds.connectAttr(_fk_vis_attr, f"{_fk_con1}.firstTerm", force=True)
            cmds.connectAttr(_fk_vis_attr, f"{_fk_con2}.firstTerm", force=True)
        else:
            self._log(
                tr("Addbone(IK Visibility): {p0}을 찾지 못해 연결 건너뜀", p0=_fk_vis_attr)
            )
        cmds.connectAttr(f"{_reverse}.outputX", f"{_fk_pm1}.input1D[0]", force=True)
        cmds.connectAttr(f"{_fk_con1}.outColorR", f"{_fk_pm1}.input1D[1]", force=True)
        cmds.connectAttr(f"{_fk_pm1}.output1D", f"{_fk_con2}.colorIfFalseR", force=True)
        if cmds.objExists(_fk_ctrl_grp):
            cmds.connectAttr(f"{_fk_con2}.outColorR",
                             f"{_fk_ctrl_grp}.visibility", force=True)
        else:
            self._log(
                tr("Addbone(IK Visibility): {p0}을 찾지 못해 visibility 연결 건너뜀", p0=_fk_ctrl_grp)
            )

        # ── IK visibility 네트워크 — IKFK를 반전 없이 그대로 사용 ──
        _ik_con1 = cmds.shadingNode(
            "condition", asUtility=True,
            name=f"Addbone_{comp.name}_IK_visibility_con1{side_suffix}")
        _ik_con2 = cmds.shadingNode(
            "condition", asUtility=True,
            name=f"Addbone_{comp.name}_IK_visibility_con2{side_suffix}")
        _ik_pm1 = cmds.shadingNode(
            "plusMinusAverage", asUtility=True,
            name=f"Addbone_{comp.name}_IK_visibility_pm1{side_suffix}")
        for _n_ in (_ik_con1, _ik_con2, _ik_pm1):
            self._created_nodes.append(_n_)

        cmds.setAttr(f"{_ik_con1}.secondTerm", 1)
        cmds.setAttr(f"{_ik_con1}.colorIfTrueR", 1)
        cmds.setAttr(f"{_ik_con1}.colorIfTrueG", 0)
        cmds.setAttr(f"{_ik_con1}.colorIfTrueB", 0)
        cmds.setAttr(f"{_ik_con1}.colorIfFalseR", 0)
        cmds.setAttr(f"{_ik_con1}.colorIfFalseG", 0)
        cmds.setAttr(f"{_ik_con1}.colorIfFalseB", 0)

        cmds.setAttr(f"{_ik_con2}.secondTerm", 2)
        cmds.setAttr(f"{_ik_con2}.colorIfTrueR", 0)
        cmds.setAttr(f"{_ik_con2}.colorIfTrueG", 0)
        cmds.setAttr(f"{_ik_con2}.colorIfTrueB", 0)
        cmds.setAttr(f"{_ik_con2}.colorIfFalseG", 0)
        cmds.setAttr(f"{_ik_con2}.colorIfFalseB", 0)

        if cmds.objExists(_ik_vis_attr):
            cmds.connectAttr(_ik_vis_attr, f"{_ik_con1}.firstTerm", force=True)
            cmds.connectAttr(_ik_vis_attr, f"{_ik_con2}.firstTerm", force=True)
        else:
            self._log(
                tr("Addbone(IK Visibility): {p0}을 찾지 못해 연결 건너뜀", p0=_ik_vis_attr)
            )
        if cmds.objExists(_ikfk_attr):
            cmds.connectAttr(_ikfk_attr, f"{_ik_pm1}.input1D[0]", force=True)
        cmds.connectAttr(f"{_ik_con1}.outColorR", f"{_ik_pm1}.input1D[1]", force=True)
        cmds.connectAttr(f"{_ik_pm1}.output1D", f"{_ik_con2}.colorIfFalseR", force=True)
        if cmds.objExists(_ik_offset_local):
            cmds.connectAttr(f"{_ik_con2}.outColorR",
                             f"{_ik_offset_local}.visibility", force=True)

            # 상위 뼈(실제 부모, 컨트롤러 아님)가 IK offset_local에
            # parentConstraint — FK 체인 첫 링크와 동일한 원칙.
            _real_parent = (cmds.listRelatives(joints[0], parent=True,
                                               fullPath=True) or [None])[0]
            if _real_parent:
                self._follow_split(self._addbone_follow_target(_real_parent), _ik_offset_local)
        else:
            self._log(
                tr("Addbone(IK Visibility): {p0}을 찾지 못해 visibility/부모 추적 연결 건너뜀", p0=_ik_offset_local)
            )

        self._log(tr("빌드: {p0} Addbone IK Visibility 네트워크 완료", p0=comp.name))

    def _build_addbone_ik_curve_setup(self, comp, joints: list, side_suffix: str) -> None:
        """Addbone IK 전용 스플라인 커브 + Stretch/Squash 셋업 —
        제공된 MEL 스크립트 반영. 본 개수(len(joints))에
        따라 전부 동적으로 처리하며, comp.name 기반으로만 이름을
        짓는다("tail" 같은 하드코딩 없음).

        핵심 — 커브/클러스터/CurveJnt/스킨/Stretch-Squash 네트워크는
        IK 솔버 선택(Spline/SC)과 무관하게 항상 만들어진다. 커브는
        Stretch/Squash "측정"용 인프라라, SC 솔버를 써도 관절 구동
        방식만 다를 뿐 커브 기반 측정은 그대로 필요하다(실제로 지적된 문제 — 처음엔 이걸 Spline 전용으로 착각).
        솔버 선택에 따라 갈리는 건 오직 ikHandle 생성 방식 하나뿐:
        - "spline": ikSplineSolver, 커브가 실제로 관절을 구동.
        - "sc": ikSCsolver, 커브 없이 시작~끝 직결 + 끝 IK CTRL을
          ikHandle 자체에 parentConstraint.
        """
        import random

        _base_names = [self._strip_side_suffix(j.split("|")[-1]) for j in joints]
        _cb_ik_names = [f"{b}_CopyBone_IK{side_suffix}" for b in _base_names]
        for _cb in _cb_ik_names:
            if not cmds.objExists(_cb):
                self._log(
                    tr("Addbone(IK Curve): {p0}을 찾지 못해 IK 커브 셋업 건너뜀", p0=_cb)
                )
                return

        _addbone_copy_ik = f"{comp.name}_CopyBone_IK{side_suffix}"
        _n = len(joints)
        _key = f"extra_{comp.name}_{comp.side}"
        _solver = getattr(self, "_addbone_ik_solver", {}).get(_key, "spline")

        _end_short = joints[-1].split("|")[-1]
        _ik_ctrl_name = f"{_end_short}_IK_CTRL"

        _real_parent = (cmds.listRelatives(joints[0], parent=True,
                                           fullPath=True) or [None])[0]

        # ── 1) 커브 생성(degree 1) ──
        # Spline은 현행대로 본 개수(N)만큼 CV를 잡아 전체 관절 모양을
        # 따라가야 하지만(ikSplineSolver가 실제로 이 커브를 따라
        # 관절을 구동하니까), SC는 관절 구동을 커브가 아니라 자체
        # 계산으로 하므로 커브가 순수 "Stretch/Squash 측정용" 직선
        # 하나면 충분하다 — CV 2개(시작/끝 관절 위치)만 잡는다(제공된 SC 전용 스크립트 반영).
        _curve_point_count = _n if _solver == "spline" else 2
        _cluster_targets = (
            _cb_ik_names if _solver == "spline"
            else [_cb_ik_names[0], _cb_ik_names[-1]]
        )

        _pts = [
            (random.uniform(-10, 10), random.uniform(-10, 10),
             random.uniform(-10, 10))
            for _ in range(_curve_point_count)
        ]
        _curve = cmds.curve(degree=1, point=_pts)
        _curve = cmds.rename(_curve, f"{comp.name}_Addbone_IK_Curve{side_suffix}")

        # ── 2) 각 CV에 클러스터 적용 후 CopyBone_IK 위치로 매칭 ──
        _clusters = []
        for i, _target in enumerate(_cluster_targets):
            cmds.select(f"{_curve}.cv[{i}]", replace=True)
            _cls = cmds.cluster()
            _cls_handle = cmds.rename(_cls[1], f"{comp.name}_curveClu_{i}{side_suffix}")
            _clusters.append(_cls_handle)
            cmds.matchTransform(_cls_handle, _target)
        cmds.select(clear=True)

        _final_curve = cmds.duplicate(_curve)[0]
        _final_curve = cmds.rename(_final_curve, f"{_addbone_copy_ik}_curve")
        self._created_nodes.append(_final_curve)

        for _cls_handle in _clusters:
            cmds.delete(_cls_handle)
        cmds.delete(_curve)

        # ── 3) IK 전용 조인트 2개(시작/끝, 본 개수와 무관하게 항상
        #    2개) — Stretch/Squash 측정용 커브에 스킨하기 위함 ──
        cmds.select(clear=True)
        _curve_jnt_1 = cmds.joint(position=(0, 0, 0))
        cmds.select(clear=True)
        _curve_jnt_2 = cmds.joint(position=(0, 0, 0))
        cmds.matchTransform(_curve_jnt_1, _cb_ik_names[0])
        cmds.matchTransform(_curve_jnt_2, _cb_ik_names[-1])
        _curve_jnt_1 = cmds.rename(
            _curve_jnt_1, f"{_addbone_copy_ik}_CurveJnt_01")
        _curve_jnt_2 = cmds.rename(
            _curve_jnt_2, f"{_addbone_copy_ik}_CurveJnt_02")
        self._created_nodes.append(_curve_jnt_1)
        self._created_nodes.append(_curve_jnt_2)

        # ── 4) ikHandle — 여기만 솔버 선택으로 갈린다 ──
        if _solver == "spline":
            _ik_handle = cmds.ikHandle(
                startJoint=_cb_ik_names[0], endEffector=_cb_ik_names[-1],
                solver="ikSplineSolver", curve=_final_curve,
                createCurve=False, parentCurve=False)[0]
        else:  # sc — 커브는 측정용으로만 쓰고, 관절 구동은 직결.
            _ik_handle = cmds.ikHandle(
                startJoint=_cb_ik_names[0], endEffector=_cb_ik_names[-1],
                solver="ikSCsolver", sticky="sticky")[0]
        _ik_handle = cmds.rename(_ik_handle, f"{_addbone_copy_ik}_ikhandle")
        self._created_nodes.append(_ik_handle)
        if _solver != "spline" and cmds.objExists(_ik_ctrl_name):
            _c = cmds.parentConstraint(
                _ik_ctrl_name, _ik_handle, maintainOffset=True)[0]
            self._created_nodes.append(_c)
        elif _solver != "spline":
            self._log(
                tr("Addbone(IK Curve): {p0}을 찾지 못해 {p1} 연결 건너뜀", p0=_ik_ctrl_name, p1=_ik_handle)
            )

        # ── 5) 커브에 스킨 바인딩 ──
        cmds.select(_curve_jnt_1, replace=True)
        cmds.select(_curve_jnt_2, add=True)
        cmds.select(_final_curve, add=True)
        _skin = cmds.skinCluster(
            toSelectedBones=True, bindMethod=0, skinMethod=0,
            normalizeWeights=1, weightDistribution=0,
            obeyMaxInfluences=True, removeUnusedInfluence=False)[0]
        _skin = cmds.rename(_skin, f"{_addbone_copy_ik}_SetUp_skinCluster_01")
        self._created_nodes.append(_skin)
        cmds.select(clear=True)

        # ── 6) 그룹핑 ──
        cmds.select(_curve_jnt_1, replace=True)
        cmds.select(_curve_jnt_2, add=True)
        cmds.group(name=f"{_addbone_copy_ik}_CurveJnt_offset")
        _curvejnt_offset = f"{_addbone_copy_ik}_CurveJnt_offset"
        self._created_nodes.append(_curvejnt_offset)

        # CurveJnt_offset(기존 그대로 유지)을 새 빈 그룹(월드 원점에
        # 기즈모 위치)으로 한 번 더 감싼다 — GlobalScale 사전 작업,
        # upperArm_l_IK_CTRL_GRP를 만들었을 때와 완전히 동일한 원칙
        #. comp.name 기반으로만 이름을 짓는
        # 범용 함수라, 다른 Addbone의 IK 구조에도 자동으로 동일하게
        # 적용된다.
        _curvejnt_grp = cmds.group(
            empty=True, name=f"{_addbone_copy_ik}_CurveJnt_GRP")
        self._created_nodes.append(_curvejnt_grp)
        cmds.parent(_curvejnt_offset, _curvejnt_grp)

        cmds.select(_final_curve, replace=True)
        cmds.select(_curvejnt_grp, add=True)
        cmds.select(_ik_handle, add=True)
        cmds.group(name=f"{_addbone_copy_ik}_offset")
        _ik_setup_offset = f"{_addbone_copy_ik}_offset"
        self._created_nodes.append(_ik_setup_offset)
        cmds.parent(_ik_setup_offset, self._resolve_addbone_ik_null_parent(comp))

        # ── 7) 시작/끝 CurveJnt 파렌팅 ──
        if cmds.objExists(_ik_ctrl_name):
            _c = cmds.parentConstraint(
                _ik_ctrl_name, _curve_jnt_2, maintainOffset=True)[0]
            self._created_nodes.append(_c)
        if _real_parent:
            self._follow_split(self._addbone_follow_target(_real_parent), _curve_jnt_1)

        # ── 8) Stretch/Squash 네트워크 — 솔버 선택과 무관하게 항상
        #    실행(커브는 측정용 인프라라 SC여도 동일하게 필요) ──
        # curveInfo(현재 길이) ÷ 빌드 시점 arclen 스냅샷(Global_
        # Scale로 보정) = Stretch 비율 → Squash(부피 보존, -1
        # 제곱) → Stretch/Squash/Both 선택 → SS_Intensity로 블렌드
        # → 첫 관절 스케일에 적용. tier1 컨트롤러(root_CTRL 등)와
        # Set_CTRL(그룹/단독) 이름은 절대 하드코딩하지 않고 전부
        # 동적으로 조회한다(강하게 지적한 부분).
        _curve_info = cmds.shadingNode(
            "curveInfo", asUtility=True, name=f"{_addbone_copy_ik}_curveInfo")
        self._created_nodes.append(_curve_info)
        cmds.connectAttr(f"{_final_curve}.worldSpace[0]",
                         f"{_curve_info}.inputCurve", force=True)

        _mdv_stretch = cmds.shadingNode(
            "multiplyDivide", asUtility=True,
            name=f"Addbone_{comp.name}_IK_Stretch{side_suffix}")
        _mdv_squash = cmds.shadingNode(
            "multiplyDivide", asUtility=True,
            name=f"Addbone_{comp.name}_IK_Squash{side_suffix}")
        _mdv_gscale = cmds.shadingNode(
            "multiplyDivide", asUtility=True,
            name=f"Addbone_{comp.name}_IK_grobalScale{side_suffix}")
        _con_st = cmds.shadingNode(
            "condition", asUtility=True,
            name=f"Addbone_{comp.name}_IK_con_St{side_suffix}")
        _con_sq = cmds.shadingNode(
            "condition", asUtility=True,
            name=f"Addbone_{comp.name}_IK_con_Sq{side_suffix}")
        _ss_intensity = cmds.shadingNode(
            "blendColors", asUtility=True,
            name=f"Addbone_{comp.name}_IK_SS_intensity{side_suffix}")
        for _n_ in (_mdv_stretch, _mdv_squash, _mdv_gscale, _con_st,
                   _con_sq, _ss_intensity):
            self._created_nodes.append(_n_)

        _curve_len = cmds.arclen(_final_curve)
        cmds.setAttr(f"{_mdv_gscale}.input1X", _curve_len)
        cmds.setAttr(f"{_mdv_stretch}.operation", 2)
        cmds.setAttr(f"{_mdv_squash}.operation", 3)
        cmds.setAttr(f"{_mdv_squash}.input2X", -1)
        cmds.setAttr(f"{_con_st}.secondTerm", 2)
        cmds.setAttr(f"{_con_st}.colorIfTrueR", 1)
        cmds.setAttr(f"{_con_sq}.secondTerm", 1)
        cmds.setAttr(f"{_con_sq}.colorIfTrueR", 1)
        cmds.setAttr(f"{_ss_intensity}.color2R", 1)
        cmds.setAttr(f"{_ss_intensity}.color2G", 1)

        cmds.connectAttr(f"{_curve_info}.arcLength",
                         f"{_mdv_stretch}.input1X", force=True)

        _tier1_ctrl = self._resolve_global_scale_source()
        if _tier1_ctrl:
            cmds.connectAttr(f"{_tier1_ctrl}.Global_Scale",
                             f"{_mdv_gscale}.input2X", force=True)
        else:
            self._log(
                tr("Addbone(IK Stretch): Global_Scale을 가진 tier1 "
                "컨트롤을 찾지 못해 연결 건너뜀")
            )
        cmds.connectAttr(f"{_mdv_gscale}.outputX",
                         f"{_mdv_stretch}.input2X", force=True)
        cmds.connectAttr(f"{_mdv_stretch}.outputX",
                         f"{_mdv_squash}.input1X", force=True)
        cmds.connectAttr(f"{_mdv_stretch}.outputX",
                         f"{_con_st}.colorIfFalseR", force=True)
        cmds.connectAttr(f"{_mdv_squash}.outputX",
                         f"{_con_sq}.colorIfFalseR", force=True)
        cmds.connectAttr(f"{_con_st}.outColorR",
                         f"{_ss_intensity}.color1R", force=True)
        cmds.connectAttr(f"{_con_sq}.outColorR",
                         f"{_ss_intensity}.color1G", force=True)

        _set_ctrl = self._resolve_addbone_set_ctrl(comp)
        _attr_base = self._resolve_addbone_ik_attr_base(comp)
        _ss_attr = f"{_set_ctrl}.{_attr_base}_IK_Stretch_AND_Squash"
        _intensity_attr = f"{_set_ctrl}.{_attr_base}_SS_Intensity"
        if cmds.objExists(_ss_attr):
            cmds.connectAttr(_ss_attr, f"{_con_st}.firstTerm", force=True)
            cmds.connectAttr(_ss_attr, f"{_con_sq}.firstTerm", force=True)
        else:
            self._log(
                tr("Addbone(IK Stretch): {p0}을 찾지 못해 연결 건너뜀", p0=_ss_attr)
            )
        if cmds.objExists(_intensity_attr):
            cmds.connectAttr(_intensity_attr, f"{_ss_intensity}.blender",
                             force=True)
        else:
            self._log(
                tr("Addbone(IK Stretch): {p0}을 찾지 못해 연결 건너뜀", p0=_intensity_attr)
            )

        # 핵심 — outputR은 업벡터(길이 방향 축)에, outputG는 나머지
        # 두 축에 연결한다. Addbone은 2본 이상에서만 IK를 지원
        # 하므로, joints[0]→joints[1] 방향으로 시작 지점 기준
        # 업벡터를 정확히 판단할 수 있다.
        _primary_axis = self._detect_primary_axis_from_joint(
            joints[0], joints[1]) if len(joints) > 1 else None
        _up_axis = _primary_axis[-1] if _primary_axis else "Y"
        _other_axes = [a for a in ("X", "Y", "Z") if a != _up_axis]

        # IK CTRL의 주축(Stretch/Squash와 같은 기준 — joints[0]→
        # joints[1] 방향으로 판정된 _up_axis) 회전을 ikHandle.twist
        # 에 연결한다. Spline/SC 솔버 둘 다 이 시점엔 _ik_handle이
        # 이미 만들어져 있으므로 솔버 종류와 무관하게 동일하게
        # 적용된다.
        if cmds.objExists(_ik_ctrl_name):
            cmds.connectAttr(f"{_ik_ctrl_name}.rotate{_up_axis}",
                             f"{_ik_handle}.twist", force=True)
        else:
            self._log(
                tr("Addbone(IK Twist): {p0}을 찾지 못해 {p1}.twist 연결 건너뜀", p0=_ik_ctrl_name, p1=_ik_handle)
            )

        cmds.connectAttr(f"{_ss_intensity}.outputR",
                         f"{_cb_ik_names[0]}.scale{_up_axis}", force=True)
        for _oa in _other_axes:
            cmds.connectAttr(f"{_ss_intensity}.outputG",
                             f"{_cb_ik_names[0]}.scale{_oa}", force=True)

        # Addbone 시작부터 end까지 스케일 연속 연결 — 동적 본
        # 개수만큼 for문으로 처리(하드코딩된 나열 대신).
        for i in range(1, _n):
            for _ax in ("X", "Y", "Z"):
                cmds.connectAttr(
                    f"{_cb_ik_names[i - 1]}.scale{_ax}",
                    f"{_cb_ik_names[i]}.scale{_ax}", force=True)

        self._log(
            tr("빌드: {p0} Addbone IK 커브 셋업 완료 ({p1}, {p2}개 조인트)", p0=comp.name, p1=_solver, p2=_n)
        )

    def _build_addbone_bone_drive(self, comp, joints, shapes=None) -> None:
        """Addbone(extra) 체인의 실제 뼈 구동 + IKFK_scale_blend 인프라.

        _build_fk_chain은 CTRL 모양/오프셋 계층만 만들고, 이 함수가
        그 위에서 "실제로 뼈를 움직이는" 부분을 담당한다.

        IK 생성 토글(UI, Offset 개수 아래) 여부로 두 갈래로 갈린다:

        - IK 생성 Off(기본값) — 디폴트 설계. CTRL이 실제 뼈를 직접
          구동한다.
        - IK 생성 On(2본 이상 + 마지막 뼈 아래 분기 없는 체인에서만
          노출되는 토글) — Leg/Arm과 같은 CopyBone_IK/CopyBone_FK
          체인을 만들어서 rig_GRP 밑에 분리해준다(_build_limb_
          copy_bones 재사용 — 이미 comp 기준으로 완전히 범용적이라
          Addbone 컴포넌트에도 그대로 적용된다). 실제 ikHandle/PV
          등 IK 체인 자체는 아직 없어서, 지금은 FK_CTRL → CopyBone_FK
          → 실제 뼈 경로로 구동하고 blender=0(항상 FK)으로 둔다 —
          나중에 IK 스크립트가 오면 ikHandle 생성 + blender/color1
          연결만 추가하면 되는 자리를 미리 깔아두는 것.

        어느 경우든 체인의 첫 링크 offset_local은 실제 스켈레톤
        부모(팔/다리/스파인 등 어디든 될 수 있음)를 parentConstraint
        로 라이브 추적한다. 이후 링크는 _build_fk_chain에서 이미
        이전 링크의 CTRL을 부모로 삼아 DAG 체인으로 전파되므로
        여기서 추가 처리 불필요.

        이름은 전부 실제 조인트 이름(short) 기반 — "1번 체인"처럼
        인덱스로 하드코딩하지 않는다(addbone 이름이 임의라 스켈레톤
        마다 다르기 때문).
        """
        if not joints:
            return

        _first_short = joints[0].split("|")[-1]
        # CTRL 이름이 {short}_FK_CTRL로 바뀌면서 offset_local 이름도
        # {short}_FK_offset_local로 자동으로 바뀌었는데, 이 변수가
        # 예전 이름({short}_offset_local)을 그대로 쓰고 있던 버그를
        # 고친다(실제로 지적된 문제).
        _first_offset_local = f"{_first_short}_FK_offset_local"
        _real_parent = (cmds.listRelatives(joints[0], parent=True,
                                           fullPath=True) or [None])[0]
        if _real_parent and cmds.objExists(_first_offset_local):
            self._follow_split(self._addbone_follow_target(_real_parent), _first_offset_local)
        elif not _real_parent:
            self._log(
                tr("Addbone: {p0}의 실제 스켈레톤 부모를 찾지 못해 {p1} 부모 추적 연결 건너뜀", p0=_first_short, p1=_first_offset_local)
            )

        # 체인 순서대로 parentConstraint — FK offset_local이 이제
        # 평면(형제) 구조라 DAG 중첩으로 자동 전파되던 회전이 더는
        # 안 되니, 이전 관절의 FK_CTRL이 다음 관절의 FK_offset_local
        # 을 직접 구동하도록 명시적으로 건다(제공된 규칙
        # 그대로 반영 — 컨트롤러가 아니라 항상 실제 뼈 자체를 쓰는
        # 첫 번째 링크와 달리, 체인 내부는 항상 FK_CTRL끼리 연결).
        for i in range(1, len(joints)):
            _prev_short = joints[i - 1].split("|")[-1]
            _cur_short = joints[i].split("|")[-1]
            _prev_fk_ctrl = f"{_prev_short}_FK_CTRL"
            _cur_offset_local = f"{_cur_short}_FK_offset_local"
            if cmds.objExists(_prev_fk_ctrl) and cmds.objExists(_cur_offset_local):
                self._follow_split(_prev_fk_ctrl, _cur_offset_local)
            else:
                self._log(
                    tr("Addbone: {p0}/{p1}을 찾지 못해 체인 연결 건너뜀", p0=_prev_fk_ctrl, p1=_cur_offset_local)
                )

        _key = f"extra_{comp.name}_{comp.side}"
        _all_extra_comps = [
            c for c in getattr(self, "_all_components", [])
            if c.comp_type == "extra" and c.joints
        ]
        # UI의 "IK 생성" 토글/그룹 "IK 일괄 적용" 오버라이드가 어떤
        # 경로로 왔든, 실제로 IK가 불가능한 체인(1본/트리 분기점)
        # 이면 여기서 다시 한 번 막는다 — ikHandle의 startJoint==
        # endEffector가 되어 "Parent of end effector must be a
        # joint" 오류로 빌드가 깨지는 걸 방지하는 이중 안전장치
        # (실제로 겪은 문제).
        _ik_enabled = (
            getattr(self, "_addbone_ik_enabled", {}).get(_key, False)
            and self._addbone_is_ik_capable(comp, _all_extra_comps)
        )

        if _ik_enabled:
            # CopyBone_IK/FK 생성 — rig_GRP 밑에 {Name}_CopyBone_GRP로
            # 분리. _build_limb_copy_bones는 comp.joints/side/name만
            # 보고 동작하는 범용 함수라 Addbone에도 그대로 재사용된다.
            self._build_limb_copy_bones(comp, build_fk=True, build_ik=True)
            # 카피본 묶음 이름 — _build_limb_copy_bones의 limb_label 규칙(첫 글자 대문자).
            # Maya 이름은 대소문자를 구분하므로 comp.name 그대로 쓰면 objExists에서 조용히 빠진다.
            _cb_grp = f"{comp.name[0].upper() + comp.name[1:] if comp.name else 'Limb'}_CopyBone_GRP"
            # 카피본 묶음이 실제 부모 뼈(머리·골반 등)를 따라가게 — FK 첫 마디·IK 컨트롤·커브 시작
            # 관절과 같은 _follow_split. 이게 없으면 묶음이 고정된 rig_GRP 밑이라 몸을 움직일 때
            # SC는 뿌리가 제자리에 남고, Spline은 비틀림 기준(뿌리의 부모)이 고정돼 덜 돈다.
            # 묶음 안에서 실제로 움직이는 건 IK 카피본뿐이다(FK 카피본은 FK 컨트롤에 월드 기준
            # 제약, IK 핸들·커브·커브 관절은 다른 묶음) — 두 번 움직이지 않는다.
            if _real_parent and cmds.objExists(_cb_grp):
                self._follow_split(self._addbone_follow_target(_real_parent), _cb_grp)
            elif not _real_parent:
                self._log(
                    tr("Addbone: {p0}의 실제 스켈레톤 부모를 찾지 못해 {p1} 부모 추적 연결 건너뜀", p0=_first_short, p1=_cb_grp)
                )
            side_lower = (comp.side.lower() if comp.side and comp.side.upper() != "C"
                         else "")
            _side_suffix = f"_{side_lower}" if side_lower else ""

            for jnt in joints:
                short = jnt.split("|")[-1]
                ctrl = f"{short}_FK_CTRL"
                _base = self._strip_side_suffix(short)
                _cb_fk = f"{_base}_CopyBone_FK{_side_suffix}"
                if not (cmds.objExists(ctrl) and cmds.objExists(_cb_fk)):
                    self._log(
                        tr("Addbone(IK): {p0}/{p1}을 찾지 못해 {p2} 구동 건너뜀", p0=ctrl, p1=_cb_fk, p2=short)
                    )
                    continue

                _c = cmds.parentConstraint(ctrl, _cb_fk, maintainOffset=True)[0]
                self._created_nodes.append(_c)
                # ctrl.scale을 CopyBone_FK.scale에 직결한다(제공된 Prt_loc 스크립트 그대로 반영) — 실제 뼈의
                # 최종 스케일은 여기서 만들지 않는다. _build_addbone_
                # ik_prt_loc(Prt_loc 단계)에서 관절별 IKFK_Scale_blend
                # (CopyBone_IK.scale ↔ CopyBone_FK.scale, IKFK로
                # 블렌딩)를 새로 만들어 실제 뼈 스케일에 연결한다 —
                # IK 체인이 아직 없던 시점에 임시로 blender=0 고정
                # 해뒀던 이전 버전은 여기서 완전히 대체된다.
                cmds.connectAttr(f"{ctrl}.scale", f"{_cb_fk}.scale", force=True)
            self._log(
                tr("Addbone: {p0} IK CopyBone 생성 완료 — 이어서 IK CTRL/ikHandle/Stretch-Squash 등 실제 IK 체인을 구축", p0=comp.name)
            )

            # 체인 끝(end) 딱 하나에만 IK CTRL을 생성한다 — Leg/Arm
            # 처럼 중간 관절마다 Lock_knee용 보조 IK CTRL을 두는 건
            # Addbone엔 과해서, 끝 하나만 두는 게 가장 단순하고
            # 안전한 방식. 정렬은 드롭다운 없이
            # 항상 "뼈 방향 배치"로 고정 — World 정렬 선택지 자체를
            # 안 만든다(Leg의 "드롭다운 없이 항상 World"와 정반대
            # 원칙).
            _end_jnt = joints[-1]
            _end_short = _end_jnt.split("|")[-1]
            _ik_ctrl_name = f"{_end_short}_IK_CTRL"
            if not cmds.objExists(_ik_ctrl_name):
                _ik_key = f"{_key}_ik"
                _ik_shape_sel = (shapes or {}).get(_ik_key)
                _ik_shape_name = (
                    _ik_shape_sel.get_shape() if _ik_shape_sel else None
                ) or "square"
                # 셰이프 선택기가 "사용자 지정"(preset 아님) 모드
                # 여부만 판정한다 — offset_local 자체는 이 값과
                # 무관하게 항상 뼈 방향을 그대로 따른다(Arm IK CTRL
                # 과 완전히 동일한 원칙: offset_local이 월드 정렬이
                # 되면 IK 추종 자체가 깨질 수 있음 — 실제로
                # 지적해서 바로잡은 문제). "사용자 지정"일 때는 뒤에서
                # CTRL(커브)만 별도로 월드널 트릭을 적용한다.
                _ik_shape_state = (
                    _ik_shape_sel.get_state()
                    if _ik_shape_sel and hasattr(_ik_shape_sel, "get_state")
                    else {}
                )
                _ik_is_custom = _ik_shape_state.get("mode") == "custom"

                _end_color = _SIDE_COLORS.get(comp.side, 17)
                _neck_unit = self._CTRL_SCALE_X["head_neck"] * self._char_length
                _ik_ctrl = ControlCurveFactory.create(
                    _ik_shape_name, _ik_ctrl_name, size=0.8 * _neck_unit,
                    color=_end_color, axis="x",
                )
                self._apply_color(_ik_ctrl, _ik_key, _end_color)

                _ik_pos = cmds.xform(_end_jnt, q=True, ws=True, t=True)
                _ik_rot = cmds.xform(_end_jnt, q=True, ws=True, ro=True)
                _ik_top = self._create_offset_hierarchy(
                    _ik_ctrl, _ik_pos, _ik_rot, self._cur_offset)

                # Arm IK CTRL과 완전히 동일한 월드널 트릭 — offset_
                # local(위에서 이미 뼈 방향으로 생성됨)은 그대로 두고,
                # CTRL(커브)만 world 기준 빈 그룹으로 회전을 상쇄한
                # 뒤 makeIdentity로 셰이프(CV)에 얼려 넣는다. 기즈모
                # 는 뼈 방향(부모 계층)을 따라 움직이지만, 셰이프
                # 자체와 rotate 채널은 월드 기준으로 정렬된다.
                if _ik_is_custom:
                    _ik_null = cmds.group(empty=True, world=True)
                    cmds.matchTransform(_ik_ctrl, _ik_null, rotation=True)
                    cmds.delete(_ik_null)
                    cmds.select(_ik_ctrl)
                    cmds.makeIdentity(_ik_ctrl, apply=True, translate=True,
                                      rotate=True, scale=True, normal=False)

                self._created_nodes.append(_ik_top)
                self._created_nodes.append(_ik_ctrl)

                # FK 체인과 형제 관계로, 같은 grp(addbone_{comp.name}
                # _CTRL_GRP, 이름 충돌 시 addbone_{side}_{comp.name}
                # _CTRL_GRP) 바로 밑에 배치한다 — _build_fk_chain이
                # 만든 grp 이름 결정 로직과 동일한 패턴.
                _grp_name = f"addbone_{comp.name}_CTRL_GRP"
                if not cmds.objExists(_grp_name):
                    _grp_name = f"addbone_{comp.side}_{comp.name}_CTRL_GRP"
                if cmds.objExists(_grp_name):
                    cmds.parent(_ik_top, _grp_name)
                else:
                    self._log(
                        tr("Addbone(IK CTRL): {p0}을 찾지 못해 {p1} 파렌팅 건너뜀", p0=_grp_name, p1=_ik_ctrl_name)
                    )

                self._log(
                    tr("빌드: {p0} (Addbone IK, 정렬={p1})", p0=_ik_ctrl_name, p1=tr('World-Null' if _ik_is_custom else '뼈 방향 배치'))
                )

            self._build_addbone_ik_curve_setup(comp, joints, _side_suffix)
            self._build_addbone_ik_visibility(comp, joints, _side_suffix)
            self._build_addbone_ik_prt_loc(comp, joints, _side_suffix)

            # Global Scale 연결 — 제공된 MEL 스크립트 반영,
            # 기존 _connect_global_scale_to_group을 그대로 재사용.
            # comp.name 기반으로만 이름을 지으니, 다른 Addbone IK
            # 멤버에도 자동으로 동일하게 적용된다.
            for _gs_grp in (
                _cb_grp,                                   # 예전: comp.name 그대로(소문자) — 이름이 달라 빠졌음
                f"{comp.name}_CopyBone_IK{_side_suffix}_CurveJnt_GRP",
                f"{comp.name}_prt_loc_offset",
            ):
                if cmds.objExists(_gs_grp):
                    self._connect_global_scale_to_group(_gs_grp)

            return

        for jnt in joints:
            short = jnt.split("|")[-1]
            ctrl = f"{short}_FK_CTRL"
            if not cmds.objExists(ctrl):
                self._log(tr("Addbone: {p0}을 찾지 못해 {p1} 구동 건너뜀", p0=ctrl, p1=short))
                continue

            self._follow_split(ctrl, jnt)

            _blend = cmds.shadingNode(
                "blendColors", asUtility=True, name=f"{short}_IKFK_scale_blend")
            self._created_nodes.append(_blend)
            cmds.connectAttr(f"{ctrl}.scale", f"{_blend}.color2", force=True)
            cmds.connectAttr(f"{_blend}.output", f"{jnt}.scale", force=True)
            cmds.setAttr(f"{_blend}.blender", 0)
