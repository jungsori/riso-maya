# -*- coding: utf-8 -*-
"""
core/builder/spine.py — 스파인 FK/IK · Spine Set.
CtrlBuilder가 상속하는 믹스인. 메서드는 원래 ctrl_builder.py에서 그대로 옮겼다
(self로 서로 부르고, 상수 표는 CtrlBuilder 클래스 속성을 self로 찾는다).
"""
from .common import *  # noqa: F401,F403


class SpineMixin:
    def _get_spine_table_entry_for_key(self, key):
        """_SPINE_AXIS_TABLE에서 임의의 (primary, secondary) 키로
        rot1~3/extra_ops/vector/pelvis_extra를 조회한다. 기존
        _get_ctrl_target_rot 계열(self._ctrl_target_rot 캐시 하나만
        읽던 것)과 달리, 카테고리별로 다른 key를 넘길 수 있게
        범용화한 버전 — Pelvis/Spine/Neck/Head가 각자 다른 개별
        지정 값을 쓸 수 있으려면 이게 필요하다."""
        if key is None:
            return {}
        return self._SPINE_AXIS_TABLE.get(tuple(key), {})

    def _resolve_spine_parent_driver(self):
        """Spine FK/IK가 부모로 삼을 노드를 하나로 결정한다.

        규칙: COG가 있으면(애니메이션용 계보) COG가 부모, COG가
        없으면(바이패드 계보) Pelvis가 그 역할을 대신한다.

        예전엔 FK 쪽과 IK 쪽이 이 판단을 서로 다른 방식으로 각자
        했었다 — FK는 빌드 중에 저장해둔 self._cog_chain_driver를,
        IK는 cmds.objExists()로 이름을 직접 찾는 방식. 그래서 한쪽만
        고치고 한쪽을 놓치는 버그가 실제로 있었다(바이패드 분기에서
        Spine FK만 COG_CTRL을 못 찾아 통째로 안 만들어졌던 것).
        지금은 이 메서드 하나로 합쳐서 FK/IK가 항상 같은 기준을
        쓰게 한다.
        """
        if self._cog_chain_driver:
            return self._cog_chain_driver
        if self._pelvis_chain_driver:
            return self._pelvis_chain_driver

        # 인스턴스 변수에 아직 안 채워진 경우(호출 순서가 꼬였거나
        # 등)를 대비한 안전망 — 이름으로 한 번 더 확인한다.
        #
        # 여기서는 현재 self._hierarchy_naming 설정 하나만 믿지 않고,
        # _TIER_NAME_MAP에 정의된 "모든" 컨벤션의 tier2 이름 후보를
        # 전부 순회하며 확인한다(COG, Pelvis, root — master_root
        # 방식에서는 tier2가 "root"가 됨). 왜 하나만 확인하지 않는가:
        #
        #   1) 이 코드는 "인스턴스 변수가 이미 채워져 있어야 정상인데
        #      뭔가 어긋난" 예외 상황에서만 실행되는 안전망이다.
        #      그런 상황에서는 self._hierarchy_naming 설정값 자체도
        #      실제 씬 구조와 어긋나 있을 가능성을 배제할 수 없다
        #      (예: 설정은 root_cog인데 실제로 만들어진 건 Pelvis
        #      구조였던 경우 등, 이 함수가 안전망으로 존재하는 이유
        #      자체가 "믿을 수 없는 상황"을 위한 것이므로).
        #   2) 씬에 실제로 존재하는 노드 이름을 직접 objExists로
        #      확인하는 것이므로, 후보를 넓게 잡아도 틀린 노드를
        #      잘못 찾아올 위험은 없다(존재하지 않으면 그냥 다음
        #      후보로 넘어갈 뿐).
        #
        # 주의: master_root 방식의 tier2 이름("root")은 root_cog/
        # root_pelvis 방식의 tier1 이름("root")과 문자열이 겹친다.
        # 이 안전망이 "root_CTRL"을 찾았다고 해서 무조건 tier2(spine
        # parent 역할)라고 확신할 수는 없지만 — 애초에 이 함수의
        # 목적이 "COG/Pelvis 역할을 하는 노드를 찾는 것"이고, 정상
        # 흐름(인스턴스 변수)에서 못 찾았을 때만 여기까지 오는
        # 최후의 보루이므로, 이 정도 모호함은 감수 가능한 수준으로
        # 판단했다.
        _tier2_candidates = []
        for _mode_map in self._TIER_NAME_MAP.values():
            _t2 = _mode_map["tier2"]
            if _t2 not in _tier2_candidates:
                _tier2_candidates.append(_t2)
        for _name_base in _tier2_candidates:
            for _name in (f"{_name_base}_sub_CTRL", f"{_name_base}_CTRL"):
                if cmds.objExists(_name):
                    return _name
        return None

    def _build_spine(self, comp, shapes):








        """Spine 빌드 오케스트레이터: FK→IK→Set→CopyBone→Spline→IKFK 순 호출."""
        build_fk = True
        build_ik = len(comp.joints) >= self._MIN_SPINE_JOINTS_FOR_IK_SPLINE



        if not cmds.objExists("spine_GRP"):
            spine_parent_grp = cmds.group(empty=True, name="spine_GRP")
            cmds.parent(spine_parent_grp, "Ctrl_GRP")
            self._created_nodes.append(spine_parent_grp)

        self._build_spine_fk(comp, shapes)
        self._build_spine_ik(comp, shapes)
        self._build_spine_set_ctrl(comp, shapes)



        self._build_spine_copy_bones(comp, build_fk, build_ik)



        if build_ik:
            self._build_spine_ik_spline_setup(comp)





        self._build_spine_ikfk_network(comp)

    def _build_spine_set_ctrl(self, comp, shapes) -> None:
        """


            spine_Set_Ctrl_GRP
















        """
        joints = comp.joints
        if not joints:
            return

        if len(joints) < self._MIN_SPINE_JOINTS_FOR_IK_SPLINE:
            self._log(
                tr("Spine Set: spine 체인 {p0}개 (최소 {p1}개 필요)이라 IK 및 Spine Set 건너뜀 - FK만 빌드합니다.", p0=len(joints), p1=self._MIN_SPINE_JOINTS_FOR_IK_SPLINE)
            )
            return

        mid_jnt = joints[len(joints) // 2]













        _has_guide = False
        _guide_full_path = None
        if cmds.objExists("spine_set_offset_local"):
            _children = (
                cmds.listRelatives(
                    "spine_set_offset_local",
                    children=True,
                    fullPath=True,
                )
                or []
            )
            _guide_full_path = next(
                (c for c in _children if c.split("|")[-1] == "spine_set_GUIDE"),
                None,
            )
            if _guide_full_path:
                _has_guide = True

        if _has_guide:
            pos = cmds.xform(_guide_full_path, q=True, ws=True, t=True)
            self._log(
                tr("빌드: spine_Set_local 에서 guide locator 위치 읽기 ({p0})에서 위치 읽기 성공: {p1}", p0=_guide_full_path, p1=pos)
            )
        else:
            pos = cmds.xform(mid_jnt, q=True, ws=True, t=True)
            self._log(
                tr("빌드: spine_Set_local 에서 mid 위치 연산 ({p0}) 위치 읽기 성공: {p1}", p0=mid_jnt, p1=pos)
            )

        shape_sel = shapes.get("spine_set", None)
        shape_name = shape_sel.get_shape() if shape_sel else "cross"
        color = _SIDE_COLORS["C"]

        ctrl = ControlCurveFactory.create(
            shape_name, "spine_Set_CTRL", size=1.0, color=color,
        )
        self._apply_color(ctrl, "spine_set", color)

        _PRESET_NAMES_SET = {"circle", "square", "diamond", "cube",
                             "sphere", "arrow", "cross"}
        _spine_is_custom = shape_name not in _PRESET_NAMES_SET

        # ── 공통: 계층 배치 ──────────────────────────────────────────────
        local_grp = cmds.group(empty=True, name="spine_Set_local")
        cmds.xform(local_grp, ws=True, t=pos)
        self._created_nodes.append(local_grp)

        offset_01 = cmds.group(empty=True, name="spine_Set_offset_01")
        cmds.parent(offset_01, local_grp)
        cmds.setAttr(f"{offset_01}.translate", 0, 0, 0, type="double3")
        cmds.setAttr(f"{offset_01}.rotate", 0, 0, 0, type="double3")
        self._created_nodes.append(offset_01)

        cmds.parent(ctrl, offset_01)
        cmds.setAttr(f"{ctrl}.translate", 0, 0, 0, type="double3")
        cmds.select(ctrl)
        cmds.makeIdentity(ctrl, apply=True, translate=True,
                          rotate=True, scale=False, normal=False)

        # ── 사전등록: scale 조정 + rotateX+90 ───────────────────────────
        if not _spine_is_custom:
            s = self._CTRL_SCALE_X["spine"] * self._char_length
            cmds.setAttr(f"{ctrl}.scale", s, s, s, type="double3")
            cmds.select(ctrl)
            cmds.makeIdentity(ctrl, apply=True, translate=False,
                              rotate=False, scale=True, normal=False)
            cmds.setAttr(f"{ctrl}.rotateX", cmds.getAttr(f"{ctrl}.rotateX") + 90)
            cmds.select(ctrl)
            cmds.makeIdentity(ctrl, apply=True, translate=False,
                              rotate=True, scale=False, normal=False)

        # ── 사용자 지정: world null matchTransform ───────────────────────
        else:
            _spine_null = cmds.group(empty=True, world=True)
            cmds.matchTransform(ctrl, _spine_null, rotation=True)
            cmds.delete(_spine_null)
            cmds.select(ctrl)
            cmds.makeIdentity(ctrl, apply=True, translate=True,
                              rotate=True, scale=True, normal=False)

        self._created_nodes.append(ctrl)






        if not _spine_is_custom:
            cmds.setAttr(f"{ctrl}.scale", 0.3, 0.3, 0.3, type="double3")
            cmds.select(ctrl)
            cmds.makeIdentity(ctrl, apply=True, translate=False,
                              rotate=False, scale=True, normal=False)

        ctrl_grp = cmds.group(empty=True, name="spine_Set_Ctrl_GRP")
        cmds.parent(local_grp, ctrl_grp)
        cmds.parent(ctrl_grp, "spine_GRP")
        self._created_nodes.append(ctrl_grp)






        if not _has_guide:
            cmds.setAttr(f"{local_grp}.translateZ",
                         cmds.getAttr(f"{local_grp}.translateZ") - 20)



        self._delete_guide_group("spine_set_offset_local")

        self._log(tr("빌드: spine_Set_CTRL"))

    def _build_spine_ikfk_network(self, comp) -> None:
        """











               IKFK(double 0~1), Spine_FK_visibility/Spine_IK_visibility
               (enum: Auto/On/Off).













        """
        ctrl = "spine_Set_CTRL"
        # spine_Set_CTRL이 없어도(5본 미만, FK-only) 함수 전체를
        # 끝내지 않는다 — 이 노드가 필요한 부분(IKFK attr, visibility
        # 네트워크, Stretch/Squash)만 아래에서 개별적으로 _has_set_
        # ctrl로 가드하고, Primary/Secondary 축 매핑+실제 spine 뼈
        # scale 연결은 spine_Set_CTRL 유무와 무관하게 항상 실행한다
        # — FK-only에서 이 전체가 통째로 스킵되어 spine 뼈에 scale이
        # 하나도 연결 안 되던 버그였다.
        _has_set_ctrl = cmds.objExists(ctrl)
        if not _has_set_ctrl:
            self._log(
                tr("Spine IKFK 네트워크: spine_Set_CTRL 없음(FK-only) — "
                "IKFK/visibility 배선은 건너뛰고 scale 연결만 진행")
            )

        n_joints = len(comp.joints)
        if n_joints == 0:
            return

        # Spine 카테고리 축 키 — _build_spine_fk와 동일한 4단계
        # 우선순위.
        _spine_axis_key_for_cat = self._resolve_axis_key_for_category(
            "Spine", anchor_joint=comp.joints[0])


        ikfk_func = None
        if _has_set_ctrl:
            if not cmds.attributeQuery("Set", node=ctrl, exists=True):
                cmds.addAttr(ctrl, longName="Set", attributeType="enum",
                             enumName="-----------::")
                cmds.setAttr(f"{ctrl}.Set", edit=True, channelBox=True)

            if not cmds.attributeQuery("IKFK", node=ctrl, exists=True):
                self._add_transition_attr(ctrl, "IKFK", 0, 1, 0, "spine")

            if not cmds.attributeQuery("Spine_FK_visibility", node=ctrl, exists=True):
                cmds.addAttr(ctrl, longName="Spine_FK_visibility", attributeType="enum",
                             enumName="Auto:On:Off:")
                cmds.setAttr(f"{ctrl}.Spine_FK_visibility", edit=True, channelBox=True)

            if not cmds.attributeQuery("Spine_IK_visibility", node=ctrl, exists=True):
                cmds.addAttr(ctrl, longName="Spine_IK_visibility", attributeType="enum",
                             enumName="Auto:On:Off:")
                cmds.setAttr(f"{ctrl}.Spine_IK_visibility", edit=True, channelBox=True)


            # Spine_IKFK_Function을 루프보다 먼저 만들고, IKFK를 1로 잠깐
            # 세팅해서(reverse 경유 시 FK weight가 0이 됨) FK weight가
            # 0인 상태로 "대기"시켜 놓는다. 그 상태에서 IK 타겟을 추가해야
            # parentConstraint가 IK 타겟의 offset을 깨끗하게 계산한다 —
            # 이게 멀티 타겟 parentConstraint 회전 블렌드가 튀는 문제의
            # 해법이다.
            ikfk_func = cmds.shadingNode("plusMinusAverage", asUtility=True,
                                         name="Spine_IKFK_Function")
            cmds.setAttr(f"{ikfk_func}.operation", 2)  # subtract
            cmds.setAttr(f"{ikfk_func}.input1D[0]", 1)
            cmds.connectAttr(f"{ctrl}.IKFK", f"{ikfk_func}.input1D[1]", force=True)
            self._created_nodes.append(ikfk_func)

            cmds.setAttr(f"{ctrl}.IKFK", 1)  # FK weight를 0으로 대기시킴

        fk_constraints = []
        ik_constraints = []
        # 카피본 → (받는 로케이터 Prt_loc) → 스킨 뼈. 카피본에서 스킨 뼈로 parentConstraint를
        # 바로 걸면 스킨 뼈의 jointOrient 때문에 비균등 스케일이 회전으로 새어 들어가 전단이
        # 생겼다 — 팔다리·손가락처럼 Prt_loc이 섞기(FK·IK)를 맡고, 스킨 뼈는 Prt_loc을
        # point + orient로 따른다(회전은 다음 마디 Prt_loc을 조준하는 널, 마지막 마디는 Prt_loc 그대로).
        prts = self._build_spine_prt_locs(comp)
        bind_pairs = []                     # (Prt_loc, 스킨 뼈) — IKFK를 0으로 돌린 뒤 point·orient
        prt_cons = []                       # Prt_loc의 parentConstraint(회전 보간 Shortest)
        for i in range(1, n_joints + 1):
            spine_jnt = comp.joints[i - 1]
            fk_bone = f"spine_CopyBone_Fk__{i:02d}"
            ik_bone = f"spine_CopyBone_IK__{i:02d}"
            prt = prts.get(i)
            if not prt:
                self._log(tr("Spine Prt_loc: {p0}의 받는 로케이터가 없어 건너뜀", p0=spine_jnt), level="경고")
                continue

            has_fk_bone = cmds.objExists(fk_bone)
            has_ik_bone = cmds.objExists(ik_bone)

            if not has_fk_bone:

                self._log(
                    tr("Spine IKFK 네트워크: {p0}을 찾지 못해 {p1} 연결 건너뜀", p0=fk_bone, p1=spine_jnt)
                )
                continue

            if not has_ik_bone:
                # FK만(5본 미만): FK 카피본 → Prt_loc
                _pc = cmds.parentConstraint(fk_bone, prt, maintainOffset=True)[0]
                self._created_nodes.append(_pc)
                prt_cons.append(_pc)
                bind_pairs.append((prt, spine_jnt))
                self._log(
                    tr("Spine FK-Only: {p0} → {p1} → {p2} point·orient 연결", p0=fk_bone, p1=prt, p2=spine_jnt)
                )
                continue

            # has_ik_bone이 True면(IK도 있음) 5본 이상이라 spine_Set_
            # CTRL도 항상 있을 텐데, 방어적으로 _has_set_ctrl도 같이
            # 확인한다.
            if not _has_set_ctrl:
                continue

            # 1. FK 타겟만 먼저 걸고, weight를 곧바로 (0 상태로 대기 중인)
            #    reverse 출력에 연결한다.
            #    (대상은 스킨 뼈가 아니라 그 뼈의 Prt_loc)
            pc = cmds.parentConstraint(fk_bone, prt, maintainOffset=True)[0]
            self._created_nodes.append(pc)
            fk_weight_attr = f"{pc}.{fk_bone}W0"
            cmds.connectAttr(f"{ikfk_func}.output1D", fk_weight_attr, force=True)

            # 2. FK weight가 0인 상태에서 IK 타겟을 추가 — offset이
            #    깨끗하게 계산된다.
            cmds.parentConstraint(ik_bone, prt, maintainOffset=True)
            ik_weight_attr = f"{pc}.{ik_bone}W1"
            cmds.connectAttr(f"{ctrl}.IKFK", ik_weight_attr, force=True)

            fk_constraints.append(fk_weight_attr)
            ik_constraints.append(ik_weight_attr)
            prt_cons.append(pc)
            bind_pairs.append((prt, spine_jnt))

        for _pc in prt_cons:                # FK·IK 회전 섞기: 짧은 쪽(팔다리와 같음)
            cmds.setAttr(f"{_pc}.interpType", 2)
        if not _has_set_ctrl:
            self._bind_spine_prt_locs(bind_pairs)

        if _has_set_ctrl:
            cmds.setAttr(f"{ctrl}.IKFK", 0)  # 기본값(FK 100%)으로 복귀
            self._bind_spine_prt_locs(bind_pairs)   # FK 자세에서 point·orient 오프셋을 잡음

            # 이 체크는 IK가 있는 경우(_has_set_ctrl)에만 적용한다 —
            # FK-only(5본 미만)에서는 fk_constraints가 원래부터 항상
            # 비어 있으니(위 has_ik_bone 분기 자체를 안 타므로), 여기
            # 서 무조건 return하면 아래 scale 연결(Primary/Secondary
            # 축 매핑 포함)까지 전부 스킵되는 버그였다.
            if not fk_constraints:
                self._log(tr("Spine IKFK 네트워크: constraint를 찾지 못해 건너뜀"))
                return


        if _has_set_ctrl:
            self._build_spine_visibility_network(
                ctrl, "Spine_FK_visibility", "FK", use_reverse=True,
                target_attrs=[f"spine_{i:02d}_FK_offset_local.visibility"
                              for i in range(1, n_joints + 1)
                              if cmds.objExists(f"spine_{i:02d}_FK_offset_local")],
            )
            self._build_spine_visibility_network(
                ctrl, "Spine_IK_visibility", "IK", use_reverse=False,
                target_attrs=[f"spine_{i:02d}_IK_offset_local.visibility"
                              for i in range(1, n_joints + 1)
                              if cmds.objExists(f"spine_{i:02d}_IK_offset_local")],
            )





        for i in range(1, n_joints + 1):
            spine_jnt = comp.joints[i - 1]
            ik_bone = f"spine_CopyBone_IK__{i:02d}"
            fk_bone = f"spine_CopyBone_Fk__{i:02d}"

            has_fk = cmds.objExists(fk_bone)
            has_ik = cmds.objExists(ik_bone)

            if not has_fk:
                continue

            if not has_ik:

                cmds.connectAttr(f"{fk_bone}.scale",
                                 f"{spine_jnt}.scale", force=True)
                continue


            blend = cmds.shadingNode(
                "blendColors", asUtility=True,
                name=f"Spine_IKFK_Function_Scale_blend_{i}",
            )
            cmds.connectAttr(f"{ctrl}.IKFK", f"{blend}.blender", force=True)
            cmds.connectAttr(f"{ik_bone}.scale", f"{blend}.color1", force=True)
            cmds.connectAttr(f"{fk_bone}.scale", f"{blend}.color2", force=True)
            cmds.connectAttr(f"{blend}.output", f"{spine_jnt}.scale", force=True)
            self._created_nodes.append(blend)

        self._log(tr("빌드: Spine IKFK 네트워크 ({p0}개 조인트 기준)", p0=n_joints))







        if cmds.objExists("spine_Set_local"):
            fk_mid_index = n_joints // 2 + 1
            fk_mid_ctrl = f"spine_{fk_mid_index:02d}_FK_CTRL"
            ik_ctrls_for_set = getattr(self, "_spine_ik_ctrls", None) or []
            ik_mid_ctrl_for_set = (
                ik_ctrls_for_set[1] if len(ik_ctrls_for_set) >= 2 else None
            )

            if (cmds.objExists(fk_mid_ctrl) and ik_mid_ctrl_for_set
                    and cmds.objExists(ik_mid_ctrl_for_set)
                    and cmds.objExists("Spine_IKFK_Function")
                    and cmds.objExists("spine_Set_CTRL")):
                cmds.parentConstraint(fk_mid_ctrl, "spine_Set_local",
                                      maintainOffset=True)
                set_pc = cmds.parentConstraint(
                    ik_mid_ctrl_for_set, "spine_Set_local", maintainOffset=True,
                )[0]
                self._created_nodes.append(set_pc)
                cmds.connectAttr(
                    "Spine_IKFK_Function.output1D",
                    f"{set_pc}.{fk_mid_ctrl}W0", force=True,
                )
                cmds.connectAttr(
                    "spine_Set_CTRL.IKFK",
                    f"{set_pc}.{ik_mid_ctrl_for_set}W1", force=True,
                )
            else:
                self._log(
                    tr("spine_Set_local IKFK: spine_Set_CTRL 부재로 건너뜀")
                )



            if cmds.objExists("spine_Set_Ctrl_GRP"):
                _gs_src = self._resolve_global_scale_source()
                if _gs_src:
                    for axis in ("X", "Y", "Z"):
                        cmds.connectAttr(
                            f"{_gs_src}.Global_Scale",
                            f"spine_Set_Ctrl_GRP.scale{axis}", force=True,
                        )
                else:
                    self._log(
                        tr("spine_Set_Ctrl_GRP Global_Scale: {p0}_CTRL 찾지 못해 건너뜀", p0=self._resolve_tier_name('tier1'))
                    )



        _axis_key = _spine_axis_key_for_cat
        _pri      = _axis_key[0] if _axis_key else None
        if _pri is None:
            self._log(tr("Spine FK scale 축 매핑: spine_01 축 키 없음 건너뜀"))
            return

        def _matches(key_list):
            return _axis_key in key_list

        if _matches([("+X", "-Y"), ("+X", "+Y")]):
            axis_map = [("scaleY", "scaleX"), ("scaleZ", "scaleY"), ("scaleX", "scaleZ")]
        elif _matches([("+X", "+Z"), ("+X", "-Z")]):
            axis_map = [("scaleY", "scaleX"), ("scaleX", "scaleY"), ("scaleZ", "scaleZ")]
        elif _pri.endswith("Y"):
            axis_map = [("scaleY", "scaleY"), ("scaleX", "scaleX"), ("scaleZ", "scaleZ")]
        elif _axis_key in [("+Z", "+Y"), ("+Z", "-Y")]:
            axis_map = [("scaleY", "scaleY"), ("scaleX", "scaleZ"), ("scaleZ", "scaleX")]
        elif _axis_key in [("+Z", "+X"), ("+Z", "-X")]:
            axis_map = [("scaleY", "scaleZ"), ("scaleX", "scaleX"), ("scaleZ", "scaleY")]
        else:
            self._log(tr("Spine FK scale 축 매핑: {p0} 미정의 건너뜀", p0=_axis_key))
            return


        for i in range(1, n_joints + 1):
           fk_ctrl_name = f"spine_{i:02d}_FK_CTRL"
           fk_bone = f"spine_CopyBone_Fk__{i:02d}"
           if not cmds.objExists(fk_ctrl_name) or not cmds.objExists(fk_bone):
               self._log(
               tr("Spine FK scale: {p0} 또는 {p1}을 찾지 못해 건너뜀 없음 건너뜀", p0=fk_ctrl_name, p1=fk_bone)
               )
               continue
           for src_axis, dst_axis in axis_map:
               cmds.connectAttr(f"{fk_ctrl_name}.{src_axis}",
                                 f"{fk_bone}.{dst_axis}", force=True)





        if cmds.objExists("spine_Set_CTRL"):
            _set_ctrl = "spine_Set_CTRL"
            self._add_transition_attr(
                _set_ctrl, "IK_Stretch_AND_Squash_Intensity", 0, 1, 0, "spine")
            cmds.addAttr(
                _set_ctrl,
                longName="IK_Stretch_AND_Squash",
                attributeType="enum",
                enumName="Both:Stretch:Squash:",
            )
            cmds.setAttr(
                f"{_set_ctrl}.IK_Stretch_AND_Squash",
                e=True, keyable=True,
            )
            self._log(tr("빌드: spine_Set_CTRL IK Stretch & Squash attribute 추가 완료"))





        _ss_required = [
            "spine_Set_CTRL",
            "Spine_IK_Stretch_1",
            "Spine_IK_Squash_1",
            "spine_CopyBone_IK__01",
        ]
        if not all(cmds.objExists(n) for n in _ss_required):
            self._log(
                tr("IK Stretch & Squash 설정: 필요 노드 부재 - 건너뜀 ")
                + str([n for n in _ss_required if not cmds.objExists(n)]),
            )

        else:


            cmds.setAttr("spine_Set_CTRL.IK_Stretch_AND_Squash_Intensity", 1)


            con_stretch = cmds.shadingNode("condition", asUtility=True)
            con_stretch = cmds.rename(con_stretch, "spine_stretch_OnOff_con_01")
            self._created_nodes.append(con_stretch)
            con_squash  = cmds.shadingNode("condition", asUtility=True)
            con_squash  = cmds.rename(con_squash,  "spine_squash_OnOff_con_01")
            self._created_nodes.append(con_squash)


            blend = cmds.shadingNode("blendColors", asUtility=True)
            blend = cmds.rename(blend, "spine_SS_Intensity_01")
            self._created_nodes.append(blend)




            cmds.setAttr("spine_stretch_OnOff_con_01.secondTerm",    2)
            cmds.setAttr("spine_stretch_OnOff_con_01.colorIfTrueR",  1)
            cmds.setAttr("spine_stretch_OnOff_con_01.colorIfFalseB", 0)
            cmds.setAttr("spine_stretch_OnOff_con_01.colorIfFalseG", 0)
            cmds.connectAttr(
                "spine_Set_CTRL.IK_Stretch_AND_Squash",
                "spine_stretch_OnOff_con_01.firstTerm", force=True,
            )
            cmds.connectAttr(
                "Spine_IK_Stretch_1.outputX",
                "spine_stretch_OnOff_con_01.colorIfFalseR", force=True,
            )
            cmds.connectAttr(
                "spine_stretch_OnOff_con_01.outColorR",
                "spine_CopyBone_IK__01.scaleX", force=True,
            )




            cmds.setAttr("spine_squash_OnOff_con_01.secondTerm",    1)
            cmds.setAttr("spine_squash_OnOff_con_01.colorIfTrueR",  1)
            cmds.setAttr("spine_squash_OnOff_con_01.colorIfFalseB", 0)
            cmds.setAttr("spine_squash_OnOff_con_01.colorIfFalseG", 0)
            cmds.connectAttr(
                "spine_Set_CTRL.IK_Stretch_AND_Squash",
                "spine_squash_OnOff_con_01.firstTerm", force=True,
            )
            cmds.connectAttr(
                "Spine_IK_Squash_1.outputX",
                "spine_squash_OnOff_con_01.colorIfFalseR", force=True,
            )
            cmds.connectAttr(
                "spine_squash_OnOff_con_01.outColorR",
                "spine_CopyBone_IK__01.scaleY", force=True,
            )
            cmds.connectAttr(
                "spine_squash_OnOff_con_01.outColorR",
                "spine_CopyBone_IK__01.scaleZ", force=True,
            )




            cmds.connectAttr(
                "spine_Set_CTRL.IK_Stretch_AND_Squash_Intensity",
                "spine_SS_Intensity_01.blender", force=True,
            )
            cmds.connectAttr(
                "spine_stretch_OnOff_con_01.outColorR",
                "spine_SS_Intensity_01.color1R", force=True,
            )
            cmds.connectAttr(
                "spine_squash_OnOff_con_01.outColorR",
                "spine_SS_Intensity_01.color1G", force=True,
            )
            cmds.setAttr("spine_SS_Intensity_01.color2G", 1)
            cmds.setAttr("spine_SS_Intensity_01.color1B", 1)
            cmds.setAttr("spine_SS_Intensity_01.color2R", 1)





            _ik_pri = (_spine_axis_key_for_cat[0] if _spine_axis_key_for_cat else "")
            _ik_is_y_up = _ik_pri.endswith("Y")
            _ik_is_z_up = _ik_pri.endswith("Z")






            if _ik_is_y_up:

                cmds.connectAttr("spine_SS_Intensity_01.outputR",
                                 "spine_CopyBone_IK__01.scaleY", force=True)
                cmds.connectAttr("spine_SS_Intensity_01.outputG",
                                 "spine_CopyBone_IK__01.scaleX", force=True)
                cmds.connectAttr("spine_SS_Intensity_01.outputG",
                                 "spine_CopyBone_IK__01.scaleZ", force=True)
            elif _ik_is_z_up:

                cmds.connectAttr("spine_SS_Intensity_01.outputR",
                                 "spine_CopyBone_IK__01.scaleZ", force=True)
                cmds.connectAttr("spine_SS_Intensity_01.outputG",
                                 "spine_CopyBone_IK__01.scaleX", force=True)
                cmds.connectAttr("spine_SS_Intensity_01.outputG",
                                 "spine_CopyBone_IK__01.scaleY", force=True)
            else:

                cmds.connectAttr("spine_SS_Intensity_01.outputR",
                                 "spine_CopyBone_IK__01.scaleX", force=True)
                cmds.connectAttr("spine_SS_Intensity_01.outputG",
                                 "spine_CopyBone_IK__01.scaleY", force=True)
                cmds.connectAttr("spine_SS_Intensity_01.outputG",
                                 "spine_CopyBone_IK__01.scaleZ", force=True)
            self._log(tr("빌드: IK Stretch & Squash 설정 완료: drive 연결 완료"))

    def _build_spine_prt_locs(self, comp) -> dict:
        """스파인 뼈마다 받는 로케이터 — 팔다리·손가락 Prt_loc과 같은 구조.
          {뼈}_Prt_loc_local(바인드 위치·방향, Spine_CopyBone_GRP 아래) ▸ {뼈}_Prt_loc(항상 identity)
        카피본 섞기는 Prt_loc이, 스킨 뼈는 Prt_loc을 point·orient로 따른다.
        스케일은 여기서 다루지 않는다(FK 컨트롤 → FK 카피본 → 스킨 뼈 scale 연결 그대로).
        → {번호(1~): Prt_loc}"""
        parent = "Spine_CopyBone_GRP" if cmds.objExists("Spine_CopyBone_GRP") else (
            "rig_GRP" if cmds.objExists("rig_GRP") else None)
        out = {}
        for i, jnt in enumerate(comp.joints, start=1):
            if not cmds.objExists(jnt):
                continue
            base = jnt.split("|")[-1]
            loc = cmds.spaceLocator(name=f"{base}_Prt_loc")[0]
            self._created_nodes.append(loc)
            loc_local = cmds.group(empty=True, name=f"{base}_Prt_loc_local")
            self._created_nodes.append(loc_local)
            if parent:
                loc_local = cmds.parent(loc_local, parent)[0]
                if parent == "rig_GRP":
                    cmds.setAttr(f"{loc_local}.visibility", 0)
            # 위치·방향만 맞춤 — 스케일까지 맞추면 로케이터가 비균등 스케일을 물려받아 섞기에서 전단이 다시 생김
            cmds.matchTransform(loc_local, jnt, position=True, rotation=True)
            loc = cmds.parent(loc, loc_local, relative=True)[0]
            out[i] = loc
        self._log(tr("Spine Prt_loc: 받는 로케이터 {p0}개", p0=len(out)))
        return out

    def _bind_spine_prt_locs(self, pairs) -> None:
        """Prt_loc → 스킨 뼈: 위치는 Prt_loc, 회전은 다음 마디 Prt_loc을 조준하는 널(_make_prt_aim)
        — 팔다리·손가락과 같음. 스케일로 늘어난 다음 마디를 정확히 겨냥해야 마디 사이가 어긋나지 않는다.
        마지막 마디는 여기서는 Prt_loc 회전 그대로 — 넥·헤드 빌드(_build_head_prt)가 neck Prt_loc을
        만든 뒤 그쪽을 조준하도록 다시 건다(넥·헤드가 없으면 그대로).
        바인드(FK) 자세에서 부르므로 조준 결과가 지금 회전과 같아 튀지 않는다. orient 보간 Shortest."""
        pairs = [(p, j) for p, j in pairs if cmds.objExists(p) and cmds.objExists(j)]
        rot_src = []
        for k, (prt, jnt) in enumerate(pairs):            # 조준 널을 먼저 모두(바인드 자세 기준)
            nxt = pairs[k + 1][0] if k + 1 < len(pairs) else None
            rot_src.append(self._make_prt_aim(prt, nxt) if nxt else prt)
            if nxt and rot_src[-1] != prt:
                self._aim_follow_scale(rot_src[-1], jnt)     # 늘려도 다음 마디를 바인드 비율대로 조준
        self._spine_prt_pairs = list(pairs)        # 넥·헤드 빌드에서 마지막 마디를 neck Prt_loc 쪽으로 조준
        for (prt, jnt), src in zip(pairs, rot_src):
            self._created_nodes.append(cmds.pointConstraint(prt, jnt, maintainOffset=True)[0])
            self._orient_bind(src, jnt)

    def _build_spine_visibility_network(
        self, ctrl: str, vis_attr: str, label: str,
        use_reverse: bool, target_attrs: list,
    ) -> None:
        """









        """
        if use_reverse:
            rev = cmds.shadingNode("reverse", asUtility=True,
                                   name="Spine_IKFK_visibility")
            cmds.connectAttr(f"{ctrl}.IKFK", f"{rev}.inputX", force=True)
            self._created_nodes.append(rev)
            base_attr = f"{rev}.outputX"
        else:
            base_attr = f"{ctrl}.IKFK"


        con_1 = cmds.shadingNode("condition", asUtility=True,
                                 name=f"Spine_IKFK_visibility_{label}_con_1")
        cmds.connectAttr(f"{ctrl}.{vis_attr}", f"{con_1}.firstTerm", force=True)
        cmds.setAttr(f"{con_1}.secondTerm", 1)
        cmds.setAttr(f"{con_1}.colorIfTrueR", 1)
        cmds.setAttr(f"{con_1}.colorIfFalseR", 0)
        cmds.setAttr(f"{con_1}.colorIfFalseG", 0)
        cmds.setAttr(f"{con_1}.colorIfFalseB", 0)
        self._created_nodes.append(con_1)


        pm_1 = cmds.shadingNode("plusMinusAverage", asUtility=True,
                                name=f"Spine_IKFK_visibility_{label}_pm_1")
        cmds.connectAttr(base_attr, f"{pm_1}.input1D[0]", force=True)
        cmds.connectAttr(f"{con_1}.outColorR", f"{pm_1}.input1D[1]", force=True)
        self._created_nodes.append(pm_1)


        con_2 = cmds.shadingNode("condition", asUtility=True,
                                 name=f"Spine_IKFK_visibility_{label}_con_2")
        cmds.connectAttr(f"{ctrl}.{vis_attr}", f"{con_2}.firstTerm", force=True)
        cmds.setAttr(f"{con_2}.secondTerm", 2)
        cmds.setAttr(f"{con_2}.colorIfFalseG", 0)
        cmds.setAttr(f"{con_2}.colorIfFalseB", 0)
        cmds.connectAttr(f"{pm_1}.output1D", f"{con_2}.colorIfFalseR", force=True)
        self._created_nodes.append(con_2)

        for target in target_attrs:
            cmds.connectAttr(f"{con_2}.outColorR", target, force=True)

    def _group_spine_copy_bones_with_global_scale(self, *roots: str) -> str:
        """

        IK/FK Blend? ik_root? fk_root ? ?)? Spine_CopyBone_GRP?










        Returns:

        """
        if cmds.objExists("Spine_CopyBone_GRP"):
            cmds.delete("Spine_CopyBone_GRP")
        grp = cmds.group(*roots)
        grp = cmds.rename(grp, "Spine_CopyBone_GRP")


        current_parent = cmds.listRelatives(grp, parent=True, fullPath=True)
        if not current_parent or current_parent[0].split("|")[-1] != "rig_GRP":
            grp = cmds.parent(grp, "rig_GRP")[0]
        self._created_nodes.append(grp)




        cmds.setAttr(f"{grp}.visibility", 0)
        _gs_src = self._resolve_global_scale_source()
        if _gs_src:
            for axis in ("X", "Y", "Z"):
                cmds.connectAttr(f"{_gs_src}.Global_Scale",
                                 f"{grp}.scale{axis}", force=True)
        else:
            self._log(
                tr("Spine_CopyBone_GRP Global_Scale: {p0}_CTRL 찾지 못해 건너뜀", p0=self._resolve_tier_name('tier1'))
            )
        return grp

    def _build_spine_copy_bones(self, comp, build_fk: bool, build_ik: bool) -> None:
        """



























        """
        if not build_fk and not build_ik:
            return

        n_joints = len(comp.joints)
        if n_joints == 0:
            return



        root_jnt = None
        for c in (self._all_components or []):
            if c.comp_type == "root" and c.notes not in ("COG", "pelvis"):
                root_jnt = c.joints[0]
                break
        if not root_jnt or not cmds.objExists(root_jnt):
            self._log(tr("Spine copy bone: root 복제본 생성 실패"))
            return

        root_short_orig = root_jnt.split("|")[-1]

        # select -r root ; duplicate -rr;
        cmds.select(root_jnt, replace=True)
        dup_result = cmds.duplicate(rr=True)




        target_bone = None
        if dup_result and cmds.objExists(dup_result[0]):
            target_bone = dup_result[0]
        else:
            candidates = cmds.ls(f"{root_short_orig}*", type="joint") or []
            for cand in candidates:
                if cand != root_short_orig and cand != root_jnt:
                    target_bone = cand
                    break
        if not target_bone:
            self._log(tr("Spine copy bone: 주어진 root이 존재하지 않음"))
            return




        prefix = "ForSpine_"
        descendants = cmds.listRelatives(
            target_bone, allDescendents=True, type="joint", fullPath=True,
        ) or []
        descendant_uuids = cmds.ls(descendants, uuid=True) if descendants else []
        for uid in descendant_uuids:
            current = cmds.ls(uid, long=True)
            if not current:
                continue
            current_path = current[0]
            short = current_path.split("|")[-1]
            if not short.startswith(prefix):
                cmds.rename(current_path, f"{prefix}{short}")

        root_short_name = target_bone.split("|")[-1]
        target_bone = cmds.rename(target_bone, f"{prefix}{root_short_name}")


        first_spine_short = comp.joints[0].split("|")[-1]
        spine_start_name = f"{prefix}{first_spine_short}"
        if not cmds.objExists(spine_start_name):
            self._log(
                tr("Spine copy bone: spine 체인 시작 본을 찾지 못해 건너뜀 (대상 이름: '{p0}')", p0=spine_start_name)
            )
            return



        #





        ancestor_path = [spine_start_name]
        cur = spine_start_name
        target_short = target_bone.split("|")[-1]
        while True:
            parent = cmds.listRelatives(cur, parent=True, fullPath=True) or []
            if not parent:
                break
            parent_short = parent[0].split("|")[-1]
            ancestor_path.append(parent_short)
            cur = parent_short
            if parent_short == target_short:
                break





        for i in range(len(ancestor_path) - 1):
            keep_name = ancestor_path[i]
            parent_name = ancestor_path[i + 1]
            siblings = cmds.listRelatives(
                parent_name, children=True, type="joint", fullPath=True,
            ) or []
            for sib in siblings:
                sib_short = sib.split("|")[-1]
                if sib_short != keep_name and cmds.objExists(sib):
                    cmds.delete(sib)










        #







        cur_spine = spine_start_name
        for _ in range(n_joints - 1):
            children = cmds.listRelatives(
                cur_spine, children=True, type="joint", fullPath=True,
            ) or []
            if not children:
                break
            next_spine = None
            for child in children:
                if child.split("|")[-1].startswith("ForSpine_spine"):
                    next_spine = child
                    break
            if next_spine is None:



                for child in children:
                    if cmds.objExists(child):
                        cmds.delete(child)
                break
            for child in children:
                if child != next_spine and cmds.objExists(child):
                    cmds.delete(child)
            cur_spine = next_spine



        last_children = cmds.listRelatives(
            cur_spine, children=True, type="joint", fullPath=True,
        ) or []
        for child in last_children:
            if cmds.objExists(child):
                cmds.delete(child)



        if not cmds.objExists("rig_GRP"):
            rig_grp = cmds.group(empty=True, name="rig_GRP")
            cmds.parent(rig_grp, "MainRig_GRP")
            self._created_nodes.append(rig_grp)
        cmds.select(spine_start_name, replace=True)
        cmds.parent(spine_start_name, "rig_GRP")
        if cmds.objExists(target_bone):
            cmds.delete(target_bone)


        if build_fk and not build_ik:
            fk_root_renamed = self._rename_hierarchy(
                spine_start_name, "ForSpine_spine", "spine_CopyBone_Fk_",
            )
            fk_root = "spine_CopyBone_Fk__01"
            if fk_root_renamed != fk_root and cmds.objExists(fk_root_renamed):
                cmds.rename(fk_root_renamed, fk_root)
            if cmds.objExists(fk_root):
                self._created_nodes.append(fk_root)
                self._connect_spine_fk_ctrl_constraints(n_joints)
                # FK 카피본 → 스킨 뼈 연결은 _build_spine_ikfk_network에서
                # 받는 로케이터(Prt_loc)를 거쳐 한 번만 한다(예전엔 여기와 그곳 두 군데).







                self._group_spine_copy_bones_with_global_scale(fk_root)
                self._log(tr("빌드: Spine copy bone FK 체인 ({p0}개 조인트)", p0=n_joints))
            else:
                self._log(tr("Spine copy bone: FK 복제본 생성 실패"))
                return
            return  # FK-only: IK 단계 건너뜀

        self._rename_hierarchy(spine_start_name, "ForSpine_spine", "spine_CopyBone_IK_")

        ik_root = "spine_CopyBone_IK__01"
        if not cmds.objExists(ik_root):
            self._log(tr("Spine copy bone: IK 복제본 생성 실패"))
            return
        self._created_nodes.append(ik_root)


        if build_ik and not build_fk:
            self._log(tr("빌드: Spine copy bone IK 체인 ({p0}개 조인트)", p0=n_joints))
            return



        cmds.select(ik_root, replace=True)
        dup_ik_result = cmds.duplicate(rr=True)

        dup_ik_root = None
        if dup_ik_result and cmds.objExists(dup_ik_result[0]):
            dup_ik_root = dup_ik_result[0]
        if not dup_ik_root:
            ik_dup_candidates = cmds.ls("spine_CopyBone_IK__*", type="joint") or []
            for cand in ik_dup_candidates:
                if cand == ik_root:
                    continue
                parent = cmds.listRelatives(cand, parent=True, fullPath=True)
                parent_short = parent[0].split("|")[-1] if parent else ""
                if "spine_CopyBone_IK_" not in parent_short:
                    dup_ik_root = cand
                    break
        if not dup_ik_root:
            self._log(tr("Spine copy bone: IK 복제본에 부모 본 붙이기 실패"))
            return


        fk_root_renamed = self._rename_hierarchy(
            dup_ik_root, "spine_CopyBone_IK_", "spine_CopyBone_Fk_",
        )


        fk_root = "spine_CopyBone_Fk__01"
        if fk_root_renamed != fk_root and cmds.objExists(fk_root_renamed):
            cmds.rename(fk_root_renamed, fk_root)
        if not cmds.objExists(fk_root):
            self._log(tr("Spine copy bone: FK 복제본 배치 실패"))
            return
        self._created_nodes.append(fk_root)
        self._connect_spine_fk_ctrl_constraints(n_joints)






        self._group_spine_copy_bones_with_global_scale(ik_root, fk_root)

        self._log(
            tr("빌드: Spine copy bone ({p0}개 조인트 기준, IK/FK 각 {p1}개)", p0=n_joints, p1=n_joints)
        )

    def _connect_spine_fk_ctrl_constraints(self, n_joints: int) -> None:
        """



        실패하여 건너뜀.
        """
        for i in range(1, n_joints + 1):
            fk_ctrl_name = f"spine_{i:02d}_FK_CTRL"
            fk_bone_name = f"spine_CopyBone_Fk__{i:02d}"
            if cmds.objExists(fk_ctrl_name) and cmds.objExists(fk_bone_name):
                _pc = cmds.parentConstraint(fk_ctrl_name, fk_bone_name, maintainOffset=True)[0]
                self._created_nodes.append(_pc)
            else:
                self._log(
                    tr("Spine copy bone: {p0} 또는 {p1}을 찾지 못해 건너뜀", p0=fk_ctrl_name, p1=fk_bone_name)
                )

    def _build_spine_ik_spline_setup(self, comp) -> None:
        """
        # curve_tr은 클러스터 변형을 적용하기 위한 임시 커브로, 3번



























            10. Spine_IK_GRP? rig_GRP? parent.













        """



        ik_root = "spine_CopyBone_IK__01"
        if not cmds.objExists(ik_root):
            self._log(tr("Spine IK Spline 셈업: spine_CopyBone_IK 체인이 없음"))
            return

        ik_chain = [ik_root]
        cur = ik_root
        while True:
            children = cmds.listRelatives(cur, children=True, type="joint") or []
            if not children:
                break
            cur = children[0]
            ik_chain.append(cur)

        n = len(ik_chain)










        if n < self._MIN_SPINE_JOINTS_FOR_IK_SPLINE:
            self._log(
                tr("Spine IK Spline 셋업: spine 체인 {p0}개 (최소 {p1}개 필요)이라 건너뜀", p0=n, p1=self._MIN_SPINE_JOINTS_FOR_IK_SPLINE)
            )
            return

        ik_first = ik_chain[0]
        ik_last = ik_chain[-1]
        ik_mid = ik_chain[n // 2]








        cv_positions = [cmds.xform(j, q=True, ws=True, t=True) for j in ik_chain]
        curve_tr = cmds.curve(degree=3, point=cv_positions)
        curve_tr = cmds.rename(curve_tr, "Spine_ikHandle_Curve")







        cluster_handles = []
        for i, jnt in enumerate(ik_chain):
            cmds.select(f"{curve_tr}.cv[{i}]", replace=True)
            _, handle = cmds.cluster()
            cmds.matchTransform(handle, jnt)
            cluster_handles.append(handle)



        cmds.select(curve_tr, replace=True)
        dup_result = cmds.duplicate(rr=True)
        dup_curve = dup_result[0] if dup_result else None

        for handle in cluster_handles:
            if cmds.objExists(handle):
                cmds.delete(handle)
        if cmds.objExists(curve_tr):
            cmds.delete(curve_tr)

        if not dup_curve or not cmds.objExists(dup_curve):
            self._log(tr("Spine IK Spline 셈업: 커브 생성 실패"))
            return


        dup_curve = cmds.rename(dup_curve, "Spine_ikHandle_Curve")
        self._created_nodes.append(dup_curve)


        ik_handle_result = cmds.ikHandle(
            solver="ikSplineSolver", createCurve=False, parentCurve=False,
            startJoint=ik_first, endEffector=ik_last, curve=dup_curve,
        )
        ik_handle = ik_handle_result[0] if ik_handle_result else None
        if not ik_handle or not cmds.objExists(ik_handle):
            self._log(tr("Spine IK Spline 셈업: ikHandle 생성 실패"))
            return
        ik_handle = cmds.rename(ik_handle, "Spine_ikHandle")
        self._created_nodes.append(ik_handle)



        cmds.select(clear=True)
        bind_jnts = []
        for i in range(1, 4):
            bj = cmds.joint(position=(0, 0, 0), name=f"spine_BindSkin_IK_{i:02d}")
            cmds.select(clear=True)
            bind_jnts.append(bj)
            self._created_nodes.append(bj)

        cmds.matchTransform(bind_jnts[0], ik_first)
        cmds.matchTransform(bind_jnts[1], ik_mid)
        cmds.matchTransform(bind_jnts[2], ik_last)


        for i, bj in enumerate(bind_jnts, start=1):
            ik_ctrl_name = f"spine_{i:02d}_IK_CTRL"
            if cmds.objExists(ik_ctrl_name):
                _pc = cmds.parentConstraint(ik_ctrl_name, bj, maintainOffset=True)[0]
                self._created_nodes.append(_pc)
            else:
                self._log(
                    tr("Spine IK Spline 셋업: {p0}을 찾지 못해 바인드 조인트 연결 건너뜀", p0=ik_ctrl_name)
                )





        skin_result = cmds.skinCluster(
            bind_jnts[0], bind_jnts[1], bind_jnts[2], dup_curve,
            toSelectedBones=True,
        )
        if skin_result:
            sc_node = cmds.rename(skin_result[0], "spine_IK_SetUp_skinCluster_01")
            self._created_nodes.append(sc_node)

            # bindPose도 이름을 정리한다. "bindPose1"로 고정해서
            # rename하면, 씬에 이미 다른 bindPose1(다른 스킨 작업에서
            # 생긴 것)이 있을 때 엉뚱한 노드를 건드리게 된다 — 그래서
            # 이름으로 찾지 않고, 방금 만든 skinCluster에 실제로
            # 연결된 dagPose(bindPose) 노드를 찾아서 그것만 rename한다.
            _bind_pose_nodes = cmds.listConnections(sc_node, type="dagPose") or []
            if _bind_pose_nodes:
                _bp_node = cmds.rename(
                    _bind_pose_nodes[0], "spine_IK_SetUp_bindPose_01")
                self._created_nodes.append(_bp_node)
            else:
                self._log(
                    tr("Spine IK SetUp: skinCluster에 연결된 bindPose를 "
                    "찾지 못해 이름 변경을 건너뜀")
                )


        bind_grp = cmds.group(*bind_jnts, name="group1")
        bind_grp = cmds.rename(bind_grp, "Spine_BindSkin_offset")
        self._created_nodes.append(bind_grp)


        spine_ik_grp = cmds.group(dup_curve, ik_handle, bind_grp, name="group1")
        spine_ik_grp = cmds.rename(spine_ik_grp, "Spine_IK_GRP")


        if not cmds.objExists("rig_GRP"):
            rig_grp = cmds.group(empty=True, name="rig_GRP")
            cmds.parent(rig_grp, "MainRig_GRP")
            self._created_nodes.append(rig_grp)
        cur_parent = cmds.listRelatives(spine_ik_grp, parent=True, fullPath=True)
        cur_parent_short = cur_parent[0].split("|")[-1] if cur_parent else ""
        if cur_parent_short != "rig_GRP":
            spine_ik_grp = cmds.parent(spine_ik_grp, "rig_GRP")[0]
        self._created_nodes.append(spine_ik_grp)


        cmds.setAttr(f"{spine_ik_grp}.visibility", 0)

        _gs_src = self._resolve_global_scale_source()
        if _gs_src:
            for axis in ("X", "Y", "Z"):
                cmds.connectAttr(f"{_gs_src}.Global_Scale",
                                 f"{bind_grp}.scale{axis}", force=True)
        else:
            self._log(
                tr("Spine IK bind_grp Global_Scale: {p0}_CTRL 찾지 못해 건너뜀", p0=self._resolve_tier_name('tier1'))
            )

        curve_info = cmds.shadingNode("curveInfo", asUtility=True,
                                      name="Spine_ikHandle_CurveInfo_1")
        curve_shape = cmds.listRelatives(dup_curve, shapes=True)[0]
        cmds.connectAttr(f"{curve_shape}.worldSpace[0]",
                         f"{curve_info}.inputCurve", force=True)
        self._created_nodes.append(curve_info)

        rest_arc_length = cmds.getAttr(f"{curve_info}.arcLength")

        stretch_node = cmds.shadingNode("multiplyDivide", asUtility=True,
                                        name="Spine_IK_Stretch_1")
        cmds.connectAttr(f"{curve_info}.arcLength",
                         f"{stretch_node}.input1X", force=True)
        self._created_nodes.append(stretch_node)

        global_scale_node = cmds.shadingNode("multiplyDivide", asUtility=True,
                                             name="Spine_GlobalScale_1")
        cmds.setAttr(f"{global_scale_node}.input1X", rest_arc_length)
        _gs_src = self._resolve_global_scale_source()
        if _gs_src:
            cmds.connectAttr(f"{_gs_src}.Global_Scale",
                             f"{global_scale_node}.input2X", force=True)
        else:
            self._log(
                tr("Spine_GlobalScale_1 input2X: {p0}_CTRL 찾지 못해 건너뜀", p0=self._resolve_tier_name('tier1'))
            )
            cmds.setAttr(f"{global_scale_node}.input2X", 1.0)
        self._created_nodes.append(global_scale_node)

        cmds.connectAttr(f"{global_scale_node}.outputX",
                         f"{stretch_node}.input2X", force=True)
        cmds.setAttr(f"{stretch_node}.operation", 2)  # divide

        squash_node = cmds.shadingNode("multiplyDivide", asUtility=True,
                                       name="Spine_IK_Squash_1")
        cmds.connectAttr(f"{stretch_node}.outputX",
                         f"{squash_node}.input1X", force=True)
        cmds.setAttr(f"{squash_node}.operation", 3)  # power
        cmds.setAttr(f"{squash_node}.input2X", -1)
        self._created_nodes.append(squash_node)






        first_ik_bone = ik_chain[0]
        cmds.connectAttr(f"{stretch_node}.outputX",
                         f"{first_ik_bone}.scaleX", force=True)
        cmds.connectAttr(f"{squash_node}.outputX",
                         f"{first_ik_bone}.scaleY", force=True)
        cmds.connectAttr(f"{squash_node}.outputX",
                         f"{first_ik_bone}.scaleZ", force=True)

        for i in range(1, n):
            prev_bone = ik_chain[i - 1]
            cur_bone = ik_chain[i]
            cmds.connectAttr(f"{prev_bone}.scaleX", f"{cur_bone}.scaleX", force=True)
            cmds.connectAttr(f"{prev_bone}.scaleY", f"{cur_bone}.scaleY", force=True)
            cmds.connectAttr(f"{prev_bone}.scaleZ", f"{cur_bone}.scaleZ", force=True)

        self._log(tr("빌드: Spine IK Spline 셈업 ({p0}개 조인트 기준)", p0=n))

    def _build_spine_fk(self, comp, shapes):
        """Spine FK ctrl 생성. per-joint 셰이프 지원. Y/Z업벡터 Rz+90 처리."""
        joints = comp.joints
        color = _SIDE_COLORS["C"]
        world_aligned = self._get_orient_mode("spine") == "World Origin 정렬"

        # Spine 카테고리 개별 지정/전체 수동 지정/(추후)관절별 독립
        # 감지/브로드캐스트 4단계 우선순위로 축 키를 정한다. spine_01뿐 아니라 spine_02~N 전체(FK/IK 공용
        # 그룹)가 이 값을 공유한다.
        _spine_axis_key_for_cat = self._resolve_axis_key_for_category(
            "Spine", anchor_joint=joints[0])

        spine_grp = cmds.group(empty=True, name="spine_FK_CTRL_GRP")
        cmds.parent(spine_grp, "spine_GRP")
        self._created_nodes.append(spine_grp)
        self._connect_global_scale_to_group(spine_grp)

        prev_ctrl = None
        first_top_off = None
        last_ctrl = None
        for i, jnt in enumerate(joints):
            short = jnt.split("|")[-1]
            pos = cmds.xform(jnt, q=True, ws=True, t=True)
            rot = cmds.xform(jnt, q=True, ws=True, ro=True)

            sz = 1.0
            shape_key = "spine_fk"
            shape_sel = shapes.get("spine_fk", None)




            if (shape_sel is not None
                    and hasattr(shape_sel, "is_per_spine")
                    and shape_sel.is_per_spine()):
                _per_sel = shapes.get(f"spine_fk_{short}")
                if _per_sel is not None:
                    _per_name = _per_sel.get_shape()
                    if _per_name:
                        shape_sel = _per_sel

            shape_name = shape_sel.get_shape() if shape_sel else "circle"
            shape_axis = "y" if world_aligned else "x"




            ctrl = ControlCurveFactory.create(
                shape_name, f"{short}_FK_CTRL", size=sz, color=color, axis=shape_axis,
            )
            self._apply_color(ctrl, shape_key, color)

            _PRESET_NAMES_SPINE = {"circle", "square", "cube", "sphere",
                                   "arrow", "cross", "diamond"}
            if shape_name in _PRESET_NAMES_SPINE:
                s = self._CTRL_SCALE_X["spine"] * self._char_length
                cmds.setAttr(f"{ctrl}.scale", s, s, s, type="double3")
                cmds.select(ctrl)

                cmds.makeIdentity(ctrl, apply=True, translate=False,
                                  rotate=False, scale=True, normal=False)

            self._log(
                tr("Spine FK({p0}) 분기 진단: shape='{p1}' ({p2}), 정렬={p3}", p0=ctrl, p1=shape_name, p2=tr('사전등록') if shape_name in _PRESET_NAMES_SPINE else tr('사용자지정'), p3=tr('World Origin 정렬' if world_aligned else '뼈 방향 배치')),
            )

            if world_aligned:
                # World Origin 정렬: 프리셋/커스텀 무관하게 순수 월드
                # 정렬(회전 개입 없음).
                top_off = self._create_offset_hierarchy(
                    ctrl, pos, [0, 0, 0], self._cur_offset
                )
            elif shape_name not in _PRESET_NAMES_SPINE:
                # 뼈 방향 배치 + 사용자 지정: 축(기즈모)만 조인트 방향 + vector,
                # 모양은 그린 그대로(_attach_custom_as_drawn). rot1~5·보정 표는 쓰지 않는다.
                top_off = self._create_spine_head_hierarchy(
                    ctrl, pos, rot, self._cur_offset, world_null=True,
                )
            else:
                # 뼈 방향 배치 + 사전등록: 기존 축 테이블(rot1~rot5,
                # extra_ops) 그대로 사용.
                top_off = self._create_spine_head_hierarchy(
                    ctrl, pos, rot, self._cur_offset,
                    target_rot=self._get_ctrl_target_rot(_spine_axis_key_for_cat),
                )

                _rot2 = self._get_ctrl_target_rot2(_spine_axis_key_for_cat)
                if _rot2:
                    cmds.setAttr(f"{ctrl}.rotate",
                                 _rot2[0], _rot2[1], _rot2[2], type="double3")
                    cmds.select(ctrl)

                    cmds.makeIdentity(ctrl, apply=True, translate=False,
                                      rotate=True, scale=False, normal=False)

                _rot3 = self._get_ctrl_target_rot3(_spine_axis_key_for_cat)
                if _rot3:
                    cmds.setAttr(f"{ctrl}.rotate",
                                 _rot3[0], _rot3[1], _rot3[2], type="double3")
                    cmds.select(ctrl)

                    cmds.makeIdentity(ctrl, apply=True, translate=False,
                                      rotate=True, scale=False, normal=False)

                _rot4 = self._get_ctrl_target_rot4(_spine_axis_key_for_cat)
                if _rot4:
                    cmds.setAttr(f"{ctrl}.rotate",
                                 _rot4[0], _rot4[1], _rot4[2], type="double3")
                    cmds.select(ctrl)

                    cmds.makeIdentity(ctrl, apply=True, translate=False,
                                      rotate=True, scale=False, normal=False)

                _rot5 = self._get_ctrl_target_rot5(_spine_axis_key_for_cat)
                if _rot5:
                    cmds.setAttr(f"{ctrl}.rotate",
                                 _rot5[0], _rot5[1], _rot5[2], type="double3")
                    cmds.select(ctrl)

                    cmds.makeIdentity(ctrl, apply=True, translate=False,
                                      rotate=True, scale=False, normal=False)

                # extra_ops의 (rot, for_preset, for_custom) 중 for_preset=True
                # 항목만 실제로 쓰인다 — for_custom=True 항목은 사용자
                # 지정이 이제 순수 World Null로 넘어가면서 더는 참조되지
                # 않는, 개발 과정에서 쌓았던 데이터다(테이블 자체는 그대로 둠).
                _x_ctrl_ops = self._get_x_up_ctrl_extra_ops(_spine_axis_key_for_cat)
                if _x_ctrl_ops:
                    for _xc_rot, _xc_fp, _xc_fc in _x_ctrl_ops:
                        if _xc_fp:
                            cmds.setAttr(f"{ctrl}.rotate",
                                         _xc_rot[0], _xc_rot[1], _xc_rot[2],
                                         type="double3")
                            cmds.select(ctrl)

                            cmds.makeIdentity(ctrl, apply=True, translate=False,
                                              rotate=True, scale=False, normal=False)

            if first_top_off is None:
                first_top_off = top_off





            cmds.parent(top_off, spine_grp)
            if prev_ctrl:
                _pc = cmds.parentConstraint(prev_ctrl, top_off, maintainOffset=True)[0]
                self._created_nodes.append(_pc)
            prev_ctrl = ctrl
            last_ctrl = ctrl
            self._created_nodes.append(ctrl)



        # Spine FK의 부모 — _resolve_spine_parent_driver()로 통합
        # (COG 있으면 COG, 없으면 Pelvis로 자동 대체. IK 쪽도 동일한
        # 메서드를 쓴다).
        _fk_chain_driver = self._resolve_spine_parent_driver()
        if first_top_off is not None and _fk_chain_driver:
            _pc = cmds.parentConstraint(_fk_chain_driver, first_top_off, mo=True)[0]
            self._created_nodes.append(_pc)






        self._spine_last_ctrl = last_ctrl

        self._log(tr("빌드: spine FK ({p0}개 조인트)", p0=len(joints)))

    def _build_spine_ik(self, comp, shapes):
        """



            spine_IK_Ctrl_GRP

              ?     ? spine_01_IK_offset_01 ? spine_01_IK_CTRL











        """
        joints = comp.joints
        color = _SIDE_COLORS["C"]

        # Spine 카테고리 축 키 — _build_spine_fk와 동일한 4단계
        # 우선순위.
        _spine_axis_key_for_cat = self._resolve_axis_key_for_category(
            "Spine", anchor_joint=joints[0])







        if len(joints) < self._MIN_SPINE_JOINTS_FOR_IK_SPLINE:
            self._log(
                tr("Spine IK: spine 체인 {p0}개 (최소 {p1}개 필요)이라 IK 컨트롤 빌드 건너뜀 - FK만 빌드합니다.", p0=len(joints), p1=self._MIN_SPINE_JOINTS_FOR_IK_SPLINE)
            )
            self._spine_ik_ctrls = []
            return

        world_aligned = self._get_orient_mode("spine") == "World Origin 정렬"

        ik_grp = cmds.group(empty=True, name="spine_IK_Ctrl_GRP")
        cmds.parent(ik_grp, "spine_GRP")
        self._created_nodes.append(ik_grp)
        self._connect_global_scale_to_group(ik_grp)



        idx_list = [0, len(joints) // 2, len(joints) - 1]
        _ik_base_sel = shapes.get("spine_ik", None)
        _ik_is_per = (hasattr(_ik_base_sel, "is_per_component")
                      and _ik_base_sel.is_per_component())
        # 개별 지정 켜짐 여부에 따라 다른 메서드를 쓴다 — 켜져 있으면
        # get_preset_shape()(items[0] 특별 취급 없는 순수 사전등록
        # 값)로 폴백해야, spine_ik_01에만 개별 지정을 넣었을 때
        # 02/03이 그 값을 그대로 받아버리는 오염 버그가 안 생긴다
        # (Arm/Leg IK와 동일한 원리 — 실제로 발견된 문제).
        # 꺼져 있으면(단일 preset/custom 모드) 기존 get_shape() 그대로.
        _ik_base_shape_raw = (
            _ik_base_sel.get_preset_shape() if (_ik_base_sel and _ik_is_per)
            else (_ik_base_sel.get_shape() if _ik_base_sel else None)
        )
        _ik_base_shape = _ik_base_shape_raw or "circle"
        _PRESET_NAMES_IK = {"circle", "square", "diamond"}

        ik_ctrls = []
        for n, idx in enumerate(idx_list, start=1):
            jnt = joints[idx]
            pos = cmds.xform(jnt, q=True, ws=True, t=True)
            rot = cmds.xform(jnt, q=True, ws=True, ro=True)


            if _ik_is_per:
                _ik_per_sel = shapes.get(f"spine_ik_{n:02d}")
                _per_ik_name = (_ik_per_sel.get_shape()
                                if _ik_per_sel is not None else None)
                ik_shape = _per_ik_name if _per_ik_name else _ik_base_shape
            else:
                ik_shape = _ik_base_shape
            shape_name = ik_shape or "circle"

            ctrl_base = f"spine_{n:02d}_IK"
            shape_axis = "y" if world_aligned else "x"
            ctrl = ControlCurveFactory.create(
                shape_name, f"{ctrl_base}_CTRL", size=1.0, color=color, axis=shape_axis,
            )
            self._apply_color(ctrl, "spine_ik", color)

            if shape_name in _PRESET_NAMES_IK:
                s = self._CTRL_SCALE_X["spine"] * self._char_length
                cmds.setAttr(f"{ctrl}.scale", s, s, s, type="double3")
                cmds.select(ctrl)

                cmds.makeIdentity(ctrl, apply=True, translate=False,
                                  rotate=False, scale=True, normal=False)

            self._log(
                tr("Spine IK({p0}) 분기 진단: shape='{p1}' ({p2}), 정렬={p3}", p0=ctrl, p1=shape_name, p2=tr('사전등록') if shape_name in _PRESET_NAMES_IK else tr('사용자지정'), p3=tr('World Origin 정렬' if world_aligned else '뼈 방향 배치')),
            )

            if world_aligned:
                # World Origin 정렬: 프리셋/커스텀 무관하게 순수 월드
                # 정렬(회전 개입 없음).
                top_off = self._create_offset_hierarchy(
                    ctrl, pos, [0, 0, 0], self._cur_offset
                )
            elif shape_name not in _PRESET_NAMES_IK:
                # 뼈 방향 배치 + 사용자 지정: Spine FK와 같음 — 축만 뼈, 모양은 그린 그대로.
                # (아래 4·5단계 IK 1/3번 회전은 사용자 지정에서 서로 상쇄된다: −180/+180, −90/+90)
                top_off = self._create_spine_ik_hierarchy(
                    ctrl, ctrl_base, pos, rot, world_null=True,
                )
            else:
                # 사전등록 + "뼈 방향 배치": 기존 축 테이블 그대로 사용.
                top_off = self._create_spine_ik_hierarchy(
                    ctrl, ctrl_base, pos, rot,
                    target_rot=self._get_ctrl_target_rot(_spine_axis_key_for_cat),
                )

                _rot2 = self._get_ctrl_target_rot2(_spine_axis_key_for_cat)
                if _rot2:
                    cmds.setAttr(f"{ctrl}.rotate",
                                 _rot2[0], _rot2[1], _rot2[2], type="double3")
                    cmds.select(ctrl)

                    cmds.makeIdentity(ctrl, apply=True, translate=False,
                                      rotate=True, scale=False, normal=False)

                _rot3 = self._get_ctrl_target_rot3(_spine_axis_key_for_cat)
                if _rot3:
                    cmds.setAttr(f"{ctrl}.rotate",
                                 _rot3[0], _rot3[1], _rot3[2], type="double3")
                    cmds.select(ctrl)

                    cmds.makeIdentity(ctrl, apply=True, translate=False,
                                      rotate=True, scale=False, normal=False)

                _rot4 = self._get_ctrl_target_rot4(_spine_axis_key_for_cat)
                if _rot4:
                    cmds.setAttr(f"{ctrl}.rotate",
                                 _rot4[0], _rot4[1], _rot4[2], type="double3")
                    cmds.select(ctrl)

                    cmds.makeIdentity(ctrl, apply=True, translate=False,
                                      rotate=True, scale=False, normal=False)

                _rot5 = self._get_ctrl_target_rot5(_spine_axis_key_for_cat)
                if _rot5:
                    cmds.setAttr(f"{ctrl}.rotate",
                                 _rot5[0], _rot5[1], _rot5[2], type="double3")
                    cmds.select(ctrl)

                    cmds.makeIdentity(ctrl, apply=True, translate=False,
                                      rotate=True, scale=False, normal=False)

                # extra_ops의 for_custom=True 항목은 사용자 지정이 이제
                # 순수 World Null로 넘어가면서 더는 참조되지 않는, 개발
                # 과정에서 쌓았던 데이터다(테이블 자체는 그대로 둠).
                _x_ctrl_ops = self._get_x_up_ctrl_extra_ops(_spine_axis_key_for_cat)
                if _x_ctrl_ops:
                    for _xc_rot, _xc_fp, _xc_fc in _x_ctrl_ops:
                        if _xc_fp:
                            cmds.setAttr(f"{ctrl}.rotate",
                                         _xc_rot[0], _xc_rot[1], _xc_rot[2],
                                         type="double3")
                            cmds.select(ctrl)

                            cmds.makeIdentity(ctrl, apply=True, translate=False,
                                              rotate=True, scale=False, normal=False)

            if shape_name in _PRESET_NAMES_IK:
                self._apply_spine_ik_cv_shape(ctrl, n)

            cmds.parent(top_off, ik_grp)
            self._created_nodes.append(ctrl)
            ik_ctrls.append(ctrl)


        self._spine_ik_ctrls = ik_ctrls



        # 애니메이션용 계보(COG 있음)면 COG가 spine의 부모, 바이패드
        # 계보(COG 없음)면 Pelvis가 그 역할을 대신한다 — Skeleton
        # Analyzer의 "COG 없으면 Pelvis가 그 자리를 대신한다" 원칙과
        # 동일하게, 여기서도 COG가 없으면 Pelvis로 자동 대체한다.
        # Spine IK의 부모 — _resolve_spine_parent_driver()로 통합
        # (COG 있으면 COG, 없으면 Pelvis로 자동 대체. FK 쪽도 동일한
        # 메서드를 쓴다).
        _ik_pc_driver = self._resolve_spine_parent_driver()
        if _ik_pc_driver:
            for _n in range(1, len(ik_ctrls) + 1):
                _off_local = f"spine_{_n:02d}_IK_offset_local"
                if cmds.objExists(_off_local):
                    _pc = cmds.parentConstraint(_ik_pc_driver, _off_local, maintainOffset=True)[0]
                    self._created_nodes.append(_pc)
                else:
                    self._log(tr("Spine IK parentConstraint: {p0}을 찾지 못해 건너뜀", p0=_off_local))
        else:
            self._log(tr("Spine IK parentConstraint: COG_sub/COG/Pelvis_sub/Pelvis 모두 찾지 못해 건너뜀"))

        _PRESET_NAMES_IK = {"circle", "square", "diamond"}
        for _n in (1, 3):
            if _n > len(ik_ctrls):
                continue
            _ik_ctrl = ik_ctrls[_n - 1]
            if not cmds.objExists(_ik_ctrl):
                continue
            _ik_shape_now = None
            _ik_per_sel_now = shapes.get(f"spine_ik_{_n:02d}")
            if _ik_per_sel_now is not None:
                _ik_shape_now = _ik_per_sel_now.get_shape()
            if not _ik_shape_now:
                _ik_base_sel_now = shapes.get("spine_ik")
                _ik_shape_now = (_ik_base_sel_now.get_shape()
                                 if _ik_base_sel_now is not None else None)
            if _ik_shape_now not in _PRESET_NAMES_IK:
                continue

            # 1. 센터 피벗
            cmds.xform(_ik_ctrl, centerPivots=True)
            # 2. 해당 offset에 matchTransform
            _ik_offset = cmds.listRelatives(_ik_ctrl, parent=True)[0]
            cmds.matchTransform(_ik_ctrl, _ik_offset)
            # 3. 프리즈
            cmds.select(_ik_ctrl)
            cmds.makeIdentity(_ik_ctrl, apply=True, translate=True,
                              rotate=True, scale=False, normal=False)

        # 4. 센터 피벗/matchTransform/프리즈 이후 실행되는 회전 오프셋
        # 분기. 뼈 방향 배치는 X업(+Z/-Z secondary)만 보정이 필요하고,
        # 월드 오리진은 12개 축 조합 전부 동일하게 보정이 필요하다.
        _SPINE_IK_ROT_FIX_BONE = {("+X", "+Z"), ("+X", "-Z")}
        _spine_ik_axis_key = _spine_axis_key_for_cat
        _spine_ik_needs_fix = (
            world_aligned or _spine_ik_axis_key in _SPINE_IK_ROT_FIX_BONE
        )
        if _spine_ik_needs_fix:
            if len(ik_ctrls) >= 1 and cmds.objExists(ik_ctrls[0]):
                cmds.setAttr(f"{ik_ctrls[0]}.rotateX", -180)
                cmds.select(ik_ctrls[0])
                cmds.makeIdentity(ik_ctrls[0], apply=True, translate=False,
                                  rotate=True, scale=False, normal=False)
            if len(ik_ctrls) >= 3 and cmds.objExists(ik_ctrls[2]):
                cmds.setAttr(f"{ik_ctrls[2]}.rotateY", -90)
                cmds.select(ik_ctrls[2])
                cmds.makeIdentity(ik_ctrls[2], apply=True, translate=False,
                                  rotate=True, scale=False, normal=False)

        # 5. 사용자 지정 IK 컨트롤러 1번/3번 전용 추가 회전 오프셋.
        # X업 +Z/-Z 두 조합은 뼈 방향 배치·World Origin 정렬 둘 다에서
        # 필요하고, 나머지 10개 조합은 World Origin 정렬에서만
        # 필요하다(뼈 방향 배치는 그 10개에서 정상, 수정 사항 없음).
        # World Origin 커스텀은 애초에 회전 개입이 없는 순수 offset
        # 계층이라(ctrl.rotate가 0에서 시작) 절대값으로 대입한다.
        _SPINE_IK_CUSTOM_ROT_FIX_BOTH_MODES = {("+X", "+Z"), ("+X", "-Z")}
        _SPINE_IK_CUSTOM_ROT_FIX_WORLD_ONLY = {
            ("+X", "-Y"), ("+X", "+Y"),
            ("+Y", "+Z"), ("+Y", "-Z"), ("+Y", "+X"), ("+Y", "-X"),
            ("+Z", "+Y"), ("+Z", "-Y"), ("+Z", "+X"), ("+Z", "-X"),
        }
        _needs_spine_ik_custom_fix = (
            _spine_ik_axis_key in _SPINE_IK_CUSTOM_ROT_FIX_BOTH_MODES
            or (world_aligned
                and _spine_ik_axis_key in _SPINE_IK_CUSTOM_ROT_FIX_WORLD_ONLY)
        )
        if _needs_spine_ik_custom_fix:
            _PRESET_NAMES_IK_5 = {"circle", "square", "diamond"}

            def _spine_ik_resolve_shape(_key):
                _per_sel = shapes.get(_key)
                _val = _per_sel.get_shape() if _per_sel is not None else None
                if not _val:
                    _base_sel = shapes.get("spine_ik")
                    _val = _base_sel.get_shape() if _base_sel is not None else None
                return _val

            if len(ik_ctrls) >= 1 and cmds.objExists(ik_ctrls[0]):
                _c1_shape = _spine_ik_resolve_shape("spine_ik_01")
                if _c1_shape and _c1_shape not in _PRESET_NAMES_IK_5:
                    cmds.setAttr(f"{ik_ctrls[0]}.rotateX", 180)
                    cmds.select(ik_ctrls[0])
                    cmds.makeIdentity(ik_ctrls[0], apply=True, translate=False,
                                      rotate=True, scale=False, normal=False)
            if len(ik_ctrls) >= 3 and cmds.objExists(ik_ctrls[2]):
                _c3_shape = _spine_ik_resolve_shape("spine_ik_03")
                if _c3_shape and _c3_shape not in _PRESET_NAMES_IK_5:
                    cmds.setAttr(f"{ik_ctrls[2]}.rotateY", 90)
                    cmds.select(ik_ctrls[2])
                    cmds.makeIdentity(ik_ctrls[2], apply=True, translate=False,
                                      rotate=True, scale=False, normal=False)

        self._log(tr("빌드: spine IK ({p0}개 컨트롤)", p0=len(ik_ctrls)))

    def _apply_spine_ik_cv_shape(self, ctrl: str, n: int) -> None:
        """













                # X 업벡터 외 컨트롤러 shape별 추가 프리즈








        """
        def world_pos(ctrl_name: str) -> tuple:
            """ctrl 이름을 받아 월드 위치 (x, y, z) 튜플을 반환."""
            return tuple(cmds.xform(ctrl_name, q=True, ws=True, t=True))

        if n == 1:
            cvs = [f"{ctrl}.cv[0]", f"{ctrl}.cv[2]", f"{ctrl}.cv[3]",
                   f"{ctrl}.cv[7]", f"{ctrl}.cv[6]", f"{ctrl}.cv[4]"]
            cmds.move(0, 3.249969, 0, *cvs, relative=True, objectSpace=True,
                      worldSpaceDistance=True)
            cvs = [f"{ctrl}.cv[7]", f"{ctrl}.cv[3]"]
            cmds.move(0, 2.435777, 0, *cvs, relative=True, objectSpace=True,
                      worldSpaceDistance=True)

        elif n == 3:
            cvs = [f"{ctrl}.cv[4]", f"{ctrl}.cv[6]", f"{ctrl}.cv[7]",
                   f"{ctrl}.cv[3]", f"{ctrl}.cv[0]", f"{ctrl}.cv[2]"]
            cmds.move(0, -4.919067, 0, *cvs, relative=True, objectSpace=True,
                      worldSpaceDistance=True)
            cvs = [f"{ctrl}.cv[7]", f"{ctrl}.cv[3]"]
            cmds.move(0, -7.606935, 0, *cvs, relative=True, objectSpace=True,
                      worldSpaceDistance=True)






            piv = world_pos(ctrl)
            all_cvs = f"{ctrl}.cv[0:7]"
            cmds.scale(1, 1.594921, 1, all_cvs, relative=True, pivot=piv)
            cmds.move(0, 8.590332, 0, all_cvs, relative=True, objectSpace=True,
                      worldSpaceDistance=True)
            cmds.scale(1, 1, 1.152305, all_cvs, relative=True, pivot=piv)
            cmds.move(0, 0, -2.859286, all_cvs, relative=True, objectSpace=True,
                      worldSpaceDistance=True)

            ctrl1 = ctrl.replace("spine_03_IK_CTRL", "spine_01_IK_CTRL")
            piv1 = world_pos(ctrl1)
            cvs1 = f"{ctrl1}.cv[0:7]"
            cmds.scale(1, 1, 0.877933, cvs1, relative=True, pivot=piv1)
            cmds.scale(1, 1.855479, 1, cvs1, relative=True, pivot=piv1)
            cmds.scale(1, 1, 1.14763, cvs1, relative=True, pivot=piv1)
            cmds.scale(1.289384, 1, 1, cvs1, relative=True, pivot=piv1)
            cmds.scale(1, 1.732653, 1, cvs1, relative=True, pivot=piv1)

            cvs = [f"{ctrl}.cv[7]", f"{ctrl}.cv[6]", f"{ctrl}.cv[0]",
                   f"{ctrl}.cv[1]", f"{ctrl}.cv[5]", f"{ctrl}.cv[2]",
                   f"{ctrl}.cv[4]", f"{ctrl}.cv[3]"]
            cmds.scale(1.123074, 1, 1, *cvs, relative=True, pivot=piv)
            cmds.scale(1, 1.19335, 1, *cvs, relative=True, pivot=piv)
            cmds.move(0, 7.250345, 0, *cvs, relative=True, objectSpace=True,
                      worldSpaceDistance=True)
            cmds.scale(1, 1.167649, 1, *cvs, relative=True, pivot=piv)
            cmds.scale(1.135518, 1, 1, *cvs, relative=True, pivot=piv)
            cmds.move(0, -2.604301, 0, *cvs, relative=True, objectSpace=True,
                      worldSpaceDistance=True)

            all_cvs = f"{ctrl}.cv[0:7]"
            cmds.move(0, -9.880976, 0, all_cvs, relative=True, objectSpace=True,
                      worldSpaceDistance=True)




            cvs1_all = f"{ctrl1}.cv[0:7]"
            cmds.move(0, -12.474061, 0, cvs1_all, relative=True, objectSpace=True,
                      worldSpaceDistance=True)
            cmds.move(0, 10.231857, 0, all_cvs, relative=True, objectSpace=True,
                      worldSpaceDistance=True)

        elif n == 2:
            piv = world_pos(ctrl)
            all_cvs = f"{ctrl}.cv[0:7]"
            cmds.scale(1.199856, 1.199856, 1.199856, all_cvs, relative=True,
                       pivot=piv)

    def _build_spine_channel_lock(self) -> None:
        """Spine/Neck/Head/Eye/Pelvis 컨트롤러들의 TRSV 채널을
        규칙에 따라 잠근다. Arm/Leg의 채널 잠금 함수와 동일한
        원칙 — spine_Set_CTRL의 커스텀 어트리뷰트는 절대 건드리지
        않는다. Spine은 좌우 구분이 없어 side 매개변수 없이 한 번만
        실행된다."""
        if not getattr(self, "_ctrl_lock_enabled", True):
            return

        _xyz = ("X", "Y", "Z")

        def _lock_channels(node, channels):
            if not cmds.objExists(node):
                return
            for ch in channels:
                attr = f"{node}.{ch}"
                if not cmds.objExists(attr):
                    continue
                try:
                    if cmds.getAttr(attr, lock=True):
                        continue
                    cmds.setAttr(attr, keyable=False, channelBox=True)
                    cmds.setAttr(attr, lock=True, keyable=False, channelBox=False)
                except Exception:
                    pass

        # Spine/Head 컴포넌트에서 실제 관절 이름을 뽑는다(하드코딩
        # 대신 실제 씬 이름 그대로). Head
        # 컴포넌트의 마지막 관절이 head, 그 앞이 전부 neck.
        _spine_joints = []
        _head_joints = []
        for _comp in getattr(self, "_all_components", []) or []:
            if _comp.comp_type == "spine" and _comp.joints:
                _spine_joints = [
                    j.split("|")[-1] for j in _comp.joints]
            elif _comp.comp_type == "head" and _comp.joints:
                _head_joints = [
                    j.split("|")[-1] for j in _comp.joints]

        _spine_fk_ctrls = [f"{j}_FK_CTRL" for j in _spine_joints]
        _neck_ctrls = [f"{j}_CTRL" for j in _head_joints[:-1]]
        _head_ctrl = f"{_head_joints[-1]}_CTRL" if _head_joints else "head_CTRL"

        # v 잠금 — 항상 적용(기본). "pelvis_CTRL"(소문자) 하드코딩은
        # 실제 컨트롤러 이름이 "Pelvis_CTRL"(대문자)이라 cmds.
        # objExists가 항상 False라 조용히 스킵되던 버그였다(이 실제로 발견) — _build_root가 저장해둔 실제 이름
        # (self._pelvis_ctrl_name)을 그대로 재사용한다.
        for _c in _spine_fk_ctrls:
            _lock_channels(_c, ["v"])
        if self._pelvis_ctrl_name:
            _lock_channels(self._pelvis_ctrl_name, ["v"])
        _lock_channels(_head_ctrl, ["v"])
        for _c in _neck_ctrls:
            _lock_channels(_c, ["v"])
        for _c in ("Eye_all_CTRL", "Eye_l_CTRL", "Eye_r_CTRL"):
            _lock_channels(_c, ["v"])

        # spine_Set_CTRL — 기본 TRSV 전부(커스텀 어트리뷰트는 절대
        # 안 건드림).
        _lock_channels(
            "spine_Set_CTRL",
            [f"t{a.lower()}" for a in _xyz]
            + [f"r{a.lower()}" for a in _xyz]
            + [f"s{a.lower()}" for a in _xyz] + ["v"])

        # spine_XX_IK_CTRL — 스케일+v(회전은 자유). 이미 저장된
        # self._spine_ik_ctrls를 그대로 재사용 — 개수와 무관하게
        # 실제 감지된 전부를 커버.
        for _c in getattr(self, "_spine_ik_ctrls", []) or []:
            _lock_channels(_c, [f"s{a.lower()}" for a in _xyz] + ["v"])

        # 아래 4개는 선택 옵션(기본값 On) — 각각
        # 독립 토글로 스케일만 잠근다.
        if getattr(self, "_pelvis_scale_lock_enabled", True) and self._pelvis_ctrl_name:
            _lock_channels(self._pelvis_ctrl_name, [f"s{a.lower()}" for a in _xyz])

        if getattr(self, "_spinefk_scale_lock_enabled", True):
            for _c in _spine_fk_ctrls:
                _lock_channels(_c, [f"s{a.lower()}" for a in _xyz])

        if getattr(self, "_neck_scale_lock_enabled", True):
            for _c in _neck_ctrls:
                _lock_channels(_c, [f"s{a.lower()}" for a in _xyz])

        if getattr(self, "_head_scale_lock_enabled", True):
            _lock_channels(_head_ctrl, [f"s{a.lower()}" for a in _xyz])

        self._log(tr("빌드: Spine 계열 컨트롤 채널 잠금"))

    def _attach_custom_as_drawn(self, ctrl: str, parent_node: str) -> None:
        """뼈 방향 배치 + 사용자 지정: 축만 뼈(parent_node = 조인트 방향 + vector 프레임), 모양은 그린 그대로.
        ctrl은 ControlCurveFactory가 월드 원점에 그린 방향 그대로 만든 상태다. parent는 월드 자리를 유지하므로
        로컬 회전 = 부모 회전의 역 — 위치만 0으로 옮기고 그 역회전을 CV에 굽는다(ctrl 회전 0, 화면 모양 그대로).
        예전에는 rotate를 0으로 덮은 뒤 얼려 셰이프가 조인트 방향만큼 더 돌았고, 이를 _BONE_DIR_CUSTOM_ROT_TABLE
        (rx만·15° 조건)로 일부만 되돌렸다. Blender판도 같은 방식(위젯 = 그린 월드 모양)으로 맞출 예정."""
        cmds.parent(ctrl, parent_node)
        cmds.setAttr(f"{ctrl}.translate", 0, 0, 0, type="double3")
        cmds.select(ctrl)
        cmds.makeIdentity(ctrl, apply=True, translate=True,
                          rotate=True, scale=True, normal=False)

    def _create_spine_ik_hierarchy(
        self, ctrl: str, ctrl_base: str, pos: list, rot: list,
        target_rx: float = 90.0,
        target_rot: Optional[tuple] = None,
        world_null: bool = False,
    ) -> str:
        """world_null=True면 vector(축 보정)는 그대로 적용하고, 그 위에
        얹는 rot1~5(애니메이터 편의용 셰이프 정렬)는 생략한 채 ctrl을
        곧바로 identity(회전 0)로 얼린다 — 사용자 지정 커브에 쓴다."""
        vx, vy, vz = self._vector_offset

        if target_rot is None:
            target_rot = (target_rx, 0.0, 0.0)

        offset_local = cmds.group(empty=True, name=f"{ctrl_base}_offset_local")
        cmds.xform(offset_local, ws=True, t=pos, ro=rot)
        self._created_nodes.append(offset_local)

        vector = cmds.group(empty=True, name=f"{ctrl_base}_vector")
        cmds.parent(vector, offset_local)
        cmds.setAttr(f"{vector}.translate", 0, 0, 0, type="double3")
        cmds.setAttr(f"{vector}.rotate", vx, vy, vz, type="double3")
        self._created_nodes.append(vector)

        offset_01 = cmds.group(empty=True, name=f"{ctrl_base}_offset_01")
        cmds.parent(offset_01, vector)
        cmds.setAttr(f"{offset_01}.translate", 0, 0, 0, type="double3")
        cmds.setAttr(f"{offset_01}.rotate", 0, 0, 0, type="double3")
        self._created_nodes.append(offset_01)

        if world_null:
            self._attach_custom_as_drawn(ctrl, offset_01)
            return offset_local

        temp = cmds.group(empty=True, name=f"{ctrl_base}_temp_calc")
        cmds.parent(temp, offset_local)
        cmds.setAttr(f"{temp}.translate", 0, 0, 0, type="double3")
        cmds.setAttr(f"{temp}.rotate",
                     target_rot[0], target_rot[1], target_rot[2], type="double3")

        cmds.parent(temp, vector)
        calc_rot = cmds.getAttr(f"{temp}.rotate")[0]
        cmds.delete(temp)

        cmds.parent(ctrl, offset_01)
        cmds.setAttr(f"{ctrl}.translate", 0, 0, 0, type="double3")
        cmds.setAttr(f"{ctrl}.rotate", calc_rot[0], calc_rot[1], calc_rot[2], type="double3")
        cmds.select(ctrl)

        cmds.makeIdentity(ctrl, apply=True, translate=True,
                          rotate=True, scale=False, normal=False)

        return offset_local

    def _create_spine_head_hierarchy(
        self, ctrl: str, pos: list, rot: list, offset_count: int,
        target_rx: float = 90.0,
        target_rot: Optional[tuple] = None,
        world_null: bool = False,
    ) -> str:
        """world_null=True면 vector(축 보정)는 그대로 적용하고, 그 위에
        얹는 rot1~5(애니메이터 편의용 셰이프 정렬)는 생략한 채 ctrl을
        곧바로 identity(회전 0)로 얼린다 — 사용자 지정 커브에 쓴다."""
        ctrl_base = ctrl.replace("_CTRL", "").replace("_ctrl", "")
        vx, vy, vz = self._vector_offset

        if target_rot is None:
            target_rot = (target_rx, 0.0, 0.0)

        offset_local = cmds.group(empty=True, name=f"{ctrl_base}_offset_local")
        cmds.xform(offset_local, ws=True, t=pos, ro=rot)
        self._created_nodes.append(offset_local)

        vector = cmds.group(empty=True, name=f"{ctrl_base}_vector")
        cmds.parent(vector, offset_local)
        cmds.setAttr(f"{vector}.translate", 0, 0, 0, type="double3")
        cmds.setAttr(f"{vector}.rotate", vx, vy, vz, type="double3")
        self._created_nodes.append(vector)

        parent_node = vector
        for i in range(1, offset_count + 1):
            off = cmds.group(empty=True, name=f"{ctrl_base}_offset_{i:02d}")
            cmds.parent(off, parent_node)
            cmds.setAttr(f"{off}.translate", 0, 0, 0, type="double3")
            cmds.setAttr(f"{off}.rotate", 0, 0, 0, type="double3")
            self._created_nodes.append(off)
            parent_node = off

        if world_null:
            self._attach_custom_as_drawn(ctrl, parent_node)
            return offset_local

        temp = cmds.group(empty=True, name=f"{ctrl_base}_temp_calc")
        cmds.parent(temp, offset_local)
        cmds.setAttr(f"{temp}.translate", 0, 0, 0, type="double3")
        cmds.setAttr(f"{temp}.rotate", target_rot[0], target_rot[1], target_rot[2],
                     type="double3")

        cmds.parent(temp, vector)
        calc_rot = cmds.getAttr(f"{temp}.rotate")[0]
        cmds.delete(temp)

        cmds.parent(ctrl, parent_node)
        cmds.setAttr(f"{ctrl}.translate", 0, 0, 0, type="double3")
        cmds.setAttr(f"{ctrl}.rotate", calc_rot[0], calc_rot[1], calc_rot[2], type="double3")
        cmds.select(ctrl)

        cmds.makeIdentity(ctrl, apply=True, translate=True,
                          rotate=True, scale=False, normal=False)

        return offset_local
