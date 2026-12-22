# -*- coding: utf-8 -*-
"""utils/i18n_en.py — English 번역표 {한국어 문장: English}. AI 번역을 일부 사용했다."""

STRINGS = {
    '언어':
        'Language',
    '언어를 바꾸면 창을 다시 엽니다.\n분석 결과는 ① 계층 검사부터 다시 실행해야 합니다. 계속하시겠습니까?':
        'Changing the language will reopen the window.\nYou will need to run the analysis again from ① Hierarchy Check. Continue?',
    '언어 변경':
        'Change Language',
    '최상위 조인트  (예: root / COG / pelvis / hips …)':
        'Top-level joint  (e.g. root / COG / pelvis / hips …)',
    '← 선택':
        '← Pick',
    '① 계층 검사':
        '① Hierarchy Check',
    '② 컴포넌트 분석':
        '② Component Analysis',
    '③ Mixamo 오리엔트 초기화':
        '③ Reset Mixamo Orients',
    '감지 안 됨':
        'Not detected',
    '포함':
        'Include',
    '분석 리포트를 .txt로 저장':
        'Save analysis report as .txt',
    '조인트 체인':
        'Joint Chain',
    'Joint Orient 분석':
        'Joint Orient Analysis',
    'Preferred Angle 분석':
        'Preferred Angle Analysis',
    '펼쳐서 결과보기 ▾':
        'Show results ▾',
    'Inverse Scale 분석':
        'Inverse Scale Analysis',
    '최상위 조인트: {p0}':
        'Top joint: {p0}',
    'Maya에서 조인트를 선택해 주십시오.':
        'Please select a joint in Maya.',
    '생성일시: {p0}':
        'Created: {p0}',
    '[계층 구조]':
        '[Hierarchy]',
    '(계층 검사 미실행)':
        '(Hierarchy check not run)',
    '(계층 검사를 실행하지 않았습니다)':
        '(The hierarchy check has not been run)',
    '[컴포넌트 감지 — {p0}개]':
        '[Detected components — {p0}]',
    '{p0} [{p1}] {p2}개{p3}':
        '{p0} [{p1}] {p2}{p3}',
    '[Joint Orient 진단]':
        '[Joint Orient Diagnosis]',
    '{p0}개 조인트에 로컬 회전값이 남아있습니다':
        '{p0} joints still have local rotation values',
    'Orient 클리어':
        'Orient: OK',
    '[Preferred Angle 진단]':
        '[Preferred Angle Diagnosis]',
    '{p0}개 조인트에 문제가 있습니다 ({p1}개 설정 안 됨, {p2}개 다축)':
        '{p0} joints have problems ({p1} not set, {p2} multi-axis)',
    '설정 안됨':
        'Not set',
    '2채널 이상 설정됨':
        'Set on 2+ channels',
    'Preferred Angle 클리어':
        'Preferred Angle: OK',
    '[Inverse Scale 진단]':
        '[Inverse Scale Diagnosis]',
    '{p0}개 조인트에서 inverseScale 연결이 끊어져 있습니다':
        '{p0} joints have a broken inverseScale connection',
    'Inverse Scale 클리어':
        'Inverse Scale: OK',
    '분석 리포트 저장':
        'Save Analysis Report',
    '리포트 저장 완료: {p0}':
        'Report saved: {p0}',
    '리포트 저장 실패: {p0}':
        'Failed to save the report: {p0}',
    '최상위 조인트를 입력하거나 선택해 주십시오.':
        'Please enter or pick the top joint.',
    '=COG 겸함':
        '=also COG',
    '=Pelvis 겸함':
        '=also Pelvis',
    '계층 검사: {p0}':
        'Hierarchy check: {p0}',
    '검사 오류: {p0}':
        'Check error: {p0}',
    '최상위 조인트를 먼저 확인해 주십시오(① 계층 검사).':
        'Please confirm the top joint first (① Hierarchy Check).',
    'Mixamo 오리엔트 초기화 완료 — 메시 {p0}개 재바인딩':
        'Mixamo orient reset complete — {p0} meshes rebound',
    'Mixamo Preferred Angle 설정 완료 — {p0}개 뼈':
        'Mixamo Preferred Angle set — {p0} joints',
    'Mixamo 오리엔트 초기화 실패: {p0}':
        'Mixamo orient reset failed: {p0}',
    'Mixamo 오리엔트 초기화 오류: {p0}':
        'Mixamo orient reset error: {p0}',
    '플랫폼 리그 감지 오류: {p0}':
        'Platform rig detection error: {p0}',
    '일반화 완료':
        'Normalized',
    '선택 사항':
        'Optional',
    ' (선택)':
        ' (Optional)',
    '일반화 표시를 최상위 널과 맨 위 조인트에 맞췄습니다: {p0}':
        'Synced the normalization markers on the top null and the top joint: {p0}',
    '바인드 포즈 업데이트 — 스킨 기록 {p0}개를 지금 위치로 갱신했습니다. 뼈와 메쉬는 지금 보이는 모양 그대로입니다(실행 취소로 되돌릴 수 있습니다). 정규화를 다시 실행합니다.':
        'Bind pose updated — {p0} skin records now use the current position. Joints and meshes keep their current look (undo restores it). Running the normalization again.',
    '{p0}: 지금 모양을 원래 모델링 모양에 구웠습니다(점 {p1}개)':
        '{p0}: baked the current shape into the original modeled shape ({p1} points)',
    '{p0}: 점 수가 맞지 않아 모양을 굽지 못했습니다':
        '{p0}: point counts differ, so the shape could not be baked',
    '{p0}: 모양 굽기 실패 — {p1}':
        '{p0}: shape bake failed — {p1}',
    '경첩 오프셋({p0} {p1}): 계산 실패 — {p2}':
        'Hinge offset ({p0} {p1}): calculation failed — {p2}',
    '경첩 오프셋({p0} {p1}): {p2} FK를 아래 뼈 축 둘레로 {p3:.2f}° — 굽는 면 기준 경첩':
        'Hinge offset ({p0} {p1}): {p2} FK turned {p3:.2f}° around the lower bone — hinge follows the bend plane',
    '일반화 필요':
        'Needs normalization',
    ' · 회전 {p0}개':
        ' · {p0} rotated',
    '일반화가 끝나 소스를 바꿀 수 없습니다.':
        'Normalization is complete, so the platform (source) can no longer be changed.',
    '감지가 틀리면 여기서 소스를 바꿔 주십시오.':
        'If the auto-detection is wrong, change the platform (source) here.',
    '플랫폼 리그':
        'Platform rig',
    '③ {p0} 스켈레톤 일반화':
        '③ Normalize {p0} Skeleton',
    '이미 {p0} 일반화가 끝난 스켈레톤이라 다시 실행하지 않습니다. 다시 실행하면 뼈대를 새로 만들어 CTRL Build 연결이 끊어집니다.':
        'This skeleton has already been normalized for {p0}, so it will not run again. Running it again would rebuild the skeleton and break the CTRL Build connections.',
    '플랫폼 리그 소스를 선택해 주십시오.':
        'Please select the platform rig (source).',
    '플랫폼 리그 일반화 오류: {p0}':
        'Platform rig normalization error: {p0}',
    '플랫폼 리그 일반화 실패: {p0}':
        'Platform rig normalization failed: {p0}',
    '선택 실패 — 씬에 없음: {p0}':
        'Selection failed — not in the scene: {p0}',
    '계층 검사 전':
        'Before hierarchy check',
    '감지 : {p0}개':
        'Detected : {p0}',
    '컴포넌트 분석 전':
        'Before component analysis',
    '⚠ 이 노드의 scale이 잠겨있어 연결을 건너뜁니다.\n빌드 후 수동으로 연결해 주십시오.':
        "⚠ This node's scale is locked, so the connection is skipped.\nPlease connect it manually after the build.",
    'Root 자신이 GlobalScale 연결 대상입니다(별도 null 없음).':
        'The Root itself is the GlobalScale target (no separate null).',
    '사용 안 함':
        'Off',
    'Plugin Setting에서 글로벌 스케일을 껐습니다 — GlobalScale 널 없이 루트 뼈가 최상위입니다':
        'Global Scale is turned off in Plugin Setting — the root joint is at the top with no GlobalScale null',
    '타입: Null':
        'Type: Null',
    '타입: Joint':
        'Type: Joint',
    '자동 감지됨: 애니메이션용 — COG 있음':
        'Auto-detected: Animation Rig — COG present',
    '자동 감지됨: 애니메이션용 — COG 있음, 최상위 조인트가 COG 역할 겸함':
        'Auto-detected: Animation Rig — COG present (the top-level joint also serves as COG)',
    'COG 역할을 겸합니다.':
        'Also acts as the COG.',
    '자동 감지됨: 바이패드 — COG 없음':
        'Auto-detected: Biped — No COG',
    'Pelvis 역할을 겸합니다.':
        'Also acts as the Pelvis.',
    ' · Mixamo 리그 감지됨':
        ' · Mixamo rig detected',
    '접기 ▴':
        'Collapse ▴',
    '<span style="color:{p0};">{p1}</span>  조인트 체인  ({p2}개)':
        '<span style="color:{p0};">{p1}</span>  Joint Chain  ({p2})',
    '── 보조 본 ({p0}개) ──':
        '── Helper joints ({p0}) ──',
    '펼치지 않고 바로 실행':
        'Run directly without expanding',
    '절차적으로 기본 스켈레톤(L)을 생성합니다.':
        'Procedurally creates a basic skeleton (L).',
    'Skeleton Importer 생성 실패: {p0}':
        'Failed to create Skeleton Importer: {p0}',
    'Skeleton Importer Finalize 실패: {p0}':
        'Skeleton Importer Finalize failed: {p0}',
    'Skeleton Builder: 가이드로 쓸 오브젝트를 먼저 선택해 주십시오.':
        'Skeleton Builder: Please select the objects to use as guides first.',
    'Skeleton Builder: 생성된 조인트가 없습니다 — 가이드 오브젝트 이름을 확인해 주십시오.':
        'Skeleton Builder: No joints were created — please check the guide object names.',
    'Skeleton Builder: 빌드 완료 — {p0}개 조인트 생성, Mirror + 정밀 오리엔트 + Preferred Angle 적용':
        'Skeleton Builder: Build complete — {p0} joints created, Mirror + precise orient + Preferred Angle applied',
    '가이드 오브젝트 위치를 기준으로 표준 부위(Center/Arm/Leg) 스켈레톤을 생성합니다.':
        'Creates a standard (Center/Arm/Leg) skeleton based on the guide object positions.',
    '전체 생성 On/Off':
        'Create All On/Off',
    '전체 부모 연결 On/Off':
        'Parent All On/Off',
    'Skeleton Builder 빌드 실패: {p0}':
        'Skeleton Builder build failed: {p0}',
    'Skeleton Builder: 빌드 로직이 아직 구현되지 않았습니다(다음 단계에서 추가 예정).':
        'Skeleton Builder: The build logic is not implemented yet (planned for a later step).',
    'Bone Builder: 체인 이름을 입력해 주십시오.':
        'Bone Builder: Please enter a chain name.',
    'Bone Builder: 생성된 조인트가 없습니다 — 가이드 오브젝트 이름을 확인해 주십시오.':
        'Bone Builder: No joints were created — please check the guide object names.',
    'Bone Builder: 빌드 완료 — {p0}개 조인트 생성, 체인별 오리엔트 적용':
        'Bone Builder: Build complete — {p0} joints created, per-chain orient applied',
    '이름과 개수를 직접 정해 임의의 체인을 가이드 위치에 생성합니다.':
        'Creates any chain at the guide positions with the name and count you choose.',
    'Bone Builder 빌드 실패: {p0}':
        'Bone Builder build failed: {p0}',
    'Bone Builder: 빌드 로직이 아직 구현되지 않았습니다(다음 단계에서 추가 예정).':
        'Bone Builder: The build logic is not implemented yet (planned for a later step).',
    '선택하거나 이름으로 지정한 조인트에 Preferred Angle 값을 일괄 적용합니다.':
        'Applies Preferred Angle values to the selected joints or to joints given by name.',
    '현재 선택 사용':
        'Use current selection',
    '이름 직접 입력':
        'Enter names',
    '뼈 개수':
        'Joint count',
    '뼈 이름':
        'Joint name',
    '시작 번호':
        'Start number',
    '끝 번호':
        'End number',
    'Preferred Angle 적용':
        'Apply Preferred Angle',
    'Preferred Angle: 대상 조인트를 찾지 못했습니다.':
        'Preferred Angle: No target joints were found.',
    'Preferred Angle 적용 완료 — {p0}개 조인트':
        'Preferred Angle applied — {p0} joints',
    'Rotate To Orient: 선택된 조인트가 없습니다.':
        'Rotate To Orient: No joints are selected.',
    'Rotate To Orient: {p0} 실패 — {p1}':
        'Rotate To Orient: {p0} failed — {p1}',
    'Rotate To Orient 적용 완료 — {p0}개 조인트':
        'Rotate To Orient applied — {p0} joints',
    '선택한 조인트의 Rotate → Orient 전송(펼치지 않고 바로 실행)':
        'Transfer Rotate → Orient on the selected joints (runs without expanding)',
    '선택한 조인트의 Rotate 값을 Joint Orient로 전송하고 Rotate는 0으로 초기화합니다.':
        "Transfers the selected joints' Rotate values into Joint Orient and resets Rotate to 0.",
    'Rotate → Orient 적용':
        'Apply Rotate → Orient',
    'LRA Toggle: 선택된 조인트가 없습니다.':
        'LRA Toggle: No joints are selected.',
    'LRA Toggle: {p0} 실패 — {p1}':
        'LRA Toggle: {p0} failed — {p1}',
    'LRA Toggle 완료 — {p0}개 조인트':
        'LRA Toggle complete — {p0} joints',
    '선택한 조인트의 LRA 표시 토글(펼치지 않고 바로 실행)':
        'Toggle LRA display on the selected joints (runs without expanding)',
    '선택한 조인트들의 Local Rotation Axis 표시 여부를 토글합니다.':
        'Toggles the Local Rotation Axis display of the selected joints.',
    'LRA 표시 토글':
        'Toggle LRA Display',
    'Joint Filter: 먼저 탐색을 시작할 최상위 부모를 선택해 주십시오.':
        'Joint Filter: Please select the top parent to search from first.',
    'Joint Filter: 선택한 계층 구조 아래에 조인트가 없습니다.':
        'Joint Filter: There are no joints under the selected hierarchy.',
    'Joint Filter 완료 — {p0}개 조인트만 선택됨':
        'Joint Filter complete — {p0} joints selected',
    '계층 구조 안에서 조인트만 재선택(펼치지 않고 바로 실행)':
        'Reselect only joints within the hierarchy (runs without expanding)',
    '선택한 오브젝트의 하위 계층에서 조인트만 필터링해서 재선택합니다.':
        'Filters the hierarchy under the selected objects and reselects only the joints.',
    '조인트만 선택':
        'Select Joints Only',
    'BlendShape Suffix: 블렌드 쉐이프 노드나 해당 메쉬를 선택해 주십시오.':
        'BlendShape Suffix: Please select a blend shape node or its mesh.',
    'BlendShape Suffix: 선택한 오브젝트에서 블렌드 쉐이프 노드를 찾지 못했습니다.':
        'BlendShape Suffix: No blend shape node was found on the selected objects.',
    "BlendShape Suffix 정리 완료 — {p0}개 타겟에서 'Shape' 제거":
        "BlendShape Suffix cleanup complete — removed 'Shape' from {p0} targets",
    "블렌드 쉐이프 타겟의 'Shape' 접미사 제거(펼치지 않고 바로 실행)":
        "Remove the 'Shape' suffix from blend shape targets (runs without expanding)",
    "선택한 블렌드 쉐이프(또는 메쉬)의 타겟 이름에서 'Shape' 접미사를 제거합니다.":
        "Removes the 'Shape' suffix from the target names of the selected blend shape (or mesh).",
    'Shape 접미사 제거':
        "Remove 'Shape' Suffix",
    'BlendShape Connection Transfer: 원본 블렌드 쉐이프 노드와 타겟 블렌드 쉐이프 노드, 딱 두 개를 순서대로 선택해 주십시오.':
        'BlendShape Connection Transfer: Please select exactly two nodes in order — the source blend shape node, then the target blend shape node.',
    'BlendShape Connection Transfer: weight 속성을 찾지 못함 — {p0}':
        'BlendShape Connection Transfer: weight attribute not found — {p0}',
    'BlendShape Connection Transfer: {p0} 연결 실패 — 건너뜀':
        'BlendShape Connection Transfer: {p0} connection failed — skipped',
    'BlendShape Connection Transfer 완료 — {p0}개 커넥션 처리됨':
        'BlendShape Connection Transfer complete — {p0} connections processed',
    '원본 블렌드 쉐이프의 연결을 새로운 타겟 블렌드 쉐이프로 이전합니다.':
        'Moves the connections of the source blend shape onto a new target blend shape.',
    '선택 순서 : 원본 → 타겟  / 블렌드 쉐이프 내 이름이 동일해야 작동합니다.':
        'Selection order: source → target  / The names inside the blend shapes must match.',
    '기존 연결 해제':
        'Disconnect existing',
    '연결 이전 적용':
        'Apply Connection Transfer',
    'Chain Parent: 자식화할 노드를 순서대로 2개 이상 선택해 주십시오.':
        'Chain Parent: Please select 2 or more nodes to parent, in order.',
    'Chain Parent: {p0} → {p1} 실패 — {p2}':
        'Chain Parent: {p0} → {p1} failed — {p2}',
    'Chain Parent 완료 — {p0}개 자식화됨':
        'Chain Parent complete — {p0} parented',
    '선택 순서대로 차례차례 자식화(펼치지 않고 바로 실행)':
        'Parent one after another in selection order (runs without expanding)',
    '선택한 순서 그대로, 차례차례 자식화합니다.':
        'Parents the nodes one after another, exactly in the selection order.',
    '순서대로 자식화':
        'Parent in Order',
    'Flatten Parent: 평탄화할 노드들을 먼저 선택해 주십시오.':
        'Flatten Parent: Please select the nodes to flatten first.',
    'Flatten Parent: 선택한 첫 번째 노드에 부모가 존재하지 않습니다.':
        'Flatten Parent: The first selected node has no parent.',
    'Flatten Parent: {p0} 실패 — {p1}':
        'Flatten Parent: {p0} failed — {p1}',
    'Flatten Parent 완료 — [{p0}] 아래로 {p1}개 재배치됨':
        'Flatten Parent complete — {p1} moved under [{p0}]',
    '첫 번째 노드의 부모 기준으로 전부 재배치(펼치지 않고 바로 실행)':
        "Move everything under the first node's parent (runs without expanding)",
    '첫 번째로 선택한 노드의 부모를 기준으로, 전부 그 아래 형제로 재배치합니다.':
        'Moves everything under the parent of the first selected node, as its siblings.',
    '부모 기준 평탄화':
        'Flatten to Parent',
    'Inverse Scale Repair: 선택된 오브젝트가 없어 씬 전체의 조인트를 검사합니다.':
        'Inverse Scale Repair: Nothing is selected, so all joints in the scene are checked.',
    'Inverse Scale Repair 완료 — {p0}개 연결 복구됨':
        'Inverse Scale Repair complete — {p0} connections restored',
    '끊어진 inverseScale 강제 재연결(펼치지 않고 바로 실행)':
        'Force-reconnect broken inverseScale (runs without expanding)',
    '연결이 끊어졌거나 잘못 연결된 inverseScale을 부모 조인트 기준으로 재연결합니다.':
        'Reconnects broken or wrongly connected inverseScale based on the parent joint.',
    'Inverse Scale 복구':
        'Repair Inverse Scale',
    'Hierarchy Dump: 먼저 최상위 뼈를 선택해 주십시오.':
        'Hierarchy Dump: Please select the top joint first.',
    'Hierarchy Dump: 선택한 노드가 씬에 없습니다 — {p0}':
        'Hierarchy Dump: The selected node is not in the scene — {p0}',
    'Hierarchy Dump 완료 — {p0}개 노드 (루트: {p1})':
        'Hierarchy Dump complete — {p0} nodes (root: {p1})',
    '선택한 최상위 조인트부터 전체 계층 구조를 텍스트 트리로 출력합니다.':
        'Prints the whole hierarchy from the selected top joint as a text tree.',
    '조인트만 표시':
        'Show joints only',
    '노드 타입 표시':
        'Show node types',
    '계층 구조 출력':
        'Print Hierarchy',
    '위 버튼을 누르면 계층 구조가 여기에 표시됩니다. 전체 선택(Ctrl+A) 후 복사해서 사용해 주십시오.':
        'Press the button above to show the hierarchy here. Select all (Ctrl+A) and copy it.',
    'Skeleton Importer: 1단계(L) 생성 완료 — GlobalScale_CTRL 커브 크기를 지금 조절해 주십시오.':
        'Skeleton Importer: Step 1 (L) created — please adjust the GlobalScale_CTRL curve size now.',
    'Skeleton Importer: GlobalScale_CTRL을 찾을 수 없습니다.':
        'Skeleton Importer: GlobalScale_CTRL was not found.',
    'Skeleton Importer: 2단계(Finalize) 완료 — Freeze → Mirror → Orient → Preferred Angle':
        'Skeleton Importer: Step 2 (Finalize) complete — Freeze → Mirror → Orient → Preferred Angle',
    '설명서':
        'Manual',
    '켜면 그룹 안을 세부 키(이름에서 번호·좌우를 뗀 것, 번호뿐이면 앞·뒤·옆)로 나눠 속성·IK를 따로 둡니다':
        'When on, the group is split into sub keys (the name without number/side; front·back·side when there are only numbers), each with its own attributes and IK',
    '세부 그룹':
        'Sub-groups',
    '+ 세부 그룹':
        '+ Sub-group',
    '세부 그룹을 추가합니다. 이름은 영문·숫자·_ 로 입력해 주십시오':
        'Adds a sub-group. Please use only letters, numbers and _ in the name',
    '체인 {p0}개: ':
        '{p0} chains: ',
    'SC 솔버':
        'SC Solver',
    '세부 그룹 선택':
        'Select Sub-group',
    '이 세부 그룹 체인의 뼈를 뷰포트에서 선택':
        "Select the joints of this sub-group's chains in the viewport",
    '세부 그룹에 추가':
        'Add to Sub-group',
    '뷰포트에서 선택한 뼈가 속한 체인을 이 세부 그룹으로':
        'Move the chains of the joints selected in the viewport into this sub-group',
    '이름 수정':
        'Rename',
    '세부 그룹 이름 바꾸기(기본 front·back·side 포함)':
        'Rename the sub-group (including the default front·back·side)',
    '삭제':
        'Delete',
    '삭제 — 이 체인들은 자동 분류(그것도 없으면 미배정)로 돌아갑니다':
        'Delete — these chains go back to the automatic grouping (or unassigned if there is none)',
    '{p0} (미배정) IK':
        '{p0} (unassigned) IK',
    'IK를 만들 수 있는 체인이 없습니다(뼈 1개 또는 분기)':
        'No IK-compatible chains found (single-joint or branching chains)',
    '이름(영문·숫자·_):':
        'Name (letters, numbers, _):',
    "세부 그룹 이름 '{p0}'은 쓸 수 없습니다(영문으로 시작, 영문·숫자·_만)":
        "The sub-group name '{p0}' cannot be used (start with a letter; letters, numbers and _ only)",
    '세부 그룹 추가':
        'Add Sub-group',
    '세부 그룹을 추가하는 중...':
        'Adding the sub-group...',
    '세부 그룹 이름 바꾸기':
        'Rename Sub-group',
    "세부 그룹 '{p0}'이 이미 있습니다":
        "The sub-group '{p0}' already exists",
    '세부 그룹 이름을 바꾸는 중...':
        'Renaming the sub-group...',
    '세부 그룹을 삭제하는 중...':
        'Deleting the sub-group...',
    '세부 그룹 {p0}: 체인 {p1}개, 뼈 {p2}개 선택':
        'Sub-group {p0}: {p1} chains, {p2} joints selected',
    '세부 그룹 배정: 뷰포트에서 뼈를 먼저 선택해 주십시오':
        'Sub-group assignment: please select joints in the viewport first',
    '세부 그룹 배정: 체인 {p0}개 → {p1}':
        'Sub-group assignment: {p0} chains → {p1}',
    '세부 그룹에 추가하는 중...':
        'Adding to the sub-group...',
    '처리 중':
        'Processing...',
    'UI를 다시 구성하는 중...':
        'Rebuilding the UI...',
    '세부 그룹을 반영하는 중...':
        'Applying the sub-groups...',
    '독립 그룹을 반영하는 중...':
        'Applying the independent groups...',
    '그룹 묶기를 반영하는 중...':
        'Applying the group merge...',
    '{p0}_FK({p1}) 회전 축 설정':
        '{p0}_FK ({p1}) rotation axes',
    '{p0} IK CTRL 생성':
        'Create {p0} IK CTRL',
    '먼저 Skeleton Analyzer에서 컴포넌트 분석을 실행해 주십시오.':
        'Please run the component analysis in Skeleton Analyzer first.',
    'COG 구조':
        'COG structure',
    'pelvis 구조':
        'pelvis structure',
    '계층 네이밍 방식({p0})':
        'Hierarchy naming ({p0})',
    'Bone Builder: 가이드로 쓸 오브젝트를 먼저 선택해 주십시오.':
        'Bone Builder: Please select the objects to use as guides first.',
    'Guide Build를 실행하면 아래 locator가 연결된 뼈 위치에 생성됩니다.<br>위치를 옮기면 CTRL Build 시 그 위치를 기준으로 해당 컨트롤이 만들어집니다.<br>heel / toe / bank locator는 컨트롤로 변환되지 않는 발 동작 전용 보조 가이드입니다.':
        'Running Guide Build creates the locators below at their matching joint positions.<br>If you move them, CTRL Build creates the matching controls at those positions.<br>The heel / toe / bank locators are pivot guides for foot roll only and are not turned into controls.',
    '(컨트롤로 변환되지 않음)':
        '(not turned into a control)',
    'Locator 목록':
        'Locator List',
    '선택 항목':
        'Selected items',
    '▶  Guide Locator 생성':
        '▶  Create Guide Locators',
    '▶  Guide Locator 위치 출력':
        '▶  Print Guide Locator Positions',
    '위 버튼을 누르면 현재 가이드 위치가 여기에 표시됩니다. 전체 선택(Ctrl+A) 후 복사해서 사용해 주십시오.':
        'Press the button above to show the current guide positions here. Select all (Ctrl+A) and copy it.',
    'CTRL Build 설정 저장 (분석 완료 후 사용 가능)':
        'Save CTRL Build settings (available after analysis)',
    'CTRL Build 설정 불러오기 (분석 완료 후 사용 가능)':
        'Load CTRL Build settings (available after analysis)',
    'CTRL Build 전체 펼치기':
        'Expand All CTRL Build Sections',
    'CTRL Build 전체 접기':
        'Collapse All CTRL Build Sections',
    '⚠ Guide를 설정해 주십시오. Guide Build를 먼저 실행해야 CTRL Build를 진행할 수 있습니다.':
        '⚠ Please set up the guides. Run Guide Build first before CTRL Build.',
    '▶  전체 리그 빌드':
        '▶  Build Full Rig',
    '아래 버튼은 지금까지 빌드한 모든 컨트롤/노드를 삭제하고 되돌립니다. 커스텀 컨트롤을 다시 시도하고 싶을 때 사용해 주십시오.':
        'The button below deletes every control/node built so far and reverts the scene. Use it when you want to try custom controls again.',
    '↺  리그 초기화 (되돌리기)':
        '↺  Reset Rig (Undo Build)',
    '선택한 메쉬에 라티스 디포머(Squash&Stretch 포함)를 생성합니다.':
        'Creates a lattice deformer (with Squash & Stretch) on the selected meshes.',
    'Root CTRL 이름':
        'Root CTRL name',
    'Head CTRL 이름':
        'Head CTRL name',
    'Lattice 세로 분할':
        'Lattice vertical divisions',
    'Lattice 제어 방식':
        'Lattice control mode',
    '컨트롤 개수':
        'Control count',
    '2개 (Bottom/Top)':
        '2 (Bottom/Top)',
    '3개 (Bottom/Mid/Top)':
        '3 (Bottom/Mid/Top)',
    'Roll 연결 축':
        'Roll connection axis',
    '컨트롤 색상':
        'Control color',
    'Lattice Deform 생성':
        'Create Lattice Deform',
    'Lattice Deform: Root/Head CTRL 이름과 Global Scale Attr 이름을 모두 입력해 주십시오.':
        'Lattice Deform: Please enter the Root/Head CTRL names and the Global Scale attribute name.',
    'Lattice Deform 빌드 실패: {p0}':
        'Lattice Deform build failed: {p0}',
    '↺  Lattice Deform 초기화 (되돌리기)':
        '↺  Reset Lattice Deform (Undo)',
    'Lattice Deform 초기화: 되돌릴 빌드 기록이 없습니다.':
        'Reset Lattice Deform: There is no build to revert.',
    'Lattice Deform 초기화':
        'Reset Lattice Deform',
    '지금까지 빌드한 Lattice Deform 결과({p0}개 최상위 그룹)를 모두 삭제하고 되돌립니다. 계속하시겠습니까?':
        'This deletes every Lattice Deform result built so far ({p0} top groups) and reverts it. Continue?',
    'Lattice Deform 초기화: 취소됨':
        'Reset Lattice Deform: cancelled',
    'Lattice Deform 초기화 완료 ({p0}개 삭제)':
        'Lattice Deform reset complete ({p0} deleted)',
    'Lattice Deform: 라티스를 적용할 메쉬(들)를 먼저 선택해 주십시오!':
        'Lattice Deform: Please select the mesh(es) to apply the lattice to first!',
    'Lattice Deform: {p0}을 찾지 못했습니다.':
        'Lattice Deform: {p0} was not found.',
    'Lattice Deform: {p0}.{p1}을 찾지 못했습니다.':
        'Lattice Deform: {p0}.{p1} was not found.',
    'HLD 진단: lattice 생성 시작':
        'HLD diagnosis: creating lattice',
    'HLD 진단: lattice() 반환값 = {p0}':
        'HLD diagnosis: lattice() returned {p0}',
    'HLD 진단: lat={p0}, base={p1} 생성 완료':
        'HLD diagnosis: lat={p0}, base={p1} created',
    'HLD 진단: 바운딩 박스 측정 완료 — {p0}':
        'HLD diagnosis: bounding box measured — {p0}',
    'HLD 진단: 공통 그룹 4개 생성 완료':
        'HLD diagnosis: 4 common groups created',
    'HLD 진단: Head_Deform_SS 속성 추가 완료, 모드 {p0} 진입':
        'HLD diagnosis: Head_Deform_SS attribute added, entering mode {p0}',
    'Lattice Deform 생성 완료 — 백그라운드 노드(bindPose/dagPose) 네이밍 클린업 완료':
        'Lattice Deform created — background node (bindPose/dagPose) naming cleaned up',
    '◀ L 미러링 적용됨':
        '◀ L mirror applied',
    "  [미러링] '{p0}' 는 씬에 없음 → 사전등록 셰이프로 간주, 그대로 사용":
        "  [Mirror] '{p0}' is not in the scene → treated as a preset shape and used as is",
    "  [미러링] '{p0}' 는 nurbsCurve가 아님 → 그대로 사용":
        "  [Mirror] '{p0}' is not a nurbsCurve → used as is",
    "  [미러링] '{p0}' → '{p1}' (축={p2}, 피벗={p3} 기준 CV {p4}개 반전)":
        "  [Mirror] '{p0}' → '{p1}' (axis={p2}, pivot={p3}, {p4} CVs flipped)",
    '  [미러링] 실패({p0}): {p1} — 미러링 없이 원본 값 사용':
        '  [Mirror] failed ({p0}): {p1} — using the original value without mirroring',
    'L→R 미러링: 시작 — 축={p0}, 대상 {p1}쌍':
        'L→R Mirror: start — axis={p0}, {p1} pairs',
    "L→R 미러링: 사전등록 셰이프 그대로 사용: '{p0}'":
        "L→R Mirror: preset shape used as is: '{p0}'",
    "L→R 미러링: 사용자 지정 셰이프: '{p0}' → '{p1}'":
        "L→R Mirror: custom shape: '{p0}' → '{p1}'",
    "L→R 미러링: 개별 지정 '{p0}': '{p1}' → '{p2}'":
        "L→R Mirror: individual '{p0}': '{p1}' → '{p2}'",
    "L→R 미러링: 정렬 드롭다운: '{p0}' 그대로 사용":
        "L→R Mirror: alignment dropdown: '{p0}' used as is",
    'L→R 미러링: Offset 개수: {p0} 그대로 사용':
        'L→R Mirror: Offset count: {p0} used as is',
    'L→R 미러링: 완료 — 임시 노드 {p0}개 생성됨':
        'L→R Mirror: done — {p0} temporary nodes created',
    'L→R 미러링: 임시 미러 커브 {p0}개 정리 완료':
        'L→R Mirror: {p0} temporary mirror curves cleaned up',
    "CTRL Build: R 미러링 — '{p0}'에 매칭되는 본이 {p1}개라 모호함({p2}) — 첫 번째를 사용":
        "CTRL Build: R mirror — {p1} joints match '{p0}', which is ambiguous ({p2}) — using the first one",
    'CTRL Build: R 미러링 — {p0}을 찾지 못해 {p1} 건너뜀':
        'CTRL Build: R mirror — {p0} not found, {p1} skipped',
    'CTRL Build: R 미러링 — {p0}의 R 짝을 찾지 못해 건너뜀':
        'CTRL Build: R mirror — no R pair found for {p0}, skipped',
    'CTRL Build: R 미러링 대상이 없어 r_locator_GRP를 만들지 않음':
        'CTRL Build: nothing to mirror to R, so r_locator_GRP is not created',
    'CTRL Build: l_locator_GRP 기반 R locator 미러링 완료':
        'CTRL Build: R locators mirrored from l_locator_GRP',
    '가이드 위치 출력: 가이드 로케이터를 찾지 못했습니다 — Guide Locator 생성을 먼저 실행해 주십시오.':
        'Print guide positions: no guide locators found — please run Create Guide Locators first.',
    '가이드 위치 출력 완료 — {p0}개':
        'Guide positions printed — {p0}',
    'Guide Build 대상: {p0}':
        'Guide Build targets: {p0}',
    'Guide Build: 먼저 Skeleton Analyzer에서 컴포넌트 분석을 실행해 주십시오.':
        'Guide Build: Please run the component analysis in Skeleton Analyzer first.',
    'Guide Build: {p0} ball/toe 본을 모두 찾지 못해 heel/ball/toe/bank locator를 만들지 않습니다 — IK Foot Operation에는 thigh→calf→foot→ball→toe 또는 thigh→calf→foot→toe 본 체인이 필요합니다.':
        'Guide Build: {p0} — neither ball nor toe joint was found, so the heel/ball/toe/bank locators are not created — IK Foot Operation needs a thigh→calf→foot→ball→toe or thigh→calf→foot→toe chain.',
    'Guide Build: {p0} leg 컴포넌트를 찾지 못해 foot IK PoleVector locator를 건너뜀':
        'Guide Build: {p0} leg component not found, foot IK PoleVector locator skipped',
    'Guide Build: {p0} arm 컴포넌트를 찾지 못해 hand IK PoleVector locator를 건너뜀':
        'Guide Build: {p0} arm component not found, hand IK PoleVector locator skipped',
    'Guide Build: {p0} foot 본을 찾지 못해 foot Set locator를 건너뜀':
        'Guide Build: {p0} foot joint not found, foot Set locator skipped',
    'Guide Build: {p0} hand 본을 찾지 못해 hand Set locator를 건너뜀':
        'Guide Build: {p0} hand joint not found, hand Set locator skipped',
    'Guide Build: spine 본이 {p0}개(최소 5개 필요)라 Spine Set locator를 만들지 않습니다.':
        'Guide Build: {p0} spine joints (5 or more needed), so the Spine Set locator is not created.',
    'Guide Build: spine 컴포넌트를 찾지 못해 Spine Set locator를 건너뜀':
        'Guide Build: spine component not found, Spine Set locator skipped',
    'Guide Build: head 본을 찾지 못해 Eye locator를 건너뜀':
        'Guide Build: head joint not found, Eye locator skipped',
    'Guide Build: locator {p0}개, 그룹 {p1}개 생성 완료':
        'Guide Build: {p0} locators and {p1} groups created',
    "Skeleton Analyzer 탭에서 Root 조인트를 지정하고 '계층 검사'를 먼저 실행해 주십시오.":
        "Please set the Root joint in the Skeleton Analyzer tab and run 'Hierarchy Check' first.",
    "계층 검사는 완료됐습니다. Skeleton Analyzer 탭에서 '컴포넌트 분석'을 실행해 주십시오.":
        "The hierarchy check is done. Please run 'Component Analysis' in the Skeleton Analyzer tab.",
    'Skeleton Analyzer 탭에서 컴포넌트 분석을 먼저 실행해 주십시오.':
        'Please run the component analysis in the Skeleton Analyzer tab first.',
    'CTRL Build 설정 저장':
        'Save CTRL Build Settings',
    'CTRL Build 설정 저장 완료: {p0}':
        'CTRL Build settings saved: {p0}',
    'CTRL Build 설정 저장 실패: {p0}':
        'Failed to save CTRL Build settings: {p0}',
    'CTRL Build 설정 불러오기':
        'Load CTRL Build Settings',
    'CTRL Build 설정 불러오기 실패: {p0}':
        'Failed to load CTRL Build settings: {p0}',
    '설정을 불러오는 중...':
        'Loading settings...',
    'CTRL Build 설정 불러오기 완료 ({p0}개 항목 복원): {p1}':
        'CTRL Build settings loaded ({p0} items restored): {p1}',
    'CTRL Build 설정 불러오기 중 오류 발생: {p0}':
        'Error while loading CTRL Build settings: {p0}',
    '자동':
        'Auto',
    '스킨 페인트 없음 — 트위스트 없는 구조로 빌드':
        'No skin weights — built without twist',
    '이 트위스트 뼈들에 스킨 웨이트가 없어 빌드에서 무시됩니다. 웨이트를 칠한 뒤 다시 분석하면 트위스트 구조로 빌드됩니다':
        'These twist joints have no skin weights, so they are ignored in the build. Paint weights and analyze again to build them with twist.',
    '{p0}에 스킨 웨이트가 없어 무시됩니다(트위스트가 없는 것으로 빌드)':
        '{p0} has no skin weights and is ignored (built as if there were no twist)',
    '{p0}: 이동 {p1:.3f}, 회전 {p2:.2f}도':
        '{p0}: translate {p1:.3f}, rotate {p2:.2f}°',
    '외 {p0}개':
        'and {p0} more',
    '바인드 포즈':
        'Bind Pose',
    '바인드 포즈가 틀어진 뼈:\n':
        'Joints whose bind pose is off:\n',
    '\n\n지금 위치를 바인드로 사용하시겠습니까?':
        '\n\nUse the current position as the bind pose?',
    'Mixamo 리그 감지 — {p0}개 조인트 키 데이터 정리':
        'Mixamo rig detected — key data cleaned on {p0} joints',
    'Mixamo 리그 감지 — {p0}개 조인트 리네이밍':
        'Mixamo rig detected — {p0} joints renamed',
    '분석 완료 — {p0}개 컴포넌트 감지':
        'Analysis complete — {p0} components detected',
    '분석 오류: {p0}':
        'Analysis error: {p0}',
    '제외됨':
        'Excluded',
    ' — {p0} CTRL 생성지점':
        ' — {p0} CTRL position',
    '<span style="color:#dd8855;font-size:10px;">  ⚠ ball/toe 본 모두 없음(IK Foot Operation 불가)</span>':
        '<span style="color:#dd8855;font-size:10px;">  ⚠ no ball/toe joint (IK Foot Operation unavailable)</span>',
    '<span style="color:{p0};font-weight:bold;">{p1}</span><span style="color:#4a4a4a;">  [{p2}]  {p3}개</span><span style="color:#6a9a6a;font-size:10px;">{p4}</span>{p5}':
        '<span style="color:{p0};font-weight:bold;">{p1}</span><span style="color:#4a4a4a;">  [{p2}]  {p3}</span><span style="color:#6a9a6a;font-size:10px;">{p4}</span>{p5}',
    '⚠ Bone의 이름 관리가 필요합니다. Rig Builder가 비정상적으로 작동할 수 있습니다. (중복 요소 : {p0}개)':
        '⚠ Joint names need cleanup. Rig Builder may not work correctly. (duplicates: {p0})',
    '중복으로 판단된 항목:\n':
        'Items found to be duplicates:\n',
    '{p0}개 설정 안 됨':
        '{p0} not set',
    '{p0}개 다축(2채널 이상)':
        '{p0} multi-axis (2+ channels)',
    '{p0}개 조인트에 Preferred Angle 문제가 있습니다 ({p1})':
        '{p0} joints have Preferred Angle problems ({p1})',
    '빌드할 컴포넌트가 없습니다. Skeleton 탭에서 분석해 주십시오.':
        'No components to build. Run Component Analysis in the Skeleton Analyzer tab.',
    'Guide Build를 먼저 실행해야 합니다.':
        'Guide Build must be run first.',
    '리그 초기화: 되돌릴 빌드 기록이 없습니다.':
        'Reset Rig: There is no build to revert.',
    '리그 초기화':
        'Reset Rig',
    '지금까지 빌드한 컨트롤/노드 {p0}개를 모두 삭제하고 되돌립니다.\n계속하시겠습니까?':
        'This deletes all {p0} controls/nodes built so far and reverts the scene.\nContinue?',
    '리그 초기화: 취소됨':
        'Reset Rig: cancelled',
    '리그 초기화: 가이드 로케이터는 유지됨(설정에 따라)':
        'Reset Rig: guide locators kept (per setting)',
    'Sub Ctrl 생성':
        'Create Sub Ctrl',
    '컨트롤 정렬':
        'Control alignment',
    '{p0} 옵션':
        '{p0} options',
    '{p0} Sub Ctrl 생성':
        'Create {p0} Sub Ctrl',
    '{p0} 셰이프':
        '{p0} shape',
    '{p0} 컨트롤 셰이프':
        '{p0} control shape',
    '색깔 선택':
        'Color',
    'Spine  ({p0}개 조인트)':
        'Spine  ({p0} joints)',
    '전환 어트리뷰트 타입':
        'Switch attribute type',
    'Spine 본이 {p0}개(최소 5개부터 IK/Set 지원) — FK만 빌드됩니다.':
        '{p0} spine joints (IK/Set need 5 or more) — built as FK only.',
    'FK 컨트롤 셰이프':
        'FK control shape',
    'FK 색깔 선택':
        'FK color',
    'IK 컨트롤 셰이프':
        'IK control shape',
    'IK 색깔 선택':
        'IK color',
    'Set 컨트롤 셰이프':
        'Set control shape',
    'Set 색깔 선택':
        'Set color',
    'Head / Neck  ({p0}개 조인트)':
        'Head / Neck  ({p0} joints)',
    'Neck 컨트롤 셰이프':
        'Neck control shape',
    'Neck 색깔 선택':
        'Neck color',
    'Head 컨트롤 셰이프':
        'Head control shape',
    'Head 색깔 선택':
        'Head color',
    'Eye 컨트롤 셰이프':
        'Eye control shape',
    'Eye 색깔 선택':
        'Eye color',
    '컨트롤 셰이프':
        'Control shape',
    'Arm  ({p0}개 조인트)':
        'Arm  ({p0} joints)',
    'Auto_Rotate/Stretch/Lock_knee 같은 전환용 어트리뷰트를\n부드럽게(Float) 만들지, 딱 끊기게(Integer) 만들지 선택합니다.':
        'Choose whether switch attributes such as Auto_Rotate/Stretch/Lock_knee\nchange smoothly (Float) or in steps (Integer).',
    '최댓값':
        'Max',
    '최솟값':
        'Min',
    '배율':
        'Scale',
    'Hand Set 컨트롤 셰이프':
        'Hand Set control shape',
    'Hand Set 색깔 선택':
        'Hand Set color',
    'PV 컨트롤 셰이프':
        'PV control shape',
    'PV 색깔 선택':
        'PV color',
    'Twist  ({p0}개 조인트)':
        'Twist  ({p0} joints)',
    '아래팔이 손목 비틀림을 받는 비율. 0이면 트위스트만 비틀림. 아래팔에 넓게 웨이트를 칠한 경우에만 조절':
        'How much of the wrist twist the forearm takes. 0 means only the twist joints twist. Adjust only if skin weights are broadly blended across the forearm.',
    '{p0}에 스킨 웨이트가 없어 비활성입니다. 웨이트를 칠한 뒤 다시 분석해 주십시오':
        '{p0} has no skin weights, so this is disabled. Paint weights and analyze again',
    '마디가 4개 이상: {p0} — Cup 뼈라면 이름에 metacarpal·cup을 넣어 주십시오':
        '4 or more segments: {p0} — if these are cup joints, include metacarpal·cup in their names',
    'Finger Anim CTRL 생성':
        'Create Finger Anim CTRL',
    '중지 끝':
        'Middle fingertip',
    'hand_Set_CTRL 위':
        'Above hand_Set_CTRL',
    'Finger Anim CTRL 위치':
        'Finger Anim CTRL position',
    'Finger IK 생성':
        'Create Finger IK',
    'Finger 컨트롤 셰이프':
        'Finger control shape',
    'Finger 색깔 선택':
        'Finger color',
    '셰이프':
        'Shape',
    'Cup Bone CTRL 셰이프':
        'Cup Bone CTRL shape',
    'Cup Bone CTRL 색깔':
        'Cup Bone CTRL color',
    'Finger Anim CTRL 셰이프':
        'Finger Anim CTRL shape',
    'Finger Anim CTRL 색깔':
        'Finger Anim CTRL color',
    '손 기준':
        'Hand Aligned',
    '사용자 지정 셰이프일 때만 적용됩니다. World: 그린 모양 그대로 월드에 놓입니다. 손 기준: T-pose에서는 World와 같고, A-pose에서는 손이 기운 만큼 함께 기울어집니다':
        'Applies only to custom shapes. World: placed in the world exactly as drawn. Hand Aligned: same as World in T-pose; in A-pose it tilts along with the hand.',
    'Finger Anim CTRL 정렬':
        'Finger Anim CTRL alignment',
    '{p0} 색깔':
        '{p0} color',
    'Leg  ({p0}개 조인트)':
        'Leg  ({p0} joints)',
    'Foot Set 컨트롤 셰이프':
        'Foot Set control shape',
    'Foot Set 색깔 선택':
        'Foot Set color',
    '종아리가 발 비틀림(FK)을 받는 비율. 0이면 트위스트만 비틀림. 종아리에 넓게 웨이트를 칠한 경우에만 조절':
        'How much of the foot twist (FK) the calf takes. 0 means only the twist joints twist. Adjust only if skin weights are broadly blended across the calf.',
    'Addbone  ({p0}개)':
        'Addbone  ({p0})',
    '그룹 묶기':
        'Merge Groups',
    '하나로 묶을 그룹: ':
        'Groups to merge: ',
    '독립 그룹':
        'Independent Groups',
    '{p0}  ({p1}개 조인트)':
        '{p0}  ({p1} joints)',
    '웨이트 없음 — 미지원':
        'No skin weights — not supported',
    '이 체인과 그 아래 뼈들에 스킨 웨이트가 없어 빌드하지 않습니다. 웨이트를 칠한 뒤 다시 분석하면 지원됩니다':
        'This chain and the joints below it have no skin weights, so it is not built. Paint weights and analyze again to support it.',
    '자동 ({p0})':
        'Auto ({p0})',
    '이 체인이 속할 세부 그룹. 자동은 머리 기준 위치로 정합니다':
        'The sub-group this chain belongs to. Auto decides by position relative to the head.',
    'IK 솔버':
        'IK Solver',
    'IK 셰이프':
        'IK shape',
    '{p0}  ({p1}개)':
        '{p0}  ({p1})',
    '묶인 그룹: ':
        'Merged groups: ',
    '웨이트 없음 — 미지원(빌드하지 않습니다)':
        'No skin weights — not supported (not built)',
    '끄면 이 그룹은 Set_CTRL을 만들지 않습니다. IK는 지원되지 않으며 FK로만 빌드됩니다':
        'When off, this group does not create a Set_CTRL. IK is not supported and it is built as FK only.',
    'Set_CTRL 생성':
        'Create Set_CTRL',
    '{p0}_Set_CTRL 셰이프':
        '{p0}_Set_CTRL shape',
    '{p0}_Set_CTRL 색깔':
        '{p0}_Set_CTRL color',
    'Addbone_Set  ({p0}개)':
        'Addbone_Set  ({p0})',
    'Addbone_Set_CTRL 셰이프':
        'Addbone_Set_CTRL shape',
    'Addbone_Set_CTRL 색깔':
        'Addbone_Set_CTRL color',
    'Master_Set_CTRL 셰이프':
        'Master_Set_CTRL shape',
    'Master_Set_CTRL 색깔':
        'Master_Set_CTRL color',
    '뼈 방향 배치':
        'Joint Direction',
    'World Origin 정렬':
        'World Origin',
    '켜면 공용 Addbone_Set 대신 자기 그룹({p0}_Set_CTRL)으로':
        'When on, uses its own group ({p0}_Set_CTRL) instead of the shared Addbone_Set',
    '사전 등록':
        'Preset',
    '사용자 지정':
        'Custom',
    'Maya 커브 이름':
        'Maya curve name',
    '선택':
        'Pick',
    '셰이프 개별 지정':
        'Per-joint shapes',
    '뷰포트에서 다중 선택한 커브를 선택 순서 그대로 아래 행에 순차 입력':
        'Fill the rows below with the curves multi-selected in the viewport, in selection order',
    "'{p0}' 체인 — 뷰포트 선택 순서대로 아래 행에 순차 입력":
        "'{p0}' chain — fill the rows below in viewport selection order",
    '선택 목록 일괄 불러오기':
        'Load Selection List',
    '오브젝트를 선택한 후 버튼을 눌러 주십시오.':
        'Please select an object and then press the button.',
    'L → R 미러링':
        'L → R Mirror',
    '[L → R 미러링 기능 안내]\n이 옵션을 켜면 오른쪽(R) 파츠의 설정이 왼쪽(L)을 자동으로 따라가며 동기화됩니다.\n단, 색상은 자동으로 복사되지 않으므로 직접 지정해야 합니다.\n\n데이터 속성에 따라 다음과 같이 복사 방식이 다르게 적용됩니다.\n\n셰이프 데이터 : 사전등록 및 사용자 지정 형태는 선택한 미러 축(X, Y, Z)을 기준으로 대칭 반전되어 적용됩니다.\n\n옵션 데이터 : Offset 개수, IK 컨트롤 정렬 등 드롭다운이나 숫자로 지정하는 값은 반전 없이 왼쪽(L) 값과 동일하게 복사됩니다.':
        '[About L → R Mirror]\nWhen this option is on, the right (R) part settings automatically follow and stay in sync with the left (L).\nColors are not copied automatically, so set them yourself.\n\nThe copy method depends on the kind of data.\n\nShape data: preset and custom shapes are flipped symmetrically across the chosen mirror axis (X, Y, Z).\n\nOption data: values set with dropdowns or numbers, such as Offset count and IK control alignment, are copied from the left (L) as is, without flipping.',
    '미러 축':
        'Mirror axis',
    'Offset 개수':
        'Offset count',
    '{p0} 전체 켜기/끄기':
        '{p0} all on/off',
    '{p0} 전체 펼치기':
        'Expand all {p0}',
    '{p0} 전체 접기':
        'Collapse all {p0}',
    '로그 출력':
        'Log Output',
    '진단 로그 표시':
        'Show diagnostic logs',
    '가이드 로케이터':
        'Guide Locators',
    '가이드 로케이터 함께 지우기':
        'Delete guide locators together',
    '글로벌 스케일':
        'Global Scale',
    '글로벌 스케일 사용':
        'Use Global Scale',
    '끄면 GlobalScale_bone 널을 만들지 않아 루트 뼈가 최상위가 되고, Global_Scale 속성은 1로 잠깁니다. 스켈레톤 분석 전에 정해 주십시오 — 분석 뒤에 바꾸면 계층 검사부터 다시 진행해야 반영됩니다':
        'When off, no GlobalScale_bone null is created, so the root joint is at the top, and the Global_Scale attribute is locked at 1. Decide this before the skeleton analysis — if you change it afterwards, you must start again from the hierarchy check',
    '글로벌 스케일 설정을 바꿨습니다 — 이미 분석한 결과엔 반영되지 않습니다. ① 계층 검사부터 다시 해 주십시오':
        'The Global Scale setting was changed — it does not apply to results already analyzed. Please start again from ① Hierarchy Check',
    '축 판정 방식':
        'Axis Detection',
    '{p0} Primary 축 판정':
        '{p0} Primary axis detection',
    '브로드캐스트 (기본값)':
        'Broadcast (default)',
    '관절별 독립 감지':
        'Per-joint detection',
    '{p0} Secondary 축 판정':
        '{p0} Secondary axis detection',
    '방식1 — 월드업 기준 (기본값)':
        'Method 1 — world up (default)',
    '방식2 — side_vec 기준(primary×월드업)':
        'Method 2 — side_vec (primary × world up)',
    '수동 지정':
        'Manual',
    '개별 지정':
        'Per joint',
    'ball(존재 시)':
        'ball (if present)',
    '컨트롤 설정':
        'Control Settings',
    'IK Length Offset 활성화':
        'Enable IK Length Offset',
    'Squash 활성화':
        'Enable Squash',
    'IK Volume Offset 활성화':
        'Enable IK Volume Offset',
    'LockKnee/Elbow PV Scale 활성화':
        'Enable LockKnee/Elbow PV Scale',
    'PoleVector Visibility 활성화':
        'Enable PoleVector Visibility',
    '컨트롤 채널 잠금':
        'Control Channel Locks',
    '컨트롤 채널 자동 잠금':
        'Auto-lock control channels',
    'LowerArm_FK({p0}) 회전 축 설정':
        'LowerArm_FK ({p0}) rotation axes',
    '자동: 팔꿈치가 굽는 축만 엽니다(preferredAngle → 굽힘 평면 순서로 판정, Mixamo·Tripo·Custom 공통)':
        'Auto: opens only the axis the elbow bends on (decided by preferredAngle → bend plane, shared by Mixamo·Tripo·Custom)',
    'Calf_FK({p0}) 회전 축 설정':
        'Calf_FK ({p0}) rotation axes',
    '자동: 무릎이 굽는 축만 엽니다(preferredAngle → 굽힘 평면 순서로 판정, Mixamo·Tripo·Custom 공통)':
        'Auto: opens only the axis the knee bends on (decided by preferredAngle → bend plane, shared by Mixamo·Tripo·Custom)',
    'Pelvis 스케일 잠금':
        'Lock Pelvis scale',
    'SpineFK 스케일 잠금':
        'Lock SpineFK scale',
    'Neck 스케일 잠금':
        'Lock Neck scale',
    'Head 스케일 잠금':
        'Lock Head scale',
    'Clavicle 스케일 잠금':
        'Lock Clavicle scale',
    'Finger 스케일 잠금':
        'Lock Finger scale',
    'ForeFoot 스케일 잠금':
        'Lock ForeFoot scale',
    '계층 네이밍 방식':
        'Hierarchy Naming',
    '리그 점검':
        'Rig Check',
    '🔍  리그 점검':
        '🔍  Rig Check',
    '바인드 구동·바인드 자세·손가락·팔다리·컨트롤 기본값·스킨 영향·사이클, 글로벌 스케일·IKFK 전환, 그리고 뼈 기준으로 찾은 컨트롤을 부위별로 움직여 보여줍니다. 끝나면 모든 값을 원래대로 되돌리며, 결과는 로그에 표시됩니다(Esc로 취소)':
        'Checks bind drive, bind pose, fingers, limbs, control defaults, skin influences and cycles, Global Scale and IKFK switching, then moves the controls found from the joints part by part to show them. Everything is restored at the end and the results go to the log (Esc to cancel)',
    '(미지정)':
        '(not set)',
    '감지 없음':
        'none detected',
    '리그 점검 시작 — 정적 점검 → 글로벌 스케일·IKFK → 동작 범위 시연 약 {p0:.0f}초. Esc로 취소하면 모든 값을 되돌립니다':
        'Rig check started — static checks → Global Scale·IKFK → range-of-motion demo about {p0:.0f}s. Press Esc to cancel and restore everything',
    '리그 점검 끝 — 통과 {p0} / 주의 {p1} / 실패 {p2} / 건너뜀 {p3}':
        'Rig check finished — pass {p0} / warning {p1} / fail {p2} / skipped {p3}',
    '기본':
        'Basic',
    '의상':
        'Clothing',
    '헤어':
        'Hair',
    '장비':
        'Gear',
    '신체':
        'Body',
    '확실':
        'Certain',
    '추정':
        'Likely',
    '불확실':
        'Uncertain',
    'Maya 환경이 아님':
        'Not a Maya environment',
    "'{p0}' 노드가 없음":
        "Node '{p0}' does not exist",
    'thigh(다리) 조인트를 못 찾음':
        'thigh (leg) joint not found',
    'spine(척추) 조인트를 못 찾음':
        'spine joint not found',
    '좌우 thigh의 부모가 서로 다름(비대칭 스켈레톤)':
        'The left and right thighs have different parents (asymmetric skeleton)',
    'spine 체인의 시작점을 찾지 못함':
        'Could not find the start of the spine chain',
    '부모 조인트를 찾지 못함':
        'Parent joint not found',
    '글로벌 스케일 끔 — 플러그인이 만든 {p0}를 지우고 루트를 최상위로(자세 유지)':
        'Global Scale off — removed {p0} made by the plugin and moved the root to the top (pose kept)',
    'Mixamo 오리엔트 초기화: {p0}':
        'Mixamo orient reset: {p0}',
    'Mixamo Hips→Pelvis 리네이밍: "Pelvis"가 이미 존재해 건너뜀':
        'Mixamo Hips→Pelvis rename: "Pelvis" already exists, skipped',
    '리본 리그(Bend) 본 {p0}개 — 빌드 미지원':
        '{p0} ribbon rig (Bend) joints — not supported in the build',
    '보정용 본 {p0}개':
        '{p0} corrective joints',
    '{p0}개 조인트':
        '{p0} joints',
    '쇄골':
        'Clavicle',
    '팔 {p0}개':
        'arm {p0}',
    '다리 {p0}개':
        'leg {p0}',
    ' — ⚠ ball/toe 본 모두 없음(IK Foot Operation 불가)':
        ' — ⚠ no ball/toe joint (IK Foot Operation unavailable)',
    '손가락 루트 {p0}개':
        '{p0} finger roots',
    '발 {p0}개':
        'foot {p0}',
    '5개':
        '5',
    'thumb 2마디':
        'thumb 2 segments',
    'ball 2마디':
        'ball 2 segments',
    '{p0}: {p1}의 bindPreMatrix가 다른 노드에 연결돼 있어 건너뜀':
        '{p0}: bindPreMatrix of {p1} is connected to another node, skipped',
    '노드를 찾을 수 없습니다(UUID {p0})':
        'Node not found (UUID {p0})',
    'Custom 일반화':
        'Custom normalization',
    '{p0} 일반화':
        '{p0} normalization',
    '사전 점검에서 멈춤 — {p0}':
        'Stopped at the pre-check — {p0}',
    '{p0} 일반화는 아직 구현 전입니다 — 사전 점검에서 멈췄습니다(위 로그 참고). 씬은 바뀌지 않았습니다.':
        '{p0} normalization is not implemented yet — it stopped at the pre-check (see the log above). The scene was not changed.',
    '보호 대상 — 조인트 밑 트랜스폼 {p0}개(메쉬 포함 {p1}개): {p2}':
        'Protected — {p0} transforms under joints ({p1} with meshes): {p2}',
    '{p0} 일반화는 아직 구현 전입니다 — 사전 점검(바인드 포즈, 보호 대상)까지만 확인했고 씬은 바뀌지 않았습니다.':
        '{p0} normalization is not implemented yet — only the pre-check (bind pose, protected items) was run and the scene was not changed.',
    '멈춤 — {p0}':
        'Stopped — {p0}',
    '실패 — {p0}':
        'Failed — {p0}',
    '예상치 못한 오류 — {p0}':
        'Unexpected error — {p0}',
    '롤백 불가 구간에서 실패 — {p0}':
        'Failed in a step that cannot be rolled back — {p0}',
    '일부 메쉬가 이미 재바인딩된 상태일 수 있습니다. Ctrl+Z로 되돌리거나 저장해 둔 씬을 사용해 주십시오.':
        'Some meshes may already be rebound. Please undo with Ctrl+Z or use a saved scene.',
    '최상위 조인트를 찾을 수 없습니다: {p0}':
        'Top joint not found: {p0}',
    '이름이 모호합니다(같은 이름 {p0}개): {p1}':
        'The name is ambiguous ({p0} with the same name): {p1}',
    '최상위 노드가 조인트가 아닙니다: {p0}':
        'The top node is not a joint: {p0}',
    '스켈레톤 안에 같은 이름의 조인트가 있습니다: {p0}':
        'There are joints with the same name in the skeleton: {p0}',
    '씬에 같은 이름의 다른 노드가 있습니다: {p0}':
        'Another node with the same name exists in the scene: {p0}',
    '이전 실행의 {p0} 잔재가 씬에 남아 있습니다: {p1}':
        'Leftovers of {p0} from a previous run remain in the scene: {p1}',
    '0. 사전 점검 — 조인트 {p0}개, 스킨 {p1}개, 플랫폼 널: {p2}':
        '0. Pre-check — {p0} joints, {p1} skins, platform null: {p2}',
    '스킨이 연결돼 있지 않아 웨이트 이전은 건너뜁니다.':
        'No skin is connected, so the weight transfer is skipped.',
    '제약 {p0}개가 지금 뼈대에 연결돼 있습니다 — 새 뼈대로 옮겨지지 않으니 정규화 후 다시 걸어야 합니다: {p1}':
        '{p0} constraints are connected to the current skeleton — they are not moved to the new skeleton, so reapply them after normalization: {p1}',
    '조인트 밑의 그룹 안에 조인트가 있는 구조는 아직 지원하지 않습니다: {p0}':
        'Joints inside a group under a joint are not supported yet: {p0}',
    '바닥 맞추기: 조인트 밑에 다른 오브젝트가 있어 건너뜀(같이 옮길 수 없습니다)':
        'Floor alignment: skipped because other objects are under the joints (they cannot be moved together)',
    '바닥 맞추기: {p0}의 블렌드쉐입 타깃 중 메쉬가 아닌 것이 있어 건너뜀({p1})':
        'Floor alignment: skipped because some blend shape targets of {p0} are not meshes ({p1})',
    '바닥 맞추기: {p0}의 원본 셰이프(Orig)를 찾지 못해 건너뜀':
        'Floor alignment: skipped because the original shape (Orig) of {p0} was not found',
    '발에 붙은 정점':
        'vertices attached to the feet',
    '메쉬 전체(발 웨이트를 못 찾음)':
        'whole mesh (no foot weights found)',
    '바닥 맞추기: 높이를 재지 못해 건너뜀({p0})':
        'Floor alignment: skipped because the height could not be measured ({p0})',
    '바닥 맞추기 — 이미 바닥입니다(가장 낮은 점 y={p0:.4f})':
        'Floor alignment — already on the floor (lowest point y={p0:.4f})',
    '바닥 맞추기 — {p0} 중 가장 낮은 점 y={p1:.3f} → 0 (root를 뺀 뼈대와 바인드를 {p2:+.3f} 이동)':
        'Floor alignment — lowest Y coordinate among {p0}: {p1:.3f} → 0 (shifted the skeleton, excluding root, and bind data by {p2:+.3f})',
    '{p0}(이동 {p1:.3f}, 회전 {p2:.2f}도, 스킨 {p3}개)':
        '{p0} (translate {p1:.3f}, rotate {p2:.2f}°, {p3} skins)',
    '바인드 포즈가 아닌 뼈가 {p0}개 있습니다: {p1}{p2} — 포즈 상태로 정규화하면 그 포즈가 기본 자세로 굳습니다. 바인드 포즈로 되돌리거나, 상위 뼈를 지우거나 옮겨서 생긴 어긋남이면 지금 위치를 바인드로 인정할 수 있습니다.':
        '{p0} joints are not in the bind pose: {p1}{p2} — normalizing in a pose locks that pose as the default. Return to the bind pose, or if the offset came from deleting or moving a parent joint, you can accept the current position as the bind.',
    '바인드 포즈 확인 — 통과':
        'Bind pose check — passed',
    '1. 보호/개명 — 조인트 밑 트랜스폼 {p0}개 보호(메쉬 포함 {p1}개), 조인트 {p2}개 개명':
        '1. Protect/rename — protected {p0} transforms under joints ({p1} with meshes), renamed {p2} joints',
    '복제본의 비조인트 노드 삭제 실패: {p0} ({p1})':
        'Failed to delete a non-joint node in the duplicate: {p0} ({p1})',
    '복제본 월드 분리 실패 — 폴백 사용: {p0}':
        'Failed to unparent the duplicate to the world — using a fallback: {p0}',
    '복제 뼈대의 이름 복원이 원본과 다릅니다 (누락 {p0}, 초과 {p1})':
        'Restored names of the duplicate skeleton differ from the original ({p0} missing, {p1} extra)',
    '2. 복제 — 새 뼈대 {p0}개 조인트':
        '2. Duplicate — new skeleton with {p0} joints',
    '프리즈 실패: {p0} ({p1})':
        'Freeze failed: {p0} ({p1})',
    '오리엔트 규칙 실패: {p0} {p1} ({p2})':
        'Orient rule failed: {p0} {p1} ({p2})',
    '3. 오리엔트 — 규칙 {p0}개 적용, {p1}개는 대상 없음':
        '3. Orient — {p0} rules applied, {p1} without a target',
    '3. 오리엔트(계산 방식) — 규칙 {p0}개 적용, 원래 방향 유지 {p1}개(애드본 등), 원본 위치와의 오차 최대 {p2:.5f}':
        '3. Orient (computed) — {p0} rules applied, {p1} kept their original direction (addbones etc.), max offset from the original position {p2:.5f}',
    '원본 위치와 {p0:.4f}만큼 어긋난 조인트가 있습니다.':
        'Some joints are off from the original position by {p0:.4f}.',
    '알 수 없는 오리엔트 규칙: {p0}':
        'Unknown orient rule: {p0}',
    '스킨 {p0}의 영향 조인트가 새 뼈대에 없습니다.':
        'The influence joints of skin {p0} are not in the new skeleton.',
    '정의 안 된 값({p0})':
        'undefined value ({p0})',
    '스킨 {p0}: 스키닝 방식={p1}, 최대 영향={p2}':
        'Skin {p0}: skinning method={p1}, max influences={p2}',
    'Classic Linear(정의 안 된 값이라 기본값)':
        'Classic Linear (default, as the value was undefined)',
    '{p0} — 스킨 노드를 그대로 써서 설정·웨이트도 그대로':
        '{p0} — the skin node is reused, so its settings and weights stay the same',
    '스킨 {p0}: 연결 교체를 쓸 수 없어 웨이트 정확 이전으로 대신합니다({p1}). 블렌드쉐입 등 다른 디포머가 유지되지 않을 수 있습니다.':
        'Skin {p0}: connection swap is not possible, so an exact weight transfer is used instead ({p1}). Other deformers such as blend shapes may not be kept.',
    '{p0} — 새 스킨도 같은 설정({p1}, {p2})으로 바인딩':
        '{p0} — the new skin is bound with the same settings ({p1}, {p2})',
    '스킨 {p0}의 웨이트를 읽지 못했습니다: {p1}':
        'Could not read the weights of skin {p0}: {p1}',
    '{p0} — 새 스킨은 Classic Linear/최대 영향 5로 바인딩':
        '{p0} — the new skin is bound with Classic Linear / max influences 5',
    '스킨 — ':
        'Skin — ',
    '새 뼈대에 {p0}가 없음':
        '{p0} is not in the new skeleton',
    'bindPreMatrix[{p0}]가 다른 노드에 연결돼 있음':
        'bindPreMatrix[{p0}] is connected to another node',
    '옛 뼈대에 연결된 영향이 없음':
        'no influence is connected to the old skeleton',
    '{p0}의 블렌드쉐입 타깃을 읽지 못했습니다: {p1}':
        'Could not read the blend shape targets of {p0}: {p1}',
    '바닥 맞추기 — 블렌드쉐입 타깃 {p0}개 이동 중':
        'Floor alignment — moving {p0} blend shape targets',
    '블렌드쉐입 타깃 {p0}개도 같이 이동 — 표정 변화량 어긋남 최대 {p1:.5f}':
        'Moved {p0} blend shape targets as well — maximum blend shape delta deviation: {p1:.5f}',
    '블렌드쉐입 표정 변화량이 {p0:.4f}만큼 어긋났습니다.':
        'The blend shape expression deltas are off by {p0:.4f}.',
    '새 bindPose를 만들지 못했습니다(Go to Bind Pose만 영향): {p0}':
        'Could not create a new bindPose (affects Go to Bind Pose only): {p0}',
    '블렌드쉐입 타깃을 옮기지 못했습니다 — 표정이 어긋날 수 있습니다: {p0}':
        'Could not move the blend shape targets — expressions may be off: {p0}',
    '바닥 맞추기 {p0:+.3f} 이후 어긋남':
        'offset after floor alignment {p0:+.3f}',
    '정점 위치 변화':
        'vertex position change',
    '스킨 연결 교체 — {p0}: 영향 {p1}개를 새 뼈대로, 블렌드쉐입 {p2}개 그대로 유지, {p3} 최대 {p4:.5f}':
        'Skin connection swap — {p0}: {p1} influences to the new skeleton, {p2} blend shapes kept, {p3} max {p4:.5f}',
    '연결 교체 후 메쉬가 예상과 {p0:.4f}만큼 어긋났습니다.':
        'After the connection swap the mesh is off from the expected result by {p0:.4f}.',
    '{p0} 정점 수가 원본과 달라 웨이트를 옮길 수 없습니다({p1} → {p2}).':
        'The vertex count of {p0} differs from the original, so the weights cannot be moved ({p1} → {p2}).',
    '웨이트 정확 이전 — {p0}: 정점 {p1}개, 영향 {p2}개, 원본과 최대 차이 {p3:.6f}':
        'Exact weight transfer — {p0}: {p1} vertices, {p2} influences, max difference from the original {p3:.6f}',
    '새 뼈대에 짝이 없는 원본 영향이 있습니다(웨이트가 빠짐): {p0}':
        'Some original influences have no match in the new skeleton (their weights are lost): {p0}',
    '플랫폼 널 밑의 {p0}를 삭제하지 않고 월드로 옮깁니다.':
        '{p0} under the platform null is moved to the world instead of being deleted.',
    '5. 정리 — 플랫폼 널/구 뼈대 삭제, dagPose 잔재 {p0}개 삭제':
        '5. Cleanup — platform null / old skeleton deleted, {p0} dagPose leftovers deleted',
    '6. root 이동값 유지(이 프로파일은 원점 이동을 안 함)':
        '6. Root translation kept (this profile does not move to the origin)',
    '6. root 이동값 ({p0:.3f}, {p1:.3f}, {p2:.3f}) → 0,0,0 (스킨 메쉬는 따라 이동, 스킨 없는 오브젝트는 제자리)':
        '6. Root translation ({p0:.3f}, {p1:.3f}, {p2:.3f}) → 0,0,0 (skinned meshes follow, objects without skin stay in place)',
    '6. root 이동값이 이미 0,0,0':
        '6. Root translation is already 0,0,0',
    '   preferredAngleY {p0}개 설정':
        '   Set preferredAngleY on {p0} joints',
    '이름 정리 건너뜀: {p0} → {p1} (대상 이름이 이미 존재)':
        'Name cleanup skipped: {p0} → {p1} (the target name already exists)',
    '7. 이름 정리 — {p0}개':
        '7. Name cleanup — {p0}',
    'root scale이 1,1,1이 아닙니다: ({p0:.4f}, {p1:.4f}, {p2:.4f})':
        'Root scale is not 1,1,1: ({p0:.4f}, {p1:.4f}, {p2:.4f})',
    '{p0} 잔재가 남아 있습니다: {p1}':
        'Leftovers of {p0} remain: {p1}',
    '스킨 {p0}에 구 뼈대 영향이 남아 있습니다: {p1}':
        'Skin {p0} still has influences from the old skeleton: {p1}',
    "8. 완료 — 마커 {p0}='{p1}', {p2}, 경고 {p3}건":
        "8. Done — marker {p0}='{p1}', {p2}, {p3} warnings",
    '롤백을 시작합니다.':
        'Starting the rollback.',
    '임시 메쉬 삭제 실패: {p0}':
        'Failed to delete a temporary mesh: {p0}',
    '복제 뼈대 삭제 실패: {p0}':
        'Failed to delete the duplicate skeleton: {p0}',
    '이름 복구 실패: {p0} ({p1})':
        'Failed to restore a name: {p0} ({p1})',
    '빈 트랜스폼 복구 실패: {p0} ({p1})':
        'Failed to restore an empty transform: {p0} ({p1})',
    '롤백 완료 — 씬을 실행 전 상태로 되돌렸습니다.':
        'Rollback complete — the scene was returned to its state before the run.',
    '등록되지 않은 프로파일: {p0}':
        'Unregistered profile: {p0}',
    '최상위 노드를 찾을 수 없거나 모호합니다: {p0}':
        'The top node cannot be found or is ambiguous: {p0}',
    '이 리그는 {p0} 조건과 맞지 않아 실행하지 않습니다. 소스 선택을 확인해 주십시오.':
        'This rig does not match the {p0} conditions, so it will not run. Please check the platform (source) selection.',
    'Mixamo 리네이밍: {p0}이 이미 존재해 {p1} 건너뜀':
        'Mixamo rename: {p0} already exists, {p1} skipped',
    '손가락({p0}) 손 기준 — index·middle·ring·pinky를 Tripo·Custom과 같은 규칙으로':
        'Fingers ({p0}) hand-aligned — index·middle·ring·pinky use the same rule as Tripo·Custom',
    '엄지({p0}) 손 기준 — 손이 T-pose에서 {p1:.1f}도 기울어 엄지 축도 같이':
        'Thumb ({p0}) hand-aligned — the hand is tilted {p1:.1f}° in the T-pose, so the thumb axis follows',
    '{p0}을 찾지 못함':
        '{p0} not found',
    '연결된 스킨 데이터 없음':
        'No connected skin data',
    '{p0} 가중치 백업 실패: {p1}':
        'Failed to back up the weights of {p0}: {p1}',
    '{p0} 오리엔트 초기화 실패: {p1}':
        'Orient reset of {p0} failed: {p1}',
    '{p0} 재오리엔트 실패: {p1}':
        'Re-orient of {p0} failed: {p1}',
    '손가락 손 기준 처리 실패(예전 그대로 둠): {p0}':
        'Hand-aligned finger processing failed (left as before): {p0}',
    '{p0} 웨이트 복원 실패 — 자동 바인딩 상태로 남았습니다. 스킨 페인트로 손봐 주십시오.':
        'Restoring the weights of {p0} failed — left in the automatic binding state. Please fix it with skin painting.',
    'mixamoRig 마커 어트리뷰트 설정 실패: {p0}':
        'Failed to set the mixamoRig marker attribute: {p0}',
    '{p0} 설정 실패: {p1}':
        'Failed to set {p0}: {p1}',
    'Mixamo 일반화':
        'Mixamo normalization',
    'Mixamo 일반화에는 분석기 인스턴스가 필요합니다.':
        'Mixamo normalization needs an analyzer instance.',
    '1. 키 데이터 정리 — {p0}개 조인트':
        '1. Key data cleanup — {p0} joints',
    '2. 리네임 — {p0}개 조인트':
        '2. Rename — {p0} joints',
    '3. 오리엔트 초기화 실패: {p0}':
        '3. Orient reset failed: {p0}',
    '오리엔트 초기화 실패: {p0}':
        'Orient reset failed: {p0}',
    '3. 오리엔트 초기화 — 메시 {p0}개 재바인딩':
        '3. Orient reset — {p0} meshes rebound',
    '4. preferredAngle — {p0}개 뼈':
        '4. preferredAngle — {p0} joints',
    "5. 완료 — 마커 {p0}='mixamo'":
        "5. Done — marker {p0}='mixamo'",
    '스킨 연결 교체 준비 — 메쉬 {n}개':
        'Preparing skin connection swap — {n} meshes',
    '연결 교체 준비 {n}개':
        '{n} swaps prepared',
    '웨이트 원본 표 읽기 — 메쉬 {n}개':
        'Reading the original weight tables — {n} meshes',
    '원본 표 읽기 {n}개':
        '{n} tables read',
    '웨이트 임시 복사 — 메쉬 {n}개':
        'Temporary weight copy — {n} meshes',
    '임시 복사 {n}개':
        '{n} temporary copies',
    '스킨 연결 교체 — 메쉬 {n}개':
        'Skin connection swap — {n} meshes',
    '연결 교체 {n}개':
        '{n} swaps',
    '재바인딩 — 메쉬 {n}개':
        'Rebinding — {n} meshes',
    '재바인딩 {n}개':
        '{n} rebinds',
    '메쉬 {n}개 스킨 연결 교체':
        'skin connections swapped on {n} meshes',
    '메쉬 {n}개 재바인딩':
        '{n} meshes rebound',
    '없음':
        'none',
    ' 외':
        ' and more',
    '언리얼 IK 리타겟팅 전용':
        'Unreal IK retargeting only',
    ' · ⚠ 마디 4개 이상(Cup 뼈라면 이름에 metacarpal·cup)':
        ' · ⚠ 4+ segments (if these are cup joints, include metacarpal·cup in their names)',
    '{p0} — 부모만 따라감(직접 구동 없음)':
        '{p0} — follows its parent only (not driven directly)',
    '바인드 구동':
        'Bind drive',
    '스킨이 없습니다':
        'No skin',
    '웨이트 있는 뼈 {p0}개 중 직접 구동 {p1}개':
        '{p1} of {p0} weighted joints are driven directly',
    ', 부모만 따라감 {p0}개':
        ', {p0} follow their parent only',
    '{p0} — 위치 {p1:.4f} / 회전 {p2:.3f}도 / 스케일 {p3:.4f}':
        '{p0} — position {p1:.4f} / rotation {p2:.3f}° / scale {p3:.4f}',
    ' (컨트롤에 남은 값이 있어 참고용)':
        ' (for reference, as some controls still have values)',
    '바인드 자세':
        'Bind pose',
    '최대 위치 {p0:.4f} / 회전 {p1:.3f}도 / 스케일 {p2:.4f}{p3}':
        'max position {p0:.4f} / rotation {p1:.3f}° / scale {p2:.4f}{p3}',
    '손가락':
        'Fingers',
    '손가락 뼈가 없습니다':
        'No finger joints',
    '{p0} — {p1} 위치 오차 {p2:.4f}':
        '{p0} — {p1} position error {p2:.4f}',
    '{p0} — 조준 방향 오차 {p1:.3f}도':
        '{p0} — aim direction error {p1:.3f}°',
    '{p0} — 스케일 오차 {p1:.4f}':
        '{p0} — scale error {p1:.4f}',
    '{p0}개 손가락 — 위치 {p1:.4f} / 조준 {p2:.3f}도 / 스케일 {p3:.4f}':
        '{p0} fingers — position {p1:.4f} / aim {p2:.3f}° / scale {p3:.4f}',
    '팔·다리·Prt':
        'Arms·Legs·Prt',
    'Prt_loc이 없습니다':
        'No Prt_loc',
    '{p0} — Prt_loc과 위치 오차 {p1:.4f}':
        '{p0} — position error from Prt_loc {p1:.4f}',
    '{p0} — 다음 마디 조준 오차 {p1:.3f}도':
        '{p0} — aim error to the next segment {p1:.3f}°',
    'Prt 뼈 {p0}개 — 위치 {p1:.4f} / 조준 {p2:.3f}도':
        '{p0} Prt joints — position {p1:.4f} / aim {p2:.3f}°',
    '컨트롤 기본값':
        'Control defaults',
    '남은 값 없음':
        'No leftover values',
    '기본값이 아닌 채널 {p0}개':
        '{p0} channels are not at their default',
    '스킨 영향':
        'Skin influences',
    '스킨 {p0}개 — 바인드 뼈가 아닌 영향 {p1}개':
        '{p0} skins — {p1} influences that are not bind joints',
    '사이클':
        'Cycles',
    '검사할 수 없습니다({p0})':
        'Cannot check ({p0})',
    '사이클에 걸린 속성 {p0}개':
        '{p0} attributes in cycles',
    'Global_Scale 속성이 없습니다':
        'No Global_Scale attribute',
    '×{p0:g} {p1} — 위치 {p2:.4f} / 스케일 {p3:.4f}':
        '×{p0:g} {p1} — position {p2:.4f} / scale {p3:.4f}',
    '{p0} 1 → 2 → 0.1 → 1 — 최대 위치 {p1:.4f} / 스케일 {p2:.4f} (원복 완료)':
        '{p0} 1 → 2 → 0.1 → 1 — max position {p1:.4f} / scale {p2:.4f} (restored)',
    'IKFK 전환':
        'IKFK switch',
    'IKFK 속성이 없습니다':
        'No IKFK attributes',
    '{p0} — FK↔IK 위치 {p1:.4f} / 회전 {p2:.3f}도':
        '{p0} — FK↔IK position {p1:.4f} / rotation {p2:.3f}°',
    'IKFK {p0}개 — 최대 위치 {p1:.4f} / 회전 {p2:.3f}도 (원복 완료)':
        '{p0} IKFK — max position {p1:.4f} / rotation {p2:.3f}° (restored)',
    '{p0} IK·속성':
        '{p0} IK·attributes',
    '리그 점검 — {p0}':
        'Rig Check — {p0}',
    '정적 점검':
        'Static checks',
    '점검':
        'Check',
    '점검 중 오류: {p0}':
        'Error during the check: {p0}',
    '동작 점검':
        'Motion check',
    '동작 범위 — 시연':
        'Range of motion — demo',
    '시연 꺼짐(Plugin Setting에서 0초)':
        'Demo off (0 s in Plugin Setting)',
    '컨트롤 {p0}개를 부위별로 움직여 보여줬습니다({p1:.1f}초, 원복 완료)':
        'Showed {p0} controls moving part by part ({p1:.1f} s, restored)',
    '시연 중 오류: {p0}':
        'Error during the demo: {p0}',
    '동작 범위':
        'Range of motion',
    'Esc로 취소 — 모든 값을 되돌렸습니다':
        'Cancelled with Esc — all values were restored',
    '리그 점검 {p0}. {p1}: {p2} — {p3}':
        'Rig Check {p0}. {p1}: {p2} — {p3}',
    '    … 외 {p0}개':
        '    … and {p0} more',
    '########## 리그 점검 ##########':
        '########## Rig Check ##########',
    '요약: 통과 {p0} / 주의 {p1} / 실패 {p2} / 건너뜀 {p3}':
        'Summary: pass {p0} / warning {p1} / fail {p2} / skipped {p3}',
    '########## 끝 ##########':
        '########## End ##########',
    '루트':
        'Root',
    '몸통':
        'Torso',
    '팔':
        'Arms',
    '손':
        'Hands',
    '다리':
        'Legs',
    '애드본':
        'Addbones',
    '통과':
        'Pass',
    '주의':
        'Warning',
    '실패':
        'Fail',
    '건너뜀':
        'Skipped',
    '{p0} 개별 지정: primary={p1}, secondary={p2}':
        '{p0} per joint: primary={p1}, secondary={p2}',
    '{p0} 전체 수동 지정: primary={p1}, secondary={p2}':
        '{p0} manual for all: primary={p1}, secondary={p2}',
    '{p0} 관절별 독립 감지({p1}): primary={p2}, secondary={p3}':
        '{p0} per-joint detection ({p1}): primary={p2}, secondary={p3}',
    '{p0} 관절별 독립 감지 실패({p1}) — 브로드캐스트로 폴백':
        '{p0} per-joint detection failed ({p1}) — falling back to broadcast',
    '{p0} 관절별 독립 감지가 켜져 있지만 anchor_joint가 없어 브로드캐스트로 폴백':
        '{p0} per-joint detection is on but there is no anchor_joint, so falling back to broadcast',
    '{p0} 브로드캐스트(spine_01 기준): primary={p1}, secondary={p2}':
        '{p0} broadcast (based on spine_01): primary={p1}, secondary={p2}',
    '뼈방향 오프셋 {p0}: 노드 없음 (ctrl={p1}, offset_local={p2}) — 건너뜀':
        'Bone-direction offset {p0}: node missing (ctrl={p1}, offset_local={p2}) — skipped',
    '뼈방향 오프셋 {p0}: 축 키 {p1}가 테이블에 없음 — 건너뜀':
        'Bone-direction offset {p0}: axis key {p1} is not in the table — skipped',
    '뼈방향 오프셋 {p0}: 축 키 {p1}, {p2} rx={p3:.3f} ry={p4:.3f} rz={p5:.3f}, 조건 {p6}개 검사 시작':
        'Bone-direction offset {p0}: axis key {p1}, {p2} rx={p3:.3f} ry={p4:.3f} rz={p5:.3f}, checking {p6} conditions',
    '뼈방향 오프셋 {p0}: 조건 {p1} 판정 실패: {p2}':
        'Bone-direction offset {p0}: condition {p1} evaluation failed: {p2}',
    '뼈방향 오프셋 {p0}: 조건 {p1} -> {p2}':
        'Bone-direction offset {p0}: condition {p1} -> {p2}',
    '뼈방향 오프셋 {p0}: 공식 {p1} 계산 실패: {p2}':
        'Bone-direction offset {p0}: formula {p1} calculation failed: {p2}',
    '뼈 방향 배치 사용자 지정 회전 오프셋: {p0}.rotateX = {p1}':
        'Bone-direction custom rotation offset: {p0}.rotateX = {p1}',
    '뼈방향 오프셋 {p0}: 조건 {p1}개 전부 안 맞음 — 적용 없이 건너뜀':
        'Bone-direction offset {p0}: none of the {p1} conditions matched — skipped without applying',
    '캐릭터 길이 계산 실패(Root/Head 없음) — 폴백값 {p0} 사용':
        'Character length calculation failed (no Root/Head) — using fallback {p0}',
    'Root~Head 길이(L) = {p0:.4f}':
        'Root~Head length (L) = {p0:.4f}',
    'Spine spine_01 을 찾지 못해 폴백 벡터 {p0} 사용':
        'Spine spine_01 not found, using fallback vector {p0}',
    'Spine spine_01 축 수동 지정(방식3): {p0}':
        'Spine spine_01 axis set manually (method 3): {p0}',
    'Spine 축 판정 방식3(수동 지정)이 선택됐지만 오버라이드 값이 없어 방식1로 폴백':
        'Spine axis detection method 3 (manual) was chosen but there is no override value, so falling back to method 1',
    'Spine spine_01 자식 본 없음 → 폴백':
        'Spine spine_01 has no child joint → fallback',
    'Spine spine_01 축 {p0} 감지 → 정규화 규칙 고정 {p1}':
        'Spine spine_01 axes {p0} detected → normalized rule fixed {p1}',
    'Spine spine_01 축 조합 {p0} 미정의 → 폴백':
        'Spine spine_01 axis combination {p0} undefined → fallback',
    'Mixamo 분기 전용 spine 회전 테이블 적용':
        'Mixamo-only spine rotation table applied',
    'Spine spine_01 {p0} (방식{p1}) → 분기 오프셋 로딩: vector={p2}, rot1={p3}, rot2={p4}':
        'Spine spine_01 {p0} (method {p1}) → branch offset loaded: vector={p2}, rot1={p3}, rot2={p4}',
    'Spine spine_01 축 감지 실패: {p0}':
        'Spine spine_01 axis detection failed: {p0}',
    'Leg {p0} 관절별 독립 축 감지: primary={p1}, secondary={p2}':
        'Leg {p0} per-joint axis detection: primary={p1}, secondary={p2}',
    'Leg thigh 축 감지: {p0}를 찾지 못해 건너뜀':
        'Leg thigh axis detection: {p0} not found, skipped',
    'Leg {p0} 축 수동 지정(방식3): primary={p1}, secondary={p2}':
        'Leg {p0} axes set manually (method 3): primary={p1}, secondary={p2}',
    'Leg 축 판정 방식3(수동 지정)이 선택됐지만 오버라이드 값이 없어 방식1로 폴백':
        'Leg axis detection method 3 (manual) was chosen but there is no override value, so falling back to method 1',
    'Leg thigh 축 감지: {p0}의 자식 본 없음 → 건너뜀':
        'Leg thigh axis detection: {p0} has no child joint → skipped',
    'Leg {p0} 축 감지(방식{p1}): primary={p2}, secondary={p3}':
        'Leg {p0} axis detection (method {p1}): primary={p2}, secondary={p3}',
    'Leg thigh 축 감지 실패({p0}): {p1}':
        'Leg thigh axis detection failed ({p0}): {p1}',
    '관절별 축 감지: {p0}의 자식/부모 모두 없음 → 실패':
        'Per-joint axis detection: {p0} has neither child nor parent → failed',
    '관절별 축 감지 실패({p0}): {p1}':
        'Per-joint axis detection failed ({p0}): {p1}',
    'Arm {p0} 관절별 독립 축 감지: primary={p1}, secondary={p2}':
        'Arm {p0} per-joint axis detection: primary={p1}, secondary={p2}',
    'Arm upperArm 축 감지: {p0}를 찾지 못해 건너뜀':
        'Arm upperArm axis detection: {p0} not found, skipped',
    'Arm {p0} 축 수동 지정(방식3): primary={p1}, secondary={p2}':
        'Arm {p0} axes set manually (method 3): primary={p1}, secondary={p2}',
    'Arm 축 판정 방식3(수동 지정)이 선택됐지만 오버라이드 값이 없어 방식1로 폴백':
        'Arm axis detection method 3 (manual) was chosen but there is no override value, so falling back to method 1',
    'Arm upperArm 축 감지: {p0}의 자식 본 없음 → 건너뜀':
        'Arm upperArm axis detection: {p0} has no child joint → skipped',
    'Arm {p0} 축 감지(방식{p1}): primary={p2}, secondary={p3}':
        'Arm {p0} axis detection (method {p1}): primary={p2}, secondary={p3}',
    'Arm upperArm 축 감지 실패({p0}): {p1}':
        'Arm upperArm axis detection failed ({p0}): {p1}',
    '빌드: Addbone Set 배치 — {p0}개를 가장자리 간격 {p1:.3f}로 좌우 번갈아':
        'Build: Addbone Set placement — {p0} placed left and right alternately with an edge gap of {p1:.3f}',
    '  가중치 배분 {p0}: ':
        '  Weight distribution {p0}: ',
    'Addbone FK 속성: {p0} ← {p1}_FK_Rx·Ry·Rz (체인 {p2}개, 뼈 {p3}개)':
        'Addbone FK attributes: {p0} ← {p1}_FK_Rx·Ry·Rz ({p2} chains, {p3} joints)',
    '빌드: Addbone FK 일괄 회전 — 속성 묶음 {p0}개, FK_SDK_01 {p1}개':
        'Build: Addbone FK batch rotation — {p0} attribute sets, {p1} FK_SDK_01',
    'Addbone 그룹 묶기: {p0} (첫 단어가 같은 그룹을 하나로)':
        'Addbone group merge: {p0} (groups with the same first word become one)',
    '빌드: Addbone 그룹 {p0} — 체인이 없어 Set_CTRL 생략':
        'Build: Addbone group {p0} — no chain, so Set_CTRL is skipped',
    '빌드: Addbone 그룹 {p0} — Set_CTRL 생성 꺼짐(FK만, IK 미지원)':
        'Build: Addbone group {p0} — Set_CTRL creation off (FK only, no IK)',
    'Addbone 그룹 Set_CTRL: {p0}이 이미 있어 건너뜀':
        'Addbone group Set_CTRL: {p0} already exists, skipped',
    '빌드: Addbone 그룹 Set_CTRL — {p0} ({p1}개 멤버: {p2})':
        'Build: Addbone group Set_CTRL — {p0} ({p1} members: {p2})',
    'Addbone 그룹 Set_CTRL({p0}) 빌드 실패: {p1}':
        'Addbone group Set_CTRL ({p0}) build failed: {p1}',
    '빌드: Addbone_Set_CTRL — 단독 멤버 {p0}개 ({p1})':
        'Build: Addbone_Set_CTRL — {p0} standalone members ({p1})',
    'Addbone_Set_CTRL(단독) 빌드 실패: {p0}':
        'Addbone_Set_CTRL (standalone) build failed: {p0}',
    '빌드: Master_Set_CTRL':
        'Build: Master_Set_CTRL',
    'Master_Set_CTRL 빌드 실패: {p0}':
        'Master_Set_CTRL build failed: {p0}',
    'Addbone Set 가장자리 배치 실패(중심 간격 그대로): {p0}':
        'Addbone Set edge placement failed (center spacing kept): {p0}',
    'Master_Set_CTRL attr 설계 실패: {p0}':
        'Master_Set_CTRL attribute setup failed: {p0}',
    '빌드: Set_parent_CTRL ({p0}개 Set_CTRL 연결)':
        'Build: Set_parent_CTRL ({p0} Set_CTRLs connected)',
    'Set_parent_CTRL 빌드 실패: {p0}':
        'Set_parent_CTRL build failed: {p0}',
    '건너뜀: {p0}_{p1} — 트위스트 뼈에 스킨 웨이트가 없어 트위스트 없는 구조로 빌드':
        'Skipped: {p0}_{p1} — the twist joints have no skin weights, so it is built without twist',
    '건너뜀: {p0} (미지원 타입)':
        'Skipped: {p0} (unsupported type)',
    '빌드: {p0}_CTRL (root-pelvis 계층에 빌려온 COG)':
        'Build: {p0}_CTRL (COG borrowed into the root-pelvis hierarchy)',
    '빌드: {p0}_sub_CTRL (root-pelvis 계층에 빌려온 COG Sub)':
        'Build: {p0}_sub_CTRL (COG Sub borrowed into the root-pelvis hierarchy)',
    '경고: {p0} shape_sel.get_shape() = None → circle 폴백 (sel type={p1})':
        'Warning: {p0} shape_sel.get_shape() = None → circle fallback (sel type={p1})',
    "Pelvis 분기 진단: shape='{p0}' ({p1}), 정렬={p2}":
        "Pelvis branch diagnosis: shape='{p0}' ({p1}), alignment={p2}",
    'Root Global_Scale: 글로벌 스케일 끔 — 루트 쪽 연결 건너뜀':
        'Root Global_Scale: Global Scale off — root-side connection skipped',
    'Root Global_Scale: root의 부모 null을 찾지 못해 건너뜀':
        "Root Global_Scale: the root's parent null was not found, skipped",
    'Pelvis scale 축 매핑: {p0} 미정의 건너뜀':
        'Pelvis scale axis mapping: {p0} undefined, skipped',
    '빌드: {p0}_sub_CTRL (Sub Ctrl)':
        'Build: {p0}_sub_CTRL (Sub Ctrl)',
    '빌드: {p0}_CTRL':
        'Build: {p0}_CTRL',
    'Spine Set: spine 체인 {p0}개 (최소 {p1}개 필요)이라 IK 및 Spine Set 건너뜀 - FK만 빌드합니다.':
        'Spine Set: {p0} spine joints (at least {p1} needed), so IK and Spine Set are skipped — built as FK only.',
    '빌드: spine_Set_local 에서 guide locator 위치 읽기 ({p0})에서 위치 읽기 성공: {p1}':
        'Build: position read from the guide locator for spine_Set_local ({p0}): {p1}',
    '빌드: spine_Set_local 에서 mid 위치 연산 ({p0}) 위치 읽기 성공: {p1}':
        'Build: mid position computed for spine_Set_local ({p0}): {p1}',
    '빌드: spine_Set_CTRL':
        'Build: spine_Set_CTRL',
    'Spine IKFK 네트워크: spine_Set_CTRL 없음(FK-only) — IKFK/visibility 배선은 건너뛰고 scale 연결만 진행':
        'Spine IKFK network: no spine_Set_CTRL (FK-only) — IKFK/visibility wiring skipped, only scale connected',
    'Spine IKFK 네트워크: {p0}을 찾지 못해 {p1} 연결 건너뜀':
        'Spine IKFK network: {p0} not found, {p1} connection skipped',
    'Spine FK-Only: {p0} → {p1} parentConstraint 연결':
        'Spine FK-Only: {p0} → {p1} parentConstraint connected',
    'Spine IKFK 네트워크: constraint를 찾지 못해 건너뜀':
        'Spine IKFK network: constraint not found, skipped',
    '빌드: Spine IKFK 네트워크 ({p0}개 조인트 기준)':
        'Build: Spine IKFK network (based on {p0} joints)',
    'spine_Set_local IKFK: spine_Set_CTRL 부재로 건너뜀':
        'spine_Set_local IKFK: no spine_Set_CTRL, skipped',
    'spine_Set_Ctrl_GRP Global_Scale: {p0}_CTRL 찾지 못해 건너뜀':
        'spine_Set_Ctrl_GRP Global_Scale: {p0}_CTRL not found, skipped',
    'Spine FK scale 축 매핑: spine_01 축 키 없음 건너뜀':
        'Spine FK scale axis mapping: no spine_01 axis key, skipped',
    'Spine FK scale 축 매핑: {p0} 미정의 건너뜀':
        'Spine FK scale axis mapping: {p0} undefined, skipped',
    'Spine FK scale: {p0} 또는 {p1}을 찾지 못해 건너뜀 없음 건너뜀':
        'Spine FK scale: {p0} or {p1} not found, skipped',
    '빌드: spine_Set_CTRL IK Stretch & Squash attribute 추가 완료':
        'Build: spine_Set_CTRL IK Stretch & Squash attributes added',
    'IK Stretch & Squash 설정: 필요 노드 부재 - 건너뜀 ':
        'IK Stretch & Squash setup: required nodes missing — skipped ',
    '빌드: IK Stretch & Squash 설정 완료: drive 연결 완료':
        'Build: IK Stretch & Squash setup done: drive connected',
    'Spine_CopyBone_GRP Global_Scale: {p0}_CTRL 찾지 못해 건너뜀':
        'Spine_CopyBone_GRP Global_Scale: {p0}_CTRL not found, skipped',
    'Spine copy bone: root 복제본 생성 실패':
        'Spine copy bone: failed to duplicate the root',
    'Spine copy bone: 주어진 root이 존재하지 않음':
        'Spine copy bone: the given root does not exist',
    "Spine copy bone: spine 체인 시작 본을 찾지 못해 건너뜀 (대상 이름: '{p0}')":
        "Spine copy bone: the start joint of the spine chain was not found, skipped (target name: '{p0}')",
    'Spine FK-Only copy spine: {p0} 또는 {p1}을 찾지 못해 건너뜀':
        'Spine FK-Only copy spine: {p0} or {p1} not found, skipped',
    '빌드: Spine copy bone FK 체인 ({p0}개 조인트)':
        'Build: Spine copy bone FK chain ({p0} joints)',
    'Spine copy bone: FK 복제본 생성 실패':
        'Spine copy bone: failed to create the FK duplicate',
    'Spine copy bone: IK 복제본 생성 실패':
        'Spine copy bone: failed to create the IK duplicate',
    '빌드: Spine copy bone IK 체인 ({p0}개 조인트)':
        'Build: Spine copy bone IK chain ({p0} joints)',
    'Spine copy bone: IK 복제본에 부모 본 붙이기 실패':
        'Spine copy bone: failed to attach the parent joint to the IK duplicate',
    'Spine copy bone: FK 복제본 배치 실패':
        'Spine copy bone: failed to place the FK duplicate',
    '빌드: Spine copy bone ({p0}개 조인트 기준, IK/FK 각 {p1}개)':
        'Build: Spine copy bone (based on {p0} joints, {p1} each for IK/FK)',
    'Spine copy bone: {p0} 또는 {p1}을 찾지 못해 건너뜀':
        'Spine copy bone: {p0} or {p1} not found, skipped',
    'Spine IK Spline 셈업: spine_CopyBone_IK 체인이 없음':
        'Spine IK Spline setup: no spine_CopyBone_IK chain',
    'Spine IK Spline 셋업: spine 체인 {p0}개 (최소 {p1}개 필요)이라 건너뜀':
        'Spine IK Spline setup: {p0} spine joints (at least {p1} needed), skipped',
    'Spine IK Spline 셈업: 커브 생성 실패':
        'Spine IK Spline setup: curve creation failed',
    'Spine IK Spline 셈업: ikHandle 생성 실패':
        'Spine IK Spline setup: ikHandle creation failed',
    'Spine IK Spline 셋업: {p0}을 찾지 못해 바인드 조인트 연결 건너뜀':
        'Spine IK Spline setup: {p0} not found, bind joint connection skipped',
    'Spine IK SetUp: skinCluster에 연결된 bindPose를 찾지 못해 이름 변경을 건너뜀':
        'Spine IK SetUp: no bindPose connected to the skinCluster was found, rename skipped',
    'Spine IK bind_grp Global_Scale: {p0}_CTRL 찾지 못해 건너뜀':
        'Spine IK bind_grp Global_Scale: {p0}_CTRL not found, skipped',
    'Spine_GlobalScale_1 input2X: {p0}_CTRL 찾지 못해 건너뜀':
        'Spine_GlobalScale_1 input2X: {p0}_CTRL not found, skipped',
    '빌드: Spine IK Spline 셈업 ({p0}개 조인트 기준)':
        'Build: Spine IK Spline setup (based on {p0} joints)',
    'CopyBone preferredAngle 복원: {p0} 원본({p1}개)과 복제본({p2}개) 개수가 달라 건너뜀':
        'CopyBone preferredAngle restore: {p0} original ({p1}) and duplicate ({p2}) counts differ, skipped',
    '카피본 실패: 원본 조인트 없음 [{p0}]':
        'Copy bone failed: original joint missing [{p0}]',
    '카피본 실패: duplicate 반환 None [{p0} → {p1}]':
        'Copy bone failed: duplicate returned None [{p0} → {p1}]',
    '빌드: {p0} copy bone ({p1}, {p2}개 조인트, IK={p3}, FK={p4})':
        'Build: {p0} copy bone ({p1}, {p2} joints, IK={p3}, FK={p4})',
    "Spine FK({p0}) 분기 진단: shape='{p1}' ({p2}), 정렬={p3}":
        "Spine FK({p0}) branch diagnosis: shape='{p1}' ({p2}), alignment={p3}",
    '빌드: spine FK ({p0}개 조인트)':
        'Build: spine FK ({p0} joints)',
    'Spine IK: spine 체인 {p0}개 (최소 {p1}개 필요)이라 IK 컨트롤 빌드 건너뜀 - FK만 빌드합니다.':
        'Spine IK: {p0} spine joints (at least {p1} needed), so the IK controls are skipped — built as FK only.',
    "Spine IK({p0}) 분기 진단: shape='{p1}' ({p2}), 정렬={p3}":
        "Spine IK({p0}) branch diagnosis: shape='{p1}' ({p2}), alignment={p3}",
    'Spine IK parentConstraint: {p0}을 찾지 못해 건너뜀':
        'Spine IK parentConstraint: {p0} not found, skipped',
    'Spine IK parentConstraint: COG_sub/COG/Pelvis_sub/Pelvis 모두 찾지 못해 건너뜀':
        'Spine IK parentConstraint: none of COG_sub/COG/Pelvis_sub/Pelvis found, skipped',
    '빌드: spine IK ({p0}개 컨트롤)':
        'Build: spine IK ({p0} controls)',
    "Head/Neck({p0}) 분기 진단: shape='{p1}' ({p2}), 정렬={p3}":
        "Head/Neck({p0}) branch diagnosis: shape='{p1}' ({p2}), alignment={p3}",
    'Head/Neck FK 부모 없음 — parentConstraint 건너뜀':
        'Head/Neck FK has no parent — parentConstraint skipped',
    '빌드: head/neck ({p0}개 조인트)':
        'Build: head/neck ({p0} joints)',
    'Head/Neck scale 축 매핑: {p0}/{p1} 중 없음 건너뜀':
        'Head/Neck scale axis mapping: one of {p0}/{p1} missing, skipped',
    'Head/Neck scale 축 매핑: {p0} 축 키 {p1} 미정의/없음 건너뜀':
        'Head/Neck scale axis mapping: {p0} axis key {p1} undefined/missing, skipped',
    'Head Follow: 필요 노드 부재로 건너뜀 — {p0}':
        'Head Follow: required nodes missing, skipped — {p0}',
    'Head Follow: parentConstraint 소스를 찾지 못해 건너뜀':
        'Head Follow: parentConstraint source not found, skipped',
    'Head Follow: weight alias를 찾지 못해 {p0} 건너뜀':
        'Head Follow: weight alias not found, {p0} skipped',
    '빌드: head_CTRL Follow 네트워크 완료':
        'Build: head_CTRL Follow network done',
    'Eye Follow: alias 불일치 — {p0} 건너뜀':
        'Eye Follow: alias mismatch — {p0} skipped',
    '빌드: Eye_all_CTRL / Eye_l_CTRL / Eye_r_CTRL':
        'Build: Eye_all_CTRL / Eye_l_CTRL / Eye_r_CTRL',
    '빌드: Eye_CTRL':
        'Build: Eye_CTRL',
    'Eye L/R: 제공된 조인트가 부족하여 건너뜀':
        'Eye L/R: not enough joints provided, skipped',
    'Leg Sub 체인: Calf IK CTRL 생성이 꺼져 있어 건너뜀 ({p0})':
        'Leg Sub chain: Calf IK CTRL creation is off, skipped ({p0})',
    'Leg Sub 체인: Leg_CopyBone_GRP를 찾지 못해 건너뜀':
        'Leg Sub chain: Leg_CopyBone_GRP not found, skipped',
    '빌드: Leg Sub_1/Sub_2 서브체인 ({p0})':
        'Build: Leg Sub_1/Sub_2 subchains ({p0})',
    'Leg Sub_noTwist 체인: Calf IK CTRL 생성이 꺼져 있어 건너뜀 ({p0})':
        'Leg Sub_noTwist chain: Calf IK CTRL creation is off, skipped ({p0})',
    'Leg Sub_noTwist 체인: Leg_CopyBone_GRP를 찾지 못해 건너뜀':
        'Leg Sub_noTwist chain: Leg_CopyBone_GRP not found, skipped',
    '빌드: Leg Sub_noTwist_1/Sub_noTwist_2 순수 카피본 ({p0})':
        'Build: Leg Sub_noTwist_1/Sub_noTwist_2 pure copy bones ({p0})',
    'Arm Sub 체인: LowerArm(ForeArm) IK CTRL 생성이 꺼져 있어 건너뜀 ({p0})':
        'Arm Sub chain: LowerArm(ForeArm) IK CTRL creation is off, skipped ({p0})',
    'Arm Sub 체인: Arm_CopyBone_GRP를 찾지 못해 건너뜀':
        'Arm Sub chain: Arm_CopyBone_GRP not found, skipped',
    '빌드: Arm Sub_1/Sub_2 서브체인 ({p0})':
        'Build: Arm Sub_1/Sub_2 subchains ({p0})',
    'Arm Sub_noTwist 체인: LowerArm(ForeArm) IK CTRL 생성이 꺼져 있어 건너뜀 ({p0})':
        'Arm Sub_noTwist chain: LowerArm(ForeArm) IK CTRL creation is off, skipped ({p0})',
    'Arm Sub_noTwist 체인: Arm_CopyBone_GRP를 찾지 못해 건너뜀':
        'Arm Sub_noTwist chain: Arm_CopyBone_GRP not found, skipped',
    '빌드: Arm Sub_noTwist_1/Sub_noTwist_2 순수 카피본 ({p0})':
        'Build: Arm Sub_noTwist_1/Sub_noTwist_2 pure copy bones ({p0})',
    'Arm 핵심 IK: {p0}을 찾지 못해 건너뜀':
        'Arm core IK: {p0} not found, skipped',
    '빌드: Arm 핵심 IK 체인 ({p0})':
        'Build: Arm core IK chain ({p0})',
    'Leg Reverse Foot 로케이터: {p0}을 찾지 못해 건너뜀':
        'Leg Reverse Foot locators: {p0} not found, skipped',
    'Leg Reverse Foot 로케이터: {p0}을 찾지 못해 {p1}/{p2} 위치 매치 건너뜀':
        'Leg Reverse Foot locators: {p0} not found, {p1}/{p2} position match skipped',
    'Leg Reverse Foot 로케이터: 가이드 {p0}를 찾지 못해 {p1} 위치 매치 건너뜀':
        'Leg Reverse Foot locators: guide {p0} not found, {p1} position match skipped',
    '빌드: Leg Reverse Foot 로케이터 체인 ({p0})':
        'Build: Leg Reverse Foot locator chain ({p0})',
    'Leg Forefoot Orient: {p0}/{p1}을 찾지 못해 건너뜀 (Reverse Foot 로케이터가 먼저 빌드돼야 함)':
        'Leg Forefoot Orient: {p0}/{p1} not found, skipped (the Reverse Foot locators must be built first)',
    'Leg Forefoot Orient: {p0}/{p1}을 찾지 못해 회전 보정을 건너뜀(0,0,0 유지)':
        'Leg Forefoot Orient: {p0}/{p1} not found, rotation correction skipped (kept at 0,0,0)',
    '빌드: Leg Forefoot Orient (aimConstraint 기반) ({p0})':
        'Build: Leg Forefoot Orient (aimConstraint based) ({p0})',
    'toe 가이드(수평)':
        'toe guide (level)',
    '비율(가이드 없음)':
        'ratio (no guide)',
    'Leg 핵심 IK: {p0}이 없어 합성 toe 위치를 비율로 대신함':
        'Leg core IK: no {p0}, so the synthesized toe position uses a ratio instead',
    'Leg 핵심 IK: {p0}의 부모가 {p1}가 아닙니다({p2}) — 중간에 다른 노드가 끼었을 수 있습니다':
        'Leg core IK: the parent of {p0} is not {p1} ({p2}) — another node may be in between',
    'Leg 핵심 IK: 실제 toe 본이 없어 {p0} 합성 (ball {p1}축, 거리 {p2:.3f}, 기준: {p3})':
        'Leg core IK: no actual toe joint, so {p0} is synthesized (ball {p1} axis, distance {p2:.3f}, based on: {p3})',
    '실제 {p0} 위치':
        'actual {p0} position',
    'Leg 핵심 IK: {p0}이 없어 합성 toe_end 위치를 비율로 대신함':
        'Leg core IK: no {p0}, so the synthesized toe_end position uses a ratio instead',
    'toe {p0}축, 거리 {p1:.3f}, 기준: {p2}':
        'toe {p0} axis, distance {p1:.3f}, based on: {p2}',
    'Leg 핵심 IK: {p0} 합성 ({p1})':
        'Leg core IK: {p0} synthesized ({p1})',
    'Leg 핵심 IK: {p0}을 찾지 못해 건너뜀':
        'Leg core IK: {p0} not found, skipped',
    'Leg AutoRotate LockKnee: {p0}.Lock_knee를 찾지 못해 {p1}.blender 연결 건너뜀':
        'Leg AutoRotate LockKnee: {p0}.Lock_knee not found, {p1}.blender connection skipped',
    '빌드: Leg 핵심 IK 체인 ({p0})':
        'Build: Leg core IK chain ({p0})',
    '{p0}에서 {p1}의 가중치를 찾지 못함':
        'weight of {p1} not found in {p0}',
    'Prt Aim: {p0}와 {p1}이 겹쳐 조준 널을 만들지 않음':
        'Prt Aim: {p0} and {p1} overlap, so no aim null is created',
    'Prt Aim: {p0} → {p1} 조준 (로컬 조준 ({p2:.3f}, {p3:.3f}, {p4:.3f}), 업 {p5})':
        'Prt Aim: {p0} → {p1} aim (local aim ({p2:.3f}, {p3:.3f}, {p4:.3f}), up {p5})',
    'Prt Rot: {p0} 회전 널을 만들 노드가 없어 건너뜀':
        'Prt Rot: no node to make the rotation null for {p0}, skipped',
    'Prt Rot: {p0}의 FK/IK 가중치를 찾지 못해 건너뜀':
        'Prt Rot: FK/IK weights of {p0} not found, skipped',
    'Prt Rot: {p0} 회전 ← {p1}(FK) / {p2}(IK), 가중치는 Prt_loc와 같은 IKFK 연결':
        'Prt Rot: {p0} rotation ← {p1}(FK) / {p2}(IK), weights use the same IKFK connection as Prt_loc',
    '{p0} Stretch 기준 거리: 시작·끝 뼈가 겹쳐 있어 예전 방식 유지':
        '{p0} Stretch reference distance: the start and end joints overlap, so the old method is kept',
    '{p0} Stretch 기준 거리: 직선 {p1:.3f} → 뼈 길이 합 {p2:.3f}':
        '{p0} Stretch reference distance: straight line {p1:.3f} → sum of joint lengths {p2:.3f}',
    'Leg Stretch/Softness/LockKnee: {p0}을 찾지 못해 건너뜀':
        'Leg Stretch/Softness/LockKnee: {p0} not found, skipped',
    'Leg Stretch(Upper/Lower): {p0}을 찾지 못해 {p1} 연결 건너뜀':
        'Leg Stretch(Upper/Lower): {p0} not found, {p1} connection skipped',
    'Leg Stretch(Upper/Lower): {p0}을 찾지 못해 scale{p1} 연결 건너뜀':
        'Leg Stretch(Upper/Lower): {p0} not found, scale{p1} connection skipped',
    'Leg Stretch: {p0}을 찾지 못해 _thigh_current 연결 건너뜀':
        'Leg Stretch: {p0} not found, _thigh_current connection skipped',
    'Leg LockKnee: {p0}을 찾지 못해 _lk_thigh 연결 건너뜀':
        'Leg LockKnee: {p0} not found, _lk_thigh connection skipped',
    '빌드: Leg Stretch/Softness/LockKnee 계산 ({p0})':
        'Build: Leg Stretch/Softness/LockKnee calculation ({p0})',
    'Leg Squash: {p0}.Squash를 찾지 못해 {p1}.blender 연결 건너뜀':
        'Leg Squash: {p0}.Squash not found, {p1}.blender connection skipped',
    'Leg Squash: {p0}을 찾지 못해 {p1} 연결 건너뜀':
        'Leg Squash: {p0} not found, {p1} connection skipped',
    '빌드: Leg Squash 1단계(CopyBone_IK) 완료 ({p0})':
        'Build: Leg Squash step 1 (CopyBone_IK) done ({p0})',
    'Leg Squash(Sub_noTwist): {p0}을 찾지 못해 연결 건너뜀':
        'Leg Squash(Sub_noTwist): {p0} not found, connection skipped',
    '빌드: Leg Squash 2단계(Sub_noTwist) 완료 ({p0})':
        'Build: Leg Squash step 2 (Sub_noTwist) done ({p0})',
    'Leg Squash(FK): {p0}을 찾지 못해 {p1} FK Squash 연결 건너뜀':
        'Leg Squash(FK): {p0} not found, {p1} FK Squash connection skipped',
    'Leg Squash(FK): {p0}을 찾지 못해 {p1} CopyBone_FK 연결 건너뜀':
        'Leg Squash(FK): {p0} not found, {p1} CopyBone_FK connection skipped',
    '빌드: Leg Squash 3단계(FK) 완료 ({p0})':
        'Build: Leg Squash step 3 (FK) done ({p0})',
    'Arm Stretch/Softness/LockElbow: {p0}을 찾지 못해 건너뜀':
        'Arm Stretch/Softness/LockElbow: {p0} not found, skipped',
    'Arm Stretch(Upper/Lower): {p0}을 찾지 못해 {p1} 연결 건너뜀':
        'Arm Stretch(Upper/Lower): {p0} not found, {p1} connection skipped',
    'Arm Stretch(Upper/Lower): {p0}을 찾지 못해 scale{p1} 연결 건너뜀':
        'Arm Stretch(Upper/Lower): {p0} not found, scale{p1} connection skipped',
    'Arm Stretch: {p0}을 찾지 못해 _up_current 연결 건너뜀':
        'Arm Stretch: {p0} not found, _up_current connection skipped',
    '빌드: Arm Stretch/Softness/LockElbow 계산 ({p0})':
        'Build: Arm Stretch/Softness/LockElbow calculation ({p0})',
    'Arm Squash: {p0}.Squash를 찾지 못해 {p1}.blender 연결 건너뜀':
        'Arm Squash: {p0}.Squash not found, {p1}.blender connection skipped',
    'Arm Squash: {p0}을 찾지 못해 {p1} 연결 건너뜀':
        'Arm Squash: {p0} not found, {p1} connection skipped',
    '빌드: Arm Squash 1단계(CopyBone_IK) 완료 ({p0})':
        'Build: Arm Squash step 1 (CopyBone_IK) done ({p0})',
    'Arm Squash(Sub_noTwist): {p0}을 찾지 못해 연결 건너뜀':
        'Arm Squash(Sub_noTwist): {p0} not found, connection skipped',
    '빌드: Arm Squash 2단계(Sub_noTwist) 완료 ({p0})':
        'Build: Arm Squash step 2 (Sub_noTwist) done ({p0})',
    'Arm Squash(FK): {p0}을 찾지 못해 {p1} FK Squash 연결 건너뜀':
        'Arm Squash(FK): {p0} not found, {p1} FK Squash connection skipped',
    'Arm Squash(FK): {p0}을 찾지 못해 {p1} CopyBone_FK 연결 건너뜀':
        'Arm Squash(FK): {p0} not found, {p1} CopyBone_FK connection skipped',
    '빌드: Arm Squash 3단계(FK) 완료 ({p0})':
        'Build: Arm Squash step 3 (FK) done ({p0})',
    'Arm Length Offset: {p0}을 찾지 못해 건너뜀':
        'Arm Length Offset: {p0} not found, skipped',
    'Arm Length Offset: {p0}을 찾지 못해 건너뜀 (Stretch/Softness/LockElbow가 먼저 빌드되어야 함)':
        'Arm Length Offset: {p0} not found, skipped (Stretch/Softness/LockElbow must be built first)',
    'Arm Length Offset: 비활성화 상태 — 직결 연결로 대체 ({p0})':
        'Arm Length Offset: disabled — replaced with a direct connection ({p0})',
    '빌드: Arm IK Length Offset Upper/Lower ({p0})':
        'Build: Arm IK Length Offset Upper/Lower ({p0})',
    'Arm PoleVector Curve: 비활성화 상태라 건너뜀 ({p0})':
        'Arm PoleVector Curve: disabled, skipped ({p0})',
    'Arm PoleVector Curve: {p0}/{p1}/{p2} 중 하나를 찾지 못해 건너뜀':
        'Arm PoleVector Curve: one of {p0}/{p1}/{p2} not found, skipped',
    'Arm PoleVector Curve: {p0}이 이미 있어 건너뜀':
        'Arm PoleVector Curve: {p0} already exists, skipped',
    '빌드: Arm PoleVector Curve ({p0})':
        'Build: Arm PoleVector Curve ({p0})',
    'Arm LockElbow/PV Scale Blend: 비활성화 상태라 건너뜀 ({p0})':
        'Arm LockElbow/PV Scale Blend: disabled, skipped ({p0})',
    'Arm LockElbow/PV Scale Blend: {p0}을 찾지 못해 건너뜀':
        'Arm LockElbow/PV Scale Blend: {p0} not found, skipped',
    '빌드: Arm LockElbow PV Scale ({p0})':
        'Build: Arm LockElbow PV Scale ({p0})',
    'Arm FK/IK PrtCon: {p0}/{p1}을 찾지 못해 건너뜀':
        'Arm FK/IK PrtCon: {p0}/{p1} not found, skipped',
    'Prt_loc FK 대상: {p0}, {p1} (카피본 대신 FK 컨트롤)':
        'Prt_loc FK targets: {p0}, {p1} (FK controls instead of copy bones)',
    'Arm FK/IK PrtCon: {p0}을 찾지 못해 {p1} 드라이버 연결 건너뜀':
        'Arm FK/IK PrtCon: {p0} not found, {p1} driver connection skipped',
    '빌드: Arm FK/IK PrtCon ({p0})':
        'Build: Arm FK/IK PrtCon ({p0})',
    'Arm 아래팔 롤({p0}): {p1} ← {p2} (롤이 빠진 아래팔 방향 — 위팔 트위스트로 롤이 새지 않게)':
        'Arm forearm roll ({p0}): {p1} ← {p2} (forearm direction without roll — so the roll does not leak into the upper-arm twist)',
    'Arm IKFK ScaleBlend: {p0}을 찾지 못해 건너뜀':
        'Arm IKFK ScaleBlend: {p0} not found, skipped',
    'Arm IKFK ScaleBlend: {p0}/{p1}/{p2} 중 하나를 찾지 못해 {p3} 건너뜀':
        'Arm IKFK ScaleBlend: one of {p0}/{p1}/{p2} not found, {p3} skipped',
    'Arm IKFK ScaleBlend: {p0}을 찾지 못해 {p1}.color1 연결 건너뜀':
        'Arm IKFK ScaleBlend: {p0} not found, {p1}.color1 connection skipped',
    '빌드: Arm IKFK ScaleBlend + Hand_Scale ({p0})':
        'Build: Arm IKFK ScaleBlend + Hand_Scale ({p0})',
    'Arm 채널 잠금({p0}): {p1}_FK_CTRL 회전 R{p2}만 열기 (경첩 축: {p3})':
        'Arm channel lock ({p0}): only rotate R{p2} open on {p1}_FK_CTRL (hinge axis: {p3})',
    '빌드: Arm 컨트롤 채널 잠금 ({p0})':
        'Build: Arm control channel lock ({p0})',
    '빌드: Arm Global Scale 연결 ({p0})':
        'Build: Arm Global Scale connection ({p0})',
    'Leg 채널 잠금({p0}): {p1}_FK_CTRL 회전 R{p2}만 열기 (경첩 축: {p3})':
        'Leg channel lock ({p0}): only rotate R{p2} open on {p1}_FK_CTRL (hinge axis: {p3})',
    '빌드: Leg 컨트롤 채널 잠금 ({p0})':
        'Build: Leg control channel lock ({p0})',
    '빌드: Leg Global Scale 연결 ({p0})':
        'Build: Leg Global Scale connection ({p0})',
    'Addbone 스트레치: {p0}({p1}) 비율 노드를 만들지 못함 — {p2}':
        'Addbone stretch: could not create the ratio node for {p0}({p1}) — {p2}',
    'Addbone 스트레치: {p0} ← {p1}({p2} 마디, 축 {p3}), 뼈 {p4}개 스케일 할당':
        'Addbone stretch: {p0} ← {p1}({p2} segment, axis {p3}), scale assigned to {p4} joints',
    ', 회전은 {p0}(트위스트 비틀림)':
        ', rotation from {p0} (twist)',
    '빌드: Addbone 팔·다리 스트레치 할당 — 체인 {p0}개, 뼈 {p1}개':
        'Build: Addbone arm/leg stretch assignment — {p0} chains, {p1} joints',
    '빌드: Addbone 컨트롤 채널 잠금 — IK {p0}개(스케일·v), FK {p1}개(v)':
        'Build: Addbone control channel lock — {p0} IK (scale·v), {p1} FK (v)',
    '빌드: Spine 계열 컨트롤 채널 잠금':
        'Build: Spine control channel lock',
    '빌드: 공용 Global Scale 연결':
        'Build: shared Global Scale connection',
    'Finger Anim CTRL({p0}): 손가락 SDK가 없어 건너뜀':
        'Finger Anim CTRL ({p0}): no finger SDK, skipped',
    '{p0} 위':
        'above {p0}',
    '빌드: {p0} — 손가락 {p1}개, Spread·Spread_V·손가락별 FK_R (위치: {p2}, 기준 {p3})':
        'Build: {p0} — {p1} fingers, Spread·Spread_V·per-finger FK_R (position: {p2}, based on {p3})',
    'Finger IK({p0}): 마디 3개짜리 손가락(Prt_loc 포함)이 없어 건너뜀':
        'Finger IK ({p0}): no 3-segment finger (with Prt_loc), skipped',
    'Finger IK({p0}) {p1}: 카피본 01~03, 핸들 01 → 03, {p2}(03 관절), {p3}(거리 {p4:.2f}), Prt_loc 섞기 ← {p5}.{p6}_IKFK':
        'Finger IK ({p0}) {p1}: copy bones 01~03, handle 01 → 03, {p2} (joint 03), {p3} (distance {p4:.2f}), Prt_loc blend ← {p5}.{p6}_IKFK',
    'Finger Prt({p0}) {p1}: 마디 {p2}개 — Prt_loc·조준·구간 스케일':
        'Finger Prt ({p0}) {p1}: {p2} segments — Prt_loc·aim·segment scale',
    'Cup Bone({p0}) {p1}: FK 컨트롤 {p2} ← {p3}':
        'Cup Bone ({p0}) {p1}: FK control {p2} ← {p3}',
    'Arm Finger: {p0}을 찾지 못해 건너뜀':
        'Arm Finger: {p0} not found, skipped',
    'Arm Finger: {p0}을 찾지 못해 {p1} 건너뜀':
        'Arm Finger: {p0} not found, {p1} skipped',
    '빌드: Arm Finger 처리 ({p0})':
        'Build: Arm finger processing ({p0})',
    'Finger Anim CTRL({p0}): 생성 꺼짐 — 건너뜀':
        'Finger Anim CTRL ({p0}): creation off — skipped',
    'Finger Anim CTRL({p0}) 빌드 실패: {p1}':
        'Finger Anim CTRL ({p0}) build failed: {p1}',
    'Finger IK({p0}) 빌드 실패: {p1}':
        'Finger IK ({p0}) build failed: {p1}',
    'Leg Length Offset: {p0}을 찾지 못해 건너뜀':
        'Leg Length Offset: {p0} not found, skipped',
    'Leg Length Offset: {p0}을 찾지 못해 건너뜀 (Stretch/Softness/LockKnee가 먼저 빌드되어야 함)':
        'Leg Length Offset: {p0} not found, skipped (Stretch/Softness/LockKnee must be built first)',
    'Leg Length Offset: 비활성화 상태 — 직결 연결로 대체 ({p0})':
        'Leg Length Offset: disabled — replaced with a direct connection ({p0})',
    '빌드: Leg IK Length Offset Upper/Lower ({p0})':
        'Build: Leg IK Length Offset Upper/Lower ({p0})',
    'Leg LockKnee/PV Scale Blend: 비활성화 상태라 건너뜀 ({p0})':
        'Leg LockKnee/PV Scale Blend: disabled, skipped ({p0})',
    'Leg LockKnee/PV Scale Blend: {p0}을 찾지 못해 건너뜀':
        'Leg LockKnee/PV Scale Blend: {p0} not found, skipped',
    '빌드: Leg LockKnee PV Scale ({p0})':
        'Build: Leg LockKnee PV Scale ({p0})',
    'Leg FK/IK PrtCon: {p0}/{p1}을 찾지 못해 건너뜀':
        'Leg FK/IK PrtCon: {p0}/{p1} not found, skipped',
    'Leg FK PrtCon: {p0}을 찾지 못해 {p1}_FK_offset_local 부모 연결 건너뜀':
        'Leg FK PrtCon: {p0} not found, {p1}_FK_offset_local parent connection skipped',
    'Leg FK/IK PrtCon: {p0}을 찾지 못해 {p1} 드라이버 연결 건너뜀':
        'Leg FK/IK PrtCon: {p0} not found, {p1} driver connection skipped',
    'Leg FK/IK PrtCon: {p0}을 찾지 못해 {p1}_IK_offset_local 부모 연결 건너뜀':
        'Leg FK/IK PrtCon: {p0} not found, {p1}_IK_offset_local parent connection skipped',
    'Leg IKFK Scale Blend: {p0}을 찾지 못해 {p1}.color1 연결 건너뜀':
        'Leg IKFK Scale Blend: {p0} not found, {p1}.color1 connection skipped',
    '빌드: Leg FK/IK PrtCon + IKFK Scale Blend + Foot_Scale 전파 ({p0})':
        'Build: Leg FK/IK PrtCon + IKFK Scale Blend + Foot_Scale propagation ({p0})',
    'Leg 종아리 롤({p0}): {p1} ← {p2} (롤이 빠진 종아리 방향 — 허벅지 트위스트로 롤이 새지 않게)':
        'Leg calf roll ({p0}): {p1} ← {p2} (calf direction without roll — so the roll does not leak into the thigh twist)',
    'Leg Toe Fingers: {p0}/{p1}을 찾지 못해 건너뜀':
        'Leg Toe Fingers: {p0}/{p1} not found, skipped',
    'Leg Toe Fingers: 감지된 개별 발가락 뼈가 없어 건너뜀 ({p0})':
        'Leg Toe Fingers: no individual toe joints detected, skipped ({p0})',
    'Leg Toe Fingers: {p0} 관련 노드({p1}/{p2})를 찾지 못해 이 발가락은 건너뜀':
        'Leg Toe Fingers: nodes for {p0} ({p1}/{p2}) not found, this toe is skipped',
    '빌드: Leg Toe Fingers ({p0}) — {p1}':
        'Build: Leg Toe Fingers ({p0}) — {p1}',
    'Leg Toe Fingers: 발가락 관련 노드를 찾지 못해 전부 건너뜀 ({p0})':
        'Leg Toe Fingers: toe nodes not found, all skipped ({p0})',
    'Leg Twist: {p0}/{p1}/{p2} 중 하나를 찾지 못해 건너뜀':
        'Leg Twist: one of {p0}/{p1}/{p2} not found, skipped',
    'Leg Twist: 감지된 트위스트 본이 없어 건너뜀 ({p0})':
        'Leg Twist: no twist joints detected, skipped ({p0})',
    'Leg Twist Squash: {p0}을 찾지 못해 Volume Offset 델타 없이 진행':
        'Leg Twist Squash: {p0} not found, continuing without the Volume Offset delta',
    'Leg Twist: {p0}을 찾지 못해 {p1} 연결 건너뜀':
        'Leg Twist: {p0} not found, {p1} connection skipped',
    'Leg 종아리 롤({p0}): {p1}.rotate{p2} ← 발 롤 × {p3} = {p4} (종아리 트위스트는 그만큼 빼서 이중 롤 방지)':
        'Leg calf roll ({p0}): {p1}.rotate{p2} ← foot roll × {p3} = {p4} (the calf twist is reduced by that much to avoid double roll)',
    'Leg 종아리 롤({p0}): {p1}에 스킨 웨이트가 없어 건너뜀':
        'Leg calf roll ({p0}): {p1} has no skin weights, skipped',
    'Leg Twist FK Roll: {p0}을 찾지 못해 건너뜀':
        'Leg Twist FK Roll: {p0} not found, skipped',
    '빌드: Leg Twist 시스템 ({p0}) — thigh={p1}, calf={p2}':
        'Build: Leg Twist system ({p0}) — thigh={p1}, calf={p2}',
    '{p0} 구간 스케일: {p1} — 필요한 노드가 없어 건너뜀':
        '{p0} segment scale: {p1} — required nodes missing, skipped',
    '{p0} 구간 스케일: {p1} IK측 {p2}축 ← {p3}~{p4} 거리 / 바인드 길이':
        '{p0} segment scale: {p1} IK side {p2} axis ← {p3}~{p4} distance / bind length',
    'Arm Twist: {p0}/{p1} 중 하나를 찾지 못해 건너뜀':
        'Arm Twist: one of {p0}/{p1} not found, skipped',
    'Arm Twist: 감지된 트위스트 본이 없어 건너뜀 ({p0})':
        'Arm Twist: no twist joints detected, skipped ({p0})',
    'Arm Twist Squash: {p0}을 찾지 못해 Volume Offset 델타 없이 진행':
        'Arm Twist Squash: {p0} not found, continuing without the Volume Offset delta',
    'Arm Twist: {p0}을 찾지 못해 {p1} prtLocal 연결 전부 건너뜀':
        'Arm Twist: {p0} not found, all {p1} prtLocal connections skipped',
    'Arm Twist: {p0}을 찾지 못해 건너뜀':
        'Arm Twist: {p0} not found, skipped',
    'Arm 아래팔 롤({p0}): {p1}.rotate{p2} ← 손 롤 × {p3} = {p4} (아래팔 트위스트는 그만큼 빼서 이중 롤 방지)':
        'Arm forearm roll ({p0}): {p1}.rotate{p2} ← hand roll × {p3} = {p4} (the forearm twist is reduced by that much to avoid double roll)',
    'Arm 아래팔 롤({p0}): {p1}에 스킨 웨이트가 없어 건너뜀':
        'Arm forearm roll ({p0}): {p1} has no skin weights, skipped',
    'Arm Twist FK Roll: {p0}을 찾지 못해 건너뜀':
        'Arm Twist FK Roll: {p0} not found, skipped',
    '빌드: Arm Twist ({p0})':
        'Build: Arm Twist ({p0})',
    'Arm Visibility: {p0}을 찾지 못해 건너뜀':
        'Arm Visibility: {p0} not found, skipped',
    'Arm Clavicle: Spine IK 미지원(5본 미만) — {p0}로 {p1} 직결 대체':
        'Arm Clavicle: no Spine IK (fewer than 5 joints) — {p1} connected directly to {p0} instead',
    'Arm Clavicle: Spine IKFK 관련 노드를 찾지 못해 {p0} 부모 연동 건너뜀':
        'Arm Clavicle: Spine IKFK nodes not found, {p0} parent link skipped',
    '빌드: Arm Visibility + Finger Vis + Clavicle ({p0})':
        'Build: Arm Visibility + Finger Vis + Clavicle ({p0})',
    '빌드: Arm Follow 시스템 + 최종 정리 ({p0})':
        'Build: Arm Follow system + final cleanup ({p0})',
    'Leg Visibility: {p0}을 찾지 못해 건너뜀':
        'Leg Visibility: {p0} not found, skipped',
    'Leg Visibility: {p0}을 찾지 못해 FK GRP visibility 연결 건너뜀':
        'Leg Visibility: {p0} not found, FK GRP visibility connection skipped',
    'Leg Visibility: {p0}을 찾지 못해 IK GRP visibility 연결 건너뜀':
        'Leg Visibility: {p0} not found, IK GRP visibility connection skipped',
    '빌드: Leg Visibility ({p0})':
        'Build: Leg Visibility ({p0})',
    'Leg Follow: {p0}을 찾지 못해 건너뜀':
        'Leg Follow: {p0} not found, skipped',
    '빌드: Leg Follow 시스템 + 최종 정리 ({p0})':
        'Build: Leg Follow system + final cleanup ({p0})',
    'Leg PoleVector Curve: 비활성화 상태라 건너뜀 ({p0})':
        'Leg PoleVector Curve: disabled, skipped ({p0})',
    'Leg PoleVector Curve: {p0}/{p1}/{p2} 중 하나를 찾지 못해 건너뜀':
        'Leg PoleVector Curve: one of {p0}/{p1}/{p2} not found, skipped',
    'Leg PoleVector Curve: {p0}이 이미 있어 건너뜀':
        'Leg PoleVector Curve: {p0} already exists, skipped',
    '빌드: Leg PoleVector Curve ({p0})':
        'Build: Leg PoleVector Curve ({p0})',
    "{p0} 축 수동 지정(방식3): ('{p1}', '{p2}') → {p3} 분기 오프셋 로딩":
        "{p0} axes set manually (method 3): ('{p1}', '{p2}') → {p3} branch offset loaded",
    "{p0} 축 ('{p1}', '{p2}') 감지 → 정규화 규칙 고정 {p3}":
        "{p0} axes ('{p1}', '{p2}') detected → normalized rule fixed {p3}",
    ', 방식{p0}':
        ', method {p0}',
    "{p0} ('{p1}', '{p2}'{p3}) → {p4} 분기 오프셋 로딩":
        "{p0} ('{p1}', '{p2}'{p3}) → {p4} branch offset loaded",
    '{p0} 축 감지 실패 → 폴백: primary={p1}, secondary={p2}':
        '{p0} axis detection failed → fallback: primary={p1}, secondary={p2}',
    "{p0} 분기 진단: shape='{p1}' ({p2}), 정렬=World Null(뼈 방향 승계, 드롭다운 없음)":
        "{p0} branch diagnosis: shape='{p1}' ({p2}), alignment=World Null (inherits bone direction, no dropdown)",
    "{p0}_IK_CTRL 분기 진단: shape='{p1}' ({p2}), 정렬={p3}{p4}":
        "{p0}_IK_CTRL branch diagnosis: shape='{p1}' ({p2}), alignment={p3}{p4}",
    '빌드: {p0} (Lock_knee 대비 Thigh/UpperArm IK 컨트롤, 정렬={p1})':
        'Build: {p0} (Thigh/UpperArm IK control for Lock_knee, alignment={p1})',
    '빌드: {p0} (Lock_knee 대비 Calf/LowerArm IK 컨트롤, 정렬={p1})':
        'Build: {p0} (Calf/LowerArm IK control for Lock_knee, alignment={p1})',
    '빌드: {p0} — Foot IK 커스텀 어트리뷰트 15개 추가':
        'Build: {p0} — 15 Foot IK custom attributes added',
    '빌드: {p0} — Hand IK 커스텀 어트리뷰트 8개 추가':
        'Build: {p0} — 8 Hand IK custom attributes added',
    "{p0} 분기 진단: shape='{p1}' (사전등록), calf 기준={p2}, leg primary={p3} → raw={p4:.3f} → 언랩 후 rotateY={p5:.3f}":
        "{p0} branch diagnosis: shape='{p1}' (preset), calf reference={p2}, leg primary={p3} → raw={p4:.3f} → after unwrapping rotateY={p5:.3f}",
    "{p0} 분기 진단: shape='{p1}' (사용자지정) → 순수 world-null":
        "{p0} branch diagnosis: shape='{p1}' (custom) → pure world-null",
    "{p0} 분기 진단: shape='{p1}' ({p2}), 기준={p3} → rot={p4}":
        "{p0} branch diagnosis: shape='{p1}' ({p2}), reference={p3} → rot={p4}",
    'Arm hand_Set 오프셋 {p0}: upperArm 축={p1} → rotate{p2}={p3} 추가 적용':
        'Arm hand_Set offset {p0}: upperArm axes={p1} → extra rotate{p2}={p3} applied',
    'Arm hand_Set 오프셋 {p0}: upperArm 축={p1} → 추가 오프셋 없음(현행 유지)':
        'Arm hand_Set offset {p0}: upperArm axes={p1} → no extra offset (kept as is)',
    'Arm hand_Set 오프셋 {p0}: upperArm 축 캐시를 찾지 못해 추가 오프셋 건너뜀':
        'Arm hand_Set offset {p0}: upperArm axis cache not found, extra offset skipped',
    '빌드: {p0}':
        'Build: {p0}',
    '빌드: {p0} — Foot Set 커스텀 어트리뷰트 8개 추가':
        'Build: {p0} — 8 Foot Set custom attributes added',
    '빌드: {p0} — Hand Set 커스텀 어트리뷰트 8개 추가':
        'Build: {p0} — 8 Hand Set custom attributes added',
    '경고: {p0} 정렬 실패 — {p1}':
        'Warning: {p0} alignment failed — {p1}',
    '빌드: {p0}_{p1} ({p2}개 FK + IK)':
        'Build: {p0}_{p1} ({p2} FK + IK)',
    '카피본 빌드 실패 ({p0}_{p1}): {p2}':
        'Copy bone build failed ({p0}_{p1}): {p2}',
    'Sub_1/Sub_2 서브체인':
        'Sub_1/Sub_2 subchains',
    'Sub_noTwist_1/2 순수 카피본':
        'Sub_noTwist_1/2 pure copy bones',
    '핵심 IK 체인':
        'core IK chain',
    'Follow 시스템':
        'Follow system',
    'PoleVector 연결 커브':
        'PoleVector connection curve',
    'Leg [{p0}] 빌드 실패 ({p1}): {p2}':
        'Leg [{p0}] build failed ({p1}): {p2}',
    'Arm [{p0}] 빌드 실패 ({p1}): {p2}':
        'Arm [{p0}] build failed ({p1}): {p2}',
    '빌드: Master_Set_CTRL attr 설계':
        'Build: Master_Set_CTRL attribute setup',
    '빌드: Master_Set_CTRL attr 배선':
        'Build: Master_Set_CTRL attribute wiring',
    '빌드: Set_parent_CTRL parentConstraint ({p0}개 타겟)':
        'Build: Set_parent_CTRL parentConstraint ({p0} targets)',
    'Set_parent_CTRL Follow: 타겟이 2개 미만이라 건너뜀':
        'Set_parent_CTRL Follow: fewer than 2 targets, skipped',
    'Set_parent_CTRL Follow: 가중치 alias 개수가 타겟 개수와 안 맞아 건너뜀':
        'Set_parent_CTRL Follow: the number of weight aliases does not match the targets, skipped',
    '빌드: Set_parent_CTRL Follow 배선 ({p0}개 타겟)':
        'Build: Set_parent_CTRL Follow wiring ({p0} targets)',
    '{p0} Roll Pipeline: {p1}을 찾지 못해 {p2} 파이프라인 건너뜀':
        '{p0} Roll Pipeline: {p1} not found, {p2} pipeline skipped',
    '{p0}/{p1}: 회전 순서 {p2}({p3}) 세팅 완료(rotate_joint={p4}, primary={p5}, secondary={p6})':
        '{p0}/{p1}: rotate order {p2}({p3}) set (rotate_joint={p4}, primary={p5}, secondary={p6})',
    '{p0} Roll Pipeline: 회전 순서 {p1} 매핑 실패, 기본값 유지':
        '{p0} Roll Pipeline: rotate order {p1} mapping failed, default kept',
    '{p0} Roll Pipeline: {p1} 제3축 계산 실패(primary={p2}, secondary={p3}), 기본값 유지':
        '{p0} Roll Pipeline: {p1} third axis calculation failed (primary={p2}, secondary={p3}), default kept',
    '{p0} Roll Pipeline: {p1} 축 감지 실패(부모/자식 모두 없음 등), 기본값 유지':
        '{p0} Roll Pipeline: {p1} axis detection failed (no parent/child, etc.), default kept',
    '기본값 Y(뼈를 못 찾음)':
        'default Y (joint not found)',
    '굽힘 평면 {p0}':
        'bend plane {p0}',
    '기본값 Y':
        'default Y',
    'Arm 아래팔':
        'Arm forearm',
    'Leg 종아리':
        'Leg calf',
    '{p0} 롤({p1}): {p2}에 롤 입력이 없어 비율 연결 건너뜀':
        '{p0} roll ({p1}): {p2} has no roll input, ratio connection skipped',
    '{p0} 롤({p1}): {p2} ← {p3} 롤 × {p4}.{p5} = {p6}':
        '{p0} roll ({p1}): {p2} ← {p3} roll × {p4}.{p5} = {p6}',
    '{p0} AutoRotate(ForRoll): {p1}을 찾지 못해 건너뜀':
        '{p0} AutoRotate(ForRoll): {p1} not found, skipped',
    '{p0} AutoRotate(ForRoll): {p1}을 찾지 못해 최종 연결 건너뜀':
        '{p0} AutoRotate(ForRoll): {p1} not found, final connection skipped',
    '빌드: {p0} AutoRotate(ForRoll) ({p1})':
        'Build: {p0} AutoRotate(ForRoll) ({p1})',
    'Addbone 축 감지 실패({p0}): {p1}':
        'Addbone axis detection failed ({p0}): {p1}',
    'Addbone 앵커 {p0}: 자기 자신 체인으로 판정 → primary={p1}, secondary={p2}':
        'Addbone anchor {p0}: judged from its own chain → primary={p1}, secondary={p2}',
    'Addbone 앵커 {p0}: 부모 체인 끝까지 갔지만 계산 가능한 조상을 못 찾음 — 판정 불가':
        'Addbone anchor {p0}: went to the end of the parent chain but found no computable ancestor — cannot judge',
    'Addbone 앵커 {p0}: {p1}(Pelvis) 도달 → spine_01 축 상속 = {p2}':
        'Addbone anchor {p0}: reached {p1} (Pelvis) → inherits spine_01 axes = {p2}',
    'Addbone 앵커 {p0}: {p1}까지 타고 올라가서 판정 → primary={p2}, secondary={p3}':
        'Addbone anchor {p0}: judged by going up to {p1} → primary={p2}, secondary={p3}',
    "{p0} ({p1}) 분기 진단: shape='{p2}' ({p3})":
        "{p0} ({p1}) branch diagnosis: shape='{p2}' ({p3})",
    'clavicle 오프셋 미정의: {p0} {p1}':
        'clavicle offset undefined: {p0} {p1}',
    'Twist prtLocal: {p0} 기준 뼈 {p1} (중첩 트위스트 {p2} 건너뜀)':
        'Twist prtLocal: reference joint {p1} for {p0} (nested twist {p2} skipped)',
    '빌드: {p0}_{p1} ({p2}개 FK)':
        'Build: {p0}_{p1} ({p2} FK)',
    'Addbone(IK Prt_loc): {p0}을 찾지 못해 {p1}.blender 연결 건너뜀':
        'Addbone (IK Prt_loc): {p0} not found, {p1}.blender connection skipped',
    'Addbone(IK Prt_loc): {p0}을 찾지 못해 {p1} IK 연결 건너뜀':
        'Addbone (IK Prt_loc): {p0} not found, {p1} IK connection skipped',
    'Addbone(IK Prt_loc): {p0}을 찾지 못해 {p1} FK 연결 건너뜀':
        'Addbone (IK Prt_loc): {p0} not found, {p1} FK connection skipped',
    '빌드: {p0} Addbone IK Prt_loc 시스템 완료':
        'Build: {p0} Addbone IK Prt_loc system done',
    'Addbone(IK Visibility): {p0}을 찾지 못해 연결 건너뜀':
        'Addbone (IK Visibility): {p0} not found, connection skipped',
    'Addbone(IK Visibility): {p0}을 찾지 못해 visibility 연결 건너뜀':
        'Addbone (IK Visibility): {p0} not found, visibility connection skipped',
    'Addbone(IK Visibility): {p0}을 찾지 못해 visibility/부모 추적 연결 건너뜀':
        'Addbone (IK Visibility): {p0} not found, visibility/parent tracking connection skipped',
    '빌드: {p0} Addbone IK Visibility 네트워크 완료':
        'Build: {p0} Addbone IK Visibility network done',
    'Addbone(IK Curve): {p0}을 찾지 못해 IK 커브 셋업 건너뜀':
        'Addbone (IK Curve): {p0} not found, IK curve setup skipped',
    'Addbone(IK Curve): {p0}을 찾지 못해 {p1} 연결 건너뜀':
        'Addbone (IK Curve): {p0} not found, {p1} connection skipped',
    'Addbone(IK Stretch): Global_Scale을 가진 tier1 컨트롤을 찾지 못해 연결 건너뜀':
        'Addbone (IK Stretch): no tier1 control with Global_Scale found, connection skipped',
    'Addbone(IK Stretch): {p0}을 찾지 못해 연결 건너뜀':
        'Addbone (IK Stretch): {p0} not found, connection skipped',
    'Addbone(IK Twist): {p0}을 찾지 못해 {p1}.twist 연결 건너뜀':
        'Addbone (IK Twist): {p0} not found, {p1}.twist connection skipped',
    '빌드: {p0} Addbone IK 커브 셋업 완료 ({p1}, {p2}개 조인트)':
        'Build: {p0} Addbone IK curve setup done ({p1}, {p2} joints)',
    'Addbone: {p0}의 실제 스켈레톤 부모를 찾지 못해 {p1} 부모 추적 연결 건너뜀':
        'Addbone: the actual skeleton parent of {p0} was not found, {p1} parent tracking connection skipped',
    'Addbone: {p0}/{p1}을 찾지 못해 체인 연결 건너뜀':
        'Addbone: {p0}/{p1} not found, chain connection skipped',
    'Addbone(IK): {p0}/{p1}을 찾지 못해 {p2} 구동 건너뜀':
        'Addbone (IK): {p0}/{p1} not found, {p2} drive skipped',
    'Addbone: {p0} IK CopyBone 생성 완료 — 이어서 IK CTRL/ikHandle/Stretch-Squash 등 실제 IK 체인을 구축':
        'Addbone: {p0} IK CopyBone created — next, building the actual IK chain (IK CTRL/ikHandle/Stretch-Squash, etc.)',
    'Addbone(IK CTRL): {p0}을 찾지 못해 {p1} 파렌팅 건너뜀':
        'Addbone (IK CTRL): {p0} not found, {p1} parenting skipped',
    '빌드: {p0} (Addbone IK, 정렬={p1})':
        'Build: {p0} (Addbone IK, alignment={p1})',
    'Addbone: {p0}을 찾지 못해 {p1} 구동 건너뜀':
        'Addbone: {p0} not found, {p1} drive skipped',
    'ikHandle visibility 일괄 처리 — {p0}개 숨김':
        'ikHandle visibility batch — {p0} hidden',
    '리그 초기화: {p0} 삭제 실패 — {p1}':
        'Reset Rig: failed to delete {p0} — {p1}',
    '리그 초기화 완료 — 삭제 {p0}개, 이미 없음 {p1}개, 실패 {p2}개':
        'Reset Rig complete — {p0} deleted, {p1} already gone, {p2} failed',
    ', 뼈 값 되돌림 {p0}개':
        ', {p0} joint values restored',
    "조인트를 찾을 수 없습니다: '{p0}'":
        "Joint not found: '{p0}'",
    '{p0} {p1}마디':
        '{p0} {p1} segments',
    '{p0} twist {p1}개':
        '{p0} twist {p1}',
    '사전등록':
        'preset',
    '사용자지정':
        'custom',
    'Eye Follow: 필요 노드 부재로 건너뜀 — {p0}':
        'Eye Follow: required nodes missing, skipped — {p0}',
    'Eye Follow: parentConstraint 소스를 찾지 못해 건너뜀':
        'Eye Follow: parentConstraint source not found, skipped',
    '빌드: Eye_all_CTRL Follow 네트워크 완료':
        'Build: Eye_all_CTRL Follow network done',
    '위':
        'upper',
    '아래':
        'lower',
    ' (드롭다운 없음, 항상 고정)':
        ' (no dropdown, always fixed)',
    '발':
        'foot',
    '필수 플러그인 로드 실패 — {p0} (팔다리 리깅에 문제가 생길 수 있습니다)':
        'Failed to load a required plugin — {p0} (limb rigging may have problems)',
    '계층 네이밍 방식: {p0}':
        'Hierarchy naming: {p0}',
    'Twist({p0}): 스킨 웨이트가 없는 트위스트 뼈 {p1}개는 무시합니다(트위스트가 없는 것으로 빌드) — {p2}':
        'Twist ({p0}): {p1} twist joints without skin weights are ignored (built as if there were no twist) — {p2}',
    'Addbone: 웨이트 없는 체인 {p0}개는 미지원 — 빌드하지 않습니다 ({p1})':
        'Addbone: {p0} chains without weights are not supported — not built ({p1})',
    'Twist 분류: {p0}이 thigh/calf/upperarm/forearm 어느 쪽에도 매칭 안 돼 건너뜀':
        'Twist classification: {p0} matches none of thigh/calf/upperarm/forearm, skipped',
    'Addbone 그룹 Set_CTRL 빌드 실패: {p0}':
        'Addbone group Set_CTRL build failed: {p0}',
    '오류 ({p0}): {p1}':
        'Error ({p0}): {p1}',
    'Leg Toe Fingers 빌드 실패 ({p0}): {p1}':
        'Leg Toe Fingers build failed ({p0}): {p1}',
    'Leg Visibility 빌드 실패 ({p0}): {p1}':
        'Leg Visibility build failed ({p0}): {p1}',
    'Arm Finger 빌드 실패 ({p0}): {p1}':
        'Arm Finger build failed ({p0}): {p1}',
    'Arm Visibility 빌드 실패 ({p0}): {p1}':
        'Arm Visibility build failed ({p0}): {p1}',
    'Leg Twist 빌드 실패 ({p0}): {p1}':
        'Leg Twist build failed ({p0}): {p1}',
    'Arm Twist 빌드 실패 ({p0}): {p1}':
        'Arm Twist build failed ({p0}): {p1}',
    'Leg Toe Fingers 후처리 실패 ({p0}): {p1}':
        'Leg Toe Fingers post-process failed ({p0}): {p1}',
    'Leg Twist 후처리 실패 ({p0}): {p1}':
        'Leg Twist post-process failed ({p0}): {p1}',
    'Arm Twist 후처리 실패 ({p0}): {p1}':
        'Arm Twist post-process failed ({p0}): {p1}',
    'Leg Visibility 후처리 실패 ({p0}): {p1}':
        'Leg Visibility post-process failed ({p0}): {p1}',
    'Finger 안전망 확인 — side={p0}, done={p1}, missing={p2}':
        'Finger safety check — side={p0}, done={p1}, missing={p2}',
    'Arm Finger 후처리 실패 ({p0}): {p1}':
        'Arm Finger post-process failed ({p0}): {p1}',
    'Arm Visibility 후처리 실패 ({p0}): {p1}':
        'Arm Visibility post-process failed ({p0}): {p1}',
    'Arm 컨트롤 채널 잠금 실패 ({p0}): {p1}':
        'Arm control channel lock failed ({p0}): {p1}',
    'Leg 컨트롤 채널 잠금 실패 ({p0}): {p1}':
        'Leg control channel lock failed ({p0}): {p1}',
    'Arm Global Scale 연결 실패 ({p0}): {p1}':
        'Arm Global Scale connection failed ({p0}): {p1}',
    'Leg Global Scale 연결 실패 ({p0}): {p1}':
        'Leg Global Scale connection failed ({p0}): {p1}',
    'Spine 컨트롤 채널 잠금 실패: {p0}':
        'Spine control channel lock failed: {p0}',
    'Addbone 팔·다리 스트레치 할당 실패: {p0}':
        'Addbone arm/leg stretch assignment failed: {p0}',
    'Addbone FK 일괄 회전 실패: {p0}':
        'Addbone FK batch rotation failed: {p0}',
    'Addbone 컨트롤 채널 잠금 실패: {p0}':
        'Addbone control channel lock failed: {p0}',
    '공용 Global Scale 연결 실패: {p0}':
        'Shared Global Scale connection failed: {p0}',
    'Master_Set_CTRL attr 배선 실패: {p0}':
        'Master_Set_CTRL attribute wiring failed: {p0}',
    'Set_parent_CTRL parentConstraint 배선 실패: {p0}':
        'Set_parent_CTRL parentConstraint wiring failed: {p0}',
    'Set_parent_CTRL Follow 배선 실패: {p0}':
        'Set_parent_CTRL Follow wiring failed: {p0}',
    'ikHandle visibility 일괄 처리 실패: {p0}':
        'ikHandle visibility batch failed: {p0}',
    '빌드 완료 — 노드 {p0}개 생성, 경고 {p1}건, 오류 {p2}건':
        'Build complete — {p0} nodes created, {p1} warnings, {p2} errors',
    '글로벌 스케일 꺼짐(Global_Scale 잠김)':
        'Global Scale off (Global_Scale locked)',
    # ── Rigging Utilities: Edge To Curve / Curve Width ──
    '선택한 메쉬나 모서리로, 메쉬와 같은 기즈모의 커브 컨트롤을 만듭니다.':
        'Creates a curve control from the selected mesh or edges, with the same gizmo as the mesh.',
    '커브 컨트롤 만들기':
        'Create Curve Control',
    '선택한 컨트롤과 그 아래 모든 커브의 두께를 바꿉니다.':
        'Changes the width of all curves on the selected controls and below them.',
    '두께':
        'Width',
    '기본값으로':
        'Reset to Default',
    '두께 적용':
        'Apply Width',
    '선택한 메쉬·모서리로 커브 컨트롤 만들기(펼치지 않고 바로 실행)':
        'Create a curve control from the selected mesh/edges (runs right away without expanding)',
    '기본값':
        'default',
    'Curve Width: 두께 {p0} → 셰이프 {p1}개':
        'Curve Width: width {p0} → {p1} shapes',
    '입력한 두께로 바로 적용(펼치지 않고 바로 실행)':
        'Apply the entered width (runs right away without expanding)',
    'Edge To Curve: 메쉬나 모서리를 먼저 선택해 주십시오.':
        'Edge To Curve: Please select a mesh or edges first.',
    'Edge To Curve 완료 — 컨트롤 {p0}개':
        'Edge To Curve complete — {p0} controls',
    'Curve Width: 컨트롤을 먼저 선택해 주십시오.':
        'Curve Width: Please select a control first.',
    'Curve Width: 잠기거나 연결된 셰이프 {p0}개는 건너뜀 — {p1}':
        'Curve Width: skipped {p0} locked or connected shapes — {p1}',
    'Curve Width: 선택 아래에 커브가 없습니다.':
        'Curve Width: There are no curves under the selection.',
    'Edge To Curve: {p0} → {p1} (커브 {p2}개)':
        'Edge To Curve: {p0} → {p1} ({p2} curves)',
    'Edge To Curve: {p0} 실패 — {p1}':
        'Edge To Curve: {p0} failed — {p1}',
    '{p0} Roll Pipeline: 넘겨받은 축 {p1} 대신 {p2}의 판정 주축 {p3}를 롤 축으로 씀':
        "{p0} Roll Pipeline: using {p2}'s detected primary axis {p3} as the roll axis instead of the given axis {p1}",
    '   preferredAngle 초기화 — 값이 있던 조인트 {p0}개':
        '   preferredAngle reset — {p0} joints had values',
    'Finger Anim({p0}) {p1}: {p2} 마디 방향을 찾지 못해 X축을 마디 방향으로 가정':
        'Finger Anim({p0}) {p1}: could not find the segment direction of {p2}, assuming the X axis',
    'Finger Anim({p0}) {p1}: {p2}':
        'Finger Anim({p0}) {p1}: {p2}',
    '3ds Max Biped 1차: 이름 정리 {p0}개, 뿌리·끝마디 삭제 {p1}개 — ①② 다시 실행 후 일반화를 이어서 합니다':
        '3ds Max Biped step 1: renamed {p0}, removed {p1} root/end bones — re-running ①② and then continuing the normalization',
    # ── 피커용 빌드 내역(RISO Picker 연동, rig_GRP 속성) ──
    '피커용 빌드 내역: rig_GRP 속성 {p0}개 — 컨트롤 {p1}개(부위 {p2}개, Addbone 그룹 {p3}개), 기타 {p4}개':
        'Picker build info: {p0} rig_GRP attributes — {p1} controls ({p2} parts, {p3} Addbone groups), other {p4}',
    '피커용 빌드 내역: 규칙으로 구한 이름 중 장면에 없는 것 {p0}개 — {p1}':
        'Picker build info: {p0} names derived from the rules are not in the scene — {p1}',
    '피커용 빌드 내역 쓰기 실패: {p0}':
        'Failed to write the picker build info: {p0}',
    '피커용 Deform 내역: Head Lattice 컨트롤 {p0}개 기록':
        'Picker deform info: recorded {p0} Head Lattice controls',
    '피커용 Deform 내역 쓰기 실패: {p0}':
        'Failed to write the picker deform info: {p0}',
    # ── 업벡터(최상위 노드) ──
    '   업벡터 {p0}: root {p1} 고정 방향(Joint Orient, rotate 0)':
        '   Up axis {p0}: root {p1} fixed orientation (Joint Orient, rotate 0)',
    '   IK 본: root와 같은 자리·방향 {p0}개({p1}), 같은 방향 자손 {p2}개':
        '   IK bones: {p0} placed and oriented like root ({p1}), {p2} descendants with the same orientation',
    '최상위 노드의 업벡터. Z(Unreal)는 로컬 Z가 위(Rx −90), Y(Unity)는 회전 없음. ① 계층 검사가 만드는 널과 ③ 일반화의 root 조인트에 적용됩니다. 스켈레톤 분석 전에 정해 주십시오':
        'Up axis of the top node. Z (Unreal) puts local Z up (Rx −90); Y (Unity) has no rotation. Applied to the null made by ① Hierarchy Check and to the root joint in ③ normalization. Choose it before analyzing the skeleton',
    '최상위 노드':
        'Top node',
    '업벡터':
        'Up axis',
    'Z — Unreal':
        'Z — Unreal',
    'Y — Unity':
        'Y — Unity',
    '업벡터 {p0}: 최상위 널 {p1}을 만들었습니다':
        'Up axis {p0}: created the top null {p1}',
    '업벡터 설정을 바꿨습니다 — 이미 분석한 결과엔 반영되지 않습니다. ① 계층 검사부터 다시 해 주십시오':
        'Up axis changed — not applied to the existing analysis. Please run ① Hierarchy Check again',
    '업벡터 {p0}: 최상위가 조인트({p1})입니다 — ③ 일반화에서 root 조인트에 적용됩니다':
        'Up axis {p0}: the top is a joint ({p1}) — it is applied to the root joint in ③ normalization',
    '업벡터: 기존 최상위 노드 {p0}의 업벡터가 {p1}입니다(선택 {p2}). 기존 노드는 바꾸지 않습니다':
        'Up axis: the existing top node {p0} has up axis {p1} (selected {p2}). Existing nodes are not changed',
    '그 밖':
        'other',
    '업벡터·IK 본 정리 실패: {p0}':
        'Failed to set the up axis / IK bones: {p0}',
    # ── 설명서 '지원하는 스켈레톤' ──
    '지원하는 스켈레톤':
        'Supported skeletons',
    '추천 네이밍':
        'Recommended naming',
    '관절 네이밍':
        'Joint naming',
    '세그먼트 네이밍':
        'Segment naming',
    'spine 3개 (Only FK)':
        'spine ×3 (Only FK)',
    'spine 5개 (IK+FK)':
        'spine ×5 (IK+FK)',
    '표기':
        'Case',
    '손가락 5개':
        '5 fingers',
    '컨트롤 생성':
        'Controls built',
    '조건부':
        'Conditional',
    '제외·특수 처리':
        'Excluded · special',
    'FK만 (spine 5개 미만)':
        'FK only (fewer than 5 spine)',
    'Ball — 없어도 됨':
        'Ball — optional',
    'Toe — 필수 · ball이 없으면 Ball':
        'Toe — required · acts as Ball when there is no ball',
    '끝 본 — 분석 제외':
        'End bone — excluded from analysis',
    '언리얼 IK 본 — 분석 제외':
        'Unreal IK bone — excluded from analysis',
    'root 자리·방향으로 정렬':
        'Aligned to root position and orientation',
    '팔 FK · IK':
        'Arm FK · IK',
    '다리 FK · IK':
        'Leg FK · IK',
    '(최상위 널)':
        '(top null)',
    'Root (최상위 널)':
        'Root (top null)',
    '그림을 불러오지 못했습니다: {p0}':
        'Could not load the figure: {p0}',
    '네이밍':
        'Naming',
    '{p0} 위 마디 트위스트({p1}): {p2}.rotate{p3} × {p4:+.0f} × IKFK → {p5}.rotate{p6} (아래 마디 영향 없음)':
        '{p0} upper twist ({p1}): {p2}.rotate{p3} × {p4:+.0f} × IKFK → {p5}.rotate{p6} (no influence from the lower segment)',
    '{p0} 위 마디 트위스트({p1}): 중간 IK 컨트롤·IKFK가 없어 롤 전달 없이 위 마디만 따름':
        '{p0} upper twist ({p1}): no mid IK control / IKFK, so it only follows the upper segment (no roll)',
    # ── Tripo 플랫폼 이름(ActorCore·VRM·Unity) ──
    '플랫폼 이름 정리: {p0}이 이미 있어 {p1}은 그대로 둡니다':
        'Platform names: {p0} already exists, so {p1} was left as is',
    '{p0} 스켈레톤으로 감지 — {p1}개 본 이름을 RISO 이름으로 정리했습니다':
        'Detected a {p0} skeleton — renamed {p1} bones to RISO names',
    '{p0}에 웨이트가 있어 root 본을 원점으로 옮기지 않았습니다':
        '{p0} has weights, so the root bone was not moved to the origin',
    'root 본을 원점(바닥)으로 옮겼습니다 (원래 위치 {p1})':
        'Moved the root bone to the origin (floor) (was at {p1})',
    '트위스트 보조 — 컨트롤 없이 부모를 따라감':
        'Twist helper — follows its parent with no control',
    'root 본 추가: 장면에 root가 이미 있어 만들지 않았습니다':
        'Add root bone: a node named root already exists in the scene, so none was created',
    "root 본 추가: 골반이 최상위 본이라 원점에 웨이트 없는 '{p0}' 본을 만들고 {p1}개 본을 그 아래로 옮겼습니다":
        "Root bone added: the pelvis was a top-level bone, so an unweighted '{p0}' bone was created at the origin and {p1} bones were moved under it",
    # ── 언리얼 컨트롤릭 내보내기 (Plugin Setting) ──
    '언리얼 컨트롤릭':
        'Unreal Control Rig',
    '빌드한 리그를 언리얼 컨트롤릭 빌드 스크립트(.py) 하나로 내보냅니다.':
        'Exports the built rig as a single Unreal Control Rig build script (.py).',
    '저장 폴더':
        'Save folder',
    '찾아보기':
        'Browse',
    '파일 이름':
        'File name',
    '내보낸 뒤 폴더 열기':
        'Open the folder after export',
    '언리얼 컨트롤릭 내보내기':
        'Export Unreal Control Rig',
    'Ctrl Builder로 빌드한 리그를 읽어, 언리얼에서 그대로 실행하는 컨트롤릭 빌드 스크립트 하나로 저장합니다. 언리얼에서 SkeletalMesh를 선택한 뒤 툴 › Python 스크립트 실행으로 이 파일을 엽니다. 언어는 지금 RISO 언어를 따르며 언리얼 빌드 로그도 같은 언어로 나옵니다':
        'Reads the rig built with Ctrl Builder and saves it as a single Control Rig build script that runs as is in Unreal. In Unreal, select the SkeletalMesh and open this file with Tools › Execute Python Script. It uses the current RISO language, and the Unreal build log uses the same language',
    '언리얼에서 SkeletalMesh를 선택한 뒤 툴 › Python 스크립트 실행으로 이 파일을 엽니다.':
        'In Unreal, select the SkeletalMesh and open this file with Tools › Execute Python Script.',
    '씬에 빌드한 RISO 리그가 없습니다. Ctrl Builder에서 리그를 먼저 빌드해 주십시오.':
        'There is no built RISO rig in the scene. Please build the rig in Ctrl Builder first.',
    '저장 폴더가 없습니다: {p0}':
        'The save folder does not exist: {p0}',
    '파일 이름에는 폴더를 넣을 수 없습니다: {p0}':
        'The file name cannot include a folder: {p0}',
    '같은 이름의 파일이 있습니다. 덮어쓸까요?\n{p0}':
        'A file with the same name exists. Overwrite it?\n{p0}',
    '언리얼 컨트롤릭 내보내기 실패: {p0}':
        'Unreal Control Rig export failed: {p0}',
    '언리얼 컨트롤릭 빌드 스크립트를 저장했습니다: {p0}':
        'Saved the Unreal Control Rig build script: {p0}',
    # ── 스파인 받는 로케이터(Prt_loc) ──
    'Spine Prt_loc: {p0}의 받는 로케이터가 없어 건너뜀':
        'Spine Prt_loc: {p0} has no receiving locator; skipped',
    'Spine FK-Only: {p0} → {p1} → {p2} point·orient 연결':
        'Spine FK-Only: {p0} → {p1} → {p2} point·orient connected',
    'Spine Prt_loc: 받는 로케이터 {p0}개':
        'Spine Prt_loc: {p0} receiving locators',
    # ── 넥·헤드 받는 로케이터(Prt_loc) ──
    'Head Prt: 스파인 마지막 마디 {p0} → {p1} 조준':
        'Head Prt: last spine segment {p0} → aims at {p1}',
    'Head Prt: 넥·헤드 받는 로케이터 {p0}개, 조준 널 {p1}개':
        'Head Prt: {p0} neck/head receiving locators, {p1} aim nulls',
    'Addbone 추종: {p0} 대신 원본 {p1}을 따라감(스파인 계열)':
        'Addbone follow: follows source {p1} instead of {p0} (spine family)',
    'Addbone 추종: {p0}의 원본을 찾지 못해 스킨 뼈를 그대로 따라감':
        'Addbone follow: source of {p0} not found; follows the skin bone',
    'Addbone 스파인 스트레치: {p0}의 FK 묶음이 없어 건너뜀':
        'Addbone spine stretch: skipped {p0} because its FK group is missing',
    'Addbone 스파인 스트레치: {p0} ← {p1}(원본 {p2}), 뼈 {p3}개 스케일 할당':
        'Addbone spine stretch: {p0} ← {p1} (source {p2}), scale assigned to {p3} bones',
    '엔진 내보내기':
        'Engine export',
    '리그 기준':
        'Rig base',
    # ── 게임 에셋(분석기) ──
    '프랍 {p0}개 조인트':
        'Prop, {p0} joints',
    '컨트롤 미지원(얼굴 등) — 뼈는 그대로 둡니다':
        'No controls (face etc.) — the bones are kept as they are',
    '게임 에셋 감지: {p0} — ① 정리를 시작합니다':
        'Game asset detected: {p0} — starting ① cleanup',
    '게임 에셋 정리: 애니메이션 커브 {p0}개 삭제':
        'Game asset cleanup: deleted {p0} animation curves',
    '게임 에셋 정리: 조인트 {p0}개를 바인드 포즈로 되돌렸습니다(지금 포즈를 바인드로 굳히지 않음)':
        'Game asset cleanup: returned {p0} joints to the bind pose (the current pose is not baked as the bind)',
    '게임 에셋 정리: 트랜스폼 {p0}개를 같은 자리의 조인트로 바꿨습니다({p1})':
        'Game asset cleanup: replaced {p0} transforms with joints in the same place ({p1})',
    '게임 에셋 정리: 웨이트 없는 노드 {p0}개 · 감싸는 노드 {p1}개 삭제(얼굴 · 몸 · 프랍은 유지)':
        'Game asset cleanup: deleted {p0} unweighted nodes and {p1} wrapper nodes (face, body and props kept)',
    "게임 에셋 정리: 원점에 웨이트 없는 'root' 조인트를 만들었습니다":
        "Game asset cleanup: created an unweighted 'root' joint at the origin",
    '게임 에셋 정리: 지운 노드에 달려 있던 메쉬를 밖으로 옮겼습니다(스킨 메쉬는 월드, 붙은 메쉬는 남는 조상)':
        'Game asset cleanup: moved meshes off the deleted nodes (skinned meshes to the world, attached meshes to the nearest remaining ancestor)',
    "게임 에셋 이름 정리: 뼈와 이름이 겹쳐 메쉬 '{p0}'의 이름을 '{p1}'로 바꿨습니다":
        "Game asset renaming: mesh '{p0}' was renamed to '{p1}' because a bone uses the same name",
    "게임 에셋 이름 정리: '{p0}'이 이미 있어 '{p1}'은 그대로 둡니다":
        "Game asset renaming: '{p0}' already exists, so '{p1}' keeps its name",
    '게임 에셋 이름 정리: {p0}개 → RISO 이름(몸 · 손가락 · 트위스트 · 보조 뼈)':
        'Game asset renaming: {p0} → RISO names (body, fingers, twist, helper bones)',
    '게임 에셋 정리: Biped 뿌리 · 끝마디 {p0}개 삭제(_end · 자식 · 웨이트 없음)':
        'Game asset cleanup: deleted {p0} Biped roots and end bones (_end, no children, no weights)',
    '게임 에셋 ① 정리 완료 — {p0}개 조인트, Root: {p1}':
        'Game asset ① cleanup done — {p0} joints, Root: {p1}',
    "게임 에셋 정리: 맨 위 '{p0}'(스케일 {p1:g})을 지우고 root를 맨 위로 — 조인트 스케일 1(cm), 스킨 영향 {p2}개 bindPreMatrix 갱신, 메쉬 정점 어긋남 최대 {p3:.5f}":
        "Game asset cleanup: removed the top node '{p0}' (scale {p1:g}) and put root on top — joint scale 1 (cm), bindPreMatrix updated for {p2} skin influences, max mesh vertex offset {p3:.5f}",
    '메쉬가 {p0:.4f}만큼 어긋났습니다 — 이 캐릭터는 알려 주십시오.':
        'The mesh moved by {p0:.4f} — please report this character.',
    '게임 에셋 정리: ① 전체(바인드 복귀 뒤 ~ 끝) 메쉬 정점 어긋남 최대 {p0:.5f}':
        'Game asset cleanup: max mesh vertex offset across all of ① (after the bind return to the end) {p0:.5f}',
    '메쉬 {p0}개의 월드 위치 · 크기를 되돌리지 못했습니다: {p1}':
        'Could not restore the world position and size of {p0} meshes: {p1}',
    '건너뜀: 프랍 {p0} — 뼈를 찾지 못했습니다':
        'Skipped: prop {p0} — its bones were not found',
    '프랍 {p0}: 원래 부모를 찾지 못해 따라가기 연결을 건너뜁니다':
        'Prop {p0}: original parent not found, skipping the follow connection',
    '빌드: 프랍 {p0} ({p1}개 FK)':
        'Build: prop {p0} ({p1} FK)',
    'Prop  ({p0}개)':
        'Prop  ({p0})',
    '이 스켈레톤에서 {p0} 정리를 할 수 없습니다 — 게임 선택을 확인해 주십시오.':
        'This skeleton cannot be cleaned up as {p0} — please check the game selection.',
    '①이 이 게임의 규칙으로 정리했습니다.':
        "① has already cleaned this up with this game's rules.",
    '어느 게임의 에셋인지 골라 주십시오. ③을 누르면 이 게임의 규칙으로 정리부터 합니다.':
        "Choose which game the asset is from. Pressing ③ first cleans it up with that game's rules.",
    '이름으로 감지':
        'Detected by name',
    '직접 선택':
        'Chosen manually',
}
