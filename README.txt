RISO 1.1.0 — Maya Rigging Tools (Body Rig · Retarget · Picker)   by Sori
Maya 2022 ~ 2027

  한국어 ........ 1
  English ....... 2
  日本語 ........ 3


==============================================================================
1. 한국어
==============================================================================

설치
  1. 압축을 풀어 riso_rig 폴더를 Maya scripts 폴더에 넣습니다.
       예) 문서\maya\scripts\riso_rig       (모든 버전 공통)
       또는 문서\maya\2022\scripts\riso_rig  (그 버전만)
       macOS) ~/Library/Preferences/Autodesk/maya/scripts/riso_rig
  2. 버튼을 넣을 셸프 탭을 먼저 선택합니다(예: Custom).
  3. riso_rig\install\install_riso.mel 을 Maya 뷰포트에 끌어다 놓습니다.
  4. 선택한 탭에 버튼 3개(RISO Body Rig · RISO Retarget · RISO Picker)가 생깁니다.
     여러 번 설치해도 겹치지 않고, Maya를 다시 켜도 남습니다.

  · Maya를 켠 채로 폴더를 넣어도 바로 설치됩니다.
  · 폴더 이름은 반드시 riso_rig 이어야 합니다.
  · 스크립트 에디터(Python 탭)에서 직접 설치하려면:
        import riso_rig.install.shelf as s; s.install()

실행(셸프 버튼과 같음)
  import riso_rig; riso_rig.show_body_rig()
  import riso_rig; riso_rig.show_retarget()
  import riso_rig; riso_rig.show_picker()

언어
  한국어 · English · 日本語 — 세 도구가 같은 언어 설정을 씁니다.
  한 창에서 바꾸면 이미 열려 있는 다른 창은 다시 열 때 바뀝니다.

아이콘
  riso_rig\icons\ 의 SVG를 같은 이름의 SVG 또는 PNG로 바꾸고 다시 설치하면 아이콘이 바뀝니다.

도구
  Body Rig  스켈레톤을 분석해 컨트롤 리그를 만듭니다.
  Retarget  Mixamo FBX 애니메이션을 RISO 리그에 입힙니다(루트 모션 선택 가능, 리타겟 초기화).
  Picker    RISO 리그를 알아보는 애니메이션 피커입니다. 직접 만들 수도 있습니다.
            피커의 스크립트 버튼은 피커 파일에 저장된 MEL·Python 코드를 실행합니다.
            믿을 수 있는 피커 파일만 여십시오.

언리얼 Control Rig로 옮기기
  Body Rig → Plugin Setting → 언리얼 컨트롤릭에서 .py 파일 하나를 내보냅니다(빌더 + 리그 데이터).
  언리얼 에디터(5.4 이상)에서 파일 → Python 스크립트 실행으로 그 파일을 실행하면 Control Rig가 만들어집니다.
  · 손가락·에드본은 FK만 만듭니다(IK 관련 채널에는 [언리얼 FK 전용]이 붙습니다).
  · 레이어드 컨트롤 릭은 지원하지 않습니다. 애니메이션을 컨트롤 릭에 베이크해서 쓰십시오.

아직 지원하지 않는 것
  · 표준 인간형 스켈레톤(팔 2개, 다리 2개)만 지원합니다. 팔이나 다리가 4개인 캐릭터는 아직 지원하지 않습니다.
  · 페이셜 리그(얼굴 표정)는 아직 지원하지 않습니다.
  · Deform Build는 Lattice Deform(머리 Squash & Stretch) 한 가지만 제공합니다.
    Bend·Twist 같은 다른 디포머는 아직 없습니다.

라이선스
  MIT — LICENSE 파일을 참고하십시오.

문의
  https://github.com/jungsori/riso-maya/issues


==============================================================================
2. English
==============================================================================

Install
  1. Unzip and put the riso_rig folder in the Maya scripts folder.
       e.g. Documents\maya\scripts\riso_rig       (all Maya versions)
       or   Documents\maya\2022\scripts\riso_rig  (that version only)
       macOS: ~/Library/Preferences/Autodesk/maya/scripts/riso_rig
  2. Select the shelf tab where the buttons should go (e.g. Custom).
  3. Drag and drop riso_rig\install\install_riso.mel into the Maya viewport.
  4. Three buttons (RISO Body Rig · RISO Retarget · RISO Picker) are added to that tab.
     Installing again does not duplicate them, and they stay after restarting Maya.

  · You can put the folder in place while Maya is running.
  · The folder must be named riso_rig.
  · To install from the Script Editor (Python tab):
        import riso_rig.install.shelf as s; s.install()

