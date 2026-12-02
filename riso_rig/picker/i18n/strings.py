# -*- coding: utf-8 -*-
from __future__ import unicode_literals

STRINGS = {
    "window_title": {"ko": "RISO Picker", "en": "RISO Picker", "ja": "RISO Picker"},

    # 상단
    "ns_label": {"ko": "네임스페이스", "en": "Namespace", "ja": "ネームスペース"},
    "ns_none": {"ko": '(None)', "en": '(None)', "ja": '(None)'},   # 영어 고정
    "file_open": {"ko": 'Open...', "en": 'Open...', "ja": 'Open...'},   # 영어 고정
    "file_save": {"ko": 'Save', "en": 'Save', "ja": 'Save'},   # 영어 고정
    "file_save_as": {"ko": 'Save As...', "en": 'Save As...', "ja": 'Save As...'},   # 영어 고정
    "file_filter": {"ko": "RISO Picker (*.json)", "en": "RISO Picker (*.json)", "ja": "RISO Picker (*.json)"},
    "menu_rename": {"ko": "이름 변경", "en": "Rename", "ja": "名前を変更"},
    "menu_color": {"ko": "색 변경", "en": "Change Color", "ja": "色を変更"},
    "menu_replace_targets": {"ko": "대상을 현재 선택으로 교체", "en": "Replace Targets with Selection", "ja": "対象を現在の選択で置き換え"},
    "menu_print_targets": {"ko": "대상 출력", "en": "Print Targets", "ja": "対象を出力"},
    "menu_delete": {"ko": "삭제", "en": "Delete", "ja": "削除"},
    "menu_frame": {"ko": "전체 보기", "en": "Frame All", "ja": "すべてをフレーム"},

    # 대화 상자
    "rename_title": {"ko": "버튼 이름 변경", "en": "Rename Button", "ja": "ボタン名の変更"},
    "rename_label": {"ko": "새 이름:", "en": "New name:", "ja": "新しい名前:"},
    "confirm_title": {"ko": "확인", "en": "Confirm", "ja": "確認"},
    "confirm_delete": {
        "ko": "버튼 {n}개를 삭제하시겠습니까?",
        "en": "Delete {n} button(s)?",
        "ja": "ボタン{n}個を削除しますか?"},
    "confirm_discard": {
        "ko": "저장하지 않은 변경 사항이 있습니다. 버리시겠습니까?",
        "en": "There are unsaved changes. Discard them?",
        "ja": "保存されていない変更があります。破棄しますか?"},
    "err_title": {"ko": "오류", "en": "Error", "ja": "エラー"},
    "err_load": {
        "ko": "피커 파일을 열 수 없습니다.\n{err}",
        "en": "Could not open the picker file.\n{err}",
        "ja": "ピッカーファイルを開けません。\n{err}"},
    "err_save": {
        "ko": "피커 파일을 저장할 수 없습니다.\n{err}",
        "en": "Could not save the picker file.\n{err}",
        "ja": "ピッカーファイルを保存できません。\n{err}"},
    "err_schema": {
        "ko": "이 파일은 더 새로운 버전의 RISO Picker(스키마 {v})로 저장되었습니다. 플러그인을 업데이트해 주십시오.",
        "en": "This file was saved by a newer RISO Picker (schema {v}). Please update the plugin.",
        "ja": "このファイルは新しいバージョンのRISO Picker(スキーマ {v})で保存されています。プラグインを更新してください。"},

    # 툴팁
    "tip_targets_none": {"ko": "대상이 없습니다.", "en": "No targets.", "ja": "対象がありません。"},
    "tip_targets_more": {"ko": "{first} 외 {n}개", "en": "{first} + {n} more", "ja": "{first} 他{n}個"},

    # 상태 표시줄 / 로그
    "status_ready": {"ko": "준비되었습니다.", "en": "Ready.", "ja": "準備完了です。"},
    "status_done": {
        "ko": "'{label}' 버튼 작업을 완료했습니다. (현재 선택 {n}개)",
        "en": "'{label}' done. ({n} selected)",
        "ja": "'{label}' ボタンの操作が完了しました。(現在の選択 {n}個)"},
    "status_missing": {
        "ko": "없는 대상 {n}개를 건너뛰었습니다. 스크립트 에디터를 확인해 주십시오.",
        "en": "Skipped {n} missing target(s). See the Script Editor.",
        "ja": "シーンに存在しない対象{n}個をスキップしました。スクリプト エディタを確認してください。"},
    "warn_missing": {
        "ko": "'{label}' 버튼의 대상 중 씬에 없는 {n}개를 건너뛰었습니다: {names}",
        "en": "'{label}': skipped {n} target(s) not in the scene: {names}",
        "ja": "'{label}' ボタンの対象のうち、シーンに存在しない{n}個をスキップしました: {names}"},
    "warn_all_missing": {
        "ko": "'{label}' 버튼의 대상이 씬에 하나도 없습니다. 네임스페이스를 확인해 주십시오.",
        "en": "'{label}': none of the targets exist in the scene. Please check the namespace.",
        "ja": "'{label}' ボタンの対象がシーン内に1つもありません。ネームスペースを確認してください。"},
    "warn_ambiguous": {
        "ko": "이름이 같은 대상이 여러 개 있어 모두 포함했습니다: {names}",
        "en": "Multiple objects share these names; all were included: {names}",
        "ja": "同じ名前の対象が複数あるため、すべて含めました: {names}"},
    "warn_no_selection": {
        "ko": "먼저 대상을 선택해 주십시오.",
        "en": "Please select objects first.",
        "ja": "先に対象を選択してください。"},
    "info_targets": {
        "ko": "'{label}' 버튼의 대상 {n}개입니다:",
        "en": "'{label}' has {n} target(s):",
        "ja": "'{label}' ボタンの対象は{n}個です:"},
    "info_saved": {"ko": "저장했습니다: {path}", "en": "Saved: {path}", "ja": "保存しました: {path}"},
    "info_opened": {"ko": "열었습니다: {path}", "en": "Opened: {path}", "ja": "開きました: {path}"},

    # [B1] RISO 리그
    "riso_unsupported": {
        "ko": "이 리그는 더 새로운 RISO({v})로 빌드되었습니다. RISO Picker를 업데이트해 주십시오.",
        "en": "This rig was built with a newer RISO ({v}). Please update RISO Picker.",
        "ja": "このリグは新しいバージョンのRISO({v})でビルドされています。RISO Pickerを更新してください。"},
    "file_new_tab": {"ko": 'New Tab', "en": 'New Tab', "ja": 'New Tab'},   # 영어 고정
    "file_close_tab": {"ko": 'Close Tab', "en": 'Close Tab', "ja": 'Close Tab'},   # 영어 고정
    "dock_channel": {"ko": '채널 박스 옆에 도킹', "en": 'Dock Next to Channel Box', "ja": 'チャンネル ボックスの横にドッキング'},
    "dock_right": {"ko": '오른쪽에 도킹', "en": 'Dock Right', "ja": '右側にドッキング'},
    "dock_left": {"ko": '왼쪽에 도킹', "en": 'Dock Left', "ja": '左側にドッキング'},
    "dock_float": {"ko": '도킹 해제', "en": 'Undock', "ja": 'ドッキング解除'},
    "banner_missing": {
        "ko": "이 탭의 리그({ns})를 장면에서 찾을 수 없습니다. 레퍼런스가 언로드되었거나 삭제되었습니다.",
        "en": "The rig for this tab ({ns}) is not in the scene. Its reference was unloaded or removed.",
        "ja": "このタブのリグ({ns})がシーン内に見つかりません。リファレンスがアンロード、または削除されています。"},
    "banner_stale_version": {
        "ko": "리그가 바뀌었습니다: 피커는 RISO {old}, 리그는 RISO {new}입니다.",
        "en": "The rig has changed: picker is RISO {old}, rig is RISO {new}.",
        "ja": "リグが変更されました: ピッカーはRISO {old}、リグはRISO {new}です。"},
    "banner_stale_new": {
        "ko": "리그에 피커에 없는 컨트롤이 {n}개 있습니다.",
        "en": "The rig has {n} control(s) that are not in the picker.",
        "ja": "ピッカーにないコントローラーがリグに{n}個あります。"},
    "banner_rebuild": {"ko": "다시 만들기", "en": "Rebuild", "ja": "再作成"},
    "confirm_close_tab": {
        "ko": "이 탭에 저장하지 않은 변경 사항이 있습니다. 닫으시겠습니까?",
        "en": "This tab has unsaved changes. Close it anyway?",
        "ja": "このタブには保存されていない変更があります。閉じますか?"},
    "riso_tab_loaded": {
        "ko": "{ns}: 저장된 피커를 불러왔습니다 ({path})",
        "en": "{ns}: loaded the saved picker ({path})",
        "ja": "{ns}: 保存されたピッカーを読み込みました ({path})"},
    "riso_tab_load_failed": {
        "ko": "{ns}: 저장된 피커를 읽지 못해 자동으로 만들었습니다 ({err})",
        "en": "{ns}: could not read the saved picker, built one automatically ({err})",
        "ja": "{ns}: 保存されたピッカーを読み込めなかったため自動作成しました ({err})"},
    "riso_rebuilt": {
        "ko": "{ns}: RISO 피커를 다시 만들었습니다. 버튼 {n}개 — 아직 저장되지 않았습니다.",
        "en": "{ns}: rebuilt the RISO picker with {n} buttons — not saved yet.",
        "ja": "{ns}: RISOピッカーを再作成しました。ボタン{n}個 — まだ保存されていません。"},
    "err_save_hint": {
        "ko": "File > Save As...로 다른 위치를 골라 주세요.",
        "en": "Use File > Save As... to choose another location.",
        "ja": "File > Save As... で別の場所を選んでください。"},
    "marquee_label": {"ko": "드래그 선택", "en": "Drag selection", "ja": "ドラッグ選択"},
    "status_marquee": {
        "ko": "드래그 선택을 완료했습니다. (버튼 {b}개, 현재 선택 {n}개)",
        "en": "Drag selection done. ({b} buttons, {n} selected)",
        "ja": "ドラッグ選択が完了しました。(ボタン{b}個、現在の選択 {n}個)"},

    # 우클릭 편집 · 이동 모드 · 사용자 묶음 버튼
    "move_mode": {"ko": "이동 모드", "en": "Move Mode", "ja": "移動モード"},
    "move_banner": {
        "ko": "<b>이동 모드</b><br>"
              "· 버튼 옮기기: 왼쪽·가운데 버튼으로 끌기 (여러 개: 빈 곳 드래그 · Shift 클릭)<br>"
              "· 되돌리기 Ctrl+Z · 다시 실행 Ctrl+Y<br>"
              "· 끝내기: Esc 또는 우클릭 > 이동 모드",
        "en": "<b>Move mode</b><br>"
              "· Move buttons: drag with the left or middle button (several: drag on empty space · Shift-click)<br>"
              "· Undo Ctrl+Z · Redo Ctrl+Y<br>"
              "· Finish: Esc or right-click > Move Mode",
        "ja": "<b>移動モード</b><br>· ボタンの移動: 左／中ボタンでドラッグ(複数: 空いている場所をドラッグ · Shift+クリック)<br>· 元に戻す Ctrl+Z · やり直し Ctrl+Y<br>· 終了: Esc、または右クリック > 移動モード"
              "· ボタンの移動: 左・中ボタンでドラッグ (複数: 空き場所ドラッグ · Shiftクリック)<br>"
              "· 元に戻す Ctrl+Z · やり直し Ctrl+Y<br>"
              "· 終了: Esc または右クリック > 移動モード"},
    "group_default": {"ko": "묶음", "en": "Group", "ja": "グループ"},
    "status_user_kept": {
        "ko": "직접 만든 버튼 {n}개는 그대로 남겼습니다.",
        "en": "Kept {n} button(s) you created.",
        "ja": "ユーザーが作成したボタン{n}個はそのまま残しました。"},

    # 버튼 만들기(버튼 추가·묶음 버튼 통합)
    "menu_make_button": {"ko": "현재 선택으로 버튼 만들기", "en": "Create Button from Selection",
                         "ja": "現在の選択からボタンを作成"},
    "button_make_title": {"ko": "버튼 만들기", "en": "Create Button", "ja": "ボタン作成"},
    "status_button_made": {
        "ko": "'{label}' 버튼을 만들었습니다. (대상 {n}개)",
        "en": "Created button '{label}'. ({n} targets)",
        "ja": "ボタン '{label}' を作成しました。(対象 {n}個)"},

    # 탭 이름 · 피커 메뉴 정리
    "tab_default": {"ko": "Picker{n}", "en": "Picker{n}", "ja": "Picker{n}"},   # 탭 이름은 언어와 상관없이 영어
    "picker_rename_tab": {"ko": 'Rename Tab', "en": 'Rename Tab', "ja": 'Rename Tab'},   # 영어 고정
    "tab_rename_label": {"ko": 'New name (empty = default):', "en": 'New name (empty = default):', "ja": 'New name (empty = default):'},   # 영어 고정
    "empty_hint": {
        "ko": "열린 탭이 없습니다.\n\n캐릭터 컨트롤러를 하나 선택한 뒤 File > New Tab을 누르면\n그 캐릭터의 피커가 바로 만들어집니다.",
        "en": "No tabs open.\n\nSelect a control of a character, then File > New Tab\nto build that character's picker.",
        "ja": "開いているタブがありません。\n\nキャラクターのコントローラーを1つ選択してから File > New Tab を押すと、\nそのキャラクターのピッカーがすぐに作成されます。"},

    # Settings: Addbone 옵션
    "opt_addbone_visible": {"ko": "Addbone 표시", "en": "Show Addbone", "ja": "Addboneを表示"},

    # 스크립트 버튼
    "menu_make_script": {"ko": "스크립트 버튼 만들기", "en": "Create Script Button", "ja": "スクリプトボタンを作成"},
    "menu_edit_script": {"ko": "스크립트 편집", "en": "Edit Script", "ja": "スクリプトを編集"},
    "script_title": {"ko": "스크립트 버튼", "en": "Script Button", "ja": "スクリプトボタン"},
    "script_name": {"ko": "이름:", "en": "Name:", "ja": "名前:"},
    "script_lang": {"ko": "언어:", "en": "Language:", "ja": "言語:"},
    "script_default_name": {"ko": "Script", "en": "Script", "ja": "Script"},
    "script_hint_python": {
        "ko": "ns = 이 탭의 네임스페이스 접두어(예: 'c1:', 없으면 ''). cmds·mel을 바로 쓸 수 있습니다.\n예: cmds.select(ns + 'head_CTRL')",
        "en": "ns = this tab's namespace prefix (e.g. 'c1:', or ''). cmds and mel are available.\ne.g. cmds.select(ns + 'head_CTRL')",
        "ja": "ns = このタブのネームスペース接頭辞(例: 'c1:'、なければ '')。cmds・mel をそのまま使えます。\n例: cmds.select(ns + 'head_CTRL')"},
    "script_hint_mel": {
        "ko": "$ns = 이 탭의 네임스페이스 접두어(예: \"c1:\", 없으면 \"\").\n예: select ($ns + \"head_CTRL\");",
        "en": "$ns = this tab's namespace prefix (e.g. \"c1:\", or \"\").\ne.g. select ($ns + \"head_CTRL\");",
        "ja": "$ns = このタブのネームスペース接頭辞(例: \"c1:\"、なければ \"\")。\n例: select ($ns + \"head_CTRL\");"},
    "script_tip": {"ko": "{lang} 스크립트 — 누르면 실행", "en": "{lang} script — click to run", "ja": "{lang} スクリプト — クリックで実行"},
    "script_failed": {"ko": "스크립트 버튼 '{label}' 실행 중 오류:", "en": "Error in script button '{label}':",
                      "ja": "スクリプトボタン '{label}' の実行中にエラーが発生しました:"},
    "match_done": {
        "ko": "{limb} {mode}: 맞춤 — 차이 위치 {pos}, 회전 {rot}° (바뀐 채널 {n}개{keyed})",
        "en": "{limb} {mode}: matched — difference pos {pos}, rot {rot}° ({n} channel(s) changed{keyed})",
        "ja": "{limb} {mode}: 合わせました — 差 位置 {pos}、回転 {rot}° (変更チャンネル {n}個{keyed})"},
    "match_keyed": {"ko": ", 키 설정", "en": ", keyed", "ja": "、キー設定"},
    "match_fail_args": {
        "ko": "맞추기 버튼의 부위·방향이 올바르지 않습니다: {limb} {mode}",
        "en": "Invalid limb or direction on the match button: {limb} {mode}",
        "ja": "マッチボタンの部位・方向が正しくありません: {limb} {mode}"},
    "match_fail_limb": {
        "ko": "{limb}의 FK·IK·IKFK 정보를 찾지 못했습니다. 네임스페이스와 리그를 확인해 주십시오.",
        "en": "Could not find the FK, IK and IKFK info for {limb}. Check the namespace and the rig.",
        "ja": "{limb} の FK・IK・IKFK 情報が見つかりません。ネームスペースとリグを確認してください。"},
    "match_fail_missing": {
        "ko": "장면에 없는 노드: {name}",
        "en": "Node not found in the scene: {name}",
        "ja": "シーンにないノード: {name}"},
    "match_failed": {
        "ko": "IK/FK 맞추기 중 오류({label}):",
        "en": "Error while matching IK/FK ({label}):",
        "ja": "IK/FK マッチ中にエラー({label}):"},
    "script_notice_title": {"ko": "스크립트 버튼", "en": "Script Buttons", "ja": "スクリプトボタン"},
    "script_notice": {
        "ko": "이 피커에는 스크립트 버튼이 {n}개 있습니다. 누르면 코드가 실행됩니다.\n믿을 수 있는 파일인지 확인해 주세요.\n\n{path}",
        "en": "This picker has {n} script button(s). Clicking one runs its code.\nMake sure you trust this file.\n\n{path}",
        "ja": "このピッカーにはスクリプトボタンが{n}個あります。クリックするとコードが実行されます。\n信頼できるファイルか確認してください。\n\n{path}"},

    # 피커 전용 되돌리기
    "menu_undo": {"ko": 'Undo', "en": 'Undo', "ja": 'Undo'},   # 영어 고정
    "menu_redo": {"ko": 'Redo', "en": 'Redo', "ja": 'Redo'},   # 영어 고정
    "menu_bg_set": {"ko": "배경 이미지 지정...", "en": "Set Background Image...", "ja": "背景画像を設定..."},
    "menu_bg_clear": {"ko": "배경 이미지 지우기", "en": "Clear Background Image", "ja": "背景画像を消去"},
    "bg_pick_title": {
        "ko": "배경 이미지 고르기 — PNG·JPG, 이미지는 피커 파일 안에 함께 저장됩니다(2MB 이하 권장)",
        "en": "Choose Background Image — PNG/JPG, stored inside the picker file (2 MB or less recommended)",
        "ja": "背景画像を選択 — PNG/JPG(画像はピッカーファイル内に埋め込まれます。2MB以下推奨)"},
    "bg_filter": {"ko": "이미지 (*.png *.jpg *.jpeg)", "en": "Images (*.png *.jpg *.jpeg)", "ja": "画像 (*.png *.jpg *.jpeg)"},
    "bg_read_failed": {"ko": "이미지를 읽지 못했습니다: {err}", "en": "Could not read the image: {err}",
                       "ja": "画像を読み込めませんでした: {err}"},
    "bg_not_image": {"ko": "이미지 파일이 아닙니다:\n{path}", "en": "Not an image file:\n{path}",
                     "ja": "画像ファイルではありません:\n{path}"},
    "bg_too_big": {
        "ko": "이미지가 {mb}MB입니다. 피커 파일 안에 그대로 들어가 파일이 커집니다. 그래도 넣을까요?",
        "en": "The image is {mb} MB. It will be stored inside the picker file and make it larger. Use it anyway?",
        "ja": "画像サイズが{mb}MBあります。ピッカーファイル内にそのまま埋め込まれるため、ファイルが大きくなります。使用しますか?"},

    # 저장 안 한 편집 보호
    "confirm_unsaved": {
        "ko": "저장하지 않은 변경이 있는 탭: {names}\n저장할까요?",
        "en": "These tabs have unsaved changes: {names}\nSave them?",
        "ja": "保存されていない変更があるタブ: {names}\n保存しますか?"},
}
