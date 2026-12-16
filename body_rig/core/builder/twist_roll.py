# -*- coding: utf-8 -*-
"""위 마디 트위스트 기준(Sub_1) — 아래 마디 영향 없이, 중간 IK 컨트롤의 롤만 더한다.

예전 구조: Sub_1 SC 핸들이 아래 마디(또는 롤 뺀 조준 널)를 parentConstraint로 따라가, 아래 마디의
굽힘·롤이 위 마디 트위스트로 샜다(chisa 측정 — 아래팔 경첩 90° → −10.9°, 다른 굽힘 90° → −20.6°,
아래 마디 롤 90° → +88.8°). Blender판 1.5.3과 같은 방식으로 고친다:
  · Sub_1 뿌리의 회전 = 위 마디(이미 걸린 parentConstraint) — SC 핸들을 만들지 않는다.
  · 의도하던 '중간 IK 컨트롤 롤 → 위 마디 트위스트'는 Sub_1 뿌리 밑 twistRoll 널에서
    롤 채널 × 부호 × IKFK(IK일 때만)로 더한다. 트위스트 prtLocal·Addbone 따라가기는 이 널을 따른다.
롤 채널은 빌드 때 축으로 고른다(팔은 뼈 방향 배치라 보통 rX, 다리는 월드 정렬이라 보통 rY).
"""
from __future__ import absolute_import


def roll_channel(ctrl_rows, sub_rows, direction):
    """중간 IK 컨트롤의 어느 회전 채널이 위 마디 축 둘레 롤인지와, twistRoll 널의 어느 채널에 넣을지.

    ctrl_rows · sub_rows: 월드 회전(행 = 로컬 X·Y·Z 축), direction: 위 마디 → 아래 마디 월드 방향(단위).
    → (컨트롤 채널 번호, 널 채널 번호, 부호). 널.rotate[널] = 컨트롤.rotate[컨트롤] × 부호 × IKFK
    — 컨트롤 축이 위 마디 방향과 반대면(다리) 부호가 −라서, 채널을 돌린 방향대로 위 마디가 물리적으로 돈다."""
    def best(rows):
        dots = [sum(rows[i][j] * direction[j] for j in range(3)) for i in range(3)]
        i = max(range(3), key=lambda k: abs(dots[k]))
        return i, (1.0 if dots[i] >= 0 else -1.0)
    ci, cs = best(ctrl_rows)
    ni, ns = best(sub_rows)
    return ci, ni, cs * ns
