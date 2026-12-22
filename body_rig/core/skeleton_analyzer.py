"""
core/skeleton_analyzer.py  v5
\ub450 \uac00\uc9c0 \uc2a4\ucf08\ub808\ud1a4 \uacc4\uce35 \ud328\ud134\uc744 \ubaa8\ub450 \uc9c0\uc6d0:

  \uc560\ub2c8\uba54\uc774\uc158\uc6a9:
    root \u2192 COG \u2192 pelvis \u2192 (thigh L/R, spine)

  \uac8c\uc784\uc6a9 biped:
    root \u2192 pelvis \u2192 (spine, thigh L/R)
"""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple

# Mixamo 정규화 본체 위치(rig_normalizers) — 분석기의 Mixamo 메서드는 껍데기다.
try:
    from . import rig_normalizers as _rn
except ImportError:  # 패키지 밖(단독 실행·테스트)
    import rig_normalizers as _rn


def tr(text, **kw):
    """다국어 — 쓸 때 가져온다(지연). core가 불러오는 순간 utils를 건드리지 않아
    utils/__init__.py와 순환 가져오기가 생기지 않고, 실패해도 한국어로 동작한다."""
    try:
        from ..utils.i18n import tr as _tr
        return _tr(text, **kw)
    except Exception:  # noqa: BLE001
        try:
            return text.format(**kw) if kw else text
        except Exception:  # noqa: BLE001
            return text




def up_axis_of_rows(rows) -> str:
    """월드 회전(행 = 로컬 X·Y·Z 축) → 월드 +Y를 향한 로컬 축: "Z"·"Y", 그 밖은 ""."""
    best = max(range(3), key=lambda i: rows[i][1])
    if rows[best][1] < 0.9:
        return ""
    return {1: "Y", 2: "Z"}.get(best, "")


def node_up_axis(node) -> str:
    """노드의 실제 업벡터(어느 로컬 축이 월드 위를 보는지)."""
    import maya.cmds as cmds          # 이 모듈은 maya를 필요할 때만 가져온다
    m = cmds.xform(node, q=True, ws=True, matrix=True)
    rows = []
    for i in range(3):
        v = m[i * 4:i * 4 + 3]
        n = (v[0] ** 2 + v[1] ** 2 + v[2] ** 2) ** 0.5 or 1.0
        rows.append([x / n for x in v])
    return up_axis_of_rows(rows)

@dataclass
class HierarchyCheckResult:
    """\uc0ac\uc6a9\uc790\uc5d0\uac8c \ubcf4\uc5ec\uc904 \uacc4\uce35 \uad6c\uc870 \uac80\uc0ac \uacb0\uacfc."""
    root:   Optional[str] = None   # \uc2e4\uc81c \ucc3e\uc740 \uc870\uc778\ud2b8 \uc774\ub984
    cog:    Optional[str] = None
    pelvis: Optional[str] = None

    root_exists:   bool = False
    cog_exists:    bool = False
    pelvis_exists: bool = False

    use_root:   bool = True
    use_cog:    bool = True
    use_pelvis: bool = True

    # ── 여기부터 새 필드 — 순수 구조 기반(이름 무관) 계보 감지 결과.
    # 기존 필드(위)는 하위 호환을 위해 그대로 두고, 새 UI는 이 필드들을
    # 기준으로 동작한다.
    lineage_detected: bool = False        # detect_lineage_structure 성공 여부
    has_cog: Optional[bool] = None        # True=COG 있음, False=바이패드(COG 없음)
    root_is_null: bool = False            # Root 자신이 joint가 아니라 null(transform)인지
    root_pelvis_same_node: bool = False   # Root와 Pelvis 역할이 같은 노드인지(AS Root처럼)
    root_cog_same_node: bool = False      # Root와 COG 역할이 같은 노드인지(입력한 노드
                                           # 자신이 spine/Pelvis를 직접 갈라뜨리는 경우)
    global_scale_target: Optional[str] = None    # 글로벌스케일 연결 대상 노드
    global_scale_target_is_root: bool = False    # 대상이 Root 자신인지(별도 노드 안 만듦)
    global_scale_target_locked: bool = False     # 그 대상의 scale이 잠겨있는지
    global_scale_on: bool = True                 # Plugin Setting "글로벌 스케일 사용"
    up_axis: str = "Z"                           # Plugin Setting 업벡터(Z = Unreal, Y = Unity)
    top_node: Optional[str] = None               # 최상위 노드(널 또는 root 조인트)
    top_up_axis: str = ""                        # 그 노드의 실제 업벡터("Z"·"Y"·"" = 그 밖)
    top_created: bool = False                    # 이번 계층 검사에서 플러그인이 만든 널인지
    is_mixamo: bool = False               # 입력 노드 이름에 "mixamorig:" 네임스페이스
                                           # 접두사가 있으면 True(Mixamo 표준 리그 감지)
    mixamo_orient_done: bool = False      # root 널의 mixamoRig 마커가 실제로 발견
                                           # 됐는지 — 이 마커는 fix_mixamo_orient
                                           # 끝에서만 찍히므로, 존재 자체가 곧
                                           # "오리엔트 초기화가 이미 끝났다"는 뜻
                                           # (③ 버튼 재노출 여부 판단용)


@dataclass
class DetectedComponent:
    comp_type:  str
    side:       str
    name:       str
    joints:     List[str]
    confidence: float = 1.0
    notes:      str   = ""
    enabled:    bool  = True


    sub_joints: List[str] = field(default_factory=list)

    @property
    def prefix(self) -> str:
        return f"{self.side}_{self.name}"

    @property
    def conf_label(self) -> str:
        if self.confidence >= 0.85: return tr("\ud655\uc2e4")
        if self.confidence >= 0.6:  return tr("\ucd94\uc815")
        return tr("\ubd88\ud655\uc2e4")


_SIDE_RE = {
    "L": re.compile(r"(?i)(^l_|_l_|_l$|\bleft\b|\blft\b)"),
    "R": re.compile(r"(?i)(^r_|_r_|_r$|\bright\b|\brgt\b)"),
}


_SIDE_RE_PREFIX_CAMEL = {
    "L": re.compile(r"^[Ll](?=[A-Z])"),
    "R": re.compile(r"^[Rr](?=[A-Z])"),
}


# 온전한 단어("Left"/"Right")가 카멜케이스로 뒤에 바로 붙는 패턴 —
# Mixamo 표준 리그("LeftUpLeg", "RightHandThumb1")를 위해 추가했다.
# 기존 두 정규식 다 이 패턴을 못 잡는다:
#   - _SIDE_RE의 \bleft\b: "LeftUpLeg"는 t→U가 둘 다 알파벳이라
#     단어 경계가 아니어서 실패
#   - _SIDE_RE_PREFIX_CAMEL의 ^[Ll](?=[A-Z]): "L" 다음이 대문자여야
#     하는데 "Left"의 두 번째 글자는 소문자 "e"라 실패
#     (이건 "LThigh"처럼 사이드가 단일 문자로 축약된 케이스용)
_SIDE_RE_PREFIX_WORD_CAMEL = {
    "L": re.compile(r"^Left(?=[A-Z]|$)"),
    "R": re.compile(r"^Right(?=[A-Z]|$)"),
}


# 이름 중간에 구분자 없이 대문자 L/R이 삽입되고 바로 뒤에 숫자가
# 오는 패턴 — "IndexL01"/"ThumbR02" 스타일(실제로 마주친
# 케이스). 대문자 L/R만 매치하도록 일부러 대소문자를 구분해서,
# "girl01"/"world01"/"curl01"처럼 소문자로 끝나는 흔한 영단어
# 뒤에 숫자가 붙는 경우는 안전하게 걸러진다(이런 단어들은 "l"이
# 소문자라서 매치 자체가 안 됨).
_SIDE_RE_MID_CAMEL = {
    "L": re.compile(r"[a-z]L(?=\d)"),
    "R": re.compile(r"[a-z]R(?=\d)"),
}


# LT/RT 축약형(Unreal 등에서 흔히 쓰임) — "thigh_LT"/"UpperArm_Lt"
# 스타일. 언더바로 구분된 독립 토큰으로만 매치해서(대소문자 무시),
# "shirt"/"part"/"cart"/"short"/"heart"/"chart"/"skirt"/"expert"
# 처럼 단어 중간에 "rt"/"lt"가 우연히 낀 흔한 단어들은 안전하게
# 걸러진다(이 단어들은 "rt"/"lt"가 독립된 토큰이 아니라 단어 안에
# 파묻혀 있으므로).
_SIDE_RE_LT_RT = {
    "L": re.compile(r"(?i)(?:^|_)lt(?:_|$)"),
    "R": re.compile(r"(?i)(?:^|_)rt(?:_|$)"),
}


# 게임 에셋 보조 뼈의 위치 코드 — 단어 끝에 대문자로 붙은 L/R(앞에 F·B·U·D·M 하나까지)
# "HairL_a_00" · "SkirtBL_00" · "BackStarDR_01" · 독립 토큰 "Hat_DL_01" · "belt_BR_00".
# 대소문자를 구분해 소문자 단어 끝(girl_ · curl_)은 걸리지 않는다. 뒤는 '_' · 숫자 · 끝만.
# 위 규칙이 모두 C일 때만 본다(맨 마지막). Blender판과 같은 규칙.
_SIDE_RE_TAIL_CODE = {
    "L": re.compile(r"(?<=[a-z])[FBUDM]?L(?=_|\d|$)|(?:^|_)[FBUDM]L(?=_|\d|$)"),
    "R": re.compile(r"(?<=[a-z])[FBUDM]?R(?=_|\d|$)|(?:^|_)[FBUDM]R(?=_|\d|$)"),
}


# ════════════════════════════════════════════════
#  신체 부위 이름 패턴 — 경계(boundary) 규칙 안내
# ════════════════════════════════════════════════
#
# 아래 패턴들은 두 스타일이 섞여 있다:
#
#   1) 완전일치 `^word$` — 가장 안전하다. "hand"/"head"/"foot" 등
#      길이가 짧아도, 정확히 그 단어 하나여야만 매칭되니 부분
#      문자열 충돌 위험이 없다.
#
#   2) 부분일치 `.search()` — "thigh"/"forearm"처럼 단어 자체가
#      길고 구체적이면 안전하지만, "arm"/"clav"/"shin"/"back"/
#      "roll"/"ring"/"bend"처럼 짧거나 일상 단어면 무관한 이름의
#      일부로 우연히 걸릴 위험이 크다(예: "arm" → "armor",
#      "back" → "skirt_back", "ring" → "earring"). 이런 경우
#      `(?:^|_)단어($|[_.\d])`(앞은 시작/언더스코어, 뒤는 끝/
#      언더스코어/점/숫자) 형태로 앞뒤 경계를 명시해서 막는다.
#
# 이 파일에서 발견 순서대로 실제 경계 처리 이력:
#   neck(necklace) → jaw(예방) → arm(armor) → back(skirt_back,
#   결국 스핀 키워드에서 완전히 제거) → clav(clave_prop) →
#   shin(shine_fx) → bend(bending_light) → ring(earring) →
#   roll(scroll_prop, 단 RollA/RollB처럼 뒤에 알파벳 한 글자
#   붙는 진짜 Roll골은 예외로 허용)
#
# 새 신체 부위 키워드를 추가할 때는, 그 단어가 다른 흔한 단어의
# 일부로 등장할 수 있는지(특히 짧은 단어일수록) 먼저 의심하고,
# 필요하면 위와 같은 경계 패턴을 적용할 것.

