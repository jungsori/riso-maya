# -*- coding: utf-8 -*-
"""core/restore.py — 리타겟 초기화(B방식: 첫 리타겟 직전 상태로).

· 첫 리타겟(매핑 확인 포함) 직전에 리그 상태를 장면 안 숨은 노드(network)에 저장한다.
  저장본이 이미 있으면 새로 찍지 않는다 → 여러 번 리타겟해도 초기화는 첫 리타겟 직전으로.
· 장면에 들어 있으므로 저장하고 다시 열어도 되돌릴 수 있다(실행 취소와 다른 점).
· 저장 내용: {ns}*_CTRL의 키 가능한 채널·사용자 속성(IKFK·Stretch 등)의 값, 기존 키 곡선 복사본,
  잠금·키 가능·채널 박스 상태('잠긴 회전 축 풀기'로 연 축), 장면 FPS·프레임 범위·현재 프레임,
  그때 이미 있던 리타겟 소스(그 뒤 '소스 남기기'로 남은 것만 지운다).
· 노드는 루트 네임스페이스에 둔다(레퍼런스 리그에도 쓸 수 있게). 어느 리그 것인지는 riso_rt_ns 속성으로.
"""

import json

import maya.cmds as cmds

NODE_PREFIX = "RISO_RT_RESTORE"
MARK = "riso_rt_restore"            # 표식 속성(값 = 형식 번호)
NS_ATTR = "riso_rt_ns"
DATA_ATTR = "riso_rt_data"
CURVES_ATTR = "riso_rt_curves"      # 키 곡선 복사본(message) — 쓰지 않는 노드 정리에도 지워지지 않게 잡아 둔다
FORMAT = 1

SRC_NS = "RISO_SRC"                 # retarget.py와 같은 값(순환 import를 피해 따로 둔다)
SRC_GRP = "RISO_RT_SRC_GRP"


# ── 순수 도우미(시험용) ────────────────────────────────────────────
def node_name(ns):
    """네임스페이스별 저장 노드 이름. 'char:' → RISO_RT_RESTORE_char, '' → RISO_RT_RESTORE."""
    key = (ns or "").strip(":").replace(":", "_")
    return NODE_PREFIX + ("_" + key if key else "")


def entry_kind(e):
    """저장 항목 종류: 'curve'(키 곡선 복사본) / 'value'(값)."""
    return "curve" if "c" in e else "value"


# ── 찾기 ────────────────────────────────────────────────────────────
def find(ns=""):
    """이 네임스페이스 리그의 저장 노드. 없으면 None."""
    for n in cmds.ls(type="network") or []:
        try:
            if cmds.attributeQuery(MARK, node=n, exists=True) and \
                    (cmds.getAttr(n + "." + NS_ATTR) or "") == (ns or ""):
                return n
        except Exception:  # noqa: BLE001
            pass
    return None


def has(ns=""):
    return find(ns) is not None


def _scalar(plug):
    try:
        v = cmds.getAttr(plug)
    except Exception:  # noqa: BLE001
        return None
    if isinstance(v, bool):
        return float(v)
    if isinstance(v, (int, float)):
        return float(v)
    return None


def _anim_curve(plug):
    ins = cmds.listConnections(plug, s=True, d=False) or []
    curves = [i for i in ins if cmds.nodeType(i).startswith("animCurve")]
    return curves[0] if curves and len(curves) == len(ins) else (None if not ins else False)


def _ctrl_plugs(ns):
    """{ns}*_CTRL의 키 가능한 채널 + 이동·회전 + 사용자 속성(숫자만)."""
    out = []
    for c in cmds.ls(ns + "*_CTRL", type="transform", long=False) or []:
        attrs = list(cmds.listAttr(c, keyable=True) or [])
        for a in ("translateX", "translateY", "translateZ", "rotateX", "rotateY", "rotateZ"):
            if a not in attrs:
                attrs.append(a)
        for a in cmds.listAttr(c, userDefined=True) or []:
            if a not in attrs:
                attrs.append(a)
        for a in attrs:
            if "." in a or "[" in a:
                continue
            p = c + "." + a
            if cmds.objExists(p):
                out.append(p)
    return out


