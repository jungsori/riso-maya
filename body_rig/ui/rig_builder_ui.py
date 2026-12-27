"""
ui/rig_builder_ui.py  v7  —  Skeleton / Ctrl_Build(토글 섹션) 구조
"""
from __future__ import annotations
from functools import partial
import json
import re
from typing import List, Optional, Dict

import maya.cmds as cmds
from maya.app.general.mayaMixin import MayaQWidgetDockableMixin
# Maya 2025+는 PySide6, 2022~2024는 PySide2 — 한 코드로 둘 다 지원한다.
from ...common.qt import QtWidgets, QtCore, QtGui   # riso_rig/common/qt.py

from ..core.skeleton_analyzer import (
    SkeletonAnalyzer, DetectedComponent, HierarchyCheckResult,
    _FOOT_PAT, _HAND_PAT, _EYE_PAT,
)
from ..core.ctrl_builder import (CtrlBuilder, addbone_group_key, addbone_merge_candidates,
                                 joint_has_skin_weights, addbone_sub_key, ADDBONE_SOLO_SET,
                                 addbone_spatial_class, addbone_effective_joints, addbone_has_effect,
                                 clear_skin_weight_cache)
from ..core import rig_normalizers as _rign
from ..utils import i18n
from ..utils.i18n import tr


_LBL_REG = []          # (라벨, 기준폭) — 같은 기준폭끼리 폭을 맞추려고 기억해둔다


def _lbl_fit(lbl, base: int) -> int:
    """기준폭과 실제 글자 폭 중 큰 값."""
    w = int(base)
    try:
        w = max(w, lbl.fontMetrics().horizontalAdvance(lbl.text()) + 12)
    except Exception:  # noqa: BLE001
        pass
    return w


def _lbl_w(lbl, base: int) -> None:
    """라벨 폭 — max(기준폭, 글자 폭). 번역이 길어도 잘리지 않는다.
    등록해 두었다가 _lbl_align_all()이 같은 기준폭 라벨들을 가장 긴 폭으로 맞춘다
    (한 줄만 길어져도 그 열 전체가 같이 맞아 입력칸 시작 위치가 어긋나지 않게)."""
    lbl.setFixedWidth(_lbl_fit(lbl, base))
    _LBL_REG.append((lbl, int(base)))


def _lbl_align_all() -> None:
    """등록된 라벨을 기준폭별로 묶어 그 묶음의 가장 긴 폭으로 통일한다.
    이미 지워진 라벨은 목록에서 뺀다."""
    try:
        try:
            import shiboken6 as _shb      # Maya 2025+ (PySide6)
        except ImportError:
            import shiboken2 as _shb      # Maya 2022~2024 (PySide2)
        alive = lambda o: _shb.isValid(o)
    except Exception:  # noqa: BLE001
        alive = lambda o: True
    live = []
    for lbl, base in _LBL_REG:
        try:
            if alive(lbl):
                live.append((lbl, base))
        except Exception:  # noqa: BLE001
            pass
    _LBL_REG[:] = live
    widest = {}
    for lbl, base in live:
        try:
            widest[base] = max(widest.get(base, base), _lbl_fit(lbl, base))
        except Exception:  # noqa: BLE001
            pass
    for lbl, base in live:
        try:
            lbl.setFixedWidth(widest.get(base, base))
        except Exception:  # noqa: BLE001
            pass


# ── 공용 네이밍 헬퍼 — Skeleton Build 카테고리의 절차적 생성 도구들
# (Skeleton Importer, 이후 추가될 Skeleton Builder/Bone Builder)이
# 전부 공유한다. 원본 MEL(각 도구마다 formatBaseName이 복붙되어
# 있었음)을 하나로 합친 것 — 단어 분리 규칙은 세 도구가 다루는
# 전체 이름(UpperArm/LowerArm/ForeArm/UpperLeg/LowerLeg/Toe 계열
# 발가락 이름까지)을 전부 포괄하도록 넉넉하게 잡아뒀다(나중에 Skeleton Builder/Bone Builder를 추가할 때
# 이 규칙을 그대로 재사용).
# Skeleton Build 도구들의 카운트 스핀박스(Spine/Neck/Finger/Toe
# Segments 등) 공용 폭 — 두 자릿수까지 잘리지 않고 넉넉하게 보이는
# 크기. 여러 도구가 재사용할 수 있게 모듈
# 레벨 상수로 뺐다.
_SKEL_SPINBOX_WIDTH = 60
# Grid 레이아웃에서 쓰는 라벨 고정폭 — 이것도 안 고정하면 라벨
# 컬럼 자체가 늘어나면서 spinbox가 멀리 밀려나는 여백 문제가
# 생긴다.
_SKEL_LABEL_WIDTH = 90
# Bone Builder 체인별 Joint Orient/Secondary 라벨 폭 — 둘 다 같은
# 폭으로 고정해서 드롭박스가 같은 2열에서 시작하게 한다.
_SKEL3_ORIENT_LABEL_WIDTH = 75

_SKEL_NAME_SPLIT_RULES = {
    "UpperArm": ["Upper", "Arm"],
    "LowerArm": ["Lower", "Arm"],
    "ForeArm": ["Fore", "Arm"],
    "UpperLeg": ["Upper", "Leg"],
    "LowerLeg": ["Lower", "Leg"],
    "ToeThumb": ["Toe", "Thumb"],
    "ToeIndex": ["Toe", "Index"],
    "ToeMiddle": ["Toe", "Middle"],
    "ToeRing": ["Toe", "Ring"],
    "ToePinky": ["Toe", "Pinky"],
}


def format_skeleton_base_name(base_raw: str, case_type: str) -> str:
    """이름 규칙(PascalCase/camelCase/Snake_Case/snake_case_lower)에
    맞춰 조인트 베이스 이름을 포맷한다. "COG"는 어느 규칙에서도
    항상 대문자("COG"/"cog")로 유지된다 — 원본 MEL의 특례를 그대로
    승계."""
    parts = base_raw.split("_")
    words = []
    for p in parts:
        words.extend(_SKEL_NAME_SPLIT_RULES.get(p, [p]))

    if case_type == "PascalCase":
        return "".join(
            "COG" if w == "COG" else w[:1].upper() + w[1:].lower()
            for w in words
        )
    elif case_type == "camelCase":
        res = ""
        for i, w in enumerate(words):
            if i == 0:
                res += "cog" if w == "COG" else w.lower()
            else:
                res += "COG" if w == "COG" else w[:1].upper() + w[1:].lower()
        return res
    elif case_type == "Snake_Case":
        parts_out = [
            "COG" if w == "COG" else w[:1].upper() + w[1:].lower()
            for w in words
        ]
        return "_".join(parts_out)
    elif case_type == "snake_case_lower":
        parts_out = ["cog" if w == "COG" else w.lower() for w in words]
        return "_".join(parts_out)
    else:
        return base_raw

# skeleton_analyzer.py에는 'ball' 본을 찾는 패턴이 없으므로(거기서는
# leg chain 전체를 한 번에 묶어서 별도로 ball을 구분할 필요가 없었음)
# Guide Build에서 ball 본 위치를 찾기 위해 여기서 직접 정의한다.
_BALL_PAT = re.compile(r"(?i)^ball$")
# ball 본이 없는 구조(thigh-calf-foot-toe)에서 heel/toe/bank 가이드의
# 참조 본을 toe로 폴백하기 위한 패턴 — _BALL_PAT와 동일한 이유로 여기
# 직접 정의한다.
_TOE_PAT = re.compile(r"(?i)^toe$")

# Rigging Utilities의 각 도구가 기반으로 한 원본 스크립트 — "원본
# 스크립트 보기" 뷰어에 그대로 표시된다.
_ROTATE_TO_ORIENT_ORIGINAL_SCRIPT = """\
// 선택한 조인트의 Rotate 값을 Joint Orient로 전송하고 Rotate를 0으로 초기화
string $sel[] = `ls -sl`;
for ($each in $sel) {
    makeIdentity -apply true -t 0 -r 1 -s 0 -n 0 -pn 1 $each;
}"""

_LRA_TOGGLE_ORIGINAL_SCRIPT = """\
// 선택한 조인트들의 LRA 표시 토글
string $sel[] = `ls -sl`;
for ($each in $sel) {
    int $state = `getAttr ($each + ".displayLocalAxis")`;
    setAttr ($each + ".displayLocalAxis") (!$state);
}"""

_JOINT_FILTER_ORIGINAL_SCRIPT = """\
// 1. 탐색할 최상위 그룹이나 오브젝트를 먼저 선택합니다.
string $sel[] = `ls -sl`;

if (size($sel) > 0) {
    // 2. 선택된 노드와 그 하위 계층(-dag)에서 조인트(-type "joint")만 필터링합니다.
    string $jointsOnly[] = `ls -dag -type "joint" $sel`;

    if (size($jointsOnly) > 0) {
        // 3. 필터링된 조인트들만 새롭게 선택합니다.
        select -r $jointsOnly;
        print("\\n성공: 계층 구조 내에서 " + size($jointsOnly) + "개의 조인트만 선택되었습니다!\\n");
    } else {
        warning "선택한 계층 구조 아래에 조인트가 없습니다.";
    }
} else {
    warning "먼저 탐색을 시작할 최상위 부모를 선택해주세요!";
}"""

_BLENDSHAPE_SUFFIX_ORIGINAL_SCRIPT = """\
// 1. 선택한 오브젝트 가져오기
string $sel[] = `ls -sl`;
if (size($sel) == 0) {
    warning "블렌드 쉐이프 노드나 해당 메쉬를 선택해주세요.";
} else {
    string $bsNode = "";
    string $nodeType = `nodeType $sel[0]`;

    // 2. 블렌드 쉐이프 노드 찾기
    if ($nodeType == "blendShape") {
        $bsNode = $sel[0];
    } else {
        // 복잡한 플래그 없이 전체 히스토리에서 blendShape 노드만 안전하게 검색
        string $history[] = `listHistory $sel[0]`;
        for ($node in $history) {
            if (`nodeType $node` == "blendShape") {
                $bsNode = $node;
                break;
            }
        }
    }

    // 3. 이름 변경 작업 수행
    if ($bsNode != "") {
        string $aliases[] = `aliasAttr -q $bsNode`;
        int $count = 0;

        // aliasAttr는 배열을 [별명, 실제속성, 별명, 실제속성...] 형태로 반환함
        for ($i = 0; $i < size($aliases); $i += 2) {
            string $targetName = $aliases[$i];
            string $actualAttr = $aliases[$i+1];

            // 이름 끝이 "Shape"로 끝나는지 확인
            if (endsWith($targetName, "Shape")) {
                // 뒤의 5글자("Shape")를 잘라낸 새 이름 생성
                string $newName = substring($targetName, 1, size($targetName) - 5);

                // 새로운 이름으로 Alias 덮어쓰기
                aliasAttr $newName ($bsNode + "." + $actualAttr);
                $count++;
            }
        }
        print ("\\n성공: 총 " + $count + "개의 타겟 이름에서 'Shape'를 제거했습니다.\\n");
    } else {
        warning "선택한 오브젝트에서 블렌드 쉐이프 노드를 찾을 수 없습니다.";
    }
}"""

_BLENDSHAPE_CONNECTION_TRANSFER_ORIGINAL_SCRIPT = """\
// ==========================================
// USER SETTINGS (여기만 수정)
// ==========================================
// 1 = 기존 연결을 끊습니다
// 0 = 기존 연결을 유지합니다
int $disconnectOld = 1;

// 1. 노드 에디터 또는 아웃라이너에서 원본 노드와 타겟 노드를 순서대로 선택합니다.
//    (예: CatHead_BS 선택 -> CatH_BS 선택)
string $sel[] = `ls -sl`;

if (size($sel) != 2) {
    warning "원본 블렌드 쉐이프 노드와 타겟 블렌드 쉐이프 노드, 딱 두 개를 순서대로 선택해주세요!\\n";
} else {
    string $sourceNode = $sel[0]; // 원본 블렌드 쉐이프 (CatHead_BS)
    string $targetNode = $sel[1]; // 새로 연결할 블렌드 쉐이프 (CatH_BS)

    // 2. 원본 노드의 weight 하위에 있는 모든 타겟 이름들을 리스트로 가져옵니다.
    string $targets[] = `listAttr -m ($sourceNode + ".weight")`;

    int $count = 0;

    if ($disconnectOld == 1) {
        print("\\n========== 블렌드 쉐이프 커넥션 [이동(기존 연결 해제)] 시작 ==========\\n");
    } else {
        print("\\n========== 블렌드 쉐이프 커넥션 [복사(기존 연결 유지)] 시작 ==========\\n");
    }

    // 3. 각 타겟을 순회하며 연결을 확인하고 다시 이어줍니다.
    for ($target in $targets) {

        // 원본 노드의 해당 타겟 속성
        string $sourceAttr = $sourceNode + "." + $target;

        // 들어오는(Incoming) 연결 플러그 찾기
        string $conn[] = `listConnections -s 1 -d 0 -plugs 1 $sourceAttr`;

        // 컨트롤러가 연결되어 있다면
        if (size($conn) > 0) {

            // 타겟 노드의 동일한 타겟 속성
            string $targetAttr = $targetNode + "." + $target;

            // 1단계: 새 노드에 강제 연결 (-f 옵션)
            string $cmd = "connectAttr -f " + $conn[0] + " " + $targetAttr;
            int $isError = catchQuiet(eval($cmd));

            // 연결에 성공했다면
            if ($isError == 0) {
                 print("[성공] " + $conn[0] + "  --->  " + $targetAttr + "\\n");

                 // 2단계: 변수 설정에 따라 기존 원본 노드의 연결 해제 여부 결정
                 if ($disconnectOld == 1) {
                     if (!catchQuiet(`disconnectAttr $conn[0] $sourceAttr`)) {
                         print("   \u2514\u2500  [연결 끊기 완료] " + $sourceAttr + " 해제됨\\n");
                     }
                 }

                 $count++;
            } else {
                 print("[실패] " + $targetAttr + " 속성을 찾을 수 없거나 연결할 수 없습니다.\\n");
            }
        }
    }

    print("===============================================================\\n");
    print("총 " + $count + "개의 커넥션 처리가 완료되었습니다!\\n");
}"""

_CHAIN_PARENT_ORIGINAL_SCRIPT = """\
string $sel[] = `ls -sl`;
int $num = size($sel);

// 루프를 돌며 현재 조인트를 바로 이전 조인트의 자식으로 넣습니다.
for ($i = 1; $i < $num; $i++) {
    parent $sel[$i] $sel[$i-1];
    print ("Parenting: " + $sel[$i] + " to " + $sel[$i-1] + "\\n");
}"""

_FLATTEN_PARENT_ORIGINAL_SCRIPT = """\
// 1. 아웃라이너에서 묶여있는 로케이터들을 모두 선택한 상태로 실행합니다.
string $sel[] = `ls -sl`;

if (size($sel) > 0) {
    // 2. 가장 첫 번째로 선택된 로케이터의 부모(CTRL)를 타겟으로 지정합니다.
    string $parent[] = `listRelatives -parent $sel[0]`;

    if (size($parent) > 0) {
        string $targetParent = $parent[0];

        // 3. 선택된 모든 로케이터를 순회하며 CTRL의 직속 자식으로 재배치(Reparent)합니다.
        for ($i = 0; $i < size($sel); $i++) {
            // 현재 오브젝트의 부모를 다시 확인하여, 타겟과 다를 때만 parent 실행 (에러 방지용)
            string $currentParent[] = `listRelatives -parent $sel[$i]`;

            if ($currentParent[0] != $targetParent) {
                // parent 명령어: 대상 오브젝트를 타겟 부모 아래로 넣습니다.
                parent $sel[$i] $targetParent;
            }
        }
        print ("\\n성공: 모든 로케이터가 [" + $targetParent + "] 아래의 형제 관계로 치환되었습니다!\\n");
    } else {
        warning "선택한 첫 번째 로케이터에 부모(CTRL)가 존재하지 않습니다.";
    }
} else {
    warning "평탄화할 로케이터들을 먼저 선택해주세요.";
}"""

_INVERSE_SCALE_REPAIR_ORIGINAL_SCRIPT = """\
string $sel[] = `ls -sl`;
string $targetJoints[];

// 1. 선택한 오브젝트가 있으면 그 아래 계층의 조인트만, 없으면 씬 전체의 조인트 수집
if (size($sel) > 0) {
    $targetJoints = `ls -dag -type "joint" $sel`;
} else {
    $targetJoints = `ls -type "joint"`;
    print("선택된 오브젝트가 없어 씬 전체의 조인트를 검사합니다.\\n");
}

int $fixedCount = 0;

print("\\n========== Inverse Scale 연결 업데이트 시작 ==========\\n");

for ($jnt in $targetJoints) {
    // 2. 현재 조인트의 부모 찾기
    string $parents[] = `listRelatives -parent $jnt`;

    if (size($parents) > 0) {
        string $parent = $parents[0];

        // 3. 부모가 '조인트'일 때만 inverseScale을 연결해야 함
        if (`nodeType $parent` == "joint") {

            string $expectedPlug = $parent + ".scale";
            string $targetPlug = $jnt + ".inverseScale";

            // 4. 현재 연결 상태 확인
            string $conn[] = `listConnections -s 1 -d 0 -plugs 1 $targetPlug`;

            int $needsConnection = 1;

            // 이미 제대로 연결되어 있다면 패스
            if (size($conn) > 0 && $conn[0] == $expectedPlug) {
                $needsConnection = 0;
            }

            // 5. 연결이 끊어졌거나 엉뚱한 곳에 연결되어 있다면 강제(-f) 재연결
            if ($needsConnection) {
                if (!catchQuiet(`connectAttr -f $expectedPlug $targetPlug`)) {
                    print("[복구 완료] " + $expectedPlug + " ---> " + $targetPlug + "\\n");
                    $fixedCount++;
                }
            }
        }
    }
}

print("====================================================\\n");
print("총 " + $fixedCount + "개의 Inverse Scale 연결이 성공적으로 복구되었습니다!\\n");"""

_HIERARCHY_DUMP_ORIGINAL_SCRIPT = '''\
# -*- coding: utf-8 -*-
import maya.cmds as cmds


def dump_skeleton_hierarchy(root=None, joints_only=True, show_type=False):
    """root(없으면 현재 선택)부터 시작해서 전체 계층을 텍스트 트리로
    출력하고, 같은 내용을 문자열로 반환한다."""
    if root is None:
        sel = cmds.ls(selection=True, long=True)
        if not sel:
            cmds.warning("먼저 최상위 뼈를 선택하세요.")
            return ""
        root = sel[0]

    if not cmds.objExists(root):
        cmds.warning("선택한 노드가 씬에 없습니다: %s" % root)
        return ""

    lines = []

    def _walk(node, depth):
        node_type = cmds.nodeType(node)
        if joints_only and node_type != "joint":
            children = cmds.listRelatives(node, children=True, fullPath=True) or []
            for c in children:
                _walk(c, depth)
            return

        short = node.split("|")[-1]
        prefix = "    " * depth + ("\\u2514\\u2500 " if depth > 0 else "")
        suffix = "  [%s]" % node_type if show_type else ""
        lines.append("%s%s%s" % (prefix, short, suffix))

        children = cmds.listRelatives(node, children=True, fullPath=True) or []
        for c in children:
            _walk(c, depth + 1)

    _walk(root, 0)
    return "\\n".join(lines)
'''

_EDGE_TO_CURVE_ORIGINAL_SCRIPT = """\
import maya.cmds as cmds

def edges_to_curve(name="edgeCurve_ctrl"):
    sel = cmds.ls(sl=True, fl=True) or []
    edges = cmds.filterExpand(sel, sm=32) or []      # selected edges
    for m in cmds.filterExpand(sel, sm=12) or []:    # whole meshes -> all edges
        edges += cmds.ls(m + ".e[*]", fl=True)
    if not edges:
        cmds.warning("Select a mesh or edges.")
        return None

    # Single transform node that will hold every curve shape
    ctrl = cmds.createNode("transform", name=name)

    for i, e in enumerate(edges):
        vtx = cmds.ls(cmds.polyListComponentConversion(e, toVertex=True), fl=True)
        pts = [cmds.pointPosition(v, w=True) for v in vtx]   # world space
        crv = cmds.curve(d=1, p=pts)
        shape = cmds.listRelatives(crv, shapes=True, fullPath=True)[0]
        # Same as: parent -r -s shape ctrl
        shape = cmds.parent(shape, ctrl, relative=True, shape=True)[0]
        cmds.rename(shape, "{}Shape{}".format(ctrl.split("|")[-1], i))
        cmds.delete(crv)                                     # remove empty transform

    cmds.select(ctrl)
    return ctrl

edges_to_curve()"""

_CURVE_WIDTH_ORIGINAL_SCRIPT = """\
import maya.cmds as cmds

def set_curve_width(width=3.0):
    sel = cmds.ls(sl=True, long=True) or []
    if not sel:
        cmds.warning("Select the ctrl node.")
        return

    # All nurbsCurve shapes under the selection (direct shapes + descendants)
    shapes = cmds.listRelatives(sel, allDescendents=True, type="nurbsCurve", fullPath=True) or []
    for s in shapes:
        cmds.setAttr(s + ".lineWidth", width)

    print("lineWidth {} -> {} shapes".format(width, len(shapes)))

set_curve_width(3)"""

# Preferred Angle Manager의 실제 원본 MEL 스크립트(UI 없이 순수
# 구동하는 버전 — 변수만 고쳐서 스크립트 에디터에서 바로 실행하는 방식).
_PREFERRED_ANGLE_ORIGINAL_SCRIPT = """\
// ==========================================
// USER SETTINGS
// ==========================================
// 1. 타겟 모드 설정
// 0 = 현재 선택한 조인트들에 적용 
// 1 = 아래의 이름 규칙(Prefix)을 생성하여 적용
int $targetMode = 0; 
// 2. 이름 생성 규칙 ($targetMode가 1일 때만 작동합니다)
// 여러 개의 규칙을 배열로 관리할 수 있습니다. (배열 개수를 똑같이 맞춰주세요)
string $prefixes[] = {"L_Pinky_", "R_Index_"};
int $startIndices[] = {1, 1};
int $endIndices[]   = {3, 3};
// 3. Preferred Angle 설정
// 축별 적용 여부 (1 = 켜기, 0 = 끄기)
int $doX = 1;
int $doY = 1;
int $doZ = 1;
// 적용할 각도 값
float $valX = 0.0;
float $valY = 0.0;
float $valZ = 0.0;
// ==========================================
// MAIN LOGIC
// ==========================================
string $targetList[];
// --- 1. 타겟 조인트 수집 ---
if ($targetMode == 0) {
    $targetList = `ls -sl -type "joint"`;
    if (size($targetList) == 0) {
        warning "선택된 조인트가 없습니다! 조인트를 먼저 선택해주세요.\n";
    }
} else if ($targetMode == 1) {
    for ($i = 0; $i < size($prefixes); $i++) {
        string $pre = $prefixes[$i];
        int $start = $startIndices[$i];
        int $end = $endIndices[$i];
        
        for ($j = $start; $j <= $end; $j++) {
            string $name = $pre + $j;
            if (`objExists $name`) {
                $targetList[size($targetList)] = $name;
            } else {
                warning ("조인트를 찾을 수 없습니다 (건너뜀): " + $name + "\n");
            }
        }
    }
}
// --- 2. Preferred Angle 적용 ---
if (size($targetList) > 0) {
    int $count = 0;
    print("\n========== Preferred Angle 적용 시작 ==========\n");
    
    for ($obj in $targetList) {
        if (`nodeType $obj` == "joint") {
            if ($doX) setAttr ($obj + ".preferredAngleX") $valX;
            if ($doY) setAttr ($obj + ".preferredAngleY") $valY;
            if ($doZ) setAttr ($obj + ".preferredAngleZ") $valZ;
            
            print ("적용 완료: " + $obj + "\n");
            $count++;
        }
    }
    print("===============================================\n");
    print ("총 " + $count + "개의 조인트에 Preferred Angle 세팅이 완료되었습니다!\n");
} else {
    error "적용할 타겟 조인트가 하나도 없습니다. 모드 설정이나 선택 상태를 확인해주세요.";
}"""

_INSTANCE = None
WINDOW_NAME = "RigBuilderDockableUI_v7"

# Guide Build/CTRL Build(CollapsibleSection)와 같은 톤(테두리색·헤더
# 배경색·볼드 타이틀)을 순수 QGroupBox에 스타일시트만으로 입힌 것.
# 구조(위젯 중첩)는 절대 안 늘리고 색/폰트만 맞춘다 — 중첩을 늘리면
# 창 첫 렌더링 시 깜빡임이 재현되는 게 확인되어서(테스트로 검증됨),
# 이 방식이 "예쁘게 + 안전하게"를 동시에 만족하는 절충안이다.
_GROUPBOX_SECTION_QSS = """
QGroupBox {
    background: transparent;
    border: 1px solid #3a3a3a;
    border-radius: 4px;
    margin-top: 12px;
    padding-top: 8px;
    font-weight: bold;
    font-size: 13px;
    color: #eee;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 6px;
    padding: 3px 8px;
    background: #3a3a3a;
    border-radius: 3px;
    color: #eee;
}
QGroupBox::indicator {
    width: 13px;
    height: 13px;
}
"""

# Lattice Deform의 실제 원본 MEL 스크립트(제공된 V2,
# buildHeadLatticeDeformer) — 분할 개수(start)에 따른 동적
# 반응(중간 조인트 인덱스, skinCluster/skinPercent/IK 핸들
# 끝 조인트 등)이 반영된 최신 버전.
# Skeleton Importer의 실제 원본 MEL 스크립트.
# Skeleton Builder의 실제 원본 MEL 스크립트.
# Skeleton Builder의 실제 원본 MEL 스크립트(최신
# 버전 — Joint Orient/Secondary 제네릭 드롭다운 삭제 + 정교한
# 하드코딩 오토 오리엔트로 교체됨).
_SKELETON_BUILDER_ORIGINAL_SCRIPT = """\
// --- 1. Global State Storage & UI Logic ---
global string $g_skeletonBuilderState[];

// 가이드 자동 채우기 기능
global proc fillGuidesFromSelection(string $targetLayout) {
    string $sel[] = `ls -sl`;
    if (size($sel) == 0) { warning "오브젝트를 선택한 후 버튼을 눌러주세요."; return; }
    if (!`columnLayout -exists $targetLayout`) return;

    string $rows[] = `columnLayout -q -ca $targetLayout`;
    int $idx = 0;
    for ($row in $rows) {
        if (`rowLayout -exists $row`) {
            string $controls[] = `rowLayout -q -ca $row`;
            if (size($controls) >= 3) {
                if ($idx < size($sel)) {
                    textField -e -text $sel[$idx] $controls[2];
                    $idx++;
                }
            }
        }
    }
    saveSkeletonStates();
}

// 마스터 토글 기능
global proc toggleSection(string $parentLayout, string $type, string $masterUI) {
    int $val = `checkBox -q -v $masterUI`;
    if (!`columnLayout -exists $parentLayout`) return;
    string $rows[] = `columnLayout -q -ca $parentLayout`;
    for ($row in $rows) {
        if (`rowLayout -exists $row`) {
            string $controls[] = `rowLayout -q -ca $row`;
            if (size($controls) >= 4) {
                if ($type == "create") checkBox -e -v $val $controls[0];
                if ($type == "parent") checkBox -e -v $val $controls[3];
            }
        }
    }
    saveSkeletonStates();
}

// 섹션 접기/펼치기 토글
global proc toggleSectionVis(string $layoutPath, string $btnName) {
    int $vis = 0;
    if (`columnLayout -exists $layoutPath`) {
        $vis = `columnLayout -q -vis $layoutPath`;
        columnLayout -e -vis (1 - $vis) $layoutPath;
    } else if (`formLayout -exists $layoutPath`) {
        $vis = `formLayout -q -vis $layoutPath`;
        formLayout -e -vis (1 - $vis) $layoutPath;
    }
    button -e -l ($vis ? "▼" : "▲") $btnName;
    saveSkeletonStates();
}

// UI 상태 저장 프로시저 
global proc saveSkeletonStates() {
    global string $g_skeletonBuilderState[]; 
    clear $g_skeletonBuilderState;
    string $ctrls[] = `lsUI -controls`;
    
    for ($c in $ctrls) {
        int $isToggle = 0;
        if (gmatch($c, "*Toggle")) $isToggle = 1; 
        if (gmatch($c, "*_mCreate")) $isToggle = 1;
        if (gmatch($c, "*_mParent")) $isToggle = 1;
        
        int $isMenu = 0;
        if (gmatch($c, "*_parentEnum")) $isMenu = 1;
        if (gmatch($c, "*NamingEnum")) $isMenu = 1;
        
        int $isLayout = 0;
        if (gmatch($c, "*Wrapper")) $isLayout = 1;
        if (gmatch($c, "*SectionContent")) $isLayout = 1;

        if ($isToggle) {
            if (`checkBox -exists $c`) $g_skeletonBuilderState[size($g_skeletonBuilderState)] = ($c + "=" + `checkBox -q -v $c`);
        } else if (gmatch($c, "*_guideField")) {
            if (`textField -exists $c`) $g_skeletonBuilderState[size($g_skeletonBuilderState)] = ($c + "=" + `textField -q -text $c`);
        } else if ($isMenu) {
            if (`optionMenu -exists $c`) $g_skeletonBuilderState[size($g_skeletonBuilderState)] = ($c + "=" + `optionMenu -q -v $c`);
        } else if ($isLayout) {
            if (`columnLayout -exists $c`) $g_skeletonBuilderState[size($g_skeletonBuilderState)] = ($c + "=" + `columnLayout -q -vis $c`);
            else if (`formLayout -exists $c`) $g_skeletonBuilderState[size($g_skeletonBuilderState)] = ($c + "=" + `formLayout -q -vis $c`);
        }
    }
}

// 상태 복원 헬퍼
global proc string getSavedSkeletonVal(string $ctrlName, string $default) {
    global string $g_skeletonBuilderState[];
    string $candidates[]; $candidates[size($candidates)] = $ctrlName;
    
    string $altIdx = "";
    if (gmatch($ctrlName, "*_L_1_*")) {
        $altIdx = `substitute "_L_1_" $ctrlName "_L_"`;
    } else if (gmatch($ctrlName, "*_L_*")) {
        if (!gmatch($ctrlName, "*_L_1_*")) {
            if (!gmatch($ctrlName, "*_L_?_*")) {
                $altIdx = `substitute "_L_" $ctrlName "_L_1_"`;
            }
        }
    }
    
    if ($altIdx != "") {
        if ($altIdx != $ctrlName) {
            $candidates[size($candidates)] = $altIdx;
        }
    }
    
    int $curSize = size($candidates);
    for ($i=0; $i<$curSize; $i++) {
        string $c = $candidates[$i]; string $syn = "";
        if (startsWith($c, "UpperArm")) $syn = `substitute "UpperArm" $c "Arm"`;
        else if (startsWith($c, "Arm")) $syn = `substitute "Arm" $c "UpperArm"`;
        else if (startsWith($c, "UpperLeg")) $syn = `substitute "UpperLeg" $c "Thigh"`;
        else if (startsWith($c, "Thigh")) $syn = `substitute "Thigh" $c "UpperLeg"`;
        else if (startsWith($c, "LowerArm")) $syn = `substitute "LowerArm" $c "ForeArm"`;
        else if (startsWith($c, "ForeArm")) $syn = `substitute "ForeArm" $c "LowerArm"`;
        else if (startsWith($c, "LowerLeg")) $syn = `substitute "LowerLeg" $c "Calf"`;
        else if (startsWith($c, "Calf")) $syn = `substitute "Calf" $c "LowerLeg"`;
        
        if ($syn != "") {
            if ($syn != $c) {
                $candidates[size($candidates)] = $syn;
            }
        }
    }
    
    for ($c in $candidates) {
        for ($item in $g_skeletonBuilderState) {
            if (startsWith($item, $c + "=")) return `substitute ($c + "=") $item ""`;
        }
    }
    return $default;
}

// --- 2. Build Logic ---

global proc string formatBaseName(string $baseRaw, string $caseType) {
    string $words[];
    string $parts[] = stringToStringArray($baseRaw, "_"); 
    
    for ($p in $parts) {
        if ($p == "UpperArm") { $words[size($words)] = "Upper"; $words[size($words)] = "Arm"; }
        else if ($p == "LowerArm") { $words[size($words)] = "Lower"; $words[size($words)] = "Arm"; }
        else if ($p == "ForeArm") { $words[size($words)] = "Fore"; $words[size($words)] = "Arm"; }
        else if ($p == "UpperLeg") { $words[size($words)] = "Upper"; $words[size($words)] = "Leg"; }
        else if ($p == "LowerLeg") { $words[size($words)] = "Lower"; $words[size($words)] = "Leg"; }
        else if ($p == "ToeThumb") { $words[size($words)] = "Toe"; $words[size($words)] = "Thumb"; }
        else if ($p == "ToeIndex") { $words[size($words)] = "Toe"; $words[size($words)] = "Index"; }
        else if ($p == "ToeMiddle") { $words[size($words)] = "Toe"; $words[size($words)] = "Middle"; }
        else if ($p == "ToeRing") { $words[size($words)] = "Toe"; $words[size($words)] = "Ring"; }
        else if ($p == "ToePinky") { $words[size($words)] = "Toe"; $words[size($words)] = "Pinky"; }
        else { $words[size($words)] = $p; }
    }

    string $res = "";
    if ($caseType == "PascalCase") {
        for ($w in $words) {
            if ($w == "COG") $res += "COG";
            else $res += (toupper(`substring $w 1 1`) + tolower(`substring $w 2 (size($w))`));
        }
    } else if ($caseType == "camelCase") {
        for ($i=0; $i<size($words); $i++) {
            string $w = $words[$i];
            if ($i == 0) {
                if ($w == "COG") $res += "cog";
                else $res += tolower($w);
            } else {
                if ($w == "COG") $res += "COG";
                else $res += (toupper(`substring $w 1 1`) + tolower(`substring $w 2 (size($w))`));
            }
        }
    } else if ($caseType == "Snake_Case") {
        for ($i=0; $i<size($words);$i++) {
            string $w = $words[$i];
            if ($i > 0)$res += "_";
            if ($w == "COG") $res += "COG";
            else $res += (toupper(`substring $w 1 1`) + tolower(`substring $w 2 (size($w))`));
        }
    } else if ($caseType == "snake_case_lower") {
        for ($i=0; $i<size($words);$i++) {
            string $w = $words[$i];
            if ($i > 0)$res += "_";
            if ($w == "COG") $res += "cog";
            else $res += tolower($w);
        }
    } else {
        return $baseRaw;
    }
    return $res;
}

global proc string[] getFormattedDynamicNames(string $baseRaw, string$suffix, int $count, string$caseType) {
    string $names[];
    string $base = formatBaseName($baseRaw,$caseType);
    for ($i=1; $i<=$count; $i++) {
        if ($count == 1) $names[size($names)] = ($base +$suffix);
        else $names[size($names)] = ($base + $suffix + "_" + $i);
    }
    return $names;
}

global proc string[] getGlobalJointList() {
    string $list[] = {"None"};
    string $caseType = "PascalCase";
    if (`optionMenu -exists caseNamingEnum`) {
        $caseType = `optionMenu -q -v caseNamingEnum`;
    }
    
    int $rootOn = 1; if (`checkBox -exists rootToggle`) { if (!`checkBox -q -v rootToggle`) $rootOn = 0; }
    int $cogOn = 1; if (`checkBox -exists cogToggle`) { if (!`checkBox -q -v cogToggle`) $cogOn = 0; }
    int $eyeOn = 1; if (`checkBox -exists eyeToggle`) { if (!`checkBox -q -v eyeToggle`) $eyeOn = 0; }
    
    if ($rootOn)$list[size($list)] = formatBaseName("Root", $caseType);
    if ($cogOn)$list[size($list)] = formatBaseName("COG", $caseType);
    
    $list[size($list)] = formatBaseName("Pelvis", $caseType);$list[size($list)] = formatBaseName("Head", $caseType);
    
    if ($eyeOn)$list[size($list)] = formatBaseName("Eye", $caseType) + "_L";
    $list[size($list)] = formatBaseName("Clavicle", $caseType) + "_L";

    string $armU_raw = "UpperArm"; string $armL_raw = "LowerArm";
    if (`optionMenu -q -v armNamingEnum` == "Arm / ForeArm") { $armU_raw = "Arm"; $armL_raw = "ForeArm"; }
    string $legU_raw = "Thigh"; string $legL_raw = "Calf";
    if (`optionMenu -q -v legNamingEnum` == "UpperLeg / LowerLeg") { $legU_raw = "UpperLeg"; $legL_raw = "LowerLeg"; }

    $list = stringArrayCatenate($list, getFormattedDynamicNames($armU_raw, "_L", `intField -q -v uaSegField`, $caseType));$list = stringArrayCatenate($list, getFormattedDynamicNames($armL_raw, "_L", `intField -q -v laSegField`, $caseType));
    $list = stringArrayCatenate($list, getFormattedDynamicNames("Hand", "_L", `intField -q -v hdSegField`, $caseType));$list = stringArrayCatenate($list, getFormattedDynamicNames($legU_raw, "_L", `intField -q -v thSegField`, $caseType));$list = stringArrayCatenate($list, getFormattedDynamicNames($legL_raw, "_L", `intField -q -v caSegField`, $caseType));
    $list = stringArrayCatenate($list, getFormattedDynamicNames("Foot", "_L", `intField -q -v ftSegField`, $caseType));
    
    int $ballOn = 1;
    if (`checkBox -exists ballToggle`) {
        if (!`checkBox -q -v ballToggle`) {
            $ballOn = 0;
        }
    }
    if ($ballOn) {
        $list = stringArrayCatenate($list, getFormattedDynamicNames("Ball", "_L", `intField -q -v baSegField`, $caseType));
    }
    
    $list = stringArrayCatenate($list, getFormattedDynamicNames("Toe", "_L", `intField -q -v toSegField`, $caseType));

    if (`checkBox -q -v armTwistToggle`) {
        int $aT = `intField -q -v armTwistCountField`;
        $list = stringArrayCatenate($list, getFormattedDynamicNames($armU_raw + "_Twist", "_L", $aT, $caseType));$list = stringArrayCatenate($list, getFormattedDynamicNames($armL_raw + "_Twist", "_L", $aT,$caseType));
    }
    if (`checkBox -q -v legTwistToggle`) {
        int $lT = `intField -q -v legTwistCountField`;
        $list = stringArrayCatenate($list, getFormattedDynamicNames($legU_raw + "_Twist", "_L", $lT, $caseType));$list = stringArrayCatenate($list, getFormattedDynamicNames($legL_raw + "_Twist", "_L", $lT,$caseType));
    }
    
    $list = stringArrayCatenate($list, getFormattedDynamicNames("Spine", "", `intField -q -v spineCountField`, $caseType));
    $list = stringArrayCatenate($list, getFormattedDynamicNames("Neck", "", `intField -q -v neckCountField`, $caseType));
    
    int $fV = `intField -q -v fingerSegField`; string $fBases[] = {"Thumb", "Index", "Middle", "Ring", "Pinky"};
    for($fb in $fBases)$list = stringArrayCatenate($list, getFormattedDynamicNames($fb, "_L", $fV,$caseType));
    
    if (`checkBox -exists toeChainToggle`) {
        if (`checkBox -q -v toeChainToggle`) {
            int $tV = `intField -q -v toeSegField`; string $tNames[] = {"ToeThumb", "ToeIndex", "ToeMiddle", "ToeRing", "ToePinky"};
            for($t in $tNames)$list = stringArrayCatenate($list, getFormattedDynamicNames($t, "_L", $tV,$caseType));
        }
    }
    
    return stringArrayRemoveDuplicates($list);
}

global proc refreshFullUI() {
    if (!`columnLayout -exists rowContainer`) return;
    saveSkeletonStates();
    setParent rowContainer;
    string $allKids[] = `columnLayout -q -ca rowContainer`;
    for ($k in$allKids) {
        int $delFlag = 0;
        if (`layout -exists $k`) $delFlag = 1;
        if (`control -exists $k`) $delFlag = 1;
        if ($delFlag) deleteUI$k;
    }
    
    string $fullList[] = getGlobalJointList();
    
    string $caseType = "PascalCase";
    if (`optionMenu -exists caseNamingEnum`) {
        $caseType = `optionMenu -q -v caseNamingEnum`;
    }
    
    string $armU_raw = "UpperArm"; string $armL_raw = "LowerArm";
    if (`optionMenu -q -v armNamingEnum` == "Arm / ForeArm") { $armU_raw = "Arm"; $armL_raw = "ForeArm"; }
    string $legU_raw = "Thigh"; string $legL_raw = "Calf";
    if (`optionMenu -q -v legNamingEnum` == "UpperLeg / LowerLeg") { $legU_raw = "UpperLeg"; $legL_raw = "LowerLeg"; }

    string $sRoot = formatBaseName("Root", $caseType);
    string $sCOG = formatBaseName("COG", $caseType);
    string $sPelvis = formatBaseName("Pelvis", $caseType);
    string $sHead = formatBaseName("Head", $caseType);
    string $sEye = formatBaseName("Eye", $caseType) + "_L";
    string $sClav = formatBaseName("Clavicle", $caseType) + "_L";

    // --- SECTION 1: CENTER ---
    createSectionHeaderRow("Center", "centerWrapper", "centerSectionContent");
    int $centerVis = (int)getSavedSkeletonVal("centerWrapper", "1");
    string $centerForm = `formLayout -vis $centerVis centerWrapper`;
        string $centerLeft = `columnLayout -adj true -rs 2 centerSectionContent`;
            
            int $rootOn = 1; if (`checkBox -exists rootToggle`) { if (!`checkBox -q -v rootToggle`) $rootOn = 0; }
            int $cogOn = 1; if (`checkBox -exists cogToggle`) { if (!`checkBox -q -v cogToggle`) $cogOn = 0; }
            int $eyeOn = 1; if (`checkBox -exists eyeToggle`) { if (!`checkBox -q -v eyeToggle`) $eyeOn = 0; }
            
            string $currentParent = "None";
            
            if ($rootOn) {
                createJointRow($sRoot, $currentParent,$fullList);
                $currentParent =$sRoot;
            }
            if ($cogOn) {
                createJointRow($sCOG, $currentParent,$fullList);
                $currentParent =$sCOG;
            }
            
            createJointRow($sPelvis, $currentParent,$fullList);
            
            string $spines[] = getFormattedDynamicNames("Spine", "", `intField -q -v spineCountField`, $caseType);
            for ($i=0; $i<size($spines); $i++) createJointRow($spines[$i], ($i==0 ? $currentParent :$spines[$i-1]),$fullList);
            
            string $lastSpine =$currentParent;
            if (size($spines) > 0)$lastSpine = $spines[size($spines)-1];
            
            string $necks[] = getFormattedDynamicNames("Neck", "", `intField -q -v neckCountField`, $caseType);
            for ($i=0; $i<size($necks); $i++) createJointRow($necks[$i], ($i==0 ? $lastSpine :$necks[$i-1]),$fullList);
            
            string $lastNeck =$lastSpine;
            if (size($necks) > 0)$lastNeck = $necks[size($necks)-1];
            
            createJointRow($sHead, $lastNeck,$fullList);
            
            if ($eyeOn) {
                createJointRow($sEye, $sHead,$fullList);
            }
        setParent ..;
        
        // UI 단순화를 위해 수동 오리엔트 메뉴 삭제
        formLayout -edit -af $centerLeft "top" 0 -af $centerLeft "left" 0 -af $centerLeft "bottom" 0 -af $centerLeft "right" 0 $centerForm;
    setParent ..;
    separator -h 15 -st "double";

    // --- SECTION 2: ARM ---
    createSectionHeaderRow("Arm / Hand", "armWrapper", "armSectionContent");
    int $armVis = (int)getSavedSkeletonVal("armWrapper", "1");
    string $armForm = `formLayout -vis $armVis armWrapper`;
        string $armLeft = `columnLayout -adj true -rs 2 armSectionContent`;
            createJointRow($sClav, $lastSpine,$fullList);
            string $uaN[] = getFormattedDynamicNames($armU_raw, "_L", `intField -q -v uaSegField`, $caseType);
            string $lastUA = $uaN[size($uaN)-1];
            for($i=0; $i<size($uaN); $i++) createJointRow($uaN[$i], ($i==0 ? $sClav :$uaN[$i-1]),$fullList);
            if (`checkBox -q -v armTwistToggle`) {
                string $uaT[] = getFormattedDynamicNames($armU_raw + "_Twist", "_L", `intField -q -v armTwistCountField`, $caseType);
                for($i=0; $i<size($uaT);$i++) createJointRow($uaT[$i], $lastUA,$fullList);
            }
            string $laN[] = getFormattedDynamicNames($armL_raw, "_L", `intField -q -v laSegField`, $caseType);
            string $lastLA = $laN[size($laN)-1];
            for($i=0; $i<size($laN);$i++) createJointRow($laN[$i], $lastUA,$fullList);
            if (`checkBox -q -v armTwistToggle`) {
                string $laT[] = getFormattedDynamicNames($armL_raw + "_Twist", "_L", `intField -q -v armTwistCountField`, $caseType);
                for($i=0; $i<size($laT);$i++) createJointRow($laT[$i], $lastLA,$fullList);
            }
            string $hdN[] = getFormattedDynamicNames("Hand", "_L", `intField -q -v hdSegField`, $caseType);
            string $lastHD = $hdN[size($hdN)-1];
            createJointRow($hdN[0], $lastLA,$fullList);
            for($i=1; $i<size($hdN); $i++) createJointRow($hdN[$i],$hdN[$i-1],$fullList);
            int $fS = `intField -q -v fingerSegField`; string $fBases[] = {"Thumb", "Index", "Middle", "Ring", "Pinky"};
            for ($fb in$fBases) {
                string $fgrs[] = getFormattedDynamicNames($fb, "_L", $fS,$caseType);
                for ($i=0; $i<size($fgrs); $i++) createJointRow($fgrs[$i], ($i==0 ? $lastHD :$fgrs[$i-1]),$fullList);
            }
        setParent ..;

        // UI 단순화를 위해 수동 오리엔트 메뉴 삭제
        formLayout -edit -af $armLeft "top" 0 -af $armLeft "left" 0 -af $armLeft "bottom" 0 -af $armLeft "right" 0 $armForm;
    setParent ..;
    separator -h 15 -st "double";

    // --- SECTION 3: LEG ---
    createSectionHeaderRow("Leg / Toes", "legWrapper", "legSectionContent");
    int $legVis = (int)getSavedSkeletonVal("legWrapper", "1");
    string $legForm = `formLayout -vis $legVis legWrapper`;
        string $legLeft = `columnLayout -adj true -rs 2 legSectionContent`;
            string $thN[] = getFormattedDynamicNames($legU_raw, "_L", `intField -q -v thSegField`, $caseType);
            string $lastTH = $thN[size($thN)-1];
            for($i=0; $i<size($thN); $i++) createJointRow($thN[$i], ($i==0 ? $sPelvis :$thN[$i-1]),$fullList);
            if (`checkBox -q -v legTwistToggle`) {
                string $thT[] = getFormattedDynamicNames($legU_raw + "_Twist", "_L", `intField -q -v legTwistCountField`, $caseType);
                for($i=0; $i<size($thT);$i++) createJointRow($thT[$i], $lastTH,$fullList);
            }
            string $caN[] = getFormattedDynamicNames($legL_raw, "_L", `intField -q -v caSegField`, $caseType);
            string $lastCA = $caN[size($caN)-1];
            for($i=0; $i<size($caN);$i++) createJointRow($caN[$i], $lastTH,$fullList);
            if (`checkBox -q -v legTwistToggle`) {
                string $caT[] = getFormattedDynamicNames($legL_raw + "_Twist", "_L", `intField -q -v legTwistCountField`, $caseType);
                for($i=0; $i<size($caT);$i++) createJointRow($caT[$i], $lastCA,$fullList);
            }
            string $ftN[] = getFormattedDynamicNames("Foot", "_L", `intField -q -v ftSegField`, $caseType);
            string $lastFT = $ftN[size($ftN)-1];
            for($i=0; $i<size($ftN);$i++) createJointRow($ftN[$i], $lastCA,$fullList);
            
            string $lastBA =$lastFT;
            int $ballOn = 1;
            if (`checkBox -exists ballToggle`) {
                if (!`checkBox -q -v ballToggle`) {
                    $ballOn = 0;
                }
            }
            
            if ($ballOn) {
                string $baN[] = getFormattedDynamicNames("Ball", "_L", `intField -q -v baSegField`, $caseType);
                if (size($baN) > 0) {$lastBA = $baN[size($baN)-1];
                    for($i=0; $i<size($baN); $i++) createJointRow($baN[$i], ($i==0 ? $lastFT :$baN[$i-1]),$fullList);
                }
            }
            
            string $toN[] = getFormattedDynamicNames("Toe", "_L", `intField -q -v toSegField`, $caseType);
            string $lastTO =$lastBA;
            if (size($toN) > 0) {$lastTO = $toN[size($toN)-1];
                for($i=0; $i<size($toN); $i++) createJointRow($toN[$i], ($i==0 ? $lastBA :$toN[$i-1]),$fullList);
            }
            
            if (`checkBox -exists toeChainToggle`) {
                if (`checkBox -q -v toeChainToggle`) {
                    int $tS = `intField -q -v toeSegField`; string $tBases[] = {"ToeThumb", "ToeIndex", "ToeMiddle", "ToeRing", "ToePinky"};
                    for ($tb in$tBases) {
                        string $toes[] = getFormattedDynamicNames($tb, "_L", $tS,$caseType);
                        for ($i=0; $i<size($toes); $i++) createJointRow($toes[$i], ($i==0 ? $lastTO :$toes[$i-1]),$fullList);
                    }
                }
            }
        setParent ..;

        // UI 단순화를 위해 수동 오리엔트 메뉴 삭제
        formLayout -edit -af $legLeft "top" 0 -af $legLeft "left" 0 -af $legLeft "bottom" 0 -af $legLeft "right" 0 $legForm;
    setParent ..;
}

global proc createJointRow(string $name, string $defaultParent, string$parents[]) {
    rowLayout -numberOfColumns 6 -columnWidth6 50 140 110 50 110 50 -columnOffset6 2 2 2 2 2 2;
    int $vCreate = (int)getSavedSkeletonVal(($name + "_createToggle"), "1");
    checkBox -l "" -v $vCreate ($name + "_createToggle");
    text -l $name -al "left" -fn "boldLabelFont";
    string $savedGuide = getSavedSkeletonVal(($name + "_guideField"), "");
    textField -text $savedGuide -pht "Guide Name" ($name + "_guideField");
    int $vParent = (int)getSavedSkeletonVal(($name + "_parentToggle"), "1");
    checkBox -l "" -v $vParent ($name + "_parentToggle");
    
    optionMenu -w 110 ($name + "_parentEnum");
        for ($p in $parents) menuItem -l$p;
    setParent ..;
    
    string $savedP = getSavedSkeletonVal(($name + "_parentEnum"), $defaultParent);
    string $savedBase = `substitute "_[0-9]+$" $savedP ""`;
    string $defBase = `substitute "_[0-9]+$" $defaultParent ""`;
    
    if ($savedBase ==$defBase) {
        if ($savedBase != "None") {
            if ($savedBase != "") {
                $savedP =$defaultParent;
            }
        }
    }

    int $isValid = 0; 
    for ($p in$parents) { 
        if ($p == $savedP) {$isValid = 1; break; 
        } 
    }
    
    if (!$isValid) $savedP =$defaultParent;
    
    if ($savedP != "") {
        if (`optionMenu -q -ni ($name + "_parentEnum")` > 0) {
            catchQuiet(`optionMenu -e -v $savedP ($name + "_parentEnum")`);
        }
    }
}

global proc createSectionHeaderRow(string $label, string $wrapperLayout, string$contentLayout) {
    string $mC = ($contentLayout + "_mCreate"); 
    string $mP = ($contentLayout + "_mParent");
    string $btn = ($wrapperLayout + "_toggleBtn");
    int $vis = (int)getSavedSkeletonVal($wrapperLayout, "1");
    
    rowLayout -numberOfColumns 6 -columnWidth6 50 140 110 50 110 50 -columnOffset6 2 2 2 2 2 2;
        checkBox -l "" -v 1 -cc ("toggleSection(\"" + $contentLayout + "\", \"create\", \"" + $mC + "\")") $mC;
        text -l ("--- " + $label + " ---") -fn "smallBoldLabelFont" -al "left";
        button -l "Select Guide" -bgc 0.3 0.3 0.35 -c ("fillGuidesFromSelection(\"" + $contentLayout + "\")");
        checkBox -l "" -v 1 -cc ("toggleSection(\"" + $contentLayout + "\", \"parent\", \"" + $mP + "\")") $mP;
        text -l "Parent" -fn "smallBoldLabelFont";
        button -l ($vis ? "▲" : "▼") -w 35 -bgc 0.2 0.2 0.2 -c ("toggleSectionVis(\"" + $wrapperLayout + "\", \"" + $btn + "\")") $btn;
    setParent ..;
}

global proc buildSkeletonFromGuides() {
    string $allUI[] = `lsUI -controls`; 
    string $targets[];
    
    for ($ui in$allUI) {
        if (gmatch($ui, "*_createToggle")) {
            $targets[size($targets)] = `substitute "_createToggle" $ui ""`;
        }
    }
    
    // 1. 조인트 생성
    for ($j in$targets) {
        if (`checkBox -q -v ($j + "_createToggle")`) {
            string $guide = `textField -q -text ($j + "_guideField")`;
            if ($guide != "") {
                if (`objExists $guide`) { 
                    float $pos[] = `xform -q -ws -rp $guide`; select -cl; joint -p $pos[0]$pos[1] $pos[2] -n$j; 
                }
            }
        }
    }
    
    // 2. 계층 구조 연결
    for ($j in$targets) {
        if (!`objExists $j`) continue;
        if (`checkBox -q -v ($j + "_parentToggle")`) {
            string $p = `optionMenu -q -v ($j + "_parentEnum")`;
            if ($p != "None") {
                if (`objExists $p`) parent $j$p;
            }
        }
    }
    
    // 2.5. L -> R 미러링 
    string $lRoots[];
    for ($j in$targets) {
        if (`objExists $j`) {
            if (gmatch($j, "*_L*")) {
                string $p[] = `listRelatives -p $j`;
                int $isRoot = 0;
                if (size($p) == 0) {
                    $isRoot = 1;                 } else if (!gmatch($p[0], "*_L*")) {
                    $isRoot = 1;
                }
                if ($isRoot) {$lRoots[size($lRoots)] =$j;
                }
            }
        }
    }
    
    for ($r in$lRoots) {
        catchQuiet(`mirrorJoint -mirrorYZ -mirrorBehavior -searchReplace "_L" "_R" $r`);
    }
    
    // ==============================================================
    // 3. 파트별 오리엔트 일괄 적용 (업데이트된 정밀 규칙 적용)
    // ==============================================================
    string $caseType = "PascalCase";
    if (`optionMenu -exists caseNamingEnum`) {
        $caseType = `optionMenu -q -v caseNamingEnum`;
    }

    string $nRoot = formatBaseName("Root", $caseType);
    string $nCOG = formatBaseName("COG", $caseType);
    string $nPelvis = formatBaseName("Pelvis", $caseType);

    // 3.1 Root 트릭 적용
    if (`objExists $nRoot`) {
        string $target = "";
        if (`objExists $nCOG`) $target =$nCOG;
        else if (`objExists $nPelvis`) $target =$nPelvis;

        if ($target != "") {
            string $dup[] = `duplicate $target`;
            catchQuiet(`parent -w $target`);
            catchQuiet(`joint -e -oj zxy -secondaryAxisOrient ydown -ch -zso $nRoot`);
            catchQuiet(`delete $dup[0]`);
            catchQuiet(`parent $target $nRoot`);
        } else {
            catchQuiet(`joint -e -oj zxy -secondaryAxisOrient ydown -ch -zso $nRoot`);
        }
    }

    // 3.2 일반화 규칙 (Center)
    if (`objExists $nPelvis`) catchQuiet(`joint -e -oj none -zso $nPelvis`);
    
    string $centers[] = `ls (formatBaseName("Spine", $caseType)+"*") (formatBaseName("Neck", $caseType)+"*")`;
    for ($j in$centers) {
        string $kids[] = `listRelatives -c -type "joint" $j`;
        if (size($kids) > 0) catchQuiet(`joint -e -oj yxz -secondaryAxisOrient xup -zso $j`);
        else catchQuiet(`joint -e -oj none -zso $j`);
    }
    
    string $nHead = formatBaseName("Head", $caseType);
    string $nEye = formatBaseName("Eye", $caseType);
    if (`objExists $nHead`) catchQuiet(`joint -e -oj none -zso $nHead`);
    if (`objExists ($nEye + "_L")`) catchQuiet(`joint -e -oj none -zso ($nEye + "_L")`);
    if (`objExists ($nEye + "_R")`) catchQuiet(`joint -e -oj none -zso ($nEye + "_R")`);

    // 3.3 팔, 다리, 손발가락 정밀 규칙 적용
    string $armURaw = "UpperArm"; string $armLRaw = "LowerArm";
    if (`optionMenu -q -v armNamingEnum` == "Arm / ForeArm") { $armURaw = "Arm"; $armLRaw = "ForeArm"; }
    string $legURaw = "Thigh"; string $legLRaw = "Calf";
    if (`optionMenu -q -v legNamingEnum` == "UpperLeg / LowerLeg") { $legURaw = "UpperLeg"; $legLRaw = "LowerLeg"; }

    string $nClav = formatBaseName("Clavicle", $caseType);
    string $nUpArm = formatBaseName($armURaw,$caseType);
    string $nLoArm = formatBaseName($armLRaw,$caseType);
    string $nHand = formatBaseName("Hand", $caseType);

    string $nThigh = formatBaseName($legURaw,$caseType);
    string $nCalf = formatBaseName($legLRaw,$caseType);
    string $nFoot = formatBaseName("Foot", $caseType);
    string $nBall = formatBaseName("Ball", $caseType);
    string $nSingleToe = formatBaseName("Toe", $caseType);

    string $sides[] = {"_L", "_R"};
    for ($s in$sides) {
        // Arms (Twist 관절 포함)
        string $armJnts[] = `ls ($nClav+"*"+$s) ($nUpArm+"*"+$s) ($nLoArm+"*"+$s)`;
        for ($j in$armJnts) {
            if ($s == "_L") catchQuiet(`joint -e -oj xyz -secondaryAxisOrient yup -zso $j`);
            else catchQuiet(`joint -e -oj xyz -secondaryAxisOrient ydown -zso $j`);
        }
        string $handJnts[] = `ls ($nHand+"*"+$s)`;
        for ($j in$handJnts) catchQuiet(`joint -e -oj none -zso $j`);

        // Fingers (Index, Middle, Ring, Pinky)
        string $fingBases[] = {"Index", "Middle", "Ring", "Pinky"};
        for ($fb in$fingBases) {
            string $nFing = formatBaseName($fb,$caseType);
            string $fJnts[] = `ls ($nFing+"*"+$s)`;
            for ($fj in$fJnts) {
                if ($s == "_L") catchQuiet(`joint -e -oj xyz -secondaryAxisOrient zup -zso $fj`);
                else catchQuiet(`joint -e -oj xyz -secondaryAxisOrient zdown -zso $fj`);
            }
        }
        
        // Thumb
        string $nThumb = formatBaseName("Thumb", $caseType);
        string $thumbJnts[] = `ls ($nThumb+"*"+$s)`;
        for ($tj in$thumbJnts) {
            if ($s == "_L") catchQuiet(`joint -e -oj xyz -secondaryAxisOrient ydown -zso $tj`);
            else catchQuiet(`joint -e -oj xyz -secondaryAxisOrient yup -zso $tj`);
        }

        // Legs (Twist 관절 포함)
        string $legJnts[] = `ls ($nThigh+"*"+$s) ($nCalf+"*"+$s) ($nFoot+"*"+$s) ($nBall+"*"+$s)`;
        for ($lj in$legJnts) catchQuiet(`joint -e -oj xyz -secondaryAxisOrient xdown -zso $lj`);

        // Single Toe
        string $stJnts[] = `ls ($nSingleToe+"*"+$s)`;
        for ($st in$stJnts) catchQuiet(`joint -e -oj none -zso $st`);

        // Toe Chains
        if (`checkBox -exists toeChainToggle` && `checkBox -q -v toeChainToggle`) {
            string $toeBases[] = {"ToeThumb", "ToeIndex", "ToeMiddle", "ToeRing", "ToePinky"};
            for ($tb in$toeBases) {
                string $nT = formatBaseName($tb,$caseType);
                string $tcJnts[] = `ls ($nT+"*"+$s)`;
                for ($tc in$tcJnts) catchQuiet(`joint -e -oj xyz -secondaryAxisOrient xdown -zso $tc`);
            }
        }
    }

    // 3.4 끝 마디(End Joints) World 정렬 (none) 강제 적용
    int $fingerCount = `intField -q -v fingerSegField`;
    int $toeCount = `intField -q -v toeSegField`;

    string $allFingers[] = {"Thumb", "Index", "Middle", "Ring", "Pinky"};
    string $allToes[] = {"ToeThumb", "ToeIndex", "ToeMiddle", "ToeRing", "ToePinky"};

    for ($s in$sides) {
        // 손가락 끝마디
        for ($fb in$allFingers) {
            string $fName = formatBaseName($fb,$caseType);
            string $endJnt =$fName + "_" + $fingerCount +$s;
            if ($fingerCount == 1)$endJnt = $fName +$s; 
            if (`objExists $endJnt`) catchQuiet(`joint -e -oj none -ch $endJnt`);
        }
        // 발가락 끝마디
        if (`checkBox -exists toeChainToggle` && `checkBox -q -v toeChainToggle`) {
            for ($tb in$allToes) {
                string $tName = formatBaseName($tb,$caseType);
                string $endJnt =$tName + "_" + $toeCount +$s;
                if ($toeCount == 1)$endJnt = $tName +$s;
                if (`objExists $endJnt`) catchQuiet(`joint -e -oj none -ch $endJnt`);
            }
        }
    }

    // ==============================================================
    // 4. Preferred Angle 강제 지정
    // ==============================================================
    string $armParts[] = {"UpperArm", "LowerArm", "Hand", "Arm", "ForeArm"};
    string $legParts[] = {"Thigh", "Calf", "Foot", "Ball", "Toe", "UpperLeg", "LowerLeg"};
    string $toeBases[] = {"ToeThumb", "ToeIndex", "ToeMiddle", "ToeRing", "ToePinky"};

    for ($s in$sides) {
        for ($part in$armParts) {
            string $jNameBase = formatBaseName($part,$caseType);
            string $jts[] = `ls ($jNameBase+"*"+$s)`;
            for ($jName in$jts) catchQuiet(`setAttr ($jName + ".preferredAngleY") -90`);
        }
        for ($part in$legParts) {
            string $jNameBase = formatBaseName($part,$caseType);
            string $jts[] = `ls ($jNameBase+"*"+$s)`;
            for ($jName in$jts) catchQuiet(`setAttr ($jName + ".preferredAngleY") -90`);
        }
        if (`checkBox -exists toeChainToggle` && `checkBox -q -v toeChainToggle`) {
            for ($t in$toeBases) {
                string $jNameBase = formatBaseName($t,$caseType);
                string $jts[] = `ls ($jNameBase+"_1"+$s)`;
                if (size($jts) == 0)$jts = `ls ($jNameBase+$s)`; 
                for ($jName in$jts) catchQuiet(`setAttr ($jName + ".preferredAngleY") -90`);
            }
        }
    }
    
    print(">>> Skeleton Build, Mirror, Precision Orient & Set Angles Completed!\n");
}

global proc skeletonBuilderUI() {
    if (`window -exists dynamicSkeletonWin`) deleteUI dynamicSkeletonWin;
    string $winFm, $winTi,$winCt, $winSc,$winBt;
    $winFm = `window -title "Skeleton Builder" -wh 640 1000 dynamicSkeletonWin`;
    $winFm = `formLayout`;
    $winTi = `text -l " SKELETON BUILDER " -al "center" -bgc 0.1 0.2 0.3 -h 35 -fn "boldLabelFont"`;
    $winCt = `columnLayout -adj true -rs 5 -co "both" 10 "mainCtrlBox"`;
        
        rowLayout -nc 4 -cw 1 100 -cw 2 80 -cw 3 80 -cw 4 80;
            text -l " Center Toggles:" -fn "smallBoldLabelFont";
            checkBox -l "Root" -v 1 -cc "refreshFullUI()" rootToggle;
            checkBox -l "COG" -v 1 -cc "refreshFullUI()" cogToggle;
            checkBox -l "Eye" -v 1 -cc "refreshFullUI()" eyeToggle;
        setParent ..;

        rowLayout -nc 8 -cw 1 65 -cw 2 40 -cw 3 85 -cw 4 40 -cw 5 85 -cw 6 40 -cw 7 90 -cw 8 40;
            text -l "Spine:"; intField -min 1 -max 100 -v 5 -w 40 -cc "refreshFullUI()" spineCountField;
            text -l "Neck:"; intField -min 1 -max 100 -v 1 -w 40 -cc "refreshFullUI()" neckCountField;
            text -l "Finger Chains:"; intField -min 1 -max 100 -v 1 -w 40 -cc "refreshFullUI()" fingerSegField;
            checkBox -l "Toe Chains:" -v 1 -cc "refreshFullUI()" toeChainToggle; intField -min 1 -max 100 -v 1 -w 40 -cc "refreshFullUI()" toeSegField;
        setParent ..;
        
        rowLayout -nc 6 -cw 1 70 -cw 2 135 -cw 3 70 -cw 4 135 -cw 5 70 -cw 6 120;
            text -l "Arm Naming:"; optionMenu -w 135 -cc "refreshFullUI()" armNamingEnum; menuItem -l "UpperArm / LowerArm"; menuItem -l "Arm / ForeArm";
            text -l "Leg Naming:"; optionMenu -w 135 -cc "refreshFullUI()" legNamingEnum; menuItem -l "Thigh / Calf"; menuItem -l "UpperLeg / LowerLeg";
            text -l "Case Rule:"; optionMenu -w 120 -cc "refreshFullUI()" caseNamingEnum; menuItem -l "PascalCase"; menuItem -l "camelCase"; menuItem -l "Snake_Case"; menuItem -l "snake_case_lower";
        setParent ..;
        
        rowLayout -nc 6 -cw 1 80 -cw 2 50 -cw 3 80 -cw 4 50 -cw 5 80 -cw 6 50;
            text -l "Arm:"; intField -min 1 -max 100 -v 1 -w 50 -cc "refreshFullUI()" uaSegField;
            text -l "ForeArm:"; intField -min 1 -max 100 -v 1 -w 50 -cc "refreshFullUI()" laSegField;
            text -l "Hand:"; intField -min 1 -max 100 -v 1 -w 50 -cc "refreshFullUI()" hdSegField;
        setParent ..;
        rowLayout -nc 10 -cw 1 65 -cw 2 40 -cw 3 65 -cw 4 40 -cw 5 65 -cw 6 40 -cw 7 65 -cw 8 40 -cw 9 65 -cw 10 40;
            text -l "Thigh:"; intField -min 1 -max 100 -v 1 -w 40 -cc "refreshFullUI()" thSegField;
            text -l "Calf:"; intField -min 1 -max 100 -v 1 -w 40 -cc "refreshFullUI()" caSegField;
            text -l "Foot:"; intField -min 1 -max 100 -v 1 -w 40 -cc "refreshFullUI()" ftSegField;
            checkBox -l "Ball:" -v 1 -cc "refreshFullUI()" ballToggle; intField -min 1 -max 100 -v 1 -w 40 -cc "refreshFullUI()" baSegField;
            text -l "Toe:"; intField -min 1 -max 100 -v 1 -w 40 -cc "refreshFullUI()" toSegField;
        setParent ..;
        rowLayout -nc 4 -cw 1 85 -cw 2 175 -cw 3 85 -cw 4 175;
            checkBox -l "Arm Twist" -v 0 -cc "refreshFullUI()" armTwistToggle; intField -min 1 -max 100 -v 2 -w 50 -cc "refreshFullUI()" armTwistCountField;
            checkBox -l "Leg Twist" -v 0 -cc "refreshFullUI()" legTwistToggle; intField -min 1 -max 100 -v 2 -w 50 -cc "refreshFullUI()" legTwistCountField;
        setParent ..;
    setParent ..;
    $winSc = `scrollLayout -cr true`;
        columnLayout -adj true -rs 2 -co "both" 5 "rowContainer"; setParent ..;
    setParent ..;
    $winBt = `button -l "BUILD DYNAMIC SKELETON" -h 55 -bgc 0.2 0.4 0.3 -c "buildSkeletonFromGuides()"`;
    formLayout -edit -af $winTi "top" 5 -af $winTi "left" 5 -af $winTi "right" 5 -ac $winCt "top" 5 $winTi -af $winCt "left" 5 -af $winCt "right" 5 -af $winBt "bottom" 5 -af $winBt "left" 5 -af $winBt "right" 5 -ac $winSc "top" 5 $winCt -ac$winSc "bottom" 5 $winBt -af$winSc "left" 5 -af $winSc "right" 5 $winFm;
    refreshFullUI();
    showWindow dynamicSkeletonWin;
}

skeletonBuilderUI();"""


# Bone Builder의 실제 원본 MEL 스크립트.
_BONE_BUILDER_ORIGINAL_SCRIPT = """\
// --- 0. Initialization ---
global string $g_dbbChains[]; 
global int $g_dbbCounts[];    
global string $g_dbbState[]; 

clear $g_dbbChains;
clear $g_dbbCounts;

// --- 1. Helper Procedures ---

global proc string dbb_getUniqueName(int $targetIdx) {
    global string $g_dbbChains[];
    string $baseName = $g_dbbChains[$targetIdx];
    int $occurrence = 0;
    for ($i = 0; $i < $targetIdx; $i++) {
        if ($g_dbbChains[$i] == $baseName)$occurrence++;
    }
    if ($occurrence == 0) return$baseName;
    return ($baseName + "_Sub" + ($occurrence + 1));
}

global proc string dbb_safeUIName(string $rawName) {
    return ("dbbCtrl_" + $rawName);
}

global proc dbb_assignSelection(string $uBase, int$count) {
    string $sel[] = `ls -sl -fl`;
    int $numSel = size($sel);
    if ($numSel == 0) {
        warning "No objects selected. Please select guide objects in order.";
        return;
    }
    for ($i = 1; $i <= $count; $i++) {
        string $ctrl = dbb_safeUIName($uBase + "_" + $i + "_guideField");
        if (`textField -exists $ctrl`) {
            if ($i <= $numSel) textField -e -text$sel[$i-1]$ctrl;
        }
    }
}

global proc dbb_toggleFold(string $layout, string$btn) {
    string $safeLayout = dbb_safeUIName($layout);
    int $isManaged = `columnLayout -q -manage $safeLayout`;
    columnLayout -e -manage (!$isManaged)$safeLayout;
    button -e -l ($isManaged ? "▲" : "▼") $btn;
}

global proc dbb_removeChain(int $idx) {
    global string $g_dbbChains[]; global int$g_dbbCounts[];
    string $newChains[]; int$newCounts[];
    for ($i = 0; $i < size($g_dbbChains);$i++) {
        if ($i !=$idx) {
            $newChains[size($newChains)] = $g_dbbChains[$i];
            $newCounts[size($newCounts)] = $g_dbbCounts[$i];
        }
    }
    $g_dbbChains =$newChains; $g_dbbCounts =$newCounts;
    dbb_refreshUI();
}

global proc dbb_addIndex(int $idx) {
    global int $g_dbbCounts[];
    $g_dbbCounts[$idx] = $g_dbbCounts[$idx] + 1;
    dbb_refreshUI();
}

global proc dbb_removeIndex(int $idx) {
    global int $g_dbbCounts[];
    if ($g_dbbCounts[$idx] > 1) {
        $g_dbbCounts[$idx] = $g_dbbCounts[$idx] - 1;
        dbb_refreshUI();
    }
}

// --- 2. Core Procedures ---

global proc string[] dbb_getJointList() {
    global string $g_dbbChains[]; global int$g_dbbCounts[];
    string $list[] = {"None"};
    for ($i=0; $i<size($g_dbbChains);$i++) {
        string $uBase = dbb_getUniqueName($i);
        for ($j=1; $j<=$g_dbbCounts[$i];$j++) { $list[size($list)] = ($uBase + "_" + $j); }
    }
    return stringArrayRemoveDuplicates($list);
}

global proc dbb_toggleSection(string $parentLayout, string $type, string$masterUI) {
    string $safeMaster = dbb_safeUIName($masterUI);
    if (!`checkBox -exists $safeMaster`) return;
    int $val = `checkBox -q -v $safeMaster`;
    string $safeLayout = dbb_safeUIName($parentLayout);
    if (!`columnLayout -exists $safeLayout`) return;
    
    // formLayout 내부의 leftRows 구조로 진입하여 체크박스 제어
    string $formKids[] = `layout -q -ca $safeLayout`;
    if (size($formKids) > 0) {
        string $leftRows =$formKids[0]; // 첫 번째 자식이 leftRows (columnLayout)
        string $rows[] = `columnLayout -q -ca $leftRows`;
        for ($row in$rows) {
            if (`rowLayout -exists $row`) {
                string $ctrls[] = `rowLayout -q -ca $row`;
                if (size($ctrls) >= 4) {
                    if ($type == "create") checkBox -e -v $val$ctrls[0];
                    if ($type == "parent") checkBox -e -v $val$ctrls[3];
                }
            }
        }
    }
}

global proc dbb_createHeader(string $uName, int $idx, string$targetLayout) {
    global int $g_dbbCounts[];
    string $mC = ($uName + "_mCreate_" + $idx);
    string $mP = ($uName + "_mParent_" + $idx);
    string $foldBtn = (dbb_safeUIName($uName + "_foldBtn_" + $idx));
    int $curCount = $g_dbbCounts[$idx];
    
    rowLayout -numberOfColumns 10 
        -cw 1 40 -cw 2 120 -cw 3 53 -cw 4 74 -cw 5 40 -cw 6 140 -cw 7 30 -cw 8 30 -cw 9 45 -cw 10 80;
        
        checkBox -l "" -v 1 -cc ("dbb_toggleSection(\"" + $targetLayout + "\", \"create\", \"" + $mC + "\")") (dbb_safeUIName($mC));
        text -l " Joint" -fn "smallBoldLabelFont" -al "left";
        text -l " Guide Obj" -fn "smallBoldLabelFont" -al "center";
        
        button -l "Select" -w 50 -h 20 -c ("dbb_assignSelection(\"" + $uName + "\", " + $curCount + ")") (dbb_safeUIName($uName + "_selBtn_" + $idx));
        
        checkBox -l "" -v 1 -cc ("dbb_toggleSection(\"" + $targetLayout + "\", \"parent\", \"" + $mP + "\")") (dbb_safeUIName($mP));
        text -l " Parent" -fn "smallBoldLabelFont" -al "left";
        
        button -l "+" -w 25 -h 20 -c ("dbb_addIndex(" + $idx + ")");
        button -l "-" -w 25 -h 20 -c ("dbb_removeIndex(" + $idx + ")");
        button -l "▼" -w 25 -h 20 -c ("dbb_toggleFold(\"" + $targetLayout + "\", \"" + $foldBtn + "\")") $foldBtn;
        button -l "Clear" -w 55 -h 20 -bgc 0.4 0.1 0.1 -c ("dbb_removeChain(" + $idx + ")");
    setParent ..;
}

global proc dbb_refreshUI() {
    if (!`columnLayout -exists dbbRowContainer`) return;
    dbb_saveStates(); 
    setParent dbbRowContainer;
    string $kids[] = `columnLayout -q -ca dbbRowContainer`;
    for ($k in$kids) if (`layout -exists $k` || `control -exists $k`) deleteUI $k;
    
    global string $g_dbbChains[]; global int$g_dbbCounts[];
    string $allJoints[] = dbb_getJointList();

    for ($i=0; $i<size($g_dbbChains);$i++) {
        string $uName = dbb_getUniqueName($i); 
        string $layoutName = ("layout_" + $uName + "_" + $i);
        text -l ("--- Chain: " + $uName + " ---") -h 25 -fn "smallBoldLabelFont" -al "center";
        
        // 1. 최상단 헤더 행 (버튼 포함)
        dbb_createHeader($uName, $i,$layoutName);
        
        // 2. 접었다 펼 수 있는 본문 영역
        columnLayout -adj true -rs 2 (dbb_safeUIName($layoutName));
            
            string $chainForm = `formLayout`;
            
            // [왼쪽 영역] 조인트 리스트 생성
            string $leftRows = `columnLayout -adj true -rs 2`;
            for ($j=1; $j<=$g_dbbCounts[$i];$j++) {
                string $currJnt = ($uName + "_" + $j);
                string $defParent = ($j == 1) ? "None" : ($uName + "_" + ($j-1));
                dbb_createJointRow($currJnt, $defParent,$allJoints);
            }
            setParent ..; // End leftRows
            
            // [오른쪽 영역] Joint Orient 옵션 블록 (요청하신 위치)
            string $rightOptions = `columnLayout -w 150 -rs 3 -co "both" 15`;
                text -l "Joint Orient:" -fn "smallBoldLabelFont" -al "left";
                string $primName = dbb_safeUIName($uName + "_primOrient");
                optionMenu -w 110 $primName;
                    menuItem -l "xyz"; menuItem -l "xzy"; 
                    menuItem -l "yxz"; menuItem -l "yzx"; 
                    menuItem -l "zxy"; menuItem -l "zyx";
                
                separator -st "none" -h 5; // 여백
                
                text -l "Secondary:" -fn "smallBoldLabelFont" -al "left";
                string $secName = dbb_safeUIName($uName + "_secOrient");
                optionMenu -w 110 $secName;
                    menuItem -l "+x"; menuItem -l "-x"; 
                    menuItem -l "+y"; menuItem -l "-y"; 
                    menuItem -l "+z"; menuItem -l "-z";
            setParent ..; // End rightOptions
            
            // 옵션 메뉴 저장값 복구
            string $savedPrim = dbb_getSavedVal(($uName + "_primOrient"), "xyz");
            catchQuiet(`optionMenu -e -v $savedPrim $primName`);
            string $savedSec = dbb_getSavedVal(($uName + "_secOrient"), "+x");
            catchQuiet(`optionMenu -e -v $savedSec $secName`);
            
            // 폼 레이아웃 정렬 (왼쪽에 리스트, 오른쪽에 옵션 부착)
            formLayout -edit
                -af $leftRows "top" 0 -af $leftRows "left" 0 -af $leftRows "bottom" 0
                -ac $rightOptions "left" 5 $leftRows -af $rightOptions "top" 5 -af $rightOptions "right" 0
                $chainForm;
                
            setParent ..; // End chainForm
        setParent ..; // End collapsible layout
        
        separator -h 10 -st "single";
    }
}

global proc dbb_createJointRow(string $name, string $defaultParent, string$parents[]) {
    rowLayout -numberOfColumns 5 -cw 1 40 -cw 2 120 -cw 3 127 -cw 4 40 -cw 5 140;
        int $vCreate = (int)dbb_getSavedVal(($name + "_createToggle"), "1");
        checkBox -l "" -v $vCreate (dbb_safeUIName($name + "_createToggle"));
        text -l $name -al "right" -fn "boldLabelFont";
        
        string $savedGuide = dbb_getSavedVal(($name + "_guideField"), "");
        textField -text $savedGuide -pht "Guide Name" (dbb_safeUIName($name + "_guideField"));
        int $vParent = (int)dbb_getSavedVal(($name + "_parentToggle"), "1");
        checkBox -l "" -v $vParent (dbb_safeUIName($name + "_parentToggle"));
        optionMenu -w 110 (dbb_safeUIName($name + "_parentEnum"));
        for ($p in $parents) menuItem -l$p;
        string $savedP = dbb_getSavedVal(($name + "_parentEnum"), $defaultParent);
        catchQuiet(`optionMenu -e -v $savedP (dbb_safeUIName($name + "_parentEnum"))`);
    setParent ..;
}

// --- 3. State Management ---

global proc dbb_saveStates() {
    global string $g_dbbState[]; clear$g_dbbState;
    string $ctrls[] = `lsUI -controls`;
    for ($c in$ctrls) {
        if (startsWith($c, "dbbCtrl_")) {
            string $raw = `substitute "dbbCtrl_" $c ""`;
            if (`checkBox -exists $c`) $g_dbbState[size($g_dbbState)] = ($raw + "=" + `checkBox -q -v $c`);
            else if (`textField -exists $c`) $g_dbbState[size($g_dbbState)] = ($raw + "=" + `textField -q -text $c`);
            else if (`optionMenu -exists $c`) $g_dbbState[size($g_dbbState)] = ($raw + "=" + `optionMenu -q -v $c`);
        }
    }
}

global proc string dbb_getSavedVal(string $ctrlName, string$default) {
    global string $g_dbbState[];
    for ($item in$g_dbbState) { if (startsWith($item,$ctrlName + "=")) return `substitute ($ctrlName + "=") $item ""`; }
    return $default;
}

// --- 4. Control Procedures ---

global proc dbb_addChain() {
    global string $g_dbbChains[]; global int$g_dbbCounts[];
    $g_dbbChains[size($g_dbbChains)] = `textField -q -text dbbNewNameField`;
    $g_dbbCounts[size($g_dbbCounts)] = `intField -q -v dbbNewCountField`;
    dbb_refreshUI();
}

global proc dbb_clearAll() {
    global string $g_dbbChains[]; global int$g_dbbCounts[];
    clear $g_dbbChains; clear$g_dbbCounts; dbb_refreshUI();
}

global proc dbb_buildBones() {
    string $ctrls[] = `lsUI -controls`; 
    
    // 1. 조인트 생성
    for ($c in$ctrls) {
        if (gmatch($c, "dbbCtrl_*_createToggle") && !gmatch($c, "*_mCreate*")) {
            if (`checkBox -q -v $c`) {
                string $j = `substitute "dbbCtrl_" $c ""`; $j = `substitute "_createToggle" $j ""`;
                string $guide = `textField -q -text (dbb_safeUIName($j + "_guideField"))`;
                if ($guide != "" && `objExists $guide`) { 
                    float $p[] = `xform -q -ws -rp $guide`; select -cl; 
                    joint -p $p[0]$p[1] $p[2] -n$j; 
                }
            }
        }
    }
    
    // 2. 조인트 페어런트
    for ($c in$ctrls) {
        if (gmatch($c, "dbbCtrl_*_parentToggle") && !gmatch($c, "*_mParent*")) {
            if (`checkBox -q -v $c`) {
                string $j = `substitute "dbbCtrl_" $c ""`; $j = `substitute "_parentToggle" $j ""`;
                if (`objExists $j`) {
                    string $p = `optionMenu -q -v (dbb_safeUIName($j + "_parentEnum"))`;
                    if ($p != "None" && `objExists $p`) parent $j$p;
                }
            }
        }
    }
    
    // 3. 체인별 조인트 오리엔트 적용
    global string $g_dbbChains[]; 
    global int $g_dbbCounts[];
    
    for ($i=0; $i<size($g_dbbChains);$i++) {
        string $uName = dbb_getUniqueName($i);
        
        string $primCtrl = dbb_safeUIName($uName + "_primOrient");
        string $secCtrl = dbb_safeUIName($uName + "_secOrient");
        
        if (`optionMenu -exists $primCtrl` && `optionMenu -exists $secCtrl`) {
            string $primOrient = `optionMenu -q -v $primCtrl`;
            string $secOrientRaw = `optionMenu -q -v $secCtrl`;
            
            string $secOrientFlag = "";
            if ($secOrientRaw == "+x") $secOrientFlag = "xup";
            else if ($secOrientRaw == "-x") $secOrientFlag = "xdown";
            else if ($secOrientRaw == "+y") $secOrientFlag = "yup";
            else if ($secOrientRaw == "-y") $secOrientFlag = "ydown";
            else if ($secOrientRaw == "+z") $secOrientFlag = "zup";
            else if ($secOrientRaw == "-z") $secOrientFlag = "zdown";
            
            for ($j=1; $j<=$g_dbbCounts[$i];$j++) {
                string $jnt = $uName + "_" + $j;
                if (`objExists $jnt`) {
                    string $children[] = `listRelatives -c -type "joint" $jnt`;
                    if (size($children) > 0) {
                        catchQuiet(`joint -e -oj $primOrient -secondaryAxisOrient $secOrientFlag -zso $jnt`);
                    } else {
                        catchQuiet(`joint -e -oj none -zso $jnt`);
                    }
                }
            }
        }
    }
}

// --- 5. Main UI ---

global proc boneBuilderUI() {
    if (`window -exists dynamicBoneWin`) deleteUI dynamicBoneWin;
    window -title "Bone Builder" -wh 660 950 dynamicBoneWin;
    string $fm = `formLayout`;
    string $ti = `text -l " BONE BUILDER " -al "center" -bgc 0.15 0.2 0.3 -h 40 -fn "boldLabelFont"`;
    
    string $ct = `columnLayout -adj true -rs 5 -co "both" 10 "mainCtrlBox"`;
        rowLayout -nc 5 -cw 1 85 -cw 2 120 -cw 3 60 -cw 4 60 -cw 5 100;
            text -l "Chain Name:"; textField -text "Chain_A" dbbNewNameField;
            text -l "Count:"; intField -v 5 -min 1 dbbNewCountField;
            button -l "Add Chain" -c "dbb_addChain()";
        setParent ..;
        button -l "Clear All" -bgc 0.3 0.1 0.1 -c "dbb_clearAll()";
    setParent ..;
    
    string $sc = `scrollLayout -cr true`;
        columnLayout -adj true -rs 2 -co "both" 5 "dbbRowContainer"; setParent ..;
    setParent ..;
    string $bt = `button -l "BUILD BONES FROM GUIDES" -h 55 -bgc 0.2 0.4 0.3 -c "dbb_buildBones()"`;
    
    formLayout -edit 
        -af $ti "top" 5 -af $ti "left" 5 -af $ti "right" 5 
        -ac $ct "top" 10 $ti -af $ct "left" 5 -af $ct "right" 5 
        -af $bt "bottom" 5 -af $bt "left" 5 -af $bt "right" 5 
        -ac $sc "top" 10 $ct -ac $sc "bottom" 10 $bt -af $sc "left" 5 -af $sc "right" 5 
    $fm;
    showWindow dynamicBoneWin;
}

boneBuilderUI();"""


_SKELETON_IMPORTER_ORIGINAL_SCRIPT = """\
// ==========================================
// Procedural Skeleton Importer UI (Ultimate)
// ==========================================

// --- Naming Convention Helper ---
global proc string formatBaseName(string $baseRaw, string$caseType) {
    string $words[];
    string $parts[] = stringToStringArray($baseRaw, "_"); 
    
    for ($p in$parts) {
        if ($p == "UpperArm") { $words[size($words)] = "Upper"; $words[size($words)] = "Arm"; }
        else if ($p == "LowerArm") { $words[size($words)] = "Lower"; $words[size($words)] = "Arm"; }
        else { $words[size($words)] =$p; }
    }

    string $res = "";
    if ($caseType == "PascalCase") {
        for ($w in$words) {
            if ($w == "COG") $res += "COG";
            else $res += (toupper(`substring $w 1 1`) + tolower(`substring $w 2 (size($w))`));
        }
    } else if ($caseType == "camelCase") {
        for ($i=0; $i<size($words);$i++) {
            string $w = $words[$i];
            if ($i == 0) {
                if ($w == "COG") $res += "cog";
                else $res += tolower($w);
            } else {
                if ($w == "COG") $res += "COG";
                else $res += (toupper(`substring $w 1 1`) + tolower(`substring $w 2 (size($w))`));
            }
        }
    } else if ($caseType == "Snake_Case") {
        for ($i=0; $i<size($words);$i++) {
            string $w = $words[$i];
            if ($i > 0)$res += "_";
            if ($w == "COG") $res += "COG";
            else $res += (toupper(`substring $w 1 1`) + tolower(`substring $w 2 (size($w))`));
        }
    } else if ($caseType == "snake_case_lower") {
        for ($i=0; $i<size($words);$i++) {
            string $w = $words[$i];
            if ($i > 0)$res += "_";
            if ($w == "COG") $res += "cog";
            else $res += tolower($w);
        }
    } else {
        return $baseRaw;
    }
    return $res;
}


// --- STEP 1: L Only Skeleton Import ---
global proc executeSkeletonImport() {
    int $useRoot = `checkBox -q -v imp_root`;
    int $useCOG  = `checkBox -q -v imp_cog`;
    int $useEye  = `checkBox -q -v imp_eye`;
    int $spines  = `intSliderGrp -q -v imp_spine`;
    int $necks   = `intSliderGrp -q -v imp_neck`;
    
    int $fingers = `intSliderGrp -q -v imp_finger`;
    int $toes    = `intSliderGrp -q -v imp_toe_seg`;
    
    int $useBall      = `checkBox -q -v imp_ball`;
    int $useToeChains = `checkBox -q -v imp_toe_chains`;
    
    string $caseType = `optionMenu -q -v caseNamingEnum`;
    float $cogY = 65.0; 
    
    select -cl;
    string $parent = "";
    string $topJoint = ""; 
    
    if ($useRoot) {
        select -cl; 
        string $nRoot = formatBaseName("Root", $caseType);
        string $jnt = `joint -p 0 0 0 -n $nRoot`;
        $parent =$jnt;
        $topJoint =$jnt;
    }
    
    string $pelvis = "";
    string $spineParent = "";
    
    if ($useCOG) {
        select -cl; 
        string $nCOG = formatBaseName("COG", $caseType);
        string $cog = `joint -p 0 $cogY 0 -n $nCOG`;
        if ($parent != "") parent $cog$parent;
        if ($topJoint == "") $topJoint =$cog;
        
        select -cl;
        string $nPelvis = formatBaseName("Pelvis", $caseType);$pelvis = `joint -p 0 $cogY 0 -n $nPelvis`;
        parent $pelvis$cog;
        
        $spineParent =$cog;
    } else {
        select -cl; 
        string $nPelvis = formatBaseName("Pelvis", $caseType);$pelvis = `joint -p 0 $cogY 0 -n $nPelvis`;
        if ($parent != "") parent $pelvis$parent;
        if ($topJoint == "") $topJoint =$pelvis;
        
        $spineParent =$pelvis;
    }
    
    string $lastSpine =$spineParent;
    float $curY =$cogY;
    string $nSpine = formatBaseName("Spine", $caseType);
    for ($i = 1; $i <=$spines; $i++) {$curY += 6.0;
        select -cl;
        string $spine = `joint -p 0 $curY 0 -n ($nSpine + "_" + $i)`;
        parent $spine$lastSpine;
        $lastSpine =$spine;
    }
    
    string $lastNeck =$lastSpine;
    string $nNeck = formatBaseName("Neck", $caseType);
    for ($i = 1; $i <=$necks; $i++) {$curY += 4.0;
        select -cl;
        string $neck = `joint -p 0 $curY 0 -n ($nNeck + "_" + $i)`;
        parent $neck$lastNeck;
        $lastNeck =$neck;
    }
    
    $curY += 5.0;
    select -cl;
    string $nHead = formatBaseName("Head", $caseType);
    string $head = `joint -p 0 $curY 0 -n $nHead`;
    parent $head$lastNeck;
    
    if ($useEye) {
        select -cl;
        string $nEye = formatBaseName("Eye", $caseType);
        string $eye = `joint -p 3 ($curY + 5) 5 -n ($nEye + "_L")`;
        parent $eye$head;
    }
    
    float $armY = $cogY + ($spines * 6.0) - 2.0; 
    string $nClav = formatBaseName("Clavicle", $caseType);
    string $nUpArm = formatBaseName("UpperArm", $caseType);
    string $nLoArm = formatBaseName("LowerArm", $caseType);
    string $nHand = formatBaseName("Hand", $caseType);
    
    select -cl; string $clavicle = `joint -p 4 $armY 0 -n ($nClav + "_L")`; parent $clavicle$lastSpine;
    select -cl; string $upperArm = `joint -p 15 $armY -1 -n ($nUpArm + "_L")`; parent $upperArm$clavicle;
    select -cl; string $lowerArm = `joint -p 30 $armY -3 -n ($nLoArm + "_L")`; parent $lowerArm$upperArm;
    select -cl; string $hand     = `joint -p 45 $armY -3 -n ($nHand + "_L")`; parent $hand$lowerArm;
    
    string $fNames[] = {"Thumb", "Index", "Middle", "Ring", "Pinky"};
    float $fOffsets[] = {2, 0, -1, -2, -3}; 
    
    for ($f = 0; $f < 5; $f++) {
        string $lastF =$hand;
        string $nFing = formatBaseName($fNames[$f],$caseType);
        for ($i = 1; $i <= $fingers; $i++) {
            float $posZ = -3 + $fOffsets[$f];
            float $posX = 45 + ($i * 2.5); 
            select -cl;
            string $fJnt = `joint -p $posX $armY $posZ -n ($nFing + "_" + $i + "_L")`;
            parent $fJnt$lastF;
            $lastF =$fJnt;
        }
    }
    
    float $thighY =$cogY - 5.0;
    float $footY  = 10.0;
    float $calfY  =$footY + (($thighY -$footY) * 0.5); 
    
    string $nThigh = formatBaseName("Thigh", $caseType);
    string $nCalf = formatBaseName("Calf", $caseType);
    string $nFoot = formatBaseName("Foot", $caseType);
    
    select -cl; string $thigh = `joint -p 8 $thighY 0 -n ($nThigh + "_L")`; parent $thigh$pelvis;
    select -cl; string $calf  = `joint -p 8 $calfY 2 -n ($nCalf + "_L")`; parent $calf$thigh;
    select -cl; string $foot  = `joint -p 8 $footY -5 -n ($nFoot + "_L")`; parent $foot$calf;
    
    string $lastFootParent =$foot;
    
    if ($useBall) {
        select -cl; 
        string $nBall = formatBaseName("Ball", $caseType);
        string $ball = `joint -p 8 3 8 -n ($nBall + "_L")`;
        parent $ball$lastFootParent;
        $lastFootParent =$ball;
    }
    
    // [업데이트] 단일 Toe Joint 조건 없이 무조건 생성
    select -cl; 
    string $nToe = formatBaseName("Toe", $caseType);
    string $toe = `joint -p 8 3 15 -n ($nToe + "_L")`;
    parent $toe$lastFootParent;
    
    // 5갈래 Toe Chains 생성 (옵션)
    if ($useToeChains) {
        string $tNames[] = {"ToeThumb", "ToeIndex", "ToeMiddle", "ToeRing", "ToePinky"};
        float $tOffsetsX[] = {-2, -1, 0, 1, 2}; 
        
        for ($t = 0; $t < 5; $t++) {
            string $lastT =$lastFootParent;
            string $nToeChain = formatBaseName($tNames[$t],$caseType);
            for ($i = 1; $i <= $toes; $i++) {
                float $posX = 8 + $tOffsetsX[$t];
                float $posY = 3; 
                float $posZ = 8 + ($i * 3.5);
                select -cl;
                string $tJnt = `joint -p $posX $posY $posZ -n ($nToeChain + "_" + $i + "_L")`;
                parent $tJnt$lastT;
                $lastT =$tJnt;
            }
        }
    }
    
    if (`objExists "GlobalScale_CTRL"`) delete "GlobalScale_CTRL";
    if (`objExists "root"`) delete "root";
    
    string $circle[] = `circle -c 0 0 0 -nr 0 1 0 -r 50 -ch 0 -n "root"`;
    string $globalScale = `rename $circle[0] "GlobalScale_CTRL"`;
    
    if ($topJoint != "") {
        if (`objExists $topJoint`) {
            parent $topJoint$globalScale;
        }
    }
    
    print(">>> 1. Skeleton (L) Import Completed! Resize 'GlobalScale_CTRL' curve now.\n");
}

// --- Sub-functions for Finalize Step ---
global proc freezeImportedSkeleton() {
    if (`objExists "GlobalScale_CTRL"`) {
        select -r "GlobalScale_CTRL";
        catchQuiet(`makeIdentity -apply true -t 1 -r 1 -s 1 -n 0 -pn 1`);
        
        string $kids[] = `listRelatives -c "GlobalScale_CTRL"`;
        if (size($kids) > 0) catchQuiet(`parent -w $kids`);
        catchQuiet(`delete "GlobalScale_CTRL"`);
        
    } else {
        warning "GlobalScale_CTRL 오브젝트를 찾을 수 없습니다!";
    }
}

global proc mirrorSkeletonLtoR() {
    string $caseType = `optionMenu -q -v caseNamingEnum`;
    string $lRoots[];
    $lRoots[0] = formatBaseName("Clavicle", $caseType) + "_L";
    $lRoots[1] = formatBaseName("Thigh", $caseType) + "_L";
    $lRoots[2] = formatBaseName("Eye", $caseType) + "_L";
    
    for ($r in$lRoots) {
        if (`objExists $r`) {
            catchQuiet(`mirrorJoint -mirrorYZ -mirrorBehavior -searchReplace "_L" "_R" $r`);
        }
    }
}

global proc orientImportedSkeleton() {
    string $caseType = `optionMenu -q -v caseNamingEnum`;
    
    int $fingerCount = `intSliderGrp -q -v imp_finger`; 
    int $toeCount    = `intSliderGrp -q -v imp_toe_seg`;
    
    string $nRoot   = formatBaseName("Root", $caseType);
    string $nCOG    = formatBaseName("COG", $caseType);
    string $nPelvis = formatBaseName("Pelvis", $caseType);
    string $nSpine1 = formatBaseName("Spine", $caseType) + "_1";
    string $nHead   = formatBaseName("Head", $caseType);
    string $nEye    = formatBaseName("Eye", $caseType);
    
    string $nClav   = formatBaseName("Clavicle", $caseType);
    string $nHand   = formatBaseName("Hand", $caseType);
    string $nIndex  = formatBaseName("Index", $caseType) + "_1";
    string $nMiddle = formatBaseName("Middle", $caseType) + "_1";
    string $nRing   = formatBaseName("Ring", $caseType) + "_1";
    string $nPinky  = formatBaseName("Pinky", $caseType) + "_1";
    string $nThumb  = formatBaseName("Thumb", $caseType) + "_1";
    
    string $nThigh  = formatBaseName("Thigh", $caseType);
    string $nSingleToe = formatBaseName("Toe", $caseType); 

    // 1. Root 트릭 적용
    if (`objExists $nRoot`) {
        string $target = "";
        if (`objExists $nCOG`) $target =$nCOG;
        else if (`objExists $nPelvis`) $target =$nPelvis;
        
        if ($target != "") {
            string $dup[] = `duplicate $target`;
            catchQuiet(`parent -w $target`);
            catchQuiet(`joint -e -oj zxy -secondaryAxisOrient ydown -ch -zso $nRoot`);
            catchQuiet(`delete $dup[0]`);
            catchQuiet(`parent $target $nRoot`);
        } else {
            catchQuiet(`joint -e -oj zxy -secondaryAxisOrient ydown -ch -zso $nRoot`);
        }
    }

    // 2. 일반화 규칙 (Center)
    if (`objExists $nPelvis`) catchQuiet(`joint -e -oj none $nPelvis`);
    if (`objExists $nSpine1`) catchQuiet(`joint -e -oj yxz -secondaryAxisOrient xup -ch -zso $nSpine1`);
    if (`objExists $nHead`) catchQuiet(`joint -e -oj none $nHead`);
    if (`objExists ($nEye + "_L")`) catchQuiet(`joint -e -oj none ($nEye + "_L")`);
    if (`objExists ($nEye + "_R")`) catchQuiet(`joint -e -oj none ($nEye + "_R")`);

    // 3. 팔 & 손가락 (L)
    if (`objExists ($nClav + "_L")`) catchQuiet(`joint -e -oj xyz -secondaryAxisOrient yup -ch -zso ($nClav + "_L")`);
    if (`objExists ($nHand + "_L")`) catchQuiet(`joint -e -oj none ($nHand + "_L")`);
    
    string $fingL[] = {($nIndex + "_L"), ($nMiddle + "_L"), ($nRing + "_L"), ($nPinky + "_L")};
    for ($f in$fingL) if (`objExists $f`) catchQuiet(`joint -e -oj xyz -secondaryAxisOrient zup -ch -zso $f`);
    if (`objExists ($nThumb + "_L")`) catchQuiet(`joint -e -oj xyz -secondaryAxisOrient ydown -ch -zso ($nThumb + "_L")`);

    // 4. 팔 & 손가락 (R)
    string $nIndexR = formatBaseName("Index", $caseType) + "_1_R";
    string $nMiddleR = formatBaseName("Middle", $caseType) + "_1_R";
    string $nRingR = formatBaseName("Ring", $caseType) + "_1_R";
    string $nPinkyR = formatBaseName("Pinky", $caseType) + "_1_R";
    string $nThumbR = formatBaseName("Thumb", $caseType) + "_1_R";

    if (`objExists ($nClav + "_R")`) catchQuiet(`joint -e -oj xyz -secondaryAxisOrient ydown -ch -zso ($nClav + "_R")`);
    if (`objExists ($nHand + "_R")`) catchQuiet(`joint -e -oj none ($nHand + "_R")`);
    
    string $fingR[] = {$nIndexR,$nMiddleR, $nRingR,$nPinkyR};
    for ($f in$fingR) if (`objExists $f`) catchQuiet(`joint -e -oj xyz -secondaryAxisOrient zdown -ch -zso $f`);
    if (`objExists $nThumbR`) catchQuiet(`joint -e -oj xyz -secondaryAxisOrient yup -ch -zso $nThumbR`);

    // 5. 다리 (L & R 동일)
    string $sides[] = {"_L", "_R"};
    for ($s in$sides) {
        if (`objExists ($nThigh + $s)`) catchQuiet(`joint -e -oj xyz -secondaryAxisOrient xdown -ch -zso ($nThigh + $s)`);
    }
    
    // 6. 단일 Toe Joint 오리엔트
    for ($s in$sides) {
        if (`objExists ($nSingleToe + $s)`) catchQuiet(`joint -e -oj none -ch ($nSingleToe + $s)`);
    }

    // 7. 손가락/발가락 끝 마디 (End Joints) none 처리
    string $allFingers[] = {"Thumb", "Index", "Middle", "Ring", "Pinky"};
    string $allToes[] = {"ToeThumb", "ToeIndex", "ToeMiddle", "ToeRing", "ToePinky"};
    
    for ($s in$sides) {
        for ($fBase in$allFingers) {
            string $fName = formatBaseName($fBase,$caseType);
            string $endJnt =$fName + "_" + $fingerCount +$s;
            if (`objExists $endJnt`) catchQuiet(`joint -e -oj none -ch $endJnt`);
        }
        for ($tBase in$allToes) {
            string $tName = formatBaseName($tBase,$caseType);
            string $endJnt =$tName + "_" + $toeCount +$s;
            if (`objExists $endJnt`) catchQuiet(`joint -e -oj none -ch $endJnt`);
        }
    }
}

// --- Preferred Angle 강제 지정 ---
global proc setPreferredAngles() {
    string $caseType = `optionMenu -q -v caseNamingEnum`;
    string $sides[] = {"_L", "_R"};
    
    string $armParts[] = {"UpperArm", "LowerArm", "Hand"};
    string $legParts[] = {"Thigh", "Calf", "Foot", "Ball", "Toe"}; 
    string $toeBases[] = {"ToeThumb", "ToeIndex", "ToeMiddle", "ToeRing", "ToePinky"};
    
    for ($s in$sides) {
        for ($part in$armParts) {
            string $jName = formatBaseName($part, $caseType) +$s;
            if (`objExists $jName`) catchQuiet(`setAttr ($jName + ".preferredAngleY") -90`);
        }
        for ($part in$legParts) {
            string $jName = formatBaseName($part, $caseType) +$s;
            if (`objExists $jName`) catchQuiet(`setAttr ($jName + ".preferredAngleY") -90`);
        }
        for ($t in$toeBases) {
            string $jName = formatBaseName($t, $caseType) + "_1" + $s;
            if (`objExists $jName`) catchQuiet(`setAttr ($jName + ".preferredAngleY") -90`);
        }
    }
}

// --- STEP 2: Unified Finalize Action ---
global proc finalizeSkeleton() {
    freezeImportedSkeleton();
    mirrorSkeletonLtoR();
    orientImportedSkeleton();
    setPreferredAngles();
    print(">>> 2. Skeleton Finalized! (Freeze & Cleanup -> Mirror -> Precision Orient -> Set Preferred Angles)\n");
}


// --- UI Builder ---
global proc skeletonImporterUI() {
    if (`window -exists skelImportWin`) deleteUI skelImportWin;
    
    window -title "Skeleton Importer" -wh 340 500 -s false skelImportWin;
    columnLayout -adj true -rs 8 -m 10;
        
        text -l "--- Center Settings ---" -fn "boldLabelFont" -al "center" -bgc 0.2 0.2 0.25 -h 25;
        rowLayout -nc 3 -cw 1 100 -cw 2 100 -cw 3 100;
            checkBox -l "Root" -v 1 imp_root;
            checkBox -l "COG" -v 1 imp_cog;
            checkBox -l "Eye" -v 1 imp_eye;
        setParent ..;
        
        separator -st "in";
        text -l "--- Spine & Neck ---" -fn "boldLabelFont" -al "center" -bgc 0.2 0.2 0.25 -h 25;
        intSliderGrp -l "Spine Count:" -f true -min 1 -max 10 -v 5 -cw 1 100 -cw 2 40 imp_spine;
        intSliderGrp -l "Neck Count:" -f true -min 1 -max 5 -v 1 -cw 1 100 -cw 2 40 imp_neck;
        
        separator -st "in";
        text -l "--- Limbs & Naming ---" -fn "boldLabelFont" -al "center" -bgc 0.2 0.2 0.25 -h 25;
        intSliderGrp -l "Finger Segments:" -f true -min 1 -max 5 -v 3 -cw 1 100 -cw 2 40 imp_finger;
        intSliderGrp -l "Toe Segments:" -f true -min 1 -max 5 -v 3 -cw 1 100 -cw 2 40 imp_toe_seg;
        
        // [업데이트] Single Toe 체크박스 제거
        rowLayout -nc 2 -cw 1 150 -cw 2 150;
            checkBox -l "Ball Joint" -v 1 imp_ball;
            checkBox -l "Toe Chains" -v 0 imp_toe_chains;
        setParent ..;
        
        rowLayout -nc 2 -cw 1 100 -cw 2 150;
            text -l "Naming Rule:" -al "right";
            optionMenu -w 140 caseNamingEnum; 
                menuItem -l "PascalCase"; 
                menuItem -l "camelCase"; 
                menuItem -l "Snake_Case"; 
                menuItem -l "snake_case_lower";
        setParent ..;
        
        // 2단계 액션 통합 파트
        separator -h 15 -st "none";
        text -l "--- Action Steps ---" -fn "boldLabelFont" -al "center" -bgc 0.25 0.2 0.2 -h 25;
        
        rowLayout -nc 2 -cw 1 155 -cw 2 155;
            button -l "1. IMPORT (L Only)" -h 40 -w 155 -bgc 0.2 0.3 0.2 -c "executeSkeletonImport()";
            button -l "2. FINALIZE SKELETON" -h 40 -w 155 -bgc 0.3 0.3 0.4 -ann "Freeze & Cleanup -> Mirror -> Orient -> Set Angles" -c "finalizeSkeleton()";
        setParent ..;
        
    showWindow skelImportWin;
}

skeletonImporterUI();"""


_HEAD_LATTICE_DEFORM_ORIGINAL_SCRIPT = """\
global proc buildHeadLatticeDeformer() {
    // =====================================================================
    // 1. 유저 설정 영역 (입맛에 맞게 변경하세요)
    // =====================================================================
    int $start = 10;
    string $rootCtrl = "root_CTRL";
    string $headCtrl = "head_CTRL";
    string $globalScaleAttr = "Global_Scale"; 
    
    // 디폼 모드 설정 (1 = 4개의 기둥 분할 모드, 2 = 1개의 중앙 축 모드)
    int $deformMode = 2; 

    // 컨트롤러 개수 설정 (2 = Bottom/Top, 3 = Bottom/Mid/Top)
    int $ctrlCount = 3; 
    
    // Spline IK Roll(트위스트) 연결 축 설정 (1 = rotateX, 2 = rotateY, 3 = rotateZ)
    int $rollAxis = 2; 
    
    // 설정값 검증
    if ($deformMode != 1) { if ($deformMode != 2) { error "에러: 디폼 모드는 1 또는 2만 가능합니다."; } }
    if ($ctrlCount != 2) { if ($ctrlCount != 3) { error "에러: 컨트롤러 개수는 2 또는 3만 가능합니다."; } }
    if ($rollAxis < 1) { error "에러: Roll 축 설정은 1, 2, 3 중에 선택해주세요."; }
    if ($rollAxis > 3) { error "에러: Roll 축 설정은 1, 2, 3 중에 선택해주세요."; }

    // Roll 속성에 사용할 속성명 결정
    string $rotAttr = "rotateY";
    if ($rollAxis == 1) {$rotAttr = "rotateX"; }
    else if ($rollAxis == 2) {$rotAttr = "rotateY"; }
    else if ($rollAxis == 3) {$rotAttr = "rotateZ"; }

    // =====================================================================
    // 2. 선택한 메쉬 기반 기본 세팅
    // =====================================================================
    string $sel[] = `ls -sl`;
    if (size($sel) == 0) {
        error "에러: 라티스를 적용할 메쉬(들)를 먼저 선택해주세요!";
    }
    string $prefix =$sel[0]; 

    // [NEW] 라티스(Lattice) 분할 개수 동적 적용
    select -r $sel;
    string $latNodes[] = `lattice -divisions 2 $start 2 -objectCentered true -outsideLattice 1`;
    string $lat = `rename $latNodes[1] ($prefix + "_lattice")`;
    string $base = `rename $latNodes[2] ($prefix + "_Base")`;
    
    // 라티스 바운딩 박스(크기) 측정
    float $bb[] = `xform -q -ws -bb $lat`;
    float $midX = ($bb[0] +$bb[3]) / 2.0;
    float $midZ = ($bb[2] +$bb[5]) / 2.0;
    float $minY =$bb[1];
    float $maxY =$bb[4];
    float $stepY = ($maxY - $minY) / ($start - 1.0);

    // 공통 그룹 미리 생성
    string $grpBindSkin = `group -em -n ($prefix + "_lattice_curve_BindSkin_offset")`;
    string $grpCurveOff = `group -em -n ($prefix + "_lattice_curve_offset")`;
    string $grpIKOff = `group -em -n ($prefix + "_lattice_IK_offset")`;
    string $deformCtrlGrp = `group -em -n ($prefix + "_Head_deform_CTRL_grp")`;

    // S&S 속성 추가 (Enum 형태)
    if (!`attributeExists "Head_Deform_SS" $headCtrl`) {
        addAttr -ln "Head_Deform_SS" -at "enum" -enumName "Both:Stretch:Squash" -k true $headCtrl;
    }
    if (!`attributeExists "Head_Deform_SS_Intensity" $headCtrl`) {
        addAttr -ln "Head_Deform_SS_Intensity" -at "double" -min 0 -max 1 -dv 1.0 -k true $headCtrl;
    }

    // 컨트롤러 정보를 담을 배열 선언
    string $deformCtrls[];
    string $deformSDKs[];
    string $deformOffsets[];

    // [NEW] 중앙 조인트 인덱스 동적 계산
    int $midJnt = ($start + 1) / 2;

    // =====================================================================
    // [MODE 1] 4-Pillar (4기둥 비대칭 제어) 로직
    // =====================================================================
    if ($deformMode == 1) {
        for ($j = 0; $j < 4; $j++) {
            string $CVcmd = "curve -d 1 "; 
            for ($k = 0; $k <$start; $k++) {$CVcmd += ("-p " + rand(-10,10) + " " + rand(-10,10) + " " + rand(-10,10) + " ");
            }    
            string $createdCurve = `eval($CVcmd)`;
            string $curveName = `rename $createdCurve ($prefix + "_curve_" + $j)`;
            for ($i = 0; $i < $start; $i++) {
                select -r ($curveName + ".cv[" + $i + "]");
                string $cls[] = `cluster`; rename $cls[1] ($prefix + "_curveClu_" + $j + "_" + $i);
            }
        }

        for ($i = 0; $i < 2; $i++) {
            for ($j = 0; $j < 2; $j++) {
                for ($k = 0; $k < $start; $k++) {
                    select -r ($lat + ".pt[" + $i + "][" + $k + "][" + $j + "]");
                    string $latCls[] = `cluster`; rename $latCls[1] ($prefix + "_latticeClu_" + $i + $k +$j); 
                }    
            }  
        }

        for ($j = 0; $j < 4; $j++) {
            for ($i = 0; $i < $start; $i++) {
                float $frontF = 0; float$backF = 0;        
                if ($j == 0) {$frontF = 0; $backF = 0; } else if ($j == 1) { $frontF = 1; $backF = 0; } else if ($j == 2) {$frontF = 0; $backF = 1; } else if ($j == 3) { $frontF = 1; $backF = 1; }
                matchTransform ($prefix + "_curveClu_" + $j + "_" + $i) ($prefix + "_latticeClu_" + $frontF + $i +$backF);
            }
        }

        for ($j = 0; $j < 4; $j++) {
            string $dup[] = `duplicate -rr ($prefix + "_curve_" + $j)`;
            rename $dup[0] ($prefix + "_lattice_curve_" + $j);
            delete ($prefix + "_curve_" + $j);
        }

        for ($i = 0; $i < 2; $i++) {
            for ($j = 0; $j < 2; $j++) {
                string $FB = ($j == 0) ? "back" : "front"; string $LR = ($i == 0) ? "right" : "left";
                select -cl; string $jnts[];
                for ($a = 0; $a < $start; $a++) {
                    $jnts[$a] = `joint -p 0 ($a*2) 0`;
                    setAttr ($jnts[$a] + ".jointOrientX") 0; setAttr ($jnts[$a] + ".jointOrientY") 0; setAttr ($jnts[$a] + ".jointOrientZ") 0;
                }
                select -cl;
                for ($a = 0; $a < $start; $a++) {
                    string $jName = `rename $jnts[$a] ($prefix + "_lattice_curve_" + $FB + "_" + $LR + "_" + ($a+1))`; 
                    matchTransform $jName ($prefix + "_latticeClu_" + $i + $a +$j);
                }    
            }  
        }

        for ($i = 0; $i < 2; $i++) { for ($j = 0; $j < 2; $j++) { for ($k = 0; $k < $start; $k++) { delete ($prefix + "_latticeClu_" + $i + $k +$j); } } }
        string $selJnts[] = `ls ($prefix + "_lattice_curve_*_*_*")`;
        for ($each in $selJnts) { makeIdentity -apply true -t 0 -r 1 -s 0 -n 0 -pn 1$each; }

        for ($i = 0; $i < 2; $i++) {
            for ($j = 0; $j < 2; $j++) {
                string $FB = ($j == 0) ? "back" : "front"; string $LR = ($i == 0) ? "right" : "left";
                select -cl;
                for ($L = 0; $L < $ctrlCount; $L++) {
                    string $bj = `joint -p 0 $L 0 -n ($prefix + "_lattice_curve_BindSkin_" + $FB + "_" + $LR + "_" + ($L+1))`; 
                    select -cl;
                    // [NEW] BindSkin 조인트 타겟 인덱스 동적 계산
                    int $targetIkJn = ($ctrlCount == 2) ? (($L == 0) ? 1 :$start) : (($L == 0) ? 1 : (($L == 1) ? $midJnt :$start));
                    matchTransform $bj ($prefix + "_lattice_curve_" + $FB + "_" + $LR + "_" + $targetIkJn);
                    parent $bj$grpBindSkin;
                }
            }  
        }

        // [NEW] 4기둥 라티스 SkinCluster 동적 연결
        string $latSkinCmd1 = "skinCluster -toSelectedBones -bm 0 -sm 0 -nw 1 -wd 0 -omi true -rui false ";
        for ($s = 1; $s <=$start; $s++) {$latSkinCmd1 += ($prefix + "_lattice_curve_front_right_" + $s + " ");
            $latSkinCmd1 += ($prefix + "_lattice_curve_front_left_" + $s + " ");
            $latSkinCmd1 += ($prefix + "_lattice_curve_back_right_" + $s + " ");
            $latSkinCmd1 += ($prefix + "_lattice_curve_back_left_" + $s + " ");
        }
        $latSkinCmd1 +=$lat;
        string $latticeSkin[] = `eval $latSkinCmd1`;
        string $skinName = `rename $latticeSkin[0] ($prefix + "_skinCluster_head_lattice")`;
        
        string $latPoses[] = `listConnections -type "dagPose" $skinName`;
        if (size($latPoses) > 0) { rename $latPoses[0] ($prefix + "_lattice_bindPose"); }

        string $corners[] = {"back_right", "back_left", "front_right", "front_left"};
        int $c_i[] = {0, 1, 0, 1}; int$c_j[] = {0, 0, 1, 1}; 
        for($c=0; $c<4; $c++) {
            // [NEW] 5로 고정되어 있던 부분 $start로 변경
            for($k=0; $k<$start; $k++) {
                string $pt = $lat + ".pt[" + $c_i[$c] + "][" + $k + "][" + $c_j[$c] + "]";
                string $jnt = $prefix + "_lattice_curve_" + $corners[$c] + "_" + ($k+1);
                skinPercent -tv $jnt 1 $skinName$pt;
            }
        }

        // [NEW] 컨트롤러 타겟 조인트 번호 동적 계산
        int $targetJoints[];
        if ($ctrlCount == 2) {$targetJoints[0] = 1; $targetJoints[1] =$start; } 
        else { $targetJoints[0] = 1; $targetJoints[1] =$midJnt; $targetJoints[2] =$start; }
        
        for ($L = 0; $L < $ctrlCount; $L++) {
            int $jn = $targetJoints[$L];
            float $pFL[] = `xform -q -ws -t ($prefix + "_lattice_curve_front_left_" + $jn)`;
            float $pFR[] = `xform -q -ws -t ($prefix + "_lattice_curve_front_right_" + $jn)`;
            float $pBR[] = `xform -q -ws -t ($prefix + "_lattice_curve_back_right_" + $jn)`;
            float $pBL[] = `xform -q -ws -t ($prefix + "_lattice_curve_back_left_" + $jn)`;
            
            string $crv = `curve -d 1 -p $pFL[0] $pFL[1] $pFL[2] -p $pFR[0] $pFR[1] $pFR[2] -p $pBR[0] $pBR[1] $pBR[2] -p $pBL[0] $pBL[1] $pBL[2] -p $pFL[0] $pFL[1] $pFL[2] -p $pFR[0] $pFR[1] $pFR[2] -p $pBR[0] $pBR[1] $pBR[2] -p $pBL[0] $pBL[1] $pBL[2] -p $pFL[0] $pFL[1] $pFL[2]`;
            string $ctrlName = `rename $crv ($prefix + "_Head_deform_CTRL_" + ($L+1))`;
            xform -cp $ctrlName; scale -r 1.25 1.25 1.25 $ctrlName; makeIdentity -apply true -t 0 -r 0 -s 1 -n 0 -pn 1$ctrlName;
            
            setAttr ($ctrlName + ".visibility") 1; setAttr -lock true -keyable false -channelBox false ($ctrlName + ".visibility");
            
            string $sdkGrp = `group -n ($ctrlName + "_SDK") $ctrlName`;
            string $offGrp = `group -n ($ctrlName + "_offset") $sdkGrp`;
            float $cX = ($pFL[0]+$pFR[0]+$pBR[0]+$pBL[0])/4.0; float $cY = ($pFL[1]+$pFR[1]+$pBR[1]+$pBL[1])/4.0; float$cZ = ($pFL[2]+$pFR[2]+$pBR[2]+$pBL[2])/4.0;
            xform -ws -piv $cX$cY $cZ$ctrlName; xform -ws -piv $cX$cY $cZ$sdkGrp; xform -ws -piv $cX$cY $cZ$offGrp;
            
            $deformCtrls[$L] =$ctrlName; $deformSDKs[$L] = $sdkGrp; $deformOffsets[$L] =$offGrp;
        }

        for ($c=0; $c<4; $c++) {
            // [NEW] IK Handle 끝 조인트(End Effector)를 5에서 $start로 동적 변경
            string $ikNodes[] = `ikHandle -sol ikSplineSolver -ccv false -pcv false -sj ($prefix + "_lattice_curve_" + $corners[$c] + "_1") -ee ($prefix + "_lattice_curve_" + $corners[$c] + "_" + $start) -c ($prefix + "_lattice_curve_" + $c)`;
            rename $ikNodes[0] ($prefix + "_lattice_curve_" + $corners[$c] + "_ikhandle");
            rename ($prefix + "_lattice_curve_" + $c) ($prefix + "_lattice_curve_" + $corners[$c]);

            string $skinCmd = "skinCluster -toSelectedBones -bm 0 -sm 0 -nw 1 -wd 0 -omi true -rui false ";
            for ($L = 0; $L <$ctrlCount; $L++) {$skinCmd += ($prefix + "_lattice_curve_BindSkin_" + $corners[$c] + "_" + ($L+1) + " "); }
            $skinCmd += ($prefix + "_lattice_curve_" + $corners[$c]);
            string $cSkin[] = `eval $skinCmd`; 
            string $cSkinName = `rename $cSkin[0] ($prefix + "_skinCluster_curve_" + $corners[$c])`;
            
            string $crvPoses[] = `listConnections -type "dagPose" $cSkinName`;
            if (size($crvPoses) > 0) { rename $crvPoses[0] ($prefix + "_" + $corners[$c] + "_curve_bindPose"); }

            for ($a = 0; $a < ($start-1);$a++) { connectAttr -f ($prefix + "_lattice_curve_" + $corners[$c] + "_" + ($a+1) + ".scale") ($prefix + "_lattice_curve_" + $corners[$c] + "_" + ($a+2) + ".scale"); }
            string $crvInfo = `createNode "curveInfo" -n ($prefix + "_lattice_curve_" + $corners[$c] + "_curveInfo")`;
            connectAttr -f ($prefix + "_lattice_curve_" + $corners[$c] + "Shape.worldSpace[0]") ($crvInfo + ".inputCurve");
            
            string $mdStretch = `createNode "multiplyDivide" -n ($prefix + "_lattice_curve_" + $corners[$c] + "_Ik_Stretch")`;
            string $mdSquash = `createNode "multiplyDivide" -n ($prefix + "_lattice_curve_" + $corners[$c] + "_Ik_Squash")`;
            string $mdGScale = `createNode "multiplyDivide" -n ($prefix + "_lattice_curve_" + $corners[$c] + "_Ik_grobalScale")`;
            string $conSt = `createNode "condition" -n ($prefix + "_lattice_curve_" + $corners[$c] + "_Ik_con_St")`;
            string $conSq = `createNode "condition" -n ($prefix + "_lattice_curve_" + $corners[$c] + "_Ik_con_Sq")`;
            string $blnd = `createNode "blendColors" -n ($prefix + "_lattice_curve_" + $corners[$c] + "_Ik_SS_intensity")`;

            setAttr ($mdGScale + ".input1X") `arclen ($prefix + "_lattice_curve_" + $corners[$c])`;
            setAttr ($mdStretch + ".operation") 2; setAttr ($mdSquash + ".operation") 3; setAttr ($mdSquash + ".input2X") -1;
            setAttr ($conSt + ".secondTerm") 2; setAttr ($conSt + ".colorIfTrueR") 1; setAttr ($conSq + ".secondTerm") 1; setAttr ($conSq + ".colorIfTrueR") 1;
            setAttr ($blnd + ".color2R") 1; setAttr ($blnd + ".color2G") 1;

            connectAttr -f ($crvInfo + ".arcLength") ($mdStretch + ".input1X"); 
            connectAttr -f ($rootCtrl + "." + $globalScaleAttr) ($mdGScale + ".input2X");
            connectAttr -f ($mdGScale + ".outputX") ($mdStretch + ".input2X"); 
            
            connectAttr -f ($mdStretch + ".outputX") ($mdSquash + ".input1X");
            connectAttr -f ($mdStretch + ".outputX") ($conSt + ".colorIfFalseR"); connectAttr -f ($mdSquash + ".outputX") ($conSq + ".colorIfFalseR");
            connectAttr -f ($conSt + ".outColorR") ($blnd + ".color1R"); connectAttr -f ($conSq + ".outColorR") ($blnd + ".color1G");
            connectAttr -f ($headCtrl + ".Head_Deform_SS") ($conSt + ".firstTerm"); connectAttr -f ($headCtrl + ".Head_Deform_SS") ($conSq + ".firstTerm");
            connectAttr -f ($headCtrl + ".Head_Deform_SS_Intensity") ($blnd + ".blender");
            
            connectAttr -f ($blnd + ".outputR") ($prefix + "_lattice_curve_" + $corners[$c] + "_1.scaleY");
            connectAttr -f ($blnd + ".outputG") ($prefix + "_lattice_curve_" + $corners[$c] + "_1.scaleX"); connectAttr -f ($blnd + ".outputG") ($prefix + "_lattice_curve_" + $corners[$c] + "_1.scaleZ");
            
            for ($L = 0; $L < $ctrlCount; $L++) { parentConstraint -mo ($prefix + "_Head_deform_CTRL_" + ($L+1)) ($prefix + "_lattice_curve_BindSkin_" + $corners[$c] + "_" + ($L+1)); }
            
            parent ($prefix + "_lattice_curve_" + $corners[$c] + "_1") $grpCurveOff;
            parent ($prefix + "_lattice_curve_" + $corners[$c])$grpIKOff; parent ($prefix + "_lattice_curve_" + $corners[$c] + "_ikhandle") $grpIKOff;
        }
    } 
    // =====================================================================
    // [MODE 2] 1-Curve (중앙 단일축 글로벌 제어) 로직
    // =====================================================================
    else if ($deformMode == 2) {
        string $crvCmd = "curve -d 1 ";
        for($k=0; $k<$start; $k++) { $crvCmd += ("-p " + $midX + " " + ($minY +$k*$stepY) + " " + $midZ + " "); }
        string $centerCrv = `eval $crvCmd`;
        $centerCrv = `rename $centerCrv ($prefix + "_center_curve")`;
        
        select -cl; string $cJnts[];
        for($k=0; $k<$start; $k++) {
            $cJnts[$k] = `joint -p $midX ($minY + $k*$stepY) $midZ -n ($prefix + "_center_jnt_" + ($k+1))`;
            setAttr ($cJnts[$k] + ".jointOrientX") 0; setAttr ($cJnts[$k] + ".jointOrientY") 0; setAttr ($cJnts[$k] + ".jointOrientZ") 0;
        }
        
        select -cl;
        for ($L = 0; $L < $ctrlCount; $L++) {
            string $bj = `joint -p 0 0 0 -n ($prefix + "_center_BindSkin_" + ($L+1))`; select -cl;
            // [NEW] BindSkin 조인트 타겟 인덱스 동적 계산
            int $targetIkJn = ($ctrlCount == 2) ? (($L == 0) ? 1 :$start) : (($L == 0) ? 1 : (($L == 1) ? $midJnt :$start));
            matchTransform $bj ($prefix + "_center_jnt_" + $targetIkJn);
            parent $bj$grpBindSkin;
        }

        string $latSkinCmd = "skinCluster -toSelectedBones -bm 0 -sm 0 -nw 1 -wd 0 -omi true -rui false ";
        for ($k = 0; $k <$start; $k++) {$latSkinCmd += ($cJnts[$k] + " "); }
        $latSkinCmd +=$lat;
        string $latSkin[] = `eval $latSkinCmd`;
        string $skinName = `rename $latSkin[0] ($prefix + "_skinCluster_head_lattice")`;

        string $latPoses[] = `listConnections -type "dagPose" $skinName`;
        if (size($latPoses) > 0) { rename $latPoses[0] ($prefix + "_center_lattice_bindPose"); }

        for($i=0; $i<2; $i++) {
            for($j=0; $j<2; $j++) {
                // [NEW] 5로 고정되어 있던 부분 $start로 변경
                for($k=0; $k<$start; $k++) { skinPercent -tv$cJnts[$k] 1$skinName ($lat + ".pt["+$i+"]["+$k+"]["+$j+"]"); }
            }
        }

        // [NEW] IK Handle 끝 조인트(End Effector)를 $cJnts[4]에서 배열의 마지막 요소인 $cJnts[$start-1]로 변경
        string $ikNodes[] = `ikHandle -sol ikSplineSolver -ccv false -pcv false -sj $cJnts[0] -ee $cJnts[$start-1] -c $centerCrv`;
        string $ikHandleName = `rename $ikNodes[0] ($prefix + "_center_ikhandle")`;
        
        connectAttr -f ($headCtrl + "." + $rotAttr) ($ikHandleName + ".roll");
        
        string $skinCmd = "skinCluster -toSelectedBones -bm 0 -sm 0 -nw 1 -wd 0 -omi true -rui false ";
        for ($L = 0; $L <$ctrlCount; $L++) {$skinCmd += ($prefix + "_center_BindSkin_" + ($L+1) + " "); }
        $skinCmd +=$centerCrv;
        string $cSkin[] = `eval $skinCmd`; 
        string $cSkinName = `rename $cSkin[0] ($prefix + "_skinCluster_center_curve")`;

        string $crvPoses[] = `listConnections -type "dagPose" $cSkinName`;
        if (size($crvPoses) > 0) { rename $crvPoses[0] ($prefix + "_center_curve_bindPose"); }

        // [NEW] 컨트롤러 타겟 조인트 번호 동적 계산
        int $targetJoints[];
        if ($ctrlCount == 2) {$targetJoints[0] = 1; $targetJoints[1] =$start; } 
        else { $targetJoints[0] = 1; $targetJoints[1] =$midJnt; $targetJoints[2] =$start; }
        
        for ($L = 0; $L < $ctrlCount; $L++) {
            int $jn = $targetJoints[$L];
            float $pos[] = `xform -q -ws -t ($prefix + "_center_jnt_" + $jn)`;
            
            string $crvNodes[] = `circle -c 0 0 0 -nr 0 1 0 -sw 360 -r 15 -d 3 -ut 0 -tol 0.01 -s 8 -ch 0`;
            string $ctrlName = `rename $crvNodes[0] ($prefix + "_Head_deform_CTRL_" + ($L+1))`;
            xform -ws -t $pos[0]$pos[1] $pos[2]$ctrlName;
            
            makeIdentity -apply true -t 1 -r 1 -s 1 -n 0 -pn 1 $ctrlName;
            
            setAttr ($ctrlName + ".visibility") 1; 
            setAttr -lock true -keyable false -channelBox false ($ctrlName + ".visibility");
            setAttr -lock true -keyable false -channelBox false ($ctrlName + ".sx");
            setAttr -lock true -keyable false -channelBox false ($ctrlName + ".sy");
            setAttr -lock true -keyable false -channelBox false ($ctrlName + ".sz");
            setAttr -lock true -keyable false -channelBox false ($ctrlName + ".ry");
            
            string $sdkGrp = `group -n ($ctrlName + "_SDK") $ctrlName`;
            string $offGrp = `group -n ($ctrlName + "_offset") $sdkGrp`;
            xform -ws -piv $pos[0]$pos[1] $pos[2]$ctrlName;
            xform -ws -piv $pos[0]$pos[1] $pos[2]$sdkGrp; 
            xform -ws -piv $pos[0]$pos[1] $pos[2]$offGrp;
            
            parentConstraint -mo $ctrlName ($prefix + "_center_BindSkin_" + ($L+1));$deformCtrls[$L] =$ctrlName; $deformSDKs[$L] = $sdkGrp; $deformOffsets[$L] =$offGrp;
        }

        for ($a = 0; $a < ($start-1);$a++) { connectAttr -f ($prefix + "_center_jnt_" + ($a+1) + ".scale") ($prefix + "_center_jnt_" + ($a+2) + ".scale"); }
        string $crvInfo = `createNode "curveInfo" -n ($prefix + "_center_curveInfo")`;
        connectAttr -f ($centerCrv + "Shape.worldSpace[0]") ($crvInfo + ".inputCurve");
        
        string $mdStretch = `createNode "multiplyDivide" -n ($prefix + "_center_Ik_Stretch")`;
        string $mdSquash = `createNode "multiplyDivide" -n ($prefix + "_center_Ik_Squash")`;
        string $mdGScale = `createNode "multiplyDivide" -n ($prefix + "_center_Ik_grobalScale")`;
        string $conSt = `createNode "condition" -n ($prefix + "_center_Ik_con_St")`;
        string $conSq = `createNode "condition" -n ($prefix + "_center_Ik_con_Sq")`;
        string $blnd = `createNode "blendColors" -n ($prefix + "_center_Ik_SS_intensity")`;

        setAttr ($mdGScale + ".input1X") `arclen $centerCrv`;
        setAttr ($mdStretch + ".operation") 2; setAttr ($mdSquash + ".operation") 3; setAttr ($mdSquash + ".input2X") -1;
        setAttr ($conSt + ".secondTerm") 2; setAttr ($conSt + ".colorIfTrueR") 1; setAttr ($conSq + ".secondTerm") 1; setAttr ($conSq + ".colorIfTrueR") 1;
        setAttr ($blnd + ".color2R") 1; setAttr ($blnd + ".color2G") 1;

        connectAttr -f ($crvInfo + ".arcLength") ($mdStretch + ".input1X"); 
        connectAttr -f ($rootCtrl + "." + $globalScaleAttr) ($mdGScale + ".input2X");
        connectAttr -f ($mdGScale + ".outputX") ($mdStretch + ".input2X"); 
        
        connectAttr -f ($mdStretch + ".outputX") ($mdSquash + ".input1X");
        connectAttr -f ($mdStretch + ".outputX") ($conSt + ".colorIfFalseR"); connectAttr -f ($mdSquash + ".outputX") ($conSq + ".colorIfFalseR");
        connectAttr -f ($conSt + ".outColorR") ($blnd + ".color1R"); connectAttr -f ($conSq + ".outColorR") ($blnd + ".color1G");
        connectAttr -f ($headCtrl + ".Head_Deform_SS") ($conSt + ".firstTerm"); connectAttr -f ($headCtrl + ".Head_Deform_SS") ($conSq + ".firstTerm");
        connectAttr -f ($headCtrl + ".Head_Deform_SS_Intensity") ($blnd + ".blender");
        
        connectAttr -f ($blnd + ".outputR") ($prefix + "_center_jnt_1.scaleY");
        connectAttr -f ($blnd + ".outputG") ($prefix + "_center_jnt_1.scaleX"); connectAttr -f ($blnd + ".outputG") ($prefix + "_center_jnt_1.scaleZ");
        
        parent ($prefix + "_center_jnt_1") $grpCurveOff;
        parent $centerCrv$grpIKOff; parent $ikHandleName$grpIKOff;
    }

    // =====================================================================
    // 10. 공통 그룹핑 및 스케일 / Constraint 계층 정리
    // =====================================================================
    for ($L = 0; $L < $ctrlCount; $L++) {
        parent $deformOffsets[$L]$deformCtrlGrp;
    }
    
    connectAttr -f ($rootCtrl + "." + $globalScaleAttr) ($deformCtrlGrp + ".scaleX");
    connectAttr -f ($rootCtrl + "." + $globalScaleAttr) ($deformCtrlGrp + ".scaleY");
    connectAttr -f ($rootCtrl + "." + $globalScaleAttr) ($deformCtrlGrp + ".scaleZ");

    for ($L = 0; $L < $ctrlCount; $L++) {
        parentConstraint -mo $headCtrl $deformOffsets[$L];
    }
    
    parent $grpBindSkin $grpCurveOff$grpIKOff;
    
    connectAttr -f ($rootCtrl + "." + $globalScaleAttr) ($grpBindSkin + ".scaleX"); 
    connectAttr -f ($rootCtrl + "." + $globalScaleAttr) ($grpBindSkin + ".scaleY"); 
    connectAttr -f ($rootCtrl + "." + $globalScaleAttr) ($grpBindSkin + ".scaleZ");

    connectAttr -f ($rootCtrl + "." + $globalScaleAttr) ($grpCurveOff + ".scaleX"); 
    connectAttr -f ($rootCtrl + "." + $globalScaleAttr) ($grpCurveOff + ".scaleY"); 
    connectAttr -f ($rootCtrl + "." + $globalScaleAttr) ($grpCurveOff + ".scaleZ");

    string $grpBaseLocal = `group -em -n ($prefix + "_lattice_base_local")`;
    string $grpBaseOff = `group -em -n ($prefix + "_lattice_base_offset")`;
    parent $grpBaseLocal $grpBaseOff; parent$base $grpBaseLocal; xform -centerPivots$grpBaseLocal;

    string $grpLatLocal = `group -em -n ($prefix + "_lattice_local")`;
    string $grpLatOff = `group -em -n ($prefix + "_lattice_offset")`;
    parent $grpLatLocal $grpLatOff; parent$lat $grpLatLocal; xform -centerPivots$grpLatLocal;

    parentConstraint -mo $headCtrl$grpBaseLocal;
    connectAttr -f ($rootCtrl + "." + $globalScaleAttr) ($grpBaseOff + ".scaleX"); connectAttr -f ($rootCtrl + "." + $globalScaleAttr) ($grpBaseOff + ".scaleY"); connectAttr -f ($rootCtrl + "." + $globalScaleAttr) ($grpBaseOff + ".scaleZ");
    
    setAttr ($headCtrl + ".Head_Deform_SS_Intensity") 1;
    
    string $masterRigGrp = `group -em -n ($prefix + "_lattice_setup_grp")`;
    parent $grpIKOff$grpBaseOff $grpLatOff$masterRigGrp;
    setAttr ($masterRigGrp + ".visibility") 0;
    
    print ("\n=== 성공! Lattice Subdivision 및 컨트롤러 동적 생성 최적화 완료! ===\n");
}

buildHeadLatticeDeformer();"""


def show():
    global _INSTANCE
    import maya.cmds as _cmds

    # 기존 UI 완전 정리
    for ctrl in _cmds.lsUI(type="workspaceControl") or []:
        if "RigBuilder" in ctrl:
            try:
                _cmds.workspaceControl(ctrl, e=True, close=True)
                _cmds.deleteUI(ctrl)
            except Exception:
                pass

    if _INSTANCE:
        try:
            _INSTANCE.close()
            _INSTANCE.deleteLater()
        except Exception:
            pass
        _INSTANCE = None

    _INSTANCE = RigBuilderWindow()
    _INSTANCE.show(dockable=True, area="right", floating=True, width=420, height=820)


def close():
    global _INSTANCE
    if _INSTANCE:
        try:
            _INSTANCE.close()
            _INSTANCE.deleteLater()
        except Exception:
            pass
        _INSTANCE = None


# ── 스타일 ────────────────────────────────────────────
_S = """
QWidget{background:#252525;color:#cccccc;font-size:12px;}
QLabel{color:#cccccc;}
QToolTip{background:#1a1a1a;color:#eee;border:1px solid #555;
         padding:4px 8px;font-size:11px;}
QGroupBox{border:none;margin-top:6px;padding-top:4px;color:#777;font-size:11px;}
QGroupBox::title{subcontrol-origin:margin;left:4px;}
QPushButton{background:#333;border:1px solid #4a4a4a;border-radius:3px;
            padding:4px 10px;color:#ccc;}
QPushButton:hover{background:#3d3d3d;border-color:#666;}
QPushButton:pressed{background:#1e1e1e;}
QPushButton#btn_check{background:#2a1a3a;border-color:#5a3a7a;color:#bb88ee;}
QPushButton#btn_check:hover{background:#3a2050;}
QPushButton#btn_scan{background:#1a3a2a;border-color:#2a6a4a;color:#66cc88;}
QPushButton#btn_scan:hover{background:#244a34;}
QPushButton#btn_mixamo_orient{background:#4a2e1a;border-color:#8a5a2a;color:#ee9955;}
QPushButton#btn_mixamo_orient:hover{background:#5a3a20;}
QPushButton#btn_build{background:#1a2a4a;border-color:#2a4a8a;color:#6699dd;font-size:13px;}
QPushButton#btn_build:hover{background:#243460;}
QPushButton#btn_build:disabled{background:#2a2a2a;border-color:#3a3a3a;color:#666;}
QPushButton#btn_undo{background:#3a1a1a;border-color:#5a2a2a;color:#dd8866;font-size:11px;}
QPushButton#btn_undo:hover{background:#4a2222;}
QPushButton#btn_sel{background:#2a2a1a;border-color:#5a5a2a;color:#cccc66;}
QPushButton#btn_sel:hover{background:#3a3a22;}
QPushButton#btn_bulk{background:#2a2a1a;border:1px solid #8a8a2a;color:#dddd66;
                     border-radius:3px;padding:4px 10px;}
QPushButton#btn_bulk:hover{background:#3a3a22;border-color:#aaaa3a;}
QLineEdit{background:#1e1e1e;border:1px solid #3a3a3a;border-radius:3px;
          padding:3px 6px;color:#ccc;}
QLineEdit:focus{border-color:#4a6a9a;}
QComboBox{background:#333;border:1px solid #4a4a4a;border-radius:3px;padding:3px 6px;}
QComboBox QAbstractItemView{background:#252525;border:1px solid #4a4a4a;}
QCheckBox{color:#cccccc;spacing:4px;}
QCheckBox::indicator{width:14px;height:14px;border:1px solid #555;
                     border-radius:2px;background:#2a2a2a;}
QCheckBox::indicator:checked{background:#3a8a5a;border-color:#55cc77;}
QSpinBox, QDoubleSpinBox{background:#333;border:1px solid #4a4a4a;border-radius:3px;padding:2px 6px;color:#ccc;}
QListWidget{background:#1a1a1a;border:1px solid #2a2a2a;color:#aaa;}
QListWidget::item{padding:2px 4px;border:none;}
QListWidget::item:selected{background:#1a2a4a;color:#88bbff;}
QScrollBar:vertical{background:#1e1e1e;width:7px;border-radius:3px;}
QScrollBar::handle:vertical{background:#444;border-radius:3px;min-height:20px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;}
QTabWidget::pane{border:1px solid #3a3a3a;}
QTabBar::tab{background:#1e1e1e;border:1px solid #3a3a3a;padding:6px 20px;
             border-bottom:none;border-radius:3px 3px 0 0;color:#777;}
QTabBar::tab:selected{background:#252525;color:#cccccc;border-bottom:1px solid #252525;}
QPlainTextEdit{background:#1a1a1a;border:1px solid #2a2a2a;border-radius:3px;
               font-size:11px;}
QScrollArea{border:none;background:transparent;}
"""

_TYPE_COLOR = {
    "root":"#888","spine":"#33ccbb","head":"#bb88ee","limb":"#4499ee",
    "hand":"#eeaa33","foot":"#eeaa33","finger":"#ee8855","toe":"#cc9944",
    "corrective":"#66bbaa","extra":"#999966","prop":"#33bbbb",
}
_SIDE_COLOR = {"L":"#4499ee","R":"#ee9944"}
_HIER_OK = "#44dd66"
_HIER_NO = "#555555"

# ── 컴포넌트별 사전 등록 셰이프 목록 ──────────────────
# 키: ShapeSelector가 사용되는 section/shape 식별자
# 값: 해당 컴포넌트에서만 보여줄 프리셋 셰이프 목록
# 여기에 없는 키는 ShapeSelector.DEFAULT_SHAPES(7종)를 그대로 사용한다.
_SHAPE_PRESETS = {
    "root_Root":   ["circle", "square", "diamond"],
    "root_COG":    ["circle", "square", "diamond"],
    "root_Pelvis": ["cube"],
    "spine_fk":    ["circle", "square", "diamond"],
    "spine_ik":    ["circle"],
    "spine_set":   ["cross"],
    "master_set":  ["cross"],
    "head_eye":    ["eyes"],
    "head_neck":   ["circle", "square", "diamond"],
    "head":        ["circle", "square", "cube"],
    "head_jaw":    ["circle", "square", "diamond"],
    "foot_set":    ["cross"],
    "hand_set":    ["cross"],
    "leg_ik":      ["cube"],
    "clavicle":    ["clavicle"],
    "arm_ik":      ["cube"],
    "arm_fk":      ["circle", "square", "diamond"],
    "finger_fk":   ["circle", "square", "diamond"],
    "finger_anim": ["finger_anim", "sphere", "circle", "square", "diamond", "cross"],
    "finger_cup":  ["square", "circle", "diamond", "cube"],
    "finger_ik":   ["cube", "circle", "square", "diamond", "sphere"],
    "finger_pv":   ["diamond", "sphere", "cross", "circle", "square"],
    "arm_pv":      ["octahedron"],
    "leg_pv":      ["octahedron"],
    "leg_fk":      ["circle", "square", "diamond"],
    "twist_fk":    ["rectangle"],
    "toe_fk":      ["circle", "square", "diamond"],
}

# 애드본 Set_CTRL(그룹·단독)의 사전 등록 목록 — 기본 셰이프 + 커브 프리셋
# (rig_utils ControlCurveFactory._PRESET_CURVES, 디자인)
# 애드본 Set_CTRL 사전 등록 — 행 구분. 분류 이름과 그 행의 셰이프들.
_ADDBONE_SET_ROWS = [
    ("기본", ["circle", "square", "cube", "sphere", "arrow", "cross", "diamond"]),
    ("의상", ["skirt", "pants", "necktie", "ribbon", "strap"]),      # skirt = skirt·dress
    ("헤어", ["hair_bang", "hair_ponytail", "hair_twintail", "hair_short"]),
    ("장비", ["pauldrons", "tassets"]),
    ("신체", ["tail", "wing"]),
]
_ADDBONE_CURVE_PRESETS = [s for _t, row in _ADDBONE_SET_ROWS[1:] for s in row]
_SHAPE_PRESETS["addbone_set"] = [s for _t, row in _ADDBONE_SET_ROWS for s in row]

# 그룹 이름 → 프리셋 자동 지정. 대소문자 무시, 포함 여부로 판정. 순서가 중요하다:
# 머리 모양(ponytail·twintail — tail 포함)을 tail보다, 구체적인 머리를 hair보다 먼저.
_ADDBONE_PRESET_KEYWORDS = [
    ("hair_twintail", ("twintail", "twin_tail", "twin")),
    ("hair_ponytail", ("ponytail", "pony_tail", "pony")),
    ("hair_short", ("hair_short", "short_hair")),
    ("skirt", ("skirt", "dress")),
    ("pants", ("pants", "trouser", "shorts")),
    ("necktie", ("necktie", "neck_tie")),
    ("ribbon", ("ribbon",)),
    ("strap", ("strap", "strab")),
    ("pauldrons", ("pauldron",)),
    ("tassets", ("tasset",)),
    ("wing", ("wing",)),
    ("tail", ("tail",)),
    ("hair_bang", ("bang", "hair")),
]


# 그룹 이름이 머리 일반(hair_bang)으로 판정될 때, 그 그룹의 애드본·뼈 이름에서
# 더 구체적인 머리 모양을 한 번 더 찾는다(묶인 hair 그룹 안에
# hair_twintails가 있으면 트윈테일).
_HAIR_REFINE = ("hair_twintail", "hair_ponytail", "hair_short")


def _addbone_preset_for_group(group_key: str, member_names=()):
    """그룹 이름에 프리셋 키워드가 있으면 그 프리셋. 없으면 None. 머리 일반이면
    member_names(애드본·뼈 이름)로 트윈테일 → 포니테일 → 숏컷 순서로 좁힌다."""
    _g = (group_key or "").lower()
    hit = next((pre for pre, kws in _ADDBONE_PRESET_KEYWORDS
                if any(k in _g for k in kws)), None)
    if hit == "hair_bang" and member_names:
        _m = " ".join(n.lower() for n in member_names)
        _kw = dict(_ADDBONE_PRESET_KEYWORDS)
        hit = next((pre for pre in _HAIR_REFINE if any(k in _m for k in _kw[pre])), hit)
    return hit


# 프랍(무기 자리) — Blender판과 같은 목록, 기본 cube
_PROP_SHAPES = ["cube", "circle", "square", "sphere", "diamond", "cross", "arrow"]


def _get_preset_shapes(key: str):
    """key에 해당하는 전용 프리셋 목록. 없으면 None(기본값 사용)."""
    if key.startswith("prop_") and key not in _SHAPE_PRESETS:
        return _PROP_SHAPES
    return _SHAPE_PRESETS.get(key)

# ── 컴포넌트별 기본 색상 ──────────────────────────────
_DEFAULT_COLORS = {
    "root_Root":   "#00003f",
    "root_COG":    "#ffff00",
    "root_Pelvis": "#00ffff",
    "spine_hip":     "#00ffff",
    "spine_fk":      "#00ffff",
    "spine_ik":      "#00ffff",
    "spine_set":     "#00ffff",
    "head_neck":     "#ffff00",   # neck 컨트롤
    "head":          "#ffff00",   # head 컨트롤
    "head_eye":      "#ffff00",
    "head_jaw":      "#00ff00",
    "arm_fk":        "#0000ff",   # L 기준 (R은 빌드 시 별도 처리)
    "arm_ik":        "#0000ff",
    "leg_ik":        "#0000ff",
    "foot_set":      "#0000ff",   # L 기준 (R은 UI에서 side별로 분기)
    "hand_set":      "#0000ff",   # L 기준 (R은 UI에서 side별로 분기)
}

def _get_default_color(key: str) -> Optional[str]:
    return _DEFAULT_COLORS.get(key)

def _get_row_color(comp) -> str:
    if comp.comp_type == "extra":
        return "#999966"
    if comp.comp_type == "prop":
        return "#33bbbb"
    if comp.comp_type == "twist":
        return {"L": "#3636c9", "R": "#a61b1b"}.get(comp.side, "#66aacc")
    if comp.comp_type == "corrective":
        # ShareBone/CorrectiveJoint 계열 — L은 보랏빛이 도는 독특한
        # 파랑, R은 주황빛이 도는 독특한 빨강으로, twist의 파랑/빨강
        # (#3636c9/#a61b1b)과는 분명히 구분되는 톤을 쓴다.
        return {"L": "#5a4fd9", "R": "#d9504f"}.get(comp.side, "#9a7fdd")
    if comp.comp_type == "bend":
        # 요청에 따라 twist와 완전히 동일한 색상 사용(L/R 톤 통일).
        return {"L": "#3636c9", "R": "#a61b1b"}.get(comp.side, "#66aacc")
    if comp.side in _SIDE_COLOR:
        return _SIDE_COLOR[comp.side]
    return _TYPE_COLOR.get(comp.comp_type,"#888")


# ══════════════════════════════════════════════════════
#  셰이프 선택 위젯 (재사용)
# ══════════════════════════════════════════════════════

class MirrorableOptionRow(QtWidgets.QWidget):
    """ToggleSection.add_option()과 같은 모양(라벨 120px + 위젯)의
    행이지만, L→R 미러링이 켜지면 라벨은 그대로 두고 위젯(콤보박스
    등) 자리만 ShapeSelector처럼 "◀ L 미러링 적용됨" 안내 라벨로
    바꾼다. 실제 값 동기화는 별도로(RigBuilderWindow가 빌드 직전에
    L 값을 읽어 콤보에 반영)."""

    def __init__(self, label: str, widget: QtWidgets.QWidget, parent=None,
                 label_width: int = 120):
        super().__init__(parent)
        row = QtWidgets.QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        lbl = QtWidgets.QLabel(label)
        lbl.setStyleSheet("QLabel{color:#999;font-size:11px;}")
        _lbl_w(lbl, label_width)
        row.addWidget(lbl)
        row.addWidget(widget)

        self.widget = widget
        self._label_widget = lbl
        self._mirror_label = QtWidgets.QLabel(tr("◀ L 미러링 적용됨"))
        self._mirror_label.setStyleSheet(
            "color:#88bbff;font-size:11px;font-style:italic;")
        self._mirror_label.setVisible(False)
        row.addWidget(self._mirror_label)
        row.addStretch()

    def set_tooltip(self, text: str):
        """라벨 텍스트와 위젯(드롭다운 등)을 하나의 그룹으로 묶어서
        같은 툴팁을 건다 — 이 행 어디에 마우스를 올려도(라벨 위든
        드롭다운 위든) 같은 설명이 뜬다."""
        self._label_widget.setToolTip(text)
        self.widget.setToolTip(text)

    def set_mirrored(self, enabled: bool):
        self.widget.setVisible(not enabled)
        self._mirror_label.setVisible(enabled)


# 꺼진(disabled) 셰이프·색 칸 — 눌리지 않는 것이 보이게 흐린 색으로
_DISABLED_TEXT = "#444"


def _dim_color(hex_color: str, keep: float = 0.28, bg: int = 0x26) -> str:
    """색 버튼의 흐린 색 — 바탕색에 원래 색을 keep만큼만 섞는다."""
    c = hex_color.lstrip("#")
    return "#" + "".join(
        "%02x" % int(bg + (int(c[i:i + 2], 16) - bg) * keep) for i in (0, 2, 4))


class ShapeSelector(QtWidgets.QWidget):
    """사전 등록 / 사용자 지정 전환 가능한 셰이프 선택기.
    컴포넌트별로 다른 사전 등록 셰이프 목록을 가질 수 있다.
    """

    # 기본값 (shapes 인자를 안 넘기면 사용) — 컴포넌트별 목록은 추후 개별 지정
    DEFAULT_SHAPES = ["circle", "square", "cube", "sphere", "arrow", "cross", "diamond"]

    # 버튼 표시 이름(셰이프 이름과 다를 때만) — skirt와 dress는 같은 모양이라 버튼
    # 하나로. 예전 이름은 같은 셰이프로 읽는다(저장된 설정 호환).
    LABELS = {"skirt": "skirt·dress"}
    ALIASES = {"dress": "skirt", "hair": "hair_bang"}

    def __init__(self, label: str, default: str = "circle",
                 shapes: Optional[List[str]] = None, parent=None, rows=None):
        default = self.ALIASES.get(default, default)
        super().__init__(parent)
        self._selected = default        # 프리셋 모드에서 선택된 셰이프 이름
        self._mode = "preset"  # "preset" | "custom" — 가시성과 무관한 명시적 상태
        self.preset_shapes = shapes if shapes else list(self.DEFAULT_SHAPES)
        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(4)

        # 모드 전환 버튼
        mode_row = QtWidgets.QHBoxLayout()
        mode_row.setSpacing(0)
        self.btn_preset = QtWidgets.QPushButton(tr("사전 등록"))
        self.btn_custom = QtWidgets.QPushButton(tr("사용자 지정"))
        for b in (self.btn_preset, self.btn_custom):
            b.setFixedHeight(22)
            b.setCheckable(True)
            b.setStyleSheet("""
                QPushButton{background:#1e1e1e;border:1px solid #3a3a3a;
                            color:#666;font-size:11px;border-radius:0;padding:3px 12px;}
                QPushButton:checked{background:#333;color:#ccc;border-color:#555;}
                QPushButton:disabled{background:#222;color:#444;border-color:#2e2e2e;}
            """)
        self.btn_preset.setStyleSheet(self.btn_preset.styleSheet().replace(
            "border-radius:0", "border-radius:3px 0 0 3px"))
        self.btn_custom.setStyleSheet(self.btn_custom.styleSheet().replace(
            "border-radius:0", "border-radius:0 3px 3px 0"))
        self.btn_preset.setChecked(True)
        self.btn_preset.clicked.connect(lambda: self._set_mode("preset"))
        self.btn_custom.clicked.connect(lambda: self._set_mode("custom"))
        mode_row.addWidget(self.btn_preset)
        mode_row.addWidget(self.btn_custom)
        mode_row.addStretch()
        v.addLayout(mode_row)

        # 사전 등록 패널 — rows가 있으면 분류별로 행을 나눈다
        self._preset_rows = rows
        if rows:
            self.preset_shapes = [s for _t, r in rows for s in r]
        self.preset_panel = QtWidgets.QWidget()
        pp = (QtWidgets.QVBoxLayout(self.preset_panel) if rows
              else QtWidgets.QHBoxLayout(self.preset_panel))
        pp.setContentsMargins(0, 2, 0, 0)
        pp.setSpacing(4)
        self._shape_btns: Dict[str, QtWidgets.QPushButton] = {}
        # 행마다 [분류 이름 | 버튼들(넘치면 줄바꿈)]
        _row_flow = {}
        if rows:
            for _title, _row in rows:
                _rw = QtWidgets.QWidget()
                _rh = QtWidgets.QHBoxLayout(_rw)
                _rh.setContentsMargins(0, 0, 0, 0)
                _rh.setSpacing(6)
                _rl = QtWidgets.QLabel(tr(_title))
                _rl.setStyleSheet("QLabel{color:#777;font-size:10px;background:transparent;}"
                                  "QLabel:disabled{color:#444;}")
                _rl.setFixedWidth(28)
                _rl.setFixedHeight(26)
                _rl.setAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter)
                _rh.addWidget(_rl, 0, QtCore.Qt.AlignTop)
                _rb = QtWidgets.QWidget()
                _rf = FlowLayout(_rb, h_spacing=4, v_spacing=4)
                _rsp = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred,
                                             QtWidgets.QSizePolicy.Preferred)
                _rsp.setHeightForWidth(True)
                _rb.setSizePolicy(_rsp)
                _rh.addWidget(_rb, 1)
                pp.addWidget(_rw)
                for _s in _row:
                    _row_flow[_s] = _rf
        # 기본 목록보다 길면(커브 프리셋 포함) 넘칠 때 다음 줄로
        _flow = None
        if not rows and len(self.preset_shapes) > len(self.DEFAULT_SHAPES):
            _flow_box = QtWidgets.QWidget()
            _flow = FlowLayout(_flow_box, h_spacing=4, v_spacing=4)
            _fsp = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred,
                                         QtWidgets.QSizePolicy.Preferred)
            _fsp.setHeightForWidth(True)
            _flow_box.setSizePolicy(_fsp)
            pp.addWidget(_flow_box, 1)
        for shape in self.preset_shapes:
            _txt = self.LABELS.get(shape, shape)
            btn = QtWidgets.QPushButton(_txt)
            btn.setFixedHeight(26)
            # 텍스트 길이에 맞춰 동적으로 너비 계산 (좌우 패딩 포함)
            metrics = btn.fontMetrics()
            text_w = metrics.horizontalAdvance(_txt) if hasattr(metrics, "horizontalAdvance") \
                     else metrics.width(_txt)
            btn.setMinimumWidth(text_w + 20)
            btn.setCheckable(True)
            btn.setStyleSheet("""
                QPushButton{background:#1e1e1e;border:1px solid #333;
                            border-radius:3px;color:#777;font-size:10px;
                            padding:0 10px;}
                QPushButton:hover{border-color:#555;}
                QPushButton:checked{border-color:#3a8a5a;color:#66cc88;background:#1a2a1a;}
                QPushButton:disabled{border-color:#2b2b2b;color:#444;background:#222;}
                QPushButton:checked:disabled{border-color:#2c4636;color:#3d5a48;background:#1f2621;}
            """)
            btn.clicked.connect(partial(self._on_preset_click, shape))
            if shape == default:
                btn.setChecked(True)
            if shape in _row_flow:
                _row_flow[shape].addWidget(btn)
            else:
                (_flow.addWidget if _flow is not None else pp.addWidget)(btn)
            self._shape_btns[shape] = btn
        if _flow is None and not rows:
            pp.addStretch()
        v.addWidget(self.preset_panel)

        # 사용자 지정 패널
        self.custom_panel = QtWidgets.QWidget()
        cp = QtWidgets.QHBoxLayout(self.custom_panel)
        cp.setContentsMargins(0, 2, 0, 0)
        cp.setSpacing(6)
        self.custom_edit = QtWidgets.QLineEdit()
        self.custom_edit.setPlaceholderText(tr("Maya 커브 이름"))
        self.custom_edit.setFixedHeight(24)
        btn_pick = QtWidgets.QPushButton(tr("선택"))
        btn_pick.setObjectName("btn_sel")
        btn_pick.setFixedHeight(24)
        btn_pick.setFixedWidth(52)
        btn_pick.clicked.connect(self._pick_from_scene)
        cp.addWidget(self.custom_edit)
        cp.addWidget(btn_pick)
        v.addWidget(self.custom_panel)
        self.custom_panel.setVisible(False)

    def _set_mode(self, mode: str):
        is_preset = (mode == "preset")
        self._mode = mode
        self.btn_preset.setChecked(is_preset)
        self.btn_custom.setChecked(not is_preset)
        self.preset_panel.setVisible(is_preset)
        self.custom_panel.setVisible(not is_preset)
        if is_preset and not any(b.isChecked() for b in self._shape_btns.values()):
            # 안전장치: 프리셋 버튼이 하나도 체크되어 있지 않은 채로
            # 프리셋 모드로 전환되는 경우(이론상 발생하지 않아야 하지만)
            # _selected가 가리키는 버튼을 강제로 체크해 시각 상태와
            # get_shape() 반환값을 일치시킨다.
            btn = self._shape_btns.get(self._selected)
            if btn:
                btn.setChecked(True)
        # 모드가 바뀌면 알려준다(탭 클릭·저장값 복원 모두 여기를 지난다)
        for _fn in getattr(self, "_mode_listeners", []):
            try:
                _fn(mode)
            except Exception:  # noqa: BLE001
                pass

    def add_mode_listener(self, fn) -> None:
        """'사전 등록' / '사용자 지정' 모드가 바뀔 때 fn(mode)를 부른다."""
        if not hasattr(self, "_mode_listeners"):
            self._mode_listeners = []
        self._mode_listeners.append(fn)

    def _on_preset_click(self, shape: str):
        for name, btn in self._shape_btns.items():
            btn.setChecked(name == shape)
        self._selected = shape

    def _pick_from_scene(self):
        # 주의: 여기서 self._selected를 덮어쓰면 안 된다. _selected는
        # "사전 등록 모드에서 선택된 셰이프 이름"을 저장하는 변수인데,
        # 이걸 사용자 지정 커브 이름으로 덮어써 버리면, 이후 "사전 등록"
        # 모드로 돌아가도(=_mode만 바뀌고 프리셋 버튼을 다시 누르지
        # 않으면) get_shape()가 여전히 사용자 지정 커브 이름을 반환하는
        # 버그가 발생한다. custom_edit 텍스트만 갱신하면 충분하다 —
        # get_shape()는 _mode == "custom"일 때 custom_edit을 직접 읽는다.
        sel = cmds.ls(selection=True, long=True)
        if sel:
            self.custom_edit.setText(sel[0])

    def get_shape(self) -> str:
        # 가시성(isVisible)은 부모(ToggleSection 등)가 접혀 있으면 항상
        # False가 되어 모드 판단이 깨질 수 있다. 가시성과 무관한 명시적
        # 모드 상태(_mode)만 기준으로 판단한다.
        if self._mode == "custom":
            t = self.custom_edit.text().strip()
            # 커스텀 입력이 없으면 사전등록 디폴트(self._selected)로 폴백
            return t if t else self._selected
        return self._selected

    def get_state(self) -> dict:
        """현재 입력 상태(프리셋 선택/사용자 지정 모드/텍스트)를
        스냅샷으로 반환한다 — 계층 네이밍 방식(root-pelvis↔master-
        root 등) 전환처럼, 컴포넌트 구조는 그대로인데 CTRL Build
        섹션 전체가 다시 그려지는 상황에서, 재구축 직후 set_state()
        로 되돌려 사용자가 입력해둔 값이 날아가지 않게 하기 위함
        (실제로 겪은 문제)."""
        return {
            "mode": self._mode,
            "selected": self._selected,
            "custom_text": self.custom_edit.text(),
        }

    def set_state(self, state: dict) -> None:
        """get_state()로 떠둔 스냅샷을 복원한다."""
        if not state:
            return
        self._selected = self.ALIASES.get(state.get("selected", self._selected),
                                          state.get("selected", self._selected))
        _btn = self._shape_btns.get(self._selected)
        if _btn is not None:
            self._on_preset_click(self._selected)
        self.custom_edit.setText(state.get("custom_text", ""))
        self._set_mode(state.get("mode", self._mode))

    def _find_preceding_label(self):
        """이 위젯 바로 위에 add_widget()으로 붙은 설명 라벨(예:
        "FK 컨트롤 셰이프")을 부모의 레이아웃에서 찾아 반환한다.
        43곳 넘는 호출부(sec.add_widget(self._label(...));
        sec.add_widget(ss))를 하나도 안 건드리고, 이미 있는 라벨을
        재사용하기 위한 용도다."""
        parent = self.parentWidget()
        if parent is None or parent.layout() is None:
            return None
        lay = parent.layout()
        for i in range(lay.count()):
            item = lay.itemAt(i)
            if item is not None and item.widget() is self:
                if i > 0:
                    prev_item = lay.itemAt(i - 1)
                    w = prev_item.widget() if prev_item else None
                    if isinstance(w, QtWidgets.QLabel):
                        return w
                return None
        return None

    def set_mirrored(self, enabled: bool):
        """L→R 미러링 토글용. enabled=True면 셰이프 선택 UI(사전등록/
        사용자지정 버튼 + 두 패널)를 통째로 숨기고, 바로 위 설명
        라벨("FK 컨트롤 셰이프" 등)을 Offset 개수/IK 컨트롤 정렬
        (MirrorableOptionRow)과 완전히 같은 방식 — 실제 위젯
        setFixedWidth(120) — 으로 맞춰서, 그 옆에 미러링 안내를 같은
        행에 둔다. HTML 텍스트로 흉내내지 않고 진짜 위젯 크기로
        맞추는 이유는, 라벨 글자 수가 다르면(예: "Hand Set 컨트롤
        셰이프") HTML 테이블 폭 힌트만으로는 다른 라벨들과 정확히
        같은 x위치에 안 맞아떨어지기 때문이다. 실제 셰이프 값
        자체(어떤 커브를 쓸지)는 RigBuilderWindow가 빌드 직전에 L 쪽
        값을 읽어와 이 위젯의 내부 상태에 그대로 덮어써서 처리한다 —
        이 메서드는 순수하게 UI 표시만 담당한다."""
        self._is_mirrored = enabled
        if not hasattr(self, "_mirror_row_built"):
            self._mirror_row_built = False

        if not self._mirror_row_built:
            # 최초 1회만 라벨을 찾아서 구조를 바꾼다. 이후엔 라벨이
            # 더 이상 body_layout에 직접 있지 않고(HBoxLayout 안으로
            # 옮겨졌으므로) _find_preceding_label()이 다시 찾을 수
            # 없다 — 그래서 아래 가시성 토글은 이 블록 밖에서
            # _mirror_inline_label 참조로 독립적으로 처리한다.
            _lbl = self._find_preceding_label()
            if _lbl is not None:
                parent = _lbl.parentWidget()
                lay = parent.layout() if parent is not None else None
                if lay is not None:
                    idx = None
                    for i in range(lay.count()):
                        if lay.itemAt(i).widget() is _lbl:
                            idx = i
                            break
                    if idx is not None:
                        lay.removeWidget(_lbl)
                        _lbl_w(_lbl, 120)
                        self._mirror_inline_label = QtWidgets.QLabel(
                            tr("◀ L 미러링 적용됨"))
                        self._mirror_inline_label.setStyleSheet(
                            "color:#88bbff;font-size:11px;font-style:italic;")
                        row = QtWidgets.QHBoxLayout()
                        row.setContentsMargins(0, 0, 0, 0)
                        row.setSpacing(8)
                        row.addWidget(_lbl)
                        row.addWidget(self._mirror_inline_label)
                        row.addStretch()
                        lay.insertLayout(idx, row)
                        self._mirror_row_built = True

        if hasattr(self, "_mirror_inline_label"):
            self._mirror_inline_label.setVisible(enabled)

        self.btn_preset.setVisible(not enabled)
        self.btn_custom.setVisible(not enabled)
        if enabled:
            self.preset_panel.setVisible(False)
            self.custom_panel.setVisible(False)
        else:
            # 미러링 해제 시 현재 모드 기준으로 패널 가시성을 다시 계산.
            # (MultiShapeSelector는 이 메서드가 오버라이드된 _set_mode로
            # 다형성 호출되어 개별 지정 패널까지 함께 복원된다.)
            self._set_mode(self._mode)


# ══════════════════════════════════════════════════════
#  색깔 선택 위젯 (재사용)
# ══════════════════════════════════════════════════════

class ColorSelector(QtWidgets.QWidget):
    """지정된 색상 목록에서 컨트롤러 색을 선택하는 위젯.
    palette: "default" | "blue" (L_arm/L_leg) | "red" (R_arm/R_leg)
    """

    COLORS      = ["#ff1a05", "#ff4800", "#ffff00", "#00ff00",
                   "#00ffff", "#0000ff", "#00003f", "#ff4fff"]
    BLUE_COLORS = ["#b3b3ff", "#8080ff", "#4d4dff", "#0000ff",
                   "#0000d9", "#0000b3", "#00008c", "#00003f"]
    RED_COLORS  = ["#ffb3b0", "#ff807b", "#ff4d45", "#ff1a05",
                   "#d91604", "#b31204", "#8c0e03", "#660a02"]

    def __init__(self, default: str = None, palette: str = "default", parent=None):
        super().__init__(parent)
        pal_map = {"default": self.COLORS, "blue": self.BLUE_COLORS, "red": self.RED_COLORS}
        palette_colors = pal_map.get(palette, self.COLORS)
        if default and default in palette_colors:
            self._selected_hex = default
        else:
            self._selected_hex = palette_colors[3] if len(palette_colors) > 3 else palette_colors[0]
        self._on_change = None  # ToggleSection의 dot 색 동기화용 콜백

        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(4)

        row = QtWidgets.QHBoxLayout()
        row.setSpacing(4)
        self._btns: Dict[str, QtWidgets.QPushButton] = {}
        for hex_color in palette_colors:
            btn = QtWidgets.QPushButton()
            btn.setFixedSize(24, 24)
            btn.setCheckable(True)
            btn.setToolTip(hex_color)
            btn.setStyleSheet(self._btn_style(hex_color, False))
            btn.clicked.connect(partial(self._on_pick, hex_color))
            if hex_color == self._selected_hex:
                btn.setChecked(True)
                btn.setStyleSheet(self._btn_style(hex_color, True))
            row.addWidget(btn)
            self._btns[hex_color] = btn
        row.addStretch()
        v.addLayout(row)

    @staticmethod
    def _btn_style(hex_color: str, selected: bool) -> str:
        border = "2px solid #ffffff" if selected else "1px solid #333"
        return (
            f"QPushButton{{background:{hex_color};border:{border};"
            f"border-radius:4px;}}"
            f"QPushButton:hover{{border:1px solid #aaa;}}"
            f"QPushButton:disabled{{background:{_dim_color(hex_color)};"
            f"border:1px solid {'#666' if selected else '#2e2e2e'};}}"
        )

    def set_on_change(self, callback):
        """색이 바뀔 때마다 callback(hex_color)를 호출하도록 등록."""
        self._on_change = callback

    def _on_pick(self, hex_color: str):
        self._selected_hex = hex_color
        for c, btn in self._btns.items():
            is_sel = (c == hex_color)
            btn.setChecked(is_sel)
            btn.setStyleSheet(self._btn_style(c, is_sel))
        if self._on_change:
            self._on_change(hex_color)

    def get_color(self) -> str:
        """선택된 색상 hex 문자열 반환 (예: '#ff1a05')."""
        return self._selected_hex

    def set_color(self, hex_color: str) -> None:
        """저장된 설정을 불러올 때 색상을 복원한다. 팔레트에 없는
        값이 들어오면 조용히 무시한다(_on_change 콜백은 호출하지
        않음 — _on_pick과 달리 사용자 조작이 아니라 프로그램적
        복원이기 때문)."""
        if not hex_color or hex_color not in self._btns:
            return
        self._selected_hex = hex_color
        for c, btn in self._btns.items():
            is_sel = (c == hex_color)
            btn.setChecked(is_sel)
            btn.setStyleSheet(self._btn_style(c, is_sel))



class PresetOnlyShapeSelector(ShapeSelector):
    """사전 등록 셰이프만 지원하는 경량 버전 — '사용자 지정' 토글 자체가
    없다. 관리·생성이 간단해야 하는 컴포넌트(Eye 등)에 쓴다."""

    def __init__(self, label: str, default: str = "circle",
                 shapes: Optional[List[str]] = None, parent=None):
        super().__init__(label, default, shapes=shapes, parent=parent)
        # 모드 전환 버튼(사전등록/사용자지정) 행 자체를 숨기고 프리셋
        # 패널만 항상 노출한다 — _mode는 계속 "preset"으로 고정된다.
        self.btn_preset.setVisible(False)
        self.btn_custom.setVisible(False)
        self.preset_panel.setVisible(True)
        self.custom_panel.setVisible(False)


class MultiShapeSelector(ShapeSelector):
    """셰이프 개별 지정을 지원하는 범용 ShapeSelector.
    items: [(display_label, shape_key), ...]  — 그룹 구분 없이 한 줄씩 나열
    groups: [(group_label, [(display_label, shape_key), ...]), ...]
            — items 대신 넘기면 체인(손가락/발가락 등) 단위로 구분선과
            자체 '선택 목록 일괄 불러오기' 버튼을 가진 하위 섹션으로 렌더링.
            items와 groups는 동시에 쓰지 않고 둘 중 하나만 지정한다.
    enable_widget: None이면 항상, QCheckBox이면 ON일 때만 '개별 지정' 표시.
    """
    def __init__(self, label, default, shapes, items: list = None,
                 groups: list = None, enable_widget=None, parent=None):
        super().__init__(label, default, shapes=shapes, parent=parent)
        self._items = items or []
        self._groups = groups
        self._per_edits: Dict[str, QtWidgets.QLineEdit] = {}
        self._enable_widget = enable_widget

        self._chk_per = QtWidgets.QCheckBox(tr("셰이프 개별 지정"))
        self._chk_per.setStyleSheet(
            "color:#aaddbb;font-size:11px;margin-left:6px;")
        _mode_row = self.layout().itemAt(0).layout()
        _mode_row.takeAt(_mode_row.count() - 1)
        _mode_row.addWidget(self._chk_per)

        # 그룹이 없는(=단일 체인) 경우에는 헤더에 일괄 불러오기 버튼을
        # 하나만 둔다. 그룹이 있는 경우(Finger 등)는 각 그룹 헤더에
        # 개별 버튼이 따로 생기므로 여기서는 만들지 않는다.
        # stretch를 버튼보다 먼저 넣어서, 아래 각 행의 '선택' 버튼
        # 컬럼(오른쪽 끝)과 세로로 맞춰지도록 오른쪽 정렬한다.
        self._btn_bulk = None
        if not self._groups:
            _mode_row.addStretch()
            self._btn_bulk = self._make_bulk_btn(
                lambda: self._bulk_fill(self._per_edits))
            self._btn_bulk.setToolTip(
                tr("뷰포트에서 다중 선택한 커브를 선택 순서 그대로 아래 행에 순차 입력"))
            _mode_row.addWidget(self._btn_bulk)
        else:
            _mode_row.addStretch()

        self._per_panel = QtWidgets.QWidget()
        pp_lay = QtWidgets.QVBoxLayout(self._per_panel)
        pp_lay.setContentsMargins(0, 4, 0, 0)
        pp_lay.setSpacing(5)

        if self._groups:
            for _gi, (_g_label, _g_items) in enumerate(self._groups):
                if _gi > 0:
                    _sep = QtWidgets.QFrame()
                    _sep.setFrameShape(QtWidgets.QFrame.HLine)
                    _sep.setStyleSheet("background:#3a3a3a;max-height:1px;"
                                        "border:none;margin:4px 0;")
                    pp_lay.addWidget(_sep)
                _g_edits: Dict[str, QtWidgets.QLineEdit] = {}
                _ghdr = QtWidgets.QWidget()
                _ghl = QtWidgets.QHBoxLayout(_ghdr)
                _ghl.setContentsMargins(0, 0, 0, 2)
                _ghl.addStretch()
                _gbtn = self._make_bulk_btn(
                    partial(self._bulk_fill_ref, lambda ge=_g_edits: ge))
                _gbtn.setToolTip(
                    tr("'{p0}' 체인 — 뷰포트 선택 순서대로 아래 행에 순차 입력", p0=_g_label))
                _ghl.addWidget(_gbtn)
                pp_lay.addWidget(_ghdr)
                for disp, _key in _g_items:
                    _edit = self._add_per_row(pp_lay, disp, _key)
                    _g_edits[_key] = _edit
                    self._per_edits[_key] = _edit
        else:
            for disp, _key in self._items:
                _edit = self._add_per_row(pp_lay, disp, _key)
                self._per_edits[_key] = _edit

        self._per_panel.setVisible(False)
        self.layout().addWidget(self._per_panel)
        self._chk_per.toggled.connect(self._on_per_toggle)
        if enable_widget:
            enable_widget.toggled.connect(self._on_enable_changed)
        self._set_mode("preset")

    def _add_per_row(self, pp_lay, disp, _key):
        """개별 지정 행(라벨 + 텍스트필드 + 선택버튼) 하나를 만들어
        레이아웃에 추가하고, 만들어진 QLineEdit을 반환한다. 행
        컨테이너(_row) 자체는 self._per_rows[_key]에 저장해서,
        나중에 set_row_visible()로 실시간 노출/숨김을 제어할 수
        있게 한다(Pelvis COG 옵션처럼, 체크박스에 따라 특정 행만
        실시간으로 나타났다 사라져야 하는 케이스를 위함)."""
        _row = QtWidgets.QWidget()
        _rl = QtWidgets.QHBoxLayout(_row)
        _rl.setContentsMargins(0, 0, 0, 0)
        _rl.setSpacing(6)
        _lbl = QtWidgets.QLabel()
        _lbl_w(_lbl, 90)
        _lbl.setStyleSheet("color:#99ccaa;font-size:10px;border-bottom:1px dotted transparent;")
        _metrics = _lbl.fontMetrics()
        _elided = _metrics.elidedText(disp, QtCore.Qt.ElideRight, 90)
        _lbl.setText(_elided)
        if _elided != disp:
            # 라벨이 잘렸을 때만 점선 밑줄 + 풀네임 툴팁을 붙인다.
            _lbl.setStyleSheet("color:#99ccaa;font-size:10px;border-bottom:1px dotted #557;")
            _lbl.setToolTip(disp)
        _edit = QtWidgets.QLineEdit()
        _edit.setPlaceholderText(tr("Maya 커브 이름"))
        _edit.setFixedHeight(24)
        _btn = QtWidgets.QPushButton(tr("선택"))
        _btn.setObjectName("btn_sel")
        _btn.setFixedHeight(24)
        _btn.setFixedWidth(52)
        _btn.clicked.connect(partial(MultiShapeSelector._pick_into, _edit))
        _rl.addWidget(_lbl)
        _rl.addWidget(_edit)
        _rl.addWidget(_btn)
        pp_lay.addWidget(_row)
        if not hasattr(self, "_per_rows"):
            self._per_rows: Dict[str, QtWidgets.QWidget] = {}
        self._per_rows[_key] = _row
        return _edit

    def set_row_visible(self, key: str, visible: bool):
        """items/groups로 등록된 특정 행(key)의 노출을 실시간으로
        켜고 끈다 — 체크박스 상태에 따라 개별 지정 목록에서 특정
        항목(예: COG_sub)이 나타났다 사라져야 하는 경우에 쓴다."""
        _row = getattr(self, "_per_rows", {}).get(key)
        if _row is not None:
            _row.setVisible(visible)

    @staticmethod
    def _make_bulk_btn(on_click):
        """'선택 목록 일괄 불러오기' 버튼 생성. 뷰포트에서 다중 선택한
        오브젝트를 선택 순서 그대로 개별 지정 필드에 순차 입력한다.
        on_click은 인자를 받지 않는 콜러블이어야 한다 — clicked 시그널이
        넘기는 checked(bool) 인자와 무관하게 항상 인자 없이 호출한다."""
        _btn = QtWidgets.QPushButton(tr("선택 목록 일괄 불러오기"))
        _btn.setObjectName("btn_bulk")
        _btn.setFixedHeight(24)
        _btn.clicked.connect(lambda _checked=False, _f=on_click: _f())
        return _btn

    def _bulk_fill_ref(self, get_edits):
        # 그룹 버튼은 클로저 생성 시점에 아직 채워지지 않은 dict를
        # 참조하므로, 클릭 시점에 최신 dict를 얻기 위해 콜러블로 감싼다.
        self._bulk_fill(get_edits())

    @staticmethod
    def _bulk_fill(edits: Dict[str, QtWidgets.QLineEdit]):
        try:
            import maya.cmds as _mc
            sel = _mc.ls(selection=True, type="transform", long=True) or []
        except Exception:
            sel = []
        if not sel:
            try:
                import maya.cmds as _mc
                _mc.warning(tr("오브젝트를 선택한 후 버튼을 눌러 주십시오."))
            except Exception:
                pass
            return
        for _edit, _name in zip(edits.values(), sel):
            _edit.setText(_name)

    @staticmethod
    def _pick_into(edit, _checked=False):
        try:
            import maya.cmds as _mc
            sel = _mc.ls(selection=True, type="transform", long=True) or []
            if sel:
                edit.setText(sel[0])
        except Exception:
            pass

    def _on_enable_changed(self, enabled: bool):
        if self._mode == "custom":
            self._chk_per.setVisible(enabled)
            if not enabled:
                self._chk_per.blockSignals(True)
                self._chk_per.setChecked(False)
                self._chk_per.blockSignals(False)
                self._per_panel.setVisible(False)
                self.custom_panel.setVisible(True)
                if self._btn_bulk:
                    self._btn_bulk.setVisible(False)

    def _set_mode(self, mode: str):
        is_custom = (mode == "custom")
        is_per = is_custom and self._chk_per.isChecked()
        self.preset_panel.setVisible(False)
        self.custom_panel.setVisible(False)
        self._per_panel.setVisible(False)
        super()._set_mode(mode)
        _enabled = (self._enable_widget is None
                    or self._enable_widget.isChecked())
        self._chk_per.setVisible(is_custom and _enabled)
        if not is_custom:
            self._chk_per.blockSignals(True)
            self._chk_per.setChecked(False)
            self._chk_per.blockSignals(False)
        self.preset_panel.setVisible(not is_custom)
        self.custom_panel.setVisible(is_custom and not is_per)
        self._per_panel.setVisible(is_per)
        # [컨트롤 셰이프 - 사용자 지정 - 셰이프 개별 지정]일 때만 노출
        if self._btn_bulk:
            self._btn_bulk.setVisible(is_per)

    def _on_per_toggle(self, checked: bool):
        if self._mode != "custom":
            return
        self.custom_panel.setVisible(not checked)
        self._per_panel.setVisible(checked)
        if self._btn_bulk:
            self._btn_bulk.setVisible(checked)

    def get_preset_shape(self) -> str:
        """개별 지정(is_per_component) 모드에서, "이 항목엔 개별
        지정을 안 했으니 사전등록 프리셋으로 폴백"할 때 쓰는 순수
        조회 — get_shape()와 달리 items[0]("메인" 항목, 예: Root/
        COG 본체) 특별 취급을 하지 않는다.

        get_shape()의 items[0] 특별 취급은 Root/COG처럼 "셀렉터
        자신의 key가 곧 items[0]의 key"인 구조에서만 맞는 동작이다
        — Arm/Leg의 IK/FK처럼 items가 순수 "하위 개별 목록"일
        뿐이고 셀렉터 자신과 items[0]이 별개인 구조에서는, 개별
        지정을 켠 채 items[0](thigh/upperArm)에만 값을 넣으면
        calf/foot 등 다른 항목이 대표 셀렉터로 폴백할 때 그 값을
        그대로 받아버리는 오염 버그가 있었다. "사전등록 프리셋으로 폴백"하는 자리에는 이 메서드를
        쓴다 — 대표 셀렉터의 값이 아니라, 해당 컴포넌트에 개별
        지정이 안 됐을 때 진짜 순수 기본값을 반환해야 하므로.
        """
        return self._selected

    def get_state(self) -> dict:
        """부모(ShapeSelector)의 스냅샷에, 개별 지정 체크 여부와
        각 항목(_per_edits)의 텍스트까지 포함해서 반환한다."""
        _state = super().get_state()
        _state["per_component"] = self.is_per_component()
        _state["per_values"] = {
            k: e.text() for k, e in self._per_edits.items()
        }
        return _state

    def set_state(self, state: dict) -> None:
        """get_state()로 떠둔 스냅샷을 복원한다 — 개별 지정 체크박스
        와 각 항목의 텍스트까지 포함(실제로 겪은, 계층
        네이밍 전환 시 개별 지정 값이 날아가는 문제)."""
        if not state:
            return
        super().set_state(state)
        self._chk_per.setChecked(state.get("per_component", False))
        for _k, _v in state.get("per_values", {}).items():
            _edit = self._per_edits.get(_k)
            if _edit is not None:
                _edit.setText(_v)

    def get_shape(self):
        """per-component 모드에서는 self._selected(사전등록 기본값) 반환.
        개별 조인트 값은 get_per_selectors()로 등록된 _E 객체에서 따로 조회.
        입력이 없으면 사전등록 디폴트(self._selected)로 폴백."""
        if self._mode == "preset":
            return self._selected
        if self.is_per_component():
            # per-component 모드에서도, 이 selector 자신의 "메인" 항목
            # (items의 첫 번째 — 예: Root/COG 본체)에 대해서는 실제
            # 입력된 커브를 반환해야 한다. shapes[key]로 이 객체 전체가
            # 조회될 때, 그 key가 곧 메인 항목의 key이기 때문이다 —
            # 예전엔 여기서 무조건 사전등록 기본값만 반환해서, 메인
            # 항목을 개별 지정으로 커브를 넣어도 항상 무시되고 사전등록
            # 값만 쓰이는 버그가 있었다(Sub 쪽은 get_per_selectors()로
            # 따로 조회돼서 이 버그의 영향을 안 받았음).
            #
            # 주의: 이 특별 취급은 "셀렉터 자신 = items[0]"인 구조
            # (Root/COG)에서만 맞다. Arm/Leg의 IK/FK처럼 그렇지 않은
            # 구조에서 "개별 지정 안 한 항목의 폴백" 용도로는 이
            # get_shape() 대신 get_preset_shape()를 써야 한다(get_shape()의 의도 자체는 안 건드리고,
            # 폴백 호출부만 올바른 메서드로 교체).
            if self._items:
                _main_key = self._items[0][1]
                _main_edit = self._per_edits.get(_main_key)
                if _main_edit is not None:
                    _t = _main_edit.text().strip()
                    if _t:
                        return _t
            return self._selected
        t = self.custom_edit.text().strip()
        return t if t else self._selected

    def get_per_selectors(self) -> dict:
        result = {}
        for key, edit in self._per_edits.items():
            class _E:
                def __init__(self, e): self._e = e
                def get_shape(self):
                    t = self._e.text().strip()
                    return t if t else None
            result[key] = _E(edit)
        return result

    def is_per_component(self) -> bool:
        return self._chk_per.isChecked()

    def set_mirrored(self, enabled: bool):
        super().set_mirrored(enabled)
        if enabled:
            # 개별 지정 체크박스/패널/일괄 불러오기 버튼도 함께 숨긴다.
            # enabled=False(해제) 시에는 super()가 호출하는
            # self._set_mode(self._mode)가 다형성으로 이 클래스의
            # _set_mode를 실행해서 이 값들을 정확히 복원해준다.
            self._chk_per.setVisible(False)
            self._per_panel.setVisible(False)
            if self._btn_bulk:
                self._btn_bulk.setVisible(False)


class SpineFKShapeSelector(MultiShapeSelector):
    """Spine FK 전용 — joint 이름 목록으로 개별 지정 항목 자동 생성."""
    def __init__(self, joint_names: list, parent=None):
        items = [(jnt.split("|")[-1], f"spine_fk_{jnt.split('|')[-1]}")
                 for jnt in joint_names]
        super().__init__("FK", "circle",
                         shapes=_get_preset_shapes("spine_fk"),
                         items=items, parent=parent)
        self._per_spine_edits = {
            k.replace("spine_fk_", ""): v
            for k, v in self._per_edits.items()
        }

    def get_per_spine_selectors(self):
        """UI 등록용: {short_name: selector} (spine_01, spine_02, ...)
        키에 'spine_fk_' 프리픽스가 없는 순수 joint 단축 이름을 반환.
        UI에서 f"spine_fk_{{_jn}}"으로 등록하므로 이중 프리픽스 방지."""
        result = {}
        for full_key, edit in self._per_edits.items():
            short = full_key.replace("spine_fk_", "")  # "spine_fk_spine_01" → "spine_01"
            class _E:
                def __init__(self, e): self._e = e
                def get_shape(self):
                    t = self._e.text().strip()
                    return t if t else None
            result[short] = _E(edit)
        return result

    def is_per_spine(self): return self.is_per_component()


# ══════════════════════════════════════════════════════
#  L→R 미러링 배너 (Arm/Leg 그룹 상단)
# ══════════════════════════════════════════════════════

class MirrorToggleSection(QtWidgets.QWidget):
    """L→R 미러링 전용 접이식 섹션. 기존 ToggleSection과 같은 헤더
    패턴(체크박스 + 점 + 제목 + 화살표)을 그대로 쓰되, 체크박스
    자체가 미러링 on/off 스위치 역할을 한다. Offset/개별 빌드버튼
    같은 ToggleSection의 다른 구성요소는 여기 필요 없어서 그 클래스를
    재사용하지 않고 가볍게 따로 둔다."""

    def __init__(self, on_toggle, on_axis_change, parent=None):
        super().__init__(parent)
        self._expanded = False

        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        self.header = QtWidgets.QWidget()
        self.header.setCursor(QtCore.Qt.PointingHandCursor)
        self.header.setStyleSheet(
            "QWidget{background:#2a2a2a;border-radius:3px;}"
            "QWidget:hover{background:#303030;}"
        )
        hh = QtWidgets.QHBoxLayout(self.header)
        hh.setContentsMargins(8, 6, 8, 6)
        hh.setSpacing(8)

        self.chk = QtWidgets.QCheckBox()
        self.chk.setChecked(False)  # 기본 OFF
        self.chk.toggled.connect(on_toggle)

        self.dot = QtWidgets.QLabel("●")
        self.dot.setFixedWidth(12)
        self.dot.setStyleSheet("color:#88bbff;font-size:10px;")

        title_lbl = QtWidgets.QLabel(tr("L → R 미러링"))
        title_lbl.setStyleSheet(
            "font-weight:bold;font-size:12px;background:transparent;color:#eee;")

        self.arrow = QtWidgets.QLabel("▸")
        self.arrow.setFixedWidth(14)
        self.arrow.setStyleSheet("color:#555;font-size:11px;background:transparent;")

        hh.addWidget(self.chk)
        hh.addWidget(self.dot)
        hh.addWidget(title_lbl, 1)
        hh.addWidget(self.arrow)

        self.header.mousePressEvent = self._on_header_click
        v.addWidget(self.header)

        self.body = QtWidgets.QWidget()
        self.body.setVisible(False)
        bl = QtWidgets.QVBoxLayout(self.body)
        bl.setContentsMargins(32, 6, 8, 8)
        bl.setSpacing(8)

        bl.addSpacing(12)

        note = QtWidgets.QLabel(
            tr("[L → R 미러링 기능 안내]\n"
            "이 옵션을 켜면 오른쪽(R) 파츠의 설정이 왼쪽(L)을 자동으로 따라가며 "
            "동기화됩니다.\n"
            "단, 색상은 자동으로 복사되지 않으므로 직접 지정해야 합니다.\n\n"
            "데이터 속성에 따라 다음과 같이 복사 방식이 다르게 적용됩니다.\n\n"
            "셰이프 데이터 : 사전등록 및 사용자 지정 형태는 선택한 미러 축"
            "(X, Y, Z)을 기준으로 대칭 반전되어 적용됩니다.\n\n"
            "옵션 데이터 : Offset 개수, IK 컨트롤 정렬 등 드롭다운이나 숫자로 "
            "지정하는 값은 반전 없이 왼쪽(L) 값과 동일하게 복사됩니다."))
        note.setStyleSheet("color:#999;font-size:11px;")
        note.setWordWrap(True)
        bl.addWidget(note)

        bl.addSpacing(12)

        axis_row = QtWidgets.QHBoxLayout()
        axis_row.setSpacing(8)
        axis_lbl = QtWidgets.QLabel(tr("미러 축"))
        axis_lbl.setStyleSheet("color:#999;font-size:11px;")
        _lbl_w(axis_lbl, 60)
        axis_row.addWidget(axis_lbl)
        self._axis_btns: Dict[str, QtWidgets.QPushButton] = {}
        for ax in ("X", "Y", "Z"):
            b = QtWidgets.QPushButton(ax)
            b.setCheckable(True)
            b.setFixedSize(26, 26)
            b.setStyleSheet("""
                QPushButton{background:#1e1e1e;border:1px solid #4a4a4a;
                            border-radius:3px;color:#999;font-size:11px;}
                QPushButton:hover{border-color:#777;}
                QPushButton:checked{background:#3a5a8a;color:#fff;border-color:#88bbff;}
            """)
            b.clicked.connect(partial(self._on_axis_click, ax, on_axis_change))
            axis_row.addWidget(b)
            self._axis_btns[ax] = b
        self._axis_btns["X"].setChecked(True)  # 마야 표준 기본값
        axis_row.addStretch()
        bl.addLayout(axis_row)

        v.addWidget(self.body)

    def _on_header_click(self, event):
        self._expanded = not self._expanded
        self.body.setVisible(self._expanded)
        self.arrow.setText("▾" if self._expanded else "▸")

    def set_expanded(self, expanded: bool):
        self._expanded = expanded
        self.body.setVisible(expanded)
        self.arrow.setText("▾" if expanded else "▸")

    def _on_axis_click(self, axis: str, on_axis_change):
        for a, b in self._axis_btns.items():
            b.setChecked(a == axis)
        on_axis_change(axis)


# ══════════════════════════════════════════════════════
#  단순 접이식 섹션 (체크박스/Offset/빌드버튼 없는 순수 아코디언)
# ══════════════════════════════════════════════════════

class CollapsibleSection(QtWidgets.QWidget):
    """헤더 클릭으로 펼치고/접는 단순 섹션. Guide Build/CTRL Build처럼
    온오프 토글이나 Offset 개수, 개별 빌드 버튼이 필요 없는 큰 단위
    블록을 감쌀 때 쓴다(ToggleSection은 그런 부가 요소가 항상 따라와
    여기엔 맞지 않는다)."""

    def __init__(self, title: str, expanded: bool = False, parent=None):
        super().__init__(parent)
        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        # 헤더 + 본문을 하나의 윤곽(테두리)으로 감싸는 바깥 프레임.
        # 헤더만 둥근 위쪽 모서리, 펼쳤을 때 본문까지 같은 테두리 폭
        # 안에 들어가도록 프레임 자체에 border를 둔다.
        self.frame = QtWidgets.QFrame()
        self.frame.setStyleSheet(
            "QFrame{background:transparent;border:none;border-radius:4px;}"
        )
        frame_v = QtWidgets.QVBoxLayout(self.frame)
        frame_v.setContentsMargins(0, 0, 0, 0)
        frame_v.setSpacing(0)

        self.header = QtWidgets.QWidget()
        self.header.setCursor(QtCore.Qt.PointingHandCursor)
        self.header.setStyleSheet(
            "QWidget{background:#3a3a3a;border-top-left-radius:4px;"
            "border-top-right-radius:4px;}"
            "QWidget:hover{background:#444444;}"
        )
        # 헤더 행 높이를 고정한다(42px = CTRL Build 헤더의 24x24
        # 아이콘 4개 기준 실제 높이) — 헤더에 add_header_widget으로
        # 아이콘을 넣은 섹션(CTRL Build)과 안 넣은 섹션(Guide/Deform
        # Build)의 헤더 높이가 내용물에 따라 제각각이던 문제를
        # 고정 높이로 통일해서 해결한다(바디
        # 내용에 따라 크기가 바뀌지 않고 항상 고정).
        self.header.setFixedHeight(42)
        hh = QtWidgets.QHBoxLayout(self.header)
        hh.setContentsMargins(10, 9, 10, 9)
        hh.setSpacing(8)

        self.arrow = QtWidgets.QLabel("▾" if expanded else "▸")
        self.arrow.setFixedWidth(14)
        self.arrow.setStyleSheet("color:#aaa;font-size:12px;background:transparent;")

        self.title_lbl = QtWidgets.QLabel(title)
        self.title_lbl.setStyleSheet(
            "font-weight:bold;font-size:13px;color:#eee;background:transparent;"
        )

        hh.addWidget(self.arrow)
        hh.addWidget(self.title_lbl, 1)
        self.header.mousePressEvent = self._on_header_click
        frame_v.addWidget(self.header)

        self.body = QtWidgets.QWidget()
        self.body.setVisible(expanded)
        self.body_layout = QtWidgets.QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(10, 8, 10, 10)
        self.body_layout.setSpacing(4)
        frame_v.addWidget(self.body)

        v.addWidget(self.frame)

        self._expanded = expanded

    def _on_header_click(self, event):
        self._expanded = not self._expanded
        self.body.setVisible(self._expanded)
        self.arrow.setText("▾" if self._expanded else "▸")

    def set_expanded(self, expanded: bool):
        self._expanded = expanded
        self.body.setVisible(expanded)
        self.arrow.setText("▾" if expanded else "▸")

    def add_widget(self, widget: QtWidgets.QWidget):
        self.body_layout.addWidget(widget)

    def add_header_widget(self, widget: QtWidgets.QWidget):
        """헤더 행(제목 오른쪽)에 위젯을 추가한다 — 전체 펼치기/접기
        같은, 이 섹션 전체에 영향을 주는 보조 컨트롤을 여기 둔다."""
        self.header.layout().addWidget(widget)

    def add_layout(self, layout):
        self.body_layout.addLayout(layout)


# ══════════════════════════════════════════════════════
#  토글 섹션 위젯 (재사용)
# ══════════════════════════════════════════════════════

class FlowLayout(QtWidgets.QLayout):
    """폭이 모자라면 다음 줄로 넘기는 레이아웃(Qt 공식 FlowLayout 예제를 옮김).
    애드본 "그룹 묶기" 칩처럼 개수가 에셋마다 달라지는 항목에 쓴다. 줄 수에 맞춰 높이가 늘어나도록 heightForWidth를 지원한다."""

    def __init__(self, parent=None, h_spacing=6, v_spacing=4):
        super().__init__(parent)
        self._items = []
        self._h, self._v = h_spacing, v_spacing
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self):
        # PySide6는 복수형 플래그 클래스(Orientations)가 없을 수 있어 단수 enum으로 대체.
        try:
            return QtCore.Qt.Orientations(0)
        except AttributeError:
            return QtCore.Qt.Orientation(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        return self._do_layout(QtCore.QRect(0, 0, width, 0), test_only=True)

    def setGeometry(self, rect):
        super().setGeometry(rect)
        self._do_layout(rect, test_only=False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QtCore.QSize()
        for it in self._items:
            size = size.expandedTo(it.minimumSize())
        m = self.contentsMargins()
        return size + QtCore.QSize(m.left() + m.right(), m.top() + m.bottom())

    def _do_layout(self, rect, test_only):
        m = self.contentsMargins()
        r = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, line_h = r.x(), r.y(), 0
        for it in self._items:
            hint = it.sizeHint()
            nx = x + hint.width() + self._h
            if nx - self._h > r.right() and line_h > 0:
                x, y = r.x(), y + line_h + self._v
                nx = x + hint.width() + self._h
                line_h = 0
            if not test_only:
                it.setGeometry(QtCore.QRect(QtCore.QPoint(x, y), hint))
            x = nx
            line_h = max(line_h, hint.height())
        return y + line_h - rect.y() + m.bottom()


_UP_AXIS_VAR = "RISO_UpAxis"


def _load_up_axis() -> str:
    """마지막으로 고른 업벡터(optionVar). 없으면 Z."""
    try:
        if cmds.optionVar(exists=_UP_AXIS_VAR):
            return "Y" if str(cmds.optionVar(q=_UP_AXIS_VAR)).upper() == "Y" else "Z"
    except Exception:  # noqa: BLE001
        pass
    return "Z"


def _save_up_axis(axis: str) -> None:
    try:
        cmds.optionVar(sv=(_UP_AXIS_VAR, "Y" if axis == "Y" else "Z"))
    except Exception:  # noqa: BLE001
        pass


class ToggleSection(QtWidgets.QWidget):
    """접기/펼치기 + 온오프 토글이 있는 섹션."""

    def __init__(self, title: str, color: str = "#888", parent=None):
        super().__init__(parent)
        self._expanded = False
        self._offset_spin = None

        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        # 헤더
        self.header = QtWidgets.QWidget()
        self.header.setCursor(QtCore.Qt.PointingHandCursor)
        self.header.setStyleSheet(
            "QWidget{background:#2a2a2a;border-radius:3px;}"
            "QWidget:hover{background:#303030;}"
        )
        hh = QtWidgets.QHBoxLayout(self.header)
        hh.setContentsMargins(8, 6, 8, 6)
        hh.setSpacing(8)

        self.chk = QtWidgets.QCheckBox()
        self.chk.setChecked(True)
        # CTRL Build에서 켜고 끌 수 있는 섹션인지 — Addbone만 True(그 밖은 체크 칸을 숨기고 항상 빌드)
        self.toggleable = False

        self.dot = QtWidgets.QLabel("●")
        self.dot.setFixedWidth(12)
        self.dot.setStyleSheet(f"color:{color};font-size:10px;")

        self.title_lbl = QtWidgets.QLabel(title)
        self.title_lbl.setStyleSheet("font-weight:bold;font-size:12px;background:transparent;")

        self.arrow = QtWidgets.QLabel("▸")
        self.arrow.setFixedWidth(14)
        self.arrow.setStyleSheet("color:#555;font-size:11px;background:transparent;")

        hh.addWidget(self.chk)
        hh.addWidget(self.dot)
        hh.addWidget(self.title_lbl, 1)
        hh.addWidget(self.arrow)

        self.header.mousePressEvent = self._on_header_click
        v.addWidget(self.header)

        # 본문 컨테이너
        self.body = QtWidgets.QWidget()
        self.body.setVisible(False)
        self.body_layout = QtWidgets.QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(32, 6, 8, 8)
        self.body_layout.setSpacing(5)

        # Offset 개수
        self._offset_spin = QtWidgets.QSpinBox()
        self._offset_spin.setRange(1, 100)
        self._offset_spin.setValue(1)
        self._offset_spin.setFixedHeight(24)
        self._offset_spin.setFixedWidth(80)
        self._off_row = QtWidgets.QHBoxLayout()
        self._off_row.setSpacing(8)
        off_lbl = QtWidgets.QLabel(tr("Offset 개수"))
        off_lbl.setStyleSheet("color:#999;font-size:11px;")
        _lbl_w(off_lbl, 120)
        self._off_row.addWidget(off_lbl)
        self._off_row.addWidget(self._offset_spin)
        self._off_row.addStretch()
        self.body_layout.addLayout(self._off_row)

        v.addWidget(self.body)

    def finalize(self):
        """예전엔 여기서 개별 빌드 버튼을 최하단에 배치했다 — 컴포넌트
        간 상호 의존(constraint 등)이 촘촘해서 개별 빌드 순서에 따라
        결과가 달라지는 문제가 있어 버튼 자체를 없앴다. 호출부가
        수십 곳에 남아있어 메서드는 유지하되 아무 것도 안 한다."""
        pass

    def set_dot_color(self, hex_color: str):
        """헤더의 원형 점 색상을 변경한다 (ColorSelector 연동용)."""
        self.dot.setStyleSheet(f"color:{hex_color};font-size:10px;background:transparent;")

    def add_option(self, label: str, widget: QtWidgets.QWidget):
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(8)
        lbl = QtWidgets.QLabel(label)
        lbl.setStyleSheet("color:#999;font-size:11px;")
        _lbl_w(lbl, 120)
        row.addWidget(lbl)
        row.addWidget(widget)
        row.addStretch()
        self.body_layout.addLayout(row)
        return row

    def set_offset_mirrored(self, enabled: bool):
        """R 섹션의 'Offset 개수' 스핀박스를 L→R 미러링 시 오버라이드
        라벨로 바꾼다 — 라벨("Offset 개수")은 그대로 두고, 스핀박스
        자리만 "◀ L 미러링 적용됨"으로 바뀐다(IK 컨트롤 정렬 드롭다운과
        동일한 방식)."""
        if not hasattr(self, "_offset_mirror_label"):
            self._offset_mirror_label = QtWidgets.QLabel(tr("◀ L 미러링 적용됨"))
            self._offset_mirror_label.setStyleSheet(
                "color:#88bbff;font-size:11px;font-style:italic;")
            self._offset_mirror_label.setVisible(False)
            self._off_row.insertWidget(2, self._offset_mirror_label)
        self._offset_spin.setVisible(not enabled)
        self._offset_mirror_label.setVisible(enabled)

    def set_enabled_mirrored(self, enabled: bool):
        """R 섹션의 On/Off 체크박스(self.chk)를 L→R 미러링 시 숨긴다
        — disable(잠금, 헷갈릴 수 있음) 대신 아예 안 보이게 해서,
        "이건 L을 따라간다"를 명확히 한다. 기존 여백 구조는 그대로
        유지(setRetainSizeWhenHidden)해서 숨겨져도 레이아웃이 안
        움직인다. 실제 체크 상태 자체(L을 따라가는 값)는 별도로
        setChecked한다."""
        _policy = self.chk.sizePolicy()
        if not getattr(self, "toggleable", True):
            # 켜기·끄기가 없는 섹션(Addbone 외) — 미러링과 상관없이 항상 숨기고 자리도 남기지 않는다
            # (미러링을 끌 때 R 체크 칸이 다시 나타나고 R만 한 칸 밀려 보이던 문제)
            _policy.setRetainSizeWhenHidden(False)
            self.chk.setSizePolicy(_policy)
            self.chk.setVisible(False)
            return
        _policy.setRetainSizeWhenHidden(True)
        self.chk.setSizePolicy(_policy)
        self.chk.setVisible(not enabled)

    def add_widget(self, widget: QtWidgets.QWidget):
        self.body_layout.addWidget(widget)

    def add_separator(self):
        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.HLine)
        sep.setStyleSheet("QFrame{color:#333;}")
        self.body_layout.addWidget(sep)

    def _on_header_click(self, event):
        self._expanded = not self._expanded
        self.body.setVisible(self._expanded)
        self.arrow.setText("▾" if self._expanded else "▸")

    def get_offset_count(self) -> int:
        if self._offset_spin:
            return self._offset_spin.value()
        return 1

    def set_expanded(self, expanded: bool):
        self._expanded = expanded
        self.body.setVisible(expanded)
        self.arrow.setText("▾" if expanded else "▸")


# ══════════════════════════════════════════════════════
#  순수 그룹핑 컨테이너 (L_arm / R_arm / L_leg / R_leg 등)
# ══════════════════════════════════════════════════════

class SectionGroup(QtWidgets.QWidget):
    """
    개별 설정/체크박스 없이, 자식 ToggleSection들을 묶어서
    들여쓰기와 함께 보여주는 순수 그룹 컨테이너.
    """

    def __init__(self, title: str, color: str = "#888", parent=None):
        super().__init__(parent)
        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(2)

        self.header = QtWidgets.QWidget()
        self.header.setCursor(QtCore.Qt.PointingHandCursor)
        self.header.setStyleSheet(
            "QWidget{background:#222;border-radius:3px;}"
            "QWidget:hover{background:#272727;}"
        )
        hh = QtWidgets.QHBoxLayout(self.header)
        hh.setContentsMargins(8, 5, 8, 5)
        hh.setSpacing(8)

        self.chk_all = QtWidgets.QCheckBox()
        self.chk_all.setChecked(True)
        self.toggleable = False                     # ToggleSection과 같은 뜻(Addbone 그룹만 True)
        self.chk_all.setCursor(QtCore.Qt.PointingHandCursor)
        self.chk_all.setToolTip(tr("{p0} 전체 켜기/끄기", p0=title))
        self.chk_all.stateChanged.connect(self._on_toggle_all)
        # ToggleSection의 On/Off 미러링 헬퍼(_register_enabled_mirror)가
        # ".chk" 속성 하나만 기대하므로, SectionGroup도 같은 이름으로
        # 별칭을 둬서 그 헬퍼를 그대로 재사용할 수 있게 한다.
        self.chk = self.chk_all

        self.title_lbl = QtWidgets.QLabel(title)
        self.title_lbl.setStyleSheet(
            "font-weight:bold;font-size:12px;color:#ddd;background:transparent;"
        )

        # ▲▼(U+25B2/25BC)는 Maya Qt 폰트에서 깨져 보였고, ▾▸로 바꿔도
        # QPushButton 안에서는 글자 자체가 안 그려지는 문제가 있었다.
        # 반면 이 앱의 다른 곳(헤더 화살표 등)은 전부 QLabel로 같은
        # 문자를 문제없이 그리고 있으므로, 여기도 QPushButton이 아니라
        # 클릭 가능한 QLabel로 만든다(헤더 자체와 동일한 패턴).
        self._btn_expand_children = QtWidgets.QLabel("▾")
        self._btn_collapse_children = QtWidgets.QLabel("▸")
        for _b in (self._btn_expand_children, self._btn_collapse_children):
            _b.setFixedSize(20, 20)
            _b.setAlignment(QtCore.Qt.AlignCenter)
            _b.setStyleSheet(
                "QLabel{color:#999;font-size:16px;background:transparent;"
                "border-radius:3px;}"
                "QLabel:hover{color:#dddd66;background:#3a3a22;}"
            )
            _b.setCursor(QtCore.Qt.PointingHandCursor)
        self._btn_expand_children.setToolTip(tr("{p0} 전체 펼치기", p0=title))
        self._btn_collapse_children.setToolTip(tr("{p0} 전체 접기", p0=title))
        self._btn_expand_children.mousePressEvent = lambda e: self._expand_children()
        self._btn_collapse_children.mousePressEvent = lambda e: self._collapse_children()

        hh.addWidget(self.chk_all)
        hh.addWidget(self.title_lbl, 1)
        hh.addWidget(self._btn_expand_children)
        hh.addWidget(self._btn_collapse_children)
        self.header.mousePressEvent = self._on_header_click
        v.addWidget(self.header)

        # 자식 컨테이너 (들여쓰기)
        self._expanded = True
        self._children: List[QtWidgets.QWidget] = []
        self.body = QtWidgets.QWidget()
        self.body_layout = QtWidgets.QVBoxLayout(self.body)
        self.body_layout.setContentsMargins(18, 4, 0, 4)
        self.body_layout.setSpacing(4)
        v.addWidget(self.body)

    def add_child(self, widget: QtWidgets.QWidget):
        self.body_layout.addWidget(widget)
        self._children.append(widget)

    def _expand_children(self):
        self.set_expanded(True)
        for c in self._children:
            if hasattr(c, "set_expanded"):
                c.set_expanded(True)

    def _collapse_children(self):
        for c in self._children:
            if hasattr(c, "set_expanded"):
                c.set_expanded(False)

    def _on_toggle_all(self, state):
        checked = bool(state)
        for c in self._children:
            if hasattr(c, "chk"):
                c.chk.setChecked(checked)

    def set_enabled_mirrored(self, enabled: bool):
        """ToggleSection과 동일한 패턴 — R 그룹의 '전체 켜기/끄기'
        체크박스(chk_all, chk로 별칭)를 L→R 미러링 시 숨긴다. 기존
        여백은 setRetainSizeWhenHidden으로 유지."""
        _policy = self.chk_all.sizePolicy()
        if not getattr(self, "toggleable", True):
            # ToggleSection과 같은 이유 — 켜기·끄기가 없는 그룹은 항상 숨김, 자리 없음
            _policy.setRetainSizeWhenHidden(False)
            self.chk_all.setSizePolicy(_policy)
            self.chk_all.setVisible(False)
            return
        _policy.setRetainSizeWhenHidden(True)
        self.chk_all.setSizePolicy(_policy)
        self.chk_all.setVisible(not enabled)

    def _on_header_click(self, event):
        self._expanded = not self._expanded
        self.body.setVisible(self._expanded)

    def set_expanded(self, expanded: bool):
        self._expanded = expanded
        self.body.setVisible(expanded)


# ══════════════════════════════════════════════════════
#  메인 윈도우
# ══════════════════════════════════════════════════════

class _GlobalToolTipDelay(QtCore.QObject):
    """이 플러그인 창 안의 모든 setToolTip() 툴팁이 항상 정확히
    DELAY_MS 후에 뜨도록 통일한다. OS/Qt 기본 대기시간은 환경마다
    제각각(체감상 최대 3초 가까이 걸리기도 함)이라, 이벤트 필터로
    직접 타이밍을 잡는다. 나중에 툴팁이 더 늘어나도 이 클래스 하나로
    전부 동일하게 적용된다.

    안전을 위해 이 창(window) 소속 위젯에만 개입하고, Maya의 다른
    UI(메인 툴바 등)의 툴팁 동작은 건드리지 않는다."""

    DELAY_MS = 500

    def __init__(self, window: QtWidgets.QWidget):
        super().__init__(window)
        self._window = window
        self._timer = QtCore.QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._show)
        self._pending_widget = None

    def eventFilter(self, obj, event):
        # 창이 파괴되는 도중(셸프로 다시 열 때 등) 이미 사라진 창을 건드리면
        # RuntimeError가 나고, 그 오류 출력이 다시 이벤트를 만들어 연쇄로 불어나
        # Maya가 멈출 수 있다 — 첫 오류에서 필터를 스스로 떼어 내 끊는다.
        try:
            return self._filter(obj, event)
        except RuntimeError:
            try:
                QtWidgets.QApplication.instance().removeEventFilter(self)
            except Exception:  # noqa: BLE001
                pass
            return False

    def _filter(self, obj, event):
        et = event.type()
        if not isinstance(obj, QtWidgets.QWidget) or not self._window.isAncestorOf(obj):
            return False
        if et == QtCore.QEvent.ToolTip:
            # 기본 즉시 처리를 막고, 우리가 딜레이를 직접 제어한다.
            return True
        if et == QtCore.QEvent.Enter:
            tip = obj.toolTip()
            if tip:
                self._pending_widget = obj
                self._timer.start(self.DELAY_MS)
        elif et in (QtCore.QEvent.Leave, QtCore.QEvent.MouseButtonPress):
            self._timer.stop()
            QtWidgets.QToolTip.hideText()
            self._pending_widget = None
        return False

    def _show(self):
        if self._pending_widget is not None:
            tip = self._pending_widget.toolTip()
            if tip:
                QtWidgets.QToolTip.showText(
                    QtGui.QCursor.pos(), tip, self._pending_widget)


class _AlwaysChecked:
    """필수(체크박스 없음) 항목을 sub_ctrl_checks에 등록할 때 쓰는
    더미 — isChecked()가 항상 True를 반환해서 실제 QCheckBox처럼
    다룰 수 있게 한다."""
    @staticmethod
    def isChecked():
        return True


class RigBuilderWindow(MayaQWidgetDockableMixin, QtWidgets.QWidget):

    def __init__(self, parent=None):
        super().__init__(parent=parent)
        self.setObjectName(WINDOW_NAME)
        self.setWindowTitle("RISO Rig")
        self.setStyleSheet(_S)
        self.setMinimumWidth(360)
        # 이 창 안의 모든 툴팁이 항상 1초 후에 뜨도록 통일한다
        # (OS 기본값은 환경마다 제각각이라 최대 3초 가까이 걸리기도 함).
        self._tooltip_delay = _GlobalToolTipDelay(self)
        QtWidgets.QApplication.instance().installEventFilter(self._tooltip_delay)
        self._analyzer = SkeletonAnalyzer()
        # Mixamo 관련 메서드(clear_mixamo_keys/rename_mixamo_rig/
        # fix_mixamo_orient)가 실패 시 로그를 남기려고 시도하는데,
        # 이 연결이 없으면 조용히 아무 로그도 안 남는다.
        self._analyzer._log_fn = self._log
        self._hier: Optional[HierarchyCheckResult] = None
        self._detected: List[DetectedComponent] = []
        self._builder = None
        self._sections: Dict[str, ToggleSection] = {}
        self._shape_selectors: Dict[str, ShapeSelector] = {}
        self._color_selectors: Dict[str, ColorSelector] = {}
        self._sub_ctrl_checks: Dict[str, QtWidgets.QCheckBox] = {}
        self._orient_mode_combos: Dict[str, QtWidgets.QComboBox] = {}
        self._ik_transition_type_combos: Dict[str, QtWidgets.QComboBox] = {}
        self._guide_built = False  # Guide Build를 한 번 실행해야 CTRL Build가 가능
        # L→R 셰이프 미러링 — L_arm/L_leg의 컨트롤 셰이프 섹션을
        # R_arm/R_leg가 그대로 이어받도록 하는 기능. 빌드 순서상
        # L을 먼저 완전히 만들고 R을 만드는 구조라 L→R 단방향만 지원.
        self._mirror_lr_enabled = False
        self._mirror_axis = "X"  # 기본값: 마야 표준 좌우대칭 축
        self._mirror_pairs: List[tuple] = []  # [(r_selector, l_selector), ...]
        self._orient_mirror_pairs: List[tuple] = []  # [(r_combo, l_combo), ...] — 드롭다운(정렬 모드) 전용
        self._orient_mirror_saved_state: List[tuple] = []  # [(r_combo, 원래_index), ...]
        self._offset_mirror_pairs: List[tuple] = []  # [(r_section, r_spin, l_spin), ...] — Offset 개수 전용
        # [(r_section, l_section), ...] — Clavicle/Arm/Twist/Finger/
        # Leg/Toe 등 On/Off 토글 전용. r_section.chk를 l_section.chk에
        # 라이브로 동기화한다(값은 빌드 시점이 아니라 즉시 반영).
        self._enabled_mirror_pairs: List[tuple] = []
        self._offset_mirror_saved_state: List[tuple] = []  # [(r_spin, 원래_value), ...]
        self._section_groups: List["SectionGroup"] = []  # 전체 펼치기/접기 대상
        # key("{side}_arm"/"{side}_leg") -> SectionGroup. L→R 그룹
        # 전체 On/Off 미러링(chk_all)에서 L 쪽 그룹을 이름으로 찾기
        # 위한 용도.
        self._group_sections: Dict[str, "SectionGroup"] = {}
        self._mirror_temp_nodes: List[str] = []  # 빌드 후 정리할 임시 미러 커브
        self._mirror_saved_state: List[dict] = []  # 빌드 전 R 위젯 원본 상태 스냅샷
        # CtrlBuilder를 매 빌드마다 새로 만들지 않고 재사용한다 — 그래야
        # 개별 섹션 빌드를 여러 번 호출해도 self._builder._created_nodes
        # 에 전체 세션의 생성 기록이 누적되어, '리그 초기화(되돌리기)'
        # 가 지금까지 만든 모든 것을 정확히 파악할 수 있다.
        self._builder = CtrlBuilder()
        # 팔다리 리깅에 필요한 필수 플러그인(quatNodes 등)을 UI가
        # 뜨는 시점에 미리 로드해둔다 — 빌드 시작 시점에도 한 번 더
        # 확인하지만(build() 안에서), 여기서 미리 켜두면 Script
        # Editor에서 수동으로 eulerToQuat/quatToEuler 커맨드를 써도
        # 바로 작동한다.
        for _plugin in CtrlBuilder._REQUIRED_PLUGINS:
            self._builder._ensure_plugin_loaded(_plugin)
        self._build_ui()
        QtCore.QTimer.singleShot(0, _lbl_align_all)   # 다 그린 뒤 라벨 열 맞춤

    def _build_ui(self):
        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(6, 6, 6, 6)
        v.setSpacing(0)
        self.main_tabs = QtWidgets.QTabWidget()
        self.main_tabs.addTab(self._make_manual_tab(), tr("설명서"))
        self.main_tabs.addTab(self._make_empty_tab(), "Skeleton Builder")
        self.main_tabs.addTab(self._make_skeleton_tab(), "Skeleton Analyzer")
        self.main_tabs.addTab(self._make_ctrl_build_tab(), "Ctrl Builder")
        _plugin_setting_index = self.main_tabs.addTab(
            self._make_plugin_setting_tab(), "Plugin Setting")

        # Plugin Setting 탭으로 전환될 때마다 "계층 네이밍 방식"
        # 섹션을 최신 분석 결과로 다시 그린다. Skeleton Analyzer가
        # 분석을 완료하는 시점에 Plugin Setting을 직접 갱신해줄
        # 필요는 없다 — 탭이 한 번에 하나씩만 보이는 구조상, 분석
        # 버튼을 누르는 순간 사용자는 이미 Skeleton Analyzer 탭에
        # 있으므로(Plugin Setting은 그 순간 안 보이는 상태), "탭
        # 전환 시 갱신"이랑 "분석 완료 즉시 갱신" 두 방식이 결과적
        # 으로 완전히 동일하다.
        def _on_main_tab_changed(index):
            if index == _plugin_setting_index:
                self._refresh_hierarchy_naming_section()
                self._refresh_limb_ik_ctrl_section()
                self._refresh_unreal_file_name()

        self.main_tabs.currentChanged.connect(_on_main_tab_changed)

        v.addWidget(self.main_tabs, 1)
        v.addWidget(self._make_log())

    # ════════════════════════════════════════════════
    #  Plugin Setting 탭 — 리그 자체가 아니라 "이 도구를 어떻게 쓸지"
    #  에 대한 개인 취향 설정. Ctrl Setting(리그 정책)과는 성격이
    #  달라서 별도 탭으로 분리했다. ToggleSection/CollapsibleSection을
    #  쓰면 창 첫 렌더링 시 깜빡임이 재현돼서(테스트로 확인됨),
    #  가장 단순한 QGroupBox로만 구성한다.
    # ════════════════════════════════════════════════

    def _make_manual_tab(self):
        """설명서 탭 — 스크롤 한 화면에 그룹 상자가 차례로 쌓이는 구조.
        본문은 ui/manual_content.py에서 읽는다(언어별)."""
        from . import manual_content as mc
        w = QtWidgets.QWidget()
        outer_v = QtWidgets.QVBoxLayout(w)
        outer_v.setContentsMargins(0, 0, 0, 0)
        outer_v.setSpacing(0)

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea{border:none;background:transparent;}")
        inner = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(inner)
        v.setContentsMargins(14, 14, 14, 14)
        v.setSpacing(12)

        def make_box(text: str) -> QtWidgets.QLabel:
            lbl = QtWidgets.QLabel(text)
            lbl.setWordWrap(True)
            lbl.setTextFormat(QtCore.Qt.RichText)
            lbl.setStyleSheet(
                "QLabel{background:#1a1a1a;"
                "padding:10px 12px;color:#bbb;font-size:12px;}"
            )
            return lbl

        for _i, (_key, title, boxes) in enumerate(mc.MANUAL.get(i18n.get_language()) or mc.MANUAL["ko"]):
            if not title:                       # 제목 없는 섹션 — 그룹 없이 상자만
                for text in boxes:
                    v.addWidget(make_box(text))
                if _i == 0:                     # 첫 번째 설명 칸 바로 아래 — '지원하는 스켈레톤'(접는 섹션, 기본 펼침)
                    try:
                        from .skeleton_section import SkeletonSection
                        v.addWidget(SkeletonSection())
                    except Exception as _sse:  # noqa: BLE001 — 설명서가 안 열리는 일은 없게
                        v.addWidget(make_box(tr("그림을 불러오지 못했습니다: {p0}", p0=_sse)))
                continue
            grp = QtWidgets.QGroupBox(title)
            gv = QtWidgets.QVBoxLayout(grp)
            gv.setSpacing(8)
            for text in boxes:
                gv.addWidget(make_box(text))
            v.addWidget(grp)

        v.addStretch()
        scroll.setWidget(inner)
        outer_v.addWidget(scroll)
        return w

    def _make_plugin_setting_tab(self):
        w = QtWidgets.QWidget()
        outer_v = QtWidgets.QVBoxLayout(w)
        outer_v.setContentsMargins(0, 0, 0, 0)
        outer_v.setSpacing(0)

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea{border:none;background:transparent;}")
        inner = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(inner)
        v.setContentsMargins(14, 14, 14, 14)
        v.setSpacing(12)

        def make_box_container() -> QtWidgets.QWidget:
            # 텍스트 상자와 같은 톤 — 배경색만
            # 맞춘다(체크박스를 담아야 해서 QWidget으로 만듦).
            box = QtWidgets.QWidget()
            box.setStyleSheet(
                "QWidget{background:#1a1a1a;}"
            )
            return box

        # 언어 — 어떤 언어 상태에서도 찾을 수 있게 제목은 세 언어로 고정.
        # 고른 언어는 optionVar에 저장돼 Maya를 껐다 켜도 유지된다(i18n.py)
        grp_lang = QtWidgets.QGroupBox("Language · 언어 · 言語")
        gv_lang = QtWidgets.QVBoxLayout(grp_lang)
        box_lang = make_box_container()
        box_lang_v = QtWidgets.QVBoxLayout(box_lang)
        box_lang_v.setContentsMargins(12, 10, 12, 10)
        self._cmb_language = QtWidgets.QComboBox()
        for _code, _name in i18n.LANGUAGES:
            self._cmb_language.addItem(_name, userData=_code)
        _ci = self._cmb_language.findData(i18n.get_language())
        self._cmb_language.setCurrentIndex(_ci if _ci >= 0 else 0)
        self._cmb_language.currentIndexChanged.connect(self._on_language_changed)
        box_lang_v.addWidget(self._cmb_language)
        gv_lang.addWidget(box_lang)
        v.addWidget(grp_lang)

        grp = QtWidgets.QGroupBox(tr("로그 출력"))
        gv = QtWidgets.QVBoxLayout(grp); gv.setSpacing(8)
        box1 = make_box_container()
        box1_v = QtWidgets.QVBoxLayout(box1)
        box1_v.setContentsMargins(12, 10, 12, 10)
        self.chk_show_diag_log = QtWidgets.QCheckBox(tr("진단 로그 표시"))
        self.chk_show_diag_log.setChecked(False)
        self.chk_show_diag_log.setStyleSheet("color:#bbb;font-size:12px;")
        box1_v.addWidget(self.chk_show_diag_log)
        gv.addWidget(box1)
        v.addWidget(grp)

        grp2 = QtWidgets.QGroupBox(tr("가이드 로케이터"))
        gv2 = QtWidgets.QVBoxLayout(grp2); gv2.setSpacing(8)
        box2 = make_box_container()
        box2_v = QtWidgets.QVBoxLayout(box2)
        box2_v.setContentsMargins(12, 10, 12, 10)
        self.chk_delete_guides = QtWidgets.QCheckBox(tr("가이드 로케이터 함께 지우기"))
        # 기본값 True(기존 동작 유지) — CTRL Build 진행 중 각 가이드를
        # 다 쓰면 지우고, 리그 초기화 시에도 남은 가이드를 정리한다.
        # 끄면 가이드가 안 지워지고 살아남아서, 다음에 다시 빌드할 때
        # 위치를 다시 안 잡아도 된다(대신 씬에 안 쓰는 로케이터가
        # 계속 남아있게 됨 — 취향에 따라 선택).
        self.chk_delete_guides.setChecked(True)
        self.chk_delete_guides.setStyleSheet("color:#bbb;font-size:12px;")
        box2_v.addWidget(self.chk_delete_guides)
        gv2.addWidget(box2)
        v.addWidget(grp2)

        # 글로벌 스케일 사용 — 기본 켬, 켤 때마다 켬으로 시작.
        # 끄면 계층 검사(①)에서 GlobalScale_bone을 만들지 않고 루트 뼈가 최상위가 되며,
        # 빌드 때 tier1 컨트롤의 Global_Scale을 1로 잠그고 숨긴다. 분석 뒤에 바꾸면
        # 반영되지 않으니 계층 검사부터 다시 해야 한다.
        grp_gs = QtWidgets.QGroupBox(tr("리그 기준"))
        gv_gs = QtWidgets.QVBoxLayout(grp_gs)
        gv_gs.setSpacing(8)
        box_gs = make_box_container()
        box_gs_v = QtWidgets.QVBoxLayout(box_gs)
        box_gs_v.setContentsMargins(12, 10, 12, 10)
        self.chk_global_scale_on = QtWidgets.QCheckBox(tr("글로벌 스케일 사용"))
        self.chk_global_scale_on.setChecked(True)
        self.chk_global_scale_on.setStyleSheet("color:#bbb;font-size:12px;")
        self.chk_global_scale_on.setToolTip(
            tr("끄면 GlobalScale_bone 널을 만들지 않아 루트 뼈가 최상위가 되고, "
            "Global_Scale 속성은 1로 잠깁니다. 스켈레톤 분석 전에 정해 주십시오 — "
            "분석 뒤에 바꾸면 계층 검사부터 다시 진행해야 반영됩니다"))

        def _gs_changed(on):
            if getattr(self, "_hier", None) is not None:
                self._log(tr("글로벌 스케일 설정을 바꿨습니다 — 이미 분석한 결과엔 반영되지 않습니다. "
                          "① 계층 검사부터 다시 해 주십시오"), level="경고")
        self.chk_global_scale_on.toggled.connect(_gs_changed)
        box_gs_v.addWidget(self.chk_global_scale_on)

        # 업벡터 — 최상위 노드(① 계층 검사가 만드는 GlobalScale_bone·root 널, 또는 ③ 일반화의 root 조인트)가
        # 어느 축을 위로 둘지. Z = Unreal(Rx −90), Y = Unity(회전 없음). 마지막 선택을 기억한다(optionVar).
        _up_row = QtWidgets.QHBoxLayout(); _up_row.setSpacing(12)
        _up_lbl = QtWidgets.QLabel(tr("업벡터")); _up_lbl.setStyleSheet("color:#bbb;font-size:12px;")
        self.rb_up_z = QtWidgets.QRadioButton(tr("Z — Unreal"))
        self.rb_up_y = QtWidgets.QRadioButton(tr("Y — Unity"))
        for _rb in (self.rb_up_z, self.rb_up_y):
            _rb.setStyleSheet("color:#bbb;font-size:12px;")
        _up_grp = QtWidgets.QButtonGroup(grp_gs); _up_grp.addButton(self.rb_up_z); _up_grp.addButton(self.rb_up_y)
        (self.rb_up_y if _load_up_axis() == "Y" else self.rb_up_z).setChecked(True)
        _up_tip = tr("최상위 노드의 업벡터. Z(Unreal)는 로컬 Z가 위(Rx −90), Y(Unity)는 회전 없음. "
                     "① 계층 검사가 만드는 널과 ③ 일반화의 root 조인트에 적용됩니다. 스켈레톤 분석 전에 정해 주십시오")
        for _w in (_up_lbl, self.rb_up_z, self.rb_up_y):
            _w.setToolTip(_up_tip)

        def _up_changed(_on):
            _save_up_axis(self._up_axis())
            if getattr(self, "_hier", None) is not None:
                self._log(tr("업벡터 설정을 바꿨습니다 — 이미 분석한 결과엔 반영되지 않습니다. "
                          "① 계층 검사부터 다시 해 주십시오"), level="경고")
        self.rb_up_z.toggled.connect(_up_changed)
        _up_row.addWidget(_up_lbl); _up_row.addWidget(self.rb_up_z); _up_row.addWidget(self.rb_up_y)
        _up_row.addStretch(1)
        box_gs_v.addLayout(_up_row)
        gv_gs.addWidget(box_gs)
        v.addWidget(grp_gs)

        # 엔진 내보내기 — 리그 기준 바로 아래. 소제목(언리얼 컨트롤릭) + 버튼만, 저장 위치는 버튼을 누르면 Maya 저장 창에서
        grp_ue = QtWidgets.QGroupBox(tr("엔진 내보내기"))
        gv_ue = QtWidgets.QVBoxLayout(grp_ue)
        gv_ue.setSpacing(8)
        box_ue = make_box_container()
        box_ue_v = QtWidgets.QVBoxLayout(box_ue)
        box_ue_v.setContentsMargins(12, 10, 12, 10)
        box_ue_v.setSpacing(4)
        _ue_sub = QtWidgets.QLabel(tr("언리얼 컨트롤릭"))
        _ue_sub.setStyleSheet("QLabel{color:#999;font-size:11px;}")
        box_ue_v.addWidget(_ue_sub)
        self._btn_unreal_export = QtWidgets.QPushButton(tr("언리얼 컨트롤릭 내보내기"))
        self._btn_unreal_export.setFixedHeight(30)
        self._btn_unreal_export.setToolTip(
            tr("Ctrl Builder로 빌드한 리그를 읽어, 언리얼에서 그대로 실행하는 컨트롤릭 빌드 스크립트 하나로 저장합니다. "
               "언리얼에서 SkeletalMesh를 선택한 뒤 툴 › Python 스크립트 실행으로 이 파일을 엽니다. "
               "언어는 지금 RISO 언어를 따르며 언리얼 빌드 로그도 같은 언어로 나옵니다"))
        self._btn_unreal_export.clicked.connect(self._on_unreal_export)
        box_ue_v.addWidget(self._btn_unreal_export)
        gv_ue.addWidget(box_ue)
        v.addWidget(grp_ue)

        # ── 축 판정 방식 — "컨트롤러 설정"과는 별도의 독립 섹션.
        # 3D에서는 뼈 하나의 위치 정보만으로 완벽한 정답을 계산할 수
        # 없는 경우(무릎이 거의 일직선인 스켈레톤 등)가 있어서, 계산
        # 방식을 하나로 못 박기보다 두 방식을 사용자가 직접 골라
        # 시도해볼 수 있게 한다 — 방식1로 빌드해서 눈으로 확인하고,
        # 이상하면 리셋 후 방식2로 다시 빌드하는 식. Spine/Leg/Arm이
        # 서로 완전히 독립된 설정이라(하나가 불안정해도 다른 건
        # 멀쩡할 수 있음) 순서대로 나열한다.
        grp_axis = QtWidgets.QGroupBox(tr("축 판정 방식"))
        gv_axis = QtWidgets.QVBoxLayout(grp_axis); gv_axis.setSpacing(8)
        box_axis = make_box_container()
        box_axis_v = QtWidgets.QVBoxLayout(box_axis)
        box_axis_v.setContentsMargins(12, 10, 12, 10)

        def _add_axis_method_radios(label_prefix, radios_attr, override_attr,
                                    has_primary_section=False,
                                    primary_radios_attr=None,
                                    individual_categories=None):
            # Primary/Secondary를 QGridLayout으로 나란히(같은 행에)
            # 배치한다 — Primary는 1열, Secondary는 2열. Spine은 Primary 섹션 자체가 없어서
            # (자식이 항상 1개인 선형 체인이라 관절별 독립 감지가
            # 불필요) Secondary만 1열에 나온다.
            _grid_w = QtWidgets.QWidget()
            _grid = QtWidgets.QGridLayout(_grid_w)
            _grid.setContentsMargins(0, 0, 0, 0)
            _grid.setHorizontalSpacing(24)
            _grid.setVerticalSpacing(2)
            box_axis_v.addWidget(_grid_w)

            _sec_col = 1 if has_primary_section else 0

            if has_primary_section:
                _pri_lbl_hdr = QtWidgets.QLabel(tr("{p0} Primary 축 판정", p0=label_prefix))
                _pri_lbl_hdr.setStyleSheet("color:#999;font-size:11px;")
                _grid.addWidget(_pri_lbl_hdr, 0, 0)

                setattr(self, primary_radios_attr, {})
                _pri_group = QtWidgets.QButtonGroup(box_axis)
                for _row, (_v, _rlabel) in enumerate((
                    ("broadcast", tr("브로드캐스트 (기본값)")),
                    ("independent", tr("관절별 독립 감지")),
                ), start=1):
                    _rb = QtWidgets.QRadioButton(_rlabel)
                    _rb.setStyleSheet(
                        "QRadioButton{color:#bbb;font-size:12px;}"
                        "QRadioButton:disabled{color:#5a5a5a;}")
                    _rb.setChecked(_v == "broadcast")
                    _pri_group.addButton(_rb)
                    _grid.addWidget(_rb, _row, 0)
                    getattr(self, primary_radios_attr)[_v] = _rb

            # Secondary 축 판정 — Spine/Leg/Arm 전부 있다(원래 방식1/2).
            _lbl = QtWidgets.QLabel(tr("{p0} Secondary 축 판정", p0=label_prefix))
            _lbl.setStyleSheet("color:#999;font-size:11px;")
            _grid.addWidget(_lbl, 0, _sec_col)

            setattr(self, radios_attr, {})
            _group = QtWidgets.QButtonGroup(box_axis)
            for _row, (_v, _rlabel) in enumerate((
                ("1", tr("방식1 — 월드업 기준 (기본값)")),
                ("2", tr("방식2 — side_vec 기준(primary×월드업)")),
            ), start=1):
                _rb = QtWidgets.QRadioButton(_rlabel)
                _rb.setStyleSheet(
                    "QRadioButton{color:#bbb;font-size:12px;}"
                    "QRadioButton:disabled{color:#5a5a5a;}")
                _rb.setChecked(_v == "1")
                _group.addButton(_rb)
                _grid.addWidget(_rb, _row, _sec_col)
                getattr(self, radios_attr)[_v] = _rb

            box_axis_v.addWidget(self._sep())

            # 체크박스(수동 지정 + 개별 지정)는 항상 같은 한 줄에
            # 나란히, Primary/Secondary 콤보는 그 아래 별도 줄(들)에
            # 배치한다 —
            #   [☐ 수동 지정] [☐ 개별 지정]
            #   Primary▾ Secondary▾                 (개별 지정 Off)
            # 또는
            #   [☐ 수동 지정] [☐ 개별 지정]
            #   Pelvis  Primary▾ Secondary▾          (개별 지정 On,
            #   Spine   Primary▾ Secondary▾           카테고리별로
            #   ...                                   한 줄씩)
            _chk_row = QtWidgets.QWidget()
            _chk_row_layout = QtWidgets.QHBoxLayout(_chk_row)
            _chk_row_layout.setContentsMargins(0, 0, 0, 0)
            _chk_row_layout.setSpacing(16)
            box_axis_v.addWidget(_chk_row)

            _manual_chk = QtWidgets.QCheckBox(tr("수동 지정"))
            _manual_chk.setChecked(False)
            _manual_chk.setStyleSheet("color:#bbb;font-size:12px;")
            _chk_row_layout.addWidget(_manual_chk)
            setattr(self, f"{radios_attr}_manual_checkbox", _manual_chk)

            # 개별 지정 체크박스는 여기(수동 지정과 같은 줄)에 먼저
            # 만들어둔다 — 실제 카테고리 행들은 뒤에서 만들지만,
            # 체크박스 자체는 이 줄에 있어야 하기 때문.
            _individual_chk = None
            if individual_categories:
                _individual_chk = QtWidgets.QCheckBox(tr("개별 지정"))
                _individual_chk.setChecked(False)
                _individual_chk.setStyleSheet(
                    "QCheckBox{color:#bbb;font-size:12px;}"
                    "QCheckBox:disabled{color:#5a5a5a;}")
                _chk_row_layout.addWidget(_individual_chk)
                setattr(self, f"{radios_attr}_individual_checkbox", _individual_chk)
            _chk_row_layout.addStretch()

            # 리그 전체용 Primary/Secondary 콤보 — 체크박스 줄
            # 바로 아래, 별도의 한 줄.
            _manual_row = QtWidgets.QWidget()
            _manual_row_layout = QtWidgets.QHBoxLayout(_manual_row)
            _manual_row_layout.setContentsMargins(18, 0, 0, 0)
            _manual_row_layout.setSpacing(8)
            box_axis_v.addWidget(_manual_row)

            # Primary 축(X/Y/Z, 부호는 항상 +로 고정)과 Secondary 축
            # (Primary가 아닌 나머지 두 축 중 하나 + 부호, 4가지)을
            # 사용자가 직접 고른다. 3(Primary) × 4(Secondary 축+부호)
            # = 12가지.
            _pri_lbl = QtWidgets.QLabel("Primary")
            _pri_lbl.setStyleSheet("color:#999;font-size:11px;")
            _manual_row_layout.addWidget(_pri_lbl)
            _pri_combo = QtWidgets.QComboBox()
            for _ax in ("X", "Y", "Z"):
                _pri_combo.addItem(f"+{_ax}", userData=_ax)
            _manual_row_layout.addWidget(_pri_combo)

            _sec_lbl = QtWidgets.QLabel("Secondary")
            _sec_lbl.setStyleSheet("color:#999;font-size:11px;")
            _manual_row_layout.addWidget(_sec_lbl)
            _sec_combo = QtWidgets.QComboBox()
            _manual_row_layout.addWidget(_sec_combo)
            _manual_row_layout.addStretch()

            def _refresh_secondary_options(_pc=_pri_combo, _sc=_sec_combo):
                _pri_axis = _pc.currentData()
                _sc.blockSignals(True)
                _sc.clear()
                for _ax in ("X", "Y", "Z"):
                    if _ax == _pri_axis:
                        continue
                    for _sign in ("+", "-"):
                        _sc.addItem(f"{_sign}{_ax}", userData=f"{_sign}{_ax}")
                _sc.blockSignals(False)
            _refresh_secondary_options()
            _pri_combo.currentIndexChanged.connect(
                lambda _i: _refresh_secondary_options())

            _pri_radios_group = _pri_group if has_primary_section else None

            # 개별 지정 카테고리 행 — Spine(Pelvis/Spine/Neck/Head)과
            # Limb(Arm: upperArm/foreArm/hand, Leg: thigh/calf/foot/
            # toe) 전부 지원(individual_categories로 활성화). 지금은
            # 전부 체인 뿌리 하나의 축에 broadcast되고 있어서(실제로 확인한 문제), 카테고리별로 각자 따로 지정할
            # 수 있게 한다. UI만 먼저 만들고 소비처 재배선은 나중에
            #. 체크박스 자체는 위(_chk_row)에
            # 이미 만들어져 있다 — 여기선 카테고리 행들만 만든다.
            _individual_combos = {}
            if individual_categories:
                _individual_rows = []
                for _cat_item in individual_categories:
                    # 각 항목은 순수 문자열이거나 (키, 표시라벨)
                    # 튜플일 수 있다 — ball처럼 "항상 있는 건 아닌"
                    # 카테고리는 표시라벨에 "(존재 시)"를 붙이되,
                    # 내부 키(_individual_combos의 키, 나중에 소비처
                    # 배선에 쓰일 값)는 "ball"처럼 깔끔하게 유지한다.
                    if isinstance(_cat_item, tuple):
                        _cat, _cat_display = _cat_item
                    else:
                        _cat, _cat_display = _cat_item, _cat_item

                    _cat_row = QtWidgets.QWidget()
                    _cat_row_layout = QtWidgets.QHBoxLayout(_cat_row)
                    _cat_row_layout.setContentsMargins(18, 0, 0, 0)
                    _cat_row_layout.setSpacing(8)

                    _cat_lbl = QtWidgets.QLabel(_cat_display)
                    _cat_lbl.setStyleSheet("color:#999;font-size:11px;min-width:60px;")
                    _cat_row_layout.addWidget(_cat_lbl)

                    _cat_pri_lbl = QtWidgets.QLabel("Primary")
                    _cat_pri_lbl.setStyleSheet("color:#999;font-size:11px;")
                    _cat_row_layout.addWidget(_cat_pri_lbl)
                    _cat_pri_combo = QtWidgets.QComboBox()
                    for _ax in ("X", "Y", "Z"):
                        _cat_pri_combo.addItem(f"+{_ax}", userData=_ax)
                    _cat_row_layout.addWidget(_cat_pri_combo)

                    _cat_sec_lbl = QtWidgets.QLabel("Secondary")
                    _cat_sec_lbl.setStyleSheet("color:#999;font-size:11px;")
                    _cat_row_layout.addWidget(_cat_sec_lbl)
                    _cat_sec_combo = QtWidgets.QComboBox()
                    _cat_row_layout.addWidget(_cat_sec_combo)
                    _cat_row_layout.addStretch()

                    box_axis_v.addWidget(_cat_row)
                    _cat_row.setVisible(False)
                    _individual_rows.append(_cat_row)

                    def _refresh_cat_secondary(_pc=_cat_pri_combo, _sc=_cat_sec_combo):
                        _pa = _pc.currentData()
                        _sc.blockSignals(True)
                        _sc.clear()
                        for _ax in ("X", "Y", "Z"):
                            if _ax == _pa:
                                continue
                            for _sign in ("+", "-"):
                                _sc.addItem(f"{_sign}{_ax}", userData=f"{_sign}{_ax}")
                        _sc.blockSignals(False)
                    _refresh_cat_secondary()
                    _cat_pri_combo.currentIndexChanged.connect(
                        lambda _i, _f=_refresh_cat_secondary: _f())

                    _individual_combos[_cat] = {
                        "primary_combo": _cat_pri_combo,
                        "secondary_combo": _cat_sec_combo,
                    }
                setattr(self, f"{radios_attr}_individual_combos", _individual_combos)

                def _refresh_individual_visible(
                        _rows=_individual_rows, _cb=_individual_chk,
                        _whole_pc=_pri_combo, _whole_sc=_sec_combo,
                        _whole_plbl=_pri_lbl, _whole_slbl=_sec_lbl):
                    _on = _cb.isChecked()
                    for _r in _rows:
                        _r.setVisible(_on)
                    # 개별 지정이 켜지면 리그 전체용 단일 콤보(수동
                    # 지정 옆에 있던 그 한 줄)는 숨긴다 — 둘이 동시에
                    # 보이면 어느 게 적용되는지 헷갈리기 때문.
                    _whole_pc.setVisible(not _on)
                    _whole_sc.setVisible(not _on)
                    _whole_plbl.setVisible(not _on)
                    _whole_slbl.setVisible(not _on)
                _refresh_individual_visible()
                _individual_chk.toggled.connect(
                    lambda _c: _refresh_individual_visible())

            _manual_row_layout.addStretch()

            # 수동 지정(_manual_chk)이 꺼지면 Primary/Secondary 콤보
            # 뿐 아니라 개별 지정 체크박스/카테고리 행 전부 숨기고,
            # Secondary(및 Leg/Arm의 Primary) 라디오를 다시 활성화
            # 한다. 켜지면 개별 지정 체크박스가 보이고, 그 체크
            # 상태에 따라 _refresh_individual_visible이 리그 전체
            # 콤보와 개별 행 중 어느 쪽을 보여줄지 다시 정한다.
            def _refresh_manual_state(
                    _pc=_pri_combo, _sc=_sec_combo, _plbl=_pri_lbl, _slbl=_sec_lbl,
                    _cb=_manual_chk, _sec_radios=_group, _pri_radios=_pri_radios_group,
                    _ind_chk=_individual_chk, _ind_rows=_individual_rows if individual_categories else None):
                _checked = _cb.isChecked()
                for _rb in _sec_radios.buttons():
                    _rb.setEnabled(not _checked)
                if _pri_radios is not None:
                    for _rb in _pri_radios.buttons():
                        _rb.setEnabled(not _checked)
                if _ind_chk is not None:
                    _ind_chk.setEnabled(_checked)
                    if _checked:
                        _refresh_individual_visible()
                    else:
                        _pc.setVisible(False)
                        _sc.setVisible(False)
                        _plbl.setVisible(False)
                        _slbl.setVisible(False)
                        for _r in _ind_rows:
                            _r.setVisible(False)
                else:
                    _pc.setVisible(_checked)
                    _sc.setVisible(_checked)
                    _plbl.setVisible(_checked)
                    _slbl.setVisible(_checked)
            _refresh_manual_state()
            _manual_chk.toggled.connect(lambda _c: _refresh_manual_state())

            setattr(self, override_attr, {
                "primary_combo": _pri_combo, "secondary_combo": _sec_combo,
            })

        _add_axis_method_radios(
            "Spine", "_spine_axis_method_radios", "_spine_axis_override_combos",
            has_primary_section=True, primary_radios_attr="_spine_primary_method_radios",
            individual_categories=["Pelvis", "Spine", "Neck", "Head"])
        box_axis_v.addWidget(self._sep())
        _add_axis_method_radios(
            "Leg", "_leg_axis_method_radios", "_leg_axis_override_combos",
            has_primary_section=True, primary_radios_attr="_leg_primary_method_radios",
            individual_categories=[
                "thigh", "calf", "foot", ("ball", tr("ball(존재 시)")), "toe"])
        box_axis_v.addWidget(self._sep())
        _add_axis_method_radios(
            "Arm", "_arm_axis_method_radios", "_arm_axis_override_combos",
            has_primary_section=True, primary_radios_attr="_arm_primary_method_radios",
            individual_categories=[
                ("upperArm", "Arm"), "foreArm", "hand"])

        gv_axis.addWidget(box_axis)
        v.addWidget(grp_axis)

        # Limb 컨트롤러 설정 — IK Length Offset, LockKnee/Elbow Scale
        # Blend 둘 다 Leg(추후 Arm도) 컴포넌트 전용 옵션이지만, "이
        # 기능 자체를 쓸지 말지"는 리그 전체에 걸친 도구 설정이라
        # Plugin Setting에 전역(L/R 공용) 토글로 둔다.
        # - IK Length Offset 꺼짐: Leg 탭의 Upper/Lower 최솟값/최댓값
        #   필드가 숨겨지고, Length_offset_upper/lower 어트리뷰트
        #   자체가 CTRL에 생성되지 않는다(연결만 안 하는 게 아니라
        #   노출 자체를 막음).
        # - LockKnee/Elbow PV Scale 꺼짐: PV CTRL의 Lock_knee 시
        #   스케일 블렌드(×2 등) 계산 자체를 안 만든다.
        grp3 = QtWidgets.QGroupBox(tr("컨트롤 설정"))
        gv3 = QtWidgets.QVBoxLayout(grp3); gv3.setSpacing(8)
        box3 = make_box_container()
        box3_v = QtWidgets.QVBoxLayout(box3)
        box3_v.setContentsMargins(12, 10, 12, 10)

        # Limb IK CTRL 생성 — Thigh/Calf(Leg), UpperArm/LowerArm(Arm)
        # 각각 독립 토글. 실제 감지된 뼈 이름(예: calf 대신 shin을
        # 쓰는 스켈레톤이면 "Shin IK 생성")에 맞춰 라벨이 동적으로
        # 바뀌어야 해서, 계층 네이밍 방식과 동일하게 Plugin Setting
        # 탭 전환 시마다 다시 그린다(_refresh_limb_ik_ctrl_section).
        _limb_ik_placeholder = QtWidgets.QWidget()
        self._limb_ik_ctrl_box_v = QtWidgets.QVBoxLayout(_limb_ik_placeholder)
        self._limb_ik_ctrl_box_v.setContentsMargins(0, 0, 0, 0)
        self._limb_ik_ctrl_box_v.setSpacing(4)
        box3_v.addWidget(_limb_ik_placeholder)
        self._limb_ik_ctrl_outer = _limb_ik_placeholder
        self._limb_ik_ctrl_checkboxes = {}  # "thigh"/"calf"/"upperarm"/"lowerarm" -> QCheckBox

        self.chk_leg_length_offset_enabled = QtWidgets.QCheckBox(
            tr("IK Length Offset 활성화"))
        self.chk_leg_length_offset_enabled.setChecked(False)
        self.chk_leg_length_offset_enabled.setStyleSheet("color:#bbb;font-size:12px;")
        self.chk_leg_length_offset_enabled.toggled.connect(
            self._refresh_leg_length_offset_visibility)
        box3_v.addWidget(self.chk_leg_length_offset_enabled)

        # Squash 활성화 — Limb Squash 전체(Squash 어트리뷰트 생성 +
        # ①CopyBone_IK/②Twist·Sub_noTwist/③FK 노드 네트워크 전부)를
        # 이 전역 토글 하나로 켜고 끈다. IK뿐 아니라 FK 쪽에도 항상
        # 적용되는 시스템이라 "IK" 접두사 없이 "Squash"로만 표기한다.
        # 기본값은 Off — 사용자가 명시적으로 켤 때만 적용된다.
        self.chk_squash_enabled = QtWidgets.QCheckBox(tr("Squash 활성화"))
        self.chk_squash_enabled.setChecked(False)
        self.chk_squash_enabled.setStyleSheet("color:#bbb;font-size:12px;")
        box3_v.addWidget(self.chk_squash_enabled)

        # IK Volume Offset 활성화 — Squash의 하위 항목(들여쓰기로
        # 표시)이다. Volume_offset_upper/lower는 Squash 네트워크
        # 안에서만 쓰이는 값이라, Squash 자체가 꺼져 있으면 Volume
        # Offset을 켜봐야 아무 효과가 없다 — 그래서 Squash가 켜져
        # 있을 때만 Volume Offset을 켤 수 있게 한다. Squash가 꺼지면 Volume Offset 체크박스 자체가
        # 비활성(회색, 상호작용 불가)된다.
        self.chk_leg_volume_offset_enabled = QtWidgets.QCheckBox(
            tr("IK Volume Offset 활성화"))
        self.chk_leg_volume_offset_enabled.setChecked(False)
        self.chk_leg_volume_offset_enabled.setStyleSheet(
            "color:#bbb;font-size:12px;margin-left:18px;")
        self.chk_leg_volume_offset_enabled.setEnabled(
            self.chk_squash_enabled.isChecked())
        self.chk_leg_volume_offset_enabled.toggled.connect(
            self._refresh_leg_volume_offset_visibility)
        box3_v.addWidget(self.chk_leg_volume_offset_enabled)

        def _on_squash_toggled(checked, _vo_cb=self.chk_leg_volume_offset_enabled):
            _vo_cb.setEnabled(checked)
            if not checked:
                # Squash가 꺼지면 Volume Offset도 자동으로 꺼진다 —
                # 비활성(회색)만으로는 "켜져 있는 채로 숨어있는" 상태가
                # 남아서 헷갈릴 수 있다(실제로 지적된 문제).
                _vo_cb.setChecked(False)
        self.chk_squash_enabled.toggled.connect(_on_squash_toggled)

        self.chk_leg_lockknee_scaleblend_enabled = QtWidgets.QCheckBox(
            tr("LockKnee/Elbow PV Scale 활성화"))
        self.chk_leg_lockknee_scaleblend_enabled.setChecked(False)
        self.chk_leg_lockknee_scaleblend_enabled.setStyleSheet(
            "color:#bbb;font-size:12px;")
        self.chk_leg_lockknee_scaleblend_enabled.toggled.connect(
            self._refresh_leg_lockknee_scaleblend_visibility)
        box3_v.addWidget(self.chk_leg_lockknee_scaleblend_enabled)

        # PoleVector_Visibility — 기본 Off. 켜지면 foot_PV_IK_CTRL과
        # calf 사이를 잇는 가이드용 커브(스킨 2조인트)를 만들고,
        # foot_Set_CTRL에 PoleVector_Curve 토글 어트리뷰트를 추가해서
        # 그 커브의 visibility를 구동한다. 커브 색은 Leg 탭의 PV
        # 색상을 그대로 상속.
        self.chk_leg_pv_curve_enabled = QtWidgets.QCheckBox(
            tr("PoleVector Visibility 활성화"))
        self.chk_leg_pv_curve_enabled.setChecked(False)
        self.chk_leg_pv_curve_enabled.setStyleSheet("color:#bbb;font-size:12px;")
        box3_v.addWidget(self.chk_leg_pv_curve_enabled)

        gv3.addWidget(box3)
        v.addWidget(grp3)
        self._refresh_limb_ik_ctrl_section()

        # ── 컨트롤러 채널 잠금 — 빌드 완료 후 각 컨트롤러의 TRSV
        # 채널 중, 실제로 애니메이터가 안 써야 하는 채널(예: IK
        # 컨트롤러의 스케일, Pole Vector의 회전 등)을 keyable=False
        # +lock=True로 잠근다. Set_CTRL의 커스텀 어트리뷰트(IKFK,
        # Auto_Rotate 등)는 절대 잠그지 않는다 — 기본 TRSV 채널만
        # 대상.
        grp_lock = QtWidgets.QGroupBox(tr("컨트롤 채널 잠금"))
        gv_lock = QtWidgets.QVBoxLayout(grp_lock); gv_lock.setSpacing(8)
        box_lock = make_box_container()
        box_lock_v = QtWidgets.QVBoxLayout(box_lock)
        box_lock_v.setContentsMargins(12, 10, 12, 10)
        box_lock_v.setSpacing(6)

        self.chk_ctrl_lock_enabled = QtWidgets.QCheckBox(tr("컨트롤 채널 자동 잠금"))
        self.chk_ctrl_lock_enabled.setChecked(True)
        self.chk_ctrl_lock_enabled.setStyleSheet("color:#bbb;font-size:12px;")
        box_lock_v.addWidget(self.chk_ctrl_lock_enabled)

        # "컨트롤러 채널 자동 잠금"(상위)이 꺼지면, 그 아래 세부
        # 옵션(Clavicle/Finger 스케일 잠금, LowerArm_FK 회전 축
        # 설정)은 전부 의미가 없어지니, 하나의 컨테이너로 묶어서
        # setEnabled로 한 번에 회색 비활성화한다 — 상위 체크박스
        # 자신은 이 컨테이너 밖에 둬서, 꺼진 상태에서도 다시 켤 수
        # 있게 한다.
        _lock_sub_container = QtWidgets.QWidget()
        # QCheckBox/QLabel/QComboBox에 이미 고정 색상(color:#bbb 등)
        # 스타일시트를 줬으니, Qt 기본 비활성화 처리가 그 색에
        # 가려서 안 보일 수 있다 — :disabled 규칙을 명시적으로 넣어
        # 확실하게 회색으로 흐려지도록 한다.
        _lock_sub_container.setStyleSheet(
            "QCheckBox:disabled{color:#555;}"
            "QCheckBox::indicator:disabled{"
            "background:#222;border:1px solid #3a3a3a;}"
            "QCheckBox::indicator:checked:disabled{"
            "background:#2f4a3a;border-color:#3a5a48;}"
            "QLabel:disabled{color:#555;}"
            "QComboBox:disabled{color:#555;background:#2a2a2a;}"
        )
        _lock_sub_v = QtWidgets.QVBoxLayout(_lock_sub_container)
        _lock_sub_v.setContentsMargins(0, 0, 0, 0)
        _lock_sub_v.setSpacing(6)
        box_lock_v.addSpacing(10)
        box_lock_v.addWidget(_lock_sub_container)

        # 지정한 배치 순서: LowerArm_FK/Calf_FK 회전 축
        # 설정 → 여백 → Pelvis/SpineFK/Neck/Head 스케일 잠금 →
        # Clavicle/Finger/ForeFoot 스케일 잠금.

        # LowerArm_FK CTRL의 "보조축만 회전 자유, 나머지 잠금" 판정은
        # 방식1(월드업) 기반 자동 감지를 쓰는데, 이게 제대로 인식
        # 못 할 수 있어서 L/R 각각 수동 오버라이드
        # 를 둔다. 콤보 항목은 "어느 축을 열어두는지(Unlock)/나머지
        # 는 잠그는지(Lock)"를 명시적으로 표기한다(그냥 "X"/"Y"/"Z"만으로는 무슨 뜻인지 불명확했음). 라벨의
        # "LowerArm_FK"는 스켈레톤 분석 전 기본값 — 분석 완료 후
        # Plugin Setting 탭을 다시 방문하면 _refresh_limb_ik_ctrl_
        # section이 실제 관절 이름으로 텍스트를 갱신한다(하드코딩 대신 기존 갱신 인프라 재사용).
        self._arm_lowerfk_secondary_override_combos = {}
        self._arm_lowerfk_override_labels = {}
        for _side_lbl, _side_key in (("L", "L"), ("R", "R")):
            _row = QtWidgets.QWidget()
            _row_l = QtWidgets.QHBoxLayout(_row)
            _row_l.setContentsMargins(0, 0, 0, 0)
            _row_l.setSpacing(8)
            _lbl = QtWidgets.QLabel(tr("LowerArm_FK({p0}) 회전 축 설정", p0=_side_lbl))
            _lbl.setStyleSheet(
                "QLabel{color:#999;font-size:11px;}"
                "QLabel:disabled{color:#555;}")
            _lbl_w(_lbl, 200)
            _row_l.addWidget(_lbl)
            _combo = QtWidgets.QComboBox()
            _combo.addItem(tr("자동"), userData="auto")
            _combo.setToolTip(tr("자동: 팔꿈치가 굽는 축만 엽니다(preferredAngle → 굽힘 평면 "
                              "순서로 판정, Mixamo·Tripo·Custom 공통)"))
            _combo.addItem("Unlock: Rx (Lock: Ry,Rz)", userData="X")
            _combo.addItem("Unlock: Ry (Lock: Rx,Rz)", userData="Y")
            _combo.addItem("Unlock: Rz (Lock: Rx,Ry)", userData="Z")
            _row_l.addWidget(_combo)
            _row_l.addStretch()
            _lock_sub_v.addWidget(_row)
            self._arm_lowerfk_secondary_override_combos[_side_key] = _combo
            self._arm_lowerfk_override_labels[_side_key] = _lbl

        # Calf_FK CTRL — LowerArm_FK와 완전히 동일한 원칙.
        self._leg_calffk_secondary_override_combos = {}
        self._leg_calffk_override_labels = {}
        for _side_lbl, _side_key in (("L", "L"), ("R", "R")):
            _row2 = QtWidgets.QWidget()
            _row2_l = QtWidgets.QHBoxLayout(_row2)
            _row2_l.setContentsMargins(0, 0, 0, 0)
            _row2_l.setSpacing(8)
            _lbl2 = QtWidgets.QLabel(tr("Calf_FK({p0}) 회전 축 설정", p0=_side_lbl))
            _lbl2.setStyleSheet(
                "QLabel{color:#999;font-size:11px;}"
                "QLabel:disabled{color:#555;}")
            _lbl_w(_lbl2, 200)
            _row2_l.addWidget(_lbl2)
            _combo2 = QtWidgets.QComboBox()
            _combo2.addItem(tr("자동"), userData="auto")
            _combo2.setToolTip(tr("자동: 무릎이 굽는 축만 엽니다(preferredAngle → 굽힘 평면 "
                               "순서로 판정, Mixamo·Tripo·Custom 공통)"))
            _combo2.addItem("Unlock: Rx (Lock: Ry,Rz)", userData="X")
            _combo2.addItem("Unlock: Ry (Lock: Rx,Rz)", userData="Y")
            _combo2.addItem("Unlock: Rz (Lock: Rx,Ry)", userData="Z")
            _row2_l.addWidget(_combo2)
            _row2_l.addStretch()
            _lock_sub_v.addWidget(_row2)
            self._leg_calffk_secondary_override_combos[_side_key] = _combo2
            self._leg_calffk_override_labels[_side_key] = _lbl2

        _lock_sub_v.addSpacing(10)

        # Spine 계열 — Pelvis/Spine FK/Neck/Head 각각 스케일 잠금을
        # 독립 토글로 관리한다(기본값 On). v
        # 잠금·spine_Set_CTRL TRSV·spine IK CTRL 스케일 잠금은 항상
        # 적용(기본)이라 토글이 따로 없다.
        self.chk_pelvis_scale_lock = QtWidgets.QCheckBox(tr("Pelvis 스케일 잠금"))
        self.chk_pelvis_scale_lock.setChecked(True)
        self.chk_pelvis_scale_lock.setStyleSheet(
            "QCheckBox{color:#bbb;font-size:12px;}"
            "QCheckBox:disabled{color:#555;}"
            "QCheckBox::indicator:disabled{"
            "background:#222;border:1px solid #3a3a3a;}"
            "QCheckBox::indicator:checked:disabled{"
            "background:#2f4a3a;border-color:#3a5a48;}")
        _lock_sub_v.addWidget(self.chk_pelvis_scale_lock)

        self.chk_spinefk_scale_lock = QtWidgets.QCheckBox(tr("SpineFK 스케일 잠금"))
        self.chk_spinefk_scale_lock.setChecked(True)
        self.chk_spinefk_scale_lock.setStyleSheet(
            "QCheckBox{color:#bbb;font-size:12px;}"
            "QCheckBox:disabled{color:#555;}"
            "QCheckBox::indicator:disabled{"
            "background:#222;border:1px solid #3a3a3a;}"
            "QCheckBox::indicator:checked:disabled{"
            "background:#2f4a3a;border-color:#3a5a48;}")
        _lock_sub_v.addWidget(self.chk_spinefk_scale_lock)

        self.chk_neck_scale_lock = QtWidgets.QCheckBox(tr("Neck 스케일 잠금"))
        self.chk_neck_scale_lock.setChecked(True)
        self.chk_neck_scale_lock.setStyleSheet(
            "QCheckBox{color:#bbb;font-size:12px;}"
            "QCheckBox:disabled{color:#555;}"
            "QCheckBox::indicator:disabled{"
            "background:#222;border:1px solid #3a3a3a;}"
            "QCheckBox::indicator:checked:disabled{"
            "background:#2f4a3a;border-color:#3a5a48;}")
        _lock_sub_v.addWidget(self.chk_neck_scale_lock)

        self.chk_head_scale_lock = QtWidgets.QCheckBox(tr("Head 스케일 잠금"))
        self.chk_head_scale_lock.setChecked(True)
        self.chk_head_scale_lock.setStyleSheet(
            "QCheckBox{color:#bbb;font-size:12px;}"
            "QCheckBox:disabled{color:#555;}"
            "QCheckBox::indicator:disabled{"
            "background:#222;border:1px solid #3a3a3a;}"
            "QCheckBox::indicator:checked:disabled{"
            "background:#2f4a3a;border-color:#3a5a48;}")
        _lock_sub_v.addWidget(self.chk_head_scale_lock)

        self.chk_clav_scale_lock = QtWidgets.QCheckBox(tr("Clavicle 스케일 잠금"))
        self.chk_clav_scale_lock.setChecked(True)
        self.chk_clav_scale_lock.setStyleSheet(
            "QCheckBox{color:#bbb;font-size:12px;}"
            "QCheckBox:disabled{color:#555;}"
            "QCheckBox::indicator:disabled{"
            "background:#222;border:1px solid #3a3a3a;}"
            "QCheckBox::indicator:checked:disabled{"
            "background:#2f4a3a;border-color:#3a5a48;}")
        _lock_sub_v.addWidget(self.chk_clav_scale_lock)

        self.chk_finger_scale_lock = QtWidgets.QCheckBox(tr("Finger 스케일 잠금"))
        self.chk_finger_scale_lock.setChecked(True)
        self.chk_finger_scale_lock.setStyleSheet(
            "QCheckBox{color:#bbb;font-size:12px;}"
            "QCheckBox:disabled{color:#555;}"
            "QCheckBox::indicator:disabled{"
            "background:#222;border:1px solid #3a3a3a;}"
            "QCheckBox::indicator:checked:disabled{"
            "background:#2f4a3a;border-color:#3a5a48;}")
        _lock_sub_v.addWidget(self.chk_finger_scale_lock)

        # ForeFoot 스케일 잠금 — toe/ball/개별 발가락(toe_index,
        # toe_middle 등) CTRL 전부를 하나로 묶어 관리한다(Clavicle/Finger와 동일한 원칙, 기본값 On).
        self.chk_forefoot_scale_lock = QtWidgets.QCheckBox(tr("ForeFoot 스케일 잠금"))
        self.chk_forefoot_scale_lock.setChecked(True)
        self.chk_forefoot_scale_lock.setStyleSheet(
            "QCheckBox{color:#bbb;font-size:12px;}"
            "QCheckBox:disabled{color:#555;}"
            "QCheckBox::indicator:disabled{"
            "background:#222;border:1px solid #3a3a3a;}"
            "QCheckBox::indicator:checked:disabled{"
            "background:#2f4a3a;border-color:#3a5a48;}")
        _lock_sub_v.addWidget(self.chk_forefoot_scale_lock)

        _lock_sub_container.setEnabled(self.chk_ctrl_lock_enabled.isChecked())
        self.chk_ctrl_lock_enabled.stateChanged.connect(
            lambda state: _lock_sub_container.setEnabled(bool(state)))

        gv_lock.addWidget(box_lock)
        v.addWidget(grp_lock)


        # 계층 네이밍 방식 — Master-root(Master 아래 root를 두는 방식) vs
        # root-COG/root-pelvis(현재 방식). Skeleton Analyzer의
        # 컴포넌트 분석 결과(COG 구조/Pelvis 구조)에 따라 선택지
        # 자체가 갈리기 때문에(둘 다 병행 노출 불가 — 구조가 달라서
        # 애초에 접근 불가한 조합이라), 고정된 UI가 아니라 매번
        # 다시 그리는 방식(_refresh_hierarchy_naming_section)으로
        # 구현한다. 여기서는 빈 그룹박스만 만들어두고, 내용은 그
        # 함수가 채운다.
        self._hierarchy_naming_grp = QtWidgets.QGroupBox(tr("계층 네이밍 방식"))
        self._hierarchy_naming_grp_v = QtWidgets.QVBoxLayout(self._hierarchy_naming_grp)
        self._hierarchy_naming_grp_v.setSpacing(8)
        self._hierarchy_naming_container = None  # 매번 새로 만들어 교체됨
        self._hierarchy_naming_radios = {}  # {"root_cog": radio, ...}
        # 사용자가 명시적으로 고른 선택값. None이면 "아직 고른 적
        # 없음 → 감지된 구조를 기본값으로 자동 선택"을 의미한다.
        self._hierarchy_naming_choice = None
        v.addWidget(self._hierarchy_naming_grp)
        self._refresh_hierarchy_naming_section()

        # 리그 점검(Plugin Setting에, 버튼만. 시연 시간은 rig_checker 기본값)
        grp_rc = QtWidgets.QGroupBox(tr("리그 점검"))
        gv_rc = QtWidgets.QVBoxLayout(grp_rc)
        gv_rc.setSpacing(8)
        box_rc = make_box_container()
        box_rc_v = QtWidgets.QVBoxLayout(box_rc)
        box_rc_v.setContentsMargins(12, 10, 12, 10)
        box_rc_v.setSpacing(8)
        self._btn_rig_check = QtWidgets.QPushButton(tr("🔍  리그 점검"))
        self._btn_rig_check.setFixedHeight(30)
        self._btn_rig_check.setToolTip(
            tr("바인드 구동·바인드 자세·손가락·팔다리·컨트롤 기본값·스킨 영향·사이클, "
            "글로벌 스케일·IKFK 전환, 그리고 뼈 기준으로 찾은 컨트롤을 부위별로 움직여 "
            "보여줍니다. 끝나면 모든 값을 원래대로 되돌리며, 결과는 로그에 표시됩니다(Esc로 취소)"))
        self._btn_rig_check.clicked.connect(self._on_rig_check)
        box_rc_v.addWidget(self._btn_rig_check)

        gv_rc.addWidget(box_rc)
        v.addWidget(grp_rc)


        v.addStretch()
        scroll.setWidget(inner)
        outer_v.addWidget(scroll)
        return w

    def _refresh_leg_length_offset_visibility(self, checked: bool) -> None:
        """Plugin Setting의 IK Length Offset 전역 토글이 바뀔 때마다
        호출 — Leg/Arm 탭(L/R 양쪽) 둘 다의 min/max 행 visible을
        갱신한다. 아직 안 그려진 탭이 있으면(각 rows가 비어있으면)
        그냥 아무 일도 안 한다 — 다음에 해당 탭이 그려질 때 지금 이
        토글 상태를 스스로 읽어간다."""
        for _row in getattr(self, "_leg_length_offset_rows", []):
            _row.setVisible(checked)
        for _row in getattr(self, "_arm_length_offset_rows", []):
            _row.setVisible(checked)

    def _refresh_leg_volume_offset_visibility(self, checked: bool) -> None:
        """Plugin Setting의 IK Volume Offset 전역 토글이 바뀔 때마다
        호출 — Length Offset과 동일한 패턴. Limb Squash 설계용
        사전 준비 단계라, 지금은 _leg_volume_offset_rows/_arm_
        volume_offset_rows가 아직 비어있다 — 구체적인 입력 필드는
        알고리즘 스크립트를 제공하면 그때 CTRL Build
        탭에 추가하고 이 리스트에 채운다."""
        for _row in getattr(self, "_leg_volume_offset_rows", []):
            _row.setVisible(checked)
        for _row in getattr(self, "_arm_volume_offset_rows", []):
            _row.setVisible(checked)

    def _refresh_leg_lockknee_scaleblend_visibility(self, checked: bool) -> None:
        """Plugin Setting의 LockKnee/Elbow PV Scale 전역 토글이
        바뀔 때마다 호출 — Leg/Arm 탭(L/R 양쪽) 둘 다의 배율 입력
        행 visible을 갱신한다."""
        for _row in getattr(self, "_leg_lockknee_scaleblend_rows", []):
            _row.setVisible(checked)
        for _row in getattr(self, "_arm_lockelbow_scaleblend_rows", []):
            _row.setVisible(checked)

    def _refresh_arm_upperik_orient_visibility(self, checked: bool) -> None:
        """Plugin Setting의 "UpperArm IK CTRL 생성" 체크박스가 바뀔
        때마다 호출 — Arm 탭(L/R 양쪽)의 UpperArm IK 정렬 드롭다운
        행 visible을 갱신한다. 체크 꺼짐 = 정렬을 고를 대상 CTRL
        자체가 안 생기니 드롭다운도 숨긴다."""
        for _row in getattr(self, "_arm_upperik_orient_rows", []):
            _row.setVisible(checked)

    def _refresh_arm_lowerik_orient_visibility(self, checked: bool) -> None:
        """Plugin Setting의 "LowerArm(ForeArm) IK CTRL 생성" 체크박스가
        바뀔 때마다 호출 — Arm 탭(L/R 양쪽)의 LowerArm IK 정렬
        드롭다운 행 visible을 갱신한다."""
        for _row in getattr(self, "_arm_lowerik_orient_rows", []):
            _row.setVisible(checked)

    @staticmethod
    def _addbone_is_ik_capable(comp, all_extra_comps) -> bool:
        """이 Addbone(extra) 컴포넌트가 IK를 지원할 수 있는 구조인지
        판정한다. 두 조건을 모두 만족해야 한다:
        1) 2본 이상(단일 뼈는 IK 대상 자체가 아님 — 회전을 풀
           대상이 없음).
        2) 체인의 마지막 뼈 아래에, 다른 Addbone 컴포넌트로 이어지는
           분기가 없어야 한다(트리의 분기점이면 IK 불가 — 예:
           tail_tree_01~02는 IK 불가, tail_tree_1_03~05/
           tail_tree_2_03~05는 각자 리프로 끝나서 IK 가능).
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

    def _addbone_group_base_name(self, comp_name: str) -> str:
        """Addbone 그룹 이름 — ctrl_builder.addbone_group_key(빌더와 같은 규칙,
        한 곳)를 쓴다. "그룹 묶기"로 켠 첫 단어(_addbone_merge_active)는 그
        단어로 묶인다(skirt_back/front/side → skirt)."""
        return addbone_group_key(comp_name, getattr(self, "_addbone_merge_active", ()))

    # ── 애드본 세부 키 ─────────────────────────────────
    # 세부 키 = 체인 이름에서 번호·좌우를 뗀 것(addbone_sub_key). 그룹 카드에서
    # 세부 키마다 IK 생성·솔버를 정하고(좌우가 같이), 회전 속성·구분자·IKFK도 이
    # 단위로 빌드된다. 속성 세분화를 끈 그룹은 그룹 키 하나가 세부 키. 이름이 번호
    # 뿐이면(chisa Hair_001~) 머리 기준 위치로 front·back·side를 자동으로 나누고
    # 멤버 카드의 세부 그룹 드롭다운으로 고칠 수 있다.
    _HAIR_PRESETS = ("hair_bang", "hair_ponytail", "hair_twintail", "hair_short")

    def _addbone_subdivide_default(self, gk: str, comps) -> bool:
        return _addbone_preset_for_group(
            gk, [c.name for c in comps]) in self._HAIR_PRESETS

    @staticmethod
    def _find_head_joint():
        _js = cmds.ls(type="joint") or []
        _cands = [j for j in _js if j.split("|")[-1].lower() == "head"]
        if not _cands:
            _cands = sorted((j for j in _js if j.split("|")[-1].lower().startswith("head")
                             and "end" not in j.lower() and "top" not in j.lower()),
                            key=len)
        return _cands[0] if _cands else None

    def _compute_addbone_subkeys(self, by_group: dict) -> None:
        """멤버 키 → 세부 키, 세부 키 → 멤버 키들. 이름이 번호뿐이면 머리 기준 위치로
        front·back·side를 자동으로 주고, 사용자 세부 그룹·삭제한 기본 분류·멤버별
        배정(override)을 반영한다. 배정할 곳이 없으면 그룹
        이름 그대로의 '미배정' 세부 키로 모인다."""
        for _a in ("_addbone_subdivide_state", "_addbone_subkey_override",
                   "_addbone_subkey_ik_state", "_addbone_custom_subgroups",
                   "_addbone_hidden_auto"):
            if not hasattr(self, _a):
                setattr(self, _a, {})
        self._addbone_subkey_of = {}
        self._addbone_subkey_members = {}
        self._addbone_spatial_auto = {}
        self._addbone_spatial_groups = {}      # gk → (base, 쓸 수 있는 분류들)
        self._addbone_member_comp = {}
        _head = None
        for gk, comps in by_group.items():
            mk = lambda c: f"extra_{c.name}_{c.side}"
            for c in comps:
                self._addbone_member_comp[mk(c)] = c
            if len(comps) == 1:
                # 단독 — 체인 자체가 세부 키, 독립 그룹이면 그룹 이름(세분화 없음)
                sk_of = {mk(comps[0]): (gk if gk in getattr(self, "_addbone_independent", set())
                                        else comps[0].name)}
            else:
                on = self._addbone_subdivide_state.get(
                    gk, self._addbone_subdivide_default(gk, comps))
                names = {mk(c): addbone_sub_key(c.name) for c in comps}
                if not on:
                    sk_of = {k: gk for k in names}
                elif len(set(names.values())) > 1:
                    sk_of = names
                else:
                    if _head is None:
                        _head = self._find_head_joint() or ""
                    _base = next(iter(names.values()))
                    _hidden = set(self._addbone_hidden_auto.get(gk, ()))
                    _labels = [l for l in ("front", "back", "side") if l not in _hidden] \
                        + list(self._addbone_custom_subgroups.get(gk, []))
                    self._addbone_spatial_groups[gk] = (_base, _labels)
                    sk_of = {}
                    for c in comps:
                        k = mk(c)
                        auto = "back"
                        if _head and cmds.objExists(c.joints[0]):
                            auto = addbone_spatial_class(
                                cmds.xform(c.joints[0], q=True, ws=True, t=True),
                                cmds.xform(_head, q=True, ws=True, t=True))
                        self._addbone_spatial_auto[k] = auto
                        ov = self._addbone_subkey_override.get(k, "auto")
                        lab = ov if (ov != "auto" and ov in _labels) else \
                            (auto if auto in _labels else None)
                        sk_of[k] = f"{_base}_{lab}" if lab else _base
            for k, sk in sk_of.items():
                self._addbone_subkey_of[k] = sk
                self._addbone_subkey_members.setdefault(sk, []).append(k)

    def _build_addbone_subkey_rows(self, parent_group, gk: str, comps, all_extra,
                                   single: bool) -> list:
        """그룹 카드에 [속성 세분화] + 세부 키 줄(라벨 | IK | 솔버)을 만든다.
        만든 위젯 목록을 돌려준다(Set_CTRL 생성 끔일 때 회색 처리용)."""
        widgets = []
        if not hasattr(self, "_addbone_subkey_widgets"):
            self._addbone_subkey_widgets = {}
        mk = lambda c: f"extra_{c.name}_{c.side}"
        if not single:
            _names = {addbone_sub_key(c.name) for c in comps}
            _can_split = len(_names) > 1 or any(mk(c) in self._addbone_spatial_auto for c in comps) \
                or len(comps) > 1
            if _can_split:
                _sd = QtWidgets.QCheckBox()
                _sd.setChecked(self._addbone_subdivide_state.get(
                    gk, self._addbone_subdivide_default(gk, comps)))
                _sd.setToolTip(tr("켜면 그룹 안을 세부 키(이름에서 번호·좌우를 뗀 것, 번호뿐이면 "
                               "앞·뒤·옆)로 나눠 속성·IK를 따로 둡니다"))
                parent_group.add_child(self._option_row(tr("세부 그룹"), _sd))
                _sd.toggled.connect(lambda on, _g=gk: self._on_addbone_subdivide_toggled(_g, on))
                widgets.append(_sd)
        sks = []
        _spatial = self._addbone_spatial_groups.get(gk) if not single else None
        if _spatial:
            # 번호뿐인 그룹 — 분류마다 한 줄(비어 있어도 배정할 수 있게) + 미배정
            _base, _labels = _spatial
            sks = [f"{_base}_{l}" for l in _labels]
            if self._addbone_subkey_members.get(_base):
                sks.append(_base)
            _add_btn = QtWidgets.QPushButton(tr("+ 세부 그룹"))
            _add_btn.setFixedHeight(22)
            _add_btn.setToolTip(tr("세부 그룹을 추가합니다. 이름은 영문·숫자·_ 로 입력해 주십시오"))
            _add_btn.clicked.connect(lambda _=False, _g=gk: self._on_addbone_subgroup_add(_g))
            parent_group.add_child(_add_btn)
            widgets.append(_add_btn)
        else:
            for c in comps:
                sk = self._addbone_subkey_of.get(mk(c))
                if sk and sk not in sks:
                    sks.append(sk)
        for sk in sks:
            members = self._addbone_subkey_members.get(sk, [])
            capable = [c for c in comps if mk(c) in members
                       and self._addbone_is_ik_capable(c, all_extra)]
            st = self._addbone_subkey_ik_state.get(sk, (False, "spline"))
            row = QtWidgets.QWidget()
            h = QtWidgets.QHBoxLayout(row)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(8)
            lbl = QtWidgets.QLabel()
            lbl.setStyleSheet("color:#bbb;font-size:11px;")
            _lbl_w(lbl, 120)        # Set_CTRL 생성·세부 그룹 줄과 같은 칸(토글 정렬)
            # "이름 IK" → 토글(Set_CTRL 생성 ☐과 같은 형식)
            _lbl_txt = f"{sk} IK"
            lbl.setText(lbl.fontMetrics().elidedText(_lbl_txt, QtCore.Qt.ElideRight, 118))
            n_side = len(members)
            lbl.setToolTip(tr("체인 {p0}개: ", p0=n_side) + ", ".join(m[6:] for m in members))
            h.addWidget(lbl)
            cb = QtWidgets.QCheckBox()
            cb.setChecked(bool(st[0]) and bool(capable))
            h.addWidget(cb)
            combo = QtWidgets.QComboBox()
            combo.addItem("Spline IK", userData="spline")
            combo.addItem(tr("SC 솔버"), userData="sc")
            combo.setCurrentIndex(max(0, combo.findData(st[1])))
            combo.setVisible(cb.isChecked())
            h.addWidget(combo)
            h.addStretch()
            # 처음부터 드롭다운 높이로 — IK를 켜서 솔버가 나타나도 줄이 흔들리지 않게
            row.setFixedHeight(max(combo.sizeHint().height(), 22))
            if _spatial:
                _lab = sk[len(_spatial[0]) + 1:] if sk != _spatial[0] else None
                _bs = []
                for _t, _tip, _fn in (
                        (tr("세부 그룹 선택"), tr("이 세부 그룹 체인의 뼈를 뷰포트에서 선택"),
                         lambda _=False, _s=sk: self._on_addbone_subgroup_select(_s)),
                        (tr("세부 그룹에 추가"), tr("뷰포트에서 선택한 뼈가 속한 체인을 이 세부 그룹으로"),
                         lambda _=False, _g=gk, _l=_lab: self._on_addbone_subgroup_assign(_g, _l))):
                    _b = QtWidgets.QPushButton(_t)
                    _b.setFixedHeight(22)
                    _b.setToolTip(_tip)
                    _b.clicked.connect(_fn)
                    if _t == tr("세부 그룹에 추가") and _lab is None:
                        _b.setEnabled(False)
                    h.addWidget(_b)
                    _bs.append(_b)
                if _lab is not None:
                    _rn = QtWidgets.QPushButton(tr("이름 수정"))
                    _rn.setFixedHeight(22)
                    _rn.setToolTip(tr("세부 그룹 이름 바꾸기(기본 front·back·side 포함)"))
                    _rn.clicked.connect(
                        lambda _=False, _g=gk, _l=_lab: self._on_addbone_subgroup_rename(_g, _l))
                    h.addWidget(_rn)
                    _bs.append(_rn)
                    _dl = QtWidgets.QPushButton(tr("삭제"))
                    _dl.setFixedHeight(22)
                    _dl.setToolTip(tr("삭제 — 이 체인들은 자동 분류(그것도 없으면 미배정)로 돌아갑니다"))
                    _dl.clicked.connect(
                        lambda _=False, _g=gk, _l=_lab: self._on_addbone_subgroup_delete(_g, _l))
                    h.addWidget(_dl)
                    _bs.append(_dl)
                else:
                    lbl.setText(lbl.fontMetrics().elidedText(
                        tr("{p0} (미배정) IK", p0=sk), QtCore.Qt.ElideRight, 118))
                widgets += _bs
            if not capable:
                cb.setEnabled(False)
                cb.setProperty("ikIncapable", True)
                cb.setToolTip(tr("IK를 만들 수 있는 체인이 없습니다(뼈 1개 또는 분기)"))
            cb.toggled.connect(lambda on, _sk=sk, _c=combo: self._on_addbone_subkey_ik(_sk, _c))
            combo.currentIndexChanged.connect(
                lambda _i, _sk=sk, _c=combo: self._on_addbone_subkey_ik(_sk, _c))
            parent_group.add_child(row)
            self._addbone_subkey_widgets[sk] = (cb, combo)
            widgets += [cb, combo]
        return widgets

    _SUBGROUP_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")

    def _ask_subgroup_name(self, title: str, current: str = ""):
        name, ok = QtWidgets.QInputDialog.getText(self, title, tr("이름(영문·숫자·_):"), text=current)
        name = (name or "").strip()
        if not ok or not name:
            return None
        if not self._SUBGROUP_NAME_RE.match(name):
            self._log(tr("세부 그룹 이름 '{p0}'은 쓸 수 없습니다(영문으로 시작, 영문·숫자·_만)", p0=name),
                      level="경고")
            return None
        return name

    def _on_addbone_subgroup_add(self, gk: str) -> None:
        name = self._ask_subgroup_name(tr("세부 그룹 추가"))
        if not name:
            return
        _cus = self._addbone_custom_subgroups.setdefault(gk, [])
        _hid = self._addbone_hidden_auto.setdefault(gk, [])
        if name in ("front", "back", "side"):
            if name in _hid:
                _hid.remove(name)                 # 지웠던 기본 분류를 되살림
        elif name not in _cus:
            _cus.append(name)
        self._rerender_ctrl_sections_keep_shapes(tr("세부 그룹을 추가하는 중..."))

    def _on_addbone_subgroup_rename(self, gk: str, label: str) -> None:
        """세부 그룹 이름 바꾸기. 기본 분류(front·back·side)를 바꾸면 그 분류는
        숨기고 새 이름의 세부 그룹을 만들어, 그 분류에 있던 체인(자동 분류
        포함)을 그대로 옮긴다."""
        name = self._ask_subgroup_name(tr("세부 그룹 이름 바꾸기"), label)
        if not name or name == label:
            return
        _base, _labels = self._addbone_spatial_groups.get(gk, (gk, []))
        if name in _labels:
            self._log(tr("세부 그룹 '{p0}'이 이미 있습니다", p0=name), level="경고")
            return
        _cus = self._addbone_custom_subgroups.setdefault(gk, [])
        _old_sk, _new_sk = f"{_base}_{label}", f"{_base}_{name}"
        if label in ("front", "back", "side"):
            _hid = self._addbone_hidden_auto.setdefault(gk, [])
            if label not in _hid:
                _hid.append(label)
            if name in ("front", "back", "side"):
                if name in _hid:
                    _hid.remove(name)
            else:
                _cus.append(name)
            for k in self._addbone_subkey_members.get(_old_sk, []):
                self._addbone_subkey_override[k] = name
        else:
            _cus[_cus.index(label)] = name
            for k, v in list(self._addbone_subkey_override.items()):
                if v == label and self._addbone_comp_group_key.get(k, gk) == gk:
                    self._addbone_subkey_override[k] = name
        if _old_sk in self._addbone_subkey_ik_state:
            self._addbone_subkey_ik_state[_new_sk] = self._addbone_subkey_ik_state.pop(_old_sk)
        self._rerender_ctrl_sections_keep_shapes(tr("세부 그룹 이름을 바꾸는 중..."))

    def _on_addbone_subgroup_delete(self, gk: str, label: str) -> None:
        if label in ("front", "back", "side"):
            _hid = self._addbone_hidden_auto.setdefault(gk, [])
            if label not in _hid:
                _hid.append(label)
        else:
            _cus = self._addbone_custom_subgroups.get(gk, [])
            if label in _cus:
                _cus.remove(label)
        for k, v in list(self._addbone_subkey_override.items()):
            if v == label and self._addbone_comp_group_key.get(k, gk) == gk:
                self._addbone_subkey_override.pop(k, None)
        self._rerender_ctrl_sections_keep_shapes(tr("세부 그룹을 삭제하는 중..."))

    def _on_addbone_subgroup_select(self, sk: str) -> None:
        joints = []
        for k in self._addbone_subkey_members.get(sk, []):
            c = self._addbone_member_comp.get(k)
            if c is not None:
                joints += [j for j in c.joints if cmds.objExists(j)]
        if joints:
            cmds.select(joints, replace=True)
        else:
            cmds.select(clear=True)
        self._log(tr("세부 그룹 {p0}: 체인 {p1}개, 뼈 {p2}개 선택", p0=sk, p1=len(self._addbone_subkey_members.get(sk, [])), p2=len(joints)))

    def _on_addbone_subgroup_assign(self, gk: str, label) -> None:
        if not label:
            return
        sel = {j.split("|")[-1] for j in (cmds.ls(selection=True, type="joint", long=True) or [])}
        if not sel:
            self._log(tr("세부 그룹 배정: 뷰포트에서 뼈를 먼저 선택해 주십시오"), level="경고")
            return
        n = 0
        for k, c in self._addbone_member_comp.items():
            if self._addbone_comp_group_key.get(k) != gk:
                continue
            if any(j.split("|")[-1] in sel for j in c.joints):
                self._addbone_subkey_override[k] = label
                n += 1
        self._log(tr("세부 그룹 배정: 체인 {p0}개 → {p1}", p0=n, p1=label))
        if n:
            self._rerender_ctrl_sections_keep_shapes(tr("세부 그룹에 추가하는 중..."))

    def _option_row(self, label: str, widget) -> QtWidgets.QWidget:
        row = QtWidgets.QWidget()
        h = QtWidgets.QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        lbl = QtWidgets.QLabel(label)
        lbl.setStyleSheet("color:#999;font-size:11px;")
        _lbl_w(lbl, 120)
        h.addWidget(lbl)
        h.addWidget(widget)
        h.addStretch()
        return row

    def _on_addbone_subkey_ik(self, sk: str, combo) -> None:
        cb, _ = self._addbone_subkey_widgets.get(sk, (None, None))
        if cb is None:
            return
        combo.setVisible(cb.isChecked())
        self._addbone_subkey_ik_state[sk] = (cb.isChecked(), combo.currentData() or "spline")
        self._apply_addbone_subkey(sk)

    def _apply_addbone_subkey(self, sk: str) -> None:
        """세부 키 상태를 그 멤버들의 (숨겨진) IK 생성·솔버 위젯에 반영."""
        on, solver = self._addbone_subkey_ik_state.get(sk, (False, "spline"))
        for k in self._addbone_subkey_members.get(sk, []):
            _cb = getattr(self, "_addbone_ik_checkboxes", {}).get(k)
            if _cb is not None:
                _cb.setChecked(bool(on))
            _co = getattr(self, "_addbone_ik_solver_combos", {}).get(k)
            if _co is not None:
                _co.setCurrentIndex(max(0, _co.findData(solver)))

    def _apply_addbone_subkeys_of(self, comps) -> None:
        done = set()
        for c in comps:
            sk = self._addbone_subkey_of.get(f"extra_{c.name}_{c.side}")
            if sk and sk not in done:
                done.add(sk)
                self._apply_addbone_subkey(sk)

    # ── 다시 그리기: 로딩 창 + 셰이프·펼침 상태 유지 ──────
    def _show_busy(self, msg: str, cursor: bool = True):
        """작은 진행 창 + 대기 커서. 버튼을 눌렀는데 반응이 없어 보이지 않게."""
        dlg = QtWidgets.QProgressDialog(msg, "", 0, 0, self)  # 버튼 글자 None은 PySide6에서 TypeError — 버튼은 아래서 제거
        dlg.setWindowTitle(tr("처리 중"))
        dlg.setWindowModality(QtCore.Qt.ApplicationModal)
        dlg.setMinimumDuration(0)
        dlg.setCancelButton(None)
        dlg.setAutoClose(False)
        dlg.show()
        if cursor:
            QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
        QtWidgets.QApplication.processEvents()
        return dlg

    @staticmethod
    def _hide_busy(dlg, cursor: bool = True) -> None:
        try:
            dlg.close()
        except Exception:  # noqa: BLE001
            pass
        if cursor:
            QtWidgets.QApplication.restoreOverrideCursor()

    _COUNT_SUFFIX_RE = re.compile(r"\s*\([^()]*\)\s*$")

    def _section_path(self, w) -> tuple:
        """섹션의 제목 경로(개수 표시 '(32개)' 등은 빼고) — 다시 그린 뒤 같은 섹션 찾기용."""
        path = []
        cur = w
        while cur is not None:
            if hasattr(cur, "title_lbl") and hasattr(cur, "set_expanded"):
                path.append(self._COUNT_SUFFIX_RE.sub("", cur.title_lbl.text()).strip())
            cur = cur.parentWidget()
        return tuple(reversed(path))

    def _snapshot_expanded(self) -> dict:
        snap = {}
        for w in self.findChildren(QtWidgets.QWidget):
            if hasattr(w, "_expanded") and hasattr(w, "set_expanded") and hasattr(w, "title_lbl"):
                snap[self._section_path(w)] = bool(w._expanded)
        return snap

    def _restore_expanded(self, snap: dict) -> None:
        if not snap:
            return
        for w in self.findChildren(QtWidgets.QWidget):
            if hasattr(w, "_expanded") and hasattr(w, "set_expanded") and hasattr(w, "title_lbl"):
                key = self._section_path(w)
                if key in snap and bool(w._expanded) != snap[key]:
                    w.set_expanded(snap[key])

    def _rerender_ctrl_sections_keep_shapes(self, msg: str = tr("UI를 다시 구성하는 중...")) -> None:
        """컨트롤 섹션을 다시 그리되 셰이프 선택과 섹션 펼침 상태는 보존한다.
        클릭 처리 도중에 위젯을 지우지 않도록 다음 이벤트 루프에서, 로딩 창을
        먼저 그린 뒤 실행한다."""
        if not getattr(self, "_detected", None):
            return
        busy = self._show_busy(msg)

        def _rebuild():
            try:
                _snap = {_k: _sel.get_state() for _k, _sel in self._shape_selectors.items()
                         if hasattr(_sel, "get_state")}
                _exp = self._snapshot_expanded()
                self._rebuild_ctrl_sections()
                for _k, _st in _snap.items():
                    _new = self._shape_selectors.get(_k)
                    if _new is not None and hasattr(_new, "set_state"):
                        _new.set_state(_st)
                self._restore_expanded(_exp)
                self._refresh_list()
            finally:
                self._hide_busy(busy)
        QtCore.QTimer.singleShot(30, _rebuild)

    def _on_addbone_subdivide_toggled(self, gk: str, on: bool) -> None:
        self._addbone_subdivide_state[gk] = bool(on)
        self._rerender_ctrl_sections_keep_shapes(tr("세부 그룹을 반영하는 중..."))

    def _on_addbone_subkey_override(self, member_key: str, value) -> None:
        if value in (None, "auto"):
            self._addbone_subkey_override.pop(member_key, None)
        else:
            self._addbone_subkey_override[member_key] = value
        self._rerender_ctrl_sections_keep_shapes(tr("세부 그룹을 반영하는 중..."))

    def _on_addbone_independent_toggled(self, gk: str, on: bool) -> None:
        """독립 그룹 칩 — 단독 체인을 자기 그룹으로(켬) / 공용 Addbone_Set으로(끔)."""
        if not hasattr(self, "_addbone_independent"):
            self._addbone_independent = set()
        if on:
            self._addbone_independent.add(gk)
        else:
            self._addbone_independent.discard(gk)
        self._rerender_ctrl_sections_keep_shapes(tr("독립 그룹을 반영하는 중..."))

    def _build_addbone_set_row(self, parent_group, gk: str) -> None:
        """카드 맨 위 "Set_CTRL 생성" 줄 — 이름 그룹과 Addbone_Set(단독 체인 묶음)이 같이 쓴다."""
        if not hasattr(self, "_addbone_group_set_state"):
            self._addbone_group_set_state = {}
        cb = QtWidgets.QCheckBox()
        cb.setChecked(self._addbone_group_set_state.get(gk, True))
        cb.setToolTip(tr("끄면 이 그룹은 Set_CTRL을 만들지 않습니다. "
                         "IK는 지원되지 않으며 FK로만 빌드됩니다"))
        row = QtWidgets.QWidget()
        h = QtWidgets.QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(8)
        lbl = QtWidgets.QLabel(tr("Set_CTRL 생성"))
        lbl.setStyleSheet("color:#999;font-size:11px;")
        _lbl_w(lbl, 120)
        h.addWidget(lbl)
        h.addWidget(cb)
        h.addStretch()
        parent_group.add_child(row)
        self._addbone_group_set_checkboxes[gk] = cb
        cb.toggled.connect(partial(self._on_addbone_group_set_toggled, gk))

    def _set_label(self, text: str) -> QtWidgets.QLabel:
        """Set_CTRL 셰이프·색깔 제목 — _label과 같은 모양, 꺼졌을 때(disabled)만 흐리게."""
        lbl = self._label(text)
        lbl.setStyleSheet("QLabel{%s}QLabel:disabled{color:%s;}" % (lbl.styleSheet(), _DISABLED_TEXT))
        return lbl

    def _on_addbone_group_set_toggled(self, gk: str, on: bool) -> None:
        """그룹 "Set_CTRL 생성" 토글 — 상태 저장 후 회색 처리 반영."""
        if not hasattr(self, "_addbone_group_set_state"):
            self._addbone_group_set_state = {}
        self._addbone_group_set_state[gk] = bool(on)
        self._apply_addbone_group_set_state(gk)

    def _apply_addbone_group_set_state(self, gk: str) -> None:
        """Set_CTRL을 안 만드는 그룹은 셰이프·색·그룹 IK와 멤버 IK 토글을 회색으로
        (IK 미지원). 그룹 IK 일괄 적용은 보이기·숨기기를 쓰므로 서로 부딪히지 않는다."""
        cb = getattr(self, "_addbone_group_set_checkboxes", {}).get(gk)
        if cb is None:
            return
        on = cb.isChecked()
        for w in getattr(self, "_addbone_group_set_widgets", {}).get(gk, []):
            if w is not None:
                w.setEnabled(on and not w.property("ikIncapable"))
        for mk, mgk in getattr(self, "_addbone_comp_group_key", {}).items():
            if mgk != gk:
                continue
            for d in ("_addbone_ik_checkboxes", "_addbone_ik_solver_combos"):
                w = getattr(self, d, {}).get(mk)
                if w is not None:
                    w.setEnabled(on)

    def _on_addbone_merge_toggled(self, prefix: str, checked: bool) -> None:
        """Addbone "그룹 묶기" 토글 — 선택을 바꾸고 Ctrl_Build
        섹션을 다시 그린다. 체크박스가 다시 그려지는 영역 안에 있어서, 클릭
        처리 도중에 지우지 않도록 다음 이벤트 루프로 미룬다. 셰이프 선택은
        다른 재구성 경로(구조 방식 전환)와 같은 방식으로 저장·복원한다."""
        if getattr(self, "_addbone_merge_prefixes", None) is None:
            self._addbone_merge_prefixes = set()
        if checked:
            self._addbone_merge_prefixes.add(prefix)
        else:
            self._addbone_merge_prefixes.discard(prefix)

        self._rerender_ctrl_sections_keep_shapes(tr("그룹 묶기를 반영하는 중..."))

    @staticmethod
    def _strip_side_and_titlecase(short_name: str) -> str:
        """조인트 short name에서 사이드 접미사(_l/_r/_L/_R)를 떼고,
        보기 좋게 첫 글자만 대문자로 정리한다. 예: "thigh_l" → "Thigh",
        "shin_r" → "Shin", "lowerArm_l" → "Lowerarm"(원본 대소문자
        보존이 애매한 케이스는 단순 title-case로 폴백)."""
        _name = short_name
        for _suf in ("_l", "_r", "_L", "_R"):
            if _name.endswith(_suf):
                _name = _name[: -len(_suf)]
                break
        return _name[:1].upper() + _name[1:] if _name else short_name

    def _refresh_limb_ik_ctrl_section(self):
        """Plugin Setting의 "컨트롤러 설정" 안, Thigh/Calf/UpperArm/
        LowerArm IK CTRL 생성 토글 부분을 다시 그린다. Plugin
        Setting 탭 전환 시마다 호출되어(계층 네이밍 방식과 동일한
        트리거), self._detected에서 arm/leg limb 컴포넌트의 실제
        감지된 조인트 이름(예: calf 대신 shin을 쓰는 스켈레톤이면
        "Shin")으로 라벨을 맞춘다. 분석 전이면 일반적인 기본 라벨
        (Thigh/Calf/UpperArm/LowerArm)로 폴백한다."""
        _container = getattr(self, "_limb_ik_ctrl_outer", None)
        if _container is None:
            return
        _layout = self._limb_ik_ctrl_box_v
        while _layout.count():
            _item = _layout.takeAt(0)
            _w = _item.widget()
            if _w is not None:
                _w.deleteLater()

        # self._detected에서 leg/arm limb 컴포넌트(L쪽 우선, 없으면
        # R쪽)를 찾아 실제 조인트 이름을 뽑는다 — L/R은 보통 이름이
        # 같아서(사이드 접미사만 다름) 한쪽만 봐도 충분하다.
        _leg_labels = ("Thigh", "Calf")
        _arm_labels = ("UpperArm", "LowerArm")
        for _comp in getattr(self, "_detected", []) or []:
            if _comp.comp_type != "limb" or len(_comp.joints) < 2:
                continue
            _j0 = _comp.joints[0].split("|")[-1]
            _j1 = _comp.joints[1].split("|")[-1]
            _lbl0 = self._strip_side_and_titlecase(_j0)
            _lbl1 = self._strip_side_and_titlecase(_j1)
            if _comp.name == "leg":
                _leg_labels = (_lbl0, _lbl1)
            elif _comp.name == "arm":
                _arm_labels = (_lbl0, _lbl1)

        # 컨트롤러 채널 잠금 섹션의 "LowerArm_FK 회전 축 설정"
        # 라벨도 같이 갱신한다 — 실제 관절 이름(예: foreArm)을
        # 반영, 하드코딩 대신 이 함수의 기존 갱신 흐름을 재사용.
        for _side_key, _lbl_widget in getattr(
                self, "_arm_lowerfk_override_labels", {}).items():
            _lbl_widget.setText(
                tr("{p0}_FK({p1}) 회전 축 설정", p0=_arm_labels[1], p1=_side_key))

        # Calf_FK 회전 축 설정 라벨도 동일하게 갱신.
        for _side_key, _lbl_widget in getattr(
                self, "_leg_calffk_override_labels", {}).items():
            _lbl_widget.setText(
                tr("{p0}_FK({p1}) 회전 축 설정", p0=_leg_labels[1], p1=_side_key))

        _prev_checked = {
            k: cb.isChecked()
            for k, cb in getattr(self, "_limb_ik_ctrl_checkboxes", {}).items()
        }
        self._limb_ik_ctrl_checkboxes = {}

        for _key, _label in (
            ("thigh", tr("{p0} IK CTRL 생성", p0=_leg_labels[0])),
            ("calf", tr("{p0} IK CTRL 생성", p0=_leg_labels[1])),
            ("upperarm", tr("{p0} IK CTRL 생성", p0=_arm_labels[0])),
            ("lowerarm", tr("{p0} IK CTRL 생성", p0=_arm_labels[1])),
        ):
            _cb = QtWidgets.QCheckBox(_label)
            _cb.setChecked(_prev_checked.get(_key, True))
            _cb.setStyleSheet("color:#bbb;font-size:12px;")
            _layout.addWidget(_cb)
            self._limb_ik_ctrl_checkboxes[_key] = _cb
            if _key == "upperarm":
                _cb.stateChanged.connect(
                    lambda state: self._refresh_arm_upperik_orient_visibility(
                        bool(state)))
            elif _key == "lowerarm":
                _cb.stateChanged.connect(
                    lambda state: self._refresh_arm_lowerik_orient_visibility(
                        bool(state)))

        # 이 함수는 Plugin Setting 탭을 방문할 때마다 다시 호출되어
        # 체크박스를 전부 새로 만든다 — CTRL Build 탭이 먼저 그려져서
        # 그때의 체크박스 인스턴스에 개별 지정 행 visibility를 걸어
        # 뒀어도, 이후 Plugin Setting이 다시 그려지면 그 옛날 인스턴스는
        # 화면에서 사라지고 새 체크박스로 교체되면서 연결이 끊긴다
        # (실제로 겪은 "실시간 연동 안 됨" 문제의 원인).
        # 그래서 여기서 매번, 이미 등록되어 있는 arm_ik/leg_ik
        # MultiShapeSelector(CTRL Build 탭에서 만들어짐)를 찾아
        # 새 체크박스로 다시 연결하고 현재 상태로 동기화한다.
        for _side_key in ("L", "R"):
            _arm_ss = self._shape_selectors.get(f"arm_ik_{_side_key}")
            if _arm_ss is not None and getattr(_arm_ss, "_items", None):
                _items = _arm_ss._items
                _upper_cb = self._limb_ik_ctrl_checkboxes.get("upperarm")
                if _upper_cb is not None and len(_items) > 0:
                    _k = _items[0][1]
                    _arm_ss.set_row_visible(_k, _upper_cb.isChecked())
                    _upper_cb.stateChanged.connect(
                        lambda s, _kk=_k, _ss=_arm_ss: _ss.set_row_visible(_kk, bool(s)))
                _lower_cb = self._limb_ik_ctrl_checkboxes.get("lowerarm")
                if _lower_cb is not None and len(_items) > 1:
                    _k = _items[1][1]
                    _arm_ss.set_row_visible(_k, _lower_cb.isChecked())
                    _lower_cb.stateChanged.connect(
                        lambda s, _kk=_k, _ss=_arm_ss: _ss.set_row_visible(_kk, bool(s)))

            _leg_ss = self._shape_selectors.get(f"leg_ik_{_side_key}")
            if _leg_ss is not None and getattr(_leg_ss, "_items", None):
                _items = _leg_ss._items
                _thigh_cb = self._limb_ik_ctrl_checkboxes.get("thigh")
                if _thigh_cb is not None and len(_items) > 0:
                    _k = _items[0][1]
                    _leg_ss.set_row_visible(_k, _thigh_cb.isChecked())
                    _thigh_cb.stateChanged.connect(
                        lambda s, _kk=_k, _ss=_leg_ss: _ss.set_row_visible(_kk, bool(s)))
                _calf_cb = self._limb_ik_ctrl_checkboxes.get("calf")
                if _calf_cb is not None and len(_items) > 1:
                    _k = _items[1][1]
                    _leg_ss.set_row_visible(_k, _calf_cb.isChecked())
                    _calf_cb.stateChanged.connect(
                        lambda s, _kk=_k, _ss=_leg_ss: _ss.set_row_visible(_kk, bool(s)))


    def _refresh_hierarchy_naming_section(self):
        """Plugin Setting의 "계층 네이밍 방식" 섹션 내용을 다시
        그린다. Plugin Setting 탭을 클릭해서 들어올 때마다(탭 전환
        이벤트) 호출되어, Skeleton Analyzer에서 방금 분석한 최신
        결과를 반영한다 — Skeleton Analyzer 쪽에서 별도로 Plugin
        Setting을 직접 갱신해줄 필요는 없다(어차피 탭이 하나씩만
        보이는 구조라, "분석 완료 즉시 갱신"과 "탭 클릭 시 갱신"이
        결과적으로 동일하기 때문 — 사용자가 분석 버튼을 누르는 순간
        Plugin Setting 탭은 화면에 보이지도 않는 상태이므로).
        """
        # 기존 내용 통째로 제거하고 새로 그린다(라디오 버튼 목록이
        # 매번 아예 달라질 수 있어서, 부분 갱신보다 통째로 다시
        # 그리는 게 더 단순하고 안전하다).
        if self._hierarchy_naming_container is not None:
            self._hierarchy_naming_grp_v.removeWidget(self._hierarchy_naming_container)
            self._hierarchy_naming_container.deleteLater()
        self._hierarchy_naming_radios = {}

        container = self._make_box_container()
        cv = QtWidgets.QVBoxLayout(container)
        cv.setContentsMargins(12, 10, 12, 10)
        cv.setSpacing(6)

        result = self._last_hierarchy_result
        if result is None or not getattr(result, "lineage_detected", False):
            # 컴포넌트 분석을 아직 안 했거나(또는 계층 구조를 못
            # 찾은 경우) — 어느 쪽 구조인지 모르니 선택지를 못
            # 만든다. 안내 문구만 표시.
            warn_lbl = QtWidgets.QLabel(
                tr("먼저 Skeleton Analyzer에서 컴포넌트 분석을 실행해 주십시오."))
            warn_lbl.setStyleSheet("color:#cc8844;font-size:12px;")
            warn_lbl.setWordWrap(True)
            cv.addWidget(warn_lbl)
        elif self._is_special_root_case(result):
            # 특수 케이스 — "이름은 root인데 구조는 COG(또는 Pelvis)"
            # 이고, 그 위에 GlobalScale_bone 같은 진짜 별도 tier1
            # 노드가 있는 경우. 이때는 root-COG/root-pelvis 방식(원본
            # 이름 그대로
            # 승계)을 쓰면, tier1 컨트롤러 이름이 GlobalScale_bone
            # 같은 "내부용 기술적 이름"을 그대로 물려받아서, 코드
            # 곳곳의 "{tier1}_CTRL" 조회(Global_Scale 연결 등)가
            # 전부 못 찾고 깨진다(root_CTRL을 찾는데 실제로는
            # GlobalScale_bone_CTRL이 있는 식). Master-root(항상
            # 고정된 이름으로 덮어씀)만 이 문제에서 안전해서, 이
            # 케이스에서는 다른 두 방식을 아예 선택지에서 빼고
            # Master-root만 강제로 보여준다.
            self._hierarchy_naming_choice = "master_root"
            radio = QtWidgets.QRadioButton("Master-root")
            radio.setStyleSheet("color:#ccc;font-size:12px;")
            radio.setChecked(True)
            cv.addWidget(radio)
            self._hierarchy_naming_radios["master_root"] = radio
        else:
            has_cog = bool(getattr(result, "has_cog", False))
            # 감지된 구조에 맞는 "구조 특화" 방식(root_cog 또는
            # root_pelvis) — 이건 항상 감지 결과에 종속되므로 매번
            # 다시 계산한다(사용자가 고정할 수 있는 값이 아님).
            _structure_key = "root_cog" if has_cog else "root_pelvis"
            _structure_label = "root-COG" if has_cog else "root-pelvis"
            _structure_desc = tr("COG 구조") if has_cog else tr("pelvis 구조")

            title_lbl = QtWidgets.QLabel(tr("계층 네이밍 방식({p0})", p0=_structure_desc))
            title_lbl.setStyleSheet("color:#999;font-size:11px;")
            cv.addWidget(title_lbl)

            # 기본 선택값 결정 — 사용자가 이미 명시적으로 고른 값이
            # 있고, 그 값이 지금 감지된 구조에서도 여전히 유효한
            # 선택지(_structure_key 또는 "master_root")라면 그걸
            # 유지한다. 아니면(처음 분석했거나, 구조가 바뀌어서 이전
            # 선택이 더는 유효하지 않으면) 감지된 구조를 기본값으로
            # 자동 선택한다.
            _valid_keys = (_structure_key, "master_root")
            if self._hierarchy_naming_choice in _valid_keys:
                _default_key = self._hierarchy_naming_choice
            else:
                _default_key = _structure_key
            self._hierarchy_naming_choice = _default_key

            def _on_toggled(key, checked):
                if not checked:
                    return
                self._hierarchy_naming_choice = key
                # 라디오 선택이 바뀌면 CTRL Build 탭의 Root/COG/Pelvis
                # 섹션 제목(Master-root 표시용 라벨)도, Skeleton
                # Analyzer 컴포넌트 리스트의 부연 설명(" — X CTRL
                # 생성지점")도 둘 다 즉시 반영되어야 한다 — 지금까지는
                # CTRL Build 탭만 걸어놔서, Skeleton Analyzer 리스트는
                # "컴포넌트 분석" 시점 상태로 굳어있는 버그가 있었다.
                # 아직 분석을 한 번도 안 한 상태에서는 갱신할 리스트
                # 자체가 없으니 건너뛴다.
                if getattr(self, "_detected", None):
                    # 계층 네이밍 방식 전환은 "이름 표기 방식"만
                    # 바뀔 뿐 컴포넌트 구조는 그대로인데, 재구축
                    # (_rebuild_ctrl_sections)이 모든 셰이프 선택기
                    # 위젯을 처음부터 새로 만들어서, 그때까지 입력해둔
                    # 프리셋/사용자 지정/개별 지정 값이 전부 날아가는
                    # 문제가 있었다(실제로 겪은 버그) — 재구축
                    # 전에 키별로 스냅샷을 떠두고, 재구축 후 같은 키의
                    # 새 위젯에 그대로 복원한다. _E 래퍼(get_per_
                    # selectors로 등록된 개별 항목 읽기 전용 객체)는
                    # get_state가 없으므로 건너뛴다 — 그 값은 부모
                    # MultiShapeSelector의 상태(per_values)에 이미
                    # 포함되어 있어 부모를 복원하면 같이 복원된다.
                    _shape_state_snapshot = {
                        _k: _sel.get_state()
                        for _k, _sel in self._shape_selectors.items()
                        if hasattr(_sel, "get_state")
                    }
                    self._rebuild_ctrl_sections()
                    for _k, _st in _shape_state_snapshot.items():
                        _new_sel = self._shape_selectors.get(_k)
                        if _new_sel is not None and hasattr(_new_sel, "set_state"):
                            _new_sel.set_state(_st)
                    self._refresh_list()

            for _key, _label in ((_structure_key, _structure_label),
                                  ("master_root", "Master-root")):
                radio = QtWidgets.QRadioButton(_label)
                radio.setStyleSheet("color:#ccc;font-size:12px;")
                radio.setChecked(_key == _default_key)
                radio.toggled.connect(
                    lambda checked, k=_key: _on_toggled(k, checked))
                cv.addWidget(radio)
                self._hierarchy_naming_radios[_key] = radio

        self._hierarchy_naming_grp_v.addWidget(container)
        self._hierarchy_naming_container = container

    # ════════════════════════════════════════════════
    #  빈 탭 (Skeleton Builder) — 내용은 추후 별도 구현
    # ════════════════════════════════════════════════

    def _make_empty_tab(self):
        """
        'Skeleton Builder' 탭. 두 개의 큰 구역으로 나뉜다:
        - Skeleton Build: 실제 스켈레톤을 만드는 영역(프리셋 import
          방식 + 직접 만든 플러그인 방식)
        - Rigging Utilities: 리깅 과정에서 필요한 유틸리티 도구 모음
          (Preferred Angle Manager를 시작으로 하나씩 추가될 예정)
        """
        w = QtWidgets.QWidget()
        outer_v = QtWidgets.QVBoxLayout(w)
        outer_v.setContentsMargins(0, 0, 0, 0)
        outer_v.setSpacing(0)

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        inner = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(inner)
        v.setContentsMargins(8, 10, 8, 8)
        v.setSpacing(10)

        v.addWidget(self._make_category_divider("Skeleton Build"))
        v.addWidget(self._make_skeleton_importer_section())
        v.addWidget(self._make_skeleton_builder_section())
        v.addWidget(self._make_bone_builder_section())

        v.addWidget(self._make_category_divider("Rigging Utilities"))
        v.addWidget(self._make_preferred_angle_section())
        v.addWidget(self._make_rotate_to_orient_section())
        v.addWidget(self._make_lra_toggle_section())
        v.addWidget(self._make_joint_filter_section())
        v.addWidget(self._make_blendshape_suffix_section())
        v.addWidget(self._make_blendshape_connection_transfer_section())
        v.addWidget(self._make_chain_parent_section())
        v.addWidget(self._make_flatten_parent_section())
        v.addWidget(self._make_inverse_scale_repair_section())
        v.addWidget(self._make_hierarchy_dump_section())
        v.addWidget(self._make_edge_to_curve_section())
        v.addWidget(self._make_curve_width_section())

        v.addStretch(1)
        scroll.setWidget(inner)
        outer_v.addWidget(scroll)
        return w

    @staticmethod
    def _make_category_divider(title: str) -> QtWidgets.QWidget:
        """탭 안에서 "카테고리" 단위로 크게 구역을 나누는 구분선.
        CTRL Build 탭의 진짜 최상위 섹션(Guide Build/CTRL Build)이
        쓰는 CollapsibleSection 클래스와 완전히 같은 디자인(배경색/
        여백/폰트)이지만, 접기/펼치기 기능은 없이 순수하게 시각적
        구분 용도로만 쓴다(그래서 화살표도 없음)."""
        bar = QtWidgets.QWidget()
        bar.setStyleSheet(
            "QWidget{background:#3a3a3a;border-top-left-radius:4px;"
            "border-top-right-radius:4px;}"
        )
        hh = QtWidgets.QHBoxLayout(bar)
        hh.setContentsMargins(32, 9, 10, 9)  # 10 + 화살표폭(14) + 간격(8) = CollapsibleSection 제목 위치와 통일
        hh.setSpacing(8)
        title_lbl = QtWidgets.QLabel(title)
        title_lbl.setStyleSheet(
            "font-weight:bold;font-size:13px;color:#eee;background:transparent;"
        )
        hh.addWidget(title_lbl, 1)
        return bar

    @staticmethod
    def _make_header_bar_frame(title: str, expanded: bool = True,
                                quick_action=None, quick_action_tooltip: str = ""):
        """Guide Build/CTRL Build(CollapsibleSection)와 완전히 같은
        모양(전체 폭 헤더 바 + 화살표)의 섹션 프레임을 만든다. 클래스가
        아니라 매번 새로 위젯을 조립해서 반환하는 순수 함수라, 내부
        상태를 갖고 여러 인스턴스가 서로 얽히는 일이 없다 — 오늘
        위험했던 패턴(같은 무거운 상태 기반 클래스가 여러 번 반복
        누적되는 것)과는 다르다.

        quick_action: 넣으면 헤더 오른쪽 끝에 "▶" 버튼이 추가되어,
        구조가 단순한 도구(모드 선택 없이 그냥 실행만 하면 되는 것)를
        펼치지 않고도 바로 실행할 수 있게 한다. 버튼은 header 위의
        자식 위젯이라 클릭이 거기서 소비되고, header 자신의
        접기/펼치기 클릭(mousePressEvent)까지 전파되지 않는다.

        Returns:
            (outer_frame, body_layout) — outer_frame을 부모 레이아웃에
            addWidget()하고, body_layout에 실제 내용 위젯들을 채우면 됨.
        """
        outer = QtWidgets.QFrame()
        outer.setStyleSheet(
            "QFrame{background:transparent;border:none;border-radius:3px;}"
        )
        outer_v = QtWidgets.QVBoxLayout(outer)
        outer_v.setContentsMargins(0, 0, 0, 0)
        outer_v.setSpacing(0)

        # ToggleSection(CTRL Build 컴포넌트 박스)과 색상/여백/크기를
        # 통일한다 — 더 어둡고 촘촘해서 오밀조밀하게 보이는 그 스타일.
        header = QtWidgets.QWidget()
        header.setFixedHeight(32)
        header.setCursor(QtCore.Qt.PointingHandCursor)
        header.setStyleSheet(
            "QWidget{background:#2a2a2a;border-radius:3px;}"
            "QWidget:hover{background:#303030;}"
        )
        hh = QtWidgets.QHBoxLayout(header)
        hh.setContentsMargins(8, 6, 30, 6)
        hh.setSpacing(8)
        arrow = QtWidgets.QLabel("▾" if expanded else "▸")
        arrow.setFixedWidth(14)
        arrow.setStyleSheet("color:#555;font-size:11px;background:transparent;")
        title_lbl = QtWidgets.QLabel(title)
        title_lbl.setStyleSheet(
            "font-weight:bold;font-size:12px;color:#eee;background:transparent;"
        )
        hh.addWidget(arrow)
        hh.addWidget(title_lbl, 1)
        if quick_action is not None:
            quick_btn = QtWidgets.QPushButton("▶")
            # header 높이(32) - 위/아래 margin(6+6) = 20px가 실제 사용
            # 가능한 세로 공간. 버튼 높이를 그보다 크게 잡으면 margin
            # 영역을 침범해서 위아래 정중앙이 깨져 보인다.
            quick_btn.setFixedSize(30, 18)
            quick_btn.setToolTip(quick_action_tooltip or tr("펼치지 않고 바로 실행"))
            quick_btn.setStyleSheet(
                "QPushButton{background:transparent;border:none;"
                "color:#dddddd;font-size:12px;}"
                "QPushButton:hover{color:#ffffff;}"
            )
            quick_btn.clicked.connect(quick_action)
            hh.addWidget(quick_btn)
            hh.setAlignment(quick_btn, QtCore.Qt.AlignVCenter)
        outer_v.addWidget(header)

        body = QtWidgets.QWidget()
        body.setVisible(expanded)
        bv = QtWidgets.QVBoxLayout(body)
        bv.setContentsMargins(30, 6, 30, 8)
        bv.setSpacing(5)
        outer_v.addWidget(body)

        _state = {"expanded": expanded}

        def _on_header_click(event):
            _state["expanded"] = not _state["expanded"]
            body.setVisible(_state["expanded"])
            arrow.setText("▾" if _state["expanded"] else "▸")

        header.mousePressEvent = _on_header_click

        return outer, bv

    @staticmethod
    def _add_script_viewer(bv, script_text: str, first_row_layout=None):
        """도구 섹션 안에 "원본 스크립트 보기" 토글 버튼 + 접혀있는
        읽기 전용 텍스트 박스를 추가한다. 이 도구가 어떤 원본
        MEL/스크립트를 기반으로 만들어졌는지 그대로 보여주는 용도 —
        기본은 접혀있고, 버튼을 누르면 펼쳐진다.

        first_row_layout을 넘기면(그 섹션의 첫 번째 라벨/모드 선택
        행), 그 행 오른쪽 끝에 이 토글 버튼을 같이 넣는다 — 별도
        줄을 안 차지하게. 안 넘기면 기존처럼 독립된 줄로 추가한다."""
        toggle_btn = QtWidgets.QPushButton("📄 ▾")
        toggle_btn.setObjectName("btn_sel")
        toggle_btn.setFixedHeight(28)
        toggle_btn.setStyleSheet(
            "QPushButton{font-size:10px;padding:0 6px;}"
        )

        if first_row_layout is not None:
            first_row_layout.addStretch(1)
            first_row_layout.addWidget(toggle_btn)
        else:
            toggle_row = QtWidgets.QHBoxLayout()
            toggle_row.setContentsMargins(0, 0, 0, 0)
            toggle_row.addWidget(toggle_btn)
            toggle_row.addStretch(1)
            bv.addLayout(toggle_row)

        viewer = QtWidgets.QTextEdit()
        viewer.setReadOnly(True)
        # 줄바꿈을 꺼서(가로 스크롤 방식) 논리적 줄 수(\n 개수)와 실제
        # 렌더링되는 줄 수가 항상 정확히 일치하게 한다 — 켜져 있으면
        # 긴 줄이 화면에서 2줄 이상으로 보이는데, 아래 높이 계산은
        # "\n 개수"만 세기 때문에 실제 렌더링과 어긋나서 빈 공간이나
        # 스크롤이 생기는 원인이 된다.
        viewer.setLineWrapMode(QtWidgets.QTextEdit.NoWrap)
        _viewer_font = QtGui.QFont("Consolas", 9)
        viewer.setFont(_viewer_font)
        viewer.setPlainText(script_text)
        viewer.setStyleSheet(
            "QTextEdit{background:#1a1a1a;border:1px solid #2a2a2a;"
            "color:#999;font-family:Consolas,monospace;font-size:11px;}"
        )
        viewer.setVisible(False)
        bv.addWidget(viewer)

        # Qt가 실제로 문서를 렌더링한 뒤 필요로 하는 진짜 높이
        # (document().size().height())를 직접 물어본다. UI 구성
        # 시점(지금)에는 위젯이 아직 부모 안에 제대로 자리 잡기 전이라
        # 계산이 살짝 부정확할 수 있어서, 다음 이벤트 루프로 미뤄서
        # (QTimer.singleShot(0, ...)) 위젯이 실제로 배치된 뒤 다시
        # 계산한다 — Hierarchy Dump 결과 박스(버튼 클릭 시점에 계산,
        # 이미 창이 다 뜬 뒤라 정확함)와 같은 정확도를 맞추기 위함.
        def _resize_viewer_to_content():
            _doc_h = viewer.document().size().height()
            viewer.setFixedHeight(int(_doc_h) + 2 * viewer.frameWidth() + 4)

        QtCore.QTimer.singleShot(0, _resize_viewer_to_content)

        def _toggle():
            vis = not viewer.isVisible()
            viewer.setVisible(vis)
            toggle_btn.setText("📄 ▴" if vis else "📄 ▾")

        toggle_btn.clicked.connect(_toggle)
        return viewer

    def _make_sub_header_label(self, text: str) -> QtWidgets.QLabel:
        """섹션 내부의 작은 구간 제목(원본 MEL의 "--- Center
        Settings ---" 텍스트 줄과 같은 역할) — 여러 옵션형 도구가
        재사용할 수 있게 공용 헬퍼로 뺐다. 왼쪽 정렬 + 흰색 글씨 +
        배경 없음.
        """
        lbl = QtWidgets.QLabel(text)
        lbl.setAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter)
        lbl.setStyleSheet(
            "QLabel{background:transparent;color:#ffffff;font-size:11px;"
            "font-weight:bold;padding:4px 0;}"
        )
        return lbl

    def _make_skeleton_importer_section(self) -> QtWidgets.QFrame:
        """Skeleton Importer — 절차적으로 기본 스켈레톤(L)을 생성
        하는 독립 도구(제공된 MEL을 그대로 옮긴 것).
        2단계 버튼을 그대로 유지한다 — ①Import 직후, 사용자가
        GlobalScale_CTRL 크기를 뼈대에 맞춰 직접 조절하는 타이밍이
        꼭 필요해서, 한 버튼으로 합치면 그 틈 없이 freeze까지
        가버려 원본 설계 의도가 깨진다."""
        outer, bv = self._make_header_bar_frame(
            "Skeleton Importer", expanded=False)

        desc = QtWidgets.QLabel(tr("절차적으로 기본 스켈레톤(L)을 생성합니다."))
        desc.setStyleSheet("color:#cccccc;font-size:12px;")
        desc_row = QtWidgets.QHBoxLayout()
        desc_row.setContentsMargins(0, 0, 0, 0)
        desc_row.addWidget(desc)
        bv.addLayout(desc_row)

        def _sep():
            f = QtWidgets.QFrame()
            f.setFrameShape(QtWidgets.QFrame.HLine)
            f.setStyleSheet("QFrame{color:#3a3a3a;background:#3a3a3a;}")
            return f

        bv.addWidget(_sep())

        # ── Center Settings ───────────────────────
        bv.addWidget(self._make_sub_header_label("Center Settings"))
        _center_row = QtWidgets.QHBoxLayout()
        _center_row.setContentsMargins(0, 4, 0, 4)
        _center_row.setSpacing(24)
        _chk_root = QtWidgets.QCheckBox("Root")
        _chk_cog = QtWidgets.QCheckBox("COG")
        _chk_eye = QtWidgets.QCheckBox("Eye")
        for _c in (_chk_root, _chk_cog, _chk_eye):
            _c.setChecked(True)
            _center_row.addWidget(_c)
        _center_row.addStretch()
        bv.addLayout(_center_row)

        bv.addWidget(_sep())

        # ── Spine & Neck ───────────────────────────
        bv.addWidget(self._make_sub_header_label("Spine & Neck"))
        _spine_row = QtWidgets.QHBoxLayout()
        _spine_row.setContentsMargins(0, 4, 0, 4)
        _spine_row.setSpacing(16)
        _lbl_spine = QtWidgets.QLabel("Spine Count")
        _spin_spine = QtWidgets.QSpinBox()
        _spin_spine.setRange(1, 10)
        _spin_spine.setValue(5)
        _lbl_neck = QtWidgets.QLabel("Neck Count")
        _spin_neck = QtWidgets.QSpinBox()
        _spin_neck.setRange(1, 5)
        _spin_neck.setValue(1)
        # Spine/Neck/Finger/Toe 스핀박스 전부 같은 넉넉한 폭으로
        # 통일한다 — 안 그러면 자릿수에 따라 위젯 크기가 제각각
        # 되고, 두 자릿수 값이 잘려 보이는 문제가 있었다.
        for _s in (_spin_spine, _spin_neck):
            _s.setFixedWidth(_SKEL_SPINBOX_WIDTH)
        for _l in (_lbl_spine, _lbl_neck):
            _l.setStyleSheet("color:#ccc;font-size:11px;")
        _spine_row.addWidget(_lbl_spine)
        _spine_row.addWidget(_spin_spine)
        _spine_row.addSpacing(16)
        _spine_row.addWidget(_lbl_neck)
        _spine_row.addWidget(_spin_neck)
        _spine_row.addStretch()
        bv.addLayout(_spine_row)

        bv.addWidget(_sep())

        # ── Limbs ──────────────────────────────────
        bv.addWidget(self._make_sub_header_label("Limbs"))
        _limb_row1 = QtWidgets.QHBoxLayout()
        _limb_row1.setContentsMargins(0, 4, 0, 4)
        _limb_row1.setSpacing(16)
        _lbl_finger = QtWidgets.QLabel("Finger Segments")
        _spin_finger = QtWidgets.QSpinBox()
        _spin_finger.setRange(1, 5)
        _spin_finger.setValue(3)
        _lbl_toe = QtWidgets.QLabel("Toe Segments")
        _spin_toe = QtWidgets.QSpinBox()
        _spin_toe.setRange(1, 5)
        _spin_toe.setValue(3)
        for _s in (_spin_finger, _spin_toe):
            _s.setFixedWidth(_SKEL_SPINBOX_WIDTH)
        for _l in (_lbl_finger, _lbl_toe):
            _l.setStyleSheet("color:#ccc;font-size:11px;")
        _limb_row1.addWidget(_lbl_finger)
        _limb_row1.addWidget(_spin_finger)
        _limb_row1.addSpacing(16)
        _limb_row1.addWidget(_lbl_toe)
        _limb_row1.addWidget(_spin_toe)
        _limb_row1.addStretch()
        bv.addLayout(_limb_row1)

        _limb_row2 = QtWidgets.QHBoxLayout()
        _limb_row2.setContentsMargins(0, 4, 0, 4)
        _limb_row2.setSpacing(24)
        _chk_ball = QtWidgets.QCheckBox("Ball Joint")
        _chk_ball.setChecked(True)
        _chk_toechains = QtWidgets.QCheckBox("Toe Chains")
        _chk_toechains.setChecked(False)
        _limb_row2.addWidget(_chk_ball)
        _limb_row2.addWidget(_chk_toechains)
        _limb_row2.addStretch()
        bv.addLayout(_limb_row2)

        bv.addWidget(_sep())

        # ── Naming ─────────────────────────────────
        bv.addWidget(self._make_sub_header_label("Naming"))
        _naming_row = QtWidgets.QHBoxLayout()
        _naming_row.setContentsMargins(0, 4, 0, 4)
        _naming_row.setSpacing(10)
        _lbl_case = QtWidgets.QLabel("Naming Rule")
        _lbl_case.setStyleSheet("color:#ccc;font-size:11px;")
        _combo_case = QtWidgets.QComboBox()
        _combo_case.addItems(
            ["PascalCase", "camelCase", "Snake_Case", "snake_case_lower"])
        _combo_case.setFixedWidth(160)
        _naming_row.addWidget(_lbl_case)
        _naming_row.addWidget(_combo_case)
        _naming_row.addStretch()
        bv.addLayout(_naming_row)

        bv.addWidget(_sep())

        # ── 액션 버튼 2개 ───────────────────────────
        def _on_import():
            try:
                self._build_skeleton_import_step1(
                    use_root=_chk_root.isChecked(),
                    use_cog=_chk_cog.isChecked(),
                    use_eye=_chk_eye.isChecked(),
                    spine_count=_spin_spine.value(),
                    neck_count=_spin_neck.value(),
                    finger_segs=_spin_finger.value(),
                    toe_segs=_spin_toe.value(),
                    use_ball=_chk_ball.isChecked(),
                    use_toe_chains=_chk_toechains.isChecked(),
                    case_type=_combo_case.currentText(),
                )
            except Exception as _e:
                import traceback
                self._log(tr("Skeleton Importer 생성 실패: {p0}", p0=_e))
                self._log(traceback.format_exc())

        def _on_finalize():
            try:
                self._build_skeleton_import_finalize(
                    finger_segs=_spin_finger.value(),
                    toe_segs=_spin_toe.value(),
                    case_type=_combo_case.currentText(),
                )
            except Exception as _e:
                import traceback
                self._log(tr("Skeleton Importer Finalize 실패: {p0}", p0=_e))
                self._log(traceback.format_exc())

        btn_import = QtWidgets.QPushButton("1. Import Skeleton (L)")
        btn_import.setFixedHeight(34)
        btn_import.setStyleSheet(
            "QPushButton{background:#1a3a24;border:1px solid #2a6a3e;"
            "border-radius:3px;color:#55cc88;font-size:12px;}"
            "QPushButton:hover{background:#204a2c;}"
        )
        btn_import.clicked.connect(_on_import)
        bv.addWidget(btn_import)

        btn_finalize = QtWidgets.QPushButton(
            "2. Finalize (Freeze → Mirror → Orient → Preferred Angle)")
        btn_finalize.setFixedHeight(34)
        btn_finalize.setStyleSheet(
            "QPushButton{background:#211f38;border:1px solid #4a447a;"
            "border-radius:3px;color:#b3aef0;font-size:12px;}"
            "QPushButton:hover{background:#2a2748;}"
        )
        btn_finalize.clicked.connect(_on_finalize)
        bv.addWidget(btn_finalize)

        self._add_script_viewer(
            bv, _SKELETON_IMPORTER_ORIGINAL_SCRIPT, desc_row)

        return outer

    # ══════════════════════════════════════════════════════════
    # Skeleton Builder(②) — 가이드 기반 표준 부위 빌더
    #
    # 원본 MEL의 근본 문제: 모든 상태(가이드/부모 선택)를 "그 순간의
    # 표시 이름"(formatBaseName 결과, 예: "UpperArm_L")을 key로
    # 저장해서, 이름 규칙이나 Arm/Leg 명명을 바꾸면 key가 전부
    # 바뀌어버리고, 그걸 메우려고 복잡한 "동의어 매칭"이 필요했다.
    # 여기서는 절대 안 바뀌는 내부 고유 key(예: "upperarm_l_1")로
    # 상태를 저장하고, formatBaseName 결과는 오직 화면에 보여줄
    # 라벨로만 쓴다 — 이름 규칙을 바꿔도 가이드/부모 설정이 전혀
    # 안 날아가고, 동의어 매칭 로직 자체가 필요 없어진다.
    # ══════════════════════════════════════════════════════════

    def _skel2_settings(self) -> dict:
        """현재 상단 설정 위젯들의 값을 딕셔너리로 모아 반환한다 —
        _skel2_key_list/_skel2_display_name이 공용으로 참조."""
        w = self._skel2_widgets
        return {
            "root_on": w["chk_root"].isChecked(),
            "cog_on": w["chk_cog"].isChecked(),
            "eye_on": w["chk_eye"].isChecked(),
            "spine_count": w["spin_spine"].value(),
            "neck_count": w["spin_neck"].value(),
            "finger_segs": w["spin_finger"].value(),
            "toe_chain_on": w["chk_toechain"].isChecked(),
            "toe_chain_segs": w["spin_toechain"].value(),
            "arm_naming": w["combo_arm_naming"].currentText(),
            "leg_naming": w["combo_leg_naming"].currentText(),
            "case_type": w["combo_case"].currentText(),
            "ua_segs": w["spin_ua"].value(),
            "la_segs": w["spin_la"].value(),
            "hd_segs": w["spin_hd"].value(),
            "th_segs": w["spin_th"].value(),
            "ca_segs": w["spin_ca"].value(),
            "ft_segs": w["spin_ft"].value(),
            "ball_on": w["chk_ball"].isChecked(),
            "ba_segs": w["spin_ba"].value(),
            "to_segs": w["spin_to"].value(),
            "arm_twist_on": w["chk_armtwist"].isChecked(),
            "arm_twist_count": w["spin_armtwist"].value(),
            "leg_twist_on": w["chk_legtwist"].isChecked(),
            "leg_twist_count": w["spin_legtwist"].value(),
        }

    def _skel2_display_name(self, key: str) -> str:
        """내부 고유 key로부터, 현재 이름 규칙/Arm·Leg 명명 선택에
        맞는 표시 이름을 그때그때 계산한다 — 저장은 절대 안 한다."""
        s = self._skel2_settings()
        fn = lambda base: format_skeleton_base_name(base, s["case_type"])

        def _seg_name(raw_base, side_suffix, idx, total):
            base = fn(raw_base)
            if total == 1:
                return f"{base}{side_suffix}"
            return f"{base}_{idx}{side_suffix}"

        arm_u_raw = "UpperArm" if s["arm_naming"] == "UpperArm / LowerArm" else "Arm"
        arm_l_raw = "LowerArm" if s["arm_naming"] == "UpperArm / LowerArm" else "ForeArm"
        leg_u_raw = "Thigh" if s["leg_naming"] == "Thigh / Calf" else "UpperLeg"
        leg_l_raw = "Calf" if s["leg_naming"] == "Thigh / Calf" else "LowerLeg"

        if key == "root":
            return fn("Root")
        if key == "cog":
            return fn("COG")
        if key == "pelvis":
            return fn("Pelvis")
        if key == "head":
            return fn("Head")
        if key.startswith("spine_"):
            return f"{fn('Spine')}_{key.split('_')[1]}"
        if key.startswith("neck_"):
            return f"{fn('Neck')}_{key.split('_')[1]}"
        if key == "eye_l":
            return f"{fn('Eye')}_L"
        if key == "clavicle_l":
            return f"{fn('Clavicle')}_L"
        if key.startswith("upperarm_l_"):
            i = int(key.rsplit("_", 1)[1])
            return _seg_name(arm_u_raw, "_L", i, s["ua_segs"])
        if key.startswith("lowerarm_l_"):
            i = int(key.rsplit("_", 1)[1])
            return _seg_name(arm_l_raw, "_L", i, s["la_segs"])
        if key.startswith("hand_l_"):
            i = int(key.rsplit("_", 1)[1])
            return _seg_name("Hand", "_L", i, s["hd_segs"])
        if key.startswith("armtwist_upper_l_"):
            i = int(key.rsplit("_", 1)[1])
            return _seg_name(f"{arm_u_raw}_Twist", "_L", i, s["arm_twist_count"])
        if key.startswith("armtwist_lower_l_"):
            i = int(key.rsplit("_", 1)[1])
            return _seg_name(f"{arm_l_raw}_Twist", "_L", i, s["arm_twist_count"])
        for f_key, f_base in (("thumb", "Thumb"), ("index", "Index"),
                              ("middle", "Middle"), ("ring", "Ring"),
                              ("pinky", "Pinky")):
            if key.startswith(f"finger_{f_key}_l_"):
                i = int(key.rsplit("_", 1)[1])
                return _seg_name(f_base, "_L", i, s["finger_segs"])
        if key.startswith("thigh_l_"):
            i = int(key.rsplit("_", 1)[1])
            return _seg_name(leg_u_raw, "_L", i, s["th_segs"])
        if key.startswith("calf_l_"):
            i = int(key.rsplit("_", 1)[1])
            return _seg_name(leg_l_raw, "_L", i, s["ca_segs"])
        if key.startswith("foot_l_"):
            i = int(key.rsplit("_", 1)[1])
            return _seg_name("Foot", "_L", i, s["ft_segs"])
        if key.startswith("legtwist_upper_l_"):
            i = int(key.rsplit("_", 1)[1])
            return _seg_name(f"{leg_u_raw}_Twist", "_L", i, s["leg_twist_count"])
        if key.startswith("legtwist_lower_l_"):
            i = int(key.rsplit("_", 1)[1])
            return _seg_name(f"{leg_l_raw}_Twist", "_L", i, s["leg_twist_count"])
        if key.startswith("ball_l_"):
            i = int(key.rsplit("_", 1)[1])
            return _seg_name("Ball", "_L", i, s["ba_segs"])
        if key.startswith("toe_l_"):
            i = int(key.rsplit("_", 1)[1])
            return _seg_name("Toe", "_L", i, s["to_segs"])
        for t_key, t_base in (("thumb", "ToeThumb"), ("index", "ToeIndex"),
                              ("middle", "ToeMiddle"), ("ring", "ToeRing"),
                              ("pinky", "ToePinky")):
            if key.startswith(f"toechain_{t_key}_l_"):
                i = int(key.rsplit("_", 1)[1])
                return _seg_name(t_base, "_L", i, s["toe_chain_segs"])
        return key

    def _skel2_key_list(self) -> dict:
        """현재 설정값 기준으로, 3개 섹션(center/arm/leg) 각각의
        (key, default_parent_key) 순서 리스트를 만든다. 리스트
        순서가 곧 기본 부모 체인(직전 항목이 기본 부모) 순서다."""
        s = self._skel2_settings()
        center, arm, leg = [], [], []

        last = None
        if s["root_on"]:
            center.append(("root", "None")); last = "root"
        if s["cog_on"]:
            center.append(("cog", last or "None")); last = "cog"
        center.append(("pelvis", last or "None")); last_spine = "pelvis"
        _last = "pelvis"
        for i in range(1, s["spine_count"] + 1):
            k = f"spine_{i}"
            center.append((k, _last)); _last = k
        last_spine = _last
        for i in range(1, s["neck_count"] + 1):
            k = f"neck_{i}"
            center.append((k, _last)); _last = k
        last_neck = _last
        center.append(("head", last_neck))
        if s["eye_on"]:
            center.append(("eye_l", "head"))

        # Arm / Hand
        arm.append(("clavicle_l", last_spine))
        _last = "clavicle_l"
        for i in range(1, s["ua_segs"] + 1):
            k = f"upperarm_l_{i}"
            arm.append((k, _last)); _last = k
        last_ua = _last
        if s["arm_twist_on"]:
            _lt = last_ua
            for i in range(1, s["arm_twist_count"] + 1):
                k = f"armtwist_upper_l_{i}"
                arm.append((k, last_ua))
        _last = last_ua
        for i in range(1, s["la_segs"] + 1):
            k = f"lowerarm_l_{i}"
            arm.append((k, _last)); _last = k
        last_la = _last
        if s["arm_twist_on"]:
            for i in range(1, s["arm_twist_count"] + 1):
                k = f"armtwist_lower_l_{i}"
                arm.append((k, last_la))
        _last = last_la
        for i in range(1, s["hd_segs"] + 1):
            k = f"hand_l_{i}"
            arm.append((k, _last)); _last = k
        last_hd = _last
        for f_key in ("thumb", "index", "middle", "ring", "pinky"):
            _lf = last_hd
            for i in range(1, s["finger_segs"] + 1):
                k = f"finger_{f_key}_l_{i}"
                arm.append((k, _lf)); _lf = k

        # Leg / Toes
        _last = "pelvis"
        for i in range(1, s["th_segs"] + 1):
            k = f"thigh_l_{i}"
            leg.append((k, _last)); _last = k
        last_th = _last
        if s["leg_twist_on"]:
            for i in range(1, s["leg_twist_count"] + 1):
                k = f"legtwist_upper_l_{i}"
                leg.append((k, last_th))
        _last = last_th
        for i in range(1, s["ca_segs"] + 1):
            k = f"calf_l_{i}"
            leg.append((k, _last)); _last = k
        last_ca = _last
        if s["leg_twist_on"]:
            for i in range(1, s["leg_twist_count"] + 1):
                k = f"legtwist_lower_l_{i}"
                leg.append((k, last_ca))
        _last = last_ca
        for i in range(1, s["ft_segs"] + 1):
            k = f"foot_l_{i}"
            leg.append((k, _last)); _last = k
        last_ft = _last
        last_ba = last_ft
        if s["ball_on"]:
            _lb = last_ft
            for i in range(1, s["ba_segs"] + 1):
                k = f"ball_l_{i}"
                leg.append((k, _lb)); _lb = k
            last_ba = _lb
        _lt = last_ba
        for i in range(1, s["to_segs"] + 1):
            k = f"toe_l_{i}"
            leg.append((k, _lt)); _lt = k
        if s["toe_chain_on"]:
            for t_key in ("thumb", "index", "middle", "ring", "pinky"):
                _ltc = last_ba
                for i in range(1, s["toe_chain_segs"] + 1):
                    k = f"toechain_{t_key}_l_{i}"
                    leg.append((k, _ltc)); _ltc = k

        return {"center": center, "arm": arm, "leg": leg}

    def _skel2_save_row_state(self, key: str) -> None:
        """현재 행 위젯의 값을 self._skel2_state[key]에 저장한다 —
        행을 다시 그리기 직전에 전부 호출해서, 설정 변경 때문에
        위젯이 재생성돼도 입력값이 안 날아가게 한다."""
        row = self._skel2_row_widgets.get(key)
        if not row:
            return
        self._skel2_state[key] = {
            "create": row["create_cb"].isChecked(),
            "guide": row["guide_field"].text(),
            "parent_on": row["parent_cb"].isChecked(),
            "parent_key": row.get("parent_key_value", "None"),
        }

    def _skel2_make_joint_row(
            self, key: str, display_name: str, default_parent_key: str,
            parent_options: list) -> QtWidgets.QWidget:
        """관절 하나의 행 위젯 — 생성 체크박스 + 이름 라벨 + 가이드
        입력 + 부모 체크박스 + 부모 드롭다운. 상태는 key 기준으로
        저장/복원된다(표시 이름이 바뀌어도 안 끊김)."""
        saved = self._skel2_state.get(key, {})
        row_w = QtWidgets.QWidget()
        row = QtWidgets.QHBoxLayout(row_w)
        row.setContentsMargins(0, 1, 0, 1)
        row.setSpacing(6)

        create_cb = QtWidgets.QCheckBox()
        create_cb.setChecked(saved.get("create", True))
        create_cb.setFixedWidth(20)

        name_lbl = QtWidgets.QLabel(display_name)
        name_lbl.setStyleSheet("color:#ddd;font-size:11px;font-weight:bold;")
        _lbl_w(name_lbl, 120)

        guide_field = QtWidgets.QLineEdit(saved.get("guide", ""))
        guide_field.setPlaceholderText("Guide Name")
        guide_field.setFixedWidth(130)

        parent_cb = QtWidgets.QCheckBox()
        parent_cb.setChecked(saved.get("parent_on", True))
        parent_cb.setFixedWidth(20)

        parent_combo = QtWidgets.QComboBox()
        parent_combo.setFixedWidth(150)
        _display_list = ["None"] + [dn for (_k, dn) in parent_options]
        parent_combo.addItems(_display_list)
        _saved_parent_key = saved.get("parent_key", default_parent_key)
        # 저장된 부모 key가 지금도 유효한 후보 목록에 있는지 확인—
        # 없으면(예: count를 줄여서 그 관절이 사라짐) 기본 부모로
        # 폴백한다.
        _valid_keys = {k for (k, _dn) in parent_options}
        if _saved_parent_key not in _valid_keys and _saved_parent_key != "None":
            _saved_parent_key = default_parent_key
        _parent_display = "None"
        for (_k, _dn) in parent_options:
            if _k == _saved_parent_key:
                _parent_display = _dn
                break
        _idx = parent_combo.findText(_parent_display)
        if _idx >= 0:
            parent_combo.setCurrentIndex(_idx)

        row.addWidget(create_cb)
        row.addWidget(name_lbl)
        row.addWidget(guide_field)
        row.addWidget(parent_cb)
        row.addWidget(parent_combo)
        row.addStretch()

        self._skel2_row_widgets[key] = {
            "create_cb": create_cb,
            "guide_field": guide_field,
            "parent_cb": parent_cb,
            "parent_combo": parent_combo,
            "parent_key_value": _saved_parent_key,
        }

        def _on_parent_changed(_idx2, _key=key, _opts=parent_options):
            _disp = parent_combo.currentText()
            _found = "None"
            for (_k, _dn) in _opts:
                if _dn == _disp:
                    _found = _k
                    break
            self._skel2_row_widgets[_key]["parent_key_value"] = _found

        parent_combo.currentIndexChanged.connect(_on_parent_changed)

        return row_w

    def _skel2_fill_guides_from_selection(self, section: str) -> None:
        """"Select Guide" 버튼 — 현재 씬 선택을 순서대로 그 섹션의
        가이드 입력란에 채워 넣는다(원본 MEL fillGuidesFromSelection
        과 동일한 역할)."""
        sel = cmds.ls(selection=True, flatten=True) or []
        if not sel:
            self._log(tr("Skeleton Builder: 가이드로 쓸 오브젝트를 먼저 선택해 주십시오."))
            return
        key_list = self._skel2_key_list()[section]
        idx = 0
        for (key, _parent) in key_list:
            if idx >= len(sel):
                break
            row = self._skel2_row_widgets.get(key)
            if row:
                row["guide_field"].setText(sel[idx])
                idx += 1

    def _skel2_toggle_master(self, section: str, kind: str, checked: bool) -> None:
        """섹션 헤더의 마스터 생성/부모 체크박스 — 그 섹션 전체
        행의 생성/부모 체크박스를 일괄 On/Off한다."""
        key_list = self._skel2_key_list()[section]
        for (key, _parent) in key_list:
            row = self._skel2_row_widgets.get(key)
            if not row:
                continue
            if kind == "create":
                row["create_cb"].setChecked(checked)
            else:
                row["parent_cb"].setChecked(checked)

    def _skel2_refresh_rows(self) -> None:
        """설정이 바뀔 때마다(스핀박스/체크박스/콤보 값 변경 시)
        호출 — 현재 행 상태를 전부 key 기준으로 저장한 뒤, 3개
        섹션(Center/Arm/Leg)의 행 레이아웃을 통째로 다시 그린다."""
        # 재생성 전에 현재 값을 전부 저장 — 안 하면 방금 입력한
        # 가이드/부모 값이 그대로 날아간다.
        for key in list(self._skel2_row_widgets.keys()):
            self._skel2_save_row_state(key)

        key_lists = self._skel2_key_list()

        # 부모 드롭다운 후보 — 3개 섹션을 합친 전체 목록(자기 자신
        # 제외는 하지 않는다 — 원본 MEL도 안 했음).
        all_keys = (key_lists["center"] + key_lists["arm"] + key_lists["leg"])
        all_options = [(k, self._skel2_display_name(k)) for (k, _p) in all_keys]

        self._skel2_row_widgets = {}

        for section in ("center", "arm", "leg"):
            container = self._skel2_section_containers[section]
            _layout = container.layout()
            while _layout.count():
                item = _layout.takeAt(0)
                w = item.widget()
                if w:
                    w.deleteLater()

            for (key, default_parent) in key_lists[section]:
                disp = self._skel2_display_name(key)
                row_w = self._skel2_make_joint_row(
                    key, disp, default_parent, all_options)
                _layout.addWidget(row_w)

    def _skel2_build_from_guides(self) -> None:
        """Skeleton Builder 빌드 — 원본 MEL buildSkeletonFromGuides()의
        최신 버전(정밀 하드코딩 오토 오리엔트)을 그대로 옮긴 것.
        내부 key 기준 상태를 읽어 가이드 위치에 관절을 만들고, 부모
        연결, L→R 미러링, 부위별 오리엔트, Preferred Angle까지
        순서대로 실행한다."""
        # 빌드 직전에 현재 행 상태를 전부 저장 — 사용자가 방금
        # 입력한 가이드/부모 값이 빠짐없이 반영되게 한다.
        for key in list(self._skel2_row_widgets.keys()):
            self._skel2_save_row_state(key)

        s = self._skel2_settings()
        fn = lambda base: format_skeleton_base_name(base, s["case_type"])

        key_lists = self._skel2_key_list()
        all_keys_ordered = (
            key_lists["center"] + key_lists["arm"] + key_lists["leg"])

        # ── 1. 조인트 생성 ──────────────────────────
        created = {}
        for (key, _default_parent) in all_keys_ordered:
            row = self._skel2_row_widgets.get(key)
            if not row or not row["create_cb"].isChecked():
                continue
            guide = row["guide_field"].text().strip()
            if not guide or not cmds.objExists(guide):
                continue
            disp = self._skel2_display_name(key)
            pos = cmds.xform(
                guide, query=True, worldSpace=True, rotatePivot=True)
            cmds.select(clear=True)
            jnt = cmds.joint(
                position=(pos[0], pos[1], pos[2]), name=disp)
            created[key] = jnt

        if not created:
            self._log(
                tr("Skeleton Builder: 생성된 조인트가 없습니다 — "
                "가이드 오브젝트 이름을 확인해 주십시오."))
            return

        # ── 2. 계층 구조 연결 ────────────────────────
        for (key, _default_parent) in all_keys_ordered:
            if key not in created:
                continue
            row = self._skel2_row_widgets.get(key)
            if not row["parent_cb"].isChecked():
                continue
            parent_key = row.get("parent_key_value", "None")
            if parent_key == "None":
                continue
            parent_jnt = created.get(parent_key)
            if (parent_jnt and cmds.objExists(created[key])
                    and cmds.objExists(parent_jnt)):
                try:
                    cmds.parent(created[key], parent_jnt)
                except Exception:
                    pass

        # ── 2.5. L → R 미러링 ────────────────────────
        # 내부 key가 아니라 실제 Maya DAG을 스캔한다 — 원본 MEL과
        # 동일한 원칙("_L"을 포함하는데 부모는 "_L"이 아닌 것 =
        # 그 L 체인의 뿌리).
        l_roots = []
        for jnt in created.values():
            if not cmds.objExists(jnt) or "_L" not in jnt:
                continue
            parents = cmds.listRelatives(jnt, parent=True) or []
            is_root = (not parents) or ("_L" not in parents[0])
            if is_root:
                l_roots.append(jnt)
        for r in l_roots:
            try:
                cmds.mirrorJoint(
                    r, mirrorYZ=True, mirrorBehavior=True,
                    searchReplace=("_L", "_R"))
            except Exception:
                pass

        # ── 3. 파트별 정밀 오리엔트(하드코딩 규칙) ────
        n_root, n_cog, n_pelvis = fn("Root"), fn("COG"), fn("Pelvis")

        # 3.1 Root 트릭 — Skeleton Importer와 완전히 동일
        if cmds.objExists(n_root):
            target = n_cog if cmds.objExists(n_cog) else (
                n_pelvis if cmds.objExists(n_pelvis) else "")
            if target:
                dup = cmds.duplicate(target)
                try:
                    cmds.parent(target, world=True)
                    cmds.joint(
                        n_root, edit=True, orientJoint="zxy",
                        secondaryAxisOrient="ydown", children=True,
                        zeroScaleOrient=True)
                except Exception:
                    pass
                try:
                    cmds.delete(dup[0])
                except Exception:
                    pass
                try:
                    cmds.parent(target, n_root)
                except Exception:
                    pass
            else:
                try:
                    cmds.joint(
                        n_root, edit=True, orientJoint="zxy",
                        secondaryAxisOrient="ydown", children=True,
                        zeroScaleOrient=True)
                except Exception:
                    pass

        def _orient_none(name, with_children=False):
            if cmds.objExists(name):
                try:
                    if with_children:
                        cmds.joint(name, edit=True, orientJoint="none",
                                  children=True)
                    else:
                        cmds.joint(name, edit=True, orientJoint="none",
                                  zeroScaleOrient=True)
                except Exception:
                    pass

        def _orient(name, oj, sao):
            if cmds.objExists(name):
                try:
                    cmds.joint(
                        name, edit=True, orientJoint=oj,
                        secondaryAxisOrient=sao, zeroScaleOrient=True)
                except Exception:
                    pass

        # 3.2 일반화 규칙(Center) — Spine/Neck은 자식 유무로 판단
        _orient_none(n_pelvis)
        centers = (cmds.ls(f"{fn('Spine')}*") or []) + \
            (cmds.ls(f"{fn('Neck')}*") or [])
        for j in centers:
            kids = cmds.listRelatives(j, children=True, type="joint") or []
            if kids:
                _orient(j, "yxz", "xup")
            else:
                _orient_none(j)

        n_head, n_eye = fn("Head"), fn("Eye")
        _orient_none(n_head)
        _orient_none(f"{n_eye}_L")
        _orient_none(f"{n_eye}_R")

        # 3.3 팔/다리/손발가락 정밀 규칙
        arm_u_raw = "UpperArm" if s["arm_naming"] == "UpperArm / LowerArm" else "Arm"
        arm_l_raw = "LowerArm" if s["arm_naming"] == "UpperArm / LowerArm" else "ForeArm"
        leg_u_raw = "Thigh" if s["leg_naming"] == "Thigh / Calf" else "UpperLeg"
        leg_l_raw = "Calf" if s["leg_naming"] == "Thigh / Calf" else "LowerLeg"

        n_clav = fn("Clavicle")
        n_uparm, n_loarm = fn(arm_u_raw), fn(arm_l_raw)
        n_hand = fn("Hand")
        n_thigh, n_calf = fn(leg_u_raw), fn(leg_l_raw)
        n_foot, n_ball = fn("Foot"), fn("Ball")
        n_single_toe = fn("Toe")

        for side in ("_L", "_R"):
            arm_jnts = ((cmds.ls(f"{n_clav}*{side}") or []) +
                       (cmds.ls(f"{n_uparm}*{side}") or []) +
                       (cmds.ls(f"{n_loarm}*{side}") or []))
            for j in arm_jnts:
                if side == "_L":
                    _orient(j, "xyz", "yup")
                else:
                    _orient(j, "xyz", "ydown")
            for j in (cmds.ls(f"{n_hand}*{side}") or []):
                _orient_none(j)

            for fb in ("Index", "Middle", "Ring", "Pinky"):
                n_fing = fn(fb)
                for j in (cmds.ls(f"{n_fing}*{side}") or []):
                    if side == "_L":
                        _orient(j, "xyz", "zup")
                    else:
                        _orient(j, "xyz", "zdown")

            n_thumb = fn("Thumb")
            for j in (cmds.ls(f"{n_thumb}*{side}") or []):
                if side == "_L":
                    _orient(j, "xyz", "ydown")
                else:
                    _orient(j, "xyz", "yup")

            leg_jnts = ((cmds.ls(f"{n_thigh}*{side}") or []) +
                       (cmds.ls(f"{n_calf}*{side}") or []) +
                       (cmds.ls(f"{n_foot}*{side}") or []) +
                       (cmds.ls(f"{n_ball}*{side}") or []))
            for j in leg_jnts:
                _orient(j, "xyz", "xdown")

            for j in (cmds.ls(f"{n_single_toe}*{side}") or []):
                _orient_none(j)

            if s["toe_chain_on"]:
                for tb in ("ToeThumb", "ToeIndex", "ToeMiddle", "ToeRing",
                          "ToePinky"):
                    n_t = fn(tb)
                    for j in (cmds.ls(f"{n_t}*{side}") or []):
                        _orient(j, "xyz", "xdown")

        # 3.4 끝 마디(End Joints) world 정렬 — children=True만, zso 없음
        finger_count = s["finger_segs"]
        toe_count = s["toe_chain_segs"]
        for side in ("_L", "_R"):
            for fb in ("Thumb", "Index", "Middle", "Ring", "Pinky"):
                f_name = fn(fb)
                end_jnt = (f"{f_name}_{finger_count}{side}"
                          if finger_count != 1 else f"{f_name}{side}")
                _orient_none(end_jnt, with_children=True)
            if s["toe_chain_on"]:
                for tb in ("ToeThumb", "ToeIndex", "ToeMiddle", "ToeRing",
                          "ToePinky"):
                    t_name = fn(tb)
                    end_jnt = (f"{t_name}_{toe_count}{side}"
                              if toe_count != 1 else f"{t_name}{side}")
                    _orient_none(end_jnt, with_children=True)

        # ── 4. Preferred Angle 강제 지정 ──────────────
        arm_parts = ["UpperArm", "LowerArm", "Hand", "Arm", "ForeArm"]
        leg_parts = ["Thigh", "Calf", "Foot", "Ball", "Toe",
                    "UpperLeg", "LowerLeg"]
        toe_bases = ["ToeThumb", "ToeIndex", "ToeMiddle", "ToeRing",
                    "ToePinky"]

        for side in ("_L", "_R"):
            for part in arm_parts + leg_parts:
                base = fn(part)
                for j in (cmds.ls(f"{base}*{side}") or []):
                    if cmds.objExists(f"{j}.preferredAngleY"):
                        try:
                            cmds.setAttr(f"{j}.preferredAngleY", -90)
                        except Exception:
                            pass
            if s["toe_chain_on"]:
                for tb in toe_bases:
                    base = fn(tb)
                    jts = cmds.ls(f"{base}_1{side}") or []
                    if not jts:
                        jts = cmds.ls(f"{base}{side}") or []
                    for j in jts:
                        if cmds.objExists(f"{j}.preferredAngleY"):
                            try:
                                cmds.setAttr(f"{j}.preferredAngleY", -90)
                            except Exception:
                                pass

        self._log(
            tr("Skeleton Builder: 빌드 완료 — {p0}개 조인트 생성, Mirror + 정밀 오리엔트 + Preferred Angle 적용", p0=len(created)))

    def _make_skeleton_builder_section(self) -> QtWidgets.QFrame:
        """Skeleton Builder — 가이드 오브젝트 위치를 기준으로 표준
        부위(Center/Arm/Leg)를 빌드하는 도구(제공된 MEL을
        옮기는 중 — 이번엔 UI 골격까지만, 빌드 로직은 다음 단계)."""
        outer, bv = self._make_header_bar_frame(
            "Skeleton Builder", expanded=False)

        desc = QtWidgets.QLabel(
            tr("가이드 오브젝트 위치를 기준으로 표준 부위(Center/Arm/Leg) 스켈레톤을 생성합니다."))
        desc.setStyleSheet("color:#cccccc;font-size:12px;")
        desc_row = QtWidgets.QHBoxLayout()
        desc_row.setContentsMargins(0, 0, 0, 0)
        desc_row.addWidget(desc)
        bv.addLayout(desc_row)

        def _sep():
            f = QtWidgets.QFrame()
            f.setFrameShape(QtWidgets.QFrame.HLine)
            f.setStyleSheet("QFrame{color:#3a3a3a;background:#3a3a3a;}")
            return f

        bv.addWidget(_sep())

        self._skel2_state = {}
        self._skel2_row_widgets = {}
        self._skel2_section_containers = {}
        self._skel2_widgets = {}
        w = self._skel2_widgets

        # ── Center 토글 ────────────────────────────
        bv.addWidget(self._make_sub_header_label("Center Toggles"))
        _c_row = QtWidgets.QHBoxLayout()
        _c_row.setContentsMargins(0, 4, 0, 4)
        _c_row.setSpacing(24)
        w["chk_root"] = QtWidgets.QCheckBox("Root")
        w["chk_cog"] = QtWidgets.QCheckBox("COG")
        w["chk_eye"] = QtWidgets.QCheckBox("Eye")
        for _c in (w["chk_root"], w["chk_cog"], w["chk_eye"]):
            _c.setChecked(True)
            _c_row.addWidget(_c)
        _c_row.addStretch()
        bv.addLayout(_c_row)

        bv.addWidget(_sep())

        # ── Spine & Neck ───────────────────────────
        bv.addWidget(self._make_sub_header_label("Spine & Neck"))
        _cnt_row = QtWidgets.QHBoxLayout()
        _cnt_row.setContentsMargins(0, 4, 0, 4)
        _cnt_row.setSpacing(16)

        def _mk_spin(minv, maxv, val):
            sp = QtWidgets.QSpinBox()
            sp.setRange(minv, maxv)
            sp.setValue(val)
            sp.setFixedWidth(_SKEL_SPINBOX_WIDTH)
            return sp

        w["spin_spine"] = _mk_spin(1, 100, 5)
        w["spin_neck"] = _mk_spin(1, 100, 1)
        for _txt, _sp in (("Spine Count", w["spin_spine"]),
                          ("Neck Count", w["spin_neck"])):
            _lbl = QtWidgets.QLabel(_txt)
            _lbl.setStyleSheet("color:#ccc;font-size:11px;")
            _cnt_row.addWidget(_lbl)
            _cnt_row.addWidget(_sp)
        _cnt_row.addStretch()
        bv.addLayout(_cnt_row)

        bv.addWidget(_sep())

        # ── 부위별 세그먼트 카운트 (Arm 쪽에 Finger Segments 포함) ──
        bv.addWidget(self._make_sub_header_label("Arm / Hand Segments"))
        _arm_seg_row = QtWidgets.QGridLayout()
        _arm_seg_row.setContentsMargins(0, 4, 0, 4)
        _arm_seg_row.setHorizontalSpacing(10)
        w["spin_ua"] = _mk_spin(1, 100, 1)
        w["spin_la"] = _mk_spin(1, 100, 1)
        w["spin_hd"] = _mk_spin(1, 100, 1)
        w["spin_finger"] = _mk_spin(1, 100, 3)
        for _i, (_txt, _sp) in enumerate(
                [("Arm", w["spin_ua"]), ("ForeArm", w["spin_la"]),
                 ("Hand", w["spin_hd"]), ("Finger Segments", w["spin_finger"])]):
            _lbl = QtWidgets.QLabel(_txt)
            _lbl.setStyleSheet("color:#ccc;font-size:11px;")
            _lbl_w(_lbl, _SKEL_LABEL_WIDTH)
            _arm_seg_row.addWidget(_lbl, _i // 2, (_i % 2) * 2)
            _arm_seg_row.addWidget(_sp, _i // 2, (_i % 2) * 2 + 1)
        # 끝에 stretch 컬럼을 추가 — 안 그러면 Qt가 label/spinbox
        # 컬럼 사이사이에 남는 공간을 균등 배분해버려서, 라벨과
        # 스핀박스 사이에 거대한 여백이 생기는 문제가 있었다
        # (HBoxLayout의 addStretch()와
        # 같은 역할을 Grid에서는 이렇게 해줘야 한다).
        _arm_seg_row.setColumnStretch(4, 1)
        bv.addLayout(_arm_seg_row)

        _armtwist_row = QtWidgets.QHBoxLayout()
        _armtwist_row.setContentsMargins(0, 4, 0, 4)
        _armtwist_row.setSpacing(10)
        w["chk_armtwist"] = QtWidgets.QCheckBox("Arm Twist")
        w["spin_armtwist"] = _mk_spin(1, 100, 2)
        _armtwist_row.addWidget(w["chk_armtwist"])
        _armtwist_row.addWidget(w["spin_armtwist"])
        _armtwist_row.addStretch()
        bv.addLayout(_armtwist_row)

        bv.addWidget(_sep())

        # ── 부위별 세그먼트 카운트 (Leg 쪽에 Toe Chains 포함) ───────
        # 1행: Thigh/Calf/Foot, 2행: Ball/Toe/Toe Chains, 3행: Leg
        # Twist(아래) — 지정 순서.
        bv.addWidget(self._make_sub_header_label("Leg / Toe Segments"))
        _leg_seg_row = QtWidgets.QGridLayout()
        _leg_seg_row.setContentsMargins(0, 4, 0, 4)
        _leg_seg_row.setHorizontalSpacing(10)
        w["spin_th"] = _mk_spin(1, 100, 1)
        w["spin_ca"] = _mk_spin(1, 100, 1)
        w["spin_ft"] = _mk_spin(1, 100, 1)
        for _i, (_txt, _sp) in enumerate(
                [("Thigh", w["spin_th"]), ("Calf", w["spin_ca"]),
                 ("Foot", w["spin_ft"])]):
            _lbl = QtWidgets.QLabel(_txt)
            _lbl.setStyleSheet("color:#ccc;font-size:11px;")
            _lbl_w(_lbl, 40)
            _leg_seg_row.addWidget(_lbl, 0, _i * 2)
            _leg_seg_row.addWidget(_sp, 0, _i * 2 + 1)
        _leg_seg_row.setColumnStretch(6, 1)
        bv.addLayout(_leg_seg_row)

        _ball_toe_row = QtWidgets.QHBoxLayout()
        _ball_toe_row.setContentsMargins(0, 4, 0, 4)
        _ball_toe_row.setSpacing(10)
        w["chk_ball"] = QtWidgets.QCheckBox("Ball")
        w["chk_ball"].setChecked(True)
        w["spin_ba"] = _mk_spin(1, 100, 1)
        w["spin_to"] = _mk_spin(1, 100, 1)
        _lbl_toe = QtWidgets.QLabel("Toe")
        _lbl_toe.setStyleSheet("color:#ccc;font-size:11px;")
        w["chk_toechain"] = QtWidgets.QCheckBox("Toe Chains")
        w["chk_toechain"].setChecked(False)
        w["spin_toechain"] = _mk_spin(1, 100, 3)
        _ball_toe_row.addWidget(w["chk_ball"])
        _ball_toe_row.addWidget(w["spin_ba"])
        _ball_toe_row.addWidget(_lbl_toe)
        _ball_toe_row.addWidget(w["spin_to"])
        _ball_toe_row.addWidget(w["chk_toechain"])
        _ball_toe_row.addWidget(w["spin_toechain"])
        _ball_toe_row.addStretch()
        bv.addLayout(_ball_toe_row)

        _legtwist_row = QtWidgets.QHBoxLayout()
        _legtwist_row.setContentsMargins(0, 4, 0, 4)
        _legtwist_row.setSpacing(10)
        w["chk_legtwist"] = QtWidgets.QCheckBox("Leg Twist")
        w["spin_legtwist"] = _mk_spin(1, 100, 2)
        _legtwist_row.addWidget(w["chk_legtwist"])
        _legtwist_row.addWidget(w["spin_legtwist"])
        _legtwist_row.addStretch()
        bv.addLayout(_legtwist_row)

        bv.addWidget(_sep())

        # ── Naming — 세그먼트 설정들 맨 아래로 ───────
        bv.addWidget(self._make_sub_header_label("Naming"))
        _naming_row = QtWidgets.QGridLayout()
        _naming_row.setContentsMargins(0, 4, 0, 4)
        _naming_row.setHorizontalSpacing(10)
        _naming_row.setVerticalSpacing(6)

        w["combo_arm_naming"] = QtWidgets.QComboBox()
        w["combo_arm_naming"].addItems(["UpperArm / LowerArm", "Arm / ForeArm"])
        w["combo_leg_naming"] = QtWidgets.QComboBox()
        w["combo_leg_naming"].addItems(["Thigh / Calf", "UpperLeg / LowerLeg"])
        w["combo_case"] = QtWidgets.QComboBox()
        w["combo_case"].addItems(
            ["PascalCase", "camelCase", "Snake_Case", "snake_case_lower"])

        for _wd in (w["combo_arm_naming"], w["combo_leg_naming"], w["combo_case"]):
            _wd.setFixedWidth(160)

        _naming_row.addWidget(QtWidgets.QLabel("Arm Naming"), 0, 0)
        _naming_row.addWidget(w["combo_arm_naming"], 0, 1)
        _naming_row.addWidget(QtWidgets.QLabel("Leg Naming"), 1, 0)
        _naming_row.addWidget(w["combo_leg_naming"], 1, 1)
        _naming_row.addWidget(QtWidgets.QLabel("Case Rule"), 2, 0)
        _naming_row.addWidget(w["combo_case"], 2, 1)
        for _r in range(3):
            _lbl_item = _naming_row.itemAtPosition(_r, 0).widget()
            _lbl_item.setStyleSheet("color:#ccc;font-size:11px;")
            _lbl_w(_lbl_item, _SKEL_LABEL_WIDTH)
        _naming_row.setColumnStretch(2, 1)
        bv.addLayout(_naming_row)

        bv.addWidget(_sep())

        # 설정이 하나라도 바뀌면 행 전체 재생성
        def _on_settings_changed(*_args):
            self._skel2_refresh_rows()

        for _key in (
                "chk_root", "chk_cog", "chk_eye", "spin_spine", "spin_neck",
                "spin_finger", "chk_toechain", "spin_toechain",
                "combo_arm_naming", "combo_leg_naming", "combo_case",
                "spin_ua", "spin_la", "spin_hd", "spin_th", "spin_ca",
                "spin_ft", "chk_ball", "spin_ba", "spin_to",
                "chk_armtwist", "spin_armtwist", "chk_legtwist",
                "spin_legtwist"):
            _wd = w[_key]
            if isinstance(_wd, QtWidgets.QCheckBox):
                _wd.stateChanged.connect(_on_settings_changed)
            elif isinstance(_wd, QtWidgets.QSpinBox):
                _wd.valueChanged.connect(_on_settings_changed)
            elif isinstance(_wd, QtWidgets.QComboBox):
                _wd.currentIndexChanged.connect(_on_settings_changed)

        # ── 섹션 3개(Center / Arm·Hand / Leg·Toes) ───
        for section, section_label in (
                ("center", "Center"), ("arm", "Arm / Hand"),
                ("leg", "Leg / Toes")):
            # 헤더 행의 각 위젯을 _skel2_make_joint_row(관절 행)의
            # 컬럼과 정확히 같은 고정폭(20/120/130/20/150) + 같은
            # spacing(6)으로 배치한다 — "Select Guide" 버튼의 시작
            # x좌표가 Guide 입력 박스 열과, "Parent" 쪽이 Parent
            # 드롭박스 열과 정확히 일치하게.
            # 왼쪽 여백도 20px로 맞춘다 — 관절 행 컨테이너
            # (_container_layout)가 setContentsMargins(20, 0, 0, 0)
            # 로 왼쪽에 20px 들여쓰기가 있어서, 헤더 행도 똑같이
            # 줘야 실제 화면상 x좌표가 정확히 일치한다.
            _hdr_row = QtWidgets.QHBoxLayout()
            _hdr_row.setContentsMargins(20, 8, 0, 2)
            _hdr_row.setSpacing(6)
            _mc = QtWidgets.QCheckBox()
            _mc.setChecked(True)
            _mc.setToolTip(tr("전체 생성 On/Off"))
            _mc.setFixedWidth(20)
            _hdr_lbl = QtWidgets.QLabel(f"--- {section_label} ---")
            _hdr_lbl.setStyleSheet(
                "color:#fff;font-size:11px;font-weight:bold;")
            _lbl_w(_hdr_lbl, 120)
            _btn_select = QtWidgets.QPushButton("Select Guide")
            _btn_select.setFixedHeight(22)
            _btn_select.setFixedWidth(130)
            _btn_select.clicked.connect(
                partial(self._skel2_fill_guides_from_selection, section))
            _parent_cb_spacer = QtWidgets.QWidget()
            _parent_cb_spacer.setFixedWidth(20)
            _mp_box = QtWidgets.QWidget()
            _mp_row = QtWidgets.QHBoxLayout(_mp_box)
            _mp_row.setContentsMargins(0, 0, 0, 0)
            _mp_row.setSpacing(4)
            _mp = QtWidgets.QCheckBox()
            _mp.setChecked(True)
            _mp.setToolTip(tr("전체 부모 연결 On/Off"))
            _mp_lbl = QtWidgets.QLabel("Parent")
            _mp_lbl.setStyleSheet("color:#ccc;font-size:11px;")
            _mp_row.addWidget(_mp)
            _mp_row.addWidget(_mp_lbl)
            _mp_row.addStretch()
            _mp_box.setFixedWidth(150)

            _hdr_row.addWidget(_mc)
            _hdr_row.addWidget(_hdr_lbl)
            _hdr_row.addWidget(_btn_select)
            _hdr_row.addWidget(_parent_cb_spacer)
            _hdr_row.addWidget(_mp_box)
            _hdr_row.addStretch()
            bv.addLayout(_hdr_row)

            _mc.stateChanged.connect(
                lambda checked, _sec=section:
                    self._skel2_toggle_master(_sec, "create", bool(checked)))
            _mp.stateChanged.connect(
                lambda checked, _sec=section:
                    self._skel2_toggle_master(_sec, "parent", bool(checked)))

            _container = QtWidgets.QWidget()
            _container_layout = QtWidgets.QVBoxLayout(_container)
            _container_layout.setContentsMargins(20, 0, 0, 0)
            _container_layout.setSpacing(0)
            self._skel2_section_containers[section] = _container
            bv.addWidget(_container)

            # [확인] 최신 원본 MEL에서 Center/Arm/Leg 섹션별
            # "Joint Orient / Secondary" 제네릭 드롭다운은 완전히
            # 삭제되었다("UI 단순화를 위해 수동 오리엔트 메뉴 삭제"
            # 주석) — buildSkeletonFromGuides()가 그 자리를 훨씬
            # 정교한 하드코딩 오토 오리엔트 규칙(부위별/좌우별/
            # 손가락별로 축이 전부 다름, Skeleton Importer의
            # orientImportedSkeleton보다 더 세분화됨)으로 대체했기
            # 때문 — 그 규칙은 다음 단계(빌드 로직)에서 그대로
            # 반영한다. 여기 UI에는 더 이상 이 콤보박스를 두지 않는다.
            bv.addWidget(_sep())

        self._skel2_refresh_rows()

        # BUILD 버튼 — "Select Guide" 버튼만 있고 이 버튼 자체를
        # 통째로 빠뜨렸던 걸 추가. 빌드
        # 로직(_skel2_build_from_guides)은 아직 구현 전이라, 지금은
        # 안내 로그만 찍는다 — 다음 단계에서 실제 로직으로 채운다.
        btn_build = QtWidgets.QPushButton("BUILD SKELETON FROM GUIDES")
        btn_build.setFixedHeight(40)
        btn_build.setStyleSheet(
            "QPushButton{background:#1a3a24;border:1px solid #2a6a3e;"
            "border-radius:3px;color:#55cc88;font-size:12px;"
            "font-weight:bold;}"
            "QPushButton:hover{background:#204a2c;}"
        )

        def _on_build():
            if hasattr(self, "_skel2_build_from_guides"):
                try:
                    self._skel2_build_from_guides()
                except Exception as _e:
                    import traceback
                    self._log(tr("Skeleton Builder 빌드 실패: {p0}", p0=_e))
                    self._log(traceback.format_exc())
            else:
                self._log(
                    tr("Skeleton Builder: 빌드 로직이 아직 구현되지 "
                    "않았습니다(다음 단계에서 추가 예정)."))

        btn_build.clicked.connect(_on_build)
        bv.addWidget(btn_build)

        self._add_script_viewer(
            bv, _SKELETON_BUILDER_ORIGINAL_SCRIPT, desc_row)

        return outer

    # ══════════════════════════════════════════════════════════
    # Bone Builder(③) — 가이드 기반 임의 체인 빌더
    #
    # Skeleton Builder(②)와 달리 고정된 해부학 부위(Center/Arm/Leg)
    # 가 아니라, 사용자가 이름+개수만 정하면 체인이 몇 개든 동적으로
    # 늘어난다(치마/꼬리/머리카락 등 Addbone 성격). formatBaseName
    # 류 네이밍 규칙은 원본 MEL도 안 썼다 — 사용자가 입력한 이름을
    # 그대로 쓴다. L→R 미러링도 없다(임의 체인이라 꼭 좌우 대칭이
    # 아닐 수 있음).
    # ══════════════════════════════════════════════════════════

    def _skel3_unique_name(self, idx: int) -> str:
        """같은 이름으로 체인을 여러 개 추가했을 때 자동으로 구분
        (원본 MEL dbb_getUniqueName과 동일 — 중복이면 _Sub2, _Sub3...)."""
        base = self._skel3_chains[idx]["name"]
        occ = sum(
            1 for i in range(idx) if self._skel3_chains[i]["name"] == base)
        if occ == 0:
            return base
        return f"{base}_Sub{occ + 1}"

    def _skel3_all_options(self) -> list:
        """부모 드롭다운 후보 전체 — (state_key, display_name) 목록."""
        options = []
        for idx, chain in enumerate(self._skel3_chains):
            u = self._skel3_unique_name(idx)
            for j in range(1, chain["count"] + 1):
                options.append((f"{idx}_{j}", f"{u}_{j}"))
        return options

    def _skel3_save_row_state(self, state_key: str) -> None:
        row = self._skel3_row_widgets.get(state_key)
        if not row:
            return
        self._skel3_state[state_key] = {
            "create": row["create_cb"].isChecked(),
            "guide": row["guide_field"].text(),
            "parent_on": row["parent_cb"].isChecked(),
            "parent_key": row.get("parent_key_value", "None"),
        }

    def _skel3_make_joint_row(
            self, state_key: str, display_name: str, default_parent_key: str,
            parent_options: list) -> QtWidgets.QWidget:
        """관절 하나의 행 — Skeleton Builder와 동일한 고정폭
        (20/120/130/20/150, spacing 6)을 그대로 써서, 헤더 행의
        Select/Parent와 열이 정확히 맞도록 한다."""
        saved = self._skel3_state.get(state_key, {})
        row_w = QtWidgets.QWidget()
        row = QtWidgets.QHBoxLayout(row_w)
        row.setContentsMargins(0, 1, 0, 1)
        row.setSpacing(6)

        create_cb = QtWidgets.QCheckBox()
        create_cb.setChecked(saved.get("create", True))
        create_cb.setFixedWidth(20)

        name_lbl = QtWidgets.QLabel(display_name)
        name_lbl.setStyleSheet("color:#ddd;font-size:11px;font-weight:bold;")
        _lbl_w(name_lbl, 120)

        guide_field = QtWidgets.QLineEdit(saved.get("guide", ""))
        guide_field.setPlaceholderText("Guide Name")
        guide_field.setFixedWidth(130)

        parent_cb = QtWidgets.QCheckBox()
        parent_cb.setChecked(saved.get("parent_on", True))
        parent_cb.setFixedWidth(20)

        parent_combo = QtWidgets.QComboBox()
        parent_combo.setFixedWidth(150)
        _display_list = ["None"] + [dn for (_k, dn) in parent_options]
        parent_combo.addItems(_display_list)
        _saved_parent_key = saved.get("parent_key", default_parent_key)
        _valid_keys = {k for (k, _dn) in parent_options}
        if _saved_parent_key not in _valid_keys and _saved_parent_key != "None":
            _saved_parent_key = default_parent_key
        _parent_display = "None"
        for (_k, _dn) in parent_options:
            if _k == _saved_parent_key:
                _parent_display = _dn
                break
        _idx = parent_combo.findText(_parent_display)
        if _idx >= 0:
            parent_combo.setCurrentIndex(_idx)

        row.addWidget(create_cb)
        row.addWidget(name_lbl)
        row.addWidget(guide_field)
        row.addWidget(parent_cb)
        row.addWidget(parent_combo)
        row.addStretch()

        self._skel3_row_widgets[state_key] = {
            "create_cb": create_cb,
            "guide_field": guide_field,
            "parent_cb": parent_cb,
            "parent_combo": parent_combo,
            "parent_key_value": _saved_parent_key,
        }

        def _on_parent_changed(_idx2, _key=state_key, _opts=parent_options):
            _disp = parent_combo.currentText()
            _found = "None"
            for (_k, _dn) in _opts:
                if _dn == _disp:
                    _found = _k
                    break
            self._skel3_row_widgets[_key]["parent_key_value"] = _found

        parent_combo.currentIndexChanged.connect(_on_parent_changed)

        return row_w

    def _skel3_fill_guides_from_selection(self, chain_idx: int) -> None:
        sel = cmds.ls(selection=True, flatten=True) or []
        if not sel:
            self._log(tr("Bone Builder: 가이드로 쓸 오브젝트를 먼저 선택해 주십시오."))
            return
        count = self._skel3_chains[chain_idx]["count"]
        for j in range(1, count + 1):
            if j - 1 >= len(sel):
                break
            state_key = f"{chain_idx}_{j}"
            row = self._skel3_row_widgets.get(state_key)
            if row:
                row["guide_field"].setText(sel[j - 1])

    def _skel3_toggle_master(
            self, chain_idx: int, kind: str, checked: bool) -> None:
        count = self._skel3_chains[chain_idx]["count"]
        for j in range(1, count + 1):
            state_key = f"{chain_idx}_{j}"
            row = self._skel3_row_widgets.get(state_key)
            if not row:
                continue
            if kind == "create":
                row["create_cb"].setChecked(checked)
            else:
                row["parent_cb"].setChecked(checked)

    def _skel3_toggle_fold(self, chain_idx: int) -> None:
        self._skel3_fold_state[chain_idx] = not self._skel3_fold_state.get(
            chain_idx, True)
        self._skel3_refresh_chains()

    def _skel3_add_chain(self) -> None:
        name = self._skel3_new_name_field.text().strip()
        count = self._skel3_new_count_field.value()
        if not name:
            self._log(tr("Bone Builder: 체인 이름을 입력해 주십시오."))
            return
        self._skel3_chains.append({"name": name, "count": count})
        self._skel3_fold_state[len(self._skel3_chains) - 1] = True
        self._skel3_refresh_chains()

    def _skel3_remove_chain(self, chain_idx: int) -> None:
        # 이 체인에 속한 행 상태를 전부 지운다 — 뒤 체인들의 index가
        # 한 칸씩 당겨지므로, 남겨두면 엉뚱한 체인의 상태로 오염된다.
        count = self._skel3_chains[chain_idx]["count"]
        for j in range(1, count + 1):
            self._skel3_state.pop(f"{chain_idx}_{j}", None)
        del self._skel3_chains[chain_idx]
        # 뒤 체인들의 저장 상태 key를 한 칸씩 당겨서 재매핑
        _new_state = {}
        for key, val in self._skel3_state.items():
            _ci, _ji = key.split("_", 1)
            _ci = int(_ci)
            if _ci > chain_idx:
                _new_state[f"{_ci - 1}_{_ji}"] = val
            else:
                _new_state[key] = val
        self._skel3_state = _new_state
        _new_fold = {}
        for ci, v in self._skel3_fold_state.items():
            if ci > chain_idx:
                _new_fold[ci - 1] = v
            elif ci < chain_idx:
                _new_fold[ci] = v
        self._skel3_fold_state = _new_fold
        self._skel3_refresh_chains()

    def _skel3_change_count(self, chain_idx: int, delta: int) -> None:
        new_count = self._skel3_chains[chain_idx]["count"] + delta
        if new_count < 1:
            return
        self._skel3_chains[chain_idx]["count"] = new_count
        self._skel3_refresh_chains()

    def _skel3_clear_all(self) -> None:
        self._skel3_chains = []
        self._skel3_state = {}
        self._skel3_fold_state = {}
        self._skel3_refresh_chains()

    def _skel3_clear_layout(self, layout) -> None:
        """레이아웃을 재귀적으로 완전히 비운다 — addWidget()으로
        들어간 위젯뿐 아니라, addLayout()으로 들어간 중첩 레이아웃
        (예: 헤더 행)의 자식 위젯들까지 전부 deleteLater()한다.
        item.widget()은 레이아웃 아이템에 대해선 항상 None을
        반환하므로, 단순 while 루프만으로는 중첩 레이아웃 내부의
        위젯이 안 지워지고 고아로 남는다."""
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
                continue
            child_layout = item.layout()
            if child_layout:
                self._skel3_clear_layout(child_layout)

    def _skel3_refresh_chains(self) -> None:
        """체인 목록/개수/이름이 바뀔 때마다 호출 — 현재 행 상태를
        전부 저장한 뒤, 체인 블록 전체를 다시 그린다."""
        for key in list(self._skel3_row_widgets.keys()):
            self._skel3_save_row_state(key)

        all_options = self._skel3_all_options()

        # 재귀적으로 레이아웃을 비운다 — 헤더 행(_hdr)은
        # addLayout()으로 추가돼서 item.widget()이 항상 None을
        # 반환하니, 그 안의 체크박스/버튼/라벨들(_mc, _hdr_lbl,
        # _btn_select 등)이 deleteLater() 한 번도 안 불리고 고아
        # 위젯으로 _skel3_container에 남아 있다가, 예전 위치 그대로
        # 화면에 겹쳐 보이던 버그였다("+"/"-" 누를 때마다 가상의
        # 체인 한 줄이 남아 보이던 것).
        _layout = self._skel3_container.layout()
        self._skel3_clear_layout(_layout)

        self._skel3_row_widgets = {}
        self._skel3_chain_body_containers = {}

        for idx, chain in enumerate(self._skel3_chains):
            u = self._skel3_unique_name(idx)

            # ── 체인 헤더 행 — Select/Parent를 관절 행의 Guide/
            # Parent 열과 정확히 같은 x좌표에 맞춘다(Skeleton
            # Builder와 동일한 원칙된 패턴).
            # setSpacing을 0으로 두고 모든 간격을 addSpacing()으로
            # 직접 지정한다 — Qt의 기본 spacing은 addSpacing으로
            # 넣은 스페이서 앞뒤에도 중복 적용되어서, 기본 spacing만
            # 으로는 본문 행(_body_row, spacing=10)과 정확히 같은
            # px로 못 맞춘다(+/-/접기/Clear를
            # Joint Orient/Secondary 블록과 같은 x좌표로 맞추기
            # 위함).
            _hdr = QtWidgets.QHBoxLayout()
            _hdr.setContentsMargins(20, 8, 0, 2)
            _hdr.setSpacing(0)
            _mc = QtWidgets.QCheckBox()
            _mc.setChecked(True)
            _mc.setFixedWidth(20)
            _hdr_lbl = QtWidgets.QLabel(f"--- {u} ---")
            _hdr_lbl.setStyleSheet("color:#fff;font-size:11px;")
            _lbl_w(_hdr_lbl, 120)
            _btn_select = QtWidgets.QPushButton("Select")
            _btn_select.setFixedHeight(22)
            _btn_select.setFixedWidth(130)
            _btn_select.clicked.connect(
                partial(self._skel3_fill_guides_from_selection, idx))
            _parent_spacer = QtWidgets.QWidget()
            _parent_spacer.setFixedWidth(20)
            _mp_box = QtWidgets.QWidget()
            _mp_row = QtWidgets.QHBoxLayout(_mp_box)
            _mp_row.setContentsMargins(0, 0, 0, 0)
            _mp_row.setSpacing(4)
            _mp = QtWidgets.QCheckBox()
            _mp.setChecked(True)
            _mp_lbl = QtWidgets.QLabel("Parent")
            _mp_lbl.setStyleSheet("color:#ccc;font-size:11px;")
            _mp_row.addWidget(_mp)
            _mp_row.addWidget(_mp_lbl)
            _mp_row.addStretch()
            _mp_box.setFixedWidth(150)

            _mc.stateChanged.connect(
                lambda checked, _i=idx:
                    self._skel3_toggle_master(_i, "create", bool(checked)))
            _mp.stateChanged.connect(
                lambda checked, _i=idx:
                    self._skel3_toggle_master(_i, "parent", bool(checked)))

            _btn_plus = QtWidgets.QPushButton("+")
            _btn_plus.setFixedSize(30, 26)
            _btn_plus.clicked.connect(
                partial(self._skel3_change_count, idx, 1))
            _btn_minus = QtWidgets.QPushButton("-")
            _btn_minus.setFixedSize(30, 26)
            _btn_minus.clicked.connect(
                partial(self._skel3_change_count, idx, -1))
            _is_expanded = self._skel3_fold_state.get(idx, True)
            _btn_fold = QtWidgets.QPushButton("▼" if _is_expanded else "▲")
            _btn_fold.setFixedSize(30, 26)
            _btn_fold.clicked.connect(
                partial(self._skel3_toggle_fold, idx))
            _btn_clear = QtWidgets.QPushButton("Clear")
            _btn_clear.setFixedHeight(22)
            _btn_clear.setStyleSheet(
                "QPushButton{background:#4a1a1a;color:#ddd;}")
            _btn_clear.clicked.connect(
                partial(self._skel3_remove_chain, idx))

            _hdr.addWidget(_mc)
            _hdr.addSpacing(6)
            _hdr.addWidget(_hdr_lbl)
            _hdr.addSpacing(6)
            _hdr.addWidget(_btn_select)
            _hdr.addSpacing(6)
            _hdr.addWidget(_parent_spacer)
            _hdr.addSpacing(6)
            _hdr.addWidget(_mp_box)
            # 여기부터 +/-/접기/Clear — body_row의 rows_container↔
            # orient_box 간격(10px)과 정확히 같은 10px로 맞춘다.
            _hdr.addSpacing(10)
            _hdr.addWidget(_btn_plus)
            _hdr.addSpacing(6)
            _hdr.addWidget(_btn_minus)
            _hdr.addSpacing(6)
            _hdr.addWidget(_btn_fold)
            _hdr.addSpacing(6)
            _hdr.addWidget(_btn_clear)
            _hdr.addStretch()
            _layout.addLayout(_hdr)

            # ── 체인 본문(접이식) — 관절 행들 + 오른쪽에 Joint
            # Orient/Secondary(체인별 독립, 원본 MEL과 동일하게
            # 이 스크립트는 그대로 유지한다).
            _body = QtWidgets.QWidget()
            # setVisible은 반드시 _layout.addWidget(_body)로 부모가
            # 생긴 "뒤"에 호출해야 한다 — 부모 없는 QWidget에
            # setVisible(True)를 호출하면 Qt가 그걸 독립된 최상위
            # 창으로 취급해서 화면에 잠깐 띄워버린다("Add Chain"을
            # 누를 때마다 가상 창이 생겼다 사라지던 버그의 정확한
            # 원인).
            _body_row = QtWidgets.QHBoxLayout(_body)
            _body_row.setContentsMargins(20, 4, 0, 8)
            _body_row.setSpacing(10)

            _rows_container = QtWidgets.QWidget()
            _rows_v = QtWidgets.QVBoxLayout(_rows_container)
            _rows_v.setContentsMargins(0, 0, 0, 0)
            _rows_v.setSpacing(0)
            for j in range(1, chain["count"] + 1):
                state_key = f"{idx}_{j}"
                disp = f"{u}_{j}"
                default_parent = "None" if j == 1 else f"{idx}_{j - 1}"
                row_w = self._skel3_make_joint_row(
                    state_key, disp, default_parent, all_options)
                _rows_v.addWidget(row_w)
            _body_row.addWidget(_rows_container)

            # 라벨과 드롭박스를 세로(라벨 위/드롭박스 아래)가 아니라
            # 한 줄에 나란히("Joint Orient [드롭박스]") 배치하고,
            # 드롭박스 폭도 줄인다.
            _orient_box = QtWidgets.QWidget()
            _orient_v = QtWidgets.QVBoxLayout(_orient_box)
            _orient_v.setContentsMargins(15, 0, 0, 0)
            _orient_v.setSpacing(4)
            # 두 라벨을 같은 고정폭으로 맞춰서, 드롭박스(2열)가
            # 정확히 같은 x에서 시작하게 한다.
            _lbl_prim = QtWidgets.QLabel("Joint Orient")
            _lbl_prim.setStyleSheet("color:#ccc;font-size:11px;")
            _lbl_w(_lbl_prim, _SKEL3_ORIENT_LABEL_WIDTH)
            _combo_prim = QtWidgets.QComboBox()
            _combo_prim.addItems(["xyz", "xzy", "yxz", "yzx", "zxy", "zyx"])
            _combo_prim.setFixedWidth(70)
            _combo_prim.setCurrentText(chain.get("prim", "xyz"))
            _lbl_sec = QtWidgets.QLabel("Secondary")
            _lbl_sec.setStyleSheet("color:#ccc;font-size:11px;")
            _lbl_w(_lbl_sec, _SKEL3_ORIENT_LABEL_WIDTH)
            _combo_sec = QtWidgets.QComboBox()
            _combo_sec.addItems(["+x", "-x", "+y", "-y", "+z", "-z"])
            _combo_sec.setFixedWidth(70)
            _combo_sec.setCurrentText(chain.get("sec", "+x"))

            def _on_prim_changed(_t, _i=idx):
                self._skel3_chains[_i]["prim"] = _t

            def _on_sec_changed(_t, _i=idx):
                self._skel3_chains[_i]["sec"] = _t

            _combo_prim.currentTextChanged.connect(_on_prim_changed)
            _combo_sec.currentTextChanged.connect(_on_sec_changed)

            _prim_row = QtWidgets.QHBoxLayout()
            _prim_row.setContentsMargins(0, 0, 0, 0)
            _prim_row.setSpacing(6)
            _prim_row.addWidget(_lbl_prim)
            _prim_row.addWidget(_combo_prim)
            _prim_row.addStretch()

            _sec_row = QtWidgets.QHBoxLayout()
            _sec_row.setContentsMargins(0, 0, 0, 0)
            _sec_row.setSpacing(6)
            _sec_row.addWidget(_lbl_sec)
            _sec_row.addWidget(_combo_sec)
            _sec_row.addStretch()

            _orient_v.addLayout(_prim_row)
            _orient_v.addLayout(_sec_row)
            _orient_v.addStretch()
            _body_row.addWidget(_orient_box)

            _layout.addWidget(_body)
            _body.setVisible(_is_expanded)
            self._skel3_chain_body_containers[idx] = _body

            _sep_line = QtWidgets.QFrame()
            _sep_line.setFrameShape(QtWidgets.QFrame.HLine)
            _sep_line.setStyleSheet(
                "QFrame{color:#3a3a3a;background:#3a3a3a;}")
            _layout.addWidget(_sep_line)

    def _skel3_build_from_guides(self) -> None:
        """Bone Builder 빌드 — 원본 MEL dbb_buildBones()를 그대로
        옮긴 것. 생성 → 부모 연결 → 체인별 오리엔트(자식 유무로
        leaf 판단) 3단계. L→R 미러링/Preferred Angle은 원본에
        없으므로 여기도 없다(임의 체인이라 꼭 좌우 대칭이 아닐
        수 있어서)."""
        for key in list(self._skel3_row_widgets.keys()):
            self._skel3_save_row_state(key)

        # ── 1. 조인트 생성 ──────────────────────────
        created = {}
        for idx, chain in enumerate(self._skel3_chains):
            u = self._skel3_unique_name(idx)
            for j in range(1, chain["count"] + 1):
                state_key = f"{idx}_{j}"
                row = self._skel3_row_widgets.get(state_key)
                if not row or not row["create_cb"].isChecked():
                    continue
                guide = row["guide_field"].text().strip()
                if not guide or not cmds.objExists(guide):
                    continue
                disp = f"{u}_{j}"
                pos = cmds.xform(
                    guide, query=True, worldSpace=True, rotatePivot=True)
                cmds.select(clear=True)
                jnt = cmds.joint(
                    position=(pos[0], pos[1], pos[2]), name=disp)
                created[state_key] = jnt

        if not created:
            self._log(
                tr("Bone Builder: 생성된 조인트가 없습니다 — "
                "가이드 오브젝트 이름을 확인해 주십시오."))
            return

        # ── 2. 부모 연결 ────────────────────────────
        for idx, chain in enumerate(self._skel3_chains):
            for j in range(1, chain["count"] + 1):
                state_key = f"{idx}_{j}"
                if state_key not in created:
                    continue
                row = self._skel3_row_widgets.get(state_key)
                if not row["parent_cb"].isChecked():
                    continue
                parent_key = row.get("parent_key_value", "None")
                if parent_key == "None":
                    continue
                parent_jnt = created.get(parent_key)
                if (parent_jnt and cmds.objExists(created[state_key])
                        and cmds.objExists(parent_jnt)):
                    try:
                        cmds.parent(created[state_key], parent_jnt)
                    except Exception:
                        pass

        # ── 3. 체인별 오리엔트 ──────────────────────
        _sec_map = {
            "+x": "xup", "-x": "xdown", "+y": "yup", "-y": "ydown",
            "+z": "zup", "-z": "zdown",
        }
        for idx, chain in enumerate(self._skel3_chains):
            prim = chain.get("prim", "xyz")
            sec_flag = _sec_map.get(chain.get("sec", "+x"), "xup")
            for j in range(1, chain["count"] + 1):
                state_key = f"{idx}_{j}"
                jnt = created.get(state_key)
                if not jnt or not cmds.objExists(jnt):
                    continue
                kids = cmds.listRelatives(
                    jnt, children=True, type="joint") or []
                try:
                    if kids:
                        cmds.joint(
                            jnt, edit=True, orientJoint=prim,
                            secondaryAxisOrient=sec_flag,
                            zeroScaleOrient=True)
                    else:
                        cmds.joint(
                            jnt, edit=True, orientJoint="none",
                            zeroScaleOrient=True)
                except Exception:
                    pass

        self._log(
            tr("Bone Builder: 빌드 완료 — {p0}개 조인트 생성, 체인별 오리엔트 적용", p0=len(created)))

    def _make_bone_builder_section(self) -> QtWidgets.QFrame:
        """Bone Builder — 이름+개수만 정하면 체인이 몇 개든 동적으로
        늘어나는 범용 가이드 기반 빌더(제공된 MEL을 옮긴
        것 — UI 골격까지만, 빌드 로직은 다음 단계)."""
        outer, bv = self._make_header_bar_frame(
            "Bone Builder", expanded=False)

        desc = QtWidgets.QLabel(
            tr("이름과 개수를 직접 정해 임의의 체인을 가이드 위치에 생성합니다."))
        desc.setStyleSheet("color:#cccccc;font-size:12px;")
        desc_row = QtWidgets.QHBoxLayout()
        desc_row.setContentsMargins(0, 0, 0, 0)
        desc_row.addWidget(desc)
        bv.addLayout(desc_row)

        def _sep():
            f = QtWidgets.QFrame()
            f.setFrameShape(QtWidgets.QFrame.HLine)
            f.setStyleSheet("QFrame{color:#3a3a3a;background:#3a3a3a;}")
            return f

        bv.addWidget(_sep())

        self._skel3_chains = []
        self._skel3_state = {}
        self._skel3_row_widgets = {}
        self._skel3_fold_state = {}
        self._skel3_chain_body_containers = {}

        # ── 체인 추가 컨트롤 ─────────────────────────
        _add_row = QtWidgets.QHBoxLayout()
        _add_row.setContentsMargins(0, 4, 0, 4)
        _add_row.setSpacing(10)
        _lbl_name = QtWidgets.QLabel("Chain Name")
        _lbl_name.setStyleSheet("color:#ccc;font-size:11px;")
        self._skel3_new_name_field = QtWidgets.QLineEdit("Chain_A")
        self._skel3_new_name_field.setFixedWidth(130)
        _lbl_count = QtWidgets.QLabel("Count")
        _lbl_count.setStyleSheet("color:#ccc;font-size:11px;")
        self._skel3_new_count_field = QtWidgets.QSpinBox()
        self._skel3_new_count_field.setRange(1, 100)
        self._skel3_new_count_field.setValue(5)
        self._skel3_new_count_field.setFixedWidth(_SKEL_SPINBOX_WIDTH)
        _btn_add = QtWidgets.QPushButton("Add Chain")
        _btn_add.setFixedHeight(26)
        _btn_add.setFixedWidth(90)
        _btn_add.clicked.connect(self._skel3_add_chain)

        _btn_clear_all = QtWidgets.QPushButton("Clear All")
        _btn_clear_all.setFixedHeight(26)
        _btn_clear_all.setFixedWidth(90)
        _btn_clear_all.setStyleSheet(
            "QPushButton{background:#4a1a1a;color:#ddd;}")
        _btn_clear_all.clicked.connect(self._skel3_clear_all)

        _add_row.addWidget(_lbl_name)
        _add_row.addWidget(self._skel3_new_name_field)
        _add_row.addWidget(_lbl_count)
        _add_row.addWidget(self._skel3_new_count_field)
        _add_row.addWidget(_btn_add)
        _add_row.addWidget(_btn_clear_all)
        _add_row.addStretch()
        bv.addLayout(_add_row)

        bv.addWidget(_sep())

        self._skel3_container = QtWidgets.QWidget()
        _container_v = QtWidgets.QVBoxLayout(self._skel3_container)
        _container_v.setContentsMargins(0, 0, 0, 0)
        _container_v.setSpacing(4)
        bv.addWidget(self._skel3_container)

        # BUILD 버튼
        btn_build = QtWidgets.QPushButton("BUILD BONES FROM GUIDES")
        btn_build.setFixedHeight(40)
        btn_build.setStyleSheet(
            "QPushButton{background:#1a3a24;border:1px solid #2a6a3e;"
            "border-radius:3px;color:#55cc88;font-size:12px;"
            "font-weight:bold;}"
            "QPushButton:hover{background:#204a2c;}"
        )

        def _on_build():
            if hasattr(self, "_skel3_build_from_guides"):
                try:
                    self._skel3_build_from_guides()
                except Exception as _e:
                    import traceback
                    self._log(tr("Bone Builder 빌드 실패: {p0}", p0=_e))
                    self._log(traceback.format_exc())
            else:
                self._log(
                    tr("Bone Builder: 빌드 로직이 아직 구현되지 "
                    "않았습니다(다음 단계에서 추가 예정)."))

        btn_build.clicked.connect(_on_build)
        bv.addWidget(btn_build)

        self._add_script_viewer(
            bv, _BONE_BUILDER_ORIGINAL_SCRIPT, desc_row)

        return outer

    def _make_preferred_angle_section(self) -> QtWidgets.QFrame:
        """Preferred Angle Manager — 기존에 쓰던 MEL 툴을
        그대로 옮긴 것. 헤더 스타일은 Guide Build/CTRL Build
        (CollapsibleSection)와 완전히 같은 모양(전체 폭 헤더 바 +
        화살표)으로 만들되, 새 클래스로 만들지 않고 이 함수 안에서만
        한 번 쓰는 위젯 조합으로 직접 구성한다 — 오늘 문제였던 건
        "이런 구조가 여러 번 반복되며 쌓이는 것"이었지, 이 구조
        자체가 단독으로 한 번 있는 건 지금까지 위험 신호가 없었다
        (테스트로 확인 예정)."""
        outer, bv = self._make_header_bar_frame("Preferred Angle Manager", expanded=False)

        # ── 설명 ──────────────────────────────────────
        desc = QtWidgets.QLabel(
            tr("선택하거나 이름으로 지정한 조인트에 Preferred Angle 값을 일괄 적용합니다.")
        )
        desc.setStyleSheet("color:#cccccc;font-size:12px;")
        desc.setMinimumWidth(0)
        desc_row = QtWidgets.QHBoxLayout()
        desc_row.setContentsMargins(0, 0, 0, 0)
        desc_row.addWidget(desc)
        bv.addLayout(desc_row)

        # ── 모드 선택 ──────────────────────────────────
        mode_row = QtWidgets.QHBoxLayout()
        mode_row.setContentsMargins(0, 8, 0, 8)
        mode_row.setSpacing(40)
        rb_selection = QtWidgets.QRadioButton(tr("현재 선택 사용"))
        rb_manual = QtWidgets.QRadioButton(tr("이름 직접 입력"))
        rb_selection.setChecked(True)
        mode_row.addWidget(rb_selection)
        mode_row.addWidget(rb_manual)
        mode_row.addStretch()
        bv.addLayout(mode_row)

        def _sep():
            f = QtWidgets.QFrame()
            f.setFrameShape(QtWidgets.QFrame.HLine)
            f.setStyleSheet("QFrame{color:#3a3a3a;background:#3a3a3a;}")
            return f

        bv.addWidget(_sep())

        # ── 동적 이름 입력 영역 (이름 직접 입력 모드일 때만 표시) ──
        dyn_widget = QtWidgets.QWidget()
        dyn_v = QtWidgets.QVBoxLayout(dyn_widget)
        dyn_v.setContentsMargins(-72, 4, 0, 4)
        dyn_v.setSpacing(5)

        count_row = QtWidgets.QHBoxLayout()
        count_row.setContentsMargins(0, 0, 0, 0)
        count_row.setSpacing(10)
        count_lbl = QtWidgets.QLabel(tr("뼈 개수"))
        count_spin = QtWidgets.QSpinBox()
        count_spin.setRange(1, 20)
        count_spin.setValue(1)
        count_spin.setFixedWidth(70)
        count_row.addWidget(count_lbl)
        count_row.addWidget(count_spin)
        count_row.addStretch()
        dyn_v.addLayout(count_row)

        field_container = QtWidgets.QWidget()
        field_layout = QtWidgets.QVBoxLayout(field_container)
        field_layout.setContentsMargins(0, 0, 0, 0)
        field_layout.setSpacing(2)
        dyn_v.addWidget(field_container)

        _entry_rows = []  # [(prefix_edit, start_spin, end_spin), ...]
        _first_p_lbl = {"ref": None}

        def _rebuild_fields():
            # 기존 행 제거
            while field_layout.count():
                item = field_layout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
            _entry_rows.clear()

            for i in range(count_spin.value()):
                row = QtWidgets.QHBoxLayout()
                row.setContentsMargins(0, 0, 0, 0)
                row.setSpacing(10)
                p_lbl = QtWidgets.QLabel(tr("뼈 이름"))
                if i == 0:
                    _first_p_lbl["ref"] = p_lbl
                prefix_edit = QtWidgets.QLineEdit("L_Pinky_")
                prefix_edit.setFixedWidth(110)
                s_lbl = QtWidgets.QLabel(tr("시작 번호"))
                start_spin = QtWidgets.QSpinBox()
                start_spin.setRange(0, 999)
                start_spin.setValue(1)
                start_spin.setFixedWidth(55)
                e_lbl = QtWidgets.QLabel(tr("끝 번호"))
                end_spin = QtWidgets.QSpinBox()
                end_spin.setRange(0, 999)
                end_spin.setValue(3)
                end_spin.setFixedWidth(55)
                row.addWidget(p_lbl)
                row.addWidget(prefix_edit)
                row.addWidget(s_lbl)
                row.addWidget(start_spin)
                row.addWidget(e_lbl)
                row.addWidget(end_spin)
                row.addStretch()
                row_w = QtWidgets.QWidget()
                row_w.setLayout(row)
                field_layout.addWidget(row_w)
                _entry_rows.append((prefix_edit, start_spin, end_spin))

            # "뼈 개수"/"뼈 이름" 두 라벨을 세로로 줄 맞추되, 둘 중
            # 더 넓은 쪽 기준으로 맞춘다 — 한쪽 sizeHint에만 맞추면
            # (예전엔 count_lbl을 p_lbl 폭에 맞췄음) 글자 수가 같아도
            # 실제 자형 폭이 달라서 더 넓은 쪽 텍스트가 잘릴 수 있다.
            # sizeHint() 대신 QFontMetrics로 직접 재는 이유 — count_lbl은
            # 이전 호출에서 이미 setFixedWidth가 걸려있을 수 있어서,
            # 그 상태의 sizeHint를 재측정하면 부정확할 수 있다.
            if _first_p_lbl["ref"] is not None:
                _count_w = QtGui.QFontMetrics(count_lbl.font()) \
                    .horizontalAdvance(count_lbl.text())
                _p_lbl_ref = _first_p_lbl["ref"]
                _p_w = QtGui.QFontMetrics(_p_lbl_ref.font()) \
                    .horizontalAdvance(_p_lbl_ref.text())
                _common_w = max(_count_w, _p_w) + 6  # 여유분(정밀 측정 오차 대비)
                _lbl_w(count_lbl, _common_w)
                _lbl_w(_p_lbl_ref, _common_w)

        count_spin.valueChanged.connect(lambda _v: _rebuild_fields())
        _rebuild_fields()
        bv.addWidget(dyn_widget)

        dyn_sep = _sep()
        bv.addWidget(dyn_sep)

        def _refresh_mode_visibility():
            dyn_widget.setVisible(rb_manual.isChecked())
            dyn_sep.setVisible(rb_manual.isChecked())

        rb_manual.toggled.connect(lambda _c: _refresh_mode_visibility())
        _refresh_mode_visibility()

        # ── 축별 설정 ──────────────────────────────────
        axis_row = QtWidgets.QHBoxLayout()
        # QCheckBox(text)는 체크박스 사각형(대략 14px)+간격만큼 텍스트가
        # 뒤로 밀려서 시작한다 — 뼈 이름/시작 번호/끝 번호(텍스트가
        # 바로 시작)랑 시작 위치를 맞추려고 왼쪽 여백을 그만큼 당긴다.
        axis_row.setContentsMargins(-18, 4, 0, 4)
        axis_row.setSpacing(24)
        _axis_widgets = {}
        for _axis in ("X", "Y", "Z"):
            col = QtWidgets.QVBoxLayout()
            col.setSpacing(4)
            chk = QtWidgets.QCheckBox(f"Rotate {_axis}")
            chk.setChecked(True)
            val = QtWidgets.QDoubleSpinBox()
            val.setRange(-360.0, 360.0)
            val.setDecimals(3)
            val.setValue(0.0)
            val.setButtonSymbols(QtWidgets.QAbstractSpinBox.NoButtons)
            col.addWidget(chk)
            col.addWidget(val)
            col_w = QtWidgets.QWidget()
            col_w.setLayout(col)
            axis_row.addWidget(col_w)
            _axis_widgets[_axis] = (chk, val)
        axis_row.addStretch()
        bv.addLayout(axis_row)

        # ── 적용 버튼 ──────────────────────────────────
        apply_btn = QtWidgets.QPushButton(tr("Preferred Angle 적용"))
        apply_btn.setFixedHeight(34)
        apply_btn.setStyleSheet(
            "QPushButton{background:#1a2a3a;border:1px solid #2a4a6a;"
            "border-radius:3px;color:#5599cc;font-size:12px;}"
            "QPushButton:hover{background:#243a50;}"
        )

        def _on_apply():
            import maya.cmds as cmds

            # 1. 대상 조인트 수집
            targets = []
            if rb_manual.isChecked():
                for prefix_edit, start_spin, end_spin in _entry_rows:
                    prefix = prefix_edit.text().strip()
                    if not prefix:
                        continue
                    for i in range(start_spin.value(), end_spin.value() + 1):
                        name = f"{prefix}{i}"
                        if cmds.objExists(name):
                            targets.append(name)
            else:
                targets = cmds.ls(selection=True, type="joint") or []

            if not targets:
                self._log(tr("Preferred Angle: 대상 조인트를 찾지 못했습니다."))
                return

            # 2. 적용
            applied = 0
            for jnt in targets:
                if cmds.nodeType(jnt) != "joint":
                    continue
                for _axis in ("X", "Y", "Z"):
                    chk, val = _axis_widgets[_axis]
                    if chk.isChecked():
                        cmds.setAttr(f"{jnt}.preferredAngle{_axis}", val.value())
                applied += 1

            self._log(tr("Preferred Angle 적용 완료 — {p0}개 조인트", p0=applied))

        apply_btn.clicked.connect(_on_apply)
        bv.addWidget(apply_btn)

        self._add_script_viewer(bv, _PREFERRED_ANGLE_ORIGINAL_SCRIPT, desc_row)

        return outer

    def _make_rotate_to_orient_section(self) -> QtWidgets.QFrame:
        """Rotate To Orient Manager — 선택한 조인트의 Rotate 값을
        Joint Orient로 전송하고 Rotate를 0으로 초기화한다(원본:
        makeIdentity -apply true -t 0 -r 1 -s 0 -pn 1). 구조가
        단순해서(모드 분기 없이 그냥 실행) 헤더의 "▶" 빠른 실행
        버튼으로 펼치지 않고도 바로 실행할 수 있게 한다."""

        def _run_rotate_to_orient():
            import maya.cmds as cmds
            sel = cmds.ls(selection=True) or []
            if not sel:
                self._log(tr("Rotate To Orient: 선택된 조인트가 없습니다."))
                return
            applied = 0
            for jnt in sel:
                try:
                    cmds.makeIdentity(jnt, apply=True, translate=False,
                                       rotate=True, scale=False,
                                       normal=False, preserveNormals=True)
                    applied += 1
                except Exception as e:
                    self._log(tr("Rotate To Orient: {p0} 실패 — {p1}", p0=jnt, p1=e))
            self._log(tr("Rotate To Orient 적용 완료 — {p0}개 조인트", p0=applied))

        outer, bv = self._make_header_bar_frame(
            "Rotate To Orient Manager", expanded=False,
            quick_action=lambda: _run_rotate_to_orient(),
            quick_action_tooltip=tr("선택한 조인트의 Rotate → Orient 전송(펼치지 않고 바로 실행)"),
        )

        desc = QtWidgets.QLabel(
            tr("선택한 조인트의 Rotate 값을 Joint Orient로 전송하고 Rotate는 0으로 초기화합니다.")
        )
        desc.setStyleSheet("color:#cccccc;font-size:12px;")
        desc.setMinimumWidth(0)
        desc_row = QtWidgets.QHBoxLayout()
        desc_row.setContentsMargins(0, 0, 0, 0)
        desc_row.addWidget(desc)
        bv.addLayout(desc_row)

        apply_btn = QtWidgets.QPushButton(tr("Rotate → Orient 적용"))
        apply_btn.setFixedHeight(34)
        apply_btn.setStyleSheet(
            "QPushButton{background:#1a2a3a;border:1px solid #2a4a6a;"
            "border-radius:3px;color:#5599cc;font-size:12px;}"
            "QPushButton:hover{background:#243a50;}"
        )
        apply_btn.clicked.connect(_run_rotate_to_orient)
        bv.addWidget(apply_btn)

        self._add_script_viewer(bv, _ROTATE_TO_ORIENT_ORIGINAL_SCRIPT, desc_row)

        return outer

    def _make_lra_toggle_section(self) -> QtWidgets.QFrame:
        """LRA Toggle Manager — 선택한 조인트들의 LRA(Local Rotation
        Axis) 표시를 토글한다(원본: displayLocalAxis 값 반전). Rotate
        To Orient Manager와 동일한 비옵션 구조 — 헤더의 "▶" 빠른 실행
        버튼으로 펼치지 않고도 바로 실행할 수 있게 한다."""

        def _run_lra_toggle():
            import maya.cmds as cmds
            sel = cmds.ls(selection=True) or []
            if not sel:
                self._log(tr("LRA Toggle: 선택된 조인트가 없습니다."))
                return
            applied = 0
            for jnt in sel:
                try:
                    state = cmds.getAttr(f"{jnt}.displayLocalAxis")
                    cmds.setAttr(f"{jnt}.displayLocalAxis", not state)
                    applied += 1
                except Exception as e:
                    self._log(tr("LRA Toggle: {p0} 실패 — {p1}", p0=jnt, p1=e))
            self._log(tr("LRA Toggle 완료 — {p0}개 조인트", p0=applied))

        outer, bv = self._make_header_bar_frame(
            "LRA Toggle Manager", expanded=False,
            quick_action=lambda: _run_lra_toggle(),
            quick_action_tooltip=tr("선택한 조인트의 LRA 표시 토글(펼치지 않고 바로 실행)"),
        )

        desc = QtWidgets.QLabel(
            tr("선택한 조인트들의 Local Rotation Axis 표시 여부를 토글합니다.")
        )
        desc.setStyleSheet("color:#cccccc;font-size:12px;")
        desc.setMinimumWidth(0)
        desc_row = QtWidgets.QHBoxLayout()
        desc_row.setContentsMargins(0, 0, 0, 0)
        desc_row.addWidget(desc)
        bv.addLayout(desc_row)

        apply_btn = QtWidgets.QPushButton(tr("LRA 표시 토글"))
        apply_btn.setFixedHeight(34)
        apply_btn.setStyleSheet(
            "QPushButton{background:#1a2a3a;border:1px solid #2a4a6a;"
            "border-radius:3px;color:#5599cc;font-size:12px;}"
            "QPushButton:hover{background:#243a50;}"
        )
        apply_btn.clicked.connect(_run_lra_toggle)
        bv.addWidget(apply_btn)

        self._add_script_viewer(bv, _LRA_TOGGLE_ORIGINAL_SCRIPT, desc_row)

        return outer

    def _make_joint_filter_section(self) -> QtWidgets.QFrame:
        """Joint Filter Manager — 선택한 최상위 오브젝트의 하위
        계층에서 조인트만 필터링해서 재선택한다(원본: ls -dag -type
        joint). LRA Toggle Manager와 동일한 비옵션 구조 — 헤더의
        "▶" 빠른 실행 버튼으로 펼치지 않고도 바로 실행할 수 있게 한다."""

        def _run_joint_filter():
            import maya.cmds as cmds
            sel = cmds.ls(selection=True) or []
            if not sel:
                self._log(tr("Joint Filter: 먼저 탐색을 시작할 최상위 부모를 선택해 주십시오."))
                return
            joints_only = cmds.ls(sel, dagObjects=True, type="joint") or []
            if not joints_only:
                self._log(tr("Joint Filter: 선택한 계층 구조 아래에 조인트가 없습니다."))
                return
            cmds.select(joints_only, replace=True)
            self._log(tr("Joint Filter 완료 — {p0}개 조인트만 선택됨", p0=len(joints_only)))

        outer, bv = self._make_header_bar_frame(
            "Joint Filter Manager", expanded=False,
            quick_action=lambda: _run_joint_filter(),
            quick_action_tooltip=tr("계층 구조 안에서 조인트만 재선택(펼치지 않고 바로 실행)"),
        )

        desc = QtWidgets.QLabel(
            tr("선택한 오브젝트의 하위 계층에서 조인트만 필터링해서 재선택합니다.")
        )
        desc.setStyleSheet("color:#cccccc;font-size:12px;")
        desc.setMinimumWidth(0)
        desc_row = QtWidgets.QHBoxLayout()
        desc_row.setContentsMargins(0, 0, 0, 0)
        desc_row.addWidget(desc)
        bv.addLayout(desc_row)

        apply_btn = QtWidgets.QPushButton(tr("조인트만 선택"))
        apply_btn.setFixedHeight(34)
        apply_btn.setStyleSheet(
            "QPushButton{background:#1a2a3a;border:1px solid #2a4a6a;"
            "border-radius:3px;color:#5599cc;font-size:12px;}"
            "QPushButton:hover{background:#243a50;}"
        )
        apply_btn.clicked.connect(_run_joint_filter)
        bv.addWidget(apply_btn)

        self._add_script_viewer(bv, _JOINT_FILTER_ORIGINAL_SCRIPT, desc_row)

        return outer

    def _make_blendshape_suffix_section(self) -> QtWidgets.QFrame:
        """BlendShape Suffix Manager — 선택한 블렌드 쉐이프 노드(또는
        그 메쉬)의 타겟 이름 중 "Shape"로 끝나는 것들의 접미사를
        제거한다. 언리얼로 넘기거나 다른 사람에게 마야 파일을 넘길 때
        불필요한 "Shape" 접미사가 혼란을 주는 걸 방지하는 용도.
        Joint Filter Manager와 동일한 비옵션 구조 — 헤더의 "▶" 빠른
        실행 버튼으로 펼치지 않고도 바로 실행할 수 있게 한다."""

        def _run_blendshape_suffix():
            import maya.cmds as cmds
            sel = cmds.ls(selection=True) or []
            if not sel:
                self._log(tr("BlendShape Suffix: 블렌드 쉐이프 노드나 해당 메쉬를 선택해 주십시오."))
                return

            bs_node = ""
            if cmds.nodeType(sel[0]) == "blendShape":
                bs_node = sel[0]
            else:
                history = cmds.listHistory(sel[0]) or []
                for node in history:
                    if cmds.nodeType(node) == "blendShape":
                        bs_node = node
                        break

            if not bs_node:
                self._log(tr("BlendShape Suffix: 선택한 오브젝트에서 블렌드 쉐이프 노드를 찾지 못했습니다."))
                return

            aliases = cmds.aliasAttr(bs_node, query=True) or []
            count = 0
            # aliasAttr는 [별명, 실제속성, 별명, 실제속성...] 형태로 반환됨
            for i in range(0, len(aliases), 2):
                target_name = aliases[i]
                actual_attr = aliases[i + 1]
                if target_name.endswith("Shape"):
                    new_name = target_name[:-5]
                    cmds.aliasAttr(new_name, f"{bs_node}.{actual_attr}")
                    count += 1

            self._log(tr("BlendShape Suffix 정리 완료 — {p0}개 타겟에서 'Shape' 제거", p0=count))

        outer, bv = self._make_header_bar_frame(
            "BlendShape Suffix Manager", expanded=False,
            quick_action=lambda: _run_blendshape_suffix(),
            quick_action_tooltip=tr("블렌드 쉐이프 타겟의 'Shape' 접미사 제거(펼치지 않고 바로 실행)"),
        )

        desc = QtWidgets.QLabel(
            tr("선택한 블렌드 쉐이프(또는 메쉬)의 타겟 이름에서 'Shape' 접미사를 제거합니다.")
        )
        desc.setStyleSheet("color:#cccccc;font-size:12px;")
        desc.setMinimumWidth(0)
        desc_row = QtWidgets.QHBoxLayout()
        desc_row.setContentsMargins(0, 0, 0, 0)
        desc_row.addWidget(desc)
        bv.addLayout(desc_row)

        apply_btn = QtWidgets.QPushButton(tr("Shape 접미사 제거"))
        apply_btn.setFixedHeight(34)
        apply_btn.setStyleSheet(
            "QPushButton{background:#1a2a3a;border:1px solid #2a4a6a;"
            "border-radius:3px;color:#5599cc;font-size:12px;}"
            "QPushButton:hover{background:#243a50;}"
        )
        apply_btn.clicked.connect(_run_blendshape_suffix)
        bv.addWidget(apply_btn)

        self._add_script_viewer(bv, _BLENDSHAPE_SUFFIX_ORIGINAL_SCRIPT, desc_row)

        return outer

    def _make_blendshape_connection_transfer_section(self) -> QtWidgets.QFrame:
        """BlendShape Connection Transfer Manager — 메시가 바뀌어서
        블렌드 쉐이프 노드를 새로 만들었을 때, 원본 노드에 연결돼
        있던 컨트롤러 커넥션을 새 타겟 노드로 그대로 이전한다.
        "기존 연결 해제" 옵션이 있어서 Preferred Angle Manager와
        동일한 옵션형 구조 — 헤더에 "▶" 빠른 실행 버튼은 없다
        (체크박스 상태를 확인하고 눌러야 하는 도구라서).

        선택 순서: 원본 블렌드 쉐이프 노드 → 타겟(새) 블렌드 쉐이프
        노드, 순서대로 두 개 선택 후 실행."""

        def _run_connection_transfer():
            import maya.cmds as cmds
            sel = cmds.ls(selection=True) or []
            if len(sel) != 2:
                self._log(
                    tr("BlendShape Connection Transfer: 원본 블렌드 쉐이프 노드와 "
                    "타겟 블렌드 쉐이프 노드, 딱 두 개를 순서대로 선택해 주십시오."))
                return

            source_node, target_node = sel[0], sel[1]
            disconnect_old = chk_disconnect.isChecked()

            try:
                targets = cmds.listAttr(f"{source_node}.weight", multi=True) or []
            except Exception as e:
                self._log(tr("BlendShape Connection Transfer: weight 속성을 찾지 못함 — {p0}", p0=e))
                return

            count = 0
            for target in targets:
                source_attr = f"{source_node}.{target}"
                conn = cmds.listConnections(
                    source_attr, source=True, destination=False, plugs=True) or []
                if not conn:
                    continue

                target_attr = f"{target_node}.{target}"
                try:
                    cmds.connectAttr(conn[0], target_attr, force=True)
                except Exception:
                    self._log(tr("BlendShape Connection Transfer: {p0} 연결 실패 — 건너뜀", p0=target_attr))
                    continue

                if disconnect_old:
                    try:
                        cmds.disconnectAttr(conn[0], source_attr)
                    except Exception:
                        pass
                count += 1

            self._log(tr("BlendShape Connection Transfer 완료 — {p0}개 커넥션 처리됨", p0=count))

        outer, bv = self._make_header_bar_frame(
            "BlendShape Connection Transfer Manager", expanded=False,
        )

        # 두 설명 라벨을 하나의 블록(desc_block)으로 묶어서 내부
        # spacing을 0으로 만든다 — bv 자체의 spacing(4px)은 "형제
        # 위젯들 사이"에만 적용되는 거라, 각 라벨을 따로 bv에 넣으면
        # 그 gap을 줄일 수 없다. 대신 이렇게 하나의 컨테이너로 묶어서
        # bv 입장에서는 "아이템 하나"로 보이게 하면, 내부 두 줄은
        # 붙어서 한 문단처럼 보이고, 바깥(체크박스와의 사이)은 이
        # 블록의 아래쪽 margin으로 넉넉하게 띄울 수 있다.
        desc_block = QtWidgets.QWidget()
        desc_block_v = QtWidgets.QVBoxLayout(desc_block)
        desc_block_v.setContentsMargins(0, 0, 0, 12)  # 아래쪽만 넉넉하게(+bv spacing 4 = 16px)
        desc_block_v.setSpacing(0)  # 두 라벨 사이는 붙여서 한 문단처럼

        desc = QtWidgets.QLabel(tr("원본 블렌드 쉐이프의 연결을 새로운 타겟 블렌드 쉐이프로 이전합니다."))
        desc.setStyleSheet("color:#cccccc;font-size:12px;")
        desc.setMinimumWidth(0)
        desc_row = QtWidgets.QHBoxLayout()
        desc_row.setContentsMargins(0, 0, 0, 0)
        desc_row.addWidget(desc)
        desc_block_v.addLayout(desc_row)

        desc2 = QtWidgets.QLabel(
            tr("선택 순서 : 원본 → 타겟  / 블렌드 쉐이프 내 이름이 동일해야 작동합니다."))
        desc2.setStyleSheet("color:#cccccc;font-size:12px;")
        desc2.setMinimumWidth(0)
        desc_block_v.addWidget(desc2)

        bv.addWidget(desc_block)

        chk_wrap = QtWidgets.QWidget()
        chk_v = QtWidgets.QVBoxLayout(chk_wrap)
        chk_v.setContentsMargins(0, 0, 0, 12)  # 아래쪽만 넉넉하게(+bv spacing 4 = 16px)
        chk_disconnect = QtWidgets.QCheckBox(tr("기존 연결 해제"))
        chk_disconnect.setChecked(True)
        chk_disconnect.setStyleSheet("color:#cccccc;font-size:12px;")
        chk_v.addWidget(chk_disconnect)
        bv.addWidget(chk_wrap)

        apply_btn = QtWidgets.QPushButton(tr("연결 이전 적용"))
        apply_btn.setFixedHeight(34)
        apply_btn.setStyleSheet(
            "QPushButton{background:#1a2a3a;border:1px solid #2a4a6a;"
            "border-radius:3px;color:#5599cc;font-size:12px;}"
            "QPushButton:hover{background:#243a50;}"
        )
        apply_btn.clicked.connect(_run_connection_transfer)
        bv.addWidget(apply_btn)

        self._add_script_viewer(
            bv, _BLENDSHAPE_CONNECTION_TRANSFER_ORIGINAL_SCRIPT, desc_row)

        return outer

    def _make_chain_parent_section(self) -> QtWidgets.QFrame:
        """Chain Parent Manager — 선택한 순서 그대로, 뒤에 선택한
        것을 바로 앞서 선택한 것의 자식으로 차례차례 붙인다(원본:
        parent $sel[i] $sel[i-1] 순회). Joint Filter Manager와 동일한
        비옵션 구조 — 헤더의 "▶" 빠른 실행 버튼으로 펼치지 않고도
        바로 실행할 수 있게 한다."""

        def _run_chain_parent():
            import maya.cmds as cmds
            sel = cmds.ls(selection=True) or []
            if len(sel) < 2:
                self._log(tr("Chain Parent: 자식화할 노드를 순서대로 2개 이상 선택해 주십시오."))
                return
            applied = 0
            for i in range(1, len(sel)):
                try:
                    cmds.parent(sel[i], sel[i - 1])
                    applied += 1
                except Exception as e:
                    self._log(tr("Chain Parent: {p0} → {p1} 실패 — {p2}", p0=sel[i], p1=sel[i-1], p2=e))
            self._log(tr("Chain Parent 완료 — {p0}개 자식화됨", p0=applied))

        outer, bv = self._make_header_bar_frame(
            "Chain Parent Manager", expanded=False,
            quick_action=lambda: _run_chain_parent(),
            quick_action_tooltip=tr("선택 순서대로 차례차례 자식화(펼치지 않고 바로 실행)"),
        )

        desc = QtWidgets.QLabel(
            tr("선택한 순서 그대로, 차례차례 자식화합니다.")
        )
        desc.setStyleSheet("color:#cccccc;font-size:12px;")
        desc.setMinimumWidth(0)
        desc_row = QtWidgets.QHBoxLayout()
        desc_row.setContentsMargins(0, 0, 0, 0)
        desc_row.addWidget(desc)
        bv.addLayout(desc_row)

        apply_btn = QtWidgets.QPushButton(tr("순서대로 자식화"))
        apply_btn.setFixedHeight(34)
        apply_btn.setStyleSheet(
            "QPushButton{background:#1a2a3a;border:1px solid #2a4a6a;"
            "border-radius:3px;color:#5599cc;font-size:12px;}"
            "QPushButton:hover{background:#243a50;}"
        )
        apply_btn.clicked.connect(_run_chain_parent)
        bv.addWidget(apply_btn)

        self._add_script_viewer(bv, _CHAIN_PARENT_ORIGINAL_SCRIPT, desc_row)

        return outer

    def _make_flatten_parent_section(self) -> QtWidgets.QFrame:
        """Flatten Parent Manager — 선택한 로케이터/노드들 중 첫 번째
        것의 부모를 기준으로 삼아, 나머지 전부를 그 부모 아래 직속
        형제로 재배치(평탄화)한다(원본: listRelatives -parent 기준
        재배치). Chain Parent Manager와 반대 개념 — 여러 개를 하나의
        부모 밑으로 평탄화. 동일한 비옵션 구조 — 헤더의 "▶" 빠른
        실행 버튼으로 펼치지 않고도 바로 실행할 수 있게 한다."""

        def _run_flatten_parent():
            import maya.cmds as cmds
            sel = cmds.ls(selection=True) or []
            if not sel:
                self._log(tr("Flatten Parent: 평탄화할 노드들을 먼저 선택해 주십시오."))
                return

            parent_of_first = cmds.listRelatives(sel[0], parent=True) or []
            if not parent_of_first:
                self._log(tr("Flatten Parent: 선택한 첫 번째 노드에 부모가 존재하지 않습니다."))
                return
            target_parent = parent_of_first[0]

            applied = 0
            for node in sel:
                current_parent = cmds.listRelatives(node, parent=True) or []
                current = current_parent[0] if current_parent else None
                if current != target_parent:
                    try:
                        cmds.parent(node, target_parent)
                        applied += 1
                    except Exception as e:
                        self._log(tr("Flatten Parent: {p0} 실패 — {p1}", p0=node, p1=e))

            self._log(tr("Flatten Parent 완료 — [{p0}] 아래로 {p1}개 재배치됨", p0=target_parent, p1=applied))

        outer, bv = self._make_header_bar_frame(
            "Flatten Parent Manager", expanded=False,
            quick_action=lambda: _run_flatten_parent(),
            quick_action_tooltip=tr("첫 번째 노드의 부모 기준으로 전부 재배치(펼치지 않고 바로 실행)"),
        )

        desc = QtWidgets.QLabel(
            tr("첫 번째로 선택한 노드의 부모를 기준으로, 전부 그 아래 형제로 재배치합니다.")
        )
        desc.setStyleSheet("color:#cccccc;font-size:12px;")
        desc.setMinimumWidth(0)
        desc_row = QtWidgets.QHBoxLayout()
        desc_row.setContentsMargins(0, 0, 0, 0)
        desc_row.addWidget(desc)
        bv.addLayout(desc_row)

        apply_btn = QtWidgets.QPushButton(tr("부모 기준 평탄화"))
        apply_btn.setFixedHeight(34)
        apply_btn.setStyleSheet(
            "QPushButton{background:#1a2a3a;border:1px solid #2a4a6a;"
            "border-radius:3px;color:#5599cc;font-size:12px;}"
            "QPushButton:hover{background:#243a50;}"
        )
        apply_btn.clicked.connect(_run_flatten_parent)
        bv.addWidget(apply_btn)

        self._add_script_viewer(bv, _FLATTEN_PARENT_ORIGINAL_SCRIPT, desc_row)

        return outer

    def _make_inverse_scale_repair_section(self) -> QtWidgets.QFrame:
        """Inverse Scale Repair Manager — 끊어졌거나 엉뚱한 곳에
        연결된 .inverseScale을 부모 조인트의 .scale에 강제(-f)로
        재연결한다. 선택한 게 있으면 그 하위 계층만, 없으면 씬 전체
        조인트를 대상으로 한다(원본: connectAttr -f 강제 재연결).

        Skeleton Analyzer의 "Inverse Scale 분석"(진단만, 안 고침)과
        짝을 이루는 실제 복구 도구 — 그쪽은 문제를 찾아서 보여주기만
        하고, 이 도구가 실제로 고친다. Flatten Parent Manager와
        동일한 비옵션 구조 — 헤더의 "▶" 빠른 실행 버튼으로 펼치지
        않고도 바로 실행할 수 있게 한다."""

        def _run_inverse_scale_repair():
            import maya.cmds as cmds
            sel = cmds.ls(selection=True) or []
            if sel:
                target_joints = cmds.ls(sel, dagObjects=True, type="joint") or []
            else:
                target_joints = cmds.ls(type="joint") or []
                self._log(tr("Inverse Scale Repair: 선택된 오브젝트가 없어 씬 전체의 조인트를 검사합니다."))

            fixed_count = 0
            for jnt in target_joints:
                parents = cmds.listRelatives(jnt, parent=True) or []
                if not parents:
                    continue
                parent = parents[0]
                if cmds.nodeType(parent) != "joint":
                    continue

                expected_plug = f"{parent}.scale"
                target_plug = f"{jnt}.inverseScale"
                conn = cmds.listConnections(
                    target_plug, source=True, destination=False, plugs=True) or []

                needs_connection = not (conn and conn[0] == expected_plug)
                if needs_connection:
                    try:
                        cmds.connectAttr(expected_plug, target_plug, force=True)
                        fixed_count += 1
                    except Exception:
                        pass

            self._log(tr("Inverse Scale Repair 완료 — {p0}개 연결 복구됨", p0=fixed_count))

        outer, bv = self._make_header_bar_frame(
            "Inverse Scale Repair Manager", expanded=False,
            quick_action=lambda: _run_inverse_scale_repair(),
            quick_action_tooltip=tr("끊어진 inverseScale 강제 재연결(펼치지 않고 바로 실행)"),
        )

        desc = QtWidgets.QLabel(
            tr("연결이 끊어졌거나 잘못 연결된 inverseScale을 부모 조인트 기준으로 재연결합니다.")
        )
        desc.setStyleSheet("color:#cccccc;font-size:12px;")
        desc.setMinimumWidth(0)
        desc_row = QtWidgets.QHBoxLayout()
        desc_row.setContentsMargins(0, 0, 0, 0)
        desc_row.addWidget(desc)
        bv.addLayout(desc_row)

        apply_btn = QtWidgets.QPushButton(tr("Inverse Scale 복구"))
        apply_btn.setFixedHeight(34)
        apply_btn.setStyleSheet(
            "QPushButton{background:#1a2a3a;border:1px solid #2a4a6a;"
            "border-radius:3px;color:#5599cc;font-size:12px;}"
            "QPushButton:hover{background:#243a50;}"
        )
        apply_btn.clicked.connect(_run_inverse_scale_repair)
        bv.addWidget(apply_btn)

        self._add_script_viewer(bv, _INVERSE_SCALE_REPAIR_ORIGINAL_SCRIPT, desc_row)

        return outer

    def _make_hierarchy_dump_section(self) -> QtWidgets.QFrame:
        """Hierarchy Dump Manager — 선택한 최상위 조인트부터 전체
        스켈레톤 계층 구조를 들여쓰기된 텍스트 트리로 뽑아낸다.
        Claude한테 스켈레톤 구조를 보여줄 때 복사-붙여넣기용으로
        쓰기 좋게 만든 도구. Preferred Angle Manager와 동일한 옵션형
        구조(체크박스 2개) — 헤더에 "▶"는 없다.

        다른 도구들과 달리 실행 결과 자체가 "복사해서 쓸 텍스트"라,
        로그로만 남기지 않고 결과 텍스트 박스에도 채워서 보여준다."""

        def _run_hierarchy_dump():
            import maya.cmds as cmds
            sel = cmds.ls(selection=True, long=True) or []
            if not sel:
                self._log(tr("Hierarchy Dump: 먼저 최상위 뼈를 선택해 주십시오."))
                return
            root = sel[0]
            if not cmds.objExists(root):
                self._log(tr("Hierarchy Dump: 선택한 노드가 씬에 없습니다 — {p0}", p0=root))
                return

            joints_only = chk_joints_only.isChecked()
            show_type = chk_show_type.isChecked()
            lines = []

            def _walk(node, depth):
                node_type = cmds.nodeType(node)
                if joints_only and node_type != "joint":
                    children = cmds.listRelatives(node, children=True, fullPath=True) or []
                    for c in children:
                        _walk(c, depth)
                    return
                short = node.split("|")[-1]
                prefix = "    " * depth + ("└─ " if depth > 0 else "")
                suffix = f"  [{node_type}]" if show_type else ""
                lines.append(f"{prefix}{short}{suffix}")
                children = cmds.listRelatives(node, children=True, fullPath=True) or []
                for c in children:
                    _walk(c, depth + 1)

            _walk(root, 0)
            text = "\n".join(lines)
            result_text.setPlainText(text)
            # 스크립트 뷰어와 동일하게, Qt가 실제로 계산한 문서 높이를
            # 직접 물어본다.
            _doc_h = result_text.document().size().height()
            result_text.setFixedHeight(int(_doc_h) + 2 * result_text.frameWidth() + 4)
            result_text.setVisible(True)
            self._log(tr("Hierarchy Dump 완료 — {p0}개 노드 (루트: {p1})", p0=len(lines), p1=root.split('|')[-1]))

        outer, bv = self._make_header_bar_frame(
            "Hierarchy Export Manager", expanded=False,
        )

        desc = QtWidgets.QLabel(
            tr("선택한 최상위 조인트부터 전체 계층 구조를 텍스트 트리로 출력합니다.")
        )
        desc.setStyleSheet("color:#cccccc;font-size:12px;")
        desc.setMinimumWidth(0)
        desc_row = QtWidgets.QHBoxLayout()
        desc_row.setContentsMargins(0, 0, 0, 0)
        desc_row.addWidget(desc)
        bv.addLayout(desc_row)

        chk1_wrap = QtWidgets.QWidget()
        chk1_v = QtWidgets.QVBoxLayout(chk1_wrap)
        chk1_v.setContentsMargins(0, 0, 0, 0)  # 다음 체크박스와는 bv 기본 spacing(4px)만
        chk_joints_only = QtWidgets.QCheckBox(tr("조인트만 표시"))
        chk_joints_only.setChecked(True)
        chk_joints_only.setStyleSheet("color:#cccccc;font-size:12px;")
        chk1_v.addWidget(chk_joints_only)
        bv.addWidget(chk1_wrap)

        chk2_wrap = QtWidgets.QWidget()
        chk2_v = QtWidgets.QVBoxLayout(chk2_wrap)
        chk2_v.setContentsMargins(0, 0, 0, 12)  # 아래쪽만 넉넉하게(+bv spacing 4 = 16px)
        chk_show_type = QtWidgets.QCheckBox(tr("노드 타입 표시"))
        chk_show_type.setChecked(False)
        chk_show_type.setStyleSheet("color:#cccccc;font-size:12px;")
        chk2_v.addWidget(chk_show_type)
        bv.addWidget(chk2_wrap)

        apply_btn = QtWidgets.QPushButton(tr("계층 구조 출력"))
        apply_btn.setFixedHeight(34)
        apply_btn.setStyleSheet(
            "QPushButton{background:#1a2a3a;border:1px solid #2a4a6a;"
            "border-radius:3px;color:#5599cc;font-size:12px;}"
            "QPushButton:hover{background:#243a50;}"
        )
        apply_btn.clicked.connect(_run_hierarchy_dump)
        bv.addWidget(apply_btn)

        result_text = QtWidgets.QTextEdit()
        result_text.setReadOnly(True)
        # 스크립트 뷰어와 동일한 이유로 줄바꿈을 끈다 — 논리적 줄
        # 수와 실제 렌더링 줄 수를 항상 일치시켜서, 높이 계산이
        # 정확하게 맞도록.
        result_text.setLineWrapMode(QtWidgets.QTextEdit.NoWrap)
        _result_font = QtGui.QFont("Consolas", 9)
        result_text.setFont(_result_font)
        result_text.setFixedHeight(120)
        result_text.setStyleSheet(
            "QTextEdit{background:#1a1a1a;border:1px solid #2a2a2a;"
            "color:#aaa;font-family:Consolas,monospace;font-size:11px;}"
        )
        result_text.setPlaceholderText(
            tr("위 버튼을 누르면 계층 구조가 여기에 표시됩니다. "
            "전체 선택(Ctrl+A) 후 복사해서 사용해 주십시오.")
        )
        result_text.setVisible(False)
        bv.addWidget(result_text)

        self._add_script_viewer(bv, _HIERARCHY_DUMP_ORIGINAL_SCRIPT, desc_row)

        return outer

    def _make_edge_to_curve_section(self) -> QtWidgets.QFrame:
        """Edge To Curve Manager — 선택한 메쉬(또는 모서리)로 커브 컨트롤을 만든다.
        원본과 달리 기즈모가 메쉬와 같은 위치·방향(컨트롤 하나가 월드 바로 아래에서 메쉬의 피벗·회전 값을 직접 가짐 —
        사용자 지정 컨트롤 셰이프의 원본 월드 널로 쓰기 위해 offset 그룹은 만들지 않는다),
        이어진 모서리는 한 커브로 합치고, 메쉬마다 컨트롤 하나. 계산은 core/curve_utils.py."""

        def _run_edge_to_curve():
            import maya.cmds as cmds
            from ..core import curve_utils as cu
            sel = cmds.ls(selection=True) or []
            targets = cu.collect_mesh_edges(sel) if sel else []
            if not targets:
                self._log(tr("Edge To Curve: 메쉬나 모서리를 먼저 선택해 주십시오."))
                return
            made = []
            cmds.undoInfo(openChunk=True, chunkName="RISO_EdgeToCurve")
            try:
                for mesh, edge_ids in targets:
                    try:
                        ctrl, n = cu.edges_to_curve_ctrl(mesh, edge_ids)
                        made.append(ctrl)
                        self._log(tr("Edge To Curve: {p0} → {p1} (커브 {p2}개)",
                                     p0=mesh.split("|")[-1], p1=ctrl.split("|")[-1], p2=n))
                    except Exception as e:  # noqa: BLE001
                        self._log(tr("Edge To Curve: {p0} 실패 — {p1}", p0=mesh.split("|")[-1], p1=e), "경고")
            finally:
                cmds.undoInfo(closeChunk=True)
            if made:
                cmds.select(made, replace=True)
                self._log(tr("Edge To Curve 완료 — 컨트롤 {p0}개", p0=len(made)))

        outer, bv = self._make_header_bar_frame(
            "Edge To Curve Manager", expanded=False,
            quick_action=lambda: _run_edge_to_curve(),
            quick_action_tooltip=tr("선택한 메쉬·모서리로 커브 컨트롤 만들기(펼치지 않고 바로 실행)"),
        )

        desc = QtWidgets.QLabel(
            tr("선택한 메쉬나 모서리로, 메쉬와 같은 기즈모의 커브 컨트롤을 만듭니다.")
        )
        desc.setStyleSheet("color:#cccccc;font-size:12px;")
        desc.setMinimumWidth(0)
        desc_row = QtWidgets.QHBoxLayout()
        desc_row.setContentsMargins(0, 0, 0, 0)
        desc_row.addWidget(desc)
        bv.addLayout(desc_row)

        apply_btn = QtWidgets.QPushButton(tr("커브 컨트롤 만들기"))
        apply_btn.setFixedHeight(34)
        apply_btn.setStyleSheet(
            "QPushButton{background:#1a2a3a;border:1px solid #2a4a6a;"
            "border-radius:3px;color:#5599cc;font-size:12px;}"
            "QPushButton:hover{background:#243a50;}"
        )
        apply_btn.clicked.connect(_run_edge_to_curve)
        bv.addWidget(apply_btn)

        self._add_script_viewer(bv, _EDGE_TO_CURVE_ORIGINAL_SCRIPT, desc_row)

        return outer

    def _make_curve_width_section(self) -> QtWidgets.QFrame:
        """Curve Width Manager — 선택한 컨트롤(셰이프를 직접 골라도 됨)과 그 아래 모든 커브의
        lineWidth를 입력한 두께로. "기본값으로"는 −1(Maya 환경설정 두께). 계산은 core/curve_utils.py."""

        width_box = QtWidgets.QDoubleSpinBox()
        width_box.setRange(1.0, 10.0)
        width_box.setSingleStep(0.5)
        width_box.setDecimals(1)
        width_box.setValue(3.0)
        width_box.setFixedWidth(80)

        def _run_curve_width(width=None):
            import maya.cmds as cmds
            from ..core import curve_utils as cu
            sel = cmds.ls(selection=True, long=True) or []
            if not sel:
                self._log(tr("Curve Width: 컨트롤을 먼저 선택해 주십시오."))
                return
            w = width_box.value() if width is None else width
            cmds.undoInfo(openChunk=True, chunkName="RISO_CurveWidth")
            try:
                changed, skipped = cu.set_curve_width(sel, w)
            finally:
                cmds.undoInfo(closeChunk=True)
            label = tr("기본값") if w < 0 else "{:g}".format(w)
            self._log(tr("Curve Width: 두께 {p0} → 셰이프 {p1}개", p0=label, p1=changed))
            if skipped:
                self._log(tr("Curve Width: 잠기거나 연결된 셰이프 {p0}개는 건너뜀 — {p1}",
                             p0=len(skipped), p1=", ".join(x.split("|")[-1] for x in skipped[:5])), "경고")
            if not changed and not skipped:
                self._log(tr("Curve Width: 선택 아래에 커브가 없습니다."))

        outer, bv = self._make_header_bar_frame(
            "Curve Width Manager", expanded=False,
            quick_action=lambda: _run_curve_width(),
            quick_action_tooltip=tr("입력한 두께로 바로 적용(펼치지 않고 바로 실행)"),
        )

        desc = QtWidgets.QLabel(tr("선택한 컨트롤과 그 아래 모든 커브의 두께를 바꿉니다."))
        desc.setStyleSheet("color:#cccccc;font-size:12px;")
        desc.setMinimumWidth(0)
        desc_row = QtWidgets.QHBoxLayout()
        desc_row.setContentsMargins(0, 0, 0, 0)
        desc_row.addWidget(desc)
        bv.addLayout(desc_row)

        row = QtWidgets.QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        lbl = QtWidgets.QLabel(tr("두께"))
        lbl.setStyleSheet("color:#cccccc;font-size:12px;")
        row.addWidget(lbl)
        row.addWidget(width_box)
        reset_btn = QtWidgets.QPushButton(tr("기본값으로"))
        reset_btn.setFixedHeight(26)
        reset_btn.clicked.connect(lambda: _run_curve_width(-1.0))
        row.addWidget(reset_btn)
        row.addStretch()
        bv.addLayout(row)

        apply_btn = QtWidgets.QPushButton(tr("두께 적용"))
        apply_btn.setFixedHeight(34)
        apply_btn.setStyleSheet(
            "QPushButton{background:#1a2a3a;border:1px solid #2a4a6a;"
            "border-radius:3px;color:#5599cc;font-size:12px;}"
            "QPushButton:hover{background:#243a50;}"
        )
        apply_btn.clicked.connect(lambda: _run_curve_width())
        bv.addWidget(apply_btn)

        self._add_script_viewer(bv, _CURVE_WIDTH_ORIGINAL_SCRIPT, desc_row)

        return outer

    # ════════════════════════════════════════════════
    #  Skeleton 탭 (기존과 동일)
    # ════════════════════════════════════════════════

    def _make_skeleton_tab(self):
        w = QtWidgets.QWidget()
        outer_v = QtWidgets.QVBoxLayout(w)
        outer_v.setContentsMargins(8, 10, 8, 8)
        outer_v.setSpacing(8)

        row1 = QtWidgets.QHBoxLayout()
        self.root_edit = QtWidgets.QLineEdit()
        self.root_edit.setPlaceholderText(tr("최상위 조인트  (예: root / COG / pelvis / hips …)"))
        self.root_edit.setFixedHeight(28)
        btn_pick = QtWidgets.QPushButton(tr("← 선택"))
        btn_pick.setObjectName("btn_sel")
        btn_pick.setFixedHeight(28); btn_pick.setFixedWidth(64)
        btn_pick.clicked.connect(self._pick_root)
        row1.addWidget(self.root_edit); row1.addWidget(btn_pick)
        outer_v.addLayout(row1)

        btn_row = QtWidgets.QHBoxLayout()
        btn_row.setSpacing(6)
        btn_check = QtWidgets.QPushButton(tr("① 계층 검사"))
        btn_check.setObjectName("btn_check"); btn_check.setFixedHeight(30)
        btn_check.clicked.connect(self._on_check_hierarchy)
        btn_scan = QtWidgets.QPushButton(tr("② 컴포넌트 분석"))
        btn_scan.setObjectName("btn_scan"); btn_scan.setFixedHeight(30)
        btn_scan.clicked.connect(self._on_scan)
        btn_row.addWidget(btn_check); btn_row.addWidget(btn_scan)
        outer_v.addLayout(btn_row)

        # Mixamo 전용 — 계층 검사(①)에서 is_mixamo가 확인될 때만
        # 노출한다(_on_check_hierarchy에서 setVisible 갱신). 메시
        # 삭제/재바인딩까지 포함된 파괴적 작업이라, 컴포넌트 분석
        # (②) 같은 재실행 가능한 흐름에 묶지 않고 사용자가 명시적
        # 으로 눌러야만 실행되는 별도 버튼으로 둔다.
        self.btn_mixamo_orient = QtWidgets.QPushButton(tr("③ Mixamo 오리엔트 초기화"))
        self.btn_mixamo_orient.setObjectName("btn_mixamo_orient")
        self.btn_mixamo_orient.setFixedHeight(30)
        self.btn_mixamo_orient.setVisible(False)
        self.btn_mixamo_orient.clicked.connect(self._on_fix_mixamo_orient)
        outer_v.addWidget(self.btn_mixamo_orient)

        # 플랫폼 리그(Tripo 등) 일반화 버튼 — 플랫폼 리그일 때만 보이고,
        # 일반화가 끝난 뒤에도 남는다(재클릭 시 실행 없이 안내만). 감지
        # 결과와 상태는 아래 계층 박스 맨 위의 Platform 행이 보여준다.
        # Mixamo 버튼/핸들러와는 완전히 별개다.
        self.btn_platform_normalize = QtWidgets.QPushButton("")
        self.btn_platform_normalize.setFixedHeight(30)
        # Mixamo 버튼과 같은 주황 계열(파괴적 작업이라는 걸 같은 색으로 알림)
        self.btn_platform_normalize.setStyleSheet(
            "QPushButton{background:#4a2e1a;border-color:#8a5a2a;color:#ee9955;}"
            "QPushButton:hover{background:#5a3a20;}")
        self.btn_platform_normalize.clicked.connect(self._on_platform_normalize)
        outer_v.addWidget(self.btn_platform_normalize)
        self.btn_platform_normalize.setVisible(False)

        self._hier_grp = QtWidgets.QGroupBox("")
        hier_grp = self._hier_grp
        hier_v = QtWidgets.QVBoxLayout(hier_grp); hier_v.setSpacing(5)

        # Platform 행 — 플랫폼 리그(Tripo 등)일 때만 보인다. 아래 행들을
        # 읽기 위한 맥락(이 리그가 어디서 왔는지 → 그래서 GlobalScale이
        # Armature)이라 맨 위에 둔다. 구조는 GlobalScale 행과 똑같이
        # 점+라벨+필드로 맞추고, 상태는 점 색으로 보여준다(주황=일반화
        # 필요, 초록=완료). 행 전체를 숨겼다 보여야 해서 위젯으로 감싼다.
        self._platform_row = QtWidgets.QWidget()
        _pf_h = QtWidgets.QHBoxLayout(self._platform_row)
        _pf_h.setContentsMargins(0, 0, 0, 0)
        _pf_dot = QtWidgets.QLabel("●"); _pf_dot.setFixedWidth(16)
        _pf_name = QtWidgets.QLabel("Platform:"); _lbl_w(_pf_name, 72)
        # 플랫폼 소스 — 항상 드롭다운이다. 항목은 core/rig_normalizers의
        # 프로파일 레지스트리에서 매번 새로 채우므로, 새 플랫폼은 프로파일
        # 등록만 하면 여기 자동으로 추가된다. 핸들러가 이 값을 읽는다.
        _pf_combo = QtWidgets.QComboBox(); _pf_combo.setFixedHeight(24)
        _pf_combo.currentIndexChanged.connect(self._on_platform_source_changed)
        # 상태(일반화 필요/완료) — 드롭다운 오른쪽의 작은 글자
        _pf_state = QtWidgets.QLabel(""); _pf_state.setMinimumWidth(72)
        _pf_h.addWidget(_pf_dot); _pf_h.addWidget(_pf_name)
        _pf_h.addWidget(_pf_combo, 1); _pf_h.addWidget(_pf_state)
        hier_v.addWidget(self._platform_row)
        self._platform_row.setVisible(False)
        self._platform_dot = _pf_dot
        self._platform_name = _pf_name
        self._platform_combo = _pf_combo
        self._platform_state = _pf_state

        # Game 행 — Platform이 Game Asset일 때만. 게임마다 이름 규칙이 달라서 어떤 게임인지 고른다.
        # ①이 이름으로 알아낸 게임이면 그 값으로 고정(이미 그 규칙으로 정리했으므로).
        self._game_row = QtWidgets.QWidget()
        _gm_h = QtWidgets.QHBoxLayout(self._game_row)
        _gm_h.setContentsMargins(0, 0, 0, 0)
        _gm_dot = QtWidgets.QLabel("●"); _gm_dot.setFixedWidth(16)
        _gm_name = QtWidgets.QLabel("Game:"); _lbl_w(_gm_name, 72)
        _gm_combo = QtWidgets.QComboBox(); _gm_combo.setFixedHeight(24)
        from ..core import game_assets as _ga
        for _gk, _glabel, _gmod in _ga.GAMES:
            _gm_combo.addItem(_glabel, _gk)
        _gm_combo.currentIndexChanged.connect(self._on_platform_source_changed)
        _gm_state = QtWidgets.QLabel(""); _gm_state.setMinimumWidth(72)
        _gm_h.addWidget(_gm_dot); _gm_h.addWidget(_gm_name)
        _gm_h.addWidget(_gm_combo, 1); _gm_h.addWidget(_gm_state)
        hier_v.addWidget(self._game_row)
        self._game_row.setVisible(False)
        self._game_dot = _gm_dot
        self._game_name = _gm_name
        self._game_combo = _gm_combo
        self._game_state = _gm_state

        # GlobalScale 연결 대상 — 포함 여부를 고르는 게 아니라 순수
        # 정보 표시용이라, root/cog/pelvis와 같은 행 구조(체크박스 등)
        # 대신 라벨+값만 있는 단순한 행으로 따로 만든다.
        gs_row = QtWidgets.QHBoxLayout()
        gs_dot = QtWidgets.QLabel("○"); gs_dot.setFixedWidth(16)
        gs_dot.setStyleSheet(f"color:{_HIER_NO};font-size:13px;")
        gs_name = QtWidgets.QLabel("GlobalScale:"); _lbl_w(gs_name, 72)
        gs_name.setStyleSheet(f"color:{_HIER_NO};")
        gs_edit = QtWidgets.QLineEdit(); gs_edit.setReadOnly(True)
        gs_edit.setPlaceholderText(tr("감지 안 됨"))
        gs_edit.setFixedHeight(24)
        gs_edit.setStyleSheet("QLineEdit{background:#1a1a1a;border:1px solid #2a2a2a;"
                              "border-radius:3px;padding:2px 5px;color:#666;}")
        gs_row.addWidget(gs_dot); gs_row.addWidget(gs_name)
        gs_row.addWidget(gs_edit, 1)
        hier_v.addLayout(gs_row)
        # 스케일 잠김 경고는 별도 위젯으로 옆에 붙이지 않고, edit 위에
        # 마우스를 올렸을 때 보이는 툴팁으로 처리한다 — COG/Pelvis처럼
        # 별도 위젯이 필요 없는 행들과 구조를 통일해서, edit 박스가
        # 전부 순수하게 끝까지 늘어나 오른쪽 끝이 자연스럽게 맞는다.
        self._hier_gs_row = {"dot": gs_dot, "name": gs_name, "edit": gs_edit}

        self._hier_rows = {}
        for key, label in [("root","Root"),("cog","COG"),("pelvis","Pelvis")]:
            row = QtWidgets.QHBoxLayout()
            status = QtWidgets.QLabel("○"); status.setFixedWidth(16)
            status.setStyleSheet(f"color:{_HIER_NO};font-size:13px;")
            name_lbl = QtWidgets.QLabel(f"{label}:"); _lbl_w(name_lbl, 72)
            name_lbl.setStyleSheet(f"color:{_HIER_NO};")
            edit = QtWidgets.QLineEdit(); edit.setPlaceholderText(tr("감지 안 됨"))
            edit.setFixedHeight(24)
            edit.setStyleSheet("QLineEdit{background:#1a1a1a;border:1px solid #2a2a2a;"
                               "border-radius:3px;padding:2px 5px;color:#666;}")
            # "포함" 체크박스는 화면에서 뺀다 — Root/COG/Pelvis는 이미
            # 자동 감지된 필수 구조라 껐다 켰다 할 대상이 아니라고
            # 판단됨. 다만 위젯 자체는 만들어서 항상 체크된 채로 갖고
            # 있는다 — _read_hier_from_ui()가 이 위젯을 그대로 읽으니,
            # 그쪽 로직은 하나도 안 건드리고 "화면에 안 보이게"만
            # 처리한다.
            chk = QtWidgets.QCheckBox(tr("포함")); chk.setChecked(True)
            row.addWidget(status); row.addWidget(name_lbl)
            row.addWidget(edit, 1)
            hier_v.addLayout(row)
            # Root의 Joint/Null 타입도 별도 위젯이 아니라 edit의
            # 툴팁으로 표시한다(위 GlobalScale과 같은 이유).
            self._hier_rows[key] = {"status":status,"name":name_lbl,"edit":edit,
                                     "chk":chk}
        outer_v.addWidget(hier_grp)

        # 1~3번(최상위 조인트 입력, 버튼 두 개, 계층 구조 박스)만 항상
        # 고정 노출되고, 그 아래 나머지(진단 박스들, 컴포넌트 리스트,
        # 조인트 체인 등)는 내용이 늘어나면 스크롤로 볼 수 있게 한다.
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea{border:none;background:transparent;}")
        inner = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(inner)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(8)

        sep = QtWidgets.QFrame(); sep.setFrameShape(QtWidgets.QFrame.HLine)
        sep.setStyleSheet("QFrame{color:#333;}"); v.addWidget(sep)

        bar = QtWidgets.QHBoxLayout()
        self._lineage_status_text = ""
        # Plugin Setting의 "계층 네이밍 방식" 섹션이 참조할 계층
        # 검사 결과. None이면 "아직 컴포넌트 분석을 안 한 상태".
        self._last_hierarchy_result = None
        self._scan_done = False
        self.count_lbl = QtWidgets.QLabel("")
        self.count_lbl.setStyleSheet("color:#666;font-size:11px;padding-left:5px;")
        self.count_lbl.setFixedHeight(24)  # 저장 버튼(24px)과 높이를 맞춰서
        # 버튼이 숨겨진 상태(분석 전)와 보이는 상태(분석 후)에 따라
        # 이 줄의 전체 높이가 달라져 보이지 않게 한다.
        bar.addWidget(self.count_lbl); bar.addStretch()
        self._btn_export = QtWidgets.QPushButton("💾")
        self._btn_export.setObjectName("btn_sel")
        self._btn_export.setFixedSize(36, 24)
        self._btn_export.setStyleSheet("color:#888;")
        self._btn_export.setToolTip(tr("분석 리포트를 .txt로 저장"))
        self._btn_export.clicked.connect(self._export_analysis_report)
        self._btn_export.setVisible(False)  # 컴포넌트 분석 전엔 숨김
        bar.addWidget(self._btn_export)
        v.addLayout(bar)
        self._refresh_count_label()

        # ── Joint Orient 분석 / Preferred Angle 분석 (헬퍼 정의만
        # 여기서 하고, 실제 생성/배치는 "조인트 체인" 영역 뒤로 옮김) ──
        # 둘 다 순수 진단용(자동 수정 없음), ② 컴포넌트 분석이 끝난
        # 뒤에 자동으로 같이 돌아간다. 접기/펼치기는 이 탭에 이미
        # 있는 QGroupBox(계층 구조)와 같은 안전한 네이티브 방식
        # (setCheckable)을 쓴다 — _make_header_bar_frame(헤더 바
        # 스타일)은 이 탭에서 두 개 이상 쓰면 창 첫 렌더링이 깜빡이는
        # 게 확인돼서 여기선 안 쓴다.
        def _make_diag_groupbox(title):
            # QGroupBox(접기/펼치기 있는 체크 가능 박스) 대신, 조인트
            # 체인 영역이랑 같은 톤 — 그냥 라벨 + 검은 리스트 박스로
            # 단순화한다. 접기/펼치기 기능은 없앰.
            container = QtWidgets.QWidget()
            cv = QtWidgets.QVBoxLayout(container)
            cv.setContentsMargins(0, 0, 0, 0)
            cv.setSpacing(4)

            title_lbl = QtWidgets.QLabel(title)
            title_lbl.setStyleSheet("color:#555;font-size:11px;padding-left:5px;")
            cv.addWidget(title_lbl)

            status_lbl = QtWidgets.QLabel("")
            status_lbl.setStyleSheet("color:#666;font-size:11px;padding-left:5px;")
            status_lbl.setVisible(False)  # 분석 전에도 빈 채로 자리 차지하지 않게
            cv.addWidget(status_lbl)

            lst = QtWidgets.QListWidget()
            lst.setStyleSheet(
                "QListWidget{background:#1a1a1a;border:1px solid #2a2a2a;font-size:12px;}"
                "QListWidget::item{padding:3px 4px;border-bottom:1px solid #222;}"
                "QListWidget::item:selected{background:#1a2a4a;}"
                "QListWidget::item:hover{background:#202020;}")
            lst.setFixedHeight(32)  # 초기값(컴포넌트 분석 전, 빈 상태)
            cv.addWidget(lst)

            return container, status_lbl, lst

        # 비정형 네이밍 경고 — extra(addbone)로 분류된 컴포넌트가
        # 일정 개수 이상이면, 본 네이밍 규칙이 일반적이지 않아 리그
        # 빌더가 의도와 다르게 인식했을 가능성을 안내한다(4족보행
        # 캐릭터 같은 특이 케이스도 여기 해당할 수 있다 — 그 경우를
        # 구분하는 전용 옵션은 추후 별도로 추가할 예정).
        self._naming_warn_lbl = QtWidgets.QLabel()
        self._naming_warn_lbl.setWordWrap(True)
        self._naming_warn_lbl.setStyleSheet(
            "color:#dd8855;font-size:11px;padding:4px 2px;"
        )
        self._naming_warn_lbl.setVisible(False)
        v.addWidget(self._naming_warn_lbl)

        self.comp_list = QtWidgets.QListWidget()
        self.comp_list.setMinimumHeight(200)
        self.comp_list.setStyleSheet(
            "QListWidget{background:#1a1a1a;border:1px solid #2a2a2a;font-size:12px;}"
            "QListWidget::item{padding:3px 4px;border-bottom:1px solid #222;}"
            "QListWidget::item:selected{background:#1a2a4a;}"
            "QListWidget::item:hover{background:#202020;}")
        self.comp_list.currentRowChanged.connect(self._on_row_changed)
        v.addWidget(self.comp_list, 1)

        sep2 = QtWidgets.QFrame(); sep2.setFrameShape(QtWidgets.QFrame.HLine)
        sep2.setStyleSheet("QFrame{color:#333;}"); v.addWidget(sep2)
        self.detail_lbl = QtWidgets.QLabel(tr("조인트 체인"))
        self.detail_lbl.setStyleSheet("color:#555;font-size:11px;padding-left:5px;"); v.addWidget(self.detail_lbl)
        self.joint_list = QtWidgets.QListWidget(); self.joint_list.setFixedHeight(80)
        self.joint_list.setStyleSheet(
            "background:#1a1a1a;border:1px solid #2a2a2a;font-size:12px;color:#aaa;")
        v.addWidget(self.joint_list)
        # "Maya 선택 조인트로 교체" 버튼은 제거 — 검증 없이
        # 감지된 뼈 목록을 통째로 덮어써서 빌드가 조용히 망가질 수 있었고, ②를
        # 다시 누르면 사라졌다. 감지가 틀리면 분석기를 고치는 방향으로.

        self._orient_grp, self._orient_status_lbl, self._orient_list = \
            _make_diag_groupbox(tr("Joint Orient 분석"))
        self._orient_list.itemClicked.connect(
            lambda item: self._select_joint_in_maya(item.data(QtCore.Qt.UserRole)))
        v.addWidget(self._orient_grp)

        self._prefangle_grp, self._prefangle_status_lbl, self._prefangle_list = \
            _make_diag_groupbox(tr("Preferred Angle 분석"))
        self._prefangle_list.itemClicked.connect(
            lambda item: self._select_joint_in_maya(item.data(QtCore.Qt.UserRole)))
        # 클리어 상태여도 "실제로 어디에 어떤 값이 들어갔는지" 궁금할
        # 수 있어서, 펼쳐서 상세 값을 볼 수 있는 토글 버튼을 별도로
        # 추가한다(다른 진단 박스들이 공유하는 _make_diag_groupbox
        # 안에는 없는, Preferred Angle 전용 기능).
        self._prefangle_expanded = False
        self._prefangle_expand_btn = QtWidgets.QPushButton(tr("펼쳐서 결과보기 ▾"))
        # title_lbl(Preferred Angle 분석)과 텍스트 스타일을 통일한다
        # (색상/크기 동일, 배경/테두리 없음은 버튼 특성상 유지).
        self._prefangle_expand_btn.setStyleSheet(
            "QPushButton{background:transparent;border:none;"
            "color:#555;font-size:11px;text-align:right;padding-right:5px;}"
            "QPushButton:hover{color:#888;}"
        )
        self._prefangle_expand_btn.setVisible(False)  # 클리어 상태일 때만 보임
        self._prefangle_expand_btn.clicked.connect(self._toggle_prefangle_detail)

        # title_lbl(맨 위 "Preferred Angle 분석")을 꺼내서, expand_btn과
        # 같은 가로 행으로 묶는다 — 왼쪽엔 제목, 오른쪽엔 버튼.
        _pa_cv = self._prefangle_grp.layout()
        _pa_title_lbl = _pa_cv.itemAt(0).widget()
        _pa_cv.removeWidget(_pa_title_lbl)
        _pa_title_row = QtWidgets.QHBoxLayout()
        _pa_title_row.setContentsMargins(0, 0, 0, 0)
        _pa_title_row.addWidget(_pa_title_lbl)
        _pa_title_row.addStretch(1)
        _pa_title_row.addWidget(self._prefangle_expand_btn)
        _pa_cv.insertLayout(0, _pa_title_row)

        v.addWidget(self._prefangle_grp)

        self._invscale_grp, self._invscale_status_lbl, self._invscale_list = \
            _make_diag_groupbox(tr("Inverse Scale 분석"))
        self._invscale_list.itemClicked.connect(
            lambda item: self._select_joint_in_maya(item.data(QtCore.Qt.UserRole)))
        v.addWidget(self._invscale_grp)

        scroll.setWidget(inner)
        outer_v.addWidget(scroll, 1)
        return w

    # ════════════════════════════════════════════════
    #  Ctrl_Build 탭 — 토글 섹션 구조
    # ════════════════════════════════════════════════

    def _make_ctrl_build_tab(self):
        """
        Ctrl Builder 탭 — 'Guide Build'와 'CTRL Build'를 각각 접고 펼
        수 있는 아코디언 섹션으로 한 화면(스크롤)에 같이 둔다(서브탭이
        아니라 위아래로 나열되는 구조).
        """
        outer_widget = QtWidgets.QWidget()
        outer_v = QtWidgets.QVBoxLayout(outer_widget)
        outer_v.setContentsMargins(0, 0, 0, 0)
        outer_v.setSpacing(0)

        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea{border:none;background:transparent;}")

        inner = QtWidgets.QWidget()
        inner_v = QtWidgets.QVBoxLayout(inner)
        inner_v.setContentsMargins(8, 8, 8, 8)
        inner_v.setSpacing(8)

        self._guide_section = CollapsibleSection("Guide Build", expanded=False)
        self._fill_guide_build_section(self._guide_section)
        inner_v.addWidget(self._guide_section)

        self._ctrlbuild_section = CollapsibleSection("CTRL Build", expanded=False)
        self._fill_ctrl_build_section(self._ctrlbuild_section)
        inner_v.addWidget(self._ctrlbuild_section)

        self._deformbuild_section = CollapsibleSection("Deform Build", expanded=False)
        self._fill_deform_build_section(self._deformbuild_section)
        inner_v.addWidget(self._deformbuild_section)

        inner_v.addStretch(1)
        scroll.setWidget(inner)
        outer_v.addWidget(scroll, 1)

        return outer_widget

    def _fill_guide_build_section(self, section: "CollapsibleSection"):
        """
        Guide Build 아코디언 본문 채우기 — CTRL Build보다 먼저 실행해서,
        각 항목에 해당하는 locator를 연결된 뼈 위치에 생성한다. 사용자가
        그 locator의 위치를 옮기면, 이후 CTRL Build 시 본 위치 대신 그
        locator 위치를 기준으로 해당 컨트롤러가 생성된다.

        CTRL Build와 동일하게, Skeleton Analyzer에서 컴포넌트 분석을
        먼저 마쳐야 실제 locator 항목 목록이 나타난다(그 전에는 안내
        문구만 표시).

        heel/ball/toe/bank locator는 발 동작(foot roll 등)을 위한
        보조 가이드일 뿐 컨트롤러로 변환되지 않는다(추후 다리 리그
        설명 시 자세히 안내).
        """
        # 분석 전 안내 (CTRL Build의 placeholder와 동일한 문구/스타일 —
        # _get_analysis_status_message() 하나만 공용으로 써서 둘이
        # 절대 다른 문구를 보여주지 않게 한다)
        self._guide_placeholder = QtWidgets.QLabel(
            self._get_analysis_status_message())
        self._guide_placeholder.setAlignment(QtCore.Qt.AlignCenter)
        self._guide_placeholder.setStyleSheet(
            "color:#555;font-size:12px;padding:40px;")
        section.add_widget(self._guide_placeholder)

        # 분석 후 채워지는 실제 콘텐츠 컨테이너
        self._guide_content = QtWidgets.QWidget()
        self._guide_content.setVisible(False)
        content_v = QtWidgets.QVBoxLayout(self._guide_content)
        content_v.setContentsMargins(8, 0, 8, 0)
        content_v.setSpacing(6)

        info_lbl = QtWidgets.QLabel(
            tr("Guide Build를 실행하면 아래 locator가 연결된 뼈 위치에 "
            "생성됩니다.<br>위치를 옮기면 CTRL Build 시 그 위치를 "
            "기준으로 해당 컨트롤이 만들어집니다.<br>"
            "heel / toe / bank locator는 컨트롤로 변환되지 "
            "않는 발 동작 전용 보조 가이드입니다.")
        )
        info_lbl.setWordWrap(True)
        info_lbl.setTextFormat(QtCore.Qt.RichText)
        info_lbl.setStyleSheet(
            "QLabel{background:#1a1a1a;border:1px solid #2a2a2a;"
            "border-radius:3px;padding:10px 12px;color:#999;font-size:11px;}"
        )
        content_v.addWidget(info_lbl)

        # (라벨, locator 키, 컨트롤러로 변환되는지 여부, 선택 가능 여부)
        # Jaw는 addbone(extra) 체인으로 분류되어 별도 guide locator 없이
        # 직접 FK 체인으로 빌드된다.
        # Eye locator는 뼈로 존재할 수 있는 이상 준비는 해둬야 해서
        # 필수 항목(선택 가능 여부=False)으로 되돌렸다 — 이제 체크
        # 해제가 안 되고 항상 켜진다.
        # 나머지도 전부 필수(항상 켜짐, 체크 해제 불가).
        self._guide_items = [
            ("foot_l Heel locator", "guide_foot_l_heel", False, False),
            ("foot_l Toe locator", "guide_foot_l_toe", False, False),
            ("foot_l BankOut locator", "guide_foot_l_bankout", False, False),
            ("foot_l BankIn locator", "guide_foot_l_bankin", False, False),
            ("foot_l IK PoleVector locator", "guide_foot_l_pv", True, False),
            ("hand_l IK PoleVector locator", "guide_hand_l_pv", True, False),
            ("Spine Set locator", "guide_spine_set", True, False),
            ("foot_l Set locator", "guide_foot_l_set", True, False),
            ("hand_l Set locator", "guide_hand_l_set", True, False),
            ("Eye locator", "guide_eye", True, False),
        ]
        # L 항목은 빌드 시 R로 동일하게 미러링되어 처리된다(왼쪽만
        # 목록에 노출하고, 오른쪽은 자동으로 같이 만들어짐).

        # 선택 항목과 필수 항목을 분리해서, 필수 항목 그룹을 먼저
        # 보여주고 그 아래에 선택 항목 그룹을 보여준다 — 구분을 위해
        # 작은 소제목도 둔다.
        mandatory_items = [it for it in self._guide_items if not it[3]]
        optional_items = [it for it in self._guide_items if it[3]]

        self._guide_checks: Dict[str, QtWidgets.QCheckBox] = {}
        self._guide_cards: Dict[str, QtWidgets.QWidget] = {}

        def add_section_label(text: str, color: str):
            lbl = QtWidgets.QLabel(text)
            lbl.setStyleSheet(f"color:{color};font-size:11px;padding:6px 0 2px 0;")
            content_v.addWidget(lbl)

        def add_mandatory_row(label: str, key: str, is_ctrl_source: bool):
            """필수 항목 — 토글(체크박스) 없이 라벨만 나열한다.
            CTRL Build의 Root/COG/Pelvis 행과 동일한 카드 스타일로
            감싼다."""
            card = QtWidgets.QWidget()
            card.setStyleSheet(
                "QWidget{background:#2a2a2a;border-radius:3px;}"
            )
            row = QtWidgets.QHBoxLayout(card)
            row.setContentsMargins(8, 6, 8, 6)
            row.setSpacing(8)
            lbl = QtWidgets.QLabel(label)
            lbl.setStyleSheet("color:#ccc;font-weight:bold;font-size:12px;background:transparent;")
            if not is_ctrl_source:
                tag = QtWidgets.QLabel(tr("(컨트롤로 변환되지 않음)"))
                tag.setStyleSheet("color:#777;font-size:10px;background:transparent;")
            else:
                tag = QtWidgets.QLabel("")
                tag.setStyleSheet("background:transparent;")
            row.addWidget(lbl)
            row.addWidget(tag)
            row.addStretch()
            content_v.addWidget(card)
            # 필수 항목은 체크박스가 없으므로 항상 True로 취급한다.
            self._guide_checks[key] = None
            self._guide_cards[key] = card

            # guide_eye는 ctrl_builder.py가 참조하는 head_eye 키로도
            # 등록해야 Eye 컨트롤러 빌드가 켜진다 — 체크박스가 없는
            # 필수 항목이라 항상 체크된 것으로 취급하는 더미를 쓴다.
            if key == "guide_eye":
                self._sub_ctrl_checks["head_eye"] = _AlwaysChecked()

        def add_optional_row(label: str, key: str, is_ctrl_source: bool):
            """선택 항목 — 체크박스로 켜고 끌 수 있다(배지 없음).
            CTRL Build의 Root/COG/Pelvis 행과 동일한 카드 스타일로
            감싼다."""
            card = QtWidgets.QWidget()
            card.setStyleSheet(
                "QWidget{background:#2a2a2a;border-radius:3px;}"
            )
            row = QtWidgets.QHBoxLayout(card)
            row.setContentsMargins(8, 6, 8, 6)
            row.setSpacing(8)
            chk = QtWidgets.QCheckBox()
            chk.setChecked(True)
            chk.setFixedWidth(18)
            lbl = QtWidgets.QLabel(label)
            lbl.setStyleSheet("color:#ccc;font-weight:bold;font-size:12px;background:transparent;")
            if not is_ctrl_source:
                tag = QtWidgets.QLabel(tr("(컨트롤로 변환되지 않음)"))
                tag.setStyleSheet("color:#777;font-size:10px;background:transparent;")
            else:
                tag = QtWidgets.QLabel("")
                tag.setStyleSheet("background:transparent;")
            row.addWidget(chk)
            row.addWidget(lbl)
            row.addWidget(tag)
            row.addStretch()
            content_v.addWidget(card)
            self._guide_checks[key] = chk

            # guide_eye는 ctrl_builder.py가 참조하는 기존 head_eye 키로도
            # 등록한다 — Head 섹션의 토글을 제거했으므로, 이제 이 Guide
            # Build 체크박스가 Eye 컨트롤러 생성 여부를 그대로 결정한다.
            if key == "guide_eye":
                self._sub_ctrl_checks["head_eye"] = chk

        add_section_label(tr("Locator 목록"), "#999")
        for label, key, is_ctrl_source, is_optional in mandatory_items:
            add_mandatory_row(label, key, is_ctrl_source)

        if optional_items:
            add_section_label(tr("선택 항목"), "#66bb66")
            for label, key, is_ctrl_source, is_optional in optional_items:
                add_optional_row(label, key, is_ctrl_source)

        btn_guide_build = QtWidgets.QPushButton(tr("▶  Guide Locator 생성"))
        btn_guide_build.setObjectName("btn_build")
        btn_guide_build.setFixedHeight(36)
        btn_guide_build.clicked.connect(self._on_guide_build)
        content_v.addWidget(btn_guide_build)

        # ── 가이드 위치 출력 ──────────────────────────────
        # 사람이 손으로 옮긴 로케이터 위치를 절대값(setAttr) MEL로
        # 뽑아서 보여준다. 아래 텍스트 박스에서 복사해 쓰거나, Maya
        # Script Editor 출력창에도 동시에 찍어서(진짜 셸프 드래그가
        # 필요하면 그쪽에서) 쓸 수 있게 한다.
        btn_export_guide = QtWidgets.QPushButton(tr("▶  Guide Locator 위치 출력"))
        btn_export_guide.setObjectName("btn_sel")
        btn_export_guide.setFixedHeight(36)
        btn_export_guide.clicked.connect(self._on_export_guide_positions)
        content_v.addWidget(btn_export_guide)

        self._guide_export_text = QtWidgets.QTextEdit()
        self._guide_export_text.setReadOnly(True)
        self._guide_export_text.setFixedHeight(240)
        self._guide_export_text.setPlaceholderText(
            tr("위 버튼을 누르면 현재 가이드 위치가 여기에 표시됩니다. "
            "전체 선택(Ctrl+A) 후 복사해서 사용해 주십시오.")
        )
        self._guide_export_text.setStyleSheet(
            "QTextEdit{background:#1a1a1a;border:1px solid #2a2a2a;"
            "color:#aaa;font-family:Consolas,monospace;font-size:11px;}"
        )
        self._guide_export_text.setVisible(False)  # 출력 버튼을 누르기 전엔 숨김
        content_v.addWidget(self._guide_export_text)

        section.add_widget(self._guide_content)

    def _fill_ctrl_build_section(self, section: "CollapsibleSection"):
        """CTRL Build 아코디언 본문 채우기 — 기존 컨트롤러 빌드 UI 전체
        (스켈레톤 분석 후 동적으로 채워짐)."""
        self._ctrl_tab_widget = QtWidgets.QWidget()
        self._ctrl_tab_outer = QtWidgets.QVBoxLayout(self._ctrl_tab_widget)
        self._ctrl_tab_outer.setContentsMargins(0, 0, 0, 0)
        self._ctrl_tab_outer.setSpacing(0)

        # 안내 라벨 (분석 전) — Guide Build와 동일한 헬퍼로 문구 통일
        self._ctrl_placeholder = QtWidgets.QLabel(
            self._get_analysis_status_message())
        self._ctrl_placeholder.setAlignment(QtCore.Qt.AlignCenter)
        self._ctrl_placeholder.setStyleSheet(
            "color:#555;font-size:12px;padding:40px;")
        self._ctrl_tab_outer.addWidget(self._ctrl_placeholder)

        # CTRL Build 설정 저장/불러오기 — 가이드 위치/스켈레톤
        # 데이터는 제외한 나머지 전부(Section 체크, 셰이프/색상
        # 선택, Sub CTRL, 정렬 모드, Plugin Setting, Addbone IK
        # 설정, L→R 미러링 On/Off+축 등)를 JSON으로 저장/복원한다.
        # 뼈가 400개 이상인 대형 에셋에서 하루 이상 걸리는 세팅
        # 작업을 Maya/플러그인 재시작마다 반복하지 않게 하기 위함
        #. ▾/▸(전체 펼치기/접기)와 동일하게
        # 헤더 행에 아이콘 QLabel로 넣되, [저장, 불러오기, 전체
        # 펼치기, 전체 접기] 순서로 배치한다(원하신 순서
        # — 설정 관리가 트리 조작보다 먼저 보이도록). 불러오기는
        # CTRL Build 섹션이 실제로 그려진 뒤에만 의미가 있어 분석
        # 완료 전엔 비활성화 스타일로 시작한다.
        self._btn_save_ctrl_settings = QtWidgets.QLabel("💾")
        self._btn_load_ctrl_settings = QtWidgets.QLabel("📂")
        for _b in (self._btn_save_ctrl_settings, self._btn_load_ctrl_settings):
            _b.setFixedSize(24, 24)
            _b.setAlignment(QtCore.Qt.AlignCenter)

        # 저장/불러오기 아이콘 둘 다 분석 완료 전엔 아예 숨긴다
        # (setVisible(False)) — 분석 전엔 sections/shape_selectors
        # 등이 전부 비어 있어 저장해도 의미가 없기 때문. QLabel의 color(QSS), QGraphicsColorizeEffect,
        # QGraphicsOpacityEffect 전부 컬러 이모지 글리프(💾/📂)에
        # 시각적으로 안 먹히는 문제가 있었다(렌더링 경로 문제로 추정) — 렌더링 방식과 완전히 무관하게
        # 확실히 작동하는 setVisible(False)로 대신한다.
        self._ctrl_save_settings_enabled = False
        self._btn_save_ctrl_settings.setToolTip(
            tr("CTRL Build 설정 저장 (분석 완료 후 사용 가능)"))
        self._btn_save_ctrl_settings.setStyleSheet(
            "QLabel{font-size:14px;background:transparent;"
            "border-radius:3px;}"
        )
        self._btn_save_ctrl_settings.setVisible(False)

        def _on_save_ctrl_settings_click(e):
            if self._ctrl_save_settings_enabled:
                self._save_ctrl_build_settings()
        self._btn_save_ctrl_settings.mousePressEvent = \
            _on_save_ctrl_settings_click

        self._ctrl_load_settings_enabled = False
        self._btn_load_ctrl_settings.setToolTip(
            tr("CTRL Build 설정 불러오기 (분석 완료 후 사용 가능)"))
        self._btn_load_ctrl_settings.setStyleSheet(
            "QLabel{font-size:14px;background:transparent;"
            "border-radius:3px;}"
        )
        self._btn_load_ctrl_settings.setVisible(False)

        def _on_load_ctrl_settings_click(e):
            if self._ctrl_load_settings_enabled:
                self._load_ctrl_build_settings()
        self._btn_load_ctrl_settings.mousePressEvent = \
            _on_load_ctrl_settings_click
        section.add_header_widget(self._btn_save_ctrl_settings)
        section.add_header_widget(self._btn_load_ctrl_settings)

        # 전체 펼치기 / 전체 접기 — L_arm 등 개별 그룹 헤더에 있는 것과
        # 동일한 방식(클릭 가능한 ▾/▸ QLabel)으로, CTRL Build 자체의
        # 헤더 행(제목 오른쪽)에 넣는다 — 트리가 길어질수록(특히
        # addbone이 많은 프로젝트) 유용하다.
        _btn_expand_all = QtWidgets.QLabel("▾")
        _btn_collapse_all = QtWidgets.QLabel("▸")
        for _b in (_btn_expand_all, _btn_collapse_all):
            _b.setFixedSize(24, 24)
            _b.setAlignment(QtCore.Qt.AlignCenter)
            _b.setStyleSheet(
                "QLabel{color:#999;font-size:18px;background:transparent;"
                "border-radius:3px;}"
                "QLabel:hover{color:#dddd66;background:#3a3a22;}"
            )
            _b.setCursor(QtCore.Qt.PointingHandCursor)
        _btn_expand_all.setToolTip(tr("CTRL Build 전체 펼치기"))
        _btn_collapse_all.setToolTip(tr("CTRL Build 전체 접기"))
        _btn_expand_all.mousePressEvent = \
            lambda e: self._set_all_ctrl_sections_expanded(True)
        _btn_collapse_all.mousePressEvent = \
            lambda e: self._set_all_ctrl_sections_expanded(False)
        section.add_header_widget(_btn_expand_all)
        section.add_header_widget(_btn_collapse_all)


        # 컨트롤러 빌드 섹션들이 들어갈 컨테이너. 바깥에 이미 스크롤이
        # 있으므로 여기서는 별도 QScrollArea를 두지 않고 일반 위젯으로
        # 둔다(이중 스크롤 방지). _rebuild_ctrl_sections가 이 위젯의
        # 레이아웃에 직접 내용을 채운다.
        self._ctrl_inner_container = QtWidgets.QWidget()
        self._ctrl_inner_container.setVisible(False)
        self._ctrl_inner_layout = QtWidgets.QVBoxLayout(self._ctrl_inner_container)
        self._ctrl_inner_layout.setContentsMargins(0, 0, 0, 0)
        self._ctrl_inner_layout.setSpacing(0)
        self._ctrl_tab_outer.addWidget(self._ctrl_inner_container)

        # Guide Build를 먼저 실행해야 한다는 안내 — 빌드 버튼이
        # 비활성화된 동안에만 보인다.
        self._guide_required_notice = QtWidgets.QLabel(
            tr("⚠ Guide를 설정해 주십시오. Guide Build를 먼저 실행해야 "
            "CTRL Build를 진행할 수 있습니다.")
        )
        self._guide_required_notice.setWordWrap(True)
        self._guide_required_notice.setAlignment(QtCore.Qt.AlignCenter)
        self._guide_required_notice.setStyleSheet(
            "color:#dd8855;font-size:11px;padding:4px 0 6px 0;"
        )
        # 분석 전(=Guide Build 자체가 아직 의미 없는 상태)에는 안 보이게
        # 시작한다. _rebuild_ctrl_sections()가 분석 성공 후 실제 필요
        # 여부에 따라 다시 켜준다.
        self._guide_required_notice.setVisible(False)
        self._ctrl_tab_outer.addWidget(self._guide_required_notice)

        # 빌드 버튼 — 스켈레톤 분석 전에는 보이지 않는다(컴포넌트
        # 분석이 끝나야 빌드 대상이 정해지므로).
        self._btn_build_main = QtWidgets.QPushButton(tr("▶  전체 리그 빌드"))
        self._btn_build_main.setObjectName("btn_build")
        self._btn_build_main.setFixedHeight(36)
        self._btn_build_main.clicked.connect(self._on_build)
        self._btn_build_main.setVisible(False)
        self._ctrl_tab_outer.addWidget(self._btn_build_main)


        # 빌드 버튼과 초기화 버튼 사이에 여백 + 안내 문구를 둬서, 둘이
        # 서로 다른 성격의(생성 vs 되돌리기) 동작임을 시각적으로
        # 분리한다.
        self._ctrl_tab_outer.addSpacing(64)
        self._undo_notice = QtWidgets.QLabel(
            tr("아래 버튼은 지금까지 빌드한 모든 컨트롤/노드를 삭제하고 "
            "되돌립니다. 커스텀 컨트롤을 다시 시도하고 싶을 때 사용해 주십시오.")
        )
        self._undo_notice.setWordWrap(True)
        self._undo_notice.setAlignment(QtCore.Qt.AlignCenter)
        self._undo_notice.setStyleSheet(
            "color:#dd8855;font-size:11px;padding:4px 0 6px 0;"
        )
        self._undo_notice.setVisible(False)
        self._ctrl_tab_outer.addWidget(self._undo_notice)

        # 리그 초기화(되돌리기) 버튼 — 이 세션에서 만든 모든 노드를
        # 생성 역순으로 깨끗이 삭제한다. 빌드 버튼과 동일하게 분석
        # 전에는 숨겨둔다.
        self._btn_undo_build = QtWidgets.QPushButton(tr("↺  리그 초기화 (되돌리기)"))
        self._btn_undo_build.setObjectName("btn_undo")
        self._btn_undo_build.setFixedHeight(30)
        self._btn_undo_build.clicked.connect(self._on_undo_build)
        self._btn_undo_build.setVisible(False)
        self._ctrl_tab_outer.addWidget(self._btn_undo_build)


        section.add_widget(self._ctrl_tab_widget)

    def _fill_deform_build_section(self, section: "CollapsibleSection"):
        """Deform Build 아코디언 본문 — Rigging Utilities와 동일한
        패턴(접이식 소섹션이 여러 개 세로로 나열)으로 구성한다.
        Guide/CTRL Build와 달리 우리 시스템(컴포넌트 분석 결과)에
        의존하지 않고 완전히 독립적으로 작동해야 한다 — 대상 메쉬는
        현재 선택 기반, 컨트롤러/어트리뷰트 이름은 항상 텍스트 직접
        입력(다른 리그의 네이밍 컨벤션과도 호환되도록. 예:
        "GlobalScale"처럼 언더스코어 없는 표기도 지원해야 함) —
        확인 완료."""
        section.add_widget(self._make_head_lattice_deform_section())

    @staticmethod
    def _riso_lattice_names() -> dict:
        """장면의 RISO 리그 빌드 내역(rig_GRP의 riso_ 속성)에서 Lattice Deform용 이름을 읽는다.
        → {"root": Global Scale 컨트롤, "gscale": 그 속성, "head": 머리 컨트롤}(있는 것만).
        RISO로 빌드한 리그가 없거나 내역이 없으면 빈 dict — 호출부는 입력값/기본값을 그대로 쓴다."""
        out = {}
        grps = [g for g in (cmds.ls("rig_GRP", "*:rig_GRP", type="transform") or [])
                if cmds.attributeQuery("riso_rig", node=g, exists=True)]
        if len(grps) != 1:          # 없거나 여러 개(네임스페이스 리그 여러 개)면 하나를 짐작하지 않는다
            return out
        g = grps[0]
        ns = g[:-len("rig_GRP")]

        def _get(attr):
            if not cmds.attributeQuery(attr, node=g, exists=True):
                return ""
            return (cmds.getAttr(g + "." + attr) or "").strip()

        gs = _get("riso_global_global_scale")            # "컨트롤.속성"
        if "." in gs:
            c, a = gs.split(".", 1)
            if cmds.objExists(ns + c):
                out["root"], out["gscale"] = ns + c, a
        heads = _get("riso_head_head").split()
        if heads and cmds.objExists(ns + heads[-1]):
            out["head"] = ns + heads[-1]
        return out

    def _make_head_lattice_deform_section(self) -> QtWidgets.QFrame:
        """Lattice Deform — 헤드 메쉬에 라티스 기반 Squash&
        Stretch 디포머를 만드는 툴. 제공된 MEL
        (buildHeadLatticeDeformer)을 그대로 Python으로 옮긴 것."""
        outer, bv = self._make_header_bar_frame(
            "Lattice Deform", expanded=False)

        desc = QtWidgets.QLabel(
            tr("선택한 메쉬에 라티스 디포머(Squash&Stretch 포함)를 생성합니다.")
        )
        desc.setWordWrap(False)
        desc.setStyleSheet("color:#cccccc;font-size:12px;")
        desc_row = QtWidgets.QHBoxLayout()
        desc_row.setContentsMargins(0, 0, 0, 0)
        desc_row.addWidget(desc)
        bv.addLayout(desc_row)

        def _sep():
            f = QtWidgets.QFrame()
            f.setFrameShape(QtWidgets.QFrame.HLine)
            f.setStyleSheet("QFrame{color:#3a3a3a;background:#3a3a3a;}")
            return f

        bv.addWidget(_sep())

        # ── 컨트롤러 / 어트리뷰트 이름 (항상 텍스트 직접 입력 —
        # 우리 시스템 이름을 자동으로 채우지 않는다. 다른 리그는
        # "GlobalScale"처럼 언더스코어 없는 이름을 쓸 수도 있어서) ──────────────────
        _name_grid = QtWidgets.QGridLayout()
        _name_grid.setContentsMargins(0, 4, 0, 4)
        _name_grid.setHorizontalSpacing(10)
        _name_grid.setVerticalSpacing(6)

        # 초기값만 장면의 RISO 빌드 내역에서 채운다(없으면 예전 기본값). 입력칸은 그대로 직접 수정 가능.
        try:
            _riso_names = self._riso_lattice_names()
        except Exception:
            _riso_names = {}
        _lbl_root = QtWidgets.QLabel(tr("Root CTRL 이름"))
        _edit_root = QtWidgets.QLineEdit(_riso_names.get("root", "root_CTRL"))
        _lbl_head = QtWidgets.QLabel(tr("Head CTRL 이름"))
        _edit_head = QtWidgets.QLineEdit(_riso_names.get("head", "head_CTRL"))
        _lbl_gscale = QtWidgets.QLabel("Global Scale Attr")
        _edit_gscale = QtWidgets.QLineEdit(_riso_names.get("gscale", "Global_Scale"))
        for _lbl in (_lbl_root, _lbl_head, _lbl_gscale):
            _lbl.setStyleSheet("color:#ccc;font-size:11px;")
        for _edit in (_edit_root, _edit_head, _edit_gscale):
            _edit.setFixedWidth(160)
        _name_grid.addWidget(_lbl_root, 0, 0)
        _name_grid.addWidget(_edit_root, 0, 1)
        _name_grid.addWidget(_lbl_head, 1, 0)
        _name_grid.addWidget(_edit_head, 1, 1)
        _name_grid.addWidget(_lbl_gscale, 2, 0)
        _name_grid.addWidget(_edit_gscale, 2, 1)
        bv.addLayout(_name_grid)

        bv.addWidget(_sep())

        # ── 분할 개수 ──────────────────────────
        _start_row = QtWidgets.QHBoxLayout()
        _start_row.setContentsMargins(0, 4, 0, 4)
        _start_row.setSpacing(10)
        _start_lbl = QtWidgets.QLabel(tr("Lattice 세로 분할"))
        _start_lbl.setStyleSheet("color:#ccc;font-size:11px;")
        # 임의 정수 입력 대신 3/5/10 중 선택하는 드롭박스 —
        # 2나 4처럼 애매한 값이 들어가는 걸 막기 위함.
        _start_combo = QtWidgets.QComboBox()
        for _v in (3, 5, 10):
            _start_combo.addItem(str(_v), userData=_v)
        _start_combo.setCurrentIndex(1)  # 기본값 5
        _start_combo.setFixedWidth(70)
        _start_row.addWidget(_start_lbl)
        _start_row.addWidget(_start_combo)
        _start_row.addStretch()
        bv.addLayout(_start_row)

        # ── 디폼 모드 ──────────────────────────
        # Qt는 QButtonGroup으로 명시적으로 묶지 않으면, 같은 부모
        # 위젯(이 섹션의 body) 아래 있는 형제 QRadioButton들을 전부
        # 자동으로 하나의 배타 그룹으로 취급한다 — 디폼 모드/
        # 컨트롤러 개수/Roll 축이 전부 이 body의 자식이라, 이대로
        # 두면 셋이 서로 선택을 공유해버리는 버그가 있었다. 그룹 3개를 명시적으로 만들어 각자 자기
        # 라디오만 등록해서 완전히 분리한다.
        _mode_grp = QtWidgets.QButtonGroup(outer)
        _cc_grp = QtWidgets.QButtonGroup(outer)
        _roll_grp = QtWidgets.QButtonGroup(outer)

        _mode_lbl = QtWidgets.QLabel(tr("Lattice 제어 방식"))
        _mode_lbl.setStyleSheet("color:#ccc;font-size:11px;")
        bv.addWidget(_mode_lbl)
        _mode_row = QtWidgets.QVBoxLayout()
        _mode_row.setContentsMargins(12, 0, 0, 4)
        _mode_row.setSpacing(4)
        _rb_mode1 = QtWidgets.QRadioButton("Quad Chain (Mode 1)")
        _rb_mode2 = QtWidgets.QRadioButton("Single Chain (Mode 2)")
        _rb_mode2.setChecked(True)
        _mode_grp.addButton(_rb_mode1)
        _mode_grp.addButton(_rb_mode2)
        _mode_row.addWidget(_rb_mode1)
        _mode_row.addWidget(_rb_mode2)
        bv.addLayout(_mode_row)

        # ── 컨트롤러 개수 ──────────────────────
        _cc_lbl = QtWidgets.QLabel(tr("컨트롤 개수"))
        _cc_lbl.setStyleSheet("color:#ccc;font-size:11px;")
        bv.addWidget(_cc_lbl)
        _cc_row = QtWidgets.QVBoxLayout()
        _cc_row.setContentsMargins(12, 0, 0, 4)
        _cc_row.setSpacing(4)
        _rb_cc2 = QtWidgets.QRadioButton(tr("2개 (Bottom/Top)"))
        _rb_cc3 = QtWidgets.QRadioButton(tr("3개 (Bottom/Mid/Top)"))
        _rb_cc2.setChecked(True)
        _cc_grp.addButton(_rb_cc2)
        _cc_grp.addButton(_rb_cc3)
        _cc_row.addWidget(_rb_cc2)
        _cc_row.addWidget(_rb_cc3)
        bv.addLayout(_cc_row)

        # ── Roll 연결 축 (Mode 2 선택 시에만 표시 원본 MEL도 roll 연결이 MODE 2 블록 안에만
        # 있고 MODE 1엔 아예 없음. 레이아웃 공간은 그대로 두고
        # 실제 표시 여부(setVisible)만 전환한다 — setEnabled로
        # 흐리게만 하는 대신, Mode 1일 때는 아예 숨긴다) ──────
        _roll_lbl = QtWidgets.QLabel(tr("Roll 연결 축"))
        _roll_lbl.setStyleSheet("color:#ccc;font-size:11px;")
        bv.addWidget(_roll_lbl)
        _roll_row = QtWidgets.QHBoxLayout()
        _roll_row.setContentsMargins(12, 0, 0, 4)
        _roll_row.setSpacing(20)
        _rb_rollx = QtWidgets.QRadioButton("Rotate X")
        _rb_rolly = QtWidgets.QRadioButton("Rotate Y")
        _rb_rollz = QtWidgets.QRadioButton("Rotate Z")
        _rb_rolly.setChecked(True)
        _roll_grp.addButton(_rb_rollx)
        _roll_grp.addButton(_rb_rolly)
        _roll_grp.addButton(_rb_rollz)
        _roll_row.addWidget(_rb_rollx)
        _roll_row.addWidget(_rb_rolly)
        _roll_row.addWidget(_rb_rollz)
        _roll_row.addStretch()
        bv.addLayout(_roll_row)

        def _refresh_roll_visible():
            _vis = _rb_mode2.isChecked()
            _roll_lbl.setVisible(_vis)
            for _rb in (_rb_rollx, _rb_rolly, _rb_rollz):
                _rb.setVisible(_vis)

        _rb_mode1.toggled.connect(lambda _c: _refresh_roll_visible())
        _rb_mode2.toggled.connect(lambda _c: _refresh_roll_visible())
        _refresh_roll_visible()

        # ── 컨트롤러 색상 (기본값: 노랑) ──────────
        _color_lbl = QtWidgets.QLabel(tr("컨트롤 색상"))
        _color_lbl.setStyleSheet("color:#ccc;font-size:11px;")
        bv.addWidget(_color_lbl)
        _color_row = QtWidgets.QHBoxLayout()
        _color_row.setContentsMargins(12, 0, 0, 4)
        _ctrl_color_selector = ColorSelector(default="#ff4800", palette="default")
        _color_row.addWidget(_ctrl_color_selector)
        _color_row.addStretch()
        bv.addLayout(_color_row)

        bv.addWidget(_sep())

        # ── 적용 버튼 ──────────────────────────
        apply_btn = QtWidgets.QPushButton(tr("Lattice Deform 생성"))
        apply_btn.setFixedHeight(34)
        apply_btn.setStyleSheet(
            "QPushButton{background:#1a2a3a;border:1px solid #2a4a6a;"
            "border-radius:3px;color:#5599cc;font-size:12px;}"
            "QPushButton:hover{background:#243a50;}"
        )

        def _on_apply():
            _root_ctrl = _edit_root.text().strip()
            _head_ctrl = _edit_head.text().strip()
            _gscale_attr = _edit_gscale.text().strip()
            if not _root_ctrl or not _head_ctrl or not _gscale_attr:
                self._log(
                    tr("Lattice Deform: Root/Head CTRL 이름과 "
                    "Global Scale Attr 이름을 모두 입력해 주십시오."))
                return
            # 입력한 컨트롤이 장면에 없을 때만 RISO 빌드 내역의 실제 이름으로 대체(UI를 리그 빌드 전에 연 경우 등).
            # 입력한 이름이 있으면 항상 그 이름이 우선 — 다른 리그의 네이밍도 그대로 쓸 수 있게.
            if not (cmds.objExists(_root_ctrl) and cmds.objExists(_head_ctrl)):
                try:
                    _riso_now = self._riso_lattice_names()
                except Exception:
                    _riso_now = {}
                if not cmds.objExists(_root_ctrl) and "root" in _riso_now:
                    self._log(tr("Lattice Deform: {p0}이(가) 없어 리그 빌드 내역의 {p1}.{p2}를 사용합니다.",
                                 p0=_root_ctrl, p1=_riso_now["root"], p2=_riso_now["gscale"]))
                    _root_ctrl, _gscale_attr = _riso_now["root"], _riso_now["gscale"]
                    _edit_root.setText(_root_ctrl)
                    _edit_gscale.setText(_gscale_attr)
                if not cmds.objExists(_head_ctrl) and "head" in _riso_now:
                    self._log(tr("Lattice Deform: {p0}이(가) 없어 리그 빌드 내역의 {p1}을(를) 사용합니다.",
                                 p0=_head_ctrl, p1=_riso_now["head"]))
                    _head_ctrl = _riso_now["head"]
                    _edit_head.setText(_head_ctrl)
            _deform_mode = 1 if _rb_mode1.isChecked() else 2
            _ctrl_count = 2 if _rb_cc2.isChecked() else 3
            if _rb_rollx.isChecked():
                _roll_axis = "X"
            elif _rb_rollz.isChecked():
                _roll_axis = "Z"
            else:
                _roll_axis = "Y"
            try:
                self._build_head_lattice_deformer(
                    start=_start_combo.currentData(),
                    root_ctrl=_root_ctrl,
                    head_ctrl=_head_ctrl,
                    global_scale_attr=_gscale_attr,
                    deform_mode=_deform_mode,
                    ctrl_count=_ctrl_count,
                    roll_axis=_roll_axis,
                    ctrl_color=_ctrl_color_selector.get_color(),
                )
            except Exception as _e:
                import traceback
                self._log(tr("Lattice Deform 빌드 실패: {p0}", p0=_e))
                self._log(traceback.format_exc())

        apply_btn.clicked.connect(_on_apply)
        bv.addWidget(apply_btn)

        # ── 초기화 버튼 — CTRL Build의 "리그 초기화"와 같은 패턴
        # (확인 다이얼로그 + 삭제). 빌드마다 만들어진 최상위 그룹
        # 2개(master_rig_grp, deform_ctrl_grp)를 self._lattice_
        # deform_roots에 누적 추적해서, 여러 메쉬에 순서대로 적용한
        # 것까지 한 번에 되돌릴 수 있게 한다
        reset_btn = QtWidgets.QPushButton(tr("↺  Lattice Deform 초기화 (되돌리기)"))
        reset_btn.setObjectName("btn_undo")
        reset_btn.setFixedHeight(34)
        reset_btn.setVisible(False)

        def _on_reset():
            _roots = [
                r for r in getattr(self, "_lattice_deform_roots", [])
                if cmds.objExists(r)]
            if not _roots:
                self._log(tr("Lattice Deform 초기화: 되돌릴 빌드 기록이 없습니다."))
                reset_btn.setVisible(False)
                return
            reply = QtWidgets.QMessageBox.question(
                self, tr("Lattice Deform 초기화"),
                tr("지금까지 빌드한 Lattice Deform 결과({p0}개 최상위 그룹)를 모두 삭제하고 되돌립니다. 계속하시겠습니까?", p0=len(_roots)),
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
                QtWidgets.QMessageBox.No,
            )
            if reply != QtWidgets.QMessageBox.Yes:
                self._log(tr("Lattice Deform 초기화: 취소됨"))
                return
            for r in _roots:
                if cmds.objExists(r):
                    cmds.delete(r)
            self._lattice_deform_roots = []
            reset_btn.setVisible(False)
            self._log(tr("Lattice Deform 초기화 완료 ({p0}개 삭제)", p0=len(_roots)))

        reset_btn.clicked.connect(_on_reset)
        bv.addWidget(reset_btn)
        self._lattice_deform_reset_btn = reset_btn

        self._add_script_viewer(
            bv, _HEAD_LATTICE_DEFORM_ORIGINAL_SCRIPT, desc_row)

        return outer

    def _apply_lattice_ctrl_color(self, ctrl_name: str, hex_color: str) -> None:
        """생성된 Lattice Deform 컨트롤러 커브에 지정된 hex 색상을
        overrideRGBColors로 적용한다(기존 ctrl_builder.py의 색상
        적용 방식과 동일한 패턴)."""
        _hex = (hex_color or "#ff4800").lstrip("#")
        if len(_hex) != 6:
            _hex = "ff4800"
        r = int(_hex[0:2], 16) / 255.0
        g = int(_hex[2:4], 16) / 255.0
        b = int(_hex[4:6], 16) / 255.0
        _shapes = cmds.listRelatives(ctrl_name, shapes=True) or []
        for s in _shapes:
            cmds.setAttr(f"{s}.overrideEnabled", True)
            cmds.setAttr(f"{s}.overrideRGBColors", True)
            cmds.setAttr(f"{s}.overrideColorR", r)
            cmds.setAttr(f"{s}.overrideColorG", g)
            cmds.setAttr(f"{s}.overrideColorB", b)

    def _build_head_lattice_mode1(
            self, prefix, lat, start, ctrl_count, root_ctrl, head_ctrl,
            global_scale_attr, grp_bindskin, grp_curve_off, grp_ik_off,
            ctrl_color="#ff4800", mid_jnt=None):
        if mid_jnt is None:
            mid_jnt = (start + 1) // 2
        """[MODE 1 / Quad Chain] 4-Pillar 로직 — 원본 MEL
        그대로. deform_ctrls/deform_sdks/deform_offsets 리스트를
        반환한다."""
        import random

        # 코너별 임시(랜덤 좌표) 커브 + CV별 클러스터. 이 랜덤
        # 좌표는 다음 단계(matchTransform)에서 라티스 클러스터
        # 위치로 그대로 덮어써지므로 실제 좌표값은 의미 없다
        # (원본 MEL도 rand(-10,10)로 아무 값이나 채움).
        for j in range(4):
            pts = [(random.uniform(-10, 10), random.uniform(-10, 10),
                     random.uniform(-10, 10)) for _ in range(start)]
            created_curve = cmds.curve(degree=1, point=pts)
            curve_name = cmds.rename(created_curve, f"{prefix}_curve_{j}")
            for i in range(start):
                cmds.select(f"{curve_name}.cv[{i}]", replace=True)
                cls = cmds.cluster()
                cmds.rename(cls[1], f"{prefix}_curveClu_{j}_{i}")

        # 라티스 코너 포인트(2 x start x 2)별 클러스터.
        for i in range(2):
            for j in range(2):
                for k in range(start):
                    cmds.select(f"{lat}.pt[{i}][{k}][{j}]", replace=True)
                    lat_cls = cmds.cluster()
                    cmds.rename(lat_cls[1], f"{prefix}_latticeClu_{i}{k}{j}")

        # 커브 클러스터를 대응하는 라티스 클러스터 위치로 매칭.
        _fb_map = {0: (0, 0), 1: (1, 0), 2: (0, 1), 3: (1, 1)}
        for j in range(4):
            front_f, back_f = _fb_map[j]
            for i in range(start):
                cmds.matchTransform(
                    f"{prefix}_curveClu_{j}_{i}",
                    f"{prefix}_latticeClu_{front_f}{i}{back_f}")

        # 커브를 duplicate해서 최종 이름으로 옮기고 원본(임시) 삭제.
        for j in range(4):
            dup = cmds.duplicate(
                f"{prefix}_curve_{j}", renameChildren=True)
            cmds.rename(dup[0], f"{prefix}_lattice_curve_{j}")
            cmds.delete(f"{prefix}_curve_{j}")

        # 2x2(FB/LR) 조합마다 start개 조인트 체인을 만들어 라티스
        # 클러스터 위치에 매칭.
        for i in range(2):
            for j in range(2):
                fb = "back" if j == 0 else "front"
                lr = "right" if i == 0 else "left"
                cmds.select(clear=True)
                jnts = []
                for a in range(start):
                    jn = cmds.joint(position=(0, a * 2, 0))
                    for _ax in ("X", "Y", "Z"):
                        cmds.setAttr(f"{jn}.jointOrient{_ax}", 0)
                    jnts.append(jn)
                cmds.select(clear=True)
                for a in range(start):
                    j_name = cmds.rename(
                        jnts[a], f"{prefix}_lattice_curve_{fb}_{lr}_{a + 1}")
                    cmds.matchTransform(
                        j_name, f"{prefix}_latticeClu_{i}{a}{j}")

        # 라티스 클러스터 정리(더 이상 필요 없음).
        for i in range(2):
            for j in range(2):
                for k in range(start):
                    cmds.delete(f"{prefix}_latticeClu_{i}{k}{j}")

        sel_jnts = cmds.ls(f"{prefix}_lattice_curve_*_*_*") or []
        for each in sel_jnts:
            cmds.makeIdentity(
                each, apply=True, translate=False, rotate=True,
                scale=False, normal=0, preserveNormals=True)

        # BindSkin 조인트(ctrl_count개, 2x2 조합마다). [NEW/V2]
        # 타겟 조인트 번호를 start/mid_jnt 기반으로 동적 계산 —
        # 이전엔 [1,5]/[1,3,5]로 고정돼 있어 start=5가 아니면
        # 잘못된 조인트를 가리키던 버그였다.
        target_joints = ([1, start] if ctrl_count == 2
                          else [1, mid_jnt, start])
        for i in range(2):
            for j in range(2):
                fb = "back" if j == 0 else "front"
                lr = "right" if i == 0 else "left"
                cmds.select(clear=True)
                for l in range(ctrl_count):
                    bj = cmds.joint(
                        position=(0, l, 0),
                        name=f"{prefix}_lattice_curve_BindSkin_"
                             f"{fb}_{lr}_{l + 1}")
                    cmds.select(clear=True)
                    cmds.matchTransform(
                        bj, f"{prefix}_lattice_curve_{fb}_{lr}_"
                            f"{target_joints[l]}")
                    cmds.parent(bj, grp_bindskin)

        # 라티스 전체를 4코너 x start개 조인트로 스킨. [NEW/V2]
        # 하드코딩된 5개 대신 start개로 동적 계산.
        _lat_joint_names = []
        for fb in ("front", "back"):
            for lr in ("right", "left"):
                for a in range(1, start + 1):
                    _lat_joint_names.append(
                        f"{prefix}_lattice_curve_{fb}_{lr}_{a}")
        cmds.select(_lat_joint_names, replace=True)
        cmds.select(lat, add=True)
        _lattice_skin = cmds.skinCluster(
            toSelectedBones=True, bindMethod=0, skinMethod=0,
            normalizeWeights=1, weightDistribution=0,
            obeyMaxInfluences=True, removeUnusedInfluence=False)
        skin_name = cmds.rename(
            _lattice_skin[0], f"{prefix}_skinCluster_head_lattice")

        lat_poses = cmds.listConnections(skin_name, type="dagPose") or []
        if lat_poses:
            cmds.rename(lat_poses[0], f"{prefix}_lattice_bindPose")

        corners = ["back_right", "back_left", "front_right", "front_left"]
        c_i = [0, 1, 0, 1]
        c_j = [0, 0, 1, 1]
        for c in range(4):
            # [NEW/V2] 하드코딩된 5 대신 start로 동적 계산.
            for k in range(start):
                pt = f"{lat}.pt[{c_i[c]}][{k}][{c_j[c]}]"
                jnt = f"{prefix}_lattice_curve_{corners[c]}_{k + 1}"
                cmds.skinPercent(skin_name, pt, transformValue=[(jnt, 1)])

        deform_ctrls = []
        deform_sdks = []
        deform_offsets = []

        for l in range(ctrl_count):
            jn = target_joints[l]
            p_fl = cmds.xform(
                f"{prefix}_lattice_curve_front_left_{jn}", q=True, ws=True,
                translation=True)
            p_fr = cmds.xform(
                f"{prefix}_lattice_curve_front_right_{jn}", q=True, ws=True,
                translation=True)
            p_br = cmds.xform(
                f"{prefix}_lattice_curve_back_right_{jn}", q=True, ws=True,
                translation=True)
            p_bl = cmds.xform(
                f"{prefix}_lattice_curve_back_left_{jn}", q=True, ws=True,
                translation=True)

            crv = cmds.curve(
                degree=1,
                point=[p_fl, p_fr, p_br, p_bl, p_fl, p_fr, p_br, p_bl, p_fl])
            ctrl_name = cmds.rename(
                crv, f"{prefix}_Head_deform_CTRL_{l + 1}")
            cmds.xform(ctrl_name, centerPivots=True)
            cmds.scale(1.25, 1.25, 1.25, ctrl_name, relative=True)
            cmds.makeIdentity(
                ctrl_name, apply=True, translate=False, rotate=False,
                scale=True, normal=0, preserveNormals=True)

            cmds.setAttr(f"{ctrl_name}.visibility", 1)
            cmds.setAttr(
                f"{ctrl_name}.visibility", lock=True, keyable=False,
                channelBox=False)

            sdk_grp = cmds.group(ctrl_name, name=f"{ctrl_name}_SDK")
            off_grp = cmds.group(sdk_grp, name=f"{ctrl_name}_offset")
            c_x = (p_fl[0] + p_fr[0] + p_br[0] + p_bl[0]) / 4.0
            c_y = (p_fl[1] + p_fr[1] + p_br[1] + p_bl[1]) / 4.0
            c_z = (p_fl[2] + p_fr[2] + p_br[2] + p_bl[2]) / 4.0
            for _n in (ctrl_name, sdk_grp, off_grp):
                cmds.xform(_n, ws=True, pivots=(c_x, c_y, c_z))

            self._apply_lattice_ctrl_color(ctrl_name, ctrl_color)

            deform_ctrls.append(ctrl_name)
            deform_sdks.append(sdk_grp)
            deform_offsets.append(off_grp)

        for c in range(4):
            corner = corners[c]
            _ik_nodes = cmds.ikHandle(
                solver="ikSplineSolver", createCurve=False,
                parentCurve=False,
                startJoint=f"{prefix}_lattice_curve_{corner}_1",
                # [NEW/V2] 하드코딩된 _5 대신 start로 동적 계산.
                endEffector=f"{prefix}_lattice_curve_{corner}_{start}",
                curve=f"{prefix}_lattice_curve_{c}")
            cmds.rename(
                _ik_nodes[0], f"{prefix}_lattice_curve_{corner}_ikhandle")
            cmds.rename(
                f"{prefix}_lattice_curve_{c}",
                f"{prefix}_lattice_curve_{corner}")

            _bindskin_names = [
                f"{prefix}_lattice_curve_BindSkin_{corner}_{l + 1}"
                for l in range(ctrl_count)]
            cmds.select(_bindskin_names, replace=True)
            cmds.select(f"{prefix}_lattice_curve_{corner}", add=True)
            _c_skin = cmds.skinCluster(
                toSelectedBones=True, bindMethod=0, skinMethod=0,
                normalizeWeights=1, weightDistribution=0,
                obeyMaxInfluences=True, removeUnusedInfluence=False)
            c_skin_name = cmds.rename(
                _c_skin[0], f"{prefix}_skinCluster_curve_{corner}")

            crv_poses = cmds.listConnections(
                c_skin_name, type="dagPose") or []
            if crv_poses:
                cmds.rename(crv_poses[0], f"{prefix}_{corner}_curve_bindPose")

            for a in range(start - 1):
                cmds.connectAttr(
                    f"{prefix}_lattice_curve_{corner}_{a + 1}.scale",
                    f"{prefix}_lattice_curve_{corner}_{a + 2}.scale",
                    force=True)
            crv_info = cmds.createNode(
                "curveInfo",
                name=f"{prefix}_lattice_curve_{corner}_curveInfo")
            cmds.connectAttr(
                f"{prefix}_lattice_curve_{corner}Shape.worldSpace[0]",
                f"{crv_info}.inputCurve", force=True)

            md_stretch = cmds.createNode(
                "multiplyDivide",
                name=f"{prefix}_lattice_curve_{corner}_Ik_Stretch")
            md_squash = cmds.createNode(
                "multiplyDivide",
                name=f"{prefix}_lattice_curve_{corner}_Ik_Squash")
            md_gscale = cmds.createNode(
                "multiplyDivide",
                name=f"{prefix}_lattice_curve_{corner}_Ik_grobalScale")
            con_st = cmds.createNode(
                "condition", name=f"{prefix}_lattice_curve_{corner}_Ik_con_St")
            con_sq = cmds.createNode(
                "condition", name=f"{prefix}_lattice_curve_{corner}_Ik_con_Sq")
            blnd = cmds.createNode(
                "blendColors",
                name=f"{prefix}_lattice_curve_{corner}_Ik_SS_intensity")

            cmds.setAttr(
                f"{md_gscale}.input1X",
                cmds.arclen(f"{prefix}_lattice_curve_{corner}"))
            cmds.setAttr(f"{md_stretch}.operation", 2)
            cmds.setAttr(f"{md_squash}.operation", 3)
            cmds.setAttr(f"{md_squash}.input2X", -1)
            cmds.setAttr(f"{con_st}.secondTerm", 2)
            cmds.setAttr(f"{con_st}.colorIfTrueR", 1)
            cmds.setAttr(f"{con_sq}.secondTerm", 1)
            cmds.setAttr(f"{con_sq}.colorIfTrueR", 1)
            cmds.setAttr(f"{blnd}.color2R", 1)
            cmds.setAttr(f"{blnd}.color2G", 1)

            cmds.connectAttr(
                f"{crv_info}.arcLength", f"{md_stretch}.input1X", force=True)
            cmds.connectAttr(
                f"{root_ctrl}.{global_scale_attr}", f"{md_gscale}.input2X",
                force=True)
            cmds.connectAttr(
                f"{md_gscale}.outputX", f"{md_stretch}.input2X", force=True)

            cmds.connectAttr(
                f"{md_stretch}.outputX", f"{md_squash}.input1X", force=True)
            cmds.connectAttr(
                f"{md_stretch}.outputX", f"{con_st}.colorIfFalseR",
                force=True)
            cmds.connectAttr(
                f"{md_squash}.outputX", f"{con_sq}.colorIfFalseR",
                force=True)
            cmds.connectAttr(
                f"{con_st}.outColorR", f"{blnd}.color1R", force=True)
            cmds.connectAttr(
                f"{con_sq}.outColorR", f"{blnd}.color1G", force=True)
            cmds.connectAttr(
                f"{head_ctrl}.Head_Deform_SS", f"{con_st}.firstTerm",
                force=True)
            cmds.connectAttr(
                f"{head_ctrl}.Head_Deform_SS", f"{con_sq}.firstTerm",
                force=True)
            cmds.connectAttr(
                f"{head_ctrl}.Head_Deform_SS_Intensity", f"{blnd}.blender",
                force=True)

            cmds.connectAttr(
                f"{blnd}.outputR",
                f"{prefix}_lattice_curve_{corner}_1.scaleY", force=True)
            cmds.connectAttr(
                f"{blnd}.outputG",
                f"{prefix}_lattice_curve_{corner}_1.scaleX", force=True)
            cmds.connectAttr(
                f"{blnd}.outputG",
                f"{prefix}_lattice_curve_{corner}_1.scaleZ", force=True)

            for l in range(ctrl_count):
                cmds.parentConstraint(
                    f"{prefix}_Head_deform_CTRL_{l + 1}",
                    f"{prefix}_lattice_curve_BindSkin_{corner}_{l + 1}",
                    maintainOffset=True)

            cmds.parent(f"{prefix}_lattice_curve_{corner}_1", grp_curve_off)
            cmds.parent(f"{prefix}_lattice_curve_{corner}", grp_ik_off)
            cmds.parent(
                f"{prefix}_lattice_curve_{corner}_ikhandle", grp_ik_off)

        return deform_ctrls, deform_sdks, deform_offsets

    def _build_head_lattice_mode2(
            self, prefix, lat, start, ctrl_count, root_ctrl, head_ctrl,
            global_scale_attr, rot_attr, mid_x, mid_z, min_y, step_y,
            grp_bindskin, grp_curve_off, grp_ik_off, ctrl_color="#ff4800",
            mid_jnt=None, ctrl_radius=None):
        if mid_jnt is None:
            mid_jnt = (start + 1) // 2
        # 컨트롤 원 반지름 — 넘겨받지 못했거나 0에 가까우면(납작한 메시 등) 예전 고정값 15
        if ctrl_radius is None or ctrl_radius < 1e-6:
            ctrl_radius = 15
        """[MODE 2 / Single Chain] 1-Curve 로직 — 원본 MEL
        그대로. deform_ctrls/deform_sdks/deform_offsets 리스트를
        반환한다."""
        center_crv = cmds.curve(
            degree=1,
            point=[(mid_x, min_y + k * step_y, mid_z) for k in range(start)])
        center_crv = cmds.rename(center_crv, f"{prefix}_center_curve")

        cmds.select(clear=True)
        c_jnts = []
        for k in range(start):
            jnt = cmds.joint(
                position=(mid_x, min_y + k * step_y, mid_z),
                name=f"{prefix}_center_jnt_{k + 1}")
            for _ax in ("X", "Y", "Z"):
                cmds.setAttr(f"{jnt}.jointOrient{_ax}", 0)
            c_jnts.append(jnt)

        cmds.select(clear=True)
        # [NEW/V2] 타겟 조인트 번호를 start/mid_jnt 기반으로 동적
        # 계산 — 이전엔 [1,5]/[1,3,5]로 고정돼 있어 start=5가
        # 아니면 잘못된 조인트를 가리키던 버그였다.
        target_joints = ([1, start] if ctrl_count == 2
                          else [1, mid_jnt, start])
        for l in range(ctrl_count):
            bj = cmds.joint(
                position=(0, 0, 0), name=f"{prefix}_center_BindSkin_{l + 1}")
            cmds.select(clear=True)
            cmds.matchTransform(bj, f"{prefix}_center_jnt_{target_joints[l]}")
            cmds.parent(bj, grp_bindskin)

        cmds.select(c_jnts, replace=True)
        cmds.select(lat, add=True)
        _lat_skin = cmds.skinCluster(
            toSelectedBones=True, bindMethod=0, skinMethod=0,
            normalizeWeights=1, weightDistribution=0,
            obeyMaxInfluences=True, removeUnusedInfluence=False)
        skin_name = cmds.rename(
            _lat_skin[0], f"{prefix}_skinCluster_head_lattice")

        lat_poses = cmds.listConnections(skin_name, type="dagPose") or []
        if lat_poses:
            cmds.rename(lat_poses[0], f"{prefix}_center_lattice_bindPose")

        for i in range(2):
            for j in range(2):
                # [NEW/V2] 하드코딩된 5 대신 start로 동적 계산.
                for k in range(start):
                    cmds.skinPercent(
                        skin_name, f"{lat}.pt[{i}][{k}][{j}]",
                        transformValue=[(c_jnts[k], 1)])

        _ik_nodes = cmds.ikHandle(
            solver="ikSplineSolver", createCurve=False, parentCurve=False,
            # [NEW/V2] 하드코딩된 인덱스 4 대신 start-1(배열의
            # 마지막 요소)로 동적 계산.
            startJoint=c_jnts[0], endEffector=c_jnts[start - 1],
            curve=center_crv)
        ik_handle_name = cmds.rename(_ik_nodes[0], f"{prefix}_center_ikhandle")

        cmds.connectAttr(
            f"{head_ctrl}.{rot_attr}", f"{ik_handle_name}.roll", force=True)

        cmds.select(clear=True)
        _bindskin_jnts = [
            f"{prefix}_center_BindSkin_{l + 1}" for l in range(ctrl_count)]
        cmds.select(_bindskin_jnts, replace=True)
        cmds.select(center_crv, add=True)
        _c_skin = cmds.skinCluster(
            toSelectedBones=True, bindMethod=0, skinMethod=0,
            normalizeWeights=1, weightDistribution=0,
            obeyMaxInfluences=True, removeUnusedInfluence=False)
        c_skin_name = cmds.rename(
            _c_skin[0], f"{prefix}_skinCluster_center_curve")

        crv_poses = cmds.listConnections(c_skin_name, type="dagPose") or []
        if crv_poses:
            cmds.rename(crv_poses[0], f"{prefix}_center_curve_bindPose")

        deform_ctrls = []
        deform_sdks = []
        deform_offsets = []

        for l in range(ctrl_count):
            jn = target_joints[l]
            pos = cmds.xform(
                f"{prefix}_center_jnt_{jn}", q=True, ws=True, t=True)

            _crv_nodes = cmds.circle(
                center=(0, 0, 0), normal=(0, 1, 0), sweep=360, radius=ctrl_radius,
                degree=3, useTolerance=False, tolerance=0.01, sections=8,
                constructionHistory=False)
            ctrl_name = cmds.rename(
                _crv_nodes[0], f"{prefix}_Head_deform_CTRL_{l + 1}")
            cmds.xform(ctrl_name, ws=True, translation=pos)

            cmds.makeIdentity(
                ctrl_name, apply=True, translate=True, rotate=True,
                scale=True, normal=0, preserveNormals=True)

            cmds.setAttr(f"{ctrl_name}.visibility", 1)
            cmds.setAttr(
                f"{ctrl_name}.visibility", lock=True, keyable=False,
                channelBox=False)
            for _ch in ("sx", "sy", "sz", "ry"):
                cmds.setAttr(
                    f"{ctrl_name}.{_ch}", lock=True, keyable=False,
                    channelBox=False)

            sdk_grp = cmds.group(ctrl_name, name=f"{ctrl_name}_SDK")
            off_grp = cmds.group(sdk_grp, name=f"{ctrl_name}_offset")
            for _n in (ctrl_name, sdk_grp, off_grp):
                cmds.xform(_n, ws=True, pivots=pos)

            cmds.parentConstraint(
                ctrl_name, f"{prefix}_center_BindSkin_{l + 1}",
                maintainOffset=True)
            self._apply_lattice_ctrl_color(ctrl_name, ctrl_color)
            deform_ctrls.append(ctrl_name)
            deform_sdks.append(sdk_grp)
            deform_offsets.append(off_grp)

        for a in range(start - 1):
            cmds.connectAttr(
                f"{prefix}_center_jnt_{a + 1}.scale",
                f"{prefix}_center_jnt_{a + 2}.scale", force=True)
        crv_info = cmds.createNode(
            "curveInfo", name=f"{prefix}_center_curveInfo")
        cmds.connectAttr(
            f"{center_crv}Shape.worldSpace[0]", f"{crv_info}.inputCurve",
            force=True)

        md_stretch = cmds.createNode(
            "multiplyDivide", name=f"{prefix}_center_Ik_Stretch")
        md_squash = cmds.createNode(
            "multiplyDivide", name=f"{prefix}_center_Ik_Squash")
        md_gscale = cmds.createNode(
            "multiplyDivide", name=f"{prefix}_center_Ik_grobalScale")
        con_st = cmds.createNode(
            "condition", name=f"{prefix}_center_Ik_con_St")
        con_sq = cmds.createNode(
            "condition", name=f"{prefix}_center_Ik_con_Sq")
        blnd = cmds.createNode(
            "blendColors", name=f"{prefix}_center_Ik_SS_intensity")

        cmds.setAttr(
            f"{md_gscale}.input1X", cmds.arclen(center_crv))
        cmds.setAttr(f"{md_stretch}.operation", 2)
        cmds.setAttr(f"{md_squash}.operation", 3)
        cmds.setAttr(f"{md_squash}.input2X", -1)
        cmds.setAttr(f"{con_st}.secondTerm", 2)
        cmds.setAttr(f"{con_st}.colorIfTrueR", 1)
        cmds.setAttr(f"{con_sq}.secondTerm", 1)
        cmds.setAttr(f"{con_sq}.colorIfTrueR", 1)
        cmds.setAttr(f"{blnd}.color2R", 1)
        cmds.setAttr(f"{blnd}.color2G", 1)

        cmds.connectAttr(
            f"{crv_info}.arcLength", f"{md_stretch}.input1X", force=True)
        cmds.connectAttr(
            f"{root_ctrl}.{global_scale_attr}", f"{md_gscale}.input2X",
            force=True)
        cmds.connectAttr(
            f"{md_gscale}.outputX", f"{md_stretch}.input2X", force=True)

        cmds.connectAttr(
            f"{md_stretch}.outputX", f"{md_squash}.input1X", force=True)
        cmds.connectAttr(
            f"{md_stretch}.outputX", f"{con_st}.colorIfFalseR", force=True)
        cmds.connectAttr(
            f"{md_squash}.outputX", f"{con_sq}.colorIfFalseR", force=True)
        cmds.connectAttr(
            f"{con_st}.outColorR", f"{blnd}.color1R", force=True)
        cmds.connectAttr(
            f"{con_sq}.outColorR", f"{blnd}.color1G", force=True)
        cmds.connectAttr(
            f"{head_ctrl}.Head_Deform_SS", f"{con_st}.firstTerm", force=True)
        cmds.connectAttr(
            f"{head_ctrl}.Head_Deform_SS", f"{con_sq}.firstTerm", force=True)
        cmds.connectAttr(
            f"{head_ctrl}.Head_Deform_SS_Intensity", f"{blnd}.blender",
            force=True)

        cmds.connectAttr(
            f"{blnd}.outputR", f"{prefix}_center_jnt_1.scaleY", force=True)
        cmds.connectAttr(
            f"{blnd}.outputG", f"{prefix}_center_jnt_1.scaleX", force=True)
        cmds.connectAttr(
            f"{blnd}.outputG", f"{prefix}_center_jnt_1.scaleZ", force=True)

        cmds.parent(f"{prefix}_center_jnt_1", grp_curve_off)
        cmds.parent(center_crv, grp_ik_off)
        cmds.parent(ik_handle_name, grp_ik_off)

        return deform_ctrls, deform_sdks, deform_offsets

    def _build_skeleton_import_step1(
            self, use_root, use_cog, use_eye, spine_count, neck_count,
            finger_segs, toe_segs, use_ball, use_toe_chains, case_type):
        """Skeleton Importer 1단계 — 원본 MEL executeSkeletonImport()를
        그대로 Python으로 옮긴 것. 하드코딩된 좌표로 L쪽 스켈레톤
        전체를 절차적으로 생성하고, GlobalScale_CTRL(원형 커브)로
        감싼다 — 그 다음 사용자가 이 커브 크기를 직접 조절해서
        스케일을 맞추는 타이밍이 필요하다(2단계 Finalize 버튼으로
        분리해 둔 이유)."""
        fn = lambda base: format_skeleton_base_name(base, case_type)
        cog_y = 65.0

        # 이전 실행에서 남은 GlobalScale_CTRL/"root" 커브 찌꺼기를
        # 먼저 정리한다 — 반드시 관절 생성 "전"에 해야 한다.
        # camelCase/snake_case_lower에서는 fn("Root")가 "root"
        # (소문자)가 되어, 이 정리 코드를 관절 생성 "후"에 두면
        # 방금 만든 Root 관절(과 delete가 재귀 삭제하는 그 자식
        # 전체)을 그대로 지워버리는 버그가 있었다(PascalCase/Snake_Case는 "Root"라 이 충돌이 없어서
        # 안 드러났었음).
        if cmds.objExists("GlobalScale_CTRL"):
            cmds.delete("GlobalScale_CTRL")
        if cmds.objExists("root"):
            cmds.delete("root")

        cmds.select(clear=True)
        parent = ""
        top_joint = ""

        if use_root:
            cmds.select(clear=True)
            jnt = cmds.joint(position=(0, 0, 0), name=fn("Root"))
            parent = jnt
            top_joint = jnt

        pelvis = ""
        spine_parent = ""

        if use_cog:
            cmds.select(clear=True)
            cog = cmds.joint(position=(0, cog_y, 0), name=fn("COG"))
            if parent:
                cmds.parent(cog, parent)
            if not top_joint:
                top_joint = cog

            cmds.select(clear=True)
            pelvis = cmds.joint(position=(0, cog_y, 0), name=fn("Pelvis"))
            cmds.parent(pelvis, cog)
            spine_parent = cog
        else:
            cmds.select(clear=True)
            pelvis = cmds.joint(position=(0, cog_y, 0), name=fn("Pelvis"))
            if parent:
                cmds.parent(pelvis, parent)
            if not top_joint:
                top_joint = pelvis
            spine_parent = pelvis

        last_spine = spine_parent
        cur_y = cog_y
        n_spine = fn("Spine")
        for i in range(1, spine_count + 1):
            cur_y += 6.0
            cmds.select(clear=True)
            spine = cmds.joint(position=(0, cur_y, 0), name=f"{n_spine}_{i}")
            cmds.parent(spine, last_spine)
            last_spine = spine

        last_neck = last_spine
        n_neck = fn("Neck")
        for i in range(1, neck_count + 1):
            cur_y += 4.0
            cmds.select(clear=True)
            neck = cmds.joint(position=(0, cur_y, 0), name=f"{n_neck}_{i}")
            cmds.parent(neck, last_neck)
            last_neck = neck

        cur_y += 5.0
        cmds.select(clear=True)
        head = cmds.joint(position=(0, cur_y, 0), name=fn("Head"))
        cmds.parent(head, last_neck)

        if use_eye:
            cmds.select(clear=True)
            eye = cmds.joint(
                position=(3, cur_y + 5, 5), name=f"{fn('Eye')}_L")
            cmds.parent(eye, head)

        arm_y = cog_y + (spine_count * 6.0) - 2.0
        n_clav = fn("Clavicle")
        n_uparm = fn("UpperArm")
        n_loarm = fn("LowerArm")
        n_hand = fn("Hand")

        cmds.select(clear=True)
        clavicle = cmds.joint(position=(4, arm_y, 0), name=f"{n_clav}_L")
        cmds.parent(clavicle, last_spine)
        cmds.select(clear=True)
        upper_arm = cmds.joint(
            position=(15, arm_y, -1), name=f"{n_uparm}_L")
        cmds.parent(upper_arm, clavicle)
        cmds.select(clear=True)
        lower_arm = cmds.joint(
            position=(30, arm_y, -3), name=f"{n_loarm}_L")
        cmds.parent(lower_arm, upper_arm)
        cmds.select(clear=True)
        hand = cmds.joint(position=(45, arm_y, -3), name=f"{n_hand}_L")
        cmds.parent(hand, lower_arm)

        f_names = ["Thumb", "Index", "Middle", "Ring", "Pinky"]
        f_offsets = [2, 0, -1, -2, -3]
        for f_idx, f_base in enumerate(f_names):
            last_f = hand
            n_fing = fn(f_base)
            for i in range(1, finger_segs + 1):
                pos_z = -3 + f_offsets[f_idx]
                pos_x = 45 + (i * 2.5)
                cmds.select(clear=True)
                f_jnt = cmds.joint(
                    position=(pos_x, arm_y, pos_z),
                    name=f"{n_fing}_{i}_L")
                cmds.parent(f_jnt, last_f)
                last_f = f_jnt

        thigh_y = cog_y - 5.0
        foot_y = 10.0
        calf_y = foot_y + ((thigh_y - foot_y) * 0.5)

        n_thigh = fn("Thigh")
        n_calf = fn("Calf")
        n_foot = fn("Foot")

        cmds.select(clear=True)
        thigh = cmds.joint(position=(8, thigh_y, 0), name=f"{n_thigh}_L")
        cmds.parent(thigh, pelvis)
        cmds.select(clear=True)
        calf = cmds.joint(position=(8, calf_y, 2), name=f"{n_calf}_L")
        cmds.parent(calf, thigh)
        cmds.select(clear=True)
        foot = cmds.joint(position=(8, foot_y, -5), name=f"{n_foot}_L")
        cmds.parent(foot, calf)

        last_foot_parent = foot

        if use_ball:
            cmds.select(clear=True)
            ball = cmds.joint(position=(8, 3, 8), name=f"{fn('Ball')}_L")
            cmds.parent(ball, last_foot_parent)
            last_foot_parent = ball

        # 단일 Toe Joint는 조건 없이 항상 생성(원본 MEL과 동일)
        cmds.select(clear=True)
        toe = cmds.joint(position=(8, 3, 15), name=f"{fn('Toe')}_L")
        cmds.parent(toe, last_foot_parent)

        if use_toe_chains:
            t_names = ["ToeThumb", "ToeIndex", "ToeMiddle", "ToeRing",
                       "ToePinky"]
            t_offsets_x = [-2, -1, 0, 1, 2]
            for t_idx, t_base in enumerate(t_names):
                last_t = last_foot_parent
                n_toechain = fn(t_base)
                for i in range(1, toe_segs + 1):
                    pos_x = 8 + t_offsets_x[t_idx]
                    pos_y = 3
                    pos_z = 8 + (i * 3.5)
                    cmds.select(clear=True)
                    t_jnt = cmds.joint(
                        position=(pos_x, pos_y, pos_z),
                        name=f"{n_toechain}_{i}_L")
                    cmds.parent(t_jnt, last_t)
                    last_t = t_jnt

        circle = cmds.circle(
            center=(0, 0, 0), normal=(0, 1, 0), radius=50,
            constructionHistory=False, name="root")
        global_scale = cmds.rename(circle[0], "GlobalScale_CTRL")

        if top_joint and cmds.objExists(top_joint):
            cmds.parent(top_joint, global_scale)

        self._log(
            tr("Skeleton Importer: 1단계(L) 생성 완료 — "
            "GlobalScale_CTRL 커브 크기를 지금 조절해 주십시오."))

    def _build_skeleton_import_finalize(
            self, finger_segs, toe_segs, case_type):
        """Skeleton Importer 2단계 — 원본 MEL finalizeSkeleton()을
        그대로 옮긴 것. freeze → mirror L→R → 부위별 정밀 오리엔트 →
        Preferred Angle 순서로 실행한다."""
        fn = lambda base: format_skeleton_base_name(base, case_type)

        # ① freezeImportedSkeleton
        if cmds.objExists("GlobalScale_CTRL"):
            cmds.select("GlobalScale_CTRL", replace=True)
            try:
                cmds.makeIdentity(
                    apply=True, translate=True, rotate=True, scale=True,
                    normal=0, preserveNormals=True)
            except Exception:
                pass
            # type="transform"으로 처음부터 셰이프(nurbsCurve)를
            # 걸러낸다 — 안 걸러내면 셰이프도 같이 넘어가서
            # "parent 명령은 transform 노드에만 적용됨" 경고가
            # 뜬다(원본 MEL은 catchQuiet로 이 경고까지 삼키고
            # 있었는데, Maya의 warning()은 예외를 던지지 않아서
            # try/except로는 안 잡힌다).
            kids = cmds.listRelatives(
                "GlobalScale_CTRL", children=True, type="transform") or []
            for k in kids:
                try:
                    cmds.parent(k, world=True)
                except Exception:
                    pass
            try:
                cmds.delete("GlobalScale_CTRL")
            except Exception:
                pass
        else:
            self._log(tr("Skeleton Importer: GlobalScale_CTRL을 찾을 수 없습니다."))

        # ② mirrorSkeletonLtoR
        l_roots = [f"{fn('Clavicle')}_L", f"{fn('Thigh')}_L",
                   f"{fn('Eye')}_L"]
        for r in l_roots:
            if cmds.objExists(r):
                try:
                    cmds.mirrorJoint(
                        r, mirrorYZ=True, mirrorBehavior=True,
                        searchReplace=("_L", "_R"))
                except Exception:
                    pass

        # ③ orientImportedSkeleton
        n_root, n_cog, n_pelvis = fn("Root"), fn("COG"), fn("Pelvis")
        n_spine1 = f"{fn('Spine')}_1"
        n_head, n_eye = fn("Head"), fn("Eye")
        n_clav, n_hand = fn("Clavicle"), fn("Hand")
        n_index, n_middle = f"{fn('Index')}_1", f"{fn('Middle')}_1"
        n_ring, n_pinky = f"{fn('Ring')}_1", f"{fn('Pinky')}_1"
        n_thumb = f"{fn('Thumb')}_1"
        n_thigh = fn("Thigh")
        n_toe = fn("Toe")

        # Root 트릭 — COG/Pelvis를 임시 복제해서 그 축을 Root에 빌려온다
        if cmds.objExists(n_root):
            target = n_cog if cmds.objExists(n_cog) else (
                n_pelvis if cmds.objExists(n_pelvis) else "")
            if target:
                dup = cmds.duplicate(target)
                try:
                    cmds.parent(target, world=True)
                    cmds.joint(
                        n_root, edit=True, orientJoint="zxy",
                        secondaryAxisOrient="ydown", children=True,
                        zeroScaleOrient=True)
                except Exception:
                    pass
                try:
                    cmds.delete(dup[0])
                except Exception:
                    pass
                try:
                    cmds.parent(target, n_root)
                except Exception:
                    pass
            else:
                try:
                    cmds.joint(
                        n_root, edit=True, orientJoint="zxy",
                        secondaryAxisOrient="ydown", children=True,
                        zeroScaleOrient=True)
                except Exception:
                    pass

        def _orient_none(name):
            if cmds.objExists(name):
                try:
                    cmds.joint(name, edit=True, orientJoint="none")
                except Exception:
                    pass

        def _orient(name, oj, sao):
            if cmds.objExists(name):
                try:
                    cmds.joint(
                        name, edit=True, orientJoint=oj,
                        secondaryAxisOrient=sao, children=True,
                        zeroScaleOrient=True)
                except Exception:
                    pass

        # 일반화 규칙(Center)
        _orient_none(n_pelvis)
        _orient(n_spine1, "yxz", "xup")
        _orient_none(n_head)
        _orient_none(f"{n_eye}_L")
        _orient_none(f"{n_eye}_R")

        # 팔 & 손가락 (L)
        _orient(f"{n_clav}_L", "xyz", "yup")
        _orient_none(f"{n_hand}_L")
        for f in (f"{n_index}_L", f"{n_middle}_L", f"{n_ring}_L",
                  f"{n_pinky}_L"):
            _orient(f, "xyz", "zup")
        _orient(f"{n_thumb}_L", "xyz", "ydown")

        # 팔 & 손가락 (R)
        n_index_r = f"{fn('Index')}_1_R"
        n_middle_r = f"{fn('Middle')}_1_R"
        n_ring_r = f"{fn('Ring')}_1_R"
        n_pinky_r = f"{fn('Pinky')}_1_R"
        n_thumb_r = f"{fn('Thumb')}_1_R"

        _orient(f"{n_clav}_R", "xyz", "ydown")
        _orient_none(f"{n_hand}_R")
        for f in (n_index_r, n_middle_r, n_ring_r, n_pinky_r):
            _orient(f, "xyz", "zdown")
        _orient(n_thumb_r, "xyz", "yup")

        # 다리 (L & R 동일)
        for s in ("_L", "_R"):
            _orient(f"{n_thigh}{s}", "xyz", "xdown")

        # 단일 Toe Joint
        for s in ("_L", "_R"):
            _orient_none(f"{n_toe}{s}")

        # 손가락/발가락 끝 마디(End Joints) none 처리
        all_fingers = ["Thumb", "Index", "Middle", "Ring", "Pinky"]
        all_toes = ["ToeThumb", "ToeIndex", "ToeMiddle", "ToeRing",
                    "ToePinky"]
        for s in ("_L", "_R"):
            for f_base in all_fingers:
                _orient_none(f"{fn(f_base)}_{finger_segs}{s}")
            for t_base in all_toes:
                _orient_none(f"{fn(t_base)}_{toe_segs}{s}")

        # ④ setPreferredAngles
        arm_parts = ["UpperArm", "LowerArm", "Hand"]
        leg_parts = ["Thigh", "Calf", "Foot", "Ball", "Toe"]
        toe_bases = ["ToeThumb", "ToeIndex", "ToeMiddle", "ToeRing",
                     "ToePinky"]
        for s in ("_L", "_R"):
            for part in arm_parts + leg_parts:
                jn = f"{fn(part)}{s}"
                if cmds.objExists(jn):
                    try:
                        cmds.setAttr(f"{jn}.preferredAngleY", -90)
                    except Exception:
                        pass
            for t in toe_bases:
                jn = f"{fn(t)}_1{s}"
                if cmds.objExists(jn):
                    try:
                        cmds.setAttr(f"{jn}.preferredAngleY", -90)
                    except Exception:
                        pass

        self._log(
            tr("Skeleton Importer: 2단계(Finalize) 완료 — "
            "Freeze → Mirror → Orient → Preferred Angle"))

    def _build_head_lattice_deformer(
            self, start, root_ctrl, head_ctrl, global_scale_attr,
            deform_mode, ctrl_count, roll_axis, ctrl_color="#ff4800"):
        """Lattice Deform 메인 진입점 — 제공된 MEL
        (buildHeadLatticeDeformer)을 그대로 Python으로 옮긴 것.
        Guide/CTRL Build 시스템과 무관하게 완전히 독립적으로
        작동한다(대상 메쉬는 현재 선택 기반, 컨트롤러/어트리뷰트
        이름은 인자로 받은 텍스트 그대로 사용)."""
        sel = cmds.ls(selection=True) or []
        if not sel:
            self._log(
                tr("Lattice Deform: 라티스를 적용할 메쉬(들)를 "
                "먼저 선택해 주십시오!"))
            return
        # 접두어는 메쉬의 짧은 이름 — 메쉬와 부모 널 이름이 같으면(CosmoBunny) ls가
        # "널|메쉬" 경로로 돌려줘서 group(name=…)이 '|'를 '_'로 바꾸며 경고를 냈다.
        # 경로·네임스페이스를 떼고, 노드 이름에 못 쓰는 글자는 미리 '_'로.
        prefix = re.sub(r"[^A-Za-z0-9_]", "_", sel[0].split("|")[-1].split(":")[-1])
        if prefix[:1].isdigit():
            prefix = "_" + prefix

        if not cmds.objExists(root_ctrl):
            self._log(tr("Lattice Deform: {p0}을 찾지 못했습니다.", p0=root_ctrl))
            return
        if not cmds.objExists(head_ctrl):
            self._log(tr("Lattice Deform: {p0}을 찾지 못했습니다.", p0=head_ctrl))
            return
        if not cmds.objExists(f"{root_ctrl}.{global_scale_attr}"):
            self._log(
                tr("Lattice Deform: {p0}.{p1}을 찾지 못했습니다.", p0=root_ctrl, p1=global_scale_attr))
            return

        rot_attr = {"X": "rotateX", "Y": "rotateY", "Z": "rotateZ"}[roll_axis]

        # 라티스(Lattice) 생성 — objectCentered=True, outsideLattice=1
        # cmds.lattice()의 반환 배열은 [0]=ffd 디포머 노드,
        # [1]=lattice transform, [2]=base transform(MEL 원문도
        # $latNodes[1]/$latNodes[2]를 씀, [0]은 안 쓰고 버림) —
        # [0]/[1]로 잘못 매핑해서 lat이 transform이 아니라 디포머
        # 노드가 되어버렸고, 그 뒤 xform(transform 전용 명령)이
        # 조용히 실패하던 게 근본 원인이었다.
        self._log(tr("HLD 진단: lattice 생성 시작"))
        cmds.select(sel, replace=True)
        _lat_nodes = cmds.lattice(
            divisions=(2, start, 2), objectCentered=True, outsideLattice=1)
        self._log(tr("HLD 진단: lattice() 반환값 = {p0}", p0=_lat_nodes))
        lat = cmds.rename(_lat_nodes[1], f"{prefix}_lattice")
        base = cmds.rename(_lat_nodes[2], f"{prefix}_Base")
        self._log(tr("HLD 진단: lat={p0}, base={p1} 생성 완료", p0=lat, p1=base))

        # 라티스 바운딩 박스(크기) 측정
        bb = cmds.xform(lat, q=True, ws=True, boundingBox=True)
        mid_x = (bb[0] + bb[3]) / 2.0
        mid_z = (bb[2] + bb[5]) / 2.0
        min_y = bb[1]
        max_y = bb[4]
        step_y = (max_y - min_y) / (start - 1.0)
        # Mode 2 컨트롤 원 반지름: 라티스 가로 폭(X·Z 중 긴 쪽)의 절반 × 1.25 —
        # Mode 1 사각형(네 모서리 × 1.25)과 같은 1.25배 규칙(예전엔 메시 크기와 상관없이 15)
        ctrl_radius = max(bb[3] - bb[0], bb[5] - bb[2]) * 0.5 * 1.25
        self._log(tr("HLD 진단: 바운딩 박스 측정 완료 — {p0}", p0=bb))

        # 공통 그룹 미리 생성
        grp_bindskin = cmds.group(
            empty=True, name=f"{prefix}_lattice_curve_BindSkin_offset")
        grp_curve_off = cmds.group(
            empty=True, name=f"{prefix}_lattice_curve_offset")
        grp_ik_off = cmds.group(
            empty=True, name=f"{prefix}_lattice_IK_offset")
        deform_ctrl_grp = cmds.group(
            empty=True, name=f"{prefix}_Head_deform_CTRL_grp")
        self._log(tr("HLD 진단: 공통 그룹 4개 생성 완료"))

        # S&S 속성 추가 (Enum 형태)
        if not cmds.attributeQuery(
                "Head_Deform_SS", node=head_ctrl, exists=True):
            cmds.addAttr(
                head_ctrl, longName="Head_Deform_SS", attributeType="enum",
                enumName="Both:Stretch:Squash", keyable=True)
        if not cmds.attributeQuery(
                "Head_Deform_SS_Intensity", node=head_ctrl, exists=True):
            cmds.addAttr(
                head_ctrl, longName="Head_Deform_SS_Intensity",
                attributeType="double", min=0, max=1, defaultValue=1.0,
                keyable=True)
        # [NEW/V2] 중앙 조인트 인덱스 동적 계산 — start가 5가 아닌
        # 경우(예: 3, 10)에도 컨트롤러 3개(Bottom/Mid/Top) 배치의
        # "Mid" 위치가 항상 정확한 중간 조인트를 가리키도록 한다
        # (제공된 V2 반영 — 이전엔 곳곳에 5/[1,3,5]가
        # 하드코딩돼 있어 start=5 외 값에서 동적으로 반응하지
        # 않던 버그였다).
        mid_jnt = (start + 1) // 2

        self._log(tr("HLD 진단: Head_Deform_SS 속성 추가 완료, 모드 {p0} 진입", p0=deform_mode))

        if deform_mode == 1:
            deform_ctrls, deform_sdks, deform_offsets = \
                self._build_head_lattice_mode1(
                    prefix, lat, start, ctrl_count, root_ctrl, head_ctrl,
                    global_scale_attr, grp_bindskin, grp_curve_off,
                    grp_ik_off, ctrl_color, mid_jnt)
        else:
            deform_ctrls, deform_sdks, deform_offsets = \
                self._build_head_lattice_mode2(
                    prefix, lat, start, ctrl_count, root_ctrl, head_ctrl,
                    global_scale_attr, rot_attr, mid_x, mid_z, min_y,
                    step_y, grp_bindskin, grp_curve_off, grp_ik_off,
                    ctrl_color, mid_jnt, ctrl_radius=ctrl_radius)

        # ── 공통 그룹핑 및 스케일 / Constraint 계층 정리 ──
        for offset in deform_offsets:
            cmds.parent(offset, deform_ctrl_grp)

        for _ax in ("X", "Y", "Z"):
            cmds.connectAttr(
                f"{root_ctrl}.{global_scale_attr}",
                f"{deform_ctrl_grp}.scale{_ax}", force=True)

        for offset in deform_offsets:
            cmds.parentConstraint(head_ctrl, offset, maintainOffset=True)

        # MEL 원문: parent $grpBindSkin $grpCurveOff $grpIKOff — MEL의
        # parent 명령은 마지막 인자가 부모라, grpBindSkin과 grpCurveOff
        # 둘 다 grpIKOff의 자식이 되어야 한다. 이걸 cmds.parent(grp_
        # bindskin, grp_curve_off)로 잘못 옮겨서 grp_curve_off 자체가
        # grp_ik_off 밑으로 안 들어가고 완전히 별개 최상위 그룹으로
        # 남던 버그였다.
        cmds.parent(grp_bindskin, grp_ik_off)
        cmds.parent(grp_curve_off, grp_ik_off)

        for _grp in (grp_bindskin, grp_curve_off):
            for _ax in ("X", "Y", "Z"):
                cmds.connectAttr(
                    f"{root_ctrl}.{global_scale_attr}",
                    f"{_grp}.scale{_ax}", force=True)

        grp_base_local = cmds.group(
            empty=True, name=f"{prefix}_lattice_base_local")
        grp_base_off = cmds.group(
            empty=True, name=f"{prefix}_lattice_base_offset")
        cmds.parent(grp_base_local, grp_base_off)
        cmds.parent(base, grp_base_local)
        cmds.xform(grp_base_local, centerPivots=True)

        grp_lat_local = cmds.group(
            empty=True, name=f"{prefix}_lattice_local")
        grp_lat_off = cmds.group(
            empty=True, name=f"{prefix}_lattice_offset")
        cmds.parent(grp_lat_local, grp_lat_off)
        cmds.parent(lat, grp_lat_local)
        cmds.xform(grp_lat_local, centerPivots=True)

        cmds.parentConstraint(head_ctrl, grp_base_local, maintainOffset=True)
        for _ax in ("X", "Y", "Z"):
            cmds.connectAttr(
                f"{root_ctrl}.{global_scale_attr}",
                f"{grp_base_off}.scale{_ax}", force=True)

        cmds.setAttr(f"{head_ctrl}.Head_Deform_SS_Intensity", 1)

        master_rig_grp = cmds.group(
            empty=True, name=f"{prefix}_lattice_setup_grp")
        cmds.parent(grp_ik_off, grp_base_off, grp_lat_off, master_rig_grp)
        cmds.setAttr(f"{master_rig_grp}.visibility", 0)

        # 이번 빌드의 최상위 그룹 2개(master_rig_grp, deform_ctrl_grp
        # — 서로 별개 트리라 둘 다 추적해야 함)를 초기화 목록에
        # 추가하고, 초기화 버튼을 노출한다.
        if not hasattr(self, "_lattice_deform_roots"):
            self._lattice_deform_roots = []
        self._lattice_deform_roots.extend([master_rig_grp, deform_ctrl_grp])
        if hasattr(self, "_lattice_deform_reset_btn"):
            self._lattice_deform_reset_btn.setVisible(True)

        # 피커용 Deform 내역 — Lattice 컨트롤 그룹에 riso_deform 속성(그룹을 지우면 같이 사라짐).
        # 바디 리그의 rig_GRP 속성과는 따로 둔다(적용 시점·주인이 다름).
        try:
            from ..core import manifest as _mf
            from ...version import RISO_VERSION       # 패키지 최상위 riso_rig/version.py
            _crvs = cmds.listRelatives(deform_ctrl_grp, allDescendents=True, type="nurbsCurve", fullPath=True) or []
            _deform_ctrls = []
            for _c in _crvs:
                _t = (cmds.listRelatives(_c, parent=True) or [None])[0]
                if _t and _t not in _deform_ctrls:
                    _deform_ctrls.append(_t)
            _mf.write_deform_attrs(deform_ctrl_grp, "head_lattice", deform_mode, sel[0].split("|")[-1],
                                   _deform_ctrls, RISO_VERSION)
            self._log(tr("피커용 Deform 내역: Head Lattice 컨트롤 {p0}개 기록", p0=len(_deform_ctrls)))
        except Exception as _mfe:  # noqa: BLE001
            self._log(tr("피커용 Deform 내역 쓰기 실패: {p0}", p0=_mfe), "경고")

        self._log(
            tr("Lattice Deform 생성 완료 — 백그라운드 노드"
            "(bindPose/dagPose) 네이밍 클린업 완료"))

    def _find_comp(self, comp_type: str, name: str = None, side: str = None):
        """self._detected에서 조건에 맞는 첫 컴포넌트를 찾아 반환."""
        for comp in self._detected:
            if comp.comp_type != comp_type:
                continue
            if name is not None and comp.name != name:
                continue
            if side is not None and comp.side != side:
                continue
            return comp
        return None

    # ── L→R 셰이프 미러링 ────────────────────────────────

    def _register_value_mirror(self, row_layout, r_spins, l_spins, extra_hide_widgets=None):
        """Offset 개수 전용이 아닌 일반 스핀박스(Length Offset/
        LockKnee PV Scale/IK Softness 등)에 "◀ L 미러링 적용됨"
        시각 전환을 등록한다. r_spins/l_spins는 리스트 — 한 행에
        스핀박스가 여러 개(Length Offset의 최솟값+최댓값 등)면
        전부 함께 숨기고 라벨 하나로 대체한다. extra_hide_widgets는
        값은 없지만(QLabel 등) 스핀박스와 함께 숨겨야 하는 위젯들
        ("최솟값"/"최댓값"/"배율" 같은 설명 라벨) — 이걸 안 숨기면
        스핀박스는 사라졌는데 라벨끼리 겹쳐 보이는 문제가 생긴다.
        row_layout(그 스핀박스들이 들어있는 QHBoxLayout)에 미러링
        라벨을 하나 끼워넣고, self._value_mirror_rows에 등록해서
        _on_mirror_toggled가 라이브로 보이기/숨기기를 전환할 수
        있게 한다. 초기 표시 상태는 현재 Mirror 전역 설정을 그대로
        따른다."""
        _label = QtWidgets.QLabel(tr("◀ L 미러링 적용됨"))
        _label.setStyleSheet("color:#88bbff;font-size:11px;font-style:italic;")
        _label.setVisible(False)
        # addWidget이 아니라 첫 스핀박스가 있던 인덱스에 insertWidget —
        # addStretch()가 이미 끝에 걸려있는 행이라, 그냥 addWidget하면
        # 라벨이 stretch를 뚫고 맨 오른쪽 끝까지 밀려나 다른 행의
        # 라벨(필드명 바로 옆)과 정렬이 안 맞아 보인다.
        _first_spin_idx = row_layout.indexOf(r_spins[0])
        if _first_spin_idx >= 0:
            row_layout.insertWidget(_first_spin_idx, _label)
        else:
            row_layout.addWidget(_label)
        _hide_widgets = list(r_spins) + list(extra_hide_widgets or [])
        self._value_mirror_rows.append((_hide_widgets, list(l_spins), _label))
        if self._mirror_lr_enabled:
            for _w in _hide_widgets:
                _w.setVisible(False)
            _label.setVisible(True)

    def _on_mirror_toggled(self, checked: bool):
        self._mirror_lr_enabled = checked
        for r_sel, _l_sel in self._mirror_pairs:
            r_sel.set_mirrored(checked)
        for row, _r_combo, _l_combo in self._orient_mirror_pairs:
            row.set_mirrored(checked)
        for r_section, _r_spin, _l_spin in self._offset_mirror_pairs:
            r_section.set_offset_mirrored(checked)
        for _r_spins, _l_spins, _label in self._value_mirror_rows:
            for _r_spin in _r_spins:
                _r_spin.setVisible(not checked)
            _label.setVisible(checked)
        for r_section, l_section in self._enabled_mirror_pairs:
            r_section.set_enabled_mirrored(checked)
            if checked:
                r_section.chk.setChecked(l_section.chk.isChecked())

    def _register_enabled_mirror(self, r_section, l_section):
        """R 섹션의 On/Off 체크박스를 L 섹션에 라이브로 미러링
        등록한다. L의 체크박스가 바뀔 때마다(Mirror L/R이 켜져
        있을 때만) 즉시 R에 전파되고, R의 체크박스 자체는 숨겨져서
        "이건 L을 따라간다"가 명확해진다. Clavicle/Arm/Twist/
        Finger/Leg/Toe 등 On/Off가 있는 모든 섹션 쌍에서 공통으로
        쓰는 등록 지점."""
        self._enabled_mirror_pairs.append((r_section, l_section))
        l_section.chk.stateChanged.connect(
            lambda s, r=r_section: (
                r.chk.setChecked(bool(s)) if self._mirror_lr_enabled else None
            )
        )
        r_section.set_enabled_mirrored(self._mirror_lr_enabled)
        if self._mirror_lr_enabled:
            r_section.chk.setChecked(l_section.chk.isChecked())

    def _on_mirror_axis_changed(self, axis: str):
        self._mirror_axis = axis

    def _mirror_register(self, side: str, r_selector, l_key: str):
        """side=='R'일 때만 호출: l_key에 해당하는 L 셀렉터를 찾아
        r_selector와 미러 쌍으로 등록하고, 현재 토글 상태를 즉시 반영."""
        if side != "R":
            return
        l_selector = self._shape_selectors.get(l_key)
        if l_selector is None:
            return
        self._mirror_pairs.append((r_selector, l_selector))
        r_selector.set_mirrored(self._mirror_lr_enabled)

    def _mirror_shape_value(self, value: str) -> str:
        """value가 씬에 실제 존재하는 nurbsCurve(=사용자 지정 커브)면
        CV를 월드스페이스에서, 커브 자신의 피벗을 반사면 중심으로
        삼아 반전해서 복제한 뒤 그 이름을 반환한다. 사전 등록 셰이프
        이름(씬에 없는 문자열)이면 그대로 반환 — 사전 등록 셰이프는
        이미 side별 회전 테이블이 알아서 처리하므로 지오메트리
        미러링이 필요 없다.

        시행착오 기록:
        1차: scale=-1 + makeIdentity(freeze) — Maya가 음수 스케일을
             freeze할 때 순수 CV로만 굽지 않고 회전값으로 흡수시켜
             버려서, 위치는 맞는데 회전이 어긋났다.
        2차: CV를 objectSpace에서 직접 반전 — 커브가 임의로 회전된
             부모 그룹(예: group6/group2) 아래 중첩돼 있으면, 반전
             축이 캐릭터의 실제 좌우 방향이 아니라 그 그룹의 로컬 축
             방향이 되어버려 결과가 사방으로 튀었다(실측 확인됨).
        3차(현재): CV를 worldSpace에서, '커브 자신의 월드 피벗'을
             반사면 중심으로 반전한다. 부모 계층 회전과 무관하게
             항상 캐릭터의 실제 월드축 기준으로 반전되고, 피벗
             위치는 그대로 유지되어 다운스트림의 피벗 재계산과도
             충돌하지 않는다."""
        if not value or not cmds.objExists(value):
            self._log(tr("  [미러링] '{p0}' 는 씬에 없음 → 사전등록 셰이프로 간주, 그대로 사용", p0=value))
            return value
        shapes = cmds.listRelatives(value, shapes=True, type="nurbsCurve") or []
        if cmds.nodeType(value) != "nurbsCurve" and not shapes:
            self._log(tr("  [미러링] '{p0}' 는 nurbsCurve가 아님 → 그대로 사용", p0=value))
            return value
        try:
            dup = cmds.duplicate(value, renameChildren=True)[0]
            _children = cmds.listRelatives(dup, children=True, type="transform") or []
            if _children:
                cmds.delete(_children)
            # 월드스페이스 + '자기 자신의 피벗' 기준으로 반사한다.
            # objectSpace는 이 커브가 걸려있는 부모 그룹(group6/group2 등)
            # 이 임의로 회전돼 있으면 그 로컬 축 방향으로 반전되어버려서
            # 캐릭터의 실제 좌우 방향과 무관하게 튀는 문제가 있었다(확인됨).
            # 월드 원점 기준 반사도 안 된다 — 캐릭터가 월드 X=0에 정확히
            # 있지 않으면 틀어진다. 그래서 '커브 자신의 월드 피벗'을
            # 반사면의 중심으로 삼는다 — 피벗 위치는 그대로, 피벗을
            # 기준으로 한 상대 형태만 좌우가 뒤집힌다.
            piv = cmds.xform(dup, query=True, worldSpace=True, rotatePivot=True)
            axis_idx = {"X": 0, "Y": 1, "Z": 2}[self._mirror_axis.upper()]
            cvs = cmds.ls(f"{dup}.cv[*]", flatten=True)
            for cv in cvs:
                pos = cmds.xform(cv, query=True, worldSpace=True, translation=True)
                pos[axis_idx] = 2 * piv[axis_idx] - pos[axis_idx]
                cmds.xform(cv, worldSpace=True, translation=pos)
            self._mirror_temp_nodes.append(dup)
            self._log(tr("  [미러링] '{p0}' → '{p1}' (축={p2}, 피벗={p3} 기준 CV {p4}개 반전)", p0=value, p1=dup, p2=self._mirror_axis, p3=['%.2f' % p for p in piv], p4=len(cvs)))
            return dup
        except Exception as _e:
            self._log(tr("  [미러링] 실패({p0}): {p1} — 미러링 없이 원본 값 사용", p0=value, p1=_e))
            return value

    def _apply_shape_mirroring(self):
        """빌드 직전에 호출. 토글 OFF면 아무것도 하지 않는다.
        토글 ON이면 등록된 각 (R셀렉터, L셀렉터) 쌍에 대해 L의 현재
        상태(사전등록/사용자지정, 개별 지정 포함)를 읽어 R 위젯의
        내부 값에 그대로 반영한다 — 이후 R의 get_shape()가 자연스럽게
        미러링된 값을 반환하게 된다."""
        if not self._mirror_lr_enabled or not (self._mirror_pairs or self._orient_mirror_pairs):
            return
        self._log(tr("L→R 미러링: 시작 — 축={p0}, 대상 {p1}쌍", p0=self._mirror_axis, p1=len(self._mirror_pairs)))
        self._mirror_saved_state = []
        for r_sel, l_sel in self._mirror_pairs:
            _snap = {
                "sel": r_sel,
                "mode": r_sel._mode,
                "selected": r_sel._selected,
                "custom_text": r_sel.custom_edit.text(),
            }
            if isinstance(r_sel, MultiShapeSelector):
                _snap["per_checked"] = r_sel._chk_per.isChecked()
                _snap["per_texts"] = {k: e.text()
                                       for k, e in r_sel._per_edits.items()}
            self._mirror_saved_state.append(_snap)

            if l_sel._mode == "preset":
                r_sel._mode = "preset"
                r_sel._selected = l_sel._selected
                self._log(tr("L→R 미러링: 사전등록 셰이프 그대로 사용: '{p0}'", p0=l_sel._selected))
            else:
                r_sel._mode = "custom"
                _l_val = l_sel.get_shape()
                _r_val = self._mirror_shape_value(_l_val)
                r_sel.custom_edit.setText(_r_val)
                self._log(tr("L→R 미러링: 사용자 지정 셰이프: '{p0}' → '{p1}'", p0=_l_val, p1=_r_val))
            if isinstance(r_sel, MultiShapeSelector) and isinstance(l_sel, MultiShapeSelector):
                # setChecked가 toggled 시그널을 그대로 쏘면 _on_per_toggle이
                # set_mirrored(True)로 숨겨둔 _per_panel/_btn_bulk를 다시
                # 노출시켜버린다 — 값만 맞춰야 하므로 시그널은 잠근다.
                r_sel._chk_per.blockSignals(True)
                r_sel._chk_per.setChecked(l_sel.is_per_component())
                r_sel._chk_per.blockSignals(False)
                for (_rk, r_edit), (_lk, l_edit) in zip(
                        r_sel._per_edits.items(), l_sel._per_edits.items()):
                    l_text = l_edit.text().strip()
                    if l_text:
                        _r_text = self._mirror_shape_value(l_text)
                        r_edit.setText(_r_text)
                        self._log(tr("L→R 미러링: 개별 지정 '{p0}': '{p1}' → '{p2}'", p0=_lk, p1=l_text, p2=_r_text))
                    else:
                        r_edit.setText("")
            # 값 반영 과정에서 혹시 다른 경로로 노출된 게 있어도 마지막에
            # 한 번 더 확실히 숨긴다(멱등 — 이미 숨겨져 있으면 아무 효과 없음).
            r_sel.set_mirrored(True)

        # 드롭다운(IK 컨트롤 정렬 등)은 셰이프가 아니라 단순 선택값이라,
        # L의 현재 선택을 R에 그대로 복사한다(지오메트리 반전 불필요).
        self._orient_mirror_saved_state = []
        for row, r_combo, l_combo in self._orient_mirror_pairs:
            self._orient_mirror_saved_state.append((r_combo, r_combo.currentIndex()))
            r_combo.setCurrentIndex(l_combo.currentIndex())
            self._log(tr("L→R 미러링: 정렬 드롭다운: '{p0}' 그대로 사용", p0=l_combo.currentText()))

        # Offset 개수도 L 값을 그대로 R에 복사한다.
        self._offset_mirror_saved_state = []
        for _r_section, r_spin, l_spin in self._offset_mirror_pairs:
            self._offset_mirror_saved_state.append((r_spin, r_spin.value()))
            r_spin.setValue(l_spin.value())
            self._log(tr("L→R 미러링: Offset 개수: {p0} 그대로 사용", p0=l_spin.value()))

        self._log(tr("L→R 미러링: 완료 — 임시 노드 {p0}개 생성됨", p0=len(self._mirror_temp_nodes)))

    def _restore_mirror_state(self):
        """_apply_shape_mirroring()이 빌드 직전에 R 위젯에 덮어쓴 값을
        빌드 후 원래대로 되돌린다. 미러링용 임시 커브는 빌드 후
        삭제되므로, 되돌리지 않으면 R 필드에 이미 사라진 커브 이름이
        그대로 남아 다음 빌드에서 문제를 일으킨다."""
        for snap in getattr(self, "_mirror_saved_state", []):
            r_sel = snap["sel"]
            r_sel._mode = snap["mode"]
            r_sel._selected = snap["selected"]
            r_sel.custom_edit.setText(snap["custom_text"])
            if isinstance(r_sel, MultiShapeSelector) and "per_checked" in snap:
                r_sel._chk_per.blockSignals(True)
                r_sel._chk_per.setChecked(snap["per_checked"])
                r_sel._chk_per.blockSignals(False)
                for k, e in r_sel._per_edits.items():
                    e.setText(snap["per_texts"].get(k, ""))
            # 미러링이 여전히 켜져 있으면 다시 숨김 상태로, 꺼져 있으면
            # 복원된 원래 값 기준으로 UI를 정상 노출한다.
            r_sel.set_mirrored(self._mirror_lr_enabled)
        self._mirror_saved_state = []

        for r_combo, orig_index in getattr(self, "_orient_mirror_saved_state", []):
            r_combo.setCurrentIndex(orig_index)
        self._orient_mirror_saved_state = []

        for r_spin, orig_value in getattr(self, "_offset_mirror_saved_state", []):
            r_spin.setValue(orig_value)
        self._offset_mirror_saved_state = []

    def _cleanup_mirror_temp_nodes(self):
        if not self._mirror_temp_nodes:
            return
        _n = 0
        for n in self._mirror_temp_nodes:
            if cmds.objExists(n):
                try:
                    cmds.delete(n)
                    _n += 1
                except Exception:
                    pass
        self._log(tr("L→R 미러링: 임시 미러 커브 {p0}개 정리 완료", p0=_n))
        self._mirror_temp_nodes = []

    def _ensure_r_locator_group(self):
        """
        CTRL Build(전체 또는 개별 섹션) 시작 시 가장 먼저 호출된다.

        단순히 l_locator_GRP 전체를 복제해서 scaleX=-1로 뒤집는
        방식은 정확하지 않았다 — 그룹 전체에 스케일을 걸고 자식의
        회전까지 freeze로 흡수시키는 과정에서, 본의 회전축까지
        같이 반전되어 버려 위치/축이 모두 어긋났다.

        대신 각 L locator마다 다음을 계산한다:
          1. 그 locator가 참조한 L 본(refBone attribute로 저장된
             값)의 위치를 구한다.
          2. locator 위치 - 본 위치 = delta(사용자가 Guide Build
             에서 옮긴 만큼의 차이, 본 로컬 기준 절대 좌표 차이).
          3. delta의 X만 부호를 반전해 거울 적용한다(-dx, dy, dz).
          4. R쪽 짝이 되는 본(이름의 '_l'을 '_r'로 바꾼 것)의 위치에
             그 거울 delta를 더해 R locator의 최종 위치로 쓴다.

        이렇게 하면 그룹 전체를 스케일/회전으로 뒤집는 모호함 없이,
        각 locator의 위치만 정확하게 거울 변환할 수 있다(회전은
        rotate=0 리셋으로 본 축을 따르는 기존 정책을 그대로 적용).

        l_locator_GRP가 없으면(Guide Build를 실행하지 않았거나 L
        locator가 하나도 없으면) 아무것도 하지 않는다.
        """
        if not cmds.objExists("l_locator_GRP"):
            return
        if cmds.objExists("r_locator_GRP"):
            cmds.delete("r_locator_GRP")

        l_locators = cmds.listRelatives(
            "l_locator_GRP", allDescendents=True, type="transform", fullPath=True,
        ) or []
        l_locators = [n for n in l_locators
                      if cmds.attributeQuery("refBone", node=n, exists=True)]

        def mirror_bone_name(l_bone: str) -> Optional[str]:
            """L 본의 풀패스에서 짧은 이름의 '_l'을 '_r'로 바꿔 R쪽
            짝 본을 찾는다(끝 토큰만, ctrl_builder.py의 strip_side_suffix
            와 동일한 단어 경계 규칙). joint 타입으로 한정해서, locator
            나 그룹이 같은 짧은 이름을 우연히 가져도 혼동되지 않게
            한다."""
            short = l_bone.split("|")[-1]
            r_short = re.sub(r"(?i)_l(?=_|$)", "_r", short)
            if r_short == short:
                return None
            r_jnts = cmds.ls(r_short, long=True, type="joint")
            if len(r_jnts) > 1:
                self._log(
                    tr("CTRL Build: R 미러링 — '{p0}'에 매칭되는 본이 {p1}개라 모호함({p2}) — 첫 번째를 사용", p0=r_short, p1=len(r_jnts), p2=r_jnts)
                )
            return r_jnts[0] if r_jnts else None

        r_groups_by_name: Dict[str, list] = {}
        r_ref_jnt_of_group: Dict[str, str] = {}
        r_follow_parent_axis_locs: set = set()

        for l_loc in l_locators:
            l_bone = cmds.getAttr(f"{l_loc}.refBone")
            if not cmds.objExists(l_bone):
                self._log(tr("CTRL Build: R 미러링 — {p0}을 찾지 못해 {p1} 건너뜀", p0=l_bone, p1=l_loc))
                continue
            r_bone = mirror_bone_name(l_bone)
            if not r_bone:
                self._log(tr("CTRL Build: R 미러링 — {p0}의 R 짝을 찾지 못해 건너뜀", p0=l_bone))
                continue

            l_bone_pos = cmds.xform(l_bone, q=True, ws=True, t=True)
            l_loc_pos = cmds.xform(l_loc, q=True, ws=True, t=True)
            delta = [l_loc_pos[i] - l_bone_pos[i] for i in range(3)]
            mirrored_delta = [-delta[0], delta[1], delta[2]]

            r_bone_pos = cmds.xform(r_bone, q=True, ws=True, t=True)
            r_loc_pos = [r_bone_pos[i] + mirrored_delta[i] for i in range(3)]

            l_loc_short = l_loc.split("|")[-1]
            r_loc_name = re.sub(r"(?i)_l(?=_|$)", "_r", l_loc_short)
            r_loc = self._make_guide_locator(r_loc_name, r_loc_pos)
            cmds.setAttr(f"{r_loc}.scaleX", 15)
            cmds.setAttr(f"{r_loc}.scaleY", 15)
            cmds.setAttr(f"{r_loc}.scaleZ", 15)

            # heel/ball/toe/bank, hand Set, Jaw처럼 부모(본) 축을
            # 따라야 하는 locator는 followParentAxis 커스텀
            # attribute(Guide Build 단계에서 저장해둔 값)로 정확히
            # 판별한다 — L locator의 rotate 값으로 추측하면 항상
            # 틀린다(follow_parent_axis였던 locator는 이미 그 정책
            # 때문에 rotate가 0으로 리셋되어 있어서, rotate만 봐서는
            # follow_parent_axis였는지 아니었는지 구분이 안 된다).
            is_follow_parent_axis = False
            if cmds.attributeQuery("followParentAxis", node=l_loc, exists=True):
                is_follow_parent_axis = bool(cmds.getAttr(f"{l_loc}.followParentAxis"))
            if is_follow_parent_axis:
                r_follow_parent_axis_locs.add(r_loc)

            l_group_name = l_loc.split("|")[-2] if l_loc.count("|") >= 2 else None
            r_group_name = None
            if l_group_name:
                r_group_name = re.sub(r"(?i)_l(?=_|$)", "_r", l_group_name)
            if r_group_name:
                r_groups_by_name.setdefault(r_group_name, []).append(r_loc)
                r_ref_jnt_of_group[r_group_name] = r_bone

        if not r_groups_by_name:
            self._log(tr("CTRL Build: R 미러링 대상이 없어 r_locator_GRP를 만들지 않음"))
            return

        r_sub_grps = []
        for r_group_name, r_locs in r_groups_by_name.items():
            if cmds.objExists(r_group_name):
                cmds.delete(r_group_name)
            ref_jnt = r_ref_jnt_of_group[r_group_name]
            r_sub_grp = cmds.group(empty=True, name=r_group_name)
            cmds.matchTransform(r_sub_grp, ref_jnt)
            for r_loc in r_locs:
                cmds.parent(r_loc, r_sub_grp)
                if r_loc in r_follow_parent_axis_locs:
                    # 부모 그룹(=참조 본)의 축을 그대로 따르도록 로컬
                    # rotate를 명시적으로 0으로 강제한다. 위치는
                    # parent 단계에서 이미 정확히 보존되어 있으므로
                    # rotate만 건드려도 위치가 깨지지 않는다.
                    for axis in ("X", "Y", "Z"):
                        cmds.setAttr(f"{r_loc}.rotate{axis}", 0)
            r_sub_grps.append(r_sub_grp)

        cmds.group(*r_sub_grps, name="r_locator_GRP")
        self._log(tr("CTRL Build: l_locator_GRP 기반 R locator 미러링 완료"))

    def _make_guide_locator(self, name: str, pos) -> Optional[str]:
        """name으로 locator를 만들어 pos(월드 좌표)에 배치하고 이름을 반환.
        spaceLocator(name=...)는 일부 Maya 버전에서 정확한 unique
        name을 반환하지 않는 알려진 문제가 있어, 이름 없이 만들고
        rename하는 방식을 쓴다."""
        if cmds.objExists(name):
            cmds.delete(name)
        loc = cmds.spaceLocator()[0]
        loc = cmds.rename(loc, name)
        cmds.xform(loc, ws=True, t=list(pos))
        return loc

    def _on_export_guide_positions(self):
        """현재 씬의 가이드 로케이터(*_GUIDE) 위치를 절대값(setAttr)
        MEL로 뽑아서, 아래 텍스트 박스와 Script Editor 출력창(히스토리)
        양쪽에 동시에 보여준다. R쪽은 CTRL Build 시 L에서 자동
        미러링되니 여기서는 L쪽(+양쪽 구분 없는 것)만 다룬다.

        로케이터 이름 목록을 따로 하드코딩해서 관리하지 않고, 씬에서
        "*_GUIDE"로 끝나는 노드를 직접 스캔한다 — 가이드 항목이
        나중에 추가/변경돼도 자동으로 반영됨.
        """
        all_guides = cmds.ls("*_GUIDE", type="transform") or []
        names = sorted(set(
            g.split("|")[-1] for g in all_guides
            if "_r_" not in g.split("|")[-1]
        ))

        if not names:
            self._log(tr("가이드 위치 출력: 가이드 로케이터를 찾지 못했습니다 "
                      "— Guide Locator 생성을 먼저 실행해 주십시오."))
            return

        lines = []
        for name in names:
            tx, ty, tz = cmds.getAttr(f"{name}.translate")[0]
            lines.append(f'if (`objExists "{name}"`) {{')
            lines.append(
                f'    setAttr "{name}.translate" {tx:.6f} {ty:.6f} {tz:.6f};'
            )
            lines.append("}")

        text = "\n".join(lines)
        self._guide_export_text.setPlainText(text)
        self._guide_export_text.setVisible(True)
        print(text)  # Script Editor 출력창(히스토리)에도 동시에 찍음
        self._log(tr("가이드 위치 출력 완료 — {p0}개", p0=len(names)))

    def _on_guide_build(self):
        """
        Guide Build 버튼 핸들러. 체크된 항목에 대응하는 locator를
        연결된 뼈 위치에 생성한다. L 항목은 R로도 동일하게 미러링
        해서 함께 만든다.

        위치 규칙:
            - heel/ball/toe/bankout/bankin: ball 본이 있으면 ball 위치,
              없으면(thigh-calf-foot-toe 구조) toe 위치로 폴백
            - foot IK PoleVector: calf(다리 중간 관절) 위치 기준
            - hand IK PoleVector: lowerArm(팔 중간 관절) 위치 기준
            - Spine Set: spine 체인의 가운데 본(len(joints)//2)
            - foot Set: foot 본 위치
            - hand Set: hand 본 위치
            - Eye: head 본 위치
            - Jaw: 실제 jaw 본 위치

        각 locator는 로컬 scale 15로 키운 뒤, 같은 본을 참조하는
        locator들을 하나의 {prefix}_offset_local 그룹으로 묶고, 그
        그룹을 참조 본에 matchTransform한다(위치+회전, 본과 같은 축을
        그대로 따르게 됨). 그룹화 후에는 자식 locator들의 로컬
        translate/rotate를 0으로 리셋해서, 결과적으로 모든 locator가
        참조 본과 정확히 같은 위치/축에 겹치도록 만든다 — heel/ball/
        toe/bank처럼 여러 개가 한 본을 공유하든, PV/Set/Eye/Jaw처럼
        단독으로 한 본을 참조하든 동일한 원칙을 적용한다.

        Guide Build를 한 번 실행해야("선택"이 아니라 필수 절차) CTRL
        Build(전체 리그 빌드) 버튼이 활성화된다.
        """
        enabled_keys = [
            k for k, chk in self._guide_checks.items()
            if chk is None or chk.isChecked()
        ]
        self._log(tr("Guide Build 대상: {p0}", p0=enabled_keys))

        if not self._detected:
            self._log(tr("Guide Build: 먼저 Skeleton Analyzer에서 컴포넌트 분석을 실행해 주십시오."))
            return

        # (locator 이름, 참조 본, 그룹 이름)을 모아두고, 모든 locator를
        # 만든 뒤 한꺼번에 그룹화/매치트랜스폼/리셋을 처리한다.
        plan: list = []

        def pos_of(jnt: str):
            return cmds.xform(jnt, q=True, ws=True, t=True)

        def add_locator(loc_basename: str, ref_jnt: str, group_name: str,
                         follow_parent_axis: bool = False):
            """
            locator를 ref_jnt 위치에 만들고, 로컬 scale 15를 설정한
            뒤 (locator, ref_jnt, group_name, follow_parent_axis)를
            plan에 기록한다.

            follow_parent_axis=True인 locator는 그룹화 이후 자신의
            로컬 rotate를 0으로 리셋해서, 부모 그룹(=참조 본의 회전을
            그대로 가진 그룹)의 축을 그대로 따르게 만든다 — 모든
            locator가 다 그래야 하는 건 아니고, 특정 locator만 이
            동작이 필요하다(heel/ball/toe/bank, hand Set, Jaw).
            """
            loc = self._make_guide_locator(loc_basename, pos_of(ref_jnt))
            if not loc:
                return None
            cmds.setAttr(f"{loc}.scaleX", 15)
            cmds.setAttr(f"{loc}.scaleY", 15)
            cmds.setAttr(f"{loc}.scaleZ", 15)
            # 참조 본의 풀패스를 커스텀 attribute로 저장해둔다 — CTRL
            # Build 시점에 R 미러링을 계산할 때, 이 locator가 정확히
            # 어떤 본을 기준으로 만들어졌는지 다시 알아내기 위함이다
            # (Guide Build와 CTRL Build가 서로 다른 시점/세션일 수
            # 있으므로 Python 변수가 아니라 노드 attribute로 저장).
            if not cmds.attributeQuery("refBone", node=loc, exists=True):
                cmds.addAttr(loc, longName="refBone", dataType="string")
            cmds.setAttr(f"{loc}.refBone", ref_jnt, type="string")

            # follow_parent_axis 여부도 attribute로 저장한다. 이걸
            # 저장해두지 않으면 R 미러링 시점에 "L locator의 rotate
            # 가 0이 아니면 follow_parent_axis였다"라고 추측해야
            # 하는데, 그 추측은 항상 틀린다 — follow_parent_axis인
            # locator는 정확히 그 정책 때문에 rotate가 이미 0으로
            # 리셋되어 있어서, R 미러링 시점에는 follow_parent_axis
            # 였든 아니었든 거의 항상 rotate가 (0,0,0)에 가깝게
            # 보인다(부동소수점 오차 수준의 차이만 남는다).
            if not cmds.attributeQuery("followParentAxis", node=loc, exists=True):
                cmds.addAttr(loc, longName="followParentAxis", attributeType="bool")
            cmds.setAttr(f"{loc}.followParentAxis", follow_parent_axis)

            plan.append((loc, ref_jnt, group_name, follow_parent_axis))
            return loc

        # 한 글자(l/r) 접미사는 구분자(_,.)가 있을 때만 제거한다 —
        # 구분자 없이 허용하면 'ball'→'bal', 'roll'→'rol'처럼 우연히
        # l/r로 끝나는 평범한 이름까지 잘못 잘릴 위험이 있다(이전에
        # ctrl_builder.py의 strip_side_suffix에서 겪었던 것과 동일한
        # 함정). left/right처럼 충분히 긴 단어는 구분자 없이도 안전.
        _SIDE_SUFFIX_RE = re.compile(r"(?i)(?:[_.](l|r)|(left|right))$")

        def find_in_joints(joints: list, pattern) -> Optional[str]:
            """
            joints 리스트 안에서 정규식 패턴에 맞는 첫 본을 찾는다.
            _FOOT_PAT/_HAND_PAT은 '^foot$'처럼 앵커링되어 side
            접미사가 없는 순수 이름만 매칭하도록 만들어져 있는데,
            실제 본 이름은 'foot_l'처럼 side 접미사를 포함하는 경우가
            대부분이다. 그래서 매칭 전에 끝의 side 접미사를 먼저
            제거한 뒤 비교한다.
            """
            for j in joints:
                short = j.split("|")[-1]
                core = _SIDE_SUFFIX_RE.sub("", short)
                if pattern.match(core):
                    return j
            return None

        def find_all_in_joints(joints: list, pattern) -> list:
            """find_in_joints와 동일한 매칭 규칙이지만, 첫 번째가 아니라
            매칭되는 모든 본을 리스트로 반환한다. Eye_L/Eye_R처럼 같은
            패턴에 매칭되는 본이 여러 개(좌우)일 수 있는 경우에 쓴다."""
            result = []
            for j in joints:
                short = j.split("|")[-1]
                core = _SIDE_SUFFIX_RE.sub("", short)
                if pattern.match(core):
                    result.append(j)
            return result

        for side in ("L", "R"):
            side_lower = side.lower()

            # leg/arm limb 컴포넌트 — foot/hand 본은 별도 컴포넌트로
            # 분리되지 않고, 이 limb 체인의 joints 리스트 안에 포함되어
            # 있다(skeleton_analyzer.py의 leg/arm 탐지가 thigh~toe,
            # upperArm~hand까지를 한 체인으로 묶기 때문). 그래서 별도
            # comp_type "foot"/"hand"로 찾지 않고, 그 안에서 이름
            # 패턴으로 직접 찾는다.
            leg_comp = self._find_comp("limb", name="leg", side=side)
            arm_comp = self._find_comp("limb", name="arm", side=side)

            foot_jnt = find_in_joints(leg_comp.joints, _FOOT_PAT) if leg_comp else None
            hand_jnt = find_in_joints(arm_comp.joints, _HAND_PAT) if arm_comp else None
            ball_jnt = find_in_joints(leg_comp.joints, _BALL_PAT) if leg_comp else None
            toe_jnt = find_in_joints(leg_comp.joints, _TOE_PAT) if leg_comp else None
            calf_jnt = leg_comp.joints[1] if leg_comp and len(leg_comp.joints) >= 2 else None
            lowerarm_jnt = arm_comp.joints[1] if arm_comp and len(arm_comp.joints) >= 2 else None

            # ── heel/toe/bankout/bankin: ball 본이 있으면 ball 기준,
            #    없으면(thigh-calf-foot-toe 구조) toe 기준으로
            #    폴백한다. 전부 같은 그룹(foot_{side}_operation_
            #    offset_local)으로 묶인다. "ball" 자체는 이 목록에서
            #    뺐다 — ball은 사용자가 옮길 필요가 없는 위치라서
            #    (항상 실제 ball 본, 없으면 toe 본 위치여야 함) 별도
            #    가이드로 만들지 않는다. CTRL Build 시점에
            #    ctrl_builder.py가 실제 뼈를 직접 참조한다.
            _op_ref_jnt = ball_jnt if ball_jnt else toe_jnt
            if _op_ref_jnt:
                op_group = f"foot_{side_lower}_operation_offset_local"
                for suffix in ("heel", "toe", "bankout", "bankin"):
                    key = f"guide_foot_{side_lower}_{suffix}"
                    if key not in enabled_keys:
                        continue
                    add_locator(f"foot_{side_lower}_{suffix}_GUIDE", _op_ref_jnt, op_group,
                                follow_parent_axis=True)
            else:
                self._log(
                    tr("Guide Build: {p0} ball/toe 본을 모두 찾지 못해 heel/ball/toe/bank locator를 만들지 않습니다 — IK Foot Operation에는 thigh→calf→foot→ball→toe 또는 thigh→calf→foot→toe 본 체인이 필요합니다.", p0=side)
                )

            # ── foot IK PoleVector: calf 본 참조 ──
            key_pv_foot = f"guide_foot_{side_lower}_pv"
            if key_pv_foot in enabled_keys and calf_jnt:
                add_locator(
                    f"foot_{side_lower}_pv_GUIDE", calf_jnt,
                    f"foot_{side_lower}_pv_offset_local",
                )
            elif key_pv_foot in enabled_keys:
                self._log(tr("Guide Build: {p0} leg 컴포넌트를 찾지 못해 foot IK PoleVector locator를 건너뜀", p0=side))

            # ── hand IK PoleVector: lowerArm 본 참조 ──
            key_pv_hand = f"guide_hand_{side_lower}_pv"
            if key_pv_hand in enabled_keys and lowerarm_jnt:
                add_locator(
                    f"hand_{side_lower}_pv_GUIDE", lowerarm_jnt,
                    f"hand_{side_lower}_pv_offset_local",
                )
            elif key_pv_hand in enabled_keys:
                self._log(tr("Guide Build: {p0} arm 컴포넌트를 찾지 못해 hand IK PoleVector locator를 건너뜀", p0=side))

            # ── foot Set: foot 본 참조 ──
            key_foot_set = f"guide_foot_{side_lower}_set"
            if key_foot_set in enabled_keys and foot_jnt:
                add_locator(
                    f"foot_{side_lower}_set_GUIDE", foot_jnt,
                    f"foot_{side_lower}_set_offset_local",
                )
            elif key_foot_set in enabled_keys:
                self._log(tr("Guide Build: {p0} foot 본을 찾지 못해 foot Set locator를 건너뜀", p0=side))

            # ── hand Set: hand 본 참조 ──
            key_hand_set = f"guide_hand_{side_lower}_set"
            if key_hand_set in enabled_keys and hand_jnt:
                add_locator(
                    f"hand_{side_lower}_set_GUIDE", hand_jnt,
                    f"hand_{side_lower}_set_offset_local",
                    follow_parent_axis=True,
                )
            elif key_hand_set in enabled_keys:
                self._log(tr("Guide Build: {p0} hand 본을 찾지 못해 hand Set locator를 건너뜀", p0=side))

        # ── Spine Set: spine 체인의 가운데 본 참조 ──
        # Spine 본이 5개 미만이면 Spine Set 컨트롤러 자체가 만들어지지
        # 않으므로(IK 빌드 임계값과 동일 조건), 그 위치를 미리 잡아둘
        # 의미가 없는 locator를 만들지 않는다.
        if "guide_spine_set" in enabled_keys:
            spine_comp = self._find_comp("spine")
            if spine_comp and len(spine_comp.joints) >= 5:
                mid_jnt = spine_comp.joints[len(spine_comp.joints) // 2]
                add_locator("spine_set_GUIDE", mid_jnt, "spine_set_offset_local")
            elif spine_comp:
                self._log(
                    tr("Guide Build: spine 본이 {p0}개(최소 5개 필요)라 Spine Set locator를 만들지 않습니다.", p0=len(spine_comp.joints))
                )
            else:
                self._log(tr("Guide Build: spine 컴포넌트를 찾지 못해 Spine Set locator를 건너뜀"))

        # ── Eye: Tx(좌우)는 head 본, Ty/Tz(높이/앞뒤)는 실제 eye 본을
        #    따른다. eye 본이 좌우 2개(L/R)면 그 둘의 Ty/Tz를 평균
        #    내고, 1개뿐이면 그 값을 그대로 쓰며, 아예 없으면 head의
        #    Ty/Tz로 폴백한다(기존 동작과 동일하게 보존).
        #    Jaw는 이제 addbone(extra) 체인으로 분류되어 guide locator
        #    없이 직접 FK 체인으로 빌드되므로 여기서 다루지 않는다. ──
        head_comp = self._find_comp("head")
        head_jnt = head_comp.joints[-1] if head_comp and head_comp.joints else None
        sub_joints = getattr(head_comp, "sub_joints", None) if head_comp else None
        eye_jnts = find_all_in_joints(sub_joints, _EYE_PAT) if sub_joints else []

        if head_jnt and "guide_eye" in enabled_keys:
            head_pos = pos_of(head_jnt)
            if eye_jnts:
                eye_positions = [pos_of(j) for j in eye_jnts]
                avg_ty = sum(p[1] for p in eye_positions) / len(eye_positions)
                avg_tz = sum(p[2] for p in eye_positions) / len(eye_positions)
                eye_pos = [head_pos[0], avg_ty, avg_tz]
            else:
                # eye 본을 못 찾으면 head 위치 그대로(기존 동작과 동일).
                eye_pos = head_pos
            loc = self._make_guide_locator("eye_GUIDE", eye_pos)
            if loc:
                cmds.setAttr(f"{loc}.scaleX", 15)
                cmds.setAttr(f"{loc}.scaleY", 15)
                cmds.setAttr(f"{loc}.scaleZ", 15)
                if not cmds.attributeQuery("refBone", node=loc, exists=True):
                    cmds.addAttr(loc, longName="refBone", dataType="string")
                cmds.setAttr(f"{loc}.refBone", head_jnt, type="string")
                if not cmds.attributeQuery("followParentAxis", node=loc, exists=True):
                    cmds.addAttr(loc, longName="followParentAxis", attributeType="bool")
                cmds.setAttr(f"{loc}.followParentAxis", False)
                plan.append((loc, head_jnt, "eye_offset_local", False))
        elif "guide_eye" in enabled_keys:
            self._log(tr("Guide Build: head 본을 찾지 못해 Eye locator를 건너뜀"))

        # ── 그룹화 + matchTransform + 자식 local 리셋 ──
        # plan을 group_name 기준으로 묶어서, 같은 본을 참조하는
        # locator들을 한 그룹으로 만든다(heel/ball/toe/bank처럼 여러
        # 개든, PV/Set/Eye/Jaw처럼 하나뿐이든 동일한 절차).
        #
        # 순서가 중요하다 — 이전 버그: locator들을 먼저 그룹으로
        # 묶은 뒤(group()) 그 그룹을 matchTransform으로 회전시키고,
        # 그 다음 자식의 local translate/rotate를 강제로 0으로
        # setAttr했다. 그런데 group()이 자식을 world 위치 그대로
        # 유지하기 위해 이미 계산해 둔 local 보정값(회전 보정 포함)을
        # matchTransform 이후 그대로 0으로 덮어써버리면, 그 보정값이
        # 사라지고 그룹의 "새로 회전된" 좌표계 + translate=0이 조합돼
        # 전혀 다른 위치로 튕겨나갔다.
        #
        # 올바른 순서: 1) 빈 그룹을 먼저 만들어 matchTransform으로
        # 본 위치/회전에 정확히 배치한다(이 시점엔 자식이 없으니
        # 비틀림 위험이 없다). 2) 그 다음 이미 본과 같은 위치에 있는
        # locator를 cmds.parent(loc, grp)로 자식으로 넣는다 —
        # parent는 기본적으로 월드 위치를 보존하도록 local 값을
        # 자동으로 계산해주므로, locator가 본과 같은 위치였다면 그
        # local 값은 정확히 (0,0,0) 근처(부동소수점 오차 수준)가
        # 된다. 강제로 0을 넣을 필요가 없다 — 자연스럽게 0이 나온다.
        groups: Dict[str, list] = {}
        ref_jnt_of_group: Dict[str, str] = {}
        follow_parent_axis_locs: set = set()
        for loc, ref_jnt, group_name, follow_parent_axis in plan:
            groups.setdefault(group_name, []).append(loc)
            ref_jnt_of_group[group_name] = ref_jnt
            if follow_parent_axis:
                follow_parent_axis_locs.add(loc)

        created = []
        for group_name, locs in groups.items():
            if cmds.objExists(group_name):
                cmds.delete(group_name)
            grp = cmds.group(empty=True, name=group_name)
            cmds.matchTransform(grp, ref_jnt_of_group[group_name])
            for loc in locs:
                cmds.parent(loc, grp)
                if loc in follow_parent_axis_locs:
                    # 부모 그룹(=참조 본)의 축을 그대로 따르도록
                    # 로컬 rotate를 0으로 리셋한다. 위치(translate)는
                    # parent 단계에서 이미 정확히 보존되어 있으므로
                    # 건드리지 않는다 — rotate만 0으로 만들어도 위치가
                    # 깨지지 않는다(이전 버그는 translate까지 0으로
                    # 강제했을 때 발생했다).
                    for axis in ("X", "Y", "Z"):
                        cmds.setAttr(f"{loc}.rotate{axis}", 0)
            created.append(grp)
            created.extend(locs)

        self._log(tr("Guide Build: locator {p0}개, 그룹 {p1}개 생성 완료", p0=len(plan), p1=len(groups)))

        # L 쪽 5개 그룹을 묶어 l_locator_GRP를 만든다. R 쪽 locator는
        # 여기서 만들지 않는다 — R 미러링은 CTRL Build(전체 또는
        # 개별 리그 빌드)가 시작될 때 가장 먼저 수행된다(아래
        # _ensure_r_locator_group 참고). Guide Build 단계는 사용자가
        # L 위치를 잡는 단계이므로 R은 그 결과가 확정되기 전까지는
        # 만들 필요가 없다.
        l_group_names = [
            "foot_l_operation_offset_local",
            "foot_l_pv_offset_local",
            "hand_l_pv_offset_local",
            "foot_l_set_offset_local",
            "hand_l_set_offset_local",
        ]
        existing_l_groups = [g for g in l_group_names if cmds.objExists(g)]
        if existing_l_groups:
            if cmds.objExists("l_locator_GRP"):
                cmds.delete("l_locator_GRP")
            l_grp = cmds.group(*existing_l_groups, name="l_locator_GRP")
            created.append(l_grp)

        self._guide_built = True
        # CTRL Build는 Guide Build를 먼저 실행해야 가능하다.
        # 주의: 이전에는 self._btn_build_main.isVisible()도 같이
        # 검사했는데, CTRL Build 섹션(CollapsibleSection)이 접혀
        # 있으면 그 안의 자식 위젯은 Qt 기준으로 isVisible()이 False가
        # 되어버려서, 실제로는 분석이 끝나 버튼이 존재하는데도 이
        # 조건에 걸려 활성화가 안 되는 버그가 있었다. hasattr만으로
        # 충분하므로 isVisible() 조건은 제거한다.
        if hasattr(self, "_btn_build_main"):
            self._btn_build_main.setEnabled(True)
            self._btn_build_main.setToolTip("")
        if hasattr(self, "_guide_required_notice"):
            self._guide_required_notice.setVisible(False)

    def _set_all_ctrl_sections_expanded(self, expanded: bool):
        """CTRL Build 트리의 모든 섹션(ToggleSection)과 그룹 컨테이너
        (SectionGroup — L_arm/L_leg/R_arm/R_leg/Addbone), 그리고
        L→R 미러링 섹션까지 한 번에 펼치거나 접는다."""
        for sec in self._sections.values():
            if hasattr(sec, "set_expanded"):
                sec.set_expanded(expanded)
        for grp in self._section_groups:
            grp.set_expanded(expanded)
        if getattr(self, "_mirror_bar", None) is not None:
            self._mirror_bar.set_expanded(expanded)

    def _rebuild_ctrl_sections(self):
        clear_skin_weight_cache()       # 다시 그릴 때 웨이트를 새로 읽음(그 안에선 재사용)
        _r = self._rebuild_ctrl_sections_impl()
        QtCore.QTimer.singleShot(0, _lbl_align_all)   # 섹션을 다 그린 뒤 라벨 열 맞춤
        return _r

    def _rebuild_ctrl_sections_impl(self):
        """스켈레톤 분석 결과로 Ctrl_Build 섹션을 동적 생성."""
        self._sections.clear()
        self._shape_selectors = {}
        self._color_selectors = {}
        self._sub_ctrl_checks = {}
        # COG 옵션(빌려온 COG)은 COG 뼈가 없는 리그에서만 아래에서 다시 만든다. 비우지 않으면 앞 캐릭터의
        # 지워진 체크박스를 빌드가 읽어 오류가 난다(COG 없는 리그 → 있는 리그를 한 창에서 분석할 때).
        self._pelvis_cog_option_check = None
        self._pelvis_cog_sub_option_check = None
        self._orient_mode_combos = {}
        self._ik_transition_type_combos = {}
        # side("L"/"R") -> {"enabled": QCheckBox,
        #   "upper_min": QDoubleSpinBox, "upper_max": ...,
        #   "lower_min": ..., "lower_max": ...}
        self._leg_length_offset_widgets = {}
        # Plugin Setting의 전역 IK Length Offset 토글이 켜지고 꺼질
        # 때마다 보임/숨김을 갱신해야 하는 min/max 행 위젯들(L/R
        # 양쪽 다 포함) — Leg 탭이 다시 그려질 때마다 초기화된다.
        self._leg_length_offset_rows = []
        # IK Volume Offset — Limb Squash용, Length Offset과 완전히
        # 동일한 구조(side -> {upper_min/upper_max/lower_min/
        # lower_max}, 전역 토글에 연동되는 행 리스트).
        self._leg_volume_offset_widgets = {}
        self._leg_volume_offset_rows = []
        # side("L"/"R") -> QDoubleSpinBox(LockKnee/Elbow PV Scale
        # 배율). Plugin Setting의 전역 토글에 따라 보임/숨김되는
        # 행들도 별도로 추적한다.
        self._leg_lockknee_scaleblend_widgets = {}
        self._leg_lockknee_scaleblend_rows = []
        # Arm 전용 — Leg의 위 두 항목과 동일한 구조, 값은 독립.
        self._arm_length_offset_widgets = {}
        self._arm_length_offset_rows = []
        self._arm_volume_offset_widgets = {}
        self._arm_volume_offset_rows = []
        self._arm_lockelbow_scaleblend_widgets = {}
        self._arm_lockelbow_scaleblend_rows = []
        # side("L"/"R") -> QDoubleSpinBox(IK Softness 최댓값).
        # Leg/Arm 탭에 각각 독립적으로 존재 — foot_IK_CTRL/
        # hand_IK_CTRL 각각 별도 값을 쓴다.
        self._leg_ik_softness_max_widgets = {}
        self._arm_ik_softness_max_widgets = {}
        # UpperArm/LowerArm IK 정렬 드롭다운 행 — Plugin Setting의
        # "UpperArm/LowerArm IK CTRL 생성" 토글이 꺼지면 이 행 자체가
        # 숨겨져야 한다(정렬을 고를 대상 CTRL이 안 생기니까).
        self._arm_upperik_orient_rows = []
        self._arm_lowerik_orient_rows = []
        # Addbone 체인별 "IK 생성" 체크박스 — key: f"extra_{comp.name}_{comp.side}".
        # IK가 가능한 체인(2본 이상 + 마지막 뼈 아래에 다른 Addbone
        # 컴포넌트로 이어지는 분기가 없음)에서만 만들어진다.
        self._addbone_ik_checkboxes = {}
        # 그룹별 "Set_CTRL 생성" — 끄면 그 그룹은 Set_CTRL이 없고
        # IK 미지원. 상태(_addbone_group_set_state)는 다시 그려도 유지된다.
        self._addbone_group_set_checkboxes = {}
        self._addbone_group_set_widgets = {}
        # Addbone 체인별 "IK 솔버" 드롭다운(Spline/SC) — key는
        # _addbone_ik_checkboxes와 동일. 전역 설정이 아니라 Addbone
        # 마다 체인 성격에 맞게 개별적으로 고를 수 있어야 한다.
        self._addbone_ik_solver_combos = {}
        # key -> IK 컨트롤 셰이프/색깔 선택 블록 위젯. 그룹 "IK 일괄
        # 적용"이 켜졌을 때, 개별 체크박스 값은 안 건드리고 이 블록의
        # 노출 여부만 같이 갱신하기 위해 참조를 저장해 둔다(실제로 발견된 문제 — IK는 그룹 오버라이드로 실제 생성되는데
        # 셰이프를 고를 블록은 개별 체크박스만 보고 있어 계속 숨겨져
        # 있었음).
        self._addbone_ik_blocks = {}
        # Addbone 이름 그룹(예: "Bone_Hair")별 "IK 일괄 적용" 체크박스/
        # "IK 솔버" 드롭다운 — key: 그룹 베이스 이름(_addbone_group_
        # base_name 결과). 켜지면 그룹에 속한 IK 가능 멤버 전부에
        # IK가 일괄 적용되고, 어트리뷰트도 개별(comp.name)이 아니라
        # 그룹 이름 하나로 통합된다(채널박스가
        # 멤버 수만큼 지저분해지는 문제 해결).
        self._addbone_group_ik_checkboxes = {}
        self._addbone_group_ik_solver_combos = {}
        # key(f"extra_{comp.name}_{comp.side}") -> 그룹 베이스 이름.
        # 빌드 시점에 개별 IK 딕셔너리를 그룹 값으로 오버라이드할 때
        # 이 매핑으로 각 멤버가 어느 그룹에 속하는지 역추적한다.
        self._addbone_comp_group_key = {}
        # key(f"extra_{comp.name}_{comp.side}") -> "IK 생성" 체크
        # 박스가 들어있는 행(QHBoxLayout)/"IK 솔버" 콤보가 들어있는
        # 행 레이아웃. 그룹 "IK 일괄 적용"이 켜졌을 때, 이 행에
        # "◀ 일괄 적용됨" 라벨을 끼워넣어 L→R 미러링과 동일한 시각
        # 전환을 하기 위해 필요하다.
        self._addbone_ik_row_layouts = {}
        self._addbone_ik_solver_row_layouts = {}
        # key -> 이미 만들어둔 "◀ 일괄 적용됨" 라벨(체크박스용/
        # 솔버용) — 한 번만 생성해서 재사용하고 visible만 토글한다.
        self._addbone_ik_override_labels = {}
        self._addbone_ik_override_solver_labels = {}
        # side("L"/"R") -> {실제 뼈 short name: QDoubleSpinBox} —
        # AutoRot용 twist_ratio_{본}. Offset 개수 아래, 컨트롤
        # 셰이프 위에 뼈 개수만큼 동적으로 노출된다.
        self._leg_twist_ratio_widgets = {}
        self._arm_twist_ratio_widgets = {}
        self._mirror_pairs = []
        self._orient_mirror_pairs = []
        self._orient_mirror_saved_state = []
        self._offset_mirror_pairs = []
        # (row_widget, spin_widget, mirror_label) — Offset 개수 전용이
        # 아닌 일반 스핀박스(Length Offset/LockKnee PV Scale/IK
        # Softness 등)의 "◀ L 미러링 적용됨" 시각 전환용.
        self._value_mirror_rows = []
        self._enabled_mirror_pairs = []
        self._offset_mirror_saved_state = []
        self._mirror_temp_nodes = []
        self._mirror_saved_state = []
        self._mirror_lr_enabled = False
        self._section_groups = []
        self._group_sections = {}

        # Guide Build UI는 한 번만 생성되므로, 이 딕셔너리를 새로
        # 초기화한 뒤에도 Eye 생성 여부를 결정하는 Guide Build의
        # 체크박스를 다시 등록해줘야 한다(그렇지 않으면 분석을 다시
        # 실행할 때마다 연결이 끊긴다).
        if hasattr(self, "_guide_checks"):
            if "guide_eye" in self._guide_checks:
                _eye_chk = self._guide_checks["guide_eye"]
                # 필수 항목이면 체크박스가 없어 None으로 저장되어 있다 —
                # 그 경우 항상 체크된 것으로 취급하는 더미로 대체한다.
                self._sub_ctrl_checks["head_eye"] = _eye_chk or _AlwaysChecked()

        inner = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(inner)
        v.setContentsMargins(8, 10, 8, 8)
        v.setSpacing(4)

        # 감지된 컴포넌트를 그룹핑
        groups = self._group_detected()

        # ── Center 그룹 (root, spine, head) ──
        center_types = ["root", "spine", "head"]
        has_center = False
        for ctype in center_types:
            if ctype not in groups:
                continue
            comps = groups[ctype]
            has_center = True

            if ctype == "root":
                # 개별 Root 조인트마다 섹션 생성
                for comp_r in comps:
                    disp = self._get_display_name(comp_r)
                    # ToggleSection 제목만 별도 표시용 라벨을 쓴다 —
                    # disp(key 조합/셰이프 기본값/Sub Ctrl 토글 등
                    # 내부 라우팅 전체)는 절대 안 바뀐다.
                    ui_label = self._get_ctrl_build_ui_label(comp_r, disp)
                    sec = ToggleSection(ui_label, "#888")
                    key = f"root_{disp}"
                    # 체크박스 초기값을 comp.enabled와 동기화하고
                    # 변경 시 comp.enabled에 반영 → 전체 리그 빌드 필터 작동
                    sec.chk.setChecked(comp_r.enabled)
                    sec.chk.stateChanged.connect(
                        lambda s, c=comp_r: setattr(c, "enabled", bool(s))
                    )

                    # Root / COG 전용: Sub Ctrl 생성 토글
                    if disp in ("Root", "COG"):
                        chk_sub = QtWidgets.QCheckBox()
                        chk_sub.setChecked(True)
                        sec.add_option(tr("Sub Ctrl 생성"), chk_sub)
                        self._sub_ctrl_checks[key] = chk_sub

                    # Pelvis 전용: 컨트롤 정렬 모드 선택
                    if disp == "Pelvis":
                        cmb_pelvis = QtWidgets.QComboBox()
                        cmb_pelvis.addItem(tr("뼈 방향 배치"), userData="뼈 방향 배치")
                        cmb_pelvis.addItem(tr("World Origin 정렬"), userData="World Origin 정렬")
                        sec.add_option(tr("컨트롤 정렬"), cmb_pelvis)
                        self._orient_mode_combos[key] = cmb_pelvis

                        # root-pelvis 구조 전용 — COG 뼈 자체가 없는
                        # 스켈레톤(Mixamo 등)에서, COG/COG_sub CTRL
                        # 계층을 뼈 없이 빌려와서 Pelvis 위치에
                        # 배치하고, Pelvis/spine을 그 밑으로 재배선
                        # 하는 옵션. root-COG 구조에선 이미 진짜
                        # COG가 있으니 무의미해서 노출 안 한다.
                        _hier_for_cog = getattr(self, "_hier", None)
                        _has_real_cog = bool(
                            _hier_for_cog and getattr(_hier_for_cog, "cog_exists", False))
                        if not _has_real_cog:
                            # 실제로 만들어질 CTRL 이름(COG/root)을
                            # 그대로 라벨에 반영한다 — Master-root
                            # 방식일 때 체크박스 텍스트가 "COG 옵션"
                            # 그대로면, 실제로는 "root_CTRL"이 만들어
                            # 지는데 라벨은 "COG"라고 해서 어색해
                            # 보이는 문제가 있었다(실제로 겪은 문제).
                            _cog_name_label = (
                                "root" if self._is_master_root_active() else "COG"
                            )

                            chk_cog = QtWidgets.QCheckBox()
                            chk_cog.setChecked(True)
                            sec.add_option(tr("{p0} 옵션", p0=_cog_name_label), chk_cog)
                            self._pelvis_cog_option_check = chk_cog

                            # 섹션 제목을 COG 옵션 상태에 따라 실시간
                            # 결합 라벨로 갱신한다 — On이면 "COG/
                            # Pelvis"(Master-root면 "root/Pelvis"),
                            # Off면 "Pelvis"만.
                            def _update_pelvis_section_title(
                                _s=sec, _c=chk_cog, _lbl=_cog_name_label
                            ):
                                _s.title_lbl.setText(
                                    f"{_lbl}/Pelvis" if _c.isChecked() else "Pelvis"
                                )
                            _update_pelvis_section_title()
                            chk_cog.stateChanged.connect(
                                lambda s: _update_pelvis_section_title()
                            )

                            # Sub Ctrl 행은 COG 옵션이 켜져 있을 때만
                            # 노출한다(단순 비활성화가 아니라 행 자체를
                            # 숨김) — add_option은 레이아웃만 붙이고
                            # 반환값이 없어 나중에 개별 위젯을 못 숨기므로,
                            # 라벨+체크박스를 담은 컨테이너를 직접 만들어
                            # 그 컨테이너 전체를 setVisible로 제어한다.
                            _cog_sub_row = QtWidgets.QWidget()
                            _cog_sub_row_layout = QtWidgets.QHBoxLayout(_cog_sub_row)
                            _cog_sub_row_layout.setContentsMargins(0, 0, 0, 0)
                            _cog_sub_row_layout.setSpacing(8)
                            _cog_sub_lbl = QtWidgets.QLabel(
                                tr("{p0} Sub Ctrl 생성", p0=_cog_name_label)
                            )
                            _cog_sub_lbl.setStyleSheet("color:#999;font-size:11px;")
                            _lbl_w(_cog_sub_lbl, 120)
                            _cog_sub_row_layout.addWidget(_cog_sub_lbl)
                            chk_cog_sub = QtWidgets.QCheckBox()
                            chk_cog_sub.setChecked(True)
                            _cog_sub_row_layout.addWidget(chk_cog_sub)
                            _cog_sub_row_layout.addStretch()
                            sec.add_widget(_cog_sub_row)

                            _cog_sub_row.setVisible(chk_cog.isChecked())
                            chk_cog.stateChanged.connect(
                                lambda s, w=_cog_sub_row: w.setVisible(bool(s))
                            )
                            self._pelvis_cog_sub_option_check = chk_cog_sub

                    default_shape = (
                        "square" if disp == "Root"
                        else "diamond" if disp == "COG"
                        else "cube" if disp == "Pelvis"
                        else "circle"
                    )
                    _chk_sub_ref = self._sub_ctrl_checks.get(key)
                    if disp in ("Root", "COG") and _chk_sub_ref is not None:
                        _sub_key = f"{key}_sub"
                        _items_rc = [(disp, key), (f"{disp}_sub", _sub_key)]
                        ss = MultiShapeSelector(
                            tr("{p0} 셰이프", p0=disp), default_shape,
                            shapes=_get_preset_shapes(key),
                            items=_items_rc, enable_widget=_chk_sub_ref,
                        )
                    else:
                        ss = ShapeSelector(
                            tr("{p0} 셰이프", p0=disp), default_shape,
                            shapes=_get_preset_shapes(key),
                        )
                    sec.add_widget(self._label(tr("{p0} 컨트롤 셰이프", p0=disp)))
                    sec.add_widget(ss)
                    cs = ColorSelector(default=_get_default_color(key))
                    sec.add_widget(self._label(tr("색깔 선택")))
                    sec.add_widget(cs)
                    cs.set_on_change(sec.set_dot_color)
                    sec.set_dot_color(cs.get_color())
                    # per_selectors 먼저 등록 → 그 다음 ss 덮어쓰기
                    # (get_per_selectors()가 key 자체를 포함하므로 순서가 중요)
                    if hasattr(ss, 'get_per_selectors'):
                        for _pk, _psel in ss.get_per_selectors().items():
                            self._shape_selectors[_pk] = _psel
                    self._shape_selectors[key] = ss   # ← 마지막에 ss 복원
                    self._color_selectors[key] = cs

                    # Pelvis 전용: 빌려온 COG(+Sub)의 셰이프는 기존
                    # "Pelvis 셰이프"와 완전히 분리된 별도 블록으로,
                    # 그 아래에 배치한다(Pelvis 셰이프는 어디까지나
                    # Pelvis만 지칭해야 하므로 섞지 않는다). COG 옵션/Sub 체크박스 상태에 따라
                    # 전체 블록과 Sub 행 각각 실시간으로 노출된다.
                    _chk_cog_ref = getattr(self, "_pelvis_cog_option_check", None)
                    _chk_cog_sub_ref = getattr(self, "_pelvis_cog_sub_option_check", None)
                    if disp == "Pelvis" and _chk_cog_ref is not None:
                        _cog_label = (
                            "root" if self._is_master_root_active() else "COG"
                        )
                        _cog_key = f"{key}_cog"
                        _cog_sub_key = f"{key}_cog_sub"
                        # COG(빌려온)는 master-root 여부와 무관하게
                        # 항상 diamond가 기본이어야 한다 — 이름이
                        # "root"로 바뀌는 건 Root(tier1/Master)의
                        # 명명 규칙을 빌린 것뿐이지 셰이프까지
                        # Root처럼 바꿀 이유는 없다(실제로 지적된 문제 — 예전엔 실수로 master-root일
                        # 때 square로 하드코딩돼 있었음).
                        _cog_default_shape = "diamond"

                        _cog_block = QtWidgets.QWidget()
                        _cog_block_v = QtWidgets.QVBoxLayout(_cog_block)
                        _cog_block_v.setContentsMargins(0, 0, 0, 0)
                        _cog_block_v.setSpacing(5)

                        ss_cog = MultiShapeSelector(
                            tr("{p0} 셰이프", p0=_cog_label), _cog_default_shape,
                            shapes=_get_preset_shapes(_cog_key),
                            items=[(_cog_label, _cog_key),
                                   (f"{_cog_label}_sub", _cog_sub_key)],
                            enable_widget=_chk_cog_sub_ref,
                        )
                        _cog_block_v.addWidget(self._label(tr("{p0} 컨트롤 셰이프", p0=_cog_label)))
                        _cog_block_v.addWidget(ss_cog)
                        # 진짜 COG 뼈(root_COG)의 기본색과 동일하게
                        # 노랑(#ffff00)을 폴백값으로 쓴다 — _cog_key가
                        # 동적으로 생성되는 키(f"{key}_cog")라
                        # _DEFAULT_COLORS에 정적으로 등록하기 어려워서
                        # 여기서 직접 폴백한다.
                        cs_cog = ColorSelector(
                            default=_get_default_color(_cog_key) or "#ffff00")
                        _cog_block_v.addWidget(self._label(tr("색깔 선택")))
                        _cog_block_v.addWidget(cs_cog)

                        sec.add_widget(_cog_block)

                        if hasattr(ss_cog, 'get_per_selectors'):
                            for _pk, _psel in ss_cog.get_per_selectors().items():
                                self._shape_selectors[_pk] = _psel
                        self._shape_selectors[_cog_key] = ss_cog
                        self._color_selectors[_cog_key] = cs_cog

                        def _update_cog_block_visible(
                            _blk=_cog_block, _c=_chk_cog_ref
                        ):
                            _blk.setVisible(_c.isChecked())
                        _update_cog_block_visible()
                        _chk_cog_ref.stateChanged.connect(
                            lambda s: _update_cog_block_visible()
                        )

                        if _chk_cog_sub_ref is not None:
                            def _update_cog_sub_row_visible(
                                _ss=ss_cog, _key=_cog_sub_key, _c=_chk_cog_sub_ref
                            ):
                                _ss.set_row_visible(_key, _c.isChecked())
                            _update_cog_sub_row_visible()
                            _chk_cog_sub_ref.stateChanged.connect(
                                lambda s: _update_cog_sub_row_visible()
                            )

                    self._sections[key] = sec
                    sec.finalize()
                    v.addWidget(sec)

            elif ctype == "spine":
                comp = comps[0]
                sec = ToggleSection(
                    tr("Spine  ({p0}개 조인트)", p0=len(comp.joints)), "#33ccbb")
                sec.chk.setChecked(comp.enabled)
                sec.chk.stateChanged.connect(
                    lambda s, c=comp: setattr(c, "enabled", bool(s))
                )
                # 컨트롤 정렬 모드 선택 (뼈 방향 배치 / World Origin 정렬)
                # FK와 IK 양쪽 모두에 동일하게 적용된다.
                cmb_orient = QtWidgets.QComboBox()
                cmb_orient.addItem(tr("뼈 방향 배치"), userData="뼈 방향 배치")
                cmb_orient.addItem(tr("World Origin 정렬"), userData="World Origin 정렬")
                sec.add_option(tr("컨트롤 정렬"), cmb_orient)
                self._orient_mode_combos["spine"] = cmb_orient
                # 전환 어트리뷰트 타입(Float/Integer) — spine_Set_CTRL의
                # IKFK / IK_Stretch_AND_Squash_Intensity에 적용된다.
                # Leg/Arm과 동일한 목적, 컨트롤 정렬 바로 아래 배치.
                # Spine은 좌우 구분이 없는 단일 컴포넌트라 side 없이
                # "spine" 키 하나로 관리한다.
                cmb_spine_ik_transition = QtWidgets.QComboBox()
                cmb_spine_ik_transition.addItems(["Float", "Integer"])
                sec.add_option(tr("전환 어트리뷰트 타입"), cmb_spine_ik_transition)
                self._ik_transition_type_combos["spine"] = cmb_spine_ik_transition
                # Solver 선택 UI는 제거했다 — 항상 IK/FK 둘 다 빌드한다.
                # Mid 컨트롤 / Stretch·Squash 옵션도 제거했다(사용되지
                # 않는 위젯이었음).

                if len(comp.joints) < 5:
                    # 이건 오류/경고 상황이 아니라 정상적인 설계
                    # 분기(본 개수가 적으면 IK/Set 없이 FK만 빌드)라,
                    # 주황색 경고 스타일(⚠) 대신 담백한 안내 텍스트로
                    # 표시한다(실제로 지적된 문제 — Mixamo
                    # 처럼 spine이 3개인 게 정상인 스켈레톤에서도
                    # 매번 경고처럼 보였음).
                    info_lbl = QtWidgets.QLabel(
                        tr("Spine 본이 {p0}개(최소 5개부터 IK/Set 지원) — FK만 빌드됩니다.", p0=len(comp.joints))
                    )
                    info_lbl.setWordWrap(True)
                    info_lbl.setStyleSheet(
                        "color:#888;font-size:11px;padding:4px 0;"
                    )
                    sec.add_widget(info_lbl)

                # ── FK 컨트롤 셰이프 (spine 전용 서브클래스 사용) ────
                ss_fk = SpineFKShapeSelector(comp.joints)
                sec.add_widget(self._label(tr("FK 컨트롤 셰이프")))
                sec.add_widget(ss_fk)
                # 개별 spine 커브 래퍼 등록
                for _jn, _sel in ss_fk.get_per_spine_selectors().items():
                    self._shape_selectors[f"spine_fk_{_jn}"] = _sel
                self._sub_ctrl_checks["spine_per_joint"] = ss_fk._chk_per

                cs_fk = ColorSelector(default=_get_default_color("spine_fk"))
                sec.add_widget(self._label(tr("FK 색깔 선택")))
                sec.add_widget(cs_fk)
                self._shape_selectors["spine_fk"] = ss_fk
                self._color_selectors["spine_fk"] = cs_fk

                cs_fk.set_on_change(sec.set_dot_color)
                sec.set_dot_color(cs_fk.get_color())

                # IK/Set은 spine 본이 5개 이상일 때만 실제로 빌드되므로
                # (ctrl_builder.py의 "Spine IK: ... 건너뜀" 분기와 동일
                # 조건), 5개 미만이면 셰이프 선택기 자체를 아예 노출
                # 하지 않는다 — 지금까지는 어차피 쓸모없는데도 항상
                # 노출되고 있었다(실제로 지적된 문제).
                if len(comp.joints) >= 5:
                    # IK는 FK와 모양은 같지만(초기 기본값을 FK에서 그대로
                    # 가져옴) 이후로는 독립적으로 바꿀 수 있는 별개의
                    # 셀렉터다 — UI도 빌드 로직도 FK와 분리되어 있다.
                    _ik_items = [("Spine_IK_01", "spine_ik_01"),
                                 ("Spine_IK_02", "spine_ik_02"),
                                 ("Spine_IK_03", "spine_ik_03")]
                    ss_ik = MultiShapeSelector(
                        "IK", ss_fk.get_shape(),
                        shapes=_get_preset_shapes("spine_ik"),
                        items=_ik_items)
                    sec.add_widget(self._label(tr("IK 컨트롤 셰이프")))
                    sec.add_widget(ss_ik)
                    cs_ik = ColorSelector(default=_get_default_color("spine_ik"))
                    sec.add_widget(self._label(tr("IK 색깔 선택")))
                    sec.add_widget(cs_ik)
                    for _k, _sel in ss_ik.get_per_selectors().items():
                        self._shape_selectors[_k] = _sel
                    self._shape_selectors["spine_ik"] = ss_ik
                    self._color_selectors["spine_ik"] = cs_ik
                    cs_ik.set_on_change(sec.set_dot_color)

                    # Spine_Set_CTRL — L_leg_PV_CTRL이 쓰는 'cross' 셰이프를
                    # 기본값으로 하는 별도 셀렉터. spine_03(가운데) 위치에
                    # 생성되는 독립 컨트롤러용.
                    ss_set = ShapeSelector("Set", "cross", shapes=_get_preset_shapes("spine_set"))
                    sec.add_widget(self._label(tr("Set 컨트롤 셰이프")))
                    sec.add_widget(ss_set)
                    cs_set = ColorSelector(default=_get_default_color("spine_set"))
                    sec.add_widget(self._label(tr("Set 색깔 선택")))
                    sec.add_widget(cs_set)
                    cs_set.set_on_change(sec.set_dot_color)
                    self._shape_selectors["spine_set"] = ss_set
                    self._color_selectors["spine_set"] = cs_set

                self._sections["spine"] = sec
                sec.finalize()
                v.addWidget(sec)

            elif ctype == "head":
                comp = comps[0]
                head_total = len(comp.joints) + len(getattr(comp, "sub_joints", None) or [])
                sec = ToggleSection(
                    tr("Head / Neck  ({p0}개 조인트)", p0=head_total), "#bb88ee")
                sec.chk.setChecked(comp.enabled)
                sec.chk.stateChanged.connect(
                    lambda s, c=comp: setattr(c, "enabled", bool(s))
                )
                # 컨트롤 정렬 모드 선택 (뼈 방향 배치 / World Origin 정렬)
                cmb_orient_h = QtWidgets.QComboBox()
                cmb_orient_h.addItem(tr("뼈 방향 배치"), userData="뼈 방향 배치")
                cmb_orient_h.addItem(tr("World Origin 정렬"), userData="World Origin 정렬")
                sec.add_option(tr("컨트롤 정렬"), cmb_orient_h)
                self._orient_mode_combos["head"] = cmb_orient_h

                # Eye L/R, Jaw 생성 여부는 더 이상 이 섹션의 토글로
                # 결정하지 않는다 — Guide Build에서 Eye/Jaw locator를
                # 선택했는지에 따라 결정된다(아래에서 그 체크박스를
                # 그대로 등록). 셰이프/색상 설정은 그와 무관하게 항상
                # 유효하므로 토글 없이 계속 노출한다.
                # ── Neck: neck 조인트 개수만큼 MultiShapeSelector ──────
                neck_joints = comp.joints[:-1]  # 마지막 제외 = neck
                if neck_joints:
                    _neck_items = [
                        (jnt.split("|")[-1], f"head_neck_{jnt.split('|')[-1]}")
                        for jnt in neck_joints
                    ]
                    ss_neck = MultiShapeSelector(
                        "Neck", "circle",
                        shapes=_get_preset_shapes("head_neck"),
                        items=_neck_items,
                    )
                    sec.add_widget(self._label(tr("Neck 컨트롤 셰이프")))
                    sec.add_widget(ss_neck)
                    cs_neck = ColorSelector(default=_get_default_color("head_neck"))
                    sec.add_widget(self._label(tr("Neck 색깔 선택")))
                    sec.add_widget(cs_neck)
                    cs_neck.set_on_change(sec.set_dot_color)
                    # per-neck 개별 셀렉터 등록
                    for _pk, _psel in ss_neck.get_per_selectors().items():
                        self._shape_selectors[_pk] = _psel
                    self._shape_selectors["head_neck"] = ss_neck
                    self._color_selectors["head_neck"] = cs_neck

                # ── Head ────────────────────────────────────────────────
                ss = ShapeSelector("Head", "circle", shapes=_get_preset_shapes("head"))
                sec.add_widget(self._label(tr("Head 컨트롤 셰이프")))
                sec.add_widget(ss)
                cs = ColorSelector(default=_get_default_color("head"))
                sec.add_widget(self._label(tr("Head 색깔 선택")))
                sec.add_widget(cs)
                cs.set_on_change(sec.set_dot_color)
                sec.set_dot_color(cs.get_color())
                self._shape_selectors["head"] = ss
                self._color_selectors["head"] = cs

                # ── Eye ─────────────────────────────────────────────────
                ss_eye = PresetOnlyShapeSelector("Eye", "eyes", shapes=_get_preset_shapes("head_eye"))
                sec.add_widget(self._label(tr("Eye 컨트롤 셰이프")))
                sec.add_widget(ss_eye)
                cs_eye = ColorSelector(default=_get_default_color("head_eye"))
                sec.add_widget(self._label(tr("Eye 색깔 선택")))
                sec.add_widget(cs_eye)
                cs_eye.set_on_change(sec.set_dot_color)
                self._shape_selectors["head_eye"] = ss_eye
                self._color_selectors["head_eye"] = cs_eye

                self._sections["head"] = sec
                sec.finalize()
                v.addWidget(sec)

        if has_center:
            v.addWidget(self._sep())

        # ── L→R 셰이프 미러링 배너 ──────────────────────
        # arm/leg 계열(팔다리/손가락/발가락/트위스트) 컴포넌트가 하나라도
        # 있을 때만 노출한다.
        _has_any_limb = any(groups.get(t) for t in
                             ("limb", "finger", "toe", "twist"))
        if _has_any_limb:
            self._mirror_bar = MirrorToggleSection(
                self._on_mirror_toggled, self._on_mirror_axis_changed)
            v.addWidget(self._mirror_bar)

        # ── L_arm / R_arm / L_leg / R_leg 그룹 ──────────
        has_limb = False
        for side in ["L", "R"]:
            side_color = "#4499ee" if side == "L" else "#ee9944"

            # ── {side}_arm 그룹 ──
            arm_limb = [c for c in groups.get("limb", [])
                        if c.side == side and c.name == "arm"]
            clav_side = [c for c in groups.get("limb", [])
                         if c.side == side and c.name == "clavicle"]
            finger_side = [c for c in groups.get("finger", [])
                           if c.side == side]
            twist_arm_side = [c for c in groups.get("twist", [])
                              if c.side == side and "arm" in c.name]

            if arm_limb or clav_side or finger_side or twist_arm_side:
                has_limb = True
                group = SectionGroup(f"{side}_arm", side_color)
                self._section_groups.append(group)
                self._group_sections[f"{side}_arm"] = group
                if side == "R":
                    _l_arm_group = self._group_sections.get("L_arm")
                    if _l_arm_group is not None:
                        self._register_enabled_mirror(group, _l_arm_group)

                if clav_side:
                    csec = ToggleSection("Clavicle", side_color)
                    _clav_comp = clav_side[0]
                    csec.chk.setChecked(_clav_comp.enabled)
                    csec.chk.stateChanged.connect(
                        lambda s, c=_clav_comp: setattr(c, "enabled", bool(s))
                    )
                    if side == "R":
                        _l_csec = self._sections.get("clavicle_L")
                        if _l_csec is not None:
                            self._offset_mirror_pairs.append(
                                (csec, csec._offset_spin, _l_csec._offset_spin))
                            csec.set_offset_mirrored(self._mirror_lr_enabled)
                            self._register_enabled_mirror(csec, _l_csec)
                    ss = ShapeSelector("Clavicle", "clavicle",
                                       shapes=_get_preset_shapes("clavicle"))
                    csec.add_widget(self._label(tr("컨트롤 셰이프")))
                    csec.add_widget(ss)
                    ccol = ColorSelector(default=(
                        "#0000ff" if side == "L" else "#ff1a05"),
                                   palette="blue" if side == "L" else "red")
                    csec.add_widget(self._label(tr("색깔 선택")))
                    csec.add_widget(ccol)
                    ccol.set_on_change(csec.set_dot_color)
                    csec.set_dot_color(ccol.get_color())
                    key = f"clavicle_{side}"
                    self._shape_selectors[key] = ss
                    self._mirror_register(side, ss, "clavicle_L")
                    self._color_selectors[key] = ccol
                    self._sections[key] = csec
                    csec.finalize()
                    group.add_child(csec)

                if arm_limb:
                    jnt_count = len(arm_limb[0].joints)
                    asec = ToggleSection(tr("Arm  ({p0}개 조인트)", p0=jnt_count), side_color)
                    _arm_comp = arm_limb[0]
                    asec.chk.setChecked(_arm_comp.enabled)
                    asec.chk.stateChanged.connect(
                        lambda s, c=_arm_comp: setattr(c, "enabled", bool(s))
                    )
                    _arm_pal = "blue" if side == "L" else "red"
                    if side == "R":
                        _l_asec = self._sections.get("arm_L")
                        if _l_asec is not None:
                            self._offset_mirror_pairs.append(
                                (asec, asec._offset_spin, _l_asec._offset_spin))
                            asec.set_offset_mirrored(self._mirror_lr_enabled)
                            self._register_enabled_mirror(asec, _l_asec)
                    # Arm의 upperArm/foreArm/hand IK CTRL 정렬은
                    # 항상 "뼈 방향 배치"로 고정한다 — AutoRotate/
                    # Twist 롤 추출 파이프라인이 이 컨트롤 자신의
                    # 로컬 축(뼈 방향과 일치해야 함)을 전제로 계산
                    # 하는데, "World Origin 정렬"이면 그 전제가
                    # 깨져서 계산 자체가 무의미해진다(드롭다운 자체를 제거, ctrl_builder.py의
                    # _get_orient_mode가 콤보 없을 때 "뼈 방향 배치"
                    # 를 기본 반환하도록 맞춰뒀다).
                    # 전환 어트리뷰트 타입(Float/Integer) — Leg와
                    # 동일한 목적, IK 컨트롤 정렬 바로 아래에 배치.
                    cmb_arm_ik_transition = QtWidgets.QComboBox()
                    cmb_arm_ik_transition.addItems(["Float", "Integer"])
                    _arm_trans_row = MirrorableOptionRow(
                        tr("전환 어트리뷰트 타입"), cmb_arm_ik_transition)
                    _arm_trans_row.set_tooltip(
                        tr("Auto_Rotate/Stretch/Lock_knee 같은 전환용 어트리뷰트를\n"
                        "부드럽게(Float) 만들지, 딱 끊기게(Integer) 만들지 선택합니다.")
                    )
                    asec.add_widget(_arm_trans_row)
                    self._ik_transition_type_combos[f"arm_{side}"] = cmb_arm_ik_transition
                    if side == "R":
                        _l_trans_combo = self._ik_transition_type_combos.get("arm_L")
                        if _l_trans_combo is not None:
                            self._orient_mirror_pairs.append(
                                (_arm_trans_row, cmb_arm_ik_transition, _l_trans_combo))
                            _arm_trans_row.set_mirrored(self._mirror_lr_enabled)

                    # IK Softness 최댓값 — 토글 없이 항상 노출(Leg
                    # 탭과 같은 스타일). hand_l_IK_CTRL.IK_Softness
                    # 어트리뷰트 자체는 항상 생성되니, min=0 고정에
                    # max만 여기서 조정한다.
                    _arm_iksoft_row = QtWidgets.QWidget()
                    _arm_iksoft_row_l = QtWidgets.QHBoxLayout(_arm_iksoft_row)
                    _arm_iksoft_row_l.setContentsMargins(0, 0, 0, 0)
                    _arm_iksoft_row_l.setSpacing(8)
                    _arm_iksoft_lbl = QtWidgets.QLabel("IK Softness")
                    _arm_iksoft_lbl.setStyleSheet("color:#999;font-size:11px;")
                    _lbl_w(_arm_iksoft_lbl, 120)
                    _arm_iksoft_row_l.addWidget(_arm_iksoft_lbl)
                    _arm_iksoft_max_lbl = QtWidgets.QLabel(tr("최댓값"))
                    _arm_iksoft_max_lbl.setStyleSheet("color:#999;font-size:11px;")
                    _arm_iksoft_row_l.addWidget(_arm_iksoft_max_lbl)
                    _arm_iksoft_spin = QtWidgets.QDoubleSpinBox()
                    _arm_iksoft_spin.setRange(0.1, 100.0)
                    _arm_iksoft_spin.setDecimals(1)
                    _arm_iksoft_spin.setValue(20.0)
                    _arm_iksoft_spin.setFixedHeight(24)
                    _arm_iksoft_spin.setFixedWidth(80)
                    _arm_iksoft_row_l.addWidget(_arm_iksoft_spin)
                    _arm_iksoft_row_l.addStretch()
                    asec.add_widget(_arm_iksoft_row)
                    self._arm_ik_softness_max_widgets[side] = _arm_iksoft_spin
                    if side == "R":
                        _l_arm_iksoft_spin = self._arm_ik_softness_max_widgets.get("L")
                        if _l_arm_iksoft_spin is not None:
                            self._offset_mirror_pairs.append(
                                (asec, _arm_iksoft_spin, _l_arm_iksoft_spin))
                            self._register_value_mirror(
                                _arm_iksoft_row_l, [_arm_iksoft_spin],
                                [_l_arm_iksoft_spin],
                                extra_hide_widgets=[_arm_iksoft_max_lbl])

                    # IK Length Offset 최솟값/최댓값 — Leg 탭과 동일한
                    # 패턴. 활성화 여부 자체는 Plugin Setting의 전역
                    # 토글(self.chk_leg_length_offset_enabled, Leg와
                    # 공유)로 관리하고, 여기(Arm 탭)엔 그 토글이
                    # 켜졌을 때만 보이는 min/max 필드를 독립적으로
                    # 둔다 — 값 자체는 Leg와 별개로 저장된다
                    # (self._arm_length_offset_widgets).
                    def _make_minmax_row_arm(label_text, default_min, default_max):
                        row_w = QtWidgets.QWidget()
                        row_l = QtWidgets.QHBoxLayout(row_w)
                        row_l.setContentsMargins(0, 0, 0, 0)
                        row_l.setSpacing(8)
                        lbl = QtWidgets.QLabel(label_text)
                        lbl.setStyleSheet("color:#999;font-size:11px;")
                        _lbl_w(lbl, 120)
                        row_l.addWidget(lbl)
                        min_lbl = QtWidgets.QLabel(tr("최솟값"))
                        min_lbl.setStyleSheet("color:#999;font-size:11px;")
                        row_l.addWidget(min_lbl)
                        spin_min = QtWidgets.QDoubleSpinBox()
                        spin_min.setRange(0.0, 10.0)
                        spin_min.setDecimals(2)
                        spin_min.setValue(default_min)
                        spin_min.setFixedHeight(24)
                        spin_min.setFixedWidth(80)
                        row_l.addWidget(spin_min)
                        max_lbl = QtWidgets.QLabel(tr("최댓값"))
                        max_lbl.setStyleSheet("color:#999;font-size:11px;")
                        row_l.addWidget(max_lbl)
                        spin_max = QtWidgets.QDoubleSpinBox()
                        spin_max.setRange(0.0, 10.0)
                        spin_max.setDecimals(2)
                        spin_max.setValue(default_max)
                        spin_max.setFixedHeight(24)
                        spin_max.setFixedWidth(80)
                        row_l.addWidget(spin_max)
                        row_l.addStretch()
                        return row_w, row_l, spin_min, spin_max, min_lbl, max_lbl

                    (_alo_upper_row, _alo_upper_row_l, _alo_upper_min, _alo_upper_max,
                     _alo_upper_min_lbl, _alo_upper_max_lbl) = _make_minmax_row_arm(
                        "Length offset Upper", 0.1, 2.0)
                    (_alo_lower_row, _alo_lower_row_l, _alo_lower_min, _alo_lower_max,
                     _alo_lower_min_lbl, _alo_lower_max_lbl) = _make_minmax_row_arm(
                        "Length offset Lower", 0.1, 2.0)
                    asec.add_widget(_alo_upper_row)
                    asec.add_widget(_alo_lower_row)

                    _global_alo_enabled = getattr(
                        self, "chk_leg_length_offset_enabled", None)
                    _alo_initial_visible = (
                        _global_alo_enabled.isChecked()
                        if _global_alo_enabled is not None else False
                    )
                    _alo_upper_row.setVisible(_alo_initial_visible)
                    _alo_lower_row.setVisible(_alo_initial_visible)
                    self._arm_length_offset_rows.extend(
                        [_alo_upper_row, _alo_lower_row])

                    self._arm_length_offset_widgets[side] = {
                        "upper_min": _alo_upper_min, "upper_max": _alo_upper_max,
                        "lower_min": _alo_lower_min, "lower_max": _alo_lower_max,
                    }
                    if side == "R":
                        _l_alo_widgets = self._arm_length_offset_widgets.get("L")
                        if _l_alo_widgets is not None:
                            for _key, _r_spin in (
                                ("upper_min", _alo_upper_min), ("upper_max", _alo_upper_max),
                                ("lower_min", _alo_lower_min), ("lower_max", _alo_lower_max),
                            ):
                                _l_spin = _l_alo_widgets.get(_key)
                                if _l_spin is not None:
                                    self._offset_mirror_pairs.append(
                                        (asec, _r_spin, _l_spin))
                            self._register_value_mirror(
                                _alo_upper_row_l,
                                [_alo_upper_min, _alo_upper_max],
                                [_l_alo_widgets.get("upper_min"),
                                 _l_alo_widgets.get("upper_max")],
                                extra_hide_widgets=[_alo_upper_min_lbl, _alo_upper_max_lbl])
                            self._register_value_mirror(
                                _alo_lower_row_l,
                                [_alo_lower_min, _alo_lower_max],
                                [_l_alo_widgets.get("lower_min"),
                                 _l_alo_widgets.get("lower_max")],
                                extra_hide_widgets=[_alo_lower_min_lbl, _alo_lower_max_lbl])

                    # IK Volume Offset — Leg 탭과 완전히 동일한 패턴
                    # (Limb Squash용, Length_offset_lower 바로 아래).
                    (_avo_upper_row, _avo_upper_row_l, _avo_upper_min, _avo_upper_max,
                     _avo_upper_min_lbl, _avo_upper_max_lbl) = _make_minmax_row_arm(
                        "Volume Offset Upper", 0.1, 2.0)
                    (_avo_lower_row, _avo_lower_row_l, _avo_lower_min, _avo_lower_max,
                     _avo_lower_min_lbl, _avo_lower_max_lbl) = _make_minmax_row_arm(
                        "Volume Offset Lower", 0.1, 2.0)
                    asec.add_widget(_avo_upper_row)
                    asec.add_widget(_avo_lower_row)

                    _global_avo_enabled = getattr(
                        self, "chk_leg_volume_offset_enabled", None)
                    _avo_initial_visible = (
                        _global_avo_enabled.isChecked()
                        if _global_avo_enabled is not None else False
                    )
                    _avo_upper_row.setVisible(_avo_initial_visible)
                    _avo_lower_row.setVisible(_avo_initial_visible)
                    self._arm_volume_offset_rows.extend(
                        [_avo_upper_row, _avo_lower_row])

                    self._arm_volume_offset_widgets[side] = {
                        "upper_min": _avo_upper_min, "upper_max": _avo_upper_max,
                        "lower_min": _avo_lower_min, "lower_max": _avo_lower_max,
                    }
                    if side == "R":
                        _l_avo_widgets = self._arm_volume_offset_widgets.get("L")
                        if _l_avo_widgets is not None:
                            for _key, _r_spin in (
                                ("upper_min", _avo_upper_min), ("upper_max", _avo_upper_max),
                                ("lower_min", _avo_lower_min), ("lower_max", _avo_lower_max),
                            ):
                                _l_spin = _l_avo_widgets.get(_key)
                                if _l_spin is not None:
                                    self._offset_mirror_pairs.append(
                                        (asec, _r_spin, _l_spin))
                            self._register_value_mirror(
                                _avo_upper_row_l,
                                [_avo_upper_min, _avo_upper_max],
                                [_l_avo_widgets.get("upper_min"),
                                 _l_avo_widgets.get("upper_max")],
                                extra_hide_widgets=[_avo_upper_min_lbl, _avo_upper_max_lbl])
                            self._register_value_mirror(
                                _avo_lower_row_l,
                                [_avo_lower_min, _avo_lower_max],
                                [_l_avo_widgets.get("lower_min"),
                                 _l_avo_widgets.get("lower_max")],
                                extra_hide_widgets=[_avo_lower_min_lbl, _avo_lower_max_lbl])

                    # LockElbow PV Scale 배율 — Length Offset 바로
                    # 아래. 활성화 토글은 Plugin Setting 전역
                    # (chk_leg_lockknee_scaleblend_enabled, Leg와
                    # 공유)이고, 배율 값 자체는 Arm 탭 독립.
                    _alkb_row = QtWidgets.QWidget()
                    _alkb_row_l = QtWidgets.QHBoxLayout(_alkb_row)
                    _alkb_row_l.setContentsMargins(0, 0, 0, 0)
                    _alkb_row_l.setSpacing(8)
                    _alkb_lbl = QtWidgets.QLabel("LockElbow PV Scale")
                    _alkb_lbl.setStyleSheet("color:#999;font-size:11px;")
                    _lbl_w(_alkb_lbl, 120)
                    _alkb_row_l.addWidget(_alkb_lbl)
                    _alkb_factor_lbl = QtWidgets.QLabel(tr("배율"))
                    _alkb_factor_lbl.setStyleSheet("color:#999;font-size:11px;")
                    _alkb_row_l.addWidget(_alkb_factor_lbl)
                    _alkb_factor_spin = QtWidgets.QDoubleSpinBox()
                    _alkb_factor_spin.setRange(0.1, 10.0)
                    _alkb_factor_spin.setDecimals(2)
                    _alkb_factor_spin.setValue(2.0)
                    _alkb_factor_spin.setFixedHeight(24)
                    _alkb_factor_spin.setFixedWidth(80)
                    _alkb_row_l.addWidget(_alkb_factor_spin)
                    _alkb_row_l.addStretch()
                    asec.add_widget(_alkb_row)

                    _global_alkb_enabled = getattr(
                        self, "chk_leg_lockknee_scaleblend_enabled", None)
                    _alkb_initial_visible = (
                        _global_alkb_enabled.isChecked()
                        if _global_alkb_enabled is not None else False
                    )
                    _alkb_row.setVisible(_alkb_initial_visible)
                    self._arm_lockelbow_scaleblend_rows.append(_alkb_row)
                    self._arm_lockelbow_scaleblend_widgets[side] = _alkb_factor_spin
                    if side == "R":
                        _l_alkb_spin = self._arm_lockelbow_scaleblend_widgets.get("L")
                        if _l_alkb_spin is not None:
                            self._offset_mirror_pairs.append(
                                (asec, _alkb_factor_spin, _l_alkb_spin))
                            self._register_value_mirror(
                                _alkb_row_l, [_alkb_factor_spin], [_l_alkb_spin],
                                extra_hide_widgets=[_alkb_factor_lbl])

                    # ── FK (먼저) + MultiShapeSelector ───────────────────
                    _arm_fk_items = [
                        (jnt.split("|")[-1],
                         f"arm_fk_{side}_{jnt.split('|')[-1]}")
                        for jnt in arm_limb[0].joints
                    ]
                    ss_fk = MultiShapeSelector(
                        "FK", "circle",
                        shapes=_get_preset_shapes("arm_fk"),
                        items=_arm_fk_items,
                    )
                    asec.add_widget(self._label(tr("FK 컨트롤 셰이프")))
                    asec.add_widget(ss_fk)
                    cs_fk = ColorSelector(default=(
                        "#0000ff" if side == "L" else "#ff1a05"),
                                   palette=_arm_pal)
                    asec.add_widget(self._label(tr("FK 색깔 선택")))
                    asec.add_widget(cs_fk)
                    cs_fk.set_on_change(asec.set_dot_color)
                    asec.set_dot_color(cs_fk.get_color())
                    # ── IK ─────────────────────────────────────────────
                    # IK 컨트롤이 이제 Hand(끝점)뿐 아니라 UpperArm
                    # (Lock_knee 대비 두 번째 IK 컨트롤)까지 2개라서,
                    # MultiShapeSelector로 각각 개별 지정 가능하게 한다.
                    _arm_ik_hand_jnt = arm_limb[0].joints[-1].split("|")[-1]
                    _arm_ik_upper_jnt = arm_limb[0].joints[0].split("|")[-1]
                    # 표시 순서를 upperArm → lowerArm → hand(해부학적
                    # 상단→하단 순)로 맞춘다 — 등록 순서와 무관하게
                    # 항상 이 순서로 나오도록 리스트 자체를 이 순서로
                    # 구성한다.
                    _arm_ik_items = [
                        (_arm_ik_upper_jnt, f"arm_ik_{side}_{_arm_ik_upper_jnt}"),
                    ]
                    if len(arm_limb[0].joints) > 1:
                        _arm_ik_lower_jnt = arm_limb[0].joints[1].split("|")[-1]
                        _arm_ik_items.append(
                            (_arm_ik_lower_jnt, f"arm_ik_{side}_{_arm_ik_lower_jnt}"))
                    _arm_ik_items.append(
                        (_arm_ik_hand_jnt, f"arm_ik_{side}_{_arm_ik_hand_jnt}"))
                    ss_ik = MultiShapeSelector(
                        "IK", "cube", shapes=_get_preset_shapes("arm_ik"),
                        items=_arm_ik_items,
                    )
                    asec.add_widget(self._label(tr("IK 컨트롤 셰이프")))
                    asec.add_widget(ss_ik)

                    # UpperArm/LowerArm IK CTRL 생성 여부에 따라, 해당
                    # 개별 지정 행을 실시간으로 노출/숨김 — 생성 자체가
                    # 꺼져 있으면 그 셰이프를 지정할 대상 CTRL이 없으니
                    # (실제로 지적된 문제 — 컨트롤러 생성이
                    # 꺼져 있어도 행이 항상 나오고 있었음).
                    _limb_ik_cbs = getattr(self, "_limb_ik_ctrl_checkboxes", {})
                    _upper_cb = _limb_ik_cbs.get("upperarm")
                    _lower_cb = _limb_ik_cbs.get("lowerarm")
                    _upper_key = _arm_ik_items[0][1]
                    if _upper_cb is not None:
                        ss_ik.set_row_visible(_upper_key, _upper_cb.isChecked())
                        _upper_cb.stateChanged.connect(
                            lambda s, _k=_upper_key, _ss=ss_ik: _ss.set_row_visible(_k, bool(s)))
                    if len(arm_limb[0].joints) > 1 and _lower_cb is not None:
                        _lower_key = _arm_ik_items[1][1]
                        ss_ik.set_row_visible(_lower_key, _lower_cb.isChecked())
                        _lower_cb.stateChanged.connect(
                            lambda s, _k=_lower_key, _ss=ss_ik: _ss.set_row_visible(_k, bool(s)))

                    cs_ik = ColorSelector(default=(
                        "#0000ff" if side == "L" else "#ff1a05"),
                                   palette=_arm_pal)
                    asec.add_widget(self._label(tr("IK 색깔 선택")))
                    asec.add_widget(cs_ik)
                    cs_ik.set_on_change(asec.set_dot_color)
                    # ── Hand Set ───────────────────────────────────────
                    ss_set = ShapeSelector("Set", "cross", shapes=_get_preset_shapes("hand_set"))
                    asec.add_widget(self._label(tr("Hand Set 컨트롤 셰이프")))
                    asec.add_widget(ss_set)
                    cs_set = ColorSelector(default=(
                        "#0000ff" if side == "L" else "#ff1a05"),
                                   palette=_arm_pal)
                    asec.add_widget(self._label(tr("Hand Set 색깔 선택")))
                    asec.add_widget(cs_set)
                    cs_set.set_on_change(asec.set_dot_color)
                    # ── PV ─────────────────────────────────────────────
                    ss_arm_pv = ShapeSelector("PV", "octahedron", shapes=_get_preset_shapes("arm_pv"))
                    asec.add_widget(self._label(tr("PV 컨트롤 셰이프")))
                    asec.add_widget(ss_arm_pv)
                    cs_arm_pv = ColorSelector(default=(
                        "#0000ff" if side == "L" else "#ff1a05"),
                                   palette=_arm_pal)
                    asec.add_widget(self._label(tr("PV 색깔 선택")))
                    asec.add_widget(cs_arm_pv)
                    cs_arm_pv.set_on_change(asec.set_dot_color)
                    # 등록: per-fk/per-ik 먼저, main 마지막
                    for _pk, _psel in ss_fk.get_per_selectors().items():
                        self._shape_selectors[_pk] = _psel
                    for _pk, _psel in ss_ik.get_per_selectors().items():
                        self._shape_selectors[_pk] = _psel
                    self._shape_selectors[f"arm_fk_{side}"] = ss_fk
                    self._shape_selectors[f"arm_ik_{side}"] = ss_ik
                    self._shape_selectors[f"hand_set_{side}"] = ss_set
                    self._shape_selectors[f"arm_pv_{side}"] = ss_arm_pv
                    self._mirror_register(side, ss_fk, "arm_fk_L")
                    self._mirror_register(side, ss_ik, "arm_ik_L")
                    self._mirror_register(side, ss_set, "hand_set_L")
                    self._mirror_register(side, ss_arm_pv, "arm_pv_L")
                    self._color_selectors[f"arm_fk_{side}"] = cs_fk
                    self._color_selectors[f"arm_ik_{side}"] = cs_ik
                    self._color_selectors[f"arm_pv_{side}"] = cs_arm_pv
                    self._color_selectors[f"hand_set_{side}"] = cs_set
                    key = f"arm_{side}"
                    self._sections[key] = asec
                    asec.finalize()
                    group.add_child(asec)

                for comp_tw in twist_arm_side:
                    tsec = ToggleSection(
                        tr("Twist  ({p0}개 조인트)", p0=len(comp_tw.joints)), "#66aacc")
                    self._mark_ghost_twist_section(tsec, comp_tw)
                    tsec.chk.setChecked(comp_tw.enabled)
                    tsec.chk.stateChanged.connect(
                        lambda s, c=comp_tw: setattr(c, "enabled", bool(s))
                    )
                    if comp_tw.side == "R":
                        _l_tsec = self._sections.get(f"twist_L_{comp_tw.name}")
                        if _l_tsec is not None:
                            self._offset_mirror_pairs.append(
                                (tsec, tsec._offset_spin, _l_tsec._offset_spin))
                            tsec.set_offset_mirrored(self._mirror_lr_enabled)
                            self._register_enabled_mirror(tsec, _l_tsec)
                    # AutoRot용 twist_ratio_{본} 인덱스 박스 — Leg
                    # 탭과 동일한 패턴(upperarm/forearm 감지). Mirror는
                    # 뼈 이름 자체가 L/R마다 다르므로(_l_/_r_ 포함),
                    # 이름이 아니라 감지 순서(리스트 위치)로 L↔R을
                    # 짝짓는다 — 좌우 대칭 스켈레톤이면 순서가 같다.
                    self._arm_twist_ratio_widgets.setdefault(comp_tw.side, {})
                    _upperarm_bones_ui = []
                    _forearm_bones_ui = []
                    # 하드코딩된 "upperarm"/"forearm" 문자열 대신, 실제
                    # 씬의 Arm limb 컴포넌트(arm_limb) 관절 이름을 기준
                    # 으로 판정한다 — ctrl_builder.py의 _arm_twist_bones
                    # 분류(root_base/mid_base)와 완전히 동일한 원칙.
                    # Mixamo처럼 관절 이름이 "lowerArm"인 경우, 하드
                    # 코딩된 "forearm"과 안 맞아서 UI에 안 뜨던 문제를
                    # 해결(실제로 겪은 문제). arm_limb가
                    # 비었거나 관절이 2개 미만이면 기존 문자열로 폴백.
                    _arm_root_base_ui = "upperarm"
                    _arm_mid_base_ui = "forearm"
                    if (arm_limb and len(arm_limb[0].joints) >= 2
                            and self._builder is not None):
                        _arm_root_base_ui = self._builder._strip_side_suffix(
                            arm_limb[0].joints[0].split("|")[-1]
                        ).lower().rstrip("_") or _arm_root_base_ui
                        _arm_mid_base_ui = self._builder._strip_side_suffix(
                            arm_limb[0].joints[1].split("|")[-1]
                        ).lower().rstrip("_") or _arm_mid_base_ui
                    for jnt in comp_tw.joints:
                        _abshort = jnt.split("|")[-1]
                        _ablow = _abshort.lower()
                        if _arm_root_base_ui in _ablow:
                            _upperarm_bones_ui.append(_abshort)
                        elif _arm_mid_base_ui in _ablow:
                            _forearm_bones_ui.append(_abshort)
                    _all_abones_ui = _upperarm_bones_ui + _forearm_bones_ui
                    _am_ui = len(_all_abones_ui)
                    # 아래팔 롤 비율 줄 — 위팔 트위스트와 아래팔
                    # 트위스트 사이에 한 줄. 기본 0(지금과 같음), 값을 올리면 손목
                    # 비틀림의 그만큼을 아래팔도 받고 아래팔 트위스트는 그만큼 덜 받아
                    # 최종은 같다. 같은 딕셔너리에 아래팔 뼈 이름으로 넣어 빌더가
                    # 그대로 받는다. 아래팔에 웨이트가 없으면 비활성.
                    def _add_forearm_roll_row():
                        if arm_limb and len(arm_limb[0].joints) >= 2:
                            _fa_short = arm_limb[0].joints[1].split("|")[-1]
                            _fa_row = QtWidgets.QWidget()
                            _fa_row_l = QtWidgets.QHBoxLayout(_fa_row)
                            _fa_row_l.setContentsMargins(0, 0, 0, 0)
                            _fa_row_l.setSpacing(8)
                            _fa_lbl = QtWidgets.QLabel(f"{_fa_short} (Roll)")
                            _fa_lbl.setStyleSheet("color:#999;font-size:11px;")
                            _lbl_w(_fa_lbl, 120)
                            _fa_lbl.setToolTip(tr("아래팔이 손목 비틀림을 받는 비율. 0이면 트위스트만"
                                               " 비틀림. 아래팔에 넓게 웨이트를 칠한 경우에만 조절"))
                            _fa_row_l.addWidget(_fa_lbl)
                            _fa_spin = QtWidgets.QDoubleSpinBox()
                            _fa_spin.setRange(0.0, 1.0)
                            _fa_spin.setSingleStep(0.01)
                            _fa_spin.setDecimals(4)
                            _fa_spin.setValue(
                                1.0 if _forearm_bones_ui and all(
                                    not joint_has_skin_weights(b) for b in _forearm_bones_ui)
                                else 0.0)
                            _fa_spin.setFixedHeight(24)
                            _fa_spin.setFixedWidth(80)
                            _fa_row_l.addWidget(_fa_spin)
                            _fa_row_l.addStretch()
                            # 아래팔에 실제 스킨 웨이트가 없으면 비활성(빌드도 건너뜀)
                            if not joint_has_skin_weights(arm_limb[0].joints[1]):
                                _fa_spin.setEnabled(False)
                                _fa_lbl.setStyleSheet("color:#555;font-size:11px;")
                                _fa_tip = (tr("{p0}에 스킨 웨이트가 없어 비활성입니다. 웨이트를 칠한 뒤 다시 분석해 주십시오", p0=_fa_short))
                                _fa_lbl.setToolTip(_fa_tip)
                                _fa_spin.setToolTip(_fa_tip)
                            tsec.add_widget(_fa_row)
                            self._arm_twist_ratio_widgets[comp_tw.side][_fa_short] = _fa_spin
                            if not hasattr(self, "_arm_forearm_roll_spins"):
                                self._arm_forearm_roll_spins = {}
                            self._arm_forearm_roll_spins[comp_tw.side] = _fa_spin
                            _l_fa = self._arm_forearm_roll_spins.get("L")
                            if comp_tw.side == "R" and _l_fa is not None:
                                self._offset_mirror_pairs.append((tsec, _fa_spin, _l_fa))
                                self._register_value_mirror(_fa_row_l, [_fa_spin], [_l_fa])
                    # 오른쪽 트위스트 줄의 짝은 순서로 찾는다 — 아래팔 롤 줄은 빼고 센다
                    _l_fa_spin_skip = getattr(self, "_arm_forearm_roll_spins", {}).get("L")
                    _l_aratio_spins_ordered = (
                        [sp for sp in self._arm_twist_ratio_widgets.get("L", {}).values()
                         if sp is not _l_fa_spin_skip]
                        if comp_tw.side == "R" else None
                    )
                    _fa_row_added = False
                    for _an_ui, _abshort in enumerate(_all_abones_ui, start=1):
                        if (not _fa_row_added and _forearm_bones_ui
                                and _abshort == _forearm_bones_ui[0]):
                            _add_forearm_roll_row()
                            _fa_row_added = True
                        _adefault = round(_an_ui / _am_ui, 4) if _am_ui > 0 else 0.5
                        # n/m 분배 계산 자체는 그대로 남겨두되(다른
                        # 곳에서 쓸 수도 있어 함수는 유지), 실제로
                        # 스핀박스에 적용하는 기본값은 upperArm=0,
                        # forearm(lowerArm)=1로 고정한다 — 쿼터니언
                        # 기반 오일러 플립 문제 때문에.
                        _adefault = 0.0 if _abshort in _upperarm_bones_ui else 1.0
                        _aratio_row = QtWidgets.QWidget()
                        _aratio_row_l = QtWidgets.QHBoxLayout(_aratio_row)
                        _aratio_row_l.setContentsMargins(0, 0, 0, 0)
                        _aratio_row_l.setSpacing(8)
                        _aratio_lbl = QtWidgets.QLabel(_abshort)
                        _aratio_lbl.setStyleSheet("color:#999;font-size:11px;")
                        _lbl_w(_aratio_lbl, 120)
                        _aratio_row_l.addWidget(_aratio_lbl)
                        _aratio_spin = QtWidgets.QDoubleSpinBox()
                        _aratio_spin.setRange(0.0, 1.0)
                        _aratio_spin.setSingleStep(0.01)
                        _aratio_spin.setDecimals(4)
                        _aratio_spin.setValue(_adefault)
                        _aratio_spin.setFixedHeight(24)
                        _aratio_spin.setFixedWidth(80)
                        _aratio_row_l.addWidget(_aratio_spin)
                        _aratio_row_l.addStretch()
                        self._mark_ghost_twist_row(_abshort, _aratio_lbl, _aratio_spin)
                        tsec.add_widget(_aratio_row)
                        self._arm_twist_ratio_widgets[comp_tw.side][_abshort] = _aratio_spin
                        if (_l_aratio_spins_ordered is not None
                                and (_an_ui - 1) < len(_l_aratio_spins_ordered)):
                            _l_aratio_spin = _l_aratio_spins_ordered[_an_ui - 1]
                            self._offset_mirror_pairs.append(
                                (tsec, _aratio_spin, _l_aratio_spin))
                            self._register_value_mirror(
                                _aratio_row_l, [_aratio_spin], [_l_aratio_spin])
                    if not _fa_row_added:
                        _add_forearm_roll_row()
                    _tw_key_a = f"twist_{comp_tw.side}_{comp_tw.name}"
                    _tw_items_a = [
                        (jnt.split("|")[-1],
                         f"{_tw_key_a}_{jnt.split('|')[-1]}")
                        for jnt in comp_tw.joints
                    ]
                    ss_tw = MultiShapeSelector(
                        "FK", "rectangle",
                        shapes=_get_preset_shapes("twist_fk"),
                        items=_tw_items_a,
                    )
                    tsec.add_widget(self._label(tr("컨트롤 셰이프")))
                    tsec.add_widget(ss_tw)
                    for _pk, _psel in ss_tw.get_per_selectors().items():
                        self._shape_selectors[_pk] = _psel
                    tcol = ColorSelector(default="#00ff00")
                    tsec.add_widget(self._label(tr("색깔 선택")))
                    tsec.add_widget(tcol)
                    tcol.set_on_change(tsec.set_dot_color)
                    tsec.set_dot_color(tcol.get_color())
                    key = f"twist_{comp_tw.side}_{comp_tw.name}"
                    self._shape_selectors[key] = ss_tw  # ctrl_builder가 key로 조회
                    self._mirror_register(
                        comp_tw.side, ss_tw, f"twist_L_{comp_tw.name}")
                    self._color_selectors[key] = tcol
                    self._sections[key] = tsec
                    tsec.finalize()
                    group.add_child(tsec)

                if finger_side:
                    _fn_order = ["index", "middle", "ring", "pinky", "thumb"]
                    fnames = sorted(set(c.name.replace("finger_", "") for c in finger_side),
                                    key=lambda n: _fn_order.index(n) if n in _fn_order else 99)
                    # Cup 뼈 — 손가락 컴포넌트의 sub_joints
                    _n_cup = sum(len(getattr(c, "sub_joints", None) or []) for c in finger_side)
                    fsec = ToggleSection(
                        f"Finger  ({', '.join(fnames)})"
                        + (" · Cup Bone" if _n_cup else ""), "#ee8855")
                    # Cup 단서 없이 4마디 이상인 손가락 — 추측하지 않고 안내만
                    _warn4 = [c.name.replace("finger_", "") for c in finger_side
                              if len(c.joints) >= 4 and not getattr(c, "sub_joints", None)]
                    if _warn4:
                        _w4 = QtWidgets.QLabel(
                            tr("마디가 4개 이상: {p0} — Cup 뼈라면 이름에 metacarpal·cup을 넣어 주십시오", p0=', '.join(_warn4)))
                        _w4.setWordWrap(True)
                        _w4.setStyleSheet("color:#e0a040;font-size:11px;")
                        fsec.add_widget(_w4)
                    # Finger 섹션 하나가 손가락 여러 개(comp 여러 개)를
                    # 묶어서 보여주므로, 체크박스 하나로 그 전부의
                    # enabled를 같이 반영한다.
                    fsec.chk.setChecked(all(c.enabled for c in finger_side))
                    fsec.chk.stateChanged.connect(
                        lambda s, comps=finger_side: [
                            setattr(c, "enabled", bool(s)) for c in comps
                        ]
                    )
                    if side == "R":
                        _l_fsec = self._sections.get("finger_L")
                        if _l_fsec is not None:
                            self._offset_mirror_pairs.append(
                                (fsec, fsec._offset_spin, _l_fsec._offset_spin))
                            fsec.set_offset_mirrored(self._mirror_lr_enabled)
                            self._register_enabled_mirror(fsec, _l_fsec)
                    # 죽은 토글 제거 (FK 컨트롤, Curl, Spread)
                    key = f"finger_{side}"
                    # per-joint: 손가락 종류 순 (index→middle→ring→pinky→thumb)
                    #   × 각 조인트 단위로 개별 셰이프 지정
                    _FINGER_ORDER = [
                        "finger_index", "finger_middle",
                        "finger_ring",  "finger_pinky", "finger_thumb",
                    ]
                    _finger_sorted = sorted(
                        finger_side,
                        key=lambda c: (_FINGER_ORDER.index(c.name)
                                       if c.name in _FINGER_ORDER else 999)
                    )
                    # 손가락 체인(index/middle/ring/pinky/thumb)별로 그룹을
                    # 나눠서, 각 체인마다 자체 '선택 목록 일괄 불러오기'
                    # 버튼 + 구분선을 갖도록 한다 (한 줄로 다 붙어있으면
                    # 어디까지가 한 손가락인지 가독성이 떨어지는 문제 개선).
                    _finger_groups = []
                    for _fc in _finger_sorted:
                        _g_items = [
                            (_fjnt.split("|")[-1],
                             f"finger_{side}_{_fjnt.split('|')[-1]}")
                            for _fjnt in _fc.joints
                        ]
                        _finger_groups.append((_fc.name, _g_items))
                    ss_finger = MultiShapeSelector(
                        "FK", "circle",
                        shapes=_get_preset_shapes("finger_fk"),
                        groups=_finger_groups,
                    )
                    # ── Finger Anim CTRL 생성·위치(Offset 개수 바로 아래) ──
                    _fa_key = f"finger_anim_{side}"
                    for _a in ("_finger_anim_state", "_finger_anim_checkboxes",
                               "_finger_anim_place_combos"):
                        if not hasattr(self, _a):
                            setattr(self, _a, {})
                    _fa_on = QtWidgets.QCheckBox()
                    _fa_on.setChecked(self._finger_anim_state.get(side, True))
                    _fa_on_row = self._option_row(tr("Finger Anim CTRL 생성"), _fa_on)
                    fsec.add_widget(_fa_on_row)
                    self._finger_anim_checkboxes[side] = _fa_on
                    _fa_pl = QtWidgets.QComboBox()
                    _fa_pl.addItem(tr("중지 끝"), userData="hand")
                    _fa_pl.addItem(tr("hand_Set_CTRL 위"), userData="set")
                    _fa_pl_row = self._option_row(tr("Finger Anim CTRL 위치"), _fa_pl)
                    fsec.add_widget(_fa_pl_row)
                    self._finger_anim_place_combos[side] = _fa_pl
                    # Finger IK 생성(기본 끔)
                    for _a in ("_finger_ik_state", "_finger_ik_checkboxes"):
                        if not hasattr(self, _a):
                            setattr(self, _a, {})
                    _fi_on = QtWidgets.QCheckBox()
                    _fi_on.setChecked(self._finger_ik_state.get(side, False))
                    _fi_on_row = self._option_row(tr("Finger IK 생성"), _fi_on)
                    fsec.add_widget(_fi_on_row)
                    self._finger_ik_checkboxes[side] = _fi_on
                    if side == "R":
                        _l_fi = self._finger_ik_checkboxes.get("L")
                        if _l_fi is not None:
                            _l_fi.toggled.connect(
                                lambda on, _r=_fi_on: _r.setChecked(on)
                                if self._mirror_lr_enabled else None)
                            if self._mirror_lr_enabled:
                                _fi_on.setChecked(_l_fi.isChecked())
                            self._register_value_mirror(_fi_on_row.layout(), [_fi_on], [_l_fi])
                    # 미러(L→R): R의 생성·위치는 L을 따라감(바뀔 때마다 바로) + 표시
                    if side == "R":
                        _l_on = self._finger_anim_checkboxes.get("L")
                        _l_pl = self._finger_anim_place_combos.get("L")
                        if _l_on is not None and _l_pl is not None:
                            _l_on.toggled.connect(
                                lambda on, _r=_fa_on: _r.setChecked(on)
                                if self._mirror_lr_enabled else None)
                            _l_pl.currentIndexChanged.connect(
                                lambda i, _r=_fa_pl: _r.setCurrentIndex(i)
                                if self._mirror_lr_enabled else None)
                            if self._mirror_lr_enabled:
                                _fa_on.setChecked(_l_on.isChecked())
                                _fa_pl.setCurrentIndex(_l_pl.currentIndex())
                            self._register_value_mirror(_fa_on_row.layout(), [_fa_on], [_l_on])
                            self._register_value_mirror(_fa_pl_row.layout(), [_fa_pl], [_l_pl])

                    fsec.add_widget(self._label(tr("Finger 컨트롤 셰이프")))
                    fsec.add_widget(ss_finger)
                    for _pk, _psel in ss_finger.get_per_selectors().items():
                        self._shape_selectors[_pk] = _psel
                    self._shape_selectors[key] = ss_finger
                    self._mirror_register(side, ss_finger, "finger_L")
                    fcol = ColorSelector(default=(
                        "#0000ff" if side == "L" else "#ff1a05"),
                                   palette="blue" if side == "L" else "red")
                    fsec.add_widget(self._label(tr("Finger 색깔 선택")))
                    fsec.add_widget(fcol)
                    fcol.set_on_change(fsec.set_dot_color)
                    fsec.set_dot_color(fcol.get_color())
                    self._color_selectors[key] = fcol
                    # ── Cup Bone CTRL 셰이프·색(Cup Bone이 있을 때만) ──
                    if _n_cup:
                        _cup_ss = ShapeSelector(tr("셰이프"), "square",
                                                shapes=_get_preset_shapes("finger_cup"))
                        fsec.add_widget(self._label(tr("Cup Bone CTRL 셰이프")))
                        fsec.add_widget(_cup_ss)
                        _cup_cs = ColorSelector(default=(
                            "#0000ff" if side == "L" else "#ff1a05"),
                                                palette="blue" if side == "L" else "red")
                        fsec.add_widget(self._label(tr("Cup Bone CTRL 색깔")))
                        fsec.add_widget(_cup_cs)
                        self._shape_selectors[f"finger_cup_{side}"] = _cup_ss
                        self._color_selectors[f"finger_cup_{side}"] = _cup_cs
                        self._mirror_register(side, _cup_ss, "finger_cup_L")
                    # ── Finger Anim CTRL 셰이프·색(생성 끄면 숨김) ──
                    _fa_ss = ShapeSelector(tr("셰이프"), "finger_anim",
                                           shapes=_get_preset_shapes("finger_anim"))
                    _fa_ss_lbl = self._label(tr("Finger Anim CTRL 셰이프"))
                    fsec.add_widget(_fa_ss_lbl)
                    fsec.add_widget(_fa_ss)
                    _fa_cs = ColorSelector(default=(
                        "#0000ff" if side == "L" else "#ff1a05"),
                                           palette="blue" if side == "L" else "red")
                    _fa_cs_lbl = self._label(tr("Finger Anim CTRL 색깔"))
                    fsec.add_widget(_fa_cs_lbl)
                    fsec.add_widget(_fa_cs)
                    # 정렬(사용자 지정 셰이프일 때) — World / 손 기준
                    if not hasattr(self, "_finger_anim_align_combos"):
                        self._finger_anim_align_combos = {}
                    _fa_al = QtWidgets.QComboBox()
                    _fa_al.addItem("World", userData="world")
                    _fa_al.addItem(tr("손 기준"), userData="hand")
                    _fa_al.setToolTip(tr("사용자 지정 셰이프일 때만 적용됩니다. World: 그린 모양 그대로 월드에 놓입니다. "
                                      "손 기준: T-pose에서는 World와 같고, A-pose에서는 손이 기운 만큼 함께 기울어집니다"))
                    _fa_al_row = self._option_row(tr("Finger Anim CTRL 정렬"), _fa_al)
                    fsec.add_widget(_fa_al_row)
                    self._finger_anim_align_combos[side] = _fa_al
                    if side == "R":
                        _l_al = self._finger_anim_align_combos.get("L")
                        if _l_al is not None:
                            _l_al.currentIndexChanged.connect(
                                lambda i, _r=_fa_al: _r.setCurrentIndex(i)
                                if self._mirror_lr_enabled else None)
                            if self._mirror_lr_enabled:
                                _fa_al.setCurrentIndex(_l_al.currentIndex())
                            self._register_value_mirror(_fa_al_row.layout(), [_fa_al], [_l_al])
                    self._shape_selectors[_fa_key] = _fa_ss
                    self._color_selectors[_fa_key] = _fa_cs
                    self._mirror_register(side, _fa_ss, "finger_anim_L")

                    def _fa_align_vis(_m=None, _on=_fa_on, _ss=_fa_ss, _row=_fa_al_row):
                        # 정렬은 생성 켬 + 사용자 지정 탭일 때만
                        _row.setVisible(_on.isChecked() and _ss.get_state().get("mode") == "custom")

                    def _fa_apply(on, _s=side,
                                  _w=(_fa_pl_row, _fa_ss_lbl, _fa_ss, _fa_cs_lbl, _fa_cs)):
                        self._finger_anim_state[_s] = bool(on)
                        for _x in _w:
                            _x.setVisible(bool(on))
                        _fa_align_vis()
                    _fa_on.toggled.connect(_fa_apply)
                    _fa_ss.add_mode_listener(_fa_align_vis)
                    _fa_apply(_fa_on.isChecked())
                    # ── Finger IK·PV 셰이프·색(IK 끄면 숨김) ──
                    _fi_w = []
                    for _k2, _lbl2, _dflt, _pk in (
                            ("finger_ik", "Finger IK CTRL", "cube", "finger_ik"),
                            ("finger_pv", "Finger PV CTRL", "diamond", "finger_pv")):
                        _ss2 = ShapeSelector(tr("셰이프"), _dflt, shapes=_get_preset_shapes(_pk))
                        _l1 = self._label(tr("{p0} 셰이프", p0=_lbl2))
                        fsec.add_widget(_l1)
                        fsec.add_widget(_ss2)
                        _cs2 = ColorSelector(default=(
                            "#0000ff" if side == "L" else "#ff1a05"),
                                             palette="blue" if side == "L" else "red")
                        _l2 = self._label(tr("{p0} 색깔", p0=_lbl2))
                        fsec.add_widget(_l2)
                        fsec.add_widget(_cs2)
                        self._shape_selectors[f"{_k2}_{side}"] = _ss2
                        self._color_selectors[f"{_k2}_{side}"] = _cs2
                        self._mirror_register(side, _ss2, f"{_k2}_L")
                        _fi_w += [_l1, _ss2, _l2, _cs2]

                    def _fi_apply(on, _s=side, _w=tuple(_fi_w)):
                        self._finger_ik_state[_s] = bool(on)
                        for _x in _w:
                            _x.setVisible(bool(on))
                    _fi_on.toggled.connect(_fi_apply)
                    _fi_apply(_fi_on.isChecked())
                    self._sections[key] = fsec
                    fsec.finalize()
                    group.add_child(fsec)

                v.addWidget(group)

            # ── {side}_leg 그룹 ──
            leg_limb = [c for c in groups.get("limb", [])
                        if c.side == side and c.name == "leg"]
            toe_side = [c for c in groups.get("toe", [])
                        if c.side == side]
            twist_leg_side = [c for c in groups.get("twist", [])
                              if c.side == side and "leg" in c.name]

            if leg_limb or toe_side or twist_leg_side:
                has_limb = True
                group = SectionGroup(f"{side}_leg", side_color)
                self._section_groups.append(group)
                self._group_sections[f"{side}_leg"] = group
                if side == "R":
                    _l_leg_group = self._group_sections.get("L_leg")
                    if _l_leg_group is not None:
                        self._register_enabled_mirror(group, _l_leg_group)

                if leg_limb:
                    jnt_count = len(leg_limb[0].joints)
                    lsec = ToggleSection(tr("Leg  ({p0}개 조인트)", p0=jnt_count), side_color)
                    _leg_comp = leg_limb[0]
                    lsec.chk.setChecked(_leg_comp.enabled)
                    lsec.chk.stateChanged.connect(
                        lambda s, c=_leg_comp: setattr(c, "enabled", bool(s))
                    )
                    if side == "R":
                        _l_lsec = self._sections.get("leg_L")
                        if _l_lsec is not None:
                            self._offset_mirror_pairs.append(
                                (lsec, lsec._offset_spin, _l_lsec._offset_spin))
                            lsec.set_offset_mirrored(self._mirror_lr_enabled)
                            self._register_enabled_mirror(lsec, _l_lsec)
                    # 전환 어트리뷰트 타입(Float/Integer) — Auto_Rotate/
                    # Stretch/Lock_knee 같은 전환용 어트리뷰트를 double
                    # (부드러운 블렌드)로 만들지 long(딱 전환)로 만들지.
                    # Offset 개수 바로 아래·같은 스타일(add_widget)로 배치.
                    cmb_leg_ik_transition = QtWidgets.QComboBox()
                    cmb_leg_ik_transition.addItems(["Float", "Integer"])
                    _leg_trans_row = MirrorableOptionRow(
                        tr("전환 어트리뷰트 타입"), cmb_leg_ik_transition)
                    _leg_trans_row.set_tooltip(
                        tr("Auto_Rotate/Stretch/Lock_knee 같은 전환용 어트리뷰트를\n"
                        "부드럽게(Float) 만들지, 딱 끊기게(Integer) 만들지 선택합니다.")
                    )
                    lsec.add_widget(_leg_trans_row)
                    self._ik_transition_type_combos[f"leg_{side}"] = cmb_leg_ik_transition
                    if side == "R":
                        _l_trans_combo = self._ik_transition_type_combos.get("leg_L")
                        if _l_trans_combo is not None:
                            self._orient_mirror_pairs.append(
                                (_leg_trans_row, cmb_leg_ik_transition, _l_trans_combo))
                            _leg_trans_row.set_mirrored(self._mirror_lr_enabled)

                    # IK Length Offset 최솟값/최댓값 — 활성화 여부
                    # 자체는 Plugin Setting의 전역 토글
                    # (self.chk_leg_length_offset_enabled)로 관리하고,
                    # 여기(Leg 탭)엔 그 토글이 켜졌을 때만 보이는
                    # min/max 필드만 둔다. 초기 visible 상태는 지금
                    # 시점의 전역 토글 값을 그대로 따른다.

                    # IK Softness 최댓값 — 토글 없이 항상 노출(Offset
                    # 개수와 같은 스타일). foot_l_IK_CTRL.IK_Softness
                    # 어트리뷰트 자체는 항상 생성되니, min=0 고정에
                    # max만 여기서 조정한다. Length Offset/LockKnee PV
                    # Scale보다 위에 배치.
                    _iksoft_row = QtWidgets.QWidget()
                    _iksoft_row_l = QtWidgets.QHBoxLayout(_iksoft_row)
                    _iksoft_row_l.setContentsMargins(0, 0, 0, 0)
                    _iksoft_row_l.setSpacing(8)
                    _iksoft_lbl = QtWidgets.QLabel("IK Softness")
                    _iksoft_lbl.setStyleSheet("color:#999;font-size:11px;")
                    _lbl_w(_iksoft_lbl, 120)
                    _iksoft_row_l.addWidget(_iksoft_lbl)
                    _iksoft_max_lbl = QtWidgets.QLabel(tr("최댓값"))
                    _iksoft_max_lbl.setStyleSheet("color:#999;font-size:11px;")
                    _iksoft_row_l.addWidget(_iksoft_max_lbl)
                    _iksoft_spin = QtWidgets.QDoubleSpinBox()
                    _iksoft_spin.setRange(0.1, 100.0)
                    _iksoft_spin.setDecimals(1)
                    _iksoft_spin.setValue(20.0)
                    _iksoft_spin.setFixedHeight(24)
                    _iksoft_spin.setFixedWidth(80)
                    _iksoft_row_l.addWidget(_iksoft_spin)
                    _iksoft_row_l.addStretch()
                    lsec.add_widget(_iksoft_row)
                    self._leg_ik_softness_max_widgets[side] = _iksoft_spin
                    if side == "R":
                        _l_iksoft_spin = self._leg_ik_softness_max_widgets.get("L")
                        if _l_iksoft_spin is not None:
                            self._offset_mirror_pairs.append(
                                (lsec, _iksoft_spin, _l_iksoft_spin))
                            self._register_value_mirror(
                                _iksoft_row_l, [_iksoft_spin], [_l_iksoft_spin],
                                extra_hide_widgets=[_iksoft_max_lbl])

                    def _make_minmax_row(label_text, default_min, default_max):
                        row_w = QtWidgets.QWidget()
                        row_l = QtWidgets.QHBoxLayout(row_w)
                        row_l.setContentsMargins(0, 0, 0, 0)
                        row_l.setSpacing(8)
                        lbl = QtWidgets.QLabel(label_text)
                        lbl.setStyleSheet("color:#999;font-size:11px;")
                        _lbl_w(lbl, 120)
                        row_l.addWidget(lbl)
                        min_lbl = QtWidgets.QLabel(tr("최솟값"))
                        min_lbl.setStyleSheet("color:#999;font-size:11px;")
                        row_l.addWidget(min_lbl)
                        spin_min = QtWidgets.QDoubleSpinBox()
                        spin_min.setRange(0.0, 10.0)
                        spin_min.setDecimals(2)
                        spin_min.setValue(default_min)
                        spin_min.setFixedHeight(24)
                        spin_min.setFixedWidth(80)
                        row_l.addWidget(spin_min)
                        max_lbl = QtWidgets.QLabel(tr("최댓값"))
                        max_lbl.setStyleSheet("color:#999;font-size:11px;")
                        row_l.addWidget(max_lbl)
                        spin_max = QtWidgets.QDoubleSpinBox()
                        spin_max.setRange(0.0, 10.0)
                        spin_max.setDecimals(2)
                        spin_max.setValue(default_max)
                        spin_max.setFixedHeight(24)
                        spin_max.setFixedWidth(80)
                        row_l.addWidget(spin_max)
                        row_l.addStretch()
                        return row_w, row_l, spin_min, spin_max, min_lbl, max_lbl

                    (_lo_upper_row, _lo_upper_row_l, _lo_upper_min, _lo_upper_max,
                     _lo_upper_min_lbl, _lo_upper_max_lbl) = _make_minmax_row(
                        "Length offset Upper", 0.1, 2.0)
                    (_lo_lower_row, _lo_lower_row_l, _lo_lower_min, _lo_lower_max,
                     _lo_lower_min_lbl, _lo_lower_max_lbl) = _make_minmax_row(
                        "Length offset Lower", 0.1, 2.0)
                    lsec.add_widget(_lo_upper_row)
                    lsec.add_widget(_lo_lower_row)

                    _global_lo_enabled = getattr(
                        self, "chk_leg_length_offset_enabled", None)
                    _lo_initial_visible = (
                        _global_lo_enabled.isChecked()
                        if _global_lo_enabled is not None else False
                    )
                    _lo_upper_row.setVisible(_lo_initial_visible)
                    _lo_lower_row.setVisible(_lo_initial_visible)
                    self._leg_length_offset_rows.extend(
                        [_lo_upper_row, _lo_lower_row])

                    self._leg_length_offset_widgets[side] = {
                        "upper_min": _lo_upper_min, "upper_max": _lo_upper_max,
                        "lower_min": _lo_lower_min, "lower_max": _lo_lower_max,
                    }
                    if side == "R":
                        _l_lo_widgets = self._leg_length_offset_widgets.get("L")
                        if _l_lo_widgets is not None:
                            for _key, _r_spin in (
                                ("upper_min", _lo_upper_min), ("upper_max", _lo_upper_max),
                                ("lower_min", _lo_lower_min), ("lower_max", _lo_lower_max),
                            ):
                                _l_spin = _l_lo_widgets.get(_key)
                                if _l_spin is not None:
                                    self._offset_mirror_pairs.append(
                                        (lsec, _r_spin, _l_spin))
                            self._register_value_mirror(
                                _lo_upper_row_l,
                                [_lo_upper_min, _lo_upper_max],
                                [_l_lo_widgets.get("upper_min"),
                                 _l_lo_widgets.get("upper_max")],
                                extra_hide_widgets=[_lo_upper_min_lbl, _lo_upper_max_lbl])
                            self._register_value_mirror(
                                _lo_lower_row_l,
                                [_lo_lower_min, _lo_lower_max],
                                [_l_lo_widgets.get("lower_min"),
                                 _l_lo_widgets.get("lower_max")],
                                extra_hide_widgets=[_lo_lower_min_lbl, _lo_lower_max_lbl])

                    # IK Volume Offset — Length_offset_lower 바로
                    # 아래(Limb Squash용, 제공된 순서
                    # 그대로). Length Offset과 완전히 동일한 구조
                    # (같은 _make_minmax_row 헬퍼 재사용) — min/max
                    # 기본값도 Length Offset과 동일(0.1~2.0).
                    (_vo_upper_row, _vo_upper_row_l, _vo_upper_min, _vo_upper_max,
                     _vo_upper_min_lbl, _vo_upper_max_lbl) = _make_minmax_row(
                        "Volume Offset Upper", 0.1, 2.0)
                    (_vo_lower_row, _vo_lower_row_l, _vo_lower_min, _vo_lower_max,
                     _vo_lower_min_lbl, _vo_lower_max_lbl) = _make_minmax_row(
                        "Volume Offset Lower", 0.1, 2.0)
                    lsec.add_widget(_vo_upper_row)
                    lsec.add_widget(_vo_lower_row)

                    _global_vo_enabled = getattr(
                        self, "chk_leg_volume_offset_enabled", None)
                    _vo_initial_visible = (
                        _global_vo_enabled.isChecked()
                        if _global_vo_enabled is not None else False
                    )
                    _vo_upper_row.setVisible(_vo_initial_visible)
                    _vo_lower_row.setVisible(_vo_initial_visible)
                    self._leg_volume_offset_rows.extend(
                        [_vo_upper_row, _vo_lower_row])

                    self._leg_volume_offset_widgets[side] = {
                        "upper_min": _vo_upper_min, "upper_max": _vo_upper_max,
                        "lower_min": _vo_lower_min, "lower_max": _vo_lower_max,
                    }
                    if side == "R":
                        _l_vo_widgets = self._leg_volume_offset_widgets.get("L")
                        if _l_vo_widgets is not None:
                            for _key, _r_spin in (
                                ("upper_min", _vo_upper_min), ("upper_max", _vo_upper_max),
                                ("lower_min", _vo_lower_min), ("lower_max", _vo_lower_max),
                            ):
                                _l_spin = _l_vo_widgets.get(_key)
                                if _l_spin is not None:
                                    self._offset_mirror_pairs.append(
                                        (lsec, _r_spin, _l_spin))
                            self._register_value_mirror(
                                _vo_upper_row_l,
                                [_vo_upper_min, _vo_upper_max],
                                [_l_vo_widgets.get("upper_min"),
                                 _l_vo_widgets.get("upper_max")],
                                extra_hide_widgets=[_vo_upper_min_lbl, _vo_upper_max_lbl])
                            self._register_value_mirror(
                                _vo_lower_row_l,
                                [_vo_lower_min, _vo_lower_max],
                                [_l_vo_widgets.get("lower_min"),
                                 _l_vo_widgets.get("lower_max")],
                                extra_hide_widgets=[_vo_lower_min_lbl, _vo_lower_max_lbl])

                    # LockKnee PV Scale 배율 — Length Offset 바로
                    # 아래. 활성화 토글은 Plugin Setting 전역
                    # (chk_leg_lockknee_scaleblend_enabled)이고, 여기
                    # (Leg 탭)엔 그 토글이 켜졌을 때만 보이는 배율
                    # 입력 필드만 둔다. 스타일은 Offset 개수와 동일.
                    _lkb_row = QtWidgets.QWidget()
                    _lkb_row_l = QtWidgets.QHBoxLayout(_lkb_row)
                    _lkb_row_l.setContentsMargins(0, 0, 0, 0)
                    _lkb_row_l.setSpacing(8)
                    _lkb_lbl = QtWidgets.QLabel("LockKnee PV Scale")
                    _lkb_lbl.setStyleSheet("color:#999;font-size:11px;")
                    _lbl_w(_lkb_lbl, 120)
                    _lkb_row_l.addWidget(_lkb_lbl)
                    _lkb_factor_lbl = QtWidgets.QLabel(tr("배율"))
                    _lkb_factor_lbl.setStyleSheet("color:#999;font-size:11px;")
                    _lkb_row_l.addWidget(_lkb_factor_lbl)
                    _lkb_factor_spin = QtWidgets.QDoubleSpinBox()
                    _lkb_factor_spin.setRange(0.1, 10.0)
                    _lkb_factor_spin.setDecimals(2)
                    _lkb_factor_spin.setValue(2.0)
                    _lkb_factor_spin.setFixedHeight(24)
                    _lkb_factor_spin.setFixedWidth(80)
                    _lkb_row_l.addWidget(_lkb_factor_spin)
                    _lkb_row_l.addStretch()
                    lsec.add_widget(_lkb_row)

                    _global_lkb_enabled = getattr(
                        self, "chk_leg_lockknee_scaleblend_enabled", None)
                    _lkb_initial_visible = (
                        _global_lkb_enabled.isChecked()
                        if _global_lkb_enabled is not None else False
                    )
                    _lkb_row.setVisible(_lkb_initial_visible)
                    self._leg_lockknee_scaleblend_rows.append(_lkb_row)
                    self._leg_lockknee_scaleblend_widgets[side] = _lkb_factor_spin
                    if side == "R":
                        _l_lkb_spin = self._leg_lockknee_scaleblend_widgets.get("L")
                        if _l_lkb_spin is not None:
                            self._offset_mirror_pairs.append(
                                (lsec, _lkb_factor_spin, _l_lkb_spin))
                            self._register_value_mirror(
                                _lkb_row_l, [_lkb_factor_spin], [_l_lkb_spin],
                                extra_hide_widgets=[_lkb_factor_lbl])

                    # ── FK 컨트롤 셰이프 + 색깔 (FK 먼저) ───────────────
                    _leg_fk_items = [
                        (jnt.split("|")[-1],
                         f"leg_fk_{side}_{jnt.split('|')[-1]}")
                        for jnt in leg_limb[0].joints
                    ]
                    ss_fk = MultiShapeSelector(
                        "FK", "circle",
                        shapes=_get_preset_shapes("leg_fk"),
                        items=_leg_fk_items,
                    )
                    lsec.add_widget(self._label(tr("FK 컨트롤 셰이프")))
                    lsec.add_widget(ss_fk)
                    for _pk, _psel in ss_fk.get_per_selectors().items():
                        self._shape_selectors[_pk] = _psel
                    cs_fk = ColorSelector(default=(
                        "#0000ff" if side == "L" else "#ff1a05"),
                                   palette="blue" if side == "L" else "red")
                    lsec.add_widget(self._label(tr("FK 색깔 선택")))
                    lsec.add_widget(cs_fk)
                    # ── IK 컨트롤 셰이프 + 색깔 ──────────────────────────
                    # IK 컨트롤이 이제 Foot(끝점)뿐 아니라 Thigh(Lock_knee
                    # 대비 두 번째 IK 컨트롤)까지 2개라서, MultiShapeSelector
                    # 로 각각 개별 지정 가능하게 한다. foot 위치는
                    # ctrl_builder.py의 ik_jnt 결정 로직(joints[2], 없으면
                    # joints[-1])과 정확히 동일하게 맞춘다.
                    _leg_joints_ui = leg_limb[0].joints
                    _leg_ik_foot_jnt = (
                        _leg_joints_ui[2] if len(_leg_joints_ui) > 2
                        else _leg_joints_ui[-1]
                    ).split("|")[-1]
                    _leg_ik_thigh_jnt = _leg_joints_ui[0].split("|")[-1]
                    # 표시 순서를 thigh → calf → foot(해부학적 상단→
                    # 하단 순)으로 맞춘다 — Arm의 upperArm→foreArm→
                    # hand 순서와 일관되게(실제로 지적된
                    # 문제 — 예전엔 foot이 맨 앞에 와서 순서가
                    # 뒤죽박죽이었음).
                    _leg_ik_items = [
                        (_leg_ik_thigh_jnt, f"leg_ik_{side}_{_leg_ik_thigh_jnt}"),
                    ]
                    if len(_leg_joints_ui) > 1:
                        _leg_ik_calf_jnt = _leg_joints_ui[1].split("|")[-1]
                        _leg_ik_items.append(
                            (_leg_ik_calf_jnt, f"leg_ik_{side}_{_leg_ik_calf_jnt}"))
                    _leg_ik_items.append(
                        (_leg_ik_foot_jnt, f"leg_ik_{side}_{_leg_ik_foot_jnt}"))
                    ss_ik = MultiShapeSelector(
                        "IK", "cube", shapes=_get_preset_shapes("leg_ik"),
                        items=_leg_ik_items,
                    )
                    lsec.add_widget(self._label(tr("IK 컨트롤 셰이프")))
                    lsec.add_widget(ss_ik)

                    # Thigh/Calf IK CTRL 생성 여부에 따라, 해당 개별
                    # 지정 행을 실시간으로 노출/숨김 — Arm의 upperArm/
                    # lowerArm과 동일한 원리.
                    _limb_ik_cbs = getattr(self, "_limb_ik_ctrl_checkboxes", {})
                    _thigh_cb = _limb_ik_cbs.get("thigh")
                    _calf_cb = _limb_ik_cbs.get("calf")
                    _thigh_key = _leg_ik_items[0][1]
                    if _thigh_cb is not None:
                        ss_ik.set_row_visible(_thigh_key, _thigh_cb.isChecked())
                        _thigh_cb.stateChanged.connect(
                            lambda s, _k=_thigh_key, _ss=ss_ik: _ss.set_row_visible(_k, bool(s)))
                    if len(_leg_joints_ui) > 1 and _calf_cb is not None:
                        _calf_key = _leg_ik_items[1][1]
                        ss_ik.set_row_visible(_calf_key, _calf_cb.isChecked())
                        _calf_cb.stateChanged.connect(
                            lambda s, _k=_calf_key, _ss=ss_ik: _ss.set_row_visible(_k, bool(s)))

                    cs_ik = ColorSelector(default=(
                        "#0000ff" if side == "L" else "#ff1a05"),
                                   palette="blue" if side == "L" else "red")
                    lsec.add_widget(self._label(tr("IK 색깔 선택")))
                    lsec.add_widget(cs_ik)
                    cs_fk.set_on_change(lsec.set_dot_color)
                    cs_ik.set_on_change(lsec.set_dot_color)
                    lsec.set_dot_color(cs_fk.get_color())
                    # ── Foot Set 컨트롤 셰이프 + 색깔 ────────────────────
                    ss_set = ShapeSelector("Set", "cross", shapes=_get_preset_shapes("foot_set"))
                    lsec.add_widget(self._label(tr("Foot Set 컨트롤 셰이프")))
                    lsec.add_widget(ss_set)
                    cs_set = ColorSelector(default=(
                        "#0000ff" if side == "L" else "#ff1a05"),
                                   palette="blue" if side == "L" else "red")
                    lsec.add_widget(self._label(tr("Foot Set 색깔 선택")))
                    lsec.add_widget(cs_set)
                    cs_set.set_on_change(lsec.set_dot_color)

                    ss_pv = ShapeSelector("PV", "octahedron", shapes=_get_preset_shapes("leg_pv"))
                    lsec.add_widget(self._label(tr("PV 컨트롤 셰이프")))
                    lsec.add_widget(ss_pv)
                    _leg_pv_pal = "blue" if side == "L" else "red"
                    cs_pv = ColorSelector(default=(
                        "#0000ff" if side == "L" else "#ff1a05"),
                                   palette=_leg_pv_pal)
                    lsec.add_widget(self._label(tr("PV 색깔 선택")))
                    lsec.add_widget(cs_pv)
                    cs_pv.set_on_change(lsec.set_dot_color)
                    for _pk, _psel in ss_ik.get_per_selectors().items():
                        self._shape_selectors[_pk] = _psel
                    self._shape_selectors[f"leg_ik_{side}"] = ss_ik
                    self._shape_selectors[f"leg_fk_{side}"] = ss_fk
                    self._shape_selectors[f"leg_pv_{side}"] = ss_pv
                    self._shape_selectors[f"foot_set_{side}"] = ss_set
                    self._mirror_register(side, ss_ik, "leg_ik_L")
                    self._mirror_register(side, ss_fk, "leg_fk_L")
                    self._mirror_register(side, ss_pv, "leg_pv_L")
                    self._mirror_register(side, ss_set, "foot_set_L")
                    self._color_selectors[f"leg_ik_{side}"] = cs_ik
                    self._color_selectors[f"leg_fk_{side}"] = cs_fk
                    self._color_selectors[f"leg_pv_{side}"] = cs_pv
                    self._color_selectors[f"foot_set_{side}"] = cs_set
                    key = f"leg_{side}"
                    self._sections[key] = lsec
                    lsec.finalize()
                    group.add_child(lsec)

                for comp_tw in twist_leg_side:
                    tsec = ToggleSection(
                        tr("Twist  ({p0}개 조인트)", p0=len(comp_tw.joints)), "#66aacc")
                    self._mark_ghost_twist_section(tsec, comp_tw)
                    tsec.chk.setChecked(comp_tw.enabled)
                    tsec.chk.stateChanged.connect(
                        lambda s, c=comp_tw: setattr(c, "enabled", bool(s))
                    )
                    if comp_tw.side == "R":
                        _l_tsec2 = self._sections.get(f"twist_L_{comp_tw.name}")
                        if _l_tsec2 is not None:
                            self._offset_mirror_pairs.append(
                                (tsec, tsec._offset_spin, _l_tsec2._offset_spin))
                            tsec.set_offset_mirrored(self._mirror_lr_enabled)
                            self._register_enabled_mirror(tsec, _l_tsec2)
                    _tw_key_l = f"twist_{comp_tw.side}_{comp_tw.name}"
                    _tw_items_l = [
                        (jnt.split("|")[-1],
                         f"{_tw_key_l}_{jnt.split('|')[-1]}")
                        for jnt in comp_tw.joints
                    ]
                    ss_tw = MultiShapeSelector(
                        "FK", "rectangle",
                        shapes=_get_preset_shapes("twist_fk"),
                        items=_tw_items_l,
                    )
                    # AutoRot용 twist_ratio_{본} 인덱스 박스 — Offset
                    # 개수 아래, 컨트롤 셰이프 위. 실제 감지된 뼈
                    # 개수만큼 동적으로 생성되고, 기본값은 n번째 본/
                    # 전체 본 개수 m(thigh 먼저, calf 나중 순서로 합쳐
                    # 번호 매김) — 지오메트리 대신 가장 단순한 계산.
                    self._leg_twist_ratio_widgets.setdefault(comp_tw.side, {})
                    _thigh_bones_ui = []
                    _calf_bones_ui = []
                    # 하드코딩된 "thigh"/"calf" 문자열 대신, 실제 씬의
                    # Leg limb 컴포넌트(leg_limb) 관절 이름을 기준으로
                    # 판정한다 — Arm의 arm_limb 기준 판정과 완전히
                    # 동일한 원칙.
                    _leg_root_base_ui = "thigh"
                    _leg_mid_base_ui = "calf"
                    if (leg_limb and len(leg_limb[0].joints) >= 2
                            and self._builder is not None):
                        _leg_root_base_ui = self._builder._strip_side_suffix(
                            leg_limb[0].joints[0].split("|")[-1]
                        ).lower().rstrip("_") or _leg_root_base_ui
                        _leg_mid_base_ui = self._builder._strip_side_suffix(
                            leg_limb[0].joints[1].split("|")[-1]
                        ).lower().rstrip("_") or _leg_mid_base_ui
                    for jnt in comp_tw.joints:
                        _bshort = jnt.split("|")[-1]
                        _blow = _bshort.lower()
                        if _leg_root_base_ui in _blow:
                            _thigh_bones_ui.append(_bshort)
                        elif _leg_mid_base_ui in _blow:
                            _calf_bones_ui.append(_bshort)
                    _all_bones_ui = _thigh_bones_ui + _calf_bones_ui
                    _m_ui = len(_all_bones_ui)
                    # Mirror는 뼈 이름 자체가 L/R마다 다르므로(_l_/_r_
                    # 포함), 이름이 아니라 감지 순서(리스트 위치)로
                    # L↔R을 짝짓는다 — 좌우 대칭 스켈레톤이면 순서가
                    # 같다(Arm의 twist_ratio와 동일한 원칙).
                    # 종아리 롤 비율 줄 — 허벅지 트위스트와 종아리
                    # 트위스트 사이에 한 줄(팔의 Roll 줄과 같은 방식). 발 롤(FK)의
                    # 그만큼을 종아리도 받고 종아리 트위스트는 그만큼 덜 받아 최종은
                    # 같다. 종아리에 웨이트가 없으면 비활성, 종아리 트위스트가 전부
                    # 유령이면 기본 1.
                    def _add_calf_roll_row():
                        if leg_limb and len(leg_limb[0].joints) >= 2:
                            _cf_short = leg_limb[0].joints[1].split("|")[-1]
                            _cf_row = QtWidgets.QWidget()
                            _cf_row_l = QtWidgets.QHBoxLayout(_cf_row)
                            _cf_row_l.setContentsMargins(0, 0, 0, 0)
                            _cf_row_l.setSpacing(8)
                            _cf_lbl = QtWidgets.QLabel(f"{_cf_short} (Roll)")
                            _cf_lbl.setStyleSheet("color:#999;font-size:11px;")
                            _lbl_w(_cf_lbl, 120)
                            _cf_lbl.setToolTip(tr("종아리가 발 비틀림(FK)을 받는 비율. 0이면 트위스트만"
                                               " 비틀림. 종아리에 넓게 웨이트를 칠한 경우에만 조절"))
                            _cf_row_l.addWidget(_cf_lbl)
                            _cf_spin = QtWidgets.QDoubleSpinBox()
                            _cf_spin.setRange(0.0, 1.0)
                            _cf_spin.setSingleStep(0.01)
                            _cf_spin.setDecimals(4)
                            _cf_spin.setValue(
                                1.0 if _calf_bones_ui and all(
                                    not joint_has_skin_weights(b) for b in _calf_bones_ui)
                                else 0.0)
                            _cf_spin.setFixedHeight(24)
                            _cf_spin.setFixedWidth(80)
                            _cf_row_l.addWidget(_cf_spin)
                            _cf_row_l.addStretch()
                            if not joint_has_skin_weights(leg_limb[0].joints[1]):
                                _cf_spin.setEnabled(False)
                                _cf_lbl.setStyleSheet("color:#555;font-size:11px;")
                                _cf_tip = (tr("{p0}에 스킨 웨이트가 없어 비활성입니다. 웨이트를 칠한 뒤 다시 분석해 주십시오", p0=_cf_short))
                                _cf_lbl.setToolTip(_cf_tip)
                                _cf_spin.setToolTip(_cf_tip)
                            tsec.add_widget(_cf_row)
                            self._leg_twist_ratio_widgets[comp_tw.side][_cf_short] = _cf_spin
                            if not hasattr(self, "_leg_calf_roll_spins"):
                                self._leg_calf_roll_spins = {}
                            self._leg_calf_roll_spins[comp_tw.side] = _cf_spin
                            _l_cf = self._leg_calf_roll_spins.get("L")
                            if comp_tw.side == "R" and _l_cf is not None:
                                self._offset_mirror_pairs.append((tsec, _cf_spin, _l_cf))
                                self._register_value_mirror(_cf_row_l, [_cf_spin], [_l_cf])
                    # 오른쪽 줄의 짝은 순서로 찾는다 — 종아리 롤 줄은 빼고 센다
                    _l_cf_skip = getattr(self, "_leg_calf_roll_spins", {}).get("L")
                    _l_ratio_spins_ordered = (
                        [sp for sp in self._leg_twist_ratio_widgets.get("L", {}).values()
                         if sp is not _l_cf_skip]
                        if comp_tw.side == "R" else None
                    )
                    _cf_row_added = False
                    for _n_ui, _bshort in enumerate(_all_bones_ui, start=1):
                        if (not _cf_row_added and _calf_bones_ui
                                and _bshort == _calf_bones_ui[0]):
                            _add_calf_roll_row()
                            _cf_row_added = True
                        _default = round(_n_ui / _m_ui, 4) if _m_ui > 0 else 0.5
                        # n/m 분배 계산 자체는 그대로 남겨두되(다른
                        # 곳에서 쓸 수도 있어 함수는 유지), 실제로
                        # 스핀박스에 적용하는 기본값은 thigh=0,
                        # calf=1로 고정한다 — Arm(upperArm=0/forearm=1)
                        # 과 동일한 원칙, 쿼터니언 기반 오일러 플립
                        # 문제 때문에.
                        _default = 0.0 if _bshort in _thigh_bones_ui else 1.0
                        _ratio_row = QtWidgets.QWidget()
                        _ratio_row_l = QtWidgets.QHBoxLayout(_ratio_row)
                        _ratio_row_l.setContentsMargins(0, 0, 0, 0)
                        _ratio_row_l.setSpacing(8)
                        _ratio_lbl = QtWidgets.QLabel(_bshort)
                        _ratio_lbl.setStyleSheet("color:#999;font-size:11px;")
                        _lbl_w(_ratio_lbl, 120)
                        _ratio_row_l.addWidget(_ratio_lbl)
                        _ratio_spin = QtWidgets.QDoubleSpinBox()
                        _ratio_spin.setRange(0.0, 1.0)
                        _ratio_spin.setSingleStep(0.01)
                        _ratio_spin.setDecimals(4)
                        _ratio_spin.setValue(_default)
                        _ratio_spin.setFixedHeight(24)
                        _ratio_spin.setFixedWidth(80)
                        _ratio_row_l.addWidget(_ratio_spin)
                        _ratio_row_l.addStretch()
                        self._mark_ghost_twist_row(_bshort, _ratio_lbl, _ratio_spin)
                        tsec.add_widget(_ratio_row)
                        self._leg_twist_ratio_widgets[comp_tw.side][_bshort] = _ratio_spin
                        if (_l_ratio_spins_ordered is not None
                                and (_n_ui - 1) < len(_l_ratio_spins_ordered)):
                            _l_ratio_spin = _l_ratio_spins_ordered[_n_ui - 1]
                            self._offset_mirror_pairs.append(
                                (tsec, _ratio_spin, _l_ratio_spin))
                            self._register_value_mirror(
                                _ratio_row_l, [_ratio_spin], [_l_ratio_spin])
                    if not _cf_row_added:
                        _add_calf_roll_row()
                    tsec.add_widget(self._label(tr("컨트롤 셰이프")))
                    tsec.add_widget(ss_tw)
                    for _pk, _psel in ss_tw.get_per_selectors().items():
                        self._shape_selectors[_pk] = _psel
                    tcol = ColorSelector(default="#00ff00")
                    tsec.add_widget(self._label(tr("색깔 선택")))
                    tsec.add_widget(tcol)
                    tcol.set_on_change(tsec.set_dot_color)
                    tsec.set_dot_color(tcol.get_color())
                    key = f"twist_{comp_tw.side}_{comp_tw.name}"
                    self._shape_selectors[key] = ss_tw
                    self._mirror_register(
                        comp_tw.side, ss_tw, f"twist_L_{comp_tw.name}")
                    self._color_selectors[key] = tcol
                    self._sections[key] = tsec
                    tsec.finalize()
                    group.add_child(tsec)

                if toe_side:
                    tnames = sorted(set(
                        c.name.replace("toe_","") for c in toe_side))
                    tosec = ToggleSection(
                        f"Toe  ({', '.join(tnames)})", "#cc9944")
                    # Toe 섹션 하나가 발가락 여러 개(comp 여러 개)를
                    # 묶어서 보여주므로, 체크박스 하나로 그 전부의
                    # enabled를 같이 반영한다.
                    tosec.chk.setChecked(all(c.enabled for c in toe_side))
                    tosec.chk.stateChanged.connect(
                        lambda s, comps=toe_side: [
                            setattr(c, "enabled", bool(s)) for c in comps
                        ]
                    )
                    if side == "R":
                        _l_tosec = self._sections.get("toe_L")
                        if _l_tosec is not None:
                            self._offset_mirror_pairs.append(
                                (tosec, tosec._offset_spin, _l_tosec._offset_spin))
                            tosec.set_offset_mirrored(self._mirror_lr_enabled)
                            self._register_enabled_mirror(tosec, _l_tosec)
                    # FK 컨트롤, Curl 어트리뷰트 토글 제거
                    key = f"toe_{side}"
                    # per-comp: 발가락 종류별(index/middle/...) 개별 셰이프
                    _TOE_ORDER = [
                        "toe_index", "toe_middle",
                        "toe_ring",  "toe_pinky", "toe_thumb",
                    ]
                    _toe_items = [
                        (c.name, f"toe_{side}_{c.name}")
                        for c in sorted(
                            toe_side,
                            key=lambda x: (_TOE_ORDER.index(x.name)
                                           if x.name in _TOE_ORDER else 999)
                        )
                    ]
                    ss_toe = MultiShapeSelector(
                        "FK", "circle",
                        shapes=_get_preset_shapes("toe_fk"),
                        items=_toe_items,
                    )
                    tosec.add_widget(self._label(tr("컨트롤 셰이프")))
                    tosec.add_widget(ss_toe)
                    for _pk, _psel in ss_toe.get_per_selectors().items():
                        self._shape_selectors[_pk] = _psel
                    tcol2 = ColorSelector(default=(
                        "#0000ff" if side == "L" else "#ff1a05"),
                                   palette="blue" if side == "L" else "red")
                    tosec.add_widget(self._label(tr("색깔 선택")))
                    tosec.add_widget(tcol2)
                    tcol2.set_on_change(tosec.set_dot_color)
                    tosec.set_dot_color(tcol2.get_color())
                    self._shape_selectors[f"toe_{side}"] = ss_toe  # ctrl_builder가 toe_{side}로 조회
                    self._mirror_register(side, ss_toe, "toe_L")
                    self._color_selectors[key] = tcol2
                    self._sections[key] = tosec
                    tosec.finalize()
                    group.add_child(tosec)

                v.addWidget(group)

        if has_limb:
            v.addWidget(self._sep())

        # ── Addbone 그룹 (extra) — 이름 패턴이 겹치면(예: Bone_Hair021_R/
        #    Bone_Hair050_R) 중첩 SectionGroup으로 묶어서 표시,
        #    아니면(단독) 기존처럼 바로 표시 ──
        if "extra" in groups:
            _addbone_group = SectionGroup(
                tr("Addbone  ({p0}개)", p0=len(groups['extra'])), "#999966")
            _addbone_group.toggleable = True
            self._section_groups.append(_addbone_group)
            # ── 그룹 묶기 — 그룹 이름의 첫 단어가 같은 그룹이
            #    2개 이상이면 그 단어마다 체크박스. 켜면 하나로 묶어 다시 그린다.
            #    아래 그룹핑(_addbone_group_base_name)보다 먼저 정해야 한다.
            if getattr(self, "_addbone_merge_prefixes", None) is None:
                self._addbone_merge_prefixes = set()
            _merge_cands = addbone_merge_candidates([c.name for c in groups["extra"]])
            # 기본은 켬 — 새로 분석한 에셋(애드본 구성이 바뀜)이면
            # 묶을 수 있는 그룹을 전부 켠다. 같은 에셋에서 직접 끈 건 다시 그려도 유지.
            _merge_names = frozenset(c.name for c in groups["extra"])
            if getattr(self, "_addbone_merge_seen_for", None) != _merge_names:
                self._addbone_merge_seen_for = _merge_names
                self._addbone_merge_prefixes = set(_merge_cands)
            self._addbone_merge_active = set(self._addbone_merge_prefixes) & set(_merge_cands)
            if _merge_cands:
                # 시안 A — 하위 카드와 같은 들여쓰기·카드
                # 배경의 한 행, 체크박스 대신 토글 칩(빌드 여부 체크박스와
                # 모양을 달리해 "묶을지"라는 다른 기능으로 읽히게).
                _merge_w = QtWidgets.QFrame()
                _merge_w.setObjectName("addboneMergeRow")
                _merge_w.setStyleSheet(
                    "QFrame#addboneMergeRow{background:#262626;border:none;"
                    "border-radius:3px;}")
                _merge_h = QtWidgets.QHBoxLayout(_merge_w)
                _merge_h.setContentsMargins(8, 4, 8, 4)
                _merge_h.setSpacing(6)
                _merge_lbl = QtWidgets.QLabel(tr("그룹 묶기"))
                _merge_lbl.setStyleSheet("color:#999;font-size:11px;background:transparent;")
                _lbl_w(_merge_lbl, 60)
                # 칩과 같은 높이 안에서 세로 가운데 — 한 줄이면 칩과 가운데가 맞고,
                # 여러 줄이면 첫 줄 칩과 나란히 남는다
                _merge_lbl.setFixedHeight(20)
                _merge_lbl.setAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter)
                _merge_h.addWidget(_merge_lbl, 0, QtCore.Qt.AlignTop)
                # 칩 영역 — 넘치면 다음 줄로(FlowLayout), 라벨 아래로는 안 들어감
                _chip_box = QtWidgets.QWidget()
                _chip_box.setStyleSheet("background:transparent;")
                _chip_flow = FlowLayout(_chip_box, h_spacing=6, v_spacing=4)
                _chip_sp = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred,
                                                 QtWidgets.QSizePolicy.Preferred)
                _chip_sp.setHeightForWidth(True)
                _chip_box.setSizePolicy(_chip_sp)
                _merge_h.addWidget(_chip_box, 1)
                for _pf, _subs in _merge_cands.items():
                    _merge_cb = QtWidgets.QPushButton(_pf)
                    _merge_cb.setCheckable(True)
                    _merge_cb.setCursor(QtCore.Qt.PointingHandCursor)
                    _merge_cb.setFixedHeight(20)
                    _merge_cb.setStyleSheet(
                        "QPushButton{background:#2a2a2a;border:1px solid #444;color:#888;"
                        "border-radius:3px;padding:0 8px;font-size:11px;}"
                        "QPushButton:hover{border-color:#666;color:#bbb;}"
                        "QPushButton:checked{background:#2c3f33;border-color:#55cc77;"
                        "color:#9fdcb4;}"
                        "QPushButton:checked:hover{border-color:#77dd99;}")
                    _merge_cb.setToolTip(tr("하나로 묶을 그룹: ") + " · ".join(_subs))
                    _merge_cb.setChecked(_pf in self._addbone_merge_active)
                    _merge_cb.toggled.connect(partial(self._on_addbone_merge_toggled, _pf))
                    _chip_flow.addWidget(_merge_cb)
                _addbone_group.add_child(_merge_w)

            # 독립 그룹 칩(기본 끔). 같은 이름의 체인이 하나뿐인
            # 단독 체인(유효 뼈 2개 이상)을 공용 Addbone_Set 대신 자기 그룹으로.
            if not hasattr(self, "_addbone_independent"):
                self._addbone_independent = set()
            _by_tmp = {}
            for _c in groups["extra"]:
                _by_tmp.setdefault(addbone_group_key(_c.name, self._addbone_merge_active),
                                   []).append(_c)
            _indep_cands = sorted(gk for gk, cs in _by_tmp.items()
                                  if len(cs) == 1 and len(addbone_effective_joints(cs[0].joints)) >= 2)
            if _indep_cands:
                _ind_w = QtWidgets.QFrame()
                _ind_w.setObjectName("addboneMergeRow")
                _ind_w.setStyleSheet(
                    "QFrame#addboneMergeRow{background:#262626;border:none;border-radius:3px;}")
                _ind_h = QtWidgets.QHBoxLayout(_ind_w)
                _ind_h.setContentsMargins(8, 4, 8, 4)
                _ind_h.setSpacing(6)
                _ind_lbl = QtWidgets.QLabel(tr("독립 그룹"))
                _ind_lbl.setStyleSheet("color:#999;font-size:11px;background:transparent;")
                _lbl_w(_ind_lbl, 60)
                _ind_lbl.setFixedHeight(20)
                _ind_lbl.setAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter)
                _ind_h.addWidget(_ind_lbl, 0, QtCore.Qt.AlignTop)
                _ind_box = QtWidgets.QWidget()
                _ind_box.setStyleSheet("background:transparent;")
                _ind_flow = FlowLayout(_ind_box, h_spacing=6, v_spacing=4)
                _ind_sp = QtWidgets.QSizePolicy(QtWidgets.QSizePolicy.Preferred,
                                                QtWidgets.QSizePolicy.Preferred)
                _ind_sp.setHeightForWidth(True)
                _ind_box.setSizePolicy(_ind_sp)
                _ind_h.addWidget(_ind_box, 1)
                for _gk in _indep_cands:
                    _ib = QtWidgets.QPushButton(_gk)
                    _ib.setCheckable(True)
                    _ib.setCursor(QtCore.Qt.PointingHandCursor)
                    _ib.setFixedHeight(20)
                    _ib.setStyleSheet(
                        "QPushButton{background:#2a2a2a;border:1px solid #444;color:#888;"
                        "border-radius:3px;padding:0 8px;font-size:11px;}"
                        "QPushButton:hover{border-color:#666;color:#bbb;}"
                        "QPushButton:checked{background:#2c3f33;border-color:#55cc77;"
                        "color:#9fdcb4;}"
                        "QPushButton:checked:hover{border-color:#77dd99;}")
                    _ib.setToolTip(tr("켜면 공용 Addbone_Set 대신 자기 그룹({p0}_Set_CTRL)으로", p0=_gk))
                    _ib.setChecked(_gk in self._addbone_independent)
                    _ib.toggled.connect(partial(self._on_addbone_independent_toggled, _gk))
                    _ind_flow.addWidget(_ib)
                _addbone_group.add_child(_ind_w)

            def _build_addbone_section(comp) -> "ToggleSection":
                disp = f"Addbone_{comp.name}"
                sec = ToggleSection(
                    tr("{p0}  ({p1}개 조인트)", p0=disp, p1=len(comp.joints)), "#999966")
                sec.toggleable = True
                # 체크박스 초기값을 comp.enabled와 동기화하고
                # 변경 시 comp.enabled에 반영 → 전체 리그 빌드 필터 작동
                sec.chk.setChecked(comp.enabled)
                sec.chk.stateChanged.connect(
                    lambda s, c=comp: setattr(c, "enabled", bool(s))
                )
                # 웨이트 없는 체인 — 미지원. 빌드에서도 빠진다
                if comp.joints and not addbone_has_effect(comp.joints):
                    sec.title_lbl.setStyleSheet(
                        "font-weight:bold;font-size:12px;background:transparent;color:#666;")
                    sec.dot.setStyleSheet("color:#555;font-size:10px;")
                    sec.chk.setEnabled(False)
                    _uw = QtWidgets.QLabel(tr("웨이트 없음 — 미지원"))
                    _uw.setStyleSheet("color:#e0a040;font-size:11px;background:transparent;")
                    _uw.setToolTip(tr("이 체인과 그 아래 뼈들에 스킨 웨이트가 없어 빌드하지 않습니다. "
                                   "웨이트를 칠한 뒤 다시 분석하면 지원됩니다"))
                    _hl = sec.header.layout()
                    _hl.insertWidget(max(0, _hl.indexOf(sec.arrow)), _uw)
                key = f"extra_{comp.name}_{comp.side}"

                # "IK 생성" 온오프 토글 — Offset 개수 바로 아래.
                # IK가 가능한 체인(2본 이상 + 마지막 뼈 아래에 다른
                # Addbone 컴포넌트로 이어지는 분기가 없음)에서만 노출.
                # 세부 그룹(번호뿐인 그룹의 위치 분류) — 바꾸면 카드를 다시 그린다
                if key in getattr(self, "_addbone_spatial_auto", {}):
                    _sp_combo = QtWidgets.QComboBox()
                    _auto_cls = self._addbone_spatial_auto[key]
                    _sp_combo.addItem(tr("자동 ({p0})", p0=_auto_cls), userData="auto")
                    _sp_gk = getattr(self, "_addbone_comp_group_key", {}).get(key)
                    for _cls in self._addbone_spatial_groups.get(_sp_gk, (None, []))[1]:
                        _sp_combo.addItem(_cls, userData=_cls)
                    _cur = self._addbone_subkey_override.get(key, "auto")
                    _sp_combo.setCurrentIndex(max(0, _sp_combo.findData(_cur)))
                    _sp_combo.setToolTip(tr("이 체인이 속할 세부 그룹. 자동은 머리 기준 위치로 정합니다"))
                    sec.add_option(tr("세부 그룹"), _sp_combo)
                    _sp_combo.currentIndexChanged.connect(
                        lambda _i, _k=key, _c=_sp_combo: self._on_addbone_subkey_override(
                            _k, _c.currentData()))

                # "IK 생성"·"IK 솔버"는 그룹 카드의 세부 키 줄에서 정한다. 멤버 위젯은 화면에 안 보이는 데이터용으로만 남겨, 빌더 전달·
                # IK 셰이프 블록 표시·저장이 기존 경로 그대로 동작하게 한다.
                _ik_cb = None
                if self._addbone_is_ik_capable(comp, groups["extra"]):
                    _ik_cb = QtWidgets.QCheckBox(sec)
                    _ik_cb.setChecked(False)
                    _ik_cb.hide()
                    self._addbone_ik_checkboxes[key] = _ik_cb
                    self._addbone_ik_row_layouts[key] = None

                    # IK 솔버 선택(Spline IK / SC 솔버) — 전역 설정이
                    # 아니라 Addbone마다 체인 성격에 맞게 개별적으로
                    # 고를 수 있어야 한다. "IK 생성"
                    # 체크박스 상태에 따라 실시간으로 노출/숨김.
                    _solver_row = QtWidgets.QWidget()
                    _solver_row_layout = QtWidgets.QHBoxLayout(_solver_row)
                    _solver_row_layout.setContentsMargins(0, 0, 0, 0)
                    _solver_row_layout.setSpacing(8)
                    _solver_lbl = QtWidgets.QLabel(tr("IK 솔버"))
                    _solver_lbl.setStyleSheet("color:#999;font-size:11px;")
                    _lbl_w(_solver_lbl, 120)
                    _solver_row_layout.addWidget(_solver_lbl)
                    _solver_combo = QtWidgets.QComboBox()
                    _solver_combo.addItem("Spline IK", userData="spline")
                    _solver_combo.addItem(tr("SC 솔버"), userData="sc")
                    _solver_row_layout.addWidget(_solver_combo)
                    _solver_row_layout.addStretch()
                    _solver_row.setParent(sec)
                    _solver_row.hide()
                    self._addbone_ik_solver_combos[key] = _solver_combo
                    self._addbone_ik_solver_row_layouts[key] = None

                if len(comp.joints) > 1:
                    # 본 체인 — 조인트별 개별 지정 + 일괄 불러오기 지원
                    _extra_items = [
                        (jnt.split("|")[-1], f"{key}_{jnt.split('|')[-1]}")
                        for jnt in comp.joints
                    ]
                    ss = MultiShapeSelector(
                        tr("셰이프"), "circle",
                        shapes=_get_preset_shapes(key),
                        items=_extra_items,
                    )
                    sec.add_widget(self._label(tr("FK 컨트롤 셰이프")))
                    sec.add_widget(ss)
                    for _pk, _psel in ss.get_per_selectors().items():
                        self._shape_selectors[_pk] = _psel
                else:
                    ss = ShapeSelector(tr("셰이프"), "circle", shapes=_get_preset_shapes(key))
                    sec.add_widget(self._label(tr("FK 컨트롤 셰이프")))
                    sec.add_widget(ss)
                cs = ColorSelector(default="#00ff00")
                sec.add_widget(self._label(tr("FK 색깔 선택")))
                sec.add_widget(cs)
                cs.set_on_change(sec.set_dot_color)
                sec.set_dot_color(cs.get_color())
                self._shape_selectors[key] = ss
                self._color_selectors[key] = cs

                # IK 컨트롤 셰이프 — "IK 생성" 체크박스가 있는 경우에만
                # (2본 이상 + 분기 없는 체인) 별도 블록으로 추가한다.
                # 프리셋 목록은 FK와 완전히 동일한 것을 그대로 재사용
                # (_get_preset_shapes(key), FK와 같은 key) — 기본값만
                # "square"로 다르게 잡는다. 체인 끝(end) 딱 하나에만
                # 적용되는 단일 컨트롤러라 MultiShapeSelector가 아니라
                # 일반 ShapeSelector로 충분하다. "IK 생성" 체크박스
                # 상태에 따라 실시간으로 노출/숨김한다.
                if _ik_cb is not None:
                    _ik_key = f"{key}_ik"
                    _ik_block = QtWidgets.QWidget()
                    _ik_block_v = QtWidgets.QVBoxLayout(_ik_block)
                    _ik_block_v.setContentsMargins(0, 0, 0, 0)
                    _ik_block_v.setSpacing(5)

                    ss_ik = ShapeSelector(
                        tr("IK 셰이프"), "square", shapes=_get_preset_shapes(key))
                    _ik_block_v.addWidget(self._label(tr("IK 컨트롤 셰이프")))
                    _ik_block_v.addWidget(ss_ik)
                    cs_ik = ColorSelector(default="#00ff00")
                    _ik_block_v.addWidget(self._label(tr("IK 색깔 선택")))
                    _ik_block_v.addWidget(cs_ik)

                    sec.add_widget(_ik_block)

                    self._shape_selectors[_ik_key] = ss_ik
                    self._color_selectors[_ik_key] = cs_ik
                    self._addbone_ik_blocks[key] = _ik_block

                    def _update_ik_block_visible(_blk=_ik_block, _cb=_ik_cb):
                        # setVisible() 한 번으로도 부모(body_layout→
                        # 전체 스크롤 영역)가 매번 전체 재배치를
                        # 트리거해서 눈에 띄는 지연/잔상으로 느껴질
                        # 수 있다(실제로 겪은 문제) — 최상위
                        # 윈도우의 업데이트를 잠시 멈춰서, 리페인트를
                        # 한 번에 묶어 처리한다.
                        _top = _blk.window()
                        _top.setUpdatesEnabled(False)
                        try:
                            _blk.setVisible(_cb.isChecked())
                        finally:
                            _top.setUpdatesEnabled(True)
                    _update_ik_block_visible()
                    _ik_cb.stateChanged.connect(
                        lambda s: _update_ik_block_visible())

                self._sections[key] = sec
                sec.finalize()
                return sec

            def _make_option_row(label: str, widget: QtWidgets.QWidget) -> QtWidgets.QWidget:
                """ToggleSection.add_option과 완전히 동일한 여백
                규칙(spacing=8, 라벨 120px 고정폭)으로 "라벨+위젯"
                한 행을 만든다 — SectionGroup은 add_option이 없어서
                (add_child만 지원) 직접 재현해야 한다(개별 체인 컴포넌트의 "IK 생성" 행과 그룹/단독
                레벨 레이아웃을 통일)."""
                _row = QtWidgets.QWidget()
                _row_layout = QtWidgets.QHBoxLayout(_row)
                _row_layout.setContentsMargins(0, 0, 0, 0)
                _row_layout.setSpacing(8)
                _lbl = QtWidgets.QLabel(label)
                _lbl.setStyleSheet("color:#999;font-size:11px;")
                _lbl_w(_lbl, 120)
                _row_layout.addWidget(_lbl)
                _row_layout.addWidget(widget)
                _row_layout.addStretch()
                return _row

            # 이름 기반 그룹핑 — base_name이 같은 컴포넌트가 2개 이상
            # 있으면 중첩 SectionGroup으로 묶는다(예: "Bone_Hair").
            _addbone_by_group: dict = {}
            for comp in groups["extra"]:
                _gk = self._addbone_group_base_name(comp.name)
                _addbone_by_group.setdefault(_gk, []).append(comp)

            self._compute_addbone_subkeys(_addbone_by_group)
            for _gk, _comps in _addbone_by_group.items():
                if len(_comps) > 1 or _gk in self._addbone_independent:
                    _sub_group = SectionGroup(
                        tr("{p0}  ({p1}개)", p0=_gk, p1=len(_comps)), "#999966")
                    _sub_group.toggleable = True
                    # 묶인 그룹이면 무엇이 묶였는지 제목 옆에 흐리게(시안 A)
                    if _gk in getattr(self, "_addbone_merge_active", set()) \
                            and _gk in _merge_cands:
                        _parts = [b[len(_gk) + 1:] if b.startswith(_gk + "_") else b
                                  for b in _merge_cands[_gk]]
                        _sub_note = QtWidgets.QLabel(
                            " · ".join(_parts[:3]) + (" …" if len(_parts) > 3 else ""))
                        _sub_note.setStyleSheet(
                            "color:#777;font-size:11px;background:transparent;")
                        _sub_note.setToolTip(tr("묶인 그룹: ") + " · ".join(_merge_cands[_gk]))
                        _hl = _sub_group.header.layout()
                        _hl.insertWidget(_hl.indexOf(_sub_group.title_lbl) + 1, _sub_note)

                    # "IK 일괄 적용"/"IK 솔버" — 셰이프/색깔 선택기
                    # 보다 위에 배치한다. 켜면
                    # 그룹에 속한 IK 가능 멤버 전부에 IK가 일괄
                    # 적용되고, 채널박스 어트리뷰트도 멤버별(comp.name)
                    # 이 아니라 그룹 이름 하나로 통합된다.
                    # 뼈 1개짜리만 모인 그룹(CosmoBunny breast 등) — 체인이 없어 IK·FK 속성을
                    # 만들 수 없으니 Set_CTRL 관련 토글·셰이프를 숨기고 안내만.
                    # 빌더도 이런 그룹은 Set_CTRL을 만들지 않는다.
                    _no_chain = all(len(addbone_effective_joints(c.joints)) < 2 for c in _comps)
                    if _no_chain:
                        # 체인이 없으면 Set_CTRL 관련 줄을 안 보인다. 그중 웨이트가 아예 없는
                        # 그룹은 사유를 알려준다(뼈 1개 그룹과 구분)
                        if all(c.joints and not addbone_has_effect(c.joints)
                               for c in _comps):
                            _gn = QtWidgets.QLabel(tr("웨이트 없음 — 미지원(빌드하지 않습니다)"))
                            _gn.setStyleSheet("color:#e0a040;font-size:11px;")
                            _sub_group.add_child(_gn)
                    else:
                        # "Set_CTRL 생성" — 그룹 카드 맨 위. 끄면 셰이프·색이 흐려지고 IK가 잠긴다
                        self._build_addbone_set_row(_sub_group, _gk)

                        # 속성 세분화 + 세부 키 줄(IK 생성·솔버) — 그룹 IK 일괄 적용을 대신한다
                        _sk_widgets = self._build_addbone_subkey_rows(
                            _sub_group, _gk, _comps, groups["extra"], single=False)

                        # 그룹 대표 Set_CTRL용 셰이프/색깔 선택기 — 멤버
                        # 섹션들보다 위에 배치. IK 켜짐/꺼짐과 무관하게
                        # 항상 노출하고 항상 생성한다(사용자가 켜지
                        # 않은 그룹도 커스텀해서 쓸 수 있으므로).
                        _group_key = f"addbone_group_{_gk}"
                        # 커브 프리셋 포함 목록 + 그룹 이름에 키워드가 있으면 그 프리셋으로
                        # 바로 지정(skirt·dress·pants·hair)
                        _group_ss = ShapeSelector(
                            tr("셰이프"), _addbone_preset_for_group(
                                _gk, [c.name for c in _comps]
                                + [j.split("|")[-1] for c in _comps for j in c.joints]) or "circle",
                            shapes=_get_preset_shapes("addbone_set"),
                            rows=_ADDBONE_SET_ROWS)
                        _group_sl = self._set_label(tr("{p0}_Set_CTRL 셰이프", p0=_gk))
                        _sub_group.add_child(_group_sl)
                        _sub_group.add_child(_group_ss)
                        _group_cs = ColorSelector(default="#ffff00")
                        _group_cl = self._set_label(tr("{p0}_Set_CTRL 색깔", p0=_gk))
                        _sub_group.add_child(_group_cl)
                        _sub_group.add_child(_group_cs)
                        self._shape_selectors[_group_key] = _group_ss
                        self._color_selectors[_group_key] = _group_cs
                        self._addbone_group_set_widgets[_gk] = [
                            _group_ss, _group_cs, _group_sl, _group_cl] + _sk_widgets
                        # 멤버 IK 토글이 만들어진 뒤 초기 상태 반영
                        QtCore.QTimer.singleShot(
                            0, partial(self._apply_addbone_group_set_state, _gk))
                    _sub_group.add_child(self._sep())

                    for comp in _comps:
                        _member_key = f"extra_{comp.name}_{comp.side}"
                        # IK가 불가능한 멤버(1본/트리 분기점)는 그룹
                        # 오버라이드 매핑에서 아예 제외한다 — 여기
                        # 넣으면 빌드 시점에 IK가 안 켜지는 컴포넌트에
                        # 까지 강제로 IK가 켜져서 ikHandle 생성이
                        # 깨진다(실제로 겪은 오류 — "Parent
                        # of end effector must be a joint").
                        if self._addbone_is_ik_capable(comp, groups["extra"]):
                            self._addbone_comp_group_key[_member_key] = _gk
                        _sub_group.add_child(_build_addbone_section(comp))

                    # 그룹 토글 오버라이드 연결 — 멤버 섹션들이 전부
                    # 만들어진 뒤에야 개별 위젯이 존재하므로 여기서
                    # 연결한다.
                    self._apply_addbone_subkeys_of(_comps)

                    _addbone_group.add_child(_sub_group)
                # len(_comps) == 1(단독)인 경우는 여기서 바로 안
                # 넣고, 아래에서 Addbone_Set 그룹의 자식으로 옮겨
                # 넣는다 — Bone_Hair 등 이름 그룹과 동일하게,
                # Addbone_Set이 이 단독 멤버들의 부모 컴포넌트가
                # 되는 구조.

            # ctrl_builder.py의 동일 로직 — 그룹 멤버가 1개뿐인
            # (묶이지 않은) Addbone들을 모은다.
            _standalone_comps = [c for gk, cs in _addbone_by_group.items()
                                 for c in cs if len(cs) == 1
                                 and gk not in self._addbone_independent]

            # ── Addbone_Set — 그룹으로 안 묶이는 단독 Addbone들의
            #    부모 컴포넌트. Bone_Hair 등 이름 그룹과 완전히 같은
            #    SectionGroup 디자인 — 셰이프/색깔 선택기를 상단에
            #    두고, 그 아래에 단독 멤버들의 개별 섹션(IK 토글/
            #    셰이프 선택 포함)을 자식으로 품는다.
            #    ctrl_builder.py도 단독 멤버가 0개면 Addbone_Set_CTRL
            #    자체를 안 만드므로, UI도 일치시켜 0개면 섹션을 아예
            #    노출하지 않는다.
            if _standalone_comps:
                _addbone_set_group = SectionGroup(
                    tr("Addbone_Set  ({p0}개)", p0=len(_standalone_comps)), "#999966")
                _addbone_set_group.toggleable = True

                # "IK 일괄 적용"/"IK 솔버" — 셰이프/색깔 선택기보다
                # 위에 배치. 이름 그룹(Bone_Hair
                # 등)과 동일한 오버라이드 원칙을 그룹으로 안 묶이는
                # 단독 Addbone들에도 적용 — 고정 키 "Addbone_Set"으로
                # 오버라이드 상태를 관리한다.
                # "Set_CTRL 생성" — 이름 그룹과 같은 줄. 제목 줄 체크(체인 생성)와 따로,
                # 끄면 공용 Addbone_Set_CTRL만 빠지고 단독 체인은 FK로 그대로 만든다.
                self._build_addbone_set_row(_addbone_set_group, ADDBONE_SOLO_SET)
                _as_sk_widgets = self._build_addbone_subkey_rows(
                    _addbone_set_group, "Addbone_Set", _standalone_comps,
                    groups["extra"], single=True)

                _as_ss = ShapeSelector(
                    tr("셰이프"), "circle", shapes=_get_preset_shapes("addbone_set"),
                        rows=_ADDBONE_SET_ROWS)
                _as_sl = self._set_label(tr("Addbone_Set_CTRL 셰이프"))
                _addbone_set_group.add_child(_as_sl)
                _addbone_set_group.add_child(_as_ss)
                _as_cs = ColorSelector(default="#ffff00")
                _as_cl = self._set_label(tr("Addbone_Set_CTRL 색깔"))
                _addbone_set_group.add_child(_as_cl)
                _addbone_set_group.add_child(_as_cs)
                self._shape_selectors["addbone_set"] = _as_ss
                self._color_selectors["addbone_set"] = _as_cs
                self._addbone_group_set_widgets[ADDBONE_SOLO_SET] = [
                    _as_ss, _as_cs, _as_sl, _as_cl] + _as_sk_widgets
                # 멤버 IK 토글이 만들어진 뒤 초기 상태 반영
                QtCore.QTimer.singleShot(
                    0, partial(self._apply_addbone_group_set_state, ADDBONE_SOLO_SET))
                _addbone_set_group.add_child(self._sep())

                for comp in _standalone_comps:
                    _member_key = f"extra_{comp.name}_{comp.side}"
                    if self._addbone_is_ik_capable(comp, groups["extra"]):
                        self._addbone_comp_group_key[_member_key] = "Addbone_Set"
                    _addbone_set_group.add_child(_build_addbone_section(comp))

                self._apply_addbone_subkeys_of(_standalone_comps)

                _addbone_group.add_child(_addbone_set_group)

            v.addWidget(_addbone_group)

        # ── Prop(무기 자리 · 무기) — 애드본과 따로. 프랍마다 켜기·끄기, FK 셰이프(기본 cube)·
        #    색(기본 하늘색)·Offset 개수. 원래 부모를 따라가고 Follow 전환은 없다.
        if "prop" in groups:
            _prop_group = SectionGroup(
                tr("Prop  ({p0}개)", p0=len(groups["prop"])), "#33bbbb")
            _prop_group.toggleable = True
            self._section_groups.append(_prop_group)
            for comp in groups["prop"]:
                _prop_group.add_child(self._build_prop_section(comp))
            v.addWidget(_prop_group)

        # ── Master_Set — Addbone 유무와 무관하게 항상 노출한다.
        #    "master_set" 키는 spine_set의 프리셋 목록/기본값을
        #    복사한 독립 키라서, Master_Set_CTRL 셰이프를 바꿔도
        #    spine_Set_CTRL엔 영향이 없다. 색상은 "고정"이 아니라
        #    "기본값"이 노란색인 것 — 컬러 피커로 자유롭게 바꿀 수
        #    있다. 예전엔 이 섹션이 "extra" in groups 블록 안에
        #    있어서, Addbone이 하나도 없는 스켈레톤에서는 Master_Set
        #    섹션 자체가 아예 안 나오는 버그가 있었다(실제로 지적된 문제 — ctrl_builder.py 쪽도 동일 원칙으로
        #    이미 수정 완료).
        _master_set_sec = ToggleSection("Master_Set", "#999966")
        _master_ss = ShapeSelector(
            tr("셰이프"), "cross", shapes=_get_preset_shapes("master_set"))
        _master_set_sec.add_widget(self._label(tr("Master_Set_CTRL 셰이프")))
        _master_set_sec.add_widget(_master_ss)
        _master_cs = ColorSelector(default="#ffff00")
        _master_set_sec.add_widget(self._label(tr("Master_Set_CTRL 색깔")))
        _master_set_sec.add_widget(_master_cs)
        self._shape_selectors["master_set"] = _master_ss
        self._color_selectors["master_set"] = _master_cs
        _master_set_sec.finalize()
        v.addWidget(_master_set_sec)

        v.addStretch()
        # 기존에는 별도 QScrollArea(self._ctrl_scroll)에 inner를
        # 끼웠지만, 이제 바깥(Ctrl Builder 탭 전체)에 이미 스크롤이
        # 있으므로 이중 스크롤을 피하기 위해 inner를 컨테이너
        # 레이아웃에 직접 추가한다.
        while self._ctrl_inner_layout.count():
            item = self._ctrl_inner_layout.takeAt(0)
            w = item.widget()
            if w:
                w.setParent(None)
        self._ctrl_inner_layout.addWidget(inner)
        self._ctrl_placeholder.setVisible(False)
        self._ctrl_inner_container.setVisible(True)
        if hasattr(self, "_btn_build_main"):
            self._btn_build_main.setVisible(True)
            # Guide Build를 먼저 실행해야 CTRL Build가 가능하다 — 아직
            # 실행하지 않았다면 버튼을 비활성화하고 이유를 툴팁/안내
            # 라벨로 알려준다.
            self._btn_build_main.setEnabled(self._guide_built)
            if hasattr(self, "_guide_required_notice"):
                self._guide_required_notice.setVisible(not self._guide_built)
            if not self._guide_built:
                self._btn_build_main.setToolTip(
                    tr("Guide Build를 먼저 실행해야 합니다.")
                )
            else:
                self._btn_build_main.setToolTip("")
        if hasattr(self, "_btn_undo_build"):
            self._btn_undo_build.setVisible(True)
        if hasattr(self, "_undo_notice"):
            self._undo_notice.setVisible(True)

        # Guide Build도 CTRL Build와 동일하게, 컴포넌트 분석이 끝난
        # 시점에 placeholder를 숨기고 실제 locator 목록을 보여준다.
        if hasattr(self, "_guide_placeholder"):
            self._guide_placeholder.setVisible(False)
            self._guide_content.setVisible(True)

        # Spine Set locator는 Spine 본이 5개 미만이면 Spine Set
        # 컨트롤러 자체가 만들어지지 않으므로(IK 빌드 임계값과 동일
        # 조건), Guide 목록에서도 그 항목을 숨겨서 무의미한 locator
        # 생성을 막는다. 본 개수가 충분하면 다시 보이게 한다(분석을
        # 다시 실행해 본 구성이 바뀌는 경우 대비).
        if hasattr(self, "_guide_cards") and "guide_spine_set" in self._guide_cards:
            spine_comp = self._find_comp("spine")
            spine_count = len(spine_comp.joints) if spine_comp else 0
            self._guide_cards["guide_spine_set"].setVisible(spine_count >= 5)

        self._lock_body_section_toggles()

        # sections/shape_selectors 등 동적 위젯이 이 시점에 실제로
        # 다 그려졌으니, 설정 저장/불러오기 아이콘을 이제 둘 다
        # 활성화한다(QLabel 기반이라 setEnabled가 아니라 플래그+
        # 스타일+커서를 직접 갱신한다).
        if hasattr(self, "_btn_save_ctrl_settings"):
            self._ctrl_save_settings_enabled = True
            self._btn_save_ctrl_settings.setToolTip(tr("CTRL Build 설정 저장"))
            self._btn_save_ctrl_settings.setVisible(True)
            self._btn_save_ctrl_settings.setStyleSheet(
                "QLabel{font-size:14px;background:transparent;"
                "border-radius:3px;}"
                "QLabel:hover{background:#3a3a22;}"
            )
            self._btn_save_ctrl_settings.setCursor(
                QtCore.Qt.PointingHandCursor)
        if hasattr(self, "_btn_load_ctrl_settings"):
            self._ctrl_load_settings_enabled = True
            self._btn_load_ctrl_settings.setToolTip(tr("CTRL Build 설정 불러오기"))
            self._btn_load_ctrl_settings.setVisible(True)
            self._btn_load_ctrl_settings.setStyleSheet(
                "QLabel{font-size:14px;background:transparent;"
                "border-radius:3px;}"
                "QLabel:hover{background:#3a3a22;}"
            )
            self._btn_load_ctrl_settings.setCursor(
                QtCore.Qt.PointingHandCursor)

    def _lock_body_section_toggles(self):
        """CTRL Build 켜기·끄기는 Addbone만 — 그 밖의 섹션(Root·COG·Spine·Head·팔·다리·
        트위스트·손가락·Master_Set …)은 체크 칸을 숨기고 켬으로 고정한다. 켬으로 바꾸면
        각 섹션에 연결된 comp.enabled도 같이 켜진다."""
        for w in self.findChildren(SectionGroup) + self.findChildren(ToggleSection):
            if getattr(w, "toggleable", True):
                continue
            w.chk.setChecked(True)
            _p = w.chk.sizePolicy()
            _p.setRetainSizeWhenHidden(False)          # 미러링이 남긴 빈자리도 없앤다(L·R 들여쓰기 같게)
            w.chk.setSizePolicy(_p)
            w.chk.setVisible(False)

    def _build_prop_section(self, comp) -> "ToggleSection":
        """Prop 하나의 카드 — 켜기·끄기, FK 셰이프(뼈가 여럿이면 관절별), 색, Offset 개수."""
        key = f"prop_{comp.name}"
        sec = ToggleSection(
            tr("{p0}  ({p1}개 조인트)", p0=f"Prop_{comp.name}", p1=len(comp.joints)), "#33bbbb")
        sec.toggleable = True
        sec.chk.setChecked(comp.enabled)
        sec.chk.stateChanged.connect(lambda s, c=comp: setattr(c, "enabled", bool(s)))
        if len(comp.joints) > 1:
            items = [(j.split("|")[-1], f"{key}_{j.split('|')[-1]}") for j in comp.joints]
            ss = MultiShapeSelector(tr("셰이프"), "cube", shapes=_get_preset_shapes(key), items=items)
            for _pk, _psel in ss.get_per_selectors().items():
                self._shape_selectors[_pk] = _psel
        else:
            ss = ShapeSelector(tr("셰이프"), "cube", shapes=_get_preset_shapes(key))
        sec.add_widget(self._label(tr("FK 컨트롤 셰이프")))
        sec.add_widget(ss)
        cs = ColorSelector(default="#00ffff")
        sec.add_widget(self._label(tr("FK 색깔 선택")))
        sec.add_widget(cs)
        cs.set_on_change(sec.set_dot_color)
        sec.set_dot_color(cs.get_color())
        self._shape_selectors[key] = ss
        self._color_selectors[key] = cs
        self._sections[key] = sec
        sec.finalize()
        return sec

    def _group_detected(self) -> dict:
        """감지 결과를 comp_type 기준으로 그룹핑."""
        groups = {}
        for comp in self._detected:
            # 켜기·끄기는 Addbone(extra)만 — 몸통·팔다리는 리그의 뼈대라 항상 빌드
            # (예전 설정 파일에 꺼짐으로 남아 있어도)
            if not comp.enabled and comp.comp_type in ("extra", "prop"):
                continue
            groups.setdefault(comp.comp_type, []).append(comp)
        return groups

    # ── UI 헬퍼 ────────────────────────────────────

    @staticmethod
    def _label(text: str) -> QtWidgets.QLabel:
        lbl = QtWidgets.QLabel(text)
        lbl.setStyleSheet("color:#777;font-size:11px;margin-top:4px;")
        return lbl

    @staticmethod
    def _sep() -> QtWidgets.QFrame:
        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.HLine)
        sep.setStyleSheet("QFrame{color:#333;}")
        sep.setFixedHeight(8)
        return sep

    @staticmethod
    def _make_box_container() -> QtWidgets.QWidget:
        # _make_plugin_setting_tab 안의 로컬 make_box_container와
        # 완전히 같은 스타일(검은 배경 박스) — 다른 메서드
        # (_refresh_hierarchy_naming_section 등)에서도 재사용할 수
        # 있도록 클래스 레벨로 승격.
        box = QtWidgets.QWidget()
        box.setStyleSheet("QWidget{background:#1a1a1a;}")
        return box

    # ════════════════════════════════════════════════
    #  공용 로그
    # ════════════════════════════════════════════════

    def _make_log(self):
        self.log = QtWidgets.QPlainTextEdit()
        self.log.setReadOnly(True); self.log.setFixedHeight(76)
        return self.log

    # ════════════════════════════════════════════════
    #  Skeleton 탭 슬롯 (기존)
    # ════════════════════════════════════════════════

    def _pick_root(self):
        sel = cmds.ls(selection=True, type="joint")
        if sel: self.root_edit.setText(sel[0]); self._log(tr("최상위 조인트: {p0}", p0=sel[0]))
        else:   self._log(tr("Maya에서 조인트를 선택해 주십시오."))

    def _get_analysis_status_message(self) -> str:
        """Guide Build/CTRL Build 플레이스홀더가 공통으로 쓰는 안내
        문구. "분석을 먼저 하세요"라는 뭉뚱그린 한 문장 대신, 지금
        정확히 어느 단계가 빠졌는지 구체적으로 알려준다."""
        hier = getattr(self, "_hier", None)
        detected = getattr(self, "_detected", None)

        if not hier or not getattr(hier, "root_exists", False):
            return (tr("Skeleton Analyzer 탭에서 Root 조인트를 지정하고 "
                    "'계층 검사'를 먼저 실행해 주십시오."))
        if not detected:
            return (tr("계층 검사는 완료됐습니다. Skeleton Analyzer 탭에서 "
                    "'컴포넌트 분석'을 실행해 주십시오."))
        return tr("Skeleton Analyzer 탭에서 컴포넌트 분석을 먼저 실행해 주십시오.")

    def _refresh_analysis_placeholders(self):
        """위 상태 메시지를 Guide Build/CTRL Build 플레이스홀더 둘
        다에 동일하게 반영한다 — 두 곳이 서로 다른 문구를 보여주는
        일이 없도록 항상 같은 헬퍼 하나만 쓴다."""
        msg = self._get_analysis_status_message()
        if hasattr(self, "_guide_placeholder"):
            self._guide_placeholder.setText(msg)
        if hasattr(self, "_ctrl_placeholder"):
            self._ctrl_placeholder.setText(msg)

    def _export_analysis_report(self):
        """계층 검사/컴포넌트 분석/Joint Orient/Preferred Angle 결과를
        모아 .txt 리포트로 저장한다. 저장 위치는 다이얼로그로 직접
        선택하게 한다."""
        import datetime
        lines = []
        lines.append("=== Skeleton Analysis Report ===")
        lines.append(tr("최상위 조인트: {p0}", p0=self.root_edit.text().strip() or tr('(미지정)')))
        lines.append(tr("생성일시: {p0}", p0=datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        lines.append("")

        lines.append(tr("[계층 구조]"))
        _hier = getattr(self, "_hier", None)
        if _hier is not None:
            lines.append(self._lineage_status_text or tr("(계층 검사 미실행)"))
            # UI 표기 규칙과 동일하게 맞춘다 — GlobalScale은 항상 짧은
            # 이름, Root는 null일 때만 짧은 이름, COG/Pelvis는 항상
            # 풀패스. 안 그러면 화면에선 짧게 보이던 게 리포트에는
            # 풀패스(맨 앞 "|" 포함)로 그대로 새서 표기가 어긋난다.
            if getattr(_hier, "global_scale_target", None):
                lines.append(
                    f"GlobalScale: {_hier.global_scale_target.split('|')[-1]}")
            if getattr(_hier, "root", None):
                _root_disp = (_hier.root.split("|")[-1]
                              if getattr(_hier, "root_is_null", False)
                              else _hier.root)
                lines.append(f"Root: {_root_disp}")
            if getattr(_hier, "cog", None):
                lines.append(f"COG: {_hier.cog}")
            if getattr(_hier, "pelvis", None):
                lines.append(f"Pelvis: {_hier.pelvis}")
        else:
            lines.append(tr("(계층 검사를 실행하지 않았습니다)"))
        lines.append("")

        detected = getattr(self, "_detected", None) or []
        lines.append(tr("[컴포넌트 감지 — {p0}개]", p0=len(detected)))
        for comp in detected:
            total = len(comp.joints) + len(getattr(comp, "sub_joints", None) or [])
            disp = self._get_display_name_for_list(comp)
            tag = self._get_display_tag(comp, disp)
            _ctrl_note = self._get_ctrl_build_suffix_note(comp, disp)
            lines.append(tr("{p0} [{p1}] {p2}개{p3}", p0=disp, p1=tag, p2=total, p3=_ctrl_note))
        lines.append("")

        lines.append(tr("[Joint Orient 진단]"))
        dirty = self._scan_joint_orient()
        if dirty:
            lines.append(tr("{p0}개 조인트에 로컬 회전값이 남아있습니다", p0=len(dirty)))
            for jnt, rot in dirty:
                short = jnt.split("|")[-1]
                lines.append(
                    f"{short}  Rx {rot[0]:.3f}  Ry {rot[1]:.3f}  Rz {rot[2]:.3f}")
        else:
            lines.append(tr("Orient 클리어"))
        lines.append("")

        lines.append(tr("[Preferred Angle 진단]"))
        issues = self._scan_preferred_angle()
        if issues:
            zero_n = sum(1 for _, reason, _ in issues if reason == "zero")
            multi_n = sum(1 for _, reason, _ in issues if reason == "multi")
            lines.append(
                tr("{p0}개 조인트에 문제가 있습니다 ({p1}개 설정 안 됨, {p2}개 다축)", p0=len(issues), p1=zero_n, p2=multi_n))
            for jnt, reason, pa in issues:
                short = jnt.split("|")[-1]
                tag = tr("설정 안됨") if reason == "zero" else tr("2채널 이상 설정됨")
                lines.append(
                    f"{short}  PaX {pa[0]:.3f}  PaY {pa[1]:.3f}  "
                    f"PaZ {pa[2]:.3f}  {tag}")
        else:
            # 클리어여도 "실제로 어디에 어떤 값이 들어갔는지"를 그대로
            # 남긴다 — 화면의 "펼쳐서 결과보기"랑 동일한 정보.
            lines.append(tr("Preferred Angle 클리어"))
            all_pa = self._scan_preferred_angle_all()
            for jnt, _reason, pa in all_pa:
                short = jnt.split("|")[-1]
                lines.append(
                    f"{short}  PaX {pa[0]:.3f}  PaY {pa[1]:.3f}  PaZ {pa[2]:.3f}")
        lines.append("")

        lines.append(tr("[Inverse Scale 진단]"))
        inv_issues = self._scan_inverse_scale()
        if inv_issues:
            lines.append(tr("{p0}개 조인트에서 inverseScale 연결이 끊어져 있습니다", p0=len(inv_issues)))
            for jnt in inv_issues:
                lines.append(jnt.split("|")[-1])
        else:
            lines.append(tr("Inverse Scale 클리어"))

        report_text = "\n".join(lines)

        # PySide2의 QFileDialog는 Maya 안에서 창은 뜨는데 실제
        # 저장이 안 되는 문제가 있어(실제로 겪은 문제),
        # CTRL Build 설정 저장/불러오기와 동일하게 Maya 자체 명령인
        # cmds.fileDialog2로 교체한다.
        _paths = cmds.fileDialog2(
            fileMode=0, caption=tr("분석 리포트 저장"),
            fileFilter="Text Files (*.txt)")
        path = _paths[0] if _paths else None
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(report_text)
            self._log(tr("리포트 저장 완료: {p0}", p0=path))
        except Exception as e:
            self._log(tr("리포트 저장 실패: {p0}", p0=e))

    def _save_ctrl_build_settings(self) -> None:
        """CTRL Build 설정(가이드 위치/스켈레톤 데이터는 제외) 전체를
        JSON 파일로 저장한다 — 뼈가 400개 이상인 대형 에셋에서
        하루 이상 걸리는 세팅 작업을, Maya/플러그인을 껐다 켜도
        다시 반복하지 않게 하기 위함."""
        # PySide2의 QFileDialog는 Maya 안에서 창은 뜨는데 실제
        # 경로를 못 돌려주거나 저장이 안 되는 문제가 있었다(실제로 겪은 문제) — 스켈레톤 분석 내보내기처럼
        # Maya 자체 명령인 cmds.fileDialog2를 대신 쓴다(Maya의
        # Qt 이벤트 루프와 직접 통합돼 있어 더 안정적).
        _paths = cmds.fileDialog2(
            fileMode=0, caption=tr("CTRL Build 설정 저장"),
            fileFilter="JSON Files (*.json)")
        _path = _paths[0] if _paths else None
        if not _path:
            return
        if not _path.lower().endswith(".json"):
            _path += ".json"

        _data = {"format_version": 1}

        _data["sections"] = {
            k: v.chk.isChecked() for k, v in self._sections.items()}
        # shape_selectors엔 ShapeSelector(get_state 있음) 말고도,
        # "셰이프 개별 지정" 텍스트 입력을 감싼 경량 래퍼(_E, get_
        # per_selectors()가 만드는 로컬 클래스 — QLineEdit 하나만
        # 감싸고 get_state가 없음)가 섞여 있다(이걸 구분 없이 일괄 get_state() 호출하다 크래시
        # 났었다). hasattr로 안전하게 분기한다.
        _shape_selectors_data = {}
        for k, v in self._shape_selectors.items():
            if hasattr(v, "get_state"):
                _shape_selectors_data[k] = v.get_state()
            elif hasattr(v, "_e"):
                _shape_selectors_data[k] = {
                    "individual_text": v._e.text()}
        _data["shape_selectors"] = _shape_selectors_data
        _data["color_selectors"] = {
            k: v.get_color() for k, v in self._color_selectors.items()}
        _data["sub_ctrl_checks"] = {
            k: v.isChecked() for k, v in self._sub_ctrl_checks.items()}
        _data["orient_mode_combos"] = {
            k: v.currentData() for k, v in self._orient_mode_combos.items()}

        def _chk_val(name):
            _w = getattr(self, name, None)
            return bool(_w.isChecked()) if _w is not None else None

        def _axis_method_snapshot(prefix):
            _method = "1"
            for _v, _rb in getattr(self, f"{prefix}_radios", {}).items():
                if _rb.isChecked():
                    _method = _v
                    break
            _manual_w = getattr(self, f"{prefix}_radios_manual_checkbox", None)
            _manual = bool(_manual_w and _manual_w.isChecked())
            _override = None
            _combos = getattr(self, f"{prefix}_override_combos", None)
            if _combos:
                _pri = _combos["primary_combo"].currentData()
                _sec = _combos["secondary_combo"].currentData()
                if _pri and _sec:
                    _override = [_pri, _sec]
            _ind_chk = getattr(self, f"{prefix}_radios_individual_checkbox", None)
            _individual_enabled = bool(_ind_chk and _ind_chk.isChecked())
            _individual_overrides = {}
            _ind_combos = getattr(self, f"{prefix}_radios_individual_combos", None)
            if _individual_enabled and _ind_combos:
                for _cat, _c in _ind_combos.items():
                    _pri = _c["primary_combo"].currentData()
                    _sec = _c["secondary_combo"].currentData()
                    if _pri and _sec:
                        _individual_overrides[_cat] = [_pri, _sec]
            return {
                "method": _method,
                "manual": _manual,
                "override": _override,
                "individual_enabled": _individual_enabled,
                "individual_overrides": _individual_overrides,
            }

        _data["plugin_setting"] = {
            "leg_pv_curve_enabled": _chk_val("chk_leg_pv_curve_enabled"),
            "ctrl_lock_enabled": _chk_val("chk_ctrl_lock_enabled"),
            "pelvis_scale_lock": _chk_val("chk_pelvis_scale_lock"),
            "spinefk_scale_lock": _chk_val("chk_spinefk_scale_lock"),
            "neck_scale_lock": _chk_val("chk_neck_scale_lock"),
            "head_scale_lock": _chk_val("chk_head_scale_lock"),
            "clav_scale_lock": _chk_val("chk_clav_scale_lock"),
            "finger_scale_lock": _chk_val("chk_finger_scale_lock"),
            "forefoot_scale_lock": _chk_val("chk_forefoot_scale_lock"),
            "arm_lowerfk_secondary_override": {
                k: v.currentData() for k, v in getattr(
                    self, "_arm_lowerfk_secondary_override_combos", {}).items()},
            "leg_calffk_secondary_override": {
                k: v.currentData() for k, v in getattr(
                    self, "_leg_calffk_secondary_override_combos", {}).items()},
            "pelvis_cog_option": _chk_val("_pelvis_cog_option_check"),
            "pelvis_cog_sub_option": _chk_val("_pelvis_cog_sub_option_check"),
            "hierarchy_naming_choice": getattr(
                self, "_hierarchy_naming_choice", None),
            "axis_method": {
                "leg": _axis_method_snapshot("_leg_axis_method"),
                "spine": _axis_method_snapshot("_spine_axis_method"),
                "arm": _axis_method_snapshot("_arm_axis_method"),
            },
            "ik_softness_max": {
                "leg": {
                    k: v.value() for k, v in getattr(
                        self, "_leg_ik_softness_max_widgets", {}).items()},
                "arm": {
                    k: v.value() for k, v in getattr(
                        self, "_arm_ik_softness_max_widgets", {}).items()},
            },
        }

        _data["finger_anim_enabled"] = {
            k: cb.isChecked() for k, cb in getattr(self, "_finger_anim_checkboxes", {}).items()}
        _data["finger_ik_enabled"] = {
            k: cb.isChecked() for k, cb in getattr(self, "_finger_ik_checkboxes", {}).items()}
        _data["finger_anim_align"] = {
            k: c.currentData() for k, c in getattr(self, "_finger_anim_align_combos", {}).items()}
        _data["finger_anim_place"] = {
            k: c.currentData() for k, c in getattr(self, "_finger_anim_place_combos", {}).items()}
        _data["addbone_independent"] = sorted(getattr(self, "_addbone_independent", set()))
        _data["addbone_subkey"] = {
            "ik": {k: list(v) for k, v in getattr(self, "_addbone_subkey_ik_state", {}).items()},
            "subdivide": dict(getattr(self, "_addbone_subdivide_state", {})),
            "override": dict(getattr(self, "_addbone_subkey_override", {})),
            "group_set": dict(getattr(self, "_addbone_group_set_state", {})),
            "custom": {k: list(v) for k, v in getattr(self, "_addbone_custom_subgroups", {}).items()},
            "hidden": {k: list(v) for k, v in getattr(self, "_addbone_hidden_auto", {}).items()},
        }
        _data["addbone_ik"] = {
            "member_enabled": {
                k: v.isChecked() for k, v in getattr(
                    self, "_addbone_ik_checkboxes", {}).items()},
            "member_solver": {
                k: v.currentData() for k, v in getattr(
                    self, "_addbone_ik_solver_combos", {}).items()},
            "group_enabled": {
                k: v.isChecked() for k, v in getattr(
                    self, "_addbone_group_ik_checkboxes", {}).items()},
            "group_solver": {
                k: v.currentData() for k, v in getattr(
                    self, "_addbone_group_ik_solver_combos", {}).items()},
        }

        # L→R 미러링 On/Off + 축(mirror_bar는 arm/leg/finger/toe/
        # twist 계열 컴포넌트가 하나도 없으면 아예 안 만들어지니
        # getattr로 방어한다).
        _mirror_bar = getattr(self, "_mirror_bar", None)
        if _mirror_bar is not None:
            _mirror_axis = None
            for _ax, _btn in getattr(_mirror_bar, "_axis_btns", {}).items():
                if _btn.isChecked():
                    _mirror_axis = _ax
                    break
            _data["mirror_lr"] = {
                "enabled": _mirror_bar.chk.isChecked(),
                "axis": _mirror_axis,
            }

        try:
            with open(_path, "w", encoding="utf-8") as f:
                json.dump(_data, f, ensure_ascii=False, indent=2)
            self._log(tr("CTRL Build 설정 저장 완료: {p0}", p0=_path))
        except Exception as e:
            import traceback
            self._log(tr("CTRL Build 설정 저장 실패: {p0}", p0=e))
            self._log(traceback.format_exc())

    def _load_ctrl_build_settings(self) -> None:
        """저장된 CTRL Build 설정 JSON을 불러와 현재 UI에 복원한다.
        sections/shape_selectors/color_selectors/sub_ctrl_checks/
        orient_mode_combos는 스켈레톤 구조(컴포넌트)에 따라 동적으로
        생기는 위젯이라, 분석 + CTRL Build 섹션이 이미 그려진
        뒤에만 의미가 있다 — 저장 파일에 있는 key가 현재 씬에
        없으면 조용히 건너뛴다(버전이 다르거나 스켈레톤이 달라도
        에러 없이 부분 복원되도록)."""
        _paths = cmds.fileDialog2(
            fileMode=1, caption=tr("CTRL Build 설정 불러오기"),
            fileFilter="JSON Files (*.json)")
        _path = _paths[0] if _paths else None
        if not _path:
            return

        try:
            with open(_path, "r", encoding="utf-8") as f:
                _data = json.load(f)
        except Exception as e:
            self._log(tr("CTRL Build 설정 불러오기 실패: {p0}", p0=e))
            return

        _restored = 0
        try:

            for _k, _v in (_data.get("sections") or {}).items():
                _sec = self._sections.get(_k)
                if _sec is not None:
                    _sec.chk.setChecked(bool(_v))
                    _restored += 1

            for _k, _v in (_data.get("shape_selectors") or {}).items():
                _sel = self._shape_selectors.get(_k)
                if _sel is None:
                    continue
                if hasattr(_sel, "set_state") and isinstance(_v, dict) and "mode" in _v:
                    _sel.set_state(_v)
                    _restored += 1
                elif hasattr(_sel, "_e") and isinstance(_v, dict) and \
                        "individual_text" in _v:
                    _sel._e.setText(_v.get("individual_text", ""))
                    _restored += 1

            for _k, _v in (_data.get("color_selectors") or {}).items():
                _sel = self._color_selectors.get(_k)
                if _sel is not None:
                    _sel.set_color(_v)
                    _restored += 1

            for _k, _v in (_data.get("sub_ctrl_checks") or {}).items():
                _cb = self._sub_ctrl_checks.get(_k)
                # _AlwaysChecked(체크박스 없이 항상 필수로 켜진 항목,
                # 예: head_eye)는 isChecked()만 있고 setChecked()가
                # 없는 더미라 여기서 예외가 났었다(이 예외 때문에 그 뒤에 있는 addbone_ik
                # 복원까지 전부 조용히 중단되고 있었음).
                if _cb is not None and hasattr(_cb, "setChecked"):
                    _cb.setChecked(bool(_v))
                    _restored += 1

            for _k, _v in (_data.get("orient_mode_combos") or {}).items():
                _combo = self._orient_mode_combos.get(_k)
                if _combo is not None and _v is not None:
                    _idx = _combo.findData(_v)
                    if _idx != -1:
                        _combo.setCurrentIndex(_idx)
                        _restored += 1

            _ps = _data.get("plugin_setting") or {}

            def _set_chk(name, key):
                nonlocal _restored
                _w = getattr(self, name, None)
                _v = _ps.get(key)
                if _w is not None and _v is not None:
                    _w.setChecked(bool(_v))
                    _restored += 1

            _set_chk("chk_leg_pv_curve_enabled", "leg_pv_curve_enabled")
            _set_chk("chk_ctrl_lock_enabled", "ctrl_lock_enabled")
            _set_chk("chk_pelvis_scale_lock", "pelvis_scale_lock")
            _set_chk("chk_spinefk_scale_lock", "spinefk_scale_lock")
            _set_chk("chk_neck_scale_lock", "neck_scale_lock")
            _set_chk("chk_head_scale_lock", "head_scale_lock")
            _set_chk("chk_clav_scale_lock", "clav_scale_lock")
            _set_chk("chk_finger_scale_lock", "finger_scale_lock")
            _set_chk("chk_forefoot_scale_lock", "forefoot_scale_lock")
            _set_chk("_pelvis_cog_option_check", "pelvis_cog_option")
            _set_chk("_pelvis_cog_sub_option_check", "pelvis_cog_sub_option")

            for _k, _v in (_ps.get("arm_lowerfk_secondary_override") or {}).items():
                _combo = getattr(
                    self, "_arm_lowerfk_secondary_override_combos", {}).get(_k)
                if _v == "mixamo_auto":
                    _v = "auto"           # 예전 믹사모 전용 자동 → 일반화된 자동
                if _combo is not None and _v is not None:
                    _idx = _combo.findData(_v)
                    if _idx != -1:
                        _combo.setCurrentIndex(_idx)
                        _restored += 1

            for _k, _v in (_ps.get("leg_calffk_secondary_override") or {}).items():
                _combo = getattr(
                    self, "_leg_calffk_secondary_override_combos", {}).get(_k)
                if _v == "mixamo_auto":
                    _v = "auto"
                if _combo is not None and _v is not None:
                    _idx = _combo.findData(_v)
                    if _idx != -1:
                        _combo.setCurrentIndex(_idx)
                        _restored += 1

            if _ps.get("hierarchy_naming_choice"):
                self._hierarchy_naming_choice = _ps["hierarchy_naming_choice"]
                _restored += 1

            def _restore_axis_method(prefix, snap):
                nonlocal _restored
                if not snap:
                    return
                _method = snap.get("method")
                _radios = getattr(self, f"{prefix}_radios", {})
                if _method and _method in _radios:
                    _radios[_method].setChecked(True)
                    _restored += 1
                _manual_chk = getattr(self, f"{prefix}_radios_manual_checkbox", None)
                if _manual_chk is not None and snap.get("manual") is not None:
                    _manual_chk.setChecked(bool(snap["manual"]))
                _override = snap.get("override")
                _combos = getattr(self, f"{prefix}_override_combos", None)
                if _override and _combos:
                    _pi = _combos["primary_combo"].findData(_override[0])
                    _si = _combos["secondary_combo"].findData(_override[1])
                    if _pi != -1:
                        _combos["primary_combo"].setCurrentIndex(_pi)
                    if _si != -1:
                        _combos["secondary_combo"].setCurrentIndex(_si)
                _ind_chk = getattr(self, f"{prefix}_radios_individual_checkbox", None)
                if _ind_chk is not None and snap.get("individual_enabled") is not None:
                    _ind_chk.setChecked(bool(snap["individual_enabled"]))
                _ind_combos = getattr(self, f"{prefix}_radios_individual_combos", None)
                if _ind_combos:
                    for _cat, _ov in (snap.get("individual_overrides") or {}).items():
                        _c = _ind_combos.get(_cat)
                        if _c and _ov:
                            _pi = _c["primary_combo"].findData(_ov[0])
                            _si = _c["secondary_combo"].findData(_ov[1])
                            if _pi != -1:
                                _c["primary_combo"].setCurrentIndex(_pi)
                            if _si != -1:
                                _c["secondary_combo"].setCurrentIndex(_si)

            _axis = _ps.get("axis_method") or {}
            _restore_axis_method("_leg_axis_method", _axis.get("leg"))
            _restore_axis_method("_spine_axis_method", _axis.get("spine"))
            _restore_axis_method("_arm_axis_method", _axis.get("arm"))

            _ik_soft = _ps.get("ik_softness_max") or {}
            for _limb, _widgets_attr in (
                    ("leg", "_leg_ik_softness_max_widgets"),
                    ("arm", "_arm_ik_softness_max_widgets")):
                _widgets = getattr(self, _widgets_attr, {})
                for _k, _v in (_ik_soft.get(_limb) or {}).items():
                    _w = _widgets.get(_k)
                    if _w is not None and _v is not None:
                        _w.setValue(_v)
                        _restored += 1

            # 세부 키 상태. 있으면 그 값으로 카드를 다시 그리고,
            # 예전 파일이면 아래 멤버 값을 읽은 뒤 세부 키 상태를 거기서 만든다.
            for _k, _v in (_data.get("finger_ik_enabled") or {}).items():
                _cb = getattr(self, "_finger_ik_checkboxes", {}).get(_k)
                if _cb is not None:
                    _cb.setChecked(bool(_v))
            for _k, _v in (_data.get("finger_anim_align") or {}).items():
                _c = getattr(self, "_finger_anim_align_combos", {}).get(_k)
                if _c is not None and _c.findData(_v) >= 0:
                    _c.setCurrentIndex(_c.findData(_v))
            for _k, _v in (_data.get("finger_anim_place") or {}).items():
                _c = getattr(self, "_finger_anim_place_combos", {}).get(_k)
                if _c is not None and _c.findData(_v) >= 0:
                    _c.setCurrentIndex(_c.findData(_v))
            for _k, _v in (_data.get("finger_anim_enabled") or {}).items():
                _cb = getattr(self, "_finger_anim_checkboxes", {}).get(_k)
                if _cb is not None:
                    _cb.setChecked(bool(_v))
            _ind = set(_data.get("addbone_independent") or [])
            _ind_changed = _ind != set(getattr(self, "_addbone_independent", set()))
            self._addbone_independent = _ind
            _sk = _data.get("addbone_subkey")
            if _ind_changed and not _sk:
                self._rerender_ctrl_sections_keep_shapes(tr("설정을 불러오는 중..."))
            if _sk:
                self._addbone_subkey_ik_state = {
                    k: (bool(v[0]), v[1] or "spline") for k, v in (_sk.get("ik") or {}).items()}
                self._addbone_subdivide_state = dict(_sk.get("subdivide") or {})
                self._addbone_subkey_override = dict(_sk.get("override") or {})
                self._addbone_group_set_state = dict(_sk.get("group_set") or {})
                self._addbone_custom_subgroups = {
                    k: list(v) for k, v in (_sk.get("custom") or {}).items()}
                self._addbone_hidden_auto = {
                    k: list(v) for k, v in (_sk.get("hidden") or {}).items()}
                self._rerender_ctrl_sections_keep_shapes(tr("설정을 불러오는 중..."))
            _ab = _data.get("addbone_ik") or {}
            for _k, _v in (_ab.get("member_enabled") or {}).items():
                _cb = getattr(self, "_addbone_ik_checkboxes", {}).get(_k)
                if _cb is not None:
                    _cb.setChecked(bool(_v))
                    _restored += 1
            for _k, _v in (_ab.get("member_solver") or {}).items():
                _combo = getattr(self, "_addbone_ik_solver_combos", {}).get(_k)
                if _combo is not None and _v is not None:
                    _idx = _combo.findData(_v)
                    if _idx != -1:
                        _combo.setCurrentIndex(_idx)
            for _k, _v in (_ab.get("group_enabled") or {}).items():
                _cb = getattr(self, "_addbone_group_ik_checkboxes", {}).get(_k)
                if _cb is not None:
                    _cb.setChecked(bool(_v))
                    _restored += 1
            for _k, _v in (_ab.get("group_solver") or {}).items():
                _combo = getattr(self, "_addbone_group_ik_solver_combos", {}).get(_k)
                if _combo is not None and _v is not None:
                    _idx = _combo.findData(_v)
                    if _idx != -1:
                        _combo.setCurrentIndex(_idx)

            # L→R 미러링 On/Off + 축. 체크박스는 setChecked로 값이
            # 바뀌면 toggled 시그널이 자동 발동되어 _on_mirror_toggled
            # 까지 걸리지만, 축 버튼은 clicked 기반이라 setChecked만
            # 해서는 _on_mirror_axis_changed 콜백이 안 걸린다 —
            # _on_axis_click을 직접 호출해 버튼 상태 갱신과 콜백을
            # 한 번에 재현한다.
            # 예전 파일(세부 키 상태 없음) — 멤버 값과 예전 그룹 IK 일괄 적용에서
            # 세부 키 상태를 만들어 세부 키 줄에 반영
            if not _sk:
                _old_grp = {k: bool(v) for k, v in (_ab.get("group_enabled") or {}).items()}
                _old_gsol = dict(_ab.get("group_solver") or {})
                _gk_of = getattr(self, "_addbone_comp_group_key", {})
                for _skey, _mems in getattr(self, "_addbone_subkey_members", {}).items():
                    _on, _sol = False, "spline"
                    for _m in _mems:
                        _mcb = getattr(self, "_addbone_ik_checkboxes", {}).get(_m)
                        _mco = getattr(self, "_addbone_ik_solver_combos", {}).get(_m)
                        _g = _gk_of.get(_m)
                        if _g and _old_grp.get(_g):
                            _on, _sol = True, _old_gsol.get(_g) or _sol
                        elif _mcb is not None and _mcb.isChecked():
                            _on = True
                            if _mco is not None:
                                _sol = _mco.currentData() or _sol
                    self._addbone_subkey_ik_state[_skey] = (_on, _sol)
                    _w = getattr(self, "_addbone_subkey_widgets", {}).get(_skey)
                    if _w is not None and _w[0].isEnabled():
                        _w[1].setCurrentIndex(max(0, _w[1].findData(_sol)))
                        _w[0].setChecked(_on)
                    self._apply_addbone_subkey(_skey)

            _mirror_bar = getattr(self, "_mirror_bar", None)
            _mirror_data = _data.get("mirror_lr")
            if _mirror_bar is not None and _mirror_data:
                if _mirror_data.get("enabled") is not None:
                    _mirror_bar.chk.setChecked(bool(_mirror_data["enabled"]))
                    _restored += 1
                _axis = _mirror_data.get("axis")
                if _axis and _axis in getattr(_mirror_bar, "_axis_btns", {}):
                    _mirror_bar._on_axis_click(_axis, self._on_mirror_axis_changed)
                    _restored += 1

            self._log(
                tr("CTRL Build 설정 불러오기 완료 ({p0}개 항목 복원): {p1}", p0=_restored, p1=_path))
        except Exception as e:
            import traceback
            self._log(tr("CTRL Build 설정 불러오기 중 오류 발생: {p0}", p0=e))
            self._log(traceback.format_exc())

    def _sync_mixamo_auto_rot_combo_items(self, is_mixamo: bool) -> None:
        """LowerArm_FK/Calf_FK 회전 축 콤보 정리. 예전엔
        믹사모 리그일 때 "자동(믹사모 리그 전용)"으로 바꿔 끼웠는데, 이제
        "자동"이 경첩 축을 직접 구해 세 플랫폼 공통으로 맞으니 플랫폼과
        상관없이 "자동" 하나만 둔다(남아 있는 믹사모 항목은 제거).
        is_mixamo는 예전 호출부 호환용으로만 받는다."""
        _combos = []
        _combos.extend(getattr(
            self, "_arm_lowerfk_secondary_override_combos", {}).values())
        _combos.extend(getattr(
            self, "_leg_calffk_secondary_override_combos", {}).values())
        for _combo in _combos:
            _mixamo_idx = _combo.findData("mixamo_auto")
            if _mixamo_idx != -1:
                _was = _combo.currentIndex() == _mixamo_idx
                _combo.removeItem(_mixamo_idx)
                if _was:
                    _combo.setCurrentIndex(max(0, _combo.findData("auto")))
            if _combo.findData("auto") == -1:
                _combo.insertItem(0, tr("자동"), userData="auto")
                _combo.setCurrentIndex(0)

    def _on_check_hierarchy(self):
        root = self.root_edit.text().strip()
        if not root: self._log(tr("최상위 조인트를 입력하거나 선택해 주십시오.")); return
        try:
            # 게임 에셋(Genshin · Star Rail · Honkai 3rd · ZZZ) — 정리 · 바인드 복귀 · 이름 정리를 ①에서 끝낸다.
            # 게임 에셋이 아니면 아무것도 바꾸지 않는다. 정리하면 새 Root에서 계층 검사를 이어 간다.
            from ..core.game_assets import scene as _game_scene
            _game_root = _game_scene.prepare(root, self._log)
            if _game_root:
                root = _game_root
                self.root_edit.setText(root)
            # Tripo 등 플랫폼 스켈레톤 이름(ActorCore·VRM·Unity) → RISO 이름. 루트 판정보다 먼저 해야
            # ①·②가 root·골반·팔다리를 바로 찾는다. 이름만 바꾸고 구조는 ③ Tripo 일반화가 정리한다.
            from ..core import platform_names as _pn
            _renamed = _pn.apply_platform_names(root, self._log)
            _rs = root.split("|")[-1].split(":")[-1]     # mixamorig:Hips → Hips(변환표는 네임스페이스 뺀 이름)
            if _rs in _renamed:                     # 입력 칸이 이름이 바뀐 뼈였으면(Hips→pelvis) 새 이름으로
                root = _renamed[_rs]
                self.root_edit.setText(root)
            self._hier = self._analyzer.check_hierarchy(
            root, global_scale_on=(self.chk_global_scale_on.isChecked()
                                   if hasattr(self, "chk_global_scale_on") else True),
            up_axis=self._up_axis())
            self._update_hier_ui(self._hier)
            self._log_up_axis_state(self._hier)
            # 초기화가 이미 끝난 리그(mixamo_orient_done — root 널의
            # mixamoRig 마커로 판단, 플러그인을 껐다 켜도 유지됨)
            # 라면, 이 버튼을 굳이 다시 보여줄 이유가 없다 — 오리엔트/
            # Preferred Angle이 이미 초기화된 상태라 다시 누르면
            # 의미가 없거나 오히려 불필요한 재작업이 된다(실제로 지적된 문제).
            if hasattr(self, "btn_mixamo_orient"):
                self.btn_mixamo_orient.setVisible(
                    bool(getattr(self._hier, "is_mixamo", False))
                    and not bool(getattr(self._hier, "mixamo_orient_done", False))
                )
            # LowerArm_FK/Calf_FK 회전 축 설정 콤보의 "자동(믹사모
            # 리그 전용)" 항목도 is_mixamo일 때만 노출한다 — 일반
            # 스켈레톤에서는 의미 없는 옵션이라 아예 안 보이게 한다.
            self._sync_mixamo_auto_rot_combo_items(
                bool(getattr(self._hier, "is_mixamo", False)))
            # 플랫폼 리그(Tripo 등) 감지 결과에 따라 ③ 행/버튼 표시 갱신
            self._refresh_platform_row()
            found = []
            _root_note = ""
            if self._hier.root_cog_same_node:
                _root_note = tr("=COG 겸함")
            elif self._hier.root_pelvis_same_node:
                _root_note = tr("=Pelvis 겸함")
            if self._hier.root_exists:
                _root_label = f"Root{f'({_root_note})' if _root_note else ''}"
                found.append(f"{_root_label}({self._hier.root})")
            if self._hier.cog_exists:    found.append(f"COG({self._hier.cog})")
            if self._hier.pelvis_exists: found.append(f"Pelvis({self._hier.pelvis})")
            self._log(tr("계층 검사: {p0}", p0=' → '.join(found) if found else tr('감지 없음')))
            self._refresh_analysis_placeholders()
        except Exception as e:
            self._log(tr("검사 오류: {p0}", p0=e))

    def _on_fix_mixamo_orient(self):
        """"③ Mixamo 오리엔트 초기화" 버튼 핸들러. Mixamo 파이프
        라인에서 반드시 거쳐야 하는 필수 단계라(②의 IK 솔버가
        정상 작동하려면 이 초기화가 선행돼야 함), 확인 다이얼로그를
        따로 두지 않는다 — "예/아니오"를 물으면 사용자가 "건너뛰어도
        되는 선택 사항"으로 오해할 수 있다."""
        _hier = getattr(self, "_hier", None)
        scan_root = (
            _hier.root if (_hier and getattr(_hier, "root", None))
            else self.root_edit.text().strip()
        )
        if not scan_root:
            self._log(tr("최상위 조인트를 먼저 확인해 주십시오(① 계층 검사)."))
            return

        try:
            _result = self._analyzer.fix_mixamo_orient(scan_root)
            if _result.get("success"):
                self._log(
                    tr("Mixamo 오리엔트 초기화 완료 — 메시 {p0}개 재바인딩", p0=_result.get('mesh_count', 0))
                )
                # 오리엔트 초기화가 끝나야 upperArm_l 등 우리 관례
                # 이름이 정확한 최종 방향을 갖고 있으므로, 이 뒤에
                # 이어서 preferredAngle을 설정한다 — 팔/다리 뼈가
                # 완전 직선이라 IK RP 솔버가 굽힘 방향을 못 잡는
                # 특이점 문제를 방지하기 위함.
                _angle_n = self._analyzer.set_mixamo_preferred_angles()
                self._log(tr("Mixamo Preferred Angle 설정 완료 — {p0}개 뼈", p0=_angle_n))
                # 오리엔트 초기화/Preferred Angle 설정으로 뼈 상태가
                # 바뀌었으니, Joint Orient/Preferred Angle 진단
                # 박스도 최신 상태로 다시 스캔해서 보여준다 — 안
                # 그러면 ②(컴포넌트 분석) 직후의 낡은 스캔 결과가
                # 그대로 남아있게 된다.
                if hasattr(self, "_update_diag_boxes"):
                    self._update_diag_boxes()
            else:
                self._log(
                    tr("Mixamo 오리엔트 초기화 실패: {p0}", p0=_result.get('reason', ''))
                )
        except Exception as e:
            self._log(tr("Mixamo 오리엔트 초기화 오류: {p0}", p0=e))

    # ── 플랫폼 리그(Tripo 등) 일반화 ─────────────────────────────
    def _refresh_platform_row(self):
        """① 계층 검사 직후 호출. 플랫폼 리그면 계층 박스 맨 위의 Platform
        행과 ③ 버튼을 보인다. 일반화가 끝난 리그(rigSource 마커)도 버튼은
        남기고, 상태만 "일반화 완료"로 바꾼다. Mixamo도 플랫폼 리그 중
        하나로 여기서 함께 다룬다."""
        if not hasattr(self, "_platform_row"):
            return
        # Mixamo도 통합 ③이 담당하므로 기존 Mixamo 전용 버튼은 화면에서만
        # 숨긴다(코드와 핸들러는 그대로 남겨둠). ①이 이 메서드보다 먼저
        # 그 버튼의 표시 여부를 정하므로, 여기서 마지막으로 덮어쓴다.
        if hasattr(self, "btn_mixamo_orient"):
            self.btn_mixamo_orient.setVisible(False)
        hier = getattr(self, "_hier", None)
        info = None
        _hints = {}
        if hier is not None and getattr(hier, "root", None):
            try:
                _hints = self._platform_hints(hier)
                info = _rign.detect_platform(hier.root, _hints)
            except Exception as e:
                self._log(tr("플랫폼 리그 감지 오류: {p0}", p0=e), level="경고")

        # 오리엔트가 클리어인데 어느 플랫폼에도 안 걸리고 마커도 없는 리그 — Custom 일반화를 선택 사항으로
        # 보인다. 일반화를 거쳐야 rigSource 마커가 생겨 스파인·팔·다리 축이 고정된다(마커 없이 자동 감지하면
        # 거의 수직인 스파인의 보조축이 뒤집힌다 — Mixamo 마커를 지우고 FBX로 다시 받은 경우 등).
        # ②가 지금 root를 분석한 뒤에만(컴포넌트가 있어야 Custom 역할 오리엔트를 할 수 있다).
        self._platform_optional = bool(
            info is None and _hints.get("components")
            and int(_hints.get("local_rot_count") or 0) == 0)
        if self._platform_optional:
            info = _rign.PlatformInfo("custom", _rign.CUSTOM_PROFILE.label, False)

        if info is None:
            self._platform_row.setVisible(False)
            if hasattr(self, "_game_row"):
                self._game_row.setVisible(False)
            self.btn_platform_normalize.setVisible(False)
            return

        # 레지스트리의 모든 프로파일로 매번 다시 채운다(동적).
        self._platform_combo.blockSignals(True)
        self._platform_combo.clear()
        for prof in _rign.get_profiles():
            self._platform_combo.addItem(prof.label, prof.id)
        _idx = self._platform_combo.findData(info.profile_id)
        if _idx < 0:
            # 마커의 프로파일이 지금 레지스트리에 없으면(삭제된 프로파일 등)
            # 표시용으로만 추가한다.
            self._platform_combo.addItem(info.label, info.profile_id)
            _idx = self._platform_combo.count() - 1
        self._platform_combo.setCurrentIndex(_idx)
        self._platform_combo.blockSignals(False)

        # 계층 행과 같은 구조. 색은 완료 여부와 상관없이 ③ 버튼과 같은
        # 주황 계열로 고정한다(플랫폼 리그라는 표시).
        # 완료 여부는 오른쪽 상태 글자로 구분한다.
        color, bg, border = "#ee9955", "#2a1f14", "#5a3a20"
        state = tr("일반화 완료") if info.done else tr("일반화 필요")
        if self._platform_optional:
            state = tr("선택 사항")
        # 회전값이 남은 조인트가 있을 때만 개수를 같이 보여준다.
        _n_rot = int(_hints.get("local_rot_count") or 0)
        if not info.done and _n_rot > 0:
            state += tr(" · 회전 {p0}개", p0=_n_rot)
        self._platform_dot.setStyleSheet(f"color:{color};font-size:13px;")
        self._platform_name.setStyleSheet(f"color:{color};")
        self._platform_combo.setStyleSheet(
            f"QComboBox{{background:{bg};border:1px solid {border};"
            f"border-radius:3px;padding:2px 5px;color:{color};}}")
        self._platform_state.setText(state)
        self._platform_state.setStyleSheet(f"color:{color};font-size:11px;")

        # 일반화가 끝난 뒤엔 소스를 바꿔도 의미가 없어서 잠근다.
        self._platform_combo.setEnabled(not info.done)
        self._platform_combo.setToolTip(
            tr("일반화가 끝나 소스를 바꿀 수 없습니다.") if info.done
            else tr("감지가 틀리면 여기서 소스를 바꿔 주십시오."))
        self._platform_row.setVisible(True)

        # Game 행 — ①이 정리한 게임(표시)이면 그 값으로 고정, 아니면 고를 수 있다
        if hasattr(self, "_game_combo"):
            from ..core.game_assets import scene as _game_scene
            _gm = None
            try:
                _gm = _game_scene.markers(hier.root) if hier is not None else None
            except Exception:  # noqa: BLE001
                _gm = None
            _gkey = str((_gm or {}).get("game") or "").upper()
            self._game_combo.blockSignals(True)
            if _gkey:
                self._game_combo.setCurrentIndex(max(0, self._game_combo.findData(_gkey)))
            self._game_combo.blockSignals(False)
            self._game_locked = bool(_gkey)
            self._game_combo.setEnabled(not _gkey and not info.done)
            self._game_combo.setToolTip(
                tr("①이 이 게임의 규칙으로 정리했습니다.") if _gkey
                else tr("어느 게임의 에셋인지 골라 주십시오. ③을 누르면 이 게임의 규칙으로 정리부터 합니다."))
            for _w in (self._game_dot, self._game_name):
                _w.setStyleSheet(f"color:{color};" + ("font-size:13px;" if _w is self._game_dot else ""))
            self._game_combo.setStyleSheet(self._platform_combo.styleSheet())
            self._game_state.setText(tr("이름으로 감지") if _gkey else tr("직접 선택"))
            self._game_state.setStyleSheet(f"color:{color};font-size:11px;")

        self._on_platform_source_changed()
        self.btn_platform_normalize.setVisible(True)

    def _up_axis(self) -> str:
        """Plugin Setting 업벡터("Z"·"Y")."""
        rb = getattr(self, "rb_up_y", None)
        return "Y" if (rb is not None and rb.isChecked()) else "Z"

    def _log_up_axis_state(self, hier) -> None:
        """① 뒤 — 최상위 노드의 업벡터를 알려 준다. 플러그인이 만든 널은 선택대로 만들었고,
        기존 노드는 건드리지 않으므로 선택과 다르면 경고, 최상위가 조인트면 ③에서 맞춘다고 안내."""
        top = getattr(hier, "top_node", None)
        if not top:
            return
        want, got = self._up_axis(), getattr(hier, "top_up_axis", "")
        name = top.split("|")[-1]
        try:
            is_joint = cmds.nodeType(top) == "joint"
        except Exception:  # noqa: BLE001
            is_joint = False
        if getattr(hier, "top_created", False):
            self._log(tr("업벡터 {p0}: 최상위 널 {p1}을 만들었습니다", p0=want, p1=name))
        elif is_joint:
            self._log(tr("업벡터 {p0}: 최상위가 조인트({p1})입니다 — ③ 일반화에서 root 조인트에 적용됩니다", p0=want, p1=name))
        elif got != want:
            self._log(tr("업벡터: 기존 최상위 노드 {p0}의 업벡터가 {p1}입니다(선택 {p2}). 기존 노드는 바꾸지 않습니다",
                         p0=name, p1=got or tr("그 밖"), p2=want), level="경고")

    def _platform_hints(self, hier) -> dict:
        """①②가 이미 알아낸 정보를 엔진에 넘긴다 — Mixamo 감지/완료 판정,
        ①이 Hips를 Pelvis로 개명하므로 ③ 뒤 ①을 다시 돌릴 때 쓸 이름, 그리고
        Custom 감지용 "회전값이 남은 조인트 개수"(② Joint Orient 진단).

        회전값 개수는 지금 ①이 가리키는 root 밑의 조인트만 센다. ②의 분석
        결과(_detected)는 ①을 다시 눌러도 지워지지 않아서, 거르지 않으면
        이전에 분석한 다른 리그의 개수로 새 리그에 Custom이 잘못 뜬다."""
        pelvis = getattr(hier, "pelvis", None) or ""
        root = getattr(hier, "root", None) or ""
        local_rot_count = 0
        if root:
            _prefix = root + "|"
            try:
                local_rot_count = sum(
                    1 for jnt, _rot in self._scan_joint_orient()
                    if jnt.startswith(_prefix))
            except Exception:
                local_rot_count = 0
        # Custom 역할 기반 오리엔트용 — ② 컴포넌트(역할, 좌우, 조인트 순서).
        # 회전값 개수와 같은 이유로 지금 root 밑의 조인트만 넘긴다.
        components = []
        if root:
            _prefix = root + "|"
            for comp in getattr(self, "_detected", None) or []:
                js = [j for j in comp.joints if j == root or j.startswith(_prefix)]
                if not js:
                    continue
                components.append({
                    "type": comp.comp_type, "side": comp.side, "name": comp.name,
                    "notes": comp.notes or "",
                    "joints": [j.split("|")[-1] for j in js],
                    # 손가락의 Cup Bone 등 보조 뼈
                    "sub_joints": [j.split("|")[-1] for j in (getattr(comp, "sub_joints", None) or [])
                                   if j == root or j.startswith(_prefix)],
                })
        return {
            "is_mixamo": bool(getattr(hier, "is_mixamo", False)),
            "mixamo_done": bool(getattr(hier, "mixamo_orient_done", False)),
            "pelvis": pelvis.split("|")[-1] if pelvis else "",
            "local_rot_count": local_rot_count,
            "components": components,
            "up_axis": self._up_axis(),
        }

    def _on_platform_source_changed(self, *_args):
        """소스 콤보가 바뀌면 ③ 버튼 라벨을 그 플랫폼 이름으로 갱신."""
        label = self._platform_combo.currentText() or tr("플랫폼 리그")
        _is_game = self._platform_combo.currentData() == "game"
        if hasattr(self, "_game_row"):
            self._game_row.setVisible(_is_game and not self._platform_row.isHidden())
            if _is_game:
                label = self._game_combo.currentText() or label
        text = tr("③ {p0} 스켈레톤 일반화", p0=label)
        if getattr(self, "_platform_optional", False):
            text += tr(" (선택)")
        self.btn_platform_normalize.setText(text)

    def _on_platform_normalize(self):
        """③ 플랫폼 리그 일반화 버튼 핸들러. Mixamo 핸들러와 같은 이유로
        확인 다이얼로그를 두지 않는다(필수 단계라 "예/아니오"를 물으면
        선택 사항으로 오해할 수 있음). 끝나면 새
        root로 ① 계층 검사와 ② 컴포넌트 분석을 자동으로 다시 실행한다."""
        _hier = getattr(self, "_hier", None)
        scan_root = (
            _hier.root if (_hier and getattr(_hier, "root", None))
            else self.root_edit.text().strip()
        )
        if not scan_root:
            self._log(tr("최상위 조인트를 먼저 확인해 주십시오(① 계층 검사)."))
            return
        # 이미 일반화된 리그는 다시 실행하지 않는다 — 뼈대를 새로 만들어서
        # CTRL Build 연결이 끊기고, 리네임 전 이름을 쓰는 오리엔트 규칙
        # 일부가 조용히 건너뛰어진다. 버튼은 남기고 안내만 한다.
        _hints = self._platform_hints(_hier)
        try:
            _info = _rign.detect_platform(scan_root, _hints)
        except Exception:
            _info = None
        if _info is not None and _info.done:
            self._log(
                tr("이미 {p0} 일반화가 끝난 스켈레톤이라 다시 실행하지 않습니다. 다시 실행하면 뼈대를 새로 만들어 CTRL Build 연결이 끊어집니다.", p0=_info.label), level="경고")
            return
        profile_id = self._platform_combo.currentData()
        if not profile_id:
            self._log(tr("플랫폼 리그 소스를 선택해 주십시오."), level="경고")
            return
        if profile_id == "game":
            from ..core.game_assets import scene as _game_scene
            if not _game_scene.already_cleaned(scan_root):
                _gkey = self._game_combo.currentData()
                _new = _game_scene.prepare(scan_root, self._log, game=_gkey)
                if not _new:
                    self._log(tr("이 스켈레톤에서 {p0} 정리를 할 수 없습니다 — 게임 선택을 확인해 주십시오.",
                                 p0=self._game_combo.currentText()), level="오류")
                    return
                self.root_edit.setText(_new)
                self._on_check_hierarchy()
                self._on_scan()
                if getattr(self, "_game_retry", False):
                    return
                self._game_retry = True
                try:
                    self._on_platform_normalize()
                finally:
                    self._game_retry = False
                return
        # 선택 사항(오리엔트 클리어)에서 Custom을 고른 경우 — 실행 함수의 조건 재검사(Custom = 회전값 있음)를
        # 통과시킨다. 확인 창은 두지 않는다(필수 단계와 같은 흐름).
        if getattr(self, "_platform_optional", False) and _info is None and profile_id == "custom":
            _hints = dict(_hints, custom_optional=True)

        try:
            result = _rign.run_normalization(
                scan_root, profile_id, log=self._log,
                analyzer=self._analyzer, hints=_hints)
        except Exception as e:
            self._log(tr("플랫폼 리그 일반화 오류: {p0}", p0=e), level="오류")
            return
        # 바인드 포즈가 틀어져 멈춘 경우(상위 뼈를 지우거나 옮겨서 생기는
        # 어긋남 등): 어긋난 양을 보여주고, 확인을 받으면
        # 지금 위치를 바인드로 인정한 뒤 정규화를 바로 다시 실행한다. 자세를
        # 잡아둔 상태일 수도 있어서 묻지 않고 고치지는 않는다(기본값 "아니요").
        _bind_issues = getattr(result, "bind_issues", None) or []
        if not result.ok and _bind_issues and self._ask_accept_current_bind(_bind_issues):
            _n = _rign.accept_current_as_bind(_bind_issues, log=self._log)
            self._log(
                tr("바인드 포즈 업데이트 — 스킨 기록 {p0}개를 지금 위치로 갱신했습니다. 뼈와 메쉬는 지금 보이는 모양 그대로입니다(실행 취소로 되돌릴 수 있습니다). 정규화를 다시 실행합니다.", p0=_n), level="경고")
            try:
                result = _rign.run_normalization(
                    scan_root, profile_id, log=self._log,
                    analyzer=self._analyzer, hints=_hints)
            except Exception as e:
                self._log(tr("플랫폼 리그 일반화 오류: {p0}", p0=e), level="오류")
                return
        if not result.ok:
            if getattr(result, "notice", False):
                self._log(result.reason, level="경고")
            else:
                self._log(tr("플랫폼 리그 일반화 실패: {p0}", p0=result.reason), level="오류")
            return

        # 일반화로 스켈레톤이 바뀌었으니 ①②를 다시 한다(저장돼 있던 계층
        # 검사 결과의 경로가 무효해짐). 다시 들어갈 이름이 있으면 입력칸을
        # 바꾼다 — Tripo는 새 root, Mixamo는 ①이 개명한 Pelvis.
        if result.new_root:
            self.root_edit.setText(result.new_root)
        self._on_check_hierarchy()
        self._on_scan()
        # 1차 단계만 끝난 플랫폼(3ds Max Biped: 이름 정리) — 새 이름으로 ①②를 다시 했으니
        # 그 분석 결과로 ③을 한 번 더(2차는 rerun을 돌려주지 않으므로 한 번만 돈다)
        if getattr(result, "rerun", False):
            self._on_platform_normalize()

    @staticmethod
    def _mark_ghost_twist_section(tsec, comp_tw) -> bool:
        """트위스트 뼈가 전부 스킨 웨이트가 없으면(유령) 섹션을 회색 처리하고
        헤더에 주황색 안내. 빌드에서도 트위스트가 없는
        구조로 간다. 아래팔 롤 줄은 따로 활성 그대로 둔다. 유령이면 True."""
        if not comp_tw.joints or any(joint_has_skin_weights(j) for j in comp_tw.joints):
            return False
        tsec.title_lbl.setStyleSheet(
            "font-weight:bold;font-size:12px;background:transparent;color:#666;")
        tsec.dot.setStyleSheet("color:#555;font-size:10px;")
        tsec.chk.setEnabled(False)
        if tsec._offset_spin is not None:
            tsec._offset_spin.setEnabled(False)
        _note = QtWidgets.QLabel(tr("스킨 페인트 없음 — 트위스트 없는 구조로 빌드"))
        _note.setStyleSheet("color:#e0a040;font-size:11px;background:transparent;")
        _note.setToolTip(tr("이 트위스트 뼈들에 스킨 웨이트가 없어 빌드에서 무시됩니다. "
                         "웨이트를 칠한 뒤 다시 분석하면 트위스트 구조로 빌드됩니다"))
        _hl = tsec.header.layout()
        _hl.insertWidget(max(0, _hl.indexOf(tsec.arrow)), _note)
        return True

    @staticmethod
    def _mark_ghost_twist_row(short, label, spin):
        """스킨 웨이트가 없는 트위스트 뼈(유령) 줄을 비활성으로 — 빌드에서도
        없는 것으로 친다. 유령이면 True."""
        if joint_has_skin_weights(short):
            return False
        spin.setEnabled(False)
        label.setStyleSheet("color:#555;font-size:11px;")
        tip = tr("{p0}에 스킨 웨이트가 없어 무시됩니다(트위스트가 없는 것으로 빌드)", p0=short)
        label.setToolTip(tip)
        spin.setToolTip(tip)
        return True

    def _ask_accept_current_bind(self, issues) -> bool:
        """바인드 포즈가 틀어진 뼈와 양을 보여주고 "지금 위치를 바인드로 쓸지"
        묻는다. 문구는 짧게(자세한 설명은 로그), 기본값은 "아니요"."""
        per = {}
        for it in issues:
            k = it["joint"].split("|")[-1]
            e = per.setdefault(k, [0.0, 0.0])
            e[0], e[1] = max(e[0], it["move"]), max(e[1], it["rot"])
        lines = [tr("{p0}: 이동 {p1:.3f}, 회전 {p2:.2f}도", p0=k, p1=m, p2=r) for k, (m, r) in list(per.items())[:8]]
        if len(per) > 8:
            lines.append(tr("외 {p0}개", p0=len(per) - 8))
        reply = QtWidgets.QMessageBox.question(
            self, tr("바인드 포즈"),
            tr("바인드 포즈가 틀어진 뼈:\n") + "\n".join(lines) +
            tr("\n\n지금 위치를 바인드로 사용하시겠습니까?"),
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            QtWidgets.QMessageBox.No)
        return reply == QtWidgets.QMessageBox.Yes

    def _select_joint_in_maya(self, jnt_name: str):
        """Joint Orient/Preferred Angle 진단 리스트에서 항목을 클릭하면
        해당 조인트를 Maya에서 선택만 한다(수정은 안 함 — 확인하러
        가기 편하게 하는 용도)."""
        try:
            import maya.cmds as cmds
            if cmds.objExists(jnt_name):
                cmds.select(jnt_name, replace=True)
            else:
                self._log(tr("선택 실패 — 씬에 없음: {p0}", p0=jnt_name))
        except ImportError:
            pass

    def _refresh_count_label(self):
        """계층 구조 상태 문구(self._lineage_status_text)와 감지 개수를
        한 줄로 조합해서 count_lbl에 표시한다. 계층 검사/컴포넌트
        분석을 아직 안 한 상태와, 진짜로 0개가 나온 상태를 헷갈리지
        않도록 self._scan_done 플래그로 구분한다."""
        status = getattr(self, "_lineage_status_text", "") or tr("계층 검사 전")
        if getattr(self, "_scan_done", False):
            n = len(getattr(self, "_detected", []) or [])
            count_part = tr("감지 : {p0}개", p0=n)
        else:
            count_part = tr("컴포넌트 분석 전")
        self.count_lbl.setText(f"{status}   ·   {count_part}")

    def _update_hier_ui(self, result):
        # Plugin Setting 탭의 "계층 네이밍 방식" 섹션이 나중에(탭
        # 전환 시) 이 결과를 다시 참조해야 해서, 매개변수로만 받고
        # 끝내지 않고 인스턴스 변수에 저장해둔다.
        self._last_hierarchy_result = result
        self._hier_grp.setVisible(True)  # 계층 검사가 실행됐으니 이제부터 계속 보임
        data = {"root":(result.root,result.root_exists),
                "cog":(result.cog,result.cog_exists),
                "pelvis":(result.pelvis,result.pelvis_exists)}
        for key,(jnt,exists) in data.items():
            row = self._hier_rows[key]
            if exists and jnt:
                row["status"].setText("●")
                row["status"].setStyleSheet(f"color:{_HIER_OK};font-size:13px;")
                row["name"].setStyleSheet(f"color:{_HIER_OK};")
                # Root가 null일 때만 짧은 이름으로 — COG/Pelvis, 그리고
                # Root가 joint일 때는 풀패스를 그대로 유지한다.
                _show_short = (key == "root" and result.root_is_null)
                row["edit"].setText(jnt.split("|")[-1] if _show_short else jnt)
                row["edit"].setStyleSheet(
                    f"QLineEdit{{background:#1a2a1a;border:1px solid #2a4a2a;"
                    f"border-radius:3px;padding:2px 5px;color:{_HIER_OK};}}")
                row["chk"].setChecked(True)
            else:
                row["status"].setText("○")
                row["status"].setStyleSheet(f"color:{_HIER_NO};font-size:13px;")
                row["name"].setStyleSheet(f"color:{_HIER_NO};")
                row["edit"].setText("")
                row["edit"].setStyleSheet(
                    "QLineEdit{background:#1a1a1a;border:1px solid #2a2a2a;"
                    "border-radius:3px;padding:2px 5px;color:#555;}")
                row["chk"].setChecked(False)

        # ── 여기부터 오늘 새로 추가한 구조 기반 필드 반영. 위의
        # 이름 기반 로직은 하나도 안 건드리고 그 뒤에 이어붙인다.

        # GlobalScale 연결 대상 행
        gs = self._hier_gs_row
        if result.global_scale_target:
            gs["dot"].setText("●")
            gs["dot"].setStyleSheet(f"color:{_HIER_OK};font-size:13px;")
            gs["name"].setStyleSheet(f"color:{_HIER_OK};")
            gs["edit"].setText(result.global_scale_target.split("|")[-1])
            gs["edit"].setStyleSheet(
                f"QLineEdit{{background:#1a2a1a;border:1px solid #2a4a2a;"
                f"border-radius:3px;padding:2px 5px;color:{_HIER_OK};}}")
            if result.global_scale_target_locked:
                gs["edit"].setToolTip(
                    tr("⚠ 이 노드의 scale이 잠겨있어 연결을 건너뜁니다.\n"
                    "빌드 후 수동으로 연결해 주십시오."))
            elif result.global_scale_target_is_root:
                gs["edit"].setToolTip(tr("Root 자신이 GlobalScale 연결 대상입니다(별도 null 없음)."))
            else:
                gs["edit"].setToolTip("")
        else:
            gs["dot"].setText("○")
            gs["dot"].setStyleSheet(f"color:{_HIER_NO};font-size:13px;")
            gs["name"].setStyleSheet(f"color:{_HIER_NO};")
            if not getattr(result, "global_scale_on", True):
                gs["edit"].setText(tr("사용 안 함"))
                gs["edit"].setToolTip(tr("Plugin Setting에서 글로벌 스케일을 껐습니다 — "
                                      "GlobalScale 널 없이 루트 뼈가 최상위입니다"))
            else:
                gs["edit"].setText("")
                gs["edit"].setToolTip("")

        # Root 타입(Joint/Null) — 별도 위젯이 아니라 툴팁으로
        root_row = self._hier_rows["root"]
        if result.root_exists:
            root_row["edit"].setToolTip(
                tr("타입: Null") if result.root_is_null else tr("타입: Joint"))
        else:
            root_row["edit"].setToolTip("")

        # 계층 구조 상태 문구 + COG/Pelvis 행 가시성 — 순수 구조 기반
        # 감지 결과(이름 무관)를 반영한다. 이 문구는 더 이상 박스
        # 제목이 아니라, 아래 "감지 : N개" 줄이랑 합쳐서 한 줄로
        # 보여준다(self._lineage_status_text에 저장해두고 count_lbl
        # 갱신 시점에 같이 조합).
        cog_row = self._hier_rows["cog"]
        pelvis_row = self._hier_rows["pelvis"]
        if result.lineage_detected:
            if result.has_cog and not result.root_cog_same_node:
                self._lineage_status_text = tr("자동 감지됨: 애니메이션용 — COG 있음")
                for w in ("status", "name", "edit"):
                    cog_row[w].setVisible(True)
            elif result.has_cog and result.root_cog_same_node:
                # spine의 부모(=COG 역할)가 별도 노드가 아니라 지금
                # 검사 중인 최상위 조인트 자기 자신인 경우 — 아래에
                # "빈 COG 행"을 따로 보여주면 오히려 혼란스러우니
                # (있다고 표시되는데 내용이 비어있는 모순 상태), COG
                # 행은 숨기고 Root 쪽에 겸함 안내만 남긴다.
                self._lineage_status_text = (
                    tr("자동 감지됨: 애니메이션용 — COG 있음, "
                    "최상위 조인트가 COG 역할 겸함"))
                for w in ("status", "name", "edit"):
                    cog_row[w].setVisible(False)
                _existing_tip = root_row["edit"].toolTip()
                _cog_note = tr("COG 역할을 겸합니다.")
                root_row["edit"].setToolTip(
                    f"{_existing_tip}\n{_cog_note}" if _existing_tip else _cog_note)
            else:
                self._lineage_status_text = tr("자동 감지됨: 바이패드 — COG 없음")
                for w in ("status", "name", "edit"):
                    cog_row[w].setVisible(False)

            if result.root_pelvis_same_node:
                for w in ("status", "name", "edit"):
                    pelvis_row[w].setVisible(False)
                _existing_tip = root_row["edit"].toolTip()
                _merge_note = tr("Pelvis 역할을 겸합니다.")
                root_row["edit"].setToolTip(
                    f"{_existing_tip}\n{_merge_note}" if _existing_tip else _merge_note)
            else:
                for w in ("status", "name", "edit"):
                    pelvis_row[w].setVisible(True)

            # Mixamo 표준 리그 감지 — 세 분기(COG 있음/겸함/바이패드)
            # 전부에 공통으로 붙는 접미사라, 각 분기 안에 따로 넣지
            # 않고 블록 끝에서 한 번에 처리한다.
            if getattr(result, "is_mixamo", False):
                self._lineage_status_text += tr(" · Mixamo 리그 감지됨")
        else:
            # 구조 감지가 안 된 상태(thigh/spine을 못 찾음 등)는 기존
            # 3단 고정 표기로 안전하게 폴백한다.
            self._lineage_status_text = ""
            for w in ("status", "name", "edit"):
                cog_row[w].setVisible(True)
                pelvis_row[w].setVisible(True)

        self._refresh_count_label()

    def _read_hier_from_ui(self):
        r = self._hier or HierarchyCheckResult()
        for key in ("root", "cog", "pelvis"):
            row = self._hier_rows[key]
            if key == "root" and getattr(r, "root", None) and r.root_exists:
                # Root가 null일 때는 화면에 짧은 이름만 표시하도록
                # 되어 있어서, 화면 텍스트를 그대로 읽으면 check_hierarchy
                # 가 계산해둔 정확한 풀패스가 짧은 이름으로 덮어써진다
                # (예: "|root" → "root"). COG/Pelvis는 항상 풀패스로
                # 표시되니 화면 텍스트를 그대로 읽어도 안전하지만,
                # root만은 self._hier.root(이미 정확한 값)를 그대로
                # 신뢰하고 화면 텍스트로 덮어쓰지 않는다.
                setattr(r, "use_root", row["chk"].isChecked())
                continue
            jnt = row["edit"].text().strip() or None
            setattr(r, key, jnt)
            setattr(r, f"{key}_exists", bool(jnt))
            setattr(r, f"use_{key}", row["chk"].isChecked())
        return r

    def _on_scan(self):
        root = self.root_edit.text().strip()
        if not root: self._log(tr("최상위 조인트를 입력하거나 선택해 주십시오.")); return
        try:
            hier = self._read_hier_from_ui()
            # 사용자가 입력한 원본 텍스트(예: COG)가 아니라, 계층 검사가
            # 이미 승격시켜둔 진짜 Root(hier.root)를 순회 시작점으로
            # 써야 한다 — 안 그러면 COG부터 순회가 시작돼서 그 위의
            # 진짜 Root(null)가 트리 순회에서 아예 빠지고, 컴포넌트
            # 목록에서 Root가 누락된다.
            scan_root = hier.root if (hier and hier.root) else root

            # Mixamo 표준 리그 감지 시, 컴포넌트 분석 전에 먼저
            # 키 데이터 정리 → 실제 리네이밍 순서로 실행한다.
            # Mixamo 캐릭터는 보통 0/1프레임에 애니메이션 키가 이미
            # 심어져 있어서, 이후 단계가 정적인 바인드 포즈를
            # 기준으로 정확히 동작하려면 먼저 지워야 한다(반드시 Mixamo 분기 전용, 일반 스켈레톤엔
            # 적용 안 함). Hips는 건드리지 않는다(역할 개념상
            # Pelvis로 취급하되 이름표는 유지) — 그래서 hier.root/
            # hier.pelvis가 가리키는 노드는 안 바뀌니, 계층 검사를
            # 다시 할 필요가 없다.
            if getattr(hier, "is_mixamo", False):
                _cleared_n = self._analyzer.clear_mixamo_keys(scan_root)
                self._log(tr("Mixamo 리그 감지 — {p0}개 조인트 키 데이터 정리", p0=_cleared_n))
                _renamed_n = self._analyzer.rename_mixamo_rig(scan_root)
                self._log(tr("Mixamo 리그 감지 — {p0}개 조인트 리네이밍", p0=_renamed_n))

            # 게임 에셋(① 정리 때 Root에 남긴 표시) — 트위스트 가지째 · 얼굴 컨트롤 없음 · 메쉬 붙은 프랍.
            # 분석기는 창과 함께 계속 쓰이므로 다른 리그로 바꿔도 남지 않게 매번 다시 정한다.
            from ..core.game_assets import scene as _game_scene
            _gm = _game_scene.markers(scan_root)
            self._analyzer.twist_tree = bool(_gm and _gm["twist_tree"])
            self._analyzer.no_ctrl_roots = tuple(_gm["no_ctrl_roots"]) if _gm else ()
            self._analyzer.prop_names = set(_gm["prop_names"]) if _gm else set()
            self._detected = self._analyzer.analyze_from_root(scan_root, hier)
            self._refresh_list()
            self._log(tr("분석 완료 — {p0}개 컴포넌트 감지", p0=len(self._detected)))
            self._rebuild_ctrl_sections()
        except Exception as e:
            self._log(tr("분석 오류: {p0}", p0=e))
            self._refresh_analysis_placeholders()

    @staticmethod
    def _strip_bone_suffix(name: str) -> str:
        """표시용 이름 끝의 "_bone" 접미사만 떼어낸다(예:
        "GlobalScale_bone" → "GlobalScale"). root_cog_same_node
        특수 케이스에서 실제 조인트 이름을 컴포넌트 리스트에
        노출할 때, "_bone"처럼 내부 관례로 붙는 접미사까지 그대로
        보여주면 불필요하게 지저분해서 여기서 정리한다."""
        if name.lower().endswith("_bone"):
            return name[:-5]
        return name

    # ════════════════════════════════════════════════
    #  컴포넌트 표시 이름 관련 함수 4개 — 절대 서로 헷갈리면 안 됨
    # ════════════════════════════════════════════════
    #
    # ⚠ 오늘(계층 네이밍 방식 작업 중) 가장 크게 터진 버그가 바로 이
    # 지점이었다 — _get_display_name()을 "표시용으로 예쁘게" 고쳤다가,
    # CTRL Build 탭 전체(Sub Ctrl 토글, 셰이프 기본값, 정렬 옵션)가
    # 조용히 다 깨졌었다. 아래 구분을 절대 어기지 말 것.
    #
    #   _get_display_name(comp)
    #       → CTRL Build 탭의 Root/COG/Pelvis 섹션 라우팅이 직접
    #         의존하는 함수(disp in ("Root","COG"), key=f"root_{disp}"
    #         등 리터럴 문자열 비교). 항상 고정된 "Root"/"COG"/
    #         "Pelvis"만 반환해야 한다. **이 함수를 표시 목적으로
    #         손대지 말 것** — 대신 아래 _for_list 버전을 새로 쓸 것.
    #
    #   _get_display_name_for_list(comp)
    #       → Skeleton Analyzer 리스트/리포트 전용. 위 함수를 감싸되,
    #         특수 케이스(root_cog_same_node 등)에서만 실제 조인트
    #         이름을 보여준다. CTRL Build 탭은 절대 이 함수를 안 씀.
    #
    #   _get_display_tag(comp, disp)
    #       → 위 두 함수 중 하나가 반환한 disp를 받아서, 대괄호 안에
    #         들어갈 부가 설명(태그)을 만든다. disp가 "Root"/"COG"
    #         리터럴이 아니라 실제 조인트 이름이어도(특수 케이스)
    #         스스로 다시 판정하도록 되어 있어 안전하다.
    #
    #   _get_ctrl_build_ui_label(comp, disp)
    #       → CTRL Build 탭의 ToggleSection *제목 텍스트만* 별도로
    #         계산(Master-root 방식일 때 "Master"/"root" 등으로 표시).
    #         disp 자체(라우팅용 원본)는 절대 안 바꾸고 반환값만 쓴다.
    #
    # 요약: "disp"라는 변수/반환값이 등장하면, 그게 CTRL Build
    # 라우팅에 쓰이는 원본인지, 화면 표시용으로 가공된 것인지 항상
    # 구분해서 볼 것.

    def _get_display_tag(self, comp, disp: str = None) -> str:
        """리스트/리포트 대괄호 안에 들어갈 태그. Root/COG/Pelvis는
        comp_type이 셋 다 "root"로 같아서 그대로 쓰면 구분이 안 되니,
        여기서 정확한 태그로 바꿔서 반환한다. 화면 컴포넌트 리스트와
        리포트 export가 이 헬퍼 하나를 공유한다."""
        # 특수 케이스(root_cog_same_node/root_pelvis_same_node) —
        # _get_display_name과 동일한 판정. 이 경우 바깥 라벨이 이미
        # 실제 조인트 이름으로 바뀌므로, 대괄호 안도 "Root"/"COG"/
        # "Pelvis" 고정 매칭이 아니라 똑같이 실제 조인트 이름을
        # 넣는다(형식: 이름[이름]).
        if comp.comp_type == "root":
            if (self._is_special_root_case()
                    and comp.notes in ("", "COG", "pelvis")
                    and comp.joints):
                return self._strip_bone_suffix(comp.joints[0].split("|")[-1])

        if disp is None:
            disp = self._get_display_name(comp)
        if disp == "Root":
            return "root"
        if disp == "COG":
            return "Center Of Gravity"
        if disp == "Pelvis":
            return "pelvis"
        if comp.comp_type == "extra":
            return "addbone"
        if comp.comp_type == "prop":
            return "prop"
        if comp.comp_type == "excluded":
            return comp.notes or "excluded"
        if comp.comp_type == "end_bone":
            return comp.notes or "end bone"
        if comp.comp_type == "limb" and comp.name == "clavicle":
            return "clavicle"
        return comp.comp_type

    def _get_display_name(self, comp) -> str:
        # 주의: 이 함수는 CTRL Build 탭의 Root/COG/Pelvis 섹션 생성
        # 로직(_make_ctrl_build_tab)이 disp in ("Root","COG")/
        # disp == "Pelvis" 같은 리터럴 문자열 비교로 직접 라우팅에
        # 쓰고 있어서, 항상 고정된 "Root"/"COG"/"Pelvis"를 반환해야
        # 한다 — 여기서 실제 조인트 이름을 반환하도록 바꾸면 그
        # 라우팅이 전부 깨진다(Sub Ctrl 토글/정렬 옵션/셰이프 기본값이
        # 다 빠지고 일반 컴포넌트처럼 취급됨). "이름은 root인데 구조는
        # COG"인 특수 케이스에서 실제 조인트 이름을 보여주고 싶으면,
        # 이 함수를 건드리지 말고 _get_display_name_for_list()(표시
        # 전용, Skeleton Analyzer 리스트/리포트에서만 사용)를 쓴다.
        if comp.comp_type == "root":
            if comp.notes == "COG":    return "COG"
            if comp.notes == "pelvis": return "Pelvis"
            return "Root"
        if comp.comp_type == "extra":
            return f"Addbone_{comp.name}"
        if comp.comp_type == "prop":
            return f"Prop_{comp.name}"
        if comp.comp_type == "excluded":
            return tr("제외됨")
        if comp.comp_type == "end_bone":
            return "End_Bone"
        if comp.comp_type == "spine":
            return "Spine"
        if comp.comp_type == "head":
            return "Head/Neck"
        if comp.comp_type == "corrective":
            # comp.name에는 본래 본 이름 전체(예: L_L_Elbow_ShareBone처럼
            # side 접두사가 이미 포함된 경우가 많음)가 그대로 들어있어,
            # comp.prefix(f"{side}_{name}")를 그대로 쓰면 side가 중복
            # 표시된다. 본 이름에서 side 접두사/접미사를 제거한 뒤
            # "{side}_CorrectiveJoint_{본래이름}" 형태로 재구성한다.
            # side 표기가 두 번 이상 겹쳐 있는 경우(L_L_Elbow...)도
            # 있어, 더 이상 지울 게 없을 때까지 반복 적용한다.
            side_strip_re = re.compile(
                r"(?i)^(l|r|left|right)[_.]?|[_.]?(l|r|left|right)$"
            )
            raw_name = comp.name
            while True:
                stripped = side_strip_re.sub("", raw_name)
                if stripped == raw_name:
                    break
                raw_name = stripped
            return f"{comp.side}_CorrectiveJoint_{raw_name}"
        if comp.comp_type == "bend":
            return f"{comp.side}_Bend"
        if comp.comp_type == "twist":
            return f"{comp.side}_Twist"
        return comp.prefix

    def _get_display_name_for_list(self, comp) -> str:
        """Skeleton Analyzer의 컴포넌트 리스트/리포트 export 전용
        표시 이름. _get_display_name()을 그대로 감싸되, "이름은
        root인데 구조는 COG/Pelvis"인 특수 케이스에서만 고정 라벨
        대신 실제 조인트 이름을 보여준다 — CTRL Build 탭 라우팅에
        쓰이는 _get_display_name() 자체는 절대 건드리지 않는다(그쪽은
        "Root"/"COG"/"Pelvis" 리터럴에 의존하므로)."""
        if comp.comp_type == "root":
            if (self._is_special_root_case()
                    and comp.notes in ("", "COG", "pelvis")
                    and comp.joints):
                return self._strip_bone_suffix(comp.joints[0].split("|")[-1])
        return self._get_display_name(comp)

    def _is_special_root_case(self, hier=None) -> bool:
        """계층 검사 결과가 "이름은 root인데 구조는 COG(또는 Pelvis)
        를 겸하는" 특수 케이스인지 판정한다. root_cog_same_node랑
        root_pelvis_same_node 둘 다 여기서 함께 처리한다 — 두
        케이스는 이후 처리 방식(Master-root 강제, GlobalScale_bone
        위치에 tier1 컴포넌트 추가 생성, 표시 라벨 등)이 완전히
        동일해서, 판정을 한 곳으로 모아 중복을 없앤다. 이후 새로운
        "이름-구조 불일치" 케이스가 추가되더라도 이 함수 하나만
        확장하면 된다.

        hier를 안 넘기면 self._last_hierarchy_result를 쓴다."""
        if hier is None:
            hier = getattr(self, "_last_hierarchy_result", None)
        if hier is None:
            return False
        return (
            (getattr(hier, "root_cog_same_node", False)
             or getattr(hier, "root_pelvis_same_node", False))
            and bool(getattr(hier, "global_scale_target", None))
            and not getattr(hier, "global_scale_target_is_root", False)
        )

    def _is_master_root_active(self) -> bool:
        """지금 이 순간 Master-root 계층 네이밍 방식이 적용되는지
        판정한다. 사용자가 Plugin Setting에서 직접 고른 경우
        (self._hierarchy_naming_choice == "master_root")뿐 아니라,
        _is_special_root_case()로 강제되는 경우도 포함한다 — 이
        판정은 Plugin Setting 탭 방문 여부와 무관하게 즉시 반영되어야
        해서(빌드 시작 직전 강제 로직과 동일한 조건), 두 신호를 모두
        확인한다."""
        if getattr(self, "_hierarchy_naming_choice", None) == "master_root":
            return True
        return self._is_special_root_case()

    def _get_ctrl_build_ui_label(self, comp, disp: str) -> str:
        """CTRL Build 탭의 ToggleSection 제목에 실제로 표시되는
        텍스트만 별도로 계산한다. disp(라우팅용 — key 조합, "Root"/
        "COG" 리터럴 비교 등에 쓰임)는 이 함수 안에서도 절대 안
        바꾸고 그대로 반환에만 관여한다 — 화면 표시만 Master-root
        방식에서 "Master"/"root"로 바뀌고, 그 외의 모든 내부 로직
        (key, 셰이프 기본값, Sub Ctrl 토글 등)은 여전히 disp 원본
        기준으로 그대로 동작한다.

        Master-root가 아닐 때(root-COG/root-pelvis)는 손대지 않고
        disp를 그대로 반환한다."""
        if disp not in ("Root", "COG", "Pelvis"):
            return disp
        if not self._is_master_root_active():
            return disp
        if comp.notes == "":
            return "Master"
        if comp.notes == "COG":
            return "root"
        if comp.notes == "pelvis":
            # 3단계 구조(COG가 진짜 따로 있음)면 Pelvis는 그대로 —
            # A안(ctrl_builder.py의 _is_pelvis_in_3tier와 동일한
            # 원칙, has_cog 필드를 Skeleton Analyzer 결과에서 그대로
            # 재사용해서 판단 로직을 이중으로 만들지 않는다).
            #
            # root-pelvis + "COG 옵션"(빌려온 COG)도 같은 원리로
            # 취급한다 — 사용자가 이 체크박스를 실제로 켰을 때만
            # Pelvis가 "root"(tier2)로 흡수되고, 꺼져 있으면(기본은
            # On이지만 사용자가 끌 수 있음) Pelvis는 그대로 "Pelvis"
            # 로 남는다. 이 체크박스 상태를 안 보고 has_cog만 보면,
            # 옵션을 꺼도 라벨이 계속 "root"로 남아 "Pelvis CTRL이
            # 안 만들어지는 것처럼" 보이는 문제가 있었다(실제로 겪은 문제).
            _hier = getattr(self, "_last_hierarchy_result", None)
            has_cog = bool(getattr(_hier, "has_cog", False)) if _hier else False
            _cog_opt_chk = getattr(self, "_pelvis_cog_option_check", None)
            _borrowed_cog_on = bool(_cog_opt_chk and _cog_opt_chk.isChecked())
            return "root" if (not has_cog and _borrowed_cog_on) else "Pelvis"
        return disp

    def _get_ctrl_build_suffix_note(self, comp, disp: str = None) -> str:
        """Skeleton Analyzer 컴포넌트 리스트/리포트에서, "이 항목이
        Master-root 방식일 때 실제로 어떤 이름의 컨트롤러로 만들어질
        지"를 부연 설명으로 붙일 때 쓴다. 새 판정 로직을 따로 만들지
        않고 _get_ctrl_build_ui_label()을 그대로 재사용해서, 실제
        CTRL Build 탭 라벨이랑 항상 정확히 일치하게 유지한다.

        주의: disp 매개변수는 참고용일 뿐 실제 판단엔 안 쓴다 —
        root_cog_same_node 특수 케이스에서는 disp가 이미 실제 조인트
        이름("GlobalScale" 등)으로 바뀌어 있어서, 그걸로 "Root"/
        "COG"/"Pelvis" 리터럴 비교를 하면 항상 실패해 부연 설명이
        안 붙는 버그가 있었다. 그래서 카테고리 판정은 매번
        self._get_display_name(comp)(항상 고정 리터럴 반환)으로
        새로 조회해서, 표시 형태와 무관하게 항상 정확히 동작하게
        한다.

        root-COG/root-pelvis 방식이거나(변화 없음), Master-root라도
        이름이 원래 라벨이랑 같으면(3단계 구조의 Pelvis처럼, A안에
        따라 안 바뀌는 경우) 빈 문자열을 반환한다."""
        if comp.comp_type != "root":
            return ""
        _category_disp = self._get_display_name(comp)  # 항상 Root/COG/Pelvis
        ctrl_label = self._get_ctrl_build_ui_label(comp, _category_disp)
        if ctrl_label == _category_disp:
            return ""
        return tr(" — {p0} CTRL 생성지점", p0=ctrl_label)

    def _refresh_list(self):
        self._scan_done = True  # 컴포넌트 분석이 실행됐으니 "0개"도 진짜 결과로 표시
        self._btn_export.setVisible(True)
        try: self.comp_list.itemChanged.disconnect()
        except RuntimeError: pass
        self.comp_list.blockSignals(True)
        self.comp_list.clear()
        self.joint_list.clear()
        for comp in self._detected:
            color = _get_row_color(comp)
            disp  = self._get_display_name_for_list(comp)
            row_w = QtWidgets.QWidget()
            row_w.setStyleSheet("background:transparent;")
            row_h = QtWidgets.QHBoxLayout(row_w)
            row_h.setContentsMargins(6,1,6,1); row_h.setSpacing(8)
            # 체크박스는 화면에서 뺀다 — 이 값(comp.enabled)은 Ctrl
            # Builder 탭의 각 컴포넌트 토글이 이미 제어하고 있어서,
            # 여기서 또 껐다 켰다 하면 두 군데가 따로 놀 위험이 있다.
            # 위젯 자체는 만들어서 항상 체크된 채로 갖고 있는다 —
            # comp.enabled는 detect 시점 기본값(True) 그대로 둔다.
            chk = QtWidgets.QCheckBox(); chk.setChecked(comp.enabled); chk.setFixedWidth(18)
            chk.stateChanged.connect(lambda s,c=comp: setattr(c,"enabled",bool(s)))
            total_count = len(comp.joints) + len(getattr(comp, "sub_joints", None) or [])
            extra_warn = ""
            if comp.comp_type == "limb" and comp.name == "leg":
                # _BALL_PAT(^ball$)은 side 접미사가 없는 순수 이름만
                # 매칭하도록 앵커링되어 있어, 실제 본 이름(ball_l,
                # ball_r 등)에는 매칭되지 않는다(이전에 _FOOT_PAT/
                # _HAND_PAT에서 겪었던 것과 동일한 함정). 비교 전에
                # 끝의 side 접미사를 먼저 제거한다.
                _side_suffix_re = re.compile(
                    r"(?i)(?:[_.](l|r)|(left|right))$"
                )
                has_ball = any(
                    _BALL_PAT.match(
                        _side_suffix_re.sub("", j.split("|")[-1])
                    )
                    for j in comp.joints
                )
                has_toe = any(
                    _TOE_PAT.match(
                        _side_suffix_re.sub("", j.split("|")[-1])
                    )
                    for j in comp.joints
                )
                if not has_ball and not has_toe:
                    extra_warn = (
                        tr('<span style="color:#dd8855;font-size:10px;">  '
                        '⚠ ball/toe 본 모두 없음(IK Foot Operation 불가)</span>')
                    )
            _ctrl_note = self._get_ctrl_build_suffix_note(comp, disp)
            lbl = QtWidgets.QLabel(
                tr("<span style=\"color:{p0};font-weight:bold;\">{p1}</span><span style=\"color:#4a4a4a;\">  [{p2}]  {p3}개</span><span style=\"color:#6a9a6a;font-size:10px;\">{p4}</span>{p5}", p0=color, p1=disp, p2=self._get_display_tag(comp, disp), p3=total_count, p4=_ctrl_note, p5=extra_warn))
            lbl.setTextFormat(QtCore.Qt.RichText)
            lbl.setStyleSheet("background:transparent;")
            row_h.addWidget(lbl,1)
            item = QtWidgets.QListWidgetItem()
            item.setSizeHint(QtCore.QSize(0,32))
            self.comp_list.addItem(item)
            self.comp_list.setItemWidget(item, row_w)
        self._refresh_count_label()

        # extra(addbone)로 분류된 컴포넌트 중에서, 이름에 이미 인식된
        # 본체 카테고리(leg/arm/spine/head/neck/hand/foot) 키워드가
        # 포함된 것들을 "중복 요소"로 센다 — 예를 들어 addbone__Leg_R_B
        # 처럼, 이미 leg로 인식된 체인과 의미상 겹치는데도 별도의
        # addbone으로 빠져나온 경우다. 이런 중복이 많다는 건 본
        # 네이밍이 비정형적이라 리그 빌더가 체인을 정확히 하나로
        # 묶지 못했을 가능성을 시사한다(4족보행 캐릭터처럼 정상적인
        # 경우도 있을 수 있어, 이 경고가 항상 실제 문제를 의미하진
        # 않는다 — 그런 케이스를 구분하는 전용 옵션은 추후 추가할
        # 예정).
        # 다리/팔 등 "이름에 부위 키워드가 있는데 addbone으로 빠짐"만
        # 보면, foot_l_add/hand_l_weapon처럼 원래부터 별도 부착물인
        # 경우까지 전부 오탐으로 걸린다 — 핵심은 "그 부위(L/R leg,
        # L/R arm, spine, head)의 핵심 체인이 실제로 감지됐는지"다.
        # 이미 정상 감지됐다면, 이름에 키워드가 겹치는 addbone은
        # "새어나온 조각"이 아니라 그냥 정상적인 추가 부착물이다.
        _DUPLICATE_KEYWORDS = ("leg", "arm", "spine", "head", "neck", "hand", "foot")
        _leg_sides  = {c.side for c in self._detected
                       if c.comp_type == "limb" and c.name == "leg"}
        _arm_sides  = {c.side for c in self._detected
                       if c.comp_type == "limb" and c.name == "arm"}
        _spine_found = any(c.comp_type == "spine" for c in self._detected)
        _head_found  = any(c.comp_type == "head" for c in self._detected)

        def _is_genuine_duplicate(c):
            name = c.name.lower()
            if ("leg" in name or "foot" in name) and c.side in _leg_sides:
                return False
            if ("arm" in name or "hand" in name) and c.side in _arm_sides:
                return False
            if "spine" in name and _spine_found:
                return False
            if ("head" in name or "neck" in name) and _head_found:
                return False
            return any(kw in name for kw in _DUPLICATE_KEYWORDS)

        _duplicate_items = [
            c for c in self._detected
            if c.comp_type == "extra" and _is_genuine_duplicate(c)
        ]
        duplicate_count = len(_duplicate_items)
        if hasattr(self, "_naming_warn_lbl"):
            if duplicate_count >= 4:
                self._naming_warn_lbl.setText(
                    tr("⚠ Bone의 이름 관리가 필요합니다. Rig Builder가 비정상적으로 작동할 수 있습니다. (중복 요소 : {p0}개)", p0=duplicate_count)
                )
                # 어떤 항목이 걸렸는지 리스트에서 안 보여서 확인이
                # 안 되던 문제 — 실제 걸린 컴포넌트 이름들을 툴팁으로
                # 노출한다.
                self._naming_warn_lbl.setToolTip(
                    tr("중복으로 판단된 항목:\n")
                    + "\n".join(f"Addbone_{c.name}" for c in _duplicate_items)
                )
                self._naming_warn_lbl.setVisible(True)
            else:
                self._naming_warn_lbl.setVisible(False)

        self.comp_list.blockSignals(False)
        self._update_diag_boxes()

    def _scan_joint_orient(self):
        """감지된 전체 조인트(활성화된 컴포넌트 기준) 중, 로컬
        rotate 채널에 값이 남아있는 것들을 찾는다. 오리엔트로 안
        밀려있고 로컬에 남아있다는 뜻 — 자동 수정 없이 진단만.

        Returns: [(full_path, (rx, ry, rz)), ...]
        """
        try:
            import maya.cmds as cmds
        except ImportError:
            return []
        dirty = []
        seen = set()
        for comp in self._detected:
            if not comp.enabled:
                continue
            all_j = list(comp.joints) + list(getattr(comp, "sub_joints", None) or [])
            for jnt in all_j:
                if jnt in seen:
                    continue
                seen.add(jnt)
                if not cmds.objExists(jnt) or cmds.nodeType(jnt) != "joint":
                    continue
                try:
                    r = cmds.getAttr(f"{jnt}.rotate")[0]
                except Exception:
                    continue
                if any(abs(v) > 1e-4 for v in r):
                    dirty.append((jnt, r))
        return dirty

    def _scan_preferred_angle(self):
        """limb(Arm/Leg) 메인 체인(upperArm~hand, thigh~toe)에서
        preferredAngle이 정확히 한 채널에만 값이 있는지 확인한다.
        IK 솔버가 두 채널 이상에서 동시에 작동하면 정상적인 IK가
        아니라서, "0개(설정 안 됨)"와 "2개 이상(다축)" 둘 다 문제로
        본다. 트위스트/곁가지(twist, corrective)는 comp_type이
        달라서 이미 제외됨.

        Clavicle도 comp_type="limb"로 분류되지만(ctrl_builder에서
        팔 체인과 별도 취급되는 것과 같은 이유), IK 팔꿈치/무릎처럼
        preferredAngle이 의미를 갖는 관절이 아니라서 제외한다.

        Returns: [(full_path, "zero"|"multi", (px,py,pz)), ...]
        """
        try:
            import maya.cmds as cmds
        except ImportError:
            return []
        issues = []
        seen = set()
        for comp in self._detected:
            if not comp.enabled or comp.comp_type != "limb":
                continue
            if comp.name == "clavicle":
                continue
            for jnt in comp.joints:
                if jnt in seen:
                    continue
                seen.add(jnt)
                if not cmds.objExists(jnt) or cmds.nodeType(jnt) != "joint":
                    continue
                try:
                    pa = cmds.getAttr(f"{jnt}.preferredAngle")[0]
                except Exception:
                    continue
                nonzero = sum(1 for v in pa if abs(v) > 1e-4)
                if nonzero == 0:
                    issues.append((jnt, "zero", pa))
                elif nonzero >= 2:
                    issues.append((jnt, "multi", pa))
        return issues

    def _scan_preferred_angle_all(self):
        """_scan_preferred_angle()과 같은 대상(limb 메인 체인,
        clavicle 제외)을 검사하되, 문제 있는 것뿐 아니라 정상(1채널만
        값이 있는 것)인 것까지 전부 반환한다 — "클리어" 상태에서도
        "그래서 실제로 어디에 값이 들어갔는지" 펼쳐서 보여줄 때 쓴다.

        Returns: [(full_path, "ok"|"zero"|"multi", (px,py,pz)), ...]
        """
        try:
            import maya.cmds as cmds
        except ImportError:
            return []
        results = []
        seen = set()
        for comp in self._detected:
            if not comp.enabled or comp.comp_type != "limb":
                continue
            if comp.name == "clavicle":
                continue
            for jnt in comp.joints:
                if jnt in seen:
                    continue
                seen.add(jnt)
                if not cmds.objExists(jnt) or cmds.nodeType(jnt) != "joint":
                    continue
                try:
                    pa = cmds.getAttr(f"{jnt}.preferredAngle")[0]
                except Exception:
                    continue
                nonzero = sum(1 for v in pa if abs(v) > 1e-4)
                if nonzero == 0:
                    results.append((jnt, "zero", pa))
                elif nonzero >= 2:
                    results.append((jnt, "multi", pa))
                else:
                    results.append((jnt, "ok", pa))
        return results

    def _scan_inverse_scale(self):
        """감지된 전체 조인트(Joint Orient와 동일하게 전 범위)를 대상으로,
        .inverseScale에 부모 조인트로부터의 연결이 살아있는지 확인한다.
        Maya의 Segment Scale Compensate가 정상 동작하려면 이 연결이
        필요하고, 끊어져 있으면 부모 스케일 조정 시 자식이 이상하게
        늘어나는 문제가 생긴다.

        최상위(부모가 없는) 조인트는 원래 이 연결이 필요 없는 정상
        상태라 문제로 잡지 않는다 — 부모가 있는데 연결이 끊긴 경우만
        문제로 본다.

        Returns: [full_path, ...]
        """
        try:
            import maya.cmds as cmds
        except ImportError:
            return []
        issues = []
        seen = set()
        for comp in self._detected:
            if not comp.enabled:
                continue
            all_j = list(comp.joints) + list(getattr(comp, "sub_joints", None) or [])
            for jnt in all_j:
                if jnt in seen:
                    continue
                seen.add(jnt)
                if not cmds.objExists(jnt) or cmds.nodeType(jnt) != "joint":
                    continue
                parent = cmds.listRelatives(jnt, parent=True, fullPath=True)
                if not parent or cmds.nodeType(parent[0]) != "joint":
                    # 최상위(부모 없음) 또는 부모가 joint가 아닌 경우
                    # (예: GlobalScale_bone 같은 null 밑에 Root가 붙어있는
                    # 경우) 둘 다 inverseScale 연결이 없는 게 정상이다.
                    continue
                try:
                    conn = cmds.listConnections(
                        f"{jnt}.inverseScale", source=True, destination=False,
                        plugs=True) or []
                except Exception:
                    continue
                if not conn:
                    issues.append(jnt)
        return issues

    def _toggle_prefangle_detail(self):
        """"펼쳐서 결과보기" 버튼 핸들러 — Preferred Angle이 클리어
        상태일 때, 각 limb 조인트에 실제로 어떤 값이 들어갔는지
        펼쳐서/접어서 보여준다."""
        self._prefangle_expanded = not self._prefangle_expanded
        self._prefangle_expand_btn.setText(
            tr("접기 ▴") if self._prefangle_expanded else tr("펼쳐서 결과보기 ▾"))
        self._update_diag_boxes()

    def _update_diag_boxes(self):
        """Joint Orient / Preferred Angle 진단 박스를 최신 스캔
        결과로 채운다. ② 컴포넌트 분석이 끝난 직후 자동으로 호출됨.
        화면엔 짧은 이름만 표시하고(컴포넌트 리스트/조인트 체인과
        같은 톤), 클릭 선택용 풀패스는 UserRole에 저장해둔다.

        클리어 문구도 status_lbl(별도 라벨)이 아니라 리스트 안의
        아이템 하나로 넣는다 — 그러면 다른 항목들과 폰트 스타일
        (볼드, 32px)이 자동으로 통일된다.

        리스트 박스는 항상 보이되 높이만 바뀐다 — 클리어면 컴포넌트
        하나 크기(32px), 문제가 있으면 조인트 체인과 같은 높이(80px)
        로 고정하고, 그 안에서 항목이 넘치면 QListWidget이 기본으로
        스크롤바를 보여준다."""
        def _add_short(lst, full_path):
            item = QtWidgets.QListWidgetItem(full_path.split("|")[-1])
            item.setData(QtCore.Qt.UserRole, full_path)
            item.setSizeHint(QtCore.QSize(0, 32))
            lst.addItem(item)

        def _add_orient_row(lst, full_path, rot):
            # 뼈 이름(왼쪽 정렬) + 로테이션 상태(오른쪽 정렬)를 한 줄에
            # 같이 보여주는 커스텀 행 — comp_list와 같은 방식
            # (setItemWidget)으로 구성한다.
            item = QtWidgets.QListWidgetItem()
            item.setData(QtCore.Qt.UserRole, full_path)
            item.setSizeHint(QtCore.QSize(0, 32))
            row_w = QtWidgets.QWidget()
            row_w.setStyleSheet("background:transparent;")
            row_h = QtWidgets.QHBoxLayout(row_w)
            row_h.setContentsMargins(4, 1, 4, 1); row_h.setSpacing(6)
            name_lbl = QtWidgets.QLabel(full_path.split("|")[-1])
            name_lbl.setStyleSheet("font-size:12px;background:transparent;")
            rot_lbl = QtWidgets.QLabel(
                f"Rx {rot[0]:.3f}   Ry {rot[1]:.3f}   Rz {rot[2]:.3f}")
            rot_lbl.setStyleSheet(
                "color:#888;font-size:11px;background:transparent;")
            row_h.addWidget(name_lbl)
            row_h.addWidget(rot_lbl)
            row_h.addStretch(1)
            lst.addItem(item)
            lst.setItemWidget(item, row_w)

        def _add_clear_item(lst, text):
            item = QtWidgets.QListWidgetItem(text)
            item.setSizeHint(QtCore.QSize(0, 32))
            item.setFlags(item.flags() & ~QtCore.Qt.ItemIsSelectable)
            lst.addItem(item)

        dirty = self._scan_joint_orient()
        self._orient_list.clear()
        if dirty:
            self._orient_status_lbl.setText(tr("{p0}개 조인트에 로컬 회전값이 남아있습니다", p0=len(dirty)))
            self._orient_status_lbl.setVisible(True)
            for jnt, rot in dirty:
                _add_orient_row(self._orient_list, jnt, rot)
            self._orient_list.setFixedHeight(160)
        else:
            self._orient_status_lbl.setText("")
            self._orient_status_lbl.setVisible(False)
            _add_clear_item(self._orient_list, tr("Orient 클리어"))
            self._orient_list.setFixedHeight(32)
        self._orient_list.setVisible(True)

        def _add_prefangle_row(lst, full_path, reason, pa):
            # 두 케이스(설정 안 됨 / 2채널 이상) 공용 — 이름 왼쪽,
            # PaX/PaY/PaZ 값은 항상 표시하고, 맨 오른쪽에 케이스별로
            # 색깔이 다른 상태 단어를 붙인다.
            item = QtWidgets.QListWidgetItem()
            item.setData(QtCore.Qt.UserRole, full_path)
            item.setSizeHint(QtCore.QSize(0, 32))
            row_w = QtWidgets.QWidget()
            row_w.setStyleSheet("background:transparent;")
            row_h = QtWidgets.QHBoxLayout(row_w)
            row_h.setContentsMargins(4, 1, 4, 1); row_h.setSpacing(6)
            name_lbl = QtWidgets.QLabel(full_path.split("|")[-1])
            name_lbl.setStyleSheet("font-size:12px;background:transparent;")
            pa_lbl = QtWidgets.QLabel(
                f"PaX {pa[0]:.3f}   PaY {pa[1]:.3f}   PaZ {pa[2]:.3f}")
            pa_lbl.setStyleSheet("color:#888;font-size:11px;background:transparent;")
            if reason == "zero":
                status_color, status_text = "#5fd3a6", tr("설정 안됨")   # 민트
            else:
                status_color, status_text = "#dd8855", tr("2채널 이상 설정됨")  # 주황
            status_lbl = QtWidgets.QLabel(status_text)
            status_lbl.setStyleSheet(
                f"color:{status_color};font-size:11px;background:transparent;")
            row_h.addWidget(name_lbl)
            row_h.addWidget(pa_lbl)
            row_h.addStretch(1)
            row_h.addWidget(status_lbl)
            lst.addItem(item)
            lst.setItemWidget(item, row_w)

        def _add_prefangle_detail_row(lst, full_path, pa):
            # 클리어 상태에서 "펼쳐서 결과보기"로 봤을 때 쓰는 행 —
            # 문제가 없는 정상 상태라 상태 단어는 안 붙이고, 이름+값만
            # Rx/Ry/Rz 행이랑 같은 톤으로 보여준다.
            item = QtWidgets.QListWidgetItem()
            item.setData(QtCore.Qt.UserRole, full_path)
            item.setSizeHint(QtCore.QSize(0, 32))
            row_w = QtWidgets.QWidget()
            row_w.setStyleSheet("background:transparent;")
            row_h = QtWidgets.QHBoxLayout(row_w)
            row_h.setContentsMargins(4, 1, 4, 1); row_h.setSpacing(6)
            name_lbl = QtWidgets.QLabel(full_path.split("|")[-1])
            name_lbl.setStyleSheet("font-size:12px;background:transparent;")
            pa_lbl = QtWidgets.QLabel(
                f"PaX {pa[0]:.3f}   PaY {pa[1]:.3f}   PaZ {pa[2]:.3f}")
            pa_lbl.setStyleSheet("color:#888;font-size:11px;background:transparent;")
            row_h.addWidget(name_lbl)
            row_h.addWidget(pa_lbl)
            row_h.addStretch(1)
            lst.addItem(item)
            lst.setItemWidget(item, row_w)

        issues = self._scan_preferred_angle()
        self._prefangle_list.clear()
        if issues:
            zero_n = sum(1 for _, reason, _ in issues if reason == "zero")
            multi_n = sum(1 for _, reason, _ in issues if reason == "multi")
            parts = []
            if zero_n:
                parts.append(tr("{p0}개 설정 안 됨", p0=zero_n))
            if multi_n:
                parts.append(tr("{p0}개 다축(2채널 이상)", p0=multi_n))
            self._prefangle_status_lbl.setText(
                tr("{p0}개 조인트에 Preferred Angle 문제가 있습니다 ({p1})", p0=len(issues), p1=', '.join(parts)))
            self._prefangle_status_lbl.setVisible(True)
            self._prefangle_expand_btn.setVisible(False)  # 문제 있을 때는 이미 상세히 나오니 불필요
            for jnt, reason, pa in issues:
                _add_prefangle_row(self._prefangle_list, jnt, reason, pa)
            self._prefangle_list.setFixedHeight(160)
        else:
            self._prefangle_status_lbl.setText("")
            self._prefangle_status_lbl.setVisible(False)
            self._prefangle_expand_btn.setVisible(True)
            if self._prefangle_expanded:
                # 펼침 — 모든 limb 조인트의 실제 PreferredAngle 값을
                # (Rx/Ry/Rz 행과 같은 톤으로) 그대로 보여준다.
                all_pa = self._scan_preferred_angle_all()
                for jnt, _reason, pa in all_pa:
                    _add_prefangle_detail_row(self._prefangle_list, jnt, pa)
                self._prefangle_list.setFixedHeight(160)
            else:
                _add_clear_item(self._prefangle_list, tr("Preferred Angle 클리어"))
                self._prefangle_list.setFixedHeight(32)
        self._prefangle_list.setVisible(True)

        inv_issues = self._scan_inverse_scale()
        self._invscale_list.clear()
        if inv_issues:
            self._invscale_status_lbl.setText(
                tr("{p0}개 조인트에서 inverseScale 연결이 끊어져 있습니다", p0=len(inv_issues)))
            self._invscale_status_lbl.setVisible(True)
            for jnt in inv_issues:
                _add_short(self._invscale_list, jnt)
            self._invscale_list.setFixedHeight(160)
        else:
            self._invscale_status_lbl.setText("")
            self._invscale_status_lbl.setVisible(False)
            _add_clear_item(self._invscale_list, tr("Inverse Scale 클리어"))
            self._invscale_list.setFixedHeight(32)
        self._invscale_list.setVisible(True)
        # Custom(회전값이 남은 리그)은 ②의 진단 결과로 감지되므로, 진단이
        # 갱신된 직후 Platform 행도 다시 판단한다.
        self._refresh_platform_row()

    def _on_row_changed(self, row):
        self.joint_list.clear()
        if row < 0 or row >= len(self._detected):
            self.detail_lbl.setText(tr("조인트 체인")); return
        comp = self._detected[row]
        color = _get_row_color(comp)
        disp = self._get_display_name_for_list(comp)
        self.detail_lbl.setText(
            tr("<span style=\"color:{p0};\">{p1}</span>  조인트 체인  ({p2}개)", p0=color, p1=disp, p2=len(comp.joints)))
        self.detail_lbl.setTextFormat(QtCore.Qt.RichText)
        for j in comp.joints: self.joint_list.addItem(j)

        # sub_joints(예: Head/Neck에 딸린 jaw, eye_l, eye_r 등)가
        # 있으면 구분선과 함께 추가로 보여준다 — 실제 컨트롤러 빌드용
        # joints 체인과는 별개의, 표시 전용 보조 본 목록이다.
        sub_joints = getattr(comp, "sub_joints", None)
        if sub_joints:
            sep_item = QtWidgets.QListWidgetItem(
                tr("── 보조 본 ({p0}개) ──", p0=len(sub_joints))
            )
            sep_item.setFlags(QtCore.Qt.NoItemFlags)
            sep_item.setForeground(QtGui.QColor("#888"))
            self.joint_list.addItem(sep_item)
            for j in sub_joints:
                self.joint_list.addItem(j)

    # ════════════════════════════════════════════════
    #  Ctrl_Build 빌드
    # ════════════════════════════════════════════════

    def _on_build(self):
        enabled = [c for c in self._detected if c.enabled]
        if not enabled:
            self._log(tr("빌드할 컴포넌트가 없습니다. Skeleton 탭에서 분석해 주십시오."))
            return

        # CTRL Build 시작 시 가장 먼저 L locator를 기반으로 R locator
        # 를 미러링해서 만든다.
        self._ensure_r_locator_group()
        self._apply_shape_mirroring()

        builder = self._builder
        # Plugin Setting의 "가이드 로케이터 함께 지우기" 토글값을 매
        # 빌드 시작 시점에 읽어서 넘긴다 — CTRL Build 도중 각 가이드를
        # 다 쓴 뒤 지울지 말지를 이 값이 결정한다.
        builder._delete_guides_on_build = self.chk_delete_guides.isChecked()
        # "전환 어트리뷰트 타입" 드롭다운(Leg/Arm 컴포넌트 섹션
        # 안에 개별로 있음, {"leg_L": "Float", "arm_R": "Integer", ...}
        # 형태)을 모아서 전달 — Auto_Rotate/Stretch/Lock_knee 같은
        # 전환용 어트리뷰트를 double(Float)로 만들지 long(Integer)로
        # 만들지, limb/side별로 각각 결정한다.
        builder._ik_transition_types = {
            key: combo.currentText()
            for key, combo in self._ik_transition_type_combos.items()
        }
        # Leg IK Length Offset — 활성화 여부는 Plugin Setting의
        # 전역 토글 하나(L/R 공용), Upper/Lower 최솟값/최댓값은
        # side별로 미리 읽어서 평범한 dict로 전달한다.
        _lo_global_enabled = getattr(
            self, "chk_leg_length_offset_enabled", None)
        _lo_global_enabled = (
            _lo_global_enabled.isChecked() if _lo_global_enabled is not None else False
        )
        builder._leg_length_offset_settings = {
            _side: {
                "enabled": _lo_global_enabled,
                "upper_min": _w["upper_min"].value(),
                "upper_max": _w["upper_max"].value(),
                "lower_min": _w["lower_min"].value(),
                "lower_max": _w["lower_max"].value(),
            }
            for _side, _w in self._leg_length_offset_widgets.items()
        }
        # Arm IK Length Offset — enabled는 위와 동일한 전역 토글
        # (_lo_global_enabled)을 재사용, min/max 값은 Arm 탭 독립.
        builder._arm_length_offset_settings = {
            _side: {
                "enabled": _lo_global_enabled,
                "upper_min": _w["upper_min"].value(),
                "upper_max": _w["upper_max"].value(),
                "lower_min": _w["lower_min"].value(),
                "lower_max": _w["lower_max"].value(),
            }
            for _side, _w in self._arm_length_offset_widgets.items()
        }
        # Limb Primary 축 판정(관절별 독립 감지) — Leg/Arm 각각
        # 독립된 라디오(브로드캐스트/관절별 독립 감지). 기본값
        # 브로드캐스트 — 문제가 생기면 즉시 되돌릴 수 있는 안전망
        #. Leg만 켜고 Arm은 브로드캐스트로 두는
        # 것도 가능하다.
        builder._leg_per_joint_axis_enabled = False
        for _v, _rb in getattr(self, "_leg_primary_method_radios", {}).items():
            if _rb.isChecked():
                builder._leg_per_joint_axis_enabled = (_v == "independent")
                break
        builder._arm_per_joint_axis_enabled = False
        for _v, _rb in getattr(self, "_arm_primary_method_radios", {}).items():
            if _rb.isChecked():
                builder._arm_per_joint_axis_enabled = (_v == "independent")
                break
        # 컨트롤러 채널 잠금 — Plugin Setting의 체크박스 값을 그대로
        # 넘긴다. lowerArm(foreArm) 보조축 오버라이드는 L/R 각각
        # "auto"(방식1 자동 감지 그대로 사용) 또는 "X"/"Y"/"Z"(강제).
        builder._ctrl_lock_enabled = getattr(
            self, "chk_ctrl_lock_enabled", None)
        builder._ctrl_lock_enabled = (
            builder._ctrl_lock_enabled.isChecked()
            if builder._ctrl_lock_enabled is not None else True)
        builder._clav_scale_lock_enabled = getattr(
            self, "chk_clav_scale_lock", None)
        builder._clav_scale_lock_enabled = (
            builder._clav_scale_lock_enabled.isChecked()
            if builder._clav_scale_lock_enabled is not None else True)
        builder._finger_scale_lock_enabled = getattr(
            self, "chk_finger_scale_lock", None)
        builder._finger_scale_lock_enabled = (
            builder._finger_scale_lock_enabled.isChecked()
            if builder._finger_scale_lock_enabled is not None else True)
        builder._arm_lowerfk_secondary_override = {}
        for _side_key, _combo in getattr(
                self, "_arm_lowerfk_secondary_override_combos", {}).items():
            builder._arm_lowerfk_secondary_override[_side_key] = (
                _combo.currentData() or "auto")
        builder._forefoot_scale_lock_enabled = getattr(
            self, "chk_forefoot_scale_lock", None)
        builder._forefoot_scale_lock_enabled = (
            builder._forefoot_scale_lock_enabled.isChecked()
            if builder._forefoot_scale_lock_enabled is not None else True)
        builder._leg_calffk_secondary_override = {}
        for _side_key, _combo in getattr(
                self, "_leg_calffk_secondary_override_combos", {}).items():
            builder._leg_calffk_secondary_override[_side_key] = (
                _combo.currentData() or "auto")
        builder._pelvis_scale_lock_enabled = getattr(
            self, "chk_pelvis_scale_lock", None)
        builder._pelvis_scale_lock_enabled = (
            builder._pelvis_scale_lock_enabled.isChecked()
            if builder._pelvis_scale_lock_enabled is not None else True)
        builder._spinefk_scale_lock_enabled = getattr(
            self, "chk_spinefk_scale_lock", None)
        builder._spinefk_scale_lock_enabled = (
            builder._spinefk_scale_lock_enabled.isChecked()
            if builder._spinefk_scale_lock_enabled is not None else True)
        builder._neck_scale_lock_enabled = getattr(
            self, "chk_neck_scale_lock", None)
        builder._neck_scale_lock_enabled = (
            builder._neck_scale_lock_enabled.isChecked()
            if builder._neck_scale_lock_enabled is not None else True)
        builder._head_scale_lock_enabled = getattr(
            self, "chk_head_scale_lock", None)
        builder._head_scale_lock_enabled = (
            builder._head_scale_lock_enabled.isChecked()
            if builder._head_scale_lock_enabled is not None else True)
        # Spine도 동일 — 지금은 3단계(관절별 독립 감지) 알고리즘
        # 자체가 미구현이라 실질적으로 항상 브로드캐스트로 폴백
        # 되지만, UI/배관은 미리 준비해둔다.
        builder._spine_per_joint_axis_enabled = False
        for _v, _rb in getattr(self, "_spine_primary_method_radios", {}).items():
            if _rb.isChecked():
                builder._spine_per_joint_axis_enabled = (_v == "independent")
                break

        # Squash 활성화 — Limb Squash 전체(어트리뷰트 + ①②③ 노드
        # 네트워크)를 이 하나로 게이팅한다. Volume Offset보다 먼저
        # 계산해야, Volume Offset의 enabled에 Squash와의 AND 조건을
        # 걸 수 있다.
        _squash_cb = getattr(self, "chk_squash_enabled", None)
        builder._squash_enabled = (
            _squash_cb.isChecked() if _squash_cb is not None else False
        )

        # Addbone 그룹 묶기 — 화면에서 켠 첫 단어(현재 후보에 있는 것만).
        # 화면 묶음과 같은 집합을 넘겨 빌드 묶음이 어긋나지 않게 한다.
        builder._addbone_merge_prefixes = set(
            getattr(self, "_addbone_merge_active", set()) or ())

        # IK Volume Offset — Limb Squash용, Length Offset과 완전히
        # 동일한 배관 구조(side -> {enabled, upper_min, upper_max,
        # lower_min, lower_max}). Volume Offset은 Squash의 하위
        # 항목이라, Squash 자체가 꺼져 있으면(builder._squash_enabled
        # =False) UI에서 체크되어 있어도 무조건 비활성으로 취급한다
        # (UI 쪽 setEnabled 비활성화와 별개로,
        # 실제 빌드 로직에서도 이중으로 안전하게 막는다).
        _vo_global_enabled = getattr(
            self, "chk_leg_volume_offset_enabled", None)
        _vo_global_enabled = (
            _vo_global_enabled.isChecked() if _vo_global_enabled is not None else False
        )
        _vo_global_enabled = _vo_global_enabled and builder._squash_enabled
        builder._leg_volume_offset_settings = {
            _side: {
                "enabled": _vo_global_enabled,
                "upper_min": _w["upper_min"].value(),
                "upper_max": _w["upper_max"].value(),
                "lower_min": _w["lower_min"].value(),
                "lower_max": _w["lower_max"].value(),
            }
            for _side, _w in self._leg_volume_offset_widgets.items()
        }
        builder._arm_volume_offset_settings = {
            _side: {
                "enabled": _vo_global_enabled,
                "upper_min": _w["upper_min"].value(),
                "upper_max": _w["upper_max"].value(),
                "lower_min": _w["lower_min"].value(),
                "lower_max": _w["lower_max"].value(),
            }
            for _side, _w in self._arm_volume_offset_widgets.items()
        }

        # LockKnee/Elbow PV Scale — 활성화 여부는 Plugin Setting
        # 전역 토글 하나(L/R 공용), 배율 값은 Leg 탭에서 side별로
        # 읽어서 dict로 전달한다(Length Offset의 min/max와 같은 패턴).
        _lkb_global_enabled = getattr(
            self, "chk_leg_lockknee_scaleblend_enabled", None)
        builder._leg_lockknee_scaleblend_enabled = (
            _lkb_global_enabled.isChecked() if _lkb_global_enabled is not None else False
        )
        builder._leg_lockknee_scaleblend_factors = {
            _side: _spin.value()
            for _side, _spin in self._leg_lockknee_scaleblend_widgets.items()
        }
        # Arm LockElbow PV Scale — enabled는 동일한 전역 토글 재사용,
        # 배율 값은 Arm 탭 독립.
        builder._arm_lockelbow_scaleblend_factors = {
            _side: _spin.value()
            for _side, _spin in self._arm_lockelbow_scaleblend_widgets.items()
        }
        # Leg Twist AutoRot 비율 — side별로 {본 short name: 값}.
        builder._leg_twist_ratio_overrides = {
            _side: {_bone: _spin.value() for _bone, _spin in _bones.items()}
            for _side, _bones in self._leg_twist_ratio_widgets.items()
        }
        # Arm Twist AutoRot 비율 — Leg와 동일한 구조, 독립 저장.
        builder._arm_twist_ratio_overrides = {
            _side: {_bone: _spin.value() for _bone, _spin in _bones.items()}
            for _side, _bones in self._arm_twist_ratio_widgets.items()
        }
        # Thigh/Calf/UpperArm/LowerArm IK CTRL 생성 — 각각 독립
        # 토글(기본 On). Plugin Setting의 "컨트롤러 설정"에서
        # 실제 감지된 뼈 이름으로 라벨이 동적으로 바뀐 체크박스들.
        _limb_ik_cbs = getattr(self, "_limb_ik_ctrl_checkboxes", {})
        builder._thigh_ik_ctrl_enabled = _limb_ik_cbs.get(
            "thigh").isChecked() if _limb_ik_cbs.get("thigh") else True
        builder._calf_ik_ctrl_enabled = _limb_ik_cbs.get(
            "calf").isChecked() if _limb_ik_cbs.get("calf") else True
        builder._upperarm_ik_ctrl_enabled = _limb_ik_cbs.get(
            "upperarm").isChecked() if _limb_ik_cbs.get("upperarm") else True
        builder._lowerarm_ik_ctrl_enabled = _limb_ik_cbs.get(
            "lowerarm").isChecked() if _limb_ik_cbs.get("lowerarm") else True
        # Addbone 체인별 "IK 생성" — key: f"extra_{comp.name}_{comp.side}".
        # IK가 불가능한 체인(단일 뼈/트리 분기점)은 체크박스 자체가
        # 없어서 여기 안 잡히고, builder 쪽 기본값(False)으로 처리된다.
        builder._addbone_ik_enabled = {
            k: cb.isChecked()
            for k, cb in getattr(self, "_addbone_ik_checkboxes", {}).items()
        }
        # Addbone 체인별 "IK 솔버" 선택 — "spline"(Spline IK) 또는
        # "sc"(SC 솔버). key는 _addbone_ik_enabled와 동일.
        builder._addbone_ik_solver = {
            k: (combo.currentData() or "spline")
            for k, combo in getattr(self, "_addbone_ik_solver_combos", {}).items()
        }
        # Addbone 이름 그룹별 "IK 일괄 적용"/"IK 솔버" — key: 그룹
        # 베이스 이름. ctrl_builder.py가 이 값을 보고 어트리뷰트를
        # 멤버별(comp.name)이 아니라 그룹 이름 하나로 통합할지
        # 판단한다.
        builder._addbone_group_ik_enabled = {
            gk: cb.isChecked()
            for gk, cb in getattr(self, "_addbone_group_ik_checkboxes", {}).items()
        }
        builder._addbone_group_ik_solver = {
            gk: (combo.currentData() or "spline")
            for gk, combo in getattr(
                self, "_addbone_group_ik_solver_combos", {}).items()
        }
        # 그룹 "IK 일괄 적용"이 켜진 그룹에 속한 멤버는, 개별 체크
        # 박스/솔버 값과 무관하게 그룹 값으로 강제한다 — L→R 미러링
        # 버튼과 동일한 오버라이드 원칙.
        for _mk, _mgk in getattr(self, "_addbone_comp_group_key", {}).items():
            if builder._addbone_group_ik_enabled.get(_mgk):
                builder._addbone_ik_enabled[_mk] = True
                builder._addbone_ik_solver[_mk] = (
                    builder._addbone_group_ik_solver.get(_mgk, "spline"))
        # "Set_CTRL 생성"을 끈 그룹 — Set_CTRL을 만들지 않고 멤버 IK도 끈다(IK 미지원)
        # 세부 키 — 빌더의 구분자·속성·IKFK 단위
        builder._addbone_subkey_of = dict(getattr(self, "_addbone_subkey_of", {}))
        builder._global_scale_on = bool(getattr(getattr(self, "_hier", None), "global_scale_on", True))
        builder._addbone_independent = set(getattr(self, "_addbone_independent", set()))
        builder._finger_anim_enabled = {
            k: cb.isChecked() for k, cb in getattr(self, "_finger_anim_checkboxes", {}).items()}
        builder._finger_anim_place = {
            k: c.currentData() for k, c in getattr(self, "_finger_anim_place_combos", {}).items()}
        builder._finger_anim_align = {
            k: c.currentData() for k, c in getattr(self, "_finger_anim_align_combos", {}).items()}
        builder._finger_ik_enabled = {
            k: cb.isChecked() for k, cb in getattr(self, "_finger_ik_checkboxes", {}).items()}
        if self._mirror_lr_enabled and "L" in builder._finger_ik_enabled:
            builder._finger_ik_enabled["R"] = builder._finger_ik_enabled["L"]
        if self._mirror_lr_enabled and "L" in builder._finger_anim_enabled:
            builder._finger_anim_enabled["R"] = builder._finger_anim_enabled["L"]
            builder._finger_anim_place["R"] = builder._finger_anim_place.get("L", "hand")
            builder._finger_anim_align["R"] = builder._finger_anim_align.get("L", "world")
        builder._addbone_group_set_disabled = {
            gk for gk, cb in getattr(self, "_addbone_group_set_checkboxes", {}).items()
            if not cb.isChecked()}
        for _mk, _mgk in getattr(self, "_addbone_comp_group_key", {}).items():
            if _mgk in builder._addbone_group_set_disabled:
                builder._addbone_ik_enabled[_mk] = False
        # Leg thigh secondary 축 판정 방식 — "1"(월드업 기준, 기본값)
        # 또는 "2"(side_vec 기준). "수동 지정 사용" 체크박스가 켜져
        # 있으면 "3"으로 덮어쓴다(예전엔 방식1/2/3이 한 라디오
        # 그룹이었는데, 이제 Primary/Secondary 섹션이 분리되면서
        # 수동 지정은 별도 체크박스가 됐다).
        builder._leg_axis_method = "1"
        for _v, _rb in getattr(self, "_leg_axis_method_radios", {}).items():
            if _rb.isChecked():
                builder._leg_axis_method = _v
                break
        if getattr(self, "_leg_axis_method_radios_manual_checkbox", None) and \
                self._leg_axis_method_radios_manual_checkbox.isChecked():
            builder._leg_axis_method = "3"
        # Spine secondary 축 판정 방식 — Leg와 독립된 설정.
        builder._spine_axis_method = "1"
        for _v, _rb in getattr(self, "_spine_axis_method_radios", {}).items():
            if _rb.isChecked():
                builder._spine_axis_method = _v
                break
        if getattr(self, "_spine_axis_method_radios_manual_checkbox", None) and \
                self._spine_axis_method_radios_manual_checkbox.isChecked():
            builder._spine_axis_method = "3"
        # Arm secondary 축 판정 방식 — Leg/Spine과 독립된 설정.
        builder._arm_axis_method = "1"
        for _v, _rb in getattr(self, "_arm_axis_method_radios", {}).items():
            if _rb.isChecked():
                builder._arm_axis_method = _v
                break
        if getattr(self, "_arm_axis_method_radios_manual_checkbox", None) and \
                self._arm_axis_method_radios_manual_checkbox.isChecked():
            builder._arm_axis_method = "3"

        # 방식3(수동 지정) — Primary(부호 항상 +) + Secondary(축+
        # 부호) 튜플. method가 "3"이 아니면 None(감지 함수들이 method
        # 값으로 이미 분기하니 실질적으로 안 쓰이지만, 안전하게
        # None으로 채워둔다).
        def _read_axis_override(combos_attr):
            _combos = getattr(self, combos_attr, None)
            if not _combos:
                return None
            _pri = _combos["primary_combo"].currentData()
            _sec = _combos["secondary_combo"].currentData()
            if not _pri or not _sec:
                return None
            return (f"+{_pri}", _sec)

        builder._spine_axis_override = _read_axis_override(
            "_spine_axis_override_combos")
        builder._leg_axis_override = _read_axis_override(
            "_leg_axis_override_combos")
        builder._arm_axis_override = _read_axis_override(
            "_arm_axis_override_combos")

        # 개별 지정 — 카테고리별(Spine: Pelvis/Spine/Neck/Head, Leg:
        # thigh/calf/foot/ball/toe, Arm: upperArm/foreArm/hand)로
        # 각자 다른 축을 지정할 수 있는 서브 옵션. 체크박스가 꺼져
        # 있으면(또는 그 카테고리의 값이 비어있으면) 그 카테고리는
        # 그냥 없는 것으로 취급 — ctrl_builder 쪽에서 전체 수동
        # 지정/자동 감지로 폴백한다.
        def _read_individual_overrides(radios_attr):
            _chk = getattr(self, f"{radios_attr}_individual_checkbox", None)
            _combos_by_cat = getattr(self, f"{radios_attr}_individual_combos", None)
            if not _chk or not _chk.isChecked() or not _combos_by_cat:
                return False, {}
            _result = {}
            for _cat, _combos in _combos_by_cat.items():
                _pri = _combos["primary_combo"].currentData()
                _sec = _combos["secondary_combo"].currentData()
                if _pri and _sec:
                    _result[_cat] = (f"+{_pri}", _sec)
            return True, _result

        (builder._spine_axis_individual_enabled,
         builder._spine_axis_individual_overrides) = _read_individual_overrides(
            "_spine_axis_method_radios")
        (builder._leg_axis_individual_enabled,
         builder._leg_axis_individual_overrides) = _read_individual_overrides(
            "_leg_axis_method_radios")
        (builder._arm_axis_individual_enabled,
         builder._arm_axis_individual_overrides) = _read_individual_overrides(
            "_arm_axis_method_radios")

        # PoleVector_Visibility — 기본 Off. 전역(L/R 공용) 토글.
        _pv_curve_widget = getattr(self, "chk_leg_pv_curve_enabled", None)
        builder._leg_pv_curve_enabled = (
            _pv_curve_widget.isChecked() if _pv_curve_widget is not None else False
        )
        # IK_Softness 최댓값 — Leg/Arm 탭 각각 독립(side별 dict).
        builder._leg_ik_softness_max = {
            _side: _spin.value()
            for _side, _spin in self._leg_ik_softness_max_widgets.items()
        }
        builder._arm_ik_softness_max = {
            _side: _spin.value()
            for _side, _spin in self._arm_ik_softness_max_widgets.items()
        }
        # Plugin Setting의 "계층 네이밍 방식" 선택값을 전달한다.
        # self._hierarchy_naming_choice가 None이면(분석을 한 번도
        # 안 하고 바로 빌드하는 등 예외 상황) ctrl_builder.py 쪽
        # 기본값("root_cog")으로 자연스럽게 폴백된다.
        # root_cog/root_pelvis는 감지된 구조에 딸린 값이라 지금 리그 기준으로 맞춘다 — Plugin Setting 탭을
        # 다시 열지 않으면 앞 캐릭터의 값이 남아 있다. Master-root(사용자가 고른 값)는 그대로.
        _naming_hier = getattr(self, "_last_hierarchy_result", None)
        if (self._hierarchy_naming_choice in ("root_cog", "root_pelvis")
                and getattr(_naming_hier, "lineage_detected", False)):
            self._hierarchy_naming_choice = (
                "root_cog" if getattr(_naming_hier, "has_cog", False) else "root_pelvis")
        if getattr(self, "_hierarchy_naming_choice", None):
            builder._hierarchy_naming = self._hierarchy_naming_choice

        # 특수 케이스(root_cog_same_node/root_pelvis_same_node + 별도
        # global_scale_target)는 Master-root를 강제해야 하는데, 이
        # 판정이 지금까지 _refresh_hierarchy_naming_section()(Plugin
        # Setting 탭을 클릭해서 들어갈 때만 실행됨) 안에서만 이뤄지고
        # 있었다 — 그래서 분석만 하고 Plugin Setting 탭을 한 번도 안
        # 들어간 채로 바로 빌드하면 이 강제가 적용 안 된 채로 빌드가
        # 진행되는 버그가 있었다. UI 방문 여부에 의존하면 안 되는
        # 부분이라, 여기 빌드 시작 직전에도 똑같은 조건을 한 번 더
        # 직접 확인해서 강제한다.
        if self._is_special_root_case():
            builder._hierarchy_naming = "master_root"

        builder.build(
            components=enabled,
            sections=self._sections,
            shape_selectors=self._shape_selectors,
            color_selectors=self._color_selectors,
            sub_ctrl_checks=self._sub_ctrl_checks,
            orient_mode_combos=self._orient_mode_combos,
            log_fn=self._log,
            pelvis_cog_enabled=bool(
                getattr(self, "_pelvis_cog_option_check", None)
                and self._pelvis_cog_option_check.isChecked()
            ),
            pelvis_cog_sub_enabled=bool(
                getattr(self, "_pelvis_cog_sub_option_check", None)
                and self._pelvis_cog_sub_option_check.isChecked()
            ),
            is_mixamo=bool(getattr(self._hier, "is_mixamo", False)),
        )
        self._restore_mirror_state()
        self._cleanup_mirror_temp_nodes()
        # 개별 Guide locator는 ctrl_builder.py 안에서 그 위치를 사용한
        # 컨트롤러가 완성된 직후 하나씩 삭제되지만, 그걸 담고 있던
        # 최상위 래퍼 그룹(l_locator_GRP/r_locator_GRP) 자체는 안에서
        # 정리하지 않는다 — 다 쓰고 나면 빈 그룹만 남는데, 이게 계속
        # objExists로 살아있어서 "가이드 다시 잡아야 함" 판정이 영영
        # 안 걸리는 문제가 있었다. "가이드 로케이터 함께 지우기"
        # 토글이 켜져 있을 때만, 여기서 남은 래퍼 그룹까지 마저 지우고
        # _guide_built를 갱신한다.
        if self.chk_delete_guides.isChecked():
            for grp in ("l_locator_GRP", "r_locator_GRP"):
                if cmds.objExists(grp):
                    cmds.delete(grp)
            self._guide_built = False
            if hasattr(self, "_btn_build_main"):
                self._btn_build_main.setEnabled(False)
                self._btn_build_main.setToolTip(tr("Guide Build를 먼저 실행해야 합니다."))
            if hasattr(self, "_guide_required_notice"):
                self._guide_required_notice.setVisible(True)

    def _on_undo_build(self):
        """
        '리그 초기화' 버튼 핸들러. 지금까지 이 세션에서 만든 모든
        컨트롤러/노드(전체 빌드 + 개별 섹션 빌드를 합친 전체 기록)를
        한 번에 되돌린다. 실수로 누르는 것을 막기 위해 확인
        다이얼로그를 먼저 띄운다.

        Guide locator(l_locator_GRP/r_locator_GRP) 삭제 여부는 Plugin
        Setting의 "가이드 로케이터 함께 지우기" 토글을 따른다.
        """
        node_count = len(self._builder._created_nodes)
        # 방어: _created_nodes가 비어있어도 MainRig_GRP가 씬에 있으면
        # 사실상 빌드된 상태이므로 진행을 허용하고 씬 기반 정리
        import maya.cmds as _mc
        _has_mainrig = _mc.objExists("MainRig_GRP")
        if node_count == 0 and not _has_mainrig:
            self._log(tr("리그 초기화: 되돌릴 빌드 기록이 없습니다."))
            return
        if node_count == 0 and _has_mainrig:
            # _created_nodes가 비어도 MainRig_GRP부터 삭제
            node_count = 1  # 경고 없이 진행

        reply = QtWidgets.QMessageBox.question(
            self,
            tr("리그 초기화"),
            tr("지금까지 빌드한 컨트롤/노드 {p0}개를 모두 삭제하고 되돌립니다.\n계속하시겠습니까?", p0=node_count),
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            QtWidgets.QMessageBox.No,
        )
        if reply != QtWidgets.QMessageBox.Yes:
            self._log(tr("리그 초기화: 취소됨"))
            return

        self._builder.undo_build()

        # Guide locator(l_locator_GRP/r_locator_GRP) 삭제 여부는 Plugin
        # Setting의 "가이드 로케이터 함께 지우기" 토글을 따른다.
        # 켜져 있으면(기본값) 기존처럼 같이 지우고, 꺼져 있으면 사람이
        # 손으로 위치를 잡은 작업물이니 남겨서 재사용할 수 있게 한다.
        if self.chk_delete_guides.isChecked():
            for grp in ("l_locator_GRP", "r_locator_GRP"):
                if cmds.objExists(grp):
                    cmds.delete(grp)
            self._guide_built = False
            if hasattr(self, "_btn_build_main"):
                self._btn_build_main.setEnabled(False)
                self._btn_build_main.setToolTip(tr("Guide Build를 먼저 실행해야 합니다."))
            if hasattr(self, "_guide_required_notice"):
                self._guide_required_notice.setVisible(True)
        else:
            self._log(tr("리그 초기화: 가이드 로케이터는 유지됨(설정에 따라)"))

    _LOG_COLORS = {
        "정보": "#cfcfcf",
        "진단": "#7fa8ff",
        "경고": "#e0c341",
        "오류": "#ff6b6b",
    }

    def _on_language_changed(self, idx: int) -> None:
        """언어를 바꾸면 저장하고 창을 다시 연다. 분석한 뒤라면 먼저 확인한다
        (새 창에서는 분석 결과가 비므로 — 씬의 뼈·리그는 그대로)."""
        code = self._cmb_language.itemData(idx)
        if not code or code == i18n.get_language():
            return
        if getattr(self, "_hier", None) is not None or getattr(self, "_detected", None):
            _prev = i18n.get_language()
            i18n.set_language(code)              # 확인 창부터 고른 언어로
            ret = QtWidgets.QMessageBox.question(
                self, tr("언어 변경"),
                tr("언어를 바꾸면 창을 다시 엽니다.\n분석 결과는 ① 계층 검사부터 다시 "
                   "실행해야 합니다. 계속하시겠습니까?"),
                QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
                QtWidgets.QMessageBox.No)
            if ret != QtWidgets.QMessageBox.Yes:
                i18n.set_language(_prev)
                self._cmb_language.blockSignals(True)
                self._cmb_language.setCurrentIndex(self._cmb_language.findData(_prev))
                self._cmb_language.blockSignals(False)
                return
        else:
            i18n.set_language(code)
        QtCore.QTimer.singleShot(0, show)       # 지금 창을 닫고 새 언어로 다시 연다

    def _on_rig_check(self):
        """리그 점검 실행 — 결과는 로그에(별도 창 없음, 동작 점검 항상)."""
        from ..core import rig_checker
        _demo = rig_checker.VISUAL_SECONDS
        self._log(tr("리그 점검 시작 — 정적 점검 → 글로벌 스케일·IKFK → 동작 범위 시연 약 {p0:.0f}초. Esc로 취소하면 모든 값을 되돌립니다", p0=_demo))
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
        try:
            results = rig_checker.run(active=True, log=self._log, seconds=_demo)
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()
        _cnt = {s_: sum(1 for r in results if r[2] == s_)
                for s_ in (rig_checker.PASS, rig_checker.WARN, rig_checker.FAIL, rig_checker.SKIP)}
        self._log(tr("리그 점검 끝 — 통과 {p0} / 주의 {p1} / 실패 {p2} / 건너뜀 {p3}", p0=_cnt[rig_checker.PASS], p1=_cnt[rig_checker.WARN], p2=_cnt[rig_checker.FAIL], p3=_cnt[rig_checker.SKIP]),
                  level="경고" if _cnt[rig_checker.FAIL] else "정보")

    # ── 언리얼 컨트롤릭 내보내기 ─────────────────────────
    def _refresh_unreal_file_name(self) -> None:
        """예전 파일 이름 칸 갱신용 — 이제 저장 창에서 정하므로 할 일이 없다(탭 전환 연결은 그대로 둠)."""
        return

    def _on_unreal_export(self) -> None:
        """빌드한 리그 → Maya 저장 창에서 고른 .py. 처음 폴더는 이번 Maya 실행에서 마지막으로 저장한 폴더
        (없으면 바탕화면), 파일 이름은 씬 이름 + _RISO_ControlRig.py. 리그가 없으면 안내 창."""
        import os
        from ..unreal import rig_export as _ue
        if not _ue.has_rig():
            QtWidgets.QMessageBox.information(
                self, "RISO", tr("씬에 빌드한 RISO 리그가 없습니다. Ctrl Builder에서 리그를 먼저 빌드해 주십시오."))
            return
        _last = getattr(self, "_ue_last_dir", "")
        _start_dir = _last if _last and os.path.isdir(_last) else _ue.default_folder()
        # QFileDialog 대신 Maya 자체 명령(다른 저장 버튼들과 같은 이유). fileMode=0 = 저장(덮어쓰기 확인 포함)
        _paths = cmds.fileDialog2(fileMode=0, caption=tr("언리얼 컨트롤릭 내보내기"),
                                  fileFilter="Python (*.py)",
                                  startingDirectory=os.path.join(_start_dir, _ue.default_file_name()))
        if not _paths:
            return
        _path = _paths[0]
        if not _path.lower().endswith(".py"):
            _path += ".py"
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
        try:
            _saved = _ue.export_control_rig_py(_path)
        except Exception as e:  # noqa: BLE001 — 실패 이유를 로그·창에 그대로
            QtWidgets.QApplication.restoreOverrideCursor()
            self._log(tr("언리얼 컨트롤릭 내보내기 실패: {p0}", p0=e), level="오류")
            QtWidgets.QMessageBox.warning(self, "RISO", tr("언리얼 컨트롤릭 내보내기 실패: {p0}", p0=e))
            return
        QtWidgets.QApplication.restoreOverrideCursor()
        self._ue_last_dir = os.path.dirname(_saved)
        self._log(tr("언리얼 컨트롤릭 빌드 스크립트를 저장했습니다: {p0}", p0=_saved))
        self._log(tr("언리얼에서 SkeletalMesh를 선택한 뒤 툴 › Python 스크립트 실행으로 이 파일을 엽니다."))

    def _log(self, msg: str, level: str = "정보"):
        # 진단 로그 표시 여부를 설정하는 UI(Plugin Setting 탭)를 뺐다 —
        # chk_show_diag_log가 없으니 아래는 항상 None으로 폴백해서
        # 진단 로그도 그냥 다 보여준다(필터링 없음).
        _diag_checkbox = getattr(self, "chk_show_diag_log", None)
        if level == "진단" and _diag_checkbox is not None and not _diag_checkbox.isChecked():
            return

        color = self._LOG_COLORS.get(level, self._LOG_COLORS["정보"])
        cursor = self.log.textCursor()
        cursor.movePosition(QtGui.QTextCursor.End)
        fmt = QtGui.QTextCharFormat()
        fmt.setForeground(QtGui.QColor(color))
        cursor.insertText(f"▸ {msg}\n", fmt)
        self.log.setTextCursor(cursor)
        self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum())