_ROOT_PAT   = re.compile(r"(?i)^root$")
_COG_PAT    = re.compile(r"(?i)^cog$")
# "hips?"로 "hip"/"hips" 둘 다 매치 — Mixamo 표준 스켈레톤이
# "Hips"(복수형)를 쓰는데, 기존엔 "hip"(단수형)만 매치되고 있어서
# Mixamo에서 root_null 자동 생성(규칙3) 트리거가 아예 안 걸리는
# 문제가 있었다(실제로 겪은 문제 — 이 로직 자체는 이미
# _resolve_root_and_global_scale에 완성돼 있었고, 이름 매칭만
# 놓치고 있었음).
_PELVIS_PAT = re.compile(r"(?i)^(pelvis|hips?)$")


_SPINE_PAT   = re.compile(r"(?i)(spine)")
_NECK_PAT    = re.compile(r"(?i)^neck($|[_.\d])")
_HEAD_PAT    = re.compile(r"(?i)^head$")
_CLAV_PAT    = re.compile(r"(?i)(clavicle|(?:^|_)clav($|[_.\d]))")
_ARM_PAT     = re.compile(r"(?i)(upperarm|upper_arm|^arm($|[_.\d]))")
_FOREARM_PAT = re.compile(r"(?i)(forearm|lowerarm|lower_arm)")
_THIGH_PAT   = re.compile(r"(?i)(thigh|upperleg|upper_leg|upleg)")
_CALF_PAT    = re.compile(
    r"(?i)(calf|(?:^|_)shin($|[_.\d])|lowerleg|lower_leg|(?<!up)leg$)"
)
_HAND_PAT    = re.compile(r"(?i)^hand$")
_FOOT_PAT    = re.compile(r"(?i)^(foot|ankle)$")


# 턱(jaw)은 따로 판정하지 않는다 — 애드본으로 지원하기로 결정.
# jaw·mech_jaw 등은 머리 아래 일반 뼈로 흘러가 애드본(FK 컨트롤)이 된다.


# 눈 — 앞에 단어가 붙어도(mech_eye_l, char_mech_eye_L) 마지막 토큰이 eye(_사이드)면
# 눈으로 본다. eye 뒤에 글자가 이어지면(eyelid·eyebrow·eyeball)
# 눈이 아니고, 단어 중간의 eye(monkeye)도 잡지 않는다.
_EYE_PAT     = re.compile(
    r"(?i)^(?:[a-z0-9]+[_.])*eye([_.]?(l|r|left|right))?$"
    r"|^(l|r|left|right)[_.]?eye$"
)


_TWIST_PAT   = re.compile(
    r"(?i)((?:^|_)twist($|[_.\d])|(?:^|_)roll[a-z]?($|[_.\d]))"
)


# 프랍(무기 · 소품을 붙이는 뼈) — 애드본 중 이 이름이면 prop으로 분류(Blender판과 같은 규칙).
# 애드본은 몸에 붙은 부착물(머리카락 · 치마 …)을 상정한 것이고, 무기처럼 몸 밖 물건을 쥐는 자리는 따로 본다.
# Genshin: WeaponL/R · PRIVATE_WeaponRoot… · CatalystL/R
# Honkai: Star Rail: Weapon… · WuQi(武器) · Gun_ · Spear_ · Sword… · …Hilt · dagger… · Truncheon_
# 다른 뜻과 겹칠 수 있는 이름(Blade · Bow …)과 캐릭터 전용 소품 이름은 넣지 않는다(애드본으로).
# gun · spear · sword · hilt는 앞뒤가 소문자가 아닐 때만(Gunnar 같은 이름에 걸리지 않게)
_PROP_PAT = re.compile(r"(?i:weapon|wuqi|catalyst|dagger|truncheon)"
                       r"|(?i:(?:^|[_.\s])prop(?=$|[_.\s\d]))"
                       r"|(?<![a-z])(?:[Gg]un|[Ss]pear|[Ss]word|[Hh]ilt)(?![a-z])")


def is_prop_bone(name):
    return bool(_PROP_PAT.search(name))


_SHARE_BONE_PAT = re.compile(r"(?i)(share|corrective).?(bone|jnt|joint)")


# 언리얼 엔진 매니킨(Mannequin) 표준 스켈레톤에 항상 딸려오는 IK
# 리타겟팅 전용 본들 — ik_hand_root/ik_hand_gun/ik_hand_l/ik_hand_r/
# ik_foot_root/ik_foot_l/ik_foot_r 등. DCC 쪽에서 실제로 스킨/디폼에
# 관여하는 본이 아니라, 언리얼 런타임의 IK 리타겟팅 시스템이 내부적
# 으로 참조하는 순수 레퍼런스 포인트라서, addbone(extra)으로도 잡지
# 않고 컴포넌트 감지 단계에서 아예 통째로 배제한다. "ik_"로 시작하는
# 이름 전체가 이 컨벤션이라 접두어 하나로 충분히 특정된다.
_UE_IK_HELPER_PAT = re.compile(r"(?i)^ik_")


_FB_TOKEN_PAT = re.compile(r"(?i)(^|_)(f|b|m|t|u)(_|$)")


# 풀어쓴 방향 단어 — F/B/M/T/U 같은 한 글자 약어 대신 front/back
# 처럼 단어 그대로 쓰는 문화권/스튜디오 컨벤션 대응. 위치(접두사/
# 중간/접미사) 무관하게 단어 자체가 있으면 인식한다.
# 주의: "upper"/"lower"는 일부러 뺐다 — "upperarm"/"lowerarm"/
# "upperleg"/"lowerleg"처럼 이미 신체 부위 이름 자체에 쓰이는
# 단어라(_FB_BODY_PART_TOKENS에도 있음), 방향 단어로 넣으면
# "upperarm_l" 자신이 "신체부위+방향" 조합으로 오판되어 팔 전체가
# corrective로 잘못 흡수되는 버그가 있었다.
_DIRECTION_WORD_PAT = re.compile(
    r"(?i)(front|back|outer|inner|top|under|side)"
)


_FB_BODY_PART_TOKENS = re.compile(
    r"(?i)(thigh|upperleg|femur|uleg|^leg(_|$)|_leg(_|$)"
    r"|calf|shin|lowerleg"
    r"|upperarm|uarm|^arm|arm_|_arm(_|$)"
    r"|forearm|lowerarm"
    r"|shoulder|clavicle|clav"
    r"|knee|elbow|wrist|hip|ankle)"
)


# "Spo"(Support의 약자) — 일부 리그에서 볼륨/근육 보정골에 쓰는
# 접미사/중간 토큰.
# "_Spo_"/"_SpoF"/"RollB_SpoF"처럼 위치 무관하게 등장한다. 단독
# 토큰이어야 하며("Sponge" 같은 무관한 단어와 혼동되지 않도록),
# 뒤에 대문자 방향 토큰이나 숫자가 바로 이어질 수도 있어 경계를
# 유연하게 잡는다.
_SUPPORT_PAT = re.compile(r"(?i)(^|_)spo(_|[A-Z0-9]|$)")


# 리본 리그(Bend) 전용 본 — bend/bendy. 극단적 포즈까지 커버하는
# 다축 디포메이션용으로, twist/roll(단순 비틀림 분산)보다 훨씬
# 정교한 상위 기법이라 별도 comp_type("bend")으로 분류한다. 실제
# 리본 서페이스/폴리클 빌드 로직은 이 플러그인이 아직 지원하지
# 않고, 분류만 정확히 해서 사용자에게 넘긴다.
_BEND_PAT = re.compile(r"(?i)((?:^|_)bend($|[_.\d])|(?:^|_)bendy($|[_.\d]))")


def is_bend_bone(name: str) -> bool:
    """이름에 bend/bendy 토큰이 있으면 True. corrective 판정보다
    항상 먼저 확인해야 한다 — Spo/Roll이 같이 있어도 bend가 있으면
    무조건 bend로 분류한다(리본 리그 서브 본에 보정용 이름이 같이
    붙는 경우는 실질적으로 드물다고 판단해, 이 경우 구조 설계를
    단순하게 유지한다)."""
    return bool(_BEND_PAT.search(name))


def is_corrective_bone(name: str) -> bool:
    """
    본 이름이 보정용 본(Corrective Joint)인지 통합 판별한다.

    우선순위(위에서부터 순서대로 확인):
      0. bend/bendy 토큰이 있으면 무조건 False(corrective 아님) —
         리본 리그(Bend)는 별도 comp_type("bend")으로 분류되므로,
         Spo/Roll이 같이 붙어 있어도 corrective로 뺏기지 않는다.
      1. "Spo"(Support) 단독 토큰 — Roll이 같이 있어도(예:
         "LeftArm_RollB_SpoF") corrective가 이긴다. Spo가 실제
         역할(보정)을 더 구체적으로 말해주는 토큰이라고 판단.
      2. ShareBone/ShareJnt/ShareJoint/CorrectiveBone/CorrectiveJoint
         처럼 단어 자체로 명시된 경우 (_SHARE_BONE_PAT).
      3. L_Elbow_F, Knee_B, Elbow_Front처럼 신체 부위 토큰 +
         방향 토큰(F/B/M/T/U 약어 또는 front/back/outer/inner/top/
         under/upper/lower/side 같은 풀어쓴 단어) 조합 — 약어만으로는
         'Foot'/'Bone'/'Middle' 같은 무관한 이름과 혼동되므로, 반드시
         _FB_BODY_PART_TOKENS와 함께 있을 때만 corrective로 인정한다.
         위치(접두사/중간/접미사)는 무관 — search()라 어디에 있어도
         잡힌다.
    """
    if is_bend_bone(name):
        return False
    if _SUPPORT_PAT.search(name):
        return True
    if _SHARE_BONE_PAT.search(name):
        return True
    if _FB_TOKEN_PAT.search(name) and _FB_BODY_PART_TOKENS.search(name):
        return True
    if _DIRECTION_WORD_PAT.search(name) and _FB_BODY_PART_TOKENS.search(name):
        return True
    return False


# Cup 뼈(손바닥 중수골) 단서 — hand와 손가락 01 사이 구간의 이름
_CUP_PAT = re.compile(r"(?i)(metacarpal|meta|cup|palm)")

_FINGER_PAT  = re.compile(
    r"(?i)(thumb|index|middle|(?:^|_)ring(?=$|[_.\d\s])|pinky)"
    r"(?:[_\s]?\d+)?"
)

# 번호까지 붙은 손가락 마디 이름(index_l_01 · index_01_l) — 옆에 달린 장식 뼈와 확실히 구분된다
_FINGER_SEG_PAT = re.compile(
    r"(?i)^(?:thumb|index|middle|ring|pinky)_(?:[lr]_\d+|\d+_[lr])$"
)

_TOE_PAT     = re.compile(
    r"(?i)(^ball$|bigtoe|indextoe|middletoe|ringtoe|pinkytoe"
    r"|^toebase$|toe_?base"
    r"|^toe[_\s]|[_\s]toe$|^toe\d*$|toe[_\s]?\d+)"
)


_BALL_PAT    = re.compile(r"(?i)^ball$")

# 순수 참조점(엔드 이펙터, 항상 스킨 없음) 이름 패턴 — "HeadTop_End",
# "LeftToe_End"처럼 "_End"/" End"로 끝나거나 "end" 단독인 경우.
# 컨트롤러 설계 대상이 아니라 별도 "End_Bone" 카테고리로 분류한다
# (toe_end만 예외 — Leg core IK가 CopyBone 재활용 목적으로 직접
# 찾아 쓰지만, comp.joints/셰이프 지정 목록에서는 똑같이 빠진다).
#
# 두 패턴을 OR로 묶는다:
#   _END_PAT       — 구분자(_/공백) 뒤에 오거나 단독인 "end"
#                     ("toe_end"/"Toe_End"/"END" 등, 대소문자 무시)
#   _END_CAMEL_PAT — 구분자 없이 캠멀케이스로 바로 붙는 경우
#                     ("ToeEnd"/"toeEnd") — 대소문자 구분(일부러):
#                     소문자 바로 뒤에 정확히 대문자 "E"로 시작하는
#                     "End"가 와야 매치되므로, "legend"/"trend"/
#                     "blend"/"friend" 같은 흔한 영단어(뒤가 전부
#                     소문자)는 안전하게 걸러진다.
_END_PAT       = re.compile(r"(?i)(?:^|[_.\s])end$")
_END_CAMEL_PAT = re.compile(r"[a-z]E[Nn][Dd]$")

