# -*- coding: utf-8 -*-
"""기본 배경을 그리기 위한 기준 SVG (순수 Python).

SVG 좌표 = 피커 장면 좌표(1단위 = 피커 1단위). viewBox를 바꾸지 않고 그려야 버튼과 맞습니다.
레이어(위에서 아래로): guide_anchors · guide_buttons · draw_here(여기에 그림) · silhouette_current.
가이드 레이어는 그린 뒤 지우거나 숨기고 저장하면 됩니다.
"""
from __future__ import absolute_import

from xml.sax.saxutils import escape

from . import template

MARGIN = 24.0


def _bounds(doc, page_index):
    page = doc.pages[page_index]
    xs, ys = [], []
    for i in page.items:
        xs += [i.pos[0], i.pos[0] + i.size[0]]
        ys += [i.pos[1], i.pos[1] + i.size[1]]
    for sh in page.background:
        if sh.get("type") == "circle":
            (x, y), r = sh["c"], sh["r"]
            xs += [x - r, x + r]
            ys += [y - r, y + r]
        elif sh.get("type") == "line":
            w = sh.get("width", 0) / 2.0
            for x, y in (sh["p1"], sh["p2"]):
                xs += [x - w, x + w]
                ys += [y - w, y + w]
        elif sh.get("type") in ("rect", "svg"):
            x, y, w, h = sh["rect"]
            xs += [x, x + w]
            ys += [y, y + h]
    return min(xs) - MARGIN, min(ys) - MARGIN, max(xs) + MARGIN, max(ys) + MARGIN


def _n(v):
    return ("%.2f" % v).rstrip("0").rstrip(".")


def reference_svg(doc, page_index=0):
    page = doc.pages[page_index]
    x0, y0, x1, y1 = _bounds(doc, page_index)
    w, h = x1 - x0, y1 - y0
    out = []
    add = out.append
    add('<?xml version="1.0" encoding="UTF-8"?>')
    add('<!-- RISO Picker body reference | layout %s | 1 unit = 1 picker unit | keep the viewBox unchanged -->'
        % escape(str(doc.extra.get("riso", {}).get("layout", template.LAYOUT))))
    add('<svg xmlns="http://www.w3.org/2000/svg" '
        'xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" '
        'width="%s" height="%s" viewBox="%s %s %s %s">' % (_n(w * 2), _n(h * 2), _n(x0), _n(y0), _n(w), _n(h)))
    add('<rect x="%s" y="%s" width="%s" height="%s" fill="#2B2B2B"/>' % (_n(x0), _n(y0), _n(w), _n(h)))

    add('<g id="silhouette_current" inkscape:groupmode="layer" inkscape:label="silhouette_current" '
        'fill="#A0A0A0" fill-opacity="0.23" stroke="#A0A0A0" stroke-opacity="0.23" stroke-linecap="round">')
    for sh in page.background:
        t = sh.get("type")
        if t == "circle":
            add('  <circle cx="%s" cy="%s" r="%s" stroke="none"/>' % (_n(sh["c"][0]), _n(sh["c"][1]), _n(sh["r"])))
        elif t == "rect":
            x, y, rw, rh = sh["rect"]
            rad = sh.get("radius", 0)
            add('  <rect x="%s" y="%s" width="%s" height="%s" rx="%s" stroke="none"/>'
                % (_n(x), _n(y), _n(rw), _n(rh), _n(rad)))
        elif t == "line":
            add('  <line x1="%s" y1="%s" x2="%s" y2="%s" stroke-width="%s" fill="none"/>'
                % (_n(sh["p1"][0]), _n(sh["p1"][1]), _n(sh["p2"][0]), _n(sh["p2"][1]), _n(sh.get("width", 1))))
    add('</g>')

    add('<g id="draw_here" inkscape:groupmode="layer" inkscape:label="draw_here"></g>')

    add('<g id="guide_buttons" inkscape:groupmode="layer" inkscape:label="guide_buttons" '
        'fill="none" stroke-width="0.6" font-family="sans-serif" font-size="6">')
    for i in page.items:
        x, y = i.pos
        bw, bh = i.size
        c = escape(i.color)
        if i.shape == "circle":
            add('  <circle cx="%s" cy="%s" r="%s" stroke="%s"/>' % (_n(x + bw / 2), _n(y + bh / 2), _n(min(bw, bh) / 2), c))
        else:
            add('  <rect x="%s" y="%s" width="%s" height="%s" rx="2" stroke="%s"/>' % (_n(x), _n(y), _n(bw), _n(bh), c))
        if i.label and bh >= 11:
            add('  <text x="%s" y="%s" text-anchor="middle" fill="%s" stroke="none">%s</text>'
                % (_n(x + bw / 2), _n(y + bh / 2 + 2), c, escape(i.label)))
    add('</g>')

    add('<g id="guide_anchors" inkscape:groupmode="layer" inkscape:label="guide_anchors" '
        'stroke="#FF3B8B" stroke-width="0.6" font-family="sans-serif" font-size="5" fill="#FF3B8B">')
    for name, (px, py) in sorted(template.skeleton_points().items()):
        add('  <line x1="%s" y1="%s" x2="%s" y2="%s"/>' % (_n(px - 4), _n(py), _n(px + 4), _n(py)))
        add('  <line x1="%s" y1="%s" x2="%s" y2="%s"/>' % (_n(px), _n(py - 4), _n(px), _n(py + 4)))
        add('  <text x="%s" y="%s" stroke="none">%s</text>' % (_n(px + 5), _n(py - 3), escape(name)))
    add('</g>')
    add('</svg>')
    return "\n".join(out) + "\n"
