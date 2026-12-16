# -*- coding: utf-8 -*-
"""
ui/manual_content.py — 설명서 탭 본문. RISO Rig의 manual_content.py와 같은 구조.

MANUAL[언어] = [(섹션 키, 그룹 제목, [글 상자 본문, ...]), ...] — 그룹 제목이 ""이면 그룹 없이 상자만.
글 상자는 QLabel 서식 글자라 강조는 B()로(파란 굵은 글씨). 문장은 합니다체로 쓴다.
설명서는 짧게 — 옵션 설명은 툴팁, 진단용 숫자 설명은 인수인계 문서에 둔다.
언어 키가 없으면 한국어를 보여 준다(영어·일본어는 다국어 작업 때 추가).
"""

ACCENT = "#6699dd"


def B(text):
    """강조(파란 굵은 글씨) — RISO Rig 설명서와 같은 모양."""
    return "<b style='color:{};'>{}</b>".format(ACCENT, text)


MANUAL = {
    "ko": [
        ("purpose", "", [
            "{}은 Mixamo 애니메이션을, RISO Rig로 만든 {} 리그의 {}에 자동으로 옮겨 굽는 플러그인입니다.".format(
                B("RISO Retarget"), B("Mixamo · Tripo · Custom"), B("컨트롤")),
        ]),

        ("contents", "", [
            "<b>빠른 시작</b><br>"
            "1. RISO Rig로 빌드까지 마친 장면을 열고 저장합니다<br>"
            "2. Retarget-Mixamo에서 Mixamo FBX를 불러옵니다<br>"
            "3. 레퍼런스 리그라면 Namespace를 입력합니다<br>"
            "4. 매핑 확인으로 매핑을 점검합니다<br>"
            "5. 리타겟 실행<br>"
            "6. 확인할 항목이 나오면 눌러서 해당 컨트롤을 확인합니다",

            "장면 FPS는 불러온 {}에 맞춰 자동으로 바뀝니다.<br>"
            "점프처럼 발이 땅에 닿지 않는 동작은 Plugin Setting에서 {}을 꺼 주십시오.".format(
                B("FBX"), B("발 접지 높이 보정")),

            "엔진에서 루트 모션이 필요하면 받는 곳을 {}로 고릅니다.<br>"
            "결과가 마음에 들지 않으면 {}로 첫 리타겟 직전 상태로 되돌릴 수 있습니다.".format(
                B("루트에 받기"), B("리타겟 초기화")),
        ]),

        ("language", "다국어 지원", [
            "한국어 · {} · {}를 지원합니다. 언어는 Plugin Setting 맨 위에서 바꿀 수 있습니다.".format(
                B("English"), B("日本語")),
            "화면 문구와 설명서는 한국어로 작성되었습니다.<br>"
            "English · 日本語 번역에는 AI 번역을 일부 사용했으며, 어색한 표현이 있을 수 있습니다.",
        ]),
    ],

    "en": [
        ("purpose", "", [
            "{} automatically transfers and bakes Mixamo animation onto the {} of {} rigs built with RISO Rig.".format(
                B("RISO Retarget"), B("controls"), B("Mixamo · Tripo · Custom")),
        ]),

        ("contents", "", [
            "<b>Quick Start</b><br>"
            "1. Open a scene whose rig has been built with RISO Rig, and save it<br>"
            "2. In Retarget-Mixamo, load the Mixamo FBX<br>"
            "3. For a referenced rig, enter the Namespace<br>"
            "4. Check the mapping with Check Mapping<br>"
            "5. Run Retarget<br>"
            "6. If items to check appear, click them to inspect the related controls",

            "The scene FPS automatically changes to match the loaded {}.<br>"
            "For motions where the feet do not touch the ground, such as jumps, turn off {} in Plugin Setting.".format(
                B("FBX"), B("Foot ground height correction")),

            "If you need root motion in the engine, set Receive on to {}.<br>"
            "If you are not happy with the result, {} returns to the state just before the first retarget.".format(
                B("Root"), B("Reset Retarget")),
        ]),

        ("language", "Languages", [
            "Korean · {} · {} are supported. You can change the language at the top of Plugin Setting.".format(
                B("English"), B("日本語")),
            "The interface and manual were originally written in Korean.<br>"
            "The English and Japanese translations were partly produced with AI translation and may contain awkward expressions.",
        ]),
    ],

    "ja": [
        ("purpose", "", [
            "{}は、Mixamo のアニメーションを RISO Rig で作った {} リグの{}に自動で転送してベイクするプラグインです。".format(
                B("RISO Retarget"), B("Mixamo · Tripo · Custom"), B("コントロール")),
        ]),

        ("contents", "", [
            "<b>クイックスタート</b><br>"
            "1. RISO Rig でビルドまで済ませたシーンを開いて保存します<br>"
            "2. Retarget-Mixamo で Mixamo FBX を読み込みます<br>"
            "3. リファレンスのリグなら Namespace を入力します<br>"
            "4. マッピング確認でマッピングを点検します<br>"
            "5. リターゲット実行<br>"
            "6. 確認する項目が出たら、クリックして該当するコントロールを確認します",

            "シーン FPS は読み込んだ {} に合わせて自動で変わります。<br>"
            "ジャンプのように足が地面に着かない動作では、Plugin Setting で {} をオフにしてください。".format(
                B("FBX"), B("足の接地高さ補正")),

            "エンジンでルートモーションが必要な場合は、受け取り先を {} にします。<br>"
            "結果が気に入らない場合は、{} で最初のリターゲット直前の状態に戻せます。".format(
                B("ルートで受ける"), B("リターゲット初期化")),
        ]),

        ("language", "多言語対応", [
            "韓国語 · {} · {} に対応しています。言語は Plugin Setting の一番上で切り替えられます。".format(
                B("English"), B("日本語")),
            "画面の文言とマニュアルは韓国語で作成されました。<br>"
            "English · 日本語の翻訳には AI 翻訳を一部使用しているため、不自然な表現がある場合があります。",
        ]),
    ],
}
