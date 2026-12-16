# RISO for Maya

[English](#english) · [한국어](#한국어) · [日本語](#日本語)

## English

**Body Rig · Retarget · Picker** — a rigging plugin that creates controllers for humanoid characters.

- Maya 2022 – 2027 (PySide2, PySide6)
- License: MIT
- Blender version: [jungsori/riso-blender](https://github.com/jungsori/riso-blender)

### Features

- **Body Rig** — analyzes a skinned skeleton and builds a control rig.
- **Retarget** — applies a Mixamo FBX animation to a RISO rig.
- **Picker** — a picker for the controllers created with RISO Rig. You can also edit pickers or make your own.
- **Unreal Control Rig export** — exports a single .py file that rebuilds the rig as an Unreal Control Rig (Body Rig → Plugin Setting). Run it in the Unreal Editor (5.4 or later).

### Not supported yet

- Only standard humanoid skeletons (two arms, two legs) are supported. Characters with four arms or four legs are not supported yet.
- Facial rigs are not supported yet.
- Deform Build offers only Lattice Deform (head squash & stretch). Other deformers such as Bend are not supported yet.

### Install

1. Download the zip from [Releases](../../releases) and put the `riso_rig` folder in the Maya scripts folder.
   - Windows: `Documents\maya\scripts\riso_rig`
   - macOS: `~/Library/Preferences/Autodesk/maya/scripts/riso_rig`
2. Select the shelf tab where the buttons should go (e.g. Custom).
3. Drag and drop `riso_rig/install/install_riso.mel` into the Maya viewport.
4. Three buttons (RISO Body Rig · RISO Retarget · RISO Picker) are added to that tab.

The folder must be named `riso_rig`. For details, see `riso_rig/README.txt` (한국어 · English · 日本語).

The plugin opens in English the first time. You can change the language (한국어 · English · 日本語) in the **Plugin Setting** tab of Body Rig or Retarget, or in the **Language** menu of Picker.

### A note on picker scripts

You can add script buttons to a picker. A script button runs the MEL or Python code saved in the picker file.

### Feedback

- Bugs and questions: [Issues](../../issues) — please include your Maya version and the steps to reproduce.

### Translation

The English and Japanese translations were partly made with AI translation.
Implementation was assisted by Claude (Anthropic).

### License

MIT. See [LICENSE](LICENSE). You are free to use, modify and sell it; when you pass it on to others, keep the copyright notice.
The terms of use for the characters and motions you rig or retarget follow their own licenses.

---

## 한국어

**Body Rig · Retarget · Picker** — 인간형 캐릭터에 컨트롤러를 생성하는 리깅 플러그인입니다.

- Maya 2022 – 2027 (PySide2, PySide6)
- 라이선스: MIT
- Blender판: [jungsori/riso-blender](https://github.com/jungsori/riso-blender)

### 주요 기능

- **Body Rig** — 스키닝된 스켈레톤을 분석하고 컨트롤 리그를 만듭니다.
- **Retarget** — Mixamo FBX 애니메이션을 RISO 리그에 입힙니다.
- **Picker** — RISO 리그로 생성한 컨트롤러를 위한 피커입니다. 직접 피커를 수정하거나, 만들 수도 있습니다.
- **Unreal Control Rig 내보내기** — 빌드한 리그를 언리얼 Control Rig로 옮기는 .py 파일 하나를 내보냅니다(Body Rig → Plugin Setting). 언리얼 에디터(5.4 이상)에서 실행하면 Control Rig가 만들어집니다.

### 아직 지원하지 않는 것

- 표준 인간형 스켈레톤(팔 둘, 다리 둘)만 지원합니다. 팔이나 다리가 4개인 캐릭터는 아직 지원하지 않습니다.
- 페이셜 리그는 아직 지원하지 않습니다.
- Deform Build는 Lattice Deform(머리 스쿼시 & 스트레치)만 있습니다. Bend 같은 다른 디포머는 아직 지원하지 않습니다.

### 설치

1. [Releases](../../releases)에서 zip을 받아 `riso_rig` 폴더를 Maya scripts 폴더에 넣습니다.
   - Windows: `Documents\maya\scripts\riso_rig`
   - macOS: `~/Library/Preferences/Autodesk/maya/scripts/riso_rig`
2. 버튼을 넣을 셸프 탭을 고릅니다(예: Custom).
3. `riso_rig/install/install_riso.mel`을 Maya 뷰포트에 끌어다 놓습니다.
4. 그 탭에 버튼 3개(RISO Body Rig · RISO Retarget · RISO Picker)가 생깁니다.

폴더 이름은 반드시 `riso_rig`이어야 합니다. 자세한 내용은 `riso_rig/README.txt`(한국어 · English · 日本語)를 확인해주세요.

처음 플러그인을 열면 언어가 영어로 설정되어 있습니다. 언어(한국어 · English · 日本語)는 Body Rig나 Retarget의 **Plugin Setting** 탭, Picker의 **Language** 메뉴에서 바꿀 수 있습니다.

### 피커 스크립트 주의

피커에는 스크립트 버튼을 넣을 수 있습니다. 스크립트 버튼은 피커 파일에 저장된 MEL이나 Python 코드를 실행합니다.

### 의견

- 버그와 문의: [Issues](../../issues) — Maya 버전과 재현 순서를 함께 적어 주세요.

### 번역

영어와 일본어 번역에는 일부 AI 번역을 사용했습니다.
구현에는 Claude(Anthropic)의 도움을 받았습니다.

### 라이선스

MIT입니다. [LICENSE](LICENSE)를 확인해주세요. 사용, 수정, 판매 모두 자유이며, 다른 사람에게 줄 때는 저작권 표시를 남겨 주세요.
리깅하거나 리타겟하는 캐릭터와 모션의 사용 조건은 각자의 라이선스를 따릅니다.

---

## 日本語

**Body Rig · Retarget · Picker** — 人型キャラクターにコントローラーを作成するリギングプラグインです。

- Maya 2022 – 2027(PySide2・PySide6)
- ライセンス: MIT
- Blender 版: [jungsori/riso-blender](https://github.com/jungsori/riso-blender)

### できること

- **Body Rig** — スキニング済みのスケルトンを解析し、コントロールリグを作成します。
- **Retarget** — Mixamo の FBX アニメーションを RISO リグに適用します。
- **Picker** — RISO Rig で作成したコントローラー用のピッカーです。ピッカーを編集したり、自分で作ったりすることもできます。
- **Unreal Control Rig 書き出し** — ビルドしたリグを Unreal の Control Rig に移す .py ファイルを 1 つ書き出します(Body Rig → Plugin Setting)。Unreal エディタ(5.4 以降)で実行すると Control Rig が作成されます。

### まだ対応していないもの

- 標準的な人型スケルトン(腕2本・脚2本)のみ対応しています。腕や脚が4本のキャラクターにはまだ対応していません。
- フェイシャルリグにはまだ対応していません。
- Deform Build は Lattice Deform(頭のスカッシュ&ストレッチ)のみです。Bend などほかのデフォーマーにはまだ対応していません。

### インストール

1. [Releases](../../releases) から zip をダウンロードし、`riso_rig` フォルダを Maya の scripts フォルダに入れます。
   - Windows: `Documents\maya\scripts\riso_rig`
   - macOS: `~/Library/Preferences/Autodesk/maya/scripts/riso_rig`
2. ボタンを置くシェルフタブを選びます(例: Custom)。
3. `riso_rig/install/install_riso.mel` を Maya のビューポートにドラッグ&ドロップします。
4. そのタブに 3 つのボタン(RISO Body Rig · RISO Retarget · RISO Picker)が追加されます。

フォルダ名は必ず `riso_rig` にしてください。詳しくは `riso_rig/README.txt`(한국어 · English · 日本語)をご確認ください。

プラグインを初めて開くと、言語は英語に設定されています。言語(한국어 · English · 日本語)は Body Rig または Retarget の **Plugin Setting** タブ、Picker の **Language** メニューで変更できます。

### ピッカースクリプトの注意

ピッカーにはスクリプトボタンを置けます。スクリプトボタンは、ピッカーファイルに保存された MEL または Python のコードを実行します。

### ご意見

- 不具合やご質問: [Issues](../../issues) — Maya のバージョンと再現手順を添えてください。

### 翻訳

英語と日本語の翻訳には、一部 AI 翻訳を使用しています。
実装には Claude(Anthropic)の協力を得ました。

### ライセンス

MIT です。[LICENSE](LICENSE) をご覧ください。使用・改変・販売はすべて自由です。ほかの人に渡すときは著作権表示を残してください。
リギングやリターゲットに使うキャラクター・モーションの利用条件は、それぞれのライセンスに従います。