Run (same as the shelf buttons)
  import riso_rig; riso_rig.show_body_rig()
  import riso_rig; riso_rig.show_retarget()
  import riso_rig; riso_rig.show_picker()

Language
  한국어 · English · 日本語 — the three tools share one language setting.
  Windows that are already open switch when you reopen them.

Icons
  Replace the SVGs in riso_rig\icons\ with an SVG or PNG of the same name and install again.

Tools
  Body Rig  Analyzes a skeleton and builds a control rig.
  Retarget  Applies a Mixamo FBX animation to a RISO rig (optional root motion, Reset Retarget).
  Picker    An animation picker that recognizes RISO rigs. You can also make your own.
            Script buttons run the MEL or Python code saved in the picker file.
            Only open picker files you trust.

Export to Unreal Control Rig
  Body Rig → Plugin Setting → Unreal Control Rig exports a single .py file (builder + rig data).
  In the Unreal Editor (5.4 or later), run it with File → Execute Python Script to build the Control Rig.
  · Fingers and addbones are FK only (their IK-related channels are tagged [Unreal: FK only]).
  · Layered Control Rigs are not supported. Bake the animation to the Control Rig.

Not supported yet
  · Only standard humanoid skeletons (two arms, two legs) are supported.
    Characters with four arms or four legs are not supported yet.
  · Facial rigs are not supported yet.
  · Deform Build offers only Lattice Deform (head squash & stretch).
    Other deformers such as Bend or Twist are not available yet.

License
  MIT — see the LICENSE file.

Contact
  https://github.com/jungsori/riso-maya/issues


==============================================================================
3. 日本語
==============================================================================

インストール
  1. 解凍した riso_rig フォルダを Maya の scripts フォルダに入れます。
       例) ドキュメント\maya\scripts\riso_rig       (すべてのバージョン共通)
       または ドキュメント\maya\2022\scripts\riso_rig  (そのバージョンのみ)
       macOS: ~/Library/Preferences/Autodesk/maya/scripts/riso_rig
  2. ボタンを追加するシェルフタブを先に選択します(例: Custom)。
  3. riso_rig\install\install_riso.mel を Maya のビューポートにドラッグ＆ドロップします。
  4. 選択したタブにボタンが 3 つ(RISO Body Rig · RISO Retarget · RISO Picker)追加されます。
     何度インストールしても重複せず、Maya を再起動しても残ります。

  · Maya を起動したままフォルダを入れても、そのままインストールできます。
  · フォルダ名は必ず riso_rig にしてください。
  · スクリプトエディタ(Python タブ)からインストールする場合:
        import riso_rig.install.shelf as s; s.install()

起動(シェルフボタンと同じ)
  import riso_rig; riso_rig.show_body_rig()
  import riso_rig; riso_rig.show_retarget()
  import riso_rig; riso_rig.show_picker()

言語
  한국어 · English · 日本語 — 3 つのツールは同じ言語設定を使います。
  すでに開いている他のウィンドウは、開き直したときに切り替わります。

アイコン
  riso_rig\icons\ の SVG を同じ名前の SVG または PNG に置き換えて、もう一度インストールしてください。

ツール
  Body Rig  スケルトンを解析し、コントロールリグを作成します。
  Retarget  Mixamo FBX アニメーションを RISO リグに適用します(ルートモーション選択可、リターゲット初期化)。
  Picker    RISO リグを認識するアニメーションピッカーです。自分で作ることもできます。
            ピッカーのスクリプトボタンは、ピッカーファイルに保存された MEL・Python コードを実行します。
            信頼できるピッカーファイルだけを開いてください。

Unreal Control Rig への書き出し
  Body Rig → Plugin Setting → Unrealコントロールリグ で .py ファイルを 1 つ書き出します(ビルダー + リグデータ)。
  Unreal エディタ(5.4 以降)で ファイル → Python スクリプトを実行 からそのファイルを実行すると Control Rig が作成されます。
  · 指・アドボーンは FK のみです(IK 関連チャンネルには [Unreal は FK のみ] が付きます)。
  · レイヤードコントロールリグには対応していません。アニメーションをコントロールリグにベイクしてお使いください。

まだ対応していないもの
  · 標準的な人型スケルトン(腕2本・脚2本)のみ対応しています。
    腕や脚が4本あるキャラクターにはまだ対応していません。
  · フェイシャルリグ(表情)にはまだ対応していません。
  · Deform Build は Lattice Deform(頭の Squash & Stretch)のみです。
    Bend・Twist などの他のデフォーマーはまだありません。

ライセンス
  MIT — LICENSE ファイルをご覧ください。

お問い合わせ
  https://github.com/jungsori/riso-maya/issues
