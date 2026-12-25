# The Recommendations shelf (Ian, 25 Dec 2026): films waiting to be watched. Exec'd at the end of tapes.py, same namespace:
#   python3 spinegen/tapes.py kwaidan-1964 ...
# Every title is lifted or cut off its poster unless the comment says otherwise. The tapes are sealed, so all are MINT:
# no rental wear, barcodes or rewind stickers, only a few round dots. No studio marks or typed labels; director lines come
# from the films' TMDB data.
# Boxes and crops are written in pixels as read off a 661 x 992 view of the poster: q() and p() turn them into fractions.
q = lambda x0, y0, x1, y1: (max(0, (x0 - 20) / 661), max(0, y0 / 992), min(1, (x1 - 20) / 661), min(1, y1 / 992))
p = lambda cx, cy, w, ar=1.0: ph((cx - 20) / 661, cy / 992, w / 661, ar)
G = lambda *c: ('grad', [(i / (len(c) - 1), x) for i, x in enumerate(c)])
K = lambda box, size, col, key=None, t=(70, 140), **k: L(box, size, col, mode='key', key=key or col, t=t, **k)
wh = lambda v: (lambda a: a.min(2) > v)
sat = lambda v: (lambda a: a.max(2) - a.min(2) > v)
lum_ = lambda a: a @ np.array([.3, .59, .11], np.float32)


def rec(id, bg, ink, title, photo, order='PTF', **k):
    if id not in FILMS: return  # taken off the list unwatched
    k.setdefault('fin', MINT)
    std(id, bg, ink, title, photo=photo, order=order, **k)


def inked(cut, col):
    """an LC cut printed in one colour"""
    def fn(rgb):
        c, al = cut(rgb); return np.full_like(c, col), al
    return fn