# ── 저장 ────────────────────────────────────────────────────────────
def capture(ns="", t1=None):
    """저장본이 없으면 지금 상태를 저장하고 True. 이미 있으면 아무것도 하지 않고 False."""
    if has(ns):
        return False
    node = cmds.createNode("network", name=node_name(ns), skipSelect=True)
    cmds.addAttr(node, longName=MARK, attributeType="long", defaultValue=FORMAT)
    cmds.addAttr(node, longName=NS_ATTR, dataType="string")
    cmds.addAttr(node, longName=DATA_ATTR, dataType="string")
    cmds.addAttr(node, longName=CURVES_ATTR, attributeType="message", multi=True)
    cmds.setAttr(node + "." + NS_ATTR, ns or "", type="string")
    entries, n_curve = [], 0
    for p in _ctrl_plugs(ns):
        try:
            st = [bool(cmds.getAttr(p, lock=True)), bool(cmds.getAttr(p, keyable=True)),
                  bool(cmds.getAttr(p, channelBox=True))]
        except Exception:  # noqa: BLE001
            continue
        crv = _anim_curve(p)
        if crv is False:            # 컨스트레인트·드라이버 등 다른 노드가 구동 — 리타겟이 건드리지 않음
            continue
        e = {"p": p, "s": st}
        if crv:
            dup = cmds.duplicate(crv, name=NODE_PREFIX + "_crv#")[0]
            cmds.connectAttr(dup + ".message", "{}.{}[{}]".format(node, CURVES_ATTR, n_curve), force=True)
            e["c"] = n_curve
            e["n"] = crv                        # 되돌릴 때 원래 곡선 이름으로
            n_curve += 1
        else:
            v = _scalar(p)
            if v is None:
                continue
            e["v"] = v
        entries.append(e)
    data = {
        "format": FORMAT,
        "fps": cmds.currentUnit(q=True, time=True),
        "range": [cmds.playbackOptions(q=True, minTime=True), cmds.playbackOptions(q=True, maxTime=True),
                  cmds.playbackOptions(q=True, animationStartTime=True),
                  cmds.playbackOptions(q=True, animationEndTime=True)],
        "time": cmds.currentTime(q=True),
        "src_grps": cmds.ls(SRC_GRP + "*", type="transform") or [],
        "src_ns": bool(cmds.namespace(exists=SRC_NS)),
        "tier1": t1 or "",
        "entries": entries,
    }
    cmds.setAttr(node + "." + DATA_ATTR, json.dumps(data), type="string")
    return True


def summary(ns=""):
    """UI 확인 창용: (채널 수, 키 곡선 수). 저장본이 없으면 None."""
    node = find(ns)
    if not node:
        return None
    try:
        d = json.loads(cmds.getAttr(node + "." + DATA_ATTR) or "{}")
    except Exception:  # noqa: BLE001
        return None
    es = d.get("entries") or []
    return len(es), sum(1 for e in es if "c" in e)


# ── 되돌리기 ────────────────────────────────────────────────────────
def _copy_of(node, i):
    ins = cmds.listConnections("{}.{}[{}]".format(node, CURVES_ATTR, i), s=True, d=False) or []
    return ins[0] if ins else None


def restore(ns="", log=None):
    """저장본으로 되돌리고 저장본을 지운다. → (되돌린 채널 수, 건너뛴 채널 수). 저장본이 없으면 None."""
    log = log or (lambda m, lv="정보": None)
    node = find(ns)
    if not node:
        return None
    d = json.loads(cmds.getAttr(node + "." + DATA_ATTR) or "{}")
    done, skipped, used = 0, 0, set()
    cmds.undoInfo(openChunk=True, chunkName="RISO_Retarget_Restore")
    try:
        for e in d.get("entries") or []:
            p = e["p"]
            if not cmds.objExists(p):
                skipped += 1
                continue
            try:
                cmds.setAttr(p, lock=False)
                ins = cmds.listConnections(p, s=True, d=False) or []
                cur = [i for i in ins if cmds.nodeType(i).startswith("animCurve")]
                if len(cur) != len(ins):
                    skipped += 1        # 그 뒤 다른 노드가 구동하게 됨 — 건드리지 않는다
                else:
                    if cur:
                        cmds.delete(cur)
                    if "c" in e:
                        cp = _copy_of(node, e["c"])
                        if cp:
                            cmds.connectAttr(cp + ".output", p, force=True)
                            if e.get("n") and not cmds.objExists(e["n"]):
                                cp = cmds.rename(cp, e["n"])
                            used.add(cp)
                    else:
                        cmds.setAttr(p, e["v"])
                    done += 1
                lk, kb, cb = e["s"]
                cmds.setAttr(p, keyable=kb)
                if not kb:
                    cmds.setAttr(p, channelBox=cb)
                cmds.setAttr(p, lock=lk)
            except Exception as ex:  # noqa: BLE001
                skipped += 1
                log("{} ({})".format(p, ex), "진단")
        # '소스 남기기'로 남은 리타겟 소스 — 저장할 때 없던 것만
        keep = set(d.get("src_grps") or [])
        extra = [g for g in (cmds.ls(SRC_GRP + "*", type="transform") or []) if g not in keep]
        if extra:
            cmds.delete(extra)
        if not d.get("src_ns"):
            try:
                if cmds.namespace(exists=SRC_NS):
                    cmds.namespace(removeNamespace=SRC_NS, deleteNamespaceContent=True)
            except Exception:  # noqa: BLE001
                pass
        # FPS(키는 같은 초에 남는다 — 저장한 곡선도 함께 바뀌었으므로 원래 프레임으로 돌아옴) · 범위 · 현재 프레임
        if d.get("fps") and cmds.currentUnit(q=True, time=True) != d["fps"]:
            cmds.currentUnit(time=d["fps"])
        r = d.get("range")
        if r:
            cmds.playbackOptions(minTime=r[0], maxTime=r[1], animationStartTime=r[2], animationEndTime=r[3])
        if d.get("time") is not None:
            cmds.currentTime(d["time"], edit=True)
        # 쓰지 않은 복사본과 저장 노드 정리
        n = len(d.get("entries") or [])
        left = [c for c in (_copy_of(node, i) for i in range(n)) if c and c not in used]
        cmds.delete(node)
        left = [c for c in left if cmds.objExists(c)]
        if left:
            cmds.delete(left)
    finally:
        cmds.undoInfo(closeChunk=True)
    return done, skipped
