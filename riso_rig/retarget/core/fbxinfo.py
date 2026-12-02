# -*- coding: utf-8 -*-
"""core/fbxinfo.py — FBX 파일을 가져오기 전에 프레임 속도만 읽는다(순수 Python, Maya·FBX SDK 없이).

가져오기 전에 장면 FPS를 맞춰 두면 FBX 플러그인의 "Frame rate mismatch" 경고가 뜨지 않고,
키도 처음부터 정수 프레임에 놓인다.

읽는 곳: GlobalSettings → Properties70 → P "TimeMode"(enum), 필요하면 P "CustomFrameRate"(double).
· 이진 FBX(7.x): 노드 레코드를 따라가되 GlobalSettings 밖의 노드는 끝 위치로 건너뛴다(빠름).
· ASCII FBX: 정규식으로 찾는다.
읽지 못하면 None — 호출하는 쪽은 가져온 뒤 키 간격으로 다시 확인한다.
"""

import re
import struct

_MAGIC = b"Kaydara FBX Binary  \x00"

# FbxTime::EMode → fps (eCustom=14는 CustomFrameRate 사용)
TIME_MODE_FPS = {
    1: 120.0, 2: 100.0, 3: 60.0, 4: 50.0, 5: 48.0, 6: 30.0, 7: 30.0, 8: 29.97, 9: 29.97,
    10: 25.0, 11: 24.0, 12: 1000.0, 13: 23.976, 15: 96.0, 16: 72.0, 17: 59.94, 18: 119.88,
}
_CUSTOM = 14

_SCALAR = {b"Y": "<h", b"C": "<B", b"I": "<i", b"F": "<f", b"D": "<d", b"L": "<q"}
_ARRAY = (b"f", b"d", b"l", b"i", b"b")


def _read_props(data, pos, count):
    """속성 count개를 읽어 (값 목록, 다음 위치). 배열은 건너뛴다(값 None)."""
    vals = []
    for _ in range(count):
        t = data[pos:pos + 1]
        pos += 1
        if t in _SCALAR:
            fmt = _SCALAR[t]
            n = struct.calcsize(fmt)
            vals.append(struct.unpack_from(fmt, data, pos)[0])
            pos += n
        elif t in (b"S", b"R"):
            n = struct.unpack_from("<I", data, pos)[0]
            pos += 4
            vals.append(data[pos:pos + n])
            pos += n
        elif t in _ARRAY:
            _alen, _enc, clen = struct.unpack_from("<III", data, pos)
            pos += 12 + clen
            vals.append(None)
        else:
            raise ValueError("unknown FBX property type {!r}".format(t))
    return vals, pos


def _node_header(data, pos, wide):
    if wide:
        end, nprops, plen = struct.unpack_from("<QQQ", data, pos)
        pos += 24
    else:
        end, nprops, plen = struct.unpack_from("<III", data, pos)
        pos += 12
    nlen = data[pos]
    name = data[pos + 1:pos + 1 + nlen]
    return end, nprops, plen, name, pos + 1 + nlen


def _children(data, pos, end, wide):
    """[pos, end) 안의 자식 노드들을 (이름, 속성 시작, 속성 수, 속성 길이, 끝) 으로."""
    null = 25 if wide else 13
    while pos < end - null + 1:
        nend, nprops, plen, name, ppos = _node_header(data, pos, wide)
        if nend == 0:
            break
        yield name, ppos, nprops, plen, nend
        pos = nend


def _binary_fps(data):
    version = struct.unpack_from("<I", data, 23)[0]
    wide = version >= 7500
    for name, ppos, _n, plen, nend in _children(data, 27, len(data), wide):
        if name != b"GlobalSettings":
            continue
        for cname, cppos, _cn, cplen, cend in _children(data, ppos + plen, nend, wide):
            if cname != b"Properties70":
                continue
            mode, custom = None, None
            for pname, pp, pn, _pl, _pe in _children(data, cppos + cplen, cend, wide):
                if pname != b"P":
                    continue
                vals, _ = _read_props(data, pp, pn)
                if vals and vals[0] == b"TimeMode":
                    mode = vals[-1]
                elif vals and vals[0] == b"CustomFrameRate":
                    custom = vals[-1]
            return _to_fps(mode, custom)
    return None


def _ascii_fps(text):
    m = re.search(r'P:\s*"TimeMode"\s*,\s*"[^"]*"\s*,\s*"[^"]*"\s*,\s*"[^"]*"\s*,\s*(-?\d+)', text)
    c = re.search(r'P:\s*"CustomFrameRate"\s*,\s*"[^"]*"\s*,\s*"[^"]*"\s*,\s*"[^"]*"\s*,\s*([-\d.eE+]+)', text)
    return _to_fps(int(m.group(1)) if m else None, float(c.group(1)) if c else None)


def _to_fps(mode, custom):
    if mode == _CUSTOM and custom and custom > 0:
        return float(custom)
    return TIME_MODE_FPS.get(mode)


def fbx_frame_rate(path):
    """FBX 파일의 프레임 속도(fps). 읽지 못하면 None."""
    try:
        with open(path, "rb") as f:
            data = f.read()
        if data[:21] == _MAGIC:
            return _binary_fps(data)
        return _ascii_fps(data.decode("utf-8", "ignore"))
    except Exception:  # noqa: BLE001 — 읽기 실패는 None(가져온 뒤 키 간격으로 다시 확인)
        return None
