# -*- coding: utf-8 -*-
"""
core/builder/root_set.py — Root · COG · Pelvis · Set/Master/Set_parent.
CtrlBuilder가 상속하는 믹스인. 메서드는 원래 ctrl_builder.py에서 그대로 옮겼다
(self로 서로 부르고, 상수 표는 CtrlBuilder 클래스 속성을 self로 찾는다).
"""
from .common import *  # noqa: F401,F403


class RootSetMixin:
    def _get_x_up_pelvis_extra_rot(self, key=None):
        """key로 X업벡터 Pelvis extra 반환. key를 안 넘기면
        spine_01 기준 브로드캐스트 값(기존 동작)으로 폴백한다."""
        if key is None:
            key = getattr(self, '_spine_axis_key', None)
        if key and key[0].endswith("X"):
            return self._SPINE_AXIS_TABLE.get(key, {}).get('pelvis_extra', [])
        return []

    def _get_y_up_pelvis_extra_rot(self, key=None):
        """key로 Y업벡터 Pelvis extra 반환. key를 안 넘기면
        spine_01 기준 브로드캐스트 값(기존 동작)으로 폴백한다."""
        if key is None:
            key = getattr(self, '_spine_axis_key', None)
        if key and key[0].endswith("Y"):
            return self._SPINE_AXIS_TABLE.get(key, {}).get('pelvis_extra', [])
        return []

    def _get_z_up_pelvis_extra_rot(self, key=None):
        """key로 Z업벡터 Pelvis extra 반환. key를 안 넘기면
        spine_01 기준 브로드캐스트 값(기존 동작)으로 폴백한다."""
        if key is None:
            key = getattr(self, '_spine_axis_key', None)
        if key and key[0].endswith("Z"):
            return self._SPINE_AXIS_TABLE.get(key, {}).get('pelvis_extra', [])
        return []

    def _layout_set_ctrls_by_edge(self, slot_order, slot_nodes, gap: float) -> None:
        """Set_CTRL들을 Master_Set_CTRL 기준으로 좌우 번갈아(슬롯 0 오른쪽, 1 왼쪽,
        2 오른쪽 …) 놓되, 가장자리 사이 빈 공간이 gap으로 일정하게. 각 컨트롤의
        피벗에서 왼쪽·오른쪽 끝까지 거리를 따로 재서 비대칭 모양도 정확하다."""
        def _extent(ctrl):
            bb = cmds.exactWorldBoundingBox(ctrl)
            px = cmds.xform(ctrl, q=True, ws=True, rp=True)[0]
            return px, px - bb[0], bb[3] - px
        if not cmds.objExists("Master_Set_CTRL"):
            return
        mx, ml, mr = _extent("Master_Set_CTRL")
        cur_r, cur_l = mx + mr, mx - ml
        n = 0
        for i, key in enumerate(slot_order):
            if key not in slot_nodes:
                continue
            ctrl, top = slot_nodes[key]
            if not (cmds.objExists(ctrl) and cmds.objExists(top)):
                continue
            px, l, r = _extent(ctrl)
            if i % 2 == 0:
                nx = cur_r + gap + l
                cur_r = nx + r
            else:
                nx = cur_l - gap - r
                cur_l = nx - l
            cmds.move(nx - px, 0, 0, top, relative=True, worldSpace=True)
            n += 1
        if n:
            self._log(tr("빌드: Addbone Set 배치 — {p0}개를 가장자리 간격 {p1:.3f}로 좌우 번갈아", p0=n, p1=gap))

    def _build_pelvis_borrowed_cog(self, pos: list, shapes: dict, key: str) -> str:
        """root-pelvis 계층(COG 뼈 자체가 없는 스켈레톤)에서, 뼈 없이
        COG_CTRL(+옵션으로 COG_sub_CTRL)을 순수 CTRL 계층으로 "빌려와"
        Pelvis 뼈 위치(pos)에 배치한다. 셰이프/색깔은 UI가 Pelvis
        섹션 안에 별도로 만든 f"{key}_cog"/f"{key}_cog_sub" 항목을
        그대로 조회한다(Root/COG의 Sub CTRL 셰이프 조회 패턴,
        shapes.get(f"{key}_sub")와 동일한 방식,
        Pelvis 셰이프와는 완전히 분리된 별도 UI 블록).

        _create_offset_hierarchy를 그대로 재사용하므로, 생성되는
        오프셋 그룹 이름도 기존 관례(f"{ctrl}_offset_local" 등)와
        완전히 일치한다.

        구동 순서: self._prev_chain_driver(빌려오기 전 원래
        드라이버, 보통 root_sub_CTRL) → COG(+옵션 시) COG_sub.
        반환값은 최종 드라이버(Sub 켜짐이면 xxx_sub_CTRL, 아니면
        xxx_CTRL) — 호출부에서 이 값으로 self._prev_chain_driver/
        self._cog_chain_driver를 갈아 끼우면, Pelvis/Spine의 기존
        로직이 전혀 안 바뀐 채로 이 새 COG를 자동으로 부모 삼게
        된다.

        이름은 계층 네이밍 방식에 따라 달라진다 — Master-root
        방식일 때는 "root"(tier2 이름)를 써서, 진짜 3단계 구조
        (Root→COG→Pelvis)와 완전히 똑같이 "root→Master, COG(빌려옴)
        →root, Pelvis→Pelvis"가 되게 한다. root-
        pelvis 방식에서는 tier2가 "Pelvis"라 그대로 쓰면 진짜
        Pelvis_CTRL과 이름이 충돌하므로, 이 경우에만 고정값 "COG"로
        대체한다(root-COG 방식 tier2도 "COG"라 자연히 일치).
        """
        _original_driver = self._prev_chain_driver
        L = self._char_length
        X = self._CTRL_SCALE_X

        _cog_name_base = self._resolve_tier_name("tier2")
        if _cog_name_base == "Pelvis":
            _cog_name_base = "COG"

        _cog_key = f"{key}_cog"
        _cog_sub_key = f"{key}_cog_sub"
        # COG(빌려온)는 master-root 여부와 무관하게 항상 diamond가
        # 기본이어야 한다 — 이름이 "root"로 바뀌는 건 Root(tier1/
        # Master)의 명명 규칙을 빌린 것뿐이지 셰이프까지 Root처럼
        # 바꿀 이유는 없다(실제로 지적된 문제 — 예전엔
        # 실수로 master-root일 때 square로 하드코딩돼 있었음).
        _default_cog_shape = "diamond"

        _PRESET_NAMES = {"circle", "square", "cube", "sphere",
                         "arrow", "cross", "diamond"}

        _shape_sel = shapes.get(_cog_key)
        cog_shape_name = (
            _shape_sel.get_shape() if _shape_sel else _default_cog_shape
        )
        if not cog_shape_name:
            cog_shape_name = _default_cog_shape

        cog_ctrl = ControlCurveFactory.create(
            cog_shape_name, f"{_cog_name_base}_CTRL", size=2.0,
            color=_SIDE_COLORS["C"], axis="y",
        )
        self._apply_color(cog_ctrl, _cog_key, _SIDE_COLORS["C"])
        cog_scale = X["cog_diamond"] * L
        if cog_shape_name in _PRESET_NAMES:
            cmds.setAttr(f"{cog_ctrl}.scale", cog_scale, cog_scale, cog_scale,
                         type="double3")
            cmds.select(cog_ctrl)
            cmds.makeIdentity(cog_ctrl, apply=True, translate=False,
                              rotate=False, scale=True, normal=False)

        cog_top = self._create_offset_hierarchy(cog_ctrl, pos, [0, 0, 0], self._cur_offset)
        cog_grp = cmds.group(empty=True, name=f"{_cog_name_base}_CTRL_GRP")
        cmds.parent(cog_top, cog_grp)
        cmds.parent(cog_grp, "Ctrl_GRP")
        self._created_nodes.append(cog_grp)
        self._connect_global_scale_to_group(cog_grp)
        # own_grp의 진짜 COG 케이스와 동일한 변수에 저장한다 — 배선
        # 함수 쪽에서는 "빌려온 COG"인지 진짜 COG 컴포넌트인지 구분
        # 할 필요 없이 이 하나만 읽으면 된다.
        # 그룹뿐 아니라 컨트롤러 자체(cog_ctrl)도 저장 — 이걸
        # 빠뜨려서 Set_parent_CTRL Follow 배선이 COG 타겟을 못
        # 찾던 버그였다.
        self._cog_ctrl_grp_name = cog_grp
        self._cog_ctrl_name = cog_ctrl

        if _original_driver:
            _pc = cmds.parentConstraint(_original_driver, cog_top, mo=True)[0]
            self._created_nodes.append(_pc)

        self._created_nodes.append(cog_ctrl)
        self._lock_hide_scale_vis(cog_ctrl)
        self._log(tr("빌드: {p0}_CTRL (root-pelvis 계층에 빌려온 COG)", p0=_cog_name_base))

        _final_driver = cog_ctrl

        if self._pelvis_cog_sub_enabled:
            _sub_shape_sel = shapes.get(_cog_sub_key)
            cog_sub_shape_name = (
                _sub_shape_sel.get_shape() if _sub_shape_sel else cog_shape_name
            )
            if not cog_sub_shape_name:
                cog_sub_shape_name = cog_shape_name

            cog_sub_ctrl = ControlCurveFactory.create(
                cog_sub_shape_name, f"{_cog_name_base}_sub_CTRL", size=2.0,
                color=_SIDE_COLORS["C"], axis="y",
            )
            # Root/COG의 기존 Sub CTRL 색상 패턴과 동일하게, 메인
            # (_cog_key)과 같은 색상 선택기를 그대로 재사용한다 —
            # UI에는 COG/COG_sub용 색상 선택기가 하나(cs_cog)만
            # 있고 _cog_key로만 등록돼 있어서, 별개 키(_cog_sub_key)
            # 로 조회하면 등록된 선택기가 없어 고정 fallback 색상
            # (노랑)으로 튀는 버그가 있었다(실제로 겪은
            # 문제).
            self._apply_color(cog_sub_ctrl, _cog_key, _SIDE_COLORS["C"])
            cog_sub_scale = max(1, cog_scale - X["sub_ctrl_offset"] * L)
            if cog_sub_shape_name in _PRESET_NAMES:
                cmds.setAttr(f"{cog_sub_ctrl}.scale",
                             cog_sub_scale, cog_sub_scale, cog_sub_scale, type="double3")
                cmds.select(cog_sub_ctrl)
                cmds.makeIdentity(cog_sub_ctrl, apply=True, translate=False,
                                  rotate=False, scale=True, normal=False)

            cog_sub_top = self._create_offset_hierarchy(
                cog_sub_ctrl, pos, [0, 0, 0], self._cur_offset)
            cog_sub_grp = cmds.group(empty=True, name=f"{_cog_name_base}_sub_CTRL_GRP")
            cmds.parent(cog_sub_top, cog_sub_grp)
            cmds.parent(cog_sub_grp, "Ctrl_GRP")
            self._created_nodes.append(cog_sub_grp)
            self._connect_global_scale_to_group(cog_sub_grp)
            self._cog_sub_ctrl_grp_name = cog_sub_grp
            self._cog_sub_ctrl_name = cog_sub_ctrl

            _pc = cmds.parentConstraint(cog_ctrl, cog_sub_top, mo=True)[0]
            self._created_nodes.append(_pc)

            self._created_nodes.append(cog_sub_ctrl)
            self._lock_hide_scale_vis(cog_sub_ctrl)
            self._log(tr("빌드: {p0}_sub_CTRL (root-pelvis 계층에 빌려온 COG Sub)", p0=_cog_name_base))

            _final_driver = cog_sub_ctrl

        return _final_driver

    def _build_root(self, comp, shapes):
        """Root/COG/Pelvis ctrl 생성. sub ctrl 토글 ON 시 sub ctrl 추가 생성."""
        jnt = comp.joints[0]
        short = jnt.split("|")[-1]
        pos = cmds.xform(jnt, q=True, ws=True, t=True)
        key = self._get_section_key(comp)

        is_pelvis = (comp.notes == "pelvis")
        pelvis_world_aligned = True
        _pelvis_axis_key = None
        if is_pelvis:
            pelvis_world_aligned = self._get_orient_mode("root_Pelvis") == "World Origin 정렬"
            # Pelvis 카테고리 개별 지정/전체 수동 지정/관절별 독립
            # 감지(부모→자신 방향)/브로드캐스트 4단계 우선순위로
            # 축 키를 정한다.
            _pelvis_axis_key = self._resolve_axis_key_for_category(
                "Pelvis", anchor_joint=jnt, force_parent_direction=True)

        # root-pelvis 계층에서 COG 빌려오기 옵션이 켜져 있으면,
        # Pelvis 처리 로직(아래)이 시작되기 전에 COG(+Sub)를 먼저
        # 만들고, self._prev_chain_driver/self._cog_chain_driver를
        # 이 새 COG로 교체한다 — 이러면 아래의 기존 Pelvis 로직
        # (parentConstraint(self._prev_chain_driver, ...))과
        # _resolve_spine_parent_driver()(self._cog_chain_driver를
        # 읽음)가 전혀 안 바뀐 채로 자동으로 이 새 COG를 부모 삼게
        # 된다(기존 로직 재사용).
        if is_pelvis and self._pelvis_cog_enabled:
            _borrowed_cog_driver = self._build_pelvis_borrowed_cog(pos, shapes, key)
            self._prev_chain_driver = _borrowed_cog_driver
            self._cog_chain_driver = _borrowed_cog_driver

        shape_sel = shapes.get(key, None)
        shape_name = shape_sel.get_shape() if shape_sel else "circle"
        if not shape_name:
            shape_name = "circle"
            self._log(tr("경고: {p0} shape_sel.get_shape() = None → circle 폴백 (sel type={p1})", p0=key, p1=type(shape_sel).__name__))

        # is_plain_root/is_cog를 컨트롤러 이름 결정보다 먼저 계산한다
        # — Master-root 방식에서 이 컴포넌트가 tier1(plain root)인지
        # tier2(COG/pelvis)인지 알아야 어느 이름으로 덮어쓸지 정할 수
        # 있기 때문(원래는 이 아래에서 스케일 분기용으로만 계산했었음).
        is_plain_root = (comp.notes != "COG" and comp.notes != "pelvis")
        is_cog = (comp.notes == "COG")

        # 컨트롤러 베이스 이름 결정 — root_cog/root_pelvis 방식은
        # 원본 조인트 이름을 그대로 승계(short, 기존 동작 그대로).
        # master_root 방식만 원본 조인트 이름과 무관하게 강제로
        # "Master"/"root"로 덮어쓴다(원본 스켈레톤 조인트 자체는
        # 리네임하지 않음 — 새로 만들어지는 컨트롤러 이름에만 적용).
        #
        # 3단계 구조(Root→COG→Pelvis가 동시에 존재하는 스켈레톤) 예외
        # 처리 — A안: Master-root 방식에서도 COG만 tier2("root")로
        # 흡수하고, Pelvis는 원래 이름을 그대로 유지한다(Root 1개 +
        # COG/Pelvis 1개, 총 2단계만 있는 게 아니라 진짜 3단계로
        # 갈라지는 구조라, tier2 자리를 COG/Pelvis 둘이 나눠 가지면
        # 이름이 겹쳐서 "root_CTRL1" 같은 중복 이름이 생기는 버그가
        # 있었다).
        #
        # Pelvis(comp.notes == "pelvis")는 COG 존재 여부와 완전히
        # 무관하게 항상 원본 이름("Pelvis")을 유지한다 — COG를
        # 켰을 때(빌려온 COG가 tier2 "root"를 가져감)든 껐을 때
        # (COG 자체가 없어 tier2 자리가 비어있음)든 똑같다. 예전엔
        # "COG가 꺼져 있을 때만" Pelvis가 tier2 이름("root")으로
        # 잘못 덮어써지는 정반대 버그가 있었다(COG On일 땐 Master/Pelvis/root로 정상인데 COG
        # Off일 땐 Pelvis가 root_CTRL로 오버라이드됨). tier2 이름은
        # 오직 진짜 COG 컴포넌트(comp.notes == "COG")에만 적용한다.
        if self._hierarchy_naming == "master_root" and not is_pelvis:
            _tier = "tier1" if is_plain_root else "tier2"
            ctrl_base_name = self._resolve_tier_name(_tier)
        elif is_plain_root and short.lower() == "root":
            # 맨 위 뼈가 Root·ROOT여도 컨트롤은 항상 root_CTRL — Follow·Global Scale 등이 tier1 이름(root)으로
            # 찾는데 Maya는 대소문자를 구분해서, 뼈 이름을 그대로 쓰면 연결이 조용히 빠졌다. 뼈 이름은 그대로 둔다.
            ctrl_base_name = self._resolve_tier_name("tier1")
        else:
            ctrl_base_name = short

        shape_axis = "y" if (not is_pelvis or pelvis_world_aligned) else "x"
        ctrl = ControlCurveFactory.create(
            shape_name, f"{ctrl_base_name}_CTRL",
            size=2.0, color=_SIDE_COLORS["C"], axis=shape_axis,
        )
        self._apply_color(ctrl, key, _SIDE_COLORS["C"])

        _PRESET_NAMES = {"circle", "square", "cube", "sphere",
                         "arrow", "cross", "diamond"}
        L = self._char_length
        X = self._CTRL_SCALE_X
        if is_plain_root and shape_name in _PRESET_NAMES:
            s = X["root"] * L
            cmds.setAttr(f"{ctrl}.scale", s, s, s, type="double3")
            cmds.select(ctrl)

            cmds.makeIdentity(ctrl, apply=True, translate=False,
                              rotate=False, scale=True, normal=False)
            main_scale = s
        elif is_cog and shape_name in _PRESET_NAMES:
            cog_x = X["cog_diamond"] if shape_name == "diamond" else X["cog"]
            cog_scale = cog_x * L
            cmds.setAttr(f"{ctrl}.scale", cog_scale, cog_scale, cog_scale, type="double3")
            cmds.select(ctrl)

            cmds.makeIdentity(ctrl, apply=True, translate=False,
                              rotate=False, scale=True, normal=False)
            main_scale = cog_scale
        elif is_pelvis and shape_name == "cube":

            pelvis_sx = X["pelvis_x"] * L
            pelvis_sy = X["pelvis_y"] * L
            pelvis_sz = X["pelvis_z"] * L

            cmds.move(0, -pelvis_sy / 2, 0, f"{ctrl}.cv[0:15]",
                      relative=True, objectSpace=True)
            cmds.setAttr(f"{ctrl}.scale", pelvis_sx, pelvis_sy, pelvis_sz, type="double3")
            cmds.select(ctrl)

            cmds.makeIdentity(ctrl, apply=True, translate=False,
                              rotate=False, scale=True, normal=False)
            main_scale = None
        else:
            main_scale = None

        offset_rot = [0, 0, 0]
        _is_pelvis_preset = shape_name in _PRESET_NAMES

        if is_pelvis:
            self._log(
                tr("Pelvis 분기 진단: shape='{p0}' ({p1}), 정렬={p2}", p0=shape_name, p1=tr('사전등록') if _is_pelvis_preset else tr('사용자지정'), p2=tr('World Origin 정렬' if pelvis_world_aligned else '뼈 방향 배치')),
            )

        if is_pelvis and not pelvis_world_aligned and _is_pelvis_preset:
            # 사전등록 + "뼈 방향 배치": 기존 로직 그대로.
            offset_rot = cmds.xform(jnt, q=True, ws=True, ro=True)

            top_off = self._create_spine_head_hierarchy(
                ctrl, pos, offset_rot, self._cur_offset, target_rx=0.0,
            )

            cmds.setAttr(f"{ctrl}.rotateX",
                         cmds.getAttr(f"{ctrl}.rotateX") - 90)
            cmds.select(ctrl)

            cmds.makeIdentity(ctrl, apply=True, translate=False,
                              rotate=True, scale=False, normal=False)

            _axis_key = _pelvis_axis_key
            _pelvis_pri = _axis_key[0] if _axis_key else None
            _pelvis_is_y_up = (_pelvis_pri is not None and _pelvis_pri.endswith("Y"))

            _x_pelvis_ops = self._get_x_up_pelvis_extra_rot(_pelvis_axis_key)
            if _x_pelvis_ops:
                for _xp_rot, _xp_fp, _xp_fc in _x_pelvis_ops:
                    if _xp_fp:
                        cmds.setAttr(f"{ctrl}.rotate",
                                     _xp_rot[0], _xp_rot[1], _xp_rot[2],
                                     type="double3")
                        cmds.select(ctrl)

                        cmds.makeIdentity(ctrl, apply=True, translate=False,
                                          rotate=True, scale=False, normal=False)
            if _pelvis_is_y_up:
                cmds.setAttr(f"{ctrl}.rotateZ",
                             cmds.getAttr(f"{ctrl}.rotateZ") + 90)
                cmds.select(ctrl)

                cmds.makeIdentity(ctrl, apply=True, translate=False,
                                  rotate=True, scale=False, normal=False)

                _y_pelvis_ops = self._get_y_up_pelvis_extra_rot(_pelvis_axis_key)
                if _y_pelvis_ops:
                    for _yp_rot, _yp_fp, _yp_fc in _y_pelvis_ops:
                        if _yp_fp:
                            cmds.setAttr(f"{ctrl}.rotate",
                                         _yp_rot[0], _yp_rot[1], _yp_rot[2],
                                         type="double3")
                            cmds.select(ctrl)

                            cmds.makeIdentity(ctrl, apply=True, translate=False,
                                              rotate=True, scale=False, normal=False)

            _pelvis_is_z_up = (_pelvis_pri is not None and _pelvis_pri.endswith("Z"))

            _pelvis_z_ops = self._get_z_up_pelvis_extra_rot(_pelvis_axis_key)
            if _pelvis_is_z_up and _pelvis_z_ops:
                for _pz_rot, _pz_for_preset, _pz_for_custom in _pelvis_z_ops:
                    if _pz_for_preset:
                        cmds.setAttr(f"{ctrl}.rotate",
                                     _pz_rot[0], _pz_rot[1], _pz_rot[2],
                                     type="double3")
                        cmds.select(ctrl)

                        cmds.makeIdentity(ctrl, apply=True, translate=False,
                                          rotate=True, scale=False, normal=False)

            # PELVIS.txt 검증 결과로 추가된, "뼈 방향 배치" 전용
            # 축별(primary, secondary) 보정 — 대부분 조합은 현행 유지가
            # 맞고, 아래 표에 있는 조합만 추가로 더 돌려서 프리즈한다.
            _PELVIS_BONE_EXTRA = {
                ("+X", "+Z"): (0, 0, -90),
                ("+Z", "+X"): (-90, 0, -90),
                ("+Z", "-X"): (90, 0, 90),
            }
            _pelvis_extra_key = tuple(_axis_key) if _axis_key else None
            _pelvis_bone_extra = _PELVIS_BONE_EXTRA.get(_pelvis_extra_key)
            if _pelvis_bone_extra:
                _bx, _by, _bz = _pelvis_bone_extra
                cmds.setAttr(f"{ctrl}.rotate",
                             cmds.getAttr(f"{ctrl}.rotateX") + _bx,
                             cmds.getAttr(f"{ctrl}.rotateY") + _by,
                             cmds.getAttr(f"{ctrl}.rotateZ") + _bz,
                             type="double3")
                cmds.select(ctrl)

                cmds.makeIdentity(ctrl, apply=True, translate=False,
                                  rotate=True, scale=False, normal=False)

        elif is_pelvis and pelvis_world_aligned and _is_pelvis_preset:
            # World Origin 정렬 + 사전등록: PELVIS.txt 기준, 모든 축
            # 조합 공통으로 순수 계층 위에 Ry+90만 추가하고 프리즈한다.
            top_off = self._create_offset_hierarchy(
                ctrl, pos, offset_rot, self._cur_offset
            )
            cmds.setAttr(f"{ctrl}.rotateY",
                         cmds.getAttr(f"{ctrl}.rotateY") + 90)
            cmds.select(ctrl)

            cmds.makeIdentity(ctrl, apply=True, translate=False,
                              rotate=True, scale=False, normal=False)

        elif is_pelvis and not pelvis_world_aligned and not _is_pelvis_preset:
            # 뼈 방향 배치 + 사용자 지정: Spine/Head와 같음 — 축만 뼈(+vector), 모양은 그린 그대로.
            # Pelvis 전용 base 보정(-90X)/축별 extra는 사전등록에만.
            offset_rot = cmds.xform(jnt, q=True, ws=True, ro=True)
            top_off = self._create_spine_head_hierarchy(
                ctrl, pos, offset_rot, self._cur_offset, world_null=True,
            )

        else:
            # 사용자 지정 + World Origin 정렬(또는 pelvis가 아닌 경우):
            # 항상 순수 World Null(회전 개입 없음)로 통일한다.
            top_off = self._create_offset_hierarchy(
                ctrl, pos, offset_rot, self._cur_offset
            )

        own_grp = cmds.group(empty=True, name=f"{ctrl_base_name}_CTRL_GRP")
        cmds.parent(top_off, own_grp)
        cmds.parent(own_grp, "Ctrl_GRP")
        self._created_nodes.append(own_grp)
        self._created_nodes.append(ctrl)

        # 나중에 Master_Set_CTRL attr 배선(visibility connectAttr)이
        # 정확한 그룹 이름을 참조할 수 있도록, 실제로 만들어진 이름을
        # 저장해둔다 — ctrl_base_name이 계층 네이밍 방식(root_cog/
        # root_pelvis/master_root)에 따라 달라지니, 배선 쪽에서
        # 다시 계산하지 않고 이 시점의 실제 값을 그대로 재사용해야
        # 안전하다.
        if is_plain_root:
            self._root_ctrl_grp_name = own_grp
            self._root_ctrl_name = ctrl
        elif comp.notes == "pelvis":
            self._pelvis_ctrl_grp_name = own_grp
            self._pelvis_ctrl_name = ctrl
        elif comp.notes == "COG":
            self._cog_ctrl_grp_name = own_grp
            self._cog_ctrl_name = ctrl





        if not is_plain_root:
            self._connect_global_scale_to_group(own_grp)






        if is_plain_root:
            self._add_global_scale_attr(ctrl)

            # COG_CTRL_GRP, COG_sub_CTRL_GRP, pelvis_CTRL_GRP,



            self._global_scale_ctrl = ctrl








            root_parent = cmds.listRelatives(jnt, parent=True, fullPath=True)
            if not getattr(self, "_global_scale_on", True):
                # 끔 — 루트의 부모 널(사용자 널일 수도)에 연결하지 않는다
                self._log(tr("Root Global_Scale: 글로벌 스케일 끔 — 루트 쪽 연결 건너뜀"))
            elif root_parent:
                root_parent_node = root_parent[0]
                for axis in ("X", "Y", "Z"):
                    cmds.connectAttr(f"{ctrl}.Global_Scale",
                                     f"{root_parent_node}.scale{axis}", force=True)
            elif cmds.nodeType(jnt) != "joint":
                # 부모 null이 없고, root 자신이 이미 null(=joint가
                # 아님)이면 — Root 자신이 곧 GlobalScale 연결 대상이다
                # (Skeleton Analyzer의 "Root가 null이면 Root+GlobalScale
                # 을 겸한다" 원칙과 동일). 이 경우엔 자기 자신의 scale에
                # 직접 연결한다.
                for axis in ("X", "Y", "Z"):
                    cmds.connectAttr(f"{ctrl}.Global_Scale",
                                     f"{jnt}.scale{axis}", force=True)
            else:
                self._log(
                    tr("Root Global_Scale: root의 부모 null을 찾지 못해 건너뜀")
                )





        if not is_pelvis:
            self._lock_hide_scale_vis(ctrl)



        if self._prev_chain_driver:
            _pc = cmds.parentConstraint(self._prev_chain_driver, top_off, mo=True)[0]
            self._created_nodes.append(_pc)


        _pc = cmds.parentConstraint(ctrl, jnt, mo=True)[0]
        self._created_nodes.append(_pc)
        chain_driver_for_next = ctrl





        if is_pelvis:
            _axis_key = _pelvis_axis_key
            _pri = _axis_key[0] if _axis_key else None
            if _axis_key in [("+X", "-Y"), ("+X", "+Y")]:
                pelvis_axis_map = [("scaleY", "scaleX"), ("scaleZ", "scaleY"), ("scaleX", "scaleZ")]
            elif _axis_key in [("+X", "+Z"), ("+X", "-Z")]:
                pelvis_axis_map = [("scaleY", "scaleX"), ("scaleZ", "scaleZ"), ("scaleX", "scaleY")]
            elif _pri and _pri.endswith("Y") and _axis_key in [("+Y", "-Z"), ("+Y", "+Z")]:
                pelvis_axis_map = [("scaleY", "scaleY"), ("scaleX", "scaleX"), ("scaleZ", "scaleZ")]
            elif _pri and _pri.endswith("Y"):
                pelvis_axis_map = [("scaleY", "scaleY"), ("scaleX", "scaleZ"), ("scaleZ", "scaleX")]
            elif _axis_key in [("+Z", "+Y"), ("+Z", "-Y")]:
                pelvis_axis_map = [("scaleY", "scaleZ"), ("scaleZ", "scaleY"), ("scaleX", "scaleX")]
            elif _axis_key in [("+Z", "+X"), ("+Z", "-X")]:
                pelvis_axis_map = [("scaleY", "scaleZ"), ("scaleZ", "scaleX"), ("scaleX", "scaleY")]
            else:
                pelvis_axis_map = None
                self._log(tr("Pelvis scale 축 매핑: {p0} 미정의 건너뜀", p0=_axis_key))

            if pelvis_axis_map:
                for src_axis, dst_axis in pelvis_axis_map:
                    cmds.connectAttr(f"{ctrl}.{src_axis}",
                                     f"{jnt}.{dst_axis}", force=True)


        sub_chk = self._sub_ctrl_checks.get(key)
        if sub_chk and sub_chk.isChecked():

            _main_ss = shapes.get(key)
            _is_per_rc = (hasattr(_main_ss, "is_per_component")
                          and _main_ss.is_per_component())
            if _is_per_rc:
                _sub_sel = shapes.get(f"{key}_sub")
                _sub_s = _sub_sel.get_shape() if _sub_sel is not None else None
                sub_shape_name = _sub_s if _sub_s else shape_name
            else:
                sub_shape_name = shape_name
            sub_ctrl = ControlCurveFactory.create(
                sub_shape_name, f"{ctrl_base_name}_sub_CTRL",
                size=2.0, color=_SIDE_COLORS["C"], axis="y",
            )
            self._apply_color(sub_ctrl, key, _SIDE_COLORS["C"])

            if main_scale is not None and sub_shape_name in _PRESET_NAMES:
                sub_scale = max(1, main_scale - X["sub_ctrl_offset"] * L)
                cmds.setAttr(f"{sub_ctrl}.scale", sub_scale, sub_scale, sub_scale, type="double3")
                cmds.select(sub_ctrl)

                cmds.makeIdentity(sub_ctrl, apply=True, translate=False,
                                  rotate=False, scale=True, normal=False)

            sub_top = self._create_offset_hierarchy(
                sub_ctrl, pos, [0, 0, 0], self._cur_offset
            )

            sub_grp = cmds.group(empty=True, name=f"{ctrl_base_name}_sub_CTRL_GRP")
            cmds.parent(sub_top, sub_grp)
            cmds.parent(sub_grp, "Ctrl_GRP")
            self._created_nodes.append(sub_grp)
            self._connect_global_scale_to_group(sub_grp)
            _pc = cmds.parentConstraint(ctrl, sub_top, mo=True)[0]
            self._created_nodes.append(_pc)

            # own_grp와 동일한 이유 — 배선 함수가 재계산 없이 그대로
            # 쓸 수 있게 실제 이름을 저장. 그룹
            # 뿐 아니라 sub_ctrl 자체(컨트롤러)도 같이 저장 — Set_
            # parent_CTRL Follow 배선이 컨트롤러 자체를 parentConstraint
            # 타겟으로 삼아야 하기 때문.
            if is_plain_root:
                self._root_sub_ctrl_grp_name = sub_grp
                self._root_sub_ctrl_name = sub_ctrl
            elif comp.notes == "pelvis":
                self._pelvis_sub_ctrl_grp_name = sub_grp
                self._pelvis_sub_ctrl_name = sub_ctrl
            elif comp.notes == "COG":
                self._cog_sub_ctrl_grp_name = sub_grp
                self._cog_sub_ctrl_name = sub_ctrl


            existing = cmds.listRelatives(jnt, type="parentConstraint") or []
            if existing:
                cmds.delete(existing)
            _pc = cmds.parentConstraint(sub_ctrl, jnt, mo=True)[0]
            self._created_nodes.append(_pc)

            self._created_nodes.append(sub_ctrl)
            self._lock_hide_scale_vis(sub_ctrl)
            self._log(tr("빌드: {p0}_sub_CTRL (Sub Ctrl)", p0=ctrl_base_name))
            chain_driver_for_next = sub_ctrl



        self._prev_chain_driver = chain_driver_for_next





        if is_cog:
            self._cog_chain_driver = chain_driver_for_next
        if is_pelvis:
            self._pelvis_chain_driver = chain_driver_for_next

        self._log(tr("빌드: {p0}_CTRL", p0=ctrl_base_name))

    def _resolve_root_cog_attr_names(self):
        """Root/Root_Sub/COG/COG_Sub 4개 attr의 실제 long name을
        (root_attr, root_sub_attr, cog_attr, cog_sub_attr) 튜플로
        반환한다. master_root 계층 네이밍 방식에서는 실제 노드
        이름도 Master/Master_Sub/root/root_sub이니, attr 이름도
        그에 맞춰 동적으로 바뀌어야 한다 — 하드코딩된 "Root"/"COG"
        로 두면 master_root 씬에서 attr 이름과 실제로 제어하는
        그룹 이름이 서로 안 맞아 혼란스럽다.
        _build_master_set_ctrl_attrs(생성)와 _build_master_set_ctrl_
        wiring(배선)이 항상 같은 이름을 쓰도록 여기서 공용으로
        관리한다."""
        if self._hierarchy_naming == "master_root":
            _t1 = self._resolve_tier_name("tier1")
            _t2 = self._resolve_tier_name("tier2")
            return _t1, f"{_t1}_Sub", _t2, f"{_t2}_sub"
        return "Root", "Root_Sub", "COG", "COG_Sub"

    def _build_master_set_ctrl_attrs(self, components: list) -> None:
        """Master_Set_CTRL에, 실제로 존재하는 컴포넌트를 바탕으로
        on/off(0/1) attr들을 동적으로 만든다. 제공된 MEL
        그대로(addAttr+enum 구분선+channelBox 노출) — 아직 실제
        visibility 배선(connectAttr)은 없음, attr 껍데기만. 하드코딩된 고정 리스트가 아니라 components(호출
        시점에 넘겨받는 전체 컴포넌트 목록 — self._all_components는
        build() 끝부분에야 채워져서 이 시점엔 아직 비어있으니, 그
        대신 이 매개변수를 쓴다)를 순회해서, 씬에 실제 존재하는
        것만 만든다 — root-Pelvis-COG/Master-root 계층 네이밍 방식,
        믹사모(Twist 없음), Addbone 유무/그룹핑 전부 comp.notes/
        comp.comp_type/cmds.objExists 기반 실제 판정으로 동적
        반영한다."""
        if not cmds.objExists("Master_Set_CTRL"):
            return

        _ctrl = "Master_Set_CTRL"

        def _add_bool_attr(long_name: str) -> None:
            if cmds.attributeQuery(long_name, node=_ctrl, exists=True):
                return
            # Master_Set_CTRL의 vis attr은 전부 기본값 1(켜짐)이어야
            # 한다 — 처음 빌드된 상태에서 아무것도 안 보이면 안
            # 되니까. defaultValue뿐 아니라
            # setAttr도 명시적으로 같이 해서 확실히 1로 남긴다.
            cmds.addAttr(_ctrl, longName=long_name, attributeType="long",
                         minValue=0, maxValue=1, defaultValue=1)
            cmds.setAttr(f"{_ctrl}.{long_name}", 1)
            cmds.setAttr(f"{_ctrl}.{long_name}", edit=True, channelBox=True)

        def _add_separator(long_name: str, nice: str = None) -> None:
            if cmds.attributeQuery(long_name, node=_ctrl, exists=True):
                return
            _kw = {"niceName": nice} if nice else {}
            cmds.addAttr(_ctrl, longName=long_name, attributeType="enum",
                         enumName="------------:", **_kw)
            cmds.setAttr(f"{_ctrl}.{long_name}", edit=True, channelBox=True)

        # 아래는 컨트롤 표시 켜기·끄기라 이름도 그렇게. 속성 이름엔
        # 공백을 못 써서 CTRL_vis_OnOff, 채널 박스엔 표시 이름 "CTRL vis OnOff"
        _add_separator("CTRL_vis_OnOff", "CTRL vis OnOff")

        _comps = components or []

        # Root/Root_Sub/COG/COG_Sub/Pelvis — comp.notes 기반 실제
        # 존재 여부로 판정한다(하드코딩된 3가지 계층 네이밍 분기가
        # 아니라, 씬에 실제로 있는 것만).
        _has_root = any(
            c.comp_type == "root" and c.notes not in ("COG", "pelvis")
            for c in _comps)
        _has_pelvis = any(
            c.comp_type == "root" and c.notes == "pelvis" for c in _comps)
        # COG는 스켈레톤에 실제 comp(comp.notes == "COG")로 있는
        # 경우 외에, root-pelvis 계층에서 "빌려온 COG"(별도 comp
        # 없이 self._pelvis_cog_enabled 플래그만으로 Pelvis_CTRL과
        # 같은 함수 안에서 추가로 만들어지는 경우)도 있다 — comp
        # 기반 판정만으로는 이 케이스를 못 잡아서 COG attr이 아예
        # 안 생기는 버그가 있었다. 두 경로를
        # 모두 확인한다.
        _has_cog = (
            any(c.comp_type == "root" and c.notes == "COG" for c in _comps)
            or (self._pelvis_cog_enabled and _has_pelvis)
        )

        # attr 이름 자체도 계층 네이밍 방식(master_root면 Master/
        # Master_Sub/root/root_sub)에 맞게 동적으로 정한다.
        _root_attr, _root_sub_attr, _cog_attr, _cog_sub_attr = (
            self._resolve_root_cog_attr_names())

        if _has_root:
            _add_bool_attr(_root_attr)
        # Root_Sub/COG_Sub는 cmds.objExists로 실제 노드를 확인하면
        # 안 된다 — 이 함수가 Root/COG 컴포넌트 빌드보다 먼저
        # 실행되니(메인 루프 시작 전) 항상 없음으로 판정되는 버그가
        # 있었다. _get_section_key와 동일한
        # key("root_Root"/"root_COG")로 self._sub_ctrl_checks(UI
        # 체크박스 상태, 빌드 순서와 무관)를 직접 조회한다. "빌려온
        # COG Sub"는 self._sub_ctrl_checks가 아니라 self._pelvis_
        # cog_sub_enabled 플래그로 결정되니 별도로 같이 확인한다.
        _root_sub_chk = self._sub_ctrl_checks.get("root_Root")
        if _root_sub_chk and _root_sub_chk.isChecked():
            _add_bool_attr(_root_sub_attr)
        if _has_cog:
            _add_bool_attr(_cog_attr)
        _cog_sub_chk = self._sub_ctrl_checks.get("root_COG")
        if (_cog_sub_chk and _cog_sub_chk.isChecked()) or (
                self._pelvis_cog_enabled and self._pelvis_cog_sub_enabled):
            _add_bool_attr(_cog_sub_attr)
        if _has_pelvis:
            _add_bool_attr("Pelvis")

        if any(c.comp_type == "spine" for c in _comps):
            _add_bool_attr("Spine")

        # Head 컴포넌트는 neck_01/neck_02.../head 관절들을 하나로
        # 담고 있다 — 마지막이 head, 그 앞이 전부 neck(0개일 수도
        # 있음, 그럼 Neck attr 자체를 안 만든다).
        _head_comps = [c for c in _comps if c.comp_type == "head" and c.joints]
        if _head_comps:
            if len(_head_comps[0].joints) > 1:
                _add_bool_attr("Neck")
            _add_bool_attr("Head")

        # Eye — 스켈레톤 comp가 아니라 self._sub_ctrl_checks(UI
        # 체크박스 상태)로 결정된다(_build_head_eye_jaw 참고) —
        # Root_Sub/COG_Sub와 완전히 동일한 원칙, cmds.objExists로
        # 확인하면 빌드 순서 버그가 생긴다.
        _eye_chk = self._sub_ctrl_checks.get("head_eye")
        if _eye_chk and _eye_chk.isChecked():
            _add_bool_attr("Eye")

        for _side_key in ("L", "R"):
            if any(c.comp_type == "limb" and c.name == "arm"
                   and c.side == _side_key for c in _comps):
                _add_bool_attr(f"{_side_key}_arm")
            if any(c.comp_type == "limb" and c.name == "leg"
                   and c.side == _side_key for c in _comps):
                _add_bool_attr(f"{_side_key}_leg")

        # Twist — 믹사모 등 트위스트 없는 구조에서는 이 컴포넌트
        # 자체가 없으니 자동으로 attr도 안 만들어진다.
        _ghost_tw = getattr(self, "_ghost_twist_joints", set())
        if any(c.comp_type == "twist" and any(j.split("|")[-1] not in _ghost_tw for j in c.joints)
               for c in _comps):
            _add_bool_attr("Twist")

        # Addbone — 그룹별(멤버 2개 이상) attr 하나씩 + 그룹으로
        # 안 묶이는 단독 멤버 전체를 하나로 통합한 "addbone" attr
        # 하나. Addbone 자체가 없으면 이 섹션
        # 전체를 생략한다.
        _extra_comps = [c for c in _comps if c.comp_type == "extra" and c.joints]
        if _extra_comps:
            _groups: dict = {}
            for _c in _extra_comps:
                _gk = self._addbone_group_base_name(_c.name)
                _groups.setdefault(_gk, []).append(_c)
            _has_standalone = False
            for _gk, _members in _groups.items():
                if self._addbone_is_group(_gk, len(_members)):
                    _add_bool_attr(f"addbone_{_gk}")
                else:
                    _has_standalone = True
            if _has_standalone:
                _add_bool_attr("addbone")

        # Prop — 켜진 프랍 전부를 한 속성으로(애드본 뒤, Blender판과 같게)
        if any(c.comp_type == "prop" and c.joints for c in _comps):
            _add_bool_attr("Prop")

        self._log(tr("빌드: Master_Set_CTRL attr 설계"))

    def _build_master_set_ctrl_wiring(self, components: list) -> None:
        """Master_Set_CTRL attr들을, 실제 그룹의 visibility에
        connectAttr로 배선한다. 제공된 MEL(21-2) 그대로
        반영 — 계층 네이밍 방식(root_cog/root_pelvis/master_root)에
        따라 Root/COG/Pelvis 그룹 이름이 달라지니, _build_root가
        저장해둔 self._root_ctrl_grp_name 등을 그대로 읽는다(재계산하지 않음). attr 자체가 없으면(해당
        컴포넌트가 없으면) 조용히 건너뛴다."""
        if not cmds.objExists("Master_Set_CTRL"):
            return
        _ctrl = "Master_Set_CTRL"

        def _connect_vis(attr_name: str, target: str) -> None:
            if not cmds.attributeQuery(attr_name, node=_ctrl, exists=True):
                return
            if not cmds.objExists(target):
                return
            _dst = f"{target}.visibility"
            _src = f"{_ctrl}.{attr_name}"
            if cmds.isConnected(_src, _dst):
                return
            cmds.connectAttr(_src, _dst, force=True)

        # Root/Root_Sub/COG/COG_Sub/Pelvis — _build_root가 저장해둔
        # 실제 그룹 이름은 그대로 사용(재계산 안 함), attr 이름은
        # 생성 함수와 동일한 공용 헬퍼로 계층 네이밍에 맞게 동적으로
        # 가져온다.
        _root_attr, _root_sub_attr, _cog_attr, _cog_sub_attr = (
            self._resolve_root_cog_attr_names())
        if self._root_ctrl_grp_name:
            _connect_vis(_root_attr, self._root_ctrl_grp_name)
        if self._root_sub_ctrl_grp_name:
            _connect_vis(_root_sub_attr, self._root_sub_ctrl_grp_name)
        if self._cog_ctrl_grp_name:
            _connect_vis(_cog_attr, self._cog_ctrl_grp_name)
        if self._cog_sub_ctrl_grp_name:
            _connect_vis(_cog_sub_attr, self._cog_sub_ctrl_grp_name)
        if self._pelvis_ctrl_grp_name:
            _connect_vis("Pelvis", self._pelvis_ctrl_grp_name)

        # Spine — spine_GRP는 계층 네이밍과 무관하게 항상 고정된
        # 리터럴 이름.
        _connect_vis("Spine", "spine_GRP")

        # Neck/Head — Head 컴포넌트의 joints[:-1]이 전부 Neck(개수
        # 무관, 각자 자기 이름의 offset_local), joints[-1]이 Head.
        # _create_offset_hierarchy가 "{ctrl_base}_offset_local"
        # 형태로 이름을 짓는다(ctrl_base = CTRL 이름에서 "_CTRL"만
        # 뗀 것)
        _comps = components or []
        _head_comps = [c for c in _comps if c.comp_type == "head" and c.joints]
        if _head_comps:
            _hjoints = _head_comps[0].joints
            for _j in _hjoints[:-1]:
                _short = _j.split("|")[-1]
                _connect_vis("Neck", f"{_short}_offset_local")
            _head_short = _hjoints[-1].split("|")[-1]
            _connect_vis("Head", f"{_head_short}_offset_local")

        # Eye — Eye_CTRL_GRP도 고정 리터럴.
        _connect_vis("Eye", "Eye_CTRL_GRP")

        # L_arm/R_arm/L_leg/R_leg — 예전엔 L_ARM_GRP/L_LEG_GRP(버킷)
        # 를 직접 제어했는데, Twist(L_T_arm_CTRL_GRP 등)도 같은
        # 버킷의 자식(limb_grp와 형제)이라, L_arm을 끄면 Twist까지
        # 같이 꺼지는 의도치 않은 종속이 있었다. 버킷 대신 limb_grp(L_arm_CTRL_GRP 등, Twist와
        # 형제)와 Clavicle/Finger/PoleVector처럼 더 구체적인 그룹
        # 들만 제어하도록 바꿔서 Twist를 독립시킨다(21-3 반영).
        for _side_key in ("L", "R"):
            _connect_vis(f"{_side_key}_arm", f"{_side_key}_finger_CTRL_GRP")
            _connect_vis(f"{_side_key}_arm", f"{_side_key}_finger_Anim_GRP")   # 손가락 Anim 컨트롤도 팔과 함께
            _connect_vis(f"{_side_key}_arm", f"{_side_key}_clavicle_CTRL_GRP")
            _connect_vis(f"{_side_key}_arm", f"{_side_key}_arm_CTRL_GRP")
            _connect_vis(f"{_side_key}_arm",
                        f"{_side_key}_Arm_PoleVector_curve_GRP")
            _connect_vis(f"{_side_key}_leg", f"{_side_key}_leg_CTRL_GRP")
            _connect_vis(f"{_side_key}_leg",
                        f"{_side_key}_Leg_PoleVector_curve_GRP")

        # Twist — L_T_arm_CTRL_GRP/R_T_arm_CTRL_GRP/L_T_leg_CTRL_GRP/
        # R_T_leg_CTRL_GRP(_build_fk_chain의 "{side}_{comp.name}_
        # CTRL_GRP" 규칙, comp.name이 "T_arm"/"T_leg") — 존재하는
        # 것만 배선.
        for _side_key in ("L", "R"):
            for _tw_name in ("T_arm", "T_leg"):
                _connect_vis("Twist", f"{_side_key}_{_tw_name}_CTRL_GRP")

        # Addbone — 그룹(멤버 2개 이상)은 addbone_{base} attr 하나가
        # {base}_CTRL_GRP 하나를 제어. 단독 멤버는 전부 공용 addbone
        # attr 하나가, 각 단독 멤버 자신의 addbone_{comp.name}_
        # CTRL_GRP를 전부 제어(1:N) — _resolve_addbone_fk_null_
        # parent와 동일한 그룹 판정 로직 재사용.
        _extra_comps = [c for c in _comps if c.comp_type == "extra" and c.joints]
        if _extra_comps:
            _groups: dict = {}
            for _c in _extra_comps:
                _gk = self._addbone_group_base_name(_c.name)
                _groups.setdefault(_gk, []).append(_c)
            for _gk, _members in _groups.items():
                if self._addbone_is_group(_gk, len(_members)):
                    _connect_vis(f"addbone_{_gk}", f"{_gk}_CTRL_GRP")
                else:
                    _solo = _members[0]
                    _connect_vis("addbone", f"addbone_{_solo.name}_CTRL_GRP")

        # Prop — 'Prop' 하나가 프랍 그룹 전부를(1:N)
        from .prop import prop_grp_name
        for _c in _comps:
            if _c.comp_type == "prop" and _c.joints:
                _connect_vis("Prop", prop_grp_name(_c))

        # Master_Set_CTRL/Set_parent_CTRL 채널 잠금 — 제공된 MEL(21-3) 그대로. Master_Set_CTRL은 TRSV 전부,
        # Set_parent_CTRL은 T/R은 빼고 S/V만(T/R은 열어둬야 함). 커스텀 vis attr은 절대 안 건드림 —
        # 이미 존재하는 attr만 개별 채널로 잠그니 영향 없다.
        def _lock_channels_trsv(node: str, channels) -> None:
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

        _lock_channels_trsv(
            "Master_Set_CTRL",
            ("tx", "ty", "tz", "rx", "ry", "rz", "sx", "sy", "sz", "v"))
        _lock_channels_trsv("Set_parent_CTRL", ("sx", "sy", "sz", "v"))

        self._log(tr("빌드: Master_Set_CTRL attr 배선"))

    def _build_set_parent_ctrl_prtcon(self, components: list) -> None:
        """Set_parent_CTRL을 각 *_Set_offset_local(Master/그룹별
        Addbone/단독 Addbone 통합)에 parentConstraint로 연결한다.
        Follow enum 값에 따라 실제로 부모를 바꾸는 배선(weight
        전환)은 이번 단계에 포함하지 않는다 — 나중에
        별도로 제공 예정. 이 함수는 빌드
        시퀀스 마지막(다른 Master_Set_CTRL 배선과 같은 자리)에서
        호출한다 — 타겟 노드들이 전부 완성된 상태여야 안전하기
        때문."""
        if not cmds.objExists("Set_parent_CTRL"):
            return

        _targets = []
        if cmds.objExists("Master_Set_offset_local"):
            _targets.append("Master_Set_offset_local")

        _extra_comps = [c for c in components if c.comp_type == "extra" and c.joints]
        if _extra_comps:
            _groups: dict = {}
            for _c in _extra_comps:
                _gk = self._addbone_group_base_name(_c.name)
                _groups.setdefault(_gk, []).append(_c)
            _has_solo = False
            for _gk, _members in _groups.items():
                if self._addbone_is_group(_gk, len(_members)):
                    _t = f"{_gk}_Set_offset_local"
                    if cmds.objExists(_t):
                        _targets.append(_t)
                else:
                    _has_solo = True
            if _has_solo and cmds.objExists("Addbone_Set_offset_local"):
                _targets.append("Addbone_Set_offset_local")

        for _t in _targets:
            if cmds.listRelatives(_t, type="parentConstraint"):
                continue
            _pc = cmds.parentConstraint(
                "Set_parent_CTRL", _t, maintainOffset=True)[0]
            self._created_nodes.append(_pc)

        self._log(
            tr("빌드: Set_parent_CTRL parentConstraint ({p0}개 타겟)", p0=len(_targets)))

    def _build_set_parent_ctrl_follow(self, components: list) -> None:
        """Set_parent_CTRL.Follow(enum) 값에 따라 Set_parent_CTRL_
        offset_local의 부모를 Root/COG/Head 사이에서 전환하는 실제
        배선. 제공된 MEL(21-4)을 그대로 반영 — condition
        노드로 IKFK 없는 순수 enum 스위치를 구현한다.

        타겟은 하드코딩하지 않고 계층 네이밍/COG 생성 여부에 맞춰
        동적으로 정한다:
        - Root: self._root_sub_ctrl_name이 있으면 그것, 없으면
          self._root_ctrl_name(본체)로 폴백.
        - COG(_has_cog일 때만 존재): self._cog_sub_ctrl_name이
          있으면 그것, 없으면 self._cog_ctrl_name으로 폴백.
        - Head: Head 컴포넌트의 마지막 관절 기반 {joint}_CTRL —
          계층 네이밍과 무관하게 항상 고정.
        enum 항목 개수(COG 포함 3개 vs 미포함 2개)에 맞춰 condition
        secondTerm과 parentConstraint 가중치 alias도 동적으로
        맞춘다 — 가중치 alias 이름은 직접 문자열로 조합하지 않고
        parentConstraint의 실제 weightAliasList를 그대로 읽는다
        (타겟 이름이 계층 네이밍에 따라 달라지므로 이게 더 안전).
        """
        _ctrl = "Set_parent_CTRL"
        _target = "Set_parent_CTRL_offset_local"
        if not (cmds.objExists(_ctrl) and cmds.objExists(_target)):
            return

        _root_attr, _, _cog_attr, _ = self._resolve_root_cog_attr_names()

        _root_target = self._root_sub_ctrl_name or self._root_ctrl_name

        _has_pelvis_fw = any(
            c.comp_type == "root" and c.notes == "pelvis" for c in components)
        _has_cog_fw = (
            any(c.comp_type == "root" and c.notes == "COG" for c in components)
            or (self._pelvis_cog_enabled and _has_pelvis_fw)
        )
        _cog_target = None
        if _has_cog_fw:
            _cog_target = self._cog_sub_ctrl_name or self._cog_ctrl_name

        _head_joints = []
        for _mc in components:
            if _mc.comp_type == "head" and _mc.joints:
                _head_joints = _mc.joints
                break
        # comp.joints는 짧은 이름이 아니라 풀 DAG 경로("|root|Pelvis
        # |...|head")로 저장되니, .split("|")[-1]로 짧은 이름을
        # 뽑아야 한다 — 안 그러면 f"{...}_CTRL"이 완전히 잘못된
        # 문자열이 되어 cmds.objExists가 항상 False가 된다(이 실제로 발견한 버그).
        _head_target = (f"{_head_joints[-1].split('|')[-1]}_CTRL" if _head_joints
                        else "head_CTRL")

        # (고정 인덱스, 라벨, 실제 타겟 노드) — 인덱스는 Set_parent_
        # CTRL.Follow enum의 고정 인덱스(Root=0, COG가 있으면 1,
        # Head는 COG 유무에 따라 1 또는 2)와 정확히 같아야 한다.
        # 필터링 과정에서 이 인덱스가 절대 재배열되면 안 된다 —
        # 재배열되면 enum의 실제 값과 secondTerm이 어긋나서, 예를
        # 들어 COG가 목록에서 빠졌을 때 Head가 COG 자리(1)로 밀려
        # enum에서 COG를 선택해도 Head가 반응하는 버그가 생긴다.
        _slots_all = [(0, _root_attr, _root_target)]
        if _cog_target:
            _slots_all.append((1, _cog_attr, _cog_target))
            _slots_all.append((2, "Head", _head_target))
        else:
            _slots_all.append((1, "Head", _head_target))

        _slots = [(idx, lbl, tgt) for idx, lbl, tgt in _slots_all
                  if tgt and cmds.objExists(tgt)]
        if len(_slots) < 2:
            self._log(tr("Set_parent_CTRL Follow: 타겟이 2개 미만이라 건너뜀"))
            return

        for _idx, _lbl, _tgt in _slots:
            cmds.parentConstraint(_tgt, _target, maintainOffset=True)
        _pc = (cmds.listRelatives(_target, type="parentConstraint") or [None])[0]
        if not _pc:
            return
        self._created_nodes.append(_pc)

        _weight_aliases = cmds.parentConstraint(
            _pc, query=True, weightAliasList=True) or []
        if len(_weight_aliases) != len(_slots):
            self._log(
                tr("Set_parent_CTRL Follow: 가중치 alias 개수가 타겟 개수와 "
                "안 맞아 건너뜀")
            )
            return

        for (_idx, _lbl, _tgt), _wa in zip(_slots, _weight_aliases):
            _cond_name = f"Set_parent_follow_{_lbl}"
            if not cmds.objExists(_cond_name):
                _cond_name = cmds.shadingNode(
                    "condition", asUtility=True, name=_cond_name)
                self._created_nodes.append(_cond_name)
            cmds.setAttr(f"{_cond_name}.secondTerm", _idx)
            cmds.setAttr(f"{_cond_name}.colorIfTrueR", 1)
            cmds.setAttr(f"{_cond_name}.colorIfFalseR", 0)
            cmds.setAttr(f"{_cond_name}.colorIfFalseG", 0)
            cmds.setAttr(f"{_cond_name}.colorIfFalseB", 0)
            cmds.connectAttr(f"{_ctrl}.Follow", f"{_cond_name}.firstTerm",
                             force=True)
            cmds.connectAttr(f"{_cond_name}.outColorR", f"{_pc}.{_wa}",
                             force=True)

        cmds.setAttr(f"{_pc}.interpType", 2)
        cmds.setAttr(f"{_ctrl}.Follow", 0)

        self._log(tr("빌드: Set_parent_CTRL Follow 배선 ({p0}개 타겟)", p0=len(_slots)))