_FINGER_ORDER = {"index":0,"middle":1,"ring":2,"pinky":3,"thumb":4,"finger":5}


_TOE_ORDER    = {"index":0,"middle":1,"ring":2,"pinky":3,"thumb":4,
                 "ball":5,"toe":6}


class SkeletonAnalyzer:

    def detect_lineage_structure(self, root_joint: str) -> dict:
        """thigh/spine의 부모를 비교해서, 이름이 아니라 순수 구조로
        COG 존재 여부를 판정한다.

        판정 원리:
            thigh의 부모 == spine의 부모  → 형제 관계 → COG 없음
                (그 공통 부모가 Pelvis 역할 — 바이패드 계보)
            thigh의 부모 != spine의 부모  → 형제 아님 → COG 있음
                (spine의 부모가 COG — 애니메이션용 계보)

        이름을 전혀 안 보는 이유: 골반 역할인데 이름이 "Root"인 뼈처럼,
        노드 이름이 실제 역할과 다른 경우(구세대 애니메이션 네이밍을
        그대로 승계한 경우)가 실존해서, 이름 기반 판정은 이런 케이스를
        놓친다.

        아직 check_hierarchy와 엮지 않은 독립 함수 — 결과만 반환하고
        어떤 노드도 만들거나 바꾸지 않는다(순수 조회).

        Returns:
            성공 시: {
                "detected": True,
                "has_cog": bool,
                "common_parent": str,  # has_cog=False면 이게 Pelvis 역할,
                                        # True면 spine의 부모(=COG)
                "thigh_parent": str,
                "spine_parent": str,
            }
            실패 시: {"detected": False, "reason": str}
        """
        try:
            import maya.cmds as cmds
        except ImportError:
            return {"detected": False, "reason": tr("Maya 환경이 아님")}

        if not cmds.objExists(root_joint):
            return {"detected": False, "reason": tr("'{p0}' 노드가 없음", p0=root_joint)}

        all_joints = cmds.listRelatives(
            root_joint, allDescendents=True, type="joint", fullPath=True
        ) or []

        def _find(pat):
            # 트위스트(_TWIST_PAT: twist/roll)나 보정본(is_corrective_
            # bone: share/corrective/Spo/F,B,M,T,U 등 전부 포함), 리본
            # 리그(is_bend_bone: bend/bendy) 본은 이름에 "thigh"/
            # "spine"이 들어가 있어도(예: thigh_twist_l_1,
            # thigh_l_Spo_D_front, thigh_bend_01) 진짜 thigh/spine이
            # 아니므로 제외한다 — 이런 본의 부모는 Pelvis가 아니라
            # 체인 안의 다른 Spo 본 자신이라, 안 걸러내면 "부모가
            # 여러 개"로 잘못 판정된다. (예전엔 _SHARE_BONE_PAT만
            # 확인해서 Spo 서브본이 안 걸러지는 버그가 있었음 —
            # is_corrective_bone()으로 통일해서 Spo까지 정확히 잡는다.)
            return [
                j for j in all_joints
                if pat.search(j.split("|")[-1])
                and not _TWIST_PAT.search(j.split("|")[-1])
                and not is_corrective_bone(j.split("|")[-1])
                and not is_bend_bone(j.split("|")[-1])
            ]

        thigh_candidates = _find(_THIGH_PAT)
        spine_candidates = _find(_SPINE_PAT)

        if not thigh_candidates:
            return {"detected": False, "reason": tr("thigh(다리) 조인트를 못 찾음"),
                    "all_joint_count": len(all_joints)}
        if not spine_candidates:
            return {"detected": False, "reason": tr("spine(척추) 조인트를 못 찾음"),
                    "thigh_candidates": thigh_candidates,
                    "all_joint_count": len(all_joints)}

        def _parent_of(j):
            p = cmds.listRelatives(j, parent=True, fullPath=True)
            return p[0] if p else None

        thigh_parents = {_parent_of(j) for j in thigh_candidates}
        if len(thigh_parents) > 1:
            return {"detected": False,
                    "reason": tr("좌우 thigh의 부모가 서로 다름(비대칭 스켈레톤)"),
                    "thigh_candidates": thigh_candidates,
                    "thigh_parents": sorted(thigh_parents)}

        thigh_parent = next(iter(thigh_parents))

        # spine_candidates는 Maya의 allDescendents=True 특성상 깊은
        # 조인트(spine_05 등)부터 반환되는 경향이 있어서, [0]을 그냥
        # 쓰면 체인 중간 조인트를 잘못 집을 수 있다 — "자기 부모가
        # spine 패턴이 아닌" 조인트가 진짜 체인의 시작점(spine_01)이다.
        def _is_spine_root(j):
            p = _parent_of(j)
            if p is None:
                return True
            return not _SPINE_PAT.search(p.split("|")[-1])

        spine_roots = [j for j in spine_candidates if _is_spine_root(j)]
        if not spine_roots:
            return {"detected": False,
                    "reason": tr("spine 체인의 시작점을 찾지 못함"),
                    "spine_candidates": spine_candidates}

        spine_root = spine_roots[0]
        spine_parent = _parent_of(spine_root)

        if thigh_parent is None or spine_parent is None:
            return {"detected": False, "reason": tr("부모 조인트를 찾지 못함"),
                    "thigh_candidates": thigh_candidates,
                    "spine_candidates": spine_candidates}

        has_cog = (thigh_parent != spine_parent)

        return {
            "detected": True,
            "has_cog": has_cog,
            "common_parent": spine_parent if has_cog else thigh_parent,
            "thigh_parent": thigh_parent,
            "spine_parent": spine_parent,
            "spine_root": spine_root,
            "thigh_candidates": thigh_candidates,
            "spine_candidates": spine_candidates,
        }

    def _resolve_root_and_global_scale(self, root_joint: str, global_scale_on: bool = True,
                                       up_axis: str = "Z"):
        """입력 노드를 보고, 진짜 root_joint랑 GlobalScale 연결 대상을
        한 번에 결정한다. check_hierarchy 안에 흩어져 있던 판별 로직을
        여기 하나로 모았다 — 동작(세 규칙)은 이전과 완전히 동일하고,
        코드 구조만 정리한 것.

        확정된 세 규칙:
            1. Root(joint) + 상위 null 없음
               → GlobalScale_bone 새로 생성, Root를 그 자식으로
            2. Root(joint) + 이미 어떤 null의 자식으로 존재
               → 그 null을 GlobalScale 대상으로 그대로 사용(뭐였든 안 따짐)
            3. COG(또는 바이패드용 Pelvis)가 단독으로 존재
               → "Root"라는 이름으로 null 새로 생성,
                 그 null이 Root 역할과 GlobalScale 대상을 동시에 겸함

        Returns:
            (root_joint, root_is_null, global_scale_target,
             global_scale_target_is_root)
        """
        import maya.cmds as cmds

        root_is_null = False
        global_scale_target = None
        global_scale_target_is_root = False

        # 글로벌 스케일 끔 — 예전에 플러그인이 만든 GlobalScale_bone이
        # 루트의 부모로 남아 있으면 루트 뼈를 월드로 빼고(월드 자세 유지) 그 널을 지운다.
        # 사용자가 만든 널(규칙 2)은 이름·표시 속성으로 구분해 건드리지 않는다.
        _in_short = self._short_name(root_joint)
        _in_cog_pelvis = bool(_COG_PAT.match(_in_short) or _PELVIS_PAT.match(_in_short))
        if not global_scale_on and cmds.objExists(root_joint) and not _in_cog_pelvis:
            # (규칙 3 — COG·Pelvis 위의 root 널은 루트 역할이라 절대 지우지 않는다)
            _par = cmds.listRelatives(root_joint, parent=True, fullPath=True)
            if _par:
                _pn = _par[0]
                _ours = (cmds.nodeType(_pn) != "joint"
                         and (_pn.split("|")[-1].startswith("GlobalScale_bone")
                              or cmds.attributeQuery("rbGlobalScaleNull", node=_pn, exists=True))
                         and not cmds.listRelatives(_pn, parent=True)
                         and len(cmds.listRelatives(_pn, children=True) or []) == 1)
                if _ours:
                    root_joint = cmds.parent(root_joint, world=True)[0]
                    cmds.delete(_pn)
                    _log_fn = getattr(self, "_log_fn", None)
                    if _log_fn:
                        _log_fn(tr("글로벌 스케일 끔 — 플러그인이 만든 {p0}를 지우고 루트를 최상위로(자세 유지)", p0=_pn.split('|')[-1]))

        # 트리거 조건: 입력한 노드가 COG 또는 Pelvis 패턴에 매치될
        # 때만(=규칙 3) 승격을 고려한다. 단순히 "이름이 root답지
        # 않다"는 너무 넓은 기준이라, 이도저도 아닌 이름까지 전부
        # 승격시켜버리는 문제가 있었다 — COG/Pelvis로 명확히 판별될
        # 때만 승격한다. 이 게이트가 없으면, 예를 들어 일반 root
        # (joint)가 이미 null 부모를 갖고 있는 흔한 케이스에서 그
        # null로 승격시켜버리면 get_ch() 순회가 엉뚱한 데서 시작해
        # COG/Pelvis를 둘 다 못 찾게 되는 부작용이 생긴다.
        _input_short = self._short_name(root_joint)
        _input_is_cog_or_pelvis = bool(
            _COG_PAT.match(_input_short) or _PELVIS_PAT.match(_input_short))

        # 입력 노드에게 이미 부모가 있고, 그 부모가 "더 위에 부모가
        # 없는 null"이면서, 입력이 COG/Pelvis 패턴일 때만 그 null을
        # 진짜 Root로 승격한다(규칙 3의 한 형태).
        if not _input_is_cog_or_pelvis:
            pass
        else:
            _input_parent = cmds.listRelatives(root_joint, parent=True, fullPath=True)
            if _input_parent:
                _candidate = _input_parent[0]
                _candidate_is_null = (cmds.nodeType(_candidate) != "joint")
                _candidate_has_parent = bool(
                    cmds.listRelatives(_candidate, parent=True, fullPath=True))
                if _candidate_is_null and not _candidate_has_parent:
                    root_joint = _candidate

        # Root 자신의 타입을 먼저 확인해둔다(뒤에서 cmds.parent()로
        # 이름이 바뀌기 전에 확인해야 함).
        root_is_null = (cmds.nodeType(root_joint) != "joint")

        existing_parent = cmds.listRelatives(root_joint, parent=True, fullPath=True)
        if not existing_parent and not global_scale_on and not _input_is_cog_or_pelvis \
                and not root_is_null:
            pass        # 글로벌 스케일 끔 — GlobalScale_bone을 만들지 않고 루트 뼈가 최상위
        elif not existing_parent:
            if root_is_null:
                # 규칙 3의 다른 형태 — 입력 자신이 이미 null이고 부모도
                # 없으면, 그 자체가 Root이자 GlobalScale 대상.
                global_scale_target = root_joint
                global_scale_target_is_root = True
            else:
                # 규칙 1(일반 root) 또는 규칙 3(COG/Pelvis 단독 존재,
                # 부모도 없는 경우) — 새 null 생성. COG/Pelvis면
                # "root"라는 이름으로(역할과 이름을 맞추기 위해),
                # 아니면 예전처럼 "GlobalScale_bone"으로.
                _new_null_name = "root" if _input_is_cog_or_pelvis else "GlobalScale_bone"
                if not cmds.objExists(_new_null_name):
                    global_scale_grp = cmds.group(empty=True, name=_new_null_name)
                    # 플러그인이 만든 GlobalScale_bone 표시(끔으로 다시 분석할 때 구분용).
                    # 루트 역할 root 널(규칙 3)엔 달지 않는다
                    if _new_null_name == "GlobalScale_bone":
                        cmds.addAttr(global_scale_grp, longName="rbGlobalScaleNull",
                                     attributeType="bool", defaultValue=True)
                else:
                    global_scale_grp = _new_null_name

                # 회전(업벡터 Z를 만들기 위한 Rx=-90)을 .rotate가
                # 아니라 offsetParentMatrix에 구성한다 — 언리얼 이식
                # 시 트랜스폼 채널(translate/rotate/scale)에 쓰레기값이
                # 안 남고 깨끗하게 0/0/1로 유지되도록. "root"든
                # "GlobalScale_bone"이든 새로 만드는 null은 전부 이
                # 처리를 받는다.
                #
                # 반드시 parent를 걸기 "전에" 설정해야 한다 — parent
                # 먼저 걸고 나중에 OPM을 바꾸면, 자식은 이미 "부모가
                # identity였을 때" 기준으로 보정된 채로 붙어있는
                # 상태라, 나중에 부모의 OPM이 바뀌면 그 보정이 안
                # 맞아서 전체 하위 계층이 같이 돌아가버린다(누워버림).
                # 아웃라이너 드래그가 "그 순간의 최종 상태" 기준으로
                # 정확히 보정해주는 것과 같은 원리로, 스크립트에서도
                # 부모의 최종 상태를 먼저 확정한 뒤에 parent를 걸어야
                # 마야가 자식을 올바르게 보정한다.
                # 업벡터 옵션(Plugin Setting): Z(Unreal) = Rx −90, Y(Unity) = 회전 없음.
                import maya.api.OpenMaya as om
                import math
                _rx = -90 if (up_axis or "Z").upper() != "Y" else 0
                _opm_rot = om.MEulerRotation(math.radians(_rx), 0, 0)
                _opm_mat = _opm_rot.asMatrix()
                cmds.setAttr(f"{global_scale_grp}.offsetParentMatrix",
                             list(_opm_mat), type="matrix")
                if not cmds.attributeQuery("rbUpAxis", node=global_scale_grp, exists=True):
                    cmds.addAttr(global_scale_grp, longName="rbUpAxis", dataType="string")
                cmds.setAttr(f"{global_scale_grp}.rbUpAxis", "Y" if _rx == 0 else "Z", type="string")
                self._top_created = True

                _new_joint_path = cmds.parent(root_joint, global_scale_grp)[0]
                if not _input_is_cog_or_pelvis:
                    root_joint = _new_joint_path
                else:
                    root_joint = global_scale_grp
                    root_is_null = True
                    global_scale_target = root_joint
                    global_scale_target_is_root = True

        if not cmds.objExists(root_joint):
            return root_joint, root_is_null, global_scale_target, global_scale_target_is_root

        full_roots = cmds.ls(root_joint, long=True)
        if full_roots:
            root_joint = full_roots[0]

        # Root 자신이 GlobalScale 대상인 경우, 위에서 설정한
        # global_scale_target은 아직 풀패스 변환 전(짧은 이름) 값일 수
        # 있다 — 여기서 최신 root_joint(풀패스)로 다시 맞춰서 두 필드
        # 표기가 항상 일치하게 한다.
        if global_scale_target_is_root:
            global_scale_target = root_joint

        # 규칙 2 — 위에서 이미 대상이 정해지지 않았으면(=Root 자신이
        # 대상인 경우가 아니면), 지금 부모가 곧 GlobalScale 대상이다.
        # 원래 뭐였든 상관없이 "부모"라는 사실
        # 하나로 정의한다.
        if not global_scale_target_is_root:
            _gs_parent = cmds.listRelatives(root_joint, parent=True, fullPath=True)
            if _gs_parent:
                global_scale_target = _gs_parent[0]

        if not global_scale_on:
            # 끔 — 규칙 2(사용자 널)·규칙 3(루트 역할 널)은 그대로 두고 연결 대상만 없앤다
            global_scale_target = None
            global_scale_target_is_root = False
        return root_joint, root_is_null, global_scale_target, global_scale_target_is_root

    # ── Mixamo 정규화 → rig_normalizers.py로 옮김 ──
    # 키 정리·리네임·오리엔트 초기화·preferredAngle 본체는 rig_normalizers의
    # mixamo_* 함수에 있다. 아래는 UI 등 기존 호출을 그대로 살리는 같은 이름의
    # 껍데기와, 분석 쪽(끝단 손가락 판정 등)에서도 쓰는 상수 연결이다.
    _MIXAMO_BASE_RENAME_MAP = _rn.MIXAMO_BASE_RENAME_MAP
    _MIXAMO_FINGER_RE = _rn.MIXAMO_FINGER_RE
    _MIXAMO_PREFERRED_ANGLES = _rn.MIXAMO_PREFERRED_ANGLES

    def clear_mixamo_keys(self, root_joint: str) -> int:
        """→ rig_normalizers.mixamo_clear_keys(본체)."""
        return _rn.mixamo_clear_keys(root_joint, log=self._log_mixamo_orient)

    def rename_mixamo_rig(self, root_joint: str) -> int:
        """→ rig_normalizers.mixamo_rename_rig(본체)."""
        return _rn.mixamo_rename_rig(root_joint, self._guess_side,
                                     log=self._log_mixamo_orient,
                                     raw_log=getattr(self, "_log_fn", None))

    def fix_mixamo_orient(self, root_joint: str) -> dict:
        """→ rig_normalizers.mixamo_fix_orient(본체)."""
        return _rn.mixamo_fix_orient(root_joint, log=self._log_mixamo_orient)

    def set_mixamo_preferred_angles(self) -> int:
        """→ rig_normalizers.mixamo_set_preferred_angles(본체)."""
        return _rn.mixamo_set_preferred_angles(log=self._log_mixamo_orient)

    def _log_mixamo_orient(self, msg: str):
        _log_fn = getattr(self, "_log_fn", None)
        if _log_fn:
            _log_fn(tr("Mixamo 오리엔트 초기화: {p0}", p0=msg))

    def check_hierarchy(self, root_joint: str, global_scale_on: bool = True,
                        up_axis: str = "Z") -> HierarchyCheckResult:
        """
        root \uc544\ub798 2~3\ub2e8\uacc4\ub97c \ud0d0\uc0c9\ud574 root/COG/pelvis \uc874\uc7ac \uc5ec\ubd80\ub97c \ubc18\ud658.
        UI\uc5d0\uc11c \uc774 \uacb0\uacfc\ub97c \uccb4\ud06c\ubc15\uc2a4\ub85c \ubcf4\uc5ec\uc900\ub2e4.
        """
        result = HierarchyCheckResult()
        try:
            import maya.cmds as cmds
        except ImportError:
            # Mock
            result.root        = root_joint
            result.root_exists = True
            result.cog         = "COG"
            result.cog_exists  = True
            result.pelvis      = "pelvis"
            result.pelvis_exists = True
            return result

        if not cmds.objExists(root_joint):
            return result

        # Mixamo 표준 리그 감지 — 조인트 이름에 "mixamorig:" 네임스페이스
        # 접두사가 있으면 True(여러 캐릭터를 임포트하면 "mixamorig1:",
        # "mixamorig2:"처럼 번호가 붙는 경우도 흔해서, 정확히 일치가
        # 아니라 부분 포함으로 느슨하게 판정한다). 이름 흔적은 여기서
        # 먼저 확인 — 아직 root_joint가 원본 입력값(재할당 전)일
        # 때라야 정확하다.
        result.is_mixamo = "mixamorig" in root_joint.split("|")[-1].lower()

        result.global_scale_on = bool(global_scale_on)
        result.up_axis = "Y" if (up_axis or "Z").upper() == "Y" else "Z"
        self._top_created = False
        (root_joint, result.root_is_null, result.global_scale_target,
         result.global_scale_target_is_root) = \
            self._resolve_root_and_global_scale(root_joint, global_scale_on, result.up_axis)
        # 최상위 노드와 실제 업벡터 — 기존 널·부모는 건드리지 않으므로 선택과 다를 수 있다(UI가 경고)
        try:
            _top = root_joint if cmds.objExists(root_joint) else None
            while _top:
                _p = cmds.listRelatives(_top, parent=True, fullPath=True)
                if not _p:
                    break
                _top = _p[0]
            result.top_node = _top
            result.top_up_axis = node_up_axis(_top) if _top else ""
            result.top_created = bool(getattr(self, "_top_created", False))
        except Exception:  # noqa: BLE001
            pass

        # mixamoRig 마커 어트리뷰트 확인은 반드시 위 재할당 "이후"에
        # 해야 한다 — 마커는 오리엔트 초기화 때 실제 root 널(COG/
        # Pelvis가 승격된 "root")에 남겨지는데, 재할당 전의 root_
        # joint(예: Hips 조인트 자체)를 대상으로 확인하면 항상 못
        # 찾는다(실제로 겪은 문제 — 이름 흔적은 오리엔트
        # 초기화 후 사라지므로, 이 마커가 플러그인 재시작 후 감지의
        # 유일한 단서가 된다).
        # mixamoRig 마커 자체는 is_mixamo 판정(이름 기반으로 이미
        # True일 수 있음)과 무관하게 항상 따로 확인한다 — 이 마커의
        # "존재"만이 곧 "오리엔트 초기화가 이미 끝났다"는 신호라서,
        # is_mixamo가 이미 True라고 이 확인 자체를 건너뛰면 안 된다.
        # 일반화 표시(rigSource·축 고정값·mixamoRig·rbUpAxis)는 최상위 널과 그 밑 조인트 양쪽에 둔다 —
        # 한쪽을 지웠어도(널을 지우고 FBX로 다시 받기 등) 남은 쪽에서 다시 채운다(core/rig_markers.py).
        if cmds.objExists(root_joint):
            try:
                from . import rig_markers as _rm
                _synced = _rm.sync(root_joint)
                _log_fn = getattr(self, "_log_fn", None)
                if _synced and _log_fn:
                    _log_fn(tr("일반화 표시를 최상위 널과 맨 위 조인트에 맞췄습니다: {p0}",
                               p0=", ".join(sorted(set(_synced)))))
                if _rm.read(root_joint).get(_rm.MIXAMO_ATTR):
                    result.is_mixamo = True
                    result.mixamo_orient_done = True
            except Exception:
                pass

        if not cmds.objExists(root_joint):
            return result

        if result.global_scale_target:
            try:
                result.global_scale_target_locked = any(
                    cmds.getAttr(f"{result.global_scale_target}.{ax}", lock=True)
                    for ax in ("scaleX", "scaleY", "scaleZ")
                )
            except Exception:
                result.global_scale_target_locked = False

        short = root_joint.split("|")[-1]


        if _ROOT_PAT.match(short):
            result.root        = root_joint
            result.root_exists = True
        else:

            result.root        = root_joint
            result.root_exists = True


        def get_ch(j):
            return cmds.listRelatives(j, children=True, type="joint", fullPath=True) or []

        _root_children = get_ch(root_joint)

        for ch1 in _root_children:
            s1 = self._short_name(ch1)
            if _COG_PAT.match(s1):
                result.cog        = ch1
                result.cog_exists = True

                _cog_children = get_ch(ch1)
                for ch2 in _cog_children:
                    s2 = self._short_name(ch2)
                    if _PELVIS_PAT.match(s2):
                        result.pelvis        = ch2
                        result.pelvis_exists = True
                        break
            elif _PELVIS_PAT.match(s1):
                result.pelvis        = ch1
                result.pelvis_exists = True


        # 순수 구조 기반(이름 무관) 계보 감지 — 위의 이름 기반 판정과는
        # 별개로 새 필드에 채운다(기존 필드는 안 건드림).
        _lineage = self.detect_lineage_structure(root_joint)
        if _lineage.get("detected"):
            result.lineage_detected = True
            result.has_cog = _lineage["has_cog"]
            result.root_pelvis_same_node = (
                not _lineage["has_cog"]
                and _lineage["common_parent"] == root_joint
            )
            # has_cog=True인데, spine의 부모(=COG 역할)가 다른 데 있는
            # 별도 노드가 아니라 지금 검사 중인 root_joint 자기 자신이면
            # — "아래에 별도 COG가 하나 더 있다"가 아니라 "입력한 이
            # 노드 자체가 이미 COG 역할"이라는 뜻이다.
            result.root_cog_same_node = (
                _lineage["has_cog"]
                and _lineage["spine_parent"] == root_joint
            )
            # 다리와 척추가 둘 다 Pelvis 밑이어도, 그 Pelvis 바로 위에 COG 뼈가 따로 있으면(Root → COG →
            # Pelvis, 예: Honkai Impact 3rd) COG 있는 구조다. 부모 비교만으로는 '없음'이 나온다.
            if (not result.has_cog and result.cog_exists and result.pelvis_exists
                    and _lineage["common_parent"] == result.pelvis
                    and result.pelvis.rsplit("|", 1)[0] == result.cog):
                result.has_cog = True

        # Mixamo 표준 리그면, Hips를 여기서(계층 검사 단계) 바로
        # "Pelvis"로 실제 리네이밍한다 — rename_mixamo_rig(컴포넌트
        # 분석 직전, 나중 단계)이 아니라 여기서 하는 이유는, 계층
        # 검사가 이미 "이게 Mixamo 리그다(is_mixamo)"와 "이 노드가
        # Pelvis 역할이다(pelvis 패턴 매치)"를 둘 다 판별해낸
        # 시점이기 때문이다 — 판별과 실행을 분리하지 않고 여기서
        # 바로 처리한다. rename_mixamo_rig는
        # 여전히 Hips 자체는 건드리지 않는다(이미 여기서 끝났으니).
        if result.is_mixamo and result.pelvis and cmds.objExists(result.pelvis):
            _pelvis_short = self._short_name(result.pelvis)
            if _pelvis_short != "Pelvis":
                if cmds.objExists("Pelvis") and "Pelvis" != _pelvis_short:
                    _log_fn = getattr(self, "_log_fn", None)
                    if _log_fn:
                        _log_fn(
                            tr("Mixamo Hips→Pelvis 리네이밍: \"Pelvis\"가 이미 "
                            "존재해 건너뜀")
                        )
                else:
                    _new_pelvis = cmds.rename(result.pelvis, "Pelvis")
                    result.pelvis = cmds.ls(_new_pelvis, long=True)[0]

        return result


    def analyze_from_root(
        self,
        root_joint: str,
        hier: Optional[HierarchyCheckResult] = None,
    ) -> List[DetectedComponent]:
        """
        hier: check_hierarchy() \uacb0\uacfc (UI \uccb4\ud06c\ubc15\uc2a4 \ubc18\uc601 \ud6c4).
        None\uc774\uba74 \ub0b4\ubd80\uc5d0\uc11c \uc790\ub3d9 \ud638\ucd9c.
        """
        try:
            import maya.cmds as cmds
        except ImportError:
            return self._mock_analyze(root_joint)

        if not cmds.objExists(root_joint):
            raise ValueError(tr("조인트를 찾을 수 없습니다: '{p0}'", p0=root_joint))


        full_roots = cmds.ls(root_joint, long=True)
        if full_roots:
            root_joint = full_roots[0]

        if hier is None:
            hier = self.check_hierarchy(root_joint)

        results:        List[DetectedComponent] = []
        visited:        set  = set()
        # 언리얼 IK 리타겟팅 전용 본으로 배제된 조인트들을 기록해둔다
        # — 컴포넌트로는 안 만들지만, Skeleton Analyzer 리스트 맨
        # 끝에 "제외됨" 섹션으로 보여주기 위해(완전히 침묵 배제하면
        # 사용자가 "왜 안 보이지" 헷갈릴 수 있어서, 투명하게 노출).
        excluded_ue_ik: List[str] = []
        # 순수 참조점(엔드 이펙터) 본들 — finger/toe 등 체인 끝에
        # 붙는, 컨트롤러 설계 대상이 아닌 본. comp.joints에서 빼서
        # 이 리스트에 담아뒀다가, 맨 끝에 "End_Bone" 섹션으로 별도
        # 노출한다(excluded_ue_ik와 같은 패턴).
        end_bones: List[str] = []
        finger_bucket:  Dict[str, Dict[str, List[str]]] = {"L":{}, "R":{}, "C":{}}
        cup_bucket:     Dict[str, Dict[str, List[str]]] = {"L":{}, "R":{}, "C":{}}
        toe_bucket:     Dict[str, Dict[str, List[str]]] = {"L":{}, "R":{}, "C":{}}
        twist_bucket:   Dict[str, List[Tuple[str, List[str]]]] = {"L":[], "R":[], "C":[]}

        _end_side_prefix_re = re.compile(r"(?i)^(left|right)[_.]?")
        _end_side_suffix_re = re.compile(r"(?i)(?:[_.](l|r)|(left|right))$")

        def _split_end_bone(chain_list: List[str]) -> List[str]:
            """체인 리스트에서 순수 참조점(end)에 해당하는 마지막
            요소만 골라 end_bones로 옮기고, 나머지(설계 대상)만
            반환한다. 이름 기반(_END_PAT)과 Mixamo 손가락/발가락
            4번째 세그먼트(숫자 컷오프) 둘 다 확인한다.

            사이드 접두사/접미사를 먼저 뗀 뒤 검사한다 — "toe_end_l"
            (리네이밍된 이름, 끝이 "_l")은 _END_PAT가 그대로는 못
            잡는다(패턴이 문자열 끝이 정확히 "end"이길 요구하는데,
            사이드 접미사가 뒤에 붙으면 깨짐). toe_end는 특히 항상
            end_bone으로 확실히 취급해야 한다 — Leg core IK가
            CopyBone 재활용 목적으로 별도 존재 확인(exists check)
            까지 하므로, 여기서 놓치면 안 된다."""
            if not chain_list:
                return chain_list
            # 끝 본이 두·세 겹으로 이어지면(_end → _end_end, X_CharakitEnd → _end → _end_end — FBX leaf
            # bone을 두 번 붙인 흔적) 끝에서부터 end 이름이 이어지는 동안 모두 뺀다(Blender판과 같음).
            _out = list(chain_list)
            while _out:
                _rest = _split_one(_out)
                if _rest is _out:
                    break
                _out = _rest
            return _out

        def _split_one(chain_list: List[str]) -> List[str]:
            """마지막 하나가 end면 end_bones로 옮기고 나머지를, 아니면 받은 리스트 그대로(같은 객체)."""
            _last = chain_list[-1]
            _last_short = _last.split("|")[-1]
            _bare = _end_side_prefix_re.sub(
                "", _end_side_suffix_re.sub("", _last_short))
            _is_end = (bool(_END_PAT.search(_bare))
                      or bool(_END_CAMEL_PAT.search(_bare))
                      or _bare.lower() == "toe_end")
            if not _is_end:
                _finger_m = self._MIXAMO_FINGER_RE.match(
                    self._short_name(_last_short))
                if _finger_m and int(_finger_m.group(2)) == 4:
                    _is_end = True
            if _is_end:
                end_bones.append(_last)
                return chain_list[:-1]
            return chain_list

        def get_ch(j):
            return cmds.listRelatives(j, children=True, type="joint", fullPath=True) or []

        # 게임 에셋(①에서 정리할 때 분석기에 넣어 줌) — Blender판의 읽기 창 설정과 같은 뜻
        #   twist_tree: 팔다리 트위스트를 가지째 모은다 — 다른 플랫폼은 기존 그대로(한 줄 사슬)
        #   no_ctrl_roots: 그 뼈 아래 전체는 컨트롤 없이 '제외됨'으로(얼굴 묶음 등)
        #   prop_names: 메쉬가 직접 붙은 뼈도 프랍으로(이름에 무기 단어가 없어도)
        twist_tree = bool(getattr(self, "twist_tree", False))
        no_ctrl_roots = set(getattr(self, "no_ctrl_roots", ()) or ())
        excluded_no_ctrl: List[str] = []


        _KNOWN_BODY_PATTERNS = (
            _THIGH_PAT, _CALF_PAT, _FOOT_PAT, _TOE_PAT,
            _ARM_PAT, _FOREARM_PAT, _HAND_PAT,
            _CLAV_PAT, _SPINE_PAT, _NECK_PAT, _HEAD_PAT,
        )
        _SIDE_SUFFIX_STRIP_RE = re.compile(
            r"(?i)(?:[_.](l|r)|(left|right))$"
        )

        def chain(start, max_len=10):
            """\ub2e8\uc77c \uccb4\uc778\uc744 \ub530\ub77c\uac00\ub418, twist/roll \ubcf8\uacfc ShareBone(\ubcf4\uc815\uc6a9
            \ubcf8)\uc740 \uacc1\uac00\uc9c0\ub85c \ubcf4\uace0 \uac74\ub108\ub6f4\ub2e4."""
            c = [start]
            cur = start
            for _ in range(max_len - 1):
                ch = get_ch(cur)
                if len(ch) == 1:
                    cur = ch[0]; c.append(cur)
                elif len(ch) > 1:


                    main_children = [
                        j for j in ch
                        if not _TWIST_PAT.search(j.split("|")[-1])
                        and not is_corrective_bone(j.split("|")[-1])
                        and not is_bend_bone(j.split("|")[-1])
                    ]
                    if len(main_children) == 1:
                        cur = main_children[0]; c.append(cur)
                    elif len(main_children) > 1:


                        known_matches = [
                            j for j in main_children
                            if any(
                                pat.search(
                                    _SIDE_SUFFIX_STRIP_RE.sub(
                                        "", j.split("|")[-1]
                                    )
                                )
                                for pat in _KNOWN_BODY_PATTERNS
                            )
                        ]
                        if len(known_matches) == 1:
                            cur = known_matches[0]; c.append(cur)
                        else:
                            break
                    else:
                        break
                else:
                    break
            return c

        def finger_chain(start, max_len=8):
            """손가락 사슬과 옆에 달린 장식 뼈 → (사슬, 장식). 마디에 장식 뼈(반지 · 손톱 · 장갑)가 함께 달려 있어도
            같은 손가락 이름의 자식으로 이어 간다. 번호까지 붙은 마디(index_l_02) 아래의 손가락 이름이 아닌 뼈는
            사슬에 넣지 않고 장식으로 돌려준다(에드본이 됨). 그 밖의 경우는 chain과 같다."""
            nm = lambda j: self._short_name(j)
            fname = self._extract_finger_name(nm(start))
            c, side_bones, cur = [start], [], start
            for _ in range(max_len - 1):
                ch = get_ch(cur)
                if not ch:
                    break
                main = [j for j in ch if not _TWIST_PAT.search(nm(j))
                        and not is_corrective_bone(nm(j)) and not is_bend_bone(nm(j))]
                same = [j for j in main if _FINGER_PAT.search(nm(j))
                        and self._extract_finger_name(nm(j)) == fname]
                is_seg = bool(_FINGER_SEG_PAT.match(nm(cur)))
                nxt = None
                if len(same) == 1 and (len(main) > 1 or is_seg):
                    nxt = same[0]
                    side_bones.extend(j for j in main if j != nxt)
                elif is_seg and main and not same:
                    ends = [j for j in main if _END_PAT.search(nm(j)) or _END_CAMEL_PAT.search(nm(j))
                            or "end" in nm(j).lower() or "nub" in nm(j).lower()]
                    if len(main) == 1 and ends:
                        nxt = main[0]                    # 끝 본 — 예전처럼 사슬에 넣고 _split_end_bone이 뺀다
                    else:
                        side_bones.extend(j for j in main if j not in ends)
                else:
                    r = chain(cur, 2)
                    nxt = r[1] if len(r) > 1 else None
                if nxt is None:
                    break
                c.append(nxt)
                cur = nxt
            return c, side_bones

        def collect_twist_bones(parent_jnt: str) -> List[str]:
            """\ubd80\ubaa8 \uc870\uc778\ud2b8 \uc544\ub798 twist/roll \ubcf8\uc744 \uc218\uc9d1."""
            ch = get_ch(parent_jnt)
            twists = []
            for j in ch:
                short = j.split("|")[-1]
                if _TWIST_PAT.search(short) and twist_tree:
                    # 게임 에셋: 트위스트 이름이 가지째 이어진 뼈 전부를 트위스트로
                    # (A01 밑에 A02와 다른 트위스트가 같이 붙어 갈라져도 놓치지 않게)
                    queue = [j]
                    while queue:
                        cur = queue.pop(0)
                        twists.append(cur)
                        queue.extend(c for c in get_ch(cur)
                                     if _TWIST_PAT.search(c.split("|")[-1]))
                    continue
                if _TWIST_PAT.search(short):

                    tw_chain = [j]
                    cur = j
                    while True:
                        # 트위스트 이름인 자식이 딱 하나면 계속 — 같은 뼈에 애드본
                        # 같은 곁가지가 붙어 있어도(upperArm_twist_l_02 밑의
                        # Piao_051_L 등) 체인이 끊기지 않게.
                        # 곁가지는 아래 팔·다리 블록에서 따로 방문한다.
                        tw_ch = [c for c in get_ch(cur)
                                 if _TWIST_PAT.search(c.split("|")[-1])]
                        if len(tw_ch) == 1:
                            cur = tw_ch[0]
                            tw_chain.append(cur)
                        else:
                            break
                    twists.extend(tw_chain)
            return twists

        def get_descendants(jnt: str) -> List[str]:
            """jnt\uc758 \ubaa8\ub4e0 \uc790\uc190(\uc790\uc2dd, \uc190\uc790, ...)\uc744 \uc7ac\uadc0\uc801\uc73c\ub85c \ubaa8\uc544
            \ubc18\ud658\ud55c\ub2e4. ShareBone\ucc98\ub7fc \uadf8 \uc544\ub798\uc5d0 \ucd94\uac00 \ubcf8\uc774 \ub354 \ub2ec\ub824 \uc788\uc744
            \uc218 \uc788\ub294 \uacbd\uc6b0, \uadf8 \ubcf8 \uc790\uccb4\ubfd0 \uc544\ub2c8\ub77c \uc790\uc190 \uc804\uccb4\ub97c \ud568\uaed8
            corrective \ucef4\ud3ec\ub10c\ud2b8\uc5d0 \ud3ec\ud568\uc2dc\ud0a4\uae30 \uc704\ud574 \uc4f4\ub2e4."""
            result = []
            for c in get_ch(jnt):
                result.append(c)
                result.extend(get_descendants(c))
            return result

        def collect_share_bones(parent_jnt: str) -> List[str]:
            """
            \ubd80\ubaa8 \uc870\uc778\ud2b8 \uc544\ub798 \ubcf4\uc815\uc6a9 \ubcf8(ShareBone \uacc4\uc5f4 \ub610\ub294 F/B \ud328\ud134)\uc744
            \uc218\uc9d1\ud55c\ub2e4. twist\uc640 \ub2ec\ub9ac \ubcf4\uc815\uc6a9 \ubcf8\uc740 \ubcf4\ud1b5 \uccb4\uc778\uc744 \uc774\ub8e8\uc9c0
            \uc54a\ub294 \ub2e8\uc77c \ubcf8(\ub610\ub294 \uadf8 \uc790\uc190 \uc804\uccb4)\uc774\ubbc0\ub85c, \ub9e4\uce6d\ub418\ub294 \uc790\uc2dd\uacfc
            \uadf8 \ubaa8\ub4e0 \uc790\uc190\uc744 \ud1b5\uc9f8\ub85c \uac00\uc838\uc628\ub2e4.
            """
            ch = get_ch(parent_jnt)
            shares = []
            for j in ch:
                short = j.split("|")[-1]
                if is_corrective_bone(short):
                    shares.append(j)
                    shares.extend(get_descendants(j))
            return shares


        _head_comp_ref: List["DetectedComponent"] = []

        def visit(jnt: str):
            if jnt in visited:
                return
            visited.add(jnt)

            short    = self._short_name(jnt)
            children = get_ch(jnt)
            side     = self._guess_side(short)

            if no_ctrl_roots and short in no_ctrl_roots:
                # 컨트롤 미지원 묶음(얼굴 등) — 아래 전체를 컴포넌트로 만들지 않고 '제외됨'에 기록(뼈는 그대로)
                stack = [jnt]
                while stack:
                    x = stack.pop()
                    visited.add(x)
                    excluded_no_ctrl.append(x)
                    stack.extend(reversed(get_ch(x)))
                return

            if _UE_IK_HELPER_PAT.match(short):
                # 언리얼 IK 리타겟팅 전용 본 — 다른 어떤 패턴 검사보다
                # 먼저 확인해서, 컴포넌트로 아예 안 만들고 완전히
                # 배제한다(addbone/extra로도 안 잡음). 자식은 계속
                # 순회한다 — ik_hand_root 밑의 ik_hand_gun/ik_hand_l/
                # ik_hand_r처럼 중첩된 하위 본들도 각자 이 패턴에
                # 걸려서 동일하게 배제되게 하기 위함. 배제된 이름은
                # excluded_ue_ik에 기록해서, 리스트 맨 끝에 "제외됨"
                # 섹션으로 투명하게 보여준다.
                excluded_ue_ik.append(jnt)
                for c in children:
                    visit(c)
                return

            if hier.use_root and jnt == hier.root:
                # "이름은 root인데 구조는 COG(또는 Pelvis)" 케이스 —
                # spine/thigh 부모 비교로 구조 판정된 root_cog_same_node
                # /root_pelvis_same_node가 True면, 이 컴포넌트는 그에
                # 맞는 notes를 부여한다(예전엔 무조건 notes=""로 만들어서,
                # "COG/Pelvis 역할을 겸한다"는 정보가 여기서 통째로
                # 사라졌었다 — Master-root 등 tier 네이밍 로직이 이
                # 정보에 의존하는데, 그게 비어있으면 전부 어긋난다).
                # 판정은 순수하게 구조(spine/thigh 부모 비교)만 기준으로
                # 한다 — translate 값은 안 본다(스튜디오 파이프라인
                # 관습에 따라 의도적으로 원점에 두는 경우도 있을 수
                # 있어서, 위치 기반 판정은 구조보다 신뢰도가 낮다고
                # 판단해 제외함).
                #
                # root_cog_same_node: has_cog=True(spine 부모와 thigh
                # 부모가 서로 다른 별도 노드)이면서 spine 부모가 이
                # 조인트 자신인 경우 — COG 역할.
                # root_pelvis_same_node: has_cog=False(spine 부모와
                # thigh 부모가 같은 노드, 즉 COG 없이 곧바로 Pelvis
                # 역할의 허브 하나뿐)이면서 그 허브가 이 조인트 자신인
                # 경우 — Pelvis 역할(골반 자리 뼈의 이름이 "Root"인
                # 리그가 대표적인 예).
                if getattr(hier, "root_cog_same_node", False):
                    _notes = "COG"
                elif getattr(hier, "root_pelvis_same_node", False):
                    _notes = "pelvis"
                else:
                    _notes = ""

                # 위 두 특수 케이스 중 하나고, GlobalScale 대상이 이
                # 조인트 자신과 다른 진짜 별도 노드(예: GlobalScale_bone)
                # 라면, 그 위치에 순수 tier1(root) 컴포넌트를 하나 더
                # 만든다 — 지금까지는 이 자리에 아무 컴포넌트도 안
                # 만들어져서, root_CTRL이 생성될 자리 자체가 없었다.
                _gs_target = getattr(hier, "global_scale_target", None)
                if (_notes in ("COG", "pelvis") and _gs_target
                        and _gs_target != jnt
                        and cmds.objExists(_gs_target)):
                    _gs_short = _gs_target.split("|")[-1]
                    results.append(DetectedComponent(
                        "root", "C", _gs_short, [_gs_target], 0.95, "",
                    ))

                results.append(DetectedComponent(
                    "root", "C", short, [jnt], 0.95, _notes,
                ))
                for c in children: visit(c)
                return


            if hier.use_cog and hier.cog and jnt == hier.cog:
                results.append(DetectedComponent(
                    "root", "C", short, [jnt], 0.95, "COG",
                ))
                for c in children: visit(c)
                return


            if hier.use_pelvis and hier.pelvis and jnt == hier.pelvis:
                results.append(DetectedComponent(
                    "root", "C", short, [jnt], 0.95, "pelvis",
                ))
                for c in children: visit(c)
                return


            if is_bend_bone(short) and side in ("L", "R"):
                # 리본 리그(Bend) 전용 본 — corrective보다 먼저
                # 확인해서, Spo/Roll이 같이 붙어 있어도 bend가
                # 우선한다. 실제 리본 서페이스/폴리클 빌드는 미지원
                # (분류만 정확히 해서 사용자에게 넘김).
                bend_chain = [jnt] + get_descendants(jnt)
                for s in bend_chain: visited.add(s)
                results.append(DetectedComponent(
                    "bend", side, short, bend_chain, 0.75,
                    tr("리본 리그(Bend) 본 {p0}개 — 빌드 미지원", p0=len(bend_chain)),
                ))
                return


            if is_corrective_bone(short) and side in ("L", "R"):
                share_chain = [jnt] + get_descendants(jnt)
                for s in share_chain: visited.add(s)
                results.append(DetectedComponent(
                    "corrective", side, short, share_chain, 0.75,
                    tr("보정용 본 {p0}개", p0=len(share_chain)),
                ))
                return


            if _SPINE_PAT.search(short) and side == "C":
                sp_chain = []
                for j in chain(jnt, 10):
                    s = j.split("|")[-1]
                    if (_HEAD_PAT.match(s) or _NECK_PAT.match(s)) and sp_chain:
                        break
                    sp_chain.append(j); visited.add(j)
                results.append(DetectedComponent(
                    "spine","C","spine", sp_chain, 0.90,
                    tr("{p0}개 조인트", p0=len(sp_chain)),
                ))
                # 체인 중간 조인트의 곁가지(addbone 등)도 놓치지 않도록
                # 전부 훑어서 안 방문된 자식은 개별 방문(=새 컴포넌트로
                # 독립 처리)시킨다.
                for lj in sp_chain:
                    for c in get_ch(lj):
                        if c not in visited:
                            visit(c)
                for c in get_ch(sp_chain[-1]): visit(c)
                return


            # 머리 컴포넌트는 하나 — 이미 있으면 목·머리 이름의 곁가지는 아래(에드본 등)로.
            # Unity Humanoid의 Neck_Twist_A(가운데, 웨이트 있음)도 여기서 빠져 Addbone이 된다 — 팔다리 트위스트
            # (limb_twist)가 아니라서, CTRL Build에서 사용자가 컨트롤을 고를 수 있게 Addbone으로 둔다.
            if (_NECK_PAT.match(short) or _HEAD_PAT.match(short)) and side=="C" and not _head_comp_ref:
                hd_chain = chain(jnt, 5)
                # 머리 뼈에서 체인을 끊는다 — 머리 아래 FacialBone(ActorCore) 같은 뼈가 머리 자리를 차지하지 않게
                _hi = next((i for i, j in enumerate(hd_chain) if _HEAD_PAT.match(j.split("|")[-1])), None)
                if _hi is not None:
                    hd_chain = hd_chain[:_hi + 1]
                for j in hd_chain: visited.add(j)
                head_comp = DetectedComponent(
                    "head","C","head", _split_end_bone(hd_chain), 0.90,
                    tr("{p0}개 조인트", p0=len(hd_chain)),
                )
                results.append(head_comp)
                _head_comp_ref.clear()
                _head_comp_ref.append(head_comp)
                # 체인 중간(neck_01, neck_02 등) 곁가지도 개별 방문
                for lj in hd_chain:
                    for c in get_ch(lj):
                        if c not in visited:
                            visit(c)
                for c in get_ch(hd_chain[-1]): visit(c)
                return


            if _CLAV_PAT.search(short) and side in ("L","R"):
                results.append(DetectedComponent(
                    "limb", side, "clavicle", [jnt], 0.80, tr("\uc1c4\uace8"),
                ))
                visited.add(jnt)
                for c in children: visit(c)
                return


            if (_ARM_PAT.search(short) or _FOREARM_PAT.search(short)) \
                    and side in ("L","R"):
                arm_chain = chain(jnt, 4)
                for j in arm_chain: visited.add(j)

                _arm_tw_all: List[str] = []
                for lj in arm_chain:
                    tw = collect_twist_bones(lj)
                    if tw:
                        twist_bucket[side].append(("arm", tw))
                        for t in tw: visited.add(t)
                        _arm_tw_all.extend(tw)


                for lj in arm_chain:
                    shares = collect_share_bones(lj)
                    if shares:
                        share_name = shares[0].split("|")[-1]
                        results.append(DetectedComponent(
                            "corrective", side, share_name, shares, 0.75,
                            tr("보정용 본 {p0}개", p0=len(shares)),
                        ))
                        for s in shares: visited.add(s)
                results.append(DetectedComponent(
                    "limb", side, "arm", arm_chain, 0.88,
                    tr("팔 {p0}개", p0=len(arm_chain)),
                ))
                # 체인 중간 조인트(예: upperArm_l)에 붙어있는 곁가지 중
                # twist/보정용 뼈가 아닌 것(addbone 등)은 위 두 루프에서
                # visited에 안 잡히므로, 여기서 마저 훑어서 개별 방문
                # 시킨다 — 안 그러면 체인 마지막 조인트의 자식만 재귀
                # 방문되어 중간 곁가지가 통째로 누락된다.
                for lj in arm_chain:
                    for c in get_ch(lj):
                        if c not in visited:
                            visit(c)
                # 트위스트 뼈의 곁가지(애드본 등)도 — 안 그러면 통째로 누락된다
                for t in _arm_tw_all:
                    for c in get_ch(t):
                        if c not in visited:
                            visit(c)
                for c in get_ch(arm_chain[-1]): visit(c)
                return


            if (_THIGH_PAT.search(short) or _CALF_PAT.search(short)) \
                    and side in ("L","R"):

                leg_chain = chain(jnt, 6)
                # 발가락 다음에는 발가락 · 볼 · 끝마디만 — 그 밖의 뼈(발가락 아래 장식 보조 뼈 등)에서 자른다.
                # 잘린 뼈는 아래 '체인 끝 자식 방문'으로 애드본이 된다(게임 에셋: 발가락 아래 웨이트 있는 장식 뼈).
                _toe_i = next((i for i, j in enumerate(leg_chain)
                               if i >= 2 and _TOE_PAT.search(j.split("|")[-1])), None)
                if _toe_i is not None:
                    for _k in range(_toe_i + 1, len(leg_chain)):
                        _s = leg_chain[_k].split("|")[-1]
                        if not (_TOE_PAT.search(_s) or _BALL_PAT.match(_s) or _END_PAT.search(_s)
                                or _END_CAMEL_PAT.search(_s) or "end" in _s.lower()):
                            leg_chain = leg_chain[:_k]
                            break
                for j in leg_chain: visited.add(j)

                _leg_tw_all: List[str] = []
                for lj in leg_chain:
                    tw = collect_twist_bones(lj)
                    if tw:
                        twist_bucket[side].append(("leg", tw))
                        for t in tw: visited.add(t)
                        _leg_tw_all.extend(tw)

                for lj in leg_chain:
                    shares = collect_share_bones(lj)
                    if shares:
                        share_name = shares[0].split("|")[-1]
                        results.append(DetectedComponent(
                            "corrective", side, share_name, shares, 0.75,
                            tr("보정용 본 {p0}개", p0=len(shares)),
                        ))
                        for s in shares: visited.add(s)


                _side_suffix_re = re.compile(r"(?i)(?:[_.](l|r)|(left|right))$")
                # Mixamo처럼 사이드가 접두사로 붙는 경우("LeftToeBase")
                # 도 같이 떼어낸다 — 기존 접미사 전용 정규식만으로는
                # "Left"가 끝이 아니라 시작에 있어서 전혀 안 걸렸다.
                _side_prefix_re = re.compile(r"(?i)^(left|right)[_.]?")

                def _strip_side_both(_name):
                    return _side_prefix_re.sub(
                        "", _side_suffix_re.sub("", _name))

                has_ball = any(
                    _BALL_PAT.match(_strip_side_both(j.split("|")[-1]))
                    for j in leg_chain
                )
                has_toe = any(
                    re.match(r"(?i)^toe$", _strip_side_both(j.split("|")[-1]))
                    for j in leg_chain
                )
                leg_notes = tr("다리 {p0}개", p0=len(leg_chain))
                if not has_ball and not has_toe:
                    leg_notes += tr(" \u2014 \u26a0 ball/toe \ubcf8 \ubaa8\ub450 \uc5c6\uc74c(IK Foot Operation \ubd88\uac00)")
                results.append(DetectedComponent(
                    "limb", side, "leg", _split_end_bone(leg_chain), 0.88,
                    leg_notes,
                ))
                # arm과 동일한 이유 — 체인 중간 조인트(thigh_l 등)의
                # twist/보정 아닌 곁가지가 누락되지 않도록 마저 방문.
                for lj in leg_chain:
                    for c in get_ch(lj):
                        if c not in visited:
                            visit(c)
                # 트위스트 뼈의 곁가지(애드본 등)도 — 팔과 같은 이유
                for t in _leg_tw_all:
                    for c in get_ch(t):
                        if c not in visited:
                            visit(c)
                for c in get_ch(leg_chain[-1]): visit(c)
                return


            if _HAND_PAT.match(short) and side in ("L","R"):
                results.append(DetectedComponent(
                    "hand", side, "hand", [jnt], 0.85,
                    tr("손가락 루트 {p0}개", p0=len(children)),
                ))
                visited.add(jnt)
                for c in children: visit(c)
                return


            if _FOOT_PAT.match(short) and side in ("L","R"):
                ft_chain = chain(jnt, 3)
                for j in ft_chain: visited.add(j)
                results.append(DetectedComponent(
                    "foot", side, "foot", ft_chain, 0.82,
                    tr("발 {p0}개", p0=len(ft_chain)),
                ))
                # 체인 중간(foot_l, ball_l 등) 곁가지도 개별 방문
                for lj in ft_chain:
                    for c in get_ch(lj):
                        if c not in visited:
                            visit(c)
                for c in get_ch(ft_chain[-1]): visit(c)
                return


            if _TOE_PAT.search(short) and side in ("L","R"):

                if len(children) > 1:
                    visited.add(jnt)
                    for c in children:
                        visit(c)
                    return
                tname = self._extract_toe_name(short)
                toe_ch = chain(jnt, 4)
                for j in toe_ch: visited.add(j)
                toe_bucket[side].setdefault(tname, _split_end_bone(toe_ch))
                return


            if _FINGER_PAT.search(short) and side in ("L","R"):
                fname  = self._extract_finger_name(short)
                fg_ch, _deco = finger_chain(jnt, 8)     # Cup 뼈가 여러 개여도 손가락 끝까지
                for j in fg_ch: visited.add(j)
                _full = _split_end_bone(fg_ch)
                # Cup 구간 — hand → [Cup 0개 이상] → 손가락. 경로
                # 앞쪽부터 이름에 Cup 단서가 있는 뼈를 연속으로 모은다(개수 제한 없음).
                # 손가락이 2마디 미만으로 남으면 이름이 애매한 경우라 분리하지 않는다.
                _cups = []
                for _j in _full:
                    if _CUP_PAT.search(_j.split("|")[-1]):
                        _cups.append(_j)
                    else:
                        break
                if _cups and len(_full) - len(_cups) >= 2:
                    finger_bucket[side].setdefault(fname, _full[len(_cups):])
                    cup_bucket[side][fname] = _cups
                else:
                    finger_bucket[side].setdefault(fname, _full)
                for _j in _deco:                        # 손가락에 달린 장식 뼈 → 에드본
                    visit(_j)
                return


            if _TWIST_PAT.search(short) and side in ("L", "R"):

                tw_chain = chain(jnt, 6)
                for j in tw_chain: visited.add(j)
                twist_bucket[side].append((short, tw_chain))
                return


            if _EYE_PAT.match(short):
                visited.add(jnt)
                if _head_comp_ref:
                    _head_comp_ref[0].sub_joints.append(jnt)
                for c in children:
                    visit(c)
                return

            if _head_comp_ref and children:
                descendants = get_descendants(jnt)
                has_eye = any(
                    _EYE_PAT.match(d.split("|")[-1])
                    for d in descendants
                )
                if has_eye:
                    visited.add(jnt)
                    if _head_comp_ref:
                        _head_comp_ref[0].sub_joints.append(jnt)
                    for c in children:
                        visit(c)
                    return

            if children:

                ex_chain = chain(jnt, 10)
                for j in ex_chain:
                    visited.add(j)
                # 체인 끝이 end 본(tail_end·skirt_end·jaw_end 등)이면 손가락·발가락과 같은 규칙으로 End_Bone으로 뺀다.
                # 곁가지 방문은 원래 체인 끝(ex_tail) 기준으로 유지한다.
                ex_tail = ex_chain[-1]
                ex_chain = _split_end_bone(ex_chain)

                # DetectedComponent의 name은 원본 관절 이름(short)을
                # 그대로 쓴다 — 컴포넌트 고유 식별자라 서로 다른
                # 체인끼리 절대 겹치면 안 된다. "그룹핑용 베이스
                # 이름"(끝 숫자 지운 것)은 여기서 미리 만들어 넣지
                #않는다 — Addbone 그룹핑이 필요한 곳은 이미 별도로
                # _addbone_group_base_name(comp.name)을 호출해서
                # 그때그때 파생시키므로, 여기서 미리 지워버리면
                # skirt_01/skirt_04/skirt_07처럼 순수 연속 번호로만
                # 구분되는 체인들이 전부 "skirt"라는 동일 이름으로
                # 뭉개져 이름 충돌이 나는 버그가 있었다(FK_CTRL_GRP를 찾지 못하는 오류와
                # 그룹 IK 일괄 적용이 1개만 반영되는 문제 둘 다
                # 이 충돌이 원인이었다). 단일 관절 케이스(아래)도
                # 원래 short를 그대로 쓰고 있어 이제 일관된다.
                if ex_chain:                        # 다 빠지면(끝 본 하나뿐) 컴포넌트를 만들지 않음
                    results.append(DetectedComponent(
                        "extra", side, short, ex_chain, 0.5,
                        tr("{p0}개 조인트", p0=len(ex_chain)),
                    ))

                # 체인 중간(예: tail_03) 곁가지도 개별 방문 → 새 addbone
                # 컴포넌트로 독립 처리된다.
                for lj in ex_chain:
                    for c in get_ch(lj):
                        if c not in visited:
                            visit(c)
                for c in get_ch(ex_tail):
                    if c not in visited:
                        visit(c)
            else:
                # 자식 없는 단일 본 — 이름이 end 본(head_end 등)이면 Addbone 대신 End_Bone으로.
                # 머리처럼 자식이 여럿인 본 아래의 end는 머리 체인에 안 들어가 여기로 온다.
                visited.add(jnt)
                if _split_end_bone([jnt]):
                    results.append(DetectedComponent(
                        "extra", side, short, [jnt], 0.5,
                    ))

        visit(root_joint)

        # 애드본 중 프랍(무기 · 소품 자리)은 prop으로 — 체인 첫 뼈 이름으로 판단.
        # 무기 하나 = 프랍 하나: 프랍 이름 뼈 중 맨 위(부모가 프랍 이름이 아닌 뼈)의 아래 전체를 한 컴포넌트로 묶는다
        # (갈라진 가지가 각각 애드본 · 프랍으로 흩어지지 않게). 메쉬가 직접 붙은 뼈(prop_names)도 프랍.
        _extra_props = set(getattr(self, "prop_names", ()) or ())

        def _is_prop_j(j):
            short = j.split("|")[-1]
            return short in _extra_props or is_prop_bone(short)

        def _par(j):
            p = cmds.listRelatives(j, parent=True, fullPath=True) or []
            return p[0] if (p and cmds.nodeType(p[0]) == "joint") else None

        in_extra = {j for c in results if c.comp_type in ("extra", "prop") for j in c.joints}
        prop_tops = [j for j in in_extra if _is_prop_j(j) and not (_par(j) and _is_prop_j(_par(j)))]
        merged = {}
        for top in sorted(prop_tops):
            sub, queue = [], [top]
            while queue:                                    # 넓이 우선 — 부모가 먼저
                x = queue.pop(0)
                if x in in_extra:
                    sub.append(x)
                queue.extend(get_ch(x))
            merged[top] = sub
        taken = {j for sub in merged.values() for j in sub}
        if taken:
            keep = []
            for c in results:
                if c.comp_type in ("extra", "prop") and taken.intersection(c.joints):
                    rest = [j for j in c.joints if j not in taken]
                    if not rest:
                        continue
                    c.joints = rest                          # 프랍 밖 뼈가 섞인 체인은 그 부분만 남김
                keep.append(c)
            results[:] = keep
            for top, sub in merged.items():
                short = self._short_name(top)
                results.append(DetectedComponent(
                    "prop", self._guess_side(short), short, sub, 1.0,
                    tr("프랍 {p0}개 조인트", p0=len(sub))))
        if excluded_no_ctrl:
            results.append(DetectedComponent(
                "excluded", "C", "No_Ctrl", excluded_no_ctrl, 1.0,
                tr("컨트롤 미지원(얼굴 등) — 뼈는 그대로 둡니다"),
            ))

        # 배제됐던 언리얼 IK 리타겟팅 본들을 comp_type="excluded"인
        # 특수 컴포넌트 하나로 묶어서 맨 끝에 추가한다 — CTRL Build
        # 탭은 알려진 comp_type(root/spine/head/limb/finger/toe/
        # twist/corrective/extra)만 라우팅하므로 "excluded"는 자동
        #으로 그쪽엔 안 나타나고, Skeleton Analyzer 리스트/리포트
        # export 쪽에서만 별도로 렌더링해서 보여준다.
        if excluded_ue_ik:
            results.append(DetectedComponent(
                "excluded", "C", "UE_IK_Helper", excluded_ue_ik, 1.0,
                tr("언리얼 IK 리타겟팅 전용"),
            ))

        # 순수 참조점(엔드 이펙터) 본들 — "excluded"와 완전히 같은
        # 패턴으로, CTRL Build 탭엔 자동으로 안 나타나고 Skeleton
        # Analyzer 리스트/리포트에서만 "End_Bone" 섹션으로 별도
        # 노출한다. toe_end만 예외적으로 Leg core IK가 CopyBone
        # 재활용 목적으로 이름 기반 직접 조회로 찾아 쓰지만, 여기
        # 리스트(comp.joints/셰이프 지정 대상)에서는 똑같이 빠진다.
        if end_bones:
            results.append(DetectedComponent(
                "end_bone", "C", "End_Bone", end_bones, 1.0,
                "End",
            ))


        for side, fingers in finger_bucket.items():
            for fname, fg_ch in sorted(
                fingers.items(),
                key=lambda x: _FINGER_ORDER.get(x[0], 99)
            ):
                _cups = cup_bucket.get(side, {}).get(fname, [])
                _note = tr("{p0} {p1}마디", p0=fname, p1=len(fg_ch))
                if _cups:
                    _note += f" · Cup Bone {len(_cups)}"
                elif len(fg_ch) >= 4:
                    # 추측하지 않는다 — Cup 뼈라면 이름 단서가 필요
                    _note += tr(" · ⚠ 마디 4개 이상(Cup 뼈라면 이름에 metacarpal·cup)")
                results.append(DetectedComponent(
                    "finger", side, f"finger_{fname}",
                    fg_ch, 0.85, _note, sub_joints=list(_cups),
                ))


        for side, toes in toe_bucket.items():
            for tname, toe_ch in sorted(
                toes.items(),
                key=lambda x: _TOE_ORDER.get(x[0], 99)
            ):
                results.append(DetectedComponent(
                    "toe", side, f"toe_{tname}",
                    toe_ch, 0.82, tr("{p0} {p1}마디", p0=tname, p1=len(toe_ch)),
                ))


        for side, tw_list in twist_bucket.items():

            merged: Dict[str, List[str]] = {}
            for limb_type, tw_joints in tw_list:
                merged.setdefault(limb_type, []).extend(tw_joints)
            for limb_type, all_tw in merged.items():
                results.append(DetectedComponent(
                    "twist", side,
                    f"T_{limb_type}",
                    all_tw, 0.85,
                    tr("{p0} twist {p1}개", p0=limb_type, p1=len(all_tw)),
                ))


        def _root_sub(c):
            if c.comp_type != "root": return 0
            if c.notes == "COG":     return 1
            if c.notes == "pelvis":  return 2
            return 0

        # limb 안에서 clavicle이 arm보다 먼저 오도록 하는 서브 우선순위
        # (기존엔 c.name 알파벳순이라 "arm"이 "clavicle"보다 먼저였다).
        _LIMB_SUBORDER = {"clavicle": 0, "arm": 1, "leg": 2}

        def _name_suborder(c):
            # finger/toe는 _FINGER_ORDER/_TOE_ORDER(이미 정의되어 있었지만
            # 실제 정렬에는 안 쓰이고 있었음)를 반영해 index/middle/ring/
            # pinky/thumb 순으로 정렬한다. limb은 clavicle이 arm보다
            # 먼저 오도록 한다. 그 외는 기존처럼 이름 알파벳순에 맡긴다
            # (아래 c.name이 최종 tie-break로 그대로 남아있음).
            if c.comp_type == "finger":
                fn = c.name.replace("finger_", "")
                return _FINGER_ORDER.get(fn, 99)
            if c.comp_type == "toe":
                tn = c.name.replace("toe_", "")
                return _TOE_ORDER.get(tn, 99)
            if c.comp_type == "limb":
                return _LIMB_SUBORDER.get(c.name, 99)
            return 0

        _side_order = {"C": 0, "L": 1, "R": 2}
        order = {"root":0,"spine":1,"limb":2,"hand":3,
                 "finger":4,"foot":3,"toe":5,"twist":2.5,"corrective":2.6,
                 "bend":2.7,
                 "head":6,"prop":6.9,"extra":7,"excluded":8}
        results.sort(key=lambda c: (
            # excluded/end_bone은 extra보다도 더 뒤, 리스트 진짜
            # 맨 끝에 오도록 별도 그룹(2)을 준다 — "리깅 대상이
            # 아님"을 시각적으로도 확실히 구분하기 위함. end_bone은
            # order 딕셔너리에 없어 기본값(9)이 적용되므로, 같은
            # 그룹(2) 안에서 excluded(order=8)보다도 더 뒤에 놓인다.
            (2 if c.comp_type in ("excluded", "end_bone")
             else 1 if c.comp_type in ("extra", "prop") else 0),
            _side_order.get(c.side, 9),
            order.get(c.comp_type, 9),
            _root_sub(c),
            _name_suborder(c),
            c.name,
        ))
        return results


    @staticmethod
    def _short_name(node: str) -> str:
        """경로(|)와 네임스페이스(:) 둘 다 제거한 순수 짧은 이름.
        "mixamorig:Hips" → "Hips", "|root|Hips" → "Hips",
        "|mixamorig:root|mixamorig:Hips" → "Hips" — Mixamo 표준
        리그처럼 네임스페이스가 붙는 스켈레톤 지원을 위해 만들었다.
        여러 캐릭터를 임포트해서 "mixamorig1:", "mixamorig2:"처럼
        번호가 붙어도 마지막 ":" 기준으로 떼어내니 안전하다."""
        return node.split("|")[-1].split(":")[-1]

    @staticmethod
    def _guess_side(name: str) -> str:
        for side, pat in _SIDE_RE.items():
            if pat.search(name): return side

        for side, pat in _SIDE_RE_PREFIX_CAMEL.items():
            if pat.search(name): return side

        for side, pat in _SIDE_RE_PREFIX_WORD_CAMEL.items():
            if pat.search(name): return side

        for side, pat in _SIDE_RE_MID_CAMEL.items():
            if pat.search(name): return side

        for side, pat in _SIDE_RE_LT_RT.items():
            if pat.search(name): return side

        for side, pat in _SIDE_RE_TAIL_CODE.items():
            if pat.search(name): return side
        return "C"

    @staticmethod
    def _extract_finger_name(name: str) -> str:
        lower = name.lower()
        for fn in ("thumb","index","middle","ring","pinky"):
            if fn in lower: return fn
        m = re.search(r"finger_?(\d+)", lower)
        return f"finger{m.group(1)}" if m else "finger"

    @staticmethod
    def _extract_toe_name(name: str) -> str:
        lower = name.lower()


        _BIGTOE_NORMALIZE = {
            "bigtoe": "thumb", "indextoe": "index", "middletoe": "middle",
            "ringtoe": "ring", "pinkytoe": "pinky",
        }
        for tn, normalized in _BIGTOE_NORMALIZE.items():
            if tn in lower: return normalized

        for fn in ("thumb","index","middle","ring","pinky"):
            if fn in lower: return fn
        if "ball" in lower: return "ball"
        m = re.search(r"toe_?(\d+)", lower)
        return f"toe{m.group(1)}" if m else "toe"


    @staticmethod
    def _mock_analyze(root: str) -> List[DetectedComponent]:
        return [
            DetectedComponent("root",  "C","root",   [root],                              0.95),
            DetectedComponent("root",  "C","COG",    ["COG"],                             0.95,"COG"),
            DetectedComponent("root",  "C","pelvis", ["pelvis"],                          0.95,"pelvis"),
            DetectedComponent("spine", "C","spine",  ["spine_01","spine_03","spine_05"],  0.90,tr("5\uac1c")),
            DetectedComponent("head",  "C","head",   ["neck_01","head"],                  0.90),
            DetectedComponent("limb",  "L","arm",    ["upperarm_l","lowerarm_l"],         0.88),
            DetectedComponent("limb",  "R","arm",    ["upperarm_r","lowerarm_r"],         0.88),
            DetectedComponent("limb",  "L","leg",    ["thigh_l","calf_l"],                0.88),
            DetectedComponent("limb",  "R","leg",    ["thigh_r","calf_r"],                0.88),
            DetectedComponent("finger","L","finger_thumb",["thumb_01_l","thumb_02_l"],   0.85,tr("thumb 2\ub9c8\ub514")),
            DetectedComponent("finger","R","finger_thumb",["thumb_01_r","thumb_02_r"],   0.85,tr("thumb 2\ub9c8\ub514")),
            DetectedComponent("toe",   "L","toe_ball",    ["ball_l","toe_l"],             0.82,tr("ball 2\ub9c8\ub514")),
            DetectedComponent("toe",   "R","toe_ball",    ["ball_r","toe_r"],             0.82,tr("ball 2\ub9c8\ub514")),
        ]
