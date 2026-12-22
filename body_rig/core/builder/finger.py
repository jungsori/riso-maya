# -*- coding: utf-8 -*-
"""
core/builder/finger.py — 손가락 · Cup Bone · Finger Anim · Finger IK.
CtrlBuilder가 상속하는 믹스인. 메서드는 원래 ctrl_builder.py에서 그대로 옮겼다
(self로 서로 부르고, 상수 표는 CtrlBuilder 클래스 속성을 self로 찾는다).
"""
from .common import *  # noqa: F401,F403

# 거의 곧은 손가락(마디 사이 각이 이보다 작음)의 IK 폴벡터는 위치로 구한 굽힘 방향이
# 모델링 오차라 엉뚱하게 잡힌다 → 정해진 방향을 쓴다: 손가락 = 손등 쪽, 엄지 = 굽힘 축·뼈에
# 수직인 02 관절 축 중 손바닥 중심에서 먼 쪽. 원복(예전 동작): None(바깥 거리 1% 미만만 일직선).
FINGER_PV_STRAIGHT_DEG = 15.0
# Finger_Anim 위치 "중지 끝": True = 실제 중지 끝 너머(마지막 마디 방향), 중지 관절 어느 점과도
# 반지름 + 여백보다 가깝지 않게. 원복(예전 동작): False(손 주축 + 펴진 중지 길이 공식).
FINGER_ANIM_AT_REAL_TIP = True


