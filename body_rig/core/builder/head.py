# -*- coding: utf-8 -*-
"""
core/builder/head.py — 목 · 머리 · 눈.
CtrlBuilder가 상속하는 믹스인. 메서드는 원래 ctrl_builder.py에서 그대로 옮겼다
(self로 서로 부르고, 상수 표는 CtrlBuilder 클래스 속성을 self로 찾는다).
"""
from .common import *  # noqa: F401,F403


class HeadMixin:
    def _build_head(self, comp, shapes):
        """Head/Neck ctrl 생성. 업벡터별 rot1~5 + extra ops + 커스텀 Rz+90 적용."""
        joints = comp.joints
        color = _SIDE_COLORS["C"]
        world_aligned = self._get_orient_mode("head") == "World Origin 정렬"

        # Neck/Head 카테고리 개별 지정/전체 수동 지정/관절별 독립
        # 감지/브로드캐스트 4단계 우선순위로 각자 축 키를 정한다
        # (Neck/Head는 키를 나눠서 관리).
        # 이 함수 안 루프에서 is_head_joint로 어느 걸 쓸지 고른다.
        #
        # Neck 앵커 — 분절 2개 이상이면 첫 분절(Spine에 가까운 쪽)
        # 기준 자기→자식(다음 Neck 분절이 명확한 자식), 단일본이면
        # "자기→자식"이 사실상 Head 방향을 그대로 복제해버려서
        # 부정확하니 부모(Spine 마지막)→자신을 강제로 쓴다.
        _neck_count = len(joints) - 1
        if _neck_count >= 1:
            _neck_anchor = joints[0]
            _neck_force_parent = (_neck_count == 1)
        else:
            _neck_anchor = None
            _neck_force_parent = False
        _neck_axis_key = self._resolve_axis_key_for_category(
            "Neck", anchor_joint=_neck_anchor,
            force_parent_direction=_neck_force_parent)

        # Head 앵커 — 자식(eye/jaw 유무가 스켈레톤마다 다르고
        # 애매함) 대신 항상 부모(Neck 마지막, 또는 Neck 자체가
        # 없으면 Spine 마지막)→자신을 강제로 쓴다.
        _head_axis_key = self._resolve_axis_key_for_category(
            "Head", anchor_joint=joints[-1], force_parent_direction=True)

        head_grp = cmds.group(empty=True, name="head_CTRL_GRP")
        cmds.parent(head_grp, "Ctrl_GRP")
        self._created_nodes.append(head_grp)
        self._connect_global_scale_to_group(head_grp)

        prev_ctrl = None
        _prt_pairs = []                     # (컨트롤, 스킨 뼈) — 루프 뒤 받는 로케이터(Prt_loc)로 연결
        for i, jnt in enumerate(joints):
            short = jnt.split("|")[-1]
            pos = cmds.xform(jnt, q=True, ws=True, t=True)
            rot = cmds.xform(jnt, q=True, ws=True, ro=True)

            sz = 1.5 if i == len(joints) - 1 else 1.0
            is_head_joint = (i == len(joints) - 1)
            # 지금 순회 중인 관절이 Head인지 Neck인지에 따라 그
            # 카테고리의 축 키를 쓴다.
            _cur_cat_axis_key = _head_axis_key if is_head_joint else _neck_axis_key

            if is_head_joint:

                _shape_sel_h = shapes.get("head", None)
                shape_name = _shape_sel_h.get_shape() if _shape_sel_h else "circle"
                shape_name = shape_name or "circle"
                self._apply_color_key = "head"
            else:

                _neck_sel = shapes.get("head_neck", None)
                _is_per_neck = (hasattr(_neck_sel, "is_per_component")
                                and _neck_sel.is_per_component())
                if _is_per_neck:
                    _per_neck = shapes.get(f"head_neck_{short}")
                    _per_name = _per_neck.get_shape() if _per_neck else None
                    shape_name = _per_name if _per_name else (
                        _neck_sel.get_preset_shape() or "circle")
                else:
                    shape_name = (_neck_sel.get_shape()
                                  if _neck_sel else None) or "circle"
                self._apply_color_key = "head_neck"

            shape_axis = "y" if world_aligned else "x"
            ctrl = ControlCurveFactory.create(
                shape_name, f"{short}_CTRL", size=sz, color=color, axis=shape_axis,
            )
            self._apply_color(ctrl, self._apply_color_key, color)

            _PRESET_NAMES_HEAD = {"circle", "square", "cube", "sphere",
                                  "arrow", "cross", "diamond"}
            is_head_joint = (i == len(joints) - 1)
            if shape_name in _PRESET_NAMES_HEAD:
                head_x = self._CTRL_SCALE_X["head_main"] if is_head_joint \
                    else self._CTRL_SCALE_X["head_neck"]
                hs = head_x * self._char_length
                cmds.setAttr(f"{ctrl}.scale", hs, hs, hs, type="double3")
                cmds.select(ctrl)

                cmds.makeIdentity(ctrl, apply=True, translate=False,
                                  rotate=False, scale=True, normal=False)

            self._log(
                tr("Head/Neck({p0}) 분기 진단: shape='{p1}' ({p2}), 정렬={p3}", p0=ctrl, p1=shape_name, p2=tr('사전등록') if shape_name in _PRESET_NAMES_HEAD else tr('사용자지정'), p3=tr('World Origin 정렬' if world_aligned else '뼈 방향 배치')),
            )

            if world_aligned:
                # World Origin 정렬: 프리셋/커스텀 무관하게 순수 월드
                # 정렬(회전 개입 없음).
                top_off = self._create_offset_hierarchy(
                    ctrl, pos, [0, 0, 0], self._cur_offset
                )
            elif shape_name not in _PRESET_NAMES_HEAD:
                # 뼈 방향 배치 + 사용자 지정: Spine과 같음 — 축만 뼈, 모양은 그린 그대로.
                top_off = self._create_spine_head_hierarchy(
                    ctrl, pos, rot, self._cur_offset, world_null=True,
                )
            else:
                # 사전등록 + "뼈 방향 배치": 기존 축 테이블 그대로 사용.
                top_off = self._create_spine_head_hierarchy(
                    ctrl, pos, rot, self._cur_offset,
                    target_rot=self._get_ctrl_target_rot(_cur_cat_axis_key),
                )

                _rot2 = self._get_ctrl_target_rot2(_cur_cat_axis_key)
                if _rot2:
                    cmds.setAttr(f"{ctrl}.rotate",
                                 _rot2[0], _rot2[1], _rot2[2], type="double3")
                    cmds.select(ctrl)

                    cmds.makeIdentity(ctrl, apply=True, translate=False,
                                      rotate=True, scale=False, normal=False)

                _rot3 = self._get_ctrl_target_rot3(_cur_cat_axis_key)
                if _rot3:
                    cmds.setAttr(f"{ctrl}.rotate",
                                 _rot3[0], _rot3[1], _rot3[2], type="double3")
                    cmds.select(ctrl)

                    cmds.makeIdentity(ctrl, apply=True, translate=False,
                                      rotate=True, scale=False, normal=False)

                _rot4 = self._get_ctrl_target_rot4(_cur_cat_axis_key)
                if _rot4:
                    cmds.setAttr(f"{ctrl}.rotate",
                                 _rot4[0], _rot4[1], _rot4[2], type="double3")
                    cmds.select(ctrl)

                    cmds.makeIdentity(ctrl, apply=True, translate=False,
                                      rotate=True, scale=False, normal=False)

                _rot5 = self._get_ctrl_target_rot5(_cur_cat_axis_key)
                if _rot5:
                    cmds.setAttr(f"{ctrl}.rotate",
                                 _rot5[0], _rot5[1], _rot5[2], type="double3")
                    cmds.select(ctrl)

                    cmds.makeIdentity(ctrl, apply=True, translate=False,
                                      rotate=True, scale=False, normal=False)

                # extra_ops의 for_custom=True 항목은 사용자 지정이 이제
                # 순수 World Null로 넘어가면서 더는 참조되지 않는, 개발
                # 과정에서 쌓았던 데이터다(테이블 자체는 그대로 둠).
                _x_ctrl_ops = self._get_x_up_ctrl_extra_ops(_cur_cat_axis_key)
                if _x_ctrl_ops:
                    for _xc_rot, _xc_fp, _xc_fc in _x_ctrl_ops:
                        if _xc_fp:
                            cmds.setAttr(f"{ctrl}.rotate",
                                         _xc_rot[0], _xc_rot[1], _xc_rot[2],
                                         type="double3")
                            cmds.select(ctrl)

                            cmds.makeIdentity(ctrl, apply=True, translate=False,
                                              rotate=True, scale=False, normal=False)

            # 컨트롤 → 스킨 뼈 직접 parentConstraint 대신 받는 로케이터를 거친다(루프 뒤 _build_head_prt)
            _prt_pairs.append((ctrl, jnt))

            if i == 0:
                fk_last_ctrl = getattr(self, "_spine_last_ctrl", None)
                ik_ctrls = getattr(self, "_spine_ik_ctrls", None) or []
                ik_end_ctrl = ik_ctrls[-1] if len(ik_ctrls) >= 1 else None
                has_ik = (
                    ik_end_ctrl and cmds.objExists(ik_end_ctrl)
                    and cmds.objExists("Spine_IKFK_Function")
                    and cmds.objExists("spine_Set_CTRL")
                )

                if fk_last_ctrl and cmds.objExists(fk_last_ctrl):
                    neck_pc = cmds.parentConstraint(
                        fk_last_ctrl, top_off, maintainOffset=True,
                    )[0]
                    self._created_nodes.append(neck_pc)
                    if has_ik:
                        neck_fk_w = f"{neck_pc}.{fk_last_ctrl}W0"
                        # FK weight를 0으로 먼저 세팅해서 대기시킨 뒤에
                        # IK 타겟을 추가해야 parentConstraint가 IK
                        # 타겟의 offset을 깨끗하게 계산한다(Spine
                        # IKFK 네트워크와 동일한 원칙).
                        cmds.setAttr(neck_fk_w, 0)

                        cmds.parentConstraint(
                            ik_end_ctrl, top_off, maintainOffset=True,
                        )
                        neck_ik_w = f"{neck_pc}.{ik_end_ctrl}W1"

                        cmds.connectAttr(
                            "Spine_IKFK_Function.output1D",
                            neck_fk_w, force=True,
                        )
                        cmds.connectAttr(
                            "spine_Set_CTRL.IKFK",
                            neck_ik_w, force=True,
                        )
                        cmds.setAttr(f"{neck_pc}.interpType", 2)
                else:
                    self._log(tr("Head/Neck FK 부모 없음 — parentConstraint 건너뜀"))

            cmds.parent(top_off, head_grp)
            if prev_ctrl:
                _pc = cmds.parentConstraint(prev_ctrl, top_off, maintainOffset=True)[0]
                self._created_nodes.append(_pc)
            prev_ctrl = ctrl
            self._created_nodes.append(ctrl)

        self._log(tr("빌드: head/neck ({p0}개 조인트)", p0=len(joints)))
        self._build_head_prt(_prt_pairs)



        self._build_head_eye_jaw(joints, shapes, color)






        self._build_head_follow(joints)




        def _axis_map_for_key(_key):
            if _key is None:
                return None
            if _key in [("+X", "-Y"), ("+X", "+Y")]:
                return [("scaleY", "scaleX"), ("scaleZ", "scaleY"), ("scaleX", "scaleZ")]
            if _key in [("+X", "+Z"), ("+X", "-Z")]:
                return [("scaleY", "scaleX"), ("scaleX", "scaleY"), ("scaleZ", "scaleZ")]
            if _key in [("+Y", "-Z"), ("+Y", "+Z")]:
                return [("scaleY", "scaleY"), ("scaleX", "scaleX"), ("scaleZ", "scaleZ")]
            if _key in [("+Y", "+X"), ("+Y", "-X")]:
                return [("scaleY", "scaleY"), ("scaleZ", "scaleX"), ("scaleX", "scaleZ")]
            if _key in [("+Z", "+Y"), ("+Z", "-Y")]:
                return [("scaleY", "scaleZ"), ("scaleX", "scaleX"), ("scaleZ", "scaleY")]
            if _key in [("+Z", "+X"), ("+Z", "-X")]:
                return [("scaleY", "scaleZ"), ("scaleZ", "scaleX"), ("scaleX", "scaleY")]
            return None

        # Neck/Head 각자 다른 축 키를 쓸 수 있으니, 관절마다(마지막
        # 하나만 Head, 나머지는 Neck) 개별로 axis_map을 계산해서
        # 적용한다 — 예전엔 전체 관절에 axis_map 하나를 공통으로
        # 썼었다(Neck/Head 키 분리 재배선).
        for i, jnt in enumerate(joints):
            short = jnt.split("|")[-1]
            ctrl_name = f"{short}_CTRL"
            if not cmds.objExists(ctrl_name) or not cmds.objExists(jnt):
                self._log(tr("Head/Neck scale 축 매핑: {p0}/{p1} 중 없음 건너뜀", p0=ctrl_name, p1=jnt))
                continue
            _is_head = (i == len(joints) - 1)
            _key_for_jnt = _head_axis_key if _is_head else _neck_axis_key
            _axis_map = _axis_map_for_key(_key_for_jnt)
            if not _axis_map:
                self._log(
                    tr("Head/Neck scale 축 매핑: {p0} 축 키 {p1} 미정의/없음 건너뜀", p0=ctrl_name, p1=_key_for_jnt)
                )
                continue
            for src_axis, dst_axis in _axis_map:
                cmds.connectAttr(f"{ctrl_name}.{src_axis}",
                                 f"{jnt}.{dst_axis}", force=True)

    def _build_head_prt(self, pairs) -> None:
        """넥·헤드 받는 로케이터 — 스파인·팔다리와 같은 구조.
          {뼈}_Prt_loc_local(바인드 위치·방향, Head_Prt_GRP 아래) ▸ {뼈}_Prt_loc ← parentConstraint ← 컨트롤
          스킨 뼈: 위치 = Prt_loc(point), 회전 = 다음 마디 Prt_loc을 조준하는 널(orient)
                   neck → 다음 neck(마지막 neck은 head), head는 마지막이라 Prt_loc 그대로
          스파인 마지막 마디: 스파인 빌드 때 없던 neck Prt_loc을 이제 조준하도록 orient를 다시 건다.
        스케일은 기존 그대로(컨트롤 scale → 축 맞춰 스킨 뼈 scale). 잠금을 풀면 스케일로 늘어난 다음 마디를
        조준이 따라가 전단 없이 쓸 수 있다. 바인드 자세(빌드 중)에서 부르므로 튀지 않는다."""
        pairs = [(c, j) for c, j in pairs if cmds.objExists(c) and cmds.objExists(j)]
        if not pairs:
            return
        grp = "Head_Prt_GRP"
        if not cmds.objExists(grp):
            grp = cmds.group(empty=True, name=grp)
            self._created_nodes.append(grp)
            if cmds.objExists("rig_GRP"):
                grp = cmds.parent(grp, "rig_GRP")[0]
            cmds.setAttr(f"{grp}.visibility", 0)
            self._connect_global_scale_to_group(grp)
        prts = []
        for ctrl, jnt in pairs:
            base = jnt.split("|")[-1]
            loc = cmds.spaceLocator(name=f"{base}_Prt_loc")[0]
            self._created_nodes.append(loc)
            loc_local = cmds.group(empty=True, name=f"{base}_Prt_loc_local")
            self._created_nodes.append(loc_local)
            loc_local = cmds.parent(loc_local, grp)[0]
            cmds.matchTransform(loc_local, jnt, position=True, rotation=True)   # 스케일은 맞추지 않음(전단 방지)
            loc = cmds.parent(loc, loc_local, relative=True)[0]
            self._created_nodes.append(cmds.parentConstraint(ctrl, loc, maintainOffset=True)[0])
            prts.append((loc, jnt))
        # 스파인 마지막 마디 → 첫 neck(넥이 없으면 head) Prt_loc 조준
        sp = getattr(self, "_spine_prt_pairs", None) or []
        if sp:
            s_prt, s_jnt = sp[-1]
            if cmds.objExists(s_prt) and cmds.objExists(s_jnt):
                aim = self._make_prt_aim(s_prt, prts[0][0])
                if aim != s_prt:
                    for _oc in cmds.listRelatives(s_jnt, type="orientConstraint", fullPath=True) or []:
                        _short = _oc.split("|")[-1]
                        if _short in self._created_nodes:
                            self._created_nodes.remove(_short)
                        cmds.delete(_oc)
                    self._aim_follow_scale(aim, s_jnt)       # 조준 축이 뼈 축에서 비켜 있어도 늘릴 때 기울지 않게
                    self._orient_bind(aim, s_jnt)
                    self._log(tr("Head Prt: 스파인 마지막 마디 {p0} → {p1} 조준", p0=s_jnt.split("|")[-1], p1=prts[0][0]))
        rot_src = []
        for k, (prt, jnt) in enumerate(prts):                # 조준 널을 먼저 모두
            nxt = prts[k + 1][0] if k + 1 < len(prts) else None
            rot_src.append(self._make_prt_aim(prt, nxt) if nxt else prt)
            if nxt and rot_src[-1] != prt:
                self._aim_follow_scale(rot_src[-1], jnt)
        for (prt, jnt), src in zip(prts, rot_src):
            self._created_nodes.append(cmds.pointConstraint(prt, jnt, maintainOffset=True)[0])
            self._orient_bind(src, jnt)
        self._log(tr("Head Prt: 넥·헤드 받는 로케이터 {p0}개, 조준 널 {p1}개", p0=len(prts), p1=len(prts) - 1))

    def _build_head_follow(self, joints: list) -> None:
        """















        """
        if not joints:
            return

        head_jnt_short = joints[-1].split("|")[-1]
        head_ctrl      = f"{head_jnt_short}_CTRL"
        head_off_local = f"{head_jnt_short}_offset_local"

        # 최상위(tier1) sub 컨트롤러 이름 — 계층 네이밍 방식이 무엇
        # 이든(root_cog/root_pelvis는 "root", master_root는 "Master")
        # Head Follow의 "Root" 옵션이 실제로 연결되어야 할 대상이다.
        # 하드코딩된 "root_sub_CTRL" 문자열 세 곳(이 함수 안 _required
        # 리스트, _add_follow_target_clean 호출, find_alias 조회)을
        # 전부 이 변수 하나로 교체한다 — Master-root 방식에서는 실제
        # 노드가 "Master_sub_CTRL"이라 하드코딩된 문자열로는 못 찾음.
        # sub CTRL 자체를 사용자가 안 만들었으면(Sub Ctrl 체크 해제)
        # sub 없는 본체 CTRL로 폴백한다.
        _tier1_sub_ctrl = f"{self._resolve_tier_name('tier1')}_sub_CTRL"
        if not cmds.objExists(_tier1_sub_ctrl):
            _tier1_sub_ctrl = f"{self._resolve_tier_name('tier1')}_CTRL"

        # COG가 없으면(바이패드 계보) Pelvis가 그 역할을 대신한다 —
        # Spine IK/FK와 동일한 원칙, 같은 헬퍼를 재사용한다. 예전엔
        # "COG_sub_CTRL"을 필수 항목으로 하드코딩해서, COG가 없으면
        # Head Follow 기능 전체가 통째로 안 만들어졌었다.
        _cog_or_pelvis = self._resolve_spine_parent_driver()
        _required = [head_ctrl, head_off_local, _tier1_sub_ctrl]
        missing   = [n for n in _required if not cmds.objExists(n)]
        if missing or not _cog_or_pelvis:
            if not _cog_or_pelvis:
                missing = missing + ["COG_sub_CTRL/Pelvis_sub_CTRL"]
            self._log(tr("Head Follow: 필요 노드 부재로 건너뜀 — {p0}", p0=missing))
            return


        if not cmds.attributeQuery("Follow", node=head_ctrl, exists=True):
            # Enum 라벨은 실제 연결 대상 노드 이름을 그대로 반영해야
            # 한다 — "Root"/"COG"/"Pelvis" 같은 고정 개념어를 쓰면
            # 안 된다. 계층 네이밍 방식이 Master-root면 tier1이
            # "Master", COG 역할을 하는 tier2가 "root"라 불리므로,
            # 고정 문자열을 쓰면 실제 연결 대상이랑 라벨이 어긋난다.
            #
            # _tier1_label: tier1의 현재 이름("root" 또는 "Master").
            # _cog_or_pelvis_label: _cog_or_pelvis(실제 연결될 노드
            # 이름, 예: "COG_sub_CTRL"/"root_sub_CTRL"/"Pelvis_CTRL")
            # 에서 접미사만 떼어내 그대로 쓴다 — "COG"/"Pelvis"로
            # 미리 판정하는 대신, 실제 이름을 그대로 노출하면 방식이
            # 무엇이든 항상 정확하다.
            _tier1_label = self._resolve_tier_name("tier1")
            _cog_or_pelvis_label = (
                _cog_or_pelvis.replace("_sub_CTRL", "").replace("_CTRL", "")
            )
            cmds.addAttr(
                head_ctrl,
                longName="Follow",
                attributeType="enum",
                enumName=f"{_tier1_label}:{_cog_or_pelvis_label}:Chest:Neck:",
            )
            cmds.setAttr(f"{head_ctrl}.Follow", e=True, keyable=True)


        fk_chest_ctrl = getattr(self, "_spine_last_ctrl", None)
        ik_ctrls      = getattr(self, "_spine_ik_ctrls", None) or []



        ik_chest_ctrl = ik_ctrls[-1] if ik_ctrls else None
        has_ik = (
            ik_chest_ctrl
            and cmds.objExists(ik_chest_ctrl)
            and cmds.objExists("Spine_IKFK_Function")
            and cmds.objExists("spine_Set_CTRL")
        )


        # 각 타겟을 추가할 때마다, 다음 타겟을 추가하기 전에 방금
        # 추가한 것의 웨이트를 즉시 0으로 낮춘다 — 그래야 다음
        # maintainOffset 계산이 "여러 드라이버가 섞인 블렌딩된 위치"
        # 가 아니라 "진짜 원본 포즈" 기준으로 이루어진다. 안 그러면
        # 나중에 condition 네트워크로 웨이트를 스위칭할 때마다
        # 오프셋이 어긋나 플립이 생긴다. 맨 끝에서 웨이트를 다시
        # 복원할 필요는 없다 — 아래 condition 네트워크가 Follow enum
        # 값에 따라 알아서 정확한 웨이트를 물려준다.
        def _add_follow_target_clean(target):
            cmds.parentConstraint(target, head_off_local, maintainOffset=True)
            _pc = (cmds.listRelatives(head_off_local, children=True,
                                       type="parentConstraint") or [None])[0]
            if not _pc:
                return
            _aliases = cmds.parentConstraint(_pc, q=True, weightAliasList=True) or []
            if _aliases:
                cmds.setAttr(f"{_pc}.{_aliases[-1]}", 0)

        _add_follow_target_clean(_tier1_sub_ctrl)
        _add_follow_target_clean(_cog_or_pelvis)
        if fk_chest_ctrl and cmds.objExists(fk_chest_ctrl):
            _add_follow_target_clean(fk_chest_ctrl)
        if has_ik:
            _add_follow_target_clean(ik_chest_ctrl)




        constraint_nodes = (
            cmds.listRelatives(head_off_local, children=True, type="parentConstraint")
            or []
        )
        pc_node = constraint_nodes[0] if constraint_nodes else None
        if not pc_node:
            self._log(tr("Head Follow: parentConstraint 소스를 찾지 못해 건너뜀"))
            return
        self._created_nodes.append(pc_node)

        all_aliases = cmds.parentConstraint(pc_node, q=True, weightAliasList=True) or []

        def find_alias(target_short_name: str) -> Optional[str]:

            """parentConstraint의 weight alias 중 target_short_name에 해당하는 것 반환."""
            prefix = target_short_name + "W"
            for a in all_aliases:
                if a.startswith(prefix) and a[len(prefix):].isdigit():
                    return a
            return None


        w_neck  = all_aliases[0] if all_aliases else None
        w_root  = find_alias(_tier1_sub_ctrl)
        w_cog   = find_alias(_cog_or_pelvis)
        fk_short = fk_chest_ctrl.split("|")[-1] if fk_chest_ctrl else None
        ik_short = ik_chest_ctrl.split("|")[-1] if ik_chest_ctrl else None
        w_fk_chest = find_alias(fk_short) if fk_short else None
        w_ik_chest = find_alias(ik_short) if ik_short else None


        def make_condition(name: str, second_term: int):
            """이름과 secondTerm 값으로 condition 노드 생성 후 반환."""
            node = cmds.shadingNode("condition", asUtility=True)
            node = cmds.rename(node, name)
            self._created_nodes.append(node)
            if second_term != 0:
                cmds.setAttr(f"{node}.secondTerm",    second_term)
            cmds.setAttr(f"{node}.colorIfTrueR",  1)
            cmds.setAttr(f"{node}.colorIfTrueG",  0)
            cmds.setAttr(f"{node}.colorIfTrueB",  0)
            cmds.setAttr(f"{node}.colorIfFalseR", 0)
            cmds.setAttr(f"{node}.colorIfFalseG", 0)
            cmds.setAttr(f"{node}.colorIfFalseB", 0)
            cmds.connectAttr(
                f"{head_ctrl}.Follow", f"{node}.firstTerm", force=True,
            )
            return node

        con_root  = make_condition("Head_Ctrl_Follow_con_Root",  0)
        con_cog   = make_condition("Head_Ctrl_Follow_con_COG",   1)
        con_chest = make_condition("Head_Ctrl_Follow_con_Chest", 2)
        con_neck  = make_condition("Head_Ctrl_Follow_con_Neck",  3)


        def connect_weight(src_attr: str, alias: Optional[str]):
            """src_attr 를 alias weight 어트리뷰트에 연결. alias가 없으면 건너뜀."""
            if alias:
                cmds.connectAttr(src_attr, f"{pc_node}.{alias}", force=True)
            else:
                self._log(tr("Head Follow: weight alias를 찾지 못해 {p0} 건너뜀", p0=src_attr))

        connect_weight(f"{con_root}.outColorR",  w_root)
        connect_weight(f"{con_cog}.outColorR",   w_cog)
        connect_weight(f"{con_neck}.outColorR",  w_neck)

        if has_ik:



            cmds.connectAttr("spine_Set_CTRL.IKFK",
                             f"{con_chest}.colorIfTrueR", force=True)
            cmds.connectAttr("Spine_IKFK_Function.output1D",
                             f"{con_chest}.colorIfTrueG", force=True)
            connect_weight(f"{con_chest}.outColorG", w_fk_chest)
            connect_weight(f"{con_chest}.outColorR", w_ik_chest)
        else:

            connect_weight(f"{con_chest}.outColorR", w_fk_chest)



        if cmds.objExists(head_ctrl):
            cmds.setAttr(f"{head_ctrl}.Follow", 3)

        self._log(tr("빌드: head_CTRL Follow 네트워크 완료"))

    def _build_eye_follow(
        self, eye_grp: str, all_ctrl: str, head_ctrl_name: str,
    ) -> None:
        """

        Eye_CTRL_GRP? root_sub_CTRL / COG_sub_CTRL parentConstraint?






        """
        # 최상위(tier1) sub 컨트롤러 이름 — Head Follow와 동일한
        # 이유로 동적으로 계산한다(하드코딩된 "root_sub_CTRL"이
        # Master-root 방식에서 실제 노드("Master_sub_CTRL")를 못
        # 찾는 문제를 방지). sub CTRL 자체를 사용자가 안 만들었으면
        # sub 없는 본체 CTRL로 폴백한다.
        _tier1_sub_ctrl = f"{self._resolve_tier_name('tier1')}_sub_CTRL"
        if not cmds.objExists(_tier1_sub_ctrl):
            _tier1_sub_ctrl = f"{self._resolve_tier_name('tier1')}_CTRL"

        # COG가 없으면(바이패드 계보) Pelvis가 그 역할을 대신한다 —
        # Head Follow와 동일한 원칙, 같은 헬퍼를 재사용한다.
        _cog_or_pelvis = self._resolve_spine_parent_driver()
        _required = [eye_grp, all_ctrl, _tier1_sub_ctrl]
        missing   = [n for n in _required if not cmds.objExists(n)]
        if missing or not _cog_or_pelvis:
            if not _cog_or_pelvis:
                missing = missing + ["COG_sub_CTRL/Pelvis_sub_CTRL"]
            self._log(tr("Eye Follow: 필요 노드 부재로 건너뜀 — {p0}", p0=missing))
            return


        if not cmds.attributeQuery("Follow", node=all_ctrl, exists=True):
            # Head Follow와 동일한 이유 — "Root"/"COG"/"Pelvis" 같은
            # 고정 개념어 대신, tier1의 현재 이름과 _cog_or_pelvis의
            # 실제 노드 이름을 그대로 라벨에 반영한다.
            _tier1_label = self._resolve_tier_name("tier1")
            _cog_or_pelvis_label = (
                _cog_or_pelvis.replace("_sub_CTRL", "").replace("_CTRL", "")
            )
            cmds.addAttr(
                all_ctrl,
                longName="Follow",
                attributeType="enum",
                enumName=f"{_tier1_label}:{_cog_or_pelvis_label}:Head:",
            )
            cmds.setAttr(f"{all_ctrl}.Follow", e=True, keyable=True)


        # Head Follow와 동일한 이유 — 각 타겟을 추가할 때마다 바로
        # 웨이트를 0으로 낮춰서, 다음 maintainOffset 계산이 블렌딩된
        # 위치가 아니라 진짜 원본 포즈 기준으로 이루어지게 한다.
        def _add_follow_target_clean(target):
            cmds.parentConstraint(target, eye_grp, maintainOffset=True)
            _pc = (cmds.listRelatives(eye_grp, children=True,
                                       type="parentConstraint") or [None])[0]
            if not _pc:
                return
            _aliases = cmds.parentConstraint(_pc, q=True, weightAliasList=True) or []
            if _aliases:
                cmds.setAttr(f"{_pc}.{_aliases[-1]}", 0)

        _add_follow_target_clean(_tier1_sub_ctrl)
        _add_follow_target_clean(_cog_or_pelvis)


        constraint_nodes = (
            cmds.listRelatives(eye_grp, children=True, type="parentConstraint")
            or []
        )
        pc_node = constraint_nodes[0] if constraint_nodes else None
        if not pc_node:
            self._log(tr("Eye Follow: parentConstraint 소스를 찾지 못해 건너뜀"))
            return
        self._created_nodes.append(pc_node)

        all_aliases = cmds.parentConstraint(pc_node, q=True, weightAliasList=True) or []

        def find_alias(target_short: str) -> Optional[str]:
            """parentConstraint의 weight alias 중 target_short_name에 해당하는 것 반환."""
            prefix = target_short + "W"
            for a in all_aliases:
                if a.startswith(prefix) and a[len(prefix):].isdigit():
                    return a
            return None

        head_short = head_ctrl_name.split("|")[-1] if head_ctrl_name else None
        w_head = find_alias(head_short) if head_short else (all_aliases[0] if all_aliases else None)
        w_root = find_alias(_tier1_sub_ctrl)
        w_cog  = find_alias(_cog_or_pelvis)


        def make_condition(name: str, second_term: int):
            """이름과 secondTerm 값으로 condition 노드 생성 후 반환."""
            node = cmds.shadingNode("condition", asUtility=True)
            node = cmds.rename(node, name)
            self._created_nodes.append(node)
            if second_term != 0:
                cmds.setAttr(f"{node}.secondTerm",    second_term)
            cmds.setAttr(f"{node}.colorIfTrueR",  1)
            cmds.setAttr(f"{node}.colorIfFalseR", 0)
            cmds.setAttr(f"{node}.colorIfFalseG", 0)
            cmds.setAttr(f"{node}.colorIfFalseB", 0)
            cmds.connectAttr(
                f"{all_ctrl}.Follow", f"{node}.firstTerm", force=True,
            )
            return node

        con_root = make_condition("Eye_Ctrl_Follow_con_Root", 0)
        con_cog  = make_condition("Eye_Ctrl_Follow_con_COG",  1)
        con_head = make_condition("Eye_Ctrl_Follow_con_Head", 2)


        def connect_weight(src_attr: str, alias: Optional[str]):
            """src_attr 를 alias weight 어트리뷰트에 연결. alias가 없으면 건너뜀."""
            if alias:
                cmds.connectAttr(src_attr, f"{pc_node}.{alias}", force=True)
            else:
                self._log(tr("Eye Follow: alias 불일치 — {p0} 건너뜀", p0=src_attr))

        connect_weight(f"{con_root}.outColorR", w_root)
        connect_weight(f"{con_cog}.outColorR",  w_cog)
        connect_weight(f"{con_head}.outColorR", w_head)


        cmds.setAttr(f"{all_ctrl}.Follow", 2)

        self._log(tr("빌드: Eye_all_CTRL Follow 네트워크 완료"))

    def _build_head_eye_jaw(self, joints: list, shapes: dict, color: int) -> None:
        """








        """
        if not joints:
            return
        head_jnt = joints[-1]
        head_ctrl_name = f"{head_jnt.split('|')[-1]}_CTRL"

        chk_eye = self._sub_ctrl_checks.get("head_eye")

        eye_has_guide = cmds.objExists("eye_GUIDE")
        eye_pos = self._guide_pos("eye_GUIDE", head_jnt)

        _PRESET_NAMES_EYE = {"eyes", "circle", "square"}

        if chk_eye and chk_eye.isChecked():
            shape_sel = shapes.get("head_eye", None)
            shape_name = shape_sel.get_shape() if shape_sel else "eyes"
            pos = eye_pos

            if shape_name == "eyes":


                s = self._CTRL_SCALE_X["head_main"] * self._char_length
                all_ctrl, l_ctrl, r_ctrl = ControlCurveFactory.create_eye_set(
                    "Eye", axis="y", size=s, color=color,
                )
                eye_top_offs = {}
                eye_offset_01s = {}
                for ctrl in (all_ctrl, l_ctrl, r_ctrl):
                    self._apply_color(ctrl, "head_eye", color)
                    top_off = self._create_offset_hierarchy(
                        ctrl, pos, [0, 0, 0], self._cur_offset
                    )
                    cmds.parent(top_off, "head_CTRL_GRP")
                    self._created_nodes.append(ctrl)

                    if not eye_has_guide:
                        cmds.setAttr(f"{top_off}.scale", 0.44684, 0.44684, 0.44684,
                                     type="double3")
                        cmds.select(top_off)

                        cmds.makeIdentity(top_off, apply=True, translate=False,
                                          rotate=False, scale=True, normal=False)
                        cmds.move(0, 0, 28.88081, top_off, relative=True,
                                  objectSpace=True, worldSpaceDistance=True)

                    # eyes 프리셋: rotateX+90 / 커스텀: world null matchTransform
                    _eyes_preset_names = {"circle", "square", "eyes"}
                    if shape_name in _eyes_preset_names:
                        cmds.setAttr(f"{ctrl}.rotateX", 90)
                    else:
                        _null = cmds.group(empty=True, world=True)
                        cmds.matchTransform(ctrl, _null, rotation=True)
                        cmds.delete(_null)
                    cmds.select(ctrl)
                    cmds.makeIdentity(ctrl, apply=True, translate=True,
                                      rotate=True, scale=True, normal=False)





                    ctrl_base = ctrl.replace("_CTRL", "")
                    first_offset_01 = None
                    for i in range(1, self._cur_offset + 1):
                        off_node = f"{ctrl_base}_offset_{i:02d}"
                        if cmds.objExists(off_node):
                            cmds.xform(off_node, centerPivots=True)
                            if first_offset_01 is None:
                                first_offset_01 = off_node

                    eye_top_offs[ctrl] = top_off
                    eye_offset_01s[ctrl] = first_offset_01



                offset_locals = [eye_top_offs[c] for c in (all_ctrl, l_ctrl, r_ctrl)
                                 if eye_top_offs.get(c)]
                if offset_locals:
                    eye_grp = cmds.group(*offset_locals, name="Eye_CTRL_GRP")
                    cmds.xform(eye_grp, centerPivots=True)
                    self._created_nodes.append(eye_grp)





                eye_nulls = {}
                for ctrl in (l_ctrl, r_ctrl):
                    offset_01 = eye_offset_01s.get(ctrl)
                    if not offset_01:
                        continue
                    null_node = cmds.group(empty=True, name=f"{ctrl}_null")
                    cmds.parent(null_node, offset_01)
                    cmds.matchTransform(null_node, ctrl, pivots=True)
                    cmds.select(null_node)

                    cmds.makeIdentity(null_node, apply=True, translate=True,
                                      rotate=True, scale=True, normal=False)
                    self._created_nodes.append(null_node)
                    eye_nulls[ctrl] = null_node







                if offset_locals and cmds.objExists(head_ctrl_name):
                    _pc = cmds.parentConstraint(head_ctrl_name, eye_grp, maintainOffset=True)[0]
                    self._created_nodes.append(_pc)

                for side_ctrl in (l_ctrl, r_ctrl):
                    side_top_off = eye_top_offs.get(side_ctrl)
                    if side_top_off and cmds.objExists(all_ctrl):
                        _pc = cmds.parentConstraint(all_ctrl, side_top_off, maintainOffset=True)[0]
                        self._created_nodes.append(_pc)

                for side_ctrl in (l_ctrl, r_ctrl):
                    side_null = eye_nulls.get(side_ctrl)
                    if side_null:
                        _pc = cmds.parentConstraint(side_ctrl, side_null, maintainOffset=True)[0]
                        self._created_nodes.append(_pc)

        self._log(tr("빌드: Eye_all_CTRL / Eye_l_CTRL / Eye_r_CTRL"))


        self._delete_guide_group("eye_offset_local")
        if eye_grp:






            self._build_eye_follow(eye_grp, all_ctrl, head_ctrl_name)
        else:

            ctrl = ControlCurveFactory.create(
                shape_name, "Eye_CTRL", size=1.0, color=color,
            )
            self._apply_color(ctrl, "head_eye", color)
            if shape_name not in _PRESET_NAMES_EYE:
                _null = cmds.group(empty=True, world=True)
                cmds.matchTransform(ctrl, _null, rotation=True)
                cmds.delete(_null)
                cmds.select(ctrl)
                cmds.makeIdentity(ctrl, apply=True, translate=True,
                                  rotate=True, scale=True, normal=False)
            if shape_name in _PRESET_NAMES_EYE:
                s = self._CTRL_SCALE_X["head_main"] * self._char_length
                cmds.setAttr(f"{ctrl}.scale", s, s, s, type="double3")
                cmds.select(ctrl)

                cmds.makeIdentity(ctrl, apply=True, translate=False,
                                  rotate=False, scale=True, normal=False)
                top_off = self._create_offset_hierarchy(
                    ctrl, eye_pos, [0, 0, 0], self._cur_offset
                )
                cmds.parent(top_off, "head_CTRL_GRP")
                self._created_nodes.append(ctrl)
            self._log(tr("빌드: Eye_CTRL"))
            self._delete_guide_group("eye_offset_local")

            self._log(tr("Eye L/R: 제공된 조인트가 부족하여 건너뜀"))
