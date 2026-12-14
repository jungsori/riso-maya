# -*- coding: utf-8 -*-
"""
core/builder/leg.py — 다리(thigh · calf · foot · ball · toe · 리버스 풋).
CtrlBuilder가 상속하는 믹스인. 메서드는 원래 ctrl_builder.py에서 그대로 옮겼다
(self로 서로 부르고, 상수 표는 CtrlBuilder 클래스 속성을 self로 찾는다).
"""
from .common import *  # noqa: F401,F403


class LegMixin:
    def _detect_leg_thigh_axis(self, side: str) -> None:
        """thigh_{side}의 primary/secondary 축을 감지해서
        self._leg_thigh_axis_primary/_secondary에 저장한다.
        _find_vector_offset()(spine_01용)과 완전히 같은 원리를
        thigh에 그대로 적용한 것 — 뼈-자식 방향 벡터로 primary를
        찾고, 월드업(0,1,0) 또는 대안 기준(방식2, self._leg_axis_
        method)을 나머지 두 축에 투영해서 secondary를 찾는다. Leg
        IK ball 회전 보정은 더 이상 이 값을 안 쓴다(aimConstraint
        기반 방식으로 완전히 대체됨) — 지금은 Twist 사전등록 계산
        에서만 쓰인다. 결과는 side별로 별도 저장."""
        import maya.api.OpenMaya as om

        lr = side.lower()
        # 하드코딩된 "thigh_{lr}" 대신, 이미 감지된 실제 뼈 이름을
        # 동적으로 쓴다 — Arm의 upperArm과 똑같은 문제(일부 스켈레톤
        # 은 "Thigh_l"처럼 다른 대소문자 관례를 씀 — 실제로 발견된 문제 그대로 Leg에도 적용).
        root_name, mid_name, end_name = self._get_limb_bone_names("leg", side)
        thigh = root_name
        # toe는 _get_limb_bone_names가 반환하지 않는 별도 컴포넌트라,
        # 이 씬 전체에 걸쳐 널리 쓰이는 기존 하드코딩 관례("toe_{lr}")
        # 를 그대로 유지한다(이걸 동적화하려면 Leg 전체의 toe 참조를
        # 다 뒤져야 하는 훨씬 큰 범위의 작업이 되어, 이번 축 감지
        # 작업 범위를 벗어난다).
        toe = f"toe_{lr}"

        # Limb 관절별 독립 축 감지(토글) — thigh 자신의 계산이
        # 성공하든 실패하든(뼈 이름을 못 찾는 등) 무관하게, calf/
        # foot/toe는 항상 독립적으로 별도 시도한다(Arm과 동일한
        # 원칙). 그래서 thigh의 try/except보다
        # 앞에서 먼저 처리한다.
        if getattr(self, "_leg_per_joint_axis_enabled", False):
            _leg_method_for_indep = getattr(self, "_leg_axis_method", "1")
            for _role, _jnt_name in (
                ("thigh", thigh),
                ("calf", mid_name),
                ("foot", end_name),
                ("toe", toe),
            ):
                if self._normalized_axis_key("leg", side):
                    _p, _s = None, None      # 분류된 리그 — 체인 고정값으로(위 팔과 같은 원칙)
                else:
                    _p, _s = self._detect_joint_axis_independent(
                        _jnt_name, _leg_method_for_indep)
                setattr(self, f"_leg_joint_axis_primary_{side}_{_role}", _p)
                setattr(self, f"_leg_joint_axis_secondary_{side}_{_role}", _s)
                self._log(
                    tr("Leg {p0} 관절별 독립 축 감지: primary={p1}, secondary={p2}", p0=_jnt_name, p1=_p, p2=_s)
                )

        if not cmds.objExists(thigh):
            self._log(tr("Leg thigh 축 감지: {p0}를 찾지 못해 건너뜀", p0=thigh))
            setattr(self, f"_leg_thigh_axis_primary_{side}", None)
            setattr(self, f"_leg_thigh_axis_secondary_{side}", None)
            return

        # 방식3(수동 지정) — 자동 감지(기하 계산) 자체를 건너뛰고,
        # Plugin Setting에서 사용자가 직접 고른 (primary, secondary)
        # 를 그대로 쓴다. 뼈가 우리 축 감지 시스템(방식1/2)에 완벽히
        # 들어맞지 않는 특수 케이스를 위한 3번째 대안.
        _method_override_check = getattr(self, "_leg_axis_method", "1")
        if _method_override_check == "3":
            _override = getattr(self, "_leg_axis_override", None)
            if _override:
                primary, secondary = _override
                setattr(self, f"_leg_thigh_axis_primary_{side}", primary)
                setattr(self, f"_leg_thigh_axis_secondary_{side}", secondary)
                self._log(
                    tr("Leg {p0} 축 수동 지정(방식3): primary={p1}, secondary={p2}", p0=thigh, p1=primary, p2=secondary)
                )
                return
            else:
                self._log(
                    tr("Leg 축 판정 방식3(수동 지정)이 선택됐지만 오버라이드 "
                    "값이 없어 방식1로 폴백")
                )

        try:
            mat = cmds.getAttr(f"{thigh}.worldMatrix[0]")
            if mat and isinstance(mat[0], (list, tuple)):
                mat = list(mat[0])
            m = om.MMatrix(mat)
            ax = {
                "X": om.MVector(m[0], m[1], m[2]).normal(),
                "Y": om.MVector(m[4], m[5], m[6]).normal(),
                "Z": om.MVector(m[8], m[9], m[10]).normal(),
            }

            child = (cmds.listRelatives(thigh, children=True, type="joint") or [None])[0]
            if not child:
                self._log(tr("Leg thigh 축 감지: {p0}의 자식 본 없음 → 건너뜀", p0=thigh))
                setattr(self, f"_leg_thigh_axis_primary_{side}", None)
                setattr(self, f"_leg_thigh_axis_secondary_{side}", None)
                return

            p0 = om.MVector(*cmds.xform(thigh, q=True, ws=True, t=True))
            p1 = om.MVector(*cmds.xform(child, q=True, ws=True, t=True))
            bone = (p1 - p0).normal()
            up = om.MVector(0, 1, 0)

            dots = {k: abs(bone * v) for k, v in ax.items()}
            pri = max(dots, key=dots.get)
            pri_s = "+" if (bone * ax[pri]) > 0 else "-"

            rem = {k: v for k, v in ax.items() if k != pri}

            # secondary 판정 기준 벡터 — 방식1(기본값)은 월드업 그대로,
            # 방식2는 side_vec(primary × 월드업, "옆" 방향)을 쓴다.
            # 3D에서는 뼈 하나의 위치 정보만으로 완벽한 정답을 계산할
            # 수 없는 경우(무릎이 거의 일직선인 스켈레톤 등)가 있어서,
            # 어느 쪽이 항상 맞다고 못 박지 않고 사용자가 Plugin
            # Setting에서 골라 시도해볼 수 있게 한다.
            _method = getattr(self, "_leg_axis_method", "1")
            if _method == "2":
                sec_ref = (bone ^ up).normal()
            else:
                sec_ref = up

            sec_dots = {k: abs(sec_ref * v) for k, v in rem.items()}
            sec = max(rem, key=lambda k: sec_dots[k])
            sec_s = "+" if (sec_ref * ax[sec]) > 0 else "-"

            primary = pri_s + pri
            secondary = sec_s + sec
            _fx = self._normalized_axis_key("leg", side)
            if _fx:
                primary, secondary = _fx
            setattr(self, f"_leg_thigh_axis_primary_{side}", primary)
            setattr(self, f"_leg_thigh_axis_secondary_{side}", secondary)
            self._log(
                tr("Leg {p0} 축 감지(방식{p1}): primary={p2}, secondary={p3}", p0=thigh, p1=_method, p2=primary, p3=secondary)
            )

        except Exception as e:
            import traceback
            self._log(tr("Leg thigh 축 감지 실패({p0}): {p1}", p0=thigh, p1=e))
            self._log(traceback.format_exc())
            setattr(self, f"_leg_thigh_axis_primary_{side}", None)
            setattr(self, f"_leg_thigh_axis_secondary_{side}", None)

    def _resolve_leg_parent_driver(self):
        """Leg(thigh)가 부모로 삼을 노드를 결정한다.

        _resolve_spine_parent_driver()와 우선순위가 반대다 — Spine의
        부모는 COG가 우선이지만, Leg(다리)는 해부학적으로 Pelvis에
        붙는 게 맞다. Pelvis와 COG는 서로 배타적이지 않고 동시에
        존재할 수 있다(_build_root가 컴포넌트마다 독립적으로
        is_pelvis/is_cog를 판정하므로, 하나의 스켈레톤에 Pelvis
        컴포넌트도 COG 컴포넌트도 각각 따로 있을 수 있음) — 이걸
        놓치고 _resolve_spine_parent_driver()(COG 우선)를 Leg에
        그대로 재사용했던 게 실제 버그였다(Pelvis가 있는데도 COG가
        먼저 반환되어 thigh_IK_offset_local이 COG_sub_CTRL에 걸려버림
        — 실제로 겪은 문제).

        Pelvis가 없으면(진짜 COG 전용 계보, Pelvis 컴포넌트 자체가
        없는 경우) COG로 폴백한다.
        """
        if self._pelvis_chain_driver:
            return self._pelvis_chain_driver
        if self._cog_chain_driver:
            return self._cog_chain_driver

        # 안전망 — Pelvis 이름 후보부터 먼저 확인, 그다음 COG.
        for _name_base in ("Pelvis", "COG"):
            for _name in (f"{_name_base}_sub_CTRL", f"{_name_base}_CTRL"):
                if cmds.objExists(_name):
                    return _name
        return None

    def _build_leg_sub_chains(self, side: str) -> None:
        """Calf IK CTRL 존재 시, 회전값 전달용 서브체인(Sub_1=
        thigh-calf, Sub_2=calf-foot) 생성. 원본 MEL 그대로:

        1) Leg_CopyBone_GRP 전체를 복제
        2) 복제본의 모든 자손+자신에 "Sub_1_" 접두사
        3) Sub_1_thigh__CopyBone_IK_{lr}만 Leg_CopyBone_GRP로 재parent
           (calf/foot/ball/toe가 자손으로 딸려옴)
        4) 복제본 wrapper 그룹 삭제(FK 쪽 복제분+나머지 전부 같이 삭제)
        5) Sub_1_foot__CopyBone_IK_{lr} 삭제 → thigh-calf 2본만 남음
        6) Sub_2도 동일하게, 이번엔 calf 기준으로 반복 → calf-foot
           2본만 남음
        7) 각각 SC ikHandle 생성
        8) Sub_1의 PV 로케이터(Y는 thigh 기준, X/Z는 실제 PV CTRL 기준)

        자손 이름 변경은 깊은 자식부터 역순으로 처리 — 부모를 먼저
        바꾸면 자식의 fullPath 문자열이 무효화될 수 있어서다.
        """
        lr = side.lower()
        if not self._calf_ik_ctrl_enabled:
            self._log(
                tr("Leg Sub 체인: Calf IK CTRL 생성이 꺼져 있어 건너뜀 ({p0})", p0=side)
            )
            return
        if not cmds.objExists("Leg_CopyBone_GRP"):
            self._log(tr("Leg Sub 체인: Leg_CopyBone_GRP를 찾지 못해 건너뜀"))
            return

        # 실제 감지된 뼈 이름 — "thigh"/"calf"/"foot" 하드코딩 대신,
        # 스켈레톤이 실제로 뭐라고 부르든(UpperLeg/LowerLeg/Foot 등)
        # 정확히 대응한다.
        root_name, mid_name, end_name = self._get_limb_bone_names("leg", side)
        root_base, mid_base, end_base = self._get_limb_copybone_base_names("leg", side)

        def _duplicate_with_prefix(prefix: str) -> str:
            dup = cmds.duplicate("Leg_CopyBone_GRP")[0]
            descendants = cmds.listRelatives(
                dup, allDescendents=True, fullPath=True) or []
            # 깊은 자식부터(fullPath가 긴 순서) 역순 처리
            descendants.sort(key=lambda p: p.count("|"), reverse=True)
            for d in descendants:
                short = d.split("|")[-1]
                cmds.rename(d, f"{prefix}{short}")
            dup_short = dup.split("|")[-1]
            return cmds.rename(dup, f"{prefix}{dup_short}")

        # Sub_1 — root(thigh)-mid(calf)
        _dup1 = _duplicate_with_prefix("Sub_1_")
        _sub1_root = f"Sub_1_{root_base}_CopyBone_IK_{lr}"
        if cmds.objExists(_sub1_root):
            cmds.parent(_sub1_root, "Leg_CopyBone_GRP")
        if cmds.objExists(_dup1):
            cmds.delete(_dup1)
        _sub1_end = f"Sub_1_{end_base}_CopyBone_IK_{lr}"
        if cmds.objExists(_sub1_end):
            cmds.delete(_sub1_end)

        # Sub_2 — 다시 mid(calf)-end(foot) 2본으로 원복(3본 실험은
        # 종료). SC 솔버로 되돌리고, PV constraint도 없앤다.
        _dup2 = _duplicate_with_prefix("Sub_2_")
        _sub2_mid = f"Sub_2_{mid_base}_CopyBone_IK_{lr}"
        if cmds.objExists(_sub2_mid):
            cmds.parent(_sub2_mid, "Leg_CopyBone_GRP")
        if cmds.objExists(_dup2):
            cmds.delete(_dup2)
        # ball(forefoot)이 있는 스켈레톤이면 Sub_2 복제본에도 딸려
        # 오므로 지운다 — leg 전용, 실제 뼈 이름과 무관한 고정 토큰.
        _sub2_ball = f"Sub_2_ball__CopyBone_IK_{lr}"
        if cmds.objExists(_sub2_ball):
            cmds.delete(_sub2_ball)
        # ball 없는 구조(thigh-calf-foot-toe)면 toe가 foot의 자식
        # 으로 그대로 딸려온다 — SC ikHandle 자체(startJoint/
        # endEffector가 명시적으로 mid/end라서)는 영향 안 받지만,
        # toe가 아무 처리도 안 받고 고아 상태로 씬에 남아 foot을
        # 따라 같이 움직이면서 visibility도 안 꺼진 채 노출되는
        # 문제가 있었다(실제로 겪은 문제) — ball과 동일한
        # 방식으로 지운다.
        _sub2_toe = f"Sub_2_toe__CopyBone_IK_{lr}"
        if cmds.objExists(_sub2_toe):
            cmds.delete(_sub2_toe)
        _sub2_end = f"Sub_2_{end_base}_CopyBone_IK_{lr}"

        # ikHandle — Sub_1(root→mid), Sub_2(mid→end). 둘 다 SC 솔버,
        # Leg_CopyBone_GRP 밑에 두고 parentConstraint(위치+회전 전부)
        # 로 추적한다.
        # Sub_1 SC 핸들은 만들지 않는다 — 아래 마디를 따라가며 굽힘·롤을 위 마디 트위스트로 흘렸다
        # (builder/twist_roll.py). Sub_1 뿌리의 회전은 아래 parentConstraint(실제 위 마디)가 준다.
        if cmds.objExists(root_name) and cmds.objExists(_sub1_root):
            _c = cmds.parentConstraint(root_name, _sub1_root,
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)
            # 위 마디 트위스트 기준 — 중간 IK 컨트롤 롤만 IK일 때 더함(아래 마디 영향 없음)
            self._build_sub1_twist_roll("leg", side)

        if cmds.objExists(_sub2_mid) and cmds.objExists(_sub2_end):
            _sub2_ik = cmds.ikHandle(startJoint=_sub2_mid, endEffector=_sub2_end,
                                      solver="ikSCsolver", sticky="sticky")[0]
            _sub2_ik = cmds.rename(_sub2_ik, f"Sub_2_{end_base}_{lr}_ikHandle")
            self._created_nodes.append(_sub2_ik)
            if cmds.objExists("Leg_CopyBone_GRP"):
                cmds.parent(_sub2_ik, "Leg_CopyBone_GRP")
            # 위치는 end(foot), 회전은 mid(calf) — 서로 다른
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

        # Sub_2_mid(calf) 자체의 parentConstraint(mid_name 드라이버) 복원.
        if cmds.objExists(mid_name) and cmds.objExists(_sub2_mid):
            _c = cmds.parentConstraint(mid_name, _sub2_mid,
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)

        # Sub_1의 PV 로케이터 — Y는 root(thigh, 무릎 방향) 기준,
        # X/Z는 실제 foot_PV_IK_CTRL 기준으로 좌우만 사용자 조정 반영.
        _leg_guide_prefix = self._get_limb_guide_prefix("leg", side)
        _pv_ctrl = f"{_leg_guide_prefix}_PV_{lr}_IK_CTRL"
        if cmds.objExists(_sub1_root) and cmds.objExists(_pv_ctrl):
            _sub1_pv_loc = cmds.spaceLocator(
                name=f"Sub_1_foot_{lr}_IK_PV_loc")[0]
            self._created_nodes.append(_sub1_pv_loc)
            cmds.matchTransform(_sub1_pv_loc, _sub1_root, position=True)
            _thigh_pos = cmds.xform(_sub1_pv_loc, q=True, ws=True, t=True)
            _pv_pos = cmds.xform(_pv_ctrl, q=True, ws=True, t=True)
            cmds.xform(_sub1_pv_loc, ws=True,
                       t=(_pv_pos[0], _thigh_pos[1], _pv_pos[2]))
            # 원본은 이 로케이터를 foot_PV_IK_CTRL의 자식으로
            # parent(월드 위치 보존)한 뒤 프리즈한다 — PV_CTRL이
            # 움직이면 같이 따라가도록. poleVectorConstraint는
            # 원본에서도 주석 처리(비활성화)되어 있다 — SC 솔버는
            # Maya가 PV constraint를 거부한다("Handle must be valid
            # and use rotate plane solver"). 실제 기능은 .twist
            # 연결(6단계)이 담당하고, 이 로케이터/PV는 만들어만
            # 두고 안 쓰는 상태다.
            cmds.parent(_sub1_pv_loc, _pv_ctrl)
            cmds.select(_sub1_pv_loc)
            cmds.makeIdentity(apply=True, translate=True, rotate=True,
                              scale=True, normal=False, preserveNormals=False)
            cmds.setAttr(f"{_sub1_pv_loc}.visibility", 0)

        self._log(tr("빌드: Leg Sub_1/Sub_2 서브체인 ({p0})", p0=side))

    def _build_leg_sub_chains_no_twist(self, side: str) -> None:
        """Twist 본이 아예 없는 스켈레톤(Mixamo 등)에서 Calf IK CTRL을
        생성할 때 쓸 순수 카피본. 기존 _build_leg_sub_chains(Sub_1/
        Sub_2)는 Twist 본이 있다는 전제로 설계됐는데(_build_leg_
        fkik_prtcon_and_scale에서 Sub_1/Sub_2_foot_ikHandle.twist에
        연결하는 원본 MEL 구조가 있었음), Twist 본이 없으면 이 전제
        자체가 안 맞아서 그대로 재사용하면 안 된다 — 그래서 완전히 별도의 이름공간(Sub_noTwist_1_/
        Sub_noTwist_2_)으로 독립적으로 관리한다.

        지금은 "순수 카피본"만 만든다 — _duplicate_with_prefix와
        완전히 같은 메커니즘(Leg_CopyBone_GRP 전체 복제 → 자손
        리네임 → 필요한 뼈만 재parent → 나머지 삭제)을 그대로
        쓰되, ikHandle/PV 로케이터 등 이후 로직은 아직 붙이지
        않는다(별도로 이어서 작업 예정).

        Twist 본이 있는 스켈레톤에서는 건너뛴다(기존 Sub_1/Sub_2가
        그 케이스를 그대로 담당).
        """
        lr = side.lower()
        if not self._calf_ik_ctrl_enabled:
            self._log(
                tr("Leg Sub_noTwist 체인: Calf IK CTRL 생성이 꺼져 있어 건너뜀 ({p0})", p0=side)
            )
            return

        _thigh_twists = self._leg_twist_bones.get(side, {}).get("thigh", [])
        _calf_twists = self._leg_twist_bones.get(side, {}).get("calf", [])
        if _thigh_twists or _calf_twists:
            # Twist 본이 있는 스켈레톤 — 이 함수의 대상이 아니다.
            return

        if not cmds.objExists("Leg_CopyBone_GRP"):
            self._log(
                tr("Leg Sub_noTwist 체인: Leg_CopyBone_GRP를 찾지 못해 건너뜀")
            )
            return

        root_name, mid_name, end_name = self._get_limb_bone_names("leg", side)
        root_base, mid_base, end_base = self._get_limb_copybone_base_names("leg", side)

        def _duplicate_with_prefix(prefix: str) -> str:
            dup = cmds.duplicate("Leg_CopyBone_GRP")[0]
            descendants = cmds.listRelatives(
                dup, allDescendents=True, fullPath=True) or []
            descendants.sort(key=lambda p: p.count("|"), reverse=True)
            for d in descendants:
                short = d.split("|")[-1]
                cmds.rename(d, f"{prefix}{short}")
            dup_short = dup.split("|")[-1]
            return cmds.rename(dup, f"{prefix}{dup_short}")

        # Sub_noTwist_1 — root(thigh)-mid(calf) 순수 카피본.
        _dup1 = _duplicate_with_prefix("Sub_noTwist_1_")
        _sub1_root = f"Sub_noTwist_1_{root_base}_CopyBone_IK_{lr}"
        if cmds.objExists(_sub1_root):
            cmds.parent(_sub1_root, "Leg_CopyBone_GRP")
            self._created_nodes.append(_sub1_root)
            # 복제 시점(핵심 IK 체인 이후)에 원본 Leg_CopyBone_GRP
            # 안의 thigh__CopyBone_IK가 이미 ikHandle로 실제 회전이
            # 구동되고 있는 상태라, 복제본도 그 "포즈 있는" 회전값을
            # 스냅샷으로 그대로 물려받는 문제가 있었다(Sub_1은 핵심
            # IK 체인보다 먼저 복제돼서 이 문제가 없었음 — 실제로 겪은 문제). parentConstraint를 걸기 전에 회전을
            # 명시적으로 0,0,0으로 초기화해서 Sub_1과 동일하게 깨끗한
            # 상태에서 오프셋이 계산되게 한다.
            cmds.setAttr(f"{_sub1_root}.rotate", 0, 0, 0, type="double3")
        if cmds.objExists(_dup1):
            cmds.delete(_dup1)
        _sub1_end = f"Sub_noTwist_1_{end_base}_CopyBone_IK_{lr}"
        if cmds.objExists(_sub1_end):
            cmds.delete(_sub1_end)

        # Sub_noTwist_2 — mid(calf)-end(foot) 순수 카피본.
        _dup2 = _duplicate_with_prefix("Sub_noTwist_2_")
        _sub2_mid = f"Sub_noTwist_2_{mid_base}_CopyBone_IK_{lr}"
        if cmds.objExists(_sub2_mid):
            cmds.parent(_sub2_mid, "Leg_CopyBone_GRP")
            self._created_nodes.append(_sub2_mid)
            # 위와 동일한 이유 — parentConstraint(calf_IK_CTRL, ...)
            # 걸기 전에 깨끗하게 초기화.
            cmds.setAttr(f"{_sub2_mid}.rotate", 0, 0, 0, type="double3")
        if cmds.objExists(_dup2):
            cmds.delete(_dup2)
        # ball(forefoot)이 있는 스켈레톤이면 Sub_noTwist_2 복제본
        # 에도 딸려오므로 지운다.
        _sub2_ball = f"Sub_noTwist_2_ball__CopyBone_IK_{lr}"
        if cmds.objExists(_sub2_ball):
            cmds.delete(_sub2_ball)
        # ball 없는 구조면 toe가 foot의 자식으로 딸려온다 — 기존
        # Sub_2와 동일한 이유로 지운다(고아 상태로 방치되는 것 방지).
        _sub2_toe = f"Sub_noTwist_2_toe__CopyBone_IK_{lr}"
        if cmds.objExists(_sub2_toe):
            cmds.delete(_sub2_toe)
        _sub2_end = f"Sub_noTwist_2_{end_base}_CopyBone_IK_{lr}"
        if cmds.objExists(_sub2_end):
            self._created_nodes.append(_sub2_end)

        # ikHandle(SC 솔버) — Sub_noTwist_1(thigh→calf),
        # Sub_noTwist_2(calf→foot). 제공된 MEL 스크립트
        # 그대로 반영(원인: Twist가 없으면 기존 Sub_1/Sub_2와
        # 다르게 각 카피본을 실제 드라이버로 직접 추적하도록
        # 세부 관리를 분리해야 한다).
        _sub1_mid = f"Sub_noTwist_1_{mid_base}_CopyBone_IK_{lr}"
        if cmds.objExists(_sub1_root) and cmds.objExists(_sub1_mid):
            _sub1_ik = cmds.ikHandle(startJoint=_sub1_root, endEffector=_sub1_mid,
                                      solver="ikSCsolver", sticky="sticky")[0]
            _sub1_ik = cmds.rename(_sub1_ik, f"Sub_noTwist_1_foot_{lr}_ikHandle")
            self._created_nodes.append(_sub1_ik)
            cmds.setAttr(f"{_sub1_ik}.visibility", 0)
            if cmds.objExists("Leg_CopyBone_GRP"):
                cmds.parent(_sub1_ik, "Leg_CopyBone_GRP")

            _calf_ik_ctrl = f"{mid_name}_IK_CTRL"
            if cmds.objExists(_calf_ik_ctrl):
                _c = cmds.parentConstraint(_calf_ik_ctrl, _sub1_ik,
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
            _sub2_ik = cmds.rename(_sub2_ik, f"Sub_noTwist_2_foot_{lr}_ikHandle")
            self._created_nodes.append(_sub2_ik)
            cmds.setAttr(f"{_sub2_ik}.visibility", 0)
            if cmds.objExists("Leg_CopyBone_GRP"):
                cmds.parent(_sub2_ik, "Leg_CopyBone_GRP")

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

        _calf_ik_ctrl = f"{mid_name}_IK_CTRL"
        if cmds.objExists(_calf_ik_ctrl) and cmds.objExists(_sub2_mid):
            _c = cmds.parentConstraint(_calf_ik_ctrl, _sub2_mid,
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)

        self._log(
            tr("빌드: Leg Sub_noTwist_1/Sub_noTwist_2 순수 카피본 ({p0})", p0=side)
        )

    def _build_leg_reverse_foot_locators(self, side: str) -> None:
        """Reverse Foot Rig 로케이터 체인 생성 — 확정된
        정확한 MEL 순서 그대로 옮김. 임의 판단/보정 로직 추가 없이
        원문 그대로:

        1) 로케이터 8개 생성
        2) matchTransform -pos로 각자 가이드에 위치만 매치
        3) bankIn/bankOut/toe/heel의 translateY를 0으로 직접 setAttr
           (아직 언패런트 상태 — 로컬=월드라 이 값이 그대로 월드 Y가 됨)
        4) 8개를 한꺼번에 select해서 프리즈 단 한 번
        5) 그 다음에 파렌팅(리프 → ... → heel_swivel → foot_IK_CTRL)
        6) orient_null 생성 → foot_IK_offset_01에 parent → 리프 본
           위치로 매치
        7) local_null 생성 → orient_null에 parent, 위치만 매치
        8) 축 보정 테이블로 local_null 회전
        9) heel_swivel을 local_null에 parent → 프리즈
        10) orient_null을 foot_IK_CTRL로 재parent

        ball 본 유무에 따라 리프 로케이터 이름이 갈린다(제공된 "ball 없는 구조" 스크립트 반영). 이름과 무관하게
        "ball"/"ball_swivel"은 가이드가 아니라 항상 실제 뼈를
        직접 참조한다(ball_locator_GUIDE 자체가 불필요하다는
        설계 확정 — guide_foot_l_ball을 아예 만들지 않음):
        - ball 있음(thigh-calf-foot-ball-toe): 리프는 "ball"/
          "ball_swivel"이라는 이름, ball_{lr} 본을 직접 참조.
        - ball 없음(thigh-calf-foot-toe): 리프는 "toe_match"/
          "toe_match_swivel"이라는 이름, toe_{lr} 본을 직접 참조.
        내부 로직(파렌팅 체인/프리즈/축 보정 등)은 딕셔너리 키를
        항상 "ball"/"ball_swivel"로 유지해서 공유하고, 실제 노드
        이름과 위치 참조 대상만 갈린다.
        """
        lr = side.lower()
        ik_ctrl = f"{self._get_limb_bone_names('leg', side)[2]}_IK_CTRL"
        if not cmds.objExists(ik_ctrl):
            self._log(tr("Leg Reverse Foot 로케이터: {p0}을 찾지 못해 건너뜀", p0=ik_ctrl))
            return

        # 매번 무조건 재감지 — "이미 값이 있으면 스킵"하는 캐싱을
        # 쓰면, 같은 builder 인스턴스로 방식1→방식2 전환 후 재빌드할
        # 때 이전 방식의 값이 남아있어서 새 방식이 반영 안 되는
        # 버그가 있었다(실제로 겪은 문제).
        self._detect_leg_thigh_axis(side)

        _ball_bone = f"ball_{lr}"
        _toe_bone = f"toe_{lr}"
        _has_ball = cmds.objExists(_ball_bone)
        # ball 있으면 ball 본, 없으면 toe 본 — "ball"/"ball_swivel"
        # 로케이터가 참조할 실제 뼈. ball_locator_GUIDE는 사용자가
        # 옮길 필요가 없는 위치라서(항상 ball 또는 toe 본 위치여야
        # 함) 별도 가이드로 만들지 않고, 여기서 실제 뼈를 직접
        # 참조한다(ball 있든 없든 공통).
        _leaf_bone = _ball_bone if _has_ball else _toe_bone
        # 리프 로케이터의 실제 이름 — ball 있으면 "ball"/"ball_swivel",
        # 없으면 "toe_match"/"toe_match_swivel". 딕셔너리 키는 항상
        # "ball"/"ball_swivel"로 유지해서 아래 로직을 공유한다.
        _leaf_actual_name = "ball" if _has_ball else "toe_match"
        _leaf_swivel_actual_name = "ball_swivel" if _has_ball else "toe_match_swivel"

        # 1) 로케이터 8개 생성 — 딕셔너리 키는 고정, 실제 노드 이름만 분기.
        names = ["ball", "toe", "heel", "bankIn", "bankOut",
                 "ball_swivel", "toe_swivel", "heel_swivel"]
        _actual_name_map = {
            "ball": _leaf_actual_name,
            "ball_swivel": _leaf_swivel_actual_name,
        }
        locs = {}
        for n in names:
            _real_n = _actual_name_map.get(n, n)
            loc = cmds.spaceLocator(name=f"Leg_IK_{lr}_{_real_n}_loc")[0]
            locs[n] = loc
            self._created_nodes.append(loc)

        # 2) matchTransform -pos — 위치만 매치(회전/스케일 X).
        #    "ball"/"ball_swivel"은 가이드가 아니라 항상 실제 뼈
        #    (_leaf_bone — ball 있으면 ball_{lr}, 없으면 toe_{lr})를
        #    직접 참조한다. ball_locator_GUIDE는 사용자가 옮길 필요가
        #    없는 위치라서 애초에 만들지 않는다(guide_foot_l_ball
        #    자체가 이제 존재하지 않음).
        guide_map = {
            "heel_swivel": f"foot_{lr}_heel_GUIDE",
            "toe_swivel":  f"foot_{lr}_toe_GUIDE",
            "bankOut":     f"foot_{lr}_bankout_GUIDE",
            "bankIn":      f"foot_{lr}_bankin_GUIDE",
            "heel":        f"foot_{lr}_heel_GUIDE",
            "toe":         f"foot_{lr}_toe_GUIDE",
        }
        if cmds.objExists(_leaf_bone):
            cmds.matchTransform(locs["ball_swivel"], _leaf_bone, position=True)
            cmds.matchTransform(locs["ball"], _leaf_bone, position=True)
        else:
            self._log(
                tr("Leg Reverse Foot 로케이터: {p0}을 찾지 못해 {p1}/{p2} 위치 매치 건너뜀", p0=_leaf_bone, p1=locs['ball'], p2=locs['ball_swivel'])
            )

        for n, guide in guide_map.items():
            if cmds.objExists(guide):
                cmds.matchTransform(locs[n], guide, position=True)
            else:
                self._log(
                    tr("Leg Reverse Foot 로케이터: 가이드 {p0}를 찾지 못해 {p1} 위치 매치 건너뜀", p0=guide, p1=locs[n])
                )

        # 3) bankIn/bankOut/toe/heel의 translateY를 0으로 직접 설정
        #    (아직 언패런트 상태라 로컬=월드)
        for n in ("bankIn", "bankOut", "toe", "heel"):
            cmds.setAttr(f"{locs[n]}.translateY", 0)

        # 4) 8개 전부 한꺼번에 select → 프리즈 단 한 번
        cmds.select(list(locs.values()))
        cmds.makeIdentity(apply=True, translate=True, rotate=True,
                          scale=True, normal=False, preserveNormals=False)

        # 5) 파렌팅 — 리프(ball 또는 toe_match)가 최하단,
        #    heel_swivel이 최상위, 마지막에 heel_swivel을
        #    foot_IK_CTRL에 parent.
        chain = ["ball", "toe", "heel", "bankIn", "bankOut",
                 "ball_swivel", "toe_swivel", "heel_swivel"]
        for i in range(len(chain) - 1):
            cmds.parent(locs[chain[i]], locs[chain[i + 1]])
        cmds.parent(locs["heel_swivel"], ik_ctrl)

        # 6) orient_null — 먼저 foot_IK_offset_01에 parent, 리프 본에
        #    매치(ball 있으면 ball_{lr}, 없으면 toe_{lr}).
        orient_null = cmds.group(empty=True, name=f"Leg_IK_ball_{lr}_orient_null")
        self._created_nodes.append(orient_null)
        _offset_01 = f"{ik_ctrl.replace('_IK_CTRL', '')}_IK_offset_01"
        if cmds.objExists(_offset_01):
            cmds.parent(orient_null, _offset_01)
        if cmds.objExists(_leaf_bone):
            cmds.matchTransform(orient_null, _leaf_bone)

        # 7) local_null — orient_null에 parent, 위치만 매치
        local_null = cmds.group(empty=True, name=f"Leg_IK_ball_{lr}_local_null")
        self._created_nodes.append(local_null)
        cmds.parent(local_null, orient_null)
        cmds.matchTransform(local_null, orient_null, position=True)

        # 8~10번(회전 보정 + heel_swivel 파렌팅/프리즈 + orient_null
        # 재parent)은 여기서 하지 않는다 — _build_leg_core_ik가
        # ball__CopyBone_IK/toe__CopyBone_IK(+toe_end)를 실제로 만든
        # "이후"에만 정확한 회전을 계산할 수 있어서(aimConstraint
        # 기반 방식, thigh 축감지에 의존하지 않음 — 제공된
        # 스크립트 반영), _build_leg_forefoot_orient로 옮겼다.
        # heel_swivel은 일단 orient_null 밑에 있는 상태로 두고(1~5번
        # 파렌팅 체인이 이미 그렇게 만들어둠), _build_leg_forefoot_
        # orient에서 local_null 밑으로 재파렌팅한다.

        # ===================
        # Leg AutoRotate 셋팅
        # ===================
        autorotate_loc = cmds.spaceLocator(
            name=f"Leg_IK_{lr}_foot_autoRotate_loc")[0]
        self._created_nodes.append(autorotate_loc)
        cmds.setAttr(f"{autorotate_loc}.visibility", 0)
        if cmds.objExists(_offset_01):
            cmds.parent(autorotate_loc, _offset_01)
        cmds.select(autorotate_loc)
        cmds.makeIdentity(apply=True, translate=True, rotate=True,
                          scale=True, normal=False, preserveNormals=False)

        if cmds.objExists(_leaf_bone):
            cmds.matchTransform(autorotate_loc, _leaf_bone)
        cmds.select(autorotate_loc)
        cmds.makeIdentity(apply=True, translate=True, rotate=True,
                          scale=True, normal=False, preserveNormals=False)

        # 임시 null(월드 원점)의 Y만 매치 — 원본 MEL의
        # "doGroup 0 0 1 → matchTransform -py" 기법 그대로.
        _temp_null = cmds.group(empty=True, world=True)
        cmds.xform(_temp_null, ws=True, t=(0, 0, 0))
        _ar_pos = cmds.xform(autorotate_loc, q=True, ws=True, t=True)
        _null_y = cmds.xform(_temp_null, q=True, ws=True, t=True)[1]
        cmds.xform(autorotate_loc, ws=True, t=(_ar_pos[0], _null_y, _ar_pos[2]))
        cmds.select(autorotate_loc)
        cmds.makeIdentity(apply=True, translate=True, rotate=True,
                          scale=True, normal=False, preserveNormals=False)

        _pc = cmds.parentConstraint(locs["ball"], autorotate_loc,
                                     maintainOffset=True)[0]
        self._created_nodes.append(_pc)
        cmds.delete(_temp_null)

        self._log(tr("빌드: Leg Reverse Foot 로케이터 체인 ({p0})", p0=side))

    def _build_leg_forefoot_orient(self, side: str) -> None:
        """Leg_IK_ball_{lr}_local_null의 회전을 결정한다 —
        _LEG_BALL_ORIENT_TABLE(thigh의 primary/secondary 축 조회)
        방식을 완전히 대체하는 새 방식(제공된 스크립트 반영).

        thigh 축감지는 뼈 하나의 위치 정보만으로 완벽한 정답을 낼 수
        없는 근본적 한계가 있었다(오늘 하루 종일 확인한 문제) — 이
        방식은 thigh를 아예 보지 않는다. 대신 ball→toe(또는 toe→
        toe_end) 방향 자체를 aimConstraint로 재는 것이라, 원본
        스켈레톤의 thigh 로컬 축이 뭐든 전혀 영향받지 않는다.

        _build_leg_reverse_foot_locators(orient_null/local_null 생성,
        heel_swivel을 아직 orient_null 밑에 둔 상태)보다 반드시
        나중에, _build_leg_core_ik(ball__CopyBone_IK/toe__CopyBone_IK
        /toe_end__CopyBone_IK를 실제로 만드는 함수)보다도 반드시
        나중에 호출해야 한다 — 이 함수가 참조하는 CopyBone_IK
        노드들이 그때서야 존재하기 때문.
        """
        lr = side.lower()
        ik_ctrl = f"{self._get_limb_bone_names('leg', side)[2]}_IK_CTRL"
        orient_null = f"Leg_IK_ball_{lr}_orient_null"
        local_null = f"Leg_IK_ball_{lr}_local_null"
        heel_swivel = f"Leg_IK_{lr}_heel_swivel_loc"

        if not (cmds.objExists(orient_null) and cmds.objExists(local_null)):
            self._log(
                tr("Leg Forefoot Orient: {p0}/{p1}을 찾지 못해 건너뜀 (Reverse Foot 로케이터가 먼저 빌드돼야 함)", p0=orient_null, p1=local_null)
            )
            return

        _has_ball = cmds.objExists(f"ball__CopyBone_IK_{lr}")
        if _has_ball:
            _start_ref = f"ball__CopyBone_IK_{lr}"
            _end_ref = f"toe__CopyBone_IK_{lr}"
        else:
            _start_ref = f"toe__CopyBone_IK_{lr}"
            _end_ref = f"toe_end__CopyBone_IK_{lr}"

        if not (cmds.objExists(_start_ref) and cmds.objExists(_end_ref)):
            self._log(
                tr("Leg Forefoot Orient: {p0}/{p1}을 찾지 못해 회전 보정을 건너뜀(0,0,0 유지)", p0=_start_ref, p1=_end_ref)
            )
        else:
            _fo = cmds.spaceLocator(name=f"Leg_{lr}_forefoot_orient")[0]
            self._created_nodes.append(_fo)
            cmds.matchTransform(_fo, _start_ref, position=True)
            _feo = cmds.spaceLocator(name=f"Leg_{lr}_forefoot_end_orient")[0]
            self._created_nodes.append(_feo)
            cmds.matchTransform(_feo, _end_ref, position=True)

            cmds.aimConstraint(
                _feo, _fo, aimVector=(0, 0, 1), upVector=(0, 1, 0),
                worldUpType="scene", weight=1.0,
            )[0]

            cmds.matchTransform(local_null, _fo, rotation=True)

            # 임시 로케이터(+ 거기 딸린 aimConstraint)는 회전값을
            # local_null에 반영한 뒤 바로 정리한다 — _fo를 지우면
            # 그 자식인 aimConstraint 노드도 같이 삭제된다.
            for _tmp in (_fo, _feo):
                if cmds.objExists(_tmp):
                    cmds.delete(_tmp)
                if _tmp in self._created_nodes:
                    self._created_nodes.remove(_tmp)

        # heel_swivel을 local_null 밑으로 재parent → 프리즈
        # (_build_leg_reverse_foot_locators가 heel_swivel을
        # orient_null 밑에 둔 채로 넘겼던 것을 여기서 마무리한다).
        #
        # 주의: 이 시점엔 _build_leg_core_ik가 이미 실행돼서 Ball_Roll
        # /Toe_Heel_Roll/Swivel/Bank_Roll 전부가 체인 안 여러 로케이터
        # (heel_swivel/toe_swivel/ball_swivel/heel/toe/bankIn/bankOut/
        # ball 등)의 회전 채널에 connectAttr로 걸려 있다(원래는 이
        # 프리즈가 core_ik보다 *먼저* 실행됐어서 문제없었는데,
        # aimConstraint 방식으로 옮기면서 순서가 뒤바뀌어 생긴 문제).
        # heel_swivel을 프리즈하면 Maya가 그 자식들(체인 전체)의
        # 로컬 값도 같이 보정해야 해서, 자식 채널에 연결이 있어도
        # 똑같이 실패한다 — 체인 전체를 순회하며 연결된 채널을
        # 전부 임시 해제한 뒤 프리즈하고, 끝나면 다시 연결한다.
        if cmds.objExists(heel_swivel):
            # [수정] 순서를 "핸들 빼기 → 연결 끊기 → 부모 옮기기 → 프리즈 →
            # 연결 복구 → 핸들 되돌리기"로 바꿨다.
            # 예전엔 연결을 끊기 전에 부모부터 옮겼다. heel_swivel 등의 회전
            # 채널은 핵심 IK가 이미 Heel_Swivel 등에 연결해 둔 상태라 Maya가
            # 보정값을 못 써서, 옮기는 순간 체인 전체가 local_null 회전만큼
            # 같이 돌았다(조준 방향과 기존 프레임이 180도 다른 Tripo ball
            # 경로에서 다리가 180도 틀어진 원인 — 진단 로그로 확인). 또 체인
            # 안에 IK 핸들이 들어 있는 채로 프리즈해서 다리가 한 번 더
            # 흔들렸다. 조준 방향이 기존 프레임과 같은 경로에서는 보정할 게
            # 없어서 결과가 예전과 같다.
            # 노드는 경로가 아니라 UUID로 기억한다 — 부모를 옮기면 전체
            # 경로가 바뀌기 때문.

            # 1) 체인 안의 IK 핸들을 월드로 잠시 뺀다(월드 위치 유지).
            _handles = []
            for _h in (cmds.listRelatives(heel_swivel, allDescendents=True,
                                          type="ikHandle", fullPath=True) or []):
                _hp = cmds.listRelatives(_h, parent=True, fullPath=True) or []
                _handles.append((cmds.ls(_h, uuid=True)[0],
                                 cmds.ls(_hp[0], uuid=True)[0] if _hp else None))
                cmds.parent(_h, world=True)

            # 2) heel_swivel 이하 전체 계층에서 연결된 채널을 임시로 끊는다.
            _chain_nodes = [heel_swivel] + (
                cmds.listRelatives(heel_swivel, allDescendents=True,
                                   type="transform", fullPath=True) or []
            )
            _saved_conns = []
            for _node in _chain_nodes:
                _uid = cmds.ls(_node, uuid=True)[0]
                for _attr in ("rotateX", "rotateY", "rotateZ",
                             "translateX", "translateY", "translateZ"):
                    _plug = f"{_node}.{_attr}"
                    if not cmds.objExists(_plug):
                        continue
                    _src = cmds.listConnections(
                        _plug, source=True, destination=False, plugs=True) or []
                    if _src:
                        cmds.disconnectAttr(_src[0], _plug)
                        _saved_conns.append((_src[0], _uid, _attr))

            # 3) 이제 부모를 옮긴다 — 채널이 비어 있어 Maya가 보정할 수 있다.
            cmds.parent(heel_swivel, local_null)

            # 4) 프리즈(핸들이 빠져 있어 다리에 영향 없음)
            cmds.select(heel_swivel)
            cmds.makeIdentity(apply=True, translate=True, rotate=True,
                              scale=True, normal=False, preserveNormals=False)

            # 5) 연결 복구
            for _src, _uid, _attr in _saved_conns:
                _n = cmds.ls(_uid, long=True)[0]
                cmds.connectAttr(_src, f"{_n}.{_attr}", force=True)

            # 6) 핸들을 원래 로케이터 밑으로 되돌린다(월드 위치 유지).
            for _uid, _puid in _handles:
                _hl = cmds.ls(_uid, long=True)
                _pl = cmds.ls(_puid, long=True) if _puid else []
                if _hl and _pl:
                    cmds.parent(_hl[0], _pl[0])

            # 7) AutoRotate 로케이터의 구속을 다시 건다. 이 구속은 Reverse
            #    Foot 단계에서 리프(ball 또는 toe_match) 로케이터에
            #    maintainOffset으로 걸렸는데, 위 프리즈가 그 로케이터의
            #    방향을 local_null 프레임으로 바꿔서 autoRotate 로케이터가
            #    같이 돌아 정지 상태 값이 ±180이 됐다(진단 로그로 확인 —
            #    Auto_Rotate를 켜면 무릎이 그만큼 비틀린 채 시작). 원래
            #    설계는 프리즈를 이 구속보다 먼저 해서 생기지 않던 문제다.
            #    구속을 지우고 회전을 정지 상태 값(0)으로 되돌린 뒤 같은
            #    대상에 다시 건다. 대상은 기존 구속에서
            #    읽어서 ball 유무와 상관없이 동작한다.
            _ar_loc = f"Leg_IK_{lr}_foot_autoRotate_loc"
            if cmds.objExists(_ar_loc):
                for _pc in (cmds.listRelatives(_ar_loc, type="parentConstraint",
                                               fullPath=True) or []):
                    _tgts = cmds.parentConstraint(_pc, q=True, targetList=True) or []
                    _pc_short = _pc.split("|")[-1]
                    cmds.delete(_pc)
                    if _pc_short in self._created_nodes:
                        self._created_nodes.remove(_pc_short)
                    if not _tgts:
                        continue
                    cmds.setAttr(f"{_ar_loc}.rotate", 0, 0, 0)
                    _new_pc = cmds.parentConstraint(_tgts[0], _ar_loc,
                                                     maintainOffset=True)[0]
                    self._created_nodes.append(_new_pc)

        # orient_null을 foot_IK_CTRL로 재parent
        if cmds.objExists(ik_ctrl):
            cmds.parent(orient_null, ik_ctrl)

        self._log(tr("빌드: Leg Forefoot Orient (aimConstraint 기반) ({p0})", p0=side))

    def _synthesize_leg_toe_copybone(self, side, lr, ball_cb, foot_cb, toe_cb):
        """ball만 있는 구조에서 toe__CopyBone_IK를 ball 카피본 아래에 합성한다.
        위치는 toe 가이드에서 만들어진 발끝 로케이터(Leg_IK_*_toe_loc) 쪽 —
        그 방향과 가장 잘 맞는 ball 축 위로, 투영한 거리만큼 둔다. 로케이터가
        없으면 foot~ball 거리의 50%를 thigh 주축 방향으로 둔다."""
        _toe_loc = f"Leg_IK_{lr}_toe_loc"
        _ball_pos = cmds.xform(ball_cb, q=True, ws=True, t=True)
        if cmds.objExists(_toe_loc):
            # 프리즈된 로케이터라 translate는 0이고 보이는 위치는 피벗에
            # 있다 — t=True(트랜스폼 원점)로 읽으면 월드 원점 근처가 나와서
            # 합성 toe가 뒤꿈치 쪽(-)으로 갔다.
            # 그래서 월드 피벗 위치로 읽는다.
            _toe_pos = cmds.xform(_toe_loc, q=True, ws=True, rotatePivot=True)
            # toe 가이드는 발끝이 바닥에 닿는 점이라 ball보다 낮다. 높이 차이까지
            # 보면 굽 높은 신발(ball이 바닥에서 높음)에서 아래쪽 축이 뽑혀 toe가
            # ball 바로 밑에 합성됐다(CosmoBunny, 바닥
            # 맞추기 후). 그래서 높이 차이는 빼고 수평 방향만으로 축과 거리를
            # 정한다 — toe는 항상 ball과 같은 높이로 발끝 쪽에 놓인다.
            _target = [_toe_pos[0], _ball_pos[1], _toe_pos[2]]
            _axis, _dist = self._axis_projection_toward(
                cmds.xform(ball_cb, q=True, ws=True, matrix=True), _ball_pos, _target)
            _src = tr("toe 가이드(수평)")
        else:
            _primary = getattr(self, f"_leg_thigh_axis_primary_{side}", None)
            _axis = _primary[-1] if _primary else "X"
            _foot_pos = cmds.xform(foot_cb, q=True, ws=True, t=True)
            _dist = 0.5 * sum((a - b) ** 2 for a, b in zip(_foot_pos, _ball_pos)) ** 0.5
            _src = tr("비율(가이드 없음)")
            self._log(tr("Leg 핵심 IK: {p0}이 없어 합성 toe 위치를 비율로 대신함", p0=_toe_loc),
                      level="경고")

        # ball을 복제해 월드 위치를 유지하며 옮기면, 복제본이 ball의 로컬값
        # (foot 기준)을 들고 있고 Maya가 그 값을 못 바꾸는 상황이면 보정용
        # transform 노드를 중간에 끼워 toe가 사선으로 갔다(transform5). 그래서 빈 조인트를 새로 만들어 로컬값 그대로
        # (relative) 붙이고, 이동·회전·jointOrient를 전부 0으로 둔 뒤 고른
        # 축만 거리를 준다 — toe가 ball 축 위에 정확히 놓인다.
        cmds.select(clear=True)
        _new = cmds.joint(name=toe_cb)
        _new = cmds.parent(_new, ball_cb, relative=True)[0]
        if _new != toe_cb:
            _new = cmds.rename(_new, toe_cb)
        self._created_nodes.append(_new)
        for _at in ("translate", "rotate", "jointOrient"):
            cmds.setAttr(f"{_new}.{_at}", 0, 0, 0)
        for _at in ("rotateOrder", "radius", "segmentScaleCompensate"):
            try:
                cmds.setAttr(f"{_new}.{_at}", cmds.getAttr(f"{ball_cb}.{_at}"))
            except Exception:  # noqa: BLE001
                pass
        cmds.setAttr(f"{_new}.translate{_axis}", _dist)
        _par = (cmds.listRelatives(_new, parent=True, fullPath=True) or [""])[0]
        _ball_long = (cmds.ls(ball_cb, long=True) or [ball_cb])[0]
        if _par != _ball_long:
            self._log(tr("Leg 핵심 IK: {p0}의 부모가 {p1}가 아닙니다({p2}) — 중간에 다른 노드가 끼었을 수 있습니다", p0=toe_cb, p1=ball_cb, p2=_par), level="경고")
        self._log(tr("Leg 핵심 IK: 실제 toe 본이 없어 {p0} 합성 (ball {p1}축, 거리 {p2:.3f}, 기준: {p3})", p0=toe_cb, p1=_axis, p2=_dist, p3=_src))

    def _synthesize_leg_toe_end_copybone(self, side, lr, foot_cb, toe_cb):
        """toe만 있는 구조(ball 없음)에서 toe_end__CopyBone_IK를 toe 카피본
        아래에 만든다(ball 합성과 같은 방식).

        예전엔 toe 카피본(또는 실제 toe_end)을 복제해서 toe 밑으로 옮겼는데,
        복제본이 foot 기준 로컬값을 들고 있어 Maya가 보정용 transform을
        끼웠고(transform6), 그 비스듬한 공간에서 한 축만 바꾸니 toe_end가
        엉뚱한 곳에 갔다. Forefoot Orient가 toe→toe_end 방향을 재므로 앞발
        회전 보정까지 같이 틀어졌다.
        - 빈 조인트를 새로 만들어 toe 카피본 밑에 로컬값 그대로 붙인다.
        - 실제 toe_end가 있으면 그 위치로 이동만 한다.
        - 없으면 toe 가이드(Leg_IK_*_toe_loc, 발끝)를 toe 높이에서 수평으로
          바라보는 toe 축 위에, 투영 거리만큼 둔다. 가이드가 없으면 foot→
          toe 수평 방향으로 foot~toe 거리의 25%(예전 비율)."""
        _name = f"toe_end__CopyBone_IK_{lr}"
        _toe_pos = cmds.xform(toe_cb, q=True, ws=True, t=True)
        _real = self._find_end_bone_child(f"toe_{lr}")
        cmds.select(clear=True)
        _new = cmds.joint(name=_name)
        _new = cmds.parent(_new, toe_cb, relative=True)[0]
        if _new != _name:
            _new = cmds.rename(_new, _name)
        self._created_nodes.append(_new)
        for _at in ("translate", "rotate", "jointOrient"):
            cmds.setAttr(f"{_new}.{_at}", 0, 0, 0)
        for _at in ("rotateOrder", "radius", "segmentScaleCompensate"):
            try:
                cmds.setAttr(f"{_new}.{_at}", cmds.getAttr(f"{toe_cb}.{_at}"))
            except Exception:  # noqa: BLE001
                pass
        if _real:
            cmds.xform(_new, ws=True, t=cmds.xform(_real, q=True, ws=True, t=True))
            _desc = tr("실제 {p0} 위치", p0=_real.split('|')[-1])
        else:
            _toe_loc = f"Leg_IK_{lr}_toe_loc"
            _tm = cmds.xform(toe_cb, q=True, ws=True, matrix=True)
            _axis = _dist = None
            if cmds.objExists(_toe_loc):
                _g = cmds.xform(_toe_loc, q=True, ws=True, rotatePivot=True)
                _axis, _dist = self._axis_projection_toward(
                    _tm, _toe_pos, [_g[0], _toe_pos[1], _g[2]])
                _src = tr("toe 가이드(수평)")
                if abs(_dist) < 1e-4:
                    _axis = None
            if _axis is None:
                _fp = cmds.xform(foot_cb, q=True, ws=True, t=True)
                _h = [_toe_pos[0] - _fp[0], 0.0, _toe_pos[2] - _fp[2]]
                _hl = (_h[0] ** 2 + _h[2] ** 2) ** 0.5 or 1.0
                _ft = sum((a - b) ** 2 for a, b in zip(_fp, _toe_pos)) ** 0.5
                _tgt = [_toe_pos[0] + _h[0] / _hl * _ft * 0.25, _toe_pos[1],
                        _toe_pos[2] + _h[2] / _hl * _ft * 0.25]
                _axis, _dist = self._axis_projection_toward(_tm, _toe_pos, _tgt)
                _src = tr("비율(가이드 없음)")
                self._log(tr("Leg 핵심 IK: {p0}이 없어 합성 toe_end 위치를 비율로 대신함", p0=_toe_loc),
                          level="경고")
            cmds.setAttr(f"{_new}.translate{_axis}", _dist)
            _desc = tr("toe {p0}축, 거리 {p1:.3f}, 기준: {p2}", p0=_axis, p1=_dist, p2=_src)
        _par = (cmds.listRelatives(_new, parent=True, fullPath=True) or [""])[0]
        _toe_long = (cmds.ls(toe_cb, long=True) or [toe_cb])[0]
        if _par != _toe_long:
            self._log(tr("Leg 핵심 IK: {p0}의 부모가 {p1}가 아닙니다({p2}) — 중간에 다른 노드가 끼었을 수 있습니다", p0=_name, p1=toe_cb, p2=_par), level="경고")
        self._log(tr("Leg 핵심 IK: {p0} 합성 ({p1})", p0=_name, p1=_desc))
        return _new

    def _build_leg_core_ik(self, side: str) -> None:
        """핵심 IK 체인(toe/ball/foot ikHandle) + PV + AutoRotate/
        Ball_Roll/Toe_Heel_Roll/Swivel/Bank_Roll 연결. 원본 MEL
        그대로 옮김(임의 판단/순서 변경 없음).

        ikHandle은 원본 뼈가 아니라 CopyBone_IK 노드에 건다
        (_build_limb_copy_bones가 이미 실행되어 있어야 함).

        ball 본 유무에 따라 ikHandle 구성이 갈린다(제공된
        "ball 없는 구조" 스크립트 반영):
        - ball 있음: toe_ik(ball→toe, SC) + ball_ik(foot→ball, SC) +
          foot_ik(thigh→foot) 3개. foot_ik/ball_ik는 "ball_loc"에,
          toe_ik는 "toe_loc"에 파렌팅.
        - ball 없음: toe_ik(foot→toe, SC 직결) + foot_ik(thigh→foot)
          2개뿐(ball_ik 자체가 없음). 둘 다 "toe_match_loc"에 파렌팅
          (_build_leg_reverse_foot_locators가 만든, ball_loc을
          대신하는 리프 로케이터).
        """
        lr = side.lower()
        ik_ctrl = f"{self._get_limb_bone_names('leg', side)[2]}_IK_CTRL"
        if not cmds.objExists(ik_ctrl):
            self._log(tr("Leg 핵심 IK: {p0}을 찾지 못해 건너뜀", p0=ik_ctrl))
            return

        # thigh 역할의 CopyBone_IK 이름 — 실제 뼈 이름 기반(root).
        root_base, _mid_base, _end_base = self._get_limb_copybone_base_names("leg", side)
        ball_cb = f"ball__CopyBone_IK_{lr}"
        toe_cb  = f"toe__CopyBone_IK_{lr}"
        # 발 카피본 — 실제 발 뼈 이름에서(foot__CopyBone_IK_l, ankle__CopyBone_IK_l …).
        # 예전엔 foot__로 고정이라 발 뼈가 ankle인 리그에서 다리 핵심 IK 사슬이 빠졌다.
        foot_cb = f"{_end_base}_CopyBone_IK_{lr}"
        thigh_cb = f"{root_base}_CopyBone_IK_{lr}"
        _has_ball = cmds.objExists(f"ball_{lr}")
        # ball만 있고 실제 toe 본이 없는 구조(foot→ball — Tripo, Fab 등
        # 언리얼 매니퀸 계열)에서는, ball 있는 경로가 필요로 하는 toe
        # 카피본을 여기서 합성한다. ball 없는 경로가 toe_end 카피본을
        # 합성하는 것과 같은 방식이라 실제 스켈레톤은 건드리지 않는다.
        # 엔진 쪽에서 foot→ball 구조가 유리해서 ball을 살린다.
        if (_has_ball and not cmds.objExists(f"toe_{lr}")
                and cmds.objExists(ball_cb) and not cmds.objExists(toe_cb)):
            self._synthesize_leg_toe_copybone(side, lr, ball_cb, foot_cb, toe_cb)
        _required_cbs = (toe_cb, foot_cb, thigh_cb) if not _has_ball else (
            ball_cb, toe_cb, foot_cb, thigh_cb)
        for cb in _required_cbs:
            if not cmds.objExists(cb):
                self._log(tr("Leg 핵심 IK: {p0}을 찾지 못해 건너뜀", p0=cb))
                return

        # ball 유무에 따른 리프 로케이터 실제 이름 —
        # _build_leg_reverse_foot_locators와 반드시 일치해야 한다.
        _leaf_loc = (f"Leg_IK_{lr}_ball_loc" if _has_ball
                    else f"Leg_IK_{lr}_toe_match_loc")
        _leaf_swivel_loc = (f"Leg_IK_{lr}_ball_swivel_loc" if _has_ball
                            else f"Leg_IK_{lr}_toe_match_swivel_loc")

        # ===================
        # Leg CopyBone IK 셋팅
        # ===================
        if _has_ball:
            # SC 솔버 걸기 전, 시작 관절의 preferredAngle을 미세하게
            # 틀어서 IK 특이점(정방향/180도 뒤집힌 방향 모호함)을
            # 방지한다.
            toe_ik = cmds.ikHandle(startJoint=ball_cb, endEffector=toe_cb,
                                    solver="ikSCsolver", sticky="sticky")[0]
            toe_ik = cmds.rename(toe_ik, f"toe_{lr}_ikHandle")
            self._created_nodes.append(toe_ik)

            ball_ik = cmds.ikHandle(startJoint=foot_cb, endEffector=ball_cb,
                                     solver="ikSCsolver", sticky="sticky")[0]
            ball_ik = cmds.rename(ball_ik, f"ball_{lr}_ikHandle")
            self._created_nodes.append(ball_ik)

            foot_ik = cmds.ikHandle(startJoint=thigh_cb, endEffector=foot_cb,
                                     sticky="sticky")[0]
            foot_ik = cmds.rename(foot_ik, f"foot_{lr}_ikHandle")
            self._created_nodes.append(foot_ik)

            cmds.parent(foot_ik, _leaf_loc)
            cmds.parent(ball_ik, _leaf_loc)
            cmds.parent(toe_ik, f"Leg_IK_{lr}_toe_loc")
        else:
            # ── 실험: ikHandle 생성 순서를 3-1-2(toe_end → toe(foot-toe)
            # → foot(thigh-foot RP))로 변경. 원래 순서는 1-2-3
            # (toe(foot-toe) → foot(thigh-foot RP) → toe_end)였음 —
            # 손으로 검증할 때 toe-toe_end를 먼저 걸었더니
            # foot__CopyBone_IK 180도 플립이 없었다고 해서, 순서 자체가
            # 원인인지 실험하고 싶어함. 원복하려면 이 블록을 원래
            # 순서(toe_ik → foot_ik → toe_end_cb/toe_end_ik)로 되돌리면
            # 된다. parent 호출 대상/로직은 전부 원래와 동일하게 유지.

            # ── 3) toe_end 확장 본 + toe_end_ik (SC, toe→toe_end) — 먼저
            # 복제+옮기기 대신 빈 조인트를 로컬로 붙여 합성(보정 transform 방지)
            toe_end_cb = self._synthesize_leg_toe_end_copybone(side, lr, foot_cb, toe_cb)

            toe_end_ik = cmds.ikHandle(startJoint=toe_cb, endEffector=toe_end_cb,
                                        solver="ikSCsolver", sticky="sticky")[0]
            toe_end_ik = cmds.rename(toe_end_ik, f"toe_end_{lr}_ikHandle")
            self._created_nodes.append(toe_end_ik)
            cmds.parent(toe_end_ik, f"Leg_IK_{lr}_toe_loc")

            # ── 1) toe_ik (SC, foot→toe) — 두 번째
            toe_ik = cmds.ikHandle(startJoint=foot_cb, endEffector=toe_cb,
                                    solver="ikSCsolver", sticky="sticky")[0]
            toe_ik = cmds.rename(toe_ik, f"toe_{lr}_ikHandle")
            self._created_nodes.append(toe_ik)

            # ── 2) foot_ik (RP, thigh→foot) — 세 번째(마지막)
            foot_ik = cmds.ikHandle(startJoint=thigh_cb, endEffector=foot_cb,
                                     sticky="sticky")[0]
            foot_ik = cmds.rename(foot_ik, f"foot_{lr}_ikHandle")
            self._created_nodes.append(foot_ik)

            cmds.parent(foot_ik, _leaf_loc)
            cmds.parent(toe_ik, _leaf_loc)

        _pv_ctrl = f"{self._get_limb_guide_prefix('leg', side)}_PV_{lr}_IK_CTRL"
        if cmds.objExists(_pv_ctrl):
            cmds.poleVectorConstraint(_pv_ctrl, foot_ik, weight=1)

        # =======================================
        # Leg IK CTRL AutoRotate 및 Ball_Roll 셋팅
        # =======================================
        mul_onoff = cmds.shadingNode("multiplyDivide", asUtility=True,
                                      name=f"foot_{lr}_autoRot_mul_OnOff")
        self._created_nodes.append(mul_onoff)
        mul_local = cmds.shadingNode("multiplyDivide", asUtility=True,
                                      name=f"foot_{lr}_autoRot_mul_local")
        self._created_nodes.append(mul_local)

        cmds.connectAttr(f"Leg_IK_{lr}_foot_autoRotate_loc.rotateY",
                         f"{mul_onoff}.input1X", force=True)
        _set_ctrl = f"{self._get_limb_guide_prefix('leg', side)}_{lr}_Set_CTRL"
        if cmds.objExists(_set_ctrl):
            cmds.connectAttr(f"{_set_ctrl}.Auto_Rotate",
                             f"{mul_onoff}.input2X", force=True)
        cmds.connectAttr(f"{mul_onoff}.outputX", f"{mul_local}.input1X", force=True)
        cmds.setAttr(f"{mul_local}.input2X", -1)

        # foot_ik.twist 직결 대신 LockKnee 블렌드를 거친다 — ik_ctrl.
        # Lock_knee가 0이면 twist를 0(AutoRotate 완전히 무시/고정)
        # 으로, 1이면 기존처럼 mul_local.outputX(AutoRotate 값) 그
        # 대로 내보낸다(제공된 MEL 스크립트 반영).
        _autorot_lockknee_bc = cmds.shadingNode(
            "blendColors", asUtility=True,
            name=f"foot_{lr}_autoRot_LockKnee_BC")
        self._created_nodes.append(_autorot_lockknee_bc)
        cmds.setAttr(f"{_autorot_lockknee_bc}.color1R", 0)
        cmds.connectAttr(f"{mul_local}.outputX",
                         f"{_autorot_lockknee_bc}.color2R", force=True)
        cmds.connectAttr(f"{_autorot_lockknee_bc}.outputR",
                         f"{foot_ik}.twist", force=True)
        if cmds.objExists(f"{ik_ctrl}.Lock_knee"):
            cmds.connectAttr(f"{ik_ctrl}.Lock_knee",
                             f"{_autorot_lockknee_bc}.blender", force=True)
        else:
            self._log(
                tr("Leg AutoRotate LockKnee: {p0}.Lock_knee를 찾지 못해 {p1}.blender 연결 건너뜀", p0=ik_ctrl, p1=_autorot_lockknee_bc)
            )

        cmds.connectAttr(f"{ik_ctrl}.Ball_Roll",
                         f"{_leaf_loc}.rotateX", force=True)

        # =======================================
        # Leg IK CTRL toe_heel_Roll 셋팅
        # =======================================
        toe_heel_con = cmds.shadingNode("condition", asUtility=True,
                                         name=f"foot_{lr}_toe_heel_roll_con")
        self._created_nodes.append(toe_heel_con)
        cmds.setAttr(f"{toe_heel_con}.operation", 2)
        cmds.setAttr(f"{toe_heel_con}.colorIfFalseR", 0)
        cmds.setAttr(f"{toe_heel_con}.colorIfFalseG", 0)
        cmds.setAttr(f"{toe_heel_con}.colorIfFalseB", 0)
        cmds.connectAttr(f"{ik_ctrl}.Toe_Heel_Roll",
                         f"{toe_heel_con}.firstTerm", force=True)
        cmds.connectAttr(f"{ik_ctrl}.Toe_Heel_Roll",
                         f"{toe_heel_con}.colorIfTrueR", force=True)
        cmds.connectAttr(f"{ik_ctrl}.Toe_Heel_Roll",
                         f"{toe_heel_con}.colorIfFalseG", force=True)
        cmds.connectAttr(f"{toe_heel_con}.outColorR",
                         f"Leg_IK_{lr}_toe_loc.rotateX", force=True)
        cmds.connectAttr(f"{toe_heel_con}.outColorG",
                         f"Leg_IK_{lr}_heel_loc.rotateX", force=True)

        cmds.connectAttr(f"{ik_ctrl}.Ball_Swivel",
                         f"{_leaf_swivel_loc}.rotateY", force=True)
        cmds.connectAttr(f"{ik_ctrl}.Toe_Swivel",
                         f"Leg_IK_{lr}_toe_swivel_loc.rotateY", force=True)
        cmds.connectAttr(f"{ik_ctrl}.Heel_Swivel",
                         f"Leg_IK_{lr}_heel_swivel_loc.rotateY", force=True)

        # =======================================
        # Leg IK CTRL Bank_Roll 셋팅
        # =======================================
        bank_con = cmds.shadingNode("condition", asUtility=True,
                                     name=f"foot_{lr}_bank_roll_con")
        self._created_nodes.append(bank_con)
        cmds.setAttr(f"{bank_con}.operation", 2)
        cmds.setAttr(f"{bank_con}.colorIfFalseR", 0)
        cmds.setAttr(f"{bank_con}.colorIfFalseG", 0)
        cmds.setAttr(f"{bank_con}.colorIfFalseB", 0)
        cmds.connectAttr(f"{ik_ctrl}.Bank_Roll", f"{bank_con}.firstTerm", force=True)
        cmds.connectAttr(f"{ik_ctrl}.Bank_Roll", f"{bank_con}.colorIfTrueR", force=True)
        cmds.connectAttr(f"{ik_ctrl}.Bank_Roll", f"{bank_con}.colorIfFalseG", force=True)
        if side == "L":
            cmds.connectAttr(f"{bank_con}.outColorR",
                             f"Leg_IK_{lr}_bankIn_loc.rotateZ", force=True)
            cmds.connectAttr(f"{bank_con}.outColorG",
                             f"Leg_IK_{lr}_bankOut_loc.rotateZ", force=True)
        else:
            cmds.connectAttr(f"{bank_con}.outColorR",
                             f"Leg_IK_{lr}_bankOut_loc.rotateZ", force=True)
            cmds.connectAttr(f"{bank_con}.outColorG",
                             f"Leg_IK_{lr}_bankIn_loc.rotateZ", force=True)

        self._log(tr("빌드: Leg 핵심 IK 체인 ({p0})", p0=side))

    def _build_leg_stretch_softness_lockknee(self, side: str) -> None:
        """Stretch/Softness/LockKnee 계산 — 원본 MEL 그대로 옮김
        (임의 판단/순서 변경 없음). getAttr로 스냅샷을 상수로 박아
        넣는 지점(twist_LK_ratio, lockKnee_def_bc)에 특히 주의."""
        lr = side.lower()
        ik_ctrl = f"{self._get_limb_bone_names('leg', side)[2]}_IK_CTRL"
        pv_ctrl = f"{self._get_limb_guide_prefix('leg', side)}_PV_{lr}_IK_CTRL"
        # 실제 감지된 뼈 이름 — "thigh"/"foot" 하드코딩 대신 이 기준
        # 으로 동적화한다(root=thigh 역할, end=foot 역할).
        root_name, _mid_name, end_name = self._get_limb_bone_names("leg", side)
        # Thigh IK CTRL이 꺼져 있으면(Plugin Setting), thigh__CopyBone_IK
        # 등의 드라이버를 Pelvis_CTRL로 대체한다 — 원본엔 Thigh IK가
        # 항상 있다는 전제라 대체 경로가 없었지만, 이제는 명시적으로
        # 상위 컨트롤(Pelvis)을 빌려 쓴다. root의 자체 IK CTRL은
        # guide_prefix가 아니라 실제 조인트 이름 기반이라 root_name을
        # 그대로 쓴다.
        if self._thigh_ik_ctrl_enabled:
            thigh_ik_ctrl = f"{root_name}_IK_CTRL"
        else:
            thigh_ik_ctrl = self._resolve_leg_parent_driver()
        if not cmds.objExists(ik_ctrl):
            self._log(tr("Leg Stretch/Softness/LockKnee: {p0}을 찾지 못해 건너뜀", p0=ik_ctrl))
            return

        # thigh의 primary 축 문자(X/Y/Z) — LockKnee의 translate 연결에
        # 하드코딩된 X 대신 동적으로 사용. thigh_l ('+X','-Y') → "X".
        _primary = getattr(self, f"_leg_thigh_axis_primary_{side}", None)
        _axis = _primary[-1] if _primary else "X"

        # Limb 관절별 독립 축 감지(토글) — calf/foot 각자 자기
        # 자신의 독립 캐시를 쓰고, 꺼져 있으면(기존 방식) thigh
        # 기준 _axis를 그대로 broadcast한다(Arm의 LockElbow와
        # 동일한 원칙).
        if getattr(self, "_leg_per_joint_axis_enabled", False):
            _calf_primary = getattr(
                self, f"_leg_joint_axis_primary_{side}_calf", None)
            _calf_axis = _calf_primary[-1] if _calf_primary else _axis
            _foot_primary = getattr(
                self, f"_leg_joint_axis_primary_{side}_foot", None)
            _foot_axis = _foot_primary[-1] if _foot_primary else _axis
        else:
            _calf_axis = _axis
            _foot_axis = _axis
        _calf_axis_lower = _calf_axis.lower()
        _foot_axis_lower = _foot_axis.lower()

        # =============================
        # Leg IK stretch용 사전 설정 구간
        # =============================
        _thigh_orient = cmds.spaceLocator(name=f"Leg_IK_{lr}_thigh_orient_loc")[0]
        _thigh_current = cmds.spaceLocator(name=f"Leg_IK_{lr}_thigh_current_loc")[0]
        _foot_orient = cmds.spaceLocator(name=f"Leg_IK_{lr}_foot_orient_loc")[0]
        _foot_current = cmds.spaceLocator(name=f"Leg_IK_{lr}_foot_current_loc")[0]
        for n in (_thigh_orient, _thigh_current, _foot_orient, _foot_current):
            self._created_nodes.append(n)

        cmds.matchTransform(_thigh_orient, root_name)
        cmds.matchTransform(_thigh_current, root_name)
        self._place_stretch_end_orient(_foot_orient, root_name, _mid_name, end_name,
                                       f"Leg({side})")
        cmds.matchTransform(_foot_current, end_name)

        _stretch_offset = cmds.group(
            [_thigh_orient, _thigh_current, _foot_orient, _foot_current],
            name=f"Leg_{lr}_IK_Stretch_loc_offset")
        self._created_nodes.append(_stretch_offset)
        if cmds.objExists("rig_GRP"):
            cmds.parent(_stretch_offset, "rig_GRP")

        # Twist 본이 없는데 Calf IK CTRL을 생성하는 분기 — 전체
        # 다리(thigh~foot) 하나로 늘어남을 계산하는 대신, thigh~calf
        # (Upper)와 calf~foot(Lower)를 각각 독립적으로 측정해서 Sub_
        # noTwist_1/2 체인의 scale{_axis}에 직접 먹인다. Twist 있음+
        # Calf IK 분기는 이미 별도로 구현되어 있고(실제 Twist 본에
        # 반영), 이 분기는 Twist 본이 없는 경우 그 역할을 Sub_noTwist
        # 체인이 대신하는 것(제공된 MEL 스크립트 반영).
        #
        # 기존 표준 Stretch 로케이터(thigh_orient_loc/foot_orient_loc)
        # 는 여기서 참조하지 않는다 — 완전히 독립된 "_NonTwist_" 접두사
        # 로케이터 6개(thigh/calf/foot 각각 orient+current)를 새로
        # 만든다. current 로케이터는 parentConstraint가 아니라
        # pointConstraint로 구동하고, 소스는 thigh/foot이 실제
        # CopyBone_IK, calf만 calf_IK_CTRL이다(Stretch blendColors 온/오프는 이번엔 빼고 직결).
        _root_base_stretch, _mid_base_stretch, _end_base_stretch = (
            self._get_limb_copybone_base_names("leg", side)
        )
        _thigh_twists_stretch = self._leg_twist_bones.get(side, {}).get("thigh", [])
        _calf_twists_stretch = self._leg_twist_bones.get(side, {}).get("calf", [])
        _no_twist_stretch = not (_thigh_twists_stretch or _calf_twists_stretch)

        if _no_twist_stretch and self._calf_ik_ctrl_enabled:
            _nt_thigh_orient = cmds.spaceLocator(
                name=f"Leg_IK_{lr}_thigh_NonTwist_orient_loc")[0]
            _nt_thigh_current = cmds.spaceLocator(
                name=f"Leg_IK_{lr}_thigh_NonTwist_current_loc")[0]
            _nt_calf_orient = cmds.spaceLocator(
                name=f"Leg_IK_{lr}_calf_NonTwist_orient_loc")[0]
            _nt_calf_current = cmds.spaceLocator(
                name=f"Leg_IK_{lr}_calf_NonTwist_current_loc")[0]
            _nt_foot_orient = cmds.spaceLocator(
                name=f"Leg_IK_{lr}_foot_NonTwist_orient_loc")[0]
            _nt_foot_current = cmds.spaceLocator(
                name=f"Leg_IK_{lr}_foot_NonTwist_current_loc")[0]
            for _nt_loc in (_nt_thigh_orient, _nt_thigh_current,
                           _nt_calf_orient, _nt_calf_current,
                           _nt_foot_orient, _nt_foot_current):
                self._created_nodes.append(_nt_loc)
                cmds.parent(_nt_loc, _stretch_offset)

            cmds.matchTransform(_nt_thigh_orient, root_name)
            cmds.matchTransform(_nt_thigh_current, root_name)
            cmds.matchTransform(_nt_calf_orient, _mid_name)
            cmds.matchTransform(_nt_calf_current, _mid_name)
            cmds.matchTransform(_nt_foot_orient, end_name)
            cmds.matchTransform(_nt_foot_current, end_name)

            _nt_thigh_cb_ik = f"{_root_base_stretch}_CopyBone_IK_{lr}"
            if cmds.objExists(_nt_thigh_cb_ik):
                _c = cmds.pointConstraint(
                    _nt_thigh_cb_ik, _nt_thigh_current, maintainOffset=True)[0]
                self._created_nodes.append(_c)
            else:
                self._log(
                    tr("Leg Stretch(Upper/Lower): {p0}을 찾지 못해 {p1} 연결 건너뜀", p0=_nt_thigh_cb_ik, p1=_nt_thigh_current)
                )

            _mid_ik_ctrl_stretch = f"{_mid_name}_IK_CTRL"
            if cmds.objExists(_mid_ik_ctrl_stretch):
                _c = cmds.pointConstraint(
                    _mid_ik_ctrl_stretch, _nt_calf_current, maintainOffset=True)[0]
                self._created_nodes.append(_c)
            else:
                self._log(
                    tr("Leg Stretch(Upper/Lower): {p0}을 찾지 못해 {p1} 연결 건너뜀", p0=_mid_ik_ctrl_stretch, p1=_nt_calf_current)
                )

            _nt_foot_cb_ik = f"{_end_base_stretch}_CopyBone_IK_{lr}"
            if cmds.objExists(_nt_foot_cb_ik):
                _c = cmds.pointConstraint(
                    _nt_foot_cb_ik, _nt_foot_current,
                    maintainOffset=True)[0]
                self._created_nodes.append(_c)
            else:
                self._log(
                    tr("Leg Stretch(Upper/Lower): {p0}을 찾지 못해 {p1} 연결 건너뜀", p0=_nt_foot_cb_ik, p1=_nt_foot_current)
                )

            _upper_dist_orient = cmds.shadingNode(
                "distanceBetween", asUtility=True,
                name=f"Leg_{lr}_IK_Stretch_upperDistance_orient")
            self._created_nodes.append(_upper_dist_orient)
            cmds.connectAttr(f"{_nt_thigh_orient}.worldMatrix[0]",
                             f"{_upper_dist_orient}.inMatrix1", force=True)
            cmds.connectAttr(f"{_nt_calf_orient}.worldMatrix[0]",
                             f"{_upper_dist_orient}.inMatrix2", force=True)

            _upper_dist_current = cmds.shadingNode(
                "distanceBetween", asUtility=True,
                name=f"Leg_{lr}_IK_Stretch_upperDistance_current")
            self._created_nodes.append(_upper_dist_current)
            cmds.connectAttr(f"{_nt_thigh_current}.worldMatrix[0]",
                             f"{_upper_dist_current}.inMatrix1", force=True)
            cmds.connectAttr(f"{_nt_calf_current}.worldMatrix[0]",
                             f"{_upper_dist_current}.inMatrix2", force=True)

            _lower_dist_orient = cmds.shadingNode(
                "distanceBetween", asUtility=True,
                name=f"Leg_{lr}_IK_Stretch_lowerDistance_orient")
            self._created_nodes.append(_lower_dist_orient)
            cmds.connectAttr(f"{_nt_calf_orient}.worldMatrix[0]",
                             f"{_lower_dist_orient}.inMatrix1", force=True)
            cmds.connectAttr(f"{_nt_foot_orient}.worldMatrix[0]",
                             f"{_lower_dist_orient}.inMatrix2", force=True)

            _lower_dist_current = cmds.shadingNode(
                "distanceBetween", asUtility=True,
                name=f"Leg_{lr}_IK_Stretch_lowerDistance_current")
            self._created_nodes.append(_lower_dist_current)
            cmds.connectAttr(f"{_nt_calf_current}.worldMatrix[0]",
                             f"{_lower_dist_current}.inMatrix1", force=True)
            cmds.connectAttr(f"{_nt_foot_current}.worldMatrix[0]",
                             f"{_lower_dist_current}.inMatrix2", force=True)

            _stretch_upper_ratio = cmds.shadingNode(
                "multiplyDivide", asUtility=True,
                name=f"foot_{lr}_stretch_Upper_ratio")
            self._created_nodes.append(_stretch_upper_ratio)
            cmds.setAttr(f"{_stretch_upper_ratio}.operation", 2)
            cmds.connectAttr(f"{_upper_dist_current}.distance",
                             f"{_stretch_upper_ratio}.input1X", force=True)
            cmds.connectAttr(f"{_upper_dist_orient}.distance",
                             f"{_stretch_upper_ratio}.input2X", force=True)

            _stretch_lower_ratio = cmds.shadingNode(
                "multiplyDivide", asUtility=True,
                name=f"foot_{lr}_stretch_Lower_ratio")
            self._created_nodes.append(_stretch_lower_ratio)
            cmds.setAttr(f"{_stretch_lower_ratio}.operation", 2)
            cmds.connectAttr(f"{_lower_dist_current}.distance",
                             f"{_stretch_lower_ratio}.input1X", force=True)
            cmds.connectAttr(f"{_lower_dist_orient}.distance",
                             f"{_stretch_lower_ratio}.input2X", force=True)

            _sub1_thigh_cb = f"Sub_noTwist_1_{_root_base_stretch}_CopyBone_IK_{lr}"
            _sub2_calf_cb = f"Sub_noTwist_2_{_mid_base_stretch}_CopyBone_IK_{lr}"
            if cmds.objExists(_sub1_thigh_cb):
                cmds.connectAttr(f"{_stretch_upper_ratio}.outputX",
                                 f"{_sub1_thigh_cb}.scale{_axis}", force=True)
            else:
                self._log(
                    tr("Leg Stretch(Upper/Lower): {p0}을 찾지 못해 scale{p1} 연결 건너뜀", p0=_sub1_thigh_cb, p1=_axis)
                )
            if cmds.objExists(_sub2_calf_cb):
                cmds.connectAttr(f"{_stretch_lower_ratio}.outputX",
                                 f"{_sub2_calf_cb}.scale{_axis}", force=True)
            else:
                self._log(
                    tr("Leg Stretch(Upper/Lower): {p0}을 찾지 못해 scale{p1} 연결 건너뜀", p0=_sub2_calf_cb, p1=_axis)
                )

        _dist_orient = cmds.shadingNode(
            "distanceBetween", asUtility=True,
            name=f"Leg_{lr}_IK_Stretch_distance_orient")
        self._created_nodes.append(_dist_orient)
        cmds.connectAttr(f"{_thigh_orient}.worldMatrix[0]",
                         f"{_dist_orient}.inMatrix1", force=True)
        cmds.connectAttr(f"{_foot_orient}.worldMatrix[0]",
                         f"{_dist_orient}.inMatrix2", force=True)

        _dist_current = cmds.shadingNode(
            "distanceBetween", asUtility=True,
            name=f"Leg_{lr}_IK_Stretch_distance_current")
        self._created_nodes.append(_dist_current)
        cmds.connectAttr(f"{_thigh_current}.worldMatrix[0]",
                         f"{_dist_current}.inMatrix1", force=True)
        cmds.connectAttr(f"{_foot_current}.worldMatrix[0]",
                         f"{_dist_current}.inMatrix2", force=True)

        # 스트레치용 locator가 컨트롤러에 prtCon
        _c = cmds.parentConstraint(ik_ctrl, _foot_current, maintainOffset=True)[0]
        self._created_nodes.append(_c)
        if thigh_ik_ctrl and cmds.objExists(thigh_ik_ctrl):
            _c = cmds.parentConstraint(thigh_ik_ctrl, _thigh_current,
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)
        else:
            self._log(
                tr("Leg Stretch: {p0}을 찾지 못해 _thigh_current 연결 건너뜀", p0=thigh_ik_ctrl)
            )

        # =======================
        # Leg IK stretch 셋팅 구간
        # =======================
        stretch_ratio = cmds.shadingNode(
            "multiplyDivide", asUtility=True, name=f"foot_{lr}_stretch_ratio")
        self._created_nodes.append(stretch_ratio)
        cmds.setAttr(f"{stretch_ratio}.operation", 2)
        cmds.connectAttr(f"{_dist_current}.distance", f"{stretch_ratio}.input1X", force=True)
        cmds.connectAttr(f"{_dist_orient}.distance", f"{stretch_ratio}.input2X", force=True)

        local_cal_1 = cmds.shadingNode(
            "multiplyDivide", asUtility=True, name=f"foot_{lr}_local_cal_1")
        self._created_nodes.append(local_cal_1)
        cmds.setAttr(f"{local_cal_1}.input2X", 0.01)
        cmds.setAttr(f"{local_cal_1}.input2Y", 0.01)
        cmds.setAttr(f"{local_cal_1}.input2Z", 0.005)
        cmds.connectAttr(f"{ik_ctrl}.IK_Softness", f"{local_cal_1}.input1X", force=True)
        cmds.connectAttr(f"{ik_ctrl}.IK_Softness", f"{local_cal_1}.input1Y", force=True)
        cmds.connectAttr(f"{ik_ctrl}.IK_Softness", f"{local_cal_1}.input1Z", force=True)

        local_cal_2 = cmds.shadingNode(
            "plusMinusAverage", asUtility=True, name=f"foot_{lr}_local_cal_2")
        self._created_nodes.append(local_cal_2)
        cmds.setAttr(f"{local_cal_2}.operation", 2)
        cmds.connectAttr(f"{local_cal_1}.outputX", f"{local_cal_2}.input1D[0]", force=True)
        cmds.connectAttr(f"{local_cal_1}.outputX", f"{local_cal_2}.input1D[1]", force=True)
        cmds.disconnectAttr(f"{local_cal_1}.outputX", f"{local_cal_2}.input1D[0]")
        cmds.setAttr(f"{local_cal_2}.input1D[0]", 1)

        thigh_soft_dir_con = cmds.shadingNode(
            "condition", asUtility=True, name=f"foot_{lr}_thigh_IK_soft_dir_con")
        self._created_nodes.append(thigh_soft_dir_con)
        cmds.setAttr(f"{thigh_soft_dir_con}.secondTerm", 1)

        calf_soft_dir_con = cmds.shadingNode(
            "condition", asUtility=True, name=f"foot_{lr}_calf_IK_soft_dir_con")
        self._created_nodes.append(calf_soft_dir_con)
        cmds.setAttr(f"{calf_soft_dir_con}.secondTerm", 1)

        cmds.connectAttr(f"{ik_ctrl}.Softness_Dir",
                         f"{thigh_soft_dir_con}.firstTerm", force=True)
        cmds.connectAttr(f"{ik_ctrl}.Softness_Dir",
                         f"{calf_soft_dir_con}.firstTerm", force=True)

        stretch_onoff = cmds.shadingNode(
            "blendColors", asUtility=True, name=f"foot_{lr}_stretch_OnOff")
        self._created_nodes.append(stretch_onoff)
        cmds.connectAttr(f"{ik_ctrl}.Stretch", f"{stretch_onoff}.blender", force=True)
        cmds.setAttr(f"{stretch_onoff}.color2R", 1)
        cmds.setAttr(f"{stretch_onoff}.color2G", 1)
        cmds.setAttr(f"{stretch_onoff}.color2B", 1)

        lockknee_bc = cmds.shadingNode(
            "blendColors", asUtility=True, name=f"foot_{lr}_lockKnee_bc")
        self._created_nodes.append(lockknee_bc)
        cmds.connectAttr(f"{ik_ctrl}.Lock_knee", f"{lockknee_bc}.blender", force=True)
        cmds.setAttr(f"{lockknee_bc}.color1R", 1)
        cmds.setAttr(f"{lockknee_bc}.color1G", 1)
        cmds.setAttr(f"{lockknee_bc}.color1B", 1)
        cmds.connectAttr(f"{thigh_soft_dir_con}.outColorR",
                         f"{lockknee_bc}.color2R", force=True)
        cmds.connectAttr(f"{calf_soft_dir_con}.outColorR",
                         f"{lockknee_bc}.color2G", force=True)
        cmds.connectAttr(f"{lockknee_bc}.outputR",
                         f"{stretch_onoff}.color1R", force=True)
        cmds.connectAttr(f"{lockknee_bc}.outputG",
                         f"{stretch_onoff}.color1G", force=True)

        # thigh_neg / calf_neg (선별적 스케일 분배 — 다리 굽을 때)
        thigh_neg_1 = cmds.shadingNode(
            "plusMinusAverage", asUtility=True, name=f"foot_{lr}_thigh_neg_1")
        self._created_nodes.append(thigh_neg_1)
        cmds.setAttr(f"{thigh_neg_1}.operation", 2)
        cmds.connectAttr(f"{stretch_ratio}.outputX", f"{thigh_neg_1}.input1D[0]", force=True)
        cmds.connectAttr(f"{local_cal_1}.outputZ", f"{thigh_neg_1}.input1D[1]", force=True)

        thigh_neg_2 = cmds.shadingNode(
            "condition", asUtility=True, name=f"foot_{lr}_thigh_neg_2")
        self._created_nodes.append(thigh_neg_2)
        cmds.setAttr(f"{thigh_neg_2}.operation", 2)
        cmds.connectAttr(f"{thigh_neg_1}.output1D", f"{thigh_neg_2}.colorIfTrueR", force=True)
        cmds.connectAttr(f"{thigh_neg_1}.output1D", f"{thigh_neg_2}.firstTerm", force=True)
        cmds.connectAttr(f"{local_cal_2}.output1D", f"{thigh_neg_2}.colorIfFalseR", force=True)
        cmds.connectAttr(f"{local_cal_2}.output1D", f"{thigh_neg_2}.secondTerm", force=True)
        cmds.connectAttr(f"{thigh_neg_2}.outColorR",
                         f"{thigh_soft_dir_con}.colorIfTrueR", force=True)

        calf_neg_1 = cmds.shadingNode(
            "plusMinusAverage", asUtility=True, name=f"foot_{lr}_calf_neg_1")
        self._created_nodes.append(calf_neg_1)
        cmds.connectAttr(f"{stretch_ratio}.outputX", f"{calf_neg_1}.input1D[0]", force=True)
        cmds.connectAttr(f"{local_cal_1}.outputZ", f"{calf_neg_1}.input1D[1]", force=True)

        calf_neg_2 = cmds.shadingNode(
            "condition", asUtility=True, name=f"foot_{lr}_calf_neg_2")
        self._created_nodes.append(calf_neg_2)
        cmds.setAttr(f"{calf_neg_2}.secondTerm", 1)
        cmds.setAttr(f"{calf_neg_2}.operation", 2)
        cmds.connectAttr(f"{calf_neg_1}.output1D", f"{calf_neg_2}.colorIfTrueR", force=True)
        cmds.connectAttr(f"{calf_neg_1}.output1D", f"{calf_neg_2}.firstTerm", force=True)
        cmds.connectAttr(f"{calf_neg_2}.outColorR",
                         f"{calf_soft_dir_con}.colorIfTrueR", force=True)

        # thigh_pos / calf_pos (동일 비례 — 다리 펼 때 thigh · calf 같은 비율)
        thigh_pos_1 = cmds.shadingNode(
            "condition", asUtility=True, name=f"foot_{lr}_thigh_pos_1")
        self._created_nodes.append(thigh_pos_1)
        cmds.setAttr(f"{thigh_pos_1}.secondTerm", 1)
        cmds.setAttr(f"{thigh_pos_1}.operation", 2)
        cmds.connectAttr(f"{stretch_ratio}.outputX", f"{thigh_pos_1}.firstTerm", force=True)
        cmds.connectAttr(f"{stretch_ratio}.outputX", f"{thigh_pos_1}.colorIfTrueR", force=True)

        thigh_pos_2 = cmds.shadingNode(
            "plusMinusAverage", asUtility=True, name=f"foot_{lr}_thigh_pos_2")
        self._created_nodes.append(thigh_pos_2)
        cmds.connectAttr(f"{thigh_pos_1}.outColorR", f"{thigh_pos_2}.input1D[0]", force=True)
        cmds.connectAttr(f"{local_cal_1}.outputY", f"{thigh_pos_2}.input1D[1]", force=True)
        cmds.connectAttr(f"{thigh_pos_2}.output1D",
                         f"{thigh_soft_dir_con}.colorIfFalseR", force=True)

        calf_pos_1 = cmds.shadingNode(
            "condition", asUtility=True, name=f"foot_{lr}_calf_pos_1")
        self._created_nodes.append(calf_pos_1)
        cmds.setAttr(f"{calf_pos_1}.secondTerm", 1)
        cmds.setAttr(f"{calf_pos_1}.operation", 2)
        cmds.connectAttr(f"{stretch_ratio}.outputX", f"{calf_pos_1}.firstTerm", force=True)
        cmds.connectAttr(f"{stretch_ratio}.outputX", f"{calf_pos_1}.colorIfTrueR", force=True)

        calf_pos_2 = cmds.shadingNode(
            "plusMinusAverage", asUtility=True, name=f"foot_{lr}_calf_pos_2")
        self._created_nodes.append(calf_pos_2)
        cmds.connectAttr(f"{calf_pos_1}.outColorR", f"{calf_pos_2}.input1D[0]", force=True)
        cmds.connectAttr(f"{local_cal_1}.outputY", f"{calf_pos_2}.input1D[1]", force=True)
        cmds.connectAttr(f"{calf_pos_2}.output1D",
                         f"{calf_soft_dir_con}.colorIfFalseR", force=True)

        # ===============================
        # Leg IK Lock Knee용 사전 설정 구간
        # ===============================
        _lk_thigh = cmds.spaceLocator(name=f"Leg_IK_{lr}_thigh_lockKnee_loc")[0]
        _lk_calf = cmds.spaceLocator(name=f"Leg_IK_{lr}_calf_lockKnee_loc")[0]
        _lk_foot = cmds.spaceLocator(name=f"Leg_IK_{lr}_foot_lockKnee_loc")[0]
        for n in (_lk_thigh, _lk_calf, _lk_foot):
            self._created_nodes.append(n)

        cmds.matchTransform(_lk_thigh, root_name)
        if cmds.objExists(pv_ctrl):
            cmds.matchTransform(_lk_calf, pv_ctrl)
        cmds.matchTransform(_lk_foot, end_name)

        _lk_offset = cmds.group(
            [_lk_thigh, _lk_calf, _lk_foot],
            name=f"Leg_{lr}_IK_lockKnee_loc_offset")
        self._created_nodes.append(_lk_offset)
        if cmds.objExists("rig_GRP"):
            cmds.parent(_lk_offset, "rig_GRP")

        lk_upper = cmds.shadingNode(
            "distanceBetween", asUtility=True, name=f"Leg_{lr}_IK_lockKnee_upper")
        self._created_nodes.append(lk_upper)
        cmds.connectAttr(f"{_lk_thigh}.worldMatrix[0]", f"{lk_upper}.inMatrix1", force=True)
        cmds.connectAttr(f"{_lk_calf}.worldMatrix[0]", f"{lk_upper}.inMatrix2", force=True)

        lk_lower = cmds.shadingNode(
            "distanceBetween", asUtility=True, name=f"Leg_{lr}_IK_lockKnee_lower")
        self._created_nodes.append(lk_lower)
        cmds.connectAttr(f"{_lk_calf}.worldMatrix[0]", f"{lk_lower}.inMatrix1", force=True)
        cmds.connectAttr(f"{_lk_foot}.worldMatrix[0]", f"{lk_lower}.inMatrix2", force=True)

        if thigh_ik_ctrl and cmds.objExists(thigh_ik_ctrl):
            _c = cmds.parentConstraint(thigh_ik_ctrl, _lk_thigh, maintainOffset=True)[0]
            self._created_nodes.append(_c)
        else:
            self._log(
                tr("Leg LockKnee: {p0}을 찾지 못해 _lk_thigh 연결 건너뜀", p0=thigh_ik_ctrl)
            )
        if cmds.objExists(pv_ctrl):
            _c = cmds.parentConstraint(pv_ctrl, _lk_calf, maintainOffset=True)[0]
            self._created_nodes.append(_c)
        _c = cmds.parentConstraint(ik_ctrl, _lk_foot, maintainOffset=True)[0]
        self._created_nodes.append(_c)

        # Leg_forLockKnee_loc_ratio — 다리 전체 공용, 한 번만 생성
        if not cmds.objExists("Leg_forLockKnee_loc_ratio"):
            _ratio_grp = cmds.group(empty=True, name="Leg_forLockKnee_loc_ratio")
            self._created_nodes.append(_ratio_grp)
            if cmds.objExists("rig_GRP"):
                cmds.parent(_ratio_grp, "rig_GRP")

        cmds.addAttr("Leg_forLockKnee_loc_ratio", longName=f"{lr}_upper",
                     attributeType="double", defaultValue=0)
        cmds.setAttr(f"Leg_forLockKnee_loc_ratio.{lr}_upper", edit=True, keyable=True)
        cmds.addAttr("Leg_forLockKnee_loc_ratio", longName=f"{lr}_lower",
                     attributeType="double", defaultValue=0)
        cmds.setAttr(f"Leg_forLockKnee_loc_ratio.{lr}_lower", edit=True, keyable=True)

        # =========================
        # Leg IK Lock Knee 셋팅 구간
        # =========================
        lk_globalscale = cmds.shadingNode(
            "multiplyDivide", asUtility=True, name=f"foot_{lr}_lockKnee_grobalScale")
        self._created_nodes.append(lk_globalscale)
        cmds.setAttr(f"{lk_globalscale}.operation", 2)
        cmds.connectAttr(f"{lk_upper}.distance", f"{lk_globalscale}.input1X", force=True)
        cmds.connectAttr(f"{lk_lower}.distance", f"{lk_globalscale}.input1Y", force=True)
        _gs_src_lk = self._resolve_global_scale_source()
        if _gs_src_lk:
            cmds.connectAttr(f"{_gs_src_lk}.Global_Scale",
                             f"{lk_globalscale}.input2X", force=True)
            cmds.connectAttr(f"{_gs_src_lk}.Global_Scale",
                             f"{lk_globalscale}.input2Y", force=True)

        lk_posneg = cmds.shadingNode(
            "multiplyDivide", asUtility=True, name=f"foot_{lr}_lockKnee_posNeg")
        self._created_nodes.append(lk_posneg)
        cmds.connectAttr(f"{lk_globalscale}.outputX", f"{lk_posneg}.input1X", force=True)
        cmds.connectAttr(f"{lk_globalscale}.outputY", f"{lk_posneg}.input1Y", force=True)
        # input2X/input2Y는 원본처럼 비워둔다(기본값 1) — 조인트
        # 오리엔트가 축에 따라 망가진 캐릭터를 만나면 여기에 -1을
        # 넣어 부호를 반전시킬 수 있는 훅.

        twist_lk_ratio = cmds.shadingNode(
            "multiplyDivide", asUtility=True, name=f"foot_{lr}_twist_LK_ratio")
        self._created_nodes.append(twist_lk_ratio)
        _mid_base_for_cb, _end_base_for_cb = self._get_limb_copybone_base_names(
            "leg", side)[1:]
        _calf_cb = f"{_mid_base_for_cb}_CopyBone_IK_{lr}"
        _foot_cb = f"{_end_base_for_cb}_CopyBone_IK_{lr}"
        # input2X/Y는 getAttr로 현재 값을 1회만 읽어서 setAttr로
        # 고정 상수화한다("초기값을 기억하는 tmp") — 라이브 연결이
        # 아니다. 이후 lockKnee_def_bc.outputR/G가 이 CopyBone의
        # tx 자체를 라이브로 덮어쓰기 때문에, 여기 input2는 반드시
        # "덮어쓰이기 전의 원래 값"으로 고정돼 있어야 한다.
        if cmds.objExists(_calf_cb):
            cmds.setAttr(f"{twist_lk_ratio}.input2X", cmds.getAttr(f"{_calf_cb}.t{_calf_axis_lower}"))
        if cmds.objExists(_foot_cb):
            cmds.setAttr(f"{twist_lk_ratio}.input2Y", cmds.getAttr(f"{_foot_cb}.t{_foot_axis_lower}"))
        cmds.connectAttr(f"{lk_posneg}.outputX", f"{twist_lk_ratio}.input1X", force=True)
        cmds.connectAttr(f"{lk_posneg}.outputY", f"{twist_lk_ratio}.input1Y", force=True)
        cmds.setAttr(f"{twist_lk_ratio}.operation", 2)

        lk_def_bc = cmds.shadingNode(
            "blendColors", asUtility=True, name=f"foot_{lr}_lockKnee_def_bc")
        self._created_nodes.append(lk_def_bc)
        # color2R/G도 마찬가지로 getAttr 스냅샷 상수 — Lock_knee가
        # 0(꺼짐, blender=0)일 때 blendColors는 color2를 그대로
        # 출력하므로, 이 값이 "원래 상태로 원복"되는 기준이 된다.
        if cmds.objExists(_calf_cb):
            cmds.setAttr(f"{lk_def_bc}.color2R", cmds.getAttr(f"{_calf_cb}.t{_calf_axis_lower}"))
        if cmds.objExists(_foot_cb):
            cmds.setAttr(f"{lk_def_bc}.color2G", cmds.getAttr(f"{_foot_cb}.t{_foot_axis_lower}"))
        cmds.connectAttr(f"{lk_posneg}.outputX", f"{lk_def_bc}.color1R", force=True)
        cmds.connectAttr(f"{lk_posneg}.outputY", f"{lk_def_bc}.color1G", force=True)
        cmds.connectAttr(f"{ik_ctrl}.Lock_knee", f"{lk_def_bc}.blender", force=True)

        # lockKnee_def_bc의 최종 출력을 CopyBone_IK의 translate(주축
        # 채널)에 라이브로 되돌려 꽂는다 — 원본은 tx로 하드코딩이지만,
        # thigh의 primary 축이 X가 아닐 수도 있어 동적으로 결정한다.
        # 이 연결이 빠지면 Lock_knee 블렌드 결과가 아무 데도 반영
        # 되지 않는다.
        if cmds.objExists(_calf_cb):
            _calf_cb_lk = _calf_cb
            cmds.connectAttr(f"{lk_def_bc}.outputR", f"{_calf_cb_lk}.t{_calf_axis_lower}", force=True)
        if cmds.objExists(_foot_cb):
            _foot_cb_lk = _foot_cb
            cmds.connectAttr(f"{lk_def_bc}.outputG", f"{_foot_cb_lk}.t{_foot_axis_lower}", force=True)

        cmds.connectAttr(f"{twist_lk_ratio}.outputX",
                         f"Leg_forLockKnee_loc_ratio.{lr}_upper", force=True)
        cmds.connectAttr(f"{twist_lk_ratio}.outputY",
                         f"Leg_forLockKnee_loc_ratio.{lr}_lower", force=True)

        self._log(tr("빌드: Leg Stretch/Softness/LockKnee 계산 ({p0})", p0=side))

        if getattr(self, "_squash_enabled", False):
            # ── Limb Squash (1단계 — 기본 계산 + CopyBone_IK 연결) ──
            # Arm의 Squash와 완전히 동일한 구조 — lockknee_bc.outputR/G
            # (기존 Stretch 시스템이 이미 계산해둔 thigh/calf 늘어남
            # 비율)를 -1제곱해서 기본 Squash 값을 만들고, Set_CTRL.
            # Squash로 온/오프한다.
            set_ctrl = f"{self._get_limb_guide_prefix('leg', side)}_{lr}_Set_CTRL"
            _other_axes = [a for a in ("X", "Y", "Z") if a != _axis]
            # calf 쪽 연결은 calf 자신의 독립 축(_calf_axis) 기준으로
            # 나머지 두 축을 따로 계산한다 — Arm의 LockElbow와 동일한
            # 원칙.
            _calf_other_axes = [a for a in ("X", "Y", "Z") if a != _calf_axis]

            squash_ik_squash = cmds.shadingNode(
                "multiplyDivide", asUtility=True, name=f"foot_{lr}_squash_IK_Squash")
            self._created_nodes.append(squash_ik_squash)
            cmds.setAttr(f"{squash_ik_squash}.operation", 3)
            cmds.setAttr(f"{squash_ik_squash}.input2X", -1)
            cmds.setAttr(f"{squash_ik_squash}.input2Y", -1)
            cmds.connectAttr(f"{lockknee_bc}.outputR",
                             f"{squash_ik_squash}.input1X", force=True)
            cmds.connectAttr(f"{lockknee_bc}.outputG",
                             f"{squash_ik_squash}.input1Y", force=True)

            squash_onoff = cmds.shadingNode(
                "blendColors", asUtility=True, name=f"foot_{lr}_squash_OnOff")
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
                    tr("Leg Squash: {p0}.Squash를 찾지 못해 {p1}.blender 연결 건너뜀", p0=set_ctrl, p1=squash_onoff)
                )

            _thigh_cb = f"{_root_base_stretch}_CopyBone_IK_{lr}"
            _calf_cb = f"{_mid_base_stretch}_CopyBone_IK_{lr}"
            _vo_settings = getattr(self, "_leg_volume_offset_settings", {}).get(side, {})

            if not _vo_settings.get("enabled"):
                for _oa in _other_axes:
                    cmds.connectAttr(f"{squash_onoff}.outputR",
                                     f"{_thigh_cb}.scale{_oa}", force=True)
                for _oa in _calf_other_axes:
                    cmds.connectAttr(f"{squash_onoff}.outputG",
                                     f"{_calf_cb}.scale{_oa}", force=True)
            else:
                for _label, _cb_name, _output_ch, _offset_attr, _oa_list in (
                    ("thigh", _thigh_cb, "outputR", "Volume_offset_upper",
                     _other_axes),
                    ("calf", _calf_cb, "outputG", "Volume_offset_lower",
                     _calf_other_axes),
                ):
                    _delta_pm = cmds.shadingNode(
                        "plusMinusAverage", asUtility=True,
                        name=f"foot_{lr}_{_label}_VolumeOffset_delta_pm")
                    self._created_nodes.append(_delta_pm)
                    cmds.setAttr(f"{_delta_pm}.operation", 2)
                    cmds.setAttr(f"{_delta_pm}.input1D[1]", 1)
                    _offset_full = f"{ik_ctrl}.{_offset_attr}"
                    if cmds.objExists(_offset_full):
                        cmds.connectAttr(_offset_full,
                                         f"{_delta_pm}.input1D[0]", force=True)
                    else:
                        self._log(
                            tr("Leg Squash: {p0}을 찾지 못해 {p1} 연결 건너뜀", p0=_offset_full, p1=_delta_pm)
                        )

                    _bc_ikfk = cmds.shadingNode(
                        "blendColors", asUtility=True,
                        name=f"foot_{lr}_{_label}_VolumeOffset_bc_IKFK")
                    self._created_nodes.append(_bc_ikfk)
                    cmds.setAttr(f"{_bc_ikfk}.color2R", 0)
                    cmds.connectAttr(f"{_delta_pm}.output1D",
                                     f"{_bc_ikfk}.color1R", force=True)
                    if cmds.objExists(f"{set_ctrl}.IKFK"):
                        cmds.connectAttr(f"{set_ctrl}.IKFK",
                                         f"{_bc_ikfk}.blender", force=True)

                    _combine_pm = cmds.shadingNode(
                        "plusMinusAverage", asUtility=True,
                        name=f"foot_{lr}_{_label}_VolumeOffset_combine_pm")
                    self._created_nodes.append(_combine_pm)
                    cmds.connectAttr(f"{squash_onoff}.{_output_ch}",
                                     f"{_combine_pm}.input1D[0]", force=True)
                    cmds.connectAttr(f"{_bc_ikfk}.outputR",
                                     f"{_combine_pm}.input1D[1]", force=True)

                    _clamp = cmds.shadingNode(
                        "clamp", asUtility=True,
                        name=f"foot_{lr}_{_label}_VolumeOffset_clamp")
                    self._created_nodes.append(_clamp)
                    cmds.setAttr(f"{_clamp}.minR", 0.1)
                    cmds.setAttr(f"{_clamp}.maxR", 10)
                    cmds.connectAttr(f"{_combine_pm}.output1D",
                                     f"{_clamp}.inputR", force=True)

                    _oa_cb_name = _cb_name
                    for _oa in _oa_list:
                        cmds.connectAttr(f"{_clamp}.outputR",
                                         f"{_oa_cb_name}.scale{_oa}", force=True)

            self._log(tr("빌드: Leg Squash 1단계(CopyBone_IK) 완료 ({p0})", p0=side))

            # ── Limb Squash (2단계-B — Twist 없음, Sub_noTwist 체인) ──
            # Arm의 2단계-B와 완전히 동일한 원리 — foot_{lr}_stretch_
            # Upper/Lower_ratio(Sub_noTwist 시스템 비율)가 존재하면
            # (Twist 없음+Calf IK 켜짐), 그 비율로 Squash를 계산해서
            # Sub_noTwist_1/2의 나머지 두 축에 연결한다.
            _nt_upper_ratio = f"foot_{lr}_stretch_Upper_ratio"
            _nt_lower_ratio = f"foot_{lr}_stretch_Lower_ratio"
            if cmds.objExists(_nt_upper_ratio) and cmds.objExists(_nt_lower_ratio):
                _sub1_cb = f"Sub_noTwist_1_{_root_base_stretch}_CopyBone_IK_{lr}"
                _sub2_cb = f"Sub_noTwist_2_{_mid_base_stretch}_CopyBone_IK_{lr}"
                for _label, _ratio_node, _sub_cb, _oa_list in (
                    ("thigh", _nt_upper_ratio, _sub1_cb, _other_axes),
                    ("calf", _nt_lower_ratio, _sub2_cb, _calf_other_axes),
                ):
                    _sq_ratio = cmds.shadingNode(
                        "multiplyDivide", asUtility=True,
                        name=f"Leg_{lr}_IK_Squash_twist{_label}_ratio")
                    self._created_nodes.append(_sq_ratio)
                    cmds.setAttr(f"{_sq_ratio}.operation", 3)
                    cmds.setAttr(f"{_sq_ratio}.input2X", -1)
                    cmds.connectAttr(f"{_ratio_node}.outputX",
                                     f"{_sq_ratio}.input1X", force=True)

                    _sq_onoff = cmds.shadingNode(
                        "blendColors", asUtility=True,
                        name=f"Leg_{lr}_IK_Squash_twist{_label}_OnOff")
                    self._created_nodes.append(_sq_onoff)
                    cmds.setAttr(f"{_sq_onoff}.color2R", 1)
                    cmds.setAttr(f"{_sq_onoff}.color2G", 1)
                    cmds.setAttr(f"{_sq_onoff}.color2B", 1)
                    cmds.connectAttr(f"{_sq_ratio}.outputX",
                                     f"{_sq_onoff}.color1R", force=True)
                    if cmds.objExists(f"{set_ctrl}.Squash"):
                        cmds.connectAttr(f"{set_ctrl}.Squash",
                                         f"{_sq_onoff}.blender", force=True)

                    _bc_ikfk_name = f"foot_{lr}_{_label}_VolumeOffset_bc_IKFK"
                    _combine_pm = cmds.shadingNode(
                        "plusMinusAverage", asUtility=True,
                        name=f"Leg_{lr}_IK_Squash_twist{_label}_combine_pm")
                    self._created_nodes.append(_combine_pm)
                    cmds.connectAttr(f"{_sq_onoff}.outputR",
                                     f"{_combine_pm}.input1D[0]", force=True)
                    if cmds.objExists(_bc_ikfk_name):
                        cmds.connectAttr(f"{_bc_ikfk_name}.outputR",
                                         f"{_combine_pm}.input1D[1]", force=True)

                    _sq_clamp = cmds.shadingNode(
                        "clamp", asUtility=True,
                        name=f"Leg_{lr}_IK_Squash_twist{_label}_clamp")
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
                            tr("Leg Squash(Sub_noTwist): {p0}을 찾지 못해 연결 건너뜀", p0=_sub_cb)
                        )

                self._log(tr("빌드: Leg Squash 2단계(Sub_noTwist) 완료 ({p0})", p0=side))

            # ── Limb Squash (3단계 — FK 연결) ──
            # Twist 유무와 무관하게 항상 동일하게 적용, Volume Offset
            # 델타는 FK 쪽엔 관여하지 않는다(Arm과 완전히 동일한 원칙).
            _fk_ctrl_map = {"thigh": f"{root_name}_FK_CTRL", "calf": f"{_mid_name}_FK_CTRL"}
            _fk_cb_map = {"thigh": f"{_root_base_stretch}_CopyBone_FK_{lr}",
                         "calf": f"{_mid_base_stretch}_CopyBone_FK_{lr}"}
            # label별로 자기 자신의 독립 축을 쓴다(thigh는 _axis,
            # calf는 _calf_axis) — Arm과 완전히 동일한 원칙.
            _fk_axis_map = {"thigh": (_axis, _other_axes),
                           "calf": (_calf_axis, _calf_other_axes)}

            for _label, _fk_ctrl in _fk_ctrl_map.items():
                _fk_cb = _fk_cb_map[_label]
                _label_axis, _label_other_axes = _fk_axis_map[_label]
                if not cmds.objExists(_fk_ctrl):
                    self._log(
                        tr("Leg Squash(FK): {p0}을 찾지 못해 {p1} FK Squash 연결 건너뜀", p0=_fk_ctrl, p1=_label)
                    )
                    continue

                _fk_squash = cmds.shadingNode(
                    "multiplyDivide", asUtility=True,
                    name=f"Leg_{_label}_{lr}_squash_FK_Squash")
                self._created_nodes.append(_fk_squash)
                cmds.setAttr(f"{_fk_squash}.operation", 3)
                cmds.setAttr(f"{_fk_squash}.input2X", -1)
                cmds.setAttr(f"{_fk_squash}.input2Y", -1)
                cmds.connectAttr(f"{_fk_ctrl}.scale{_label_axis}",
                                 f"{_fk_squash}.input1X", force=True)

                _fk_onoff = cmds.shadingNode(
                    "blendColors", asUtility=True,
                    name=f"Leg_{_label}_{lr}_squash_FK_OnOff")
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
                        tr("Leg Squash(FK): {p0}을 찾지 못해 {p1} CopyBone_FK 연결 건너뜀", p0=_fk_cb, p1=_label)
                    )

            self._log(tr("빌드: Leg Squash 3단계(FK) 완료 ({p0})", p0=side))

    def _build_leg_channel_lock(self, side: str) -> None:
        """Leg 컨트롤러들의 TRSV 채널 중, 애니메이터가 실제로 쓰지
        않아야 하는 채널을 keyable=False+lock=True로 잠근다. Arm의
        _build_arm_channel_lock과 완전히 동일한 원칙 — Set_CTRL의
        커스텀 어트리뷰트는 절대 건드리지 않고, 기본 TRSV 채널만
        대상으로 한다. calf_IK_CTRL의 회전 자유 축(Ry)은 Arm의
        lowerArm_IK_CTRL과 달리 축 판정이 아니라 항상 고정이다 —
        Leg의 IK CTRL은 항상 "World Origin 정렬"이라 그 전제 자체가
        고정되어 있기 때문."""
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

        _root_name, _mid_name, _end_name = self._get_limb_bone_names("leg", side)
        _guide_prefix = self._get_limb_guide_prefix("leg", side)

        # thigh 주축 — 이미 계산되어 저장된 값을 그대로 재사용.
        _thigh_primary = getattr(self, f"_leg_thigh_axis_primary_{side}", None)
        _thigh_axis = _thigh_primary[-1] if _thigh_primary else "X"

        # calf 주축(스케일 제외용) — 관절별 독립 감지가 켜져 있으면
        # 그 값을, 아니면 thigh 축을 그대로 브로드캐스트(다른 Leg
        # 함수들과 동일한 원칙).
        if getattr(self, "_leg_per_joint_axis_enabled", False):
            _calf_primary = getattr(
                self, f"_leg_joint_axis_primary_{side}_calf", None)
            _calf_axis = _calf_primary[-1] if _calf_primary else _thigh_axis
        else:
            _calf_axis = _thigh_axis

        # calf 보조축(FK 회전 허용용) — 수동 오버라이드가 있으면 그
        # 값, 없으면 방식1(월드업 기준) 자동 감지.
        _override = getattr(
            self, "_leg_calffk_secondary_override", {}).get(side, "auto")
        if _override in ("auto", "mixamo_auto"):
            # 자동 = 경첩 축(세 플랫폼 공통) — 예전엔
            # 보조축 추정이라 에셋에 따라 Rz가 열렸다.
            _calf_secondary, _why = self._mid_hinge_ctrl_axis(
                _root_name, _mid_name, _end_name, f"{_mid_name}_FK_CTRL")
            self._log(tr("Leg 채널 잠금({p0}): {p1}_FK_CTRL 회전 R{p2}만 열기 (경첩 축: {p3})", p0=side, p1=_mid_name, p2=_calf_secondary.lower(), p3=_why))
        else:
            _calf_secondary = _override

        # thigh_IK_CTRL — 회전+스케일+v 전부 잠금.
        _lock_channels(
            f"{_root_name}_IK_CTRL",
            [f"r{a.lower()}" for a in _xyz]
            + [f"s{a.lower()}" for a in _xyz] + ["v"])

        # calf_IK_CTRL — 스케일+v 잠금, 회전은 Ry만 자유(항상 고정
        # — World Origin 정렬이라 축 판정이 아니라 하드코딩).
        _lock_channels(
            f"{_mid_name}_IK_CTRL",
            ["rx", "rz"] + [f"s{a.lower()}" for a in _xyz] + ["v"])

        # foot_PV_IK_CTRL — 회전+스케일+v 전부 잠금(translate는 자유).
        _lock_channels(
            f"{_guide_prefix}_PV_{lr}_IK_CTRL",
            [f"r{a.lower()}" for a in _xyz]
            + [f"s{a.lower()}" for a in _xyz] + ["v"])

        # ForeFoot 그룹(toe/ball/개별 발가락 전부) — v는 항상,
        # 스케일은 ForeFoot 스케일 잠금 토글에 따라.
        _forefoot_channels = ["v"]
        if getattr(self, "_forefoot_scale_lock_enabled", True):
            _forefoot_channels = [f"s{a.lower()}" for a in _xyz] + ["v"]
        _lock_channels(f"toe_{lr}_CTRL", _forefoot_channels)
        if cmds.objExists(f"ball_{lr}_CTRL"):
            _lock_channels(f"ball_{lr}_CTRL", _forefoot_channels)
        for _f_bone in getattr(self, "_leg_toe_finger_bones", {}).get(side, []):
            _lock_channels(f"{_f_bone}_CTRL", _forefoot_channels)

        # foot_Set_CTRL — 기본 TRSV 전부(커스텀 어트리뷰트는 절대
        # 안 건드림).
        _lock_channels(
            f"{_end_name}_Set_CTRL",
            [f"t{a.lower()}" for a in _xyz]
            + [f"r{a.lower()}" for a in _xyz]
            + [f"s{a.lower()}" for a in _xyz] + ["v"])

        # foot_FK_CTRL — 스케일+v.
        _lock_channels(f"{_end_name}_FK_CTRL",
                       [f"s{a.lower()}" for a in _xyz] + ["v"])

        # calf_FK_CTRL — 스케일(주축 제외)+v, 회전은 보조축만 자유
        # (트위스트/롤은 AutoRotate가 따로 담당하니 FK에서는 막는다
        # 는 원칙 — Arm과 동일).
        _calffk_scale_lock = [
            f"s{a.lower()}" for a in _xyz if a != _calf_axis]
        _calffk_rot_lock = [
            f"r{a.lower()}" for a in _xyz if a != _calf_secondary]
        _lock_channels(
            f"{_mid_name}_FK_CTRL",
            _calffk_scale_lock + _calffk_rot_lock + ["v"])

        # thigh_FK_CTRL — 스케일(주축 제외)+v.
        _thighfk_scale_lock = [
            f"s{a.lower()}" for a in _xyz if a != _thigh_axis]
        _lock_channels(f"{_root_name}_FK_CTRL", _thighfk_scale_lock + ["v"])

        # foot_IK_CTRL — 스케일+v.
        _lock_channels(f"{_end_name}_IK_CTRL",
                       [f"s{a.lower()}" for a in _xyz] + ["v"])

        # 트위스트 본 CTRL(thigh_twist_01/02, calf_twist_01/02 등,
        # 개수 상관없이 감지된 전부) — v만 잠금.
        _thigh_twists = self._leg_twist_bones.get(side, {}).get("thigh", [])
        _calf_twists = self._leg_twist_bones.get(side, {}).get("calf", [])
        for _tw_bone in _thigh_twists + _calf_twists:
            _lock_channels(f"{_tw_bone}_CTRL", ["v"])

        self._log(tr("빌드: Leg 컨트롤 채널 잠금 ({p0})", p0=side))

    def _build_leg_global_scale(self, side: str) -> None:
        """Leg 관련 그룹/로케이터들에 Global_Scale을 연결한다. 제공된 MEL 스크립트(20-2)를 그대로 반영 — Arm의
        _build_arm_global_scale과 완전히 동일한 원칙, 기존
        _connect_global_scale_to_group을 그대로 재사용한다."""
        lr = side.lower()
        LR = side
        # 하드코딩된 "thigh"/"calf" 대신, 실제 씬 관절 이름 기준으로
        # 그룹 이름을 조합한다 — Arm과 동일한 원칙.
        _root_name, _mid_name, _end_name = self._get_limb_bone_names(
            "leg", side)

        # 공용(side 무관, L/R 어느 쪽에서 호출돼도 안전 — force=True).
        if cmds.objExists("Leg_CopyBone_GRP"):
            self._connect_global_scale_to_group("Leg_CopyBone_GRP")

        # 사이드별.
        for _grp in (
            f"Leg_{lr}_IK_Stretch_loc_offset",
            f"Leg_{lr}_IK_lockKnee_loc_offset",
            f"{LR}_foot_follow_swap_loc_offset",
            f"{LR}_foot_PV_follow_swap_loc_offset",
            f"{LR}_foot_set_follow_swap_loc_offset",
            f"{LR}_leg_FK_CTRL_GRP",
            f"{LR}_T_leg_CTRL_GRP",
            f"{LR}_foreFoot_CTRL_GRP",
            f"{LR}_toe_sub_CTRL_GRP",
            f"{_root_name}_IK_CTRL_GRP",
            f"{_mid_name}_IK_CTRL_GRP",
        ):
            if cmds.objExists(_grp):
                self._connect_global_scale_to_group(_grp)

        self._log(tr("빌드: Leg Global Scale 연결 ({p0})", p0=side))

    def _build_leg_length_offset(self, side: str) -> None:
        """IK Length Offset Upper/Lower — Stretch 결과에 사용자
        조정 델타를 더하는 구조. 원본 MEL 그대로(plus/minus 갈래는
        지금은 우연히 같은 공식, 의도된 훅이라 그대로 유지).

        Plugin Setting의 "IK Length Offset 활성화" 체크박스가 켜져
        있을 때만 Length Offset 계산 노드들을 만든다(기본 Off).
        꺼져 있으면 그 계산을 통째로 건너뛰고, foot_l_stretch_OnOff의
        결과를 CopyBone_IK의 scale{axis}에 직결한다 — Length Offset이
        끼어들기 전의 원래 연결 방식."""
        lr = side.lower()
        ik_ctrl = f"{self._get_limb_bone_names('leg', side)[2]}_IK_CTRL"
        if not cmds.objExists(ik_ctrl):
            self._log(tr("Leg Length Offset: {p0}을 찾지 못해 건너뜀", p0=ik_ctrl))
            return
        stretch_onoff = f"foot_{lr}_stretch_OnOff"
        if not cmds.objExists(stretch_onoff):
            self._log(
                tr("Leg Length Offset: {p0}을 찾지 못해 건너뜀 (Stretch/Softness/LockKnee가 먼저 빌드되어야 함)", p0=stretch_onoff)
            )
            return

        # thigh의 primary 축 문자(X/Y/Z) — Stretch→scale 연결에
        # 하드코딩된 X 대신 동적으로 사용.
        _primary = getattr(self, f"_leg_thigh_axis_primary_{side}", None)
        _axis = _primary[-1] if _primary else "X"
        # 종아리는 종아리 축(팔과 같은 원칙)
        if getattr(self, "_leg_per_joint_axis_enabled", False):
            _calf_p = getattr(self, f"_leg_joint_axis_primary_{side}_calf", None)
            _mid_axis = _calf_p[-1] if _calf_p else _axis
        else:
            _mid_axis = _axis

        # CopyBone_IK 이름은 실제 뼈 이름 기반.
        root_base, mid_base, _end_base = self._get_limb_copybone_base_names("leg", side)

        _lo_settings = self._leg_length_offset_settings.get(side)
        if not _lo_settings or not _lo_settings.get("enabled"):
            self._log(tr("Leg Length Offset: 비활성화 상태 — 직결 연결로 대체 ({p0})", p0=side))
            _thigh_cb_direct = f"{root_base}_CopyBone_IK_{lr}"
            _calf_cb_direct = f"{mid_base}_CopyBone_IK_{lr}"
            if cmds.objExists(_thigh_cb_direct):
                cmds.connectAttr(f"{stretch_onoff}.outputR",
                                 f"{_thigh_cb_direct}.scale{_axis}",
                                 force=True)
            if cmds.objExists(_calf_cb_direct):
                cmds.connectAttr(f"{stretch_onoff}.outputG",
                                 f"{_calf_cb_direct}.scale{_mid_axis}",
                                 force=True)
            return

        # IKFK 게이팅 블렌드에 필요 — enabled일 때만 요구.
        set_ctrl = f"{self._get_limb_guide_prefix('leg', side)}_{lr}_Set_CTRL"
        if not cmds.objExists(set_ctrl):
            self._log(tr("Leg Length Offset: {p0}을 찾지 못해 건너뜀", p0=set_ctrl))
            return

        thigh_pm = cmds.shadingNode(
            "plusMinusAverage", asUtility=True,
            name=f"foot_{lr}_thigh_LengthOffsetUpper_pm")
        self._created_nodes.append(thigh_pm)
        calf_pm = cmds.shadingNode(
            "plusMinusAverage", asUtility=True,
            name=f"foot_{lr}_calf_LengthOffsetLower_pm")
        self._created_nodes.append(calf_pm)

        thigh_plus = cmds.shadingNode(
            "plusMinusAverage", asUtility=True,
            name=f"foot_{lr}_thigh_LengthOffsetUpper_pm_local_plus")
        self._created_nodes.append(thigh_plus)
        calf_plus = cmds.shadingNode(
            "plusMinusAverage", asUtility=True,
            name=f"foot_{lr}_calf_LengthOffsetLower_pm_local_plus")
        self._created_nodes.append(calf_plus)

        thigh_minus = cmds.shadingNode(
            "plusMinusAverage", asUtility=True,
            name=f"foot_{lr}_thigh_LengthOffsetUpper_pm_local_minus")
        self._created_nodes.append(thigh_minus)
        calf_minus = cmds.shadingNode(
            "plusMinusAverage", asUtility=True,
            name=f"foot_{lr}_calf_LengthOffsetLower_pm_local_minus")
        self._created_nodes.append(calf_minus)

        thigh_con = cmds.shadingNode(
            "condition", asUtility=True,
            name=f"foot_{lr}_thigh_LengthOffsetUpper_con")
        self._created_nodes.append(thigh_con)
        calf_con = cmds.shadingNode(
            "condition", asUtility=True,
            name=f"foot_{lr}_calf_LengthOffsetLower_con")
        self._created_nodes.append(calf_con)

        cmds.setAttr(f"{thigh_con}.operation", 2)
        cmds.setAttr(f"{calf_con}.operation", 2)
        cmds.setAttr(f"{thigh_con}.firstTerm", 1)
        cmds.setAttr(f"{calf_con}.firstTerm", 1)
        cmds.connectAttr(f"{ik_ctrl}.Length_offset_upper",
                         f"{thigh_con}.firstTerm", force=True)
        cmds.connectAttr(f"{ik_ctrl}.Length_offset_lower",
                         f"{calf_con}.firstTerm", force=True)

        cmds.setAttr(f"{thigh_plus}.operation", 2)
        cmds.setAttr(f"{calf_plus}.operation", 2)
        cmds.setAttr(f"{thigh_minus}.operation", 2)
        cmds.setAttr(f"{calf_minus}.operation", 2)
        cmds.setAttr(f"{thigh_plus}.input1D[1]", 1)
        cmds.setAttr(f"{calf_plus}.input1D[1]", 1)
        cmds.setAttr(f"{thigh_minus}.input1D[1]", 1)
        cmds.setAttr(f"{calf_minus}.input1D[1]", 1)

        cmds.connectAttr(f"{ik_ctrl}.Length_offset_upper",
                         f"{thigh_plus}.input1D[0]", force=True)
        cmds.connectAttr(f"{ik_ctrl}.Length_offset_upper",
                         f"{thigh_minus}.input1D[0]", force=True)
        cmds.connectAttr(f"{ik_ctrl}.Length_offset_lower",
                         f"{calf_plus}.input1D[0]", force=True)
        cmds.connectAttr(f"{ik_ctrl}.Length_offset_lower",
                         f"{calf_minus}.input1D[0]", force=True)

        cmds.connectAttr(f"{thigh_plus}.output1D",
                         f"{thigh_con}.colorIfTrueR", force=True)
        cmds.connectAttr(f"{thigh_minus}.output1D",
                         f"{thigh_con}.colorIfFalseR", force=True)
        cmds.connectAttr(f"{calf_plus}.output1D",
                         f"{calf_con}.colorIfTrueR", force=True)
        cmds.connectAttr(f"{calf_minus}.output1D",
                         f"{calf_con}.colorIfFalseR", force=True)

        # IKFK 게이팅 — Length Offset은 IK 모드에서만 의미가 있다
        # (FK 모드에선 FK_CTRL이 뼈를 직접 구동하니, 여기서 만든
        # 스케일 델타가 남아있어도 무력화돼야 한다). thigh_con/
        # calf_con의 결과를 곧장 _pm에 먹이지 않고, IKFK로 블렌드
        # 하는 blendColors를 하나씩 거치게 한다 — IKFK=1(완전 IK)
        # 이면 con의 결과가 그대로, IKFK=0(완전 FK)에 가까워질수록
        # color2R(고정 0)에 수렴한다.
        thigh_bc_ikfk = cmds.shadingNode(
            "blendColors", asUtility=True,
            name=f"foot_{lr}_thigh_LengthOffsetUpper_bc_IKFK")
        self._created_nodes.append(thigh_bc_ikfk)
        calf_bc_ikfk = cmds.shadingNode(
            "blendColors", asUtility=True,
            name=f"foot_{lr}_calf_LengthOffsetLower_bc_IKFK")
        self._created_nodes.append(calf_bc_ikfk)

        cmds.setAttr(f"{thigh_bc_ikfk}.color2R", 0)
        cmds.setAttr(f"{calf_bc_ikfk}.color2R", 0)
        cmds.connectAttr(f"{set_ctrl}.IKFK", f"{thigh_bc_ikfk}.blender", force=True)
        cmds.connectAttr(f"{set_ctrl}.IKFK", f"{calf_bc_ikfk}.blender", force=True)
        cmds.connectAttr(f"{thigh_con}.outColorR",
                         f"{thigh_bc_ikfk}.color1R", force=True)
        cmds.connectAttr(f"{calf_con}.outColorR",
                         f"{calf_bc_ikfk}.color1R", force=True)

        cmds.connectAttr(f"{stretch_onoff}.outputR",
                         f"{thigh_pm}.input1D[0]", force=True)
        cmds.connectAttr(f"{thigh_bc_ikfk}.outputR",
                         f"{thigh_pm}.input1D[1]", force=True)
        cmds.connectAttr(f"{stretch_onoff}.outputG",
                         f"{calf_pm}.input1D[0]", force=True)
        cmds.connectAttr(f"{calf_bc_ikfk}.outputR",
                         f"{calf_pm}.input1D[1]", force=True)

        _thigh_cb = f"{root_base}_CopyBone_IK_{lr}"
        _calf_cb = f"{mid_base}_CopyBone_IK_{lr}"
        if cmds.objExists(_thigh_cb):
            cmds.connectAttr(f"{thigh_pm}.output1D",
                             f"{_thigh_cb}.scale{_axis}", force=True)
        if cmds.objExists(_calf_cb):
            cmds.connectAttr(f"{calf_pm}.output1D",
                             f"{_calf_cb}.scale{_mid_axis}", force=True)

        self._log(tr("빌드: Leg IK Length Offset Upper/Lower ({p0})", p0=side))

    def _build_leg_lockknee_pv_scaleblend(self, side: str) -> None:
        """IK LockKnee, Pv CTRL Scale Blend — Lock_knee ON 시 PV
        기즈모를 배율만큼(기본 ×2, 메쉬에 파묻히지 않도록) 키운다.
        오늘 만든 foot_PV_l_IK_offset_lockKnee_scaleBlend가 실제로
        이 노드의 타겟이다. color1R/G/B 배율값은 Leg 탭의 "LockKnee/
        Elbow Scale Blend 배율" 필드(side별)에서 사용자가 조정
        가능(self._leg_lockknee_scaleblend_factors[side]).

        활성화 토글 자체는 Plugin Setting "컨트롤러 설정"의
        "LockKnee/Elbow PV Scale 활성화" 전역(L/R 공용) 토글이
        켜져 있을 때만 실행된다(기본 Off)."""
        if not self._leg_lockknee_scaleblend_enabled:
            self._log(tr("Leg LockKnee/PV Scale Blend: 비활성화 상태라 건너뜀 ({p0})", p0=side))
            return

        lr = side.lower()
        ik_ctrl = f"{self._get_limb_bone_names('leg', side)[2]}_IK_CTRL"
        scaleblend_target = (
            f"{self._get_limb_guide_prefix('leg', side)}_PV_{lr}_IK_offset_"
            f"lockKnee_scaleBlend")
        if not cmds.objExists(ik_ctrl):
            self._log(tr("Leg LockKnee/PV Scale Blend: {p0}을 찾지 못해 건너뜀", p0=ik_ctrl))
            return
        if not cmds.objExists(scaleblend_target):
            self._log(
                tr("Leg LockKnee/PV Scale Blend: {p0}을 찾지 못해 건너뜀", p0=scaleblend_target)
            )
            return

        pv_scale_blend = cmds.shadingNode(
            "blendColors", asUtility=True,
            name=f"foot_{lr}_lockKnee_Pv_CTRL_scale_blend")
        self._created_nodes.append(pv_scale_blend)
        cmds.connectAttr(f"{ik_ctrl}.Lock_knee",
                         f"{pv_scale_blend}.blender", force=True)
        _factor = self._leg_lockknee_scaleblend_factors.get(side, 2.0)
        cmds.setAttr(f"{pv_scale_blend}.color1R", _factor)
        cmds.setAttr(f"{pv_scale_blend}.color1G", _factor)
        cmds.setAttr(f"{pv_scale_blend}.color1B", _factor)
        cmds.setAttr(f"{pv_scale_blend}.color2R", 1)
        cmds.setAttr(f"{pv_scale_blend}.color2G", 1)
        cmds.setAttr(f"{pv_scale_blend}.color2B", 1)
        cmds.connectAttr(f"{pv_scale_blend}.output",
                         f"{scaleblend_target}.scale", force=True)

        self._log(tr("빌드: Leg LockKnee PV Scale ({p0})", p0=side))

    def _build_leg_fkik_prtcon_and_scale(self, side: str) -> None:
        """FK PrtCon + IK PrtCon(Calf IK CTRL 분기 포함) + IKFK Scale
        Blend + Foot_Scale 전파. 원본 MEL 그대로(임의 순서 변경 없음).

        parentConstraint를 같은 타겟에 두 번(FK 먼저, IK 나중) 걸면
        Maya가 같은 constraint 노드에 타겟을 추가하는 방식이라,
        가중치 어트리뷰트가 "{driver짧은이름}W{인덱스}"로 자동
        생성된다 — FK가 W0, IK가 W1. 이 이름 규칙을 그대로 따른다.
        """
        lr = side.lower()
        ik_ctrl = f"{self._get_limb_bone_names('leg', side)[2]}_IK_CTRL"
        set_ctrl = f"{self._get_limb_guide_prefix('leg', side)}_{lr}_Set_CTRL"
        if not cmds.objExists(ik_ctrl) or not cmds.objExists(set_ctrl):
            self._log(tr("Leg FK/IK PrtCon: {p0}/{p1}을 찾지 못해 건너뜀", p0=ik_ctrl, p1=set_ctrl))
            return

        # thigh의 primary 축 문자(X/Y/Z) — FK CTRL scale 연결의
        # 하드코딩된 X 대신 동적으로 사용.
        _primary = getattr(self, f"_leg_thigh_axis_primary_{side}", None)
        _axis = _primary[-1] if _primary else "X"

        # Limb 관절별 독립 축 감지(토글) — calf는 자기 자신의 독립
        # 캐시를 쓴다(LockKnee/Stretch와 동일한 원칙).
        if getattr(self, "_leg_per_joint_axis_enabled", False):
            _calf_primary_pc = getattr(
                self, f"_leg_joint_axis_primary_{side}_calf", None)
            _calf_axis = _calf_primary_pc[-1] if _calf_primary_pc else _axis
        else:
            _calf_axis = _axis

        # 실제 감지된 뼈 이름 — CopyBone/실제 뼈 참조/FK_CTRL/root-mid
        # 자체 IK CTRL 전부 이 기준으로 동적화한다(foot의 IK/PV/Set
        # CTRL 자체는 guide_prefix 기반이라 여기서는 안 건드림.
        # ball/toe는 별도 뼈라 범위 밖).
        root_name, mid_name, end_name = self._get_limb_bone_names("leg", side)
        root_base, mid_base, end_base = self._get_limb_copybone_base_names("leg", side)

        _root_fk_ctrl = f"{root_name}_FK_CTRL"
        _mid_fk_ctrl = f"{mid_name}_FK_CTRL"
        _end_fk_ctrl = f"{end_name}_FK_CTRL"
        _root_cb_fk = f"{root_base}_CopyBone_FK_{lr}"
        _mid_cb_fk = f"{mid_base}_CopyBone_FK_{lr}"
        _end_cb_fk = f"{end_base}_CopyBone_FK_{lr}"
        _root_cb_ik = f"{root_base}_CopyBone_IK_{lr}"
        _mid_cb_ik = f"{mid_base}_CopyBone_IK_{lr}"
        _end_cb_ik = f"{end_base}_CopyBone_IK_{lr}"

        # ball 본 유무 — 없으면(thigh-calf-foot-toe) toe가 ball의
        # 역할(메인 체인과 Reverse Foot을 잇는 최종 연결점)을 넘겨
        # 받는다. ball 있을 땐 toe_offset_local이 ball_CTRL 하나만
        # 받는 단순 FK 타겟이지만, ball 없으면 toe_offset_local
        # 자체가 foot_FK_CTRL(W0)/toe__CopyBone_IK(W1) 둘 다 받는
        # 완전한 IKFK 블렌드 타겟으로 승격된다.
        _has_ball = cmds.objExists(f"ball_{lr}")
        # ball만 있는 구조(foot→ball)는 실제 toe 본도, toe 컨트롤도 없다
        # (toe는 카피본에서만 합성됨). 아래 toe 연결은 실제 toe가 있을 때만.
        _has_real_toe = cmds.objExists(f"toe_{lr}")
        _leaf_offset_local = (f"ball_{lr}_offset_local" if _has_ball
                              else f"toe_{lr}_offset_local")

        # =================================
        # FK PrtCon 구간
        # =================================
        reverse_node = cmds.shadingNode(
            "reverse", asUtility=True, name=f"{self._get_limb_bone_names('leg', side)[2]}_reverse")
        self._created_nodes.append(reverse_node)
        cmds.connectAttr(f"{set_ctrl}.IKFK", f"{reverse_node}.inputX", force=True)

        # FK CTRL scale{axis} --> CopyBone scale{axis} — thigh의
        # primary 축(예: +X면 X)에 해당하는 채널로 연결. calf는
        # 자기 자신의 독립 축(_calf_axis)을 쓴다.
        cmds.connectAttr(f"{_root_fk_ctrl}.scale{_axis}",
                         f"{_root_cb_fk}.scale{_axis}", force=True)
        cmds.connectAttr(f"{_mid_fk_ctrl}.scale{_calf_axis}",
                         f"{_mid_cb_fk}.scale{_calf_axis}", force=True)
        cmds.connectAttr(f"{_end_fk_ctrl}.scale",
                         f"{_end_cb_fk}.scale", force=True)

        # CTRL --> CTRL
        # "Pelvis_CTRL" 하드코딩은 Master-root/COG 계보 스켈레톤에서
        # 그 이름 자체가 없어 조용히 스킵되는 버그였다 —
        # _resolve_leg_parent_driver()로 교체(IK PrtCon과 동일).
        _fk_leg_parent_driver = self._resolve_leg_parent_driver()
        if _fk_leg_parent_driver and cmds.objExists(_fk_leg_parent_driver):
            _c = cmds.parentConstraint(_fk_leg_parent_driver, f"{root_name}_FK_offset_local",
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)
        else:
            self._log(
                tr("Leg FK PrtCon: {p0}을 찾지 못해 {p1}_FK_offset_local 부모 연결 건너뜀", p0=_fk_leg_parent_driver, p1=root_name)
            )
        _c = cmds.parentConstraint(_root_fk_ctrl, f"{mid_name}_FK_offset_local",
                                   maintainOffset=True)[0]
        self._created_nodes.append(_c)
        _c = cmds.parentConstraint(_mid_fk_ctrl, f"{end_name}_FK_offset_local",
                                   maintainOffset=True)[0]
        self._created_nodes.append(_c)
        if _has_ball:
            _c = cmds.parentConstraint(_end_fk_ctrl, f"ball_{lr}_offset_local",
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)
            if _has_real_toe:
                _c = cmds.parentConstraint(f"ball_{lr}_CTRL", f"toe_{lr}_offset_local",
                                           maintainOffset=True)[0]
                self._created_nodes.append(_c)
        else:
            # ball 없음 — foot_FK_CTRL이 toe_offset_local에 바로
            # 연결(ball_CTRL 중간 단계 없음).
            _c = cmds.parentConstraint(_end_fk_ctrl, f"toe_{lr}_offset_local",
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)

        # CTRL --> CopyBoneFK
        _c = cmds.parentConstraint(_root_fk_ctrl, _root_cb_fk,
                                   maintainOffset=True)[0]
        self._created_nodes.append(_c)
        _c = cmds.parentConstraint(_mid_fk_ctrl, _mid_cb_fk,
                                   maintainOffset=True)[0]
        self._created_nodes.append(_c)
        _c = cmds.parentConstraint(_end_fk_ctrl, _end_cb_fk,
                                   maintainOffset=True)[0]
        self._created_nodes.append(_c)
        if _has_ball:
            _c = cmds.pointConstraint(f"ball_{lr}_CTRL", f"ball_{lr}",
                                      maintainOffset=True)[0]
            self._created_nodes.append(_c)
            _c = cmds.orientConstraint(f"ball_{lr}_CTRL", f"ball_{lr}",
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)
        if _has_real_toe:
            _c = cmds.pointConstraint(f"toe_{lr}_CTRL", f"toe_{lr}",
                                      maintainOffset=True)[0]
            self._created_nodes.append(_c)
            _c = cmds.orientConstraint(f"toe_{lr}_CTRL", f"toe_{lr}",
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)

        # =================================
        # Prt_loc 완충 구조 — thigh/calf/foot(실제 바인드 스킨 뼈)에
        # FK/IK 다중 타겟 블렌딩+maintainOffset을 직접 계산했더니,
        # orientConstraint offset이 쓰레기값(180도 근처 등)으로
        # 튀는 문제가 있었다. 원인은 실제 뼈가 jointOrient를 가진
        # 컨텍스트인 반면 CopyBone은 Leg_CopyBone_GRP라는 별개의
        # 깨끗한 컨텍스트에 있다는 데서 비롯된 것으로 보인다.
        #
        # 해결책 — FK/IK 다중 타겟 블렌딩 자체를 CopyBone과 동일한
        # 깨끗한 컨텍스트(Leg_CopyBone_GRP 밑의 로케이터, Prt_loc)
        # 에서 먼저 끝내고, 그 결과(이미 블렌딩된 단일 값)만 단순한
        # 단일 소스 point+orient(maintainOffset)로 실제 뼈에 전달한다
        # (직접 설계). 다중 타겟 블렌딩과 jointOrient
        # 컨텍스트 전환이라는 두 문제를 한 번에 계산하지 않고,
        # 단계를 분리하는 게 핵심이다.
        # =================================
        _prt_loc_root = f"{root_name}_Prt_loc"
        _prt_loc_mid = f"{mid_name}_Prt_loc"
        _prt_loc_end = f"{end_name}_Prt_loc"
        _leg_copybone_grp = "Leg_CopyBone_GRP"

        # Twist 본이 없는 스켈레톤(Mixamo 등)인지 — 아래 루프에서
        # mid(calf) Prt_loc에 AutoRotate 널을 끼워넣을지 결정하는 데
        # 필요해서, 원래 이 함수 뒤쪽에 있던 계산을 여기로 끌어올렸다
        # (Arm의 _build_arm_fkik_prtcon과 완전히 동일한 원칙).
        _thigh_twists_chk = self._leg_twist_bones.get(side, {}).get("thigh", [])
        _calf_twists_chk = self._leg_twist_bones.get(side, {}).get("calf", [])
        _no_twist = not (_thigh_twists_chk or _calf_twists_chk)
        # mid(calf)의 AutoRotate 널을 루프 밖(아래 Prt_loc→Bone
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
            # (_Prt_loc_local)이 대신 떠안는다 — 로케이터에 직접
            # matchTransform을 하면 thigh_l 등이 Stretch로 비균등
            # 스케일을 갖고 있을 때 그 스케일을 로케이터 자신이 그대로
            # 물려받아서, 그 위에 걸리는 FK/IK 다중 타겟 블렌딩에서
            # 오늘 해결했던 것과 같은 스케일→쉐어 오염이 재발할 수
            # 있었다(직접 설계, MEL 스크립트 그대로 반영).
            _loc_local_grp = cmds.group(empty=True, name=f"{_loc_name}_local")
            self._created_nodes.append(_loc_local_grp)
            if cmds.objExists(_leg_copybone_grp):
                cmds.parent(_loc_local_grp, _leg_copybone_grp)
            cmds.parent(_loc, _loc_local_grp)

            # Twist 본이 없는 경우, mid(calf) Prt_loc의 자식으로
            # AutoRotate 널을 하나 만든다(Arm의 forearm과 완전히
            # 동일한 원칙 — _local/Prt_loc 사이 래퍼가 아니라 Prt_loc
            # 자신의 셰이프/parentConstraint와 형제인 자식으로 변경.
            # 실제 연결 로직은 별도로 반영 예정).
            _autorot_null = None
            # 트위스트 구조에선 종아리에 실제 스킨 웨이트가 있을 때만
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
            # 확실히 identity로 고정한다(MEL
            # 스크립트 그대로 반영).
            cmds.select(_loc)
            cmds.makeIdentity(_loc, apply=True, translate=True,
                              rotate=True, scale=True,
                              normal=False, preserveNormals=False)
            cmds.select(clear=True)

        # CopyBoneFK --> Prt_loc (FK가 첫 타겟, W0) — Prt_loc은
        # jointOrient가 없는 순수 로케이터라 point+orient로 나눌
        # 이유가 없다(원래 shear 문제의 원인이었던 "jointOrient
        # 컨텍스트"가 여기엔 없음). 단일 parentConstraint로 충분.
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

        # Connect — FK 가중치(W0)
        cmds.connectAttr(
            f"{reverse_node}.outputX",
            f"{_prt_loc_root}_parentConstraint1.{root_base}_CopyBone_FK_{lr}W0", force=True)
        cmds.connectAttr(
            f"{reverse_node}.outputX",
            f"{_prt_loc_mid}_parentConstraint1."
            f"{self._pc_weight_alias(f'{_prt_loc_mid}_parentConstraint1', _mid_fk_src)}",
            force=True)
        cmds.connectAttr(
            f"{reverse_node}.outputX",
            f"{_prt_loc_end}_parentConstraint1."
            f"{self._pc_weight_alias(f'{_prt_loc_end}_parentConstraint1', _end_fk_src)}",
            force=True)
        cmds.connectAttr(
            f"{reverse_node}.outputX",
            f"{_leaf_offset_local}_parentConstraint1.{end_name}_FK_CTRLW0",
            force=True)
        cmds.setAttr(f"{set_ctrl}.IKFK", 1)

        # =================================
        # IK PrtCon 구간
        # =================================
        cmds.connectAttr(f"{ik_ctrl}.scale", f"{_end_cb_ik}.scale",
                         force=True)

        # Thigh IK CTRL이 켜져 있으면 root의 자체 IK CTRL로, 꺼져
        # 있으면 Spine 부모 드라이버(COG 또는 Pelvis — 계층 네이밍
        # 방식에 따라 실제 이름이 다름)를 대신 드라이버로 써서
        # thigh__CopyBone_IK 방향을 잡는다.
        _leg_parent_driver = self._resolve_leg_parent_driver()
        _root_ik_ctrl = f"{root_name}_IK_CTRL"
        _thigh_ik_driver = (
            _root_ik_ctrl if self._thigh_ik_ctrl_enabled else _leg_parent_driver
        )
        if _thigh_ik_driver and cmds.objExists(_thigh_ik_driver):
            _c = cmds.parentConstraint(_thigh_ik_driver, _root_cb_ik,
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)
        else:
            self._log(
                tr("Leg FK/IK PrtCon: {p0}을 찾지 못해 {p1} 드라이버 연결 건너뜀", p0=_thigh_ik_driver, p1=_root_cb_ik)
            )
        if (_leg_parent_driver and cmds.objExists(_leg_parent_driver)
                and cmds.objExists(f"{root_name}_IK_offset_local")):
            _c = cmds.parentConstraint(_leg_parent_driver, f"{root_name}_IK_offset_local",
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)
        else:
            self._log(
                tr("Leg FK/IK PrtCon: {p0}을 찾지 못해 {p1}_IK_offset_local 부모 연결 건너뜀", p0=_leg_parent_driver, p1=root_name)
            )
        if _has_ball:
            _c = cmds.parentConstraint(f"ball__CopyBone_IK_{lr}", f"ball_{lr}_offset_local",
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)
        else:
            # ball 없음 — toe_offset_local의 IK쪽 타겟(W1)은
            # toe__CopyBone_IK 직결이다.
            _c = cmds.parentConstraint(f"toe__CopyBone_IK_{lr}", f"toe_{lr}_offset_local",
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)

        # CopyBoneIK --> Prt_loc (thigh). Twist 본이 없는 스켈레톤
        # (Mixamo 등)에서 Calf IK CTRL이 켜져 있으면, thigh__CopyBone_
        # IK를 직접 쓰지 않고 Sub_noTwist_1_thigh__CopyBone_IK를
        # 대신 경유한다(제공된 MEL 스크립트 반영 — Twist
        # 유무에 따라 세부 관리 방식이 달라져야 한다는 원칙).
        # _no_twist/_thigh_twists_chk/_calf_twists_chk는 위 Prt_loc
        # 루프 앞으로 이미 옮겨서 계산해뒀다(AutoRotate 널 삽입 여부
        # 판단에 필요해서).

        if _no_twist and self._calf_ik_ctrl_enabled:
            _thigh_ik_source = f"Sub_noTwist_1_{root_base}_CopyBone_IK_{lr}"
        else:
            _thigh_ik_source = _root_cb_ik

        if cmds.objExists(_thigh_ik_source):
            _c = cmds.parentConstraint(_thigh_ik_source, _prt_loc_root,
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)
        else:
            self._log(
                tr("Leg FK/IK PrtCon: {p0}을 찾지 못해 {p1} 드라이버 연결 건너뜀", p0=_thigh_ik_source, p1=_prt_loc_root)
            )

        # calf IK 생성 -3 분기 — Sub_1/Sub_2 둘 다 twist 연결 일단
        # 비활성화(원본에서 두 줄 다 주석 처리됨).
        _autorot_local = f"foot_{lr}_autoRot_mul_local"
        if cmds.objExists(_autorot_local):
            pass
            # Sub_1_foot_ikHandle.twist 연결은 취소:
            # connectAttr -f foot_l_autoRot_mul_local.outputX Sub_1_foot_l_ikHandle.twist;
            # Sub_2_foot_ikHandle.twist 연결도 일단 비활:
            # connectAttr -f foot_l_autoRot_mul_local.outputX Sub_2_foot_l_ikHandle.twist;

        _mid_ik_ctrl = f"{mid_name}_IK_CTRL"
        if self._calf_ik_ctrl_enabled:
            # Calf IK CTRL 있음 — mid의 자체 IK CTRL이 mid_name(실제
            # 뼈)의 IK_offset_local은 그대로 받지만, Prt_loc의 IK
            # 소스는 Twist 유무로 갈린다: Twist 있으면 calf_IK_CTRL
            # 직결, Twist 없으면 Sub_noTwist_2_calf__CopyBone_IK로
            # 완전히 대체한다(제공된 MEL 스크립트 반영 —
            # 원본에도 Twist 있는 분기의 calf_IK_CTRL 직결 줄이
            # 주석 처리돼 있고 Sub_noTwist_2로 교체됨).
            _c = cmds.parentConstraint(_mid_cb_ik,
                                       f"{mid_name}_IK_offset_local",
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)
            _c = cmds.parentConstraint(_end_cb_ik, _prt_loc_end,
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)

            if _no_twist:
                _calf_prt_source = f"Sub_noTwist_2_{mid_base}_CopyBone_IK_{lr}"
            else:
                _calf_prt_source = _mid_ik_ctrl

            if cmds.objExists(_calf_prt_source):
                _c = cmds.parentConstraint(_calf_prt_source, _prt_loc_mid,
                                           maintainOffset=True)[0]
                self._created_nodes.append(_c)
            else:
                self._log(
                    tr("Leg FK/IK PrtCon: {p0}을 찾지 못해 {p1} 드라이버 연결 건너뜀", p0=_calf_prt_source, p1=_prt_loc_mid)
                )

            # Connect — IK 가중치(W1). calf만 CopyBone이 아니라
            # calf_IK_CTRL(또는 Sub_noTwist_2) 자신이 드라이버라
            # 어트리뷰트 이름이 다르다.
            cmds.connectAttr(
                f"{set_ctrl}.IKFK",
                f"{_prt_loc_root}_parentConstraint1.{_thigh_ik_source.split('|')[-1]}W1",
                force=True)
            cmds.connectAttr(
                f"{set_ctrl}.IKFK",
                f"{_prt_loc_mid}_parentConstraint1.{_calf_prt_source}W1", force=True)
            cmds.connectAttr(
                f"{set_ctrl}.IKFK",
                f"{_prt_loc_end}_parentConstraint1.{_end_cb_ik.split('|')[-1]}W1",
                force=True)
        else:
            # Calf IK CTRL 없음 — "기존 방식"(원본 스크립트 주석 처리된
            # 경로): calf__CopyBone_IK가 Prt_loc에 직접 연결(thigh/
            # foot과 완전히 동일한 패턴).
            _c = cmds.parentConstraint(_mid_cb_ik, _prt_loc_mid,
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)
            _c = cmds.parentConstraint(_end_cb_ik, _prt_loc_end,
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)

            cmds.connectAttr(
                f"{set_ctrl}.IKFK",
                f"{_prt_loc_root}_parentConstraint1.{_root_cb_ik.split('|')[-1]}W1",
                force=True)
            cmds.connectAttr(
                f"{set_ctrl}.IKFK",
                f"{_prt_loc_mid}_parentConstraint1.{_mid_cb_ik.split('|')[-1]}W1",
                force=True)
            cmds.connectAttr(
                f"{set_ctrl}.IKFK",
                f"{_prt_loc_end}_parentConstraint1.{_end_cb_ik.split('|')[-1]}W1",
                force=True)

        # 회전 블렌드가 확정된 시점 — Prt_loc 셋의 parentConstraint1
        # 전부 interpType=2(Shortest)로 설정.
        for _loc_name in (_prt_loc_root, _prt_loc_mid, _prt_loc_end):
            if cmds.objExists(f"{_loc_name}_parentConstraint1"):
                cmds.setAttr(f"{_loc_name}_parentConstraint1.interpType", 2)

        _leaf_ik_cb = f"ball__CopyBone_IK_{lr}" if _has_ball else f"toe__CopyBone_IK_{lr}"
        cmds.connectAttr(
            f"{set_ctrl}.IKFK",
            f"{_leaf_offset_local}_parentConstraint1.{_leaf_ik_cb}W1",
            force=True)
        cmds.setAttr(f"{_leaf_offset_local}_parentConstraint1.interpType", 2)

        # =================================
        # Prt_loc --> Bone (최종) — 단순 단일 소스 point+orient.
        # Prt_loc이 이미 FK/IK 블렌딩이 끝난 결과값이므로, 여기서는
        # 다중 타겟도, 가중치 연결도 필요 없다. Twist 본이 없는 경우,
        # mid(calf)만 Prt_loc 대신 그 자식인 AutoRotate 널을 소스로
        # 쓴다(Arm의 forearm과 완전히 동일한 원칙).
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
                    # 허벅지도 종아리 Prt_loc(무릎)를 조준(팔의 위팔과 같은 이유: calf IK 컨트롤로 무릎을 옮기면
                    # 메인 IK 체인의 원래 무릎을 봐서 22.6도 어긋났다).
                    _aim_target = _prt_loc_mid
                elif _loc_name == _prt_loc_mid:
                    _aim_target = _prt_loc_end
                elif _loc_name == _prt_loc_end:
                    # 발 다음 본: ball이 있으면 ball_CTRL, 없고 실제
                    # toe가 있으면 toe_CTRL(Mixamo).
                    # 바인드 ball/toe는 이 컨트롤을 따라가고, 컨트롤은
                    # 바인드 뼈와 무관해서 순환이 없다.
                    _aim_target = (f"ball_{lr}_CTRL" if _has_ball
                                   else f"toe_{lr}_CTRL" if _has_real_toe
                                   else None)
                if _aim_target and cmds.objExists(_aim_target):
                    _rot_source = self._make_prt_aim(_con_source, _aim_target)
                _c = cmds.orientConstraint(_rot_source, _target_bone,
                                           maintainOffset=True)[0]
                self._created_nodes.append(_c)
                _oc_name = f"{_target_bone}_orientConstraint1"
                if cmds.objExists(_oc_name):
                    cmds.setAttr(f"{_oc_name}.interpType", 2)

        # =================================
        # IKFK scaleblend 구간
        # =================================
        thigh_scale_blend = cmds.shadingNode(
            "blendColors", asUtility=True, name=f"{root_name}_IKFK_scale_blend")
        self._created_nodes.append(thigh_scale_blend)
        calf_scale_blend = cmds.shadingNode(
            "blendColors", asUtility=True, name=f"{mid_name}_IKFK_scale_blend")
        self._created_nodes.append(calf_scale_blend)
        foot_scale_blend = cmds.shadingNode(
            "blendColors", asUtility=True, name=f"{end_name}_IKFK_scale_blend")
        self._created_nodes.append(foot_scale_blend)

        cmds.connectAttr(f"{set_ctrl}.IKFK", f"{thigh_scale_blend}.blender", force=True)
        cmds.connectAttr(f"{set_ctrl}.IKFK", f"{calf_scale_blend}.blender", force=True)
        cmds.connectAttr(f"{set_ctrl}.IKFK", f"{foot_scale_blend}.blender", force=True)

        # Twist 없음+Calf IK CTRL 켜짐이면, IK측 스케일 소스를
        # thigh__CopyBone_IK/calf__CopyBone_IK 자신이 아니라 Sub_
        # noTwist_1/2 체인(Leg Stretch 단계에서 이미 Upper/Lower
        # 비율이 scaleY로 먹여진 상태)으로 대체한다(제공된 MEL 스크립트 반영).
        if _no_twist and self._calf_ik_ctrl_enabled:
            _thigh_scale_src = f"Sub_noTwist_1_{root_base}_CopyBone_IK_{lr}"
            _calf_scale_src = f"Sub_noTwist_2_{mid_base}_CopyBone_IK_{lr}"
        else:
            _thigh_scale_src = _root_cb_ik
            _calf_scale_src = _mid_cb_ik

        if cmds.objExists(_thigh_scale_src):
            cmds.connectAttr(f"{_thigh_scale_src}.scale",
                             f"{thigh_scale_blend}.color1", force=True)
        else:
            self._log(
                tr("Leg IKFK Scale Blend: {p0}을 찾지 못해 {p1}.color1 연결 건너뜀", p0=_thigh_scale_src, p1=thigh_scale_blend)
            )
        cmds.connectAttr(f"{_root_cb_fk}.scale",
                         f"{thigh_scale_blend}.color2", force=True)
        if cmds.objExists(_calf_scale_src):
            cmds.connectAttr(f"{_calf_scale_src}.scale",
                             f"{calf_scale_blend}.color1", force=True)
        else:
            self._log(
                tr("Leg IKFK Scale Blend: {p0}을 찾지 못해 {p1}.color1 연결 건너뜀", p0=_calf_scale_src, p1=calf_scale_blend)
            )
        cmds.connectAttr(f"{_mid_cb_fk}.scale",
                         f"{calf_scale_blend}.color2", force=True)
        cmds.connectAttr(f"{_end_cb_ik}.scale",
                         f"{foot_scale_blend}.color1", force=True)
        cmds.connectAttr(f"{_end_cb_fk}.scale",
                         f"{foot_scale_blend}.color2", force=True)

        cmds.connectAttr(f"{thigh_scale_blend}.output", f"{root_name}.scale", force=True)
        cmds.connectAttr(f"{calf_scale_blend}.output", f"{mid_name}.scale", force=True)
        cmds.connectAttr(f"{foot_scale_blend}.output", f"{end_name}.scale", force=True)

        # =============================================
        # foot_scale 처리 구간
        # =============================================
        for axis in ("X", "Y", "Z"):
            cmds.connectAttr(f"{set_ctrl}.Foot_Scale",
                             f"{set_ctrl}.scale{axis}", force=True)
        for axis in ("X", "Y", "Z"):
            cmds.connectAttr(f"{set_ctrl}.Foot_Scale",
                             f"{_end_fk_ctrl}.scale{axis}", force=True)
        for axis in ("X", "Y", "Z"):
            cmds.connectAttr(f"{set_ctrl}.Foot_Scale",
                             f"{ik_ctrl}.scale{axis}", force=True)
        # ball 관련 Foot_Scale 전파 — ball 본이 없으면 해당 없음
        # (정확한 no-ball 설계는 별도 스크립트 확인 후 반영 예정,
        # 지금은 존재 체크로 크래시만 방지).
        if _has_ball and cmds.objExists(f"ball_{lr}_offset_local"):
            for axis in ("X", "Y", "Z"):
                cmds.connectAttr(f"{set_ctrl}.Foot_Scale",
                                 f"ball_{lr}_offset_local.scale{axis}", force=True)
        if _has_real_toe:
            for axis in ("X", "Y", "Z"):
                cmds.connectAttr(f"{set_ctrl}.Foot_Scale",
                                 f"toe_{lr}_offset_local.scale{axis}", force=True)

            toe_scale_mul = cmds.shadingNode(
                "multiplyDivide", asUtility=True, name=f"foot_toe_{lr}_scale_mul")
            self._created_nodes.append(toe_scale_mul)
            cmds.connectAttr(f"toe_{lr}_CTRL.scale", f"{toe_scale_mul}.input1", force=True)
            for axis in ("X", "Y", "Z"):
                cmds.connectAttr(f"{set_ctrl}.Foot_Scale",
                                 f"{toe_scale_mul}.input2{axis}", force=True)
            cmds.connectAttr(f"{toe_scale_mul}.output", f"toe_{lr}.scale", force=True)

        if _has_ball and cmds.objExists(f"ball_{lr}_CTRL") and cmds.objExists(f"ball_{lr}"):
            ball_scale_mul = cmds.shadingNode(
                "multiplyDivide", asUtility=True, name=f"foot_ball_{lr}_scale_mul")
            self._created_nodes.append(ball_scale_mul)
            cmds.connectAttr(f"ball_{lr}_CTRL.scale", f"{ball_scale_mul}.input1", force=True)
            for axis in ("X", "Y", "Z"):
                cmds.connectAttr(f"{set_ctrl}.Foot_Scale",
                                 f"{ball_scale_mul}.input2{axis}", force=True)
            cmds.connectAttr(f"{ball_scale_mul}.output", f"ball_{lr}.scale", force=True)

        if _has_ball:
            for axis in ("X", "Y", "Z"):
                if cmds.objExists(f"ball__CopyBone_IK_{lr}"):
                    cmds.connectAttr(f"{set_ctrl}.Foot_Scale",
                                     f"ball__CopyBone_IK_{lr}.scale{axis}", force=True)
                if cmds.objExists(f"ball__CopyBone_FK_{lr}"):
                    cmds.connectAttr(f"{set_ctrl}.Foot_Scale",
                                     f"ball__CopyBone_FK_{lr}.scale{axis}", force=True)
        for axis in ("X", "Y", "Z"):
            if cmds.objExists(f"toe__CopyBone_IK_{lr}"):
                cmds.connectAttr(f"{set_ctrl}.Foot_Scale",
                                 f"toe__CopyBone_IK_{lr}.scale{axis}", force=True)
            if cmds.objExists(f"toe__CopyBone_FK_{lr}"):
                cmds.connectAttr(f"{set_ctrl}.Foot_Scale",
                                 f"toe__CopyBone_FK_{lr}.scale{axis}", force=True)

        self._log(tr("빌드: Leg FK/IK PrtCon + IKFK Scale Blend + Foot_Scale 전파 ({p0})", p0=side))

        # Twist 본이 없는 구조(Mixamo 등)에서만, foot의 FK 회전에서
        # 스윙-트위스트 분해로 롤 성분을 뽑아 calf의 Prt_loc_
        # AutoRotate에 연결한다 — Arm과 달리 FK_CTRL만 건다(알려준 구조 차이, MEL 스크립트 그대로 반영).
        # (예전: 아래 마디 롤이 위 마디로 새지 않게 Sub_1 핸들을 롤 뺀 조준 널로 다시 걸던 곳 —
        #  Sub_1 핸들이 없어져(builder/twist_roll.py) 필요 없음)
        if _no_twist and _mid_autorot_null:
            self._build_limb_autorotate_forroll(
                "Leg", side, end_name, _mid_autorot_null, _calf_axis,
                _leg_copybone_grp, blend_ikfk=False, roll_weight=1)
            self._attach_forearm_roll_ratio(side, mid_name, _mid_autorot_null,
                                            _calf_axis, default=1.0, kind="leg")

    def _build_leg_twist_stretch(self, side: str):
        """Leg twist용 stretch 간단 계산 — thigh/calf/foot 실제 뼈
        기준의 orient/current 거리로 twistUpper/twistLower 비율을
        계산한다. Calf IK CTRL 존재 여부와 완전히 무관하게 항상
        독립적으로 만들어진다(twist는 애초에 실제 뼈의 길이 변화만
        재면 되는 거라, Calf IK 켜짐/꺼짐에 따라 다른 노드를 참조할
        필요가 없었다). 반환값: (upper_ratio_node, lower_ratio_node)."""
        lr = side.lower()
        _stretch_offset_grp = f"Leg_{lr}_IK_Stretch_loc_offset"

        # 실제 감지된 뼈 이름 — 노드 이름(설명용, "thigh" 등)은
        # 그대로 두되, 실제 뼈 참조(matchTransform/parentConstraint
        # 타겟)만 동적으로 바꾼다.
        root_name, mid_name, end_name = self._get_limb_bone_names("leg", side)
        _real_bone_map = {"thigh": root_name, "calf": mid_name, "foot": end_name}

        locs = {}
        for n in ("thigh", "calf", "foot"):
            for kind in ("orient", "current"):
                loc = cmds.spaceLocator(
                    name=f"Leg_IK_{lr}_forTwist_{n}_{kind}_loc")[0]
                self._created_nodes.append(loc)
                if cmds.objExists(_real_bone_map[n]):
                    cmds.matchTransform(loc, _real_bone_map[n])
                if cmds.objExists(_stretch_offset_grp):
                    cmds.parent(loc, _stretch_offset_grp)
                locs[(n, kind)] = loc

        for n in ("thigh", "calf", "foot"):
            if cmds.objExists(_real_bone_map[n]):
                _c = cmds.parentConstraint(_real_bone_map[n], locs[(n, "current")],
                                           maintainOffset=True)[0]
                self._created_nodes.append(_c)

        def _make_ratio(pair_name, a, b):
            dist_o = cmds.shadingNode(
                "distanceBetween", asUtility=True,
                name=f"Leg_{lr}_IK_Stretch_twist{pair_name}_distance_orient")
            self._created_nodes.append(dist_o)
            cmds.connectAttr(f"{locs[(a, 'orient')]}.worldMatrix[0]",
                             f"{dist_o}.inMatrix1", force=True)
            cmds.connectAttr(f"{locs[(b, 'orient')]}.worldMatrix[0]",
                             f"{dist_o}.inMatrix2", force=True)

            dist_c = cmds.shadingNode(
                "distanceBetween", asUtility=True,
                name=f"Leg_{lr}_IK_Stretch_twist{pair_name}_distance_current")
            self._created_nodes.append(dist_c)
            cmds.connectAttr(f"{locs[(a, 'current')]}.worldMatrix[0]",
                             f"{dist_c}.inMatrix1", force=True)
            cmds.connectAttr(f"{locs[(b, 'current')]}.worldMatrix[0]",
                             f"{dist_c}.inMatrix2", force=True)

            ratio = cmds.shadingNode(
                "multiplyDivide", asUtility=True,
                name=f"Leg_{lr}_IK_Stretch_twist{pair_name}_ratio")
            self._created_nodes.append(ratio)
            cmds.setAttr(f"{ratio}.operation", 2)
            cmds.connectAttr(f"{dist_c}.distance", f"{ratio}.input1X", force=True)
            cmds.connectAttr(f"{dist_o}.distance", f"{ratio}.input2X", force=True)
            return ratio

        upper_ratio = _make_ratio("Upper", "thigh", "calf")
        lower_ratio = _make_ratio("Lower", "calf", "foot")
        return upper_ratio, lower_ratio

    def _build_leg_twist(self, side: str) -> None:
        """Twist 시스템 — 스케일 블렌드(IK/FK), 위치/회전 IKFK 블렌드
        (Sub_1/Sub_2 기준), FK Roll 쿼터니언. 원본은 thigh_1/thigh_2/
        calf_1/calf_2 4개로 하드코딩되어 있으나, 여기서는 감지된
        N개 트위스트 본에 동적으로 일반화한다.

        FK Roll 비율 곱셈은 원본처럼 본마다 mul/mul_OnOff/mul_IKFK를
        전부 복제하지 않고, OnOff/IKFK 계산은 공용으로 한 번만 하고
        맨 마지막에 각 본의 고유 비율만 곱해서 분배 — 수학적으로
        결과는 동일하면서 노드 수를 줄인다.

        축(scale{axis}/rotate{axis})은 thigh의 primary 축을 그대로
        따른다 — 원본 주석 "thigh 축의 주벡터 값을 중심으로 스케일값
        판단", "업벡터 X면 Rx로 값 대입"과 동일한 원칙.
        """
        lr = side.lower()
        ik_ctrl = f"{self._get_limb_bone_names('leg', side)[2]}_IK_CTRL"
        set_ctrl = f"{self._get_limb_guide_prefix('leg', side)}_{lr}_Set_CTRL"
        reverse_node = f"{self._get_limb_bone_names('leg', side)[2]}_reverse"
        if not (cmds.objExists(ik_ctrl) and cmds.objExists(set_ctrl)
                and cmds.objExists(reverse_node)):
            self._log(
                tr("Leg Twist: {p0}/{p1}/{p2} 중 하나를 찾지 못해 건너뜀", p0=ik_ctrl, p1=set_ctrl, p2=reverse_node)
            )
            return

        _thigh_twists = self._leg_twist_bones.get(side, {}).get("thigh", [])
        _calf_twists = self._leg_twist_bones.get(side, {}).get("calf", [])
        if not _thigh_twists and not _calf_twists:
            self._log(tr("Leg Twist: 감지된 트위스트 본이 없어 건너뜀 ({p0})", p0=side))
            return

        _primary = getattr(self, f"_leg_thigh_axis_primary_{side}", None)
        _axis = _primary[-1] if _primary else "X"

        # Limb 관절별 독립 축 감지(토글) — calf_twist는 calf 자신의
        # 독립 캐시를 쓴다(LockKnee/Squash와 동일한 원칙).
        if getattr(self, "_leg_per_joint_axis_enabled", False):
            _calf_primary_tw = getattr(
                self, f"_leg_joint_axis_primary_{side}_calf", None)
            _calf_axis = _calf_primary_tw[-1] if _calf_primary_tw else _axis
            # foot 자신의 독립 축 — C)단계 FK Roll(쿼터니언 자동
            # 롤 계산)이 foot_FK_CTRL.rotate를 다루는데, foot이
            # thigh/calf_twist와 다른 축일 수 있다(실제로 지적된 문제 — "foot이 Rx인데 twist가 따라가는 축은
            # Ry일 수 있음").
            _foot_primary_tw = getattr(
                self, f"_leg_joint_axis_primary_{side}_foot", None)
            _foot_axis = _foot_primary_tw[-1] if _foot_primary_tw else _axis
        else:
            _calf_axis = _axis
            _foot_axis = _axis

        # 실제 감지된 뼈 이름 — FK_CTRL/CopyBone/실제 뼈 참조 전부
        # 이 기준으로 동적화한다(foot의 IK/PV/Set CTRL 자체는
        # guide_prefix 기반이라 여기서는 안 건드림).
        root_name, mid_name, end_name = self._get_limb_bone_names("leg", side)
        root_base, mid_base, _end_base = self._get_limb_copybone_base_names("leg", side)

        # =============================================
        # A) thigh/calf 트위스트 본 스케일 — ratio→mul 직결 구조.
        # =============================================
        # 예전엔 Lock_knee 게이팅(ik_blend)+IKFK 블렌드(fk_blend)
        # 2단계 레이어를 거쳐 트위스트 본과 offset_prtLocal 양쪽에
        # 흘려보냈는데, 이 레이어 자체가 불필요한 구조였다(twist는 실제 뼈 길이 변화만 재면 되는 거라
        # Lock_knee/IKFK 게이팅이 의미가 없었음). 이제 twist stretch
        # 비율(_twist_upper_ratio/_twist_lower_ratio)을 각 본의 mul
        # 노드에 직결하고, 그 mul의 출력을 offset_prtLocal에도 그대로
        # 재사용한다(중간 블렌드 노드 없음).
        _twist_upper_ratio, _twist_lower_ratio = self._build_leg_twist_stretch(side)

        # Limb Squash(2단계) — Arm의 Twist Squash와 완전히 동일한
        # 원리. twist stretch 비율을 -1제곱해서 Squash 값을 만들고,
        # Squash 1단계(_build_leg_stretch_softness_lockknee)에서
        # 이미 만든 Volume Offset 델타(_bc_IKFK)를 재사용해 더한 뒤,
        # 각 트위스트 본의 mul 나머지 두 축(원래 1로 고정되던 자리)
        # 에 연결한다.
        squash_targets = {}
        if getattr(self, "_squash_enabled", False):
            for _label, _ratio_node in (("thigh", _twist_upper_ratio),
                                         ("calf", _twist_lower_ratio)):
                _sq_ratio = cmds.shadingNode(
                    "multiplyDivide", asUtility=True,
                    name=f"Leg_{lr}_IK_Squash_twist{_label}_ratio")
                self._created_nodes.append(_sq_ratio)
                cmds.setAttr(f"{_sq_ratio}.operation", 3)
                cmds.setAttr(f"{_sq_ratio}.input2X", -1)
                cmds.connectAttr(f"{_ratio_node}.outputX",
                                 f"{_sq_ratio}.input1X", force=True)

                _sq_onoff = cmds.shadingNode(
                    "blendColors", asUtility=True,
                    name=f"Leg_{lr}_IK_Squash_twist{_label}_OnOff")
                self._created_nodes.append(_sq_onoff)
                cmds.setAttr(f"{_sq_onoff}.color2R", 1)
                cmds.setAttr(f"{_sq_onoff}.color2G", 1)
                cmds.setAttr(f"{_sq_onoff}.color2B", 1)
                cmds.connectAttr(f"{_sq_ratio}.outputX",
                                 f"{_sq_onoff}.color1R", force=True)
                if cmds.objExists(f"{set_ctrl}.Squash"):
                    cmds.connectAttr(f"{set_ctrl}.Squash",
                                     f"{_sq_onoff}.blender", force=True)

                _bc_ikfk_name = f"foot_{lr}_{_label}_VolumeOffset_bc_IKFK"
                _combine_pm = cmds.shadingNode(
                    "plusMinusAverage", asUtility=True,
                    name=f"Leg_{lr}_IK_Squash_twist{_label}_combine_pm")
                self._created_nodes.append(_combine_pm)
                cmds.connectAttr(f"{_sq_onoff}.outputR",
                                 f"{_combine_pm}.input1D[0]", force=True)
                if cmds.objExists(_bc_ikfk_name):
                    cmds.connectAttr(f"{_bc_ikfk_name}.outputR",
                                     f"{_combine_pm}.input1D[1]", force=True)
                else:
                    self._log(
                        tr("Leg Twist Squash: {p0}을 찾지 못해 Volume Offset 델타 없이 진행", p0=_bc_ikfk_name)
                    )

                _sq_clamp = cmds.shadingNode(
                    "clamp", asUtility=True,
                    name=f"Leg_{lr}_IK_Squash_twist{_label}_clamp")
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
                    name=f"Leg_{lr}_Stretch_{_bone}_mul")
                self._created_nodes.append(_mul)
                for _other_axis in ("X", "Y", "Z"):
                    if _other_axis != axis:
                        # Squash 비활성(squash_clamp가 없음)이면 예전
                        # 그대로 1로 고정 — Squash 활성 시에만 clamp
                        # 결과를 라이브로 연결한다.
                        if squash_clamp:
                            cmds.connectAttr(f"{squash_clamp}.outputR",
                                             f"{_mul}.input1{_other_axis}", force=True)
                        else:
                            cmds.setAttr(f"{_mul}.input1{_other_axis}", 1)
                cmds.connectAttr(f"{ratio_node}.outputX",
                                 f"{_mul}.input1{axis}", force=True)
                cmds.connectAttr(f"{_bone_ctrl}.scale", f"{_mul}.input2", force=True)
                cmds.connectAttr(f"{_mul}.output", f"{_bone}.scale", force=True)

                _prtlocal = f"{_bone}_offset_prtLocal"
                if cmds.objExists(_prtlocal):
                    cmds.connectAttr(f"{_mul}.output{axis}",
                                     f"{_prtlocal}.scale{axis}", force=True)

        _connect_twist_scale_to_bone(_thigh_twists, _twist_upper_ratio,
                                     squash_targets.get("thigh"), _axis)
        _connect_twist_scale_to_bone(_calf_twists, _twist_lower_ratio,
                                     squash_targets.get("calf"), _calf_axis)
        self._connect_limb_bind_segment_scale("leg", side, _axis, _calf_axis)

        # =============================================
        # B) 위치/회전 IKFK 블렌드 — thigh_twist는 Sub_1, calf_twist는
        #    Sub_2 기준. IKFK를 잠깐 1/0으로 오가며 각 타겟을 깨끗하게
        #    추가하는 원본 기법 그대로.
        # =============================================
        def _connect_twist_prtlocal(bones, sub_copybone):
            """트위스트 본의 offset_prtLocal을 sub_copybone(이미
            실제 뼈를 따라가는 Sub_1/Sub_2의 CopyBone_IK) 하나에만
            parentConstraint. sub_copybone 자체가 IKFK 블렌드된 최종
            결과(실제 뼈)를 그대로 따라가므로, 여기서 별도로 IKFK를
            토글하며 두 타겟을 오가는 복잡한 처리가 필요 없다."""
            if not bones:
                return
            if not cmds.objExists(sub_copybone):
                self._log(
                    tr("Leg Twist: {p0}을 찾지 못해 {p1} 연결 건너뜀", p0=sub_copybone, p1=bones)
                )
                return
            for _bone in bones:
                _prtlocal = f"{_bone}_offset_prtLocal"
                if not cmds.objExists(_prtlocal):
                    continue
                _c = cmds.parentConstraint(sub_copybone, _prtlocal,
                                           maintainOffset=True)[0]
                self._created_nodes.append(_c)
                _bone_ctrl = f"{_bone}_CTRL"
                if cmds.objExists(_bone_ctrl):
                    # parentConstraint(위치+회전 통합) 대신
                    # pointConstraint+orientConstraint로 분리한다 —
                    # 위치/회전을 하나로 묶어 분해하는 과정에서
                    # 비균등 스케일이 얽히면 shear가 회전 채널로
                    # 새어 들어가는 문제가 있었다(Calf IK CTRL을
                    # 움직이면 calf_twist의 Ry가 비정상적으로 커지는
                    # 증상 — 실제로 겪은 문제, 원본 MEL
                    # 스크립트도 이 분리 방식으로 교체됨).
                    _c2 = cmds.pointConstraint(_bone_ctrl, _bone,
                                               maintainOffset=True)[0]
                    self._created_nodes.append(_c2)
                    _c3 = cmds.orientConstraint(_bone_ctrl, _bone,
                                                maintainOffset=True)[0]
                    self._created_nodes.append(_c3)

        if self._calf_ik_ctrl_enabled:
            _connect_twist_prtlocal(_thigh_twists, f"Sub_1_{root_base}_twistRoll_{lr}"
                                    if cmds.objExists(f"Sub_1_{root_base}_twistRoll_{lr}")
                                    else f"Sub_1_{root_base}_CopyBone_IK_{lr}")
            _connect_twist_prtlocal(_calf_twists, f"Sub_2_{mid_base}_CopyBone_IK_{lr}")
        else:
            # Calf IK CTRL 꺼짐 — Sub_1/Sub_2 자체가 없으니, 실제
            # 뼈(thigh/calf, 이미 IKFK 블렌드된 최종 결과물)를
            # 드라이버로 직접 쓴다.
            _connect_twist_prtlocal(_thigh_twists, root_name)
            _connect_twist_prtlocal(_calf_twists, mid_name)

        # =============================================
        # C) FK Roll — 제공된 MEL 스크립트(18-7) 반영.
        #
        # 소스는 foot_l_FK_CTRL 자신의 로컬 rotate에서 스윙-트위스트
        # 분해로 뽑은 롤 값 하나(_build_limb_roll_pipeline, _foot_axis
        # 기준) — AutoRotate(트위스트 없는 구조)와 완전히 동일한
        # 파이프라인을 재사용한다. IK 모드일 땐
        # blendColors로 0으로 꺼지고(Leg는 IK 파이프라인이 없음), FK
        # 모드일 때만 계산된 롤 값이 나간다. 이 스칼라 값 하나를,
        # 트위스트 본마다 각자의 twist_ratio_{bone}(기존 인프라) 비율
        # 로 나눠서 {bone}_offset_local.rotate{세그먼트 축}에 연결한다.
        # =============================================
        _fk_mul = self._build_limb_roll_pipeline(
            end_name, set_ctrl, "FK", f"{end_name}_FK_CTRL", _foot_axis, 1,
            rotate_joint=end_name)

        _bc = cmds.shadingNode(
            "blendColors", asUtility=True, name=f"{end_name}_quatToEuler_bc")
        self._created_nodes.append(_bc)
        cmds.setAttr(f"{_bc}.color1R", 0)
        cmds.setAttr(f"{_bc}.color1G", 0)
        cmds.setAttr(f"{_bc}.color1B", 0)
        if _fk_mul:
            cmds.connectAttr(f"{_fk_mul}.outputX", f"{_bc}.color2R", force=True)
        if cmds.objExists(f"{set_ctrl}.IKFK"):
            cmds.connectAttr(f"{set_ctrl}.IKFK", f"{_bc}.blender", force=True)

        # thigh→calf→foot을 하나로 이어붙인 전체 경로 기준, 각
        # 트위스트 본까지의 누적 거리 비율(0~1)을 초기값으로 계산
        # (기존 로직 그대로 유지).
        _all_twists = _thigh_twists + _calf_twists
        _m = len(_all_twists)

        if not cmds.objExists("Leg_forLockKnee_loc_ratio"):
            _ratio_grp = cmds.group(empty=True, name="Leg_forLockKnee_loc_ratio")
            self._created_nodes.append(_ratio_grp)
            if cmds.objExists("rig_GRP"):
                cmds.parent(_ratio_grp, "rig_GRP")
        # 종아리 롤 비율 — 기본: 종아리 트위스트가 있으면 0, 없으면 1
        _calf_attr = None
        _calf_autorot = f"{mid_name}_Prt_loc_AutoRotate"
        if cmds.objExists(_calf_autorot):
            _calf_attr = f"twist_ratio_{mid_name}"
            _cval = (self._leg_twist_ratio_overrides.get(side, {}).get(mid_name)
                     if hasattr(self, "_leg_twist_ratio_overrides") else None)
            if _cval is None:
                _cval = 0.0 if _calf_twists else 1.0
            _cval = float(_cval)
            if not cmds.attributeQuery(_calf_attr, node="Leg_forLockKnee_loc_ratio", exists=True):
                cmds.addAttr("Leg_forLockKnee_loc_ratio", longName=_calf_attr,
                             attributeType="double", defaultValue=0.0)
                cmds.setAttr(f"Leg_forLockKnee_loc_ratio.{_calf_attr}", edit=True, keyable=True)
            cmds.setAttr(f"Leg_forLockKnee_loc_ratio.{_calf_attr}", _cval)
            _cmul = cmds.shadingNode("multiplyDivide", asUtility=True,
                                     name=f"foot_{lr}_FK_quatToEuler_{mid_name}_mul")
            self._created_nodes.append(_cmul)
            cmds.connectAttr(f"{_bc}.outputR", f"{_cmul}.input1X", force=True)
            cmds.connectAttr(f"Leg_forLockKnee_loc_ratio.{_calf_attr}",
                             f"{_cmul}.input2X", force=True)
            cmds.connectAttr(f"{_cmul}.outputX",
                             f"{_calf_autorot}.rotate{_calf_axis}", force=True)
            self._log(tr("Leg 종아리 롤({p0}): {p1}.rotate{p2} ← 발 롤 × {p3} = {p4} (종아리 트위스트는 그만큼 빼서 이중 롤 방지)", p0=side, p1=_calf_autorot, p2=_calf_axis, p3=_calf_attr, p4=_cval))
        else:
            self._log(tr("Leg 종아리 롤({p0}): {p1}에 스킨 웨이트가 없어 건너뜀", p0=side, p1=mid_name))

        for _n, _bone in enumerate(_all_twists, start=1):
            _init = round(_n / _m, 4) if _m > 0 else 0.5
            # calf_twist는 calf 자신의 독립 축, thigh_twist는 thigh
            # 자신의 축(_axis) — Arm과 완전히 동일한 원칙.
            _roll_axis = _calf_axis if _bone in _calf_twists else _axis

            _override = (
                self._leg_twist_ratio_overrides.get(side, {}).get(_bone)
                if hasattr(self, "_leg_twist_ratio_overrides") else None
            )
            _value = _override if _override is not None else _init

            _attr = f"twist_ratio_{_bone}"
            if not cmds.attributeQuery(
                    _attr, node="Leg_forLockKnee_loc_ratio", exists=True):
                cmds.addAttr("Leg_forLockKnee_loc_ratio", longName=_attr,
                             attributeType="double", defaultValue=_value)
                cmds.setAttr(f"Leg_forLockKnee_loc_ratio.{_attr}",
                             edit=True, keyable=True)
            cmds.setAttr(f"Leg_forLockKnee_loc_ratio.{_attr}", _value)

            _offset_local = f"{_bone}_offset_local"
            if not cmds.objExists(_offset_local):
                self._log(tr("Leg Twist FK Roll: {p0}을 찾지 못해 건너뜀", p0=_offset_local))
                continue

            _bmul = cmds.shadingNode(
                "multiplyDivide", asUtility=True,
                name=f"foot_{lr}_FK_quatToEuler_{_bone}_mul")
            self._created_nodes.append(_bmul)
            cmds.connectAttr(f"{_bc}.outputR", f"{_bmul}.input1X", force=True)
            if _calf_attr and _bone in _calf_twists:
                # 컨트롤 공간이 종아리 롤을 먼저 물려받으니 (트위스트 − 종아리)만
                _sub = cmds.shadingNode("plusMinusAverage", asUtility=True,
                                        name=f"foot_{lr}_FK_quatToEuler_{_bone}_minusCalf")
                self._created_nodes.append(_sub)
                cmds.setAttr(f"{_sub}.operation", 2)
                cmds.connectAttr(f"Leg_forLockKnee_loc_ratio.{_attr}",
                                 f"{_sub}.input1D[0]", force=True)
                cmds.connectAttr(f"Leg_forLockKnee_loc_ratio.{_calf_attr}",
                                 f"{_sub}.input1D[1]", force=True)
                cmds.connectAttr(f"{_sub}.output1D", f"{_bmul}.input2X", force=True)
            else:
                cmds.connectAttr(f"Leg_forLockKnee_loc_ratio.{_attr}",
                                 f"{_bmul}.input2X", force=True)
            cmds.connectAttr(f"{_bmul}.outputX",
                             f"{_offset_local}.rotate{_roll_axis}", force=True)

        self._log(
            tr("빌드: Leg Twist 시스템 ({p0}) — thigh={p1}, calf={p2}", p0=side, p1=_thigh_twists, p2=_calf_twists)
        )

    def _build_leg_visibility(self, side: str) -> None:
        """Leg IKFK/Ball/Toe Visibility. 원본 MEL 그대로.

        FK/IK 각각: Auto(값 기반 자동 판단)/On(무조건 켜짐)/Off(0)
        3단 조건 — condition 2개 + plusMinusAverage 1개.
        Ball/Toe: Set_CTRL의 어트리뷰트 하나가 여러 그룹(개별 발가락
        전부 포함)의 visibility에 동시 직결.
        """
        lr = side.lower()
        LR = side
        set_ctrl = f"{self._get_limb_guide_prefix('leg', side)}_{lr}_Set_CTRL"
        reverse_node = f"{self._get_limb_bone_names('leg', side)[2]}_reverse"
        if not cmds.objExists(set_ctrl):
            self._log(tr("Leg Visibility: {p0}을 찾지 못해 건너뜀", p0=set_ctrl))
            return

        # ===================
        # leg IKFK vis sys
        # ===================
        fk_con1 = cmds.shadingNode(
            "condition", asUtility=True, name=f"Leg_{lr}_FK_visibility_con1")
        self._created_nodes.append(fk_con1)
        fk_con2 = cmds.shadingNode(
            "condition", asUtility=True, name=f"Leg_{lr}_FK_visibility_con2")
        self._created_nodes.append(fk_con2)
        fk_pm1 = cmds.shadingNode(
            "plusMinusAverage", asUtility=True, name=f"Leg_{lr}_FK_visibility_pm1")
        self._created_nodes.append(fk_pm1)

        cmds.setAttr(f"{fk_con2}.secondTerm", 1)
        cmds.setAttr(f"{fk_con2}.colorIfTrueR", 1)
        cmds.setAttr(f"{fk_con2}.colorIfFalseR", 0)
        cmds.setAttr(f"{fk_con2}.colorIfFalseG", 0)
        cmds.setAttr(f"{fk_con2}.colorIfFalseB", 0)
        cmds.setAttr(f"{fk_con1}.secondTerm", 2)
        cmds.setAttr(f"{fk_con1}.colorIfTrueR", 0)

        if cmds.objExists(reverse_node):
            cmds.connectAttr(f"{reverse_node}.outputX",
                             f"{fk_pm1}.input1D[0]", force=True)
        cmds.connectAttr(f"{set_ctrl}.Leg_FK_visibility",
                         f"{fk_con2}.firstTerm", force=True)
        cmds.connectAttr(f"{fk_con2}.outColorR", f"{fk_pm1}.input1D[1]", force=True)
        cmds.connectAttr(f"{set_ctrl}.Leg_FK_visibility",
                         f"{fk_con1}.firstTerm", force=True)
        cmds.connectAttr(f"{fk_pm1}.output1D", f"{fk_con1}.colorIfFalseR", force=True)
        _fk_grp = f"{LR}_leg_FK_CTRL_GRP"
        if cmds.objExists(_fk_grp):
            cmds.connectAttr(f"{fk_con1}.outColorR", f"{_fk_grp}.visibility", force=True)
        else:
            self._log(tr("Leg Visibility: {p0}을 찾지 못해 FK GRP visibility 연결 건너뜀", p0=_fk_grp))

        ik_con1 = cmds.shadingNode(
            "condition", asUtility=True, name=f"Leg_{lr}_IK_visibility_con1")
        self._created_nodes.append(ik_con1)
        ik_con2 = cmds.shadingNode(
            "condition", asUtility=True, name=f"Leg_{lr}_IK_visibility_con2")
        self._created_nodes.append(ik_con2)
        ik_pm1 = cmds.shadingNode(
            "plusMinusAverage", asUtility=True, name=f"Leg_{lr}_IK_visibility_pm1")
        self._created_nodes.append(ik_pm1)

        cmds.setAttr(f"{ik_con2}.secondTerm", 1)
        cmds.setAttr(f"{ik_con2}.colorIfTrueR", 1)
        cmds.setAttr(f"{ik_con2}.colorIfFalseR", 0)
        cmds.setAttr(f"{ik_con2}.colorIfFalseG", 0)
        cmds.setAttr(f"{ik_con2}.colorIfFalseB", 0)
        cmds.setAttr(f"{ik_con1}.secondTerm", 2)
        cmds.setAttr(f"{ik_con1}.colorIfTrueR", 0)

        cmds.connectAttr(f"{set_ctrl}.IKFK", f"{ik_pm1}.input1D[0]", force=True)
        cmds.connectAttr(f"{set_ctrl}.Leg_IK_visibility",
                         f"{ik_con2}.firstTerm", force=True)
        cmds.connectAttr(f"{ik_con2}.outColorR", f"{ik_pm1}.input1D[1]", force=True)
        cmds.connectAttr(f"{set_ctrl}.Leg_IK_visibility",
                         f"{ik_con1}.firstTerm", force=True)
        cmds.connectAttr(f"{ik_pm1}.output1D", f"{ik_con1}.colorIfFalseR", force=True)
        _ik_grp = f"{LR}_leg_IK_CTRL_GRP"
        if cmds.objExists(_ik_grp):
            cmds.connectAttr(f"{ik_con1}.outColorR", f"{_ik_grp}.visibility", force=True)
        else:
            self._log(tr("Leg Visibility: {p0}을 찾지 못해 IK GRP visibility 연결 건너뜀", p0=_ik_grp))

        # ===================
        # ball, toe vis set sys
        # ===================
        _ball_grp = f"{LR}_ball_CTRL_GRP"
        if cmds.objExists(_ball_grp):
            cmds.connectAttr(f"{set_ctrl}.Ball", f"{_ball_grp}.visibility", force=True)
        _toe_grp = f"{LR}_toe_CTRL_GRP"
        if cmds.objExists(_toe_grp):
            cmds.connectAttr(f"{set_ctrl}.Toe", f"{_toe_grp}.visibility", force=True)

        # toe_index~thumb가 존재 시, 같은 어트리뷰트로 동시 연결.
        # 개수/이름을 하드코딩하지 않고, 사전 스캔된 실제 뼈 이름
        # (self._leg_toe_finger_bones)에서 그룹명을 도출한다.
        for _bone in self._leg_toe_finger_bones.get(side, []):
            # 실제 뼈: "toe_index_l" 형태 → comp.name은 "toe_index"
            # → 그룹명은 "{LR}_toe_index_CTRL_GRP"
            _short_no_side = _bone
            for _suf in (f"_{lr}", f"_{lr.upper()}"):
                if _short_no_side.endswith(_suf):
                    _short_no_side = _short_no_side[: -len(_suf)]
                    break
            _finger_grp = f"{LR}_{_short_no_side}_CTRL_GRP"
            if cmds.objExists(_finger_grp):
                cmds.connectAttr(f"{set_ctrl}.Toe", f"{_finger_grp}.visibility",
                                 force=True)

        self._log(tr("빌드: Leg Visibility ({p0})", p0=side))

    def _build_leg_follow(self, side: str) -> None:
        """Foot / Foot PV / Foot Set CTRL Follow 시스템(blendMatrix
        기반) + 최종 정리(불필요 노드 visibility 숨김). 원본 MEL
        그대로 — 단, "foot_PV_..._IK _CTRL_Follow"(중간 공백)는
        명백한 오타로 판단, 실제 노드 이름(공백 없음)으로 정정해서
        연결한다."""
        lr = side.lower()
        LR = side
        ik_ctrl = f"{self._get_limb_bone_names('leg', side)[2]}_IK_CTRL"
        pv_ctrl = f"{self._get_limb_guide_prefix('leg', side)}_PV_{lr}_IK_CTRL"
        set_ctrl = f"{self._get_limb_guide_prefix('leg', side)}_{lr}_Set_CTRL"
        foot_follow = f"{ik_ctrl.replace('_IK_CTRL', '')}_IK_Follow"
        pv_follow = f"{pv_ctrl}_Follow"
        set_offset_local = set_ctrl.replace("_Set_CTRL", "_Set_offset_local")
        if not cmds.objExists(foot_follow):
            self._log(tr("Leg Follow: {p0}을 찾지 못해 건너뜀", p0=foot_follow))
            return

        # 계층 네이밍 방식(root_cog/root_pelvis/master_root)에 따라
        # "root"/"COG" 역할을 하는 실제 노드 이름이 달라진다(Master-
        # root는 tier1="Master", tier2="root"). Head/Eye Follow와
        # 동일한 헬퍼로 하드코딩된 "root_sub_CTRL"/"COG_sub_CTRL"을
        # 대체 — 안 그러면 Master-root 방식에서 이 두 옵션이 조용히
        # 안 먹힌다(존재하지 않는 이름이라 objExists에서 걸러짐).
        #
        # tier1(root/Master)의 sub CTRL은 사용자가 "Sub Ctrl" 체크를
        # 끄면 아예 안 만들어질 수 있다 — 이 경우 sub 없는 본체
        # CTRL로 폴백한다. _cog_or_pelvis_driver는 이미
        # self._cog_chain_driver/_pelvis_chain_driver 자체가 "sub를
        # 만들었으면 sub, 안 만들었으면 본체"를 정확히 담고 있어서
        # (_build_root류 코드에서 chain_driver_for_next로 추적) 별도
        # 폴백이 필요 없다.
        _tier1_sub_ctrl = f"{self._resolve_tier_name('tier1')}_sub_CTRL"
        if not cmds.objExists(_tier1_sub_ctrl):
            _tier1_sub_ctrl = f"{self._resolve_tier_name('tier1')}_CTRL"
        _cog_or_pelvis_driver = self._resolve_spine_parent_driver()
        # Follow의 pelvis 옵션: "Pelvis_CTRL" 하드코딩은 실제 이름(pelvis_CTRL 등)과
        # 대소문자가 달라 parentConstraint 없이 넘어가 World처럼 동작하던 버그였다 —
        # 다리 부모와 같은 드라이버(pelvis 우선, 없으면 COG)를 쓴다.
        _pelvis_follow_driver = self._resolve_leg_parent_driver()

        def _make_swap_group(names, match_target, group_name):
            """로케이터 여러 개 생성 → match_target에 전부 매치 →
            그룹으로 묶어서 rig_GRP에 parent → 각각 프리즈."""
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
            """targets: [(로케이터, driver_ctrl_or_None, enum_index), ...]
            enum "Follow" 값에 따라 condition으로 weight를 0/1 스위칭
            하고, blendMatrix 결과를 offsetParentMatrix에 연결."""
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

        # ===================
        # foot follow sys — World/root/COG/Pelvis 4옵션
        # ===================
        _ff_names = [f"{LR}_foot_follow_swap_{n}"
                     for n in ("world", "root", "cog", "pelvis")]
        _ff_locs = _make_swap_group(
            _ff_names, foot_follow, f"{LR}_foot_follow_swap_loc_offset")
        _ff_targets = [
            (_ff_locs[0], None, 0),
            (_ff_locs[1], _tier1_sub_ctrl, 1),
            (_ff_locs[2], _cog_or_pelvis_driver, 2),
            (_ff_locs[3], _pelvis_follow_driver, 3),
        ]
        for con in _build_blendmatrix_follow(
                f"Leg_foot_{lr}_follow_blendMatrix",
                f"Leg_foot_{lr}_follow_con", _ff_targets, foot_follow):
            if cmds.objExists(ik_ctrl):
                cmds.connectAttr(f"{ik_ctrl}.Follow", f"{con}.firstTerm", force=True)

        # ===============================
        # foot PoleVector follow sys — World/root/COG/Pelvis/Foot 5옵션
        # ===============================
        if cmds.objExists(pv_follow):
            _pvf_names = [f"{LR}_foot_PV_follow_swap_{n}"
                          for n in ("world", "root", "cog", "pelvis", "foot")]
            _pvf_locs = _make_swap_group(
                _pvf_names, pv_follow, f"{LR}_foot_PV_follow_swap_loc_offset")
            _pvf_targets = [
                (_pvf_locs[0], None, 0),
                (_pvf_locs[1], _tier1_sub_ctrl, 1),
                (_pvf_locs[2], _cog_or_pelvis_driver, 2),
                (_pvf_locs[3], _pelvis_follow_driver, 3),
                (_pvf_locs[4], ik_ctrl, 4),
            ]
            for con in _build_blendmatrix_follow(
                    f"Leg_foot_PV_{lr}_follow_blendMatrix",
                    f"Leg_foot_PV_{lr}_follow_con", _pvf_targets, pv_follow):
                if cmds.objExists(pv_ctrl):
                    cmds.connectAttr(f"{pv_ctrl}.Follow", f"{con}.firstTerm", force=True)

        # ===================
        # foot Set CTRL follow — IK/FK 연속 블렌드(enum 없음)
        # ===================
        if cmds.objExists(set_offset_local) and cmds.objExists(set_ctrl):
            _fs_names = [f"{LR}_foot_set_follow_swap_{n}" for n in ("IK", "FK")]
            _fs_locs = _make_swap_group(
                _fs_names, set_offset_local, f"{LR}_foot_set_follow_swap_loc_offset")
            if cmds.objExists(ik_ctrl):
                _c = cmds.parentConstraint(ik_ctrl, _fs_locs[0], maintainOffset=True)[0]
                self._created_nodes.append(_c)
            _end_fk_ctrl_for_follow = f"{ik_ctrl.replace('_IK_CTRL', '')}_FK_CTRL"
            if cmds.objExists(_end_fk_ctrl_for_follow):
                _c = cmds.parentConstraint(_end_fk_ctrl_for_follow, _fs_locs[1],
                                           maintainOffset=True)[0]
                self._created_nodes.append(_c)
            bm_set = cmds.createNode(
                "blendMatrix", name=f"Leg_foot_set_{lr}_follow_blendMatrix")
            self._created_nodes.append(bm_set)
            cmds.connectAttr(f"{_fs_locs[0]}.worldMatrix[0]",
                             f"{bm_set}.target[0].targetMatrix", force=True)
            cmds.connectAttr(f"{_fs_locs[1]}.worldMatrix[0]",
                             f"{bm_set}.target[1].targetMatrix", force=True)
            cmds.connectAttr(f"{set_ctrl}.IKFK",
                             f"{bm_set}.target[0].weight", force=True)
            _reverse_node = f"{self._get_limb_bone_names('leg', side)[2]}_reverse"
            if cmds.objExists(_reverse_node):
                cmds.connectAttr(f"{_reverse_node}.outputX",
                                 f"{bm_set}.target[1].weight", force=True)
            cmds.connectAttr(f"{bm_set}.outputMatrix",
                             f"{set_offset_local}.offsetParentMatrix", force=True)

        # ===================
        # 최종 정리 — 불필요 노드 visibility 숨김 + Follow 기본값
        # ===================
        if cmds.objExists("Leg_CopyBone_GRP"):
            if cmds.getAttr("Leg_CopyBone_GRP.visibility") != 0:
                cmds.setAttr("Leg_CopyBone_GRP.visibility", 0)
        if cmds.objExists("Leg_forLockKnee_loc_ratio"):
            if cmds.getAttr("Leg_forLockKnee_loc_ratio.visibility") != 0:
                cmds.setAttr("Leg_forLockKnee_loc_ratio.visibility", 0)

        for _node, _attr_path in (
            (f"Leg_{lr}_IK_Stretch_loc_offset", "visibility"),
            (f"Leg_{lr}_IK_lockKnee_loc_offset", "visibility"),
            (f"Leg_IK_ball_{lr}_orient_null", "visibility"),
            (f"{LR}_foot_follow_swap_loc_offset", "visibility"),
            (f"{LR}_foot_PV_follow_swap_loc_offset", "visibility"),
            (f"{LR}_foot_set_follow_swap_loc_offset", "visibility"),
        ):
            if cmds.objExists(_node):
                cmds.setAttr(f"{_node}.{_attr_path}", 0)

        if cmds.objExists(ik_ctrl):
            cmds.setAttr(f"{ik_ctrl}.Follow", 1)
        if cmds.objExists(pv_ctrl):
            cmds.setAttr(f"{pv_ctrl}.Follow", 1)
        if cmds.objExists(set_ctrl):
            cmds.setAttr(f"{set_ctrl}.Toe", 1)
            cmds.setAttr(f"{set_ctrl}.Ball", 1)

        self._log(tr("빌드: Leg Follow 시스템 + 최종 정리 ({p0})", p0=side))

    def _build_leg_pole_vector_curve(self, side: str) -> None:
        """PoleVector_Visibility — Plugin Setting 전역 토글(기본
        Off). 켜지면 foot_PV_IK_CTRL과 calf 사이를 잇는 가이드용
        커브(2 CV, 2조인트 스킨)를 만들고, foot_Set_CTRL에
        PoleVector_Curve 어트리뷰트를 추가해서 그 커브의 visibility를
        구동한다.

        원본 스크립트는 그룹명("Leg_PoleVector_curve_offset")이 L/R
        공용으로 하드코딩되어 있어 양쪽을 다 만들면 이름이 충돌한다
        — 여기서는 side를 접두사로 붙여 분리한다."""
        if not self._leg_pv_curve_enabled:
            self._log(tr("Leg PoleVector Curve: 비활성화 상태라 건너뜀 ({p0})", p0=side))
            return

        lr = side.lower()
        LR = side
        pv_ctrl = f"{self._get_limb_guide_prefix('leg', side)}_PV_{lr}_IK_CTRL"
        # mid(calf)의 자체 IK CTRL과 실제 뼈는 실제 조인트 이름
        # 기반(root/mid의 자체 IK CTRL과 동일 원칙) — guide_prefix 아님.
        _root_name, mid_name, _end_name = self._get_limb_bone_names("leg", side)
        calf_ik_ctrl = f"{mid_name}_IK_CTRL"
        calf_bone = mid_name
        set_ctrl = f"{self._get_limb_guide_prefix('leg', side)}_{lr}_Set_CTRL"
        if not (cmds.objExists(pv_ctrl) and cmds.objExists(calf_bone)
                and cmds.objExists(set_ctrl)):
            self._log(
                tr("Leg PoleVector Curve: {p0}/{p1}/{p2} 중 하나를 찾지 못해 건너뜀", p0=pv_ctrl, p1=calf_bone, p2=set_ctrl)
            )
            return
        # 초기 위치 기준은 Calf IK CTRL이 있으면 그걸, 없으면(Calf IK
        # 토글 Off) 실제 뼈로 대체 — 라이브 constraint는 원본처럼
        # 어차피 calf_l(실제 뼈)을 쓴다.
        _calf_pos_ref = calf_ik_ctrl if cmds.objExists(calf_ik_ctrl) else calf_bone

        curve_name = f"{LR}_leg_PoleVector_curve"
        if cmds.objExists(curve_name):
            self._log(tr("Leg PoleVector Curve: {p0}이 이미 있어 건너뜀", p0=curve_name))
            return

        # 2 CV 리니어 커브 — 임시 좌표로 생성 후 클러스터로 위치 이동
        _tmp_curve = cmds.curve(degree=1, point=[(0, 0, 0), (1, 0, 0)])
        _cv0_clu = cmds.cluster(f"{_tmp_curve}.cv[0]")[1]
        _cv1_clu = cmds.cluster(f"{_tmp_curve}.cv[1]")[1]
        cmds.matchTransform(_cv0_clu, pv_ctrl)
        cmds.matchTransform(_cv1_clu, _calf_pos_ref)

        _final_curve = cmds.duplicate(_tmp_curve, name=curve_name)[0]

        cmds.select(clear=True)
        jnt1 = cmds.joint(position=(0, 0, 0))
        cmds.select(clear=True)
        jnt2 = cmds.joint(position=(0, 0, 0))
        jnt1 = cmds.rename(jnt1, f"{LR}_leg_PoleVector_curve_jnt_1")
        jnt2 = cmds.rename(jnt2, f"{LR}_leg_PoleVector_curve_jnt_2")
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
        _grp = cmds.group(name=f"{LR}_Leg_PoleVector_curve_offset")
        self._created_nodes.append(_grp)
        self._created_nodes.append(jnt1)
        self._created_nodes.append(jnt2)
        self._created_nodes.append(_final_curve)

        # _grp(offset, 기존 내용 그대로)을 새 빈 그룹(월드 원점에
        # 기즈모 위치)으로 한 번 더 감싼다 — Arm과 완전히 동일한
        # 원칙.
        _pv_curve_grp = cmds.group(
            empty=True, name=f"{LR}_Leg_PoleVector_curve_GRP")
        self._created_nodes.append(_pv_curve_grp)
        cmds.parent(_grp, _pv_curve_grp)
        if cmds.objExists("rig_GRP"):
            cmds.parent(_pv_curve_grp, "rig_GRP")

        # PV는 IK 개념이니, IK 모드일 때만 이 커브 그룹 자체가 보이게
        # — 커브 셰이프 자체의 visibility(PoleVector_Curve 어트리뷰트)
        # 와는 별개로, 래퍼 그룹 레벨에서 한 번 더 IKFK로 게이팅한다.
        cmds.connectAttr(f"{set_ctrl}.IKFK", f"{_grp}.visibility", force=True)

        cmds.setAttr(f"{jnt1}.visibility", 0)
        cmds.setAttr(f"{jnt2}.visibility", 0)

        _c = cmds.parentConstraint(pv_ctrl, jnt1, maintainOffset=True)[0]
        self._created_nodes.append(_c)
        _c = cmds.parentConstraint(calf_bone, jnt2, maintainOffset=True)[0]
        self._created_nodes.append(_c)

        if not cmds.attributeQuery("PoleVector_Curve", node=set_ctrl, exists=True):
            cmds.addAttr(set_ctrl, longName="PoleVector_Curve",
                         attributeType="long", min=0, max=1, defaultValue=1)
            cmds.setAttr(f"{set_ctrl}.PoleVector_Curve", edit=True, keyable=True)
            cmds.setAttr(f"{set_ctrl}.PoleVector_Curve", 1)
        cmds.connectAttr(f"{set_ctrl}.PoleVector_Curve",
                         f"{_final_curve}.visibility", force=True)

        # Template — 뷰포트에서 선택 안 되게. 트랜스폼과 셰이프 둘 다
        # 설정해야 실제로 선택 불가 상태가 된다.
        cmds.setAttr(f"{_final_curve}.overrideEnabled", True)
        cmds.setAttr(f"{_final_curve}.overrideDisplayType", 1)
        _curve_shapes = cmds.listRelatives(_final_curve, shapes=True) or []
        for _cs in _curve_shapes:
            cmds.setAttr(f"{_cs}.overrideEnabled", True)
            cmds.setAttr(f"{_cs}.overrideDisplayType", 1)

        self._log(tr("빌드: Leg PoleVector Curve ({p0})", p0=side))
