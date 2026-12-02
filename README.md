# RISO for Maya

**Body Rig · Retarget · Picker** — rigging tools for humanoid characters in Maya, by Sori.

- Maya 2022 – 2027 (PySide2 and PySide6)
- License: MIT
- Blender version: [jungsori/riso-blender](https://github.com/jungsori/riso-blender)

## What it does

- **Body Rig** — analyzes a skeleton and builds a control rig.
- **Retarget** — applies a Mixamo FBX animation to a RISO rig, with optional root motion and a reset to the state before the first retarget.
- **Picker** — an animation picker that recognizes RISO rigs; you can also make your own.

## Not supported yet

- Only standard humanoid skeletons (two arms, two legs). Characters with four arms or four legs are not supported yet.
- Facial rigs are not supported yet.
- Deform Build offers only Lattice Deform (head squash & stretch). Other deformers such as Bend or Twist are not available yet.

## Install

1. Download the zip from [Releases](../../releases) and put the `riso_rig` folder in the Maya scripts folder.
   - Windows: `Documents\maya\scripts\riso_rig`
   - macOS: `~/Library/Preferences/Autodesk/maya/scripts/riso_rig`
   - Linux: `~/maya/scripts/riso_rig`
2. Select the shelf tab where the buttons should go (e.g. Custom).
3. Drag and drop `riso_rig/install/install_riso.mel` into the Maya viewport.
4. Three buttons (RISO Body Rig · RISO Retarget · RISO Picker) are added to that tab.

The folder must be named `riso_rig`. See `riso_rig/README.txt` for details (Korean · English · 日本語).

RISO opens in English the first time. To change the language (한국어 · English · 日本語), use the **Plugin Setting** tab in Body Rig or Retarget, or the **Language** menu in Picker. The three tools share the choice, and Maya remembers it.

## A note on picker scripts

A picker can have script buttons. A script button runs the MEL or Python code saved in the picker file. Only open picker files you trust.

## Feedback and support

- Bugs and questions: [Issues](../../issues) — please include your Maya version and the steps to reproduce.
- Code contributions (pull requests) are not accepted.
- If RISO saves you time, you can [support the developer](https://github.com/sponsors/jungsori).

## Credits

Developed by Sori, with implementation help from Claude (Anthropic).
The English and Japanese translations were partly made with AI translation.

## License

MIT — see [LICENSE](LICENSE). You can use, modify and sell it; keep the copyright notice when you share it.
The rules for the characters and motions you rig or retarget come from their own licenses.

---

## 한국어

**Body Rig · Retarget · Picker** — Maya에서 인간형 캐릭터를 리깅하는 도구 묶음입니다. 만든 사람은 Sori입니다.

- Maya 2022 – 2027 (PySide2, PySide6)
- 라이선스: MIT
- Blender판: [jungsori/riso-blender](https://github.com/jungsori/riso-blender)

### 하는 일

- **Body Rig** — 스켈레톤을 분석하고 컨트롤 리그를 만듭니다.
- **Retarget** — Mixamo FBX 애니메이션을 RISO 리그에 입힙니다. 루트 모션을 고를 수 있고, 첫 리타겟 전 상태로 되돌릴 수 있습니다.
- **Picker** — RISO 리그를 알아보는 애니메이션 피커입니다. 직접 피커를 만들 수도 있습니다.

### 아직 지원하지 않는 것

- 표준 인간형 스켈레톤(팔 둘, 다리 둘)만 지원합니다. 팔이나 다리가 4개인 캐릭터는 아직 지원하지 않습니다.
- 페이셜 리그는 아직 지원하지 않습니다.
- Deform Build는 Lattice Deform(머리 스쿼시 & 스트레치)만 있습니다. Bend, Twist 같은 다른 디포머는 아직 없습니다.

### 설치

1. [Releases](../../releases)에서 zip을 받아 `riso_rig` 폴더를 Maya scripts 폴더에 넣습니다.
   - Windows: `Documents\maya\scripts\riso_rig`
   - macOS: `~/Library/Preferences/Autodesk/maya/scripts/riso_rig`
   - Linux: `~/maya/scripts/riso_rig`
2. 버튼을 넣을 셸프 탭을 고릅니다(예: Custom).
3. `riso_rig/install/install_riso.mel`을 Maya 뷰포트에 끌어다 놓습니다.
4. 그 탭에 버튼 3개(RISO Body Rig · RISO Retarget · RISO Picker)가 생깁니다.

폴더 이름은 반드시 `riso_rig`이어야 합니다. 자세한 내용은 `riso_rig/README.txt`(한국어 · English · 日本語)를 보세요.

처음 열면 영어로 나옵니다. 언어(한국어 · English · 日本語)는 Body Rig나 Retarget의 **Plugin Setting** 탭, Picker의 **Language** 메뉴에서 바꿀 수 있습니다. 세 도구가 같은 설정을 쓰고, Maya를 다시 켜도 유지됩니다.

### 피커 스크립트 주의

피커에는 스크립트 버튼을 넣을 수 있습니다. 스크립트 버튼은 피커 파일에 저장된 MEL이나 Python 코드를 실행합니다. 믿을 수 있는 피커 파일만 여세요.

### 의견과 후원

- 버그와 문의: [Issues](../../issues) — Maya 버전과 재현 순서를 함께 적어 주세요.
- 코드 기여(풀 리퀘스트)는 받지 않습니다.
- RISO가 시간을 아껴 드렸다면 [개발자를 후원](https://github.com/sponsors/jungsori)하실 수 있습니다.

### 만든 사람

Sori가 만들었고, 구현에는 Claude(Anthropic)의 도움을 받았습니다.
영어와 일본어 번역에는 일부 AI 번역을 사용했습니다.

### 라이선스

MIT입니다. [LICENSE](LICENSE)를 보세요. 사용, 수정, 판매 모두 자유이며, 다른 사람에게 줄 때는 저작권 표시를 남겨 주세요.
리깅하거나 리타겟하는 캐릭터와 모션의 사용 조건은 각자의 라이선스를 따릅니다.

---

## 日本語

**Body Rig · Retarget · Picker** — Maya で人型キャラクターをリギングするためのツール集です。開発は Sori です。

- Maya 2022 – 2027(PySide2・PySide6)
- ライセンス: MIT
- Blender 版: [jungsori/riso-blender](https://github.com/jungsori/riso-blender)

### できること

- **Body Rig** — スケルトンを解析し、コントロールリグを作成します。
- **Retarget** — Mixamo の FBX アニメーションを RISO リグに適用します。ルートモーションを選べ、最初のリターゲット前の状態に戻すこともできます。
- **Picker** — RISO リグを認識するアニメーションピッカーです。自分でピッカーを作ることもできます。

### まだ対応していないもの

- 標準的な人型スケルトン(腕2本・脚2本)のみ対応しています。腕や脚が4本のキャラクターにはまだ対応していません。
- フェイシャルリグにはまだ対応していません。
- Deform Build は Lattice Deform(頭のスカッシュ&ストレッチ)のみです。Bend や Twist などほかのデフォーマーはまだありません。

### インストール

1. [Releases](../../releases) から zip をダウンロードし、`riso_rig` フォルダを Maya の scripts フォルダに入れます。
   - Windows: `Documents\maya\scripts\riso_rig`
   - macOS: `~/Library/Preferences/Autodesk/maya/scripts/riso_rig`
   - Linux: `~/maya/scripts/riso_rig`
2. ボタンを置くシェルフタブを選びます(例: Custom)。
3. `riso_rig/install/install_riso.mel` を Maya のビューポートにドラッグ&ドロップします。
4. そのタブに 3 つのボタン(RISO Body Rig · RISO Retarget · RISO Picker)が追加されます。

フォルダ名は必ず `riso_rig` にしてください。詳しくは `riso_rig/README.txt`(한국어 · English · 日本語)をご覧ください。

初めて開くと英語で表示されます。言語(한국어 · English · 日本語)は Body Rig または Retarget の **Plugin Setting** タブ、Picker の **Language** メニューで変更できます。3 つのツールで同じ設定を使い、Maya を再起動しても保持されます。

### ピッカーのスクリプトについて

ピッカーにはスクリプトボタンを置けます。スクリプトボタンはピッカーファイルに保存された MEL または Python のコードを実行します。信頼できるピッカーファイルだけを開いてください。

### ご意見とサポート

- 不具合やご質問: [Issues](../../issues) — Maya のバージョンと再現手順を添えてください。
- コードの提供(プルリクエスト)は受け付けていません。
- RISO がお役に立ちましたら、[開発者を支援](https://github.com/sponsors/jungsori)していただけます。

### クレジット

開発は Sori、実装には Claude(Anthropic)の協力を得ました。
英語と日本語の翻訳には、一部 AI 翻訳を使用しています。

### ライセンス

MIT です。[LICENSE](LICENSE) をご覧ください。使用・改変・販売は自由です。配布するときは著作権表示を残してください。
リギングやリターゲットに使うキャラクター・モーションの利用条件は、それぞれのライセンスに従います。