def arc_cut(p1, p2, p3, up, down, test, inward=False):
    """an LC cut for lettering set round a circle: p1, p2, p3 are points on its baseline, left to right (pixels as for q()),
    up / down how far the letters reach either side of it. The band is unrolled flat, then keyed by test.
    inward: the letters' tops point at the circle's centre (lettering along the bottom of a circle)."""
    def fn(_):
        cov = cv2.cvtColor(cv2.imread(CUR['cover']), cv2.COLOR_BGR2RGB); s = cov.shape[1] / 661
        (ax, ay), (bx, by), (cx, cy) = [((x - 20) * s, y * s) for x, y in (p1, p2, p3)]
        d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
        ox = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
        oy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
        R = np.hypot(ax - ox, ay - oy); an = np.unwrap([np.arctan2(y - oy, x - ox) for x, y in ((ax, ay), (bx, by), (cx, cy))])
        z = 4; n = int(abs(an[2] - an[0]) * R * z); hh = int((up + down) * s * z)
        th = np.linspace(an[0], an[2], n)[None, :]; v = np.linspace(up * s, -down * s, hh)[:, None]
        r = R - v if inward else R + v
        rgb = cv2.remap(cov, (ox + r * np.cos(th)).astype(np.float32), (oy + r * np.sin(th)).astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        return key_cut(test)(np.ascontiguousarray(rgb))
    return fn


def stack_cut(test, shear=0.0, gap=.14, last=1.0):
    """an LC cut for upright letters stacked down a slanted strip (House of Games): straightened by shear, then set side by side.
    gap may be a list, one per join."""
    def fn(rgb):
        h, w = rgb.shape[:2]; e = int(abs(shear) * w)
        M = np.float32([[1, 0, 0], [shear, 1, e if shear < 0 else 0]])
        r = cv2.warpAffine(rgb, M, (w, h + e), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        m = cv2.morphologyEx(test(r.astype(np.float32) / 255).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        n, lab, st, cen = cv2.connectedComponentsWithStats(m)
        js = sorted([j for j in range(1, n) if st[j, 4] > .12 * st[1:, 4].max() and st[j, 3] < .2 * h and st[j, 2] > .12 * w and cen[j][1] < last * h], key=lambda j: (round(cen[j][1] / (.05 * h)), cen[j][0]))
        H_ = max(st[j, 3] for j in js); gs = gap if isinstance(gap, list) else [gap] * len(js)
        gs = (gs + [gs[-1]] * len(js))[:len(js)]
        W_ = int(sum(st[j, 2] for j in js) + sum(gs) * H_) + 8 + len(js)
        oc = np.zeros((H_ + 8, W_, 3), np.uint8); oa = np.zeros((H_ + 8, W_), np.float32); x = 4
        for i, j in enumerate(js):
            sx, sy, sw, sh = st[j, :4]; y = 4 + H_ - sh
            oc[y:y + sh, x:x + sw] = r[sy:sy + sh, sx:sx + sw]; oa[y:y + sh, x:x + sw] = (lab[sy:sy + sh, sx:sx + sw] == j)
            x += int(sw + gs[i] * H_)
        return oc, _soft(oa, 1.4)
    return fn


# ---------------------------------------------------------------- Start here
rec('kwaidan-1964', G((150, 16, 2), (30, 4, 2), (4, 3, 4)), WHT, K(q(60, 222, 644, 580), 178, WHT, (255, 255, 255), (80, 160)), p(330, 790, 420, 1.05), pb=(255, 48, 0), ft='a')
rec('stalag-17-1953', G((238, 244, 238), (226, 236, 226), (176, 192, 176)), (214, 52, 26), K(q(102, 768, 610, 880), 104, (222, 58, 30), (226, 60, 32), (90, 150)), p(300, 370, 370, 1.15),
    'PTCF', credit=['A BILLY', 'WILDER FILM'], ft='b', fcol=(60, 50, 84))
rec('once-upon-a-time-in-the-west-1968', G((196, 116, 46), (110, 56, 22), (14, 9, 7)), WHT,
    [K([q(272, 730, 424, 781), q(236, 780, 384, 814), q(254, 814, 400, 860)], 66, WHT, (255, 255, 250), (90, 170), gapf=.3), K([q(401, 822, 443, 860), q(250, 860, 461, 919)], 72, WHT, (255, 255, 250), (90, 170), gapf=.25)],
    p(330, 235, 440, .95), pb=CRM, ft='c')
rec('the-friends-of-eddie-coyle-1973', ('bands', [(0, .265, (214, 22, 12)), (.265, 1, (222, 206, 62))]), (18, 15, 12),
    [K(q(88, 756, 612, 858), 74, (18, 15, 12), (12, 10, 8), (80, 160)), K(q(156, 868, 582, 977), 78, (18, 15, 12), (12, 10, 8), (80, 160))], p(330, 370, 470, 1.0), pb=(18, 15, 12), ft='d')
_r5 = lambda a: (a[..., 0] > .5) & (a[..., 1] < .35) & (a[..., 2] < .35)
rec('classe-tous-risques-1960', G((246, 246, 246), (238, 236, 236), (176, 172, 172)), (160, 24, 20), LC([q(40, 660, 506, 878)], 170, cuts=[comp_cut(_r5, rot=-9, minf=.02)]), p(575, 390, 180, 1.45), 'TPF', pb=(160, 24, 20), ft='e', fcol=(40, 36, 36))
rec('the-executioner-1963', G((254, 156, 138), (250, 146, 128), (206, 106, 92)), WHT, K([q(331, 74, 371, 96), q(112, 100, 591, 161)], 80, WHT, (255, 252, 250), (60, 110), gapf=.25), p(350, 440, 340, 1.3), pb=(20, 18, 18),
    order='PTCF', credit=['UNA PELÍCULA DE', 'LUIS GARCÍA BERLANGA'], ccol=(60, 20, 18), ft='a', fcol=(60, 20, 18))
_y7 = lambda a: (a[..., 0] > .86) & (a[..., 1] > .74) & (a[..., 2] < .72) & (a[..., 2] > .3)
rec('sweet-smell-of-success-1957', G((206, 24, 18), (70, 12, 16), (8, 18, 36)), (252, 222, 130),
    [LC([q(84, 82, 600, 196)], 90, cuts=[comp_cut(_y7, keep=lambda x, y: y < .72, minf=.05)]), LC([q(118, 172, 562, 292)], 90, cuts=[comp_cut(_y7, keep=lambda x, y: y > .3, minf=.05)])],
    p(490, 590, 260, 1.15), pb=(252, 222, 130), ft='b')
_rd = lambda a: (a[..., 0] > .55) & (a[..., 1] < .3) & (a[..., 2] < .28)
rec('le-doulos-1963', G((104, 86, 66), (44, 34, 26), (10, 8, 7)), (222, 40, 22), LC([q(134, 712, 662, 898)], 158, cuts=[comp_cut(_rd, minf=.04)]), p(185, 205, 300, 1.25), pb=(222, 40, 22), ft='c')
rec('mafioso-1962', G((226, 4, 6), (150, 2, 6), (6, 4, 5)), (232, 204, 30), LC([q(242, 538, 657, 938)], 214, cuts=[comp_cut(lambda a: (a[..., 0] > .6) & (a[..., 1] > .55) & (a[..., 2] < .4), minf=.03)]), p(270, 330, 390, 1.45),
    'PTCF', pb=(232, 204, 30), credit=['UN FILM DI', 'ALBERTO LATTUADA'], ccol=WHT, ft='d', side=2)
rec('the-day-of-the-jackal-1973', G((28, 28, 30), (12, 12, 13), (3, 3, 4)), (236, 28, 38),
    [K([q(40, 218, 287, 307), q(48, 314, 276, 403), q(130, 408, 287, 499)], 78, (236, 28, 38), (236, 28, 38), (90, 160), gapf=.25, shadow=(WHT, 1.6, 1.6)), K([q(40, 501, 287, 589), q(40, 594, 489, 685)], 78, (236, 28, 38), (236, 28, 38), (90, 160), gapf=.25, shadow=(WHT, 1.6, 1.6))],
    p(480, 395, 376, 1.0), pb=WHT, ft='e')

# ---------------------------------------------------------------- Japan
rec('red-beard-1965', G((176, 164, 156), (74, 64, 62), (18, 16, 18)), WHT, K(q(72, 698, 644, 757), 66, WHT, (255, 255, 255), (70, 140), speck=0), p(560, 250, 230, 1.35), 'PTCF', pb=(150, 12, 8), credit=['A FILM BY', 'AKIRA KUROSAWA'], ft='a', vbox=(150, 12, 8))
rec('three-outlaw-samurai-1964', G((250, 250, 238), (244, 244, 230), (184, 184, 172)), (28, 26, 28), K([q(236, 50, 460, 139), q(210, 140, 489, 229), q(190, 230, 506, 319)], 74, (28, 26, 28), (28, 26, 28), (100, 190), gapf=.3, speck=0),
    p(375, 560, 330, 1.3), pb=(28, 26, 28), ft='b')
rec('kill-1968', ('bands', [(0, .52, (248, 130, 48)), (.52, 1, (246, 230, 66))]), WHT, LC([q(20, 138, 681, 755)], 212, cuts=[comp_cut(wh(.86), minf=.03, rot=14)]), p(205, 800, 290, 1.1), 'TPF', pb=(40, 34, 20), ft='c', fcol=(60, 44, 16), side=2)
rec('the-twilight-samurai-2002', G((242, 236, 220), (234, 222, 200), (188, 168, 142)), (150, 110, 58), K(q(178, 836, 522, 944), 158, (158, 116, 62), (172, 132, 76), (60, 110)), p(365, 600, 230, 1.6), pb=(158, 116, 62), ft='d', fcol=(110, 78, 40))
rec('dersu-uzala-1975', G((240, 236, 228), (228, 224, 214), (150, 162, 156)), (160, 62, 48), K(q(90, 698, 612, 801), 116, (160, 62, 48), (160, 64, 50), (70, 130)), p(325, 430, 330, 1.2), 'PTCF', pb=(48, 82, 84), credit=['A FILM BY', 'AKIRA KUROSAWA'], ccol=(48, 82, 84), ft='e', fcol=(48, 82, 84))
_br = lambda a: a.max(2) > .7
rec('when-a-woman-ascends-the-stairs-1960', G((74, 66, 80), (24, 22, 28), (4, 4, 6)), (226, 192, 142),
    [L([q(62, 438, 330, 504), q(337, 438, 602, 504)], 70, [(226, 192, 142), WHT], mode=['key', 'light'], key=(218, 186, 140), t=(70, 130), cut=(.5, .8), gapf=.35, speck=.003), L([q(77, 516, 301, 555), q(309, 516, 592, 555)], 44, [WHT, (226, 192, 142)], mode='light', cut=(.35, .65), gapf=.4, speck=0)],
    p(385, 120, 230, 1.35), pb=(226, 192, 142), ft='a')
rec('onibaba-1964', G((92, 82, 84), (28, 30, 28), (12, 14, 12)), (210, 194, 178), K(q(26, 836, 676, 950), 106, (210, 194, 178), (206, 190, 174), (60, 110)), p(355, 290, 390, 1.35), pb=(210, 194, 178), ft='b')
rec('late-spring-1949', G((206, 202, 206), (180, 176, 180), (96, 92, 94)), (70, 40, 26), LC([q(42, 22, 424, 236), q(106, 244, 668, 470)], 160, gapf=.12, cuts=[key_cut(lambda a: lum_(a) < .5)] * 2), p(110, 790, 176, 1.25), pb=WHT, ft='c', fcol=(50, 30, 24))

# ---------------------------------------------------------------- France
_or = lambda a: (a[..., 0] > .6) & (a[..., 1] > .3) & (a[..., 2] < .4)
_k19 = [comp_cut(_or, keep=lambda x, y: y < .61 - .3 * x, rot=-12, minf=.05), comp_cut(_or, keep=lambda x, y: y >= .61 - .3 * x, rot=-12, minf=.05)]
rec('le-deuxieme-souffle-1966', G((40, 42, 48), (14, 14, 17), (2, 2, 3)), (250, 166, 42), LC([q(204, 553, 634, 848)] * 2, 108, gapf=.2, valign='base', cuts=_k19), p(330, 350, 600, .68), pb=(250, 166, 42), order='PTCF', credit=['A FILM BY', 'JEAN-PIERRE MELVILLE'], ft='d')
rec('casque-d-or-1952', G((196, 44, 26), (60, 14, 10), (6, 5, 5)), (222, 184, 30), LC([q(54, 826, 647, 928)], 104, cuts=[key_cut(lambda a: a.max(2) > .4)]), p(420, 320, 290, 1.2), pb=(222, 184, 30), ft='e')
rec('a-man-escaped-1956', G((132, 134, 134), (66, 68, 70), (16, 17, 19)), (206, 207, 203), K(q(28, 790, 670, 898), 102, (206, 207, 203), (194, 195, 191), (45, 85)), p(350, 370, 560, 1.0), 'TPF', pb=(206, 207, 203), ft='a')
# Leon Morin, Priest: the script is cut from under the figure, whose red brushstrokes run down into the M
rec('leon-morin-priest-1961', G((250, 250, 244), (240, 240, 232), (176, 184, 160)), (40, 30, 26), LC([q(30, 846, 670, 948)], 104, margin=0, cuts=[key_cut(lambda a: (a.min(2) < .5) & (a[..., 1] < a[..., 0] + .03))]), p(265, 300, 330, 1.5), pb=(78, 112, 46), ft='b')
rec('la-verite-1960', G((255, 255, 255), (246, 244, 240), (206, 190, 170)), (14, 12, 112), K(q(320, 538, 670, 605), 100, (14, 12, 112), (12, 10, 118), (90, 170)), p(290, 300, 400, 1.2), pb=(110, 66, 16), order='PTCF', credit=['UN FILM DE', 'HENRI-GEORGES CLOUZOT'], ccol=(110, 66, 16), ft='c')
rec('the-fire-within-1963', G((222, 34, 22), (200, 22, 16), (92, 8, 8)), (14, 10, 10), K([q(476, 328, 612, 420), q(400, 423, 574, 527), q(420, 546, 681, 667)], 118, (14, 10, 10), (8, 6, 8), (55, 95), gapf=.12, speck=.002), p(170, 300, 300, 1.45), pb=WHT, ft='d', fcol=WHT)
# Lacombe, Lucien (typeset on its white strip, PARKED): the poster's strip is torn, with a bite out of the C and script printed over its foot
rec('lacombe-lucien-1974', G((78, 92, 116), (32, 38, 50), (7, 8, 10)), WHT, T('LACOMBE, LUCIEN', 'terb', 62, (26, 26, 30), box=((232, 232, 228), 14, 12)), p(530, 330, 300, 1.25), pb=(214, 214, 210), ft='e')
rec('day-for-night-1973', G((236, 237, 226), (238, 218, 178), (226, 176, 96)), (24, 18, 18), L([q(356, 590, 415, 626), q(366, 625, 434, 660), q(357, 660, 453, 696)], 92, (24, 18, 18), mode='dark', gapf=.4, speck=0), p(355, 240, 420, .85), 'PTpF', photo2=p(306, 654, 122, 1.2), pb=(24, 18, 18), ft='a')
_bl = lambda a: (a[..., 2] > .5) & (a[..., 2] - a[..., 0] > .25) & (a[..., 0] < .42)
rec('small-change-1976', G((176, 220, 238), (232, 234, 214), (196, 180, 112)), (44, 104, 170), [LC([q(100, 44, 422, 156)], 92, cuts=[comp_cut(_bl, keep=lambda x, y: y < .8, minf=.04)]), LC([q(176, 142, 590, 280)], 112, cuts=[comp_cut(_bl, keep=lambda x, y: y > .2, minf=.04)])],
    p(350, 560, 640, .8), 'TPF', pb=WHT, ft='b', fcol=(30, 74, 124), tgap=4)
_te = lambda a: (a[..., 0] < .3) & (a[..., 1] < .62) & (a[..., 2] < .64)
rec('children-of-paradise-1945', G((214, 222, 140), (232, 232, 176), (70, 160, 178)), (18, 110, 118),
    [LC([q(198, 140, 500, 232)], 84, cuts=[inked(arc_cut((207, 226), (347, 193), (487, 228), 50, 10, lambda a: _te(a) & _left(a, .965)), (18, 110, 118))]), LC([q(326, 206, 370, 240), q(203, 248, 500, 311)], 74, gapf=.3, valign='mid', cuts=[inked(key_cut(lambda a: a[..., 0] < .5), (18, 110, 118)), inked(comp_cut(_te, close=9, minf=.1), (18, 110, 118))])],
    p(375, 560, 210, 1.7), pb=(18, 110, 118), ft='c')
rec('eyes-without-a-face-1960', G((246, 176, 182), (236, 156, 164), (112, 62, 70)), (14, 10, 12), LC([q(224, 500, 534, 650)], 176, margin=0, cuts=[comp_cut(lambda a: a.max(2) < .45, opn=1, minf=.0005, keep=lambda x, y: .05 < x < .95 and (y < .85 or x > .3))]), p(372, 398, 400, .62), 'PTF', pb=(14, 10, 12), ft='d')
rec('coup-de-torchon-1981', G((60, 34, 16), (20, 13, 9), (4, 4, 4)), (224, 94, 48), [K(q(188, 156, 514, 230), 84, (224, 94, 48), (222, 90, 44), (80, 150)), K(q(168, 230, 534, 302), 84, (224, 94, 48), (222, 90, 44), (80, 150))], p(370, 550, 440, 1.0), pb=(236, 186, 84), ft='e')
rec('la-ceremonie-1995', G((220, 44, 30), (180, 26, 20), (52, 6, 6)), (240, 222, 30), LC([q(290, 830, 681, 928)], 124, cuts=[comp_cut(lambda a: (a[..., 0] > .6) & (a[..., 1] > .58) & (a[..., 2] < .42), opn=1, minf=.02, rot=-6)]), p(550, 330, 262, 1.7), pb=(240, 222, 30), order='PTCF', credit=['UN FILM DE', 'CLAUDE CHABROL'], ft='a')

# ---------------------------------------------------------------- Noir
_yl = lambda a: (a[..., 0] > .66) & (a[..., 1] > .64) & (a[..., 2] < .42)
rec('out-of-the-past-1947', G((86, 130, 40), (40, 86, 142), (14, 34, 66)), (240, 232, 40), LC([q(176, 566, 673, 716)], 146, cuts=[comp_cut(_yl, minf=.04, keep=lambda x, y: x > .02)]), p(500, 220, 330, 1.25), pb=(240, 232, 40), ft='b')
_ol = lambda a: (a[..., 0] > .8) & (a[..., 1] > .48) & (a[..., 1] < .78) & (a[..., 2] < .45)
rec('in-a-lonely-place-1950', G((14, 116, 190), (22, 44, 96), (12, 18, 40)), (244, 166, 72), LC([q(30, 480, 610, 970)], 92, cuts=[arc_cut((36, 487), (180, 820), (606, 957), 66, 6, _ol, inward=True)]), p(380, 250, 330, 1.3), pb=(244, 166, 72), ft='c')
rec('kiss-me-deadly-1955', G((244, 232, 58), (240, 226, 50), (196, 180, 24)), (176, 28, 26), LC([q(276, 668, 612, 892)], 190, cuts=[comp_cut(lambda a: (a[..., 0] > .5) & (a[..., 1] < .3) & (a[..., 2] < .3), top=2, close=5, fillh=True, rot=-10)]), p(330, 260, 420, 1.1), pb=(30, 26, 60), ft='d', fcol=(40, 30, 50))
rec('the-big-heat-1953', G((150, 24, 22), (44, 12, 24), (8, 4, 14)), (252, 244, 50), LC([q(44, 716, 664, 988)], 118, cuts=[comp_cut(lambda a: (a[..., 0] > .8) & (a[..., 1] > .75) & (a[..., 2] < .5), rot=-11.8, minf=.06)]), p(500, 240, 330, 1.35), pb=(252, 244, 50), ft='e')
rec('nightmare-alley-1947', G((220, 158, 58), (208, 142, 46), (150, 88, 22)), (120, 20, 16), LC([q(60, 26, 640, 142)], 104, cuts=[arc_cut((67, 135), (346, 104), (638, 142), 74, 4, lambda a: lum_(a) < .5)]), p(345, 860, 250, 1.35), pb=(190, 36, 26), ft='a', fcol=(80, 16, 12))
_w = wh(.74)
rec('odd-man-out-1947', G((248, 164, 26), (150, 84, 16), (22, 16, 12)), WHT, LC([q(198, 150, 535, 332)] * 2, 104, gapf=.3, valign='base', cuts=[comp_cut(_w, keep=lambda x, y: y < .82 - .37 * x, rot=-9, minf=.2), comp_cut(_w, keep=lambda x, y: y >= .82 - .37 * x, rot=-9, minf=.2)]),
    p(258, 410, 180, 1.6), pb=WHT, order='PTCF', credit=['A CAROL REED', 'PRODUCTION'], ft='b')
_fi = lambda a: (a.min(2) > .72) | ((a[..., 0] > .7) & (a[..., 1] < .42) & (a[..., 2] < .42))
rec('the-fallen-idol-1948', G((70, 104, 150), (34, 62, 108), (14, 26, 52)), WHT, LC([q(30, 398, 682, 932)], 186, cuts=[comp_cut(_fi, rot=26, minf=.02, keep=lambda x, y: abs((398 + 534 * y) - (470 + .58 * (30 + 652 * x - 60))) < 135 and not (.57 < x < .73 and 398 + 534 * y < 690))]),
    p(440, 320, 300, 1.15), pb=(222, 60, 36), ft='c', side=6)
rec('the-set-up-1949', G((56, 132, 164), (24, 74, 104), (6, 20, 34)), WHT, LC([q(52, 58, 645, 394)], 196, cuts=[comp_cut(wh(.78), minf=.004)]), p(340, 520, 340, 1.3), pb=(150, 206, 220), ft='d', side=6)
rec('criss-cross-1949', G((0, 134, 176), (6, 52, 74), (4, 5, 8)), WHT, K(q(40, 41, 657, 110), 70, WHT, (250, 250, 250), (90, 180), speck=0), p(240, 340, 400, 1.1), pb=WHT, ft='e')
rec('scarlet-street-1945', G((108, 108, 108), (58, 58, 58), (12, 12, 12)), (244, 14, 48), LC([q(300, 230, 624, 560)] * 2, 156, gapf=.1, cuts=[comp_cut(lambda a: (a[..., 0] > .6) & (a[..., 1] < .4), keep=lambda x, y: y < .45, rot=-16), comp_cut(lambda a: (a[..., 0] > .6) & (a[..., 1] < .4), keep=lambda x, y: y >= .45, rot=-16)]),
    p(275, 720, 220, 1.4), 'TPF', pb=(244, 14, 48), ft='a')
rec('bad-day-at-black-rock-1955', G((60, 22, 4), (214, 104, 8), (120, 36, 2)), WHT, [K(q(58, 126, 644, 257), 92, WHT, (255, 255, 255), (90, 180)), K(q(50, 270, 650, 400), 92, WHT, (255, 255, 255), (90, 180))], p(260, 700, 300, 1.2), pb=WHT, ft='b')

# ---------------------------------------------------------------- Wit & light crime
rec('the-thin-man-1934', G((168, 208, 230), (150, 192, 220), (74, 118, 172)), (206, 18, 34), LC([q(20, 100, 681, 350)], 104, cuts=[arc_cut((58, 330), (350, 190), (648, 356), 86, 4, lambda a: (a[..., 0] > .62) & (a[..., 2] < .42) & ((a[..., 1] < .3) | (a[..., 1] > .6)))]), p(480, 400, 330, 1.1), pb=(206, 18, 34), ft='c', fcol=(26, 48, 96))
rec('trouble-in-paradise-1932', G((190, 26, 12), (74, 12, 8), (6, 4, 4)), (244, 220, 126), K(q(56, 818, 642, 914), 104, (244, 220, 126), (242, 218, 122), (90, 160)), p(440, 320, 440, 1.1), pb=(244, 220, 126), order='PTCF', credit=['AN ERNST', 'LUBITSCH PICTURE'], ft='d')
_b45 = lambda a: (a[..., 2] > .4) & (a[..., 0] < .3) & (a[..., 1] < .5)
rec('the-shop-around-the-corner-1940', G((255, 255, 255), (250, 248, 244), (214, 208, 200)), (0, 82, 160),
    [LC([q(144, 103, 232, 152), q(68, 100, 625, 308)], 92, gapf=.08, valign='mid', cuts=[key_cut(lambda a: a.max(2) < .4), comp_cut(_b45, keep=lambda x, y: y < .644 - .267 * x, rot=-6, minf=.1)]), LC([q(68, 100, 625, 308)], 84, cuts=[comp_cut(_b45, keep=lambda x, y: y >= .644 - .267 * x, rot=-6, minf=.1)])],
    p(310, 580, 460, 1.0), pb=(214, 44, 36), ft='e')
rec('ball-of-fire-1941', G((246, 214, 192), (238, 196, 172), (190, 128, 112)), (134, 18, 34), K(q(36, 40, 660, 164), 120, (134, 18, 34), (134, 20, 34), (90, 150)), p(330, 345, 330, 1.0), pb=(134, 18, 34), ft='a')
_r47 = lambda a: (a[..., 0] > .55) & (a[..., 1] < .3) & (a[..., 2] < .3)
rec('it-s-a-gift-1934', G((252, 236, 214), (248, 230, 206), (206, 176, 142)), (200, 22, 28), LC([q(128, 573, 668, 970)] * 2, 150, gapf=.18, cuts=[comp_cut(_r47, keep=lambda x, y: y < .764 - .367 * x, rot=-18, minf=.12), comp_cut(_r47, keep=lambda x, y: y >= .764 - .367 * x, rot=-18, minf=.12)]),
    p(490, 270, 330, 1.3), pb=(28, 66, 104), ft='b', fcol=(28, 40, 60))
_dk = lambda a: a.max(2) < .36
rec('whisky-galore-1949', G((206, 214, 236), (236, 230, 206), (28, 128, 120)), (22, 20, 20), LC([q(266, 320, 577, 484)] * 2, 80, gapf=.3, valign='base', cuts=[comp_cut(_dk, keep=lambda x, y: y < .645 - .326 * x, rot=-8, minf=.05), comp_cut(_dk, keep=lambda x, y: y >= .645 - .326 * x, rot=-8, minf=.05)]),
    p(168, 320, 200, 2.1), pb=(206, 20, 40), ft='c', fcol=WHT)
_mg = lambda a: (a[..., 0] > .6) & (a[..., 1] < .4) & (a[..., 2] > .3)
_pk = lambda a: (a.max(2) - a.min(2) > .14)
rec('a-shot-in-the-dark-1964', G((255, 255, 255), (250, 244, 246), (226, 176, 192)), (194, 62, 116), LC([q(28, 294, 88, 355), q(90, 200, 580, 367), q(120, 380, 220, 486), q(234, 378, 672, 518)], 112, gapf=.14, valign='base', cuts=[key_cut(_pk), comp_cut(_mg, minf=.15), key_cut(_pk), key_cut(_dk)]),
    p(465, 860, 330, .8), pb=(194, 62, 116), ft='d', fcol=(12, 10, 26), dotst=(['COMEDY'], (194, 62, 116)))
rec('what-s-up-doc-1972', G((34, 14, 40), (14, 8, 16), (3, 3, 3)), (252, 170, 20), LC([q(116, 124, 564, 288), q(292, 270, 462, 416), q(210, 355, 596, 520)], 116, gapf=.14, valign='mid', cuts=[comp_cut(lambda a: (a[..., 0] > .7) & (a[..., 1] > .45) & (a[..., 2] < .4), minf=.03), comp_cut(lambda a: a[..., 2] > .6, minf=.03), comp_cut(lambda a: (a[..., 0] > .6) & (a[..., 1] < .3) & (a[..., 2] < .4), minf=.03)]),
    p(350, 780, 560, .8), 'TPF', pb=(252, 120, 40), ft='e')
_rs = lambda a: (a[..., 0] > .7) & (a[..., 1] < .4) & (a[..., 2] < .4)
_bs = q(38, 36, 338, 377)
rec('the-last-of-sheila-1973', G((255, 255, 255), (232, 240, 246), (18, 92, 158)), (244, 26, 28), [LC([_bs, _bs], 88, gapf=.3, valign='mid', cuts=[comp_cut(_rs, keep=lambda x, y: y < .27), comp_cut(_rs, keep=lambda x, y: .27 <= y < .5)]), LC([q(112, 206, 238, 281), q(38, 283, 338, 377)], 88, gapf=.3, valign='base', margin=0, cuts=[comp_cut(_rs, minf=.15), comp_cut(_rs, minf=.05)])],
    p(350, 730, 480, 1.0), pb=WHT, ft='a', fcol=WHT)
rec('the-life-and-death-of-colonel-blimp-1943', G((246, 247, 240), (240, 240, 230), (170, 182, 128)), (196, 28, 18), LC([q(84, 302, 277, 443), q(130, 455, 602, 636)], 176, gapf=.1, valign='mid', cuts=[comp_cut(lambda a: a[..., 0] < .42, minf=.01), comp_cut(lambda a: (a[..., 0] > .55) & (a[..., 1] < .3) & (a[..., 2] < .3), top=5)]),
    p(480, 240, 380, 1.1), pb=(28, 26, 72), ft='b', fcol=(28, 26, 72))

# ---------------------------------------------------------------- Italy & Europe
rec('8-1-2-1963', G((250, 250, 250), (226, 226, 226), (120, 120, 120)), (12, 12, 12), K(q(126, 174, 620, 285), 136, (12, 12, 12), (6, 6, 6), (100, 190), speck=0), p(355, 480, 230, 1.35), pb=(12, 12, 12), ft='c')
rec('il-sorpasso-1962', G((56, 66, 120), (46, 54, 102), (28, 34, 72)), (176, 194, 24), K(q(93, 88, 610, 237), 156, (176, 194, 24), (160, 178, 14), (70, 130)), p(350, 645, 480, .46), 'TPCF', pb=(176, 194, 24), credit=['UN FILM DI', 'DINO RISI'], ft='d')
rec('seduced-and-abandoned-1964', G((226, 146, 34), (150, 70, 14), (40, 18, 8)), (84, 184, 252), [K(q(133, 738, 422, 822), 90, (84, 184, 252), (72, 176, 250), (70, 130)), K(q(108, 823, 592, 910), 90, (84, 184, 252), (72, 176, 250), (70, 130))], p(350, 250, 270, 1.35), pb=(84, 184, 252), ft='e')
rec('rocco-and-his-brothers-1960', G((236, 235, 226), (228, 226, 216), (176, 96, 84)), (14, 112, 58), K(q(84, 795, 624, 872), 86, (14, 112, 58), (16, 118, 62), (80, 140), speck=0), p(235, 620, 250, 1.0), pb=(40, 28, 26), ft='a', photo2=p(470, 300, 240, 1.1), order='PTpF', fcol=(40, 20, 18))
rec('investigation-of-a-citizen-above-suspicion-1970', G((80, 40, 150), (36, 18, 76), (6, 4, 12)), (252, 136, 16), [K([q(396, 240, 668, 299), q(396, 296, 630, 354)], 68, (252, 136, 16), (250, 132, 10), (80, 130), gapf=.3), K([q(396, 352, 522, 409), q(396, 407, 596, 465)], 68, (252, 136, 16), (250, 132, 10), (80, 130), gapf=.3)],
    p(200, 420, 330, 1.35), pb=(252, 136, 16), ft='b')
rec('il-bidone-1955', G((40, 32, 100), (24, 16, 70), (12, 8, 36)), WHT, LC([q(36, 505, 654, 764)], 204, margin=0, cuts=[comp_cut(wh(.84), keep=lambda x, y: .06 < x < .97 and .07 < y < .8, rot=-7, minf=.1)]), p(260, 320, 420, .95), 'PTCF', pb=(226, 232, 190), credit=['UN FILM DI', 'FEDERICO FELLINI'], ccol=(226, 232, 190), ft='c', side=4)
_pu = lambda a: (a[..., 0] < .4) & (a[..., 1] < .25)
rec('the-shop-on-main-street-1965', G((226, 84, 112), (224, 80, 108), (150, 24, 60)), (246, 248, 234), [LC([q(40, 148, 668, 254), q(272, 250, 455, 332)], 80, gapf=.3, valign='base', cuts=[key_cut(wh(.78)), comp_cut(_pu, minf=.2)]), LC([q(194, 312, 512, 414), q(128, 414, 582, 516)], 80, gapf=.3, valign='base', cuts=[comp_cut(wh(.78), minf=.1), key_cut(wh(.78))])],
    p(220, 740, 330, 1.2), pb=(246, 248, 234), ft='d')
rec('closely-watched-trains-1966', G((204, 230, 192), (166, 190, 156), (74, 92, 70)), (12, 14, 14), LC([q(138, 14, 681, 302)], 202, cuts=[comp_cut(lambda a: a.max(2) < .22, rot=-9, minf=.12, opn=5)]), p(370, 560, 400, 1.35), 'TPF', pb=(12, 14, 14), ft='e', side=4)
rec('dekalog-1989', G((236, 234, 226), (228, 226, 216), (176, 172, 160)), (22, 22, 20), K([q(122, 885, 157, 924), q(193, 885, 224, 924), q(262, 885, 297, 924), q(333, 885, 368, 924), q(404, 885, 434, 924), q(470, 885, 507, 924), q(545, 885, 582, 924)], 78, (22, 22, 20), (16, 16, 14), (100, 180), gapf=.28, speck=0),
    p(350, 454, 380, 1.9), pb=(22, 22, 20), order='PTCF', credit=['TEN FILMS BY', 'KRZYSZTOF', 'KIEŚLOWSKI'], ft='a')
rec('the-double-life-of-veronique-1991', G((172, 156, 40), (76, 46, 20), (8, 8, 8)), (222, 146, 76), [LC([q(160, 826, 620, 864)], 70, margin=0, cuts=[inked(comp_cut(lambda a: (a[..., 0] > .42) & (a[..., 0] - a[..., 2] > .16), close=9, opn=1, minf=.08), (222, 146, 76))]), LC([q(276, 866, 666, 907)], 74, margin=0, cuts=[inked(comp_cut(lambda a: (a[..., 0] > .42) & (a[..., 0] - a[..., 2] > .16), close=9, opn=1, minf=.02), (222, 146, 76))])],
    p(340, 380, 400, 1.2), pb=(222, 146, 76), ft='b')
rec('death-of-a-cyclist-1955', G((240, 240, 240), (214, 214, 214), (70, 70, 70)), (18, 18, 18), L(q(80, 240, 626, 294), 64, (18, 18, 18), mode='dark', cut=(.18, .4), speck=0), p(200, 640, 240, 1.7), pb=(18, 18, 18), ft='c', fcol=(20, 20, 20), vbox=(20, 20, 20))

# ---------------------------------------------------------------- New Hollywood
rec('the-long-goodbye-1973', G((238, 243, 247), (222, 232, 240), (112, 152, 186)), (236, 6, 14), K(q(106, 700, 594, 898), 196, (236, 6, 14), (240, 2, 10), (100, 180)), p(350, 320, 340, 1.25), pb=(26, 60, 104), ft='d', fcol=(20, 40, 76), side=6)
rec('the-last-detail-1973', G((30, 34, 82), (34, 78, 140), (74, 144, 200)), (214, 34, 22), [K([q(382, 104, 544, 163), q(394, 164, 590, 223)], 78, (214, 34, 22), (204, 32, 20), (80, 130), gapf=.3, shadow=((12, 10, 30), 2, 2)), K(q(392, 222, 676, 283), 86, (214, 34, 22), (204, 32, 20), (80, 130), shadow=((12, 10, 30), 2, 2))],
    p(185, 270, 320, 1.25), pb=WHT, ft='e', fcol=WHT)
_cr = lambda a: (a[..., 2] > .55) & (a[..., 0] > .8)
_bn = lambda a: (a[..., 0] < .55) & (a[..., 1] < .32)
rec('five-easy-pieces-1970', G((252, 178, 20), (246, 158, 14), (188, 88, 6)), (255, 246, 218), [LC([q(396, 552, 642, 640), q(324, 640, 640, 724)], 88, gapf=.25, valign='base', cuts=[key_cut(_cr), comp_cut(_bn, minf=.1)]), LC([q(245, 724, 652, 814)], 92, cuts=[comp_cut(_cr, minf=.1)])],
    p(210, 230, 330, 1.2), pb=(96, 42, 22), ft='a', fcol=(96, 42, 22))
_yp = lambda a: (a[..., 0] > .75) & (a[..., 1] > .65) & (a[..., 2] < .4)
def _yp2(a):  # the train's headlamp beam runs into the last E, so nothing below the baseline is kept there
    h, w = a.shape[:2]; y, x = np.mgrid[0:h, 0:w]
    return _yp(a) & ~((x / w > .795) & (y / h > 1.1 - .666 * x / w))


rec('the-taking-of-pelham-one-two-three-1974', G((50, 54, 60), (20, 21, 24), (3, 3, 4)), (252, 220, 20), [LC([q(36, 676, 630, 890)], 80, cuts=[comp_cut(_yp, keep=lambda x, y: y < .886 - .666 * x, rot=-11, minf=.04)]), LC([q(36, 676, 630, 890)], 80, cuts=[comp_cut(_yp2, keep=lambda x, y: y >= .886 - .666 * x and x < .885, rot=-11, minf=.04)])],
    p(420, 330, 460, 1.05), pb=(252, 220, 20), ft='b')
_rv = lambda a: (a[..., 0] > .7) & (a[..., 1] < .35) & (a[..., 2] < .35)
rec('charley-varrick-1973', G((255, 255, 255), (250, 246, 234), (214, 178, 96)), (232, 34, 24), LC([q(297, 733, 613, 914)], 204, cuts=[key_cut(_rv)]), p(430, 390, 280, 1.35), pb=(10, 40, 110), order='PTCF', credit=['A DON', 'SIEGEL FILM'], ccol=(10, 40, 110), ft='c', fcol=(10, 40, 110), side=4)
rec('sorcerer-1977', G((66, 96, 96), (22, 42, 48), (4, 8, 12)), WHT, LC([q(46, 808, 657, 946)], 142, cuts=[comp_cut(wh(.7), minf=.02)]), p(420, 530, 390, 1.1), pb=(210, 196, 130), ft='d')
rec('being-there-1979', G((120, 190, 226), (206, 226, 236), (236, 234, 226)), (44, 98, 134), K(q(74, 110, 634, 222), 122, (44, 98, 134), (50, 106, 142), (80, 150)), p(355, 540, 250, 1.95), pb=WHT, ft='e', fcol=(60, 44, 34))
rec('scarecrow-1973', G((206, 130, 44), (218, 150, 66), (232, 216, 180)), (74, 26, 14), LC([q(150, 548, 552, 744)], 200, cuts=[comp_cut(lambda a: lum_(a) < .32, minf=.01)]), p(340, 300, 480, .9), pb=(74, 26, 14), ft='a', side=6)
rec('the-king-of-comedy-1982', G((222, 208, 180), (214, 200, 172), (166, 146, 116)), (170, 24, 12), LC([q(250, 725, 287, 744), q(194, 746, 477, 899)], 178, gapf=.06, margin=2, cuts=[inked(key_cut(lambda a: lum_(a) < .62), (170, 24, 12)), key_cut(lambda a: (a[..., 0] > .45) & (a[..., 1] < .35) & (a[..., 2] < .35))]), p(230, 230, 280, 1.1), 'PTpF', photo2=p(500, 480, 270, 1.05), pb=(30, 24, 22), ft='b', fcol=(40, 26, 22), side=6)
rec('cutter-s-way-1981', G((34, 70, 58), (14, 34, 30), (3, 8, 10)), WHT, K([q(348, 160, 634, 209), q(348, 212, 464, 258)], 68, WHT, (255, 255, 255), (110, 200), gapf=.6, speck=0), p(225, 450, 210, 1.3), 'PTpF', photo2=p(490, 730, 250, .95), pb=(190, 60, 34), ft='c')
rec('the-french-connection-1971', G((255, 255, 255), (238, 238, 238), (120, 120, 120)), (240, 8, 12), K(q(20, 886, 518, 946), 72, (240, 8, 12), (244, 4, 8), (110, 190), speck=0), p(300, 390, 330, 1.7), pb=(10, 10, 10), ft='d', fcol=(10, 10, 10), vbox=(240, 8, 12))
rec('a-new-leaf-1971', G((246, 250, 240), (242, 246, 234), (218, 176, 84)), (160, 56, 118), K(q(70, 116, 630, 232), 120, (160, 56, 118), (162, 60, 120), (80, 140), speck=0), p(300, 510, 300, 1.15), 'PTCF', pb=(212, 164, 74), credit=['AN ELAINE', 'MAY FILM'], ft='e', fcol=(20, 22, 50), ccol=(20, 22, 50))

# ---------------------------------------------------------------- Argentina
rec('the-official-story-1985', G((112, 20, 66), (86, 12, 50), (40, 4, 24)), WHT, K(q(68, 824, 636, 908), 90, WHT, (250, 246, 246), (110, 200), speck=0), p(440, 350, 380, 1.05), 'PTpF', photo2=p(320, 665, 190, .9), pb=(228, 206, 200), ft='a')
rec('son-of-the-bride-2001', G((236, 230, 232), (222, 212, 206), (110, 40, 30)), (20, 54, 140), K(q(64, 5, 642, 84), 86, (20, 54, 140), (24, 60, 150), (75, 135)), p(480, 262, 270, 1.05), pb=(20, 54, 140), ft='b', fcol=WHT)
rec('the-aura-2005', G((160, 178, 200), (52, 62, 88), (4, 4, 6)), WHT, LC([q(174, 783, 530, 864)], 116, cuts=[key_cut(lambda a: a.max(2) > .5)]), p(400, 480, 400, 1.3), pb=WHT, order='PTCF', credit=['UNA PELÍCULA DE', 'FABIÁN BIELINSKY'], ft='c')
rec('waiting-for-the-hearse-1985', G((48, 12, 34), (18, 8, 14), (3, 3, 3)), (250, 220, 40), LC([q(56, 308, 524, 580)], 206, cuts=[comp_cut(sat(.42), close=7, rot=-19, minf=.02)]), p(375, 222, 330, .6), 'TPF', pb=(238, 22, 112), ft='d', side=2)
rec('the-clan-2015', G((120, 100, 92), (50, 38, 40), (10, 8, 9)), WHT, LC([q(193, 702, 518, 938)], 200, cuts=[comp_cut(wh(.62), minf=.008)]), p(235, 300, 420, 1.4), pb=WHT, ft='e', side=6)
rec('time-for-revenge-1981', G((236, 96, 30), (70, 22, 10), (4, 4, 6)), (240, 130, 60), [LC([q(234, 702, 604, 772)], 82, cuts=[key_cut(lambda a: a[..., 0] > .5)]), LC([q(150, 778, 607, 862)], 86, cuts=[key_cut(lambda a: a[..., 0] > .5)])], p(340, 300, 320, 1.1), pb=(252, 214, 140), ft='a')
rec('argentina-1985-2022', G((70, 44, 30), (22, 26, 44), (4, 5, 9)), WHT, LC([q(133, 690, 560, 759), q(133, 767, 568, 940)], 90, gapf=.25, margin=0, valign='base', cuts=[key_cut(wh(.75)), small_cut(key_cut(wh(.75)), .5)]), p(200, 270, 260, 1.3), pb=(120, 170, 220), ft='b')

# ---------------------------------------------------------------- Korea
# Mother (typeset, PARKED): the poster's hairline letters fade into the coat; two lifts lost the m
rec('mother-2009', G((96, 98, 92), (54, 20, 24), (10, 6, 7)), (232, 232, 230), T('mother', 'ter', 104, (232, 232, 230), track=.24), p(500, 240, 310, 1.35), pb=(150, 140, 136), ft='c')
rec('joint-security-area-2000', G((92, 128, 200), (34, 58, 128), (8, 14, 46)), WHT, [K([q(290, 180, 400, 310), q(294, 356, 406, 490), q(291, 535, 407, 663)], 138, WHT, (246, 248, 252), (110, 190), gapf=.22, speck=.001), K([q(312, 703, 390, 728), q(290, 731, 412, 756), q(320, 759, 382, 784)], 34, WHT, (250, 250, 252), (110, 200), gapf=.7, speck=0)],
    p(570, 300, 220, 1.7), pb=WHT, ft='d')
# Decision to Leave (typeset, PARKED): hairline white letters over sky and hands, and the O of TO goes behind the rock
rec('decision-to-leave-2022', G((206, 206, 178), (62, 112, 112), (16, 34, 38)), WHT, T('DECISION TO LEAVE', 'adv', 64, WHT, track=.02), p(350, 385, 330, .7), pb=(222, 84, 36), order='PTCF', credit=['A PARK', 'CHAN-WOOK FILM'], ft='e')
rec('burning-2018', G((54, 88, 172), (170, 130, 190), (18, 34, 76)), WHT, K(q(100, 500, 599, 580), 94, WHT, (255, 255, 255), (30, 75), speck=.001), p(355, 330, 340, 1.05), 'PTF', pb=(250, 180, 120), ft='a')

# ---------------------------------------------------------------- Documentary
# The Jinx (typeset, PARKED): white letters on pale skin and white hair; two lifts took skin with the T, J and X
rec('the-jinx-2015', G((146, 120, 110), (62, 48, 50), (16, 12, 16)), WHT, T('THE JINX', 'hcnb', 126, WHT, track=.12), p(270, 640, 420, .8), pb=WHT, ft='b')
rec('brother-s-keeper-1992', G((252, 204, 138), (246, 190, 120), (142, 74, 30)), (116, 8, 10), [K(q(100, 206, 602, 290), 92, (116, 8, 10), (122, 6, 8), (100, 170)), K(q(178, 302, 524, 384), 92, (116, 8, 10), (122, 6, 8), (100, 170))], p(175, 690, 260, 1.3), pb=(116, 8, 10), ft='c', order='PTCF', credit=['A DOCUMENTARY BY', 'BERLINGER & SINOFSKY'])
rec('the-look-of-silence-2014', G((96, 70, 54), (34, 22, 20), (6, 4, 6)), (222, 22, 20), [K([q(210, 560, 484, 670), q(36, 686, 670, 798)], 78, (222, 22, 20), (208, 14, 14), (80, 130), gapf=.45, grow=.1), K(q(38, 810, 662, 926), 78, (222, 22, 20), (208, 14, 14), (80, 130), grow=.1)], p(350, 290, 600, .8), pb=(222, 22, 20), ft='d')
rec('man-on-wire-2008', G((232, 246, 252), (176, 214, 236), (72, 128, 176)), (8, 26, 36), K(q(86, 146, 614, 215), 80, (8, 26, 36), (6, 22, 32), (110, 190)), p(400, 620, 420, 1.0), 'TPF', pb=WHT, ft='e')
rec('grizzly-man-2005', G((112, 118, 116), (60, 62, 58), (12, 16, 14)), (214, 184, 128), LC([q(84, 322, 607, 394)], 80, cuts=[inked(comp_cut(lambda a: (a[..., 0] > .42) & (a[..., 0] - a[..., 2] > .13), close=9, opn=1, minf=.05), (214, 184, 128))]), p(365, 570, 330, 1.15), pb=(214, 184, 128), order='PTCF', credit=['A WERNER', 'HERZOG FILM'], ft='a')
rec('hearts-of-darkness-a-filmmaker-s-apocalypse-1991', G((234, 188, 104), (236, 120, 40), (110, 10, 34)), WHT, LC([q(42, 140, 670, 334)], 196, cuts=[comp_cut(wh(.86), minf=.01)]), p(450, 490, 400, .9), 'TPF', pb=(30, 14, 14), ft='b', side=6)
rec('the-fog-of-war-2003', ('bands', [(0, .1, (214, 36, 40)), (.1, 1, (238, 236, 230))]), (206, 48, 54), [K(q(318, 168, 652, 209), 62, (38, 46, 132), (40, 48, 134), (150, 240), speck=0, grow=.12), K(q(322, 211, 650, 292), 108, (210, 54, 60), (212, 58, 64), (80, 140))], p(160, 330, 250, 1.85), pb=(206, 48, 54), ft='c', fcol=(38, 46, 132))

# ---------------------------------------------------------------- Later, in English
rec('a-simple-plan-1998', G((108, 158, 214), (30, 58, 104), (3, 5, 10)), WHT, K(q(68, 820, 630, 932), 118, WHT, (255, 255, 255), (100, 190), speck=0), p(300, 560, 290, 1.2), pb=(150, 196, 236), ft='d')
_st = lambda a: (a.min(2) > .84) | ((a[..., 1] > .27) & (np.broadcast_to(np.linspace(0, 1, a.shape[1])[None, :], a.shape[:2]) > .64) & (np.broadcast_to(np.linspace(0, 1, a.shape[1])[None, :], a.shape[:2]) < .915))
rec('lone-star-1996', G((168, 58, 22), (66, 26, 14), (10, 8, 7)), WHT, LC([q(116, 98, 632, 262)], 164, cuts=[comp_cut(_st, minf=.03, close=3)]), p(205, 440, 350, 1.0), pb=(220, 190, 130), ft='e')
rec('glengarry-glen-ross-1992', G((150, 206, 244), (190, 224, 248), (240, 246, 252)), (236, 0, 22), K(q(170, 736, 538, 830), 136, (236, 0, 22), (252, 0, 22), (120, 200)), p(520, 185, 220, 1.0), 'PTF', pb=(236, 0, 22), ft='a', fcol=(30, 40, 60))
rec('house-of-games-1987', G((150, 150, 160), (84, 80, 82), (24, 20, 18)), (252, 216, 20), LC([q(166, 56, 230, 652), q(74, 610, 340, 800)], 112, gapf=.12, valign='mid', cuts=[inked(stack_cut(lambda a: a.max(2) < .3, shear=1.17, gap=[.12, .12, .12, .12, .5, .1], last=1.03), (252, 216, 20)), small_cut(comp_cut(wh(.82), minf=.05, rot=-14), 1.0)]), p(355, 260, 210, 1.5), pb=(252, 216, 20), ft='b')
_cn = lambda a: (a[..., 0] > .35) & (a[..., 1] < .16) & (a[..., 2] < .2)
rec('the-age-of-innocence-1993', G((236, 238, 238), (222, 226, 226), (96, 128, 130)), (166, 8, 22), LC([q(183, 670, 520, 964)] * 3, 124, gapf=.16, valign='base', cuts=[comp_cut(_cn, opn=1, minf=.01, keep=lambda x, y: y < .36), comp_cut(_cn, opn=1, minf=.01, keep=lambda x, y: .36 <= y < .64), comp_cut(_cn, opn=1, minf=.01, keep=lambda x, y: .64 <= y < .95)]), p(330, 300, 440, 1.2), 'PTCF', pb=(60, 96, 102), credit=['A MARTIN', 'SCORSESE PICTURE'], ft='c')
rec('metropolitan-1990', G((255, 255, 255), (246, 246, 244), (190, 188, 184)), (20, 20, 22), L(q(36, 102, 658, 226), 124, (20, 20, 22), mode='dark', cut=(.3, .6), speck=0), p(470, 540, 330, 1.35), pb=(20, 20, 22), ft='d', dotst=(['COMEDY'], (196, 160, 60)))
rec('secrets-lies-1996', G((255, 255, 255), (248, 246, 240), (170, 152, 92)), (18, 18, 18), LC([q(60, 666, 636, 810)], 146, cuts=[key_cut(lambda a: a.min(2) < .5)]), p(560, 390, 250, 1.2), 'PTF', pb=(140, 122, 58), ft='e')
