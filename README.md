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

RISO는 Maya용 인간형 캐릭터 리깅 도구 묶음입니다(Body Rig · Retarget · Picker).
설치는 `riso_rig` 폴더를 Maya scripts 폴더에 넣고 `install_riso.mel`을 뷰포트에 끌어다 놓으면 됩니다. 자세한 내용은 `riso_rig/README.txt`를 보세요.
아직 지원하지 않는 것: 팔·다리 4개 캐릭터, 페이셜 리그, Lattice Deform 외 디포머.
Sori가 만들었고, 구현에는 Claude(Anthropic)의 도움을 받았습니다.
라이선스는 MIT입니다. 버그와 문의는 [Issues](../../issues)에 남겨 주세요. 코드 기여(PR)는 받지 않습니다.

## 日本語

RISO は Maya 用の人型キャラクター向けリギングツール集です(Body Rig · Retarget · Picker)。
`riso_rig` フォルダを Maya の scripts フォルダに入れ、`install_riso.mel` をビューポートにドラッグ＆ドロップしてください。詳しくは `riso_rig/README.txt` をご覧ください。
まだ対応していないもの: 腕・脚が4本のキャラクター、フェイシャルリグ、Lattice Deform 以外のデフォーマー。
開発は Sori、実装には Claude(Anthropic)の協力を得ました。
ライセンスは MIT です。不具合やご質問は [Issues](../../issues) へどうぞ。コードの提供(プルリクエスト)は受け付けていません。