class FingerMixin:
    def _finger_base(self, finger: str, lr: str, seg: int) -> str:
        """손가락 세그먼트의 실제 이름(뼈 이름 = CTRL/offset_local의 기준 이름).

        우리·Tripo 관례 {finger}_{lr}_{nn}(index_l_01)이 있으면 그것, 없으면
        언리얼 관례 {finger}_{nn}_{lr}(index_01_l — Fab 등, 이름을 바꾸지 않고
        살린다: 확인 완료). 둘 다 없으면 우리 관례 이름을 돌려줘서
        기존 동작(없는 이름으로 확인돼 건너뜀)과 똑같다."""
        ours = f"{finger}_{lr}_{seg:02d}"
        if cmds.objExists(ours) or cmds.objExists(f"{ours}_CTRL"):
            return ours
        ue = f"{finger}_{seg:02d}_{lr}"
        if cmds.objExists(ue) or cmds.objExists(f"{ue}_CTRL"):
            return ue
        return ours

    def _finger_ctrls_missing(self, components, side: str) -> list:
        """그 손에서 빌드할 손가락 컴포넌트의 컨트롤 중 아직 없는 것."""
        return [f"{j.split('|')[-1]}_CTRL" for c in components or []
                if c.comp_type == "finger" and c.side == side for j in (c.joints or [])
                if not cmds.objExists(f"{j.split('|')[-1]}_CTRL")]

    def _finger_seg_count(self, finger: str, lr: str) -> int:
        """그 손가락의 마디 수 — 01부터 뼈와 컨트롤이 함께 있는 만큼(2·3·4마디 모두)."""
        n = 0
        for seg in range(1, 10):
            b = self._finger_base(finger, lr, seg)
            if not (cmds.objExists(b) and cmds.objExists(f"{b}_CTRL")):
                break
            n = seg
        return n

    def _finger_segments(self, finger: str, lr: str) -> list:
        """그 손가락의 마디 이름들(SDK가 있는 FK 마디만, 01부터 차례로)."""
        segs = []
        for seg in range(1, 10):
            base = self._finger_base(finger, lr, seg)
            if not cmds.objExists(f"{base}_offset_SDK_01"):
                break
            segs.append(base)
        return segs

    def _build_finger_anim_ctrl(self, side: str, set_ctrl: str, hand: str, relay: str) -> None:
        """손가락 애님 컨트롤 — hand_{lr}_Finger_CTRL.
        위치(드롭다운): 손 주축으로 펴진 중지 끝(기본) / hand_Set_CTRL 위. 손등은 Cup 뼈 자리라 비움.
        따라가기: 손가락 FK와 같은 릴레이. 표시: 그룹 = Master_Set_CTRL.{L|R}_arm, 오프셋 = {Hand Set}.visibility.
        속성·층:
          SDK_01 {손가락}_FK_Rx·Ry·Rz × {손가락}_01·02·03_weight(마디별)
          SDK_02 Spread_V(세로, -10~10, 10에서 20도) × Spread_V_{손가락} — 엄지 제외
          SDK_03 Spread(가로, -10~10, 10에서 20도) × Spread_{손가락} — 엄지 제외
        스케일: tier1 컨트롤의 Global_Scale. Spread 축·부호는 실제 마디 방향(첫 마디 → 다음
        마디)으로 계산 — 마디 방향 축을 빼고 남은 두 축에서 고르므로 X·Y 어느 업벡터 리그든
        (+몫: 가로는 새끼 쪽, 세로는 손등 쪽) 좌우·A-pose에서도 같은 값이 같은 동작."""
        import math as _m
        lr = side.lower()
        segs = {f: self._finger_segments(f, lr) for f in self._FINGER_NAMES}
        segs = {f: v for f, v in segs.items() if v}
        if not segs:
            self._log(tr("Finger Anim CTRL({p0}): 손가락 SDK가 없어 건너뜀", p0=side))
            return
        pos = lambda n: cmds.xform(n, q=True, ws=True, t=True)
        sub = lambda a, c: [a[i] - c[i] for i in range(3)]
        dot = lambda a, c: sum(a[i] * c[i] for i in range(3))
        crs = lambda a, c: [a[1] * c[2] - a[2] * c[1], a[2] * c[0] - a[0] * c[2],
                            a[0] * c[1] - a[1] * c[0]]
        nrm = lambda a: (lambda l: [x / l for x in a] if l > 1e-9 else [0.0, 0.0, 0.0])(
            _m.sqrt(dot(a, a)))
        # 기준 손가락(중지 → 약지 → 검지)
        ref = next((f for f in ("middle", "ring", "index") if f in segs), next(iter(segs)))
        _chain = list(segs[ref])
        _kids = cmds.listRelatives(_chain[-1], children=True, type="joint", fullPath=True) or []
        if _kids:
            _chain.append(_kids[0])
        p0 = pos(_chain[0])
        _dist = lambda a_, c_: _m.sqrt(dot(sub(a_, c_), sub(a_, c_)))
        # 펴진 중지 길이(마디 길이 합) — 손가락을 굽혀 모델링해도 일정
        flen = max(sum(_dist(pos(_chain[i + 1]), pos(_chain[i])) for i in range(len(_chain) - 1)),
                   1e-3)
        # 손 기준 방향: 손 가로(새끼 → 검지), 손 앞, 손바닥
        _p_pinky = pos(segs["pinky"][0]) if "pinky" in segs else p0
        _p_index = pos(segs["index"][0]) if "index" in segs else p0
        across = nrm(sub(_p_index, _p_pinky))
        fwd = nrm(sub(p0, pos(hand)))
        palm = nrm(crs(fwd, across))
        if side.upper() == "R":
            palm = [-x for x in palm]
        radius = flen * 0.25
        gap = radius * 0.5
        _place = (getattr(self, "_finger_anim_place", None) or {}).get(side, "hand")
        if _place == "set" and cmds.objExists(set_ctrl):
            # hand_Set_CTRL 위 — 방향은 hand 뼈의 로컬 축 중 손등 방향과 가장 나란한 축
            # (Set_CTRL은 월드 정렬이라 그 축을 쓰면 손이 기울어진 에셋에서 사선이 됐다 —
            # 발견, CosmoBunny). 거리는 애드본 자동 배치처럼 양쪽 커브 크기
            # (Set_CTRL 그 방향 끝 + 여백 + 이 컨트롤 반지름)를 고려
            _hm2 = cmds.xform(hand, q=True, ws=True, matrix=True)
            _up_ref = [-x for x in palm]
            _sax = [nrm(_hm2[i * 4:i * 4 + 3]) for i in range(3)]
            _k = max(range(3), key=lambda i: abs(dot(_sax[i], _up_ref)))
            up = _sax[_k] if dot(_sax[_k], _up_ref) >= 0 else [-x for x in _sax[_k]]
            _sp = cmds.xform(set_ctrl, q=True, ws=True, rp=True)
            _ext = 0.0
            for _sh in cmds.listRelatives(set_ctrl, shapes=True, fullPath=True) or []:
                _cv = cmds.xform(f"{_sh}.cv[*]", q=True, ws=True, t=True) or []
                for _i in range(0, len(_cv), 3):
                    _ext = max(_ext, dot(sub(_cv[_i:_i + 3], _sp), up))
            ctrl_pos = [_sp[i] + up[i] * (_ext + gap + radius) for i in range(3)]
            _where = tr("{p0} 위", p0=set_ctrl)
        else:
            ctrl_pos = None
            if FINGER_ANIM_AT_REAL_TIP:
                # 실제 중지 끝 너머 — 손이 기울거나 손가락이 휜 모델에서도 끝 앞에 놓이게.
                # 끝 관절이 없으면 마지막 마디를 앞 마디 길이만큼 연장. 그다음 중지 관절
                # 어느 점과도 반지름 + 여백보다 가깝지 않을 때까지 마지막 마디 방향으로 민다.
                _pts = [pos(j) for j in _chain]
                _tip = None
                if len(_chain) > len(segs[ref]):
                    _tip = _pts[-1]
                elif len(_pts) >= 2:
                    _d0 = nrm(sub(_pts[-1], _pts[-2]))
                    _tip = [_pts[-1][i] + _d0[i] * _dist(_pts[-1], _pts[-2]) for i in range(3)]
                    _pts.append(_tip)
                if _tip is not None and len(_pts) >= 2:
                    _d = nrm(sub(_tip, _pts[-2]))
                    if dot(_d, _d) > 0.5:
                        ctrl_pos = [_tip[i] + _d[i] * (gap + radius) for i in range(3)]
                        for _ in range(20):
                            _near = min(_dist(p_, ctrl_pos) for p_ in _pts)
                            if _near >= radius + gap - 1e-6:
                                break
                            ctrl_pos = [ctrl_pos[i] + _d[i] * (radius + gap - _near) for i in range(3)]
            if ctrl_pos is None:
                # 손 주축 — hand 뼈의 축 중 손 → 중지 첫 마디와 가장 나란한 축으로, 펴진 중지
                # 끝에서 컨트롤 가장자리가 여백을 두고 닿게(예전 공식 — 마디가 모자랄 때도 이것)
                _hm = cmds.xform(hand, q=True, ws=True, matrix=True)
                _hax = [nrm(_hm[i * 4:i * 4 + 3]) for i in range(3)]
                _to = sub(p0, pos(hand))
                _k = max(range(3), key=lambda i: abs(dot(_hax[i], _to)))
                prim = _hax[_k] if dot(_hax[_k], _to) >= 0 else [-x for x in _hax[_k]]
                reach = abs(dot(_to, prim)) + flen
                _hp = pos(hand)
                ctrl_pos = [_hp[i] + prim[i] * (reach + gap + radius) for i in range(3)]
            _where = tr("중지 끝")
        # 컨트롤
        ctrl = f"hand_{lr}_Finger_CTRL"
        _sel = self._shape_selectors.get(f"finger_anim_{side}")
        _shape = (_sel.get_shape() if _sel is not None else None) or "finger_anim"
        from ...utils.rig_utils import ControlCurveFactory
        ctrl = ControlCurveFactory.create(_shape, ctrl, size=radius, color=17, axis="y")
        self._apply_color(ctrl, f"finger_anim_{side}", 17)
        # 정렬 — 사전 등록: 손 뼈 방향. 사용자 지정: World(월드 널) 또는
        # 손 기준(손 앞·손등으로 만든 프레임 — T-pose에선 월드와 같고, A-pose에선 손이
        # 기운 만큼만 같이 기울어 그린 커브의 위·아래·앞이 손에서도 그대로)
        _hm = cmds.xform(hand, q=True, ws=True, ro=True)
        if self._shape_is_custom(f"finger_anim_{side}"):
            _align = (getattr(self, "_finger_anim_align", None) or {}).get(side, "world")
            if _align == "hand":
                _x = fwd if side.upper() == "L" else [-v for v in fwd]
                _y = [-v for v in palm]
                _z = nrm(crs(_x, _y))
                _y = nrm(crs(_z, _x))
                _t = cmds.group(empty=True, name="__finger_anim_frame_tmp")
                cmds.xform(_t, ws=True, matrix=_x + [0] + _y + [0] + _z + [0] + [0, 0, 0, 1])
                _hm = cmds.xform(_t, q=True, ws=True, ro=True)
                cmds.delete(_t)
            else:
                _hm = [0.0, 0.0, 0.0]
        top = self._create_offset_hierarchy(ctrl, ctrl_pos, _hm, 1)
        self._created_nodes.append(ctrl)
        grp = cmds.group(empty=True, name=f"{side}_finger_Anim_GRP")
        self._created_nodes.append(grp)
        cmds.parent(grp, self._get_or_create_bucket_grp(f"{side}_ARM_GRP"))
        cmds.parent(top, grp)
        # tier1 컨트롤(root_CTRL·Master_CTRL — 계층 네이밍에 따라)의 Global_Scale
        self._connect_global_scale_to_group(grp)
        if cmds.objExists(relay):
            self._created_nodes.append(cmds.parentConstraint(relay, top, maintainOffset=True)[0])
        # 손 스케일(Hand_Scale)을 따라 커지고 작아지게 — 연결한 뒤에 잠근다(잠긴
        # 채널엔 연결이 안 된다)
        if cmds.objExists(set_ctrl) and cmds.attributeQuery("Hand_Scale", node=set_ctrl,
                                                            exists=True):
            for _x in "XYZ":
                cmds.connectAttr(f"{set_ctrl}.Hand_Scale", f"{ctrl}.scale{_x}", force=True)
        for _a in ("translate", "rotate", "scale"):
            for _x in "XYZ":
                cmds.setAttr(f"{ctrl}.{_a}{_x}", lock=True, keyable=False, channelBox=False)
        cmds.setAttr(f"{ctrl}.visibility", lock=True, keyable=False, channelBox=False)
        # 표시 켜기·끄기(Hand Set)
        if cmds.objExists(set_ctrl):
            if not cmds.attributeQuery("Finger_Anim", node=set_ctrl, exists=True):
                cmds.addAttr(set_ctrl, longName="Finger_Anim", attributeType="long",
                             min=0, max=1, defaultValue=1)
                cmds.setAttr(f"{set_ctrl}.Finger_Anim", keyable=True)
            cmds.setAttr(f"{set_ctrl}.Finger_Anim", 1)
            # 표시: 그룹({side}_finger_Anim_GRP)은 Master_Set_CTRL.{L|R}_arm이(root_set.py) 켜고 끄고,
            # 컨트롤 오프셋은 Hand Set 컨트롤의 표시를 따른다(Set_CTRL을 숨기면 같이 숨김).
            # 예전 Finger_Anim → 그룹 표시 연결은 뺐다 — 팔을 숨겨도 손가락 Anim 컨트롤이 남던 문제.
            cmds.connectAttr(f"{set_ctrl}.visibility", f"{top}.visibility", force=True)

        def _div(name):
            if not cmds.attributeQuery(name, node=ctrl, exists=True):
                cmds.addAttr(ctrl, longName=name, attributeType="enum", enumName="------------::")
                cmds.setAttr(f"{ctrl}.{name}", channelBox=True)

        def _attr(name, lo, hi, dv):
            if not cmds.attributeQuery(name, node=ctrl, exists=True):
                cmds.addAttr(ctrl, longName=name, attributeType="double",
                             minValue=lo, maxValue=hi, defaultValue=dv)
                cmds.setAttr(f"{ctrl}.{name}", edit=True, keyable=True)

        def _md(name):
            n = cmds.shadingNode("multiplyDivide", asUtility=True, name=name)
            self._created_nodes.append(n)
            return n

        def _axes(node):
            m = cmds.xform(node, q=True, ws=True, matrix=True)
            return {a: nrm(m[i * 4:i * 4 + 3]) for i, a in enumerate("XYZ")}

        def _pick(node, ref_vec, target, bone_vec):
            """마디 방향(bone_vec)과 가장 나란한 축을 빼고, 남은 두 축 중 ref_vec와 가장 나란한 축.
            부호는 +회전이 target 쪽이 되게 — +회전은 마디 방향을 cross(축, 마디 방향) 쪽으로 돌린다.
            (예전엔 X를 마디 방향으로 가정해 Y 업벡터 리그에서 Spread가 Spread_V와 같은 축으로 돌았고,
            부호도 계산 오차로 정해졌다)"""
            ax = _axes(node)
            prim = max("XYZ", key=lambda k: abs(dot(ax[k], bone_vec)))
            pdir = ax[prim] if dot(ax[prim], bone_vec) >= 0 else [-v for v in ax[prim]]
            a = max([k for k in "XYZ" if k != prim], key=lambda k: abs(dot(ax[k], ref_vec)))
            sgn = 1.0 if dot(crs(ax[a], pdir), target) >= 0 else -1.0
            return a, sgn

        def _bone_vec(f, sdk):
            """그 손가락 첫 마디의 방향(월드) — 다음 마디, 없으면 첫 마디의 자식 관절 쪽.
            둘 다 없으면 SDK의 X(옛 가정)와 False."""
            j0 = segs[f][0]
            j1 = segs[f][1] if len(segs[f]) > 1 else None
            if j1 is None:
                _k = cmds.listRelatives(j0, children=True, type="joint", fullPath=True) or []
                j1 = _k[0] if _k else None
            if j1 is not None:
                v = nrm(sub(pos(j1), pos(j0)))
                if dot(v, v) > 0.5:
                    return v, True
            return _axes(sdk)["X"], False

        # ── 속성(Spread·Spread_V, 손가락별 FK_R·마디별 가중치) ──
        _fingers4 = [f for f in ("index", "middle", "ring", "pinky") if f in segs]
        _div("Spread_Set")
        _attr("Spread", -10.0, 10.0, 0.0)
        for f, dv in (("index", -1.0), ("middle", 0.0), ("ring", 0.5), ("pinky", 1.0)):
            if f in segs:
                _attr(f"Spread_{f}", -2.0, 2.0, dv)
        _div("Spread_V_Set")
        _attr("Spread_V", -10.0, 10.0, 0.0)
        for f, dv in (("index", 1.0), ("middle", 0.33), ("ring", -0.33), ("pinky", -1.0)):
            if f in segs:
                _attr(f"Spread_V_{f}", -2.0, 2.0, dv)
        for f in self._FINGER_NAMES:
            if f in segs:
                _div(f"{f}_Set")
                for ax in "xyz":
                    _attr(f"{f}_FK_R{ax}", -180.0, 180.0, 0.0)
                # 마디별 가중치 — 기본 0.1·0.3·0.7(애드본과 같은 성격)
                _wdv = (0.1, 0.3, 0.7)
                for i in range(len(segs[f])):
                    _attr(f"{f}_{i + 1:02d}_weight", 0.0, 2.0, _wdv[min(i, 2)])

        # ── SDK_01: 손가락별 FK_R × 마디별 가중치(축마다 노드 하나, 세 칸 = 세 마디) ──
        for f, js in segs.items():
            for ax in "xyz":
                for c0 in range(0, len(js), 3):
                    _chunk = js[c0:c0 + 3]
                    m = _md(f"finger_{lr}_{f}_r{ax}" + (f"_{c0 // 3 + 1}" if c0 else ""))
                    for k, j in enumerate(_chunk):
                        ch = "XYZ"[k]
                        cmds.connectAttr(f"{ctrl}.{f}_FK_R{ax}", f"{m}.input1{ch}", force=True)
                        cmds.connectAttr(f"{ctrl}.{f}_{c0 + k + 1:02d}_weight", f"{m}.input2{ch}",
                                         force=True)
                        cmds.connectAttr(f"{m}.output{ch}", f"{j}_offset_SDK_01.rotate{ax.upper()}",
                                         force=True)

        def _spread(attr, layer, ref_vec, target, deg):
            """단일 속성 × 손가락 몫 × 각도·부호 → 첫 마디 SDK(엄지 제외).
            노드를 둘로 나눠야 고리 경고가 안 난다. 고른 축·부호는 손가락별로 로그에 남긴다."""
            picked = []
            for f in _fingers4:
                if not cmds.attributeQuery(f"{attr}_{f}", node=ctrl, exists=True):
                    continue
                sdk = f"{segs[f][0]}_offset_SDK_{layer:02d}"
                if not cmds.objExists(sdk):
                    continue
                bvec, found = _bone_vec(f, sdk)
                if not found:
                    self._log(tr("Finger Anim({p0}) {p1}: {p2} 마디 방향을 찾지 못해 X축을 마디 방향으로 가정", p0=side, p1=attr, p2=f), level="경고")
                a, sgn = _pick(sdk, ref_vec, target, bvec)
                picked.append("{} {}{}".format(f, a, "+" if sgn > 0 else "−"))
                m1 = _md(f"finger_{lr}_{f}_{attr.lower()}")
                cmds.connectAttr(f"{ctrl}.{attr}", f"{m1}.input1X", force=True)
                cmds.connectAttr(f"{ctrl}.{attr}_{f}", f"{m1}.input2X", force=True)
                m2 = _md(f"finger_{lr}_{f}_{attr.lower()}_deg")
                cmds.connectAttr(f"{m1}.outputX", f"{m2}.input1X", force=True)
                cmds.setAttr(f"{m2}.input2X", deg * sgn)
                cmds.connectAttr(f"{m2}.outputX", f"{sdk}.rotate{a}", force=True)
            if picked:
                self._log(tr("Finger Anim({p0}) {p1}: {p2}", p0=side, p1=attr, p2=", ".join(picked)))

        # SDK_02: Spread_V(세로) — 손 가로 축으로, +몫이면 손등 쪽
        _spread("Spread_V", 2, across, [-x for x in palm], 2.0)
        # SDK_03: Spread(가로) — 손바닥 법선 축으로, +몫이면 새끼 쪽
        _spread("Spread", 3, palm, [-x for x in across], 2.0)
        self._log(tr("빌드: {p0} — 손가락 {p1}개, Spread·Spread_V·손가락별 FK_R (위치: {p2}, 기준 {p3})", p0=ctrl, p1=len(segs), p2=_where, p3=ref))

    def _build_finger_ik(self, side: str, set_ctrl: str, hand: str, relay: str) -> None:
        """Finger IK — 손가락마다:
          IK 카피본: Finger_{lr}_IK_CopyBone_GRP ▸ {손가락}_{lr}_IK_root_local(손 릴레이)
                     ▸ {뼈}_CopyBone_IK 01~03(end 카피본 없음). 지금 자세를 선호 각도로
          IK 컨트롤: {손가락}_{lr}_IK_CTRL — 03 관절 위치·방향, 손 릴레이를 따라감
                     ▸ ikRPsolver 핸들(01 → 03). 03 카피본 방향 ← IK 컨트롤
          폴벡터:   {손가락}_PV_{lr}_IK_CTRL — 02에서 굽힘 바깥쪽(일직선이면 손등 쪽,
                     엄지 외엔 항상 손등 쪽), 거리 hand → 01
          섞기:     {뼈}_Prt_loc 제약에 IK 카피본을 두 번째 대상으로, 가중치는
                     {Hand Set}.{손가락}_IKFK(기본 0)
          표시:     Finger_IK/FK_visibility(Auto: 그 손가락 IKFK > 0 / < 1, On, Off)
          스케일:   IK 뿌리 ← Hand_Scale(손을 키우면 IK 손가락 길이도 같이)
          스트레치·스쿼시: 없음(길이·두께는 FK 컨트롤 스케일로)"""
        import math as _m
        lr = side.lower()
        pos = lambda n: cmds.xform(n, q=True, ws=True, t=True)
        sub = lambda a, c: [a[i] - c[i] for i in range(3)]
        dot = lambda a, c: sum(a[i] * c[i] for i in range(3))
        crs = lambda a, c: [a[1] * c[2] - a[2] * c[1], a[2] * c[0] - a[0] * c[2],
                            a[0] * c[1] - a[1] * c[0]]
        nrm = lambda a: (lambda l: [x / l for x in a] if l > 1e-9 else [0.0, 0.0, 0.0])(
            _m.sqrt(dot(a, a)))
        segs = {}
        for f in self._FINGER_NAMES:
            if self._finger_seg_count(f, lr) != 3:           # IK는 3마디 손가락만 — 나머지는 FK
                continue
            js = [self._finger_base(f, lr, s_) for s_ in (1, 2, 3)]
            js = [b for b in js if cmds.objExists(b) and cmds.objExists(f"{b}_Prt_loc")]
            if len(js) == 3:
                segs[f] = js
        if not segs:
            self._log(tr("Finger IK({p0}): 마디 3개짜리 손가락(Prt_loc 포함)이 없어 건너뜀", p0=side))
            return
        # 손 기준 방향(손바닥 법선)
        _p0 = lambda f: pos(segs[f][0])
        _ref = next((f for f in ("middle", "ring", "index") if f in segs), next(iter(segs)))
        across = nrm(sub(_p0("index"), _p0("pinky"))) if ("index" in segs and "pinky" in segs) \
            else [0.0, 0.0, 1.0]
        fwd = nrm(sub(_p0(_ref), pos(hand)))
        palm = nrm(crs(fwd, across))
        if side.upper() == "R":
            palm = [-x for x in palm]
        back = [-x for x in palm]
        # 그룹
        ik_grp = cmds.group(empty=True, name=f"{side}_finger_IK_GRP")
        self._created_nodes.append(ik_grp)
        cmds.parent(ik_grp, self._get_or_create_bucket_grp(f"{side}_ARM_GRP"))
        # Global_Scale은 연결하지 않는다(follow 셋업에서 다룸)
        cb_grp = cmds.group(empty=True, name=f"Finger_{lr}_IK_CopyBone_GRP")
        self._created_nodes.append(cb_grp)
        if cmds.objExists("Arm_CopyBone_GRP"):
            cmds.parent(cb_grp, "Arm_CopyBone_GRP")
        elif cmds.objExists("rig_GRP"):
            cmds.parent(cb_grp, "rig_GRP")
            cmds.setAttr(f"{cb_grp}.visibility", 0)
        # Hand Set 속성 — Finger_CTRL ▸ Finger·Finger_Anim 다음에 Finger_IK
        if cmds.objExists(set_ctrl):
            if (getattr(self, "_finger_anim_enabled", None) or {}).get(side, True) and \
                    not cmds.attributeQuery("Finger_Anim", node=set_ctrl, exists=True):
                cmds.addAttr(set_ctrl, longName="Finger_Anim", attributeType="long",
                             min=0, max=1, defaultValue=1)
                cmds.setAttr(f"{set_ctrl}.Finger_Anim", keyable=True)
            if not cmds.attributeQuery("Finger_IK", node=set_ctrl, exists=True):
                cmds.addAttr(set_ctrl, longName="Finger_IK", attributeType="enum",
                             enumName="------------::")
                cmds.setAttr(f"{set_ctrl}.Finger_IK", channelBox=True)
            for f in self._FINGER_NAMES:
                if f in segs and not cmds.attributeQuery(f"{f}_IKFK", node=set_ctrl, exists=True):
                    cmds.addAttr(set_ctrl, longName=f"{f}_IKFK", attributeType="double",
                                 min=0, max=1, defaultValue=0)
                    cmds.setAttr(f"{set_ctrl}.{f}_IKFK", keyable=True)
            # 표시 — 논키에이블(채널 박스에만, 팔의 표시 속성과 같음)
            for _nm in ("Finger_IK_visibility", "Finger_FK_visibility"):
                if not cmds.attributeQuery(_nm, node=set_ctrl, exists=True):
                    cmds.addAttr(set_ctrl, longName=_nm, attributeType="enum",
                                 enumName="Auto:On:Off:")
                    cmds.setAttr(f"{set_ctrl}.{_nm}", keyable=False, channelBox=True)
            # 스트레치·스쿼시 없음 — 손가락 IK는 바닥·물건에 짚는 용도라 길이가
            # 변하지 않는 게 자연스럽다. 길이·두께는 FK 컨트롤 스케일로. 나중에 필요하면
            # IK 카피본 스케일(scale_bc.color1 → 바인드까지 이미 연결)에 붙이면 된다.
        _hs = f"{set_ctrl}.Hand_Scale" if (cmds.objExists(set_ctrl) and cmds.attributeQuery(
            "Hand_Scale", node=set_ctrl, exists=True)) else None
        _shape_of = lambda key, dflt: ((lambda s_: s_.get_shape() if s_ is not None else None)(
            self._shape_selectors.get(key)) or dflt)
        # follow 스왑 로케이터 그룹 — 손마다 IK용·PV용 하나씩, rig_GRP 아래,
        # 스케일 ← tier1 Global_Scale(root_CTRL·Master_CTRL 자동), 숨김
        _swap_grps = {}
        for _kind in ("", "_PV"):
            _g = cmds.group(empty=True, name=f"{side}_finger{_kind}_follow_swap_loc_offset")
            self._created_nodes.append(_g)
            if cmds.objExists("rig_GRP"):
                cmds.parent(_g, "rig_GRP")
            self._connect_global_scale_to_group(_g)
            cmds.setAttr(f"{_g}.visibility", 0)
            _swap_grps[_kind] = _g

        def _follow_setup(ctrl_, follow_, kind_, f_, attr_):
            """world·hand 스왑 로케이터 → blendMatrix → Follow.offsetParentMatrix.
            로케이터는 컨트롤 자리에 맞춘 뒤 프리즈(월드 행렬 항등), hand는 손 릴레이를
            -mo로 따라가 손이 움직인 만큼(델타)만 담는다."""
            locs = []
            for _t in ("world", "hand"):
                _l = cmds.spaceLocator(name=f"{side}_finger_{f_}{kind_}_follow_swap_{_t}")[0]
                self._created_nodes.append(_l)
                cmds.parent(_l, _swap_grps[kind_])
                cmds.matchTransform(_l, ctrl_)
                cmds.makeIdentity(_l, apply=True, translate=True, rotate=True, scale=True)
                locs.append(_l)
            if cmds.objExists(relay):
                self._created_nodes.append(
                    cmds.parentConstraint(relay, locs[1], maintainOffset=True)[0])
            _base = f"Finger_{f_}{kind_}_{lr}_follow"
            bm = cmds.createNode("blendMatrix", name=f"{_base}_blendMatrix")
            self._created_nodes.append(bm)
            for _i, (_l, _t) in enumerate(zip(locs, ("world", "hand"))):
                cmds.connectAttr(f"{_l}.worldMatrix[0]", f"{bm}.target[{_i}].targetMatrix",
                                 force=True)
                _c = cmds.shadingNode("condition", asUtility=True, name=f"{_base}_con_{_t}")
                self._created_nodes.append(_c)
                cmds.setAttr(f"{_c}.secondTerm", _i)
                cmds.setAttr(f"{_c}.colorIfTrueR", 1)
                cmds.setAttr(f"{_c}.colorIfFalseR", 0)
                cmds.connectAttr(f"{ctrl_}.{attr_}", f"{_c}.firstTerm", force=True)
                cmds.connectAttr(f"{_c}.outColorR", f"{bm}.target[{_i}].weight", force=True)
            cmds.connectAttr(f"{bm}.outputMatrix", f"{follow_}.offsetParentMatrix", force=True)
            cmds.setAttr(f"{ctrl_}.{attr_}", 1)            # 기본 hand

        def _lock(ctrl_, chans):
            for _ch in chans:
                cmds.setAttr(f"{ctrl_}.{_ch}", lock=True, keyable=False, channelBox=False)

        from ...utils.rig_utils import ControlCurveFactory
        for f, js in segs.items():
            flen = sum(_m.sqrt(dot(sub(pos(js[i + 1]), pos(js[i])),
                                   sub(pos(js[i + 1]), pos(js[i])))) for i in range(2))
            # ── IK 카피본 ──
            root = cmds.group(empty=True, name=f"{f}_{lr}_IK_root_local")
            self._created_nodes.append(root)
            cmds.parent(root, cb_grp)
            cmds.matchTransform(root, js[0], position=True, rotation=True)
            # IK 뿌리의 부모 — 마지막 Cup Bone 컨트롤, 없으면 손 릴레이.
            # IK 체인 자체엔 Cup Bone을 넣지 않는다(01 → 03 그대로)
            _rp = (getattr(self, "_finger_cup_parent", None) or {}).get((side.upper(), f)) or relay
            if cmds.objExists(_rp):
                self._created_nodes.append(
                    cmds.parentConstraint(_rp, root, maintainOffset=True)[0])
            cbs, parent = [], root
            for b in js:
                cb = cmds.createNode("joint", name=f"{b}_CopyBone_IK", parent=parent)
                self._created_nodes.append(cb)
                cmds.matchTransform(cb, b, position=True, rotation=True)
                cmds.makeIdentity(cb, apply=True, translate=False, rotate=True, scale=False)
                cbs.append(cb)
                parent = cb
            cmds.joint(cbs[0], edit=True, setPreferredAngles=True, children=True)
            if _hs:
                for _x in "XYZ":         # 손을 키우면 IK 손가락 길이도 FK처럼 같이
                    cmds.connectAttr(_hs, f"{root}.scale{_x}", force=True)
            # ── IK 컨트롤 + 핸들 ──
            ik_ctrl = ControlCurveFactory.create(_shape_of(f"finger_ik_{side}", "cube"),
                                                 f"{f}_{lr}_IK_CTRL", size=flen * 0.12,
                                                 color=6 if side == "L" else 13)
            self._apply_color(ik_ctrl, f"finger_ik_{side}", 6 if side == "L" else 13)
            # IK 컨트롤 — 03 관절 위치·방향
            # 사용자 지정 셰이프면 월드 널(오프셋 회전 0)
            _ik_rot = [0.0, 0.0, 0.0] if self._shape_is_custom(f"finger_ik_{side}") else \
                cmds.xform(js[2], q=True, ws=True, ro=True)
            top = self._create_offset_hierarchy(ik_ctrl, pos(js[2]), _ik_rot, 1)
            self._created_nodes.append(ik_ctrl)
            # Follow 널(follow 셋업 사전작업). 03 뼈에 matchTransform한 뒤
            # 프리즈해서 값은 전부 0(항등), 피벗만 뼈 자리. 그 아래 offset_local이 뼈의
            # 월드 위치·방향을 로컬 값으로 갖게 되어, 나중에 Follow에 blendMatrix를 걸면
            # 로컬·월드 스페이스가 같은 기준으로 맞는다.
            follow = cmds.group(empty=True, name=f"{f}_{lr}_IK_offset_Follow")
            self._created_nodes.append(follow)
            cmds.parent(follow, ik_grp)
            cmds.matchTransform(follow, js[2], position=True, rotation=True)
            cmds.makeIdentity(follow, apply=True, translate=True, rotate=True, scale=True)
            cmds.parent(top, follow)
            # 손 따라가기 제약은 두지 않는다 — Follow에 blendMatrix로
            # follow 셋업을 직접 건다.
            # follow 속성 — {Finger}_follow, World:hand
            _fattr = f"{f.capitalize()}_follow"
            if not cmds.attributeQuery(_fattr, node=ik_ctrl, exists=True):
                cmds.addAttr(ik_ctrl, longName=_fattr, attributeType="enum",
                             enumName="World:hand:")
                cmds.setAttr(f"{ik_ctrl}.{_fattr}", edit=True, keyable=True)
            # 핸들 01 → 03(ikRPsolver)을 IK 컨트롤 바로 아래에, 03 방향은 컨트롤을 따라감
            hdl = cmds.ikHandle(startJoint=cbs[0], endEffector=cbs[2], solver="ikRPsolver",
                                name=f"{f}_{lr}_ikHandle")[0]
            self._created_nodes.append(hdl)
            cmds.parent(hdl, ik_ctrl)
            cmds.setAttr(f"{hdl}.visibility", 0)
            self._created_nodes.append(cmds.orientConstraint(ik_ctrl, cbs[2], maintainOffset=True)[0])
            # ── 폴벡터 ──
            p1, p2, p3 = pos(js[0]), pos(js[1]), pos(js[2])
            line = nrm(sub(p3, p1))
            t = dot(sub(p2, p1), line)
            out = sub(p2, [p1[i] + line[i] * t for i in range(3)])
            _bend = _m.degrees(_m.acos(max(-1.0, min(1.0, dot(nrm(sub(p2, p1)), nrm(sub(p3, p2)))))))
            straight = (FINGER_PV_STRAIGHT_DEG is not None and _bend < FINGER_PV_STRAIGHT_DEG) \
                or _m.sqrt(dot(out, out)) < flen * 0.01
            if straight and f == "thumb":
                # 엄지 — 02 관절 축 중 뼈 방향과 가장 나란한 축을 빼고, 남은 둘 중 엄지 굽힘 축
                # (손바닥 쪽 규칙 ≈ 손바닥 법선)과 가장 수직인 축 = 굽힘 평면 안의 옆 방향.
                # 손바닥 중심(나머지 손가락 01 평균)에서 먼 쪽. 축 이름(X·Y·Z)을 가정하지 않는다.
                _m2 = cmds.xform(js[1], q=True, ws=True, matrix=True)
                _ax2 = [nrm(_m2[i * 4:i * 4 + 3]) for i in range(3)]
                _bone = nrm(sub(p3, p2))
                _kb = max(range(3), key=lambda i: abs(dot(_ax2[i], _bone)))
                _ks = min((i for i in range(3) if i != _kb), key=lambda i: abs(dot(_ax2[i], palm)))
                _others = [pos(segs[g][0]) for g in segs if g != "thumb"]
                _pc = [sum(p_[i] for p_ in _others) / len(_others) for i in range(3)] if _others \
                    else pos(hand)
                out = _ax2[_ks] if dot(_ax2[_ks], sub(p2, _pc)) >= 0 else [-x for x in _ax2[_ks]]
            elif straight:
                out = back                                   # 거의 곧음 — 손등 쪽
            out = nrm(out)
            if f != "thumb" and dot(out, back) < 0:
                out = [-x for x in out]                      # 손가락은 손등 쪽으로 고정
            dist = _m.sqrt(dot(sub(p1, pos(hand)), sub(p1, pos(hand))))
            pv_pos = [p2[i] + out[i] * dist for i in range(3)]
            pv = ControlCurveFactory.create(_shape_of(f"finger_pv_{side}", "diamond"),
                                            f"{f}_PV_{lr}_IK_CTRL", size=flen * 0.08,
                                            color=6 if side == "L" else 13)
            self._apply_color(pv, f"finger_pv_{side}", 6 if side == "L" else 13)
            pv_top = self._create_offset_hierarchy(pv, pv_pos, [0, 0, 0], 1)
            self._created_nodes.append(pv)
            # 폴벡터 Follow 널(IK 컨트롤과 같은 구조) — 따라붙을 뼈가
            # 없어서 폴벡터 자리에 matchTransform 후 프리즈. 제약 없음(blendMatrix 자리)
            pv_follow = cmds.group(empty=True, name=f"{f}_PV_{lr}_IK_offset_Follow")
            self._created_nodes.append(pv_follow)
            cmds.parent(pv_follow, ik_grp)
            cmds.matchTransform(pv_follow, pv_top, position=True, rotation=True)
            cmds.makeIdentity(pv_follow, apply=True, translate=True, rotate=True, scale=True)
            cmds.parent(pv_top, pv_follow)
            # follow 속성 — IK 컨트롤과 같은 이름·값({Finger}_follow, World:hand)
            if not cmds.attributeQuery(_fattr, node=pv, exists=True):
                cmds.addAttr(pv, longName=_fattr, attributeType="enum", enumName="World:hand:")
                cmds.setAttr(f"{pv}.{_fattr}", edit=True, keyable=True)
            # follow 셋업 — IK·PV 각각 world·hand 스왑 → Follow
            _follow_setup(ik_ctrl, follow, "", f, _fattr)
            _follow_setup(pv, pv_follow, "_PV", f, _fattr)
            # Hand_Scale → 컨트롤 스케일, 그다음 잠금(잠긴 채널엔 연결이 안 됨)
            if _hs:
                for _c in (ik_ctrl, pv):
                    for _x in "XYZ":
                        cmds.connectAttr(_hs, f"{_c}.scale{_x}", force=True)
            _lock(ik_ctrl, ("sx", "sy", "sz", "v"))
            _lock(pv, ("rx", "ry", "rz", "sx", "sy", "sz", "v"))
            self._created_nodes.append(cmds.poleVectorConstraint(pv, hdl)[0])
            # ── 섞기: Prt_loc에 IK 카피본 추가 ──
            if cmds.objExists(set_ctrl) and cmds.attributeQuery(f"{f}_IKFK", node=set_ctrl,
                                                                exists=True):
                rev = cmds.shadingNode("reverse", asUtility=True, name=f"{f}_{lr}_IKFK_reverse")
                self._created_nodes.append(rev)
                cmds.connectAttr(f"{set_ctrl}.{f}_IKFK", f"{rev}.inputX", force=True)
                for b, cb in zip(js, cbs):
                    prt = f"{b}_Prt_loc"
                    pc = (cmds.listRelatives(prt, type="parentConstraint") or [None])[0]
                    if not pc:
                        continue
                    cmds.parentConstraint(cb, prt, maintainOffset=True)
                    _fk_t = f"{b}_CopyBone_FK" if cmds.objExists(f"{b}_CopyBone_FK") else f"{b}_CTRL"
                    cmds.connectAttr(f"{rev}.outputX",
                                     f"{pc}.{self._pc_weight_alias(pc, _fk_t)}", force=True)
                    cmds.connectAttr(f"{set_ctrl}.{f}_IKFK",
                                     f"{pc}.{self._pc_weight_alias(pc, cb)}", force=True)
                    # 스케일 섞기 — color1 IK 카피본, color2 FK 카피본,
                    # blender = {손가락}_IKFK → scale_mul.input1(× Hand_Scale → 바인드)
                    _mul = f"hand_{lr}_{f}_{js.index(b) + 1:02d}_scale_mul"
                    if cmds.objExists(_mul):
                        bc = cmds.shadingNode(
                            "blendColors", asUtility=True,
                            name=f"Finger_{lr}_{f}_{js.index(b) + 1:02d}_scale_bc")
                        self._created_nodes.append(bc)
                        cmds.connectAttr(f"{cb}.scale", f"{bc}.color1", force=True)
                        cmds.connectAttr(f"{_fk_t}.scale", f"{bc}.color2", force=True)
                        cmds.connectAttr(f"{set_ctrl}.{f}_IKFK", f"{bc}.blender", force=True)
                        cmds.connectAttr(f"{bc}.output", f"{_mul}.input1", force=True)
            # ── 표시(손가락별 Auto·On·Off) ──
            if cmds.objExists(set_ctrl) and cmds.attributeQuery(
                    "Finger_IK_visibility", node=set_ctrl, exists=True):
                def _vis(mode_attr, auto_op, nm):
                    """mode Auto(0): IKFK 조건, On(1): 1, Off(2): 0."""
                    a_ = cmds.createNode("condition", name=f"{nm}_auto")
                    self._created_nodes.append(a_)
                    cmds.connectAttr(f"{set_ctrl}.{f}_IKFK", f"{a_}.firstTerm", force=True)
                    cmds.setAttr(f"{a_}.secondTerm", 0.0 if auto_op == 2 else 1.0)
                    cmds.setAttr(f"{a_}.operation", auto_op)    # 2: >, 4: <
                    cmds.setAttr(f"{a_}.colorIfTrueR", 1)
                    cmds.setAttr(f"{a_}.colorIfFalseR", 0)
                    on_ = cmds.createNode("condition", name=f"{nm}_onoff")
                    self._created_nodes.append(on_)
                    cmds.connectAttr(mode_attr, f"{on_}.firstTerm", force=True)
                    cmds.setAttr(f"{on_}.secondTerm", 1)
                    cmds.setAttr(f"{on_}.colorIfTrueR", 1)
                    cmds.setAttr(f"{on_}.colorIfFalseR", 0)
                    m_ = cmds.createNode("condition", name=nm)
                    self._created_nodes.append(m_)
                    cmds.connectAttr(mode_attr, f"{m_}.firstTerm", force=True)
                    cmds.setAttr(f"{m_}.secondTerm", 0)
                    cmds.connectAttr(f"{a_}.outColorR", f"{m_}.colorIfTrueR", force=True)
                    cmds.connectAttr(f"{on_}.outColorR", f"{m_}.colorIfFalseR", force=True)
                    return f"{m_}.outColorR"
                _ik_v = _vis(f"{set_ctrl}.Finger_IK_visibility", 2, f"{f}_{lr}_IK_vis")
                for _t in (follow, pv_follow):
                    cmds.connectAttr(_ik_v, f"{_t}.visibility", force=True)
                _fk_v = _vis(f"{set_ctrl}.Finger_FK_visibility", 4, f"{f}_{lr}_FK_vis")
                for b in js:
                    _fo = f"{b}_offset_local"
                    if cmds.objExists(_fo):
                        cmds.connectAttr(_fk_v, f"{_fo}.visibility", force=True)
            self._log(tr("Finger IK({p0}) {p1}: 카피본 01~03, 핸들 01 → 03, {p2}(03 관절), {p3}(거리 {p4:.2f}), Prt_loc 섞기 ← {p5}.{p6}_IKFK", p0=side, p1=f, p2=ik_ctrl, p3=pv, p4=dist, p5=set_ctrl, p6=f))

    def _build_finger_prt_chain(self, finger: str, lr: str, set_ctrl: str) -> None:
        """손가락 하나의 Prt_loc 체인.
          {뼈}_CopyBone_FK ← parentConstraint ← FK 컨트롤
          {뼈}_Prt_loc_local(바인드 위치·방향) ▸ {뼈}_Prt_loc ← parentConstraint ← FK 카피본
          그 앞 마디: 다음 Prt_loc을 조준하는 널(_make_prt_aim) → 바인드 point·orient
          마지막 마디(보통 03): Prt_loc 그대로 → 바인드 point·orient
          스케일: FK 컨트롤.scale → FK 카피본.scale → scale_mul × Hand_Scale
                  → 바인드 X·Y·Z. Prt_loc은 위치·방향만 맡는다(뼈 중심 스케일 전단).
        Finger IK는 Prt_loc에 IK 카피본을 두 번째 대상으로 더하고, 스케일은
        FK·IK 카피본을 blendColors로 섞어 scale_mul에 넣는다."""
        segs = [self._finger_base(finger, lr, s_) for s_ in range(1, self._finger_seg_count(finger, lr) + 1)]
        segs = [b for b in segs if cmds.objExists(b) and cmds.objExists(f"{b}_CTRL")]
        if not segs:
            return
        grp = f"Finger_{lr}_Prt_GRP"
        if not cmds.objExists(grp):
            grp = cmds.group(empty=True, name=grp)
            self._created_nodes.append(grp)
            if cmds.objExists("Arm_CopyBone_GRP"):
                cmds.parent(grp, "Arm_CopyBone_GRP")
            elif cmds.objExists("rig_GRP"):
                cmds.parent(grp, "rig_GRP")
                cmds.setAttr(f"{grp}.visibility", 0)
        # FK 카피본 — 자기 FK 컨트롤을 따라감
        fk_src = {b: f"{b}_CTRL" for b in segs}
        fgrp = f"Finger_{lr}_FK_CopyBone_GRP"
        if not cmds.objExists(fgrp):
            fgrp = cmds.group(empty=True, name=fgrp)
            self._created_nodes.append(fgrp)
            cmds.parent(fgrp, cmds.listRelatives(grp, parent=True, fullPath=True)[0]
                        if cmds.listRelatives(grp, parent=True) else grp)
        parent = fgrp
        for b in segs:
            cb = cmds.createNode("joint", name=f"{b}_CopyBone_FK", parent=parent)
            self._created_nodes.append(cb)
            cmds.matchTransform(cb, b, position=True, rotation=True)
            cmds.makeIdentity(cb, apply=True, translate=False, rotate=True, scale=False)
            self._created_nodes.append(
                cmds.parentConstraint(f"{b}_CTRL", cb, maintainOffset=True)[0])
            fk_src[b] = cb
            parent = cb
        prts = []
        for b in segs:
            loc = cmds.spaceLocator(name=f"{b}_Prt_loc")[0]
            self._created_nodes.append(loc)
            loc_local = cmds.group(empty=True, name=f"{b}_Prt_loc_local")
            self._created_nodes.append(loc_local)
            cmds.parent(loc_local, grp)
            cmds.matchTransform(loc_local, b, position=True, rotation=True)
            loc = cmds.parent(loc, loc_local, relative=True)[0]
            self._created_nodes.append(
                cmds.parentConstraint(fk_src[b], loc, maintainOffset=True)[0])
            prts.append(loc)
        _has_hs = cmds.objExists(set_ctrl) and cmds.attributeQuery(
            "Hand_Scale", node=set_ctrl, exists=True)
        for i, b in enumerate(segs):
            nxt = prts[i + 1] if i + 1 < len(prts) else None
            src = self._make_prt_aim(prts[i], nxt) if nxt else prts[i]
            self._created_nodes.append(cmds.pointConstraint(src, b, maintainOffset=True)[0])
            self._created_nodes.append(cmds.orientConstraint(src, b, maintainOffset=True)[0])
            # 스케일 — 뼈 중심 스케일 전단이라 Prt_loc 거리로 잡지 않는다.
            #   FK 컨트롤.scale → FK 카피본.scale → scale_mul.input1 × Hand_Scale → 바인드 X·Y·Z
            #   Finger IK를 켜면 _build_finger_ik가 FK·IK 카피본 스케일을 blendColors로
            #   섞어 scale_mul.input1에 다시 연결한다(Finger_{lr}_{손가락}_{마디}_scale_bc).
            mul = cmds.shadingNode("multiplyDivide", asUtility=True,
                                   name=f"hand_{lr}_{finger}_{i + 1:02d}_scale_mul")
            self._created_nodes.append(mul)
            _sc_src = fk_src[b]
            if _sc_src != f"{b}_CTRL":
                cmds.connectAttr(f"{b}_CTRL.scale", f"{_sc_src}.scale", force=True)
            cmds.connectAttr(f"{_sc_src}.scale", f"{mul}.input1", force=True)
            for ch in "XYZ":
                if _has_hs:
                    cmds.connectAttr(f"{set_ctrl}.Hand_Scale", f"{mul}.input2{ch}", force=True)
            cmds.connectAttr(f"{mul}.output", f"{b}.scale", force=True)
        self._log(tr("Finger Prt({p0}) {p1}: 마디 {p2}개 — Prt_loc·조준·구간 스케일", p0=lr.upper(), p1=finger, p2=len(segs)))

    def _build_finger_cup_ctrl(self, side: str, cup: str, nxt: str, parent: str,
                               set_ctrl: str, seg1_offset: str) -> str:
        """Cup Bone FK 컨트롤 하나 — 순수 FK(SDK 없음).
          {뼈}_offset_local ← parentConstraint ← parent(손 릴레이 또는 앞 Cup Bone 컨트롤)
          ▸ {뼈}_offset_01 ▸ {뼈}_CTRL → 바인드 point·orient, 스케일 = 컨트롤 × Hand_Scale
        손가락 FK 묶음(01 오프셋과 같은 부모)에 넣어 Finger 표시 속성으로 같이 켜고 끈다.
        만든 컨트롤 이름을 돌려준다(다음 Cup Bone·손가락 01·IK 뿌리의 부모)."""
        short = cup.split("|")[-1]
        p0 = cmds.xform(cup, q=True, ws=True, t=True)
        p1 = cmds.xform(nxt, q=True, ws=True, t=True) if cmds.objExists(nxt) else p0
        length = math.sqrt(sum((p1[i] - p0[i]) ** 2 for i in range(3))) or 1.0
        _sel = self._shape_selectors.get(f"finger_cup_{side}")
        _shape = (_sel.get_shape() if _sel is not None else None) or "square"
        from ...utils.rig_utils import ControlCurveFactory
        _fb = 6 if side.upper() == "L" else 13
        ctrl = ControlCurveFactory.create(_shape, f"{short}_CTRL", size=length * 0.35,
                                          color=_fb, axis="x")
        self._apply_color(ctrl, f"finger_cup_{side}", _fb)
        # 사용자 지정 셰이프면 월드 널(오프셋 회전 0) — 그린 커브가 그대로
        _rot = [0.0, 0.0, 0.0] if self._shape_is_custom(f"finger_cup_{side}") else \
            cmds.xform(cup, q=True, ws=True, ro=True)
        top = self._create_offset_hierarchy(ctrl, p0, _rot, 1)
        self._created_nodes.append(ctrl)
        _grp = (cmds.listRelatives(seg1_offset, parent=True, fullPath=True) or [None])[0]
        if _grp:
            cmds.parent(top, _grp)
        self._created_nodes.append(cmds.parentConstraint(parent, top, maintainOffset=True)[0])
        _hs = cmds.objExists(set_ctrl) and cmds.attributeQuery("Hand_Scale", node=set_ctrl,
                                                                exists=True)
        if _hs:
            for _x in "XYZ":
                cmds.connectAttr(f"{set_ctrl}.Hand_Scale", f"{top}.scale{_x}", force=True)
        self._created_nodes.append(cmds.pointConstraint(ctrl, cup, maintainOffset=True)[0])
        self._created_nodes.append(cmds.orientConstraint(ctrl, cup, maintainOffset=True)[0])
        mul = cmds.shadingNode("multiplyDivide", asUtility=True, name=f"{short}_scale_mul")
        self._created_nodes.append(mul)
        cmds.connectAttr(f"{ctrl}.scale", f"{mul}.input1", force=True)
        for _x in "XYZ":
            if _hs:
                cmds.connectAttr(f"{set_ctrl}.Hand_Scale", f"{mul}.input2{_x}", force=True)
        cmds.connectAttr(f"{mul}.output", f"{cup}.scale", force=True)
        # 잠금 — 손가락 FK와 같은 규칙(v, 스케일 잠금 설정이 켜져 있으면 스케일도)
        _chs = ["v"]
        if getattr(self, "_finger_scale_lock_enabled", True):
            _chs = ["sx", "sy", "sz", "v"]
        for _ch in _chs:
            cmds.setAttr(f"{ctrl}.{_ch}", lock=True, keyable=False, channelBox=False)
        self._log(tr("Cup Bone({p0}) {p1}: FK 컨트롤 {p2} ← {p3}", p0=side, p1=short, p2=ctrl, p3=parent.split('|')[-1]))
        return ctrl

    def _build_arm_fingers(self, side: str) -> None:
        """Finger 처리 — 5개 손가락(thumb/index/middle/ring/pinky)
        전부 동일 패턴으로 반복 처리:

        1) Arm_{lr}_hand_loc_forParent 릴레이 로케이터(hand_l에
           parentConstraint) — 각 손가락 01 offset_local이 hand_IK/
           FK_CTRL을 직접 참조하는 대신 이 로케이터 하나만 본다
           (이전 IKFK 토글 0/1 오가는 복잡한 방식에서 단순화됨).
        2) 02/03 offset_local ← 이전 세그먼트의 CTRL(체인).
        3) 각 세그먼트 CTRL → 실제 뼈 직결.
        4) Hand_Scale → 각 offset_local + Set_CTRL 자신에도 전파.
        5) 세그먼트별 scale_mul(CTRL.scale × Hand_Scale) → 실제 뼈.
        """
        lr = side.lower()
        set_ctrl = f"{self._get_limb_guide_prefix('arm', side)}_{lr}_Set_CTRL"
        if not cmds.objExists(set_ctrl):
            self._log(tr("Arm Finger: {p0}을 찾지 못해 건너뜀", p0=set_ctrl))
            return
        # hand 역할의 실제 뼈 이름 — 릴레이 로케이터가 추적할 대상.
        _root_name, _mid_name, end_name = self._get_limb_bone_names("arm", side)
        if not cmds.objExists(end_name):
            self._log(tr("Arm Finger: {p0}을 찾지 못해 건너뜀", p0=end_name))
            return

        _fingers = ["thumb", "index", "middle", "ring", "pinky"]

        # 1) 릴레이 로케이터 — hand(실제 뼈, IKFK 최종 블렌드 결과)
        # 하나만 추적, 5개 손가락 01 세그먼트가 전부 이걸 바라본다.
        _relay_loc = cmds.spaceLocator(name=f"Arm_{lr}_hand_loc_forParent")[0]
        self._created_nodes.append(_relay_loc)
        # hand_scale 처리 구간-2 — 이 로케이터도 Hand_Scale을 받아야
        # hand_l이 스케일될 때 손가락 릴레이 기준 자세가 같이 커지지
        # 않고 어긋난다.
        for _ax in ("X", "Y", "Z"):
            cmds.connectAttr(f"{set_ctrl}.Hand_Scale",
                             f"{_relay_loc}.scale{_ax}", force=True)
        if cmds.objExists("Arm_CopyBone_GRP"):
            cmds.parent(_relay_loc, "Arm_CopyBone_GRP")
        cmds.matchTransform(_relay_loc, end_name)
        _c = cmds.parentConstraint(end_name, _relay_loc, maintainOffset=True)[0]
        self._created_nodes.append(_c)

        # Cup Bone — 분석기가 손가락 컴포넌트의 sub_joints로 넘긴
        # hand ~ 손가락 01 사이 뼈들. 순수 FK, 손가락 FK·IK의 부모.
        _cups_of = {}
        for _cc in getattr(self, "_all_components", None) or []:
            if _cc.comp_type == "finger" and _cc.side.upper() == side.upper():
                _sj = [j for j in (getattr(_cc, "sub_joints", None) or []) if cmds.objExists(j)]
                if _sj:
                    _cups_of[_cc.name.replace("finger_", "")] = _sj
        if not hasattr(self, "_finger_cup_parent"):
            self._finger_cup_parent = {}
        for _finger in _fingers:
            _seg1_offset_local = f"{self._finger_base(_finger, lr, 1)}_offset_local"
            if not cmds.objExists(_seg1_offset_local):
                self._log(tr("Arm Finger: {p0}을 찾지 못해 {p1} 건너뜀", p0=_seg1_offset_local, p1=_finger))
                continue
            _fparent = _relay_loc
            _cjs = _cups_of.get(_finger, [])
            for _ci, _cj in enumerate(_cjs):
                _nxt = _cjs[_ci + 1] if _ci + 1 < len(_cjs) else self._finger_base(_finger, lr, 1)
                _fparent = self._build_finger_cup_ctrl(side, _cj, _nxt, _fparent,
                                                       set_ctrl, _seg1_offset_local)
            self._finger_cup_parent[(side.upper(), _finger)] = (
                _fparent if _fparent != _relay_loc else None)
            _c = cmds.parentConstraint(_fparent, _seg1_offset_local,
                                       maintainOffset=True)[0]
            self._created_nodes.append(_c)

            # 2) 02~ offset_local ← 이전 세그먼트 CTRL(체인).
            _nseg = self._finger_seg_count(_finger, lr)
            for _seg, _prev_seg in [(_i, _i - 1) for _i in range(2, _nseg + 1)]:
                _cur_offset_local = f"{self._finger_base(_finger, lr, _seg)}_offset_local"
                _prev_ctrl = f"{self._finger_base(_finger, lr, _prev_seg)}_CTRL"
                if cmds.objExists(_cur_offset_local) and cmds.objExists(_prev_ctrl):
                    _c = cmds.parentConstraint(_prev_ctrl, _cur_offset_local,
                                               maintainOffset=True)[0]
                    self._created_nodes.append(_c)

            # 3) 각 세그먼트 CTRL → 실제 뼈 직결.
            # 단일 소스(FK/IK 블렌드 없음)라 shear 유발 메커니즘과
            # 직접 관련은 없지만, root/mid/end/ball/toe와 동일하게
            # 안전하게 point+orient로 나눈다.

            # 4) Hand_Scale → 각 offset_local.
            for _seg in range(1, _nseg + 1):
                _seg_offset_local = f"{self._finger_base(_finger, lr, _seg)}_offset_local"
                if cmds.objExists(_seg_offset_local):
                    cmds.connectAttr(f"{set_ctrl}.Hand_Scale",
                                     f"{_seg_offset_local}.scaleX", force=True)
                    cmds.connectAttr(f"{set_ctrl}.Hand_Scale",
                                     f"{_seg_offset_local}.scaleY", force=True)
                    cmds.connectAttr(f"{set_ctrl}.Hand_Scale",
                                     f"{_seg_offset_local}.scaleZ", force=True)

            # 5) Prt_loc·조준 → 바인드, 스케일은 FK·IK 카피본 블렌드 × Hand_Scale
            self._build_finger_prt_chain(_finger, lr, set_ctrl)

        # Hand_Scale → Set_CTRL 자신의 scale에도 전파.
        cmds.connectAttr(f"{set_ctrl}.Hand_Scale", f"{set_ctrl}.scaleX", force=True)
        cmds.connectAttr(f"{set_ctrl}.Hand_Scale", f"{set_ctrl}.scaleY", force=True)
        cmds.connectAttr(f"{set_ctrl}.Hand_Scale", f"{set_ctrl}.scaleZ", force=True)

        self._log(tr("빌드: Arm Finger 처리 ({p0})", p0=side))
        if not (getattr(self, "_finger_anim_enabled", None) or {}).get(side, True):
            self._log(tr("Finger Anim CTRL({p0}): 생성 꺼짐 — 건너뜀", p0=side))
        else:
            try:
                self._build_finger_anim_ctrl(side, set_ctrl, end_name, _relay_loc)
            except Exception as _fae:  # noqa: BLE001
                import traceback
                self._log(tr("Finger Anim CTRL({p0}) 빌드 실패: {p1}", p0=side, p1=_fae), level="경고")
                self._log(traceback.format_exc())
        _fik = (getattr(self, "_finger_ik_enabled", None) or {}).get(side, self._FINGER_IK_BUILD)
        if _fik:
            try:
                self._build_finger_ik(side, set_ctrl, end_name, _relay_loc)
            except Exception as _fie:  # noqa: BLE001
                import traceback
                self._log(tr("Finger IK({p0}) 빌드 실패: {p1}", p0=side, p1=_fie), level="경고")
                self._log(traceback.format_exc())

    def _build_leg_toe_fingers(self, side: str) -> None:
        """toe가 아닌 toe_thumb~toe_pinky(개별 발가락)가 존재할 시
        수행하는 구간. 발가락 이름을 임의로 가정("index"/"middle"
        등)하지 않고, _build_fk_chain이 실제 스켈레톤에서 감지해
        self._leg_toe_finger_bones에 저장해둔 진짜 뼈 이름을 그대로
        쓴다. 몇 개가 있든, 이름이 뭐든 동일한 패턴으로 처리된다."""
        lr = side.lower()
        set_ctrl = f"{self._get_limb_guide_prefix('leg', side)}_{lr}_Set_CTRL"
        toe_ctrl = f"toe_{lr}_CTRL"
        if not cmds.objExists(set_ctrl) or not cmds.objExists(toe_ctrl):
            self._log(tr("Leg Toe Fingers: {p0}/{p1}을 찾지 못해 건너뜀", p0=set_ctrl, p1=toe_ctrl))
            return

        _bones = self._leg_toe_finger_bones.get(side, [])
        if not _bones:
            self._log(
                tr("Leg Toe Fingers: 감지된 개별 발가락 뼈가 없어 건너뜀 ({p0})", p0=side)
            )
            return

        _found_any = False
        for f_bone in _bones:
            f_ctrl = f"{f_bone}_CTRL"
            f_offset = f"{f_bone}_offset_local"
            if not (cmds.objExists(f_ctrl) and cmds.objExists(f_offset)
                    and cmds.objExists(f_bone)):
                self._log(
                    tr("Leg Toe Fingers: {p0} 관련 노드({p1}/{p2})를 찾지 못해 이 발가락은 건너뜀", p0=f_bone, p1=f_ctrl, p2=f_offset)
                )
                continue
            _found_any = True

            # toe_CTRL --> {발가락}_offset_local
            _c = cmds.parentConstraint(toe_ctrl, f_offset, maintainOffset=True)[0]
            self._created_nodes.append(_c)
            # {발가락}_CTRL --> {발가락}(뼈) — 단일 소스지만
            # root/mid/end/ball/toe/손가락과 동일하게 안전하게
            # point+orient로 나눈다.
            _c = cmds.pointConstraint(f_ctrl, f_bone, maintainOffset=True)[0]
            self._created_nodes.append(_c)
            _c = cmds.orientConstraint(f_ctrl, f_bone, maintainOffset=True)[0]
            self._created_nodes.append(_c)

            scale_mul = cmds.shadingNode(
                "multiplyDivide", asUtility=True,
                name=f"foot_{f_bone}_scale_mul")
            self._created_nodes.append(scale_mul)

            cmds.connectAttr(f"{f_ctrl}.scale", f"{scale_mul}.input1", force=True)
            for axis in ("X", "Y", "Z"):
                cmds.connectAttr(f"{set_ctrl}.Foot_Scale",
                                 f"{scale_mul}.input2{axis}", force=True)
            for axis in ("X", "Y", "Z"):
                cmds.connectAttr(f"{set_ctrl}.Foot_Scale",
                                 f"{f_offset}.scale{axis}", force=True)
            cmds.connectAttr(f"{scale_mul}.output", f"{f_bone}.scale", force=True)

        if _found_any:
            self._log(tr("빌드: Leg Toe Fingers ({p0}) — {p1}", p0=side, p1=_bones))
        else:
            self._log(tr("Leg Toe Fingers: 발가락 관련 노드를 찾지 못해 전부 건너뜀 ({p0})", p0=side))
