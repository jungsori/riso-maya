# coding: utf-8
"""
core/ctrl_builder.py









"""
from .builder.common import *  # noqa: F401,F403  — 도우미·상수(UI가 가져다 쓰는 이름 포함)
from .builder.finger import FingerMixin
from .builder.arm import ArmMixin
from .builder.leg import LegMixin
from .builder.spine import SpineMixin
from .builder.head import HeadMixin
from .builder.addbone import AddboneMixin
from .builder.prop import PropMixin
from .builder.root_set import RootSetMixin
from .builder.manifest_collect import ManifestMixin


class CtrlBuilder(FingerMixin, ArmMixin, LegMixin, SpineMixin, HeadMixin, AddboneMixin, PropMixin, RootSetMixin,
                  ManifestMixin):




    #




    #




    # ══════════════════════════════════════════════════════════════

    # Finger IK — RP 솔버, 손가락마다 IK·폴벡터 컨트롤, Prt_loc에서
    # FK와 IKFK로 섞는다. UI의 "Finger IK 생성"(_finger_ik_enabled)이 정하고, UI 값이
    # 없을 때의 기본값이 이 스위치(끔).
    _FINGER_IK_BUILD = False

    # 각 축 조합(primary, secondary)마다 [(조건함수, 공식함수), ...]
    # 리스트. 조건은 offset_local의 (rx, ry, rz)를 받아 True/False를
    # 반환하고, 위에서부터 순서대로 검사해서 맨 처음 맞는 조건의
    # 공식을 사용한다. 안 맞는 축 조합/조건이면 아무 것도 안 하고
    # 조용히 넘어간다(안전한 기본값 = 변경 없음).
    _BONE_DIR_CUSTOM_ROT_TABLE = {
        ("+X", "+Z"): [
            (lambda rx, ry, rz: _ang_near(ry, -180) and _ang_near(rz, -90),
             lambda rx, ry, rz: -1 * (180 + ry)),
            (lambda rx, ry, rz: _ang_near(ry, 180) and _ang_near(rz, -90),
             lambda rx, ry, rz: 180 - ry),
            # 위 두 조건과 같은 회전의 "뒤집힌" 오일러 표현
            # (rx≈180, rz≈+90으로 나오는 경우) — 실측 결과 이 표현에서는
            # 공식이 Rx = ry로 그대로 대입되는 걸로 확인됨.
            (lambda rx, ry, rz: _ang_near(rx, 180) and _ang_near(rz, 90),
             lambda rx, ry, rz: ry),
        ],
        ("+X", "-Z"): [
            (lambda rx, ry, rz: _ang_near(rx, 0) and _ang_near(rz, 90),
             lambda rx, ry, rz: ry),
        ],
        ("+X", "-Y"): [
            (lambda rx, ry, rz: _ang_near(rx, 90) and _ang_near(rz, 90),
             lambda rx, ry, rz: ry),
        ],
        ("+X", "+Y"): [
            (lambda rx, ry, rz: _ang_near(rx, -90) and _ang_near(rz, 90),
             lambda rx, ry, rz: ry),
        ],
        ("+Y", "+Z"): [
            (lambda rx, ry, rz: _ang_near(ry, 180) and _ang_near(rz, 0),
             lambda rx, ry, rz: rx),
            (lambda rx, ry, rz: _ang_near(ry, -180) and _ang_near(rz, 0),
             lambda rx, ry, rz: rx),
            # 위 두 조건과 같은 회전의 "뒤집힌" 오일러 표현
            # (ry≈0, rz≈±180으로 나오는 경우) — rx가 양수면 -180,
            # 음수면 +180을 더하면 정확히 같은 목표값이 나오는 걸로
            # 확인됨.
            (lambda rx, ry, rz: _ang_near(ry, 0)
                and (_ang_near(rz, 180) or _ang_near(rz, -180)),
             lambda rx, ry, rz: (rx - 180) if rx > 0 else (rx + 180)),
        ],
        ("+Y", "-Z"): [
            (lambda rx, ry, rz: _ang_near(ry, 0) and _ang_near(rz, 0),
             lambda rx, ry, rz: -1 * rx),
        ],
        ("+Y", "+X"): [
            (lambda rx, ry, rz: _ang_near(rx, 90) and _ang_near(rz, 90),
             lambda rx, ry, rz: -1 * (90 - ry)),
            (lambda rx, ry, rz: _ang_near(rx, -90) and _ang_near(rz, -90),
             lambda rx, ry, rz: 1 * (90 - ry)),
            (lambda rx, ry, rz: _ang_near(rx, 0) and _ang_near(rz, 0),
             lambda rx, ry, rz: 1 * (90 - ry)),
        ],
        ("+Y", "-X"): [
            (lambda rx, ry, rz: _ang_near(rx, 90) and _ang_near(rz, -90),
             lambda rx, ry, rz: -1 * (90 + ry)),
            (lambda rx, ry, rz: _ang_near(rx, -90) and _ang_near(rz, 90),
             lambda rx, ry, rz: 1 * (90 + ry)),
            (lambda rx, ry, rz: _ang_near(rx, 0) and _ang_near(rz, 0),
             lambda rx, ry, rz: 1 * (90 + ry)),
        ],
        ("+Z", "+Y"): [
            (lambda rx, ry, rz: _ang_near(rz, 0),
             lambda rx, ry, rz: -1 * (90 + rx)),
        ],
        ("+Z", "-Y"): [
            (lambda rx, ry, rz: _ang_near(ry, 180),
             lambda rx, ry, rz: 1 * (90 + rx)),
            (lambda rx, ry, rz: _ang_near(rz, 180),
             lambda rx, ry, rz: -1 * (90 - rx)),
        ],
        ("+Z", "+X"): [
            (lambda rx, ry, rz: _ang_near(rz, 90),
             lambda rx, ry, rz: -1 * (90 - ry)),
            (lambda rx, ry, rz: _ang_near(rz, 0),
             lambda rx, ry, rz: 1 * (90 - ry)),
        ],
        ("+Z", "-X"): [
            (lambda rx, ry, rz: _ang_near(rz, -90),
             lambda rx, ry, rz: -1 * (90 + ry)),
            (lambda rx, ry, rz: _ang_near(rz, 0) and _ang_near(rx, 90),
             lambda rx, ry, rz: 1 * (90 + ry)),
            # 위 첫 조건과 같은 회전의 "뒤집힌" 오일러 표현
            # (rz≈+90으로 나오는 경우, 보통 rx≈180 동반) — 부호만
            # 반대로(+1)하면 정확히 같은 목표값이 나오는 걸로 확인됨.
            (lambda rx, ry, rz: _ang_near(rz, 90),
             lambda rx, ry, rz: 1 * (90 + ry)),
        ],
    }

    def _resolve_axis_key_for_category(self, category: str, anchor_joint=None,
                                       force_parent_direction=False):
        """Pelvis/Spine/Neck/Head(또는 Limb의 thigh/calf/foot/ball/
        toe, upperArm/foreArm/hand) 카테고리 하나에 대해, 실제로
        적용할 (primary, secondary) 축 키를 우선순위대로 정한다:

          1) 개별 지정(그 카테고리만 콕 찍어 지정한 값)
          2) 전체 수동 지정(카테고리 공통으로 하나 지정한 값)
          3) 관절별 독립 감지 — anchor_joint를 넘겨받았을 때만
             실제로 계산한다(호출부가 그 카테고리를 대표하는 실제
             뼈 이름을 이미 알고 있으니 직접 넘겨준다). 나머지는
             기존 _detect_joint_axis_independent를 그대로 재사용.
          4) 브로드캐스트(spine_01 기준 자동 감지, self._spine_axis_key)

        Spine/Leg/Arm 전부 이 함수 하나를 공유한다 — prefix로
        어느 리그 계열인지 구분한다(4단계
        우선순위).
        """
        if category in ("Pelvis", "Spine", "Neck", "Head"):
            _prefix = "_spine"
        elif category in ("thigh", "calf", "foot", "ball", "toe"):
            _prefix = "_leg"
        elif category in ("upperArm", "foreArm", "hand"):
            _prefix = "_arm"
        else:
            _prefix = "_spine"

        # 1) 개별 지정
        if getattr(self, f"{_prefix}_axis_individual_enabled", False):
            _ind = getattr(self, f"{_prefix}_axis_individual_overrides", {})
            if category in _ind:
                _key = _ind[category]
                self._log(
                    tr("{p0} 개별 지정: primary={p1}, secondary={p2}", p0=category, p1=_key[0], p2=_key[1])
                )
                return _key

        # 2) 전체 수동 지정
        _method = getattr(self, f"{_prefix}_axis_method", "1")
        if _method == "3":
            _override = getattr(self, f"{_prefix}_axis_override", None)
            if _override:
                self._log(
                    tr("{p0} 전체 수동 지정: primary={p1}, secondary={p2}", p0=category, p1=_override[0], p2=_override[1])
                )
                return _override

        # 3) 관절별 독립 감지 — Pelvis/Spine/Neck/Head 각자 규칙이
        # 다르다:
        #   Pelvis: 부모(root 널)→자신
        #   Spine(spine_01): 자기→자식(dot 최고)
        #   Neck: 분절 2개 이상이면 첫 분절(Spine에 가까운 쪽) 기준
        #         자기→자식, 단일본이면 부모(Spine 마지막)→자신
        #   Head: 부모(Neck 마지막)→자신 — 자식(eye/jaw 유무가
        #         애매해서 안전하게 부모 방향을 쓴다
        # 호출부가 anchor_joint/force_parent_direction을 정확히
        # 계산해서 넘겨준다 — 이 함수 자체는 카테고리 이름만으로는
        # 실제 뼈 이름을 알 수 없기 때문.
        # 분류된(정규화) 리그는 관절별로 다시 감지하지 않고 브로드캐스트(고정값)로
        # — 팔·다리와 같은 원칙
        _normalized = self._normalized_axis_key(
            "spine" if _prefix == "_spine" else _prefix.lstrip("_"),
            None if _prefix == "_spine" else "L") is not None
        if getattr(self, f"{_prefix}_per_joint_axis_enabled", False) and not _normalized:
            if anchor_joint:
                _pri, _sec = self._detect_joint_axis_independent(
                    anchor_joint, self._axis_secondary_method_for(_prefix),
                    force_parent_direction=force_parent_direction,
                )
                if _pri and _sec:
                    self._log(
                        tr("{p0} 관절별 독립 감지({p1}): primary={p2}, secondary={p3}", p0=category, p1=anchor_joint, p2=_pri, p3=_sec)
                    )
                    return (_pri, _sec)
                self._log(
                    tr("{p0} 관절별 독립 감지 실패({p1}) — 브로드캐스트로 폴백", p0=category, p1=anchor_joint)
                )
            else:
                self._log(
                    tr("{p0} 관절별 독립 감지가 켜져 있지만 anchor_joint가 없어 브로드캐스트로 폴백", p0=category)
                )

        # 4) 브로드캐스트
        _broadcast_key = getattr(self, "_spine_axis_key", None)
        self._log(
            tr("{p0} 브로드캐스트(spine_01 기준): primary={p1}, secondary={p2}", p0=category, p1=_broadcast_key[0] if _broadcast_key else None, p2=_broadcast_key[1] if _broadcast_key else None)
        )
        return _broadcast_key

    def _axis_secondary_method_for(self, prefix: str) -> str:
        """카테고리 prefix(_spine/_leg/_arm)의 Secondary 축 판정
        방식("1"=월드업/"2"=side_vec)을 반환한다 — 관절별 독립
        감지(3단계) 알고리즘도 이 방식을 그대로 따라야 자동 감지
        방식1/2 라디오와 일관된 결과가 나온다."""
        return getattr(self, f"{prefix}_axis_method", "1")


    def _apply_bone_dir_custom_rotation(self, ctrl: str, offset_local: str,
                                        axis_key=None) -> None:
        """뼈 방향 배치 + 사용자 지정 전용. offset_local의 현재 회전을
        보고 _BONE_DIR_CUSTOM_ROT_TABLE에서 맞는 공식을 찾아
        ctrl.rotateX에 적용하고 프리즈한다. 스위치가 꺼져 있거나,
        축 조합/조건이 테이블에 없으면 아무 것도 안 하고 조용히
        리턴한다(안전한 기본값 = world_null만 적용된 상태 유지).
        axis_key를 안 넘기면 spine_01 기준 브로드캐스트 값(기존
        동작)으로 폴백한다 — 카테고리별 개별 지정 재배선을 위해
        추가."""
        if not cmds.objExists(offset_local) or not cmds.objExists(ctrl):
            self._log(tr("뼈방향 오프셋 {p0}: 노드 없음 (ctrl={p1}, offset_local={p2}) — 건너뜀", p0=ctrl, p1=cmds.objExists(ctrl), p2=cmds.objExists(offset_local)))
            return

        if axis_key is None:
            axis_key = getattr(self, "_spine_axis_key", None)
        key = tuple(axis_key) if axis_key else None
        rules = self._BONE_DIR_CUSTOM_ROT_TABLE.get(key)
        if not rules:
            self._log(tr("뼈방향 오프셋 {p0}: 축 키 {p1}가 테이블에 없음 — 건너뜀", p0=ctrl, p1=key))
            return

        rx = cmds.getAttr(f"{offset_local}.rotateX")
        ry = cmds.getAttr(f"{offset_local}.rotateY")
        rz = cmds.getAttr(f"{offset_local}.rotateZ")
        self._log(tr("뼈방향 오프셋 {p0}: 축 키 {p1}, {p2} rx={p3:.3f} ry={p4:.3f} rz={p5:.3f}, 조건 {p6}개 검사 시작", p0=ctrl, p1=key, p2=offset_local, p3=rx, p4=ry, p5=rz, p6=len(rules)))

        for i, (cond_fn, formula_fn) in enumerate(rules):
            try:
                matched = cond_fn(rx, ry, rz)
            except Exception as e:
                self._log(tr("뼈방향 오프셋 {p0}: 조건 {p1} 판정 실패: {p2}", p0=ctrl, p1=i, p2=e))
                return
            self._log(tr("뼈방향 오프셋 {p0}: 조건 {p1} -> {p2}", p0=ctrl, p1=i, p2=matched))
            if matched:
                try:
                    new_rx = formula_fn(rx, ry, rz)
                except Exception as e:
                    self._log(tr("뼈방향 오프셋 {p0}: 공식 {p1} 계산 실패: {p2}", p0=ctrl, p1=i, p2=e))
                    return
                cmds.setAttr(f"{ctrl}.rotateX", new_rx)
                self._log(tr("뼈 방향 배치 사용자 지정 회전 오프셋: {p0}.rotateX = {p1}", p0=ctrl, p1=new_rx))
                cmds.select(ctrl)
                cmds.makeIdentity(ctrl, apply=True, translate=False,
                                  rotate=True, scale=False, normal=False)
                return

        self._log(tr("뼈방향 오프셋 {p0}: 조건 {p1}개 전부 안 맞음 — 적용 없이 건너뜀", p0=ctrl, p1=len(rules)))

    _SPINE_AXIS_TABLE = {
        ("+X", "-Y"): dict(vector=(0,-90,-90),   rot1=(90,0,0),    rot2=None,           rot3=None, extra_ops=[((-180,0,0),True,False)],                                        pelvis_extra=[((0,180,0),True,True)]),
        ("+X", "+Y"): dict(vector=(0,-270,-90),  rot1=(90,0,0),    rot2=None,           rot3=None, extra_ops=[((-180,-180,0),True,False),((-180,-180,90),False,True)],         pelvis_extra=[((0,0,180),True,True)]),
        ("+X", "+Z"): dict(vector=(0,-180,-90),  rot1=(90,0,0),    rot2=None,           rot3=None, extra_ops=[((-180,0,-180),True,True)],                                      pelvis_extra=[((90,180,0),True,True),((-90,0,0),True,False)]),
        ("+X", "-Z"): dict(vector=(0,0,-90),     rot1=(90,0,0),    rot2=None,           rot3=None, extra_ops=[((-180,0,-180),True,False),((-180,-90,90),False,True)],          pelvis_extra=[((-90,180,0),True,True),((90,0,90),True,False)]),
        ("+Y", "-Z"): dict(vector=(0,0,0),       rot1=(0,0,-90),   rot2=(-180,-180,-180),rot3=None,extra_ops=[],                                                               pelvis_extra=[((-90,-180,-180),True,False),((180,90,0),False,True)]),
        ("+Y", "+Z"): dict(vector=(0,-180,0),    rot1=(0,0,-90),   rot2=(-180,0,-180),  rot3=None, extra_ops=[],                                                               pelvis_extra=[((-90,-180,-180),True,False),((0,-90,-180),False,True)]),
        ("+Y", "+X"): dict(vector=(0,-90,0),     rot1=(90,0,0),    rot2=(-90,0,0),      rot3=None, extra_ops=[],                                                               pelvis_extra=[((-180,90,90),True,False),((0,-180,-180),False,True)]),
        ("+Y", "-X"): dict(vector=(0,-270,0),    rot1=(90,0,0),    rot2=(-90,0,-180),   rot3=None, extra_ops=[],                                                               pelvis_extra=[((-180,-90,-90),True,False),((0,0,-180),False,True)]),
        ("+Z", "+Y"): dict(vector=(90,0,0),      rot1=(90,0,0),    rot2=(0,0,-90),      rot3=None, extra_ops=[],                                                               pelvis_extra=[((180,90,0),True,True)]),
        ("+Z", "-Y"): dict(vector=(90,0,180),    rot1=(90,0,0),    rot2=(0,180,-90),    rot3=None, extra_ops=[],                                                               pelvis_extra=[((0,90,0),True,True)]),
        ("+Z", "-X"): dict(vector=(90,0,90),     rot1=(90,0,0),    rot2=(0,90,-90),     rot3=None, extra_ops=[],                                                               pelvis_extra=[]),
        ("+Z", "+X"): dict(vector=(90,0,270),    rot1=(90,0,0),    rot2=(0,-90,-90),    rot3=None, extra_ops=[],                                                               pelvis_extra=[]),
    }

    _VERTOR_DEFAULT = (0, -90, -90)





    # (COG orient, [(rot, for_preset, for_custom), ...])

    # (COG orient, [(combined_rot, for_preset, for_custom), ...])
    _X_UP_CTRL_EXTRA_OPS_TABLE = [
        ((-90.0, -90.0, -90.0), [((-180.0,   0.0,   0.0), True,  False)]),

        ((  0.0, -90.0,   0.0), [((-180.0,-180.0,   0.0), True,  False),
                                  ((-180.0,-180.0,  90.0), False,  True)]),
        ((  0.0, -90.0, -90.0), [((-180.0,   0.0,-180.0), True,   True)]),
        ((180.0, -90.0, -90.0), [((-180.0,   0.0,-180.0), True,   True)]),
        ((-90.0, -90.0,   0.0), [((-180.0,   0.0,   0.0), True,  False),
                                  ((-180.0,  90.0,  90.0), False,  True)]),
        (( 90.0, -90.0,   0.0), [((-180.0,   0.0,-180.0), True,  False),
                                  ((-180.0, -90.0,  90.0), False,  True)]),
    ]


    _X_UP_PELVIS_EXTRA_TABLE = [
        ((-90.0, -90.0, -90.0), [((  0.0, 180.0,   0.0), True, True)]),
        ((  0.0, -90.0,   0.0), [((  0.0,   0.0, 180.0), True, True)]),
        ((  0.0, -90.0, -90.0), []),
        ((180.0, -90.0, -90.0), []),
        ((-90.0, -90.0,   0.0), [(( 90.0, 180.0,   0.0), True, True),

                                   ((-90.0,   0.0,   0.0), True, False)]),
        (( 90.0, -90.0,   0.0), [((-90.0, 180.0,   0.0), True, True),
                                   (( 90.0,   0.0,  90.0), True, False)]),
    ]











    # (COG orient, rot1, rot2, None, None, None)








    # (COG orient, [(rot(rx,ry,rz), for_preset, for_custom), ...])



    _Z_UP_PELVIS_EXTRA_TABLE = [
        ((  0.0,  0.0,   0.0), [
            ((180.0,  90.0,  0.0), True, True),
        ]),
        ((  0.0,  0.0,-180.0), [
            ((  0.0,  90.0,  0.0), True, True),
        ]),
        ((  0.0,  0.0, -90.0), [


        ]),
        ((  0.0,  0.0,  90.0), [


        ]),
    ]





    # (COG orient, (rotate_attr, value) | None)

    _Z_UP_LIMB_FREEZE_TABLE = [
        ((  0.0,  0.0,   0.0), ("rotateY", -90.0)),
        ((  0.0,  0.0,-180.0), ("rotateY",  90.0)),
        ((  0.0,  0.0, -90.0), ("rotateY", -90.0)),
        ((  0.0,  0.0,  90.0), ("rotateY", -90.0)),
    ]


    # target_rot (rx, ry, rz).




    # (COG orient, rot1, rot2_combined, None, None, None)




    # (COG orient, [(rot(rx,ry,rz), for_preset, for_custom), ...])


    _Y_UP_PELVIS_EXTRA_TABLE = [
        (( 90.0,  0.0,   0.0), [((-90.0,-180.0,-180.0), True,  False),
                                 ((180.0,  90.0,   0.0), False,  True)]),
        (( 90.0,  0.0, 180.0), [((-90.0,-180.0,-180.0), True,  False),
                                 ((  0.0, -90.0,-180.0), False,  True)]),
        (( 90.0,  0.0,  90.0), [((-180.0,  90.0,  90.0), True,  False),
                                 ((  0.0,-180.0,-180.0), False,  True)]),
        (( 90.0,  0.0, -90.0), [((-180.0, -90.0, -90.0), True,  False),
                                 ((  0.0,   0.0,-180.0), False,  True)]),
    ]





    _MIN_SPINE_JOINTS_FOR_IK_SPLINE = 5

    def __init__(self):
        """인스턴스 초기화: 업벡터/COG JO 캐시, 생성 노드 목록 등 상태 변수 세팅."""
        self._nm = NamingConvention()
        self._created_nodes: List[str] = []
        self._log_fn           = None
        self._sections         = {}
        self._shape_selectors  = {}
        self._color_selectors  = {}
        self._sub_ctrl_checks  = {}
        self._orient_mode_combos = {}
        self._all_components   = []
        self._spine_axis_key   = None
        self._ctrl_target_rot  = (90.0, 0.0, 0.0)
        self._ctrl_target_rot2 = None
        self._ctrl_target_rot3 = None
        # side("L"/"R") -> [실제 발가락 뼈 short name, ...]
        # (_build_fk_chain에서 category=="toe" 처리 시 채워짐,
        # _build_leg_toe_fingers에서 읽어서 사용 — 뼈 이름을 임의로
        # 가정하지 않고 실제 스켈레톤에서 감지된 이름을 그대로 씀)
        self._leg_toe_finger_bones: Dict[str, List[str]] = {}
        # side("L"/"R") -> {"thigh": [실제 뼈, ...], "calf": [...]}
        # (_all_components 설정 직후 미리 스캔해서 채움)
        self._leg_twist_bones: Dict[str, Dict[str, List[str]]] = {}
        self._arm_twist_bones: Dict[str, Dict[str, List[str]]] = {}
        self._char_length      = 100.0
        self._cur_offset       = 1
        self._prev_chain_driver = None
        self._limb_axis_cache    = {}  # {side: (primary, secondary)}
        self._apply_color_key  = "spine"
        self._cog_chain_driver = None
        self._pelvis_chain_driver = None
        # root-pelvis 계층(COG 뼈 자체가 없는 스켈레톤)에서, Pelvis가
        # "전신을 한 덩어리로 움직이는 역할"과 "진짜 골반만의 미세한
        # 움직임"을 한 몸에 떠안는 문제를 해결하기 위한 옵션 —
        # 켜면 뼈 없이 COG_CTRL(+옵션으로 COG_sub_CTRL)을 순수
        # CTRL 계층으로 "빌려와" Pelvis 뼈 위치에 배치하고, Pelvis/
        # spine이 이 COG를 통해 구동되게 만든다. UI가 매 빌드 시작
        # 시점에 덮어써준다.
        self._pelvis_cog_enabled = False
        self._pelvis_cog_sub_enabled = False
        # Master_Set_CTRL attr 배선(visibility connectAttr)이 참조할,
        # _build_root가 실제로 만든 Root/COG/Pelvis 그룹 이름 —
        # 계층 네이밍 방식(root_cog/root_pelvis/master_root)에 따라
        # 실제 이름이 달라지니, 빌드 시점 값을 그대로 저장해둔다
        #. 해당 컴포넌트가 없으면 None 그대로.
        self._root_ctrl_grp_name = None
        self._root_sub_ctrl_grp_name = None
        self._cog_ctrl_grp_name = None
        self._cog_sub_ctrl_grp_name = None
        self._pelvis_ctrl_grp_name = None
        self._pelvis_sub_ctrl_grp_name = None
        # 그룹(*_CTRL_GRP)뿐 아니라 컨트롤러 자체(*_CTRL) 이름도
        # 저장한다 — 채널 잠금(_build_spine_channel_lock)이 대소문자
        # 하드코딩("pelvis_CTRL")으로 조용히 스킵되던 버그가 있었다
        # — 실제 이름을 그대로 재사용한다.
        self._root_ctrl_name = None
        self._cog_ctrl_name = None
        self._pelvis_ctrl_name = None
        self._root_sub_ctrl_name = None
        self._pelvis_sub_ctrl_name = None
        self._cog_sub_ctrl_name = None
        # Skeleton Analyzer 계층 검사(HierarchyCheckResult.is_mixamo)
        # 결과를 그대로 전달받는 플래그 — ctrl_builder.py 자체엔
        # 이 정보가 원래 없었는데(Skeleton Analyzer 쪽에만 있었음),
        # Mixamo 전용 실험적 분기(ikHandle 생성 순서 등)를 위해
        # build() 파라미터로 새로 배관한다. UI가 매 빌드 시작
        # 시점에 덮어써준다.
        self._is_mixamo = False
        # Plugin Setting의 "가이드 로케이터 함께 지우기" 토글값. UI가
        # 매 빌드 시작 시점에 덮어써주지만, 혹시 안 넘어오는 경우를
        # 대비해 기본값은 True(기존 동작 — 다 쓴 가이드는 지움).
        self._delete_guides_on_build = True
        # CTRL Build 탭의 Leg/Arm 컴포넌트 섹션 안 "IK 전환 어트리뷰트
        # 타입" 드롭다운값. {"leg_L": "Float", "arm_R": "Integer", ...}
        # 형태 — limb/side별로 각각 Float(double)/Integer(long)를
        # 고를 수 있다. UI가 매 빌드 시작 시점에 덮어써주지만, 혹시
        # 안 넘어오는 경우를 대비해 기본은 빈 딕셔너리(→ Float 취급).
        self._ik_transition_types = {}
        # Thigh/Calf/UpperArm/LowerArm IK CTRL 생성 여부 — Plugin
        # Setting "컨트롤러 설정"에서 각각 독립 토글(L/R 공용).
        # UI가 안 넘겨주면 기본 On(기존 동작 유지).
        self._thigh_ik_ctrl_enabled = True
        self._calf_ik_ctrl_enabled = True
        self._upperarm_ik_ctrl_enabled = True
        self._lowerarm_ik_ctrl_enabled = True
        # PoleVector_Visibility — Plugin Setting 전역 토글(L/R 공용).
        # UI가 안 넘겨주면 기본 Off.
        self._leg_pv_curve_enabled = False
        # IK_Softness 최댓값 — Leg/Arm 공용, 토글 없이 전역 값 하나.
        # UI가 안 넘겨주면 기존 하드코딩 기본값(20.0)으로 폴백.
        # IK_Softness 최댓값 — Leg/Arm 탭 각각 독립(side별 dict).
        # UI가 안 넘겨주면 빈 dict — 사용 시점에 기본값(20.0)으로 폴백.
        self._leg_ik_softness_max = {}
        self._arm_ik_softness_max = {}
        # side("L"/"R") -> {"enabled": bool, "upper_min"/"upper_max"/
        # "lower_min"/"lower_max": float}. UI가 빌드 시작 시점에
        # 덮어써주지만, 안 넘어오면 빈 딕셔너리(→ Length Offset
        # 자체를 비활성으로 취급 — 기본 Off).
        self._leg_length_offset_settings = {}
        # Arm 전용 — enabled(전역 토글)는 Leg와 공유하지만, upper/
        # lower min/max 값 자체는 Arm 탭에서 독립적으로 관리한다
        # (Leg 값을 그대로 빌려 쓰면 안 됨).
        self._arm_length_offset_settings = {}
        # IK Volume Offset — Limb Squash용, Length Offset과 완전히
        # 동일한 구조/기본값 원칙(UI가 안 넘어오면 비활성으로 취급).
        self._leg_volume_offset_settings = {}
        self._arm_volume_offset_settings = {}
        # Squash 활성화 — Limb Squash 전체(Squash 어트리뷰트 + ①②③
        # 노드 네트워크)를 게이팅하는 전역 플래그. UI가 안 넘어오면
        # 기본 Off(사용자가 명시적으로 켤 때만 적용, 예전엔 디폴트로 항상 켜져 있었음).
        self._squash_enabled = False
        # LockKnee/Elbow PV Scale 활성화 여부 — Plugin Setting의
        # "Limb 컨트롤러 설정" 전역 토글(L/R 공용). UI가 안 넘겨주면
        # 기본 Off.
        self._leg_lockknee_scaleblend_enabled = False
        # LockKnee ON 시 PV 기즈모 배율 — UI가 안 넘겨주면 기존
        # 하드코딩 기본값(2.0)으로 폴백.
        # side("L"/"R") -> 배율(float). UI가 안 넘겨주면 빈 dict —
        # 사용 시점에 기본값(2.0)으로 폴백.
        self._leg_lockknee_scaleblend_factors = {}
        # Arm 전용 — enabled는 위와 같은 전역 토글 공유, 배율 값은
        # Arm 탭에서 독립적으로 관리한다.
        self._arm_lockelbow_scaleblend_factors = {}
        # side("L"/"R") -> {실제 뼈 short name: 값(float)}. Leg 탭의
        # twist_ratio 인덱스 박스에서 사용자가 조정한 값. UI가 안
        # 넘겨주면 빈 dict — 지오메트리로 계산한 init_ratio를 그대로
        # 씀(_build_leg_twist의 C) FK Roll 섹션 참고).
        self._leg_twist_ratio_overrides = {}
        # Arm 전용 — Leg와 동일한 구조, 독립 저장.
        self._arm_twist_ratio_overrides = {}
        # 컨트롤러 채널 잠금 — Plugin Setting에서 넘어오는 값들의
        # 기본값(UI 연결 전/누락 시에도 안전하게 동작하도록).
        self._ctrl_lock_enabled = True
        self._clav_scale_lock_enabled = True
        self._finger_scale_lock_enabled = True
        self._arm_lowerfk_secondary_override = {}
        self._forefoot_scale_lock_enabled = True
        self._leg_calffk_secondary_override = {}
        self._pelvis_scale_lock_enabled = True
        self._spinefk_scale_lock_enabled = True
        self._neck_scale_lock_enabled = True
        self._head_scale_lock_enabled = True
        # Plugin Setting의 "계층 네이밍 방식" 선택값. "root_cog"/
        # "root_pelvis"/"master_root" 중 하나. UI가 매 빌드 시작
        # 시점에 덮어써주지만, 안 넘어오는 경우를 대비해 기본값은
        # "root_cog"(지금까지의 기존 동작 — 원본 조인트 이름 승계).
        # 실제 사용은 _resolve_tier_name()을 통해서만 이뤄진다.
        self._hierarchy_naming = "root_cog"
        self._spine_last_ctrl  = None







    _CTRL_SCALE_X = {
        "root":            0.239510,
        "cog":             0.089816,
        "cog_diamond":     0.119755,
        "pelvis_x":        0.059878,
        "pelvis_y":        0.023951,
        "pelvis_z":        0.047902,
        "spine":           0.089816,
        "head_main":       0.089816,
        "head_neck":       0.059878,
        "sub_ctrl_offset": 0.017963,
    }


    _LOG_LEVELS = ("정보", "진단", "경고", "오류")

    def _log(self, msg: str, level: str = "정보") -> None:
        """_log_fn 이 설정돼 있으면 UI 로그에, 아니면 print 로 출력.
        level: "정보"(기본)/"진단"/"경고"/"오류" — UI 쪽에서 색깔
        구분에 쓴다. 기존 호출부(level 인자 없음)는 전부 "정보"로
        처리되니 하위 호환에 문제없다. "경고"/"오류"는 빌드 완료 시
        요약 카운트에 집계된다."""
        if level not in self._LOG_LEVELS:
            level = "정보"
        if level in ("경고", "오류"):
            if not hasattr(self, "_log_counts"):
                self._log_counts = {"경고": 0, "오류": 0}
            self._log_counts[level] = self._log_counts.get(level, 0) + 1
        line = f"\u25b8 {msg}"
        if self._log_fn:
            try:
                self._log_fn(line, level)
            except TypeError:
                # 구버전 _log_fn(메시지 하나만 받는 콜백)과의 호환
                try:
                    self._log_fn(line)
                except Exception:
                    print(line)
            except Exception:
                print(line)
        else:
            print(line)

    def _compute_char_length(self, components: list) -> float:
        """









        """
        _FALLBACK_LENGTH = 167.0074

        root_pos = None
        head_pos = None

        for comp in components:
            if comp.comp_type == "root" and comp.notes not in ("COG", "pelvis"):
                root_pos = cmds.xform(comp.joints[0], q=True, ws=True, t=True)
            elif comp.comp_type == "root" and comp.notes == "COG" and root_pos is None:

                root_pos = cmds.xform(comp.joints[0], q=True, ws=True, t=True)
            elif comp.comp_type == "head":
                head_pos = cmds.xform(comp.joints[-1], q=True, ws=True, t=True)

        if root_pos is None or head_pos is None:
            self._log(tr("캐릭터 길이 계산 실패(Root/Head 없음) — 폴백값 {p0} 사용", p0=_FALLBACK_LENGTH))
            return _FALLBACK_LENGTH

        length = math.sqrt(sum((a - b) ** 2 for a, b in zip(root_pos, head_pos)))
        if length < 1e-6:
            return _FALLBACK_LENGTH

        self._log(tr("Root~Head 길이(L) = {p0:.4f}", p0=length))
        return length

    def _find_vector_offset(self, components: list) -> tuple:
        """spine_01 의 primary/secondary 축을 감지해 vector_null 값과
        ctrl rot 캐시를 설정한다. Root/COG 는 영향받지 않는다."""
        import maya.api.OpenMaya as om

        self._spine_axis_key   = None
        self._ctrl_target_rot  = (90.0, 0.0, 0.0)
        self._ctrl_target_rot2 = None
        self._ctrl_target_rot3 = None

        # spine_01 조인트 찾기
        spine_01 = None
        for comp in components:
            if comp.comp_type == "spine" and comp.joints:
                spine_01 = comp.joints[0]
                break

        if not spine_01 or not cmds.objExists(spine_01):
            self._log(tr("Spine spine_01 을 찾지 못해 폴백 벡터 {p0} 사용", p0=self._VERTOR_DEFAULT))
            return self._VERTOR_DEFAULT

        try:
            # 방식3(수동 지정) — 기하 계산(ax/bone) 자체를 건너뛰고,
            # 사용자가 고른 (primary, secondary)로 바로 key를 만들어
            # 테이블 조회로 직행한다. Leg/Arm과 완전히 같은 원리.
            _spine_method_override_check = getattr(self, "_spine_axis_method", "1")
            if _spine_method_override_check == "3":
                _override = getattr(self, "_spine_axis_override", None)
                if _override:
                    key = _override
                    self._spine_axis_key = key
                    self._log(tr("Spine spine_01 축 수동 지정(방식3): {p0}", p0=key))
                else:
                    self._log(
                        tr("Spine 축 판정 방식3(수동 지정)이 선택됐지만 "
                        "오버라이드 값이 없어 방식1로 폴백")
                    )
                    key = None
            else:
                key = None

            if key is None:
                # 월드 매트릭스 → 로컬 축 추출
                mat = cmds.getAttr(f"{spine_01}.worldMatrix[0]")
                # Maya 버전에 따라 [(16 floats)] 또는 [16 floats] 반환
                if mat and isinstance(mat[0], (list, tuple)):
                    mat = list(mat[0])
                m  = om.MMatrix(mat)
                ax = {
                    "X": om.MVector(m[0],  m[1],  m[2]).normal(),
                    "Y": om.MVector(m[4],  m[5],  m[6]).normal(),
                    "Z": om.MVector(m[8],  m[9], m[10]).normal(),
                }

                # 자식 방향 = primary
                child = (cmds.listRelatives(spine_01, children=True,
                                             type="joint") or [None])[0]
                if not child:
                    self._log(tr("Spine spine_01 자식 본 없음 → 폴백"))
                    return self._VERTOR_DEFAULT

                p0   = om.MVector(*cmds.xform(spine_01, q=True, ws=True, t=True))
                p1   = om.MVector(*cmds.xform(child,    q=True, ws=True, t=True))
                bone = (p1 - p0).normal()
                up   = om.MVector(0, 1, 0)

                dots  = {k: abs(bone * v) for k, v in ax.items()}
                pri   = max(dots, key=dots.get)
                pri_s = "+" if (bone * ax[pri]) > 0 else "-"

                rem   = {k: v for k, v in ax.items() if k != pri}
                # secondary 판정 기준 벡터 — Leg와 완전히 같은 원리,
                # Spine 전용 독립 토글(self._spine_axis_method)로
                # 관리한다(Leg와 같은 값이어야 한다는 보장이 없어서
                # 별도 설정으로 분리 — 3D에서는 뼈 하나의 위치 정보
                # 만으로 완벽한 정답을 계산할 수 없는 경우가 있어서,
                # 사용자가 직접 골라 시도해볼 수 있게 한다).
                if _spine_method_override_check == "2":
                    sec_ref = (bone ^ up).normal()
                else:
                    sec_ref = up
                sec   = max(rem, key=lambda k: abs(sec_ref * rem[k]))
                sec_s = "+" if (sec_ref * ax[sec]) > 0 else "-"

                key = (pri_s + pri, sec_s + sec)
                _fx = self._normalized_axis_key("spine")
                if _fx and _fx != key:
                    self._log(tr("Spine spine_01 축 {p0} 감지 → 정규화 규칙 고정 {p1}", p0=key, p1=_fx))
                    key = _fx
                self._spine_axis_key = key

            entry = self._SPINE_AXIS_TABLE.get(key)
            if not entry:
                self._log(tr("Spine spine_01 축 조합 {p0} 미정의 → 폴백", p0=key))
                return self._VERTOR_DEFAULT

            vec = entry["vector"]
            self._ctrl_target_rot  = entry["rot1"]
            self._ctrl_target_rot2 = entry["rot2"]
            self._ctrl_target_rot3 = entry["rot3"]

            # Mixamo 전용 — 감지된 key 자체는 정상적으로 ("+Y", "+Z")
            # 로 잘 나오지만(척추가 일자로 배치되어 있어도 이 조합
            # 판정까지는 문제없음), 이 조합의 표준 vector 값 그대로
            # 쓰면 Mixamo 척추 축 관례와 안 맞는다. vector 필드만
            # (0,0,0)으로 덮어쓰고, rot1/rot2/rot3/pelvis_extra는
            # 테이블 값 그대로 유지한다(직접 확인한 정답 —
            # 이전에 감지 자체를 건너뛰던 방식은 잘못된 접근이었다).
            if getattr(self, "_is_mixamo", False) and key == ("+Y", "+Z"):
                vec = (0.0, 0.0, 0.0)
                self._log(tr("Mixamo 분기 전용 spine 회전 테이블 적용"))

            self._log(
                tr("Spine spine_01 {p0} (방식{p1}) → 분기 오프셋 로딩: vector={p2}, rot1={p3}, rot2={p4}", p0=key, p1=_spine_method_override_check, p2=vec, p3=entry['rot1'], p4=entry['rot2'])
            )
            return vec

        except Exception as e:
            import traceback
            self._log(tr("Spine spine_01 축 감지 실패: {p0}", p0=e))
            self._log(traceback.format_exc())
            return self._VERTOR_DEFAULT




    def _get_limb_bone_names(self, limb: str, side: str) -> tuple:
        """_build_limb에서 저장해둔 실제 감지 뼈 이름(root/mid/end)을
        반환한다. limb은 "leg" 또는 "arm". 감지가 안 됐거나(예:
        _build_limb이 아직 실행 안 됨) 저장값이 None이면, 원래
        하드코딩되어 있던 기본값(thigh/calf/foot 또는 upperArm/
        foreArm/hand)으로 폴백한다 — 완전히 새 스켈레톤 명명 체계
        (UpperLeg/LowerLeg, arm/lowerArm/hand 등)에도 동적으로
        대응하기 위한 창구."""
        lr = side.lower()
        if limb == "leg":
            _default_root, _default_mid, _default_end = (
                f"thigh_{lr}", f"calf_{lr}", f"foot_{lr}")
        else:
            _default_root, _default_mid, _default_end = (
                f"upperArm_{lr}", f"foreArm_{lr}", f"hand_{lr}")
        root = getattr(self, f"_{limb}_root_bone_name_{side}", None) or _default_root
        mid = getattr(self, f"_{limb}_mid_bone_name_{side}", None) or _default_mid
        end = getattr(self, f"_{limb}_end_bone_name_{side}", None) or _default_end
        return root, mid, end

    def _get_limb_copybone_base_names(self, limb: str, side: str) -> tuple:
        """_get_limb_bone_names의 root/mid/end에 _strip_side_suffix를
        적용한, CopyBone_IK/FK 이름 구성에 바로 쓸 수 있는 베이스
        이름을 반환한다.

        주의 — 밑줄 개수: _strip_side_suffix("upperArm_l")은 "l"만
        떼고 밑줄은 안 떼서 "upperArm_"(끝에 밑줄 하나 남음)을
        반환한다. 그래서 조합할 땐 반드시 홑밑줄만 붙여야 한다:
        f"{root_base}_CopyBone_IK_{lr}" → "upperArm__CopyBone_IK_l"
        (실제 겹밑줄 결과, _build_limb_copy_bones가 실제로 만드는
        이름과 정확히 일치). 여기서 실수로 겹밑줄(f"{root_base}__CopyBone...")
        을 쓰면 "upperArm___CopyBone_IK_l"(밑줄 3개)이 되어 실제
        노드를 못 찾는 버그가 생긴다 — 실제로 한 번 발생했던 버그."""
        root, mid, end = self._get_limb_bone_names(limb, side)
        return (self._strip_side_suffix(root),
                self._strip_side_suffix(mid),
                self._strip_side_suffix(end))

    def _get_limb_guide_prefix(self, limb: str, side: str) -> str:
        """end(hand/foot 역할) 뼈 이름에서 측면 접미사를 뗀, PV_CTRL/
        Set_CTRL 이름 조합용 깨끗한 접두사를 반환한다("hand"/"foot"
        하드코딩을 대체). _get_limb_copybone_base_names와 달리 끝에
        남는 밑줄(_strip_side_suffix의 "thigh_l"→"thigh_" 관례)까지
        rstrip으로 정리한다 — 안 그러면 f"{prefix}_PV_..." 조합 시
        밑줄이 두 번 겹친다(CopyBone은 원래 겹밑줄이 정상 규칙이라
        이 정리를 안 함)."""
        _, _, end = self._get_limb_bone_names(limb, side)
        return self._strip_side_suffix(end).rstrip("_")

    # 정규화 리그의 축 조합(Custom은 chisa, 트위스트 컨트롤 정렬
    # 포함 기준). 스파인·허벅지는 뼈가 거의 수직이라 "월드 위" 기준 보조축 감지가
    # 기울기에 따라 뒤집혔다(chisa -Z, CosmoBunny +Z). 정규화가 같은 규칙으로 뼈를
    # 만드니 감지 대신 이 값을 쓴다. 수동 지정(방식 3)은 이보다 우선.
    # 정규화 리그의 축 조합 — core/rig_markers.NORMALIZED_AXIS_KEYS(③이 리그에 값으로도 저장한다)
    from .rig_markers import NORMALIZED_AXIS_KEYS as _NORMALIZED_AXIS_KEYS

    def _rig_source(self) -> str:
        """정규화 마커(rigSource) 값 — custom·tripo 등. 없으면 빈 문자열."""
        if getattr(self, "_rig_source_cache", None) is None:
            src = ""
            for _p in cmds.ls("*.rigSource", recursive=True) or []:
                try:
                    src = str(cmds.getAttr(_p) or "")
                    break
                except Exception:  # noqa: BLE001
                    pass
            self._rig_source_cache = src
        return self._rig_source_cache

    def _normalized_axis_key(self, part: str, side=None):
        """정규화 축 고정값. ③이 리그에 저장한 값(rbSpinePrimaryAxis 등)이 먼저, 없으면 rigSource 표."""
        try:
            from .rig_markers import stored_axis_key
            k = stored_axis_key(part, side)
        except Exception:  # noqa: BLE001
            k = None
        if k:
            return k
        tbl = self._NORMALIZED_AXIS_KEYS.get(self._rig_source())
        if not tbl:
            return None
        return tbl.get((part, side.upper() if side else None))

    def _detect_joint_axis_independent(self, joint: str, method: str = "1",
                                       force_parent_direction: bool = False):
        """관절 하나의 primary/secondary 축을, 자기 자신을 기준으로
        완전히 독립적으로 감지한다(체인 뿌리 값을 broadcast하지
        않음). Plugin Setting의 "Limb 관절별 독립 축 감지 활성화"
        토글이 켜졌을 때만 쓰이는 신규 경로(실제로 발견된
        문제 — 관절마다 로컬 축이 다른 스켈레톤에서 체인 뿌리 기준
        단일 축을 그대로 쓰면 LockElbow/Squash/hand_Set_CTRL 회전
        등이 전부 틀어짐).

        Primary 감지:
          - force_parent_direction=True → 자식이 있어도 무조건
            "부모→자기" 방향을 쓴다(Pelvis, 단일 Neck, Head처럼
            "자기→자식" 방향이 부정확하거나 자기 자신과 무관한
            다른 카테고리의 방향을 그대로 복제해버리는 경우를
            위한 것).
          - 그 외 자식이 1개 이상 → 각 자식마다 "자기→자식" 방향과
            자기 로컬 축 사이 dot(정렬 확신도)를 계산해서, dot가
            가장 높은 자식을 선택 — 실제 데이터로 검증 완료
            (hand_l에서 엄지 대신 4손가락이 자동으로 이김;
            upperArm_l에서 twist/부속 뼈 대신 foreArm_l이 이김).
          - 자식이 0개(toe_end 등) → "부모→자기" 방향으로 폴백.
          - 부모도 없음(극단적 예외) → None, None 반환.

        Secondary 감지: 기존 방식(월드업 투영, method="2"면
        side_vec) 그대로 재사용 — 자기 자신의 새 primary+로컬 축
        기준으로 계산.

        Returns:
            (primary, secondary) 튜플, 실패 시 (None, None).
        """
        import maya.api.OpenMaya as om

        if not cmds.objExists(joint):
            return None, None

        try:
            mat = cmds.getAttr(f"{joint}.worldMatrix[0]")
            if mat and isinstance(mat[0], (list, tuple)):
                mat = list(mat[0])
            m = om.MMatrix(mat)
            ax = {
                "X": om.MVector(m[0], m[1], m[2]).normal(),
                "Y": om.MVector(m[4], m[5], m[6]).normal(),
                "Z": om.MVector(m[8], m[9], m[10]).normal(),
            }
            pos_self = om.MVector(*cmds.xform(joint, q=True, ws=True, t=True))

            children = [] if force_parent_direction else (cmds.listRelatives(
                joint, children=True, type="joint", fullPath=True) or [])

            bone = None
            if children:
                _best_dot = -1.0
                _best_bone = None
                for _c in children:
                    _pos_c = om.MVector(*cmds.xform(_c, q=True, ws=True, t=True))
                    _b = (_pos_c - pos_self).normal()
                    _d = max(abs(_b * v) for v in ax.values())
                    if _d > _best_dot:
                        _best_dot = _d
                        _best_bone = _b
                bone = _best_bone
            else:
                parent = cmds.listRelatives(joint, parent=True, fullPath=True)
                if parent:
                    pos_parent = om.MVector(
                        *cmds.xform(parent[0], q=True, ws=True, t=True))
                    bone = (pos_self - pos_parent).normal()

            if bone is None:
                self._log(tr("관절별 축 감지: {p0}의 자식/부모 모두 없음 → 실패", p0=joint))
                return None, None

            up = om.MVector(0, 1, 0)
            dots = {k: abs(bone * v) for k, v in ax.items()}
            pri = max(dots, key=dots.get)
            pri_s = "+" if (bone * ax[pri]) > 0 else "-"

            rem = {k: v for k, v in ax.items() if k != pri}
            if method == "2":
                sec_ref = (bone ^ up).normal()
            else:
                sec_ref = up
            sec = max(rem, key=lambda k: abs(sec_ref * rem[k]))
            sec_s = "+" if (sec_ref * ax[sec]) > 0 else "-"

            return pri_s + pri, sec_s + sec

        except Exception as e:
            import traceback
            self._log(tr("관절별 축 감지 실패({p0}): {p1}", p0=joint, p1=e))
            self._log(traceback.format_exc())
            return None, None



    def _get_ctrl_target_rot(self, key=None) -> tuple:
        """key로 rot1 반환. key를 안 넘기면 캐시된 spine_01 축 감지
        결과(기존 동작)로 폴백한다."""
        if key is not None:
            _entry = self._get_spine_table_entry_for_key(key)
            return _entry.get('rot1', (90.0, 0.0, 0.0))
        return getattr(self, '_ctrl_target_rot',  (90.0, 0.0, 0.0))

    def _get_ctrl_target_rot2(self, key=None) -> Optional[tuple]:
        """key로 rot2 반환. key를 안 넘기면 캐시된 값(기존 동작)."""
        if key is not None:
            return self._get_spine_table_entry_for_key(key).get('rot2', None)
        return getattr(self, '_ctrl_target_rot2', None)

    def _get_ctrl_target_rot3(self, key=None) -> Optional[tuple]:
        """key로 rot3 반환. key를 안 넘기면 캐시된 값(기존 동작)."""
        if key is not None:
            return self._get_spine_table_entry_for_key(key).get('rot3', None)
        return getattr(self, '_ctrl_target_rot3', None)

    def _get_ctrl_target_rot4(self, key=None) -> Optional[tuple]:
        """캐시된 rot4 반환 (현재 미사용)."""
        return None

    def _get_ctrl_target_rot5(self, key=None) -> Optional[tuple]:
        """캐시된 rot5 반환 (현재 미사용)."""
        return None

    def _get_x_up_ctrl_extra_ops(self, key=None):
        """key로 X업벡터 extra_ops 반환. key를 안 넘기면 spine_01
        기준 브로드캐스트 값(기존 동작)으로 폴백한다."""
        if key is None:
            key = getattr(self, '_spine_axis_key', None)
        entry = self._SPINE_AXIS_TABLE.get(key, {})
        return entry.get('extra_ops', [])





    def _get_color_rgb(self, key: str, fallback_index: int):
        """


        """
        cs = self._color_selectors.get(key)
        if not cs:
            return None
        hex_color = cs.get_color().lstrip("#")
        if len(hex_color) != 6:
            return None
        r = int(hex_color[0:2], 16) / 255.0
        g = int(hex_color[2:4], 16) / 255.0
        b = int(hex_color[4:6], 16) / 255.0
        return (r, g, b)

    def _apply_color(self, ctrl: str, key: str, fallback_index: int):
        """


        """
        rgb = self._get_color_rgb(key, fallback_index)
        shapes = cmds.listRelatives(ctrl, shapes=True) or []
        for s in shapes:
            cmds.setAttr(f"{s}.overrideEnabled", True)
            if rgb:
                cmds.setAttr(f"{s}.overrideRGBColors", True)
                cmds.setAttr(f"{s}.overrideColorR", rgb[0])
                cmds.setAttr(f"{s}.overrideColorG", rgb[1])
                cmds.setAttr(f"{s}.overrideColorB", rgb[2])
            else:
                cmds.setAttr(f"{s}.overrideColor", fallback_index)

    def _guide_pos(self, guide_locator_name: str, fallback_jnt: str) -> list:
        """







        """
        if cmds.objExists(guide_locator_name):
            return cmds.xform(guide_locator_name, q=True, ws=True, t=True)
        return cmds.xform(fallback_jnt, q=True, ws=True, t=True)

    def _delete_guide_group(self, group_name: str) -> None:
        """다 쓴 가이드 로케이터(를 담은 그룹)를 정리한다.

        Plugin Setting의 "가이드 로케이터 함께 지우기" 토글이 꺼져
        있으면(self._delete_guides_on_build == False) 건너뛴다 —
        가이드를 남겨서 다음 빌드 때 재사용할 수 있게 하는 옵션.
        """
        if not getattr(self, "_delete_guides_on_build", True):
            return
        if cmds.objExists(group_name):
            cmds.delete(group_name)

    def _lock_hide_scale_vis(self, ctrl: str) -> None:
        """



        """
        for attr in ("sx", "sy", "sz", "v"):
            cmds.setAttr(f"{ctrl}.{attr}", keyable=False, channelBox=True)
            cmds.setAttr(f"{ctrl}.{attr}", lock=True)
            cmds.setAttr(f"{ctrl}.{attr}", keyable=False, channelBox=False)

    def _add_global_scale_attr(self, ctrl: str) -> None:
        """




        """
        cmds.addAttr(ctrl, longName="Global_Scale", attributeType="double",
                     min=0.001, defaultValue=1)
        cmds.setAttr(f"{ctrl}.Global_Scale", edit=True, keyable=True)
        for axis in ("X", "Y", "Z"):
            cmds.connectAttr(f"{ctrl}.Global_Scale", f"{ctrl}.scale{axis}", force=True)
        # 글로벌 스케일 끔 — 속성은 두되 1로 잠그고 숨긴다. 이 속성을
        # 쓰는 수십 곳(스트레치·Prt·그룹)은 그대로 두고 값만 1로 고정돼 안전하다.
        if not getattr(self, "_global_scale_on", True):
            cmds.setAttr(f"{ctrl}.Global_Scale", 1.0)
            cmds.setAttr(f"{ctrl}.Global_Scale", lock=True, keyable=False, channelBox=False)

    def _connect_global_scale_to_group(self, grp: str) -> None:
        """



        """
        if not self._global_scale_ctrl:
            return
        _src = f"{self._global_scale_ctrl}.Global_Scale"
        for axis in ("X", "Y", "Z"):
            _dst = f"{grp}.scale{axis}"
            # 이미 연결되어 있으면 건너뛴다 — force=True로 다시
            # 걸어도 기능상 안전하지만(멱등), 같은 공용 노드가
            # L/R 양쪽에서 호출될 때 Maya가 "already connected"
            # 경고를 반복해서 띄우는 게 지저분해서, 조용히 넘어가게
            # 방어한다.
            if cmds.isConnected(_src, _dst):
                continue
            cmds.connectAttr(_src, _dst, force=True)

    def _get_or_create_bucket_grp(self, bucket_name: str) -> str:
        """Ctrl_GRP 아래 정리용 상위 버킷 그룹(L_ARM_GRP/L_LEG_GRP/
        R_ARM_GRP/R_LEG_GRP/ADDBONE_GRP/Set_CTRL_GRP)을 가져오거나,
        없으면 새로 만들어서 Ctrl_GRP에 직접 붙인다. 여러 컴포넌트가
        같은 버킷을 공유하므로(예: L_ARM_GRP 안에 clavicle/arm/
        T_arm/finger가 모두 들어감), 매번 존재 여부를 확인해서
        중복 생성을 막는다."""
        if not cmds.objExists(bucket_name):
            grp = cmds.group(empty=True, name=bucket_name)
            cmds.parent(grp, "Ctrl_GRP")
            self._created_nodes.append(grp)
        return bucket_name




    def _add_fk_rot_attrs(self, ctrl: str, key: str, need_mid: bool = True) -> None:
        """{키}_FK_Rx·Ry·Rz, _FK_R*_intensity, _weight_root·mid·tip — 없을 때만 추가."""
        def _attr(name, lo, hi, dv):
            if not cmds.attributeQuery(name, node=ctrl, exists=True):
                cmds.addAttr(ctrl, longName=name, attributeType="double",
                             minValue=lo, maxValue=hi, defaultValue=dv)
                cmds.setAttr(f"{ctrl}.{name}", edit=True, keyable=True)
        for ax in "xyz":
            _attr(f"{key}_FK_R{ax}", -180.0, 180.0, 0.0)
        for ax in "xyz":
            _attr(f"{key}_FK_R{ax}_intensity", 0.1, 3.0, 1.0)
        for nm, dv in (("root", 0.1), ("mid", 0.3), ("tip", 0.7)):
            if nm == "mid" and not need_mid:
                continue          # 유효 뼈 2개 체인뿐이면 r t만
            _attr(f"{key}_weight_{nm}", 0.0, 1.0, dv)


    @staticmethod
    def _chain_levels(js) -> list:
        """체인 뿌리로부터의 깊이(분기면 같은 깊이 공유). 짧은 이름이면 목록 순서."""
        if js and all(str(j).startswith("|") for j in js):
            return [sum(1 for k in js if k != j and j.startswith(k + "|")) for j in js]
        return list(range(len(js)))

    @classmethod
    def _chain_level_count(cls, js) -> int:
        lv = cls._chain_levels(js)
        return (max(lv) + 1) if lv else 0

    @staticmethod
    def _fk_weight_bucket(level: int, n: int) -> int:
        """깊이 level(0부터)이 root(0)·mid(1)·tip(2) 중 어느 칸인지. 깊이 개수 n:
        root ⌈n/3⌉, tip max(1, ⌊n/3⌋), mid 나머지 — 2: r t, 3: r m t, 4: r r m t,
        5: r r m m t, 6: r r m m t t, 7: r r r m m t t."""
        root = -(-n // 3)
        tip = max(1, n // 3)
        mid = max(0, n - root - tip)
        if level < root:
            return 0
        if level < root + mid:
            return 1
        return 2








    def _build_component(self, comp, shapes: dict):
        """컴포넌트 타입(root/spine/head/limb 등)에 따라 빌드 함수 분기."""
        self._cur_offset = self._get_offset_count(comp)

        t = comp.comp_type
        if t == "root":
            self._build_root(comp, shapes)
        elif t == "spine":
            self._build_spine(comp, shapes)
        elif t == "head":
            self._build_head(comp, shapes)
        elif t == "limb":
            self._build_limb(comp, shapes)
        elif t == "hand":
            self._build_hand(comp, shapes)
        elif t == "finger":
            self._build_fk_chain(comp, shapes, "finger")
        elif t == "foot":
            self._build_fk_chain(comp, shapes, "foot")
        elif t == "toe":
            self._build_fk_chain(comp, shapes, "toe")
        elif t == "twist":
            _ghost = getattr(self, "_ghost_twist_joints", set())
            _real = [j for j in comp.joints if j.split("|")[-1] not in _ghost]
            if not _real:
                self._log(tr("건너뜀: {p0}_{p1} — 트위스트 뼈에 스킨 웨이트가 없어 트위스트 없는 구조로 빌드", p0=comp.side, p1=comp.name))
            else:
                if len(_real) != len(comp.joints):
                    comp = copy.copy(comp)
                    comp.joints = _real
                self._build_fk_chain(comp, shapes, "twist")
        elif t == "extra":
            self._build_fk_chain(comp, shapes, "extra")
        elif t == "prop":
            self._build_prop(comp, shapes)
        else:
            self._log(tr("건너뜀: {p0} (미지원 타입)", p0=comp.prefix))


    #  Root / COG / Pelvis





    # 팔다리 리깅(오일러↔쿼터니언 변환)에 반드시 필요한 Maya 플러그인
    # 목록. 빌드 시작 시점에 자동으로 확인/로드된다.
    _REQUIRED_PLUGINS = ["quatNodes"]

    @staticmethod
    def _ensure_plugin_loaded(plugin_name: str) -> bool:
        """지정한 Maya 플러그인이 로드되어 있는지 확인하고, 안 되어
        있으면 자동으로 로드한다. quatNodes.mll처럼 eulerToQuat/
        quatToEuler 같은 쿼터니언 유틸리티 노드를 제공하는 플러그인이
        팔다리 리깅에 필수라, 사용자가 수동으로 Plug-in Manager에서
        켤 필요 없이 이 플러그인이 알아서 보장한다.

        Returns: 최종적으로 로드된 상태면 True, 실패하면 False.
        """
        try:
            if cmds.pluginInfo(plugin_name, query=True, loaded=True):
                return True
        except Exception:
            pass  # pluginInfo 자체가 실패하면(이름이 아예 안 알려진
                  # 경우 등) 아래에서 loadPlugin으로 다시 시도
        try:
            cmds.loadPlugin(plugin_name, quiet=True)
            return bool(cmds.pluginInfo(plugin_name, query=True, loaded=True))
        except Exception:
            return False

    # ════════════════════════════════════════════════
    #  계층 네이밍 방식(Hierarchy Naming Convention)
    # ════════════════════════════════════════════════
    #
    # 배경: 최상위 컨트롤러 2단계(root/COG 등)를 짓는 방식이 크게
    # 3가지 컨벤션으로 갈린다.
    #
    #   1) "root_cog"     — 제안된 방식. 1단계="root",
    #                        2단계="COG". COG가 허브가 되어 Spine과
    #                        Pelvis가 형제 관계로 갈리는 구조.
    #   2) "root_pelvis"  — 게임 엔진(언리얼/유니티) 표준. 1단계=
    #                        "root"(엔진이 요구하는 엄격한 anchor),
    #                        2단계="pelvis"(바이패드 전용 단일 노드).
    #   3) "master_root"  — 옛날 마야 파이프라인
    #                        (순수 DCC 렌더용, 엔진 익스포트를 고려
    #                        안 하던 시절) 컨벤션. 1단계="Master"
    #                        (애니메이터용 자유 오프셋 손잡이),
    #                        2단계="root".
    #
    # 함정: "root"라는 같은 단어가 컨벤션에 따라 서로 다른 물리적
    # 위치(계층상의 자리)를 가리킨다 — root_cog/root_pelvis에서는
    # "root"가 1단계(최상위)지만, master_root에서는 "root"가
    # 2단계(옛날 COG/Pelvis가 있던 자리)로 밀려난다. 이 혼동을
    # 피하려고, 코드 전체에서는 절대 "root"/"COG"/"Master" 같은
    # 실제 문자열로 직접 분기하지 않고, 항상 "tier1"(최상위 자리)/
    # "tier2"(그 아래 자리)라는 추상적인 "자리" 개념으로만 다룬다.
    # 실제 문자열은 오직 이 _resolve_tier_name() 함수 안,
    # _TIER_NAME_MAP 딕셔너리 한 곳에서만 결정된다 — 다른 곳에서
    # "root_sub_CTRL" 같은 문자열을 직접 하드코딩하는 걸 전부 걷어내고
    # 이 함수 호출로 교체하는 게 이번 리팩터링의 핵심이다.
    #
    # 동작 방식(승계 vs 덮어쓰기):
    #   - root_cog / root_pelvis: 사용자의 원본 스켈레톤 조인트
    #     이름을 그대로 승계한다(원본 조인트가 "root"면 컨트롤러도
    #     "root_CTRL" — 지금까지 해오던 방식 그대로, 변경 없음).
    #   - master_root: 원본 조인트 이름이 무엇이든 상관없이, 새로
    #     만들어지는 컨트롤러 이름만 강제로 "Master"/"root"로
    #     덮어쓴다. 원본 스켈레톤 조인트 자체는 절대 리네임하지
    #     않는다(오늘 하루 지켜온 원칙 — 원본은 안 건드리고 리그
    #     컨트롤러만 다룬다).
    #
    # UI 노출: Plugin Setting 탭에 "계층 네이밍 방식" 라디오로 노출.
    # Skeleton Analyzer의 컴포넌트 분석 결과(has_cog)에 따라 선택지
    # 자체가 갈린다 — COG 구조 스켈레톤이면 (root-COG / Master-root)
    # 둘만, Pelvis 구조 스켈레톤이면 (root-pelvis / Master-root)
    # 둘만 노출된다("Master+Pelvis" 조합은 존재하지 않으므로).

    # {방식 키: {tier1 이름, tier2 이름}} — 이 딕셔너리가 세 컨벤션의
    # 유일한 정의 지점이다. 새 컨벤션이 추가될 일이 있으면 여기만
    # 늘리면 된다.
    _TIER_NAME_MAP = {
        "root_cog":    {"tier1": "root",   "tier2": "COG"},
        "root_pelvis": {"tier1": "root",   "tier2": "Pelvis"},
        "master_root": {"tier1": "Master", "tier2": "root"},
    }

    def _resolve_tier_name(self, tier: str) -> str:
        """현재 선택된 계층 네이밍 방식(self._hierarchy_naming)을
        기준으로, tier1(최상위)/tier2(그 아래) 자리에 들어갈 실제
        이름 문자열을 반환한다.

        tier: "tier1" 또는 "tier2".

        이 함수가 계층 네이밍 관련 모든 하드코딩된 문자열의 유일한
        출처가 되어야 한다 — _build_root의 컨트롤러 생성, Head/Eye
        Follow의 "root_sub_CTRL"/"COG_sub_CTRL" 참조,
        _resolve_spine_parent_driver, Follow enum 텍스트 등 전부
        이 함수를 거쳐야 한다.
        """
        _mode = getattr(self, "_hierarchy_naming", "root_cog")
        _map = self._TIER_NAME_MAP.get(_mode, self._TIER_NAME_MAP["root_cog"])
        return _map.get(tier, "")

    def _resolve_global_scale_source(self):
        """Global_Scale 어트리뷰트를 가진 tier1(root/Master) 컨트롤러
        이름을 반환한다. 하드코딩된 "root_CTRL"을 직접 objExists로
        확인하던 지점이 4곳 있었는데(Spine_Set_Ctrl_GRP, Spine_
        CopyBone_GRP, IK Spline 두 곳), 계층 네이밍 방식이 Master-root
        면 실제 노드 이름이 "Master_CTRL"이라 전부 못 찾는 버그가
        있었다 — 이 헬퍼로 통일해서 한 곳에서만 관리한다.

        존재하지 않거나 Global_Scale 어트리뷰트가 없으면 None을
        반환한다(호출부에서 "찾지 못해 건너뜀" 로그를 남기면 됨).
        """
        _tier1_ctrl = f"{self._resolve_tier_name('tier1')}_CTRL"
        if cmds.objExists(_tier1_ctrl) and cmds.attributeQuery(
            "Global_Scale", node=_tier1_ctrl, exists=True,
        ):
            return _tier1_ctrl
        return None


    # skeleton_analyzer.py의 _END_PAT/_END_CAMEL_PAT와 완전히 같은
    # 정규식 — 두 모듈이 서로 임포트하지 않는 독립 구조라 여기
    # 그대로 복제했다. 한쪽만 고치면 다른 쪽이 놓치는 사고를 막으려면
    # 두 파일을 항상 같이 갱신해야 한다.
    _END_PAT       = re.compile(r"(?i)(?:^|[_.\s])end$")
    _END_CAMEL_PAT = re.compile(r"[a-z]E[Nn][Dd]$")

    def _find_end_bone_child(self, parent_bone: str):
        """parent_bone의 자식 중, 이름이 end본 패턴(_END_PAT/
        _END_CAMEL_PAT)에 매치되는 첫 번째 조인트를 찾아 반환한다.
        없으면 None.

        toe_end처럼 실제 뼈를 이름으로 직접 찾아 재활용하려는 지점
        에서, "toe_end_{lr}" 같은 정확 일치 하드코딩 대신 이 함수를
        쓰면 "ToeEnd"/"toeEnd"/"Toe_End" 등 표기 방식이 달라도 같은
        본으로 인식한다(실제로 지적된 문제 — CopyBone
        exists 체크가 정확 일치라 표기 변형을 못 잡던 버그)."""
        if not cmds.objExists(parent_bone):
            return None
        _children = cmds.listRelatives(
            parent_bone, children=True, type="joint", fullPath=False) or []
        for _c in _children:
            if self._END_PAT.search(_c) or self._END_CAMEL_PAT.search(_c):
                return _c
        return None


    def _add_transition_attr(self, ctrl: str, long_name: str,
                              min_val: float, max_val: float,
                              default_val: float, limb_key: str = "") -> None:
        """"전환용"(부드러운 블렌드 ↔ 딱 끊기는 스위치) 어트리뷰트를
        추가한다. CTRL Build 탭 Leg/Arm 섹션의 "IK 전환 어트리뷰트
        타입" 드롭다운(limb_key, 예: "leg_L"/"arm_R")에 따라
        double(Float, 부드러운 전환)이나 long(Integer, 딱 전환)
        타입으로 만든다 — 다리(Auto_Rotate/Stretch/Lock_knee)뿐
        아니라 앞으로 팔에 비슷한 전환용 어트리뷰트가 생겨도 이
        메서드 하나로 재사용한다."""
        _choice = self._ik_transition_types.get(limb_key, "Float")
        attr_type = "long" if _choice == "Integer" else "double"
        cmds.addAttr(ctrl, longName=long_name, attributeType=attr_type,
                     min=min_val, max=max_val, defaultValue=default_val)
        cmds.setAttr(f"{ctrl}.{long_name}", keyable=True)

    #  Spine






    def _rename_hierarchy(self, root_node: str, search: str, replace: str) -> str:
        """









        Returns:

        """
        descendants = cmds.listRelatives(
            root_node, allDescendents=True, type="joint", fullPath=True,
        ) or []
        uuids = cmds.ls(descendants, uuid=True) if descendants else []
        for uid in uuids:
            current = cmds.ls(uid, long=True)
            if not current:
                continue
            current_path = current[0]
            short = current_path.split("|")[-1]
            if search in short:
                cmds.rename(current_path, short.replace(search, replace))

        root_short = root_node.split("|")[-1]
        new_root_short = root_short.replace(search, replace) \
            if search in root_short else root_short
        if new_root_short != root_short:
            cmds.rename(root_node, new_root_short)
        return new_root_short





    def _duplicate_chain_as(self, chain_root_jnt: str, new_root_name: str) -> Optional[str]:
        """







        Returns:

        """
        if not cmds.objExists(chain_root_jnt):
            return None

        # 원본 뼈 자신 + 그 하위 전체(calf/foot/toe/ball 등)의
        # preferredAngle을 duplicate 전에 순서대로 저장해두고,
        # duplicate 직후 같은 순서로 복제본에 그대로 옮긴다 — 실제로 발견된 문제(thigh/calf는 원본 preferredAngle
        # 값을 유지하는데 foot/toe는 복제되면서 0,0,0으로 리셋되는
        # 현상)에 대한 보완책. 이름 매칭 대신 listRelatives 순서로
        # 짝짓는다 — cmds.duplicate(rr=True)가 자식 이름을 원본과
        # 다르게(번호를 붙여) 재명명할 수 있어서, 원본 하위 계층을
        # 순회한 순서와 복제된 하위 계층을 같은 방식으로 순회한
        # 순서가 위상적으로 동일하다는 점을 이용한다.
        _orig_chain_nodes = [chain_root_jnt] + (cmds.listRelatives(
            chain_root_jnt, allDescendents=True, type="joint", fullPath=True) or [])
        _orig_pref_angles = [
            cmds.getAttr(f"{_n}.preferredAngle")[0] for _n in _orig_chain_nodes
        ]

        cmds.select(chain_root_jnt, replace=True)
        dup_result = cmds.duplicate(rr=True)
        if not dup_result or not cmds.objExists(dup_result[0]):
            return None
        new_root = cmds.rename(dup_result[0], new_root_name)

        _dup_chain_nodes = [new_root] + (cmds.listRelatives(
            new_root, allDescendents=True, type="joint", fullPath=True) or [])
        if len(_dup_chain_nodes) == len(_orig_pref_angles):
            for _dn, _pa in zip(_dup_chain_nodes, _orig_pref_angles):
                for _axis, _v in zip(("X", "Y", "Z"), _pa):
                    _attr = f"{_dn}.preferredAngle{_axis}"
                    if cmds.objExists(_attr) and not cmds.getAttr(_attr, lock=True):
                        try:
                            cmds.setAttr(_attr, _v)
                        except Exception:
                            pass
        else:
            self._log(
                tr("CopyBone preferredAngle 복원: {p0} 원본({p1}개)과 복제본({p2}개) 개수가 달라 건너뜀", p0=chain_root_jnt, p1=len(_orig_pref_angles), p2=len(_dup_chain_nodes))
            )
        return new_root

    def _strip_side_suffix(self, short_name: str) -> str:
        """조인트/노드의 short name에서 측면 접미사(L/l/R/r 또는
        Left/Right 계열)를 뗀다. _build_limb_copy_bones가 CopyBone_IK/
        FK 이름을 지을 때 쓰던 로직을 그대로 클래스 메서드로 추출한
        것 — 다른 함수에서도 실제 감지된 뼈 이름 기준으로 CopyBone
        이름을 재구성할 때 재사용한다."""
        single_letter_tokens = ("L", "l", "R", "r")
        word_tokens = ("Left", "left", "LEFT", "Right", "right", "RIGHT")
        seps_with_delim = ("_", ".")

        for token in sorted(word_tokens, key=len, reverse=True):
            for sep in seps_with_delim + ("",):
                pat = f"{sep}{token}"
                if short_name.endswith(pat) and len(short_name) > len(pat):
                    return short_name[: -len(pat)]
        for token in single_letter_tokens:

                pat = f"{sep}{token}"
                if short_name.endswith(pat) and len(short_name) > len(pat):
                    return short_name[: -len(pat)]



        for token in sorted(word_tokens, key=len, reverse=True):
            for sep in seps_with_delim + ("",):
                pat = f"{token}{sep}"
                if short_name.startswith(pat) and len(short_name) > len(pat):
                    return short_name[len(pat):]
        for token in single_letter_tokens:
            for sep in seps_with_delim:
                pat = f"{token}{sep}"
                if short_name.startswith(pat) and len(short_name) > len(pat):
                    return short_name[len(pat):]

        return short_name

    def _build_limb_copy_bones(self, comp, build_fk: bool, build_ik: bool) -> None:
        """















            {originalShortName}__CopyBone_IK_{side}  (예: thigh__CopyBone_IK_l)
            {originalShortName}__CopyBone_FK_{side}  (예: thigh__CopyBone_FK_l)

            (strip_side_suffix가 "thigh_l"에서 "l"만 떼고 "_"는
            안 떼서, first_short가 "thigh_"로 끝에 언더스코어가
            남는다 — 그래서 겹언더스코어가 실제 결과다. Spine의
            spine_CopyBone_IK__01과 같은 규칙. 실측으로 확인됨.)
        """
        if not build_fk and not build_ik:
            return

        joints = comp.joints
        if not joints:
            return

        # 사이드가 있으면(L/R) 기존대로 "_l"/"_r" 접미사, 없으면
        # (Addbone처럼 좌우 구분 없는 뼈) 접미사 자체를 생략한다 —
        # "_c" 같은 인위적 폴백을 붙이지 않고 원본 이름 그대로 카피본
        # 형태로 만든다. skeleton_analyzer._guess_side()는 사이드를
        # 못 정하면 빈 문자열이 아니라 리터럴 "C"를 반환하므로,
        # "C"도 명시적으로 "사이드 없음"으로 취급해야 한다.
        side_lower = (comp.side.lower() if comp.side and comp.side.upper() != "C"
                     else "")
        _side_suffix = f"_{side_lower}" if side_lower else ""
        limb_label = comp.name[0].upper() + comp.name[1:] if comp.name else "Limb"
        parent_grp_name = f"{limb_label}_CopyBone_GRP"

        if not cmds.objExists("rig_GRP"):
            rig_grp = cmds.group(empty=True, name="rig_GRP")
            cmds.parent(rig_grp, "MainRig_GRP")
            self._created_nodes.append(rig_grp)
        else:


            rig_parent = cmds.listRelatives("rig_GRP", parent=True, fullPath=True)
            rig_parent_short = rig_parent[0].split("|")[-1] if rig_parent else ""
            if rig_parent_short != "MainRig_GRP" and cmds.objExists("MainRig_GRP"):
                cmds.parent("rig_GRP", "MainRig_GRP")

        # Addbone(extra)일 때만 Addbone_IK_offset 하위 구조로 정리
        # 한다 — Arm/Leg는 그대로 rig_GRP 바로 밑(기존 동작 유지,
        # 확인 완료).
        _copybone_parent = (
            self._resolve_addbone_ik_null_parent(comp)
            if comp.comp_type == "extra" else "rig_GRP"
        )
        if not cmds.objExists(parent_grp_name):
            parent_grp = cmds.group(empty=True, name=parent_grp_name)
            cmds.parent(parent_grp, _copybone_parent)
            self._created_nodes.append(parent_grp)
        else:



            cur_parent = cmds.listRelatives(parent_grp_name, parent=True, fullPath=True)
            cur_parent_short = cur_parent[0].split("|")[-1] if cur_parent else ""
            if cur_parent_short != _copybone_parent.split("|")[-1]:
                cmds.parent(parent_grp_name, _copybone_parent)

        first_short = self._strip_side_suffix(joints[0].split("|")[-1])


        orig_short_names = [j.split("|")[-1] for j in joints]

        def trim_to_limb_chain(dup_root: str) -> None:
            """









            """

            non_joint_descendants = cmds.listRelatives(
                dup_root, allDescendents=True, fullPath=True,
            ) or []
            joint_descendants = set(cmds.listRelatives(
                dup_root, allDescendents=True, type="joint", fullPath=True,
            ) or [])
            for node in non_joint_descendants:
                if node not in joint_descendants and cmds.objExists(node):
                    cmds.delete(node)






            cur = dup_root
            for idx in range(1, len(orig_short_names)):
                children = cmds.listRelatives(
                    cur, children=True, type="joint", fullPath=True,
                ) or []
                if not children:
                    break
                expected_name = orig_short_names[idx]
                next_jnt = None
                for child in children:
                    if child.split("|")[-1] == expected_name:
                        next_jnt = child
                        break
                if next_jnt is None:


                    for child in children:
                        if cmds.objExists(child):
                            cmds.delete(child)
                    return
                for child in children:
                    if child != next_jnt and cmds.objExists(child):
                        cmds.delete(child)
                cur = next_jnt



            last_children = cmds.listRelatives(
                cur, children=True, type="joint", fullPath=True,
            ) or []
            for child in last_children:
                if cmds.objExists(child):
                    cmds.delete(child)

        def make_chain(suffix_label: str) -> Optional[str]:
            """Spine 원본 체인을 복제해 suffix_label(IK/FK)로 이름 붙인 CopyBone 체인 생성."""
            new_root_name = f"{first_short}_CopyBone_{suffix_label}{_side_suffix}"
            if not cmds.objExists(joints[0]):
                self._log(tr("카피본 실패: 원본 조인트 없음 [{p0}]", p0=joints[0]))
                return None
            dup_root = self._duplicate_chain_as(joints[0], new_root_name)
            if not dup_root:
                self._log(tr("카피본 실패: duplicate 반환 None [{p0} → {p1}]", p0=joints[0], p1=new_root_name))
                return None



            trim_to_limb_chain(dup_root)





            descendants = cmds.listRelatives(
                dup_root, allDescendents=True, type="joint", fullPath=True,
            ) or []
            uuids = cmds.ls(descendants, uuid=True) if descendants else []
            for uid in uuids:
                current = cmds.ls(uid, long=True)
                if not current:
                    continue
                current_path = current[0]
                short = self._strip_side_suffix(current_path.split("|")[-1])
                new_short = f"{short}_CopyBone_{suffix_label}{_side_suffix}"
                cmds.rename(current_path, new_short)
            cmds.parent(dup_root, parent_grp_name)
            return dup_root

        if build_ik:
            ik_chain = make_chain("IK")
            if ik_chain:
                self._created_nodes.append(ik_chain)
        if build_fk:
            fk_chain = make_chain("FK")
            if fk_chain:
                self._created_nodes.append(fk_chain)

        self._log(
            tr("빌드: {p0} copy bone ({p1}, {p2}개 조인트, IK={p3}, FK={p4})", p0=comp.name, p1=comp.side, p2=len(joints), p3=build_ik, p4=build_fk)
        )





    #  Head / Neck









    #  Limb (arm / leg / clavicle)
















    @staticmethod
    def _axis_projection_toward(m16, origin, target):
        """월드 행렬(16개 값)의 X/Y/Z 축 중 origin→target 방향과 가장 잘
        맞는 축과, 그 축 위로 투영한 부호 있는 거리를 돌려준다.
        특정 축을 가정하지 않아서 오리엔트 규칙이 달라도 맞게 동작한다.
        (maya 없이 테스트할 수 있게 순수 계산만 한다.)"""
        d = [t - o for t, o in zip(target, origin)]
        best_axis, best_dot = "X", 0.0
        for axis, vec in (("X", m16[0:3]), ("Y", m16[4:7]), ("Z", m16[8:11])):
            n = sum(c * c for c in vec) ** 0.5 or 1.0
            dot = sum((c / n) * dc for c, dc in zip(vec, d))
            if abs(dot) > abs(best_dot):
                best_axis, best_dot = axis, dot
        return best_axis, best_dot





    def _follow_split(self, target: str, node: str) -> None:
        """target을 따라가되 위치·회전을 나눈다.
        위치: parentConstraint(skipRotate) — 대상이 늘어나면 위치도 같이 늘어난
        공간을 따라간다. 회전: orientConstraint — 대상 스케일을 무시해서 비균등
        스케일에도 회전이 깨끗하다. 스위치가 꺼지면 예전처럼 하나로."""
        _pc = cmds.parentConstraint(target, node, maintainOffset=True,
                                    skipRotate=["x", "y", "z"])[0]
        _oc = cmds.orientConstraint(target, node, maintainOffset=True)[0]
        self._created_nodes.extend([_pc, _oc])

    @staticmethod
    def _pc_weight_alias(pc: str, target: str) -> str:
        """parentConstraint에서 target의 가중치 속성 이름(예: lowerarm_l_FK_CTRLW0).
        대상 이름이 바뀌어도 맞게 찾도록 이름을 직접 조립하지 않고 조회한다."""
        targets = cmds.parentConstraint(pc, q=True, targetList=True) or []
        aliases = cmds.parentConstraint(pc, q=True, weightAliasList=True) or []
        short = target.split("|")[-1]
        for t, a in zip(targets, aliases):
            if t.split("|")[-1] == short:
                return a
        raise RuntimeError(tr("{p0}에서 {p1}의 가중치를 찾지 못함", p0=pc, p1=short))

    def _make_prt_aim(self, source: str, target: str) -> str:
        """source(Prt_loc 또는 AutoRotate 널) 바로 밑에 조준 널을 만들어 target을
        조준시키고, 그 널을 돌려준다(바인드 뼈의 orientConstraint 소스용).

        축은 하드코딩하지 않는다 — 바인드 자세에서 target을 향하는 실제 방향을
        널 로컬 벡터 그대로 aimVector로 쓰고, 업 벡터는 그 방향과 가장 수직인
        로컬 축을 source 기준(objectRotation)으로 지정한다. 그래서 바인드에서는
        조준 결과가 지금 회전과 같아 튀지 않고, source의 롤(AutoRotate 보정
        포함)도 그대로 따라간다. 방향을 못 구하면 source를 그대로 돌려준다."""
        p = cmds.xform(source, q=True, ws=True, rotatePivot=True)
        t = cmds.xform(target, q=True, ws=True, rotatePivot=True)
        d = [b - a for a, b in zip(p, t)]
        dl = math.sqrt(sum(v * v for v in d))
        if dl < 1e-6:
            self._log(tr("Prt Aim: {p0}와 {p1}이 겹쳐 조준 널을 만들지 않음", p0=source, p1=target),
                      level="경고")
            return source
        m = cmds.xform(source, q=True, ws=True, matrix=True)
        axes = []
        for i in range(3):
            v = m[i * 4:i * 4 + 3]
            ln = math.sqrt(sum(c * c for c in v)) or 1.0
            axes.append([c / ln for c in v])
        aim_vec = [sum(a * b / dl for a, b in zip(d, axes[i])) for i in range(3)]
        # 업 축 = 조준 방향과 가장 수직인 로컬 축. 조준이 정확히 한 축이면
        # 나머지 두 축이 똑같이 수직이라, 소수점 찌꺼기(-0.000/0.000)로 좌우가
        # Y/Z로 갈렸다. 차이가 아주 작으면 동점으로 보고 항상
        # 같은 순서(X → Y → Z 중 앞쪽)로 고른다.
        _m = min(abs(v) for v in aim_vec)
        up_i = next(i for i in range(3) if abs(aim_vec[i]) - _m < 1e-6)
        up_vec = [1.0 if i == up_i else 0.0 for i in range(3)]

        aim = cmds.group(empty=True, name=f"{source.split('|')[-1]}_Aim")
        self._created_nodes.append(aim)
        aim = cmds.parent(aim, source, relative=True)[0]
        _c = cmds.aimConstraint(target, aim, maintainOffset=False,
                                aimVector=aim_vec, upVector=up_vec,
                                worldUpType="objectrotation",
                                worldUpObject=source, worldUpVector=up_vec)[0]
        self._created_nodes.append(_c)
        self._log(tr("Prt Aim: {p0} → {p1} 조준 (로컬 조준 ({p2:.3f}, {p3:.3f}, {p4:.3f}), 업 {p5})", p0=source.split('|')[-1], p1=target, p2=aim_vec[0], p3=aim_vec[1], p4=aim_vec[2], p5='XYZ'[up_i]))
        return aim

    def _orient_bind(self, source: str, jnt: str) -> str:
        """스킨 뼈 회전 제약 — 기본 orientConstraint(maintainOffset, 보간 Shortest). 위치는 따로 pointConstraint.
        (부모 행렬에서 스케일을 빼는 방식은 조준 결과와 어긋나 아래 마디가 회전해 되돌렸다.)"""
        oc = cmds.orientConstraint(source, jnt, maintainOffset=True)[0]
        self._created_nodes.append(oc)
        cmds.setAttr(f"{oc}.interpType", 2)
        return oc

    def _aim_follow_scale(self, aim: str, jnt: str) -> None:
        """조준 축 = 바인드 조준 축 × 그 뼈의 scale(뼈 로컬 축별) — 조준 축이 뼈 축에서 비켜 있을 때
        (예: spine 끝 → 앞쪽에 있는 neck, 조준 (0, 0.963, 0.270)) 뼈를 한 축으로 늘리면 다음 마디가 그 축으로만
        밀려나 방향이 바뀌고, 고정된 조준 축을 맞추려 뼈가 기울었다. 조준 축도 같은 비율로 늘이면 밀려난 방향과
        정확히 같아 기울지 않는다. 조준 축이 뼈 축과 같으면 곱해도 방향이 그대로(결과 같음).
        조준 널은 바인드에서 뼈와 축이 같으므로(Prt_loc_local = 뼈 위치·방향) 뼈 scale 축을 그대로 곱한다.
        뼈 scale은 컨트롤·카피본에서 오고 회전과 무관해 순환이 없다."""
        if not aim or not jnt or not cmds.objExists(aim) or not cmds.objExists(jnt):
            return
        acs = cmds.listRelatives(aim, type="aimConstraint") or []
        if not acs:
            return
        ac = acs[0]
        av = list(cmds.getAttr(f"{ac}.aimVector")[0])
        md = cmds.createNode("multiplyDivide", name=f"{jnt.split('|')[-1]}_aimScale_md")
        self._created_nodes.append(md)
        cmds.setAttr(f"{md}.input1", av[0], av[1], av[2], type="double3")
        cmds.connectAttr(f"{jnt}.scale", f"{md}.input2", force=True)
        cmds.connectAttr(f"{md}.output", f"{ac}.aimVector", force=True)

    def _make_prt_rot_from_ctrls(self, prt_loc: str, fk_ctrl: str, ik_ctrl: str) -> str:
        """끝 마디(손) Prt_loc의 회전 전용 널 — 회전을 카피본 대신 FK/IK 컨트롤에서
        직접 받는다.

        늘어난 위팔 밑에서 아래팔 FK 카피본이 틀어지고, 손 카피본은 그 틀어진
        아래팔의 자식이라 또 틀어지는 연쇄가 있었다(진단: FK 컨트롤 0도 →
        FK 카피본 63도 → 바인드 손 33도). 손 FK 컨트롤과 IK 컨트롤은 늘어난
        뼈의 자식이 아니라서 이 오차가 생기지 않는다.

        orientConstraint는 대상이 여럿이어도 오프셋이 하나라 FK/IK 바인드
        방향 차이를 못 담는다 — 대상마다 오프셋을 갖는 parentConstraint를
        회전만(skipTranslate) 쓴다. 가중치는 Prt_loc의 parentConstraint
        가중치(FK W0 / IK W1)를 움직이는 연결을 그대로 받아 전환 비율이 같다.
        만들 수 없으면 prt_loc를 그대로 돌려준다."""
        pc_src = f"{prt_loc}_parentConstraint1"
        if not all(cmds.objExists(n) for n in (prt_loc, fk_ctrl, ik_ctrl, pc_src)):
            self._log(tr("Prt Rot: {p0} 회전 널을 만들 노드가 없어 건너뜀", p0=prt_loc), level="경고")
            return prt_loc

        def _weights(pc):
            aliases = cmds.parentConstraint(pc, q=True, weightAliasList=True) or []
            targets = cmds.parentConstraint(pc, q=True, targetList=True) or []
            return dict(zip(targets, aliases))

        def _pick(wmap, key):
            return next((a for t, a in wmap.items() if key in t), None)

        src_w = _weights(pc_src)
        fk_src_alias, ik_src_alias = _pick(src_w, "_FK"), _pick(src_w, "_IK")
        if not (fk_src_alias and ik_src_alias):
            self._log(tr("Prt Rot: {p0}의 FK/IK 가중치를 찾지 못해 건너뜀", p0=pc_src), level="경고")
            return prt_loc

        parent = (cmds.listRelatives(prt_loc, parent=True, fullPath=True) or [None])[0]
        rot = cmds.group(empty=True, name=f"{prt_loc}_Rot")
        self._created_nodes.append(rot)
        if parent:
            rot = cmds.parent(rot, parent, relative=True)[0]
        cmds.matchTransform(rot, prt_loc)
        pc = cmds.parentConstraint(fk_ctrl, ik_ctrl, rot, maintainOffset=True,
                                   skipTranslate=["x", "y", "z"])[0]
        self._created_nodes.append(pc)
        new_w = _weights(pc)
        for key, src_alias in (("FK", fk_src_alias), ("IK", ik_src_alias)):
            ctrl = fk_ctrl if key == "FK" else ik_ctrl
            dst_alias = new_w.get(ctrl) or _pick(new_w, ctrl)
            src = cmds.listConnections(f"{pc_src}.{src_alias}", source=True,
                                       destination=False, plugs=True) or []
            if src:
                cmds.connectAttr(src[0], f"{pc}.{dst_alias}", force=True)
            else:
                cmds.setAttr(f"{pc}.{dst_alias}", cmds.getAttr(f"{pc_src}.{src_alias}"))
        self._log(tr("Prt Rot: {p0} 회전 ← {p1}(FK) / {p2}(IK), 가중치는 Prt_loc와 같은 IKFK 연결", p0=prt_loc, p1=fk_ctrl, p2=ik_ctrl))
        return rot

    def _place_stretch_end_orient(self, loc: str, root: str, mid: str, end: str,
                                  tag: str) -> None:
        """IK 스트레치 분모용 끝 orient 로케이터 배치(A안).

        회전은 지금처럼 끝 뼈에 맞추고(거리 노드는 위치만 쓴다), 위치는
        시작 뼈에서 끝 뼈 방향으로 "뼈 길이 합"만큼 떨어진 점 — 팔을 쭉 폈을 때의 끝 위치 — 에 둔다. 그러면 기존
        distance_orient 노드가 그대로 뼈 길이 합을 재고, 로케이터가 rig_GRP
        밑이라 Global Scale도 지금처럼 따라간다. 노드 구성은 바뀌지 않는다."""
        cmds.matchTransform(loc, end)
        p0 = cmds.xform(root, q=True, ws=True, t=True)
        p1 = cmds.xform(mid, q=True, ws=True, t=True)
        p2 = cmds.xform(end, q=True, ws=True, t=True)
        d = [b - a for a, b in zip(p0, p2)]
        straight = math.sqrt(sum(v * v for v in d))
        chain = (math.sqrt(sum((b - a) ** 2 for a, b in zip(p0, p1)))
                 + math.sqrt(sum((b - a) ** 2 for a, b in zip(p1, p2))))
        if straight < 1e-6:
            self._log(tr("{p0} Stretch 기준 거리: 시작·끝 뼈가 겹쳐 있어 예전 방식 유지", p0=tag),
                      level="경고")
            return
        cmds.xform(loc, ws=True, t=[a + v / straight * chain for a, v in zip(p0, d)])
        self._log(tr("{p0} Stretch 기준 거리: 직선 {p1:.3f} → 뼈 길이 합 {p2:.3f}", p0=tag, p1=straight, p2=chain))



















    def _limb_stretch_ratio(self, kind: str, side: str, seg: str):
        """팔·다리 마디의 스트레치 비율 노드(트위스트와 같은 것). 트위스트가
        없어서 아직 없으면 같은 함수로 만든다. 없으면 None."""
        lr = side.lower()
        pre = "Arm" if kind == "arm" else "Leg"
        name = f"{pre}_{lr}_IK_Stretch_twist{'Upper' if seg == 'upper' else 'Lower'}_ratio"
        if not cmds.objExists(name):
            try:
                (self._build_arm_twist_stretch if kind == "arm"
                 else self._build_leg_twist_stretch)(side)
            except Exception as e:  # noqa: BLE001
                self._log(tr("Addbone 스트레치: {p0}({p1}) 비율 노드를 만들지 못함 — {p2}", p0=pre, p1=side, p2=e),
                          level="경고")
        return name if cmds.objExists(name) else None

    def _build_sub1_twist_roll(self, kind: str, side: str):
        """Sub_1 뿌리 밑 twistRoll 널 — 위 마디 트위스트의 기준(builder/twist_roll.py 설명).
        널.rotate[위 마디 축] = 중간 IK 컨트롤.rotate[롤 채널] × 부호 × Set_CTRL.IKFK. → 널 이름 또는 None."""
        from .builder.twist_roll import roll_channel
        lr = side.lower()
        root_name, mid_name, _e = self._get_limb_bone_names(kind, side)
        root_base, _mb, _eb = self._get_limb_copybone_base_names(kind, side)
        sub1_root = f"Sub_1_{root_base}_CopyBone_IK_{lr}"
        ik_mid = f"{mid_name}_IK_CTRL"
        set_ctrl = f"{self._get_limb_guide_prefix(kind, side)}_{lr}_Set_CTRL"
        if not (cmds.objExists(sub1_root) and cmds.objExists(root_name) and cmds.objExists(mid_name)):
            return None
        null = cmds.createNode("transform", name=f"Sub_1_{root_base}_twistRoll_{lr}", parent=sub1_root)
        self._created_nodes.append(null)
        for a in ("translate", "rotate"):
            cmds.setAttr(f"{null}.{a}", 0, 0, 0)
        if not (cmds.objExists(ik_mid) and cmds.objExists(f"{set_ctrl}.IKFK")):
            self._log(tr("{p0} 위 마디 트위스트({p1}): 중간 IK 컨트롤·IKFK가 없어 롤 전달 없이 위 마디만 따름",
                         p0=kind, p1=side))
            return null

        def rows(n):
            m = cmds.xform(n, q=True, ws=True, matrix=True)
            out = []
            for i in range(3):
                v = m[i * 4:i * 4 + 3]
                ln = (v[0] ** 2 + v[1] ** 2 + v[2] ** 2) ** 0.5 or 1.0
                out.append([c / ln for c in v])
            return out
        a = cmds.xform(root_name, q=True, ws=True, t=True)
        b = cmds.xform(mid_name, q=True, ws=True, t=True)
        d = [b[i] - a[i] for i in range(3)]
        ln = (d[0] ** 2 + d[1] ** 2 + d[2] ** 2) ** 0.5 or 1.0
        ci, ni, sign = roll_channel(rows(ik_mid), rows(null), [c / ln for c in d])
        ax = "XYZ"
        # 롤 × 부호 → × IKFK. 노드를 둘로 나눈다 — 한 노드 안에서 출력을 다른 채널 입력으로 되돌리면
        # Maya가 노드 단위로 사이클로 본다(값은 맞아도 경고·평가 순서 문제).
        md = cmds.createNode("multiplyDivide", name=f"Sub_1_{root_base}_twistRoll_sign_{lr}")
        self._created_nodes.append(md)
        cmds.connectAttr(f"{ik_mid}.rotate{ax[ci]}", f"{md}.input1X", force=True)
        cmds.setAttr(f"{md}.input2X", sign)
        mdl = cmds.createNode("multDoubleLinear", name=f"Sub_1_{root_base}_twistRoll_ikfk_{lr}")
        self._created_nodes.append(mdl)
        cmds.connectAttr(f"{md}.outputX", f"{mdl}.input1", force=True)
        cmds.connectAttr(f"{set_ctrl}.IKFK", f"{mdl}.input2", force=True)
        cmds.connectAttr(f"{mdl}.output", f"{null}.rotate{ax[ni]}", force=True)
        self._log(tr("{p0} 위 마디 트위스트({p1}): {p2}.rotate{p3} × {p4:+.0f} × IKFK → {p5}.rotate{p6} (아래 마디 영향 없음)",
                     p0=kind, p1=side, p2=ik_mid, p3=ax[ci], p4=sign, p5=null, p6=ax[ni]))
        return null

    def _limb_twist_driver(self, kind: str, side: str, which: str):
        """트위스트 prtLocal이 따라가는 것과 같은 드라이버(지정 —
        트위스트와 같은 구조). 팔·다리 모두: 중간 IK 컨트롤이 켜져 있으면
        Sub_1/Sub_2 카피본, 꺼져 있으면 실제 뼈(IKFK 최종 결과). 없으면 None."""
        lr = side.lower()
        root_name, mid_name, _e = self._get_limb_bone_names(kind, side)
        root_base, mid_base, _eb = self._get_limb_copybone_base_names(kind, side)
        # 위 마디 = Sub_1 뿌리 밑 twistRoll 널(있으면) — 트위스트 prtLocal과 같은 기준
        _roll = f"Sub_1_{root_base}_twistRoll_{lr}"
        _upper = _roll if cmds.objExists(_roll) else f"Sub_1_{root_base}_CopyBone_IK_{lr}"
        if kind == "arm":
            if getattr(self, "_lowerarm_ik_ctrl_enabled", False):
                d = (_upper if which == "upper"
                     else f"Sub_2_{mid_base}_CopyBone_IK_{lr}")
            else:
                # foreArm IK 컨트롤 꺼짐 — 실제 뼈(IKFK 최종 결과). 트위스트와 같음.
                d = root_name if which == "upper" else mid_name
        else:
            if getattr(self, "_calf_ik_ctrl_enabled", False):
                d = (_upper if which == "upper"
                     else f"Sub_2_{mid_base}_CopyBone_IK_{lr}")
            else:
                d = root_name if which == "upper" else mid_name
        return d if cmds.objExists(d) else None

    def _follow_seg_or_twist(self, seg_driver: str, twist_bone, prt: str) -> None:
        """애드본 stretch_prtLocal 추종. 보통은 마디 드라이버를 그대로 따라가고
        (parentConstraint), 트위스트 뼈에 붙은 애드본이면 위치는 마디 드라이버
        (skipRotate), 회전은 그 트위스트 뼈(orientConstraint — 트위스트 뼈의 주축
        스케일은 무시)로 나눈다. 트위스트 비틀림이 0이면 결과는 같다."""
        if not twist_bone or not cmds.objExists(twist_bone):
            self._created_nodes.append(
                cmds.parentConstraint(seg_driver, prt, maintainOffset=True)[0])
            return
        self._created_nodes.append(
            cmds.parentConstraint(seg_driver, prt, maintainOffset=True,
                                  skipRotate=["x", "y", "z"])[0])
        self._created_nodes.append(
            cmds.orientConstraint(twist_bone, prt, maintainOffset=True)[0])




    def _build_shared_global_scale(self) -> None:
        """Arm/Leg/Spine 어디에도 속하지 않는, 전역 공용 그룹의
        Global_Scale 연결을 모아 관리한다. 제공된 MEL
        스크립트(20-2/20-3)의 Set_CTRL_GRP/ADDBONE_GRP 반영."""
        for _grp in ("Set_CTRL_GRP", "ADDBONE_GRP", "PROP_GRP"):
            if cmds.objExists(_grp):
                self._connect_global_scale_to_group(_grp)

        self._log(tr("빌드: 공용 Global Scale 연결"))


    _FINGER_NAMES = ("thumb", "index", "middle", "ring", "pinky")






    def _shape_is_custom(self, key: str) -> bool:
        """그 셰이프 선택기가 '사용자 지정' 모드인지(기존 애드본 IK와 같은 판정)."""
        sel = self._shape_selectors.get(key)
        try:
            return bool(sel is not None and (sel.get_state() or {}).get("mode") == "custom")
        except Exception:  # noqa: BLE001
            return False





















    def _connect_limb_bind_segment_scale(self, kind: str, side: str,
                                         up_axis: str, lo_axis: str) -> None:
        """트위스트 구조에서 바인드 위·아래 마디(위팔·아래팔 / 허벅지·종아리)의
        IK측 스케일 주축을 구간 비율로(두 번째 시도, 팔에서
        검증: 트위스트와 차이 0, 사이클 없음. 다리도 같은 구조라 공용).

        트위스트 구조에선 바인드 뼈가 메인 IK 체인의 "팔 전체 스트레치" 하나만
        받아, foreArm IK 컨트롤로 팔꿈치를 옮기면 실제 구간(2.38·2.35배)보다
        덜 늘어났다(1.61배 — 진단). 첫 시도는 트위스트 비율(바인드 뼈 위치로
        잼)을 바인드 스케일에 넣어 사이클이 생겼다. 이번엔:
          분자 — 지금 구간 길이를 바인드 뼈에 의존하지 않는 점으로 잰다:
                 메인 IK 카피본 upperArm → (foreArm IK 컨트롤이 켜져 있으면
                 그 컨트롤, 아니면 메인 IK 카피본 foreArm) → 메인 IK 카피본 hand
          분모 — 트위스트의 distance_orient(바인드 위치에 고정된 로케이터끼리의
                 거리, 전역 스케일 반영)를 그대로 읽는다.
        트위스트 비율 노드는 건드리지 않고 별도 노드(bindSeg)를 만든다. 주축만
        바꾸고 나머지 축(스쿼시)은 지금 소스 그대로 둔다."""
        lr = side.lower()
        pre = "Arm" if kind == "arm" else "Leg"
        flag = "_lowerarm_ik_ctrl_enabled" if kind == "arm" else "_calf_ik_ctrl_enabled"
        root_name, mid_name, _end = self._get_limb_bone_names(kind, side)
        root_base, mid_base, end_base = self._get_limb_copybone_base_names(kind, side)
        p_up = f"{root_base}_CopyBone_IK_{lr}"
        p_end = f"{end_base}_CopyBone_IK_{lr}"
        p_mid = f"{mid_name}_IK_CTRL"
        if not (getattr(self, flag, False) and cmds.objExists(p_mid)):
            p_mid = f"{mid_base}_CopyBone_IK_{lr}"
        for _label, a, b, bone, axis in (("Upper", p_up, p_mid, root_name, up_axis),
                                         ("Lower", p_mid, p_end, mid_name, lo_axis)):
            _orient = f"{pre}_{lr}_IK_Stretch_twist{_label}_distance_orient"
            _sb = f"{bone}_IKFK_scale_blend"
            if not all(cmds.objExists(x) for x in (a, b, _orient, _sb)):
                self._log(tr("{p0} 구간 스케일: {p1} — 필요한 노드가 없어 건너뜀", p0=pre, p1=bone), level="경고")
                continue
            _cur = cmds.shadingNode("distanceBetween", asUtility=True,
                                    name=f"{pre}_{lr}_bindSeg{_label}_distance_current")
            cmds.connectAttr(f"{a}.worldMatrix[0]", f"{_cur}.inMatrix1", force=True)
            cmds.connectAttr(f"{b}.worldMatrix[0]", f"{_cur}.inMatrix2", force=True)
            _ratio = cmds.shadingNode("multiplyDivide", asUtility=True,
                                      name=f"{pre}_{lr}_bindSeg{_label}_ratio")
            cmds.setAttr(f"{_ratio}.operation", 2)
            cmds.connectAttr(f"{_cur}.distance", f"{_ratio}.input1X", force=True)
            cmds.connectAttr(f"{_orient}.distance", f"{_ratio}.input2X", force=True)
            self._created_nodes.extend([_cur, _ratio])
            _src = cmds.listConnections(f"{_sb}.color1", source=True,
                                        destination=False, plugs=True) or []
            if _src and _src[0].endswith(".scale"):
                _base = _src[0][:-len(".scale")]
                cmds.disconnectAttr(_src[0], f"{_sb}.color1")
                for _ch, _ax in zip("RGB", "XYZ"):
                    cmds.connectAttr(f"{_base}.scale{_ax}", f"{_sb}.color1{_ch}", force=True)
            cmds.connectAttr(f"{_ratio}.outputX",
                             f"{_sb}.color1{'RGB'['XYZ'.index(axis)]}", force=True)
            self._log(tr("{p0} 구간 스케일: {p1} IK측 {p2}축 ← {p3}~{p4} 거리 / 바인드 길이", p0=pre, p1=bone, p2=axis, p3=a.split('|')[-1], p4=b.split('|')[-1]))











    def _redirect_driven_channels(self, old_node: str, new_node: str,
                                   channels) -> None:
        """old_node의 각 채널(예: "scaleX")에 연결된 소스가 있으면,
        old_node에서 끊고 new_node의 같은 채널에 그대로 다시 연결
        한다(소스 유틸리티 노드는 재사용, 새로 안 만듦). 연결이
        없는 채널은 조용히 건너뛴다."""
        for ch in channels:
            _plug = f"{old_node}.{ch}"
            if not cmds.objExists(_plug):
                continue
            _srcs = cmds.listConnections(
                _plug, source=True, destination=False, plugs=True) or []
            for _src in _srcs:
                try:
                    cmds.disconnectAttr(_src, _plug)
                except Exception:
                    pass
                cmds.connectAttr(_src, f"{new_node}.{ch}", force=True)

    def _redirect_source_channels(self, old_node: str, new_node: str,
                                   channels) -> None:
        """_redirect_driven_channels와 정반대 방향 — old_node의 각
        채널(예: "scale")이 소스가 되어 다른 노드로 나가는 연결이
        있으면, 그 목적지들을 그대로 new_node의 같은 채널을 새
        소스로 다시 연결한다. foot_l_IKFK_scale_blend.color1처럼
        old_node.scale이 "나가는"(destination=True) 연결에는 기존
        _redirect_driven_channels(들어오는 연결만 찾음)가 방향이
        맞지 않아 아무것도 못 찾고 조용히 넘어가던 버그가 있었다
       ."""
        for ch in channels:
            _plug = f"{old_node}.{ch}"
            if not cmds.objExists(_plug):
                continue
            _dsts = cmds.listConnections(
                _plug, source=False, destination=True, plugs=True) or []
            for _dst in _dsts:
                try:
                    cmds.disconnectAttr(_plug, _dst)
                except Exception:
                    pass
                cmds.connectAttr(f"{new_node}.{ch}", _dst, force=True)

    def _swap_constraint_source(self, downstream_node: str, old_src: str,
                                 new_src: str, con_type: str = "parentConstraint"
                                 ) -> bool:
        """downstream_node에 걸린 con_type 타입 constraint 중 old_src
        를 타겟(소스)으로 쓰는 걸 찾아, 그 타겟 하나만 edit+remove로
        제거하고 new_src를 같은 constraint 노드에 새 타겟으로
        추가한다 — constraint 전체를 delete하고 단일 타겟으로 다시
        만들면, foot_l_Prt_loc/toe_l_offset_local처럼 FK 카피본이
        다른 타겟으로 같이 걸려 있고 IKFK attr로 가중치 블렌드되는
        경우 FK 타겟과 그 가중치 connectAttr까지 통째로 사라지는
        버그가 있었다 — 이 방식은 old_src
        타겟 하나만 안전하게 교체하고 나머지 타겟(FK 등)과 그
        가중치 배선은 그대로 보존한다. 제거되기 전 old_src 타겟의
        가중치를 구동하던 소스(IKFK attr 등)가 있으면, 새로 추가된
        타겟의 가중치에도 동일하게 재연결한다. 성공하면 True."""
        _cons = cmds.listRelatives(downstream_node, type=con_type) or []
        _fn = getattr(cmds, con_type)
        for _con in _cons:
            _targets = _fn(_con, query=True, targetList=True) or []
            if old_src not in _targets:
                continue
            _old_idx = _targets.index(old_src)
            _weight_aliases = _fn(_con, query=True, weightAliasList=True) or []
            _old_wa = _weight_aliases[_old_idx] if _old_idx < len(_weight_aliases) else None
            _drivers = []
            if _old_wa:
                _drivers = cmds.listConnections(
                    f"{_con}.{_old_wa}", source=True, destination=False,
                    plugs=True) or []

            # old_src 타겟만 제거(다른 타겟, 예: FK 카피본은 그대로
            # 유지) — constraint 노드 자체는 안 지운다.
            _fn(old_src, downstream_node, edit=True, remove=True)

            # new_src를 같은 constraint 노드에 새 타겟으로 추가.
            _fn(new_src, downstream_node, maintainOffset=True)

            # 새로 추가된 타겟의 가중치에, 제거되기 전 old_src
            # 타겟을 구동하던 것과 동일한 소스를 재연결한다.
            _new_targets = _fn(_con, query=True, targetList=True) or []
            _new_weight_aliases = _fn(_con, query=True, weightAliasList=True) or []
            if new_src in _new_targets:
                _new_idx = _new_targets.index(new_src)
                if _new_idx < len(_new_weight_aliases):
                    _new_wa = _new_weight_aliases[_new_idx]
                    for _drv in _drivers:
                        cmds.connectAttr(_drv, f"{_con}.{_new_wa}", force=True)
            return True
        return False

    def _add_constraint_to_mixamo(self, old_target: str, new_target: str,
                                   con_type: str = "parentConstraint") -> bool:
        """old_target에 걸린 con_type constraint(들)를 그대로 찾아,
        같은 소스로 new_target에도 동일하게 새로 건다(old_target의
        기존 constraint는 그대로 둠 — 건드리지 않음). 성공하면
        True."""
        _cons = cmds.listRelatives(old_target, type=con_type) or []
        _fn = getattr(cmds, con_type)
        _added = False
        for _con in _cons:
            _targets = _fn(_con, query=True, targetList=True) or []
            for _src in _targets:
                _new_con = _fn(_src, new_target, maintainOffset=True)[0]
                self._created_nodes.append(_new_con)
                _added = True
        return _added



    def _build_limb(self, comp, shapes):
        """Arm/Leg ctrl 빌드: FK flat + IK/PV Follow 계층 + Set ctrl + CopyBone."""
        joints = comp.joints
        side = comp.side
        name = comp.name
        color = _SIDE_COLORS.get(side, 17)

        # 실제 감지된 뼈 이름(대소문자·명명 그대로) 저장 — 스켈레톤마다
        # "thigh/calf/foot"뿐 아니라 "upperArm/foreArm/hand",
        # "arm/lowerArm/hand", "UpperLeg/LowerLeg" 등 명명이 제각각
        # 이므로, 이후 모든 _build_leg_*/_build_arm_* 함수가 하드
        # 코딩된 문자열("thigh_"/"upperArm_" 등) 대신 이 실제 이름을
        # 참조해야 한다. joints[0]=상단(thigh/upperArm),
        # joints[1]=중간(calf/foreArm, 3본 이상일 때만 존재),
        # joints[-1]=말단(foot/hand).
        if name in ("leg", "arm"):
            _root_bone_name = joints[0].split("|")[-1] if joints else None
            _mid_bone_name = (joints[1].split("|")[-1]
                              if len(joints) > 1 else None)
            # end(foot/hand 역할)는 _build_limb 자신의 ik_jnt 계산과
            # 반드시 일치해야 한다 — joints[-1]이 아니라 joints[2].
            # Leg는 5조인트(thigh/calf/foot/ball/toe)라 joints[-1]은
            # "toe"가 되어버려서(끝단이 foot이어야 하는데) 틀린다.
            # Arm은 보통 3조인트라 joints[2]==joints[-1]이라 우연히
            # 안 드러났던 버그. len(joints)<=2인 예외 상황만
            # joints[-1]로 폴백(_build_limb의 ik_jnt 로직 그대로).
            _end_bone_name = (
                joints[2].split("|")[-1] if len(joints) > 2
                else (joints[-1].split("|")[-1] if joints else None)
            )
            setattr(self, f"_{name}_root_bone_name_{side}", _root_bone_name)
            setattr(self, f"_{name}_mid_bone_name_{side}", _mid_bone_name)
            setattr(self, f"_{name}_end_bone_name_{side}", _end_bone_name)

        if name == "clavicle":
            self._build_fk_chain(comp, shapes, "clavicle")
            return

        ik_shape = (shapes.get(f"{name}_ik_{side}")
                   or shapes.get(f"{name}_ik"))
        ik_shape = ik_shape.get_shape() if ik_shape else "cube"







        #





        neck_unit = self._CTRL_SCALE_X["head_neck"] * self._char_length

        def scaled(relative_multiplier: float) -> float:
            """relative_multiplier 에 캐릭터 길이를 곱한 절대 스케일 값 반환."""
            return relative_multiplier * neck_unit

        limb_grp = cmds.group(empty=True, name=f"{side}_{name}_CTRL_GRP")
        # clavicle/arm은 {side}_ARM_GRP, leg는 {side}_LEG_GRP 버킷 밑에
        # 정리한다 — 예전엔 셋 다 Ctrl_GRP 바로 밑 평면 구조였다.
        _bucket_name = f"{side}_ARM_GRP" if name in ("clavicle", "arm") else f"{side}_LEG_GRP"
        _bucket = self._get_or_create_bucket_grp(_bucket_name)
        cmds.parent(limb_grp, _bucket)
        self._created_nodes.append(limb_grp)


        fk_ctrl_grp = cmds.group(empty=True, name=f"{side}_{name}_FK_CTRL_GRP")
        cmds.parent(fk_ctrl_grp, limb_grp)
        self._created_nodes.append(fk_ctrl_grp)

        ik_ctrl_grp = cmds.group(empty=True, name=f"{side}_{name}_IK_CTRL_GRP")
        cmds.parent(ik_ctrl_grp, limb_grp)
        self._created_nodes.append(ik_ctrl_grp)

        # ForeFoot(Ball/Toe) 전용 그룹 — leg만 해당. 기존엔 ball/toe가
        # 일반 FK 체인 취급(이름에 "_FK_" 포함, fk_ctrl_grp 소속)이었는데,
        # 발가락 쪽은 성격이 달라서 별도 그룹/이름 체계로 분리한다.
        _forefoot_ctrl_grp = None
        if name == "leg":
            _forefoot_ctrl_grp = cmds.group(
                empty=True, name=f"{side}_foreFoot_CTRL_GRP")
            cmds.parent(_forefoot_ctrl_grp, limb_grp)
            self._created_nodes.append(_forefoot_ctrl_grp)







        # limb FK 직교: chain root(joints[0]) primary 1회 감지 → 전체 루프 적용
        import maya.api.OpenMaya as _om_limb
        _root_jnt = joints[0]

        # 방식3(수동 지정) — Leg/Arm 둘 다, _detect_leg_thigh_axis/
        # _detect_arm_upperarm_axis와 완전히 같은 오버라이드 값을
        # 여기서도 그대로 재사용한다. 이 지점(중복 계산)이 자체
        # 기하 계산을 하면, 위 두 함수의 오버라이드 처리와 서로
        # 어긋난 결과가 나올 수 있어서(원래 우려했던
        # "두 곳 다 같은 토글을 읽도록 맞춘다" 원칙 그대로), 오버
        # 라이드일 땐 기하 계산 자체를 건너뛰고 같은 값을 그대로
        # 쓴다.
        _limb_method_key = "_leg_axis_method" if name == "leg" else "_arm_axis_method"
        _limb_override_key = "_leg_axis_override" if name == "leg" else "_arm_axis_override"
        _limb_method_override_check = getattr(self, _limb_method_key, "1")
        if _limb_method_override_check == "3" and getattr(self, _limb_override_key, None):
            _chain_primary, _chain_secondary = getattr(self, _limb_override_key)
            self._limb_axis_cache[f"{side}_{name}"] = (_chain_primary, _chain_secondary)
            self._log(
                tr("{p0} 축 수동 지정(방식3): ('{p1}', '{p2}') → {p3} 분기 오프셋 로딩", p0=_root_jnt.split('|')[-1], p1=_chain_primary, p2=_chain_secondary, p3=name)
            )
        else:
            _children = (cmds.listRelatives(
                _root_jnt, children=True, type="joint", fullPath=True) or [])
            if _children:
                _p0 = _om_limb.MVector(*cmds.xform(_root_jnt,   q=True, ws=True, t=True))
                _p1 = _om_limb.MVector(*cmds.xform(_children[0], q=True, ws=True, t=True))
                _bone = (_p1 - _p0).normal()
                _mat  = cmds.getAttr(f"{_root_jnt}.worldMatrix[0]")
                if _mat and isinstance(_mat[0], (list, tuple)):
                    _mat = list(_mat[0])
                _m  = _om_limb.MMatrix(_mat)
                _ax = {
                    "X": _om_limb.MVector(_m[0], _m[1], _m[2]).normal(),
                    "Y": _om_limb.MVector(_m[4], _m[5], _m[6]).normal(),
                    "Z": _om_limb.MVector(_m[8], _m[9], _m[10]).normal(),
                }
                _dots = {k: _bone * v for k, v in _ax.items()}
                _pk   = max(_dots, key=lambda k: abs(_dots[k]))
                _chain_primary = ("+" if _dots[_pk] >= 0 else "-") + _pk
                _rem_l = {k: v for k, v in _ax.items() if k != _pk}
                # secondary 판정 기준 벡터 — Leg일 때만 Plugin Setting의
                # "Leg thigh secondary 축 판정 방식" 토글을 반영한다
                # (_detect_leg_thigh_axis와 동일한 방식/기준을 여기서도
                # 다시 계산하고 있어서, 토글이 한쪽에만 반영되면 서로
                # 다른 결과가 나올 수 있다 — 두 곳 다 같은 토글을 읽도록
                # 맞춘다). Arm은 기존 방식(월드업 고정) 그대로 유지.
                if name == "leg" and getattr(self, "_leg_axis_method", "1") == "2":
                    _sec_ref_l = (_bone ^ _om_limb.MVector(0, 1, 0)).normal()
                else:
                    _sec_ref_l = _om_limb.MVector(0, 1, 0)
                _sk_l  = max(_rem_l, key=lambda k: abs(_sec_ref_l * _rem_l[k]))
                _chain_secondary = ("+" if (_sec_ref_l * _ax[_sk_l]) >= 0 else "-") + _sk_l
                _fx = self._normalized_axis_key(name, side) if name in ("arm", "leg") else None
                if _fx and _fx != (_chain_primary, _chain_secondary):
                    self._log(tr("{p0} 축 ('{p1}', '{p2}') 감지 → 정규화 규칙 고정 {p3}", p0=_root_jnt.split('|')[-1], p1=_chain_primary, p2=_chain_secondary, p3=_fx))
                    _chain_primary, _chain_secondary = _fx
                # twist에서 재사용할 수 있도록 side별 캐시
                # twist에서 재사용: (side_limbname)별 캐시 (L_arm/L_leg 분리)

                self._limb_axis_cache[f"{side}_{name}"] = (_chain_primary, _chain_secondary)
                _method_note = (
                    tr(", 방식{p0}", p0=getattr(self, '_leg_axis_method', '1')) if name == "leg" else ""
                )
                self._log(
                    tr("{p0} ('{p1}', '{p2}'{p3}) → {p4} 분기 오프셋 로딩", p0=joints[0].split('|')[-1], p1=_chain_primary, p2=_chain_secondary, p3=_method_note, p4=name)
                )
            else:
                _chain_primary   = "+Y"  # 폴백
                _chain_secondary = "-X"
                self._log(
                    tr("{p0} 축 감지 실패 → 폴백: primary={p1}, secondary={p2}", p0=joints[0].split('|')[-1], p1=_chain_primary, p2=_chain_secondary)
                )





        for i, jnt in enumerate(joints):
            short = jnt.split("|")[-1]
            pos = cmds.xform(jnt, q=True, ws=True, t=True)
            rot = cmds.xform(jnt, q=True, ws=True, ro=True)

            # ForeFoot(Ball/Toe) 여부 — leg 체인에서만 해당. 이 둘은
            # "_FK_" 없이 단순한 이름(short_CTRL)을 쓰고, 별도 그룹
            # (foreFoot_ctrl_grp)로 분리한다.
            _is_forefoot = (
                name == "leg" and _forefoot_ctrl_grp is not None
                and any(tok in short.lower() for tok in ("ball", "toe"))
            )
            _ctrl_name = f"{short}_CTRL" if _is_forefoot else f"{short}_FK_CTRL"

            shape_sel = (shapes.get(f"{name}_fk_{side}")
                         or shapes.get(f"{name}_fk"))
            # shape_sel이 끝까지 "대표 셀렉터 그 자체"로 남아있고
            # (개별 키로 교체되지 않고) 개별 지정 모드일 때만, 순수
            # 사전등록 값(get_preset_shape)으로 폴백해야 한다 —
            # get_shape()는 items[0](thigh/upperArm 등) 특별 취급이
            # 있어서, 그 항목에만 커스텀을 넣은 경우 다른 항목이
            # 대표 셀렉터로 폴백할 때 그 값을 그대로 받아버리는
            # 오염 버그가 있었다.
            _fk_fallback_to_preset = False

            if name == "spine":
                _per_key = f"spine_fk_{short}"
                if shapes.get(_per_key) and shapes[_per_key].get_shape():
                    shape_sel = shapes[_per_key]
                elif (shape_sel is not None
                        and hasattr(shape_sel, "is_per_component")
                        and shape_sel.is_per_component()):
                    _fk_fallback_to_preset = True

            elif (shape_sel is not None
                    and hasattr(shape_sel, "is_per_component")
                    and shape_sel.is_per_component()):
                _per_jnt_key = f"{name}_fk_{side}_{short}"
                _per_jnt_sel = shapes.get(_per_jnt_key)
                if _per_jnt_sel is not None:
                    _per_jnt_name = _per_jnt_sel.get_shape()
                    if _per_jnt_name:
                        shape_sel = _per_jnt_sel
                    else:
                        _fk_fallback_to_preset = True
                else:
                    _fk_fallback_to_preset = True

            if (_fk_fallback_to_preset
                    and shape_sel is not None
                    and hasattr(shape_sel, "get_preset_shape")):
                shape_name = shape_sel.get_preset_shape() or "circle"
            else:
                shape_name = (shape_sel.get_shape() if shape_sel else None) or "circle"
            ctrl = ControlCurveFactory.create(
                shape_name, _ctrl_name, size=scaled(1.0), color=color, axis="x",
            )
            self._apply_color(ctrl, f"{name}_fk_{side}", color)

            top_off = self._create_offset_hierarchy(ctrl, pos, rot, self._cur_offset)
            # 팔꿈치·무릎 FK: 굽은 채 바인드된 팔다리면 경첩이 실제 굽는 면을 따르게 오프셋 그룹을 돌린다
            if name in ("arm", "leg") and i == 1 and len(joints) >= 3:
                self._apply_hinge_offset(top_off, joints[0], jnt, joints[2], name, side)

            # chain root primary 기반 직교 보정
            _PRESET_NAMES_LIMB = {
                "circle", "square", "diamond", "cube", "sphere",
                "arrow", "cross", "rectangle", "octahedron",
            }
            _is_custom = shape_name not in _PRESET_NAMES_LIMB

            self._log(
                tr("{p0} 분기 진단: shape='{p1}' ({p2}), 정렬=World Null(뼈 방향 승계, 드롭다운 없음)", p0=_ctrl_name, p1=shape_name, p2=tr('사용자지정') if _is_custom else tr('사전등록')),
            )

            if name == "arm" and _is_custom:
                # 커스텀 셰이프: world 정렬 null 기준 matchTransform → freeze
                # world 정렬 null 생성 → matchTransform으로 world축 정렬 → freeze
                _null = cmds.group(empty=True, world=True)
                cmds.matchTransform(ctrl, _null, rotation=True)
                cmds.delete(_null)
                cmds.select(ctrl)
                cmds.makeIdentity(ctrl, apply=True, translate=True,
                                  rotate=True, scale=True, normal=False)

            if name == "arm" and not _is_custom:
                # arm: 각 조인트 worldMatrix로 primary 개별 감지 → 보정값 적용
                import maya.api.OpenMaya as _om_arm
                _arm_mat = cmds.getAttr(f"{jnt}.worldMatrix[0]")
                if _arm_mat and isinstance(_arm_mat[0], (list, tuple)):
                    _arm_mat = list(_arm_mat[0])
                _arm_m  = _om_arm.MMatrix(_arm_mat)
                _arm_ax = {
                    "X": _om_arm.MVector(_arm_m[0], _arm_m[1], _arm_m[2]).normal(),
                    "Y": _om_arm.MVector(_arm_m[4], _arm_m[5], _arm_m[6]).normal(),
                    "Z": _om_arm.MVector(_arm_m[8], _arm_m[9], _arm_m[10]).normal(),
                }
                _arm_ch = (cmds.listRelatives(jnt, children=True,
                                              type="joint", fullPath=True) or [None])[0]
                if _arm_ch:
                    _arm_p0   = _om_arm.MVector(*cmds.xform(jnt,     q=True, ws=True, t=True))
                    _arm_p1   = _om_arm.MVector(*cmds.xform(_arm_ch, q=True, ws=True, t=True))
                    _arm_bone = (_arm_p1 - _arm_p0).normal()
                    _arm_dots = {k: abs(_arm_bone * v) for k, v in _arm_ax.items()}
                    _arm_pri  = max(_arm_dots, key=_arm_dots.get)
                else:
                    _arm_pri  = _chain_primary[-1]  # 말단: chain primary 폴백


                if _arm_pri == "Y":
                    cmds.setAttr(f"{ctrl}.rotateZ",
                                 cmds.getAttr(f"{ctrl}.rotateZ") + 90)
                    cmds.select(ctrl)
                    cmds.makeIdentity(ctrl, apply=True, translate=False,
                                      rotate=True, scale=False, normal=False)
                elif _arm_pri == "Z":
                    cmds.setAttr(f"{ctrl}.rotateY",
                                 cmds.getAttr(f"{ctrl}.rotateY") - 90)
                    cmds.select(ctrl)
                    cmds.makeIdentity(ctrl, apply=True, translate=False,
                                      rotate=True, scale=False, normal=False)
                    # Z업 추가 오프셋: 전 secondary → rY-90
                    cmds.setAttr(f"{ctrl}.rotateY",
                                 cmds.getAttr(f"{ctrl}.rotateY") - 90)
                    cmds.select(ctrl)
                    cmds.makeIdentity(ctrl, apply=True, translate=False,
                                      rotate=True, scale=False, normal=False)
                # X: 없음

            if _chain_primary.endswith("Y"):
                if not _is_custom and name != "arm":
                    cmds.setAttr(f"{ctrl}.rotateZ",
                                 cmds.getAttr(f"{ctrl}.rotateZ") + 90)
                    cmds.select(ctrl)

                    cmds.makeIdentity(ctrl, apply=True, translate=False,
                                      rotate=True, scale=False, normal=False)
                 # 커스텀: World Null로 통일 (예전엔 분기별 개별 오프셋
                 # 테이블을 썼으나, arm/leg/clavicle 전부 World Null로
                 # 맞추기로 함)
                if _is_custom and name == "leg":
                    _null = cmds.group(empty=True, world=True)
                    cmds.matchTransform(ctrl, _null, rotation=True)
                    cmds.delete(_null)
                    cmds.select(ctrl)
                    cmds.makeIdentity(ctrl, apply=True, translate=True,
                                      rotate=True, scale=True, normal=False)

            elif _chain_primary.endswith("Z"):
                if not _is_custom:
                    cmds.setAttr(f"{ctrl}.rotateY",
                                 cmds.getAttr(f"{ctrl}.rotateY") - 90)
                    cmds.select(ctrl)
                    cmds.makeIdentity(ctrl, apply=True, translate=False,
                                      rotate=True, scale=False, normal=False)
                # 커스텀: World Null로 통일 (예전엔 여기에 보정이 아예
                # 없었음 — Z업 leg 커스텀이 무보정 상태였던 버그)
                if _is_custom and name == "leg":
                    _null = cmds.group(empty=True, world=True)
                    cmds.matchTransform(ctrl, _null, rotation=True)
                    cmds.delete(_null)
                    cmds.select(ctrl)
                    cmds.makeIdentity(ctrl, apply=True, translate=True,
                                      rotate=True, scale=True, normal=False)

            elif _chain_primary.endswith("X"):
                if _is_custom and name == "leg":
                    _null = cmds.group(empty=True, world=True)
                    cmds.matchTransform(ctrl, _null, rotation=True)
                    cmds.delete(_null)
                    cmds.select(ctrl)
                    cmds.makeIdentity(ctrl, apply=True, translate=True,
                                      rotate=True, scale=True, normal=False)
            if _is_forefoot:
                # 다른 구조(L_T_leg_CTRL_GRP 등)와의 일관성을 위해,
                # foreFoot_ctrl_grp 바로 밑에 offset_local을 걸지
                # 않고, ball/toe 각각의 전용 중간 그룹을 하나 더
                # 끼워넣는다 — L_foreFoot_CTRL_GRP → L_ball_CTRL_GRP
                # → ball_l_offset_local → ... 순서.
                _fb_token = "ball" if "ball" in short.lower() else "toe"
                _fb_grp_name = f"{side}_{_fb_token}_CTRL_GRP"
                if not cmds.objExists(_fb_grp_name):
                    _fb_grp = cmds.group(empty=True, name=_fb_grp_name)
                    cmds.parent(_fb_grp, _forefoot_ctrl_grp)
                    self._created_nodes.append(_fb_grp)
                cmds.parent(top_off, _fb_grp_name)
            else:
                cmds.parent(top_off, fk_ctrl_grp)
            self._created_nodes.append(ctrl)

        if len(joints) >= 3:


            ik_jnt = joints[2] if len(joints) > 2 else joints[-1]
            short = ik_jnt.split("|")[-1]
            pos = cmds.xform(ik_jnt, q=True, ws=True, t=True)

            ik_shape_sel = (shapes.get(f"{name}_ik_{side}")
                            or shapes.get(f"{name}_ik"))
            _ik_end_fallback_to_preset = False
            # 개별 지정(MultiShapeSelector) 켜져 있으면, foot/hand
            # 조인트 이름 기준의 개별 키를 우선 조회한다 — FK 체인과
            # 완전히 동일한 패턴.
            if (ik_shape_sel is not None
                    and hasattr(ik_shape_sel, "is_per_component")
                    and ik_shape_sel.is_per_component()):
                _per_ik_key = f"{name}_ik_{side}_{short}"
                _per_ik_sel = shapes.get(_per_ik_key)
                if _per_ik_sel is not None and _per_ik_sel.get_shape():
                    ik_shape_sel = _per_ik_sel
                else:
                    _ik_end_fallback_to_preset = True
            if (_ik_end_fallback_to_preset
                    and ik_shape_sel is not None
                    and hasattr(ik_shape_sel, "get_preset_shape")):
                ik_shape = ik_shape_sel.get_preset_shape() or "cube"
            else:
                ik_shape = (ik_shape_sel.get_shape() if ik_shape_sel else None) or "cube"
            ik_ctrl = ControlCurveFactory.create(
                ik_shape, f"{short}_IK_CTRL", size=scaled(0.6), color=color,
            )
            self._apply_color(ik_ctrl, f"{name}_ik_{side}", color)

            # IK 컨트롤 정렬: arm만 드롭다운(뼈 방향 배치/World Origin
            # 정렬)을 따르고, leg(foot IK)는 드롭다운 자체가 없어서
            # 항상 World 정렬로 고정한다.
            if name == "arm":
                _ik_world_aligned = (
                    self._get_orient_mode(f"arm_ik_{side}") != "뼈 방향 배치"
                )
            else:
                _ik_world_aligned = True

            self._log(
                tr("{p0}_IK_CTRL 분기 진단: shape='{p1}' ({p2}), 정렬={p3}{p4}", p0=short, p1=ik_shape, p2=tr('사전등록') if ik_shape == 'cube' else tr('사용자지정'), p3=tr('World Origin 정렬' if _ik_world_aligned else '뼈 방향 배치'), p4='' if name == 'arm' else tr(' (드롭다운 없음, 항상 고정)')),
            )

            if _ik_world_aligned:
                ik_top = self._create_offset_hierarchy(
                    ik_ctrl, pos, [0, 0, 0], self._cur_offset
                )
            else:
                _ik_rot = cmds.xform(ik_jnt, q=True, ws=True, ro=True)
                ik_top = self._create_offset_hierarchy(
                    ik_ctrl, pos, _ik_rot, self._cur_offset
                )
                # Arm IK 사용자 지정 + 뼈 방향 배치 전용 — Arm FK
                # 사용자 지정이 쓰던 것과 완전히 같은 트릭(world 정렬
                # null에 matchTransform 후 프리즈)을 승계한다. 이러면
                # 기즈모(트랜스폼)는 뼈 방향(_ik_rot)을 그대로 따르고,
                # 셰이프(CV)는 사용자가 그린 원본 그대로 보존된다 —
                # 지금까지 쓰던 "회전값 날것 그대로 복사"는 셰이프
                # 자체가 뼈 방향으로 같이 뒤틀리는 문제가 있었다.
                # 사전등록/World Origin 정렬은 이미 검증 완료라 전혀
                # 안 건드림. 문제 생기면 함수 최상단의 스위치만 False로
                # 내리면 바로 예전 방식(날것 복사)으로 복구된다.
                _ik_is_custom = ik_shape not in {"cube"}
                if _ik_is_custom:
                    _ik_null = cmds.group(empty=True, world=True)
                    cmds.matchTransform(ik_ctrl, _ik_null, rotation=True)
                    cmds.delete(_ik_null)
                    cmds.select(ik_ctrl)
                    cmds.makeIdentity(ik_ctrl, apply=True, translate=True,
                                      rotate=True, scale=True, normal=False)

            _ik_offset_01 = (cmds.listRelatives(ik_top, children=True,
                                                 type="transform") or [None])[0]
            if _ik_offset_01:
                if name == "leg":
                    # foot_l_IK 전용 — ik_top(offset_local) 자신을
                    # 프리즈(translate/rotate를 identity로 굽기)하고
                    # 이름을 "{...}_IK_Follow"로 바꿔서 별도 ik_follow
                    # 노드 없이 그 역할을 그대로 흡수한다(foot_PV의
                    # offset_local→Follow 통합과 동일한 원리). 프리즈된
                    # 노드는 로컬 스페이스 피벗값 = 월드 스페이스
                    # 피벗값이 된다. ※ hand_l_IK(arm)에는 이 패턴을
                    # 적용하면 안 된다 — 빈 그룹을 rotate까지 프리즈
                    # 하면 다단계 하위(offset_01→CTRL)까지 뼈 방향
                    # 회전이 정확히 전달 안 되는 문제가 있어서(2026-08
                    # 확인), arm은 아래 else 분기의 예전 방식(별도
                    # ik_follow 노드, rotate=(0,0,0) 명시 설정)을
                    # 유지한다.

                    # 발 스케일을 늘릴 때 기즈모 피벗이 발목 높이에
                    # 그대로 있으면 발이 바닥을 뚫으면서 커진다.
                    # 피벗을 바닥(월드 Y=0)으로 내려야 역관절 방식
                    # (커질수록 무릎이 굽혀짐)으로 자연스럽게 커진다.
                    # 이 시점의 ik_top은 아직 어디에도 parent되지
                    # 않은 상태라(로컬=월드), translateY를 0으로
                    # 직접 설정하면 그대로 월드 Y=0(바닥)이 된다 —
                    # Tx/Tz는 안 건드려서 원래 뼈의 위치를 보존한다.
                    cmds.setAttr(f"{ik_top}.translateY", 0)
                    cmds.select(ik_top)
                    cmds.makeIdentity(ik_top, apply=True, translate=True,
                                      rotate=True, scale=False, normal=False)
                    ik_top = cmds.rename(ik_top, f"{short}_IK_Follow")

                    # 주의: cmds.parent()는 기본적으로 월드 위치를
                    # 보존한다 — 그래서 프리즈만으로는 자식(offset_01/
                    # CTRL)의 피벗이 자동으로 안 따라올 수 있다.
                    # 아래처럼 명시적으로 재배치해야 한다("매치 투
                    # 피봇" — MEL의 matchTransform -pivots와 동일,
                    # 회전/스케일/translate 자체가 아니라 피벗
                    # 포인트만 맞춘다). 이 핵심 원칙은 이후 다리 IK
                    # 스크립팅 시 이 체인에 뭔가 더 끼워 넣을 때도
                    # 그대로 따를 것 — 절대 생략하지 말 것.
                    cmds.matchTransform(_ik_offset_01, ik_top, pivots=True)
                    cmds.matchTransform(ik_ctrl, _ik_offset_01, pivots=True)

                    # 위 단계까지만 하면 foot_l_IK_CTRL의 셰이프
                    # (커브)까지 피벗을 따라 바닥에 파묻혀 버린다 —
                    # 셰이프는 발 높이에 시각적으로 남아있어야 하고,
                    # 스케일용 피벗만 바닥에 있어야 한다. 그래서
                    # CTRL의 위치를 원본 뼈(foot_l)의 Y로 되돌려
                    # 프리즈로 구운 다음, 피벗만 다시 offset_01
                    # (바닥)에 맞춘다 — 이렇게 해야 셰이프가 제자리
                    # (발 높이)를 유지한다.
                    _ctrl_pos = cmds.xform(ik_ctrl, q=True, ws=True, t=True)
                    cmds.xform(ik_ctrl, ws=True,
                               t=(_ctrl_pos[0], pos[1], _ctrl_pos[2]))
                    cmds.select(ik_ctrl)
                    cmds.makeIdentity(ik_ctrl, apply=True, translate=True,
                                      rotate=False, scale=False, normal=False)
                    cmds.matchTransform(ik_ctrl, _ik_offset_01, pivots=True)
                    self._created_nodes.append(ik_top)
                else:
                    # hand_l_IK(arm) 전용 — 구조 변경. 예전엔 offset_
                    # local(최상위)은 그대로 두고, 그 밑에 rotate/
                    # translate를 (0,0,0)으로 명시 고정한 별도
                    # ik_follow 노드를 끼워넣는 방식이었다. 지금은
                    # 최상위(IK_Follow)를 hand_l(실제 뼈)에
                    # position만 matchTransform 후 프리즈하고, 그
                    # 밑의 2단계(IK_local)는 hand_l에 전체(position+
                    # rotation) matchTransform한다 — 피벗 스페이스
                    # 관리 목적. Follow 시스템(blendMatrix 등)은 이
                    # IK_Follow(새 최상위)를 그대로 타겟으로
                    # 이어받는다.
                    cmds.matchTransform(ik_top, ik_jnt, position=True)
                    cmds.select(ik_top)
                    cmds.makeIdentity(ik_top, apply=True, translate=True,
                                      rotate=True, scale=False, normal=False)
                    ik_top = cmds.rename(ik_top, f"{short}_IK_Follow")

                    ik_follow = cmds.group(empty=True, name=f"{short}_IK_local")
                    cmds.parent(ik_follow, ik_top)
                    if _ik_world_aligned:
                        # World 정렬 — IK_local도 position만 맞춘다.
                        # 여기서 전체(회전 포함) 매치를 해버리면, 뼈
                        # 회전이 그대로 들어가서 World 정렬의 의미가
                        # 없어진다.
                        cmds.matchTransform(ik_follow, ik_jnt, position=True)
                    else:
                        cmds.matchTransform(ik_follow, ik_jnt)
                    cmds.parent(_ik_offset_01, ik_follow)
                    # offset_01은 항상 프리즈해서 로컬 (0,0,0)으로 굽는다
                    # — 이러면 offset_01의 월드 트랜스폼이 부모(IK_local)
                    # 와 완전히 일치(통일)하게 된다.
                    cmds.select(_ik_offset_01)
                    cmds.makeIdentity(_ik_offset_01, apply=True, translate=True,
                                      rotate=True, scale=False, normal=False)
                    self._created_nodes.append(ik_follow)
                    self._created_nodes.append(ik_top)
            else:
                self._created_nodes.append(ik_top)
            cmds.parent(ik_top, ik_ctrl_grp)
            self._created_nodes.append(ik_ctrl)

            if name == "leg":
                # foot_l_IK_CTRL이 방금 완성됐으니, 여기서 Reverse
                # Foot 로케이터 체인을 빌드한다 — 함수 자체는 이미
                # 있었는데 호출부를 안 걸어놔서 빌드에 반영이 안
                # 되고 있었다.
                self._build_leg_reverse_foot_locators(side)

            _thigh_upperarm_ik_on = (
                self._thigh_ik_ctrl_enabled if name == "leg"
                else self._upperarm_ik_ctrl_enabled
            )
            if _thigh_upperarm_ik_on:
                # ── Thigh(leg)/UpperArm(arm) IK CTRL ──────────────────
                # Lock_knee 구현 시 필요한 두 번째 IK 컨트롤. Foot/Hand IK
                # CTRL과 형제 관계로 같은 ik_ctrl_grp 밑에 위치한다.
                # 정렬은 leg/arm 관계없이 항상 World로 고정한다 — Lock_knee
                # 의 핵심이 PV CTRL 기준으로 Calf 위치를 잡는 것이라, 이
                # 컨트롤은 foot/hand의 정렬 선택(뼈 방향/World)과 무관하게
                # 항상 순수 위치 기준(World)이어야 한다.
                # 셰이프는 foot/hand와 별개로 개별 지정 가능 — 사전등록은
                # 똑같이 큐브를 쓰되, 사용자 지정 시 서로 다른 커브를 넣을
                # 수 있다.
                _root_ik_jnt = joints[0]
                _root_short = _root_ik_jnt.split("|")[-1]
                _root_pos = cmds.xform(_root_ik_jnt, q=True, ws=True, t=True)

                _root_ik_shape_sel = (shapes.get(f"{name}_ik_{side}")
                                       or shapes.get(f"{name}_ik"))
                _root_ik_fallback_to_preset = False
                if (_root_ik_shape_sel is not None
                        and hasattr(_root_ik_shape_sel, "is_per_component")
                        and _root_ik_shape_sel.is_per_component()):
                    _per_root_ik_key = f"{name}_ik_{side}_{_root_short}"
                    _per_root_ik_sel = shapes.get(_per_root_ik_key)
                    if _per_root_ik_sel is not None and _per_root_ik_sel.get_shape():
                        _root_ik_shape_sel = _per_root_ik_sel
                    else:
                        _root_ik_fallback_to_preset = True
                if (_root_ik_fallback_to_preset
                        and _root_ik_shape_sel is not None
                        and hasattr(_root_ik_shape_sel, "get_preset_shape")):
                    _root_ik_shape = _root_ik_shape_sel.get_preset_shape() or "cube"
                else:
                    _root_ik_shape = (
                        _root_ik_shape_sel.get_shape() if _root_ik_shape_sel else None
                    ) or "cube"

                _root_ik_ctrl = ControlCurveFactory.create(
                    _root_ik_shape, f"{_root_short}_IK_CTRL", size=scaled(0.6), color=color,
                )
                self._apply_color(_root_ik_ctrl, f"{name}_ik_{side}", color)

                # 정렬: leg(thigh)는 항상 World로 고정. arm(upperArm)은
                # Hand IK 정렬과 독립된 별개의 드롭다운("UpperArm IK 컨트롤
                # 정렬")값을 따른다 — 둘이 서로 다른 조합(예: Hand=World,
                # UpperArm=뼈 방향)이 가능해야 하기 때문.
                if name == "arm":
                    _root_ik_world_aligned = (
                        self._get_orient_mode(f"arm_upperik_{side}") != "뼈 방향 배치"
                    )
                else:
                    _root_ik_world_aligned = True

                if _root_ik_world_aligned:
                    _root_ik_top = self._create_offset_hierarchy(
                        _root_ik_ctrl, _root_pos, [0, 0, 0], self._cur_offset
                    )
                else:
                    _root_ik_rot = cmds.xform(_root_ik_jnt, q=True, ws=True, ro=True)
                    _root_ik_top = self._create_offset_hierarchy(
                        _root_ik_ctrl, _root_pos, _root_ik_rot, self._cur_offset
                    )
                    # Hand IK와 완전히 동일한 월드널 트릭 — 뼈 방향 배치 +
                    # 사용자 지정 조합에서, 기즈모는 뼈 방향을 따르되
                    # 셰이프(CV)는 사용자가 그린 원본 그대로 보존한다.
                    _root_ik_is_custom = _root_ik_shape not in {"cube"}
                    if _root_ik_is_custom:
                        _root_ik_null = cmds.group(empty=True, world=True)
                        cmds.matchTransform(_root_ik_ctrl, _root_ik_null, rotation=True)
                        cmds.delete(_root_ik_null)
                        cmds.select(_root_ik_ctrl)
                        cmds.makeIdentity(_root_ik_ctrl, apply=True, translate=True,
                                          rotate=True, scale=True, normal=False)

                _root_ik_follow = cmds.group(empty=True, name=f"{_root_short}_IK_Follow")
                _root_ik_offset_01 = (cmds.listRelatives(_root_ik_top, children=True,
                                                           type="transform") or [None])[0]
                if _root_ik_offset_01:
                    cmds.parent(_root_ik_follow, _root_ik_top)
                    cmds.setAttr(f"{_root_ik_follow}.translate", 0, 0, 0, type="double3")
                    cmds.setAttr(f"{_root_ik_follow}.rotate", 0, 0, 0, type="double3")
                    cmds.parent(_root_ik_offset_01, _root_ik_follow)
                self._created_nodes.append(_root_ik_follow)
                # _root_ik_top(upperArm/thigh의 IK_offset_local)을
                # ik_ctrl_grp에 직접 붙이지 않고, 새 빈 그룹(월드
                # 원점에 기즈모 위치)으로 한 번 감싼다 — GlobalScale
                # 연결을 위한 사전 작업. 기존
                # 내용(_root_ik_top 이하)은 그대로 유지, 감싸는
                # 그룹만 새로 추가.
                _root_ik_wrap_grp = cmds.group(
                    empty=True, name=f"{_root_short}_IK_CTRL_GRP")
                self._created_nodes.append(_root_ik_wrap_grp)
                cmds.parent(_root_ik_wrap_grp, ik_ctrl_grp)
                cmds.parent(_root_ik_top, _root_ik_wrap_grp)
                self._created_nodes.append(_root_ik_ctrl)

                self._log(
                    tr("빌드: {p0} (Lock_knee 대비 Thigh/UpperArm IK 컨트롤, 정렬={p1})", p0=_root_ik_ctrl, p1=tr('World Origin 정렬' if _root_ik_world_aligned else '뼈 방향 배치')))

            # ── Calf(leg)/LowerArm(arm) IK CTRL ───────────────────
            # Thigh/UpperArm IK CTRL과 완전히 동일한 원리 — Lock_knee
            # 구현 시 필요한 세 번째 IK 컨트롤(Foot/Hand + Thigh/
            # UpperArm에 이어). joints[1]이 곧 calf_l/lowerarm_l이다.
            # 정렬은 마찬가지로 leg는 항상 World, arm은 별도의 독립
            # 드롭다운("LowerArm IK 컨트롤 정렬")을 따른다 — Hand IK/
            # UpperArm IK 정렬 설정과도 서로 무관하게 조합 가능해야
            # 하기 때문. 셰이프 키도 겹치지 않게 별도로 잡는다.
            _calf_lowerarm_ik_on = (
                self._calf_ik_ctrl_enabled if name == "leg"
                else self._lowerarm_ik_ctrl_enabled
            )
            if len(joints) > 1 and _calf_lowerarm_ik_on:
                _mid_ik_jnt = joints[1]
                _mid_ik_short = _mid_ik_jnt.split("|")[-1]
                _mid_ik_pos = cmds.xform(_mid_ik_jnt, q=True, ws=True, t=True)

                _mid_ik_shape_sel = (shapes.get(f"{name}_ik_{side}")
                                      or shapes.get(f"{name}_ik"))
                _mid_ik_fallback_to_preset = False
                if (_mid_ik_shape_sel is not None
                        and hasattr(_mid_ik_shape_sel, "is_per_component")
                        and _mid_ik_shape_sel.is_per_component()):
                    _per_mid_ik_key = f"{name}_ik_{side}_{_mid_ik_short}"
                    _per_mid_ik_sel = shapes.get(_per_mid_ik_key)
                    if _per_mid_ik_sel is not None and _per_mid_ik_sel.get_shape():
                        _mid_ik_shape_sel = _per_mid_ik_sel
                    else:
                        _mid_ik_fallback_to_preset = True
                if (_mid_ik_fallback_to_preset
                        and _mid_ik_shape_sel is not None
                        and hasattr(_mid_ik_shape_sel, "get_preset_shape")):
                    _mid_ik_shape = _mid_ik_shape_sel.get_preset_shape() or "cube"
                else:
                    _mid_ik_shape = (
                        _mid_ik_shape_sel.get_shape() if _mid_ik_shape_sel else None
                    ) or "cube"

                _mid_ik_ctrl = ControlCurveFactory.create(
                    _mid_ik_shape, f"{_mid_ik_short}_IK_CTRL", size=scaled(0.6), color=color,
                )
                self._apply_color(_mid_ik_ctrl, f"{name}_ik_{side}", color)

                if name == "arm":
                    _mid_ik_world_aligned = (
                        self._get_orient_mode(f"arm_lowerik_{side}") != "뼈 방향 배치"
                    )
                else:
                    _mid_ik_world_aligned = True

                if _mid_ik_world_aligned:
                    _mid_ik_top = self._create_offset_hierarchy(
                        _mid_ik_ctrl, _mid_ik_pos, [0, 0, 0], self._cur_offset
                    )
                else:
                    _mid_ik_rot = cmds.xform(_mid_ik_jnt, q=True, ws=True, ro=True)
                    _mid_ik_top = self._create_offset_hierarchy(
                        _mid_ik_ctrl, _mid_ik_pos, _mid_ik_rot, self._cur_offset
                    )
                    _mid_ik_is_custom = _mid_ik_shape not in {"cube"}
                    if _mid_ik_is_custom:
                        _mid_ik_null = cmds.group(empty=True, world=True)
                        cmds.matchTransform(_mid_ik_ctrl, _mid_ik_null, rotation=True)
                        cmds.delete(_mid_ik_null)
                        cmds.select(_mid_ik_ctrl)
                        cmds.makeIdentity(_mid_ik_ctrl, apply=True, translate=True,
                                          rotate=True, scale=True, normal=False)

                _mid_ik_follow = cmds.group(empty=True, name=f"{_mid_ik_short}_IK_Follow")
                _mid_ik_offset_01 = (cmds.listRelatives(_mid_ik_top, children=True,
                                                          type="transform") or [None])[0]
                if _mid_ik_offset_01:
                    cmds.parent(_mid_ik_follow, _mid_ik_top)
                    cmds.setAttr(f"{_mid_ik_follow}.translate", 0, 0, 0, type="double3")
                    cmds.setAttr(f"{_mid_ik_follow}.rotate", 0, 0, 0, type="double3")
                    cmds.parent(_mid_ik_offset_01, _mid_ik_follow)
                self._created_nodes.append(_mid_ik_follow)
                # _mid_ik_top(foreArm/calf의 IK_offset_local)도
                # upperArm/thigh와 완전히 동일한 원칙 — 새 빈 그룹(월드 원점)으로 한 번 감싼다.
                _mid_ik_wrap_grp = cmds.group(
                    empty=True, name=f"{_mid_ik_short}_IK_CTRL_GRP")
                self._created_nodes.append(_mid_ik_wrap_grp)
                cmds.parent(_mid_ik_wrap_grp, ik_ctrl_grp)
                cmds.parent(_mid_ik_top, _mid_ik_wrap_grp)
                self._created_nodes.append(_mid_ik_ctrl)

                self._log(
                    tr("빌드: {p0} (Lock_knee 대비 Calf/LowerArm IK 컨트롤, 정렬={p1})", p0=_mid_ik_ctrl, p1=tr('World Origin 정렬' if _mid_ik_world_aligned else '뼈 방향 배치')))

            if name == "leg":
                # Foot IK 커스텀 어트리뷰트 — 사용자가 제공한 원본 MEL
                # 설계(min/max/default) 그대로. 지금은 어트리뷰트만
                # 추가하고, 실제 동작(Roll/Swivel/Stretch/Softness 등을
                # 조인트에 연결하는 로직)은 아직 없다 — 그건 다리 IK
                # 리깅을 본격적으로 짤 때 별도로 구현 예정.

                cmds.addAttr(ik_ctrl, longName="Foot_Roll",
                             attributeType="enum", enumName="------------::")
                cmds.setAttr(f"{ik_ctrl}.Foot_Roll", channelBox=True)

                cmds.addAttr(ik_ctrl, longName="Toe_Heel_Roll",
                             attributeType="double", min=-60, max=60, defaultValue=0)
                cmds.setAttr(f"{ik_ctrl}.Toe_Heel_Roll", keyable=True)

                cmds.addAttr(ik_ctrl, longName="Ball_Roll",
                             attributeType="double", min=0, max=60, defaultValue=0)
                cmds.setAttr(f"{ik_ctrl}.Ball_Roll", keyable=True)

                cmds.addAttr(ik_ctrl, longName="Bank_Roll",
                             attributeType="double", min=-60, max=60, defaultValue=0)
                cmds.setAttr(f"{ik_ctrl}.Bank_Roll", keyable=True)

                cmds.addAttr(ik_ctrl, longName="Foot_Swivel",
                             attributeType="enum", enumName="------------::")
                cmds.setAttr(f"{ik_ctrl}.Foot_Swivel", channelBox=True)

                cmds.addAttr(ik_ctrl, longName="Toe_Swivel",
                             attributeType="double", min=-60, max=60, defaultValue=0)
                cmds.setAttr(f"{ik_ctrl}.Toe_Swivel", keyable=True)

                cmds.addAttr(ik_ctrl, longName="Ball_Swivel",
                             attributeType="double", min=-60, max=60, defaultValue=0)
                cmds.setAttr(f"{ik_ctrl}.Ball_Swivel", keyable=True)

                cmds.addAttr(ik_ctrl, longName="Heel_Swivel",
                             attributeType="double", min=-60, max=60, defaultValue=0)
                cmds.setAttr(f"{ik_ctrl}.Heel_Swivel", keyable=True)

                cmds.addAttr(ik_ctrl, longName="Set",
                             attributeType="enum", enumName="------------::")
                cmds.setAttr(f"{ik_ctrl}.Set", channelBox=True)

                # Auto_Rotate는 Foot Set CTRL로 완전 통합됨 —
                # FK/IK CTRL 각각에 중복으로 두지 않고 한 곳에서만
                # 관리한다(아래 _build_foot_set_ctrl류 참고).

                # Length_offset_upper/lower — 뼈(허벅지/종아리)에 대한
                # 직접적인 스케일 조정용 어트리뷰트. Plugin Setting의
                # "IK Length Offset 활성화" 전역 토글이 꺼져 있으면
                # 어트리뷰트 자체를 CTRL에 노출시키지 않는다(연결만
                # 안 하는 게 아니라 addAttr 자체를 건너뜀).
                _lo_settings_for_attr = self._leg_length_offset_settings.get(side, {})
                if _lo_settings_for_attr.get("enabled"):
                    _lo_upper_min = _lo_settings_for_attr.get("upper_min", 0.1)
                    _lo_upper_max = _lo_settings_for_attr.get("upper_max", 2)
                    _lo_lower_min = _lo_settings_for_attr.get("lower_min", 0.1)
                    _lo_lower_max = _lo_settings_for_attr.get("lower_max", 2)

                    cmds.addAttr(ik_ctrl, longName="Length_offset_upper",
                                 attributeType="double", min=_lo_upper_min,
                                 max=_lo_upper_max, defaultValue=1)
                    cmds.setAttr(f"{ik_ctrl}.Length_offset_upper", keyable=True)

                    cmds.addAttr(ik_ctrl, longName="Length_offset_lower",
                                 attributeType="double", min=_lo_lower_min,
                                 max=_lo_lower_max, defaultValue=1)
                    cmds.setAttr(f"{ik_ctrl}.Length_offset_lower", keyable=True)

                # IK Volume Offset — Length_offset_lower 바로 아래
                # (Limb Squash용, 제공된 순서 그대로).
                # min/max 기본값도 Length Offset과 완전히 동일한
                # 원칙(플러그인 세팅 "IK Volume Offset 활성화" 전역
                # 토글이 꺼져 있으면 addAttr 자체를 건너뜀).
                _vo_settings_for_attr = self._leg_volume_offset_settings.get(side, {})
                if _vo_settings_for_attr.get("enabled"):
                    _vo_upper_min = _vo_settings_for_attr.get("upper_min", 0.1)
                    _vo_upper_max = _vo_settings_for_attr.get("upper_max", 2)
                    _vo_lower_min = _vo_settings_for_attr.get("lower_min", 0.1)
                    _vo_lower_max = _vo_settings_for_attr.get("lower_max", 2)

                    cmds.addAttr(ik_ctrl, longName="Volume_offset_upper",
                                 attributeType="double", min=_vo_upper_min,
                                 max=_vo_upper_max, defaultValue=1)
                    cmds.setAttr(f"{ik_ctrl}.Volume_offset_upper", keyable=True)

                    cmds.addAttr(ik_ctrl, longName="Volume_offset_lower",
                                 attributeType="double", min=_vo_lower_min,
                                 max=_vo_lower_max, defaultValue=1)
                    cmds.setAttr(f"{ik_ctrl}.Volume_offset_lower", keyable=True)

                self._add_transition_attr(ik_ctrl, "Stretch", 0, 1, 0, f"{name}_{side}")

                # 원본 MEL엔 "Softness_DIr"(대문자 I가 중간에 낀 오타)
                # 로 되어 있었으나, 확정 후 정정함.
                cmds.addAttr(ik_ctrl, longName="Softness_Dir",
                             attributeType="enum", enumName="Positive:Negative:")
                cmds.setAttr(f"{ik_ctrl}.Softness_Dir", keyable=True)

                cmds.addAttr(ik_ctrl, longName="IK_Softness",
                             attributeType="double", min=0,
                             max=self._leg_ik_softness_max.get(side, 20.0),
                             defaultValue=0)
                cmds.setAttr(f"{ik_ctrl}.IK_Softness", keyable=True)

                self._add_transition_attr(ik_ctrl, "Lock_knee", 0, 1, 0, f"{name}_{side}")

                # Follow enum — "Root"(tier1) 부분은 동적으로 만들고
                # (Master-root면 "Master"), COG/Pelvis는 실제로 COG가
                # 존재하는 3단계 구조인지에 따라 개수 자체가 다르다:
                #   - 3단계(COG 있음): World/tier1/COG/Pelvis 넷 다
                #     각각 독립적인 Follow 대상(발이 COG를 따라갈지,
                #     Pelvis만 따라갈지 애니메이터가 선택 가능해야 함)
                #   - 2단계(바이패드, COG 없음): World/tier1/Pelvis
                #     셋만 — COG 자체가 없어서 옵션에서 뺀다.
                # self._cog_chain_driver는 COG 컴포넌트가 실제로
                # 빌드됐을 때만 채워지므로(_build_root 참고), 이걸로
                # "진짜 3단계 구조인지"를 판단한다. 각 라벨은 이미
                # tier 네이밍이 반영된 실제 컨트롤러 이름이라(예:
                # Master-root면 COG 역할이 "root_CTRL"), 접미사만
                # 떼어내면 그대로 정확한 라벨이 된다.
                _tier1_label = self._resolve_tier_name("tier1")
                _pelvis_label = (
                    (self._pelvis_chain_driver or "Pelvis")
                    .replace("_sub_CTRL", "").replace("_CTRL", "")
                )
                if self._cog_chain_driver:
                    _cog_label = (
                        self._cog_chain_driver
                        .replace("_sub_CTRL", "").replace("_CTRL", "")
                    )
                    _follow_enum = f"World:{_tier1_label}:{_cog_label}:{_pelvis_label}:"
                else:
                    _follow_enum = f"World:{_tier1_label}:{_pelvis_label}:"
                cmds.addAttr(ik_ctrl, longName="Follow",
                             attributeType="enum",
                             enumName=_follow_enum)
                cmds.setAttr(f"{ik_ctrl}.Follow", keyable=True)

                self._log(tr("빌드: {p0} — Foot IK 커스텀 어트리뷰트 15개 추가", p0=ik_ctrl))

            elif name == "arm":
                # Hand IK 커스텀 어트리뷰트 — 사용자가 제공한 원본
                # MEL 설계(min/max/default) 그대로. Roll/Swivel류는
                # Leg의 Reverse Foot 전용이라 Hand엔 없다. Length
                # Offset/LockKnee(Lock_elbow)는 Leg와 완전히 같은
                # 전역 토글을 공유한다.
                cmds.addAttr(ik_ctrl, longName="Set",
                             attributeType="enum", enumName="------------::")
                cmds.setAttr(f"{ik_ctrl}.Set", channelBox=True)

                _lo_settings_for_attr_arm = self._arm_length_offset_settings.get(side, {})
                if _lo_settings_for_attr_arm.get("enabled"):
                    _lo_u_min = _lo_settings_for_attr_arm.get("upper_min", 0.1)
                    _lo_u_max = _lo_settings_for_attr_arm.get("upper_max", 2)
                    _lo_l_min = _lo_settings_for_attr_arm.get("lower_min", 0.1)
                    _lo_l_max = _lo_settings_for_attr_arm.get("lower_max", 2)

                    cmds.addAttr(ik_ctrl, longName="Length_offset_upper",
                                 attributeType="double", min=_lo_u_min,
                                 max=_lo_u_max, defaultValue=1)
                    cmds.setAttr(f"{ik_ctrl}.Length_offset_upper", keyable=True)

                    cmds.addAttr(ik_ctrl, longName="Length_offset_lower",
                                 attributeType="double", min=_lo_l_min,
                                 max=_lo_l_max, defaultValue=1)
                    cmds.setAttr(f"{ik_ctrl}.Length_offset_lower", keyable=True)

                # IK Volume Offset — Leg와 완전히 동일한 원칙(Limb
                # Squash용, Length_offset_lower 바로 아래).
                _vo_settings_for_attr_arm = self._arm_volume_offset_settings.get(side, {})
                if _vo_settings_for_attr_arm.get("enabled"):
                    _vo_u_min = _vo_settings_for_attr_arm.get("upper_min", 0.1)
                    _vo_u_max = _vo_settings_for_attr_arm.get("upper_max", 2)
                    _vo_l_min = _vo_settings_for_attr_arm.get("lower_min", 0.1)
                    _vo_l_max = _vo_settings_for_attr_arm.get("lower_max", 2)

                    cmds.addAttr(ik_ctrl, longName="Volume_offset_upper",
                                 attributeType="double", min=_vo_u_min,
                                 max=_vo_u_max, defaultValue=1)
                    cmds.setAttr(f"{ik_ctrl}.Volume_offset_upper", keyable=True)

                    cmds.addAttr(ik_ctrl, longName="Volume_offset_lower",
                                 attributeType="double", min=_vo_l_min,
                                 max=_vo_l_max, defaultValue=1)
                    cmds.setAttr(f"{ik_ctrl}.Volume_offset_lower", keyable=True)

                self._add_transition_attr(ik_ctrl, "Stretch", 0, 1, 0, f"{name}_{side}")

                cmds.addAttr(ik_ctrl, longName="Softness_Dir",
                             attributeType="enum", enumName="Positive:Negative:")
                cmds.setAttr(f"{ik_ctrl}.Softness_Dir", keyable=True)

                cmds.addAttr(ik_ctrl, longName="IK_Softness",
                             attributeType="double", min=0,
                             max=self._arm_ik_softness_max.get(side, 20.0),
                             defaultValue=0)
                cmds.setAttr(f"{ik_ctrl}.IK_Softness", keyable=True)

                self._add_transition_attr(ik_ctrl, "Lock_elbow", 0, 1, 0, f"{name}_{side}")

                # Follow — Root/COG는 Leg와 동일한 동적 tier 로직을
                # 그대로 재사용하고(Master-root면 "Master", COG 없는
                # 바이패드 계보면 COG 슬롯 자체를 뺌), 4번째 슬롯만
                # Pelvis 대신 Clavicle(고정 라벨 "Clav")이다. 실제
                # 연결(blendMatrix 드라이버)은 _build_arm_follow가
                # clavicle_l_CTRL로 담당 — 여기는 어트리뷰트 노출만.
                _tier1_label_arm = self._resolve_tier_name("tier1")
                if self._cog_chain_driver:
                    _cog_label_arm = (
                        self._cog_chain_driver
                        .replace("_sub_CTRL", "").replace("_CTRL", "")
                    )
                    _hand_follow_enum = (
                        f"World:{_tier1_label_arm}:{_cog_label_arm}:Clav:")
                else:
                    _hand_follow_enum = f"World:{_tier1_label_arm}:Clav:"
                cmds.addAttr(ik_ctrl, longName="Follow",
                             attributeType="enum",
                             enumName=_hand_follow_enum)
                cmds.setAttr(f"{ik_ctrl}.Follow", keyable=True)

                self._log(tr("빌드: {p0} — Hand IK 커스텀 어트리뷰트 8개 추가", p0=ik_ctrl))

            mid_jnt = joints[len(joints) // 2]







            guide_prefix = self._get_limb_guide_prefix(name, side)
            guide_pv_name = f"{guide_prefix}_{side.lower()}_pv_GUIDE"
            if cmds.objExists(guide_pv_name):
                pv_pos = cmds.xform(guide_pv_name, q=True, ws=True, t=True)
            else:
                mid_pos = cmds.xform(mid_jnt, q=True, ws=True, t=True)
                pv_offset = scaled(0.3)
                pv_pos = [
                    mid_pos[0], mid_pos[1],
                    mid_pos[2] + (pv_offset if name == "leg" else -pv_offset),
                ]
            pv_rot = [0, 0, 0]
            pv_shape_sel = (shapes.get(f"{name}_pv_{side}")
                            or shapes.get(f"{name}_pv"))
            pv_shape = pv_shape_sel.get_shape() if pv_shape_sel else "octahedron"
            _pv_ctrl_name = f"{guide_prefix}_PV_{side.lower()}_IK_CTRL"
            pv_ctrl = ControlCurveFactory.create(
                pv_shape, _pv_ctrl_name, size=scaled(0.5), color=color,
            )
            self._apply_color(pv_ctrl, f"{name}_pv_{side}", color)
            pv_top = self._create_offset_hierarchy(pv_ctrl, pv_pos, pv_rot, self._cur_offset)

            _pv_offset_01 = (cmds.listRelatives(pv_top, children=True,
                                                 type="transform") or [None])[0]
            if _pv_offset_01:
                # 예전엔 pv_top(offset_local) 밑에 별도의 pv_follow
                # 노드를 새로 만들었는데, 이제는 pv_top 자신을 프리즈
                # (translate/rotate를 identity로 굽기)하고 이름을
                # "{...}_Follow"로 바꿔서 그 역할을 그대로 흡수한다.
                # 프리즈된 노드는 로컬 스페이스 피벗값 = 월드 스페이스
                # 피벗값이 되므로, blendMatrix 기반 설계에서 로컬/
                # 월드 스페이스 피벗을 통일하는 목적에 부합한다.
                cmds.select(pv_top)
                cmds.makeIdentity(pv_top, apply=True, translate=True,
                                  rotate=True, scale=False, normal=False)
                pv_top = cmds.rename(pv_top, f"{_pv_ctrl_name}_Follow")

                # Lock_knee(Leg)/Lock_elbow(Arm) 구현 대비 —
                # (개명된)Follow와 offset_01 사이에 스케일 블렌드용
                # 널을 하나 더 끼워 넣는다. 접미사는 leg면
                # "lockKnee", arm이면 "lockElbow" — 원본 스크립트가
                # 각각 그렇게 명명한다(팔도 이 널이 필요 없다는
                # 예전 가정은 틀렸음이 확인됨).
                #
                # 주의: cmds.group(empty=True)로 새로 만든 노드는
                # 월드 원점에서 생성된다. 그 다음 단순히 setAttr로
                # translate/rotate를 (0,0,0)으로 리셋하는 것만으론
                # (방금 프리즈+개명된) Follow의 위치로 정확히 안
                # 맞을 수 있다 — matchTransform -pivot으로 명시적
                # 으로 Follow의 피벗에 맞춰야 기즈모가 원점에 남지
                # 않고 제자리(Follow 위치)를 유지한다.
                _lockjoint_suffix = "lockKnee" if name == "leg" else "lockElbow"
                _pv_lockknee_grp = cmds.group(
                    empty=True,
                    name=(f"{guide_prefix}_PV_{side.lower()}_IK_offset_"
                          f"{_lockjoint_suffix}_scaleBlend"))
                cmds.parent(_pv_lockknee_grp, pv_top)
                cmds.matchTransform(_pv_lockknee_grp, pv_top, pivots=True)
                cmds.parent(_pv_offset_01, _pv_lockknee_grp)
                self._created_nodes.append(_pv_lockknee_grp)
            self._created_nodes.append(pv_top)
            cmds.parent(pv_top, ik_ctrl_grp)
            self._created_nodes.append(pv_ctrl)

            if name == "leg":
                # PV CTRL Follow — Foot IK CTRL의 Follow(World/tier1/
                # COG/Pelvis)랑 완전히 같은 판단(3단계면 COG도 포함,
                # 바이패드면 Pelvis만)에 "foot" 옵션 하나를 추가한다.
                # "foot"은 같은 쪽(L_PV→L_foot, R_PV→R_foot) Foot IK
                # CTRL을 가리킨다 — 표시는 "foot_l"처럼 사이드가 붙은
                # 실제 이름이 아니라 깔끔하게 "foot"으로 고정한다
                # (실제 연결 대상 판단은 이 컨트롤 자신의 side로
                # 하므로, 라벨에 사이드를 중복 표기할 필요가 없다).
                _pv_tier1_label = self._resolve_tier_name("tier1")
                _pv_pelvis_label = (
                    (self._pelvis_chain_driver or "Pelvis")
                    .replace("_sub_CTRL", "").replace("_CTRL", "")
                )
                if self._cog_chain_driver:
                    _pv_cog_label = (
                        self._cog_chain_driver
                        .replace("_sub_CTRL", "").replace("_CTRL", "")
                    )
                    _pv_follow_enum = (
                        f"World:{_pv_tier1_label}:{_pv_cog_label}:"
                        f"{_pv_pelvis_label}:foot:"
                    )
                else:
                    _pv_follow_enum = (
                        f"World:{_pv_tier1_label}:{_pv_pelvis_label}:foot:"
                    )
                cmds.addAttr(pv_ctrl, longName="Follow",
                             attributeType="enum", enumName=_pv_follow_enum)
                cmds.setAttr(f"{pv_ctrl}.Follow", keyable=True)

            elif name == "arm":
                # Hand PV Follow — Foot PV Follow와 동일한 동적
                # tier1/COG 판단에, 4번째를 Pelvis 대신 Clavicle
                # (고정 라벨 "Clav"), 5번째에 "Hand"(자기 쪽 Hand IK
                # CTRL, 실제 연결은 _build_arm_follow가 담당)를 추가.
                _pv_tier1_label_arm = self._resolve_tier_name("tier1")
                if self._cog_chain_driver:
                    _pv_cog_label_arm = (
                        self._cog_chain_driver
                        .replace("_sub_CTRL", "").replace("_CTRL", "")
                    )
                    _hand_pv_follow_enum = (
                        f"World:{_pv_tier1_label_arm}:{_pv_cog_label_arm}:"
                        f"Clav:Hand:"
                    )
                else:
                    _hand_pv_follow_enum = (
                        f"World:{_pv_tier1_label_arm}:Clav:Hand:"
                    )
                cmds.addAttr(pv_ctrl, longName="Follow",
                             attributeType="enum",
                             enumName=_hand_pv_follow_enum)
                cmds.setAttr(f"{pv_ctrl}.Follow", keyable=True)



            self._delete_guide_group(f"{guide_prefix}_{side.lower()}_pv_offset_local")







            set_shape_key = f"{guide_prefix}_set"
            guide_set_name = f"{guide_prefix}_{side.lower()}_set_GUIDE"
            _end_jnt = joints[-1]
            set_pos = self._guide_pos(guide_set_name, _end_jnt)
            set_shape_sel = (shapes.get(f"{set_shape_key}_{side}")
                             or shapes.get(set_shape_key))
            set_shape_name = set_shape_sel.get_shape() if set_shape_sel else "cross"
            set_ctrl_name = f"{guide_prefix}_{side.lower()}_Set_CTRL"
            _SET_PRESET_NAMES = {"circle", "square", "diamond", "cube", "sphere",
                                  "arrow", "cross", "rectangle", "octahedron"}
            _set_is_custom = set_shape_name not in _SET_PRESET_NAMES

            set_ctrl = ControlCurveFactory.create(
                set_shape_name, set_ctrl_name, size=scaled(0.5), color=color,
            )
            self._apply_color(set_ctrl, f"{set_shape_key}_{side}", color)

            # Set 컨트롤은 드롭다운 없이 항상 뼈 방향(bind pose 기준)을
            # 그대로 따르도록 고정한다 — 애니메이션 중 실시간 추적이
            # 아니라 정적인 베이스라인(그 위에 parentConstraint로
            # 관리)이라 괜찮고, 최신 리그 관례상 Set을 해당 부위에
            # 걸어 관리하되 뼈 방향성이 커브 회전에 그대로 반영되면
            # 통일감이 살아난다는 미감적 목적.
            #
            # 회전 기준 조인트: arm은 _end_jnt(=hand) 그대로 쓰지만,
            # leg는 _end_jnt(=joints[-1])가 foot이 아니라 toe가 되어
            # 버린다(다리 체인이 thigh→calf→foot→ball→toe로 5개라서).
            # foot 자신은 발목 관절이라 굽힘 각도에 따라 방향이 크게
            #흔들려서 기준으로 부적합 — 대신 안정적인 calf(정강이)
            # 뼈의 방향을 기준으로 쓴다. 이름 패턴으로 찾되(체인 순서
            # 변동에 안전), calf_twist 같은 곁가지는 comp.joints에
            # 애초에 안 들어있어서 걱정 없다. 못 찾으면 안전하게
            # _end_jnt로 폴백.
            _set_rot_jnt = _end_jnt
            if name == "leg" and _mid_bone_name:
                _mid_base_for_set = self._strip_side_suffix(
                    _mid_bone_name).lower().rstrip("_")
                for _j in joints:
                    if _mid_base_for_set and _mid_base_for_set in _j.split("|")[-1].lower():
                        _set_rot_jnt = _j
                        break

            if name == "leg" and not _set_is_custom:
                # calf의 전체 회전(rx,ry,rz)을 그대로 넣으면, 업벡터
                # 환경에 따라 걸리는 축 정렬용 보일러플레이트 성분까지
                # 같이 들어와서 offset_local이 예상 밖의 각도가 된다.
                # 실제로 의미 있는 값은 "이 업벡터 환경에서 방향성을
                # 만드는 메인 축"(X업이면 rx, Y업이면 ry, Z업이면 rz)
                # 하나뿐 — 그래서 읽는 축은 primary 업벡터에 따라
                # 동적으로 정하고, 쓰는 곳은 항상 offset_local의
                # rotateY 하나로 고정한다(X/Z는 월드 정렬 0 유지).
                # 사용자 지정은 이 블록 전체를 건너뛰고 순수 world-null만
                # 적용한다(아래 공용 분기).
                _calf_rot = cmds.xform(_set_rot_jnt, q=True, ws=True, ro=True)
                _leg_primary, _ = self._limb_axis_cache.get(
                    f"{side}_leg", ("+X", "+Y")
                )
                _leg_primary_axis = _leg_primary[-1]  # "+X" -> "X"
                _src_idx = {"X": 0, "Y": 1, "Z": 2}.get(_leg_primary_axis, 0)
                _calf_main_rot = _calf_rot[_src_idx]

                # L/R 미러링 특성상 같은 회전이 서로 다른 오일러
                # 분기(예: 179.99 vs 0.01)로 나올 수 있다 — 180 근처
                # 값은 0 근처로 언랩해서 L/R이 같은 표현을 쓰도록
                # 통일한다.
                if abs(_calf_main_rot) > 90:
                    _calf_main_rot = (_calf_main_rot - 180 if _calf_main_rot > 0
                                       else _calf_main_rot + 180)

                set_top = self._create_offset_hierarchy(
                    set_ctrl, set_pos, [0, 0, 0], self._cur_offset
                )
                # offset_local(=기즈모의 부모)이 아니라 set_ctrl 자신에
                # 회전을 걸고 바로 프리즈한다 — 이러면 회전이 CV에
                # 구워지고 ctrl의 트랜스폼은 다시 0으로 돌아가서,
                # "기즈모는 항상 월드 정렬, 셰이프만 calf 방향으로
                # 돈다"는 결과가 나온다.
                cmds.setAttr(f"{set_ctrl}.rotateY", _calf_main_rot)
                cmds.select(set_ctrl)
                cmds.makeIdentity(set_ctrl, apply=True, translate=False,
                                  rotate=True, scale=False, normal=False)
                self._log(
                    tr("{p0} 분기 진단: shape='{p1}' (사전등록), calf 기준={p2}, leg primary={p3} → raw={p4:.3f} → 언랩 후 rotateY={p5:.3f}", p0=set_ctrl_name, p1=set_shape_name, p2=_set_rot_jnt, p3=_leg_primary, p4=_calf_rot[_src_idx], p5=_calf_main_rot),
                )
            elif name == "leg" and _set_is_custom:
                # foot_Set_CTRL 사용자 지정: calf 기반 회전 계산을
                # 아예 안 거치고 순수 world-null(offset_rot=0)만
                # 적용한다 — 아래 공용 분기의 world-null 트릭이 그대로
                # 처리한다.
                set_top = self._create_offset_hierarchy(
                    set_ctrl, set_pos, [0, 0, 0], self._cur_offset
                )
                self._log(
                    tr("{p0} 분기 진단: shape='{p1}' (사용자지정) → 순수 world-null", p0=set_ctrl_name, p1=set_shape_name),
                )
            else:
                _set_rot = cmds.xform(_set_rot_jnt, q=True, ws=True, ro=True)
                set_top = self._create_offset_hierarchy(
                    set_ctrl, set_pos, _set_rot, self._cur_offset
                )
                self._log(
                    tr("{p0} 분기 진단: shape='{p1}' ({p2}), 기준={p3} → rot={p4}", p0=set_ctrl_name, p1=set_shape_name, p2=tr('사용자지정') if _set_is_custom else tr('사전등록'), p3=_set_rot_jnt, p4=[round(v, 3) for v in _set_rot]),
                )
            if _set_is_custom:
                # 사용자 지정: Arm IK 사용자지정과 동일한 트릭 — 기즈모는
                # 뼈 방향을 따르고, 셰이프(CV)는 원본 그대로 보존.
                _set_null = cmds.group(empty=True, world=True)
                cmds.matchTransform(set_ctrl, _set_null, rotation=True)
                cmds.delete(_set_null)
                cmds.select(set_ctrl)
                cmds.makeIdentity(set_ctrl, apply=True, translate=True,
                                  rotate=True, scale=True, normal=False)
            elif name == "leg":
                # foot_Set_CTRL 사전등록 전용 — offset_local이 X/Z는
                # 항상 월드 정렬(0)로 고정돼 있어서(Y만 calf 기준 동적
                # 반영), 그 위에 rotateX=90을 얹는 게 업벡터 환경과
                # 무관하게 항상 동일하게 통한다.
                cmds.setAttr(f"{set_ctrl}.rotateX", 90)
                cmds.select(set_ctrl)
                cmds.makeIdentity(set_ctrl, apply=True, translate=True,
                                  rotate=True, scale=True, normal=False)
            elif name == "arm":
                # hand_Set_CTRL 사전등록 전용 추가 오프셋 — upperArm
                # 앵커의 축 조합(primary, secondary) 기준.
                _HAND_SET_PRESET_BONE_DIR_TABLE = {
                    ("+X", "+Z"): ("X", 90),
                    ("+X", "-Z"): ("X", 90),
                    ("+X", "-Y"): None,
                    ("+X", "+Y"): None,
                    ("+Y", "+Z"): ("X", 90),
                    ("+Y", "-Z"): ("X", 90),
                    ("+Y", "+X"): ("Z", 90),
                    ("+Y", "-X"): ("Z", 90),
                    ("+Z", "+Y"): None,
                    ("+Z", "-Y"): None,
                    ("+Z", "+X"): ("Z", 90),
                    ("+Z", "-X"): ("Z", 90),
                }
                _arm_axis_key = self._limb_axis_cache.get(f"{side}_arm")
                _hand_set_extra = (_HAND_SET_PRESET_BONE_DIR_TABLE.get(_arm_axis_key)
                                    if _arm_axis_key else None)
                if _hand_set_extra:
                    _axis_letter, _axis_val = _hand_set_extra
                    cmds.setAttr(f"{set_ctrl}.rotate{_axis_letter}", _axis_val)
                    cmds.select(set_ctrl)
                    cmds.makeIdentity(set_ctrl, apply=True, translate=True,
                                      rotate=True, scale=True, normal=False)
                    self._log(
                        tr("Arm hand_Set 오프셋 {p0}: upperArm 축={p1} → rotate{p2}={p3} 추가 적용", p0=set_ctrl_name, p1=_arm_axis_key, p2=_axis_letter, p3=_axis_val),
                    )
                elif _arm_axis_key:
                    self._log(
                        tr("Arm hand_Set 오프셋 {p0}: upperArm 축={p1} → 추가 오프셋 없음(현행 유지)", p0=set_ctrl_name, p1=_arm_axis_key),
                    )
                else:
                    self._log(
                        tr("Arm hand_Set 오프셋 {p0}: upperArm 축 캐시를 찾지 못해 추가 오프셋 건너뜀", p0=set_ctrl_name),
                        level="경고",
                    )

            # Set CTRL의 최상위 offset_local이 limb_grp 밑에 그대로
            # 노출되어 있던 걸, 다른 IK/FK/ForeFoot처럼 전용 GRP로
            # 한 번 더 감싼다. GRP는 side 접두어(L_/R_)가 맨 앞에
            # 오는 규칙을 따른다.
            _set_ctrl_grp = cmds.group(
                empty=True, name=f"{side}_{guide_prefix}_Set_CTRL_GRP")
            cmds.parent(_set_ctrl_grp, limb_grp)
            self._created_nodes.append(_set_ctrl_grp)

            # foot_l_Set_offset_local(set_top) 프리즈 — 로컬 스페이스
            # 피벗값 = 월드 스페이스 피벗값으로 통일(blendMatrix 기반
            # 설계 원칙). 이 시점엔 아직 _set_ctrl_grp에 parent되기
            # 전이라(로컬=월드), 프리즈해도 위치가 안 바뀐다.
            cmds.select(set_top)
            cmds.makeIdentity(set_top, apply=True, translate=True,
                              rotate=True, scale=False, normal=False)

            cmds.parent(set_top, _set_ctrl_grp)
            self._created_nodes.append(set_ctrl)
            self._log(tr("빌드: {p0}", p0=set_ctrl_name))

            if name == "leg":
                # Foot Set CTRL 커스텀 어트리뷰트 — 사용자가 제공한
                # 원본 MEL 설계(min/max/default) 그대로. IKFK만
                # leg의 "전환 어트리뷰트 타입"(Float/Integer) 드롭다운
                # 값을 그대로 따르고, Ball/Toe는 서브 컨트롤 표시
                # 여부를 켜고 끄는 단순 토글이라 항상 integer로
                # 고정한다(부드럽게 전환될 이유가 없는 값이라서).
                cmds.addAttr(set_ctrl, longName="Set",
                             attributeType="enum", enumName="------------::")
                cmds.setAttr(f"{set_ctrl}.Set", channelBox=True)

                self._add_transition_attr(
                    set_ctrl, "IKFK", 0, 1, 0, f"leg_{side}")

                # Auto_Rotate — 원래 FK/IK CTRL 각각에 따로 두려고
                # 했으나, FK/IK 전환과 무관하게 발 자체의 자동 회전
                # 보정이라 개념상 FK/IK 공통이라고 판단해 Set CTRL로
                # 완전 통합했다. IKFK 전환 어트리뷰트 타입(Float/
                # Integer) 드롭다운을 그대로 같이 따른다.
                self._add_transition_attr(
                    set_ctrl, "Auto_Rotate", 0, 1, 0, f"leg_{side}")

                # Squash — IKFK/Auto_Rotate 바로 아래. 기존 Spine/
                # Addbone의 enum(Both/Stretch/Squash) 스위칭 구조와는
                # 다르게, Leg/Arm은 순수 0~1 플로트 값 하나로만 관리
                # 한다. IKFK와 동일하게 "IK 전환 어트리뷰트 타입"
                # 드롭다운을 그대로 따른다. Plugin Setting의 "Squash
                # 활성화" 전역 토글이 켜져 있을 때만 생성한다(실제로 지적된 문제 — 예전엔 디폴트로 항상
                # 켜져 있었음).
                if getattr(self, "_squash_enabled", False):
                    self._add_transition_attr(
                        set_ctrl, "Squash", 0, 1, 0, f"leg_{side}")

                cmds.addAttr(set_ctrl, longName="Leg_FK_visibility",
                             attributeType="enum", enumName="Auto:On:Off:")
                cmds.setAttr(f"{set_ctrl}.Leg_FK_visibility", channelBox=True)

                cmds.addAttr(set_ctrl, longName="Leg_IK_visibility",
                             attributeType="enum", enumName="Auto:On:Off:")
                cmds.setAttr(f"{set_ctrl}.Leg_IK_visibility", channelBox=True)

                # Foot_Scale — 스케일 값이라 "전환 어트리뷰트 타입"
                # (Float/Integer) 드롭다운과 무관하게 항상 double(float)
                # 로 고정한다. 0 이하로 내려가면 발이 뒤집히거나
                # 찌그러질 수 있어 최소값 0.1로 제한.
                cmds.addAttr(set_ctrl, longName="Foot_Scale",
                             attributeType="double", min=0.1, defaultValue=1)
                cmds.setAttr(f"{set_ctrl}.Foot_Scale", keyable=True)

                cmds.addAttr(set_ctrl, longName="Forefoot_CTRL",
                             attributeType="enum", enumName="------------::")
                cmds.setAttr(f"{set_ctrl}.Forefoot_CTRL", channelBox=True)

                cmds.addAttr(set_ctrl, longName="Ball",
                             attributeType="long", min=0, max=1, defaultValue=0)
                cmds.setAttr(f"{set_ctrl}.Ball", keyable=True)

                cmds.addAttr(set_ctrl, longName="Toe",
                             attributeType="long", min=0, max=1, defaultValue=0)
                cmds.setAttr(f"{set_ctrl}.Toe", keyable=True)

                self._log(tr("빌드: {p0} — Foot Set 커스텀 어트리뷰트 8개 추가", p0=set_ctrl))

            elif name == "arm":
                # Hand Set CTRL 커스텀 어트리뷰트 — 사용자가 제공한
                # 원본 MEL 설계(min/max/default) 그대로. Leg의
                # IKFK/Auto_Rotate와 동일한 전환 어트리뷰트 타입
                # 드롭다운을 그대로 따른다.
                cmds.addAttr(set_ctrl, longName="Set",
                             attributeType="enum", enumName="------------::")
                cmds.setAttr(f"{set_ctrl}.Set", channelBox=True)

                self._add_transition_attr(
                    set_ctrl, "IKFK", 0, 1, 0, f"{name}_{side}")

                self._add_transition_attr(
                    set_ctrl, "Auto_Rotate", 0, 1, 0, f"{name}_{side}")

                # Squash — Leg와 동일한 원칙(순수 0~1 플로트, "IK
                # 전환 어트리뷰트 타입" 드롭다운 연동). Plugin
                # Setting의 "Squash 활성화" 전역 토글이 켜져 있을
                # 때만 생성한다.
                if getattr(self, "_squash_enabled", False):
                    self._add_transition_attr(
                        set_ctrl, "Squash", 0, 1, 0, f"{name}_{side}")

                cmds.addAttr(set_ctrl, longName="Arm_IK_visibility",
                             attributeType="enum", enumName="Auto:On:Off:")
                cmds.setAttr(f"{set_ctrl}.Arm_IK_visibility", channelBox=True)

                cmds.addAttr(set_ctrl, longName="Arm_FK_visibility",
                             attributeType="enum", enumName="Auto:On:off:")
                cmds.setAttr(f"{set_ctrl}.Arm_FK_visibility", channelBox=True)

                cmds.addAttr(set_ctrl, longName="Hand_Scale",
                             attributeType="double", min=0.1, max=3, defaultValue=1)
                cmds.setAttr(f"{set_ctrl}.Hand_Scale", keyable=True)

                cmds.addAttr(set_ctrl, longName="Finger_CTRL",
                             attributeType="enum", enumName="------------::")
                cmds.setAttr(f"{set_ctrl}.Finger_CTRL", channelBox=True)

                cmds.addAttr(set_ctrl, longName="Finger",
                             attributeType="long", min=0, max=1, defaultValue=0)
                cmds.setAttr(f"{set_ctrl}.Finger", keyable=True)

                self._log(tr("빌드: {p0} — Hand Set 커스텀 어트리뷰트 8개 추가", p0=set_ctrl))

            self._delete_guide_group(f"{guide_prefix}_{side.lower()}_set_offset_local")


        # PV CTRL 회전 정렬 (Set CTRL은 위에서 뼈 방향으로 이미 처리됨)
        _pv_guide_prefix = self._get_limb_guide_prefix(name, side)
        _pv_name  = f"{_pv_guide_prefix}_PV_{side.lower()}_IK_CTRL"

        def _align_ctrl(ctrl_name, is_custom_shape):
            if not cmds.objExists(ctrl_name):
                return
            try:
                if is_custom_shape:
                    # 커스텀: world null matchTransform
                    _null = cmds.group(empty=True, world=True)
                    cmds.matchTransform(ctrl_name, _null, rotation=True)
                    cmds.delete(_null)
                    cmds.select(ctrl_name)
                    cmds.makeIdentity(ctrl_name, apply=True,
                                      translate=True, rotate=True, scale=True, normal=False)
                else:
                    # 사전등록: 기존 rotateX+90
                    cmds.setAttr(f"{ctrl_name}.rotateX", 90)
                    cmds.select(ctrl_name)
                    cmds.makeIdentity(ctrl_name, apply=True,
                                      translate=True, rotate=True, scale=True, normal=False)
            except Exception as _e:
                self._log(tr("경고: {p0} 정렬 실패 — {p1}", p0=ctrl_name, p1=_e))

        _pv_shape_sel  = (shapes.get(f"{name}_pv_{side}") or shapes.get(f"{name}_pv"))
        _pv_shape_name = _pv_shape_sel.get_shape() if _pv_shape_sel else "octahedron"
        _PRESET_NAMES  = {"circle","square","diamond","cube","sphere","arrow","cross",
                          "rectangle","octahedron"}
        _pv_is_custom  = _pv_shape_name not in _PRESET_NAMES

        _align_ctrl(_pv_name, _pv_is_custom)

        self._log(tr("빌드: {p0}_{p1} ({p2}개 FK + IK)", p0=side, p1=name, p2=len(joints)))




        try:
            self._build_limb_copy_bones(comp, build_fk=True, build_ik=True)
        except Exception as _ce:
            import traceback
            self._log(tr("카피본 빌드 실패 ({p0}_{p1}): {p2}", p0=side, p1=name, p2=_ce))
            self._log(traceback.format_exc())

        if name == "leg":
            _leg_build_steps = [
                (tr("Sub_1/Sub_2 서브체인"), self._build_leg_sub_chains),
                # Sub_noTwist_1/2를 "핵심 IK 체인"보다 앞으로 옮겼다
                # — 핵심 IK 체인의 ikHandle이 thigh/calf__CopyBone_IK
                # 를 실제로 솔빙해서 위치를 바꾸기 전에 먼저 복제해야,
                # calf_l_IK_CTRL(훨씬 이전, leg copy bone 생성 직후
                # 시점에 위치 스냅샷을 뜸)과 Sub_noTwist_2_calf가
                # 참조하는 시점이 서로 더 가까워져서 위치가 덜
                # 어긋난다(실제로 겪은 문제 — calf_l_IK_
                # CTRL 스냅샷 시점과 Sub_noTwist_2 생성 시점 사이에
                # 핵심 IK 체인이 끼어 있으면 그만큼 어긋날 여지가
                # 커짐). thigh 회전 오염 문제(복제 시점에 이미 IK로
                # 솔빙된 회전을 물려받던 것)도 이 순서 변경으로 함께
                # 해결된다 — 애초에 복제 시점 자체가 IK 솔빙 이전이라
                # 깨끗한 상태를 그대로 물려받는다.
                (tr("Sub_noTwist_1/2 순수 카피본"), self._build_leg_sub_chains_no_twist),
                (tr("핵심 IK 체인"), self._build_leg_core_ik),
                ("Forefoot Orient (aimConstraint)", self._build_leg_forefoot_orient),
                ("Stretch/Softness/LockKnee", self._build_leg_stretch_softness_lockknee),
                ("Length Offset", self._build_leg_length_offset),
                ("LockKnee/PV Scale Blend", self._build_leg_lockknee_pv_scaleblend),
                ("FK/IK PrtCon + Scale", self._build_leg_fkik_prtcon_and_scale),
                (tr("Follow 시스템"), self._build_leg_follow),
                (tr("PoleVector 연결 커브"), self._build_leg_pole_vector_curve),
                # Toe Fingers는 여기서 안 돌린다 — 개별 발가락 CTRL이
                # 이 시점엔 아직 안 만들어져 있을 수 있어서(빌드
                # 리스트상 leg가 개별 발가락보다 먼저 처리될 수 있음).
                # 전체 컴포넌트 루프가 끝난 뒤 후처리 단계에서 실행.
                #
            ]
            for _step_name, _step_fn in _leg_build_steps:
                try:
                    _step_fn(side)
                except Exception as _le:
                    import traceback
                    self._log(tr("Leg [{p0}] 빌드 실패 ({p1}): {p2}", p0=_step_name, p1=side, p2=_le))
                    self._log(traceback.format_exc())
        elif name == "arm":
            # Leg와 동일한 오케스트레이션 패턴 — ①~⑨ 단계가 여기에
            # 순서대로 추가될 예정. Visibility는 Finger CTRL_GRP가
            # 필요해서 지연 트리거(Finger 완료 직후)로 별도 처리 —
            # 이 리스트에는 없다.
            _arm_build_steps = [
                (tr("Sub_1/Sub_2 서브체인"), self._build_arm_sub_chains),
                # Sub_noTwist_1/2를 "핵심 IK 체인"보다 앞으로 옮겼다 —
                # Leg에서 확인된 것과 동일한 원칙:
                # 핵심 IK 체인의 ikHandle이 upperArm__CopyBone_IK를
                # 실제로 솔빙해서 회전을 바꾸기 전에 먼저 복제해야,
                # upperArm_l_IK_CTRL(훨씬 이전, arm copy bone 생성
                # 직후 시점에 위치 스냅샷을 뜸)과 Sub_noTwist_1이
                # 참조하는 시점이 서로 더 가까워지고, 복제 시점 자체가
                # 깨끗해서(IK 솔빙 이전) 회전 오염 문제도 함께
                # 해결된다.
                (tr("Sub_noTwist_1/2 순수 카피본"), self._build_arm_sub_chains_no_twist),
                (tr("핵심 IK 체인"), self._build_arm_core_ik),
                ("Stretch/Softness/LockElbow", self._build_arm_stretch_softness_lockelbow),
                ("Length Offset", self._build_arm_length_offset),
                (tr("PoleVector 연결 커브"), self._build_arm_pole_vector_curve),
                ("LockElbow/PV Scale Blend", self._build_arm_lockelbow_pv_scaleblend),
                ("FK/IK PrtCon", self._build_arm_fkik_prtcon),
                ("IKFK ScaleBlend + Hand_Scale", self._build_arm_ikfk_scaleblend_and_handscale),
                (tr("Follow 시스템"), self._build_arm_follow),
            ]
            for _step_name, _step_fn in _arm_build_steps:
                try:
                    _step_fn(side)
                except Exception as _ae:
                    import traceback
                    self._log(tr("Arm [{p0}] 빌드 실패 ({p1}): {p2}", p0=_step_name, p1=side, p2=_ae))
                    self._log(traceback.format_exc())


    #  Hand
















    def _build_limb_roll_pipeline(
            self, end_name: str, set_ctrl: str, prefix: str, src_ctrl: str,
            axis: str, roll_weight: float, rotate_joint: str = None):
        """src_ctrl(FK_CTRL 또는 IK_CTRL)의 로컬 rotate에서 스윙-
        트위스트 분해로 "롤" 성분을 뽑아, 마지막 multiplyDivide 노드
        이름을 반환한다(outputX가 최종 롤 각도 × roll_weight).
        src_ctrl이 없으면 아무 것도 만들지 않고 None을 반환한다.

        _build_limb_autorotate_forroll(트위스트 본이 없는 구조)과
        _build_leg_twist/_build_arm_twist(트위스트 본이 있는 구조)가
        공유하는 공용 파이프라인 — 원래 _build_limb_autorotate_
        forroll 안의 지역 함수였는데, 트위스트 있는 구조에도 완전히
        동일한 파이프라인이 필요해서(제공된 MEL 스크립트
        18-6/18-7) 독립 메서드로 승격했다.

        axis: 이 파이프라인의 소스가 된 관절(hand/foot) 자신의
            독립 판정 축(부호 없이 X/Y/Z) — 목적지(트위스트 본이나
            forearm/calf의 AutoRotate 널)의 축이 아니라, 소스 관절
            자신의 축을 쓴다.
        rotate_joint: 주어지면, 이 관절을 _detect_joint_axis_
            independent(method="1")로 판정해서 [제3축][보조축][주축]
            순서의 회전 순서를 quatToEuler.inputRotateOrder에 세팅
            한다(예: 주축 X, 보조축 Y면 제3축은 Z → "zyx"). 오일러
            각 분해가 회전 순서에 따라 값이 달라지는 성질 때문에,
            주축 하나만 뽑아 쓰는 이 파이프라인은 그 축이 마지막에
            분해되는 순서를 써야 나머지 두 축에 덜 오염된다(실제 테스트로 검증 완료). 지금은 hand_FK/IK,
            foot_FK(트위스트 있는 구조)에만 시범 적용 — None이면
            기존처럼 기본값(xyz)을 그대로 둔다.
        """
        if not cmds.objExists(src_ctrl):
            self._log(
                tr("{p0} Roll Pipeline: {p1}을 찾지 못해 {p2} 파이프라인 건너뜀", p0=end_name, p1=src_ctrl, p2=prefix)
            )
            return None

        # ── 축 판정(먼저) ─────────────────────────────────────────────
        # rotate_joint(손·발)를 방식1(월드업)로 판정해 주축·보조축을 구하고,
        # [제3축][보조축][주축] 회전 순서를 정한다. 롤 축(roll_axis)은 판정된
        # 주축으로 통일 — Bend 벡터(AX)·angleBetween 기준·출력 채널이 모두
        # 같은 축을 써야 한다. 판정 실패 시 넘겨받은 axis를 쓴다.
        roll_axis = (axis or "X")[-1].upper()
        _order_idx, _order_str = None, None
        if rotate_joint and cmds.objExists(rotate_joint):
            _pri_signed, _sec_signed = self._detect_joint_axis_independent(
                rotate_joint, "1")
            if _pri_signed and _sec_signed:
                _pri_letter = _pri_signed[-1]
                _sec_letter = _sec_signed[-1]
                _third_letter = next(
                    (a for a in ("X", "Y", "Z")
                     if a not in (_pri_letter, _sec_letter)), None)
                if _third_letter:
                    _order_str = (
                        _third_letter + _sec_letter + _pri_letter).lower()
                    _order_idx = {
                        "xyz": 0, "yzx": 1, "zxy": 2,
                        "xzy": 3, "yxz": 4, "zyx": 5,
                    }.get(_order_str)
                    if _pri_letter != roll_axis:
                        self._log(
                            tr("{p0} Roll Pipeline: 넘겨받은 축 {p1} 대신 {p2}의 판정 주축 {p3}를 롤 축으로 씀", p0=end_name, p1=roll_axis, p2=rotate_joint, p3=_pri_letter)
                        )
                    roll_axis = _pri_letter
                    if _order_idx is None:
                        self._log(
                            tr("{p0} Roll Pipeline: 회전 순서 {p1} 매핑 실패, 기본값 유지", p0=end_name, p1=_order_str)
                        )
                else:
                    self._log(
                        tr("{p0} Roll Pipeline: {p1} 제3축 계산 실패(primary={p2}, secondary={p3}), 기본값 유지", p0=end_name, p1=rotate_joint, p2=_pri_signed, p3=_sec_signed)
                    )
            else:
                self._log(
                    tr("{p0} Roll Pipeline: {p1} 축 감지 실패(부모/자식 모두 없음 등), 기본값 유지", p0=end_name, p1=rotate_joint)
                )
        AX = {"X": (1.0, 0.0, 0.0), "Y": (0.0, 1.0, 0.0), "Z": (0.0, 0.0, 1.0)}[roll_axis]

        # 컨트롤 회전 순서를 [제3][보조][주]로(애니메이터가 채널 박스에서 보는 순서 = 계산 순서)
        if _order_idx is not None and cmds.objExists(f"{src_ctrl}.rotateOrder"):
            cmds.setAttr(f"{src_ctrl}.rotateOrder", _order_idx)

        # ── 1. Bend(스윙) — 주축 벡터를 컨트롤 회전으로 돌린 방향 ─────────
        # 회전은 컨트롤에서 직접(Auto_Rotate를 채널에 미리 곱하면 굽힘·비틀기 비율이
        # 섞여 비선형이 된다 — Auto_Rotate는 아래 quatSlerp 비율로). 회전 순서는 컨트롤의
        # rotateOrder를 연결로(값 복사 아님 — 나중에 바뀌어도 따라감).
        _cm = cmds.createNode(
            "composeMatrix", name=f"{end_name}_{prefix}_composeMatrix_forRoll")
        self._created_nodes.append(_cm)
        cmds.connectAttr(f"{src_ctrl}.rotate", f"{_cm}.inputRotate", force=True)
        cmds.connectAttr(f"{src_ctrl}.rotateOrder", f"{_cm}.inputRotateOrder", force=True)

        # 주축 단위 벡터(translate만 있는 행렬). multMatrix는 행 규약이라
        # matrixIn[0]=T(AX), [1]=R → matrixSum의 translate = AX·R(회전된 주축).
        _tmp_cm = cmds.createNode(
            "composeMatrix",
            name=f"{end_name}_{prefix}_tmp_composeMatrix_forRoll")
        self._created_nodes.append(_tmp_cm)
        cmds.setAttr(f"{_tmp_cm}.inputTranslate", *AX)

        _mm = cmds.shadingNode(
            "multMatrix", asUtility=True,
            name=f"{end_name}_{prefix}_multMatrix_forRoll")
        self._created_nodes.append(_mm)
        cmds.connectAttr(f"{_tmp_cm}.outputMatrix", f"{_mm}.matrixIn[0]",
                         force=True)
        cmds.connectAttr(f"{_cm}.outputMatrix", f"{_mm}.matrixIn[1]", force=True)

        _dm = cmds.createNode(
            "decomposeMatrix", name=f"{end_name}_{prefix}_decomposeMatrix_forRoll")
        self._created_nodes.append(_dm)
        cmds.connectAttr(f"{_mm}.matrixSum", f"{_dm}.inputMatrix", force=True)

        # 원래 주축(AX) → 회전된 주축: 최단 회전 = Bend
        _ab = cmds.shadingNode(
            "angleBetween", asUtility=True,
            name=f"{end_name}_{prefix}_angleBetween_forRoll")
        self._created_nodes.append(_ab)
        cmds.setAttr(f"{_ab}.vector1", *AX)
        cmds.connectAttr(f"{_dm}.outputTranslate", f"{_ab}.vector2", force=True)

        # ── 2. Bend 역 ───────────────────────────────────────────────
        _aatq = cmds.shadingNode(
            "axisAngleToQuat", asUtility=True,
            name=f"{end_name}_{prefix}_axisAngleToQuat_forRoll")
        self._created_nodes.append(_aatq)
        cmds.connectAttr(f"{_ab}.axis", f"{_aatq}.inputAxis", force=True)
        cmds.connectAttr(f"{_ab}.angle", f"{_aatq}.inputAngle", force=True)

        _qinv = cmds.shadingNode(
            "quatInvert", asUtility=True,
            name=f"{end_name}_{prefix}_quatInvert_forRoll")
        self._created_nodes.append(_qinv)
        cmds.connectAttr(f"{_aatq}.outputQuat", f"{_qinv}.inputQuat", force=True)

        # ── 3. Roll = 회전 쿼터니언 × Bend 역(Maya 행 규약 — 주축만 도는 순수 비틀림) ──
        _etq = cmds.shadingNode(
            "eulerToQuat", asUtility=True,
            name=f"{end_name}_{prefix}_eulerToQuat_forRoll")
        self._created_nodes.append(_etq)
        cmds.connectAttr(f"{src_ctrl}.rotate", f"{_etq}.inputRotate", force=True)
        cmds.connectAttr(f"{src_ctrl}.rotateOrder", f"{_etq}.inputRotateOrder", force=True)

        _qprod = cmds.shadingNode(
            "quatProd", asUtility=True,
            name=f"{end_name}_{prefix}_quatProd_forRoll")
        self._created_nodes.append(_qprod)
        cmds.connectAttr(f"{_etq}.outputQuat", f"{_qprod}.input1Quat", force=True)
        cmds.connectAttr(f"{_qinv}.outputQuat", f"{_qprod}.input2Quat", force=True)

        # ── 4. 비율 = Auto_Rotate(quatSlerp: 항등 ↔ Roll) ─────────────────
        # 0이면 롤 없음, 1이면 롤 전부, 0.5면 롤의 정확히 절반(굽힘이 섞여도).
        _qslerp = cmds.shadingNode(
            "quatSlerp", asUtility=True,
            name=f"{end_name}_{prefix}_quatSlerp_forRoll")
        self._created_nodes.append(_qslerp)
        cmds.setAttr(f"{_qslerp}.input1QuatX", 0)
        cmds.setAttr(f"{_qslerp}.input1QuatY", 0)
        cmds.setAttr(f"{_qslerp}.input1QuatZ", 0)
        cmds.setAttr(f"{_qslerp}.input1QuatW", 1)
        cmds.connectAttr(f"{_qprod}.outputQuat", f"{_qslerp}.input2Quat",
                         force=True)
        if cmds.objExists(f"{set_ctrl}.Auto_Rotate"):
            cmds.connectAttr(f"{set_ctrl}.Auto_Rotate", f"{_qslerp}.inputT", force=True)
        else:
            cmds.setAttr(f"{_qslerp}.inputT", 1)

        # ── 5. 출력 — 순수 비틀림이라 주축 채널이 그대로 롤(짐벌 잠김 없음) ──────
        _qte = cmds.shadingNode(
            "quatToEuler", asUtility=True,
            name=f"{end_name}_{prefix}_quatToEuler1_forRoll")
        self._created_nodes.append(_qte)
        cmds.connectAttr(f"{_qslerp}.outputQuat", f"{_qte}.inputQuat", force=True)
        # 롤 축은 오일러 순서의 처음이나 마지막이어야 한다 — 가운데 축은 ±90°까지만 표현돼서
        # 90°를 넘는 롤이 180 − 롤로 나온다. 판정에 실패해도 롤 축이 마지막인 순서를 쓴다.
        cmds.setAttr(f"{_qte}.inputRotateOrder",
                     _order_idx if _order_idx is not None else {"X": 1, "Y": 2, "Z": 0}[roll_axis])
        if _order_idx is not None:
            self._log(
                tr("{p0}/{p1}: 회전 순서 {p2}({p3}) 세팅 완료(rotate_joint={p4}, primary={p5}, secondary={p6})", p0=_qte, p1=src_ctrl, p2=_order_str, p3=_order_idx, p4=rotate_joint, p5=_pri_signed, p6=_sec_signed)
            )

        # 가중치(roll_weight)는 Euler 변환 뒤 스칼라 곱 — 호출하는 쪽이 한 롤 값을
        # 여러 목적지(AutoRotate 널, 트위스트 본 여러 개)에 각자 비율로 나눠 쓴다.
        _mul = cmds.shadingNode(
            "multiplyDivide", asUtility=True,
            name=f"{end_name}_{prefix}_quatToEuler_mul")
        self._created_nodes.append(_mul)
        cmds.connectAttr(f"{_qte}.outputRotate{roll_axis}", f"{_mul}.input1X",
                         force=True)
        cmds.setAttr(f"{_mul}.input2X", roll_weight)
        return _mul

    def _apply_hinge_offset(self, top_off, root, mid, end, name, side):
        """FK 가운데(팔꿈치·무릎) 컨트롤의 오프셋 그룹을 가운데 뼈 축 둘레로 돌려, 열린 경첩 채널이
        바인드 자세에서 세 관절이 이루는 굽는 면의 법선이 되게 한다(조인트·스킨·preferredAngle은 그대로,
        FK와 뼈 사이 차이는 뒤에 거는 Prt_loc 컨스트레인트 오프셋이 받는다). 값은 오프셋 그룹의
        rbHingeOffset(도)에 남긴다. 곧은 팔다리(3° 미만)·판정이 이상한 경우(45° 초과)는 0."""
        from .builder.common import hinge_offset_deg, rot_about_axis
        try:
            pa = [abs(cmds.getAttr(f"{mid}.preferredAngle{a}") or 0.0) for a in "XYZ"]
            m = cmds.xform(mid, q=True, ws=True, matrix=True)
            p0, p1, p2 = (cmds.xform(n, q=True, ws=True, t=True) for n in (root, mid, end))
            if max(pa) > 1e-3:              # _mid_hinge_ctrl_axis와 같은 순서: preferredAngle 축
                k = max(range(3), key=lambda i: pa[i])
            else:                           # 없으면 굽는 면 법선에 가장 나란한 뼈 축
                u_ = [p1[i] - p0[i] for i in range(3)]
                f_ = [p2[i] - p1[i] for i in range(3)]
                n_ = [u_[1] * f_[2] - u_[2] * f_[1], u_[2] * f_[0] - u_[0] * f_[2], u_[0] * f_[1] - u_[1] * f_[0]]
                k = max(range(3), key=lambda i: abs(sum(m[i * 4 + c] * n_[c] for c in range(3))))
            hinge = m[k * 4:k * 4 + 3]
            ang = hinge_offset_deg(p0, p1, p2, hinge)
        except Exception as e:  # noqa: BLE001
            self._log(tr("경첩 오프셋({p0} {p1}): 계산 실패 — {p2}", p0=name, p1=side, p2=e))
            return 0.0
        if ang is None or abs(ang) < 0.05:
            ang = 0.0
        else:
            f = [p2[i] - p1[i] for i in range(3)]
            ln = math.sqrt(sum(c * c for c in f))
            f = [c / ln for c in f]
            w = cmds.xform(top_off, q=True, ws=True, matrix=True)
            rows = [w[r * 4:r * 4 + 3] for r in range(3)]
            rr = rot_about_axis(f, ang)
            new = [[sum(rows[r][k2] * rr[k2][c] for k2 in range(3)) for c in range(3)] for r in range(3)]
            cmds.xform(top_off, ws=True, matrix=new[0] + [0.0] + new[1] + [0.0] + new[2] + [0.0] + w[12:15] + [1.0])
            self._log(tr("경첩 오프셋({p0} {p1}): {p2} FK를 아래 뼈 축 둘레로 {p3:.2f}° — 굽는 면 기준 경첩",
                         p0=name, p1=side, p2=mid.split("|")[-1], p3=ang))
        try:
            if not cmds.attributeQuery("rbHingeOffset", node=top_off, exists=True):
                cmds.addAttr(top_off, longName="rbHingeOffset", attributeType="double")
            cmds.setAttr(f"{top_off}.rbHingeOffset", ang)
            cmds.setAttr(f"{top_off}.rbHingeOffset", lock=True)
        except Exception:  # noqa: BLE001
            pass
        return ang

    def _mid_hinge_ctrl_axis(self, root: str, mid: str, end: str, ctrl: str):
        """중간 마디(팔꿈치·무릎)가 굽는 경첩 축을 FK 컨트롤의 회전 채널 글자로
        (Mixamo·Tripo·Custom 공통 "자동"). 예전 "자동"은
        보조축을 추정해 썼는데, 그 추정이 에셋마다 달라 다리에서 Rz가 열리곤 했다.
          1) 중간 뼈의 preferredAngle이 걸린 축(정규화·Mixamo 초기화가 경첩
             축에 설정) → 2) 세 관절이 이루는 굽힘 평면의 법선에 가장 나란한
             축 → 3) Y.
        그 경첩 방향(월드)과 가장 나란한 컨트롤 축을 돌려준다(컨트롤이 뼈와
        다르게 놓여도 맞는 채널). 반환: (축 글자, 판정 근거)."""
        if not all(cmds.objExists(n) for n in (root, mid, end)):
            return "Y", tr("기본값 Y(뼈를 못 찾음)")
        m = cmds.xform(mid, q=True, ws=True, matrix=True)
        axes = []
        for i in range(3):
            v = m[i * 4:i * 4 + 3]
            ln = math.sqrt(sum(c * c for c in v)) or 1.0
            axes.append([c / ln for c in v])
        hinge, why = None, ""
        pa = [abs(cmds.getAttr(f"{mid}.preferredAngle{a}") or 0.0) for a in "XYZ"]
        if max(pa) > 1e-3:
            i = max(range(3), key=lambda k: pa[k])
            hinge, why = axes[i], f"preferredAngle {'XYZ'[i]}"
        else:
            p0, p1, p2 = (cmds.xform(n, q=True, ws=True, t=True) for n in (root, mid, end))
            a_ = [p1[k] - p0[k] for k in range(3)]
            b_ = [p2[k] - p1[k] for k in range(3)]
            n_ = [a_[1] * b_[2] - a_[2] * b_[1], a_[2] * b_[0] - a_[0] * b_[2],
                  a_[0] * b_[1] - a_[1] * b_[0]]
            if math.sqrt(sum(c * c for c in n_)) > 1e-6:
                i = max(range(3), key=lambda k: abs(sum(x * y for x, y in zip(axes[k], n_))))
                hinge, why = axes[i], tr("굽힘 평면 {p0}", p0='XYZ'[i])
        if hinge is None:
            hinge, why = axes[1], tr("기본값 Y")
        if not cmds.objExists(ctrl):
            return why.split()[-1] if why.split()[-1] in "XYZ" else "Y", why
        cm = cmds.xform(ctrl, q=True, ws=True, matrix=True)
        best = max(range(3), key=lambda k: abs(sum(
            x * y for x, y in zip(cm[k * 4:k * 4 + 3], hinge))) / (math.sqrt(sum(
                c * c for c in cm[k * 4:k * 4 + 3])) or 1.0))
        return "XYZ"[best], why


    def _build_limb_autorotate_forroll(
            self, limb_label: str, side: str, end_name: str,
            mid_autorot_null: str, mid_axis: str, copybone_grp: str,
            blend_ikfk: bool, roll_weight: float = 0.5) -> None:
        """Twist 본이 없는 구조(Mixamo 등)에서, Arm hand/Leg foot의
        회전에서 스윙-트위스트 분해로 "롤" 성분만 뽑아 mid_autorot_
        null(forearm/calf의 Prt_loc_AutoRotate)의 mid_axis 회전
        채널에 연결한다. 제공된 MEL 스크립트(18-4/18-5)를
        그대로 Python으로 옮긴 것 — 각도/축 계산 로직을 임의로
        바꾸지 않는다.

        이전 버전은 {end}_loc_forRoll 로케이터를 IK/FK_CTRL에
        parentConstraint로 걸어서 그 "월드" 회전을 읽었는데, 이러면
        예를 들어 hand 자신은 안 돌았는데 upperArm만 돌려도 로케이터
        회전값이 바뀌어서 AutoRotate가 작동하면 안 될 때 작동하는
        버그가 있었다. 로케이터/parentConstraint
        를 완전히 없애고, {end}_FK_CTRL/{end}_IK_CTRL 자신의 "로컬"
        rotate(부모 대비 상대 회전 — FK 체인 정의상 상위 관절이
        돌아도 안 바뀜)를 직접 소스로 쓰는 구조로 교체했다.

        limb_label: "Arm" 또는 "Leg" (노드 이름 접두사로는 쓰지 않고
            로그용으로만 사용).
        end_name: hand_l/foot_l — 실제 끝 뼈 이름(IK/FK/Set CTRL,
            reverse 노드 이름의 기준).
        mid_axis: forearm/calf의 독립 판정 축 문자(부호 없이 X/Y/Z) —
            _forearm_axis/_calf_axis를 그대로 받는다.
        blend_ikfk: True면 Arm처럼 IK_CTRL/FK_CTRL 파이프라인을 각각
            만들어 blendColors(blender=IKFK)로 블렌드한다. False면
            Leg처럼 FK 파이프라인만 만들고, blendColors의 color1은
            (0,0,0) 고정값 — IK 모드(IKFK=1)일 땐 롤 보정이 아예
            적용되지 않고, FK 모드(IKFK=0)일 때만 계산된 롤 값이
            나간다(알려준 Leg만의 구조 차이).
        roll_weight: 뽑아낸 롤 각도(Euler)에 곱하는 가중치. 트위스트
            본이 없는 구조는 forearm/calf 하나가 롤 보정을 전부
            떠안아야 해서, 트위스트 있는 구조보다 큰 값(예: 1)을
            쓴다. 트위스트 본이 있는 구조에 이 함수를 재사용할
            경우, 트위스트 본 개수에 맞는 분산 비율을 넘기면 된다
            (roll_weight 매개변수로 일반화).
        """
        if not cmds.objExists(end_name):
            self._log(
                tr("{p0} AutoRotate(ForRoll): {p1}을 찾지 못해 건너뜀", p0=limb_label, p1=end_name)
            )
            return

        _set_ctrl = f"{end_name}_Set_CTRL"

        _fk_mul = self._build_limb_roll_pipeline(
            end_name, _set_ctrl, "FK", f"{end_name}_FK_CTRL", mid_axis,
            roll_weight, rotate_joint=end_name)

        _bc = cmds.shadingNode(
            "blendColors", asUtility=True, name=f"{end_name}_quatToEuler_bc")
        self._created_nodes.append(_bc)

        if blend_ikfk:
            # Arm — IK_CTRL 파이프라인도 만들어서, color1(IK)/
            # color2(FK)를 IKFK로 블렌드한다.
            _ik_mul = self._build_limb_roll_pipeline(
                end_name, _set_ctrl, "IK", f"{end_name}_IK_CTRL", mid_axis,
                roll_weight, rotate_joint=end_name)
            if _ik_mul:
                cmds.connectAttr(f"{_ik_mul}.outputX", f"{_bc}.color1R", force=True)
            if _fk_mul:
                cmds.connectAttr(f"{_fk_mul}.outputX", f"{_bc}.color2R", force=True)
        else:
            # Leg — FK 파이프라인만 존재. color1(IK 모드일 때 나가는
            # 값)은 (0,0,0) 고정 — IK 모드에서는 롤 보정이 아예
            # 적용되지 않는다(알려준 Leg만의 구조 차이).
            cmds.setAttr(f"{_bc}.color1R", 0)
            cmds.setAttr(f"{_bc}.color1G", 0)
            cmds.setAttr(f"{_bc}.color1B", 0)
            if _fk_mul:
                cmds.connectAttr(f"{_fk_mul}.outputX", f"{_bc}.color2R", force=True)

        if cmds.objExists(f"{_set_ctrl}.IKFK"):
            cmds.connectAttr(f"{_set_ctrl}.IKFK", f"{_bc}.blender", force=True)

        # forearm/calf 독립 판정 축(mid_axis)에 맞는 채널로만 연결
        # 한다 — 스크립트의 "업벡터가 X면 Rx, Y면 Ry, Z면
        # Rz" 원칙을 _forearm_axis/_calf_axis로 동적 반영.
        if cmds.objExists(mid_autorot_null):
            cmds.connectAttr(f"{_bc}.outputR",
                             f"{mid_autorot_null}.rotate{mid_axis}", force=True)
        else:
            self._log(
                tr("{p0} AutoRotate(ForRoll): {p1}을 찾지 못해 최종 연결 건너뜀", p0=limb_label, p1=mid_autorot_null)
            )

        self._log(tr("빌드: {p0} AutoRotate(ForRoll) ({p1})", p0=limb_label, p1=side))

    def _detect_primary_axis_from_joint(self, joint: str, child_joint: str) -> str:
        """joint→child_joint 방향과 joint의 실제 월드 축(X/Y/Z) 중
        가장 가까운 축을 primary(길이 방향, 예: "+Y")로 반환한다.
        Leg의 thigh 축 감지(_find_axis_offset 계열)에서 secondary
        판정 없이 primary만 뽑아낸 범용 버전 — Addbone처럼 뼈가
        스켈레톤 어디에나 붙을 수 있는 임의 체인에도 그대로 쓸 수
        있다. 실패 시 None."""
        import maya.api.OpenMaya as om

        if not (cmds.objExists(joint) and cmds.objExists(child_joint)):
            return None
        try:
            mat = cmds.getAttr(f"{joint}.worldMatrix[0]")
            if mat and isinstance(mat[0], (list, tuple)):
                mat = list(mat[0])
            m = om.MMatrix(mat)
            ax = {
                "X": om.MVector(m[0], m[1], m[2]).normal(),
                "Y": om.MVector(m[4], m[5], m[6]).normal(),
                "Z": om.MVector(m[8], m[9], m[10]).normal(),
            }
            p0 = om.MVector(*cmds.xform(joint, q=True, ws=True, t=True))
            p1 = om.MVector(*cmds.xform(child_joint, q=True, ws=True, t=True))
            bone = (p1 - p0).normal()
            dots = {k: abs(bone * v) for k, v in ax.items()}
            pri = max(dots, key=dots.get)
            pri_s = "+" if (bone * ax[pri]) > 0 else "-"
            return pri_s + pri
        except Exception as e:
            self._log(tr("Addbone 축 감지 실패({p0}): {p1}", p0=joint, p1=e))
            return None




    def _build_fk_chain(self, comp, shapes, category: str):
        """Twist/Toe/Finger/Clavicle 단순 FK 체인 ctrl 생성.

        {side}_{comp.name}_CTRL_GRP(L_clavicle_CTRL_GRP, L_finger_
        CTRL_GRP 등)는 이 함수 앞부분(grp_name 계산)에서 만들어짐 —
        category 분기 쪽에서 찾지 말 것."""
        joints = comp.joints
        side = comp.side
        color = _SIDE_COLORS.get(side, 17)

        sizes = {"finger": 0.3, "toe": 0.3, "clavicle": 1.0,
                 "extra": 0.8, "foot": 0.8, "twist": 0.75}
        relative_multiplier = sizes.get(category, 0.5)
        neck_unit = self._CTRL_SCALE_X["head_neck"] * self._char_length
        size = relative_multiplier * neck_unit

        if category == "extra":
            grp_name = f"addbone_{comp.name}_CTRL_GRP"
            if cmds.objExists(grp_name):
                # 같은 이름의 addbone이 이미 있으면(이론상 skeleton_
                # analyzer의 base_name 추출이 정확하면 안 생겨야 하지만,
                # 혹시 모를 충돌에 대비한 안전장치) side를 붙여서 구분한다.
                grp_name = f"addbone_{side}_{comp.name}_CTRL_GRP"
        else:
            # *** 여기가 L_clavicle_CTRL_GRP / R_clavicle_CTRL_GRP /
            # L_finger_CTRL_GRP / R_finger_CTRL_GRP 등, "{side}_
            # {comp.name}_CTRL_GRP" 형태의 모든 그룹이 실제로 생성
            # 되는 지점이다(comp.name이 "clavicle"/"finger"/"toe"/
            # "twist" 등일 때). 이 grp를 "어느 버킷에 파렌팅할지"는
            # 한참 아래 category 분기(if category in ("finger",
            # "toe")/elif category == "twist"/elif category ==
            # "clavicle" 등)에서 정하는데, 그룹 자체는 이미 여기서
            # 만들어져 있다 — grp 생성 코드를 category 분기 쪽에서
            # 찾으면 안 나온다(문자열 리터럴이 아니라 f"{side}_
            # {comp.name}_CTRL_GRP" 변수 조합이라 grep도 잘 안 걸림,
            # 이전에 여기서 헤맸던 적 있음).
            grp_name = f"{side}_{comp.name}_CTRL_GRP"
            if cmds.objExists(grp_name):
                grp_name = f"{side}_{comp.name}_{category}_CTRL_GRP"
        grp = cmds.group(empty=True, name=grp_name)

        # Addbone(extra) 전용 — FK 체인을 "이전 컨트롤러의 자식으로
        # 중첩"하는 기존 DAG 구조 대신, 별도의 평면(형제) 그룹
        # {comp.name}_FK_CTRL_GRP를 만들어서 모든 FK offset_local이
        # 이 그룹 바로 밑에 형제로 나란히 위치하게 한다(제공된 목표 구조 반영 — IK 온오프와 무관하게 항상 적용).
        _extra_fk_grp = None
        if category == "extra":
            _extra_fk_grp = cmds.group(
                empty=True, name=f"{comp.name}_FK_CTRL_GRP")
            cmds.parent(_extra_fk_grp, grp)
            self._created_nodes.append(_extra_fk_grp)

        if category in ("finger", "toe"):
            # finger는 {side}_ARM_GRP, toe는 {side}_LEG_GRP 밑에 정리.
            _bucket_name = f"{side}_ARM_GRP" if category == "finger" else f"{side}_LEG_GRP"
            _bucket = self._get_or_create_bucket_grp(_bucket_name)

            # toe(개별 발가락: index/middle/ring/pinky/thumb)는
            # 핵심 toe(L_toe_CTRL_GRP, ForeFoot 밑에 있음)랑 이름이
            # 겹치지 않도록 "_sub_"를 붙인다. finger는 이런 충돌이
            # 없어서 그대로 둔다.
            if category == "toe":
                parent_grp_name = f"{side}_toe_sub_CTRL_GRP"
            else:
                parent_grp_name = f"{side}_{category}_CTRL_GRP"
            if not cmds.objExists(parent_grp_name):
                parent_grp = cmds.group(empty=True, name=parent_grp_name)
                cmds.parent(parent_grp, _bucket)
                self._created_nodes.append(parent_grp)
            cmds.parent(grp, parent_grp_name)
        elif category == "twist":
            # T_arm/T_leg처럼 comp.name에 arm/leg가 들어있어서, 이걸로
            # 어느 버킷(ARM/LEG)에 속하는지 판단한다.
            _is_leg_twist = "leg" in comp.name.lower()
            _bucket_name = f"{side}_LEG_GRP" if _is_leg_twist else f"{side}_ARM_GRP"
            _bucket = self._get_or_create_bucket_grp(_bucket_name)
            cmds.parent(grp, _bucket)
        elif category == "extra":
            # 그룹으로 묶이는 Addbone(같은 base 이름 멤버 2개 이상)은
            # {base}_CTRL_GRP로 한 번 더 감싸고, 단독 멤버는
            # ADDBONE_GRP 바로 밑에 직접 넣는다 — rig_GRP 밑
            # Addbone_IK_offset 구조와 완전히 동일한 원칙.
            cmds.parent(grp, self._resolve_addbone_fk_null_parent(comp))
        elif category == "clavicle":
            # _build_limb에서 "if name == 'clavicle':"로 일찍 return되어
            # 이 함수로 넘어오는 경로 — arm과 같은 버킷에 들어가야 한다.
            _bucket = self._get_or_create_bucket_grp(f"{side}_ARM_GRP")
            cmds.parent(grp, _bucket)
        else:
            cmds.parent(grp, "Ctrl_GRP")
        self._created_nodes.append(grp)







        # toe/twist/finger: limb_axis_cache(thigh 기준) primary/secondary 사용
        # toe/twist 자체 joint 방향이 아닌 thigh 기준으로 분기 통일
        _fc_limb_name = "arm" if ("arm" in comp.name.lower() or category == "clavicle") else "leg"
        _fc_cached    = self._limb_axis_cache.get(f"{comp.side}_{_fc_limb_name}")
        if _fc_cached:
            _fc_primary   = _fc_cached[0]
            _fc_secondary = _fc_cached[1]
        else:
            _fc_primary   = "+Y"  # 폴백
            _fc_secondary = "-X"

        prev_ctrl = None

        # addbone(extra) 전용: 이 컴포넌트 전체가 속한 앵커의 축을
        # 체인 시작 조인트 기준으로 한 번만 계산해서, 체인 내 모든
        # 조인트에 동일하게 적용한다(팔이면 팔, 다리면 다리, 몸통이면
        # 몸통 컨벤션 하나로 일관되게).
        _extra_anchor_pri = None
        if comp.comp_type == "extra" and joints:
            _extra_anchor_pri, _extra_anchor_sec = \
                self._get_addbone_anchor_axis(joints[0])

        for idx, jnt in enumerate(joints):
            short = jnt.split("|")[-1]
            pos = cmds.xform(jnt, q=True, ws=True, t=True)
            rot = cmds.xform(jnt, q=True, ws=True, ro=True)

            shape_key = self._get_section_key(comp)
            shape_sel = shapes.get(shape_key, None)

            comp_type = comp.comp_type
            _fc_fallback_to_preset = False
            if (shape_sel is not None
                    and hasattr(shape_sel, "is_per_component")
                    and shape_sel.is_per_component()):
                if comp_type == "twist":
                    _per_k = f"{shape_key}_{short}"
                elif comp_type == "toe":
                    _per_k = f"toe_{comp.side}_{comp.name}"
                elif comp_type == "finger":

                    _per_k = f"finger_{comp.side}_{short}"
                elif comp_type == "extra":
                    _per_k = f"{shape_key}_{short}"
                else:
                    _per_k = None
                if _per_k:
                    _per_s = shapes.get(_per_k)
                    if _per_s and _per_s.get_shape():
                        shape_sel = _per_s
                    else:
                        _fc_fallback_to_preset = True
                else:
                    _fc_fallback_to_preset = True
            if (_fc_fallback_to_preset
                    and shape_sel is not None
                    and hasattr(shape_sel, "get_preset_shape")):
                shape_name = shape_sel.get_preset_shape() or "circle"
            else:
                shape_name = (shape_sel.get_shape() if shape_sel else None) or "circle"
            # Addbone(extra)만 이름에 "_FK_"를 명시한다 — IK CTRL
            # (끝단, "_IK_CTRL")이 생길 수 있는 컴포넌트라 "tail_03_
            # CTRL"처럼 FK 여부가 이름에 안 드러나면 헷갈릴 수 있다
            # (실제로 지적된 문제 — IK 생성 온오프와 무관
            # 하게 항상 이렇게 명명한다). Finger/Toe/Twist 등 다른
            # category는 원래 명명 관례 그대로 유지한다.
            _ctrl_name = f"{short}_FK_CTRL" if category == "extra" else f"{short}_CTRL"
            ctrl = ControlCurveFactory.create(
                shape_name, _ctrl_name, size=size, color=color, axis="x",
            )
            self._apply_color(ctrl, shape_key, color)

            _PRESET_NAMES_LIMB = {
                "circle", "square", "diamond", "cube", "sphere",
                "arrow", "cross", "rectangle", "octahedron",
            }
            _is_custom = shape_name not in _PRESET_NAMES_LIMB

            self._log(
                tr("{p0} ({p1}) 분기 진단: shape='{p2}' ({p3})", p0=_ctrl_name, p1=comp_type, p2=shape_name, p3=tr('사용자지정') if _is_custom else tr('사전등록')),
            )

            top_off = self._create_offset_hierarchy(ctrl, pos, rot, self._cur_offset)

            # finger 전용 — offset_local과 offset_01 사이에 SDK_01~04
            # (빈 그룹, Set Driven Key용 자리)를 끼워넣는다. 향후
            # 손가락 커브(휘어짐 보정 등) 관련 드리븐키를 여기에 연결할
            # 예정 — 지금은 구조만 만든다. 위치/회전은 로컬 (0,0,0)
            # 으로, 기존 offset 체인 패턴과 일관되게 맞춘다.
            _FINGER_SDK_COUNT = 4
            if comp.comp_type == "finger":
                _fin_child = (cmds.listRelatives(top_off, children=True,
                                                  type="transform") or [None])[0]
                if _fin_child:
                    _sdk_parent = top_off
                    for _sdk_i in range(1, _FINGER_SDK_COUNT + 1):
                        _sdk = cmds.group(
                            empty=True, name=f"{short}_offset_SDK_{_sdk_i:02d}")
                        cmds.parent(_sdk, _sdk_parent)
                        cmds.setAttr(f"{_sdk}.translate", 0, 0, 0, type="double3")
                        cmds.setAttr(f"{_sdk}.rotate", 0, 0, 0, type="double3")
                        self._created_nodes.append(_sdk)
                        _sdk_parent = _sdk
                    cmds.parent(_fin_child, _sdk_parent)

            # chain root primary 기반 직교 보정 — addbone(extra)은
            # 이미 위 _create_offset_hierarchy(ctrl, pos, rot, ...)에서
            # offset_local.rotate = rot(조인트 자신의 월드 회전)을 그대로
            # 물려받아서, ctrl이 이미 matchTransform(ctrl, jnt)와 동등한
            # 결과다. 여기 추가 보정을 얹으면 오히려 그 결과를 불필요하게
            # 틀어버리므로, addbone은 이 블록 전체를 건너뛴다.
            if comp.comp_type == "extra":
                # addbone 사전등록 전용 추가 오프셋 — 앵커(팔=upperArm,
                # 다리=thigh, 몸통=spine_01)의 primary 축에 따라 결정.
                # secondary는 혼용이 있어서 무시하고 primary만 본다.
                # X업 앵커: 보정 없음(현행 유지, 정상)
                # Y업 앵커: rotateZ = 90 (절대값) 후 프리즈
                # Z업 앵커: rotateY = 90 (절대값) 후 프리즈
                if not _is_custom and _extra_anchor_pri:
                    if _extra_anchor_pri.endswith("Y"):
                        cmds.setAttr(f"{ctrl}.rotateZ", 90)
                        cmds.select(ctrl)
                        cmds.makeIdentity(ctrl, apply=True, translate=False,
                                          rotate=True, scale=False, normal=False)
                    elif _extra_anchor_pri.endswith("Z"):
                        cmds.setAttr(f"{ctrl}.rotateY", 90)
                        cmds.select(ctrl)
                        cmds.makeIdentity(ctrl, apply=True, translate=False,
                                          rotate=True, scale=False, normal=False)
                    # X업 앵커: 아무 것도 안 함(현행 유지, 정상)
            elif _fc_primary.endswith("Y"):
                if not _is_custom:
                    cmds.setAttr(f"{ctrl}.rotateZ",
                                 cmds.getAttr(f"{ctrl}.rotateZ") + 90)
                    cmds.select(ctrl)
                    cmds.makeIdentity(ctrl, apply=True, translate=False,
                                      rotate=True, scale=False, normal=False)
            elif _fc_primary.endswith("Z"):
                if not _is_custom:
                    cmds.setAttr(f"{ctrl}.rotateY",
                                 cmds.getAttr(f"{ctrl}.rotateY") - 90)
                    cmds.select(ctrl)
                    cmds.makeIdentity(ctrl, apply=True, translate=False,
                                      rotate=True, scale=False, normal=False)
                # 커스텀: world null matchTransform으로 처리 (아래 블록에서)

            # twist/toe Y업 커스텀 추가 오프셋
            _comp_side = comp.side
            _sec = _fc_secondary
            # ── 커스텀 오프셋 ────────────────────────────────────────────────
            if _is_custom:
                if (category != "clavicle"             # clavicle은 별도 처리
                        and (_fc_limb_name == "arm"   # armFK / armTwist
                        or category == "finger"        # finger
                        or comp.comp_type == "twist"   # armTwist / legTwist
                        or comp.comp_type == "toe"     # legToe
                        or comp.comp_type == "extra")):  # addbone
                    # world 정렬 null → matchTransform → freeze
                    _null = cmds.group(empty=True, world=True)
                    cmds.matchTransform(ctrl, _null, rotation=True)
                    cmds.delete(_null)
                    cmds.select(ctrl)
                    cmds.makeIdentity(ctrl, apply=True, translate=True,
                                      rotate=True, scale=True, normal=False)

                elif _fc_primary.endswith("Y"):
                    # leg Y업 커스텀 오프셋 테이블 보존
                    _comp_side = comp.side
                    _sec = _fc_secondary
                    if comp.comp_type == "toe":
                        _limb_n_t = "leg"
                        _cached_t = self._limb_axis_cache.get(f"{_comp_side}_{_limb_n_t}")
                        if _cached_t:
                            _sec = _cached_t[1]
                        _TOE_CUSTOM_Y = {
                            ("L", "-X"): (90,    0,    0), ("L", "+X"): (-90,   0,    0),
                            ("L", "+Z"): (-180,  0,   90), ("L", "-Z"): (-180,  0,  -90),
                            ("R", "+X"): (90,    0,    0), ("R", "-X"): (-90,   0,    0),
                            ("R", "-Z"): (-180,  0,   90), ("R", "+Z"): (-180,  0,  -90),
                        }
                        _ops = _TOE_CUSTOM_Y.get((_comp_side, _sec))
                        if _ops:
                            _rx, _ry, _rz = _ops
                            if _rx:
                                cmds.setAttr(f"{ctrl}.rotateX",
                                             cmds.getAttr(f"{ctrl}.rotateX") + _rx)
                            if _ry:
                                cmds.setAttr(f"{ctrl}.rotateY",
                                             cmds.getAttr(f"{ctrl}.rotateY") + _ry)
                            if _rz:
                                cmds.setAttr(f"{ctrl}.rotateZ",
                                             cmds.getAttr(f"{ctrl}.rotateZ") + _rz)
                            cmds.select(ctrl)
                            cmds.makeIdentity(ctrl, apply=True, translate=False,
                                              rotate=True, scale=False, normal=False)
                        _CUSTOM_Y2 = {
                            ("L", "+X"): -180, ("L", "-Z"): -90, ("L", "+Z"):  90,
                            ("R", "+X"):  180, ("R", "-Z"): -90, ("R", "+Z"):  90,
                        }
                        _ry2 = _CUSTOM_Y2.get((_comp_side, _sec))
                        if _ry2 is not None:
                            cmds.setAttr(f"{ctrl}.rotateY",
                                         cmds.getAttr(f"{ctrl}.rotateY") + _ry2)
                            cmds.select(ctrl)
                            cmds.makeIdentity(ctrl, apply=True, translate=False,
                                              rotate=True, scale=False, normal=False)
                            # 2차 적용
                            cmds.setAttr(f"{ctrl}.rotateY",
                                         cmds.getAttr(f"{ctrl}.rotateY") + _ry2)
                            cmds.select(ctrl)
                            cmds.makeIdentity(ctrl, apply=True, translate=False,
                                              rotate=True, scale=False, normal=False)
                        _TOE_CUSTOM_Y2 = {
                            ("L", "-X"): (180,  0,   0), ("L", "+X"): (0,  180,   0),
                            ("L", "+Z"): (-90,  0,   0), ("L", "-Z"): (-90,  0,   0),
                            ("R", "+X"): (180,  0,   0), ("R", "-X"): (0,  180,   0),
                            ("R", "-Z"): (-90,  0,   0), ("R", "+Z"): (-90,  0,   0),
                        }
                        _ops2 = _TOE_CUSTOM_Y2.get((_comp_side, _sec))
                        if _ops2:
                            _rx2, _ry2b, _rz2 = _ops2
                            if _rx2:
                                cmds.setAttr(f"{ctrl}.rotateX",
                                             cmds.getAttr(f"{ctrl}.rotateX") + _rx2)
                            if _ry2b:
                                cmds.setAttr(f"{ctrl}.rotateY",
                                             cmds.getAttr(f"{ctrl}.rotateY") + _ry2b)
                            if _rz2:
                                cmds.setAttr(f"{ctrl}.rotateZ",
                                             cmds.getAttr(f"{ctrl}.rotateZ") + _rz2)
                            cmds.select(ctrl)
                            cmds.makeIdentity(ctrl, apply=True, translate=False,
                                              rotate=True, scale=False, normal=False)

                elif _fc_primary.endswith("Z"):
                    # leg Z업 커스텀: world null matchTransform
                    _zfc_key = (comp.side, _fc_secondary)
                    _null = cmds.group(empty=True, world=True)
                    cmds.matchTransform(ctrl, _null, rotation=True)
                    cmds.delete(_null)
                    cmds.select(ctrl)
                    cmds.makeIdentity(ctrl, apply=True, translate=True,
                                      rotate=True, scale=True, normal=False)
                    if comp.comp_type == "twist":
                        _TWIST_Z_CUSTOM = {
                            ("L","+Y"): (0, 0, -180), ("L","-X"): (0, 0, -90),
                            ("L","+X"): (0, 0,   90),
                            ("R","-Y"): (0, 0, -180), ("R","+X"): (0, 0, -90),
                            ("R","-X"): (0, 0,   90),
                        }
                        _tw_z_ops = _TWIST_Z_CUSTOM.get(_zfc_key)
                        if _tw_z_ops:
                            _, _, _tw_rz = _tw_z_ops
                            if _tw_rz:
                                cmds.setAttr(f"{ctrl}.rotateZ",
                                             cmds.getAttr(f"{ctrl}.rotateZ") + _tw_rz)
                            cmds.select(ctrl)
                            cmds.makeIdentity(ctrl, apply=True, translate=False,
                                              rotate=True, scale=False, normal=False)

                elif _fc_primary.endswith("X"):
                    # leg X업 커스텀: world null matchTransform
                    _xfc_key = (comp.side, _fc_secondary)
                    _null = cmds.group(empty=True, world=True)
                    cmds.matchTransform(ctrl, _null, rotation=True)
                    cmds.delete(_null)
                    cmds.select(ctrl)
                    cmds.makeIdentity(ctrl, apply=True, translate=True,
                                      rotate=True, scale=True, normal=False)
                    if comp.comp_type == "twist":
                        _TWIST_X_CUSTOM = {
                            ("L","-Y"):(  0,   0,  90), ("L","+Y"):(  0, 180,  90),
                            ("L","-Z"):(  0, -90,  90), ("L","+Z"):(-90,  90,   0),
                            ("R","+Y"):(  0,   0,  90), ("R","-Y"):(  0, 180,  90),
                            ("R","+Z"):(  0, -90,  90), ("R","-Z"):(-90,  90,   0),
                        }
                        _tw_x_ops = _TWIST_X_CUSTOM.get(_xfc_key)
                        if _tw_x_ops:
                            _tw_rx, _tw_ry, _tw_rz = _tw_x_ops
                            if _tw_rx:
                                cmds.setAttr(f"{ctrl}.rotateX",
                                             cmds.getAttr(f"{ctrl}.rotateX") + _tw_rx)
                            if _tw_ry:
                                cmds.setAttr(f"{ctrl}.rotateY",
                                             cmds.getAttr(f"{ctrl}.rotateY") + _tw_ry)
                            if _tw_rz:
                                cmds.setAttr(f"{ctrl}.rotateZ",
                                             cmds.getAttr(f"{ctrl}.rotateZ") + _tw_rz)
                            cmds.select(ctrl)
                            cmds.makeIdentity(ctrl, apply=True, translate=False,
                                              rotate=True, scale=False, normal=False)

            # ── 사전등록 추가 오프셋 ───────────────────────────────────────────
            else:
                if _fc_primary.endswith("Y"):
                    # Y업 twist 프리셋: secondary=Z → rY-90
                    if comp.comp_type == "twist":
                        _limb_cache = getattr(self, "_limb_axis_cache", {})
                        _limb_n = "arm" if "arm" in comp.name.lower() else "leg"
                        _cache_key = f"{comp.side}_{_limb_n}"
                        _twist_sec = _limb_cache.get(_cache_key, (None, _fc_secondary))[1]
                        if _twist_sec.endswith("Z"):
                            cmds.setAttr(f"{ctrl}.rotateY",
                                         cmds.getAttr(f"{ctrl}.rotateY") - 90)
                            cmds.select(ctrl)
                            cmds.makeIdentity(ctrl, apply=True, translate=False,
                                              rotate=True, scale=False, normal=False)

                elif _fc_primary.endswith("Z"):
                    # Z업 twist 프리셋 1차
                    if comp.comp_type == "twist":
                        _TWIST_Z_PRESET = {
                            ("L", "-X"): (  0, 0, -90), ("L", "+X"): (-90, 0,   0),
                            ("R", "+X"): (  0, 0, -90), ("R", "-X"): (  0, 0, -90),
                        }
                        _tz_ops = _TWIST_Z_PRESET.get((comp.side, _fc_secondary))
                        if _tz_ops:
                            _tz_rx, _tz_ry, _tz_rz = _tz_ops
                            if _tz_rx:
                                cmds.setAttr(f"{ctrl}.rotateX",
                                             cmds.getAttr(f"{ctrl}.rotateX") + _tz_rx)
                            if _tz_rz:
                                cmds.setAttr(f"{ctrl}.rotateZ",
                                             cmds.getAttr(f"{ctrl}.rotateZ") + _tz_rz)
                            cmds.select(ctrl)
                            cmds.makeIdentity(ctrl, apply=True, translate=False,
                                              rotate=True, scale=False, normal=False)
                        # Z업 twist 프리셋 2차
                        _TWIST_Z_PRESET2 = {
                            ("L", "+X"): (-90, 0, -90),
                        }
                        _tz2_ops = _TWIST_Z_PRESET2.get((comp.side, _fc_secondary))
                        if _tz2_ops:
                            _tz2_rx, _tz2_ry, _tz2_rz = _tz2_ops
                            if _tz2_rx:
                                cmds.setAttr(f"{ctrl}.rotateX",
                                             cmds.getAttr(f"{ctrl}.rotateX") + _tz2_rx)
                            if _tz2_rz:
                                cmds.setAttr(f"{ctrl}.rotateZ",
                                             cmds.getAttr(f"{ctrl}.rotateZ") + _tz2_rz)
                            cmds.select(ctrl)
                            cmds.makeIdentity(ctrl, apply=True, translate=False,
                                              rotate=True, scale=False, normal=False)

                elif _fc_primary.endswith("X"):
                    # X업 twist 프리셋
                    if comp.comp_type == "twist":
                        _TWIST_X_PRESET = {
                            ("L", "-Z"): (-90, 0, 0), ("L", "+Z"): (-90, 0, 0),
                            ("R", "+Z"): (-90, 0, 0), ("R", "-Z"): (-90, 0, 0),
                        }
                        _tx_ops = _TWIST_X_PRESET.get((comp.side, _fc_secondary))
                        if _tx_ops:
                            _tx_rx, _tx_ry, _tx_rz = _tx_ops
                            if _tx_rx:
                                cmds.setAttr(f"{ctrl}.rotateX",
                                             cmds.getAttr(f"{ctrl}.rotateX") + _tx_rx)
                            if _tx_rz:
                                cmds.setAttr(f"{ctrl}.rotateZ",
                                             cmds.getAttr(f"{ctrl}.rotateZ") + _tx_rz)
                            cmds.select(ctrl)
                            cmds.makeIdentity(ctrl, apply=True, translate=False,
                                              rotate=True, scale=False, normal=False)


            # clavicle: matchTransform으로 별도 처리 (아래)
            # cmds.parentConstraint(ctrl, jnt, mo=True)

            # clavicle 컴포넌트: matchTransform 항상 적용
            # 사전등록 "clavicle" 셰이프일 때만 분기별 오프셋 추가
            if category == "clavicle":
                import maya.api.OpenMaya as om
                cmds.matchTransform(ctrl, jnt)

                # primary 축 판정 — 사전등록/사용자지정 둘 다에서 쓴다.
                mat = cmds.getAttr(f"{jnt}.worldMatrix[0]")
                _m = om.MMatrix(mat)
                _ax = {
                    "X": om.MVector(_m[0],  _m[1],  _m[2]).normal(),
                    "Y": om.MVector(_m[4],  _m[5],  _m[6]).normal(),
                    "Z": om.MVector(_m[8],  _m[9], _m[10]).normal(),
                }
                _child = (cmds.listRelatives(jnt, children=True,
                                             type="joint") or [None])[0]
                _pri = None
                _bone = None
                if _child:
                    _p0   = om.MVector(*cmds.xform(jnt,    q=True, ws=True, t=True))
                    _p1   = om.MVector(*cmds.xform(_child, q=True, ws=True, t=True))
                    _bone = (_p1 - _p0).normal()
                    _dots = {k: abs(_bone * v) for k, v in _ax.items()}
                    _pri  = max(_dots, key=_dots.get)

                if shape_name == "clavicle":
                    if _child:
                        _up   = om.MVector(0, 1, 0)
                        _pri_sign = "+" if (_bone * _ax[_pri]) > 0 else "-"
                        _rem  = {k: v for k, v in _ax.items() if k != _pri}
                        _sec  = max(_rem, key=lambda k: abs(_up * _rem[k]))
                        _sec_sign = "+" if (_up * _ax[_sec]) > 0 else "-"
                        _key  = (_pri_sign + _pri, _sec_sign + _sec)
                        _side = comp.side

                        _CLAV_TABLE = {
                            "L": {
                                # +Y primary
                                ("+Y", "+X"): (-90,   0,  135, 1.5, 1.5, 1.5),
                                ("+Y", "-X"): (-90,   0, -135, 1.5, 1.5, 1.5),
                                ("+Y", "+Z"): (  0, -225,  -90, 1.5, 1.5, 1.5),
                                ("+Y", "-Z"): (  0,  -45,   90, 1.5, 1.5, 1.5),
                                # +Z primary
                                ("+Z", "+Y"): (  0, -45,   90, 1.5, 1.5, 1.5),
                                ("+Z", "-Y"): (  0,  45,   90, 1.5, 1.5, 1.5),
                                ("+Z", "+X"): (-45,   0,   90, 1.5, 1.5, 1.5),
                                ("+Z", "-X"): ( 45,   0,   90, 1.5, 1.5, 1.5),
                                # +X primary
                                ("+X", "-Z"): ( 90, -45,    0, 1.5, 1.5, 1.5),
                                ("+X", "+Z"): ( 90,  45,    0, 1.5, 1.5, 1.5),
                                ("+X", "+Y"): ( 90,   0,  -45, 1.5, 1.5, 1.5),
                                ("+X", "-Y"): ( 90,   0,   45, 1.5, 1.5, 1.5),
                            },
                            "R": {
                                # +Y primary
                                ("+Y", "-X"): ( 90,   0,   45, 1.5, 1.5, 1.5),
                                ("+Y", "+X"): ( 90,   0,  -45, 1.5, 1.5, 1.5),
                                ("+Y", "+Z"): (  0, -225,  -90, 1.5, 1.5, 1.5),
                                ("+Y", "-Z"): (  0,  -45,   90, 1.5, 1.5, 1.5),
                                # +Z primary
                                ("+Z", "-Y"): (  0, -45,  -90, 1.5, 1.5, 1.5),
                                ("+Z", "+Y"): (  0,  45,  -90, 1.5, 1.5, 1.5),
                                ("+Z", "-X"): (-45,   0,  -90, 1.5, 1.5, 1.5),
                                ("+Z", "+X"): ( 45,   0,  -90, 1.5, 1.5, 1.5),
                                # +X primary
                                ("+X", "-Z"): (-90, -45,    0, 1.5, 1.5, 1.5),
                                ("+X", "+Z"): (-90,  45,    0, 1.5, 1.5, 1.5),
                                ("+X", "-Y"): (-90,   0,   45, 1.5, 1.5, 1.5),
                                ("+X", "+Y"): (-90,   0,  -45, 1.5, 1.5, 1.5),
                            },
                        }
                        _ops = _CLAV_TABLE.get(_side, {}).get(_key)
                        if _ops:
                            rx, ry, rz, sx, sy, sz = _ops
                            if rx: cmds.setAttr(f"{ctrl}.rotateX", rx)
                            if ry: cmds.setAttr(f"{ctrl}.rotateY", ry)
                            if rz: cmds.setAttr(f"{ctrl}.rotateZ", rz)
                            cmds.setAttr(f"{ctrl}.scaleX", sx)
                            cmds.setAttr(f"{ctrl}.scaleY", sy)
                            cmds.setAttr(f"{ctrl}.scaleZ", sz)
                        else:
                            self._log(tr("clavicle 오프셋 미정의: {p0} {p1}", p0=_side, p1=_key))
                elif _pri == "Y":
                    # 사용자 지정 + Y업: World Null. 이 리그 시스템이
                    # 원래 Y업 기준으로 설계돼서, Y업에서만 "월드축에
                    # 평평하게 정렬"이 실제로 맞는 중립 방향과 우연히
                    # 일치한다(확인됨). X/Z업은 그 전제가 깨져서 아래
                    # matchTransform(조인트 방향 그대로)이 더 안전하다.
                    _null = cmds.group(empty=True, world=True)
                    cmds.matchTransform(ctrl, _null, rotation=True)
                    cmds.delete(_null)
                # else(X/Z업 사용자 지정): 위에서 이미 matchTransform(ctrl, jnt)
                # 했으니 추가 처리 없이 그대로 둔다 — 원래 동작 유지.

                cmds.select(ctrl)
                cmds.makeIdentity(ctrl, apply=True,
                                  translate=True, rotate=True,
                                  scale=True, normal=False)

            # twist: 독립 계층 → 항상 grp에 직접(부모-자식 체인이
            # 아니라 분절 관리 — 각 조인트의 offset_local이 이전
            # CTRL이 아니라 상위 GRP에 바로 매달림)
            # extra(addbone): 진짜 계층 체인(tail, tail_tree 등) —
            # 첫 링크만 grp 밑(실제 뼈대 부모 추적은 별도 함수
            # _build_addbone_bone_drive가 담당), 이후 링크는 이전
            # 링크의 CTRL을 부모로 삼아 순차 전파(finger의 flat 구조
            # 와는 다르다 — addbone은 진짜 관절 체인이라 순차 상속이
            # 맞다).
            # finger: flat 구조로 재편 — 예전엔 이전 세그먼트 CTRL이
            # 다음 세그먼트의 부모였는데(DAG로 회전 전파), 이제는
            # 01/02/03 전부 grp의 형제로 평탄화한다. 회전 전파는
            # DAG 상속 대신 parentConstraint 체인으로 관리할 예정
            # (별도 스크립트 반영 예정, 여기서는 구조 변경만).
            # 그 외(toe): 기존 체이닝 유지.
            if comp.comp_type == "twist":
                # 부모 뼈(thigh_l/calf_l/upperarm_l/lowerarm_l) 위치를
                # 참조하는 prtLocal 널을 grp와 offset_local 사이에
                # 끼워넣는다 — 트위스트 조인트의 실제 Maya 부모가 곧
                # 그 뼈 자신이므로 listRelatives로 직접 구한다. 나중에
                # 부모 뼈의 스트레치 스케일을 이 prtLocal에 연결하면,
                # 계층 상속으로 자식인 offset_local/CTRL까지 자동으로
                # 스케일이 전달된다 — 트위스트 개수·위치에 상관없이
                # 이 패턴 하나로 일반화된다(개별 조인트마다 "뼈의 몇 %
                # 지점이니 스케일 얼마"를 따로 계산할 필요가 없음).
                _parent_bone = (cmds.listRelatives(jnt, parent=True,
                                                    fullPath=True) or [None])[0]
                # 트위스트가 중첩(01 → 02 → 03)된 리그는 부모가 앞 트위스트가
                # 되어, 스트레치 스케일이 팔꿈치(무릎)가 아니라 앞 트위스트를
                # 중심으로 걸려 비율이 어긋났다. 처음 만나는
                # "트위스트가 아닌 뼈"(위팔·아래팔·허벅지·종아리)까지 올라간다.
                # 트위스트가 그 뼈에 바로 붙은 리그는 결과가 지금과 같다.
                _twist_set = {j.split("|")[-1] for j in joints}
                _walked = []
                while _parent_bone:
                    _pshort = _parent_bone.split("|")[-1]
                    if not (_pshort in _twist_set or "twist" in _pshort.lower()):
                        break
                    _walked.append(_pshort)
                    _parent_bone = (cmds.listRelatives(_parent_bone, parent=True,
                                                        fullPath=True) or [None])[0]
                if _walked and _parent_bone:
                    self._log(tr("Twist prtLocal: {p0} 기준 뼈 {p1} (중첩 트위스트 {p2} 건너뜀)", p0=short, p1=_parent_bone.split('|')[-1], p2=', '.join(_walked)))
                if _parent_bone:
                    _prt_pos = cmds.xform(_parent_bone, q=True, ws=True, t=True)
                    _prt_rot = cmds.xform(_parent_bone, q=True, ws=True, ro=True)
                    prtlocal = cmds.group(empty=True, name=f"{short}_offset_prtLocal")
                    cmds.xform(prtlocal, ws=True, t=_prt_pos, ro=_prt_rot)
                    cmds.parent(prtlocal, grp)
                    self._created_nodes.append(prtlocal)
                    parent_node = prtlocal
                else:
                    parent_node = grp
            elif comp.comp_type == "extra":
                parent_node = _extra_fk_grp if _extra_fk_grp else grp
            elif comp.comp_type == "finger":
                parent_node = grp
            else:
                parent_node = prev_ctrl if prev_ctrl else grp
            cmds.parent(top_off, parent_node)
            prev_ctrl = ctrl
            self._created_nodes.append(ctrl)

        _log_prefix = "Addbone" if comp.comp_type == "extra" else side
        self._log(tr("빌드: {p0}_{p1} ({p2}개 FK)", p0=_log_prefix, p1=comp.name, p2=len(joints)))

        if comp.comp_type == "extra" and joints:
            self._build_addbone_bone_drive(comp, joints, shapes)









    def _create_offset_hierarchy(
        self, ctrl: str, pos: list, rot: list, offset_count: int,
    ) -> str:
        """





        """
        ctrl_base = ctrl.replace("_CTRL", "").replace("_ctrl", "")

        offset_local = cmds.group(empty=True, name=f"{ctrl_base}_offset_local")
        cmds.xform(offset_local, ws=True, t=pos, ro=rot)
        self._created_nodes.append(offset_local)

        parent_node = offset_local
        for i in range(1, offset_count + 1):
            off = cmds.group(empty=True, name=f"{ctrl_base}_offset_{i:02d}")
            cmds.parent(off, parent_node)
            cmds.setAttr(f"{off}.translate", 0, 0, 0, type="double3")
            cmds.setAttr(f"{off}.rotate", 0, 0, 0, type="double3")
            self._created_nodes.append(off)
            parent_node = off

        cmds.parent(ctrl, parent_node)
        cmds.setAttr(f"{ctrl}.translate", 0, 0, 0, type="double3")
        cmds.setAttr(f"{ctrl}.rotate", 0, 0, 0, type="double3")
        cmds.select(ctrl)

        cmds.makeIdentity(ctrl, apply=True, translate=True,
                          rotate=True, scale=False, normal=False)

        return offset_local








    def _get_offset_count(self, comp) -> int:
        """컴포넌트의 offset 개수 설정값 반환."""
        key = self._get_section_key(comp)
        return self._get_offset_count_by_key(key)

    def _get_offset_count_by_key(self, key: str, default: int = 1) -> int:
        """섹션 키로 직접 offset 개수 설정값을 조회한다. comp에 대응하는
        DetectedComponent가 없는 독립 섹션(Eye_Ctrl 등)에서 쓴다."""
        sec = self._sections.get(key)
        if sec and hasattr(sec, "get_offset_count"):
            return sec.get_offset_count()
        return default

    def _get_orient_mode(self, key: str) -> str:

        """컴포넌트의 ctrl 정렬 모드(배 방향/World Origin) 반환.
        콤보 자체가 없으면(UI에서 완전히 제거된 경우 등) "뼈 방향
        배치"를 기본값으로 반환한다 — 소비처가 대부분 "!= '뼈 방향
        배치'"(즉 그 외 전부를 월드로 취급) 방식으로 비교하니,
        None을 그대로 돌려주면 오히려 월드로 잘못 처리되는 문제가
        있었다(Arm IK 정렬 드롭다운 완전 제거
        작업 중 발견)."""
        cmb = self._orient_mode_combos.get(key)
        if cmb:
            # 값(userData)이 내부 기준 — 화면 글자는 언어에 따라 바뀐다(다국어)
            return cmb.currentData() or cmb.currentText()
        return "뼈 방향 배치"


    def _get_section_key(self, comp) -> str:
        """컴포넌트 타입·노트·사이드로부터 shape/color 셀렉터 조회 키 생성."""
        t = comp.comp_type
        if t == "root":
            if comp.notes == "COG":
                return "root_COG"
            elif comp.notes == "pelvis":
                return "root_Pelvis"
            else:
                return "root_Root"
        if t == "limb":
            if comp.name == "clavicle":
                return f"clavicle_{comp.side}"
            return f"{comp.name}_{comp.side}"
        if t == "twist":
            return f"twist_{comp.side}_{comp.name}"
        if t == "extra":
            return f"extra_{comp.name}_{comp.side}"
        if t == "prop":
            return f"prop_{comp.name}"
        if t == "finger":
            return f"finger_{comp.side}"
        if t == "toe":
            return f"toe_{comp.side}"
        return t


    def build(
        self,
        components: list,
        sections: dict,
        shape_selectors: dict,
        color_selectors: dict = None,
        sub_ctrl_checks: dict = None,
        orient_mode_combos: dict = None,
        log_fn=None,
        all_components: list = None,
        pelvis_cog_enabled: bool = False,
        pelvis_cog_sub_enabled: bool = False,
        is_mixamo: bool = False,
    ) -> None:
        """전체 리그 빌드 진입점. 컴포넌트 목록 순서대로 _build_component 호출."""
        if log_fn:
            self._log_fn = log_fn

        self._log_counts = {"경고": 0, "오류": 0}

        # 팔다리 리깅(오일러↔쿼터니언 변환)에 필요한 필수 플러그인을
        # 빌드 시작 시점에 확실히 로드해둔다 — 사용자가 미리 수동으로
        # 켜두지 않아도 되게.
        for _plugin in self._REQUIRED_PLUGINS:
            if not self._ensure_plugin_loaded(_plugin):
                self._log(tr("필수 플러그인 로드 실패 — {p0} (팔다리 리깅에 문제가 생길 수 있습니다)", p0=_plugin))

        # 이번 빌드에서 선택된 계층 네이밍 방식을 로그로 남긴다 —
        # Master-root 방식으로 빌드했다가 나중에 결과를 보고 헷갈리는
        # 일이 없도록.
        _naming_labels = {
            "root_cog": "root-COG",
            "root_pelvis": "root-pelvis",
            "master_root": "Master-root",
        }
        self._log(
            tr("계층 네이밍 방식: {p0}", p0=_naming_labels.get(self._hierarchy_naming, self._hierarchy_naming))
        )

        self._sections          = sections
        self._shape_selectors   = shape_selectors
        self._color_selectors   = color_selectors or {}
        self._sub_ctrl_checks   = dict(sub_ctrl_checks) if sub_ctrl_checks else {}
        self._orient_mode_combos = orient_mode_combos or {}
        self._pelvis_cog_enabled = bool(pelvis_cog_enabled)
        self._pelvis_cog_sub_enabled = bool(pelvis_cog_sub_enabled)
        self._is_mixamo = bool(is_mixamo)
        self._all_components    = all_components or components

        # 리그 초기화 대비 원래 뼈 값 기록. 초기화는 만든 노드를
        # 역순으로 지우는데, 계산 사슬의 앞쪽이 먼저 지워지면 뒤쪽이 입력 0으로
        # 다시 계산돼 그 값(예: 스케일 0)이 뼈에 남았다. 세션 첫 빌드(아직 리그
        # 노드가 없을 때)에 모든 조인트의 이동·회전·스케일을 적어두고, 초기화 때
        # 노드를 다 지운 뒤 이 값으로 되돌린다.
        clear_skin_weight_cache()            # 이번 빌드 기준으로 웨이트 다시 읽기
        self._rig_source_cache = None
        if not self._created_nodes:
            self._pre_build_joint_values = {}
            for _j in cmds.ls(type="joint", long=True) or []:
                try:
                    self._pre_build_joint_values[_j] = {
                        _a: cmds.getAttr(f"{_j}.{_a}")[0]
                        for _a in ("translate", "rotate", "scale")}
                except Exception:  # noqa: BLE001
                    pass

        # CtrlBuilder 인스턴스는 세션 내내 재사용되므로(리그 초기화
        # 추적을 위해 의도적), 이전 build() 호출에서 채워진 사전
        # 스캔 결과가 여기 남아있으면 안 된다 — 리셋 없이 설정을
        # 바꿔서(예: toe_index만 끄거나 스켈레톤을 교체) 재빌드하면,
        # 더 이상 유효하지 않은 낡은 뼈 이름이 트리거 조건(모든
        # 뼈의 CTRL이 존재하는지)을 영원히 만족 못 시키게 만들 수
        # 있다. 매 build() 호출마다 완전히 새로 스캔한다.
        self._leg_toe_finger_bones = {}
        self._leg_twist_bones = {}
        self._arm_twist_bones = {}
        # 유령 트위스트 — 트위스트 뼈인데 스킨 웨이트가 없으면
        # 메쉬에 아무 영향이 없다. 이름만 보고 트위스트 구조로 빌드하면 손목
        # 비틀림이 웨이트 없는 뼈로만 가서 아래팔이 꼬였다. 웨이트 없는 트위스트는
        # 처음부터 없는 것으로 친다 — 한 팔(다리)의 트위스트가 전부 유령이면 그
        # 팔(다리)은 검증된 트위스트 없는 경로(Sub_noTwist, AutoRotate 롤)를 탄다.
        self._ghost_twist_joints = set()
        for _c in self._all_components:
            if _c.comp_type == "twist":
                _g = [j.split("|")[-1] for j in _c.joints if not joint_has_skin_weights(j)]
                if _g:
                    self._ghost_twist_joints.update(_g)
                    self._log(tr("Twist({p0}): 스킨 웨이트가 없는 트위스트 뼈 {p1}개는 무시합니다(트위스트가 없는 것으로 빌드) — {p2}", p0=_c.side, p1=len(_g), p2=', '.join(_g)))
        # 웨이트 없는 애드본 — 체인의 모든 뼈에 웨이트가 없으면 메쉬에
        # 영향이 없으니 미지원: 컨트롤·Set_CTRL·속성을 아예 만들지 않는다(CosmoFox skirt).
        _unw = [c for c in self._all_components
                if c.comp_type == "extra" and c.joints and not addbone_effective_joints(c.joints)]
        if _unw:
            _ids = {id(c) for c in _unw}
            components = [c for c in components if id(c) not in _ids]
            self._all_components = [c for c in self._all_components if id(c) not in _ids]
            self._log(tr("Addbone: 웨이트 없는 체인 {p0}개는 미지원 — 빌드하지 않습니다 ({p1})", p0=len(_unw), p1=', '.join(c.name for c in _unw)))

        # 개별 발가락(comp_type=="toe") 컴포넌트를 미리 스캔해서
        # _leg_toe_finger_bones를 채운다 — components 리스트 순서상
        # "leg"가 개별 발가락보다 먼저 빌드될 수 있어서(toe_bucket
        # 정렬은 스켈레톤 분석 마지막에 일어남), _build_fk_chain
        # 실행을 기다리지 않고 여기서 미리 확보해둔다.
        for _c in self._all_components:
            if _c.comp_type == "toe" and _c.side in ("L", "R"):
                for _j in _c.joints:
                    _short = _j.split("|")[-1]
                    _bucket = self._leg_toe_finger_bones.setdefault(_c.side, [])
                    if _short not in _bucket:
                        _bucket.append(_short)
            # twist 컴포넌트(예: "T_leg")는 thigh/calf 트위스트가
            # 하나의 컴포넌트에 섞여있을 수 있어, 조인트 이름 자체로
            # thigh 쪽인지 calf 쪽인지 구분해서 나눠 담는다.
            #
            # 판정 기준은 하드코딩된 리터럴("thigh"/"calf"/"upperarm"/
            # "forearm")이 아니라, _all_components에서 실제 limb(leg/
            # arm) 컴포넌트의 joints[0]/joints[1](root/mid, 사이드
            # 제거)을 직접 찾아 써야 한다 — 스켈레톤이 "foreArm"이
            # 아니라 "lowerArm"이라는 이름 관례를 쓰면 "forearm" in
            # "lowerarm_twist_l_01"이 False가 되어(전혀 다른 문자열
            # 이므로) 트위스트가 버킷에 안 들어가고, 결국
            # _build_arm_twist에서 _forearm_twists가 빈 리스트가
            # 되어 parentConstraint 연결이 통째로 스킵되는 버그가
            # 있었다(실제로 겪은 문제 — 로그조차 안 남는
            # 이유: for 루프 자체가 빈 리스트라 0번 실행되므로).
            #
            # _get_limb_bone_names()는 안 쓴다 — 그 함수는 _build_limb
            # 실행 후 저장된 값이 있어야 정확한데, 여기는 그보다
            # 훨씬 이른 시점(컴포넌트 스캔 단계)이라 하드코딩된
            # 기본값("forearm" 등)으로 폴백해버려 같은 문제가
            # 재발한다.
            if _c.comp_type == "twist" and _c.side in ("L", "R"):
                _leg_root_base = _leg_mid_base = ""
                _arm_root_base = _arm_mid_base = ""
                for _lc in self._all_components:
                    if (_lc.comp_type == "limb" and _lc.side == _c.side
                            and len(_lc.joints) >= 2):
                        if _lc.name == "leg":
                            _leg_root_base = self._strip_side_suffix(
                                _lc.joints[0].split("|")[-1]).lower().rstrip("_")
                            _leg_mid_base = self._strip_side_suffix(
                                _lc.joints[1].split("|")[-1]).lower().rstrip("_")
                        elif _lc.name == "arm":
                            _arm_root_base = self._strip_side_suffix(
                                _lc.joints[0].split("|")[-1]).lower().rstrip("_")
                            _arm_mid_base = self._strip_side_suffix(
                                _lc.joints[1].split("|")[-1]).lower().rstrip("_")

                for _j in _c.joints:
                    _short = _j.split("|")[-1]
                    _lower = _short.lower()
                    if _short in self._ghost_twist_joints:
                        continue          # 유령 트위스트 — 없는 것으로
                    if _leg_root_base and _leg_root_base in _lower:
                        _bucket = self._leg_twist_bones.setdefault(
                            _c.side, {}).setdefault("thigh", [])
                        if _short not in _bucket:
                            _bucket.append(_short)
                    elif _leg_mid_base and _leg_mid_base in _lower:
                        _bucket = self._leg_twist_bones.setdefault(
                            _c.side, {}).setdefault("calf", [])
                        if _short not in _bucket:
                            _bucket.append(_short)
                    elif _arm_root_base and _arm_root_base in _lower:
                        _bucket = self._arm_twist_bones.setdefault(
                            _c.side, {}).setdefault("upperarm", [])
                        if _short not in _bucket:
                            _bucket.append(_short)
                    elif _arm_mid_base and _arm_mid_base in _lower:
                        _bucket = self._arm_twist_bones.setdefault(
                            _c.side, {}).setdefault("forearm", [])
                        if _short not in _bucket:
                            _bucket.append(_short)
                    else:
                        self._log(
                            tr("Twist 분류: {p0}이 thigh/calf/upperarm/forearm 어느 쪽에도 매칭 안 돼 건너뜀", p0=_short)
                        )

        # 기본 계층 생성
        if not cmds.objExists("MainRig_GRP"):
            mainrig_grp = cmds.group(empty=True, name="MainRig_GRP")
            self._created_nodes.append(mainrig_grp)
        if not cmds.objExists("Ctrl_GRP"):
            ctrl_grp = cmds.group(empty=True, name="Ctrl_GRP")
            cmds.parent(ctrl_grp, "MainRig_GRP")
            self._created_nodes.append(ctrl_grp)
        if not cmds.objExists("rig_GRP"):
            rig_grp = cmds.group(empty=True, name="rig_GRP")
            cmds.parent(rig_grp, "MainRig_GRP")
            self._created_nodes.append(rig_grp)

        # 빌드 시작 시 상태 리셋 (이전 빌드 잔재 제거)
        self._prev_chain_driver = None
        self._cog_chain_driver  = None
        self._pelvis_chain_driver = None
        self._spine_last_ctrl   = None

        # 캐릭터 길이 계산
        self._char_length = self._compute_char_length(self._all_components)

        # spine_01 축 감지 → vector_null / ctrl rot 캐시
        self._vector_offset = self._find_vector_offset(self._all_components)

        # 컴포넌트별 빌드
        self._leg_toe_fingers_done = set()
        self._leg_twist_done = set()
        self._leg_visibility_done = set()
        self._arm_fingers_done = set()
        self._arm_twist_done = set()
        self._arm_visibility_done = set()
        # Addbone(Master_Set_CTRL 포함) 그룹 Set_CTRL — 메인 컴포넌트
        # 루프가 "시작하기 전에" 먼저 만든다. 이 함수는 스켈레톤
        # 실제 뼈 위치와 자기 자신(다른 Set_CTRL)만 참조하고 Leg/Arm/
        # Spine 등 다른 컨트롤러에는 의존하지 않아서 순서를 옮겨도
        # 안전하다(재확인 완료) — Addbone의 IK Visibility/Stretch
        # 네트워크(_build_addbone_bone_drive, 메인 루프 "도중"에
        # 실행됨)가 Set_CTRL의 IKFK/FK_visibility 등 어트리뷰트를
        # 참조하는데, 예전엔 이 함수가 루프 "이후"에 실행돼서 그
        # 어트리뷰트가 아직 없어 연결이 전부 빠지는 문제가 있었다
        # (실제로 발견된 문제).
        try:
            self._build_addbone_group_set_ctrls(components)
        except Exception as _agse:
            import traceback
            self._log(tr("Addbone 그룹 Set_CTRL 빌드 실패: {p0}", p0=_agse))
            self._log(traceback.format_exc())

        for comp in components:
            try:
                self._build_component(comp, shape_selectors)
            except Exception as e:
                import traceback
                self._log(tr("오류 ({p0}): {p1}", p0=comp.prefix, p1=e), level="오류")
                self._log(traceback.format_exc(), level="오류")

            # 개별 발가락(toe) 컴포넌트를 방금 빌드했다면, 이 사이드의
            # 발가락 전부(사전 스캔으로 알고 있는 개수)가 지금
            # 갖춰졌는지 바로 확인 — 다 갖춰졌으면 "원래 있어야 할
            # 자리"(개별 발가락 빌드 직후)에서 바로 스케일 연결을
            # 수행한다. 전체 루프가 끝날 때까지 미루지 않는다.
            if (comp.comp_type == "toe" and comp.side in ("L", "R")
                    and comp.side not in self._leg_toe_fingers_done):
                _expected = self._leg_toe_finger_bones.get(comp.side, [])
                if _expected and all(
                        cmds.objExists(f"{b}_CTRL") for b in _expected):
                    try:
                        self._build_leg_toe_fingers(comp.side)
                    except Exception as _tfe:
                        import traceback
                        self._log(tr("Leg Toe Fingers 빌드 실패 ({p0}): {p1}", p0=comp.side, p1=_tfe))
                        self._log(traceback.format_exc())
                    self._leg_toe_fingers_done.add(comp.side)

                    # Visibility는 개별 발가락 CTRL_GRP까지 필요하니,
                    # 발가락이 방금 다 갖춰진 이 시점에 같이 실행한다.
                    if comp.side not in self._leg_visibility_done:
                        try:
                            self._build_leg_visibility(comp.side)
                        except Exception as _vse:
                            import traceback
                            self._log(tr("Leg Visibility 빌드 실패 ({p0}): {p1}", p0=comp.side, p1=_vse))
                            self._log(traceback.format_exc())
                        self._leg_visibility_done.add(comp.side)

            # Arm Finger — 손가락 이름/개수가 고정(index/middle/ring/
            # pinky/thumb × 01/02/03)이라 Toe처럼 사전 스캔 캐시가
            # 필요 없다. 방금 finger 컴포넌트를 하나 빌드했다면, 이
            # 사이드의 손가락 CTRL이 전부(5개×3세그먼트) 갖춰졌는지
            # 바로 확인해서 갖춰졌으면 그 자리에서 실행한다.
            if (comp.comp_type == "finger" and comp.side in ("L", "R")
                    and comp.side not in self._arm_fingers_done):
                _fin_lr = comp.side.lower()
                _fin_names = ["thumb", "index", "middle", "ring", "pinky"]
                _fin_missing = [
                    f"{self._finger_base(_fn, _fin_lr, _seg)}_CTRL"
                    for _fn in _fin_names for _seg in (1, 2, 3)
                    if not cmds.objExists(f"{self._finger_base(_fn, _fin_lr, _seg)}_CTRL")
                ]
                if not _fin_missing:
                    try:
                        self._build_arm_fingers(comp.side)
                    except Exception as _afe:
                        import traceback
                        self._log(tr("Arm Finger 빌드 실패 ({p0}): {p1}", p0=comp.side, p1=_afe))
                        self._log(traceback.format_exc())
                    self._arm_fingers_done.add(comp.side)

                    # Visibility는 개별 손가락 CTRL_GRP까지 필요하니,
                    # 손가락이 방금 다 갖춰진 이 시점에 같이 실행한다.
                    if comp.side not in self._arm_visibility_done:
                        try:
                            self._build_arm_visibility(comp.side)
                        except Exception as _avse:
                            import traceback
                            self._log(tr("Arm Visibility 빌드 실패 ({p0}): {p1}", p0=comp.side, p1=_avse))
                            self._log(traceback.format_exc())
                        self._arm_visibility_done.add(comp.side)

            # 트위스트(twist) 컴포넌트도 leg 빌드 시퀀스보다 나중에
            # 처리될 수 있어서(T_arm/T_leg는 팔다리 본 빌드가 다
            # 끝난 뒤 별도로 빌드됨), 같은 방식으로 "이 사이드
            # 트위스트가 방금 다 갖춰졌는지" 확인해서 그 자리에서
            # 바로 실행한다.
            if (comp.comp_type == "twist" and comp.side in ("L", "R")
                    and comp.side not in self._leg_twist_done):
                _tw = self._leg_twist_bones.get(comp.side, {})
                _expected_tw = _tw.get("thigh", []) + _tw.get("calf", [])
                if _expected_tw and all(
                        cmds.objExists(f"{b}_CTRL") for b in _expected_tw):
                    try:
                        self._build_leg_twist(comp.side)
                    except Exception as _twe:
                        import traceback
                        self._log(tr("Leg Twist 빌드 실패 ({p0}): {p1}", p0=comp.side, p1=_twe))
                        self._log(traceback.format_exc())
                    self._leg_twist_done.add(comp.side)

            # Arm Twist도 동일한 방식 — upperarm/forearm 트위스트가
            # 방금 다 갖춰졌는지 확인해서 그 자리에서 바로 실행.
            if (comp.comp_type == "twist" and comp.side in ("L", "R")
                    and comp.side not in self._arm_twist_done):
                _atw = self._arm_twist_bones.get(comp.side, {})
                _expected_atw = _atw.get("upperarm", []) + _atw.get("forearm", [])
                if _expected_atw and all(
                        cmds.objExists(f"{b}_CTRL") for b in _expected_atw):
                    try:
                        self._build_arm_twist(comp.side)
                    except Exception as _atwe:
                        import traceback
                        self._log(tr("Arm Twist 빌드 실패 ({p0}): {p1}", p0=comp.side, p1=_atwe))
                        self._log(traceback.format_exc())
                    self._arm_twist_done.add(comp.side)

        # 안전망 — 위 루프 중 어떤 이유로든 트리거 안 된 사이드가
        # 남아있으면(예: 발가락 CTRL 순서가 예상과 다르게 갖춰진
        # 경우), 마지막에 한 번 더 시도한다.
        for _side in ("L", "R"):
            if (self._leg_toe_finger_bones.get(_side)
                    and _side not in self._leg_toe_fingers_done):
                try:
                    self._build_leg_toe_fingers(_side)
                except Exception as _tfe:
                    import traceback
                    self._log(tr("Leg Toe Fingers 후처리 실패 ({p0}): {p1}", p0=_side, p1=_tfe))
                    self._log(traceback.format_exc())
            _tw2 = self._leg_twist_bones.get(_side, {})
            if ((_tw2.get("thigh") or _tw2.get("calf"))
                    and _side not in self._leg_twist_done):
                try:
                    self._build_leg_twist(_side)
                except Exception as _twe:
                    import traceback
                    self._log(tr("Leg Twist 후처리 실패 ({p0}): {p1}", p0=_side, p1=_twe))
                    self._log(traceback.format_exc())
            _atw2 = self._arm_twist_bones.get(_side, {})
            if ((_atw2.get("upperarm") or _atw2.get("forearm"))
                    and _side not in self._arm_twist_done):
                try:
                    self._build_arm_twist(_side)
                except Exception as _atwe:
                    import traceback
                    self._log(tr("Arm Twist 후처리 실패 ({p0}): {p1}", p0=_side, p1=_atwe))
                    self._log(traceback.format_exc())
            # Visibility는 개별 발가락이 없는 캐릭터에서도 필요하니,
            # 다리 Set_CTRL이 존재하면(=leg가 빌드됐으면) 안전망에서 한 번 더 확인한다.
            # Set_CTRL 이름은 실제 끝 뼈에서 온다(foot_l_Set_CTRL, ankle_l_Set_CTRL …) — 이름 고정 대신 같은 규칙으로.
            if (_side not in self._leg_visibility_done
                    and cmds.objExists(f"{self._get_limb_guide_prefix('leg', _side)}_{_side.lower()}_Set_CTRL")):
                try:
                    self._build_leg_visibility(_side)
                except Exception as _vse:
                    import traceback
                    self._log(tr("Leg Visibility 후처리 실패 ({p0}): {p1}", p0=_side, p1=_vse))
                    self._log(traceback.format_exc())
                self._leg_visibility_done.add(_side)

            # Arm Finger 안전망 — 손가락 CTRL 전부가 다른 순서로
            # 갖춰졌거나 메인 루프 트리거를 놓친 경우 마지막에 한 번
            # 더 시도한다.
            if _side not in self._arm_fingers_done:
                _fin_lr2 = _side.lower()
                _fin_names2 = ["thumb", "index", "middle", "ring", "pinky"]
                _fin_missing2 = [
                    f"{self._finger_base(_fn, _fin_lr2, _seg)}_CTRL"
                    for _fn in _fin_names2 for _seg in (1, 2, 3)
                    if not cmds.objExists(f"{self._finger_base(_fn, _fin_lr2, _seg)}_CTRL")
                ]
                self._log(
                    tr("Finger 안전망 확인 — side={p0}, done={p1}, missing={p2}", p0=_side, p1=self._arm_fingers_done, p2=_fin_missing2)
                )
                if not _fin_missing2:
                    try:
                        self._build_arm_fingers(_side)
                    except Exception as _afe:
                        import traceback
                        self._log(tr("Arm Finger 후처리 실패 ({p0}): {p1}", p0=_side, p1=_afe))
                        self._log(traceback.format_exc())
                    self._arm_fingers_done.add(_side)

            # Arm Visibility 안전망 — 손가락이 없는 캐릭터에서도
            # 필요하니, 팔 Set_CTRL이 존재하면(=arm이 빌드 됐으면) 안전망에서 한 번 더 확인한다.
            # 아래 Set_CTRL 확인은 모두 실제 끝 뼈 이름의 접두로(hand·wrist / foot·ankle …) —
            # 예전엔 hand_·foot_로 고정이라 발 뼈가 ankle인 리그에서 다리 채널 잠금·Global Scale이 빠졌다.
            if (_side not in self._arm_visibility_done
                    and cmds.objExists(f"{self._get_limb_guide_prefix('arm', _side)}_{_side.lower()}_Set_CTRL")):
                try:
                    self._build_arm_visibility(_side)
                except Exception as _avse:
                    import traceback
                    self._log(tr("Arm Visibility 후처리 실패 ({p0}): {p1}", p0=_side, p1=_avse))
                    self._log(traceback.format_exc())
                self._arm_visibility_done.add(_side)

            # 컨트롤러 채널 잠금 — 전체 컴포넌트(Finger/Clavicle
            # 포함)가 다 만들어진 뒤에, 이 시점에서 한 번만 수행한다
            # (Finger/Set_CTRL 등이 이 루프 전체가 끝나기 전엔 아직
            # 없을 수 있어서).
            if cmds.objExists(f"{self._get_limb_guide_prefix('arm', _side)}_{_side.lower()}_Set_CTRL"):
                try:
                    self._build_arm_channel_lock(_side)
                except Exception as _clke:
                    import traceback
                    self._log(tr("Arm 컨트롤 채널 잠금 실패 ({p0}): {p1}", p0=_side, p1=_clke))
                    self._log(traceback.format_exc())

            if cmds.objExists(f"{self._get_limb_guide_prefix('leg', _side)}_{_side.lower()}_Set_CTRL"):
                try:
                    self._build_leg_channel_lock(_side)
                except Exception as _clke2:
                    import traceback
                    self._log(tr("Leg 컨트롤 채널 잠금 실패 ({p0}): {p1}", p0=_side, p1=_clke2))
                    self._log(traceback.format_exc())

            # Global Scale 연결 — 채널 잠금(Arm+Leg)이 전부 끝난
            # 뒤로 몰아서, 호출 위치가 이곳저곳 흩어지지 않게
            # 정리했다.
            if cmds.objExists(f"{self._get_limb_guide_prefix('arm', _side)}_{_side.lower()}_Set_CTRL"):
                try:
                    self._build_arm_global_scale(_side)
                except Exception as _gse:
                    import traceback
                    self._log(tr("Arm Global Scale 연결 실패 ({p0}): {p1}", p0=_side, p1=_gse))
                    self._log(traceback.format_exc())

            if cmds.objExists(f"{self._get_limb_guide_prefix('leg', _side)}_{_side.lower()}_Set_CTRL"):
                try:
                    self._build_leg_global_scale(_side)
                except Exception as _gse2:
                    import traceback
                    self._log(tr("Leg Global Scale 연결 실패 ({p0}): {p1}", p0=_side, p1=_gse2))
                    self._log(traceback.format_exc())



        # Spine 계열 채널 잠금 — 좌우 구분이 없으니 L/R 루프 밖에서
        # 한 번만 실행한다.
        try:
            self._build_spine_channel_lock()
        except Exception as _clke3:
            import traceback
            self._log(tr("Spine 컨트롤 채널 잠금 실패: {p0}", p0=_clke3))
            self._log(traceback.format_exc())

        # Addbone 팔·다리 스트레치 할당 — 모든 애드본이 만들어진 뒤 한 번
        try:
            self._build_addbone_limb_stretch()
        except Exception as _clke_s:
            import traceback
            self._log(tr("Addbone 팔·다리 스트레치 할당 실패: {p0}", p0=_clke_s), level="경고")
            self._log(traceback.format_exc())

        # Addbone FK 일괄 회전(Set_CTRL 속성) — 모든 애드본 FK가 만들어진 뒤 한 번
        try:
            self._build_addbone_fk_set_attrs()
        except Exception as _fsa:
            import traceback
            self._log(tr("Addbone FK 일괄 회전 실패: {p0}", p0=_fsa), level="경고")
            self._log(traceback.format_exc())

        # Addbone 채널 잠금 — Spine과 마찬가지로 좌우 구분이 없으니
        # L/R 루프 밖에서 한 번만 실행한다.
        try:
            self._build_addbone_channel_lock()
        except Exception as _clke4:
            import traceback
            self._log(tr("Addbone 컨트롤 채널 잠금 실패: {p0}", p0=_clke4))
            self._log(traceback.format_exc())

        # Arm/Leg/Spine 어디에도 속하지 않는 전역 공용 그룹(Set_CTRL_
        # GRP 등, Addbone도 추후 여기에 합류 예정)의 Global Scale
        # 연결 — 좌우 구분이 없으니 한 번만 실행한다.
        try:
            self._build_shared_global_scale()
        except Exception as _gse3:
            import traceback
            self._log(tr("공용 Global Scale 연결 실패: {p0}", p0=_gse3))
            self._log(traceback.format_exc())

        # Master_Set_CTRL attr 배선 — 모든 그룹/채널 잠금/Global
        # Scale이 다 끝난 뒤, 시퀀스의 가장 마지막에 실행한다(attr이 참조하는 그룹들이 전부 완성된
        # 상태여야 안전하기 때문).
        try:
            self._build_master_set_ctrl_wiring(components)
        except Exception as _mswe:
            import traceback
            self._log(tr("Master_Set_CTRL attr 배선 실패: {p0}", p0=_mswe))
            self._log(traceback.format_exc())

        # 피커용 빌드 내역(rig_GRP의 riso_ 속성, RISO Picker가 읽음) — 모든 그룹·Master_Set 속성이
        # 끝난 뒤. 실패해도 빌드는 성공으로 둔다(Master_Set 배선과 같은 방식).
        try:
            self._write_rig_manifest(components)
        except Exception as _mfe:
            import traceback
            self._log(tr("피커용 빌드 내역 쓰기 실패: {p0}", p0=_mfe), "경고")
            self._log(traceback.format_exc())

        try:
            self._build_set_parent_ctrl_prtcon(components)
        except Exception as _spce:
            import traceback
            self._log(tr("Set_parent_CTRL parentConstraint 배선 실패: {p0}", p0=_spce))
            self._log(traceback.format_exc())

        try:
            self._build_set_parent_ctrl_follow(components)
        except Exception as _spfe:
            import traceback
            self._log(tr("Set_parent_CTRL Follow 배선 실패: {p0}", p0=_spfe))
            self._log(traceback.format_exc())

        try:
            self._hide_all_ikhandles()
        except Exception as _hie:
            import traceback
            self._log(tr("ikHandle visibility 일괄 처리 실패: {p0}", p0=_hie))
            self._log(traceback.format_exc())

        _warn_n = self._log_counts.get("경고", 0)
        _err_n = self._log_counts.get("오류", 0)
        _summary_level = "오류" if _err_n else ("경고" if _warn_n else "정보")
        self._log(
            tr("빌드 완료 — 노드 {p0}개 생성, 경고 {p1}건, 오류 {p2}건", p0=len(self._created_nodes), p1=_warn_n, p2=_err_n),
            level=_summary_level,
        )

    def undo_build(self) -> int:
        """이번 세션에서 생성한 모든 노드를 삭제하고 _created_nodes 초기화."""
        # 피커용 빌드 내역(rig_GRP 속성)은 빌드 기록이 비어 있어도 지운다(rig_GRP만 남은 장면의 방어 경로)
        try:
            from .manifest import delete_rig_attrs
            delete_rig_attrs()
        except Exception:  # noqa: BLE001
            pass
        if not self._created_nodes:
            self._log(tr("리그 초기화: 되돌릴 빌드 기록이 없습니다."))
            return 0

        deleted = 0
        skipped = 0
        failed  = 0
        for node in reversed(self._created_nodes):
            try:
                if cmds.objExists(node):
                    cmds.delete(node)
                    deleted += 1
                else:
                    skipped += 1
            except Exception as e:
                self._log(tr("리그 초기화: {p0} 삭제 실패 — {p1}", p0=node, p1=e))
                failed += 1

        self._created_nodes.clear()
        restored = self._restore_pre_build_joint_values()
        self._log(
            tr("리그 초기화 완료 — 삭제 {p0}개, 이미 없음 {p1}개, 실패 {p2}개", p0=deleted, p1=skipped, p2=failed)
            + (tr(", 뼈 값 되돌림 {p0}개", p0=restored) if restored else "")
        )
        return deleted

    def _restore_pre_build_joint_values(self) -> int:
        """빌드 전에 적어둔 조인트의 이동·회전·스케일로 되돌린다. 잠겼거나 아직
        연결이 남은 속성은 건드리지 않는다. 되돌린 조인트 수를 돌려준다."""
        vals = getattr(self, "_pre_build_joint_values", None) or {}
        n = 0
        for j, attrs in vals.items():
            if not cmds.objExists(j):
                continue
            changed = False
            for a, v in attrs.items():
                for ax, x in zip("XYZ", v):
                    plug = f"{j}.{a}{ax}"
                    try:
                        if cmds.getAttr(plug, lock=True) or cmds.listConnections(
                                plug, source=True, destination=False):
                            continue
                        if abs(cmds.getAttr(plug) - x) > 1e-9:
                            cmds.setAttr(plug, x)
                            changed = True
                    except Exception:  # noqa: BLE001
                        pass
            n += changed
        self._pre_build_joint_values = {}
        return n
