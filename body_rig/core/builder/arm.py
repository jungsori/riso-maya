# -*- coding: utf-8 -*-
"""
core/builder/arm.py — 팔(clavicle · upperArm · foreArm · hand).
CtrlBuilder가 상속하는 믹스인. 메서드는 원래 ctrl_builder.py에서 그대로 옮겼다
(self로 서로 부르고, 상수 표는 CtrlBuilder 클래스 속성을 self로 찾는다).
"""
from .common import *  # noqa: F401,F403


class ArmMixin:
    def _clavicle_names(self, side: str):
        """쇄골 (컨트롤, 실제 뼈, offset_local) — 쇄골 컴포넌트의 실제 뼈 이름에서 만든다(FK 컨트롤 = {뼈}_CTRL,
        offset = {뼈}_offset_local). 예전에는 clavicle_{lr}_CTRL로 고정해서, 정규화(③)로 이름이 clavicle_l이 되지
        않은 리그에서는 쇄골을 못 찾아 팔 FK·IK가 쇄골을 따라가지 않았다. 컴포넌트가 없으면 예전 이름."""
        lr = side.lower()
        for c in getattr(self, "_all_components", []) or []:
            if c.comp_type == "limb" and c.name == "clavicle" and c.side == side and c.joints:
                b = c.joints[0].split("|")[-1]
                return f"{b}_CTRL", c.joints[0], f"{b}_offset_local"
        return f"clavicle_{lr}_CTRL", f"clavicle_{lr}", f"clavicle_{lr}_offset_local"

    def _detect_arm_upperarm_axis(self, side: str) -> None:
        """_detect_leg_thigh_axis와 완전히 같은 원리, upperArm_{side}
        전용 병렬 버전. self._arm_upperarm_axis_primary/_secondary_
        {side}에 저장한다."""
        import maya.api.OpenMaya as om

        # 하드코딩된 "upperArm_{lr}" 대신, 이미 감지된 실제 뼈 이름을
        # 동적으로 쓴다 — 일부 스켈레톤은 "UpperArm_l"(대문자 U)처럼
        # 다른 대소문자 관례를 쓰는데, 하드코딩이면 이런 씬에서 뼈를
        # 못 찾아 전체 함수가 조기 종료된다(실제로 발견된
        # 문제 — 진단 스크립트로 확인 완료).
        root_name, mid_name, end_name = self._get_limb_bone_names("arm", side)
        upperarm = root_name

        # Limb 관절별 독립 축 감지(토글) — upperArm 자신의 계산이
        # 성공하든 실패하든(뼈 이름을 못 찾는 등) 무관하게, foreArm/
        # hand는 항상 독립적으로 별도 시도한다("관절마다 독립"이라는
        # 원칙 자체가, 한 관절의 실패가 다른 관절까지 막으면 의미가
        # 없어지기 때문). 그래서 upperArm의
        # try/except보다 앞에서 먼저 처리한다.
        if getattr(self, "_arm_per_joint_axis_enabled", False):
            _arm_method_for_indep = getattr(self, "_arm_axis_method", "1")
            for _role, _jnt_name in (
                ("upperarm", upperarm),
                ("forearm", mid_name),
                ("hand", end_name),
            ):
                if self._normalized_axis_key("arm", side):
                    # 분류된(정규화) 리그 — 오리엔트를 규칙으로 만들었으니 관절별로 다시
                    # 감지하지 않는다. 비워두면 쓰는 쪽이 체인 고정값(브로드캐스트)으로
                    # 돌아가 토글을 켜도 같은 결과.
                    _p, _s = None, None
                else:
                    _p, _s = self._detect_joint_axis_independent(
                        _jnt_name, _arm_method_for_indep)
                setattr(self, f"_arm_joint_axis_primary_{side}_{_role}", _p)
                setattr(self, f"_arm_joint_axis_secondary_{side}_{_role}", _s)
                self._log(
                    tr("Arm {p0} 관절별 독립 축 감지: primary={p1}, secondary={p2}", p0=_jnt_name, p1=_p, p2=_s)
                )

        if not cmds.objExists(upperarm):
            self._log(tr("Arm upperArm 축 감지: {p0}를 찾지 못해 건너뜀", p0=upperarm))
            setattr(self, f"_arm_upperarm_axis_primary_{side}", None)
            setattr(self, f"_arm_upperarm_axis_secondary_{side}", None)
            return

        # 방식3(수동 지정) — Leg와 완전히 같은 원리.
        _arm_method_override_check = getattr(self, "_arm_axis_method", "1")
        if _arm_method_override_check == "3":
            _override = getattr(self, "_arm_axis_override", None)
            if _override:
                primary, secondary = _override
                setattr(self, f"_arm_upperarm_axis_primary_{side}", primary)
                setattr(self, f"_arm_upperarm_axis_secondary_{side}", secondary)
                self._log(
                    tr("Arm {p0} 축 수동 지정(방식3): primary={p1}, secondary={p2}", p0=upperarm, p1=primary, p2=secondary)
                )
                return
            else:
                self._log(
                    tr("Arm 축 판정 방식3(수동 지정)이 선택됐지만 오버라이드 "
                    "값이 없어 방식1로 폴백")
                )

        try:
            mat = cmds.getAttr(f"{upperarm}.worldMatrix[0]")
            if mat and isinstance(mat[0], (list, tuple)):
                mat = list(mat[0])
            m = om.MMatrix(mat)
            ax = {
                "X": om.MVector(m[0], m[1], m[2]).normal(),
                "Y": om.MVector(m[4], m[5], m[6]).normal(),
                "Z": om.MVector(m[8], m[9], m[10]).normal(),
            }

            child = (cmds.listRelatives(upperarm, children=True, type="joint")
                     or [None])[0]
            if not child:
                self._log(tr("Arm upperArm 축 감지: {p0}의 자식 본 없음 → 건너뜀", p0=upperarm))
                setattr(self, f"_arm_upperarm_axis_primary_{side}", None)
                setattr(self, f"_arm_upperarm_axis_secondary_{side}", None)
                return

            p0 = om.MVector(*cmds.xform(upperarm, q=True, ws=True, t=True))
            p1 = om.MVector(*cmds.xform(child, q=True, ws=True, t=True))
            bone = (p1 - p0).normal()
            up = om.MVector(0, 1, 0)

            dots = {k: abs(bone * v) for k, v in ax.items()}
            pri = max(dots, key=dots.get)
            pri_s = "+" if (bone * ax[pri]) > 0 else "-"

            rem = {k: v for k, v in ax.items() if k != pri}
            # secondary 판정 기준 벡터 — Leg/Spine과 완전히 같은
            # 원리, Arm 전용 독립 토글(self._arm_axis_method)로
            # 관리한다. 지금은 이 secondary를 실제로 소비하는 곳이
            # 없지만(죽은 값), 나중에 Leg의 aimConstraint 방식처럼
            # Arm 쪽에도 secondary 기반 기능이 추가될 걸 대비해
            # 미리 준비해둔다.
            _arm_method = getattr(self, "_arm_axis_method", "1")
            if _arm_method == "2":
                sec_ref = (bone ^ up).normal()
            else:
                sec_ref = up
            sec = max(rem, key=lambda k: abs(sec_ref * rem[k]))
            sec_s = "+" if (sec_ref * ax[sec]) > 0 else "-"

            primary = pri_s + pri
            secondary = sec_s + sec
            _fx = self._normalized_axis_key("arm", side)
            if _fx:
                primary, secondary = _fx
            setattr(self, f"_arm_upperarm_axis_primary_{side}", primary)
            setattr(self, f"_arm_upperarm_axis_secondary_{side}", secondary)
            self._log(
                tr("Arm {p0} 축 감지(방식{p1}): primary={p2}, secondary={p3}", p0=upperarm, p1=_arm_method, p2=primary, p3=secondary)
            )

        except Exception as e:
            import traceback
            self._log(tr("Arm upperArm 축 감지 실패({p0}): {p1}", p0=upperarm, p1=e))
            self._log(traceback.format_exc())
            setattr(self, f"_arm_upperarm_axis_primary_{side}", None)
            setattr(self, f"_arm_upperarm_axis_secondary_{side}", None)

    def _build_arm_sub_chains(self, side: str) -> None:
        """LowerArm(foreArm) IK CTRL 존재 시, 회전값 전달용 서브체인
        (Sub_1=upperArm-foreArm, Sub_2=foreArm-hand) 생성. Leg의
        _build_leg_sub_chains와 완전히 같은 원리 — Arm_CopyBone_GRP
        전체를 복제해서 Sub_1_/Sub_2_ 접두사를 붙이고, 필요 없는
        조인트를 잘라내 Sub_1은 upperArm-foreArm 2본, Sub_2는
        foreArm-hand 2본만 남긴다.

        Leg와 달리 Sub_1의 PV 로케이터 단계는 없다 — 원본 Arm
        설계 스크립트 자체에 해당 단계가 없다(Leg 전용 실험이었던
        것으로 보임)."""
        lr = side.lower()
        if not self._lowerarm_ik_ctrl_enabled:
            self._log(
                tr("Arm Sub 체인: LowerArm(ForeArm) IK CTRL 생성이 꺼져 있어 건너뜀 ({p0})", p0=side)
            )
            return
        if not cmds.objExists("Arm_CopyBone_GRP"):
            self._log(tr("Arm Sub 체인: Arm_CopyBone_GRP를 찾지 못해 건너뜀"))
            return

        # 실제 감지된 뼈 이름 — "upperArm"/"foreArm"/"hand" 하드코딩
        # 대신, 스켈레톤이 실제로 뭐라고 부르든(arm/lowerArm/hand,
        # UpperArm/ForeArm/Hand 등) 정확히 대응한다.
        root_name, mid_name, end_name = self._get_limb_bone_names("arm", side)
        root_base, mid_base, end_base = self._get_limb_copybone_base_names("arm", side)

        def _duplicate_with_prefix(prefix: str) -> str:
            dup = cmds.duplicate("Arm_CopyBone_GRP")[0]
            descendants = cmds.listRelatives(
                dup, allDescendents=True, fullPath=True) or []
            descendants.sort(key=lambda p: p.count("|"), reverse=True)
            for d in descendants:
                short = d.split("|")[-1]
                cmds.rename(d, f"{prefix}{short}")
            dup_short = dup.split("|")[-1]
            return cmds.rename(dup, f"{prefix}{dup_short}")

        # Sub_1 — root(upperArm)-mid(foreArm)
        _dup1 = _duplicate_with_prefix("Sub_1_")
        _sub1_root = f"Sub_1_{root_base}_CopyBone_IK_{lr}"
        if cmds.objExists(_sub1_root):
            cmds.parent(_sub1_root, "Arm_CopyBone_GRP")
        if cmds.objExists(_dup1):
            cmds.delete(_dup1)
        _sub1_end = f"Sub_1_{end_base}_CopyBone_IK_{lr}"
        if cmds.objExists(_sub1_end):
            cmds.delete(_sub1_end)

        # Sub_2 — mid(foreArm)-end(hand)
        _dup2 = _duplicate_with_prefix("Sub_2_")
        _sub2_mid = f"Sub_2_{mid_base}_CopyBone_IK_{lr}"
        if cmds.objExists(_sub2_mid):
            cmds.parent(_sub2_mid, "Arm_CopyBone_GRP")
        if cmds.objExists(_dup2):
            cmds.delete(_dup2)
        _sub2_end = f"Sub_2_{end_base}_CopyBone_IK_{lr}"

        # ikHandle — Sub_1(root→mid), Sub_2(mid→end). 둘 다 SC 솔버,
        # Arm_CopyBone_GRP 밑에 두고 parentConstraint(위치+회전 전부)
        # 로 추적한다. 원본 MEL은 Sub_1/Sub_2 둘 다 ikHandle 이름에
        # 끝단(hand) 뼈 이름을 쓴다(Leg의 "foot"와 동일한 명명 관례).
        # Sub_1 SC 핸들은 만들지 않는다 — 아래 마디를 따라가며 굽힘·롤을 위 마디 트위스트로 흘렸다
        # (builder/twist_roll.py). Sub_1 뿌리의 회전은 아래 parentConstraint(실제 위 마디)가 준다.
        if cmds.objExists(root_name) and cmds.objExists(_sub1_root):
            _c = cmds.parentConstraint(root_name, _sub1_root,
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)
            # 위 마디 트위스트 기준 — 중간 IK 컨트롤 롤만 IK일 때 더함(아래 마디 영향 없음)
            self._build_sub1_twist_roll("arm", side)

        if cmds.objExists(_sub2_mid) and cmds.objExists(_sub2_end):
            _sub2_ik = cmds.ikHandle(
                startJoint=_sub2_mid, endEffector=_sub2_end,
                solver="ikSCsolver", sticky="sticky")[0]
            _sub2_ik = cmds.rename(_sub2_ik, f"Sub_2_{end_base}_{lr}_ikHandle")
            self._created_nodes.append(_sub2_ik)
            if cmds.objExists("Arm_CopyBone_GRP"):
                cmds.parent(_sub2_ik, "Arm_CopyBone_GRP")
            # 위치는 end(hand), 회전은 mid(foreArm) — 서로 다른
            # 드라이버로 분리.
            if cmds.objExists(end_name):
                _c = cmds.pointConstraint(end_name, _sub2_ik,
                                          maintainOffset=True)[0]
                self._created_nodes.append(_c)
            if cmds.objExists(mid_name):
                _c = cmds.orientConstraint(mid_name, _sub2_ik,
                                           maintainOffset=True)[0]
                self._created_nodes.append(_c)
            cmds.setAttr(f"{_sub2_ik}.visibility", 0)

        # Sub_2_mid(foreArm) 자체의 parentConstraint(mid_name 드라이버).
        if cmds.objExists(mid_name) and cmds.objExists(_sub2_mid):
            _c = cmds.parentConstraint(mid_name, _sub2_mid,
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)

        self._log(tr("빌드: Arm Sub_1/Sub_2 서브체인 ({p0})", p0=side))

    def _build_arm_sub_chains_no_twist(self, side: str) -> None:
        """Twist 본이 아예 없는 스켈레톤(Mixamo 등)에서 LowerArm
        (ForeArm) IK CTRL을 생성할 때 쓸 순수 카피본 + ikHandle +
        드라이버 연결. Leg의 _build_leg_sub_chains_no_twist와
        완전히 같은 원리(제공된 MEL 스크립트를 Arm에
        그대로 대응시킴) — Sub_noTwist_1_/Sub_noTwist_2_라는 별도
        이름공간으로 관리한다.

        Twist 본이 있는 스켈레톤에서는 건너뛴다(기존 Sub_1/Sub_2가
        그 케이스를 그대로 담당). 핵심 IK 체인(_build_arm_core_ik)
        이후에 실행돼야 한다 — upperArm__CopyBone_IK 등이 최종
        위치로 정렬된 뒤에 참조해야 오프셋 오염을 피할 수 있다.
        """
        lr = side.lower()
        if not self._lowerarm_ik_ctrl_enabled:
            self._log(
                tr("Arm Sub_noTwist 체인: LowerArm(ForeArm) IK CTRL 생성이 꺼져 있어 건너뜀 ({p0})", p0=side)
            )
            return

        _upperarm_twists = self._arm_twist_bones.get(side, {}).get("upperarm", [])
        _forearm_twists = self._arm_twist_bones.get(side, {}).get("forearm", [])
        if _upperarm_twists or _forearm_twists:
            return

        if not cmds.objExists("Arm_CopyBone_GRP"):
            self._log(
                tr("Arm Sub_noTwist 체인: Arm_CopyBone_GRP를 찾지 못해 건너뜀")
            )
            return

        root_name, mid_name, end_name = self._get_limb_bone_names("arm", side)
        root_base, mid_base, end_base = self._get_limb_copybone_base_names("arm", side)

        def _duplicate_with_prefix(prefix: str) -> str:
            dup = cmds.duplicate("Arm_CopyBone_GRP")[0]
            descendants = cmds.listRelatives(
                dup, allDescendents=True, fullPath=True) or []
            descendants.sort(key=lambda p: p.count("|"), reverse=True)
            for d in descendants:
                short = d.split("|")[-1]
                cmds.rename(d, f"{prefix}{short}")
            dup_short = dup.split("|")[-1]
            return cmds.rename(dup, f"{prefix}{dup_short}")

        # Sub_noTwist_1 — root(upperArm)-mid(foreArm) 순수 카피본.
        _dup1 = _duplicate_with_prefix("Sub_noTwist_1_")
        _sub1_root = f"Sub_noTwist_1_{root_base}_CopyBone_IK_{lr}"
        if cmds.objExists(_sub1_root):
            cmds.parent(_sub1_root, "Arm_CopyBone_GRP")
            self._created_nodes.append(_sub1_root)
        if cmds.objExists(_dup1):
            cmds.delete(_dup1)
        _sub1_end = f"Sub_noTwist_1_{end_base}_CopyBone_IK_{lr}"
        if cmds.objExists(_sub1_end):
            cmds.delete(_sub1_end)

        # Sub_noTwist_2 — mid(foreArm)-end(hand) 순수 카피본.
        _dup2 = _duplicate_with_prefix("Sub_noTwist_2_")
        _sub2_mid = f"Sub_noTwist_2_{mid_base}_CopyBone_IK_{lr}"
        if cmds.objExists(_sub2_mid):
            cmds.parent(_sub2_mid, "Arm_CopyBone_GRP")
            self._created_nodes.append(_sub2_mid)
        if cmds.objExists(_dup2):
            cmds.delete(_dup2)
        _sub2_end = f"Sub_noTwist_2_{end_base}_CopyBone_IK_{lr}"
        if cmds.objExists(_sub2_end):
            self._created_nodes.append(_sub2_end)

        # ikHandle(SC 솔버) — Sub_noTwist_1(upperArm→foreArm),
        # Sub_noTwist_2(foreArm→hand).
        _sub1_mid = f"Sub_noTwist_1_{mid_base}_CopyBone_IK_{lr}"
        if cmds.objExists(_sub1_root) and cmds.objExists(_sub1_mid):
            _sub1_ik = cmds.ikHandle(startJoint=_sub1_root, endEffector=_sub1_mid,
                                      solver="ikSCsolver", sticky="sticky")[0]
            _sub1_ik = cmds.rename(_sub1_ik, f"Sub_noTwist_1_hand_{lr}_ikHandle")
            self._created_nodes.append(_sub1_ik)
            cmds.setAttr(f"{_sub1_ik}.visibility", 0)
            if cmds.objExists("Arm_CopyBone_GRP"):
                cmds.parent(_sub1_ik, "Arm_CopyBone_GRP")

            _forearm_ik_ctrl = f"{mid_name}_IK_CTRL"
            if cmds.objExists(_forearm_ik_ctrl):
                _c = cmds.parentConstraint(_forearm_ik_ctrl, _sub1_ik,
                                           maintainOffset=True)[0]
                self._created_nodes.append(_c)

        _root_cb_ik = f"{root_base}_CopyBone_IK_{lr}"
        if cmds.objExists(_root_cb_ik) and cmds.objExists(_sub1_root):
            _c = cmds.parentConstraint(_root_cb_ik, _sub1_root,
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)

        if cmds.objExists(_sub2_mid) and cmds.objExists(_sub2_end):
            _sub2_ik = cmds.ikHandle(startJoint=_sub2_mid, endEffector=_sub2_end,
                                      solver="ikSCsolver", sticky="sticky")[0]
            _sub2_ik = cmds.rename(_sub2_ik, f"Sub_noTwist_2_hand_{lr}_ikHandle")
            self._created_nodes.append(_sub2_ik)
            cmds.setAttr(f"{_sub2_ik}.visibility", 0)
            if cmds.objExists("Arm_CopyBone_GRP"):
                cmds.parent(_sub2_ik, "Arm_CopyBone_GRP")

            _end_cb_ik = f"{end_base}_CopyBone_IK_{lr}"
            if cmds.objExists(_end_cb_ik):
                _c = cmds.pointConstraint(_end_cb_ik, _sub2_ik,
                                          maintainOffset=True)[0]
                self._created_nodes.append(_c)
            _mid_cb_ik = f"{mid_base}_CopyBone_IK_{lr}"
            if cmds.objExists(_mid_cb_ik):
                _c = cmds.orientConstraint(_mid_cb_ik, _sub2_ik,
                                           maintainOffset=True)[0]
                self._created_nodes.append(_c)

        _forearm_ik_ctrl = f"{mid_name}_IK_CTRL"
        if cmds.objExists(_forearm_ik_ctrl) and cmds.objExists(_sub2_mid):
            _c = cmds.parentConstraint(_forearm_ik_ctrl, _sub2_mid,
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)

        self._log(
            tr("빌드: Arm Sub_noTwist_1/Sub_noTwist_2 순수 카피본 ({p0})", p0=side)
        )

    def _build_arm_core_ik(self, side: str) -> None:
        """핵심 IK 체인 — upperArm→hand 단일 ikHandle(기본 RP 솔버) +
        PoleVectorConstraint. Leg의 Reverse Foot(toe/ball/foot 3중
        ikHandle) 같은 구조가 없다 — 손은 발처럼 바닥 롤 시스템이
        필요 없어서 원본 설계 자체가 훨씬 단순하다.

        ikHandle은 원본 뼈가 아니라 CopyBone_IK 노드에 건다
        (_build_limb_copy_bones가 이미 실행되어 있어야 함). 솔버를
        명시하지 않는 원본 그대로(-solver 플래그 없음, 기본값인
        ikRPsolver) — SC 솔버와 달리 RP 솔버라야 poleVectorConstraint
        가 허용된다(Sub_1/Sub_2는 SC라서 PV constraint 자체가
        원본에서도 주석 처리/비활성화였던 것과 대비된다).
        """
        lr = side.lower()
        _root_name_ik, _mid_name_ik, _end_name_ik = self._get_limb_bone_names("arm", side)
        _guide_prefix_ik = self._get_limb_guide_prefix("arm", side)
        ik_ctrl = f"{_end_name_ik}_IK_CTRL"
        pv_ctrl = f"{_guide_prefix_ik}_PV_{lr}_IK_CTRL"
        if not cmds.objExists(ik_ctrl):
            self._log(tr("Arm 핵심 IK: {p0}을 찾지 못해 건너뜀", p0=ik_ctrl))
            return

        if getattr(self, f"_arm_upperarm_axis_primary_{side}", None) is None:
            self._detect_arm_upperarm_axis(side)

        # CopyBone_IK 이름은 실제 뼈 이름 기반(root=upperArm 역할,
        # end=hand 역할). ik_ctrl/pv_ctrl도 이제 실제 조인트 이름
        # 기반으로 동적화됐다(guide_prefix 자체가 end 뼈 이름에서
        # 파생).
        root_base, _mid_base, end_base = self._get_limb_copybone_base_names("arm", side)
        upperarm_cb = f"{root_base}_CopyBone_IK_{lr}"
        hand_cb = f"{end_base}_CopyBone_IK_{lr}"
        for cb in (upperarm_cb, hand_cb):
            if not cmds.objExists(cb):
                self._log(tr("Arm 핵심 IK: {p0}을 찾지 못해 건너뜀", p0=cb))
                return

        hand_ik = cmds.ikHandle(startJoint=upperarm_cb, endEffector=hand_cb,
                                 sticky="sticky")[0]
        hand_ik = cmds.rename(hand_ik, f"hand_{lr}_ikHandle")
        self._created_nodes.append(hand_ik)

        cmds.parent(hand_ik, ik_ctrl)

        if cmds.objExists(pv_ctrl):
            _c = cmds.poleVectorConstraint(pv_ctrl, hand_ik, weight=1)[0]
            self._created_nodes.append(_c)

        self._log(tr("빌드: Arm 핵심 IK 체인 ({p0})", p0=side))

    def _build_arm_stretch_softness_lockelbow(self, side: str) -> None:
        """Arm IK Stretch 사전설정 + Stretch/Softness/Lock_elbow 계산
        + Lock Elbow 사전설정 + Lock Elbow 계산. 원본 MEL 그대로
        옮김 — Leg와 달리 Lock_elbow가 별도 translate 메커니즘이
        아니라, Softness 계산 체인 안에 blendColors(lockElbow_bc)로
        통합되어 있다(Lock_elbow=1이면 스트레치/소프트니스 결과가
        고정값 1로 무효화됨).

        foreArm_neg_2.colorIfFalseR는 upperArm_neg_2(local_cal_2와
        라이브 연결)와 달리 고정값 1 — 원본 확인 결과 의도된
        비대칭."""
        lr = side.lower()
        ik_ctrl = f"{self._get_limb_bone_names('arm', side)[2]}_IK_CTRL"
        pv_ctrl = f"{self._get_limb_guide_prefix('arm', side)}_PV_{lr}_IK_CTRL"
        if not cmds.objExists(ik_ctrl):
            self._log(tr("Arm Stretch/Softness/LockElbow: {p0}을 찾지 못해 건너뜀", p0=ik_ctrl))
            return

        # 실제 감지된 뼈 이름 — CopyBone/실제 뼈 참조/root 자체 IK
        # CTRL은 전부 이 기준으로 동적화한다(hand/foot의 IK/PV/Set
        # CTRL 자체는 guide_prefix 기반 별도 체계라 여기서는 안 건드림).
        root_name, mid_name, end_name = self._get_limb_bone_names("arm", side)

        # upperArm의 primary 축 문자(X/Y/Z) — LockElbow 스냅샷(tx
        # 하드코딩)이 실제 뼈 길이가 있는 축과 어긋나서 항상 0을
        # 스냅샷 뜨던 버그가 있었다(실사용 스켈레톤에서 뼈 길이가
        # Y축에 있는데 .tx만 읽어서 lockElbow_def_bc가 사실상 0을
        # 출력, foreArm/hand__CopyBone_IK의 translate가 통째로
        # 0이 되어버림). 반드시 이 동적 축을 써야 한다.
        _primary = getattr(self, f"_arm_upperarm_axis_primary_{side}", None)
        _axis = _primary[-1] if _primary else "X"
        root_base, mid_base, end_base = self._get_limb_copybone_base_names("arm", side)

        # Limb 관절별 독립 축 감지(토글) — foreArm/hand 각자 자기
        # 자신의 독립 캐시를 쓰고, 꺼져 있으면(기존 방식) upperArm
        # 기준 _axis를 그대로 broadcast한다(LockElbow 단계와 동일한
        # 원칙 D단계에서 "값을 읽어오는" 축도
        # 여기서 같이 관리한다).
        if getattr(self, "_arm_per_joint_axis_enabled", False):
            _forearm_primary = getattr(
                self, f"_arm_joint_axis_primary_{side}_forearm", None)
            _forearm_axis = _forearm_primary[-1] if _forearm_primary else _axis
            _hand_primary = getattr(
                self, f"_arm_joint_axis_primary_{side}_hand", None)
            _hand_axis = _hand_primary[-1] if _hand_primary else _axis
        else:
            _forearm_axis = _axis
            _hand_axis = _axis
        _forearm_axis_lower = _forearm_axis.lower()
        _hand_axis_lower = _hand_axis.lower()

        upperarm_cb = f"{root_base}_CopyBone_IK_{lr}"
        forearm_cb = f"{mid_base}_CopyBone_IK_{lr}"
        hand_cb = f"{end_base}_CopyBone_IK_{lr}"
        for cb in (upperarm_cb, forearm_cb, hand_cb):
            if not cmds.objExists(cb):
                self._log(tr("Arm Stretch/Softness/LockElbow: {p0}을 찾지 못해 건너뜀", p0=cb))
                return

        # =============================================
        # A) Stretch 사전 설정 — upperArm/hand orient+current 로케이터.
        # =============================================
        _up_orient = cmds.spaceLocator(name=f"Arm_IK_{lr}_upperArm_orient_loc")[0]
        _up_current = cmds.spaceLocator(name=f"Arm_IK_{lr}_upperArm_current_loc")[0]
        _hd_orient = cmds.spaceLocator(name=f"Arm_IK_{lr}_hand_orient_loc")[0]
        _hd_current = cmds.spaceLocator(name=f"Arm_IK_{lr}_hand_current_loc")[0]
        for _loc in (_up_orient, _up_current, _hd_orient, _hd_current):
            self._created_nodes.append(_loc)
        cmds.matchTransform(_up_orient, root_name)
        cmds.matchTransform(_up_current, root_name)
        self._place_stretch_end_orient(_hd_orient, root_name, mid_name, end_name,
                                       f"Arm({side})")
        cmds.matchTransform(_hd_current, end_name)

        cmds.select([_up_orient, _up_current, _hd_orient, _hd_current])
        _stretch_grp = cmds.group(name=f"Arm_{lr}_IK_Stretch_loc_offset")
        self._created_nodes.append(_stretch_grp)
        if cmds.objExists("rig_GRP"):
            cmds.parent(_stretch_grp, "rig_GRP")

        # Twist 본이 없는데 LowerArm(ForeArm) IK CTRL을 생성하는 분기
        # — Leg의 Twist 없음+Calf IK 분기와 완전히 동일한 원리. 전체 팔(upperArm~hand) 하나로 늘어남을
        # 계산하는 대신, upperArm~foreArm(Upper)과 foreArm~hand
        # (Lower)를 각각 독립적으로 측정해서 Sub_noTwist_1/2 체인의
        # scale{_axis}에 직접 먹인다.
        #
        # 기존 표준 Stretch 로케이터(_up_orient/_hd_orient)는 여기서
        # 참조하지 않는다 — 완전히 독립된 "_NonTwist_" 접두사 로케이터
        # 6개(upperArm/foreArm/hand 각각 orient+current)를 새로
        # 만든다. current 로케이터는 parentConstraint가 아니라
        # pointConstraint로 구동하고, 소스는 upperArm/hand가 실제
        # CopyBone_IK, foreArm만 foreArm_IK_CTRL이다(Leg와 동일한
        # 패턴, Stretch blendColors 온/오프는
        # 빼고 직결).
        _upperarm_twists_stretch = self._arm_twist_bones.get(side, {}).get("upperarm", [])
        _forearm_twists_stretch = self._arm_twist_bones.get(side, {}).get("forearm", [])
        _no_twist_stretch = not (_upperarm_twists_stretch or _forearm_twists_stretch)

        if _no_twist_stretch and self._lowerarm_ik_ctrl_enabled:
            _nt_upperarm_orient = cmds.spaceLocator(
                name=f"Arm_IK_{lr}_upperArm_NonTwist_orient_loc")[0]
            _nt_upperarm_current = cmds.spaceLocator(
                name=f"Arm_IK_{lr}_upperArm_NonTwist_current_loc")[0]
            _nt_forearm_orient = cmds.spaceLocator(
                name=f"Arm_IK_{lr}_foreArm_NonTwist_orient_loc")[0]
            _nt_forearm_current = cmds.spaceLocator(
                name=f"Arm_IK_{lr}_foreArm_NonTwist_current_loc")[0]
            _nt_hand_orient = cmds.spaceLocator(
                name=f"Arm_IK_{lr}_hand_NonTwist_orient_loc")[0]
            _nt_hand_current = cmds.spaceLocator(
                name=f"Arm_IK_{lr}_hand_NonTwist_current_loc")[0]
            for _nt_loc in (_nt_upperarm_orient, _nt_upperarm_current,
                           _nt_forearm_orient, _nt_forearm_current,
                           _nt_hand_orient, _nt_hand_current):
                self._created_nodes.append(_nt_loc)
                cmds.parent(_nt_loc, _stretch_grp)

            cmds.matchTransform(_nt_upperarm_orient, root_name)
            cmds.matchTransform(_nt_upperarm_current, root_name)
            cmds.matchTransform(_nt_forearm_orient, mid_name)
            cmds.matchTransform(_nt_forearm_current, mid_name)
            cmds.matchTransform(_nt_hand_orient, end_name)
            cmds.matchTransform(_nt_hand_current, end_name)

            _nt_upperarm_cb_ik = f"{root_base}_CopyBone_IK_{lr}"
            if cmds.objExists(_nt_upperarm_cb_ik):
                _c = cmds.pointConstraint(
                    _nt_upperarm_cb_ik, _nt_upperarm_current, maintainOffset=True)[0]
                self._created_nodes.append(_c)
            else:
                self._log(
                    tr("Arm Stretch(Upper/Lower): {p0}을 찾지 못해 {p1} 연결 건너뜀", p0=_nt_upperarm_cb_ik, p1=_nt_upperarm_current)
                )

            _mid_ik_ctrl_stretch = f"{mid_name}_IK_CTRL"
            if cmds.objExists(_mid_ik_ctrl_stretch):
                _c = cmds.pointConstraint(
                    _mid_ik_ctrl_stretch, _nt_forearm_current, maintainOffset=True)[0]
                self._created_nodes.append(_c)
            else:
                self._log(
                    tr("Arm Stretch(Upper/Lower): {p0}을 찾지 못해 {p1} 연결 건너뜀", p0=_mid_ik_ctrl_stretch, p1=_nt_forearm_current)
                )

            _nt_hand_cb_ik = f"{end_base}_CopyBone_IK_{lr}"
            if cmds.objExists(_nt_hand_cb_ik):
                _c = cmds.pointConstraint(
                    _nt_hand_cb_ik, _nt_hand_current, maintainOffset=True)[0]
                self._created_nodes.append(_c)
            else:
                self._log(
                    tr("Arm Stretch(Upper/Lower): {p0}을 찾지 못해 {p1} 연결 건너뜀", p0=_nt_hand_cb_ik, p1=_nt_hand_current)
                )

            _upper_dist_orient = cmds.shadingNode(
                "distanceBetween", asUtility=True,
                name=f"Arm_{lr}_IK_Stretch_upperDistance_orient")
            self._created_nodes.append(_upper_dist_orient)
            cmds.connectAttr(f"{_nt_upperarm_orient}.worldMatrix[0]",
                             f"{_upper_dist_orient}.inMatrix1", force=True)
            cmds.connectAttr(f"{_nt_forearm_orient}.worldMatrix[0]",
                             f"{_upper_dist_orient}.inMatrix2", force=True)

            _upper_dist_current = cmds.shadingNode(
                "distanceBetween", asUtility=True,
                name=f"Arm_{lr}_IK_Stretch_upperDistance_current")
            self._created_nodes.append(_upper_dist_current)
            cmds.connectAttr(f"{_nt_upperarm_current}.worldMatrix[0]",
                             f"{_upper_dist_current}.inMatrix1", force=True)
            cmds.connectAttr(f"{_nt_forearm_current}.worldMatrix[0]",
                             f"{_upper_dist_current}.inMatrix2", force=True)

            _lower_dist_orient = cmds.shadingNode(
                "distanceBetween", asUtility=True,
                name=f"Arm_{lr}_IK_Stretch_lowerDistance_orient")
            self._created_nodes.append(_lower_dist_orient)
            cmds.connectAttr(f"{_nt_forearm_orient}.worldMatrix[0]",
                             f"{_lower_dist_orient}.inMatrix1", force=True)
            cmds.connectAttr(f"{_nt_hand_orient}.worldMatrix[0]",
                             f"{_lower_dist_orient}.inMatrix2", force=True)

            _lower_dist_current = cmds.shadingNode(
                "distanceBetween", asUtility=True,
                name=f"Arm_{lr}_IK_Stretch_lowerDistance_current")
            self._created_nodes.append(_lower_dist_current)
            cmds.connectAttr(f"{_nt_forearm_current}.worldMatrix[0]",
                             f"{_lower_dist_current}.inMatrix1", force=True)
            cmds.connectAttr(f"{_nt_hand_current}.worldMatrix[0]",
                             f"{_lower_dist_current}.inMatrix2", force=True)

            _stretch_upper_ratio = cmds.shadingNode(
                "multiplyDivide", asUtility=True,
                name=f"hand_{lr}_stretch_Upper_ratio")
            self._created_nodes.append(_stretch_upper_ratio)
            cmds.setAttr(f"{_stretch_upper_ratio}.operation", 2)
            cmds.connectAttr(f"{_upper_dist_current}.distance",
                             f"{_stretch_upper_ratio}.input1X", force=True)
            cmds.connectAttr(f"{_upper_dist_orient}.distance",
                             f"{_stretch_upper_ratio}.input2X", force=True)

            _stretch_lower_ratio = cmds.shadingNode(
                "multiplyDivide", asUtility=True,
                name=f"hand_{lr}_stretch_Lower_ratio")
            self._created_nodes.append(_stretch_lower_ratio)
            cmds.setAttr(f"{_stretch_lower_ratio}.operation", 2)
            cmds.connectAttr(f"{_lower_dist_current}.distance",
                             f"{_stretch_lower_ratio}.input1X", force=True)
            cmds.connectAttr(f"{_lower_dist_orient}.distance",
                             f"{_stretch_lower_ratio}.input2X", force=True)

            _sub1_upperarm_cb = f"Sub_noTwist_1_{root_base}_CopyBone_IK_{lr}"
            _sub2_forearm_cb = f"Sub_noTwist_2_{mid_base}_CopyBone_IK_{lr}"
            if cmds.objExists(_sub1_upperarm_cb):
                cmds.connectAttr(f"{_stretch_upper_ratio}.outputX",
                                 f"{_sub1_upperarm_cb}.scale{_axis}", force=True)
            else:
                self._log(
                    tr("Arm Stretch(Upper/Lower): {p0}을 찾지 못해 scale{p1} 연결 건너뜀", p0=_sub1_upperarm_cb, p1=_axis)
                )
            if cmds.objExists(_sub2_forearm_cb):
                cmds.connectAttr(f"{_stretch_lower_ratio}.outputX",
                                 f"{_sub2_forearm_cb}.scale{_forearm_axis}", force=True)
            else:
                self._log(
                    tr("Arm Stretch(Upper/Lower): {p0}을 찾지 못해 scale{p1} 연결 건너뜀", p0=_sub2_forearm_cb, p1=_forearm_axis)
                )

        _dist_orient = cmds.shadingNode(
            "distanceBetween", asUtility=True, name=f"Arm_{lr}_IK_Stretch_distance_orient")
        self._created_nodes.append(_dist_orient)
        cmds.connectAttr(f"{_up_orient}.worldMatrix[0]", f"{_dist_orient}.inMatrix1", force=True)
        cmds.connectAttr(f"{_hd_orient}.worldMatrix[0]", f"{_dist_orient}.inMatrix2", force=True)

        _dist_current = cmds.shadingNode(
            "distanceBetween", asUtility=True, name=f"Arm_{lr}_IK_Stretch_distance_current")
        self._created_nodes.append(_dist_current)
        cmds.connectAttr(f"{_up_current}.worldMatrix[0]", f"{_dist_current}.inMatrix1", force=True)
        cmds.connectAttr(f"{_hd_current}.worldMatrix[0]", f"{_dist_current}.inMatrix2", force=True)

        # UpperArm IK 켜져 있으면 root(upperArm)의 자체 IK CTRL로,
        # 꺼져 있으면 clavicle_CTRL을 대신 드라이버로 써서 _up_current
        # 를 추적한다 — 안 그러면 이 로케이터가 초기 매치 위치에
        # 얼어붙어서 Stretch 계산이 고장난다(UpperArm IK 컨트롤러
        # Off 예외처리). root의 자체 IK CTRL은 guide_prefix가 아니라
        # 실제 조인트 이름 기반이라 root_name을 그대로 쓴다.
        _upperarm_current_driver = (
            f"{root_name}_IK_CTRL" if self._upperarm_ik_ctrl_enabled
            else self._clavicle_names(side)[0]
        )
        if cmds.objExists(_upperarm_current_driver):
            _c = cmds.parentConstraint(_upperarm_current_driver, _up_current,
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)
        else:
            self._log(
                tr("Arm Stretch: {p0}을 찾지 못해 _up_current 연결 건너뜀", p0=_upperarm_current_driver)
            )
        _c = cmds.parentConstraint(ik_ctrl, _hd_current, maintainOffset=True)[0]
        self._created_nodes.append(_c)

        # =============================================
        # B) Stretch/Softness/Lock_elbow 계산.
        # =============================================
        stretch_ratio = cmds.shadingNode(
            "multiplyDivide", asUtility=True, name=f"hand_{lr}_stretch_ratio")
        self._created_nodes.append(stretch_ratio)
        cmds.setAttr(f"{stretch_ratio}.operation", 2)
        cmds.connectAttr(f"{_dist_current}.distance", f"{stretch_ratio}.input1X", force=True)
        cmds.connectAttr(f"{_dist_orient}.distance", f"{stretch_ratio}.input2X", force=True)

        local_cal_1 = cmds.shadingNode(
            "multiplyDivide", asUtility=True, name=f"hand_{lr}_local_cal_1")
        self._created_nodes.append(local_cal_1)
        cmds.setAttr(f"{local_cal_1}.input2X", 0.01)
        cmds.setAttr(f"{local_cal_1}.input2Y", 0.01)
        cmds.setAttr(f"{local_cal_1}.input2Z", 0.005)
        cmds.connectAttr(f"{ik_ctrl}.IK_Softness", f"{local_cal_1}.input1X", force=True)
        cmds.connectAttr(f"{ik_ctrl}.IK_Softness", f"{local_cal_1}.input1Y", force=True)
        cmds.connectAttr(f"{ik_ctrl}.IK_Softness", f"{local_cal_1}.input1Z", force=True)

        local_cal_2 = cmds.shadingNode(
            "plusMinusAverage", asUtility=True, name=f"hand_{lr}_local_cal_2")
        self._created_nodes.append(local_cal_2)
        cmds.setAttr(f"{local_cal_2}.operation", 2)
        # input1D[0]은 connect 후 즉시 disconnect+setAttr=1로 고정값
        # 스냅샷(라이브 연결 아님) — 원본 기법 그대로.
        cmds.connectAttr(f"{local_cal_1}.outputX", f"{local_cal_2}.input1D[0]", force=True)
        cmds.disconnectAttr(f"{local_cal_1}.outputX", f"{local_cal_2}.input1D[0]")
        cmds.setAttr(f"{local_cal_2}.input1D[0]", 1)
        cmds.connectAttr(f"{local_cal_1}.outputX", f"{local_cal_2}.input1D[1]", force=True)

        upperarm_dir_con = cmds.shadingNode(
            "condition", asUtility=True, name=f"hand_{lr}_upperArm_IK_soft_dir_con")
        self._created_nodes.append(upperarm_dir_con)
        cmds.setAttr(f"{upperarm_dir_con}.secondTerm", 1)
        forearm_dir_con = cmds.shadingNode(
            "condition", asUtility=True, name=f"hand_{lr}_foreArm_IK_soft_dir_con")
        self._created_nodes.append(forearm_dir_con)
        cmds.setAttr(f"{forearm_dir_con}.secondTerm", 1)
        cmds.connectAttr(f"{ik_ctrl}.Softness_Dir", f"{upperarm_dir_con}.firstTerm", force=True)
        cmds.connectAttr(f"{ik_ctrl}.Softness_Dir", f"{forearm_dir_con}.firstTerm", force=True)

        stretch_onoff = cmds.shadingNode(
            "blendColors", asUtility=True, name=f"hand_{lr}_stretch_OnOff")
        self._created_nodes.append(stretch_onoff)
        cmds.connectAttr(f"{ik_ctrl}.Stretch", f"{stretch_onoff}.blender", force=True)
        cmds.setAttr(f"{stretch_onoff}.color2R", 1)
        cmds.setAttr(f"{stretch_onoff}.color2G", 1)
        cmds.setAttr(f"{stretch_onoff}.color2B", 1)

        lockelbow_bc = cmds.shadingNode(
            "blendColors", asUtility=True, name=f"hand_{lr}_lockElbow_bc")
        self._created_nodes.append(lockelbow_bc)
        cmds.connectAttr(f"{ik_ctrl}.Lock_elbow", f"{lockelbow_bc}.blender", force=True)
        cmds.setAttr(f"{lockelbow_bc}.color1R", 1)
        cmds.setAttr(f"{lockelbow_bc}.color1G", 1)
        cmds.setAttr(f"{lockelbow_bc}.color1B", 1)
        cmds.connectAttr(f"{upperarm_dir_con}.outColorR", f"{lockelbow_bc}.color2R", force=True)
        cmds.connectAttr(f"{forearm_dir_con}.outColorR", f"{lockelbow_bc}.color2G", force=True)
        cmds.connectAttr(f"{lockelbow_bc}.outputR", f"{stretch_onoff}.color1R", force=True)
        cmds.connectAttr(f"{lockelbow_bc}.outputG", f"{stretch_onoff}.color1G", force=True)

        # NEG 방향(Softness_Dir=Negative) — upperArm/foreArm.
        upperarm_neg_1 = cmds.shadingNode(
            "plusMinusAverage", asUtility=True, name=f"hand_{lr}_upperArm_neg_1")
        self._created_nodes.append(upperarm_neg_1)
        cmds.setAttr(f"{upperarm_neg_1}.operation", 2)
        cmds.connectAttr(f"{stretch_ratio}.outputX", f"{upperarm_neg_1}.input1D[0]", force=True)
        cmds.connectAttr(f"{local_cal_1}.outputZ", f"{upperarm_neg_1}.input1D[1]", force=True)

        upperarm_neg_2 = cmds.shadingNode(
            "condition", asUtility=True, name=f"hand_{lr}_upperArm_neg_2")
        self._created_nodes.append(upperarm_neg_2)
        cmds.setAttr(f"{upperarm_neg_2}.operation", 2)
        cmds.connectAttr(f"{upperarm_neg_1}.output1D", f"{upperarm_neg_2}.colorIfTrueR", force=True)
        cmds.connectAttr(f"{upperarm_neg_1}.output1D", f"{upperarm_neg_2}.firstTerm", force=True)
        cmds.connectAttr(f"{local_cal_2}.output1D", f"{upperarm_neg_2}.colorIfFalseR", force=True)
        cmds.connectAttr(f"{local_cal_2}.output1D", f"{upperarm_neg_2}.secondTerm", force=True)
        cmds.connectAttr(f"{upperarm_neg_2}.outColorR", f"{upperarm_dir_con}.colorIfTrueR", force=True)

        forearm_neg_1 = cmds.shadingNode(
            "plusMinusAverage", asUtility=True, name=f"hand_{lr}_foreArm_neg_1")
        self._created_nodes.append(forearm_neg_1)
        cmds.connectAttr(f"{stretch_ratio}.outputX", f"{forearm_neg_1}.input1D[0]", force=True)
        cmds.connectAttr(f"{local_cal_1}.outputZ", f"{forearm_neg_1}.input1D[1]", force=True)

        forearm_neg_2 = cmds.shadingNode(
            "condition", asUtility=True, name=f"hand_{lr}_foreArm_neg_2")
        self._created_nodes.append(forearm_neg_2)
        cmds.setAttr(f"{forearm_neg_2}.secondTerm", 1)
        cmds.setAttr(f"{forearm_neg_2}.operation", 2)
        # upperArm과 달리 colorIfFalseR는 라이브 연결이 아니라 고정값
        # 1 — 원본 확인 결과 의도된 비대칭(upperArm_neg_2는
        # local_cal_2와 라이브 연결).
        cmds.setAttr(f"{forearm_neg_2}.colorIfFalseR", 1)
        cmds.connectAttr(f"{forearm_neg_1}.output1D", f"{forearm_neg_2}.colorIfTrueR", force=True)
        cmds.connectAttr(f"{forearm_neg_1}.output1D", f"{forearm_neg_2}.firstTerm", force=True)
        cmds.connectAttr(f"{forearm_neg_2}.outColorR", f"{forearm_dir_con}.colorIfTrueR", force=True)

        # POS 방향(Softness_Dir=Positive) — upperArm/foreArm.
        upperarm_pos_1 = cmds.shadingNode(
            "condition", asUtility=True, name=f"hand_{lr}_upperArm_pos_1")
        self._created_nodes.append(upperarm_pos_1)
        cmds.setAttr(f"{upperarm_pos_1}.secondTerm", 1)
        cmds.setAttr(f"{upperarm_pos_1}.operation", 2)
        cmds.connectAttr(f"{stretch_ratio}.outputX", f"{upperarm_pos_1}.firstTerm", force=True)
        cmds.connectAttr(f"{stretch_ratio}.outputX", f"{upperarm_pos_1}.colorIfTrueR", force=True)

        upperarm_pos_2 = cmds.shadingNode(
            "plusMinusAverage", asUtility=True, name=f"hand_{lr}_upperArm_pos_2")
        self._created_nodes.append(upperarm_pos_2)
        cmds.connectAttr(f"{upperarm_pos_1}.outColorR", f"{upperarm_pos_2}.input1D[0]", force=True)
        cmds.connectAttr(f"{local_cal_1}.outputY", f"{upperarm_pos_2}.input1D[1]", force=True)
        cmds.connectAttr(f"{upperarm_pos_2}.output1D", f"{upperarm_dir_con}.colorIfFalseR", force=True)

        forearm_pos_1 = cmds.shadingNode(
            "condition", asUtility=True, name=f"hand_{lr}_foreArm_pos_1")
        self._created_nodes.append(forearm_pos_1)
        cmds.setAttr(f"{forearm_pos_1}.secondTerm", 1)
        cmds.setAttr(f"{forearm_pos_1}.operation", 2)
        cmds.connectAttr(f"{stretch_ratio}.outputX", f"{forearm_pos_1}.firstTerm", force=True)
        cmds.connectAttr(f"{stretch_ratio}.outputX", f"{forearm_pos_1}.colorIfTrueR", force=True)

        forearm_pos_2 = cmds.shadingNode(
            "plusMinusAverage", asUtility=True, name=f"hand_{lr}_foreArm_pos_2")
        self._created_nodes.append(forearm_pos_2)
        cmds.connectAttr(f"{forearm_pos_1}.outColorR", f"{forearm_pos_2}.input1D[0]", force=True)
        cmds.connectAttr(f"{local_cal_1}.outputY", f"{forearm_pos_2}.input1D[1]", force=True)
        cmds.connectAttr(f"{forearm_pos_2}.output1D", f"{forearm_dir_con}.colorIfFalseR", force=True)

        # =============================================
        # C) Lock Elbow 사전 설정 — upperArm/PV/hand 로케이터.
        # =============================================
        _lk_upperarm = cmds.spaceLocator(name=f"Arm_IK_{lr}_upperArm_lockElbow_loc")[0]
        _lk_forearm = cmds.spaceLocator(name=f"Arm_IK_{lr}_foreArm_lockElbow_loc")[0]
        _lk_hand = cmds.spaceLocator(name=f"Arm_IK_{lr}_hand_lockElbow_loc")[0]
        for _loc in (_lk_upperarm, _lk_forearm, _lk_hand):
            self._created_nodes.append(_loc)
        cmds.matchTransform(_lk_upperarm, root_name)
        if cmds.objExists(pv_ctrl):
            cmds.matchTransform(_lk_forearm, pv_ctrl)
        cmds.matchTransform(_lk_hand, end_name)

        cmds.select([_lk_upperarm, _lk_forearm, _lk_hand])
        _lockelbow_grp = cmds.group(name=f"Arm_{lr}_IK_lockElbow_loc_offset")
        self._created_nodes.append(_lockelbow_grp)
        if cmds.objExists("rig_GRP"):
            cmds.parent(_lockelbow_grp, "rig_GRP")

        _lk_upper_dist = cmds.shadingNode(
            "distanceBetween", asUtility=True, name=f"Arm_{lr}_IK_lockElbow_upper")
        self._created_nodes.append(_lk_upper_dist)
        cmds.connectAttr(f"{_lk_upperarm}.worldMatrix[0]", f"{_lk_upper_dist}.inMatrix1", force=True)
        cmds.connectAttr(f"{_lk_forearm}.worldMatrix[0]", f"{_lk_upper_dist}.inMatrix2", force=True)

        _lk_lower_dist = cmds.shadingNode(
            "distanceBetween", asUtility=True, name=f"Arm_{lr}_IK_lockElbow_lower")
        self._created_nodes.append(_lk_lower_dist)
        cmds.connectAttr(f"{_lk_forearm}.worldMatrix[0]", f"{_lk_lower_dist}.inMatrix1", force=True)
        cmds.connectAttr(f"{_lk_hand}.worldMatrix[0]", f"{_lk_lower_dist}.inMatrix2", force=True)

        if cmds.objExists(_upperarm_current_driver):
            _c = cmds.parentConstraint(_upperarm_current_driver, _lk_upperarm,
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)
        if cmds.objExists(pv_ctrl):
            _c = cmds.parentConstraint(pv_ctrl, _lk_forearm, maintainOffset=True)[0]
            self._created_nodes.append(_c)
        _c = cmds.parentConstraint(ik_ctrl, _lk_hand, maintainOffset=True)[0]
        self._created_nodes.append(_c)

        if not cmds.objExists("Arm_forLockElbow_loc_ratio"):
            _ratio_grp = cmds.group(empty=True, name="Arm_forLockElbow_loc_ratio")
            self._created_nodes.append(_ratio_grp)
            if cmds.objExists("rig_GRP"):
                cmds.parent(_ratio_grp, "rig_GRP")

        if not cmds.attributeQuery(f"{lr}_upper", node="Arm_forLockElbow_loc_ratio", exists=True):
            cmds.addAttr("Arm_forLockElbow_loc_ratio", longName=f"{lr}_upper",
                         attributeType="double", defaultValue=0)
            cmds.setAttr(f"Arm_forLockElbow_loc_ratio.{lr}_upper", edit=True, keyable=True)
        if not cmds.attributeQuery(f"{lr}_lower", node="Arm_forLockElbow_loc_ratio", exists=True):
            cmds.addAttr("Arm_forLockElbow_loc_ratio", longName=f"{lr}_lower",
                         attributeType="double", defaultValue=0)
            cmds.setAttr(f"Arm_forLockElbow_loc_ratio.{lr}_lower", edit=True, keyable=True)

        # =============================================
        # D) Lock Elbow 계산.
        # =============================================
        _gs_src = self._resolve_global_scale_source()

        lockelbow_globalscale = cmds.shadingNode(
            "multiplyDivide", asUtility=True, name=f"hand_{lr}_lockElbow_grobalScale")
        self._created_nodes.append(lockelbow_globalscale)
        cmds.setAttr(f"{lockelbow_globalscale}.operation", 2)
        cmds.connectAttr(f"{_lk_upper_dist}.distance",
                         f"{lockelbow_globalscale}.input1X", force=True)
        cmds.connectAttr(f"{_lk_lower_dist}.distance",
                         f"{lockelbow_globalscale}.input1Y", force=True)
        if _gs_src:
            cmds.connectAttr(f"{_gs_src}.Global_Scale",
                             f"{lockelbow_globalscale}.input2X", force=True)
            cmds.connectAttr(f"{_gs_src}.Global_Scale",
                             f"{lockelbow_globalscale}.input2Y", force=True)

        lockelbow_posneg = cmds.shadingNode(
            "multiplyDivide", asUtility=True, name=f"hand_{lr}_lockElbow_posNeg")
        self._created_nodes.append(lockelbow_posneg)
        cmds.connectAttr(f"{lockelbow_globalscale}.outputX",
                         f"{lockelbow_posneg}.input1X", force=True)
        cmds.connectAttr(f"{lockelbow_globalscale}.outputY",
                         f"{lockelbow_posneg}.input1Y", force=True)

        twist_lk_ratio = cmds.shadingNode(
            "multiplyDivide", asUtility=True, name=f"hand_{lr}_twist_LK_ratio")
        self._created_nodes.append(twist_lk_ratio)
        _tx_forearm = cmds.getAttr(f"{forearm_cb}.t{_forearm_axis_lower}")
        cmds.setAttr(f"{twist_lk_ratio}.input2X", _tx_forearm)
        _tx_hand = cmds.getAttr(f"{hand_cb}.t{_hand_axis_lower}")
        cmds.setAttr(f"{twist_lk_ratio}.input2Y", _tx_hand)
        cmds.connectAttr(f"{lockelbow_posneg}.outputX", f"{twist_lk_ratio}.input1X", force=True)
        cmds.connectAttr(f"{lockelbow_posneg}.outputY", f"{twist_lk_ratio}.input1Y", force=True)
        cmds.setAttr(f"{twist_lk_ratio}.operation", 2)

        lockelbow_def_bc = cmds.shadingNode(
            "blendColors", asUtility=True, name=f"hand_{lr}_lockElbow_def_bc")
        self._created_nodes.append(lockelbow_def_bc)
        cmds.setAttr(f"{lockelbow_def_bc}.color2R", _tx_forearm)
        cmds.setAttr(f"{lockelbow_def_bc}.color2G", _tx_hand)
        cmds.connectAttr(f"{lockelbow_posneg}.outputX", f"{lockelbow_def_bc}.color1R", force=True)
        cmds.connectAttr(f"{lockelbow_posneg}.outputY", f"{lockelbow_def_bc}.color1G", force=True)
        cmds.connectAttr(f"{ik_ctrl}.Lock_elbow", f"{lockelbow_def_bc}.blender", force=True)

        cmds.connectAttr(f"{twist_lk_ratio}.outputX",
                         f"Arm_forLockElbow_loc_ratio.{lr}_upper", force=True)
        cmds.connectAttr(f"{twist_lk_ratio}.outputY",
                         f"Arm_forLockElbow_loc_ratio.{lr}_lower", force=True)

        self._log(tr("빌드: Arm Stretch/Softness/LockElbow 계산 ({p0})", p0=side))

        # ── Limb Squash (1단계 — 기본 계산 + CopyBone_IK 연결) ──
        if getattr(self, "_squash_enabled", False):
            # lockElbow_bc.outputR/G(기존 Stretch 시스템이 이미 계산해둔
            # upperArm/foreArm 늘어남 비율)를 -1제곱(역수, 부피 보존
            # 공식)해서 기본 Squash 값을 만들고, Set_CTRL.Squash로 온/
            # 오프한다. 업벡터(_axis)는 새로 감지하지 않고 이 함수가
            # 이미 계산해둔 값을 그대로 재사용 — 나머지 두 축에만 적용
            # (하드코딩 금지 원칙).
            set_ctrl = f"{self._get_limb_guide_prefix('arm', side)}_{lr}_Set_CTRL"
            _other_axes = [a for a in ("X", "Y", "Z") if a != _axis]
            # foreArm 쪽 연결은 foreArm 자신의 독립 축(_forearm_axis)
            # 기준으로 나머지 두 축을 따로 계산한다 — LockElbow와
            # 동일한 원칙.
            _forearm_other_axes = [a for a in ("X", "Y", "Z") if a != _forearm_axis]

            squash_ik_squash = cmds.shadingNode(
                "multiplyDivide", asUtility=True, name=f"hand_{lr}_squash_IK_Squash")
            self._created_nodes.append(squash_ik_squash)
            cmds.setAttr(f"{squash_ik_squash}.operation", 3)
            cmds.setAttr(f"{squash_ik_squash}.input2X", -1)
            cmds.setAttr(f"{squash_ik_squash}.input2Y", -1)
            cmds.connectAttr(f"{lockelbow_bc}.outputR",
                             f"{squash_ik_squash}.input1X", force=True)
            cmds.connectAttr(f"{lockelbow_bc}.outputG",
                             f"{squash_ik_squash}.input1Y", force=True)

            squash_onoff = cmds.shadingNode(
                "blendColors", asUtility=True, name=f"hand_{lr}_squash_OnOff")
            self._created_nodes.append(squash_onoff)
            cmds.setAttr(f"{squash_onoff}.color2R", 1)
            cmds.setAttr(f"{squash_onoff}.color2G", 1)
            cmds.setAttr(f"{squash_onoff}.color2B", 1)
            cmds.connectAttr(f"{squash_ik_squash}.outputX",
                             f"{squash_onoff}.color1R", force=True)
            cmds.connectAttr(f"{squash_ik_squash}.outputY",
                             f"{squash_onoff}.color1G", force=True)
            if cmds.objExists(f"{set_ctrl}.Squash"):
                cmds.connectAttr(f"{set_ctrl}.Squash",
                                 f"{squash_onoff}.blender", force=True)
            else:
                self._log(
                    tr("Arm Squash: {p0}.Squash를 찾지 못해 {p1}.blender 연결 건너뜀", p0=set_ctrl, p1=squash_onoff)
                )

            _forearm_cb = f"{mid_base}_CopyBone_IK_{lr}"
            _vo_settings = getattr(self, "_arm_volume_offset_settings", {}).get(side, {})

            if not _vo_settings.get("enabled"):
                # IK Volume Offset 비활성 — 기본 Squash 값을 그대로
                # CopyBone_IK에 직결. upperArm/foreArm 각자 자기
                # 자신의 축 기준 나머지 두 축에 연결(LockElbow와 동일한 원칙).
                for _oa in _other_axes:
                    cmds.connectAttr(f"{squash_onoff}.outputR",
                                     f"{upperarm_cb}.scale{_oa}", force=True)
                for _oa in _forearm_other_axes:
                    cmds.connectAttr(f"{squash_onoff}.outputG",
                                     f"{_forearm_cb}.scale{_oa}", force=True)
            else:
                # IK Volume Offset 활성 — Volume_offset_upper/lower(1을
                # 뺀 델타, plusMinusAverage 하나로 단순화 — 원본에 있던 condition+plus+minus 3중 구조는 실제로는
                # 완전히 같은 값을 계산하는 불필요한 중복이었다고 확인해
                # 줌)를 IKFK로 가중치 적용한 뒤, 기본 Squash 값에 더하고
                # clamp(0.1~10, 어트리뷰트 자체의 min/max와는 별개의
                # 고정 안전 범위)로 제한해서 CopyBone_IK에 연결한다.
                for _label, _cb_name, _output_ch, _offset_attr, _oa_list in (
                    ("upperArm", upperarm_cb, "outputR", "Volume_offset_upper",
                     _other_axes),
                    ("foreArm", _forearm_cb, "outputG", "Volume_offset_lower",
                     _forearm_other_axes),
                ):
                    _delta_pm = cmds.shadingNode(
                        "plusMinusAverage", asUtility=True,
                        name=f"hand_{lr}_{_label}_VolumeOffset_delta_pm")
                    self._created_nodes.append(_delta_pm)
                    cmds.setAttr(f"{_delta_pm}.operation", 2)
                    cmds.setAttr(f"{_delta_pm}.input1D[1]", 1)
                    _offset_full = f"{ik_ctrl}.{_offset_attr}"
                    if cmds.objExists(_offset_full):
                        cmds.connectAttr(_offset_full,
                                         f"{_delta_pm}.input1D[0]", force=True)
                    else:
                        self._log(
                            tr("Arm Squash: {p0}을 찾지 못해 {p1} 연결 건너뜀", p0=_offset_full, p1=_delta_pm)
                        )

                    _bc_ikfk = cmds.shadingNode(
                        "blendColors", asUtility=True,
                        name=f"hand_{lr}_{_label}_VolumeOffset_bc_IKFK")
                    self._created_nodes.append(_bc_ikfk)
                    cmds.setAttr(f"{_bc_ikfk}.color2R", 0)
                    cmds.connectAttr(f"{_delta_pm}.output1D",
                                     f"{_bc_ikfk}.color1R", force=True)
                    if cmds.objExists(f"{set_ctrl}.IKFK"):
                        cmds.connectAttr(f"{set_ctrl}.IKFK",
                                         f"{_bc_ikfk}.blender", force=True)

                    _combine_pm = cmds.shadingNode(
                        "plusMinusAverage", asUtility=True,
                        name=f"hand_{lr}_{_label}_VolumeOffset_combine_pm")
                    self._created_nodes.append(_combine_pm)
                    cmds.connectAttr(f"{squash_onoff}.{_output_ch}",
                                     f"{_combine_pm}.input1D[0]", force=True)
                    cmds.connectAttr(f"{_bc_ikfk}.outputR",
                                     f"{_combine_pm}.input1D[1]", force=True)

                    _clamp = cmds.shadingNode(
                        "clamp", asUtility=True,
                        name=f"hand_{lr}_{_label}_VolumeOffset_clamp")
                    self._created_nodes.append(_clamp)
                    cmds.setAttr(f"{_clamp}.minR", 0.1)
                    cmds.setAttr(f"{_clamp}.maxR", 10)
                    cmds.connectAttr(f"{_combine_pm}.output1D",
                                     f"{_clamp}.inputR", force=True)

                    for _oa in _oa_list:
                        cmds.connectAttr(f"{_clamp}.outputR",
                                         f"{_cb_name}.scale{_oa}", force=True)

            self._log(tr("빌드: Arm Squash 1단계(CopyBone_IK) 완료 ({p0})", p0=side))

            # ── Limb Squash (2단계-B — Twist 없음, Sub_noTwist 체인) ──
            # Twist 있음 케이스(_build_arm_twist)와 완전히 같은 원리인데,
            # 대상이 Sub_noTwist_1/2 체인 하나씩뿐이라 여기(Stretch
            # 함수 안, bc_IKFK가 이미 만들어진 지점)에서 처리한다 —
            # _no_twist_stretch(Sub_noTwist 블록)가 이 함수 앞부분에서
            # 이미 실행돼서 hand_{lr}_stretch_Upper/Lower_ratio가 존재
            # 한다면(즉 Twist 없음+Calf/ForeArm IK 켜짐), 그 비율을
            # 재사용해 Squash를 계산하고 Sub_noTwist의 나머지 두 축에
            # 연결한다.
            _nt_upper_ratio = f"hand_{lr}_stretch_Upper_ratio"
            _nt_lower_ratio = f"hand_{lr}_stretch_Lower_ratio"
            if cmds.objExists(_nt_upper_ratio) and cmds.objExists(_nt_lower_ratio):
                _sub1_cb = f"Sub_noTwist_1_{root_base}_CopyBone_IK_{lr}"
                _sub2_cb = f"Sub_noTwist_2_{mid_base}_CopyBone_IK_{lr}"
                for _label, _ratio_node, _sub_cb, _oa_list in (
                    ("upperArm", _nt_upper_ratio, _sub1_cb, _other_axes),
                    ("foreArm", _nt_lower_ratio, _sub2_cb, _forearm_other_axes),
                ):
                    _sq_ratio = cmds.shadingNode(
                        "multiplyDivide", asUtility=True,
                        name=f"Arm_{lr}_IK_Squash_twist{_label}_ratio")
                    self._created_nodes.append(_sq_ratio)
                    cmds.setAttr(f"{_sq_ratio}.operation", 3)
                    cmds.setAttr(f"{_sq_ratio}.input2X", -1)
                    cmds.connectAttr(f"{_ratio_node}.outputX",
                                     f"{_sq_ratio}.input1X", force=True)

                    _sq_onoff = cmds.shadingNode(
                        "blendColors", asUtility=True,
                        name=f"Arm_{lr}_IK_Squash_twist{_label}_OnOff")
                    self._created_nodes.append(_sq_onoff)
                    cmds.setAttr(f"{_sq_onoff}.color2R", 1)
                    cmds.setAttr(f"{_sq_onoff}.color2G", 1)
                    cmds.setAttr(f"{_sq_onoff}.color2B", 1)
                    cmds.connectAttr(f"{_sq_ratio}.outputX",
                                     f"{_sq_onoff}.color1R", force=True)
                    if cmds.objExists(f"{set_ctrl}.Squash"):
                        cmds.connectAttr(f"{set_ctrl}.Squash",
                                         f"{_sq_onoff}.blender", force=True)

                    _bc_ikfk_name = f"hand_{lr}_{_label}_VolumeOffset_bc_IKFK"
                    _combine_pm = cmds.shadingNode(
                        "plusMinusAverage", asUtility=True,
                        name=f"Arm_{lr}_IK_Squash_twist{_label}_combine_pm")
                    self._created_nodes.append(_combine_pm)
                    cmds.connectAttr(f"{_sq_onoff}.outputR",
                                     f"{_combine_pm}.input1D[0]", force=True)
                    if cmds.objExists(_bc_ikfk_name):
                        cmds.connectAttr(f"{_bc_ikfk_name}.outputR",
                                         f"{_combine_pm}.input1D[1]", force=True)

                    _sq_clamp = cmds.shadingNode(
                        "clamp", asUtility=True,
                        name=f"Arm_{lr}_IK_Squash_twist{_label}_clamp")
                    self._created_nodes.append(_sq_clamp)
                    cmds.setAttr(f"{_sq_clamp}.minR", 0.1)
                    cmds.setAttr(f"{_sq_clamp}.maxR", 10)
                    cmds.connectAttr(f"{_combine_pm}.output1D",
                                     f"{_sq_clamp}.inputR", force=True)

                    if cmds.objExists(_sub_cb):
                        for _oa in _oa_list:
                            cmds.connectAttr(f"{_sq_clamp}.outputR",
                                             f"{_sub_cb}.scale{_oa}", force=True)
                    else:
                        self._log(
                            tr("Arm Squash(Sub_noTwist): {p0}을 찾지 못해 연결 건너뜀", p0=_sub_cb)
                        )

                self._log(tr("빌드: Arm Squash 2단계(Sub_noTwist) 완료 ({p0})", p0=side))

            # ── Limb Squash (3단계 — FK 연결) ──
            # Twist 유무와 무관하게 항상 동일하게 적용(CopyBone_FK는
            # 항상 존재). FK_CTRL의 업벡터(_axis) 스케일을 읽어서
            # -1제곱(역수)한 뒤, Squash 온/오프만 거쳐 CopyBone_FK의
            # 나머지 두 축에 연결한다 — Volume Offset 델타는 FK 쪽에는
            # 관여하지 않는다(제공된 스크립트 그대로 반영).
            _fk_ctrl_map = {"upperArm": f"{root_name}_FK_CTRL", "foreArm": f"{mid_name}_FK_CTRL"}
            _fk_cb_map = {"upperArm": f"{root_base}_CopyBone_FK_{lr}",
                         "foreArm": f"{mid_base}_CopyBone_FK_{lr}"}
            _fk_label_map = {"upperArm": "upper", "foreArm": "lower"}
            # label별로 자기 자신의 독립 축을 쓴다(upperArm은 _axis,
            # foreArm은 _forearm_axis)
            _fk_axis_map = {"upperArm": (_axis, _other_axes),
                           "foreArm": (_forearm_axis, _forearm_other_axes)}

            for _label, _fk_ctrl in _fk_ctrl_map.items():
                _short_label = _fk_label_map[_label]
                _fk_cb = _fk_cb_map[_label]
                _label_axis, _label_other_axes = _fk_axis_map[_label]
                if not cmds.objExists(_fk_ctrl):
                    self._log(
                        tr("Arm Squash(FK): {p0}을 찾지 못해 {p1} FK Squash 연결 건너뜀", p0=_fk_ctrl, p1=_label)
                    )
                    continue

                _fk_squash = cmds.shadingNode(
                    "multiplyDivide", asUtility=True,
                    name=f"Arm_{_short_label}_{lr}_squash_FK_Squash")
                self._created_nodes.append(_fk_squash)
                cmds.setAttr(f"{_fk_squash}.operation", 3)
                cmds.setAttr(f"{_fk_squash}.input2X", -1)
                cmds.setAttr(f"{_fk_squash}.input2Y", -1)
                cmds.connectAttr(f"{_fk_ctrl}.scale{_label_axis}",
                                 f"{_fk_squash}.input1X", force=True)

                _fk_onoff = cmds.shadingNode(
                    "blendColors", asUtility=True,
                    name=f"Arm_{_short_label}_{lr}_squash_FK_OnOff")
                self._created_nodes.append(_fk_onoff)
                cmds.setAttr(f"{_fk_onoff}.color2R", 1)
                cmds.setAttr(f"{_fk_onoff}.color2G", 1)
                cmds.setAttr(f"{_fk_onoff}.color2B", 1)
                cmds.connectAttr(f"{_fk_squash}.outputX",
                                 f"{_fk_onoff}.color1R", force=True)
                if cmds.objExists(f"{set_ctrl}.Squash"):
                    cmds.connectAttr(f"{set_ctrl}.Squash",
                                     f"{_fk_onoff}.blender", force=True)

                if cmds.objExists(_fk_cb):
                    for _oa in _label_other_axes:
                        cmds.connectAttr(f"{_fk_onoff}.outputR",
                                         f"{_fk_cb}.scale{_oa}", force=True)
                else:
                    self._log(
                        tr("Arm Squash(FK): {p0}을 찾지 못해 {p1} CopyBone_FK 연결 건너뜀", p0=_fk_cb, p1=_label)
                    )

            self._log(tr("빌드: Arm Squash 3단계(FK) 완료 ({p0})", p0=side))

    def _build_arm_length_offset(self, side: str) -> None:
        """IK Length Offset Upper/Lower — Leg와 완전히 같은 구조.
        활성화 토글(enabled)은 Leg와 전역 공유하지만, Upper/Lower
        min/max 값 자체는 self._arm_length_offset_settings(Arm 탭
        독립)에서 가져온다 — Leg 값을 그대로 빌려 쓰지 않는다.
        Length Offset이 꺼져 있으면 stretch_OnOff 결과를 CopyBone_IK
        에 직결한다."""
        lr = side.lower()
        ik_ctrl = f"{self._get_limb_bone_names('arm', side)[2]}_IK_CTRL"
        if not cmds.objExists(ik_ctrl):
            self._log(tr("Arm Length Offset: {p0}을 찾지 못해 건너뜀", p0=ik_ctrl))
            return
        stretch_onoff = f"hand_{lr}_stretch_OnOff"
        if not cmds.objExists(stretch_onoff):
            self._log(
                tr("Arm Length Offset: {p0}을 찾지 못해 건너뜀 (Stretch/Softness/LockElbow가 먼저 빌드되어야 함)", p0=stretch_onoff)
            )
            return

        # upperArm의 primary 축 문자(X/Y/Z) — 하드코딩된 X 대신 동적 사용.
        _primary = getattr(self, f"_arm_upperarm_axis_primary_{side}", None)
        _axis = _primary[-1] if _primary else "X"
        # 아래팔은 아래팔 축 — 다른 단계와 같은 원칙: 관절별
        # 축 감지가 켜져 있으면 아래팔 자기 축, 꺼져 있으면 위팔 축 그대로.
        # 예전엔 아래팔에도 위팔 축을 써서, 두 축이 다른 리그에선 아래팔의 엉뚱한
        # 축(두께)이 늘어날 수 있었다.
        if getattr(self, "_arm_per_joint_axis_enabled", False):
            _fa_p = getattr(self, f"_arm_joint_axis_primary_{side}_forearm", None)
            _mid_axis = _fa_p[-1] if _fa_p else _axis
        else:
            _mid_axis = _axis

        # CopyBone_IK 이름은 실제 뼈 이름 기반.
        root_base, mid_base, _end_base = self._get_limb_copybone_base_names("arm", side)

        _lo_settings = self._arm_length_offset_settings.get(side)
        if not _lo_settings or not _lo_settings.get("enabled"):
            self._log(tr("Arm Length Offset: 비활성화 상태 — 직결 연결로 대체 ({p0})", p0=side))
            _upperarm_cb_direct = f"{root_base}_CopyBone_IK_{lr}"
            _forearm_cb_direct = f"{mid_base}_CopyBone_IK_{lr}"
            if cmds.objExists(_upperarm_cb_direct):
                cmds.connectAttr(f"{stretch_onoff}.outputR",
                                 f"{_upperarm_cb_direct}.scale{_axis}", force=True)
            if cmds.objExists(_forearm_cb_direct):
                cmds.connectAttr(f"{stretch_onoff}.outputG",
                                 f"{_forearm_cb_direct}.scale{_mid_axis}", force=True)
            return

        set_ctrl = f"{self._get_limb_guide_prefix('arm', side)}_{lr}_Set_CTRL"
        if not cmds.objExists(set_ctrl):
            self._log(tr("Arm Length Offset: {p0}을 찾지 못해 건너뜀", p0=set_ctrl))
            return

        upperarm_pm = cmds.shadingNode(
            "plusMinusAverage", asUtility=True,
            name=f"hand_{lr}_upperArm_LengthOffsetUpper_pm")
        self._created_nodes.append(upperarm_pm)
        forearm_pm = cmds.shadingNode(
            "plusMinusAverage", asUtility=True,
            name=f"hand_{lr}_foreArm_LengthOffsetLower_pm")
        self._created_nodes.append(forearm_pm)

        upperarm_plus = cmds.shadingNode(
            "plusMinusAverage", asUtility=True,
            name=f"hand_{lr}_upperArm_LengthOffsetUpper_pm_local_plus")
        self._created_nodes.append(upperarm_plus)
        forearm_plus = cmds.shadingNode(
            "plusMinusAverage", asUtility=True,
            name=f"hand_{lr}_foreArm_LengthOffsetLower_pm_local_plus")
        self._created_nodes.append(forearm_plus)

        upperarm_minus = cmds.shadingNode(
            "plusMinusAverage", asUtility=True,
            name=f"hand_{lr}_upperArm_LengthOffsetUpper_pm_local_minus")
        self._created_nodes.append(upperarm_minus)
        forearm_minus = cmds.shadingNode(
            "plusMinusAverage", asUtility=True,
            name=f"hand_{lr}_foreArm_LengthOffsetLower_pm_local_minus")
        self._created_nodes.append(forearm_minus)

        upperarm_con = cmds.shadingNode(
            "condition", asUtility=True,
            name=f"hand_{lr}_upperArm_LengthOffsetUpper_con")
        self._created_nodes.append(upperarm_con)
        forearm_con = cmds.shadingNode(
            "condition", asUtility=True,
            name=f"hand_{lr}_foreArm_LengthOffsetLower_con")
        self._created_nodes.append(forearm_con)

        cmds.setAttr(f"{upperarm_con}.operation", 2)
        cmds.setAttr(f"{forearm_con}.operation", 2)
        cmds.setAttr(f"{upperarm_con}.firstTerm", 1)
        cmds.setAttr(f"{forearm_con}.firstTerm", 1)
        cmds.connectAttr(f"{ik_ctrl}.Length_offset_upper",
                         f"{upperarm_con}.firstTerm", force=True)
        cmds.connectAttr(f"{ik_ctrl}.Length_offset_lower",
                         f"{forearm_con}.firstTerm", force=True)

        cmds.setAttr(f"{upperarm_plus}.operation", 2)
        cmds.setAttr(f"{forearm_plus}.operation", 2)
        cmds.setAttr(f"{upperarm_minus}.operation", 2)
        cmds.setAttr(f"{forearm_minus}.operation", 2)
        cmds.setAttr(f"{upperarm_plus}.input1D[1]", 1)
        cmds.setAttr(f"{forearm_plus}.input1D[1]", 1)
        cmds.setAttr(f"{upperarm_minus}.input1D[1]", 1)
        cmds.setAttr(f"{forearm_minus}.input1D[1]", 1)

        cmds.connectAttr(f"{ik_ctrl}.Length_offset_upper",
                         f"{upperarm_plus}.input1D[0]", force=True)
        cmds.connectAttr(f"{ik_ctrl}.Length_offset_upper",
                         f"{upperarm_minus}.input1D[0]", force=True)
        cmds.connectAttr(f"{ik_ctrl}.Length_offset_lower",
                         f"{forearm_plus}.input1D[0]", force=True)
        cmds.connectAttr(f"{ik_ctrl}.Length_offset_lower",
                         f"{forearm_minus}.input1D[0]", force=True)

        cmds.connectAttr(f"{upperarm_plus}.output1D",
                         f"{upperarm_con}.colorIfTrueR", force=True)
        cmds.connectAttr(f"{upperarm_minus}.output1D",
                         f"{upperarm_con}.colorIfFalseR", force=True)
        cmds.connectAttr(f"{forearm_plus}.output1D",
                         f"{forearm_con}.colorIfTrueR", force=True)
        cmds.connectAttr(f"{forearm_minus}.output1D",
                         f"{forearm_con}.colorIfFalseR", force=True)

        upperarm_bc_ikfk = cmds.shadingNode(
            "blendColors", asUtility=True,
            name=f"hand_{lr}_upperArm_LengthOffsetUpper_bc_IKFK")
        self._created_nodes.append(upperarm_bc_ikfk)
        forearm_bc_ikfk = cmds.shadingNode(
            "blendColors", asUtility=True,
            name=f"hand_{lr}_foreArm_LengthOffsetLower_bc_IKFK")
        self._created_nodes.append(forearm_bc_ikfk)

        cmds.setAttr(f"{upperarm_bc_ikfk}.color2R", 0)
        cmds.setAttr(f"{forearm_bc_ikfk}.color2R", 0)
        cmds.connectAttr(f"{set_ctrl}.IKFK", f"{upperarm_bc_ikfk}.blender", force=True)
        cmds.connectAttr(f"{set_ctrl}.IKFK", f"{forearm_bc_ikfk}.blender", force=True)
        cmds.connectAttr(f"{upperarm_con}.outColorR",
                         f"{upperarm_bc_ikfk}.color1R", force=True)
        cmds.connectAttr(f"{forearm_con}.outColorR",
                         f"{forearm_bc_ikfk}.color1R", force=True)

        cmds.connectAttr(f"{stretch_onoff}.outputR",
                         f"{upperarm_pm}.input1D[0]", force=True)
        cmds.connectAttr(f"{upperarm_bc_ikfk}.outputR",
                         f"{upperarm_pm}.input1D[1]", force=True)
        cmds.connectAttr(f"{stretch_onoff}.outputG",
                         f"{forearm_pm}.input1D[0]", force=True)
        cmds.connectAttr(f"{forearm_bc_ikfk}.outputR",
                         f"{forearm_pm}.input1D[1]", force=True)

        _upperarm_cb = f"{root_base}_CopyBone_IK_{lr}"
        _forearm_cb = f"{mid_base}_CopyBone_IK_{lr}"
        if cmds.objExists(_upperarm_cb):
            cmds.connectAttr(f"{upperarm_pm}.output1D",
                             f"{_upperarm_cb}.scale{_axis}", force=True)
        if cmds.objExists(_forearm_cb):
            cmds.connectAttr(f"{forearm_pm}.output1D",
                             f"{_forearm_cb}.scale{_mid_axis}", force=True)

        self._log(tr("빌드: Arm IK Length Offset Upper/Lower ({p0})", p0=side))

    def _build_arm_pole_vector_curve(self, side: str) -> None:
        """PoleVector_Visibility — Leg와 완전히 같은 전역 토글
        (self._leg_pv_curve_enabled) 공유. hand_PV_IK_CTRL과
        foreArm_l(실제 뼈) 사이를 잇는 가이드용 커브를 만든다.
        Leg와 달리 색상 상속 로직은 없다(불필요하다고 확인됨)."""
        if not self._leg_pv_curve_enabled:
            self._log(tr("Arm PoleVector Curve: 비활성화 상태라 건너뜀 ({p0})", p0=side))
            return

        lr = side.lower()
        LR = side
        pv_ctrl = f"{self._get_limb_guide_prefix('arm', side)}_PV_{lr}_IK_CTRL"
        # mid(foreArm)의 자체 IK CTRL은 실제 조인트 이름 기반(root/mid
        # 의 자체 IK CTRL과 동일 원칙) — guide_prefix 아님.
        _root_name, mid_name, _end_name = self._get_limb_bone_names("arm", side)
        forearm_ik_ctrl = f"{mid_name}_IK_CTRL"
        forearm_bone = mid_name
        set_ctrl = f"{self._get_limb_guide_prefix('arm', side)}_{lr}_Set_CTRL"
        if not (cmds.objExists(pv_ctrl) and cmds.objExists(forearm_bone)
                and cmds.objExists(set_ctrl)):
            self._log(
                tr("Arm PoleVector Curve: {p0}/{p1}/{p2} 중 하나를 찾지 못해 건너뜀", p0=pv_ctrl, p1=forearm_bone, p2=set_ctrl)
            )
            return
        _forearm_pos_ref = (forearm_ik_ctrl if cmds.objExists(forearm_ik_ctrl)
                            else forearm_bone)

        curve_name = f"{LR}_arm_PoleVector_curve"
        if cmds.objExists(curve_name):
            self._log(tr("Arm PoleVector Curve: {p0}이 이미 있어 건너뜀", p0=curve_name))
            return

        _tmp_curve = cmds.curve(degree=1, point=[(0, 0, 0), (1, 0, 0)])
        _cv0_clu = cmds.cluster(f"{_tmp_curve}.cv[0]")[1]
        _cv1_clu = cmds.cluster(f"{_tmp_curve}.cv[1]")[1]
        cmds.matchTransform(_cv0_clu, pv_ctrl)
        cmds.matchTransform(_cv1_clu, _forearm_pos_ref)

        _final_curve = cmds.duplicate(_tmp_curve, name=curve_name)[0]

        cmds.select(clear=True)
        jnt1 = cmds.joint(position=(0, 0, 0))
        cmds.select(clear=True)
        jnt2 = cmds.joint(position=(0, 0, 0))
        jnt1 = cmds.rename(jnt1, f"{LR}_arm_PoleVector_curve_jnt_1")
        jnt2 = cmds.rename(jnt2, f"{LR}_arm_PoleVector_curve_jnt_2")
        cmds.matchTransform(jnt1, _cv0_clu)
        cmds.matchTransform(jnt2, _cv1_clu)

        cmds.delete(_cv0_clu, _cv1_clu, _tmp_curve)

        cmds.select([jnt1, jnt2, _final_curve])
        cmds.skinCluster(
            toSelectedBones=True, bindMethod=0, skinMethod=0,
            normalizeWeights=1, weightDistribution=0,
            obeyMaxInfluences=True, removeUnusedInfluence=False,
        )

        cmds.select([jnt1, jnt2, _final_curve])
        _grp = cmds.group(name=f"{LR}_Arm_PoleVector_curve_offset")
        self._created_nodes.append(_grp)
        self._created_nodes.append(jnt1)
        self._created_nodes.append(jnt2)
        self._created_nodes.append(_final_curve)

        # _grp(offset, 기존 내용 그대로)을 새 빈 그룹(월드 원점에
        # 기즈모 위치)으로 한 번 더 감싼다 — upperArm_l_IK_CTRL_GRP
        # 를 만들 때와 동일한 원칙.
        _pv_curve_grp = cmds.group(
            empty=True, name=f"{LR}_Arm_PoleVector_curve_GRP")
        self._created_nodes.append(_pv_curve_grp)
        cmds.parent(_grp, _pv_curve_grp)
        if cmds.objExists("rig_GRP"):
            cmds.parent(_pv_curve_grp, "rig_GRP")

        cmds.connectAttr(f"{set_ctrl}.IKFK", f"{_grp}.visibility", force=True)

        cmds.setAttr(f"{jnt1}.visibility", 0)
        cmds.setAttr(f"{jnt2}.visibility", 0)

        _c = cmds.parentConstraint(pv_ctrl, jnt1, maintainOffset=True)[0]
        self._created_nodes.append(_c)
        _c = cmds.parentConstraint(forearm_bone, jnt2, maintainOffset=True)[0]
        self._created_nodes.append(_c)

        if not cmds.attributeQuery("PoleVector_Curve", node=set_ctrl, exists=True):
            cmds.addAttr(set_ctrl, longName="PoleVector_Curve",
                         attributeType="long", min=0, max=1, defaultValue=1)
            cmds.setAttr(f"{set_ctrl}.PoleVector_Curve", edit=True, keyable=True)
            cmds.setAttr(f"{set_ctrl}.PoleVector_Curve", 1)
        cmds.connectAttr(f"{set_ctrl}.PoleVector_Curve",
                         f"{_final_curve}.visibility", force=True)

        cmds.setAttr(f"{_final_curve}.overrideEnabled", True)
        cmds.setAttr(f"{_final_curve}.overrideDisplayType", 1)
        _curve_shapes = cmds.listRelatives(_final_curve, shapes=True) or []
        for _cs in _curve_shapes:
            cmds.setAttr(f"{_cs}.overrideEnabled", True)
            cmds.setAttr(f"{_cs}.overrideDisplayType", 1)

        self._log(tr("빌드: Arm PoleVector Curve ({p0})", p0=side))

    def _build_arm_lockelbow_pv_scaleblend(self, side: str) -> None:
        """IK LockElbow, Pv CTRL Scale Blend — Leg의 LockKnee PV
        Scale과 완전히 같은 원리. 활성화 토글(enabled)은 Leg와 전역
        공유하지만, 배율 값 자체는 self._arm_lockelbow_scaleblend_
        factors(Arm 탭 독립)에서 가져온다 — Leg 값을 그대로 빌려
        쓰지 않는다. hand_PV_l_IK_offset_lockElbow_scaleBlend
        (_build_limb의 PV 계층 생성부에서 이미 만들어짐)가 타겟이다."""
        if not self._leg_lockknee_scaleblend_enabled:
            self._log(tr("Arm LockElbow/PV Scale Blend: 비활성화 상태라 건너뜀 ({p0})", p0=side))
            return

        lr = side.lower()
        ik_ctrl = f"{self._get_limb_bone_names('arm', side)[2]}_IK_CTRL"
        scaleblend_target = (
            f"{self._get_limb_guide_prefix('arm', side)}_PV_{lr}_IK_offset_"
            f"lockElbow_scaleBlend")
        if not cmds.objExists(ik_ctrl):
            self._log(tr("Arm LockElbow/PV Scale Blend: {p0}을 찾지 못해 건너뜀", p0=ik_ctrl))
            return
        if not cmds.objExists(scaleblend_target):
            self._log(
                tr("Arm LockElbow/PV Scale Blend: {p0}을 찾지 못해 건너뜀", p0=scaleblend_target)
            )
            return

        pv_scale_blend = cmds.shadingNode(
            "blendColors", asUtility=True,
            name=f"hand_{lr}_lockElbow_Pv_CTRL_scale_blend")
        self._created_nodes.append(pv_scale_blend)
        cmds.connectAttr(f"{ik_ctrl}.Lock_elbow",
                         f"{pv_scale_blend}.blender", force=True)
        _factor = self._arm_lockelbow_scaleblend_factors.get(side, 2.0)
        cmds.setAttr(f"{pv_scale_blend}.color1R", _factor)
        cmds.setAttr(f"{pv_scale_blend}.color1G", _factor)
        cmds.setAttr(f"{pv_scale_blend}.color1B", _factor)
        cmds.setAttr(f"{pv_scale_blend}.color2R", 1)
        cmds.setAttr(f"{pv_scale_blend}.color2G", 1)
        cmds.setAttr(f"{pv_scale_blend}.color2B", 1)
        cmds.connectAttr(f"{pv_scale_blend}.output",
                         f"{scaleblend_target}.scale", force=True)

        self._log(tr("빌드: Arm LockElbow PV Scale ({p0})", p0=side))

    def _build_arm_fkik_prtcon(self, side: str) -> None:
        """뼈 연결(lockElbow_def_bc→translate{axis}) + FK PrtCon +
        IK PrtCon(UpperArm/Elbow(ForeArm) IK CTRL 토글 분기 포함).
        Leg의 _build_leg_fkik_prtcon_and_scale과 완전히 같은 원리 —
        parentConstraint를 같은 타겟에 두 번(FK 먼저, IK 나중) 걸면
        가중치 어트리뷰트가 "{driver짧은이름}W{인덱스}"로 자동
        생성된다(FK=W0, IK=W1).

        UpperArm IK 꺼짐 → clavicle_l_CTRL이 upperArm__CopyBone_IK의
        대체 드라이버(Thigh IK 꺼짐 → Pelvis_CTRL과 동일 패턴).
        Elbow(ForeArm) IK 꺼짐 → foreArm__CopyBone_IK가 foreArm_l에
        직결("기존 방식", Calf IK 꺼짐과 동일 패턴). IKFK Scale
        Blend는 별도 함수(⑥)에서 다룬다."""
        lr = side.lower()
        ik_ctrl = f"{self._get_limb_bone_names('arm', side)[2]}_IK_CTRL"
        set_ctrl = f"{self._get_limb_guide_prefix('arm', side)}_{lr}_Set_CTRL"
        if not cmds.objExists(ik_ctrl) or not cmds.objExists(set_ctrl):
            self._log(tr("Arm FK/IK PrtCon: {p0}/{p1}을 찾지 못해 건너뜀", p0=ik_ctrl, p1=set_ctrl))
            return

        # upperArm의 primary 축 문자(X/Y/Z) — 하드코딩된 X 대신 동적 사용.
        _primary = getattr(self, f"_arm_upperarm_axis_primary_{side}", None)
        _axis = _primary[-1] if _primary else "X"

        # Limb 관절별 독립 축 감지(토글) — 켜져 있으면 foreArm/hand
        # 각자 자기 자신의 독립 캐시를 쓰고, 꺼져 있으면(기존 방식)
        # 셋 다 upperArm 기준 _axis를 그대로 broadcast한다(복원 안전망).
        if getattr(self, "_arm_per_joint_axis_enabled", False):
            _forearm_primary = getattr(
                self, f"_arm_joint_axis_primary_{side}_forearm", None)
            _forearm_axis = _forearm_primary[-1] if _forearm_primary else _axis
            _hand_primary = getattr(
                self, f"_arm_joint_axis_primary_{side}_hand", None)
            _hand_axis = _hand_primary[-1] if _hand_primary else _axis
        else:
            _forearm_axis = _axis
            _hand_axis = _axis

        # 실제 감지된 뼈 이름 — CopyBone/실제 뼈 참조/FK_CTRL/root-mid
        # 자체 IK CTRL 전부 이 기준으로 동적화한다(hand의 IK/PV/Set
        # CTRL 자체는 guide_prefix 기반이라 여기서는 안 건드림).
        root_name, mid_name, end_name = self._get_limb_bone_names("arm", side)
        root_base, mid_base, end_base = self._get_limb_copybone_base_names("arm", side)

        # =================================
        # 뼈 연결 — lockElbow_def_bc → translate{axis}. foreArm은
        # 자기 자신의 축(_forearm_axis), hand는 자기 자신의 축
        # (_hand_axis)으로 각각 연결한다 — upperArm 기준 단일 축을
        # broadcast하던 것에서 전환(실제로 발견된 문제).
        # =================================
        _lockelbow_bc = f"hand_{lr}_lockElbow_def_bc"
        _forearm_cb = f"{mid_base}_CopyBone_IK_{lr}"
        _hand_cb = f"{end_base}_CopyBone_IK_{lr}"
        if cmds.objExists(_lockelbow_bc):
            if cmds.objExists(_forearm_cb):
                cmds.connectAttr(f"{_lockelbow_bc}.outputR",
                                 f"{_forearm_cb}.translate{_forearm_axis}", force=True)
            if cmds.objExists(_hand_cb):
                cmds.connectAttr(f"{_lockelbow_bc}.outputG",
                                 f"{_hand_cb}.translate{_hand_axis}", force=True)

        # =================================
        # FK PrtCon 구간
        # =================================
        reverse_node = cmds.shadingNode(
            "reverse", asUtility=True, name=f"{self._get_limb_bone_names('arm', side)[2]}_reverse")
        self._created_nodes.append(reverse_node)
        cmds.connectAttr(f"{set_ctrl}.IKFK", f"{reverse_node}.inputX", force=True)

        _root_fk_ctrl = f"{root_name}_FK_CTRL"
        _mid_fk_ctrl = f"{mid_name}_FK_CTRL"
        _end_fk_ctrl = f"{end_name}_FK_CTRL"
        _root_cb_fk = f"{root_base}_CopyBone_FK_{lr}"
        _mid_cb_fk = f"{mid_base}_CopyBone_FK_{lr}"
        _end_cb_fk = f"{end_base}_CopyBone_FK_{lr}"

        cmds.connectAttr(f"{_root_fk_ctrl}.scale{_axis}",
                         f"{_root_cb_fk}.scale{_axis}", force=True)
        cmds.connectAttr(f"{_mid_fk_ctrl}.scale{_forearm_axis}",
                         f"{_mid_cb_fk}.scale{_forearm_axis}", force=True)
        cmds.connectAttr(f"{_end_fk_ctrl}.scale",
                         f"{_end_cb_fk}.scale", force=True)

        if cmds.objExists(self._clavicle_names(side)[0]):
            _c = cmds.parentConstraint(self._clavicle_names(side)[0],
                                       f"{root_name}_FK_offset_local",
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)
        _c = cmds.parentConstraint(_root_fk_ctrl,
                                   f"{mid_name}_FK_offset_local",
                                   maintainOffset=True)[0]
        self._created_nodes.append(_c)
        _c = cmds.parentConstraint(_mid_fk_ctrl,
                                   f"{end_name}_FK_offset_local",
                                   maintainOffset=True)[0]
        self._created_nodes.append(_c)

        _c = cmds.parentConstraint(_root_fk_ctrl, _root_cb_fk,
                                   maintainOffset=True)[0]
        self._created_nodes.append(_c)
        _c = cmds.parentConstraint(_mid_fk_ctrl, _mid_cb_fk,
                                   maintainOffset=True)[0]
        self._created_nodes.append(_c)
        _c = cmds.parentConstraint(_end_fk_ctrl, _end_cb_fk,
                                   maintainOffset=True)[0]
        self._created_nodes.append(_c)

        # =================================
        # Prt_loc 완충 구조 — Leg의 _build_leg_fkik_prtcon_and_scale과
        # 완전히 같은 원리(직접 설계, Leg에서 먼저 검증
        # 완료). upperArm/foreArm/hand(실제 바인드 스킨 뼈)에 FK/IK
        # 다중 타겟 블렌딩+maintainOffset을 직접 계산하면
        # orientConstraint offset이 쓰레기값으로 튀는 문제가 있었다
        # — FK/IK 블렌딩 자체를 CopyBone과 동일한 깨끗한 컨텍스트
        # (Arm_CopyBone_GRP 밑의 로케이터, Prt_loc)에서 먼저 끝내고,
        # 그 결과만 단순한 단일 소스 point+orient로 실제 뼈에
        # 전달한다.
        # =================================
        _prt_loc_root = f"{root_name}_Prt_loc"
        _prt_loc_mid = f"{mid_name}_Prt_loc"
        _prt_loc_end = f"{end_name}_Prt_loc"
        _arm_copybone_grp = "Arm_CopyBone_GRP"

        # Twist 본이 없는 스켈레톤(Mixamo 등)인지 — 아래 루프에서
        # mid(forearm) Prt_loc에 AutoRotate 널을 끼워넣을지 결정하는
        # 데 필요해서, 원래 이 함수 뒤쪽에 있던 계산을 여기로
        # 끌어올렸다(self._arm_twist_bones는
        # 이 시점에도 이미 준비되어 있어 순서상 문제없음).
        _upperarm_twists_chk = self._arm_twist_bones.get(side, {}).get("upperarm", [])
        _forearm_twists_chk = self._arm_twist_bones.get(side, {}).get("forearm", [])
        _no_twist = not (_upperarm_twists_chk or _forearm_twists_chk)
        # mid(forearm)의 AutoRotate 널을 루프 밖(아래 Prt_loc→Bone
        # constraint 부분)에서도 참조하기 위해 미리 선언해둔다.
        _mid_autorot_null = None

        for _loc_name, _src_bone in (
            (_prt_loc_root, root_name),
            (_prt_loc_mid, mid_name),
            (_prt_loc_end, end_name),
        ):
            _loc = cmds.spaceLocator(name=_loc_name)[0]
            self._created_nodes.append(_loc)
            # Prt_loc 자신의 로컬 트랜스폼을 깨끗하게(항상 identity)
            # 유지하기 위해, 실제 월드 위치/스케일은 감싸는 빈 그룹
            # (_Prt_loc_local)이 대신 떠안는다 — Leg의 Prt_loc과 완전히
            # 동일한 구조(직접 설계, Leg에서 먼저 검증 완료
            # 한 뒤 Arm에도 그대로 반영).
            _loc_local_grp = cmds.group(empty=True, name=f"{_loc_name}_local")
            self._created_nodes.append(_loc_local_grp)
            if cmds.objExists(_arm_copybone_grp):
                cmds.parent(_loc_local_grp, _arm_copybone_grp)
            cmds.parent(_loc, _loc_local_grp)

            # Twist 본이 없는 경우, mid(forearm) Prt_loc의 자식으로
            # AutoRotate 널을 하나 만든다(_local/Prt_loc 사이를
            # 감싸는 래퍼가 아니라, Prt_loc 자신의 셰이프/parent
            # Constraint와 형제 관계인 자식 — 지적한
            # 구조로 변경). Prt_loc의 자식이라 생성 직후엔 Prt_loc과
            # 정확히 같은 월드 위치에서 시작하고(로컬은 identity),
            # 이후 Prt_loc → 실제 뼈로 가던 point/orientConstraint의
            # 소스를 이 널로 바꿔서, 이 널의 로컬 rotate에 자동 회전
            # 보정을 추가로 얹을 수 있게 한다(실제 연결 로직은 별도로
            # 반영 예정).
            _autorot_null = None
            # 트위스트 구조에선 아래팔에 실제 스킨 웨이트가 있을 때만
            if _loc_name == _prt_loc_mid and (
                    _no_twist or joint_has_skin_weights(mid_name)):
                _autorot_null = cmds.group(
                    empty=True, name=f"{_loc_name}_AutoRotate")
                self._created_nodes.append(_autorot_null)
                cmds.parent(_autorot_null, _loc)
                _mid_autorot_null = _autorot_null

            if cmds.objExists(_src_bone):
                cmds.matchTransform(_loc_local_grp, _src_bone)
            # 로케이터 자신의 로컬 트랜스폼을 명시적으로 프리즈해서
            # 확실히 identity로 고정한다.
            cmds.select(_loc)
            cmds.makeIdentity(_loc, apply=True, translate=True,
                              rotate=True, scale=True,
                              normal=False, preserveNormals=False)
            cmds.select(clear=True)

        # CopyBoneFK --> Prt_loc (FK가 첫 타겟, W0)
        _c = cmds.parentConstraint(_root_cb_fk, _prt_loc_root,
                                   maintainOffset=True)[0]
        self._created_nodes.append(_c)
        # 중간·끝은 FK 컨트롤을 직접 — 카피본 회전 오차 차단
        _mid_fk_src = _mid_fk_ctrl if cmds.objExists(_mid_fk_ctrl) else _mid_cb_fk
        _end_fk_src = _end_fk_ctrl if cmds.objExists(_end_fk_ctrl) else _end_cb_fk
        _c = cmds.parentConstraint(_mid_fk_src, _prt_loc_mid,
                                   maintainOffset=True)[0]
        self._created_nodes.append(_c)
        _c = cmds.parentConstraint(_end_fk_src, _prt_loc_end,
                                   maintainOffset=True)[0]
        self._created_nodes.append(_c)
        if _mid_fk_src != _mid_cb_fk or _end_fk_src != _end_cb_fk:
            self._log(tr("Prt_loc FK 대상: {p0}, {p1} (카피본 대신 FK 컨트롤)", p0=_mid_fk_src.split('|')[-1], p1=_end_fk_src.split('|')[-1]))

        cmds.connectAttr(f"{reverse_node}.outputX",
            f"{_prt_loc_root}_parentConstraint1.{root_base}_CopyBone_FK_{lr}W0", force=True)
        cmds.connectAttr(f"{reverse_node}.outputX",
            f"{_prt_loc_mid}_parentConstraint1."
            f"{self._pc_weight_alias(f'{_prt_loc_mid}_parentConstraint1', _mid_fk_src)}",
            force=True)
        cmds.connectAttr(f"{reverse_node}.outputX",
            f"{_prt_loc_end}_parentConstraint1."
            f"{self._pc_weight_alias(f'{_prt_loc_end}_parentConstraint1', _end_fk_src)}",
            force=True)

        # IK 타겟을 추가하기 전에 IKFK를 1로 세팅해서 FK의 W0를
        # 먼저 0으로 떨어뜨려야 한다 — 안 그러면 W0가 아직 살아있는
        # (FK 영향력이 남은) 상태에서 IK 타겟의 maintainOffset이
        # 계산돼서 "오염된" 오프셋이 생긴다.
        cmds.setAttr(f"{set_ctrl}.IKFK", 1)

        # =================================
        # IK PrtCon 구간
        # =================================
        cmds.connectAttr(f"{ik_ctrl}.scale", f"{_hand_cb}.scale",
                         force=True)

        # UpperArm IK 켜져 있으면 root의 자체 IK CTRL로, 꺼져 있으면
        # clavicle_CTRL을 대신 드라이버로 써서 upperArm__CopyBone_IK
        # 방향을 잡는다.
        _root_ik_ctrl = f"{root_name}_IK_CTRL"
        _upperarm_ik_driver = (
            _root_ik_ctrl if self._upperarm_ik_ctrl_enabled
            else self._clavicle_names(side)[0]
        )
        _root_cb_ik = f"{root_base}_CopyBone_IK_{lr}"
        if cmds.objExists(_upperarm_ik_driver):
            _c = cmds.parentConstraint(_upperarm_ik_driver,
                                       _root_cb_ik,
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)
        else:
            self._log(
                tr("Arm FK/IK PrtCon: {p0}을 찾지 못해 {p1} 드라이버 연결 건너뜀", p0=_upperarm_ik_driver, p1=_root_cb_ik)
            )

        if (cmds.objExists(self._clavicle_names(side)[0])
                and cmds.objExists(f"{root_name}_IK_offset_local")):
            _c = cmds.parentConstraint(self._clavicle_names(side)[0],
                                       f"{root_name}_IK_offset_local",
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)

        _c = cmds.orientConstraint(ik_ctrl, _hand_cb,
                                   maintainOffset=True)[0]
        self._created_nodes.append(_c)

        # CopyBoneIK --> Prt_loc (upperArm). Twist 본이 없는 스켈레톤
        # (Mixamo 등)에서 LowerArm(ForeArm) IK CTRL이 켜져 있으면,
        # upperArm__CopyBone_IK를 직접 쓰지 않고 Sub_noTwist_1_
        # upperArm__CopyBone_IK를 대신 경유한다(Leg와 동일한 원칙 —
        # 확인 완료). _no_twist/_upperarm_twists_chk/
        # _forearm_twists_chk는 위 Prt_loc 루프 앞으로 이미 옮겨서
        # 계산해뒀다(AutoRotate 널 삽입 여부 판단에 필요해서).

        if _no_twist and self._lowerarm_ik_ctrl_enabled:
            _upperarm_ik_source = f"Sub_noTwist_1_{root_base}_CopyBone_IK_{lr}"
        else:
            _upperarm_ik_source = _root_cb_ik

        if cmds.objExists(_upperarm_ik_source):
            _c = cmds.parentConstraint(_upperarm_ik_source, _prt_loc_root,
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)
        else:
            self._log(
                tr("Arm FK/IK PrtCon: {p0}을 찾지 못해 {p1} 드라이버 연결 건너뜀", p0=_upperarm_ik_source, p1=_prt_loc_root)
            )

        _mid_ik_ctrl = f"{mid_name}_IK_CTRL"
        if self._lowerarm_ik_ctrl_enabled:
            # Elbow(ForeArm) IK 켜짐 — mid_name(실제 뼈)의 IK_offset_
            # local은 그대로 받지만, Prt_loc의 IK 소스는 Twist
            # 유무로 갈린다: Twist 있으면 foreArm_IK_CTRL 직결,
            # Twist 없으면 Sub_noTwist_2_foreArm__CopyBone_IK로
            # 완전히 대체한다(Leg와 동일한 원칙).
            if cmds.objExists(_forearm_cb) and cmds.objExists(
                    f"{mid_name}_IK_offset_local"):
                _c = cmds.parentConstraint(_forearm_cb,
                                           f"{mid_name}_IK_offset_local",
                                           maintainOffset=True)[0]
                self._created_nodes.append(_c)
            if cmds.objExists(_hand_cb):
                _c = cmds.parentConstraint(_hand_cb, _prt_loc_end,
                                           maintainOffset=True)[0]
                self._created_nodes.append(_c)

            if _no_twist:
                _forearm_prt_source = f"Sub_noTwist_2_{mid_base}_CopyBone_IK_{lr}"
            else:
                _forearm_prt_source = _mid_ik_ctrl

            if cmds.objExists(_forearm_prt_source):
                _c = cmds.parentConstraint(_forearm_prt_source, _prt_loc_mid,
                                           maintainOffset=True)[0]
                self._created_nodes.append(_c)
            else:
                self._log(
                    tr("Arm FK/IK PrtCon: {p0}을 찾지 못해 {p1} 드라이버 연결 건너뜀", p0=_forearm_prt_source, p1=_prt_loc_mid)
                )

            cmds.connectAttr(f"{set_ctrl}.IKFK",
                f"{_prt_loc_root}_parentConstraint1.{_upperarm_ik_source.split('|')[-1]}W1",
                force=True)
            cmds.connectAttr(f"{set_ctrl}.IKFK",
                f"{_prt_loc_mid}_parentConstraint1.{_forearm_prt_source}W1",
                force=True)
            cmds.connectAttr(f"{set_ctrl}.IKFK",
                f"{_prt_loc_end}_parentConstraint1.{end_base}_CopyBone_IK_{lr}W1",
                force=True)
        else:
            # Elbow(ForeArm) IK 꺼짐 — "기존 방식", CopyBone_IK가
            # Prt_loc에 직결.
            if cmds.objExists(_forearm_cb):
                _c = cmds.parentConstraint(_forearm_cb, _prt_loc_mid,
                                           maintainOffset=True)[0]
                self._created_nodes.append(_c)
            if cmds.objExists(_hand_cb):
                _c = cmds.parentConstraint(_hand_cb, _prt_loc_end,
                                           maintainOffset=True)[0]
                self._created_nodes.append(_c)

            cmds.connectAttr(f"{set_ctrl}.IKFK",
                f"{_prt_loc_root}_parentConstraint1.{root_base}_CopyBone_IK_{lr}W1",
                force=True)
            cmds.connectAttr(f"{set_ctrl}.IKFK",
                f"{_prt_loc_mid}_parentConstraint1.{mid_base}_CopyBone_IK_{lr}W1",
                force=True)
            cmds.connectAttr(f"{set_ctrl}.IKFK",
                f"{_prt_loc_end}_parentConstraint1.{end_base}_CopyBone_IK_{lr}W1",
                force=True)

        for _loc_name in (_prt_loc_root, _prt_loc_mid, _prt_loc_end):
            if cmds.objExists(f"{_loc_name}_parentConstraint1"):
                cmds.setAttr(f"{_loc_name}_parentConstraint1.interpType", 2)

        # =================================
        # Prt_loc --> Bone (최종) — 단순 단일 소스 point+orient.
        # Twist 본이 없는 경우, mid(forearm)만 Prt_loc 대신 그 자식인
        # AutoRotate 널을 소스로 쓴다 — 실제 뼈가 Prt_loc의 트랜스폼에
        # AutoRotate 자신의 로컬 rotate(추후 자동 회전 보정)까지
        # 더해서 받도록 하기 위함.
        # =================================
        for _loc_name, _target_bone in (
            (_prt_loc_root, root_name),
            (_prt_loc_mid, mid_name),
            (_prt_loc_end, end_name),
        ):
            _con_source = _loc_name
            if _loc_name == _prt_loc_mid and _mid_autorot_null:
                _con_source = _mid_autorot_null
            if cmds.objExists(_con_source) and cmds.objExists(_target_bone):
                _c = cmds.pointConstraint(_con_source, _target_bone,
                                          maintainOffset=True)[0]
                self._created_nodes.append(_c)
                # 회전 소스 — 조준 널. 종아리·아래팔은 끝
                # Prt_loc를, 끝 마디는 다음 본 컨트롤을 조준한다.
                _rot_source = _con_source
                _aim_target = None
                if _loc_name == _prt_loc_root:
                    # 위팔도 중간 Prt_loc(팔꿈치)를 조준.
                    # 트위스트 구조에서 foreArm IK 컨트롤로 팔꿈치를 옮기면
                    # 위 Prt_loc는 메인 IK 체인의 원래 팔꿈치를 봐서 47도
                    # 어긋났다(진단). 이미 바라보는 구조에선 결과가 같다.
                    _aim_target = _prt_loc_mid
                elif _loc_name == _prt_loc_mid:
                    _aim_target = _prt_loc_end
                elif _loc_name == _prt_loc_end:
                    _aim_target = None  # 손 다음은 손가락 여러 개 — 단일 대상 없음
                if _aim_target and cmds.objExists(_aim_target):
                    _rot_source = self._make_prt_aim(_con_source, _aim_target)
                if _loc_name == _prt_loc_end:
                    # 손은 조준 대신 FK/IK 컨트롤에서 직접 회전(연쇄 오차 차단)
                    _rot_source = self._make_prt_rot_from_ctrls(
                        _loc_name, _end_fk_ctrl, ik_ctrl)
                _c = cmds.orientConstraint(_rot_source, _target_bone,
                                           maintainOffset=True)[0]
                self._created_nodes.append(_c)
                _oc_name = f"{_target_bone}_orientConstraint1"
                if cmds.objExists(_oc_name):
                    cmds.setAttr(f"{_oc_name}.interpType", 2)

        self._log(tr("빌드: Arm FK/IK PrtCon ({p0})", p0=side))

        # Twist 본이 없는 구조(Mixamo 등)에서만, hand의 IK/FK 블렌드
        # 회전에서 스윙-트위스트 분해로 롤 성분을 뽑아 forearm의
        # Prt_loc_AutoRotate에 연결한다(제공된 MEL 스크립트
        # 그대로 반영).
        # (예전: 아래 마디 롤이 위 마디로 새지 않게 Sub_1 핸들을 롤 뺀 조준 널로 다시 걸던 곳 —
        #  Sub_1 핸들이 없어져(builder/twist_roll.py) 필요 없음)
        if _no_twist and _mid_autorot_null:
            self._build_limb_autorotate_forroll(
                "Arm", side, end_name, _mid_autorot_null, _forearm_axis,
                _arm_copybone_grp, blend_ikfk=True, roll_weight=1)
            # 트위스트 없는 구조에도 아래팔 롤 비율 속성 —
            # 트위스트 구조와 같은 이름·같은 자리라 어느 구조든 같은 속성으로 조절
            self._attach_forearm_roll_ratio(side, mid_name, _mid_autorot_null,
                                            _forearm_axis, default=1.0)

    def _build_arm_ikfk_scaleblend_and_handscale(self, side: str) -> None:
        """IKFK Scale Blend(upperArm/foreArm/hand 메인 뼈, CopyBone_IK/
        FK 스케일을 IKFK로 블렌드해서 실제 뼈에 직결) + Hand_Scale
        전파(FK/IK CTRL 양쪽에)."""
        lr = side.lower()
        set_ctrl = f"{self._get_limb_guide_prefix('arm', side)}_{lr}_Set_CTRL"
        if not cmds.objExists(set_ctrl):
            self._log(tr("Arm IKFK ScaleBlend: {p0}을 찾지 못해 건너뜀", p0=set_ctrl))
            return

        root_name, mid_name, end_name = self._get_limb_bone_names("arm", side)
        root_base, mid_base, end_base = self._get_limb_copybone_base_names("arm", side)

        # Twist 없음+LowerArm IK CTRL 켜짐이면, upperArm/foreArm의
        # IK측 스케일 소스를 CopyBone_IK 자신이 아니라 Sub_noTwist_1/2
        # 체인(Arm Stretch 단계에서 이미 Upper/Lower 비율이 scaleY로
        # 먹여진 상태)으로 대체한다 — Leg와 동일한 원리. hand(끝단)는 대상 밖 — 항상 CopyBone_IK 그대로 유지.
        _upperarm_twists_sb = self._arm_twist_bones.get(side, {}).get("upperarm", [])
        _forearm_twists_sb = self._arm_twist_bones.get(side, {}).get("forearm", [])
        _no_twist_sb = not (_upperarm_twists_sb or _forearm_twists_sb)
        _use_sub_notwist_sb = _no_twist_sb and self._lowerarm_ik_ctrl_enabled

        for _bone_name, _bone_base in ((root_name, root_base),
                                        (mid_name, mid_base),
                                        (end_name, end_base)):
            _cb_ik = f"{_bone_base}_CopyBone_IK_{lr}"
            _cb_fk = f"{_bone_base}_CopyBone_FK_{lr}"
            _real_bone = _bone_name
            if not (cmds.objExists(_cb_ik) and cmds.objExists(_cb_fk)
                    and cmds.objExists(_real_bone)):
                self._log(
                    tr("Arm IKFK ScaleBlend: {p0}/{p1}/{p2} 중 하나를 찾지 못해 {p3} 건너뜀", p0=_cb_ik, p1=_cb_fk, p2=_real_bone, p3=_bone_name)
                )
                continue
            _blend = cmds.shadingNode(
                "blendColors", asUtility=True,
                name=f"{_bone_name}_IKFK_scale_blend")
            self._created_nodes.append(_blend)
            cmds.connectAttr(f"{set_ctrl}.IKFK", f"{_blend}.blender", force=True)

            # hand(끝단)는 대상 밖 — 항상 CopyBone_IK 그대로. upperArm/
            # foreArm만 조건에 따라 Sub_noTwist_1/2로 대체한다.
            _scale_src = _cb_ik
            if _use_sub_notwist_sb and _bone_name == root_name:
                _scale_src = f"Sub_noTwist_1_{root_base}_CopyBone_IK_{lr}"
            elif _use_sub_notwist_sb and _bone_name == mid_name:
                _scale_src = f"Sub_noTwist_2_{mid_base}_CopyBone_IK_{lr}"

            if cmds.objExists(_scale_src):
                cmds.connectAttr(f"{_scale_src}.scale", f"{_blend}.color1", force=True)
            else:
                self._log(
                    tr("Arm IKFK ScaleBlend: {p0}을 찾지 못해 {p1}.color1 연결 건너뜀", p0=_scale_src, p1=_blend)
                )
            cmds.connectAttr(f"{_cb_fk}.scale", f"{_blend}.color2", force=True)
            cmds.connectAttr(f"{_blend}.output", f"{_real_bone}.scale", force=True)

        # Hand_Scale 전파 — FK_CTRL은 실제 뼈 이름 기반(end_name),
        # IK_CTRL은 guide_prefix 기반 고정("hand_l_IK_CTRL")이라
        # 두 경로를 분리해서 처리한다.
        _end_fk_ctrl = f"{end_name}_FK_CTRL"
        _end_ik_ctrl = f"{self._get_limb_bone_names('arm', side)[2]}_IK_CTRL"
        for _ctrl in (_end_fk_ctrl, _end_ik_ctrl):
            if cmds.objExists(_ctrl):
                cmds.connectAttr(f"{set_ctrl}.Hand_Scale", f"{_ctrl}.scaleX", force=True)
                cmds.connectAttr(f"{set_ctrl}.Hand_Scale", f"{_ctrl}.scaleY", force=True)
                cmds.connectAttr(f"{set_ctrl}.Hand_Scale", f"{_ctrl}.scaleZ", force=True)

        self._log(tr("빌드: Arm IKFK ScaleBlend + Hand_Scale ({p0})", p0=side))

    def _build_arm_channel_lock(self, side: str) -> None:
        """Arm 컨트롤러들의 TRSV 채널 중, 애니메이터가 실제로 쓰지
        않아야 하는 채널을 keyable=False+lock=True로 잠근다. 클립보드로 제공한 규칙을 그대로 반영 — Set_CTRL의
        커스텀 어트리뷰트(IKFK/Auto_Rotate/Stretch 등)는 절대
        건드리지 않고, 기본 TRSV 채널만 대상으로 한다. Plugin Setting의 "컨트롤러 채널 자동 잠금" 전역
        토글이 꺼져 있으면 아무 것도 하지 않는다."""
        if not getattr(self, "_ctrl_lock_enabled", True):
            return

        lr = side.lower()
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

        _root_name, _mid_name, _end_name = self._get_limb_bone_names("arm", side)
        _guide_prefix = self._get_limb_guide_prefix("arm", side)

        # upperArm 주축 — 이미 계산되어 저장된 값을 그대로 재사용.
        _upperarm_primary = getattr(
            self, f"_arm_upperarm_axis_primary_{side}", None)
        _upperarm_axis = _upperarm_primary[-1] if _upperarm_primary else "X"

        # forearm(lowerArm) 주축 — 관절별 독립 감지가 켜져 있으면
        # 그 값을, 아니면 upperArm 축을 그대로 브로드캐스트(다른
        # Arm 함수들과 동일한 원칙).
        if getattr(self, "_arm_per_joint_axis_enabled", False):
            _forearm_primary = getattr(
                self, f"_arm_joint_axis_primary_{side}_forearm", None)
            _forearm_axis = _forearm_primary[-1] if _forearm_primary else _upperarm_axis
        else:
            _forearm_axis = _upperarm_axis

        # forearm 보조축 — 수동 오버라이드가 있으면 그 값, 없으면
        # 방식1(월드업 기준) 자동 감지. 자동 감지가 실패하면 Y로
        # 안전하게 폴백한다(방식1이 제대로 인식
        # 못 할 수 있어 오버라이드를 둔 이유).
        _override = getattr(
            self, "_arm_lowerfk_secondary_override", {}).get(side, "auto")
        if _override in ("auto", "mixamo_auto"):
            # 자동 = 경첩 축(세 플랫폼 공통). 예전 설정의
            # mixamo_auto도 같은 자동으로 읽는다.
            _forearm_secondary, _why = self._mid_hinge_ctrl_axis(
                _root_name, _mid_name, _end_name, f"{_mid_name}_FK_CTRL")
            self._log(tr("Arm 채널 잠금({p0}): {p1}_FK_CTRL 회전 R{p2}만 열기 (경첩 축: {p3})", p0=side, p1=_mid_name, p2=_forearm_secondary.lower(), p3=_why))
        else:
            _forearm_secondary = _override

        # upperArm_IK_CTRL — 회전+스케일+v 전부 잠금.
        _lock_channels(
            f"{_root_name}_IK_CTRL",
            [f"r{a.lower()}" for a in _xyz]
            + [f"s{a.lower()}" for a in _xyz] + ["v"])

        # lowerArm_IK_CTRL — 스케일+v 잠금, 회전은 주축만 자유.
        _lowerik_rot_lock = [f"r{a.lower()}" for a in _xyz if a != _forearm_axis]
        _lock_channels(
            f"{_mid_name}_IK_CTRL",
            _lowerik_rot_lock + [f"s{a.lower()}" for a in _xyz] + ["v"])

        # hand_PV_IK_CTRL — 회전+스케일+v 전부 잠금(translate는 자유).
        _lock_channels(
            f"{_guide_prefix}_PV_{lr}_IK_CTRL",
            [f"r{a.lower()}" for a in _xyz]
            + [f"s{a.lower()}" for a in _xyz] + ["v"])

        # hand_IK_CTRL — 스케일+v.
        _lock_channels(f"{_end_name}_IK_CTRL",
                       [f"s{a.lower()}" for a in _xyz] + ["v"])

        # hand_Set_CTRL — 기본 TRSV 전부(커스텀 어트리뷰트는 절대
        # 안 건드림).
        _lock_channels(
            f"{_end_name}_Set_CTRL",
            [f"t{a.lower()}" for a in _xyz]
            + [f"r{a.lower()}" for a in _xyz]
            + [f"s{a.lower()}" for a in _xyz] + ["v"])

        # Finger CTRL(01~03 전부) — v, Finger 스케일 잠금 토글이
        # 켜져 있으면 스케일도 같이.
        _finger_channels = ["v"]
        if getattr(self, "_finger_scale_lock_enabled", True):
            _finger_channels = [f"s{a.lower()}" for a in _xyz] + ["v"]
        for _fn in ("thumb", "index", "middle", "ring", "pinky"):
            for _seg in range(1, max(3, self._finger_seg_count(_fn, lr)) + 1):
                _lock_channels(f"{self._finger_base(_fn, lr, _seg)}_CTRL",
                               _finger_channels)

        # upperArm_FK_CTRL — 스케일(주축 제외)+v.
        _upperfk_scale_lock = [
            f"s{a.lower()}" for a in _xyz if a != _upperarm_axis]
        _lock_channels(f"{_root_name}_FK_CTRL", _upperfk_scale_lock + ["v"])

        # lowerArm_FK_CTRL — 스케일(주축 제외)+v, 회전은 보조축만
        # 자유(트위스트/롤은 AutoRotate가 따로 담당하니 FK에서는
        # 막는다는 원칙).
        _lowerfk_scale_lock = [
            f"s{a.lower()}" for a in _xyz if a != _forearm_axis]
        _lowerfk_rot_lock = [
            f"r{a.lower()}" for a in _xyz if a != _forearm_secondary]
        _lock_channels(
            f"{_mid_name}_FK_CTRL",
            _lowerfk_scale_lock + _lowerfk_rot_lock + ["v"])

        # hand_FK_CTRL — 스케일+v.
        _lock_channels(f"{_end_name}_FK_CTRL",
                       [f"s{a.lower()}" for a in _xyz] + ["v"])

        # clavicle_CTRL — v, Clavicle 스케일 잠금 토글이 켜져 있으면
        # 스케일도 같이.
        _clav_channels = ["v"]
        if getattr(self, "_clav_scale_lock_enabled", True):
            _clav_channels = [f"s{a.lower()}" for a in _xyz] + ["v"]
        _lock_channels(self._clavicle_names(side)[0], _clav_channels)

        self._log(tr("빌드: Arm 컨트롤 채널 잠금 ({p0})", p0=side))

    def _build_arm_global_scale(self, side: str) -> None:
        """Arm 관련 그룹/로케이터들에 Global_Scale을 연결한다. 제공된 MEL 스크립트(20-1)를 그대로 반영 — 이미 있는
        _connect_global_scale_to_group(self._global_scale_ctrl을
        tier1 동적 소스로 쓰는 기존 함수)을 그대로 재사용한다.
        force=True 연결이라 L/R 양쪽에서 공용 노드에 중복 호출해도
        안전하다."""
        lr = side.lower()
        LR = side
        # 하드코딩된 "upperArm"/"foreArm" 대신, 실제 씬 관절 이름
        # 기준으로 그룹 이름을 조합한다 — _build_arm_channel_lock 등
        # 다른 함수들이 이미 쓰던 것과 동일한 패턴. root_name/mid_name 자체가 이미 "{실제이름}_{side}"
        # 형태라 lr을 또 붙이지 않는다.
        _root_name, _mid_name, _end_name = self._get_limb_bone_names(
            "arm", side)

        # 공용(side 무관, L/R 어느 쪽에서 호출돼도 안전 — force=True,
        # 이미 연결돼있으면 _connect_global_scale_to_group이 조용히
        # 건너뜀). Arm_forLockElbow_loc_ratio는 연결할 필요가 없어서
        # 제외한다.
        for _grp in ("Arm_CopyBone_GRP",):
            if cmds.objExists(_grp):
                self._connect_global_scale_to_group(_grp)

        # 사이드별.
        for _grp in (
            f"Arm_{lr}_IK_Stretch_loc_offset",
            f"Arm_{lr}_IK_lockElbow_loc_offset",
            f"{LR}_hand_follow_swap_loc_offset",
            f"{LR}_hand_PV_follow_swap_loc_offset",
            f"{LR}_hand_set_follow_swap_loc_offset",
            f"{LR}_clavicle_CTRL_GRP",
            f"{LR}_arm_FK_CTRL_GRP",
            f"{LR}_T_arm_CTRL_GRP",
            f"{_root_name}_IK_CTRL_GRP",
            f"{_mid_name}_IK_CTRL_GRP",
            f"{LR}_finger_CTRL_GRP",
        ):
            if cmds.objExists(_grp):
                self._connect_global_scale_to_group(_grp)

        self._log(tr("빌드: Arm Global Scale 연결 ({p0})", p0=side))

    def _build_arm_twist_stretch(self, side: str):
        """Arm twist용 stretch 간단 계산 — Leg의
        _build_leg_twist_stretch와 완전히 같은 원리, upperArm/
        foreArm/hand 실제 뼈 기준. 반환값: (upper_ratio_node,
        lower_ratio_node)."""
        lr = side.lower()
        _stretch_offset_grp = f"Arm_{lr}_IK_Stretch_loc_offset"

        # 실제 감지된 뼈 이름 — 노드 이름(설명용, "upperArm" 등)은
        # 그대로 두되, 실제 뼈 참조(matchTransform/parentConstraint
        # 타겟)만 동적으로 바꾼다.
        root_name, mid_name, end_name = self._get_limb_bone_names("arm", side)
        _real_bone_map = {"upperArm": root_name, "foreArm": mid_name, "hand": end_name}

        locs = {}
        for n in ("upperArm", "foreArm", "hand"):
            for kind in ("orient", "current"):
                loc = cmds.spaceLocator(
                    name=f"Arm_IK_{lr}_forTwist_{n}_{kind}_loc")[0]
                self._created_nodes.append(loc)
                if cmds.objExists(_real_bone_map[n]):
                    cmds.matchTransform(loc, _real_bone_map[n])
                if cmds.objExists(_stretch_offset_grp):
                    cmds.parent(loc, _stretch_offset_grp)
                locs[(n, kind)] = loc

        for n in ("upperArm", "foreArm", "hand"):
            if cmds.objExists(_real_bone_map[n]):
                _c = cmds.parentConstraint(_real_bone_map[n], locs[(n, "current")],
                                           maintainOffset=True)[0]
                self._created_nodes.append(_c)

        def _make_ratio(pair_name, a, b):
            dist_o = cmds.shadingNode(
                "distanceBetween", asUtility=True,
                name=f"Arm_{lr}_IK_Stretch_twist{pair_name}_distance_orient")
            self._created_nodes.append(dist_o)
            cmds.connectAttr(f"{locs[(a, 'orient')]}.worldMatrix[0]",
                             f"{dist_o}.inMatrix1", force=True)
            cmds.connectAttr(f"{locs[(b, 'orient')]}.worldMatrix[0]",
                             f"{dist_o}.inMatrix2", force=True)

            dist_c = cmds.shadingNode(
                "distanceBetween", asUtility=True,
                name=f"Arm_{lr}_IK_Stretch_twist{pair_name}_distance_current")
            self._created_nodes.append(dist_c)
            cmds.connectAttr(f"{locs[(a, 'current')]}.worldMatrix[0]",
                             f"{dist_c}.inMatrix1", force=True)
            cmds.connectAttr(f"{locs[(b, 'current')]}.worldMatrix[0]",
                             f"{dist_c}.inMatrix2", force=True)

            ratio = cmds.shadingNode(
                "multiplyDivide", asUtility=True,
                name=f"Arm_{lr}_IK_Stretch_twist{pair_name}_ratio")
            self._created_nodes.append(ratio)
            cmds.setAttr(f"{ratio}.operation", 2)
            cmds.connectAttr(f"{dist_c}.distance", f"{ratio}.input1X", force=True)
            cmds.connectAttr(f"{dist_o}.distance", f"{ratio}.input2X", force=True)
            return ratio

        upper_ratio = _make_ratio("Upper", "upperArm", "foreArm")
        lower_ratio = _make_ratio("Lower", "foreArm", "hand")
        return upper_ratio, lower_ratio

    def _connect_arm_bind_segment_scale(self, side: str, up_axis: str, lo_axis: str) -> None:
        """팔 — _connect_limb_bind_segment_scale("arm", ...)."""
        self._connect_limb_bind_segment_scale("arm", side, up_axis, lo_axis)

    def _build_arm_twist(self, side: str) -> None:
        """Twist 시스템(Arm) — 스케일 직결(Leg와 달리 Lock_elbow
        게이팅 레이어 없음), 위치/회전(Sub_1/Sub_2 기준
        parentConstraint), FK Roll 쿼터니언(2중 로케이터 릴레이 —
        Leg의 IKFK_forRoll과 다른 기법, hand_l의 "깨끗한" 회전값을
        얻기 위한 정적 기준+라이브 추적 로케이터 조합).

        원본은 upperArm_twist_l_01/02, foreArm_twist_l_01/02 4개
        예시지만, Leg와 동일하게 감지된 N개 트위스트 본에 동적으로
        일반화한다."""
        lr = side.lower()
        ik_ctrl = f"{self._get_limb_bone_names('arm', side)[2]}_IK_CTRL"
        set_ctrl = f"{self._get_limb_guide_prefix('arm', side)}_{lr}_Set_CTRL"
        if not (cmds.objExists(ik_ctrl) and cmds.objExists(set_ctrl)):
            self._log(tr("Arm Twist: {p0}/{p1} 중 하나를 찾지 못해 건너뜀", p0=ik_ctrl, p1=set_ctrl))
            return

        _upperarm_twists = self._arm_twist_bones.get(side, {}).get("upperarm", [])
        _forearm_twists = self._arm_twist_bones.get(side, {}).get("forearm", [])
        if not _upperarm_twists and not _forearm_twists:
            self._log(tr("Arm Twist: 감지된 트위스트 본이 없어 건너뜀 ({p0})", p0=side))
            return

        _primary = getattr(self, f"_arm_upperarm_axis_primary_{side}", None)
        _axis = _primary[-1] if _primary else "X"

        # 실제 감지된 뼈 이름 — CopyBone(Sub_1/Sub_2 포함)/실제 뼈
        # 참조를 이 기준으로 동적화한다.
        root_name, mid_name, end_name = self._get_limb_bone_names("arm", side)
        root_base, mid_base, _end_base = self._get_limb_copybone_base_names("arm", side)

        # Limb 관절별 독립 축 감지(토글) — foreArm_twist는 foreArm
        # 자신의 독립 캐시를 쓴다(LockElbow/Squash와 동일한 원칙 —
        # 확인 완료).
        if getattr(self, "_arm_per_joint_axis_enabled", False):
            _forearm_primary_tw = getattr(
                self, f"_arm_joint_axis_primary_{side}_forearm", None)
            _forearm_axis = _forearm_primary_tw[-1] if _forearm_primary_tw else _axis
        else:
            _forearm_axis = _axis

        # =============================================
        # A) 스케일 — twistUpper/Lower 비율을 offset_prtLocal에 직결
        # (Leg와 달리 Lock_elbow 게이팅 레이어가 원본에 없음).
        # =============================================
        _twist_upper_ratio, _twist_lower_ratio = self._build_arm_twist_stretch(side)

        for _bone in _upperarm_twists:
            _prtlocal = f"{_bone}_offset_prtLocal"
            if cmds.objExists(_prtlocal):
                cmds.connectAttr(f"{_twist_upper_ratio}.outputX",
                                 f"{_prtlocal}.scale{_axis}", force=True)
        for _bone in _forearm_twists:
            _prtlocal = f"{_bone}_offset_prtLocal"
            if cmds.objExists(_prtlocal):
                cmds.connectAttr(f"{_twist_lower_ratio}.outputX",
                                 f"{_prtlocal}.scale{_forearm_axis}", force=True)

        # A-2) 실제 뼈로 가는 스케일 — Leg의 A-2와 동일한 원리.
        # Limb Squash(2단계) — 기존 twist stretch 비율(_twist_upper_
        # ratio/_twist_lower_ratio)을 -1제곱해서 Squash 값을 만들고,
        # Squash 1단계(_build_arm_stretch_softness_lockelbow)에서
        # 이미 만든 Volume Offset 델타(_bc_IKFK)를 재사용해 더한 뒤,
        # 각 트위스트 본의 _mul 나머지 두 축(원래 1로 고정되던 자리)
        # 에 연결한다(하드코딩 없이 감지된 N개
        # 트위스트 본 전부에 동적으로 적용).
        set_ctrl_sq = set_ctrl
        squash_targets = {}
        if getattr(self, "_squash_enabled", False):
            for _label, _ratio_node in (("upperArm", _twist_upper_ratio),
                                         ("foreArm", _twist_lower_ratio)):
                _sq_ratio = cmds.shadingNode(
                    "multiplyDivide", asUtility=True,
                    name=f"Arm_{lr}_IK_Squash_twist{_label}_ratio")
                self._created_nodes.append(_sq_ratio)
                cmds.setAttr(f"{_sq_ratio}.operation", 3)
                cmds.setAttr(f"{_sq_ratio}.input2X", -1)
                cmds.connectAttr(f"{_ratio_node}.outputX",
                                 f"{_sq_ratio}.input1X", force=True)

                _sq_onoff = cmds.shadingNode(
                    "blendColors", asUtility=True,
                    name=f"Arm_{lr}_IK_Squash_twist{_label}_OnOff")
                self._created_nodes.append(_sq_onoff)
                cmds.setAttr(f"{_sq_onoff}.color2R", 1)
                cmds.setAttr(f"{_sq_onoff}.color2G", 1)
                cmds.setAttr(f"{_sq_onoff}.color2B", 1)
                cmds.connectAttr(f"{_sq_ratio}.outputX",
                                 f"{_sq_onoff}.color1R", force=True)
                if cmds.objExists(f"{set_ctrl_sq}.Squash"):
                    cmds.connectAttr(f"{set_ctrl_sq}.Squash",
                                     f"{_sq_onoff}.blender", force=True)

                _bc_ikfk_name = f"hand_{lr}_{_label}_VolumeOffset_bc_IKFK"
                _combine_pm = cmds.shadingNode(
                    "plusMinusAverage", asUtility=True,
                    name=f"Arm_{lr}_IK_Squash_twist{_label}_combine_pm")
                self._created_nodes.append(_combine_pm)
                cmds.connectAttr(f"{_sq_onoff}.outputR",
                                 f"{_combine_pm}.input1D[0]", force=True)
                if cmds.objExists(_bc_ikfk_name):
                    cmds.connectAttr(f"{_bc_ikfk_name}.outputR",
                                     f"{_combine_pm}.input1D[1]", force=True)
                else:
                    self._log(
                        tr("Arm Twist Squash: {p0}을 찾지 못해 Volume Offset 델타 없이 진행", p0=_bc_ikfk_name)
                    )

                _sq_clamp = cmds.shadingNode(
                    "clamp", asUtility=True,
                    name=f"Arm_{lr}_IK_Squash_twist{_label}_clamp")
                self._created_nodes.append(_sq_clamp)
                cmds.setAttr(f"{_sq_clamp}.minR", 0.1)
                cmds.setAttr(f"{_sq_clamp}.maxR", 10)
                cmds.connectAttr(f"{_combine_pm}.output1D",
                                 f"{_sq_clamp}.inputR", force=True)
                squash_targets[_label] = _sq_clamp

        def _connect_twist_scale_to_bone(bones, ratio_node, squash_clamp, axis):
            for _bone in bones:
                _bone_ctrl = f"{_bone}_CTRL"
                if not (cmds.objExists(_bone_ctrl) and cmds.objExists(_bone)):
                    continue
                _mul = cmds.shadingNode(
                    "multiplyDivide", asUtility=True,
                    name=f"Arm_twist_{lr}_{_bone}_mul")
                self._created_nodes.append(_mul)
                for _other_axis in ("X", "Y", "Z"):
                    if _other_axis != axis:
                        if squash_clamp:
                            cmds.connectAttr(f"{squash_clamp}.outputR",
                                             f"{_mul}.input1{_other_axis}", force=True)
                        else:
                            cmds.setAttr(f"{_mul}.input1{_other_axis}", 1)
                cmds.connectAttr(f"{ratio_node}.outputX",
                                 f"{_mul}.input1{axis}", force=True)
                cmds.connectAttr(f"{_bone_ctrl}.scale", f"{_mul}.input2", force=True)
                cmds.connectAttr(f"{_mul}.output", f"{_bone}.scale", force=True)

        _connect_twist_scale_to_bone(_upperarm_twists, _twist_upper_ratio,
                                     squash_targets.get("upperArm"), _axis)
        _connect_twist_scale_to_bone(_forearm_twists, _twist_lower_ratio,
                                     squash_targets.get("foreArm"), _forearm_axis)
        self._connect_arm_bind_segment_scale(side, _axis, _forearm_axis)

        # =============================================
        # B) 위치/회전 — Sub_1(upperArm 트위스트), Sub_2(foreArm
        # 트위스트) 기준 단일 parentConstraint.
        # =============================================
        def _connect_twist_prtlocal(bones, driver):
            if not cmds.objExists(driver):
                self._log(
                    tr("Arm Twist: {p0}을 찾지 못해 {p1} prtLocal 연결 전부 건너뜀", p0=driver, p1=', '.join(bones))
                )
                return
            for _bone in bones:
                _prtlocal = f"{_bone}_offset_prtLocal"
                if cmds.objExists(_prtlocal):
                    _c = cmds.parentConstraint(driver, _prtlocal,
                                               maintainOffset=True)[0]
                    self._created_nodes.append(_c)
                else:
                    self._log(tr("Arm Twist: {p0}을 찾지 못해 건너뜀", p0=_prtlocal))
                _bone_ctrl = f"{_bone}_CTRL"
                if cmds.objExists(_bone_ctrl):
                    # parentConstraint(위치+회전 통합) 대신
                    # pointConstraint+orientConstraint로 분리한다 —
                    # Leg twist와 동일한 shear 문제(LowerArm(ForeArm)
                    # IK CTRL을 움직이면 비균등 스케일이 얽혀 회전
                    # 채널로 shear가 새어 들어감 — Leg에서
                    # 겪은 문제와 동일하다고 확인).
                    _c2 = cmds.pointConstraint(_bone_ctrl, _bone,
                                               maintainOffset=True)[0]
                    self._created_nodes.append(_c2)
                    _c3 = cmds.orientConstraint(_bone_ctrl, _bone,
                                                maintainOffset=True)[0]
                    self._created_nodes.append(_c3)
                else:
                    self._log(tr("Arm Twist: {p0}을 찾지 못해 건너뜀", p0=_bone_ctrl))

        # Elbow(ForeArm) IK 켜져 있으면 Sub_1/Sub_2(_build_arm_sub_
        # chains가 만든 서브체인)를 드라이버로 쓰고, 꺼져 있으면
        # Sub_1/Sub_2 자체가 안 만들어지니 실제 CopyBone_IK를 직접
        # 드라이버로 쓴다(foreArm IK 컨트롤러 생성 Off 예외처리).
        if self._lowerarm_ik_ctrl_enabled:
            _upperarm_twist_driver = (f"Sub_1_{root_base}_twistRoll_{lr}"
                                      if cmds.objExists(f"Sub_1_{root_base}_twistRoll_{lr}")
                                      else f"Sub_1_{root_base}_CopyBone_IK_{lr}")
            _forearm_twist_driver = f"Sub_2_{mid_base}_CopyBone_IK_{lr}"
        else:
            # foreArm IK 컨트롤 꺼짐 — Sub_1/Sub_2가 없으니 실제 뼈(이미 IKFK
            # 블렌드된 최종 결과)를 드라이버로(다리와 같은 방식). 예전엔
            # CopyBone_IK를 써서 FK 모드에서 트위스트가 FK 팔을 안 따라갔다
            # (prtLocal 컨스트레인트에 FK 가중치가 없음).
            _upperarm_twist_driver = root_name
            _forearm_twist_driver = mid_name

        _connect_twist_prtlocal(_upperarm_twists, _upperarm_twist_driver)
        _connect_twist_prtlocal(_forearm_twists, _forearm_twist_driver)

        # =============================================
        # C) FK Roll — 제공된 MEL 스크립트(18-6) 반영.
        #
        # 소스는 hand_l_FK_CTRL/hand_l_IK_CTRL 자신의 로컬 rotate에서
        # 스윙-트위스트 분해로 뽑은 롤 값(_build_limb_roll_pipeline,
        # _hand_axis 기준) — AutoRotate(트위스트 없는 구조)와 완전히
        # 동일한 파이프라인을 재사용한다. 이전
        # 버전은 hand_loc_forRoll 로케이터를 end_name(hand_l)에
        # parentConstraint로 걸어서 그 "월드" 회전을 읽었는데, 이러면
        # hand 자신은 안 돌았는데 upperArm만 돌려도 로케이터 회전값이
        # 바뀌어서 트위스트가 작동하면 안 될 때 작동하는 버그가
        # 있었다 — 로케이터를 완전히 없애고
        # FK/IK_CTRL 자신의 로컬 rotate를 직접 쓰는 구조로 교체했다.
        # blendColors(IK/FK를 IKFK로 블렌드)의 결과 하나를, 트위스트
        # 본마다 각자의 twist_ratio_{bone}(기존 인프라) 비율로 나눠서
        # {bone}_offset_local.rotate{세그먼트 축}에 연결한다.
        # =============================================
        if getattr(self, "_arm_per_joint_axis_enabled", False):
            _hand_primary = getattr(
                self, f"_arm_joint_axis_primary_{side}_hand", None)
            _hand_axis = _hand_primary[-1] if _hand_primary else _axis
        else:
            _hand_axis = _axis

        _fk_mul = self._build_limb_roll_pipeline(
            end_name, set_ctrl, "FK", f"{end_name}_FK_CTRL", _hand_axis, 1,
            rotate_joint=end_name)
        _ik_mul = self._build_limb_roll_pipeline(
            end_name, set_ctrl, "IK", f"{end_name}_IK_CTRL", _hand_axis, 1,
            rotate_joint=end_name)

        _bc = cmds.shadingNode(
            "blendColors", asUtility=True, name=f"{end_name}_quatToEuler_bc")
        self._created_nodes.append(_bc)
        if _ik_mul:
            cmds.connectAttr(f"{_ik_mul}.outputX", f"{_bc}.color1R", force=True)
        if _fk_mul:
            cmds.connectAttr(f"{_fk_mul}.outputX", f"{_bc}.color2R", force=True)
        if cmds.objExists(f"{set_ctrl}.IKFK"):
            cmds.connectAttr(f"{set_ctrl}.IKFK", f"{_bc}.blender", force=True)

        _all_twists = _upperarm_twists + _forearm_twists
        _m = len(_all_twists)

        if not cmds.objExists("Arm_forLockElbow_loc_ratio"):
            _ratio_grp = cmds.group(empty=True, name="Arm_forLockElbow_loc_ratio")
            self._created_nodes.append(_ratio_grp)
            if cmds.objExists("rig_GRP"):
                cmds.parent(_ratio_grp, "rig_GRP")
        # 아래팔 롤 비율 — 기본 0, UI 덮어쓰기 값이 있으면 그 값
        _fa_attr = None
        _fa_autorot = f"{mid_name}_Prt_loc_AutoRotate"
        if cmds.objExists(_fa_autorot):
            _fa_attr = f"twist_ratio_{mid_name}"
            _fa_val = (self._arm_twist_ratio_overrides.get(side, {}).get(mid_name)
                       if hasattr(self, "_arm_twist_ratio_overrides") else None)
            if _fa_val is None:
                # UI 값이 없으면: 아래팔 트위스트가 없으면(전부 유령 등) 아래팔이
                # 손목 비틀림을 다 받아야 하니 1, 있으면 0
                _fa_val = 0.0 if _forearm_twists else 1.0
            _fa_val = float(_fa_val)
            if not cmds.attributeQuery(_fa_attr, node="Arm_forLockElbow_loc_ratio", exists=True):
                cmds.addAttr("Arm_forLockElbow_loc_ratio", longName=_fa_attr,
                             attributeType="double", defaultValue=0.0)
                cmds.setAttr(f"Arm_forLockElbow_loc_ratio.{_fa_attr}", edit=True, keyable=True)
            cmds.setAttr(f"Arm_forLockElbow_loc_ratio.{_fa_attr}", _fa_val)
            _fmul = cmds.shadingNode("multiplyDivide", asUtility=True,
                                     name=f"hand_{lr}_quatToEuler_{mid_name}_mul")
            self._created_nodes.append(_fmul)
            cmds.connectAttr(f"{_bc}.outputR", f"{_fmul}.input1X", force=True)
            cmds.connectAttr(f"Arm_forLockElbow_loc_ratio.{_fa_attr}",
                             f"{_fmul}.input2X", force=True)
            cmds.connectAttr(f"{_fmul}.outputX",
                             f"{_fa_autorot}.rotate{_forearm_axis}", force=True)
            self._log(tr("Arm 아래팔 롤({p0}): {p1}.rotate{p2} ← 손 롤 × {p3} = {p4} (아래팔 트위스트는 그만큼 빼서 이중 롤 방지)", p0=side, p1=_fa_autorot, p2=_forearm_axis, p3=_fa_attr, p4=_fa_val))
        else:
            self._log(tr("Arm 아래팔 롤({p0}): {p1}에 스킨 웨이트가 없어 건너뜀", p0=side, p1=mid_name))

        for _n, _bone in enumerate(_all_twists, start=1):
            _init = round(_n / _m, 4) if _m > 0 else 0.5
            # foreArm_twist는 foreArm 자신의 독립 축, upperArm_twist
            # 는 upperArm 자신의 축(_axis)
            _roll_axis = _forearm_axis if _bone in _forearm_twists else _axis

            _override = (
                self._arm_twist_ratio_overrides.get(side, {}).get(_bone)
                if hasattr(self, "_arm_twist_ratio_overrides") else None
            )
            _value = _override if _override is not None else _init

            _attr = f"twist_ratio_{_bone}"
            if not cmds.attributeQuery(
                    _attr, node="Arm_forLockElbow_loc_ratio", exists=True):
                cmds.addAttr("Arm_forLockElbow_loc_ratio", longName=_attr,
                             attributeType="double", defaultValue=_value)
                cmds.setAttr(f"Arm_forLockElbow_loc_ratio.{_attr}",
                             edit=True, keyable=True)
            cmds.setAttr(f"Arm_forLockElbow_loc_ratio.{_attr}", _value)

            _offset_local = f"{_bone}_offset_local"
            if not cmds.objExists(_offset_local):
                self._log(tr("Arm Twist FK Roll: {p0}을 찾지 못해 건너뜀", p0=_offset_local))
                continue

            _bmul = cmds.shadingNode(
                "multiplyDivide", asUtility=True,
                name=f"hand_{lr}_quatToEuler_{_bone}_mul")
            self._created_nodes.append(_bmul)
            cmds.connectAttr(f"{_bc}.outputR", f"{_bmul}.input1X", force=True)
            if _fa_attr and _bone in _forearm_twists:
                # 컨트롤 공간이 아래팔 롤을 먼저 물려받으니 (트위스트 − 아래팔)만
                _sub = cmds.shadingNode("plusMinusAverage", asUtility=True,
                                        name=f"hand_{lr}_quatToEuler_{_bone}_minusForearm")
                self._created_nodes.append(_sub)
                cmds.setAttr(f"{_sub}.operation", 2)
                cmds.connectAttr(f"Arm_forLockElbow_loc_ratio.{_attr}",
                                 f"{_sub}.input1D[0]", force=True)
                cmds.connectAttr(f"Arm_forLockElbow_loc_ratio.{_fa_attr}",
                                 f"{_sub}.input1D[1]", force=True)
                cmds.connectAttr(f"{_sub}.output1D", f"{_bmul}.input2X", force=True)
            else:
                cmds.connectAttr(f"Arm_forLockElbow_loc_ratio.{_attr}",
                                 f"{_bmul}.input2X", force=True)
            cmds.connectAttr(f"{_bmul}.outputX",
                             f"{_offset_local}.rotate{_roll_axis}", force=True)

        self._log(tr("빌드: Arm Twist ({p0})", p0=side))

    def _build_arm_visibility(self, side: str) -> None:
        """Arm IKFK Visibility(FK/IK 각각 Auto/On/Off 3단, Leg와 동일
        패턴) + Finger Visibility(단일 어트리뷰트 → 5개 손가락
        CTRL_GRP) + Clavicle Set(실제 뼈 구동 + Spine IKFK 연동)."""
        lr = side.lower()
        LR = side
        set_ctrl = f"{self._get_limb_guide_prefix('arm', side)}_{lr}_Set_CTRL"
        reverse_node = f"{self._get_limb_bone_names('arm', side)[2]}_reverse"
        if not cmds.objExists(set_ctrl):
            self._log(tr("Arm Visibility: {p0}을 찾지 못해 건너뜀", p0=set_ctrl))
            return

        # =============================================
        # ARM IKFK vis sys — FK/IK 각각 Auto/On/Off 3단.
        # =============================================
        if cmds.objExists(reverse_node) and cmds.objExists(f"{LR}_arm_FK_CTRL_GRP"):
            fk_con1 = cmds.shadingNode(
                "condition", asUtility=True, name=f"Arm_{lr}_FK_visibility_con1")
            self._created_nodes.append(fk_con1)
            fk_con2 = cmds.shadingNode(
                "condition", asUtility=True, name=f"Arm_{lr}_FK_visibility_con2")
            self._created_nodes.append(fk_con2)
            fk_pm1 = cmds.shadingNode(
                "plusMinusAverage", asUtility=True, name=f"Arm_{lr}_FK_visibility_pm1")
            self._created_nodes.append(fk_pm1)

            cmds.setAttr(f"{fk_con2}.secondTerm", 1)
            cmds.setAttr(f"{fk_con2}.colorIfTrueR", 1)
            cmds.setAttr(f"{fk_con2}.colorIfFalseR", 0)
            cmds.setAttr(f"{fk_con2}.colorIfFalseG", 0)
            cmds.setAttr(f"{fk_con2}.colorIfFalseB", 0)
            cmds.setAttr(f"{fk_con1}.secondTerm", 2)
            cmds.setAttr(f"{fk_con1}.colorIfTrueR", 0)

            cmds.connectAttr(f"{reverse_node}.outputX", f"{fk_pm1}.input1D[0]", force=True)
            cmds.connectAttr(f"{set_ctrl}.Arm_FK_visibility",
                             f"{fk_con2}.firstTerm", force=True)
            cmds.connectAttr(f"{fk_con2}.outColorR", f"{fk_pm1}.input1D[1]", force=True)
            cmds.connectAttr(f"{set_ctrl}.Arm_FK_visibility",
                             f"{fk_con1}.firstTerm", force=True)
            cmds.connectAttr(f"{fk_pm1}.output1D", f"{fk_con1}.colorIfFalseR", force=True)
            cmds.connectAttr(f"{fk_con1}.outColorR",
                             f"{LR}_arm_FK_CTRL_GRP.visibility", force=True)

        if cmds.objExists(f"{LR}_arm_IK_CTRL_GRP"):
            ik_con1 = cmds.shadingNode(
                "condition", asUtility=True, name=f"Arm_{lr}_IK_visibility_con1")
            self._created_nodes.append(ik_con1)
            ik_con2 = cmds.shadingNode(
                "condition", asUtility=True, name=f"Arm_{lr}_IK_visibility_con2")
            self._created_nodes.append(ik_con2)
            ik_pm1 = cmds.shadingNode(
                "plusMinusAverage", asUtility=True, name=f"Arm_{lr}_IK_visibility_pm1")
            self._created_nodes.append(ik_pm1)

            cmds.setAttr(f"{ik_con2}.secondTerm", 1)
            cmds.setAttr(f"{ik_con2}.colorIfTrueR", 1)
            cmds.setAttr(f"{ik_con2}.colorIfFalseR", 0)
            cmds.setAttr(f"{ik_con2}.colorIfFalseG", 0)
            cmds.setAttr(f"{ik_con2}.colorIfFalseB", 0)
            cmds.setAttr(f"{ik_con1}.secondTerm", 2)
            cmds.setAttr(f"{ik_con1}.colorIfTrueR", 0)

            cmds.connectAttr(f"{set_ctrl}.IKFK", f"{ik_pm1}.input1D[0]", force=True)
            cmds.connectAttr(f"{set_ctrl}.Arm_IK_visibility",
                             f"{ik_con2}.firstTerm", force=True)
            cmds.connectAttr(f"{ik_con2}.outColorR", f"{ik_pm1}.input1D[1]", force=True)
            cmds.connectAttr(f"{set_ctrl}.Arm_IK_visibility",
                             f"{ik_con1}.firstTerm", force=True)
            cmds.connectAttr(f"{ik_pm1}.output1D", f"{ik_con1}.colorIfFalseR", force=True)
            cmds.connectAttr(f"{ik_con1}.outColorR",
                             f"{LR}_arm_IK_CTRL_GRP.visibility", force=True)

        # =============================================
        # finger vis set sys
        # =============================================
        for _finger in ("index", "middle", "ring", "pinky", "thumb"):
            _grp = f"{LR}_finger_{_finger}_CTRL_GRP"
            if cmds.objExists(_grp):
                cmds.connectAttr(f"{set_ctrl}.Finger", f"{_grp}.visibility", force=True)
        if cmds.attributeQuery("Finger", node=set_ctrl, exists=True):
            cmds.setAttr(f"{set_ctrl}.Finger", 1)

        # =============================================
        # clavicle set — 실제 뼈 구동 + Spine IKFK 연동.
        # Spine_IKFK_visibility(reverse, Spine 빌드 시 항상 생성됨)
        # .outputX = 1-spine_Set_CTRL.IKFK를 그대로 재사용한다.
        # =============================================
        _clav_ctrl, _clav_bone, _clav_offset_local = self._clavicle_names(side)
        if cmds.objExists(_clav_ctrl) and cmds.objExists(_clav_bone):
            # point + orient로 나눔(팔다리·스파인과 같은 방식) — parentConstraint 하나로 걸면 위치·회전을
            # 한 번에 분해하면서 비균등 스케일이 회전으로 새어 들 수 있었다.
            _c = cmds.pointConstraint(_clav_ctrl, _clav_bone, maintainOffset=True)[0]
            self._created_nodes.append(_c)
            self._orient_bind(_clav_ctrl, _clav_bone)
            # (예전 parentConstraint와 같이) 제약은 translate/rotate만 연결하고 scale은
            # 안 건드린다 — clavicle_CTRL을 스케일해도 실제 뼈가
            # 반응하지 않는 문제가 있어서, scale은 별도로 직결한다.
            cmds.connectAttr(f"{_clav_ctrl}.scale", f"{_clav_bone}.scale",
                             force=True)

        # 가슴(마지막 Spine) 컨트롤 — Spine 빌드가 저장한 실제 이름을 쓴다(Head·Neck Follow와 같은 출처).
        # 예전 "spine_05_FK_CTRL"/"spine_03_IK_CTRL" 하드코딩과 문자열로 조립한 가중치 이름
        # ("…parentConstraint1.spine_05_FK_CTRLW0")은 척추 뼈 이름·개수가 다르면 조용히 스킵됐다.
        _fk_chest = getattr(self, "_spine_last_ctrl", None)
        _ik_chest_list = getattr(self, "_spine_ik_ctrls", None) or []
        _ik_chest = _ik_chest_list[-1] if _ik_chest_list else None
        _has_fk_chest = bool(_fk_chest and cmds.objExists(_fk_chest))
        _has_ik_chest = bool(_ik_chest and cmds.objExists(_ik_chest)
                             and cmds.objExists("Spine_IKFK_visibility")
                             and cmds.objExists("spine_Set_CTRL"))

        def _weight_plug(con, target):
            """parentConstraint의 target 가중치 plug — 이름을 조립하지 않고 실제 별칭을 조회."""
            tl = [t.split("|")[-1] for t in (cmds.parentConstraint(con, q=True, targetList=True) or [])]
            wl = cmds.parentConstraint(con, q=True, weightAliasList=True) or []
            short = target.split("|")[-1]
            return f"{con}.{wl[tl.index(short)]}" if short in tl and tl.index(short) < len(wl) else None

        if cmds.objExists(_clav_offset_local) and _has_fk_chest and _has_ik_chest:
            _pc = cmds.parentConstraint(_fk_chest, _clav_offset_local,
                                        maintainOffset=True)[0]
            self._created_nodes.append(_pc)
            _w_fk = _weight_plug(_pc, _fk_chest)
            if _w_fk:
                cmds.connectAttr("Spine_IKFK_visibility.outputX", _w_fk, force=True)

            cmds.parentConstraint(_ik_chest, _clav_offset_local, maintainOffset=True)
            _w_ik = _weight_plug(_pc, _ik_chest)
            if _w_ik:
                cmds.connectAttr("spine_Set_CTRL.IKFK", _w_ik, force=True)
            if not (_w_fk and _w_ik):
                self._log(
                    tr("Arm Clavicle: {p0} 가중치 이름을 찾지 못해 IKFK 연동 일부를 건너뜀", p0=_pc)
                )
            cmds.setAttr(f"{_pc}.interpType", 2)
        elif cmds.objExists(_clav_offset_local) and _has_fk_chest:
            # Spine IK가 없는 구성(5본 미만 등) — 마지막 Spine FK 하나에 직결(가중치 연결 불필요).
            _c = cmds.parentConstraint(_fk_chest, _clav_offset_local,
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)
            self._log(
                tr("Arm Clavicle: Spine IK 미지원(5본 미만) — {p0}로 {p1} 직결 대체", p0=_fk_chest, p1=_clav_offset_local)
            )
        else:
            self._log(
                tr("Arm Clavicle: Spine IKFK 관련 노드를 찾지 못해 {p0} 부모 연동 건너뜀", p0=_clav_offset_local)
            )

        if cmds.objExists(_clav_ctrl):
            _root_name_for_clav, _mid_name_unused, _end_name_unused = (
                self._get_limb_bone_names("arm", side))
            if cmds.objExists(f"{_root_name_for_clav}_IK_offset_local"):
                _c = cmds.parentConstraint(_clav_ctrl,
                                           f"{_root_name_for_clav}_IK_offset_local",
                                           maintainOffset=True)[0]
                self._created_nodes.append(_c)
            if cmds.objExists(f"{_root_name_for_clav}_FK_offset_local"):
                _c = cmds.parentConstraint(_clav_ctrl,
                                           f"{_root_name_for_clav}_FK_offset_local",
                                           maintainOffset=True)[0]
                self._created_nodes.append(_c)

        self._log(tr("빌드: Arm Visibility + Finger Vis + Clavicle ({p0})", p0=side))

    def _build_arm_follow(self, side: str) -> None:
        """Hand Follow(World/root/COG/Clav) + Hand PV Follow(World/
        root/COG/Clav/Hand) + Hand Set CTRL Follow(IK/FK) + 최종
        정리(불필요 노드 visibility 숨김, 기본값 세팅).

        원본 스크립트의 PV Follow "Clav" 슬롯은 복붙 과정에서
        Pelvis_CTRL로 잘못 남아있던 오타 — clavicle_{lr}_CTRL로
        정정해서 반영(원본 작성자 확인 완료)."""
        lr = side.lower()
        LR = side
        ik_ctrl = f"{self._get_limb_bone_names('arm', side)[2]}_IK_CTRL"
        pv_ctrl = f"{self._get_limb_guide_prefix('arm', side)}_PV_{lr}_IK_CTRL"
        set_ctrl = f"{self._get_limb_guide_prefix('arm', side)}_{lr}_Set_CTRL"
        hand_follow = f"{ik_ctrl.replace('_IK_CTRL', '')}_IK_Follow"
        pv_follow = f"{pv_ctrl}_Follow"
        set_offset_local = set_ctrl.replace("_Set_CTRL", "_Set_offset_local")
        reverse_node = f"{self._get_limb_bone_names('arm', side)[2]}_reverse"
        clav_ctrl = self._clavicle_names(side)[0]

        # 계층 네이밍 방식(root_cog/root_pelvis/master_root)에 따라
        # "root"/"COG" 역할을 하는 실제 노드 이름이 달라진다 — Leg
        # Follow에서 겪은 것과 같은 버그를 방지하기 위해 동적으로
        # 계산한다(하드코딩된 "root_sub_CTRL"/"COG_sub_CTRL"은
        # Master-root 방식에서 실제 노드를 못 찾는다).
        _tier1_sub_ctrl = f"{self._resolve_tier_name('tier1')}_sub_CTRL"
        if not cmds.objExists(_tier1_sub_ctrl):
            _tier1_sub_ctrl = f"{self._resolve_tier_name('tier1')}_CTRL"
        _cog_or_pelvis_driver = self._resolve_spine_parent_driver()

        def _make_swap_group(names, match_target, group_name):
            locs = []
            for n in names:
                loc = cmds.spaceLocator(name=n)[0]
                locs.append(loc)
                self._created_nodes.append(loc)
            for loc in locs:
                cmds.matchTransform(loc, match_target)
            grp = cmds.group(locs, name=group_name)
            self._created_nodes.append(grp)
            if cmds.objExists("rig_GRP"):
                cmds.parent(grp, "rig_GRP")
            for loc in locs:
                cmds.select(loc)
                cmds.makeIdentity(apply=True, translate=True, rotate=True,
                                  scale=True, normal=False, preserveNormals=False)
            return locs

        def _build_blendmatrix_follow(bm_name, con_prefix, targets, offset_attr_target):
            bm = cmds.createNode("blendMatrix", name=bm_name)
            self._created_nodes.append(bm)
            for i, (loc, driver, enum_idx) in enumerate(targets):
                if driver and cmds.objExists(driver):
                    _c = cmds.parentConstraint(driver, loc, maintainOffset=True)[0]
                    self._created_nodes.append(_c)
                con = cmds.shadingNode(
                    "condition", asUtility=True, name=f"{con_prefix}_{i}")
                self._created_nodes.append(con)
                cmds.setAttr(f"{con}.secondTerm", enum_idx)
                cmds.setAttr(f"{con}.colorIfTrueR", 1)
                cmds.setAttr(f"{con}.colorIfFalseR", 0)
                cmds.setAttr(f"{con}.colorIfFalseG", 0)
                cmds.setAttr(f"{con}.colorIfFalseB", 0)
                cmds.connectAttr(f"{loc}.worldMatrix[0]",
                                 f"{bm}.target[{i}].targetMatrix", force=True)
                cmds.connectAttr(f"{con}.outColorR",
                                 f"{bm}.target[{i}].weight", force=True)
                yield con
            cmds.connectAttr(f"{bm}.outputMatrix",
                             f"{offset_attr_target}.offsetParentMatrix", force=True)

        # =============================================
        # hand follow sys — World/root/COG/Clav 4옵션.
        # =============================================
        if cmds.objExists(hand_follow):
            _hf_names = [f"{LR}_hand_follow_swap_{n}"
                        for n in ("world", "root", "cog", "Clav")]
            _hf_locs = _make_swap_group(
                _hf_names, hand_follow, f"{LR}_hand_follow_swap_loc_offset")
            _hf_targets = [
                (_hf_locs[0], None, 0),
                (_hf_locs[1], _tier1_sub_ctrl, 1),
                (_hf_locs[2], _cog_or_pelvis_driver, 2),
                (_hf_locs[3], clav_ctrl, 3),
            ]
            for con in _build_blendmatrix_follow(
                    f"Arm_hand_{lr}_follow_blendMatrix",
                    f"Arm_hand_{lr}_follow_con", _hf_targets, hand_follow):
                cmds.connectAttr(f"{ik_ctrl}.Follow", f"{con}.firstTerm", force=True)

        # =============================================
        # hand PoleVector follow sys — World/root/COG/Clav/Hand 5옵션.
        # =============================================
        if cmds.objExists(pv_follow):
            _pvf_names = [f"{LR}_hand_PV_follow_swap_{n}"
                         for n in ("world", "root", "cog", "Clav", "hand")]
            _pvf_locs = _make_swap_group(
                _pvf_names, pv_follow, f"{LR}_hand_PV_follow_swap_loc_offset")
            _pvf_targets = [
                (_pvf_locs[0], None, 0),
                (_pvf_locs[1], _tier1_sub_ctrl, 1),
                (_pvf_locs[2], _cog_or_pelvis_driver, 2),
                (_pvf_locs[3], clav_ctrl, 3),
                (_pvf_locs[4], ik_ctrl, 4),
            ]
            for con in _build_blendmatrix_follow(
                    f"Arm_hand_PV_{lr}_follow_blendMatrix",
                    f"Arm_hand_PV_{lr}_follow_con", _pvf_targets, pv_follow):
                cmds.connectAttr(f"{pv_ctrl}.Follow", f"{con}.firstTerm", force=True)

        # =============================================
        # hand Set CTRL Follow — IK/FK 2옵션(enum 아님, IKFK/reverse
        # 직결).
        # =============================================
        if cmds.objExists(set_offset_local):
            _hsf_names = [f"{LR}_hand_set_follow_swap_{n}" for n in ("IK", "FK")]
            _hsf_locs = _make_swap_group(
                _hsf_names, set_offset_local, f"{LR}_hand_set_follow_swap_loc_offset")
            if cmds.objExists(ik_ctrl):
                _c = cmds.parentConstraint(ik_ctrl, _hsf_locs[0], maintainOffset=True)[0]
                self._created_nodes.append(_c)
            _end_fk_ctrl_for_follow = f"{ik_ctrl.replace('_IK_CTRL', '')}_FK_CTRL"
            if cmds.objExists(_end_fk_ctrl_for_follow):
                _c = cmds.parentConstraint(_end_fk_ctrl_for_follow, _hsf_locs[1],
                                           maintainOffset=True)[0]
                self._created_nodes.append(_c)

            _hsf_bm = cmds.createNode(
                "blendMatrix", name=f"Arm_hand_set_{lr}_follow_blendMatrix")
            self._created_nodes.append(_hsf_bm)
            cmds.connectAttr(f"{_hsf_locs[0]}.worldMatrix[0]",
                             f"{_hsf_bm}.target[0].targetMatrix", force=True)
            cmds.connectAttr(f"{_hsf_locs[1]}.worldMatrix[0]",
                             f"{_hsf_bm}.target[1].targetMatrix", force=True)
            if cmds.objExists(set_ctrl):
                cmds.connectAttr(f"{set_ctrl}.IKFK",
                                 f"{_hsf_bm}.target[0].weight", force=True)
            if cmds.objExists(reverse_node):
                cmds.connectAttr(f"{reverse_node}.outputX",
                                 f"{_hsf_bm}.target[1].weight", force=True)
            cmds.connectAttr(f"{_hsf_bm}.outputMatrix",
                             f"{set_offset_local}.offsetParentMatrix", force=True)

        # =============================================
        # 최종 정리 — 불필요 노드 visibility 숨김 + 기본값.
        # =============================================
        if cmds.objExists("Arm_CopyBone_GRP"):
            cmds.setAttr("Arm_CopyBone_GRP.visibility", 0)
        if cmds.objExists("Arm_forLockElbow_loc_ratio"):
            cmds.setAttr("Arm_forLockElbow_loc_ratio.visibility", 0)
        for _grp_name in (
            f"Arm_{lr}_IK_Stretch_loc_offset",
            f"Arm_{lr}_IK_lockElbow_loc_offset",
            f"{LR}_hand_follow_swap_loc_offset",
            f"{LR}_hand_PV_follow_swap_loc_offset",
            f"{LR}_hand_set_follow_swap_loc_offset",
        ):
            if cmds.objExists(_grp_name):
                cmds.setAttr(f"{_grp_name}.visibility", 0)
        if cmds.objExists(ik_ctrl):
            cmds.setAttr(f"{ik_ctrl}.Follow", 1)
        if cmds.objExists(pv_ctrl):
            cmds.setAttr(f"{pv_ctrl}.Follow", 1)
        if cmds.attributeQuery("Finger", node=set_ctrl, exists=True):
            cmds.setAttr(f"{set_ctrl}.Finger", 1)

        self._log(tr("빌드: Arm Follow 시스템 + 최종 정리 ({p0})", p0=side))

    def _build_hand(self, comp, shapes):
        """Hand Set ctrl 단독 생성."""
        jnt = comp.joints[0]
        short = jnt.split("|")[-1]
        side = comp.side
        color = _SIDE_COLORS.get(side, 17)
        pos = cmds.xform(jnt, q=True, ws=True, t=True)

        neck_unit = self._CTRL_SCALE_X["head_neck"] * self._char_length
        hand_size = 0.8 * neck_unit

        _hand_shape_sel  = (shapes.get(f"hand_set_{side}")
                             or shapes.get("hand_set"))
        _hand_shape_name = _hand_shape_sel.get_shape() if _hand_shape_sel else "circle"
        _PRESET_NAMES_HAND = {"circle", "square", "diamond", "cube", "sphere",
                               "arrow", "cross", "rectangle", "octahedron"}
        _hand_is_custom = _hand_shape_name not in _PRESET_NAMES_HAND

        ctrl = ControlCurveFactory.create(
            _hand_shape_name, f"{short}_CTRL", size=hand_size, color=color,
        )
        self._apply_color(ctrl, "hand", color)

        top_off = self._create_offset_hierarchy(ctrl, pos, [0, 0, 0], self._cur_offset)

        if _hand_is_custom:
            _null = cmds.group(empty=True, world=True)
            cmds.matchTransform(ctrl, _null, rotation=True)
            cmds.delete(_null)
            cmds.select(ctrl)
            cmds.makeIdentity(ctrl, apply=True, translate=True,
                              rotate=True, scale=True, normal=False)

        # cmds.parentConstraint(ctrl, jnt, mo=True)
        cmds.parent(top_off, "Ctrl_GRP")

        self._created_nodes.append(ctrl)
        self._log(tr("빌드: {p0}_CTRL", p0=short))

    def _attach_forearm_roll_ratio(self, side: str, mid_name: str, autorot: str,
                                   axis: str, default: float, kind: str = "arm") -> None:
        """아래팔 AutoRotate의 롤 입력에 비율(Arm_forLockElbow_loc_ratio.
        twist_ratio_{아래팔})을 곱한다. 값은 UI 덮어쓰기 → 없으면 default.
        트위스트 없는 구조는 기본 1(지금처럼 손목 비틀림을 아래팔이 다 받음)."""
        _grp = "Arm_forLockElbow_loc_ratio" if kind == "arm" else "Leg_forLockKnee_loc_ratio"
        _pre = tr("Arm 아래팔") if kind == "arm" else tr("Leg 종아리")
        _ovr = getattr(self, "_arm_twist_ratio_overrides" if kind == "arm"
                       else "_leg_twist_ratio_overrides", None) or {}
        if not cmds.objExists(_grp):
            _grp = cmds.group(empty=True, name=_grp)
            self._created_nodes.append(_grp)
            if cmds.objExists("rig_GRP"):
                cmds.parent(_grp, "rig_GRP")
            cmds.setAttr(f"{_grp}.visibility", 0)
        _attr = f"twist_ratio_{mid_name}"
        _val = _ovr.get(side, {}).get(mid_name)
        _val = default if _val is None else float(_val)
        if not cmds.attributeQuery(_attr, node=_grp, exists=True):
            cmds.addAttr(_grp, longName=_attr, attributeType="double", defaultValue=default)
            cmds.setAttr(f"{_grp}.{_attr}", edit=True, keyable=True)
        cmds.setAttr(f"{_grp}.{_attr}", _val)
        _plug = f"{autorot}.rotate{axis}"
        # 숫자 출력 → 회전 속성 사이엔 Maya가 unitConversion(도→라디안)을 끼운다.
        # 그걸 원래 입력으로 잡으면 변환이 두 번 들어가 비율 1이 1/57로 줄었다
        # — 변환 노드를 건너뛴 원래 출력(손 롤, 도 단위)을 쓴다.
        _src = cmds.listConnections(_plug, source=True, destination=False, plugs=True,
                                    skipConversionNodes=True) or []
        _conv = [n for n in (cmds.listConnections(_plug, source=True, destination=False) or [])
                 if cmds.nodeType(n) == "unitConversion"]
        if not _src:
            self._log(tr("{p0} 롤({p1}): {p2}에 롤 입력이 없어 비율 연결 건너뜀", p0=_pre, p1=side, p2=_plug),
                      level="경고")
            return
        _mul = cmds.shadingNode("multiplyDivide", asUtility=True,
                                name=f"{mid_name}_roll_ratio_mul")
        self._created_nodes.append(_mul)
        cmds.connectAttr(_src[0], f"{_mul}.input1X", force=True)
        cmds.connectAttr(f"{_grp}.{_attr}", f"{_mul}.input2X", force=True)
        cmds.connectAttr(f"{_mul}.outputX", _plug, force=True)
        for _n in _conv:                       # 끊긴 옛 변환 노드 정리
            if cmds.objExists(_n) and not cmds.listConnections(_n, source=False, destination=True):
                cmds.delete(_n)
        self._log(tr("{p0} 롤({p1}): {p2} ← {p3} 롤 × {p4}.{p5} = {p6}", p0=_pre, p1=side, p2=_plug, p3=tr('손') if kind == 'arm' else tr('발'), p4=_grp, p5=_attr, p6=_val))

    def _hide_all_ikhandles(self) -> None:
        """빌드 중 생성된 모든 ikHandle의 visibility를 끈다 — Arm/
        Leg/Spine 등 어느 컴포넌트에서 만들어졌든 상관없이, 리그
        완성 후 화면에 ikHandle 아이콘이 그대로 남아있으면 안 되는
        게 관례이기 때문. self._created_nodes를
        순회하며 실제로 ikHandle 타입인 노드만 골라서 처리하므로,
        어디서 ikHandle이 생성됐는지 개별 함수마다 일일이 챙길
        필요가 없다 — 새로 추가되는 ikHandle도 자동으로 적용된다.
        """
        _n_hidden = 0
        for _node in self._created_nodes:
            if not cmds.objExists(_node):
                continue
            try:
                if cmds.nodeType(_node) != "ikHandle":
                    continue
            except Exception:
                continue
            try:
                if not cmds.getAttr(f"{_node}.visibility", lock=True):
                    cmds.setAttr(f"{_node}.visibility", 0)
                    _n_hidden += 1
            except Exception:
                pass
        self._log(tr("ikHandle visibility 일괄 처리 — {p0}개 숨김", p0=_n_hidden))
