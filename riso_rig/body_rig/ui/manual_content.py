# -*- coding: utf-8 -*-
"""
ui/manual_content.py — 설명서 탭 본문.

설명서 탭(첫 번째 탭)이 읽는 내용만 따로 둔다. 화면 코드와 분리해서 문장만 고치거나,
나중에 영어·일본어를 언어별로 추가하기 쉽게 했다.

MANUAL[언어] = [(섹션 키, 그룹 제목, [글 상자 본문, ...]), ...] — 그룹 제목이 ""이면 그룹 없이 상자만
첫 칸(purpose) 바로 아래에 '지원하는 스켈레톤' 그림이 끼어들고, 그다음이 limits(아직 지원하지 않는 것)
글 상자는 QLabel 서식 글자라 강조는 B()로(파란 굵은 글씨). 문장은 합니다체로 쓴다.
"""

ACCENT = "#6699dd"


def B(text: str) -> str:
    """강조(파란 굵은 글씨) — 옛 설명서 탭과 같은 모양."""
    return f"<b style='color:{ACCENT};'>{text}</b>"


MANUAL = {
    "ko": [
        ("purpose", "", [
            f"{B('RISO Rig')}는 스켈레톤을 분석해, {B('컨트롤 리그')}를 자동으로 만드는 플러그인입니다.",
        ]),

        # 지원하는 스켈레톤(그림) 바로 아래에 보인다
        ("limits", '아직 지원하지 않는 것', [
            '· 표준 인간형 스켈레톤(팔 2개, 다리 2개)만 지원합니다. 팔이나 다리가 4개인 캐릭터는 아직 지원하지 않습니다.<br>· 페이셜 리그(얼굴 표정)는 아직 지원하지 않습니다.<br>· Deform Build는 Lattice Deform(머리 Squash &amp; Stretch) 한 가지만 제공합니다. Bend·Twist 같은 다른 디포머는 아직 없습니다.',
        ]),

        ("contents", "", [
            "<b>빠른 시작</b><br>"
            "1. Skeleton Analyzer에서 최상위 뼈를 고르고 ① 계층 검사<br>"
            "2. ② 컴포넌트 분석으로 부위를 찾습니다<br>"
            "3. ③ 버튼으로 뼈 방향을 정리합니다<br>"
            "4. Ctrl Builder에서 Guide Locator 생성 후 필요하면 위치를 다듬습니다<br>"
            "5. ▶ 전체 리그 빌드<br>"
            "6. Plugin Setting → 리그 점검으로 결과를 확인합니다",

            f"글로벌 스케일 사용 여부는 {B('① 계층 검사 전에')} 정해 주십시오.<br>"
            f"빌드가 마음에 들지 않으면 {B('↺ 리그 초기화')}로 빌드 전 상태로 되돌릴 수 있습니다.",
        ]),

        ("language", "다국어 지원", [
            f"한국어 · {B('English')} · {B('日本語')}를 지원합니다. "
            "언어는 Plugin Setting 맨 위에서 바꿀 수 있습니다.",
            "화면 문구와 설명서는 한국어로 작성되었습니다.<br>"
            "English · 日本語 번역에는 AI 번역을 일부 사용했으며, 어색한 표현이 있을 수 있습니다.",
        ]),
    ],

    "en": [
        ("purpose", "", [
            f"{B('RISO Rig')} analyzes a skeleton and automatically creates a {B('control rig')}.",
        ]),

        # 지원하는 스켈레톤(그림) 바로 아래에 보인다
        ("limits", 'Not supported yet', [
            '· Only standard humanoid skeletons (two arms, two legs) are supported. Characters with four arms or four legs are not supported yet.<br>· Facial rigs are not supported yet.<br>· Deform Build offers only Lattice Deform (head squash &amp; stretch). Other deformers such as Bend or Twist are not available yet.',
        ]),

        ("contents", "", [
            "<b>Quick Start</b><br>"
            "1. In Skeleton Analyzer, pick the top joint and run ① Hierarchy Check<br>"
            "2. ② Component Analysis finds each body part<br>"
            "3. Clean up the joint orientations with the ③ button<br>"
            "4. In Ctrl Builder, create the Guide Locators and adjust them if needed<br>"
            "5. ▶ Build Full Rig<br>"
            "6. Check the result with Plugin Setting → Rig Check",

            f"Decide whether to use Global Scale {B('before ① Hierarchy Check')}.<br>"
            f"If you are not happy with the build, {B('↺ Reset Rig')} returns the scene to its state before the build.",
        ]),

        ("language", "Languages", [
            f"Korean · {B('English')} · {B('日本語')} are supported. "
            "You can change the language at the top of Plugin Setting.",
            "The interface and manual were originally written in Korean.<br>"
            "The English and Japanese translations were partly produced with AI translation "
            "and may contain awkward expressions.",
        ]),
    ],

    "ja": [
        ("purpose", "", [
            f"{B('RISO Rig')} はスケルトンを解析し、{B('コントロールリグ')}を自動で作成するプラグインです。",
        ]),

        # 지원하는 스켈레톤(그림) 바로 아래에 보인다
        ("limits", 'まだ対応していないもの', [
            '· 標準的な人型スケルトン(腕2本・脚2本)のみ対応しています。腕や脚が4本あるキャラクターにはまだ対応していません。<br>· フェイシャルリグ(表情)にはまだ対応していません。<br>· Deform Build は Lattice Deform(頭の Squash &amp; Stretch)のみです。Bend・Twist などの他のデフォーマーはまだありません。',
        ]),

        ("contents", "", [
            "<b>クイックスタート</b><br>"
            "1. Skeleton Analyzer で最上位ジョイントを選び、① 階層チェック<br>"
            "2. ② コンポーネント解析で各部位を検出します<br>"
            "3. ③ ボタンでジョイントの向きを整えます<br>"
            "4. Ctrl Builder で Guide Locator を作成し、必要に応じて位置を調整します<br>"
            "5. ▶ リグ全体をビルド<br>"
            "6. Plugin Setting → リグチェックで結果を確認します",

            f"グローバルスケールを使うかどうかは {B('① 階層チェックの前に')} 決めてください。<br>"
            f"ビルド結果が気に入らない場合は、{B('↺ リグのリセット')} でビルド前の状態に戻せます。",
        ]),

        ("language", "多言語対応", [
            f"韓国語 · {B('English')} · {B('日本語')} に対応しています。"
            "言語は Plugin Setting の一番上で変更できます。",
            "画面の文言とマニュアルは韓国語で作成されています。<br>"
            "英語・日本語の翻訳には一部AI翻訳を使用しているため、不自然な表現が含まれる場合があります。",
        ]),
    ],
}
