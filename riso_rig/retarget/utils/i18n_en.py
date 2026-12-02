# -*- coding: utf-8 -*-
"""utils/i18n_en.py — English 번역표. 열쇠는 코드의 한국어 문장 그대로({p0} 자리표시·줄바꿈 개수 동일).
AI 번역을 일부 사용했다(설명서 다국어 지원 항목에 고지). 용어는 RISO Rig 번역표를 따른다.
"""

STRINGS = {
    '리타겟 자세 맞춤 후 남은 차이: 최대 {p0:.1f}°({p1})':
        'Retarget remaining difference after pose matching: max {p0:.1f}° ({p1})',
    '리타겟: 자세를 맞춘 뒤에도 차이가 큽니다. 뼈 이름이나 계층이 예상과 다를 수 있습니다. 로그를 붙여 주십시오.':
        'Retarget: The difference is still large after pose matching. Joint names or the hierarchy may differ from what was expected. Please share the log.',
    '리타겟: FBX에 애니메이션 키가 없습니다.':
        'Retarget: The FBX has no animation keys.',
    '리타겟 시간: {p0} {p1:.2f}초':
        'Retarget time: {p0} {p1:.2f}s',
    '리타겟: FBX 파일을 선택해 주십시오.':
        'Retarget: Please select an FBX file.',
    '리타겟: 장면 FPS {p0} — FBX와 같습니다':
        'Retarget: Scene FPS {p0} — same as the FBX',
    '리타겟: 장면 FPS를 FBX에 맞췄습니다: {p0} → {p1}fps. 이 설정은 매핑 확인 뒤에도 유지됩니다.':
        'Retarget: Matched the scene FPS to the FBX: {p0} → {p1}fps. This setting is kept even after Check Mapping.',
    'FBX 가져오기':
        'FBX import',
    '리타겟 소스: 조인트 {p0}개, 프레임 {p1}~{p2}':
        'Retarget source: {p0} joints, frames {p1}–{p2}',
    '리타겟 COG: {p0}':
        'Retarget COG: {p0}',
    'COG 뼈 {p0}':
        'COG joint {p0}',
    'COG 뼈 없음 — {p0} 위치의 COG 컨트롤이 {p0}를 움직입니다':
        'No COG joint — the COG control at {p0} moves {p0}',
    '리타겟: 짝지은 컨트롤이 없습니다.':
        'Retarget: No controls were paired.',
    '리타겟 매핑: {p0}쌍':
        'Retarget mapping: pairs {p0}',
    "리타겟: 대상 채널 {p0}개에 이미 키가 있습니다. '컨트롤에 있는 기존 키 지우기'를 켜거나 키를 정리해 주십시오.":
        "Retarget: {p0} target channels already have keys. Turn on 'Clear existing keys on controls' or clean up the keys.",
    '리타겟: 기존 키를 지웠습니다(채널 {p0}개)':
        'Retarget: Cleared existing keys ({p0} channels)',
    '리타겟: IKFK {p0}개를 FK(0)로 두었습니다':
        'Retarget: Set {p0} IKFK attributes to FK (0)',
    '리타겟 다리 길이 비율: {p0:.3f}':
        'Retarget leg length ratio: {p0:.3f}',
    '리타겟 접지 보정: {p0:+.2f} (소스 발목 최저 {p1:.2f} → 타깃 발목 {p2:.2f}, 장면 단위)':
        'Retarget ground correction: {p0:+.2f} (lowest source ankle {p1:.2f} → target ankle {p2:.2f}, scene units)',
    "리타겟: 접지 보정량이 다리 길이의 {p0:.0f}%입니다. 발이 땅에 닿지 않는 애니메이션이면 '발 접지 높이 보정'을 꺼 주십시오.":
        "Retarget: The ground correction is {p0:.0f}% of the leg length. If the feet do not touch the ground in this animation, turn off 'Foot ground height correction'.",
    '리타겟 접지 보정: 소스·타깃 발목을 찾지 못해 건너뜁니다':
        'Retarget ground correction: skipped — source/target ankles not found',
    '매핑·자세 맞춤':
        'mapping & pose matching',
    '리타겟: 매핑 확인만 했습니다(굽지 않음). 장면은 원래대로 둡니다(FPS·다리 Stretch 설정 제외).':
        'Retarget: Only checked the mapping (nothing baked). The scene is left as it was (except the FPS and leg Stretch settings).',
    '리타겟 오차: 최대 {p0:.1f}°({p1}), 10° 초과 {p2}개':
        'Retarget error: max {p0:.1f}° ({p1}), {p2} over 10°',
    'FK·COG 굽기':
        'FK/COG bake',
    'IK 굽기':
        'IK bake',
    '리타겟 완료: FK·COG 컨트롤 {p0}개, IK 팔다리 {p1}개, 채널 {p2}개, 프레임 {p3}~{p4}':
        'Retarget done: {p0} FK/COG controls, {p1} IK limbs, {p2} channels, frames {p3}–{p4}',
    '리타겟: 예기치 못한 오류 — 아래 내용을 붙여 주십시오':
        'Retarget: Unexpected error — please share the details below',
    '리타겟: 기존 키를 지운 뒤 실패했습니다. Ctrl+Z로 되돌릴 수 있습니다.':
        'Retarget: Failed after clearing existing keys. You can undo with Ctrl+Z.',
    '정리':
        'cleanup',
    '리타겟 요약: 경고 {p0} · 오류 {p1}':
        'Retarget summary: warnings {p0} · errors {p1}',
    '리타겟: 장면 FPS 30 확인':
        'Retarget: Scene FPS is 30',
    '리타겟: 장면이 {p0}fps여서 30fps로 바꿨습니다(Mixamo 기준). 이 설정은 매핑 확인 뒤에도 유지됩니다.':
        'Retarget: The scene was {p0}fps, so it was changed to 30fps (Mixamo default). This setting is kept even after Check Mapping.',
    '리타겟: COG 컨트롤을 찾지 못했습니다(COG_CTRL / Pelvis_CTRL / Master 아래 root_CTRL). RISO Rig로 빌드한 리그인지, 네임스페이스가 맞는지 확인해 주십시오.':
        'Retarget: Could not find the COG control (COG_CTRL / Pelvis_CTRL / root_CTRL under Master). Please check that the rig was built with RISO Rig and that the namespace is correct.',
    '리타겟: Pelvis(Hips) 뼈가 없습니다. RISO Rig ①~③으로 정리한 리그인지 확인해 주십시오.':
        'Retarget: There is no Pelvis (Hips) joint. Please check that the rig has gone through RISO Rig steps ①–③.',
    '리타겟 대상: tier1 {p0}, COG {p1}, 엉덩이 뼈 {p2}':
        'Retarget target: tier1 {p0}, COG {p1}, hip joint {p2}',
    '리타겟: 장면 FPS를 {p0}로 바꾸지 못했습니다. 키가 소수 프레임에 놓일 수 있습니다.':
        'Retarget: Could not change the scene FPS to {p0}. Keys may land on fractional frames.',
    '리타겟: FBX에 조인트가 없습니다.':
        'Retarget: The FBX has no joints.',
    '리타겟: FBX에서 Mixamo Hips를 찾지 못했습니다. Mixamo에서 받은 FBX인지 확인해 주십시오.':
        'Retarget: Could not find the Mixamo Hips in the FBX. Please check that the FBX was downloaded from Mixamo.',
    '리타겟 {p0}: 회전 {p1} 잠금 해제':
        'Retarget {p0}: unlocked rotate {p1}',
    '리타겟 {p0}: 회전 {p1} 잠김 — 그 축은 옮기지 않습니다':
        'Retarget {p0}: rotate {p1} locked — those axes are not transferred',
    'Spine: 컨트롤 없음({p0}_FK_CTRL)':
        'Spine: no control ({p0}_FK_CTRL)',
    'Spine: 대상 스파인 뼈 없음(spine_01 …)':
        'Spine: no target spine joints (spine_01 …)',
    '{p0}: 대상 목 뼈 없음(head 위의 neck / neck_01 …)':
        '{p0}: no target neck joints (neck / neck_01 … above head)',
    '{p0}: 컨트롤 없음({p1}_CTRL)':
        '{p0}: no control ({p1}_CTRL)',
    '{p0}: 대상 뼈 {p1} 없음':
        '{p0}: target joint {p1} not found',
    '{p0}: 컨트롤 없음({p1}_FK_CTRL / {p1}_CTRL)':
        '{p0}: no control ({p1}_FK_CTRL / {p1}_CTRL)',
    '{p0}: {p1} 채널이 모두 잠김':
        '{p0}: all {p1} channels are locked',
    '리타겟 건너뜀 — {p0}':
        'Retarget skipped — {p0}',
    '리타겟 자세 맞춤: 스파인을 찾지 못해 건너뜁니다':
        'Retarget pose matching: spine not found, skipped',
    '리타겟 자세 맞춤 {p0}: {p1:.1f}° 보정':
        'Retarget pose matching {p0}: corrected {p1:.1f}°',
    '리타겟 자세 맞춤: 뼈 {p0}개 중 {p1}개 보정, 최대 {p2:.1f}°({p3})':
        'Retarget pose matching: corrected {p1} of {p0} joints, max {p2:.1f}° ({p3})',
    '리타겟 골반 맞춤: 허벅지 뼈를 찾지 못해 Pelvis 기준으로 둡니다':
        'Retarget pelvis matching: thigh joints not found, using the Pelvis as reference',
    '리타겟 골반 맞춤: 허벅지 중점 차이 {p0:.2f} (높이 {p1:+.2f}) — 장면 단위':
        'Retarget pelvis matching: thigh midpoint difference {p0:.2f} (height {p1:+.2f}) — scene units',
    '리타겟 공회전 정리 {p0}: {p1:+.0f}°':
        'Retarget extra-turn cleanup {p0}: {p1:+.0f}°',
    '리타겟 {p0}: 누적 회전 유지(최대 {p1:.0f}°) — 실제로 한 바퀴 이상 도는 동작으로 봅니다':
        'Retarget {p0}: accumulated rotation kept (max {p1:.0f}°) — treated as a real spin of one turn or more',
    '리타겟 공회전 정리: 곡선 {p0}개':
        'Retarget extra-turn cleanup: curves {p0}',
    '리타겟 IK {p0}: Stretch에 키가 있거나 잠겨 있어 그대로 둡니다({p1:g})':
        'Retarget IK {p0}: Stretch is keyed or locked, left as is ({p1:g})',
    '리타겟 IK {p0}: {p1}.Stretch {p2:g} → 1':
        'Retarget IK {p0}: {p1}.Stretch {p2:g} → 1',
    '리타겟 IK {p0}: 컨트롤을 찾지 못해 건너뜁니다({p1} / {p2})':
        'Retarget IK {p0}: controls not found, skipped ({p1} / {p2})',
    '리타겟 IK {p0}: {p1} 채널이 모두 잠겨 건너뜁니다':
        'Retarget IK {p0}: all {p1} channels are locked, skipped',
    '리타겟 IK {p0}: {p1} · {p2}':
        'Retarget IK {p0}: {p1} · {p2}',
    '리타겟 IK {p0}: {p1} 기준':
        'Retarget IK {p0}: based on {p1}',
    '소스 발 위치':
        'source foot position',
    'FK 결과':
        'FK result',
    '리타겟 발 고정 {p0}: 접지 구간 {p1}개, {p2}프레임 고정':
        'Retarget foot lock {p0}: {p1} contact segments, {p2} frames locked',
    '리타겟 IK {p0}: 굽기 완료 — 당김 제한 {p1}프레임(발 고정 중 {p2}), 최대 초과 {p3:.2f}(장면 단위), 고정 미끄러짐 {p4}프레임, 늘림 사용 {p5}프레임, 폴벡터 유지 {p6}프레임':
        'Retarget IK {p0}: bake done — reach-clamped {p1} frames ({p2} during foot lock), max overshoot {p3:.2f} (scene units), lock slides {p4} frames, stretch used {p5} frames, pole vector held {p6} frames',
    '리타겟 IKFK 기본값: {p0}':
        'Retarget IKFK defaults: {p0}',
    '리타겟 기준 자세: 자동 → {p0}':
        'Retarget rest pose: auto → {p0}',
    '바인드 포즈':
        'bind pose',
    '회전 0':
        'zero rotation',
    '리타겟 기준 자세: 바인드 포즈 복원 실패 — 회전 0으로 대신합니다':
        'Retarget rest pose: failed to restore the bind pose — using zero rotation instead',
    '리타겟: 팔다리 속성 {p0}개를 기본값으로 두었습니다(Stretch·Roll·Auto_Rotate 등)':
        'Retarget: Reset {p0} limb attributes to defaults (Stretch, Roll, Auto_Rotate, etc.)',
    '리타겟: 기본값이 아닌 컨트롤 {p0}개 — 바인드 자세가 아니면 결과가 어긋날 수 있습니다: {p1}':
        'Retarget: {p0} controls are not at default values — the result may be off if the rig is not in bind pose: {p1}',
    '설명서':
        'Manual',
    '눌러서 FBX 파일을 불러오십시오':
        'Click to load an FBX file',
    'Mixamo에서 받은 애니메이션 FBX. 칸이나 폴더 아이콘을 누르면 파일을 고를 수 있습니다.':
        'The animation FBX downloaded from Mixamo. Click the field or the folder icon to choose a file.',
    'FBX 파일 불러오기':
        'Load FBX file',
    '레퍼런스이거나 네임스페이스가 있을 때만 입력해 주십시오 (예: char:)':
        'Enter only for referenced rigs or rigs with a namespace (e.g. char:)',
    '리그 컨트롤 이름 앞에 붙은 네임스페이스를 콜론까지 포함해 입력합니다. 예: char:':
        'Enter the namespace in front of the rig control names, including the colon. e.g. char:',
    '매핑 확인':
        'Check Mapping',
    '굽지 않고 매핑과 자세만 확인한 뒤 장면을 원래대로 돌립니다.':
        'Checks only the mapping and pose without baking, then restores the scene.',
    '리타겟 실행':
        'Run Retarget',
    '실행 전에 장면을 저장해 주십시오.':
        'Please save the scene before running.',
    '항목을 누르면 문장에 나온 컨트롤·뼈 중 장면에 있는 것을 선택합니다.':
        'Click an item to select the controls or joints named in it that exist in the scene.',
    '소스':
        'Source',
    '컨트롤':
        'Control',
    '타깃 뼈':
        'Target Joint',
    '오차':
        'Error',
    '휴식 자세에서부터 소스 뼈가 돈 만큼 타깃 뼈도 돌았는지, 애니메이션 전체에서 가장 크게 어긋난 각도입니다(FK 기준). 2° 이하 초록, 10° 이하 노랑, 그 이상 빨강. 리타겟 실행 후에 표시됩니다.':
        'How far the target joint turned differently from the source joint since the rest pose — the largest angle over the whole animation (FK basis). Green up to 2°, yellow up to 10°, red above. Shown after Run Retarget.',
    '로그':
        'Log',
    '진단 로그 표시':
        'Show diagnostic logs',
    '매핑 목록, 뼈별 자세 맞춤 보정량 같은 자세한 로그도 보여 줍니다.':
        'Also shows detailed logs such as the mapping list and per-joint pose corrections.',
    '사전 설정':
        'Options',
    '컨트롤에 있는 기존 키 지우기':
        'Clear existing keys on controls',
    '리타겟할 컨트롤 채널에 이미 애니메이션 키가 있으면, 그 키를 지운 뒤 새로 굽습니다.':
        'If the target control channels already have animation keys, they are cleared before baking.',
    '끄면: 키가 하나라도 있으면 아무것도 바꾸지 않고 멈춥니다. 기존 애니메이션을 실수로 덮어쓰지 않게 하는 안전장치입니다.':
        'Off: If any keys exist, nothing is changed and the run stops. This is a safety net against overwriting existing animation by mistake.',
    '참고: 지운 키는 Ctrl+Z로 되돌릴 수 있습니다.':
        'Note: Cleared keys can be restored with Ctrl+Z.',
    'FK 컨트롤의 잠긴 회전 축 풀기':
        'Unlock locked rotate axes on FK controls',
    '팔꿈치·무릎처럼 한 축만 열려 있는(경첩) FK 컨트롤의 나머지 회전 축 잠금을 풀고, 세 축 모두에 키를 굽습니다.':
        'On FK controls with only one open axis (hinges such as elbows and knees), unlocks the other rotate axes and bakes keys on all three.',
    '왜: 모션캡처의 팔꿈치·무릎은 옆으로도 조금씩 비틀립니다. 잠긴 채로 구우면 그 움직임이 빠져 손·발 위치가 어긋납니다.':
        'Why: In motion capture, elbows and knees also twist slightly sideways. Baking with locked axes drops that motion, so hands and feet end up in the wrong place.',
    '끄면: 잠긴 축은 굽지 않습니다. 경첩 구조를 꼭 유지해야 할 때만 끄십시오.':
        'Off: Locked axes are not baked. Turn it off only when you must keep the hinge structure.',
    '참고: 푼 축은 리타겟 뒤에도 풀린 채로 남습니다.':
        'Note: Unlocked axes stay unlocked after the retarget.',
    '발 접지 높이 보정':
        'Foot ground height correction',
    '소스 캐릭터와 내 캐릭터의 발목 높이 차이만큼 몸 전체를 위아래로 옮겨, 디딘 발이 땅에 정확히 닿게 합니다. FK·IK 모두에 적용됩니다.':
        'Moves the whole body up or down by the difference in ankle height between the source character and your character, so planted feet touch the ground exactly. Applies to both FK and IK.',
    '기준: 애니메이션 전체에서 소스 발목이 가장 낮을 때를 땅을 디딘 순간으로 봅니다.':
        'Basis: The moment the source ankle is lowest in the whole animation is treated as the foot touching the ground.',
    '끄면: 점프·수영·매달리기처럼 발이 땅에 닿지 않는 동작에서는 기준이 틀어지므로 꺼 주십시오.':
        'Off: For motions where the feet do not touch the ground, such as jumping, swimming or hanging, the basis is wrong, so turn it off.',
    '팔다리 IK 굽기':
        'Bake limb IK',
    'FK를 굽은 뒤, 팔다리 IK 컨트롤(손·발 끝, 폴벡터)에도 프레임마다 키를 굽습니다. 다리는 소스 발 위치를, 팔은 FK 결과를 따라갑니다.':
        'After baking FK, also bakes keys every frame on the limb IK controls (hand/foot ends and pole vectors). Legs follow the source foot position; arms follow the FK result.',
    '효과: 애니메이터가 IKFK를 바꿔 가며 어느 쪽으로든 수정할 수 있습니다.':
        'Effect: Animators can switch IKFK and edit either way.',
    '끄면: FK에만 굽고 더 빨리 끝납니다. 아래 두 옵션(디딘 발 고정, 끝나면 다리를 IK로)도 함께 꺼집니다.':
        'Off: Bakes only FK and finishes faster. The two options below (Lock planted feet, Legs to IK when done) are turned off too.',
    '디딘 발 고정':
        'Lock planted feet',
    '발이 땅을 딛고 있는 구간을 스스로 찾아, 그동안 IK 발을 한 점에 고정합니다. 모션캡처에서 생기는 디딤 중 미끄러짐·떨림을 없앱니다.':
        'Finds the segments where a foot is planted and pins the IK foot to one point during them. Removes the sliding and jitter that motion capture produces while a foot is planted.',
    '판정: 발목이 땅 가까이에 있고 거의 움직이지 않을 때를 디딤으로 봅니다(장면 FPS에 맞춰 환산).':
        'Detection: A foot counts as planted when the ankle is near the ground and barely moving (scaled to the scene FPS).',
    '참고: 구간 앞뒤는 부드럽게 섞이고, 다리가 닿지 못하면 바닥 높이를 유지한 채 필요한 만큼만 미끄러지게 합니다.':
        'Note: The edges of each segment blend smoothly, and if the leg cannot reach, the foot slides only as much as needed while keeping its ground height.',
    '끝나면 다리를 IK로':
        'Legs to IK when done',
    '리타겟이 끝나면 다리의 IKFK를 IK(1)로, 팔은 FK(0)로 둡니다.':
        "When the retarget finishes, sets the legs' IKFK to IK (1) and the arms' to FK (0).",
    '왜: 다리는 발이 땅에 붙는 IK가, 팔은 휘두르는 동작이 자연스러운 FK가 수정하기 좋습니다.':
        'Why: Legs are easier to edit with IK, which keeps the feet on the ground, and arms with FK, which suits swinging motions.',
    '끄면: 다리도 FK(0)로 둡니다. 두 방식 모두 키는 구워져 있으므로 언제든 바꿀 수 있습니다.':
        'Off: Legs are also left in FK (0). Keys are baked for both, so you can switch at any time.',
    '컨트롤 공회전 정리':
        'Clean up extra turns on controls',
    '이 플러그인에서 말하는 공회전은, 자세는 같은데 회전 값만 360°의 배수만큼 더 돌아가 있는 상태입니다.':
        'An "extra turn" in this plugin means the pose is the same, but the rotation value has gone around by an extra multiple of 360°.',
    '예: 뼈는 9.6°인데 컨트롤 Rotate X는 369.6°. 화면의 자세는 똑같지만, 그래프 에디터에서 곡선 전체가 360 위에 떠 있어 클린업이 불편해집니다.':
        'Example: The joint is at 9.6° but the control Rotate X is 369.6°. The pose on screen is identical, but in the Graph Editor the whole curve floats above 360, which makes cleanup awkward.',
    '하는 일: 리타겟이 구운 컨트롤의 회전 곡선마다, 곡선 전체가 떠 있는 360°의 배수만 한 번에 내립니다(369.6° → 9.6°). 키 사이 간격은 그대로라 동작은 프레임 단위로 같습니다.':
        'What it does: For each rotation curve the retarget baked on a control, lowers only the whole multiple of 360° the curve is floating by, in one step (369.6° → 9.6°). The spacing between keys stays the same, so the motion is identical frame by frame.',
    '하지 않는 일: 실제로 몸이 한 바퀴 이상 도는 회전(예: 제자리 스핀)은 지우지 않고 시작 높이만 정리합니다. 프레임 사이에서 갑자기 튀는 값은 Euler 필터가 먼저 처리합니다.':
        'What it does not do: Real rotations where the body turns one full turn or more (such as a spin in place) are not removed; only their starting height is tidied. Sudden jumps between frames are handled first by the Euler filter.',
    '끄면: 구운 값을 그대로 둡니다.':
        'Off: Leaves the baked values as they are.',
    '타임라인 맞추기':
        'Fit timeline',
    'Maya 재생 구간(타임 슬라이더의 시작·끝)을 불러온 애니메이션 길이에 맞춥니다.':
        'Fits the Maya playback range (time slider start and end) to the length of the loaded animation.',
    '끄면: 지금 재생 구간을 그대로 둡니다.':
        'Off: Keeps the current playback range.',
    '리타겟 소스 남기기':
        'Keep retarget source',
    '리타겟이 끝난 뒤에도 불러온 소스 스켈레톤(지금은 Mixamo)을 장면에 남깁니다. 내 캐릭터와 겹쳐서 동작을 비교할 때 씁니다.':
        'Keeps the loaded source skeleton (currently Mixamo) in the scene after the retarget. Use it to compare the motion by overlaying it on your character.',
    '참고: 소스는 RISO_SRC 네임스페이스에 있으며, 확인이 끝나면 직접 지워 주십시오. 기본은 꺼짐(리타겟 뒤 자동 삭제)입니다.':
        'Note: The source is in the RISO_SRC namespace; please delete it yourself when you are done. Off by default (deleted automatically after the retarget).',
    '준비':
        'Prepare',
    '굽기 전에 장면과 컨트롤을 정리하는 옵션입니다.':
        'Options that tidy the scene and controls before baking.',
    '다리':
        'Legs',
    '발과 땅의 관계, IK 다리 처리에 관한 옵션입니다.':
        'Options for how the feet meet the ground and how IK legs are handled.',
    '마무리':
        'Finish',
    '굽기가 끝난 뒤 곡선과 장면을 정리하는 옵션입니다.':
        'Options that tidy the curves and scene after baking.',
    'Mixamo FBX 선택':
        'Select Mixamo FBX',
    '리타겟':
        'Retarget',
    '건너뜀 — ':
        'skipped — ',
    '확인할 항목 {p0}개 — 누르면 관련 컨트롤·뼈를 선택합니다':
        'Items to check: {p0} — click one to select the related controls/joints',
    '리타겟: 걸린 시간 {p0:.1f}초':
        'Retarget: took {p0:.1f}s',
    '경고':
        'Warning',
    '오류':
        'Error',
    '리타겟 배치 공간: {p0} — tier1·Sub를 옮겨도 결과가 따라갑니다':
        'Retarget placement space: {p0} — the result follows when tier1 or its Sub is moved',
    '리타겟: 컨트롤은 RISO 빌드 내역(rig_GRP)에서 찾습니다 — 속성 {p0}개':
        'Retarget: controls are taken from the RISO build info (rig_GRP) — {p0} attributes',
    '리타겟: RISO 빌드 내역(rig_GRP)이 없어 이름 규칙으로 컨트롤을 찾습니다(예전 빌드)':
        'Retarget: no RISO build info (rig_GRP), so controls are found by naming rules (older build)',
    # ── 루트 모션 · 리타겟 초기화 ──
    '몸통에 받기':
        'Body',
    '루트에 받기':
        'Root',
    '마스터에 받기':
        'Master',
    '현 위치':
        'Current position',
    '원점(월드 오리진)':
        'World Origin',
    '진행 방향 회전도 루트로 (Yaw)':
        'Heading rotation to root too (Yaw)',
    '받는 곳':
        'Receive on',
    '루트 기준 자리':
        'Root start point',
    '마스터 기준 자리':
        'Master start point',
    '리타겟 초기화':
        'Reset Retarget',
    '첫 리타겟 직전 상태로 되돌립니다(채널 {p0}개, 키 곡선 {p1}개).\n그 뒤에 넣은 키와 바꾼 값도 모두 사라집니다. 계속할까요?':
        'This returns the rig to its state just before the first retarget ({p0} channels, {p1} key curves).\nAny keys or values you changed after that will also be lost. Continue?',
    '이동과 방향 전환을 모두 COG가 받습니다. 루트(마스터) 컨트롤은 움직이지 않습니다.':
        'COG receives all movement and turning. The root (master) control does not move.',
    '엔진에서는 제자리에서 움직이는 애니메이션(In Place)처럼 root가 서 있고 골반이 이동합니다.':
        'In the engine, root stays in place and the pelvis moves, like an In Place animation.',
    '루트 컨트롤이 지금 있는 자리에서 출발해, 소스가 움직인 만큼만 더합니다. 배치해 둔 위치가 그대로 유지됩니다.':
        'The root control starts from where it is now and only adds the distance the source moves. Your placement is kept.',
    '첫 프레임에 루트를 월드 원점에 두고 출발합니다. 높이와 방향은 그대로 둡니다.':
        'The root starts at the world origin on the first frame. Height and facing are kept.',
    "참고: 배치해 둔 위치는 바뀌지만, '리타겟 초기화'로 되돌릴 수 있습니다.":
        "Note: your placement changes, but you can restore it with 'Reset Retarget'.",
    '소스가 몸을 돌려 방향을 바꾸면, 그 회전도 루트 컨트롤이 받습니다. Maya에서는 루트 컨트롤의 Rotate Y로 들어갑니다.':
        "When the source turns to change direction, the root control receives that rotation too. In Maya it goes into the root control's Rotate Y.",
    '엔진에서는 언리얼 rZ · 유니티 rY로 보입니다.':
        'In the engine it appears as rZ in Unreal · rY in Unity.',
    '끄면: 이동만 루트가 받고, 방향 전환은 COG에 남습니다.':
        'Off: The root receives only movement; turning stays on COG.',
    '첫 리타겟(매핑 확인 포함) 직전 상태로 되돌립니다. 여러 번 리타겟해도 첫 리타겟 직전으로 돌아갑니다.':
        'Returns to the state just before the first retarget (including Check Mapping). Even after several retargets, it goes back to just before the first one.',
    "되돌리는 것: 컨트롤 값·키·잠금, IKFK·Stretch, 장면 FPS·프레임 범위, '리타겟 소스 남기기'로 남은 소스.":
        "Restores: control values, keys and locks, IKFK and Stretch, scene FPS and frame range, and sources left by 'Keep retarget source'.",
    '저장본은 장면에 들어 있어, 장면을 저장하고 다시 열어도 쓸 수 있습니다. 리타겟한 적이 없으면 꺼져 있습니다.':
        'The saved state is stored in the scene, so it still works after you save and reopen the scene. The button is disabled if you have not retargeted yet.',
    '바닥면 이동을 루트(마스터) 컨트롤이 받고, COG에는 루트에서 본 움직임만 남깁니다. 엔진에서는 root 본이 이동합니다(루트 모션).':
        'The root (master) control receives movement along the ground, and COG keeps only the motion relative to the root. In the engine the root bone moves (root motion).',
    'Sub 컨트롤에는 키를 넣지 않습니다 — Sub로 잡아 둔 배치는 그대로 따라갑니다.':
        'No keys are set on the Sub control — placement made with Sub simply follows along.',
    '궤적: 소스에 루트 본이 있으면 그 궤적을 그대로, 없으면 골반 궤적을 앞뒤 0.2초 부드럽게 해서 씁니다. 높이는 COG에 남습니다.':
        'Path: if the source has a root bone, its path is used as is; otherwise the pelvis path is smoothed over 0.2 s on each side. Height stays on COG.',
    '리타겟 초기화: 채널 {p0}개를 첫 리타겟 직전으로 되돌렸습니다(건너뜀 {p1}개)':
        'Reset Retarget: restored {p0} channels to just before the first retarget ({p1} skipped)',
    '리타겟 초기화: 되돌리지 못했습니다 — Ctrl+Z로 되돌린 뒤 로그를 붙여 주십시오({p0})':
        'Reset Retarget: could not restore — press Ctrl+Z and please share the log ({p0})',
    '리타겟 루트 모션: 루트(마스터) 컨트롤이 없어 몸통에 받습니다':
        'Retarget root motion: no root (master) control, so the body receives it',
    '리타겟 루트 모션: {p0}의 이동 채널이 모두 잠겨 몸통에 받습니다':
        'Retarget root motion: all translate channels of {p0} are locked, so the body receives it',
    '리타겟 루트 모션: {p0}의 회전 채널이 잠겨 진행 방향 회전은 몸통에 남깁니다':
        'Retarget root motion: the rotate channels of {p0} are locked, so heading rotation stays on the body',
    "리타겟: 배치 컨트롤(tier1·Sub)에 키가 있어 소스가 그 움직임을 따라갑니다. 예전 루트 모션을 지우려면 '리타겟 초기화'를 쓰거나 키를 지워 주십시오.":
        "Retarget: the placement controls (tier1/Sub) have keys, so the source follows their motion. To remove an earlier root motion, use 'Reset Retarget' or delete the keys.",
    '리타겟 루트 모션: 기준 자리 = 원점 — {p0}를 월드 원점으로 옮겼습니다':
        'Retarget root motion: start = world origin — moved {p0} to the world origin',
    '리타겟 루트 모션: {p0}에 받음 — 끝 프레임 이동 {p1:.2f}(장면 단위), 회전 {p2:.1f}°':
        'Retarget root motion: received on {p0} — last-frame travel {p1:.2f} (scene units), turn {p2:.1f}°',
    '리타겟 루트 궤적: {p0}':
        'Retarget root path: {p0}',
    '루트 모션 굽기':
        'Root motion bake',
    "리타겟: 초기화용으로 지금 리그 상태를 저장했습니다('리타겟 초기화'로 되돌릴 수 있습니다)":
        "Retarget: saved the current rig state for reset (you can return to it with 'Reset Retarget')",
    '리타겟: 초기화용 저장에 실패했습니다 — 리타겟은 계속합니다({p0})':
        'Retarget: could not save the state for reset — the retarget continues ({p0})',
    '골반 {p0}, 스무딩 앞뒤 {p1}프레임':
        'pelvis {p0}, smoothing {p1} frames each side',
    '소스 루트 본 {p0}, 스무딩 없음':
        'source root bone {p0}, no smoothing',
    '루트 모션':
        'Root Motion',
    '진행 방향 회전도 마스터로 (Yaw)':
        'Heading rotation to master too (Yaw)',
}
