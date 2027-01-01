"""One hand-written spine design per tape.  Run from the repo root:

    python3 spinegen/tapes.py                 # everything
    python3 spinegen/tapes.py sinners-2025    # some (keys are the poster file names without .jpg)

Writes posters/<name>-spine-b.jpg (1100px tall; width follows the shelf's runtime rule).
Studio names are plain type only: no studio logos and no character art are drawn.
"""
import sys, json
from eng import *

# finishes: how the box has aged
SLIP = dict(kind='slip', wear=.45, gloss=.05)                                   # ordinary card slipcase
MINT = dict(kind='slip', wear=.2, gloss=.07)                                    # barely handled
RENTAL = dict(kind='slip', wear=.8, gloss=.03, dents=1, tears=1, fade=.04, warm=.012)  # ex-rental
OLD = dict(kind='slip', wear=.65, gloss=.02, dents=1, fade=.06, warm=.02, card=(232, 224, 205))
CLAM = dict(kind='clam', wear=.4, gloss=.06)                                    # plastic clamshell
WHT, BLK, CRM = (246, 243, 234), (20, 19, 19), (240, 233, 212)
VRED = (200, 32, 38)

import glob, os
# every shelf: films.json (newest year), films-<year>.json (older ones) and vault-<decade>.json (the Vault)
FILMS = {f['poster'].split('/')[-1][:-4]: f
         for p in [REPO + 'films.json'] + sorted(glob.glob(REPO + 'films-*.json')) + sorted(glob.glob(REPO + 'vault-*.json')) + [REPO + 'recommendations.json']
         for f in json.load(open(p, encoding='utf8'))['films'] if f.get('poster')}
SPECS = {}


def add(id, bg, items, fin=SLIP, **kw):
    kw.setdefault('bot', 78)  # keep clear of the thumb notch
    SPECS[id] = dict(id=id, runtime=FILMS[id].get('runtime'), bg=bg, items=items, fin=fin, **kw)


def tb(id, i=0, pad=0.012):
    """the film's titleBox line i from films.json, padded a little (i may be a list -> list of boxes)"""
    if isinstance(i, (list, tuple)):
        return [tb(id, j, pad) for j in i]
    b = FILMS[id]['titleBox'][i]
    return (max(0, b[0] - pad), max(0, b[1] - pad), min(1, b[2] + pad), min(1, b[3] + pad))


def ph(cx, cy, w, ar=1.0):
    """a poster crop box centred on (cx, cy), w wide (fraction of poster width), ar = height/width of the picture"""
    h = w * ar * 780 / 1170
    x0 = min(max(0, cx - w / 2), 1 - w); y0 = min(max(0, cy - h / 2), 1 - h)
    return (x0, y0, x0 + w, y0 + h)


def logo(id, color=None, w=0.62, path=None, maxh=0.5):
    """the studio logo file from logos/ (as fetched from TMDB), placed as it is (color=None) or
    printed in one ink.  Never redrawn: this only scales the repo's own file."""
    im = Image.open(REPO + (path or FILMS[id]['logo'])).convert('RGBA')
    W = w_for(FILMS[id].get('runtime'))
    tw = W * w
    if im.height / im.width * tw > W * maxh: tw = W * maxh * im.width / im.height
    th = tw * im.height / im.width
    big = im.resize((int(tw * S), int(th * S)), Image.LANCZOS)
    if color is not None:
        a = np.asarray(big).astype(np.float32) / 255
        al, lum = a[..., 3], a[..., :3] @ np.array([0.299, 0.587, 0.114], np.float32)
        op = al > 0.5
        lo, hi = (np.percentile(lum[op], 2), np.percentile(lum[op], 98)) if op.any() else (0, 0)
        if hi - lo > 0.3:  # two-tone artwork: print the commoner tone, leave the other knocked out
            t = np.clip((lum - lo) / (hi - lo), 0, 1)
            m = al * ((1 - t) if (t[op] < 0.5).mean() > 0.5 else t)
        else:
            m = al
        m = np.clip((cv2.GaussianBlur(m, (0, 0), 0.6) - 0.5) * 3 + 0.5, 0, 1)
        big = colorize(Image.fromarray((m * 255).astype(np.uint8)), color)

    def fn(imm, W_, y0, rng):
        imm.alpha_composite(big, (int(W_ * S / 2 - big.width / 2), int(y0 * S)))
    return Fn(fn, th)


def catfor(id, pre=''):
    return pre + str(10000 + sum((i + 3) * ord(c) for i, c in enumerate(id)) * 7 % 89999)


def foot(style, col, box=None, boxink=WHT, cat=None, id=''):
    cat = cat or catfor(id)
    if style == 'a': return [vhs(boxink if box else col, box), Gap(8), hifi(col), Gap(9), catno(cat, col)]
    if style == 'b': return [tiny(['VHS   ' + cat], col, font='intsb', size=22, track=.02)]
    if style == 'c': return [tiny(['Hi-Fi Stereo'], col, font='intm', size=21, track=0), Gap(10), vhs(boxink if box else col, box, size=36), Gap(10),
                             catno(cat, col, size=23), Gap(8), tiny(['CLOSED', 'CAPTIONED'], col, font='intxb', size=15, track=.04)]
    if style == 'd': return [catno(cat, col, size=20), Gap(6), tiny(['HI-FI'], col, font='intsb', size=18, track=.06), Gap(12), vhs(boxink if box else col, box, size=40)]
    if style == 'e': return [vhs(boxink if box else col, box, size=38), Gap(8), tiny(['STEREO'], col, font='intsb', size=15, track=.3), Gap(8), catno(cat, col, size=17)]


def std(id, bg, ink, title, order='LPTF', photo=None, pb=WHT, pin=14, lg=None, lw=.62, lpath=None, studio=None, scol=None,
        credit=None, ccol=None, ft='a', fcol=None, vbox=None, vink=WHT, cat=None, stick=None, dotst=None, photo2=None,
        tgap=14, fin=SLIP, barcols=None, **kw):
    """the usual tape: order is a string of parts, top to bottom:
    L logo  l studio name in type  P framed picture  p second picture  T title down the spine  t title block across
    C credit lines  S sticker  F format mark and numbers  - rule  g small gap"""
    fcol = fcol or ink; ccol = ccol or ink; scol = scol or ink
    it = []
    for ch in order:
        if ch == 'L': it += [logo(id, lg, lw, lpath), Gap(18)]
        elif ch == 'l': it += [tiny(studio, scol, font='intxb', size=16), Gap(16)]
        elif ch in 'Pp':
            it += [Crop(photo if ch == 'P' else photo2, inset=pin, border=pb)]
            if dotst and ch == 'P':
                it += [Fn(lambda im, W, y0, rng, d=dotst: dot(y0 - 6, d[0], d[1], d[2] if len(d) > 2 else WHT, x=.74, d=d[3] if len(d) > 3 else 64)(im, W, rng), 0)]
            it += [Gap(22)]
        elif ch == 'T': it += [Flex(.5), V(title if isinstance(title, list) else [title], gap=tgap), Flex(1), Gap(8)]
        elif ch == 't': it += [Hh(title if isinstance(title, list) else [title], gap=8, margin=14), Gap(22)]
        elif ch == 'C': it += [tiny(credit, ccol, size=16), Gap(22)]
        elif ch == 'S': it += [stick, Gap(18)]
        elif ch == 'F': it += ([] if 'T' in order else [Flex(1)]) + foot(ft, fcol, vbox, vink, cat, id)
        elif ch == '-': it += [Rule(scol, 2, 16), Gap(16)]
        elif ch == 'g': it += [Gap(14)]
        elif ch == 'b': it += [bars(barcols), Gap(20)]
    kw.setdefault('top', 26)
    add(id, bg, it, fin=fin, **kw)


def bars(cols, h=70, inset=14):
    """horizontal colour bars (a TV test-card stripe)"""
    def fn(im, W, y0, rng):
        d = ImageDraw.Draw(im); n = len(cols); bh = h / n
        for i, c in enumerate(cols):
            d.rectangle([inset * S, (y0 + i * bh) * S, (W - inset) * S, (y0 + (i + 1) * bh - 2) * S], fill=tuple(c) + (255,))
    return Fn(fn, h)


WORN = dict(SLIP, wear=.65, dents=1)
RWD = lambda **k: flow(rewind, 124, **k)
BAR = lambda code, **k: flow(barcode, 220, code, h=214, **k)
PRC = lambda lines: flow(price, 26 * len(lines) + 18, lines)




# ---------- spine furniture (all plain type)
def tiny(lines, color, font='intsb', size=17, track=0.14, gap=5):
    lines = lines if isinstance(lines, list) else [lines]
    return Hh([T(t, font, size, color, track=track) for t in lines], gap=gap)


def vhs(color, box=None, size=34):
    """the format mark: bold italic letters, optionally reversed out of a box"""
    return Hh([T('VHS', 'intbki', size, color, track=-0.03, box=(box, 7, 5) if box else None)], margin=30)


def hifi(color, text='hi-fi', size=20):
    return Hh([T(text, 'intxb', size, color, track=0.02)], margin=40)


def catno(text, color, size=19):
    return Hh([T(text, 'intm', size, color, track=0.06)])


def frame(color, inset=8, th=1.2):
    """a thin printed keyline round the spine"""
    def fn(im, W, rng):
        ImageDraw.Draw(im).rectangle([inset * S, inset * S, (W - inset) * S, (H - inset) * S], outline=tuple(color) + (255,), width=max(1, int(th * S)))
    return fn


def disc(stops, r=0.44, glow=(255, 120, 20), h=170):
    """a grainy glowing sun: colour only"""
    def fn(im, W, y0, rng):
        hh, ww = im.height, im.width
        yy, xx = np.mgrid[0:hh, 0:ww].astype(np.float32)
        cx, cy, R = W / 2 * S, (y0 + h / 2) * S, W * r * S
        d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / R
        n = fbm(hh, ww, 2.2 * S, rng, 2) * 0.10 + fbm(hh, ww, 30 * S, rng, 3) * 0.08
        a = np.asarray(im).astype(np.float32)
        g = np.clip(1.25 - d * 0.62 + n, 0, 1) ** 2.4 * 0.75
        a[..., :3] = a[..., :3] * (1 - g[..., None]) + np.array(glow, np.float32) * g[..., None]
        k = np.clip((1 - d + n * 0.5) * 9, 0, 1)
        t = np.clip((yy - (cy - R)) / (2 * R) + n, 0, 1)
        col = np.stack([np.interp(t, [s[0] for s in stops], [s[1][c] for s in stops]) for c in range(3)], -1)
        a[..., :3] = a[..., :3] * (1 - k[..., None]) + col * k[..., None]
        im.paste(Image.fromarray(a.astype(np.uint8), 'RGBA'))
    return Fn(fn, h)


# ---------- stickers (laid over the print; the finish then wears them with everything else)
def _stick(im, cx, cy, w, h, fill, ang, draw, rng, round_=5, circle=False):
    st = Image.new('RGBA', (int(w * S), int(h * S)), (0, 0, 0, 0))
    d = ImageDraw.Draw(st)
    if circle: d.ellipse([0, 0, st.width - 1, st.height - 1], fill=tuple(fill) + (255,))
    else: d.rounded_rectangle([0, 0, st.width - 1, st.height - 1], radius=round_ * S, fill=tuple(fill) + (255,))
    draw(st, d)
    n = fbm(st.height, st.width, 14 * S, rng, 3)  # a little grime and uneven yellowing
    a = np.asarray(st).astype(np.float32); a[..., :3] *= (1 + 0.05 * n)[..., None]
    st = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), 'RGBA').rotate(ang, expand=True, resample=Image.BICUBIC)
    sh = Image.new('RGBA', st.size, (0, 0, 0, 0)); sh.putalpha(st.getchannel('A').point(lambda v: int(v * 0.45)))
    sh = sh.filter(ImageFilter.GaussianBlur(1.6 * S))
    x, y = int(cx * S - st.width / 2), int(cy * S - st.height / 2)
    im.alpha_composite(sh, (x + S, y + int(1.5 * S)))
    im.alpha_composite(st, (x, y))


def _lines(st, lines, font, size, color, gap=3, top=None, track=0.0):
    ims = [T(t, font, size, color, track=track).render(1.0) for t in lines]
    pads = [int((10 + size * 0.12) * S) for _ in ims]
    maxw = st.width - 8 * S
    out = []
    for i_, p in zip(ims, pads):
        i_ = i_.crop((p, p, i_.width - p, i_.height - p))
        if i_.width > maxw: i_ = i_.resize((maxw, int(i_.height * maxw / i_.width)), Image.LANCZOS)
        out.append(i_)
    tot = sum(i.height for i in out) + gap * S * (len(out) - 1)
    y = (st.height - tot) // 2 if top is None else int(top * S)
    for i_ in out:
        st.alpha_composite(i_, ((st.width - i_.width) // 2, y)); y += i_.height + gap * S
    return y / S


def rewind(y, fill=(244, 240, 226), ink=(28, 28, 30), ang=None, x=0.5):
    def fn(im, W, rng):
        _stick(im, W * x, y, W * 0.74, 112, fill, rng.uniform(-9, 9) if ang is None else ang,
               lambda st, d: _lines(st, ['BE', 'KIND', 'PLEASE', 'REWIND'], 'hcnb', 27, ink, gap=3), rng, round_=9)
    return fn


def barcode(y, code, top='(R)', fill=(214, 200, 168), ink=(52, 46, 40), h=250):
    """a video-shop inventory label running down the spine"""
    def fn(im, W, rng):
        def draw(st, d):
            yb = _lines(st, [top] + code.split(), 'mono', 22, ink, gap=4, top=12, track=0.04) + 12
            x0, x1 = 12 * S, st.width - 12 * S
            yy = yb * S
            while yy < st.height - 14 * S:
                t = int(rng.choice([1, 1, 2, 3])) * S
                d.rectangle([x0, yy, x1, yy + t - 1], fill=tuple(ink) + (255,))
                yy += t + int(rng.choice([1, 2, 2, 3])) * S
        _stick(im, W * 0.5 + rng.uniform(-3, 3), y, W * 0.56, h, fill, rng.uniform(-2.5, 2.5), draw, rng, round_=6)
    return fn


def dot(y, text, fill, ink=WHT, x=0.5, d=62):
    """a round shelf-category sticker"""
    def fn(im, W, rng):
        _stick(im, W * x, y, d, d, fill, rng.uniform(-18, 18), lambda st, dd: _lines(st, text if isinstance(text, list) else [text], 'hcnb', 19, ink, gap=2), rng, circle=True)
    return fn


def flow(maker, hh, *a, **kw):
    """put a sticker in the layout (it takes up h) instead of laying it over the print"""
    return Fn(lambda im, W, y0, rng: maker(y0 + hh / 2, *a, **kw)(im, W, rng), hh)


def price(y, lines, fill=(246, 244, 236), ink=(60, 60, 110), x=0.5):
    def fn(im, W, rng):
        _stick(im, W * x, y, W * 0.58, 26 * len(lines) + 18, fill, rng.uniform(-6, 6), lambda st, d: _lines(st, lines, 'mono', 21, ink, gap=4), rng, round_=3)
    return fn


# =====================================================================================
# first five
# =====================================================================================

# Sinners: black box, the poster's burning sun at the head, title in its own chalky lettering
add('sinners-2025',
    ('grad', [(0, (58, 8, 4)), (.10, (150, 22, 4)), (.24, (120, 12, 4)), (.42, (30, 6, 6)), (1, (8, 9, 12))]),
    [logo('sinners-2025', None, .4), Gap(10),
     disc([(0, (250, 200, 30)), (.45, (240, 120, 12)), (1, (236, 44, 6))]), Gap(26),
     Flex(.5),
     V([L(tb('sinners-2025'), 112, (243, 232, 208), mode='key', key=(240, 228, 196), t=(60, 125))]),
     Flex(1), tiny(['A RYAN COOGLER', 'FILM'], (226, 60, 30), size=17), Gap(26),
     vhs(WHT, VRED), Gap(8), hifi((200, 196, 188)), Gap(10), catno('S 38517', (150, 146, 140))],
    fin=dict(SLIP, gloss=.07), top=26)

# Bad Apples: the poster's flat yellow, red title, the apple framed up top
add('bad-apples-2025',
    ('solid', (231, 208, 62)),
    [logo('bad-apples-2025', BLK, .6), Gap(14), Rule(BLK, 2, 16), Gap(16),
     Crop((0.16, 0.215, 0.84, 0.625), inset=15, border=(250, 248, 240)), Gap(30),
     V([L(tb('bad-apples-2025'), 84, (190, 24, 20), mode='key', key=(194, 23, 18), t=(70, 140))], ),
     Flex(1), tiny(['Hi-Fi Stereo'], BLK, font='intm', size=21, track=0), Gap(10),
     vhs(WHT, (190, 24, 20), size=36), Gap(10), catno('8752', BLK, size=24), Gap(8),
     tiny(['CLOSED', 'CAPTIONED'], BLK, font='intxb', size=16, track=.04)],
    fin=dict(MINT, wear=.3), top=26,
    over=[dot(262, ['DARK', 'COMEDY'], (30, 30, 34), x=.74, d=66)])

# The Negotiator: a real 1998 rental. Black, the red stand-off framed at the head
add('the-negotiator-1998',
    ('solid', (16, 15, 15)),
    [Gap(2), Crop((0.0, 0.0, 1.0, 0.47), inset=13, border=(232, 228, 216)), Gap(20),
     tiny(['THE'], WHT, font='hcnb', size=30, track=.5), Gap(14),
     V([TT([('NEGOT', WHT), ('IA', (214, 44, 22)), ('TOR', WHT)], 'hcnb', 92, track=.13),
        T('SAMUEL L. JACKSON    KEVIN SPACEY', 'hcnb', 27, (214, 44, 22), track=.06)], gap=18),
     Gap(14), flow(barcode, 236, '22 15009', h=230), Flex(1),
     tiny(['VHS   14217'], (168, 164, 158), font='intsb', size=22, track=.02), Gap(14),
     logo('the-negotiator-1998', (226, 222, 212), .8)],
    fin=RENTAL, top=24,
    seed=1998)

# Do Revenge: the poster's sherbet fade, its neon signature down the spine, the two leads in a snapshot
add('do-revenge-2022',
    ('grad', [(0, (255, 199, 246)), (.3, (254, 222, 200)), (.55, (252, 226, 164)), (.8, (220, 238, 172)), (1, (192, 236, 204))]),
    [logo('do-revenge-2022', (206, 32, 84), .66), Gap(16),
     Crop((0.19, 0.085, 0.83, 0.43), inset=15, border=(255, 255, 255)), Gap(18),
     Flex(.4),
     V([L(tb('do-revenge-2022', pad=.02), 150, (208, 30, 84), mode='key', key=(240, 26, 95), t=(55, 105), grow=.12, shadow=((255, 255, 255), 1.5, 1.5))]),
     Flex(.6), flow(rewind, 124, fill=(250, 247, 238)), Flex(.6),
     vhs((206, 32, 84), size=38), Gap(8), hifi((60, 60, 80)), Gap(8), catno('NO 30402', (60, 60, 80), size=17)],
    fin=dict(SLIP, wear=.35, gloss=.08), top=26)

# Barcelona: 1994, cream laid-paper box with the engraved title and the pen-and-wash pair
add('barcelona-1994',
    ('solid', (243, 240, 226)),
    [Gap(6), logo('barcelona-1994', (92, 30, 30), .74), Gap(14),
     Crop((0.33, 0.33, 0.985, 0.80), inset=17, border=(70, 66, 58)), Gap(8),
     Flex(.5),
     V([L(tb('barcelona-1994'), 84, (46, 43, 38), mode='dark', grow=.10, close=2, cut=(.2, .5))]),
     Flex(1), tiny(['A FILM BY', 'WHIT STILLMAN'], (92, 30, 30), font='terb', size=17, track=.1), Gap(8), Rule((92, 30, 30), 1.2, 30), Gap(22),
     vhs((46, 43, 38), size=34), Gap(6), hifi((46, 43, 38), 'HI-FI STEREO', 14), Gap(10), catno('M 600194', (46, 43, 38), size=16)],
    fin=OLD, top=24, under=[frame((92, 30, 30), 9, 1.2)],
    over=[dot(246, ['STAFF', 'PICK'], (28, 92, 150), x=.73, d=64)])



# =====================================================================================
# the rest of the shelf
# =====================================================================================
GOLD = (206, 168, 84)

# Creed: black-and-white ring photo, big white block title
std('creed-2015', ('solid', (15, 15, 16)), WHT, L(tb('creed-2015'), 120, WHT),
    photo=ph(.42, .58, .84, 1.15), pb=(210, 210, 206), lg=None, lw=.5, credit=['A RYAN COOGLER', 'FILM'], ccol=GOLD,
    order='LPTCF', ft='a', vbox=VRED, fcol=(190, 188, 182), fin=SLIP)

# No Other Choice: the blue of the sky behind the pine, thin geometric capitals
std('no-other-choice-2025', ('grad', [(0, (26, 84, 170)), (.6, (18, 52, 120)), (1, (10, 26, 50))]), WHT,
    T('NO OTHER CHOICE', 'adv', 84, WHT, track=.07, bold=.5),
    photo=ph(.64, .87, .7, .8), lg=WHT, lw=.8, order='LTPF', credit=None, ft='e', fcol=(214, 226, 244), fin=MINT)

# Devil in Disguise: a boxed TV series, crawl-space dark
std('devil-in-disguise-john-wayne-gacy-2025', ('solid', (17, 14, 11)), (236, 228, 208),
    [L(tb('devil-in-disguise-john-wayne-gacy-2025', [0, 1, 2], pad=.004), 96, (236, 228, 208), speck=.03, valign='mid'),
     T('JOHN WAYNE GACY', 'hcnb', 26, (214, 178, 96), track=.3)],
    photo=ph(.5, .88, .8, .55), pb=(214, 178, 96), lg=(236, 228, 208), lw=.4, order='LPTCF', tgap=16,
    credit=['THE COMPLETE', 'LIMITED SERIES'], ccol=(214, 178, 96), ft='b', fcol=(170, 164, 150), fin=SLIP)

# The Rip: stencilled, battered white on black with a sodium-orange accent
std('the-rip-2026', ('solid', (14, 13, 12)), (238, 232, 220),
    L(tb('the-rip-2026', [0, 1], pad=.004), 128, (238, 232, 220), speck=.002),
    photo=ph(.5, .2, 1.0, .9), pb=(232, 122, 34), lg=(232, 122, 34), lw=.8, order='LPTSF', stick=RWD(fill=(236, 122, 40), ink=(20, 16, 12)),
    ft='a', vbox=(232, 122, 34), vink=(14, 13, 12), fcol=(190, 186, 178), fin=WORN)

# F1: storm-grey box, the poster's own wordmark in silver
std('f1-2025', ('grad', [(0, (84, 96, 98)), (.5, (52, 62, 66)), (1, (22, 26, 30))]), (224, 228, 226),
    [T('F1', 'intbki', 150, (232, 234, 232), track=-.04), T('THE MOVIE', 'intbki', 30, (226, 60, 44), track=.3)],
    photo=ph(.5, .42, .56, 1.6), pb=(226, 230, 228), lg=WHT, lw=.5, order='LPTCF', credit=['A JOSEPH KOSINSKI', 'FILM'],
    ccol=(226, 60, 44), ft='c', vbox=(226, 60, 44), fcol=(214, 218, 216), fin=dict(SLIP, gloss=.09))

# Marty Supreme: sweat-and-sepia black, stacked condensed whites
std('marty-supreme-2025', ('solid', (20, 15, 13)), (240, 234, 222),
    T('MARTY SUPREME', 'hcnb', 124, (240, 234, 222), squeeze=.8, rough=.35),
    photo=ph(.5, .2, .8, .9), pb=(240, 234, 222), lg=(240, 234, 222), lw=.56, order='LPTCF', credit=['A JOSH SAFDIE', 'PICTURE'],
    ccol=(226, 128, 52), ft='b', fcol=(180, 172, 160), fin=SLIP, dotst=(['NEW', 'RELEASE'], (226, 128, 52), (20, 15, 13)))

# The Housemaid: midnight blue, acid-yellow title, keyhole glow
std('the-housemaid-2025', ('grad', [(0, (14, 22, 70)), (.5, (12, 16, 46)), (1, (8, 9, 20))]), (220, 232, 40),
    L(tb('the-housemaid-2025', [0, 1], pad=.003), 104, (220, 232, 40)),
    photo=ph(.5, .22, 1.0, .95), pb=(226, 180, 70), lg=WHT, lw=.8, order='LPTF', ft='a', vbox=(220, 232, 40), vink=(12, 16, 46),
    fcol=(200, 206, 230), fin=SLIP)

# Bugonia: honey and ox-blood, the poster's cut-out capitals
std('bugonia-2025', ('solid', (146, 30, 32)), (246, 232, 208),
    L(tb('bugonia-2025'), 116, (246, 232, 208)),
    photo=ph(.5, .5, .9, 1.25), pb=(246, 232, 208), lg=(246, 232, 208), lw=.42, order='LTPCF', credit=['A YORGOS', 'LANTHIMOS FILM'],
    ccol=(244, 190, 60), ft='e', fcol=(246, 232, 208), fin=SLIP)

# The Perfect Neighbor: night street, police-light red and blue
std('the-perfect-neighbor-2025', ('grad', [(0, (8, 12, 30)), (.6, (14, 26, 70)), (1, (6, 8, 16))]), (226, 230, 240),
    [T('THE PERFECT', 'herb', 62, (226, 230, 240)), T('NEIGHBOR', 'herb', 62, (226, 230, 240))],
    photo=ph(.5, .36, 1.0, .45), pb=(210, 40, 50), lg=None, lw=.36, order='LPTCF', credit=['A DOCUMENTARY BY', 'GEETA GANDBHIR'],
    ccol=(140, 170, 240), ft='b', fcol=(170, 178, 200), fin=MINT, tgap=10)

# Dead Man's Wire: 1977 newsprint cream and alarm red
std('dead-man-s-wire-2025', ('solid', (234, 228, 210)), (206, 36, 44),
    T("DEAD MAN'S WIRE", 'hcnb', 112, (206, 36, 44), track=.02, rough=.5),
    photo=ph(.5, .27, .8, 1.15), pb=(30, 28, 26), lg=(30, 28, 26), lw=.74, order='LPTCF', credit=['A GUS VAN SANT', 'FILM'],
    ccol=(30, 28, 26), ft='c', vbox=(206, 36, 44), fcol=(30, 28, 26), fin=dict(WORN, warm=.015))

# Girl in the Box: TV movie, thin cream Roman capitals down a black spine
std('girl-in-the-box-2016', ('solid', (13, 11, 10)), (226, 214, 180),
    T('GIRL IN THE BOX', 'ter', 100, (226, 214, 180), track=.06, bold=.5),
    photo=ph(.55, .36, .62, 1.3), pb=(190, 150, 70), lg=None, lw=.7, order='LPTCF', credit=['A LIFETIME', 'ORIGINAL MOVIE'],
    ccol=(232, 40, 110), ft='a', vbox=(232, 40, 110), fcol=(196, 186, 160), fin=SLIP)

# Heel: cold teal room, tall blood-red condensed letters
std('heel-2025', ('grad', [(0, (16, 52, 60)), (1, (8, 24, 30))]), (206, 44, 34),
    T('HEEL', 'hcnb', 150, (206, 44, 34), track=.22, squeeze=.8),
    photo=ph(.5, .8, 1.0, .62), pb=(214, 226, 222), lg=(214, 226, 222), lw=.5, order='LTPF', ft='b', fcol=(170, 196, 196), fin=SLIP)

# High School (1968): a library copy of a 16mm documentary
std('high-school-1968', ('solid', (18, 18, 18)), (240, 238, 230),
    [L(tb('high-school-1968', 0, pad=.003), 84, (240, 238, 230), mode='light', cut=(.45, .75), speck=.03),
     L(tb('high-school-1968', 1, pad=.003), 84, (240, 238, 230), mode='light', cut=(.45, .75), speck=.03)],
    photo=ph(.4, .87, .8, .5), pb=(240, 238, 230), studio=['ZIPPORAH', 'FILMS'], order='lPTSF', tgap=10,
    stick=BAR('791.43 WIS', top='PUBLIC LIBRARY', fill=(236, 234, 224)), credit=None, ft='b', fcol=(170, 170, 166), fin=OLD, seed=1968)

# The Secret Agent: Recife 1977, telephone red with a cream italic slab
std('the-secret-agent-2025', ('solid', (188, 44, 30)), (250, 236, 200),
    [T('THE', 'bonbi', 40, (250, 236, 200)), L(tb('the-secret-agent-2025', 1, pad=.004), 150, (250, 236, 200), shadow=((70, 16, 10), 3, 3), speck=.01)],
    photo=ph(.47, .3, .7, 1.2), pb=(250, 236, 200), lg=(250, 236, 200), lw=.5, order='LPTCF', tgap=12,
    credit=['UM FILME DE', 'KLEBER MENDONÇA FILHO'], ccol=(250, 206, 90), ft='d', fcol=(250, 236, 200), fin=dict(WORN, warm=.02))

# Zodiac Killer Project: hazy California sky, plain grotesque
std('zodiac-killer-project-2025', ('grad', [(0, (188, 204, 212)), (.7, (218, 220, 214)), (1, (226, 214, 190))]), (24, 26, 30),
    L(tb('zodiac-killer-project-2025'), 76, (24, 26, 30)),
    photo=ph(.5, .8, 1.0, .6), pb=(24, 26, 30), photo2=ph(.24, .1, .44, 1.2), lg=(24, 26, 30), lw=.72, order='LpTPF',
    ft='b', fcol=(40, 44, 50), fin=MINT)

# The Sweet East: skin-warm cream, a copperplate signature
std('the-sweet-east-2023', ('solid', (240, 226, 206)), (150, 52, 40),
    T('The Sweet East', 'cho', 122, (150, 52, 40)),
    photo=ph(.5, .2, .9, .8), pb=(150, 52, 40), studio=['UTOPIA'], scol=(150, 52, 40), order='lPTCF',
    credit=['A FILM BY', 'SEAN PRICE WILLIAMS'], ft='e', fcol=(70, 40, 34), fin=dict(SLIP, warm=.01))

# Crime 101: bone white, fat black slab numerals
std('crime-101-2026', ('solid', (236, 228, 208)), (16, 15, 14),
    T('CRIME 101', 'bonb', 112, (16, 15, 14), bold=1.2, track=-.02),
    photo=ph(.74, .24, .5, 1.7), pb=(16, 15, 14), lg=None, lw=.8, order='LTPF', ft='c', vbox=(16, 15, 14), fcol=(16, 15, 14), fin=SLIP)

# How to Make a Killing: old-money white and banker's green
std('how-to-make-a-killing-2026', ('solid', (247, 246, 240)), (18, 92, 62),
    [T('HOW TO MAKE', 'terb', 66, (18, 92, 62), track=.02), T('A KILLING', 'terb', 66, (18, 92, 62), track=.02)],
    photo=ph(.5, .52, .56, 1.5), pb=(18, 92, 62), lg=(18, 92, 62), lw=.74, order='L-TPF', scol=(18, 92, 62), tgap=10,
    ft='a', vbox=(18, 92, 62), fcol=(18, 92, 62), fin=MINT)

# The Drama: wedding-photo navy, script "The" over a heavy white DRAMA
std('the-drama-2026', ('solid', (17, 19, 30)), WHT,
    [L(tb('the-drama-2026', 1, pad=.004), 112, WHT, speck=.03)],
    photo=ph(.5, .36, 1.0, 1.15), pb=WHT, lg=WHT, lw=.56, order='LPgTF', ft='b', fcol=(180, 184, 200), fin=SLIP,
    dotst=(['DATE', 'NIGHT'], (214, 60, 90)))

# Over Your Dead Body: forest green, hand-cut yellow letters
std('over-your-dead-body-2026', ('grad', [(0, (20, 70, 46)), (1, (8, 26, 18))]), (250, 230, 30),
    [L(tb('over-your-dead-body-2026', 0, pad=.003), 74, (250, 230, 30), speck=.02), L(tb('over-your-dead-body-2026', 1, pad=.003), 74, (250, 230, 30), speck=.02)],
    photo=ph(.5, .22, .74, 1.1), pb=(250, 230, 30), lg=WHT, lw=.6, order='LPTF', ft='a', vbox=(250, 230, 30), vink=(10, 30, 20),
    fcol=(220, 232, 214), fin=SLIP, tgap=10)

# Psycho Therapy: torn-paper orange
std('psycho-therapy-the-shallow-tale-of-a-writer-who-decided-to-write-about-a-serial-killer-2024', ('solid', (222, 64, 26)), WHT,
    [T('PSYCHO THERAPY', 'hcnb', 104, WHT, track=.01),
     T('THE SHALLOW TALE OF A WRITER WHO DECIDED TO WRITE ABOUT A SERIAL KILLER', 'hcnb', 21, (40, 14, 8), track=.03)],
    photo=ph(.74, .3, .5, 1.6), pb=WHT, lg=(40, 14, 8), lw=.46, order='LPTF', ft='d', fcol=(40, 14, 8), fin=SLIP, tgap=14)

# Maternal Instinct: institutional teal, swash script
std('maternal-instinct-2026', ('grad', [(0, (16, 64, 72)), (1, (8, 30, 36))]), WHT,
    L(tb('maternal-instinct-2026'), 164, WHT, grow=.06),
    photo=ph(.5, .34, .8, 1.0), pb=(200, 226, 226), lg=WHT, lw=.8, order='LPTCF', credit=['A TRUE-CRIME', 'DOCUMENTARY'],
    ccol=(236, 90, 80), ft='b', fcol=(180, 212, 212), fin=MINT)

# The Threesome: flushed red, rounded lower-case
std('the-threesome-2025', ('grad', [(0, (150, 40, 30)), (1, (70, 14, 14))]), WHT,
    L(tb('the-threesome-2025'), 150, WHT),
    photo=ph(.42, .3, 1.0, 1.0), pb=WHT, lg=WHT, lw=.6, order='LPTSF', stick=RWD(fill=(250, 240, 230)), ft='a', fcol=WHT, fin=SLIP)

# In the Grey: sun-bleached teal, three-colour stacked title
std('in-the-grey-2026', ('solid', (58, 138, 148)), (246, 206, 84),
    TT([('IN', (246, 206, 84)), ('THE', (246, 206, 84)), ('GREY', (188, 220, 220))], 'intbk', 104, track=-.01, sp=.2),
    photo=ph(.5, .62, 1.0, .75), pb=(246, 206, 84), lg=WHT, lw=.72, order='LPTCF', credit=['A GUY RITCHIE', 'FILM'], ccol=WHT,
    ft='c', vbox=(246, 206, 84), vink=(20, 60, 66), fcol=WHT, fin=SLIP)

# I Love Boosters: shoplifted-couture pink
std('i-love-boosters-2026', ('grad', [(0, (236, 60, 150)), (.6, (150, 40, 170)), (1, (60, 20, 110))]), WHT,
    L(tb('i-love-boosters-2026', [0, 1], pad=.003), 110, WHT, shadow=((60, 10, 80), 3, 3), speck=.01),
    photo=ph(.5, .14, 1.0, .55), pb=(250, 220, 60), lg=WHT, lw=.7, order='LPTF', ft='a', vbox=(250, 220, 60), vink=(60, 20, 110),
    fcol=WHT, fin=dict(SLIP, gloss=.09), dotst=(['STAFF', 'PICK'], (250, 220, 60), (60, 20, 110)))

# Project Hail Mary: deep-space teal, wide tracked capitals
std('project-hail-mary-2026', ('grad', [(0, (8, 22, 32)), (.5, (14, 52, 66)), (1, (6, 14, 22))]), WHT,
    Pic('logos/project-hail-mary-2026-title.png', 80),  # Ian's logo (26 Nov 2026), HAIL MARY on one line, PROJECT smaller over it, at his ask
    photo=ph(.6, .74, .74, 1.1), pb=(150, 214, 226), lg=(150, 214, 226), lw=.34, order='LTPF', tgap=16,
    ft='e', fcol=(190, 226, 234), fin=dict(MINT, gloss=.1))

# Sentimental Value: garden green, tight bold grotesque
std('sentimental-value-2025', ('grad', [(0, (30, 60, 38)), (1, (14, 30, 20))]), WHT,
    T('Sentimental Value', 'intbk', 84, WHT, track=-.03),
    photo=ph(.5, .74, 1.0, .7), pb=WHT, lg=WHT, lw=.6, order='LTPCF', credit=['EN FILM AV', 'JOACHIM TRIER'], ccol=(236, 214, 150),
    ft='b', fcol=(200, 214, 200), fin=MINT)

# Louis C.K.: Ridiculous: a comedy-club special, slate and spotlight
std('louis-c-k-ridiculous-2026', ('grad', [(0, (30, 42, 54)), (1, (10, 14, 20))]), WHT,
    TT([('LOUIS C.K.', (150, 190, 206)), ('RIDICULOUS', WHT)], 'her', 70, track=.02, sp=.22),
    photo=ph(.5, .68, .9, 1.0), pb=(150, 190, 206), studio=['STAND-UP', 'SPECIAL'], scol=(150, 190, 206), order='lPTF',
    ft='b', fcol=(170, 186, 196), fin=SLIP)

# The Devil Wears Prada 2: couture red, white Roman capitals and a script 2
std('the-devil-wears-prada-2-2026', ('solid', (172, 22, 36)), WHT,
    T('THE DEVIL WEARS PRADA 2', 'ter', 92, WHT, track=.05, bold=.5),
    photo=ph(.38, .18, .5, 1.0), pb=WHT, lg=WHT, lw=.5, order='LPTF', ft='a', vbox=(16, 14, 14),
    fcol=WHT, fin=dict(MINT, gloss=.1))

# Jeff Arcuri: Nice to Meet You: marquee bulbs and heavy white
std('jeff-arcuri-nice-to-meet-you-2026', ('solid', (12, 12, 14)), WHT,
    [T('JEFF ARCURI', 'intbk', 80, WHT, track=-.02), T('NICE TO MEET YOU', 'intbk', 40, (246, 190, 70), track=0)],
    photo=ph(.5, .3, .84, 1.0), pb=(246, 190, 70), studio=['STAND-UP', 'COMEDY'], scol=(246, 190, 70), order='lPTF', tgap=12,
    ft='a', vbox=(246, 190, 70), vink=(12, 12, 14), fcol=(200, 200, 200), fin=SLIP)

# Pretty Maids All in a Row (1971): MGM black with the poster's long illustration
std('pretty-maids-all-in-a-row-1971', ('solid', (14, 14, 15)), WHT,
    L(tb('pretty-maids-all-in-a-row-1971'), 70, WHT, speck=.002, grow=.05),
    photo=ph(.5, .56, 1.0, .62), pb=WHT, lg=None, lw=.56, order='LPTCSF', credit=['ROCK HUDSON', 'ANGIE DICKINSON'], ccol=(214, 60, 50),
    stick=PRC(['PREVIOUSLY', 'VIEWED', '$4.99']), ft='b', fcol=(180, 176, 170), fin=OLD)

# Con Air (1997): fireball black, brushed-steel slab
std('con-air-1997', ('grad', [(0, (60, 20, 6)), (.2, (16, 12, 10)), (1, (10, 10, 12))]), (200, 210, 224),
    Pic('logos/con-air-1997-title.png', 200),  # Ian's logo (26 Nov 2026): the silver Con Air sign, cut from its orange sky, as wide as the spine allows
    photo=ph(.5, .46, 1.0, .9), pb=(240, 140, 30), lg=None, lw=.8, order='LPTCSF', side=4, credit=['NICOLAS CAGE', 'JOHN CUSACK', 'JOHN MALKOVICH'],
    ccol=(240, 140, 30), stick=BAR('35 09711', top='ACTION'), ft='b', fcol=(170, 172, 180), fin=RENTAL, seed=1997)

# The Crash: tail-light pink on wet teal
std('the-crash-2026', ('grad', [(0, (18, 92, 86)), (1, (8, 40, 40))]), (236, 152, 164),
    L(tb('the-crash-2026'), 112, (236, 152, 164)),
    photo=ph(.42, .33, .84, .7), pb=(236, 152, 164), lg=WHT, lw=.5, order='LPTCF', credit=['A TRUE-CRIME', 'DOCUMENTARY'], ccol=WHT,
    ft='e', fcol=WHT, fin=MINT)

# Face/Off (1997): black with a cold blue glow
std('face-off-1997', ('grad', [(0, (8, 8, 10)), (.75, (8, 10, 22)), (1, (16, 30, 80))]), (150, 190, 255),
    T('FACE/OFF', 'adv', 104, (190, 216, 255), track=.08, bold=.6, soft=((60, 120, 255), 7, .9)),
    photo=ph(.5, .38, 1.0, .85), pb=(120, 160, 240), studio=['A JOHN WOO', 'FILM'], scol=(150, 190, 255), order='lPTCSF',
    credit=['JOHN TRAVOLTA', 'NICOLAS CAGE'], ccol=WHT, stick=RWD(fill=(240, 236, 220)), ft='b', fcol=(160, 170, 196), fin=RENTAL, seed=1997)

# Obsession: one lit window in the dark
std('obsession-2025', ('grad', [(0, (10, 10, 12)), (.6, (20, 14, 10)), (1, (70, 36, 12))]), WHT,
    L(tb('obsession-2025'), 112, WHT, mode='light', cut=(.5, .8)),
    photo=ph(.5, .52, .9, 1.1), pb=(236, 150, 60), lg=WHT, lw=.6, order='LPTF', ft='a', vbox=(236, 150, 60), vink=(14, 10, 8),
    fcol=(214, 206, 196), fin=SLIP)

# LifeHack: phone-screen black and terminal green
std('lifehack-2025', ('solid', (9, 12, 12)), (128, 240, 50),
    L(tb('lifehack-2025'), 104, (128, 240, 50)),
    photo=ph(.5, .42, .56, 1.9), pb=(128, 240, 50), lg=WHT, lw=.7, order='LPTF', ft='e', fcol=(128, 240, 50), fin=SLIP)

# Tuner: piano-wire circles of slate blue, warm yellow slab
std('tuner-2025', ('grad', [(0, (54, 62, 100)), (1, (22, 26, 48))]), (242, 204, 76),
    L(tb('tuner-2025'), 132, (242, 204, 76)),
    photo=ph(.56, .4, .88, 1.1), pb=(242, 204, 76), lg=WHT, lw=.76, order='LPTF', ft='a', fcol=(226, 228, 240), fin=MINT)

# Talladega Nights (2006): stars, stripes and sponsor decals
std('talladega-nights-the-ballad-of-ricky-bobby-2006', ('bands', [(0, .34, (246, 244, 238)), (.34, 1, (22, 44, 130))]), WHT,
    [T('TALLADEGA NIGHTS', 'herbi', 70, WHT, box=((204, 24, 34), 12, 9)), T('THE BALLAD OF RICKY BOBBY', 'herbi', 27, WHT, track=.04)],
    photo=ph(.42, .2, .8, 1.25), pb=(204, 24, 34), lg=(22, 44, 130), lw=.44, order='LPTSF', tgap=16,
    stick=flow(dot, 70, ['#1', 'COMEDY'], (250, 206, 40), (22, 44, 130), d=70), ft='a', vbox=(204, 24, 34), fcol=WHT, fin=WORN)

# My Man Godfrey (1936): powder lavender, Deco hairline capitals
std('my-man-godfrey-1936', ('solid', (234, 234, 244)), (40, 60, 150),
    [L(tb('my-man-godfrey-1936', 0, pad=.002), 80, (40, 60, 150), grow=.24, speck=.03),
     L(tb('my-man-godfrey-1936', 1, pad=.002), 80, (120, 50, 130), grow=.24, speck=.03)],
    photo=ph(.5, .62, 1.0, 1.0), pb=(40, 60, 150), lg=None, lw=.56, order='LPTCF', tgap=10,
    credit=['WILLIAM POWELL', 'CAROLE LOMBARD'], ccol=(120, 50, 130), ft='d', fcol=(40, 60, 150), fin=dict(OLD, card=(238, 232, 218)))

# Body of Lies: surveillance teal-black, wide red capitals
std('body-of-lies-2008', ('grad', [(0, (12, 34, 40)), (1, (6, 10, 12))]), (232, 62, 34),
    L(tb('body-of-lies-2008'), 76, (232, 62, 34), speck=.03),
    photo=ph(.45, .3, .9, 1.1), pb=(170, 200, 204), lg=WHT, lw=.76, order='LPTCF', credit=['A RIDLEY SCOTT', 'FILM'], ccol=(170, 200, 204),
    ft='c', vbox=(232, 62, 34), fcol=(190, 206, 208), fin=WORN)

# Monster: black with the running field, red condensed title
std('monster-2023', ('solid', (12, 12, 12)), (224, 24, 34),
    L(tb('monster-2023'), 124, (224, 24, 34)),
    photo=ph(.5, .38, 1.0, .72), pb=None, pin=0, lg=WHT, lw=.3, order='LPTCF', credit=['A FILM BY', 'KORE-EDA HIROKAZU'], ccol=WHT,
    ft='b', fcol=(180, 180, 176), fin=SLIP, top=22)

# The Invite: dinner-party white, a sharp black serif
std('the-invite-2026', ('solid', (247, 245, 238)), (18, 17, 16),
    L(tb('the-invite-2026'), 104, (18, 17, 16)),
    photo=ph(.5, .32, .92, 1.0), pb=(18, 17, 16), lg=(18, 17, 16), lw=.4, order='LPTF', ft='d', fcol=(18, 17, 16), fin=MINT,
    dotst=(['COMEDY'], (196, 50, 40)))

# Motor City: pulp-paperback yellow, burnt-orange stencil
std('motor-city-2025', ('solid', (246, 172, 30)), (176, 44, 16),
    L(tb('motor-city-2025'), 112, (176, 44, 16)),
    photo=ph(.5, .42, .84, 1.5), pb=(40, 20, 10), lg=(40, 20, 10), lw=.8, order='LPTF', ft='c', vbox=(40, 20, 10), fcol=(40, 20, 10),
    fin=dict(WORN, warm=.015))

# A Deadly American Marriage: family-portrait black
std('a-deadly-american-marriage-2025', ('solid', (12, 12, 12)), WHT,
    [T('A DEADLY AMERICAN', 'popb', 56, WHT, track=.04), T('MARRIAGE', 'popb', 56, WHT, track=.2)],
    photo=ph(.5, .34, 1.0, 1.1), pb=WHT, lg=WHT, lw=.84, order='LPTCF', tgap=10, credit=['A NETFLIX', 'DOCUMENTARY'], ccol=(214, 40, 50),
    ft='b', fcol=(180, 180, 180), fin=SLIP)

# Stavros Halkias: Uncle Stav: stage blue, neon pink signature
std('stavros-halkias-uncle-stav-2026', ('grad', [(0, (26, 52, 170)), (1, (10, 16, 70))]), WHT,
    [L(tb('stavros-halkias-uncle-stav-2026', [0, 1], pad=.003), 84, WHT, speck=.02), T('Uncle Stav', 'cho', 62, (250, 90, 180))],
    photo=ph(.5, .17, .84, .8), pb=(250, 90, 180), lg=WHT, lw=.76, order='LPTF', tgap=8, ft='a', vbox=(250, 90, 180), fcol=WHT, fin=SLIP)

# Pacific Heights (1990): keyhole black, pale-blue Deco condensed
std('pacific-heights-1990', ('solid', (11, 11, 13)), (156, 204, 234),
    L(tb('pacific-heights-1990'), 124, (156, 204, 234)),
    photo=ph(.5, .36, .6, 1.9), pb=(156, 204, 234), lg=WHT, lw=.3, order='LPTSF', stick=BAR('17 02290', top='THRILLER', fill=(230, 226, 212)),
    ft='b', fcol=(160, 176, 190), fin=RENTAL, seed=1990)

# The Rivals of Amziah King: grey engraving, wood-type slab
std('the-rivals-of-amziah-king-2025', ('solid', (230, 230, 226)), (30, 30, 32),
    L(tb('the-rivals-of-amziah-king-2025'), 84, (30, 30, 32), speck=.001),
    photo=ph(.47, .38, .9, 1.1), pb=(30, 30, 32), lg=(30, 30, 32), lw=.8, order='LPTF', ft='d', fcol=(30, 30, 32), fin=SLIP)

# Molly's Game: casino navy, hairline neon running cyan to pink
std('molly-s-game-2017', ('grad', [(0, (12, 20, 40)), (1, (6, 8, 16))]), (80, 210, 226),
    L(tb('molly-s-game-2017'), 96, (80, 210, 226), grow=.2, hgrad=[(0, (70, 214, 230)), (.55, (120, 170, 230)), (1, (240, 96, 176))]),
    photo=ph(.5, .42, 1.0, .85), pb=(240, 96, 176), lg=WHT, lw=.56, order='LPTCF', credit=['WRITTEN & DIRECTED BY', 'AARON SORKIN'], ccol=WHT,
    ft='a', vbox=(240, 96, 176), fcol=(200, 210, 230), fin=SLIP)

# Beverly Hills Cop II (1987): palm-tree sky blue, lipstick-red script
std('beverly-hills-cop-ii-1987', ('grad', [(0, (40, 130, 220)), (1, (120, 196, 240))]), WHT,
    L(tb('beverly-hills-cop-ii-1987', [0, 1], pad=.002), 120, [WHT, (226, 30, 40)], shadow=((14, 50, 110), 2.5, 2.5), speck=.01),
    photo=ph(.5, .6, .74, 1.2), pb=WHT, lg=WHT, lw=.46, order='LPTSF', stick=PRC(['RENTAL', '$1.99']), ft='a', vbox=(226, 30, 40),
    fcol=WHT, fin=dict(RENTAL, sun=.25), seed=1987)

# Lethal Weapon (1987): black-and-white faces, red italic
std('lethal-weapon-1987', ('solid', (13, 13, 14)), (222, 28, 34),
    L(tb('lethal-weapon-1987'), 78, (222, 28, 34)),
    photo=ph(.45, .4, 1.0, 1.05), pb=(232, 230, 224), lg=WHT, lw=.4, order='LPTCSF', credit=['MEL GIBSON', 'DANNY GLOVER'], ccol=WHT,
    stick=RWD(fill=(250, 226, 60)), ft='b', fcol=(176, 174, 170), fin=RENTAL, seed=1987)

# Our Hero, Balthazar: night-vision green-black, orange lower-case
std('our-hero-balthazar-2025', ('solid', (15, 28, 24)), (242, 76, 44),
    T('our hero, balthazar', 'herb', 84, (242, 76, 44), track=-.02),
    photo=ph(.5, .5, 1.0, .3), pb=None, pin=0, lg=(242, 76, 44), lw=.84, order='LgPTF', ft='e', fcol=(242, 76, 44), fin=SLIP)

# Spider-Man: Brand New Day: red and midnight blue
std('spider-man-brand-new-day-2026', ('grad', [(0, (150, 14, 24)), (.3, (60, 10, 30)), (1, (8, 12, 44))]), (226, 34, 40),
    Pic('logos/spider-man-brand-new-day-2026-title.png', 170),  # Ian's logo (26 Nov 2026); it carries MARVEL STUDIOS, so no separate studio logo
    photo=ph(.5, .3, .9, 1.2), pb=(236, 40, 44), lg=None, lw=.8, order='PTF', tgap=16, ft='a', vbox=(236, 40, 44), fcol=WHT,
    fin=dict(SLIP, gloss=.09))

# Coyote vs. Acme: desert sunset, mail-order red
std('coyote-vs-acme-2026', ('grad', [(0, (252, 190, 80)), (.5, (232, 120, 40)), (1, (96, 40, 20))]), WHT,
    TT([('COYOTE', WHT), ('VS.', (50, 22, 12)), ('ACME', (214, 34, 28))], 'intbk', 92, track=-.01, sp=.2),
    photo=ph(.42, .3, .72, 1.1), pb=(50, 22, 12), lg=(50, 22, 12), lw=.66, order='LPTF', ft='a', vbox=(214, 34, 28), fcol=WHT, fin=SLIP)

# By Any Means: Blue Note yellow and black
std('by-any-means-2026', ('bands', [(0, .075, (250, 182, 34)), (.075, 1, (13, 13, 13))]), (250, 182, 34),
    T('BY ANY MEANS', 'intbk', 100, (250, 182, 34), track=-.02),
    photo=ph(.48, .3, 1.0, .9), pb=(250, 182, 34), lg=(13, 13, 13), lw=.76, order='LPTF', ft='c', vbox=(250, 182, 34), vink=(13, 13, 13),
    fcol=(250, 182, 34), fin=SLIP)

# Deep Water: fogged-glass grey, towering black condensed
std('deep-water-2022', ('grad', [(0, (226, 228, 232)), (1, (176, 182, 190))]), (16, 16, 18),
    T('DEEP WATER', 'hcnb', 130, (16, 16, 18), track=0, squeeze=.86),
    photo=ph(.5, .45, .9, 1.0), pb=(16, 16, 18), lg=(16, 16, 18), lw=.84, order='LPTCF', credit=['AN ADRIAN LYNE', 'FILM'], ccol=(16, 16, 18),
    ft='d', fcol=(16, 16, 18), fin=SLIP)

# Primetime: broadcast blue, squeezed white headline
std('primetime-2026', ('grad', [(0, (30, 80, 170)), (.5, (16, 36, 90)), (1, (8, 12, 30))]), WHT,
    T('PRIMETIME', 'hcnb', 132, WHT, squeeze=.78, track=-.01, grad=[(0, WHT), (1, (170, 206, 250))]),
    photo=ph(.5, .38, 1.0, 1.1), pb=WHT, lg=WHT, lw=.56, order='LPTF', ft='b', fcol=(180, 200, 236), fin=MINT)

# Christine: a wall of 1974 studio monitors, test-card stripes
std('christine-2016', ('solid', (13, 13, 14)), WHT,
    L(tb('christine-2016'), 104, WHT),
    photo=ph(.5, .68, .62, 1.1), pb=(120, 170, 200), lg=None, lw=.7, order='LgPbTF', ft='a', vbox=(226, 110, 50), fcol=(200, 200, 200), fin=SLIP,
    barcols=[(226, 110, 50), (236, 190, 60), (110, 190, 110), (90, 170, 210), (150, 110, 190)])

# Your Mother Your Mother Your Mother: dark teal, the title said three times
std('your-mother-your-mother-your-mother-2026', ('solid', (26, 56, 56)), (242, 92, 42),
    L(tb('your-mother-your-mother-your-mother-2026'), 172, (242, 92, 42), speck=.002),
    photo=ph(.5, .7, .8, .95), pb=(242, 92, 42), lg=WHT, lw=.7, order='LPTF', ft='e', fcol=(242, 92, 42), fin=SLIP)

# The Odyssey: embers over a wine-dark sea, wide-spaced capitals
std('the-odyssey-2026', ('grad', [(0, (120, 60, 30)), (.25, (40, 30, 40)), (.6, (14, 20, 36)), (1, (8, 10, 18))]), (206, 216, 232),
    L(tb('the-odyssey-2026'), 62, (214, 222, 236), grow=.1),
    photo=ph(.5, .42, .84, 1.5), pb=(214, 170, 110), lg=(206, 216, 232), lw=.6, order='LPTCF', credit=['A FILM BY', 'CHRISTOPHER NOLAN'], ccol=(214, 170, 110),
    ft='a', vbox=(214, 170, 110), vink=(14, 20, 36), fcol=(206, 216, 232), fin=dict(MINT, gloss=.1))

# Heart of the Beast: wilderness green, colossal condensed letters
std('heart-of-the-beast-2026', ('grad', [(0, (24, 74, 44)), (1, (8, 26, 18))]), (150, 206, 130),
    T('HEART OF THE BEAST', 'hcnb', 112, (150, 206, 130), track=.01, squeeze=.9),
    photo=ph(.62, .36, .66, 1.3), pb=(150, 206, 130), lg=WHT, lw=.46, order='LPTF', ft='a', vbox=(150, 206, 130), vink=(10, 30, 20),
    fcol=WHT, fin=SLIP)

# Malice (1993): black with blood-red Roman capitals.  (films.json has the wrong studio for this one,
# so the Castle Rock logo file is used: it was a Castle Rock picture.)
std('malice-1993', ('solid', (11, 10, 10)), (206, 30, 36),
    L(tb('malice-1993'), 124, (214, 30, 36), grow=.2),
    photo=ph(.5, .3, 1.0, 1.0), pb=(206, 30, 36), lg=WHT, lw=.74, lpath='logos/97.png', order='LPTSF',
    stick=BAR('17 04418', top='(R)'), ft='b', fcol=(176, 170, 168),
    fin=RENTAL, seed=1993)

# The Widower: evidence-photo dark, blunt white headline
std('the-widower-til-death-do-us-part-2026', ('solid', (18, 18, 24)), WHT,
    [L(tb('the-widower-til-death-do-us-part-2026'), 86, WHT, speck=.03), T("'TIL DEATH DO US PART", 'her', 27, (226, 190, 96), track=.08)],
    photo=ph(.5, .36, 1.0, .9), pb=(226, 190, 96), lg=WHT, lw=.84, order='LPTF', tgap=14, ft='b', fcol=(180, 180, 190), fin=SLIP)

# Deep Web (2015): CRT violet-blue, scan-line capitals
std('deep-web-2015', ('grad', [(0, (12, 12, 20)), (.5, (40, 40, 120)), (1, (14, 14, 40))]), (206, 232, 240),
    L(tb('deep-web-2015'), 104, (206, 232, 240), speck=.004),
    photo=ph(.5, .62, .9, .85), pb=(206, 232, 240), lg=WHT, lw=.7, order='LPTCF', credit=['THE CRIME SAGA OF', 'THE DIGITAL AGE'], ccol=(150, 160, 250),
    ft='e', fcol=(206, 232, 240), fin=WORN)



# =====================================================================================
# the 2025 shelf (films-2025.json).  These posters have no titleBox in the data, so the
# lettering boxes are given here directly.
# =====================================================================================

# Flow: flood-water sky running down to green water, the poster's white brush lettering, the cat up top
std('flow-2024', ('grad', [(0, (118, 196, 230)), (.45, (70, 160, 186)), (1, (16, 70, 72))]), WHT,
    L((0.18, 0.095, 0.80, 0.295), 120, WHT, mode='key', key=(250, 250, 250), t=(40, 110), speck=.01),
    photo=ph(0.57, 0.6, 0.63, 1.3), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['A FILM BY', 'GINTS ZILBALODIS'],
    ccol=(236, 246, 240), ft='a', fcol=(226, 242, 240), fin=MINT)

# You're Cordially Invited: wedding-invitation white, navy serif over the fat INVITED (lifted; the thin
# serif line above it is typeset, as it would not lift cleanly off the poster)
std('you-re-cordially-invited-2025', ('solid', (247, 245, 240)), (30, 38, 70),
    [T("You’re Cordially", 'ter', 54, (30, 38, 70), track=-.01),
     L((0.09, 0.183, 0.92, 0.255), 104, (30, 38, 70), mode='key', key=(30, 38, 70), t=(60, 140))],
    photo=ph(0.67, 0.55, 0.93, 0.8), pb=(30, 38, 70), lg=(176, 140, 70), lw=.74, order='LPTF', tgap=10, ft='b',
    fcol=(30, 38, 70), fin=MINT, dotst=(['NEW', 'RELEASE'], (250, 206, 40), (30, 30, 34)))

# Little Children: black, the thin white Roman title, the sleeping pair at the foot of the poster
std('little-children-2006', ('solid', (10, 10, 11)), WHT,
    L((0.01, 0.345, 0.99, 0.44), 80, WHT, mode='light', speck=.01),
    photo=ph(0.55, 0.85, 1.0, 0.5), pb=(214, 200, 170), lg=WHT, lw=.8, order='LPTF', ft='e', fcol=(176, 172, 166), fin=SLIP)

# One of Them Days: brick-red rowhouse, the stacked white grunge capitals, the two of them on the orange couch
std('one-of-them-days-2025', ('grad', [(0, (140, 44, 36)), (.6, (96, 28, 24)), (1, (44, 14, 12))]), WHT,
    L([(0.322, 0.15, 0.672, 0.26), (0.322, 0.272, 0.672, 0.387), (0.322, 0.398, 0.672, 0.522)], 120, WHT, mode='light', speck=.002, gapf=.18),
    photo=ph(0.5, 0.79, 1.0, 0.65), pb=(246, 150, 40), lg=WHT, lw=.7, order='LPgTF', tgap=8, ft='a', vbox=(246, 150, 40),
    vink=(44, 14, 12), fcol=WHT, fin=WORN)

# Babygirl: the poster's sea-glass teal and bubblegum serif
std('babygirl-2024', ('grad', [(0, (46, 120, 118)), (.6, (26, 80, 80)), (1, (10, 36, 38))]), (232, 140, 204),
    L((0.18, 0.36, 0.81, 0.475), 112, (238, 146, 208), mode='key', key=(232, 140, 204), t=(50, 110)),
    photo=ph(0.58, 0.76, 1.0, 0.6), pb=(238, 146, 208), lg=WHT, lw=.5, order='LPTF', ft='b', fcol=(200, 226, 222), fin=MINT)

# Hard Truths: near-black brown, the poster's chunky lemon-yellow grotesque
std('hard-truths-2024', ('solid', (24, 20, 17)), (238, 226, 96),
    [L((0.07, 0.355, 0.63, 0.467), 96, (240, 228, 98), mode='key', key=(240, 228, 100), t=(55, 115)),
     L((0.19, 0.472, 0.93, 0.572), 96, (240, 228, 98), mode='key', key=(240, 228, 100), t=(55, 115))],
    photo=ph(0.66, 0.17, 0.6, 0.75), pb=(240, 228, 98), lg=WHT, lw=.7, order='LTPCSF', tgap=8, credit=['A MIKE LEIGH', 'FILM'],
    ccol=WHT, ft='c', vbox=(240, 228, 98), vink=(24, 20, 17), fcol=(200, 196, 186), fin=SLIP,
    stick=BAR('19 9441', top='DRAMA', fill=(250, 214, 220), ink=(120, 20, 50)))

# Nickel Boys: Florida dirt and floorboards, the cream Roman capitals, the two boys seen from above
std('nickel-boys-2024', ('grad', [(0, (118, 96, 62)), (.5, (78, 62, 40)), (1, (32, 26, 18))]), (240, 232, 214),
    L((0.07, 0.815, 0.95, 0.885), 70, (242, 234, 214), mode='light', speck=.01),
    photo=ph(0.55, 0.4, 0.792, 1.25), pb=(240, 232, 214), lg=(240, 232, 214), lw=.6, order='LPTCF',
    credit=['A RAMELL ROSS', 'FILM'], ccol=(226, 190, 120), ft='b', vbox=(240, 232, 214), vink=(40, 32, 22),
    fcol=(240, 232, 214), fin=SLIP)

# Anora: Brighton Beach night, the pink neon signature
std('anora-2024', ('grad', [(0, (52, 12, 40)), (.5, (28, 8, 26)), (1, (10, 6, 12))]), (255, 120, 150),
    L((0.07, 0.655, 0.915, 0.895), 140, (255, 236, 240), mode='key', key=(255, 244, 244), t=(28, 80), speck=.03, grow=.08,
      outline=((255, 60, 110), 2.4)),
    photo=ph(0.6, 0.3, 0.96, 0.5), pb=(255, 140, 166), lg=WHT, lw=.7, order='LPTF', ft='a', vbox=(230, 40, 90),
    fcol=(220, 200, 214), fin=dict(SLIP, gloss=.09))

# The Brutalist: a 2-tape set for a 215-minute film, so the box is two tapes wide (W = twice an average
# slipcase; app.js shows a picture this wide at its own width).  The poster's pale sky, the heavy
# black condensed capitals, Liberty upside down.
std('the-brutalist-2024', ('grad', [(0, (222, 232, 238)), (1, (186, 204, 214))]), (16, 16, 18),
    [T('THE', 'hcnb', 70, (16, 16, 18), track=.12), T('BRUTALIST', 'hcnb', 230, (16, 16, 18), squeeze=.86, track=-.01)],
    photo=ph(0.42, 0.17, 1.0, 0.45), pb=(16, 16, 18), pin=22, lg=(16, 16, 18), lw=.24, order='LPTCSF', tgap=10,
    credit=['A BRADY CORBET FILM', 'ADRIEN BRODY  FELICITY JONES  GUY PEARCE'], ccol=(16, 16, 18),
    stick=flow(dot, 112, ['2-TAPE', 'SET'], (200, 40, 36), WHT, d=104), ft='d', vbox=(16, 16, 18), fcol=(16, 16, 18), fin=SLIP,
    W=2 * w_for(115), notch_w=1.5 * w_for(115))  # twice an average tape (about 43px on the shelf), notch 1.5x a normal one

# Gaucho Gaucho: old circus-poster parchment, red western capitals with a cream keyline
std('gaucho-gaucho-2024', ('grad', [(0, (238, 218, 172)), (.6, (222, 190, 128)), (1, (168, 120, 70))]), (206, 64, 34),
    [T('"GAUCHO', 'bonb', 76, (206, 64, 34), outline=((250, 238, 206), 2.2), shadow=((80, 34, 16), 3, 3), track=.02),
     T('GAUCHO"', 'bonb', 76, (206, 64, 34), outline=((250, 238, 206), 2.2), shadow=((80, 34, 16), 3, 3), track=.02)],
    photo=ph(0.27, 0.12, 0.75, 1.4), pb=(80, 34, 16), lg=(70, 34, 18), lw=.8, order='L-PTF', tgap=10, ft='a', fcol=(70, 34, 18),
    fin=OLD)

# The Wild Robot: night forest, the poster's chalky yellow lettering, Roz's glowing eyes up top
std('the-wild-robot-2024', ('grad', [(0, (26, 50, 40)), (.6, (14, 30, 24)), (1, (6, 14, 10))]), (232, 204, 52),
    L([(0.40, 0.075, 0.62, 0.135), (0.24, 0.13, 0.75, 0.225), (0.19, 0.228, 0.80, 0.33)], 120, (236, 208, 56), mode='key', key=(226, 200, 46), t=(60, 125), speck=.01, gapf=.2),
    photo=ph(0.45, 0.6, 0.75, 1.0), pb=(236, 208, 56), lg=WHT, lw=.6, order='LPTSF', ft='b', vbox=(236, 208, 56),
    vink=(14, 30, 24), fcol=(214, 222, 210), fin=SLIP, stick=PRC(['$3.99', 'FAMILY']))

# Flight Risk: glacier blue-grey, orange condensed capitals (typeset: the poster's fade over snow won't lift), Wahlberg's battered face
std('flight-risk-2025', ('grad', [(0, (70, 92, 112)), (.5, (36, 50, 64)), (1, (14, 18, 24))]), (238, 84, 36),
    T('FLIGHT RISK', 'hcnb', 116, (240, 86, 38), squeeze=.8, bold=.8, track=-.01),
    photo=ph(0.5, 0.13, 0.75, 0.65), pb=(226, 232, 238), lg=WHT, lw=.5, order='LPTCF', credit=['A MEL GIBSON', 'FILM'],
    ccol=(238, 84, 36), ft='e', vbox=(238, 84, 36), fcol=(200, 210, 220), fin=WORN)

# Adolescence: the boy's grey sweatshirt and the police-station green, thin tracked capitals
std('adolescence-2025', ('grad', [(0, (78, 86, 74)), (.6, (46, 52, 46)), (1, (18, 20, 18))]), WHT,
    L((0.11, 0.84, 0.89, 0.9), 64, WHT, mode='key', key=(248, 248, 248), t=(30, 100), speck=.01),
    photo=ph(0.3, 0.33, 0.87, 0.85), pb=(226, 226, 220), lg=WHT, lw=.7, order='LPTCF', credit=['THE COMPLETE', 'LIMITED SERIES'],
    ccol=(226, 92, 70), ft='a', fcol=(196, 200, 190), fin=MINT)

# Carnal Knowledge (1971): the poster's pale grey and huge black condensed capitals (typeset: the poster's
# lettering bleeds off its edges), the halftone faces
std('carnal-knowledge-1971', ('solid', (222, 222, 218)), (18, 18, 18),
    T('CARNAL KNOWLEDGE', 'hcnb', 100, (18, 18, 18), squeeze=.74, bold=.8, track=-.02),
    photo=ph(0.5, 0.3, 1.0, 0.9), pb=(18, 18, 18), lg=(18, 18, 18), lw=.6, order='LTPCF', tgap=10,
    credit=['JACK NICHOLSON', 'ART GARFUNKEL'], ccol=(150, 30, 30), ft='b', fcol=(18, 18, 18), fin=OLD, seed=1971)

# Rich Flu: storm-teal sky full of falling money, the chunky white title
std('rich-flu-2024', ('grad', [(0, (52, 86, 104)), (.6, (26, 42, 54)), (1, (10, 14, 20))]), WHT,
    L((0.05, 0.365, 0.95, 0.525), 112, WHT, mode='key', key=(248, 248, 246), t=(40, 110), speck=.01),
    photo=ph(0.5, 0.77, 0.6, 1.05), pb=(214, 176, 90), lg=WHT, lw=.7, order='LPTSF', ft='c', vbox=(214, 176, 90),
    vink=(10, 14, 20), fcol=(200, 214, 222), fin=SLIP,
    stick=BAR('35 7823', top='THRILLER', fill=(214, 200, 168), ink=(52, 46, 40)))

# Riff Raff: the poster's 70s orange frame, heavy white stencil-ish capitals, the cast crammed in
std('riff-raff-2025', ('grad', [(0, (246, 160, 40)), (.5, (234, 110, 30)), (1, (176, 60, 20))]), WHT,
    L([(0.10, 0.605, 0.49, 0.695), (0.36, 0.67, 0.87, 0.765)], 116, WHT, mode='key', key=(250, 250, 248), t=(40, 110), speck=.01, gapf=.22),
    photo=ph(0.5, 0.32, 1.0, 0.75), pb=WHT, lg=WHT, lw=.8, order='LPTCF', credit=['A DITO MONTIEL', 'FILM'], ccol=(60, 22, 8),
    ft='b', vbox=(60, 22, 8), fcol=(60, 22, 8), fin=WORN)

# Not a Pretty Picture (1976): grainy black-and-white, the title set in round lower-case with a black keyline
# (the poster's outlined 70s lettering won't lift off the photo)
std('not-a-pretty-picture-1976', ('grad', [(0, (60, 60, 58)), (1, (16, 16, 16))]), WHT,
    T('not a pretty picture', 'popb', 92, WHT, track=-.02, outline=((10, 10, 10), 3)),
    photo=ph(0.5, 0.15, 1.0, 0.65), pb=(232, 230, 222), studio=['A FILM BY', 'MARTHA COOLIDGE'], scol=(214, 210, 200),
    order='lPTF', ft='a', fcol=(176, 172, 166), fin=OLD, seed=1976)

# Frantic (1988): Paris at night, black with bold white capitals, Harrison Ford mid-panic
std('frantic-1988', ('solid', (12, 12, 13)), WHT,
    L((0.10, 0.80, 0.90, 0.9), 104, WHT, mode='light', speck=.01),
    photo=ph(0.33, 0.42, 0.93, 1.1), pb=(196, 40, 40), lg=None, lw=.36, order='LPTF', ft='d', fcol=(176, 174, 170), fin=RENTAL,
    seed=1988)

# Sacramento: road-trip blue sky, the poster's sunny yellow capitals
std('sacramento-2025', ('grad', [(0, (70, 186, 222)), (.6, (40, 130, 180)), (1, (18, 60, 96))]), (250, 212, 30),
    L((0.03, 0.195, 0.97, 0.28), 100, (252, 214, 32), mode='key', key=(250, 212, 30), t=(80, 160), speck=.01),
    photo=ph(0.5, 0.63, 1.0, 0.9), pb=(252, 214, 32), studio=['A MICHAEL ANGARANO', 'FILM'], scol=WHT, order='lPTSF', ft='a',
    fcol=WHT, fin=MINT, stick=RWD(fill=(250, 226, 60)))

# The Assessment: a cold modernist house, Mondrian blocks at the head, hairline white capitals
std('the-assessment-2025', ('bands', [(0, .025, (200, 40, 36)), (.025, .05, (232, 190, 40)), (.05, .075, (40, 70, 160)), (.075, 1, (20, 22, 28))]), WHT,
    L([(0.44, 0.152, 0.56, 0.197), (0.13, 0.203, 0.87, 0.255)], 60, WHT, mode='light', speck=.01, grow=.1, gapf=.7),
    photo=ph(0.5, 0.47, 0.675, 0.8), pb=WHT, lg=WHT, lw=.4, order='gLPTF', ft='b', fcol=(190, 194, 204), fin=MINT, top=40)

# Tombstone (1993): sun-bleached parchment, a dark spine for its white, red-shadowed title logo (Ian's image), the four of them walking out
std('tombstone-1993', ('grad', [(0, (60, 30, 22)), (.6, (26, 14, 10)), (1, (8, 5, 4))]), (236, 226, 210),
    Pic('logos/tombstone-1993-title.png', 110),
    photo=ph(0.5, 0.4, 1.0, 0.5), pb=(200, 70, 50), lg=(236, 226, 210), lw=.6, order='LTPCF',
    credit=['KURT RUSSELL', 'VAL KILMER'], ccol=(140, 30, 20), ft='e', fcol=(220, 206, 186), fin=RENTAL, seed=1993)

# Hot Summer Nights: synthwave sunset, a hot-pink italic title with a neon glow (typeset: the poster's gradient lettering won't lift)
std('hot-summer-nights-2018', ('grad', [(0, (30, 22, 70)), (.5, (110, 30, 100)), (1, (40, 10, 40))]), (250, 120, 200),
    T('HOT SUMMER NIGHTS', 'herbi', 84, (255, 130, 206), outline=((70, 10, 70), 2.5), soft=((255, 80, 190), 8, .7), track=-.01),
    photo=ph(0.5, 0.2, 0.9, 1.15), pb=(110, 220, 255), lg=WHT, lw=.8, order='LPTF', ft='a', vbox=(250, 120, 200),
    fcol=(220, 200, 240), fin=SLIP)

# Mountainhead: a glass lodge in the snow, tall white condensed capitals (typeset: the M melts into the snow behind it), the tech bros
std('mountainhead-2025', ('grad', [(0, (70, 84, 100)), (.5, (34, 42, 54)), (1, (12, 14, 20))]), WHT,
    T('MOUNTAINHEAD', 'hcnb', 116, WHT, squeeze=.78, track=.02),
    photo=ph(0.5, 0.55, 1.0, 0.6), pb=(214, 222, 232), lg=WHT, lw=.6, order='LPTCSF', credit=['A JESSE ARMSTRONG', 'FILM'],
    ccol=(150, 190, 230), ft='b', fcol=(190, 200, 214), fin=MINT,
    stick=flow(dot, 70, ['STAFF', 'PICK'], (200, 40, 40), (246, 243, 234), d=62))

# Black Bag: spy-thriller teal, the poster's hairline outlined capitals, Blanchett and Fassbender in shades
std('black-bag-2025', ('grad', [(0, (40, 98, 118)), (.6, (24, 64, 80)), (1, (8, 24, 32))]), WHT,
    T('BLACK BAG', 'adv', 92, (26, 74, 92), outline=(WHT, 1.6), track=.06),
    photo=ph(0.6, 0.2, 1.0, 0.75), pb=(230, 200, 150), lg=WHT, lw=.8, order='LgPTF', ft='c', fcol=(214, 230, 236),
    fin=dict(MINT, gloss=.09))

# Ghost in the Shell (1995): a 90s anime rental, circuit teal, the white serif title (typeset: the poster's "IN THE" sits in a
# triangle that doesn't lift)
std('ghost-in-the-shell-1995', ('grad', [(0, (24, 70, 74)), (.6, (12, 36, 40)), (1, (4, 12, 14))]), WHT,
    T('GHOST IN THE SHELL', 'terb', 84, WHT, track=.02),
    photo=ph(0.5, 0.42, 0.9, 1.25), pb=(236, 70, 60), lg=None, lw=.42, order='LPTCF', credit=['ENGLISH', 'DUBBED'],
    ccol=(236, 70, 60), ft='b', vbox=(236, 70, 60), fcol=(190, 214, 214), fin=RENTAL, seed=1995)

# The Accountant: jigsaw-puzzle white, red condensed capitals (typeset: the poster's are on a slant), Affleck up top
std('the-accountant-2016', ('solid', (232, 232, 228)), (200, 26, 30),
    T('THE ACCOUNTANT', 'hcnb', 104, (200, 26, 30), squeeze=.84, bold=.6, track=-.01),
    photo=ph(0.4, 0.15, 0.72, 1.6), pb=(30, 30, 32), lg=None, lw=.4, order='LPTF', ft='a', fcol=(30, 30, 32), fin=SLIP)

# Kneecap: acid-yellow faces on black, the hot-pink title with its butterfly
std('kneecap-2024', ('solid', (12, 12, 10)), (240, 60, 150),
    L((0.16, 0.44, 0.87, 0.62), 120, (246, 70, 160), mode='key', key=(238, 60, 150), t=(70, 150), speck=.01),
    photo=ph(0.3, 0.14, 0.75, 0.45), pb=(236, 240, 40), lg=None, lw=.42, order='LPTSF', ft='d', vbox=(240, 60, 150),
    fcol=(236, 240, 40), fin=WORN, stick=BAR('59 5396', top='MUSIC', fill=(214, 230, 214), ink=(30, 60, 40)))

# Y Tu Mamá También (2001): the lime green of the poster on black, condensed capitals (typeset: the poster's
# fade into the photo), the kiss at the head
std('y-tu-mama-tambien-2001', ('solid', (14, 16, 12)), (160, 210, 50),
    [T('Y TU MAMÁ', 'hcnb', 104, (160, 210, 50), squeeze=.84, bold=.5), T('TAMBIÉN', 'hcnb', 104, (160, 210, 50), squeeze=.84, bold=.5)],
    photo=ph(0.62, 0.12, 0.9, 1.4), pb=(160, 210, 50), studio=['UNA PELÍCULA DE', 'ALFONSO CUARÓN'], scol=(214, 220, 200),
    order='lTPF', tgap=10, ft='a', fcol=(180, 186, 170), fin=RENTAL, seed=2001)

# Materialists: wedding-reception white, the tall blue serif
std('materialists-2025', ('solid', (247, 246, 241)), (40, 104, 170),
    L((0.18, 0.745, 0.82, 0.885), 112, (40, 104, 170), mode='key', key=(44, 110, 176), t=(60, 140), speck=.01),
    photo=ph(0.5, 0.4, 1.0, 1.0), pb=(40, 104, 170), lg=(20, 20, 20), lw=.5, order='LPTCF', credit=['A CELINE SONG', 'FILM'],
    ccol=(40, 104, 170), ft='b', fcol=(30, 30, 34), fin=MINT)

# Crumb (1995): newsprint cream, the poster's fat red cartoon lettering in its black outline, Crumb in red engraving
std('crumb-1995', ('solid', (238, 230, 212)), (204, 62, 40),
    L((0.13, 0.105, 0.85, 0.285), 118, (206, 64, 42), mode='key', key=(204, 64, 44), t=(60, 130), speck=.01, outline=((24, 20, 18), 3)),
    photo=ph(0.55, 0.52, 0.9, 0.65), pb=(24, 20, 18), studio=['A TERRY ZWIGOFF', 'FILM'], scol=(24, 20, 18), order='lPTCF',
    credit=['A DOCUMENTARY'], ccol=(204, 62, 40), ft='e', fcol=(24, 20, 18), fin=OLD, seed=1995)

# The Thursday Murder Club: the retirement village's dark wood-panelled games room, script and a red MURDER
std('the-thursday-murder-club-2025', ('grad', [(0, (44, 52, 40)), (.6, (24, 28, 22)), (1, (8, 10, 8))]), WHT,
    [T('The Thursday', 'cho', 66, WHT), TT([('MURDER', (214, 30, 36)), ('CLUB', WHT)], 'hcnb', 84, sp=.2)],
    photo=ph(0.5, 0.3, 1.0, 0.85), pb=(214, 30, 36), lg=WHT, lw=.7, order='LPTCSF', tgap=8, credit=['A CHRIS COLUMBUS', 'FILM'],
    ccol=(214, 190, 130), ft='a', vbox=(214, 30, 36), fcol=(210, 206, 196), fin=SLIP, stick=RWD())

# Havoc: a city on fire at night, the poster's smashed white capitals
std('havoc-2025', ('grad', [(0, (40, 26, 18)), (.5, (90, 40, 16)), (1, (16, 10, 8))]), WHT,
    L((0.16, 0.585, 0.83, 0.785), 132, WHT, mode='light', cut=(.45, .75), speck=.002),
    photo=ph(0.5, 0.15, 0.75, 0.9), pb=(240, 140, 50), lg=WHT, lw=.6, order='LPTF', ft='b', vbox=(240, 140, 50),
    vink=(16, 10, 8), fcol=(214, 200, 186), fin=WORN)

# Play Dirty: blood-red brick, the poster's cream condensed capitals stepping down
std('play-dirty-2025', ('grad', [(0, (150, 30, 26)), (.6, (90, 18, 16)), (1, (30, 8, 6))]), (238, 228, 186),
    L([(0.16, 0.375, 0.50, 0.58), (0.47, 0.425, 0.86, 0.645)], 128, (240, 230, 190), mode='key', key=(236, 226, 180), t=(60, 140), speck=.01, gapf=.18),
    photo=ph(0.25, 0.18, 0.5, 1.05), pb=(240, 230, 190), lg=None, lw=.3, order='LPTCF', credit=['A SHANE BLACK', 'FILM'],
    ccol=WHT, ft='c', vbox=(240, 230, 190), vink=(90, 18, 16), fcol=(240, 230, 190), fin=WORN)

# Relay: newsprint cream, the poster's navy condensed capitals, the two of them over the city
std('relay-2025', ('solid', (242, 234, 216)), (40, 50, 90),
    L((0.06, 0.755, 0.49, 0.89), 132, (40, 50, 90), mode='key', key=(44, 54, 92), t=(60, 140), speck=.01),
    photo=ph(0.5, 0.35, 0.9, 1.2), pb=(40, 50, 90), lg=(40, 50, 90), lw=.84, order='LPgTF', ft='b', fcol=(40, 50, 90), fin=SLIP)

# Caught Stealing: nicotine-mustard wall with bullet holes, yellow condensed capitals on a black plate
std('caught-stealing-2025', ('grad', [(0, (222, 168, 76)), (.6, (190, 132, 56)), (1, (90, 60, 26))]), (246, 206, 72),
    T('CAUGHT STEALING', 'hcnb', 92, (246, 206, 72), squeeze=.84, bold=.6, box=((20, 18, 16), 12, 10)),
    photo=ph(0.5, 0.13, 0.75, 1.7), pb=(20, 18, 16), lg=(20, 18, 16), lw=.8, order='LTPCSF',
    credit=['A DARREN ARONOFSKY', 'FILM'], ccol=(20, 18, 16), ft='a', vbox=(20, 18, 16), vink=(246, 206, 72), fcol=(20, 18, 16),
    fin=WORN, stick=flow(dot, 70, ['CRIME'], (30, 30, 34), (246, 243, 234), d=62))

# Honey Don't!: cream poster stock in a turquoise frame, the poster's hollow neon capitals
std('honey-don-t-2025', ('solid', (246, 234, 214)), (60, 186, 206),
    T("HONEY DON'T!", 'adv', 92, (246, 234, 214), outline=((40, 172, 198), 2.8), track=.04),
    photo=ph(0.25, 0.3, 0.525, 1.1), pb=(60, 186, 206), lg=(40, 40, 44), lw=.7, order='LPTCF', credit=['AN ETHAN COEN', 'FILM'],
    ccol=(196, 60, 50), ft='d', fcol=(40, 40, 44), fin=MINT, under=[frame((60, 186, 206), 7, 2.4)])

# Friendship: pale winter sky, the poster's acid-yellow condensed capitals
std('friendship-2025', ('grad', [(0, (170, 200, 230)), (.6, (140, 172, 210)), (1, (90, 110, 150))]), (226, 250, 40),
    L((0.02, 0.11, 0.98, 0.275), 116, (230, 252, 44), mode='key', key=(226, 250, 40), t=(70, 150), speck=.01, outline=((30, 34, 60), 1.6)),
    photo=ph(0.5, 0.6, 0.72, 1.3), pb=WHT, lg=(20, 22, 30), lw=.7, order='LPTF', ft='a', vbox=(20, 22, 30), vink=(226, 250, 40),
    fcol=(20, 22, 30), fin=MINT)

# Perfect Days: Tokyo park shade, the poster's white condensed capitals, Hirayama looking up at the trees
std('perfect-days-2023', ('grad', [(0, (40, 54, 36)), (.6, (22, 30, 20)), (1, (8, 10, 8))]), WHT,
    L((0.14, 0.16, 0.86, 0.24), 96, WHT, mode='light', speck=.01),
    photo=ph(0.5, 0.5, 0.9, 0.8), pb=(70, 100, 180), studio=['A WIM WENDERS', 'FILM'], scol=(214, 220, 206), order='lPTF',
    ft='b', fcol=(190, 196, 184), fin=SLIP)

# Dìdi: 2008 bedroom green, the poster's orange title with its 弟弟
std('didi-2024', ('grad', [(0, (112, 128, 96)), (.6, (66, 78, 56)), (1, (24, 28, 20))]), (232, 150, 40),
    L((0.24, 0.12, 0.76, 0.235), 110, (238, 156, 44), mode='key', key=(230, 150, 44), t=(70, 150), speck=.01),
    photo=ph(0.35, 0.7, 0.75, 0.5), pb=(238, 156, 44), lg=WHT, lw=.7, order='LPTSF', ft='e', fcol=(220, 226, 210), fin=SLIP,
    stick=PRC(['$2.99', 'COMEDY']))

# The Teachers' Lounge: classroom-wall teal, the white serif title
std('the-teachers-lounge-2023', ('grad', [(0, (34, 92, 118)), (.6, (18, 52, 70)), (1, (6, 18, 26))]), WHT,
    L([(0.11, 0.145, 0.27, 0.205), (0.11, 0.2, 0.91, 0.28)], 66, WHT, mode='light', speck=.01, gapf=.3),
    photo=ph(0.5, 0.62, 0.75, 1.15), pb=(226, 190, 150), lg=WHT, lw=.5, order='LPTCF', credit=['EIN FILM VON', 'İLKER ÇATAK'],
    ccol=(226, 190, 150), ft='a', fcol=(200, 214, 220), fin=MINT)

# Snake Eyes (1998): casino purple, the scratched white SNAKE EYES title logo (Ian's image), Cage staring out
std('snake-eyes-1998', ('grad', [(0, (120, 70, 190)), (.5, (70, 40, 120)), (1, (20, 12, 36))]), WHT,
    Pic('logos/snake-eyes-1998-title.png', 116),
    photo=ph(0.5, 0.12, 0.75, 0.6), pb=(90, 220, 70), lg=WHT, lw=.5, order='LPTCF', credit=['NICOLAS CAGE', 'GARY SINISE'],
    ccol=(90, 220, 70), ft='b', fcol=(200, 190, 220), fin=RENTAL, seed=1998)

# One Battle After Another: desert-highway sunset, white condensed capitals, DiCaprio and Willa up top
std('one-battle-after-another-2025', ('grad', [(0, (210, 100, 36)), (.5, (120, 40, 16)), (1, (30, 10, 6))]), WHT,
    [L((0.06, 0.79, 0.76, 0.86), 76, WHT, mode='light', speck=.01), L((0.12, 0.855, 0.95, 0.93), 76, WHT, mode='light', speck=.01)],
    photo=ph(0.45, 0.35, 1.0, 0.75), pb=(250, 200, 120), lg=None, lw=.36, order='LPTF', tgap=8, ft='c', vbox=(250, 200, 120),
    vink=(30, 10, 6), fcol=(240, 214, 196), fin=SLIP)

# Companion: dusty rose, the poster's white script, Sophie Thatcher's one cold eye
std('companion-2025', ('grad', [(0, (200, 132, 140)), (.6, (140, 70, 84)), (1, (50, 20, 28))]), WHT,
    L((0.35, 0.435, 0.98, 0.56), 120, WHT, mode='light', cut=(.45, .75), speck=.01),
    photo=ph(0.24, 0.205, 0.44, 1.25), pb=(250, 196, 206), lg=WHT, lw=.7, order='LPTCSF', credit=['A DREW HANCOCK', 'FILM'],
    ccol=(250, 214, 220), ft='b', vbox=(250, 196, 206), vink=(50, 20, 28), fcol=WHT, fin=dict(SLIP, gloss=.09),
    stick=flow(dot, 70, ['NEW', 'RELEASE'], (60, 150, 80), (246, 243, 234), d=62))

# Roofman: sunny yellow, the poster's royal-blue capitals, Tatum and the teddy bear
std('roofman-2025', ('solid', (250, 202, 44)), (30, 82, 200),
    L((0.14, 0.66, 0.86, 0.805), 124, (30, 82, 200), mode='key', key=(32, 84, 204), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.2, 0.6, 1.6), pb=(30, 82, 200), lg=None, lw=.3, order='LPTCF', credit=['A DEREK CIANFRANCE', 'FILM'],
    ccol=(30, 30, 34), ft='a', vbox=(30, 82, 200), fcol=(30, 30, 34), fin=SLIP)

# Night Stalker: a boxed docuseries, black with one red stripe, the poster's red brush lettering
std('night-stalker-the-hunt-for-a-serial-killer-2021', ('solid', (10, 10, 12)), (200, 40, 40),
    [L([(0.3, 0.695, 0.68, 0.775), (0.26, 0.77, 0.79, 0.865)], 104, (210, 40, 40), mode='key', key=(196, 40, 40), t=(70, 150), speck=.01, gapf=.25),
     T('THE HUNT FOR A SERIAL KILLER', 'hcnb', 26, (210, 40, 40), track=.12)],
    photo=ph(0.45, 0.3, 0.9, 0.45), pb=(200, 40, 40), lg=WHT, lw=.8, order='LTPCF', tgap=12,
    credit=['THE COMPLETE', 'DOCUSERIES'], ccol=(200, 196, 190), ft='d', fcol=(170, 170, 170), fin=SLIP)

# Spider-Man: Across the Spider-Verse: comic-book magenta and violet, the film's own title logo (Ian's image), Miles up top
std('spider-man-across-the-spider-verse-2023', ('grad', [(0, (240, 80, 150)), (.4, (120, 40, 150)), (1, (20, 12, 50))]), (232, 30, 40),
    Pic('logos/spider-man-across-the-spider-verse-2023-title.png', 130),
    photo=ph(0.4, 0.35, 0.75, 1.4), pb=(250, 220, 60), lg=WHT, lw=.7, order='L-PTF', tgap=14, ft='a', vbox=(232, 30, 40),
    fcol=WHT, fin=dict(SLIP, gloss=.09))

# Gone Girls: The Long Island Serial Killer: a boxed docuseries, Gilgo Beach at night, police lights in the fog
std('gone-girls-the-long-island-serial-killer-2025', ('grad', [(0, (34, 66, 76)), (.5, (14, 28, 34)), (1, (4, 6, 8))]), WHT,
    [L((0.02, 0.67, 0.97, 0.755), 76, WHT, mode='light', speck=.01), L((0.02, 0.755, 0.97, 0.805), 34, WHT, mode='light', speck=.01)],
    photo=ph(0.6, 0.32, 0.96, 1.0), pb=(220, 50, 50), lg=None, lw=.8, order='LPTCSF', tgap=10,
    credit=['THE COMPLETE', 'DOCUSERIES'], ccol=(220, 60, 60), ft='b', fcol=(170, 186, 190), fin=MINT, stick=RWD())

# Who Took Johnny (2014): a library copy of a true-crime documentary, concrete grey, the poster's distressed red capitals
std('who-took-johnny-2014', ('grad', [(0, (90, 84, 78)), (.6, (52, 48, 44)), (1, (20, 18, 16))]), (220, 50, 40),
    L([(0.02, 0.33, 0.54, 0.52), (0.02, 0.52, 0.62, 0.735), (0.02, 0.735, 0.98, 0.94)], 124, (224, 54, 44), mode='key', key=(214, 50, 44), t=(70, 150), speck=.01, gapf=.18),
    photo=ph(0.7, 0.18, 0.54, 0.65), pb=(236, 232, 222), studio=['A DOCUMENTARY BY', 'BEILINSON, GALINSKY', '& HAWLEY'],
    scol=(220, 214, 204), order='lPTF', ft='e', fcol=(190, 184, 176), fin=OLD, seed=2014)

# The Disappearance of Madeleine McCann: a boxed docuseries, the Algarve sand and the shadow on it (title typeset in
# a geometric sans like the poster's, which breaks up over the surf when lifted)
std('the-disappearance-of-madeleine-mccann-2019', ('grad', [(0, (182, 156, 114)), (.6, (122, 102, 72)), (1, (40, 34, 24))]), WHT,
    [T('THE DISAPPEARANCE OF', 'advb', 26, WHT, track=.08), T('MADELEINE McCANN', 'adv', 66, WHT, track=.04, bold=.4)],
    photo=ph(0.3, 0.62, 0.675, 0.85), pb=WHT, lg=WHT, lw=.7, order='LPTCF', tgap=10, credit=['THE COMPLETE', 'DOCUSERIES'],
    ccol=WHT, ft='a', fcol=(250, 244, 230), fin=MINT)

# The Carman Family Deaths: night sea, wide white capitals, the boat from above
std('the-carman-family-deaths-2025', ('grad', [(0, (12, 26, 40)), (.6, (6, 14, 22)), (1, (2, 4, 8))]), WHT,
    [L((0.1, 0.695, 0.92, 0.77), 58, WHT, mode='light', speck=.01), L((0.02, 0.77, 0.99, 0.84), 58, WHT, mode='light', speck=.01)],
    photo=ph(0.45, 0.25, 0.75, 0.9), pb=(150, 200, 230), lg=None, lw=.7, order='LPTCF', tgap=10,
    credit=['A TRUE-CRIME', 'DOCUMENTARY'], ccol=(150, 200, 230), ft='b', fcol=(170, 186, 200), fin=MINT)

# Bad Timing (1980): the poster's yellow-ochre Klimt-ish painting, oxblood condensed capitals
std('bad-timing-1980', ('solid', (240, 232, 214)), (110, 28, 28),
    L((0.19, 0.895, 0.81, 0.995), 116, (112, 28, 28), mode='key', key=(110, 30, 30), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.4, 1.0, 1.05), pb=(110, 28, 28), lg=(110, 28, 28), lw=.3, order='LPTSF', ft='c', fcol=(110, 28, 28), fin=OLD,
    seed=1980, stick=BAR('17 05412', top='MYSTERY', fill=(214, 230, 214), ink=(30, 60, 40)))

# Carmel: Who Killed María Marta?: a boxed docuseries, faded-photo grey, wide-spaced white capitals
std('carmel-who-killed-maria-marta-2020', ('grad', [(0, (100, 94, 86)), (.6, (56, 52, 48)), (1, (20, 18, 16))]), WHT,
    [L((0.02, 0.67, 0.98, 0.765), 70, WHT, mode='light', speck=.01), T('¿QUIÉN MATÓ A MARÍA MARTA?', 'hcnb', 28, (230, 220, 200), track=.1)],
    photo=ph(0.5, 0.33, 0.72, 1.2), pb=(236, 230, 214), lg=WHT, lw=.8, order='LTPCF', tgap=12, credit=['LA SERIE', 'COMPLETA'],
    ccol=(230, 220, 200), ft='b', fcol=(190, 184, 176), fin=SLIP)

# Sophie: A Murder in West Cork: a boxed docuseries, Atlantic cliff green and storm grey, white serif capitals
std('sophie-a-murder-in-west-cork-2021', ('grad', [(0, (96, 116, 116)), (.5, (58, 74, 64)), (1, (20, 28, 22))]), WHT,
    [L((0.26, 0.1, 0.74, 0.17), 84, WHT, mode='light', speck=.01), T('A MURDER IN WEST CORK', 'ter', 28, WHT, track=.2)],
    photo=ph(0.5, 0.55, 0.6, 1.7), pb=(236, 232, 220), lg=WHT, lw=.8, order='LPTCF', tgap=12,
    credit=['THE COMPLETE', 'DOCUSERIES'], ccol=(214, 224, 214), ft='a', fcol=(200, 210, 204), fin=MINT)

# Love Liza (2002): headlight streaks and petrol-green night, white condensed capitals
std('love-liza-2002', ('grad', [(0, (40, 46, 20)), (.4, (70, 80, 30)), (1, (10, 12, 6))]), WHT,
    L((0.29, 0.43, 0.99, 0.535), 116, WHT, mode='light', speck=.01),
    photo=ph(0.15, 0.28, 0.3, 1.1), pb=(236, 214, 70), lg=WHT, lw=.7, order='LPTCF', credit=['PHILIP SEYMOUR', 'HOFFMAN'],
    ccol=(236, 214, 70), ft='d', fcol=(196, 200, 180), fin=RENTAL, seed=2002)

# I'm Still Here: Rio summer sky, wide geometric white capitals like the poster's stacked ones, the Paiva family on the beach
std('i-m-still-here-2024', ('grad', [(0, (116, 168, 210)), (.6, (70, 110, 140)), (1, (30, 40, 46))]), WHT,
    T('I’M STILL HERE', 'advb', 80, WHT, track=.16),
    photo=ph(0.5, 0.68, 1.0, 1.3), pb=WHT, lg=WHT, lw=.8, order='LPTCSF', credit=['UM FILME DE', 'WALTER SALLES'],
    ccol=(250, 230, 190), ft='a', fcol=WHT, fin=MINT, stick=PRC(['$2.99', 'DRAMA']))

# Sorry, Baby: pale summer sky, the navy serif, Eva Victor and the kitten
std('sorry-baby-2025', ('grad', [(0, (204, 224, 242)), (.6, (170, 196, 222)), (1, (110, 136, 166))]), (30, 40, 90),
    L((0.08, 0.5, 0.89, 0.61), 112, (30, 40, 90), mode='key', key=(32, 42, 92), t=(70, 150), speck=.01),
    photo=ph(0.45, 0.82, 0.8, 0.6), pb=(30, 40, 90), lg=(30, 40, 90), lw=.6, order='LPTF', ft='b', fcol=(30, 40, 90), fin=MINT)

# Wake Up Dead Man: a candlelit church, the white blackletter, the suspects lined up
std('wake-up-dead-man-a-knives-out-mystery-2025', ('grad', [(0, (40, 32, 26)), (.6, (20, 16, 14)), (1, (6, 4, 4))]), WHT,
    [L([(0.26, 0.18, 0.74, 0.27), (0.26, 0.265, 0.74, 0.355)], 104, WHT, mode='light', speck=.01, gapf=.3),
     T('A KNIVES OUT MYSTERY', 'ter', 26, (214, 180, 110), track=.24)],
    photo=ph(0.5, 0.62, 1.0, 0.5), pb=(214, 180, 110), lg=WHT, lw=.8, order='LPTCF', tgap=12, credit=['A RIAN JOHNSON', 'FILM'],
    ccol=(214, 180, 110), ft='e', vbox=(214, 180, 110), vink=(20, 16, 14), fcol=(214, 206, 196), fin=SLIP)

# The Mastermind: 1970 newsprint cream, heavy black stencil capitals with the poster's green shadow,
# the drawn J.B. up top
std('the-mastermind-2025', ('solid', (240, 230, 210)), (24, 24, 22),
    T('THE MASTERMIND', 'intbk', 84, (24, 24, 22), shadow=((50, 140, 80), 3, 3), track=-.02),
    photo=ph(0.75, 0.18, 0.675, 1.15), pb=(24, 24, 22), lg=(24, 24, 22), lw=.8, order='LPTCF',
    credit=['A KELLY REICHARDT', 'FILM'], ccol=(50, 140, 80), ft='a', fcol=(24, 24, 22), fin=SLIP)

# Predators: a small-town street at night in green-teal murk, the small white serif title
std('predators-2025', ('grad', [(0, (26, 56, 56)), (.6, (12, 26, 26)), (1, (4, 8, 8))]), WHT,
    L((0.27, 0.705, 0.73, 0.765), 76, WHT, mode='light', speck=.01),
    photo=ph(0.4, 0.45, 1.0, 0.6), pb=(236, 190, 90), studio=['A DAVID OSIT', 'FILM'], scol=(200, 214, 210), order='lPTCF',
    credit=['A DOCUMENTARY'], ccol=(236, 190, 90), ft='b', fcol=(170, 186, 182), fin=MINT,
    dotst=(['STAFF', 'PICK'], (250, 206, 40), (30, 30, 34)))

# Murder in Monaco: the burning penthouse, white condensed capitals (typeset: the flames behind them won't key out)
std('murder-in-monaco-2025', ('grad', [(0, (60, 40, 20)), (.5, (150, 70, 16)), (1, (20, 10, 6))]), WHT,
    TT([('MURDER', WHT), ('in', (240, 190, 80)), ('MONACO', WHT)], 'hcnb', 104, sp=.18, squeeze=.78),
    photo=ph(0.5, 0.3, 0.75, 0.75), pb=(240, 190, 80), lg=WHT, lw=.4, order='LTPCF', credit=['A TRUE-CRIME', 'DOCUMENTARY'],
    ccol=(240, 190, 80), ft='c', fcol=(220, 206, 190), fin=MINT)

# One False Move (1992): Arkansas dusk in purple and pink, the poster's towering condensed capitals
std('one-false-move-1992', ('grad', [(0, (140, 80, 150)), (.5, (90, 50, 110)), (1, (20, 14, 30))]), (236, 190, 216),
    T('ONE FALSE MOVE', 'hcnb', 120, (236, 190, 216), squeeze=.8, bold=.6),
    photo=ph(0.55, 0.86, 1.0, 1.25), pb=(236, 190, 216), studio=['A CARL FRANKLIN', 'FILM'], scol=(236, 214, 226), order='lPTCF',
    credit=['BILL PAXTON', 'BILLY BOB THORNTON'], ccol=WHT, ft='b', fcol=(210, 190, 214), fin=RENTAL, seed=1992)

# Dave Chappelle: The Unstoppable...: a comedy special, black stage and one spotlight, white and red condensed capitals
std('dave-chappelle-the-unstoppable-2025', ('grad', [(0, (40, 40, 44)), (.3, (14, 14, 16)), (1, (6, 6, 6))]), WHT,
    [T('DAVE CHAPPELLE', 'hcnb', 92, WHT, squeeze=.84, bold=.5), T('THE UNSTOPPABLE...', 'hcnb', 44, (220, 24, 30), squeeze=.84, bold=.5)],
    photo=ph(0.5, 0.46, 0.5, 1.6), pb=(220, 24, 30), studio=['STAND-UP', 'SPECIAL'], scol=(220, 24, 30), order='lPTF', tgap=10,
    ft='a', fcol=(180, 180, 180), fin=SLIP)

# Eternity: the afterlife's blue sky and clouds, the poster's fat yellow serif
std('eternity-2025', ('grad', [(0, (130, 186, 232)), (.6, (90, 140, 196)), (1, (40, 66, 110))]), (252, 204, 20),
    L((0.07, 0.715, 0.94, 0.9), 124, (252, 206, 24), mode='key', key=(250, 200, 20), t=(70, 150), speck=.01, outline=((40, 50, 90), 1.6)),
    photo=ph(0.5, 0.42, 1.0, 0.45), pb=WHT, lg=(20, 20, 20), lw=.5, order='LPTSF', ft='d', fcol=WHT, fin=MINT, stick=RWD())

# Ricky Gervais: Mortality: a comedy special, studio slate blue, white condensed capitals, Ricky in his black wings
std('ricky-gervais-mortality-2025', ('grad', [(0, (110, 140, 170)), (.5, (60, 82, 104)), (1, (16, 22, 30))]), WHT,
    [L((0.04, 0.035, 0.96, 0.155), 84, WHT, mode='light', speck=.01), L((0.24, 0.805, 0.79, 0.915), 84, WHT, mode='light', speck=.01)],
    photo=ph(0.5, 0.47, 1.0, 0.6), pb=WHT, studio=['STAND-UP', 'SPECIAL'], scol=WHT, order='lPTF', tgap=10, ft='a',
    fcol=(200, 214, 226), fin=SLIP)


# =====================================================================================
# the 2024 shelf (films-2024.json).  Same approach as 2025: lettering boxes given directly
# (checked with check_boxes.py), typeset where the lettering won't lift.
# =====================================================================================

# Four Daughters: Tunisian teal, the white serif title, the mother and her daughters
std('four-daughters-2023', ('grad', [(0, (30, 86, 104)), (.6, (16, 48, 60)), (1, (6, 16, 20))]), WHT,
    [L((0.17, 0.115, 0.48, 0.21), 84, WHT, mode='light', speck=.01), L((0.17, 0.225, 0.82, 0.33), 84, WHT, mode='light', speck=.01)],
    photo=ph(0.5, 0.76, 1.0, 0.75), pb=(226, 214, 190), lg=WHT, lw=.4, order='LPTCF', tgap=8,
    credit=['A FILM BY', 'KAOUTHER BEN HANIA'], ccol=(226, 214, 190), ft='d', fcol=(190, 206, 210), fin=MINT)

# Past Lives: subway-car teal, hairline tracked capitals (typeset: too thin to lift off the photo)
std('past-lives-2023', ('grad', [(0, (70, 100, 106)), (.6, (36, 52, 56)), (1, (12, 16, 18))]), WHT,
    T('PAST LIVES', 'adv', 76, WHT, track=.32),
    photo=ph(0.84, 0.45, 0.5, 1.25), pb=(236, 230, 214), lg=WHT, lw=.5, order='LPTCSF', credit=['A CELINE SONG', 'FILM'],
    ccol=(236, 214, 170), ft='a', fcol=(200, 210, 212), fin=MINT,
    stick=BAR('12 0240', top='DRAMA', fill=(250, 214, 60), ink=(30, 24, 20)))

# Saltburn: oxblood and decadence, the poster's yellow blackletter
std('saltburn-2023', ('grad', [(0, (120, 22, 26)), (.6, (64, 10, 14)), (1, (18, 4, 6))]), (244, 224, 40),
    L((0.13, 0.765, 0.87, 0.895), 108, (246, 228, 44), mode='key', key=(240, 222, 40), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.32, 1.0, 0.5), pb=(244, 224, 40), lg=WHT, lw=.8, order='LPTCF', credit=['AN EMERALD FENNELL', 'FILM'],
    ccol=(244, 224, 40), ft='b', vbox=(244, 224, 40), vink=(64, 10, 14), fcol=(230, 210, 200), fin=dict(SLIP, gloss=.09))

# Wonka: chocolate-shop plum, the gold Wonka script logo (Ian's image)
std('wonka-2023', ('grad', [(0, (130, 24, 64)), (.6, (70, 12, 40)), (1, (24, 6, 16))]), (244, 196, 70),
    Pic('logos/wonka-2023-title.png', 170),
    photo=ph(0.6, 0.2, 0.75, 0.45), pb=(244, 196, 70), lg=None, lw=.36, order='LPTF', ft='e', vbox=(244, 196, 70),
    vink=(70, 12, 40), fcol=(240, 214, 200), fin=SLIP)

# Sanctuary: hotel-room red, gold tracked Roman capitals (typeset: thin, over the photo)
std('sanctuary-2023', ('grad', [(0, (196, 36, 36)), (.6, (120, 18, 20)), (1, (36, 6, 6))]), (226, 190, 90),
    T('SANCTUARY', 'ter', 76, (230, 196, 96), track=.3, bold=.5),
    photo=ph(0.5, 0.35, 1.0, 1.4), pb=(230, 196, 96), lg=WHT, lw=.7, order='LPTF', ft='a', fcol=(240, 214, 200), fin=SLIP)

# Anyone But You: Sydney Harbour blue, white condensed capitals (typeset: the sky behind is nearly white)
std('anyone-but-you-2023', ('grad', [(0, (110, 176, 224)), (.6, (50, 110, 170)), (1, (16, 40, 70))]), WHT,
    T('ANYONE BUT YOU', 'hcnb', 110, WHT, squeeze=.82, bold=.6),
    photo=ph(0.5, 0.45, 1.0, 1.0), pb=WHT, lg=WHT, lw=.7, order='LPTSF', ft='b', vbox=(230, 70, 80), fcol=WHT, fin=MINT,
    stick=PRC(['$1.99', 'ROMANCE']))

# The Killing of Two Lovers: winter Utah grey, condensed bold serif capitals (typeset: stacked with a small THE and OF)
std('the-killing-of-two-lovers-2021', ('grad', [(0, (110, 114, 118)), (.6, (60, 62, 66)), (1, (18, 18, 20))]), WHT,
    [T('THE KILLING OF', 'dsc', 64, WHT, squeeze=.86), T('TWO LOVERS', 'dsc', 64, WHT, squeeze=.86)],
    photo=ph(0.5, 0.85, 1.0, 0.65), pb=(230, 226, 218), studio=['A ROBERT MACHOIAN', 'FILM'], scol=WHT, order='lTPF', tgap=8,
    ft='c', fcol=(200, 200, 200), fin=SLIP)

# Lover, Stalker, Killer: cold green-black, a knife through a phone, the white three-word title
std('lover-stalker-killer-2024', ('grad', [(0, (30, 70, 64)), (.5, (12, 28, 26)), (1, (4, 6, 6))]), WHT,
    L((0.03, 0.775, 0.97, 0.865), 72, WHT, mode='light', speck=.01),
    photo=ph(0.5, 0.42, 0.9, 0.85), pb=(214, 50, 60), lg=WHT, lw=.8, order='LPTCF', credit=['A TRUE-CRIME', 'DOCUMENTARY'],
    ccol=(214, 50, 60), ft='b', fcol=(180, 196, 192), fin=MINT)

# Poor Things: watercolour sky, the hand-drawn black capitals, Bella in her puffed sleeves
std('poor-things-2023', ('grad', [(0, (214, 224, 236)), (.6, (190, 204, 220)), (1, (130, 140, 160))]), (26, 26, 30),
    L((0.03, 0.04, 0.46, 0.205), 150, (26, 26, 30), mode='dark', speck=.01, grow=.3),
    photo=ph(0.5, 0.42, 0.6, 0.9), pb=(26, 26, 30), lg=(26, 26, 30), lw=.8, order='LPTCF', credit=['A YORGOS LANTHIMOS', 'FILM'],
    ccol=(150, 40, 60), ft='a', fcol=(26, 26, 30), fin=MINT)

# American Fiction: slate navy, the poster's pale-pink capitals, Monk in his gold-outlined "costume"
std('american-fiction-2023', ('grad', [(0, (52, 66, 96)), (.6, (30, 38, 60)), (1, (10, 12, 22))]), (244, 176, 176),
    L((0.05, 0.865, 0.95, 0.95), 72, (246, 180, 178), mode='key', key=(240, 172, 172), t=(60, 140), speck=.01),
    photo=ph(0.5, 0.3, 0.9, 1.05), pb=(226, 190, 90), lg=WHT, lw=.6, order='LPTSF', ft='d', vbox=(244, 176, 176),
    vink=(30, 38, 60), fcol=(210, 214, 226), fin=SLIP,
    stick=BAR('27 8622', top='COMEDY', fill=(250, 214, 220), ink=(120, 20, 50)))

# The Zone of Interest: black above, the Höss garden's green below, white condensed capitals
std('the-zone-of-interest-2023', ('grad', [(0, (8, 8, 8)), (.6, (10, 12, 10)), (1, (34, 60, 30))]), WHT,
    L((0.06, 0.285, 0.94, 0.365), 76, WHT, mode='light', speck=.01),
    photo=ph(0.5, 0.86, 1.0, 0.75), pb=(200, 200, 196), lg=WHT, lw=.5, order='LPTCF', credit=['A JONATHAN GLAZER', 'FILM'],
    ccol=(200, 200, 196), ft='a', fcol=(170, 170, 166), fin=MINT)

# Ricky Stanicky: studio-comedy white, the poster's tall orange capitals
std('ricky-stanicky-2024', ('solid', (246, 244, 240)), (246, 130, 30),
    L([(0.29, 0.085, 0.69, 0.2), (0.2, 0.195, 0.77, 0.32)], 120, (246, 132, 32), mode='key', key=(246, 130, 30), t=(70, 150), speck=.01, gapf=.2),
    photo=ph(0.5, 0.62, 1.0, 0.65), pb=(246, 132, 32), lg=(30, 30, 34), lw=.7, order='LPTCF',
    credit=['A PETER FARRELLY', 'FILM'], ccol=(30, 30, 34), ft='b', vbox=(246, 132, 32), fcol=(30, 30, 34), fin=MINT)

# Road House: a Keys bar after dark, the neon Road House script logo (Ian's image)
std('road-house-2024', ('grad', [(0, (30, 44, 50)), (.6, (16, 22, 26)), (1, (6, 8, 10))]), (120, 236, 246),
    Pic('logos/road-house-title.png', 150),
    photo=ph(0.5, 0.42, 0.75, 1.1), pb=(120, 236, 246), lg=WHT, lw=.4, order='LPgTF', ft='e', vbox=(120, 236, 246),
    vink=(16, 22, 26), fcol=(196, 210, 214), fin=SLIP, dotst=(['NEW', 'RELEASE'], (220, 60, 100), (246, 243, 234)))

# Argylle: navy argyle, the poster's gold dotted capitals
std('argylle-2024', ('grad', [(0, (40, 52, 120)), (.6, (22, 28, 70)), (1, (8, 10, 24))]), (226, 186, 96),
    L((0.14, 0.81, 0.86, 0.895), 76, (230, 192, 100), mode='key', key=(220, 180, 92), t=(70, 160), speck=.005),
    photo=ph(0.5, 0.42, 1.0, 0.9), pb=(226, 186, 96), lg=WHT, lw=.5, order='LPTCF', credit=['A MATTHEW VAUGHN', 'FILM'],
    ccol=(226, 186, 96), ft='a', vbox=(226, 186, 96), vink=(22, 28, 70), fcol=(200, 206, 230), fin=SLIP,
    under=[frame((226, 186, 96), 8, 1.2)])

# Snack Shack: summer-pool blue, the yellow-and-red title logo (Ian's image)
std('snack-shack-2024', ('grad', [(0, (70, 180, 214)), (.6, (34, 120, 160)), (1, (14, 50, 70))]), (252, 220, 50),
    Pic('logos/snack-shack-2024-title.png', 100),
    photo=ph(0.5, 0.12, 1.0, 0.8), pb=WHT, lg=WHT, lw=.8, order='LTPCF', credit=['AN ADAM REHMEIER', 'FILM'], ccol=WHT, ft='b',
    vbox=(200, 30, 30), fcol=WHT, fin=WORN)

# Asphalt City: ambulance white and siren red, condensed red capitals
std('asphalt-city-2024', ('solid', (230, 228, 226)), (204, 40, 32),
    L((0.06, 0.835, 0.58, 0.905), 104, (206, 42, 34), mode='key', key=(200, 40, 32), t=(70, 150), speck=.01),
    photo=ph(0.47, 0.17, 0.6, 0.5), pb=(204, 40, 32), lg=None, lw=.36, order='LPTF', ft='c', vbox=(204, 40, 32),
    fcol=(30, 30, 34), fin=SLIP)

# Love Lies Bleeding: 1989 gym-motel dark, the hot-red italic capitals (typeset: the poster's step down at an angle)
std('love-lies-bleeding-2024', ('grad', [(0, (60, 12, 40)), (.5, (28, 6, 20)), (1, (8, 2, 6))]), (250, 40, 80),
    T('LOVE LIES BLEEDING', 'herbi', 84, (250, 44, 84), track=-.01),
    photo=ph(0.5, 0.3, 0.9, 1.15), pb=(250, 44, 84), lg=WHT, lw=.7, order='LPTCSF', credit=['A ROSE GLASS', 'FILM'],
    ccol=(250, 180, 200), ft='b', vbox=(250, 44, 84), fcol=(220, 200, 210), fin=SLIP, stick=RWD())

# Challengers: violet like her sunglasses, wide Roman capitals (typeset: the poster's are striped)
std('challengers-2024', ('grad', [(0, (140, 70, 170)), (.6, (80, 36, 110)), (1, (24, 10, 36))]), WHT,
    T('CHALLENGERS', 'terb', 80, WHT, track=.16),
    photo=ph(0.5, 0.32, 1.0, 0.6), pb=(250, 230, 120), lg=WHT, lw=.8, order='LPTCF', credit=['A LUCA GUADAGNINO', 'FILM'],
    ccol=(250, 230, 120), ft='a', fcol=WHT, fin=dict(MINT, gloss=.09))

# Red Rooms: a dark-web screen glow, the poster's red condensed capitals
std('red-rooms-2023', ('grad', [(0, (60, 24, 18)), (.6, (30, 12, 10)), (1, (8, 4, 4))]), (214, 70, 50),
    L((0.21, 0.715, 0.79, 0.835), 112, (220, 76, 54), mode='key', key=(196, 70, 50), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.42, 0.9, 0.75), pb=(214, 70, 50), lg=WHT, lw=.8, order='LPTCF', credit=['UN FILM DE', 'PASCAL PLANTE'],
    ccol=(214, 160, 140), ft='d', fcol=(190, 170, 160), fin=SLIP)

# Reunion: police-tape red, the white heavy capitals, the class of whatever behind the tape
std('reunion-2024', ('grad', [(0, (220, 34, 34)), (.6, (150, 16, 18)), (1, (60, 6, 8))]), WHT,
    L((0.09, 0.705, 0.91, 0.795), 92, WHT, mode='key', key=(250, 250, 250), t=(40, 110), speck=.01),
    photo=ph(0.5, 0.33, 1.0, 0.8), pb=(250, 220, 40), lg=WHT, lw=.8, order='LPTSF', ft='a', vbox=(250, 220, 40),
    vink=(150, 16, 18), fcol=WHT, fin=SLIP, stick=flow(dot, 70, ['STAFF', 'PICK'], (236, 130, 40), (30, 20, 10), d=62))

# South Park: The End of Obesity: a TV-movie special, the show's construction-paper cream, black slab and a red OBESITY
std('south-park-the-end-of-obesity-2024', ('solid', (250, 244, 204)), (20, 20, 20),
    [T('SOUTH PARK', 'bonb', 64, (20, 20, 20), bold=.6), TT([('THE END OF', (20, 20, 20)), ('OBESITY', (220, 30, 30))], 'hcnb', 64, sp=.25)],
    photo=ph(0.4, 0.72, 0.72, 1.6), pb=(20, 20, 20), lg=None, lw=.6, order='LPTCF', tgap=8, credit=['A TV SPECIAL'],
    ccol=(220, 30, 30), ft='b', fcol=(20, 20, 20), fin=SLIP)

# Pizza, Beer, and Cigarettes (1998): sun-faded Buenos Aires, orange condensed capitals on black plates (typeset)
std('pizza-beer-and-cigarettes-1998', ('grad', [(0, (210, 170, 96)), (.6, (150, 110, 56)), (1, (60, 40, 20))]), (244, 150, 30),
    T('PIZZA, BIRRA, FASO', 'hcnb', 92, (246, 156, 34), squeeze=.84, bold=.6, box=((18, 16, 14), 12, 9)),
    photo=ph(0.5, 0.77, 1.0, 0.45), pb=(18, 16, 14), lg=(18, 16, 14), lw=.4, order='LTPF', ft='e', fcol=(30, 22, 14), fin=RENTAL,
    seed=1998)

# Red Rocket: a Texas-motel cream, the red script, Mikey in the doughnut float
std('red-rocket-2021', ('solid', (246, 242, 234)), (214, 32, 44),
    L((0.14, 0.715, 0.91, 0.855), 124, (216, 34, 46), mode='key', key=(210, 30, 40), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.32, 0.72, 1.4), pb=(214, 32, 44), lg=(30, 30, 34), lw=.8, order='LPTCF', credit=['A SEAN BAKER', 'FILM'],
    ccol=(30, 30, 34), ft='a', vbox=(214, 32, 44), fcol=(30, 30, 34), fin=SLIP)

# Purple Noon (1960): old Titanus cream, navy-violet capitals, Delon in profile over the forged signature
std('purple-noon-1960', ('solid', (240, 236, 226)), (52, 60, 110),
    L((0.07, 0.16, 0.93, 0.24), 80, (52, 60, 110), mode='key', key=(50, 60, 110), t=(70, 150), speck=.01),
    photo=ph(0.35, 0.55, 0.9, 1.0), pb=(52, 60, 110), lg=(52, 60, 110), lw=.4, order='LPTCSF',
    credit=['ALAIN DELON', 'A FILM BY RENÉ CLÉMENT'], ccol=(120, 60, 120), ft='b', fcol=(52, 60, 110), fin=OLD, seed=1960,
    stick=BAR('59 5386', top='CRIME', fill=(250, 214, 60), ink=(30, 24, 20)))

# Faults: midnight navy, the poster's acid-yellow condensed capitals (typeset: they're stacked on the split face)
std('faults-2014', ('grad', [(0, (24, 34, 80)), (.6, (14, 20, 50)), (1, (4, 6, 16))]), (226, 230, 44),
    T('FAULTS', 'hcnb', 150, (226, 230, 44), squeeze=.78, bold=.6, track=.06),
    photo=ph(0.25, 0.3, 0.6, 0.65), pb=(226, 230, 44), lg=WHT, lw=.6, order='LPTCF', credit=['A RILEY STEARNS', 'FILM'],
    ccol=(226, 230, 44), ft='c', fcol=(180, 190, 220), fin=WORN)

# Searching: laptop-screen dark, the poster's red lower-case
std('searching-2018', ('grad', [(0, (24, 32, 44)), (.6, (14, 18, 26)), (1, (4, 6, 8))]), (232, 34, 34),
    L((0.07, 0.075, 0.91, 0.175), 112, (234, 38, 38), mode='key', key=(230, 30, 30), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.45, 0.9, 0.85), pb=(200, 214, 230), lg=WHT, lw=.8, order='LPTF', ft='b', fcol=(170, 180, 196), fin=SLIP)

# Wyrm: desert sky over a bus stop, fat capitals graded violet to pink like the poster's
std('wyrm-2019', ('grad', [(0, (150, 196, 226)), (.6, (210, 200, 170)), (1, (200, 170, 120))]), (120, 60, 170),
    T('WYRM', 'intbk', 150, (120, 60, 170), grad=[(0, (110, 60, 180)), (1, (226, 80, 150))], track=-.04),
    photo=ph(0.5, 0.78, 1.0, 0.9), pb=(120, 60, 170), studio=['A CHRISTOPHER', 'WINTERBAUER FILM'], scol=(60, 40, 80),
    order='lPTCF', credit=['A COMEDY'], ccol=(200, 60, 120), ft='a', fcol=(60, 40, 80), fin=MINT)

# Puss in Boots: The Last Wish: a fairy-tale night, the poster's gold storybook capitals
std('puss-in-boots-the-last-wish-2022', ('grad', [(0, (40, 30, 70)), (.5, (90, 40, 30)), (1, (20, 10, 10))]), (240, 186, 60),
    [L((0.03, 0.8, 0.97, 0.9), 84, (244, 192, 66), mode='key', key=(232, 176, 60), t=(70, 160), speck=.01),
     T('THE LAST WISH', 'terb', 26, WHT, track=.3)],
    photo=ph(0.38, 0.35, 0.75, 1.05), pb=(240, 186, 60), lg=WHT, lw=.7, order='LPTSF', tgap=10, ft='d', vbox=(240, 186, 60),
    vink=(40, 30, 70), fcol=(230, 214, 200), fin=SLIP, stick=PRC(['$3.99', 'ANIMATION']))

# All of Us Strangers: London-at-night blue, the poster's pale-pink condensed capitals
std('all-of-us-strangers-2023', ('grad', [(0, (24, 46, 76)), (.6, (12, 24, 42)), (1, (4, 8, 14))]), (244, 204, 226),
    [L((0.2, 0.705, 0.8, 0.785), 56, (246, 208, 228), mode='key', key=(240, 200, 222), t=(60, 140), speck=.01),
     L((0.09, 0.785, 0.91, 0.905), 76, (246, 208, 228), mode='key', key=(240, 200, 222), t=(60, 140), speck=.01)],
    photo=ph(0.6, 0.3, 0.84, 1.2), pb=(244, 204, 226), lg=WHT, lw=.7, order='LPTCF', tgap=8, credit=['AN ANDREW HAIGH', 'FILM'],
    ccol=(244, 204, 226), ft='a', fcol=(190, 200, 220), fin=MINT)

# Changeling (2008): white, small black condensed capitals, Jolie under her cloche hat
std('changeling-2008', ('solid', (246, 246, 244)), (24, 24, 26),
    L((0.34, 0.715, 0.83, 0.78), 100, (24, 24, 26), mode='dark', speck=.01, grow=.05),
    photo=ph(0.45, 0.3, 1.0, 0.65), pb=(24, 24, 26), lg=(24, 24, 26), lw=.6, order='LPTCF', credit=['A CLINT EASTWOOD', 'FILM'],
    ccol=(150, 30, 30), ft='b', fcol=(24, 24, 26), fin=SLIP)

# King of New York (1990): black and steel-teal, tall condensed capitals in the poster's gradient (typeset: too dark to lift)
std('king-of-new-york-1990', ('solid', (10, 12, 14)), (120, 186, 196),
    T('KING OF NEW YORK', 'hcnb', 104, (130, 196, 206), squeeze=.8, track=.06, grad=[(0, (190, 236, 240)), (.5, (100, 170, 186)), (1, (40, 90, 110))]),
    photo=ph(0.6, 0.18, 0.9, 1.1), pb=(130, 196, 206), lg=WHT, lw=.7, order='LTPCSF', tgap=8, credit=['CHRISTOPHER WALKEN'],
    ccol=WHT, ft='e', fcol=(160, 176, 180), fin=RENTAL, seed=1990,
    stick=BAR('75 3768', top='THRILLER', fill=(250, 214, 220), ink=(120, 20, 50)))

# Blades of Glory (2007): rink-ice blue, white italic capitals with a blue keyline (typeset: the poster's are skewed)
std('blades-of-glory-2007', ('grad', [(0, (120, 180, 236)), (.6, (40, 100, 190)), (1, (10, 30, 80))]), WHT,
    T('BLADES OF GLORY', 'herbi', 88, WHT, outline=((20, 50, 140), 2.5), track=-.01),
    photo=ph(0.7, 0.2, 0.75, 1.3), pb=(240, 80, 40), lg=WHT, lw=.8, order='L-PTF', ft='a', vbox=(240, 80, 40), fcol=WHT,
    fin=WORN)

# The Hunt (2020): hunting-season orange, the poster's black stencil-heavy capitals
std('the-hunt-2020', ('grad', [(0, (236, 110, 36)), (.6, (190, 70, 20)), (1, (80, 26, 8))]), (20, 16, 14),
    L((0.05, 0.075, 0.95, 0.2), 120, (20, 16, 14), mode='key', key=(28, 20, 16), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.52, 0.9, 0.8), pb=(20, 16, 14), lg=(20, 16, 14), lw=.8, order='LPTF', ft='b', vbox=(20, 16, 14),
    vink=(236, 110, 36), fcol=(20, 16, 14), fin=WORN)

# Eileen: 1964 blood-red and black, the poster's spaced yellow capitals
std('eileen-2023', ('grad', [(0, (100, 14, 18)), (.6, (40, 6, 8)), (1, (10, 4, 4))]), (234, 196, 56),
    L((0.12, 0.815, 0.91, 0.93), 90, (238, 200, 60), mode='key', key=(230, 190, 52), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.12, 0.5, 0.5), pb=(234, 196, 56), lg=WHT, lw=.7, order='LPTF', ft='c', fcol=(200, 180, 170), fin=SLIP)

# Hit Man: sunshine yellow, the poster's orange italic capitals with a dark keyline (typeset: over the red dress)
std('hit-man-2024', ('grad', [(0, (244, 196, 50)), (.6, (210, 150, 30)), (1, (80, 50, 14))]), (240, 110, 30),
    T('HIT MAN', 'intbki', 132, (244, 114, 34), outline=((50, 24, 10), 2.4), track=-.02),
    photo=ph(0.5, 0.25, 1.0, 1.15), pb=(50, 24, 10), lg=(50, 24, 10), lw=.5, order='LPTCSF',
    credit=['A RICHARD LINKLATER', 'FILM'], ccol=(50, 24, 10), ft='b', vbox=(50, 24, 10), vink=(244, 196, 50), fcol=(50, 24, 10),
    fin=SLIP, stick=RWD(fill=(250, 226, 60)))

# Strays: fire-engine red brick, the poster's white blackletter, the Boston terrier with its CENSORED bone
std('strays-2023', ('grad', [(0, (220, 30, 30)), (.6, (150, 14, 16)), (1, (50, 6, 6))]), WHT,
    L((0.11, 0.135, 0.88, 0.345), 116, WHT, mode='key', key=(248, 244, 240), t=(50, 120), speck=.01),
    photo=ph(0.7, 0.6, 0.675, 0.6), pb=WHT, lg=WHT, lw=.8, order='LgPTF', ft='a', vbox=WHT, vink=(150, 14, 16), fcol=WHT,
    fin=SLIP)

# Miller's Girl: a dim study, thin white serif capitals (typeset: the poster's hairline Deco ones break up when lifted)
std('miller-s-girl-2024', ('grad', [(0, (40, 34, 30)), (.6, (20, 18, 16)), (1, (6, 6, 6))]), WHT,
    T("MILLER'S GIRL", 'ter', 92, WHT, track=.06, bold=.4),
    photo=ph(0.5, 0.38, 1.0, 0.75), pb=(214, 196, 160), lg=WHT, lw=.7, order='LTPF', ft='d', fcol=(190, 186, 180), fin=SLIP)

# Sleeping Dogs: cracked-glass slate, wide white geometric capitals like the poster's (typeset: a crack runs through them), Crowe in his beanie
std('sleeping-dogs-2024', ('grad', [(0, (60, 72, 80)), (.6, (30, 36, 42)), (1, (8, 10, 12))]), WHT,
    T('SLEEPING DOGS', 'advb', 76, WHT, track=.2),
    photo=ph(0.5, 0.32, 1.0, 1.25), pb=(200, 210, 214), lg=WHT, lw=.8, order='LPTF', tgap=8, ft='a', fcol=(180, 190, 196),
    fin=SLIP, dotst=(['MYSTERY'], (220, 60, 100), (246, 243, 234)))

# I Used to Be Funny: a misty Niagara pale blue, the poster's lower-case serif
std('i-used-to-be-funny-2024', ('grad', [(0, (220, 234, 238)), (.6, (190, 210, 214)), (1, (120, 140, 140))]), (30, 34, 40),
    L((0.07, 0.055, 0.93, 0.135), 88, (30, 34, 40), mode='dark', speck=.01, grow=.08),
    photo=ph(0.55, 0.6, 0.7, 1.6), pb=(236, 214, 40), lg=(30, 34, 40), lw=.8, order='LPTF', ft='b', fcol=(30, 34, 40), fin=MINT)

# Hell or High Water: West Texas dust, the poster's stacked white condensed capitals (typeset: stacked in mixed sizes)
std('hell-or-high-water-2016', ('grad', [(0, (200, 176, 120)), (.6, (140, 116, 70)), (1, (50, 40, 24))]), WHT,
    TT([('HELL', WHT), ('OR', (60, 40, 20)), ('HIGH WATER', WHT)], 'hcnb', 110, sp=.16, squeeze=.78),
    photo=ph(0.65, 0.55, 0.9, 0.45), pb=(60, 40, 20), lg=(60, 40, 20), lw=.8, order='LPgTF', ft='e', vbox=(60, 40, 20),
    vink=(200, 176, 120), fcol=(40, 30, 20), fin=WORN)

# Sexy Beast (2001): Spanish-villa poolside white and blue, the poster's hot-pink capitals, Winstone baking
std('sexy-beast-2001', ('bands', [(0, .06, (40, 170, 210)), (.06, 1, (246, 246, 244))]), (220, 20, 130),
    L((0.13, 0.52, 0.88, 0.6), 96, (222, 22, 132), mode='key', key=(216, 20, 128), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.88, 0.9, 0.6), pb=(40, 170, 210), lg=(40, 40, 44), lw=.4, order='LPTF', ft='a', fcol=(40, 40, 44),
    fin=RENTAL, seed=2001)

# Hot Fuzz (2007): an explosion behind black, the chrome HOT FUZZ badge logo (Ian's image)
std('hot-fuzz-2007', ('grad', [(0, (240, 140, 40)), (.3, (120, 40, 10)), (1, (12, 8, 6))]), (214, 218, 226),
    Pic('logos/hot-fuzz-2007-title.png', 170),
    photo=ph(0.6, 0.2, 1.0, 1.0), pb=(240, 140, 40), lg=WHT, lw=.6, order='LPTSF', ft='b', vbox=(240, 140, 40), vink=(12, 8, 6),
    fcol=(200, 196, 190), fin=RENTAL, seed=2007, stick=BAR('99 13311', top='CRIME', fill=(232, 228, 214), ink=(40, 40, 44)))

# The Disruptors: a cartoon map's sunny white, the poster's red italic capitals
std('the-disruptors-2024', ('solid', (250, 248, 240)), (226, 40, 40),
    L((0.08, 0.865, 0.93, 0.935), 76, (228, 42, 42), mode='key', key=(224, 40, 40), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.4, 1.0, 0.65), pb=(226, 40, 40), studio=['AN ADAM FRUCCI', 'FILM'], scol=(30, 30, 34), order='lPTCF',
    credit=['A COMEDY'], ccol=(30, 140, 220), ft='c', vbox=(226, 40, 40), fcol=(30, 30, 34), fin=MINT)

# Babes: bubblegum pink, the poster's hot-pink heavy capitals
std('babes-2024', ('solid', (250, 214, 228)), (236, 20, 140),
    L((0.05, 0.035, 0.94, 0.21), 136, (236, 22, 142), mode='key', key=(234, 20, 140), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.6, 1.0, 0.85), pb=(236, 20, 140), lg=(30, 30, 34), lw=.7, order='LTPF', ft='b', vbox=(236, 20, 140),
    fcol=(30, 30, 34), fin=MINT)

# Beverly Hills Cop: Axel F: palm-tree sky blue (like the 1987 tape next door a year on), the film's title logo (Ian's image)
std('beverly-hills-cop-axel-f-2024', ('grad', [(0, (60, 160, 230)), (.6, (40, 110, 190)), (1, (14, 40, 80))]), WHT,
    Pic('logos/beverly-hills-cop-axel-f-2024-title.png', 150),
    photo=ph(0.6, 0.5, 0.9, 0.9), pb=WHT, lg=WHT, lw=.5, order='LPTF', tgap=10, ft='a', vbox=(226, 30, 40), fcol=WHT, fin=SLIP)

# The Bikeriders: 1965 photo-book cream, red slab capitals like the poster's (typeset: the poster's are inline-striped)
std('the-bikeriders-2024', ('solid', (238, 232, 216)), (196, 40, 36),
    [T('THE', 'bonb', 40, (196, 40, 36)), T('BIKERIDERS', 'bonb', 92, (196, 40, 36), bold=.8, track=.02)],
    photo=ph(0.5, 0.42, 1.0, 1.05), pb=(30, 30, 34), lg=(30, 30, 34), lw=.7, order='LPTSF', tgap=8, ft='d', fcol=(30, 30, 34),
    fin=dict(SLIP, warm=.012), stick=flow(dot, 70, ['NEW', 'RELEASE'], (236, 130, 40), (30, 20, 10), d=62))

# Jackpot!: a game-show sky blue and orange, the poster's red outlined capitals
std('jackpot-2024', ('grad', [(0, (40, 150, 220)), (.5, (230, 120, 40)), (1, (120, 40, 10))]), (226, 34, 34),
    L((0.06, 0.575, 0.96, 0.69), 112, (230, 38, 38), mode='key', key=(222, 40, 36), t=(70, 150), speck=.01, outline=((250, 220, 60), 2.4)),
    photo=ph(0.6, 0.28, 0.8, 1.0), pb=(250, 220, 60), lg=WHT, lw=.6, order='L-PTF', ft='a', vbox=(250, 220, 60),
    vink=(120, 40, 10), fcol=WHT, fin=SLIP)

# The Instigators: Boston-harbour blue, acid-yellow italic capitals (typeset: the poster stacks them in two lines)
std('the-instigators-2024', ('grad', [(0, (70, 140, 180)), (.6, (30, 60, 84)), (1, (10, 18, 26))]), (220, 240, 40),
    T('THE INSTIGATORS', 'intbki', 92, (222, 242, 44), track=-.02),
    photo=ph(0.5, 0.2, 1.0, 0.65), pb=(220, 240, 40), lg=WHT, lw=.8, order='LPTF', ft='b', vbox=(220, 240, 40),
    vink=(10, 18, 26), fcol=(200, 214, 222), fin=SLIP)

# Telemarketers: a boxed docuseries, call-centre cream with dollar bills, black capitals on an orange bar
std('telemarketers-2023', ('solid', (246, 226, 190)), (24, 20, 18),
    T('TELEMARKETERS', 'hcnb', 84, (24, 20, 18), bold=.6, box=((240, 120, 40), 12, 10)),
    photo=ph(0.5, 0.35, 1.0, 1.1), pb=(24, 20, 18), lg=(24, 20, 18), lw=.7, order='LPTCSF',
    credit=['THE COMPLETE', 'DOCUSERIES'], ccol=(24, 20, 18), ft='e', fcol=(24, 20, 18), fin=MINT,
    stick=PRC(['$1.99', 'DOCUMENTARY']))

# LaRoy, Texas: a stormy teal sky, a motel-sign script and slab in neon (typeset: the sign won't lift off the sky)
std('laroy-texas-2024', ('grad', [(0, (30, 80, 100)), (.6, (14, 40, 52)), (1, (40, 30, 16))]), (250, 160, 100),
    [T('LaRoy', 'cho', 110, (250, 210, 180), soft=((250, 120, 80), 8, .8), outline=((180, 60, 40), 1.4)), T('TEXAS', 'bonb', 56, (250, 170, 110), soft=((250, 100, 60), 7, .7), track=.1)],
    photo=ph(0.6, 0.8, 1.0, 1.3), pb=(150, 230, 230), lg=WHT, lw=.8, order='LPTF', tgap=10, ft='a', vbox=(250, 160, 100),
    vink=(14, 40, 52), fcol=(200, 214, 220), fin=SLIP)

# The Fugitive (1993): black with a white diagonal streak, tall white condensed capitals, Ford on the run
std('the-fugitive-1993', ('solid', (10, 10, 12)), WHT,
    T('THE FUGITIVE', 'hcnb', 112, WHT, squeeze=.8, bold=.6),
    photo=ph(0.25, 0.25, 0.75, 0.8), pb=(200, 30, 30), lg=None, lw=.36, order='LTPF', ft='b', fcol=(176, 176, 176), fin=RENTAL,
    seed=1993)

# Ol' Dirty Bastard: A Tale of Two Dirtys: denim navy, the poster's huge yellow condensed slab
std('ol-dirty-bastard-a-tale-of-two-dirtys-2024', ('grad', [(0, (40, 54, 90)), (.6, (20, 28, 50)), (1, (8, 10, 18))]), (246, 220, 30),
    [T("OL' DIRTY BASTARD", 'hcnb', 104, (246, 222, 34), squeeze=.84, bold=.6), T('A TALE OF TWO DIRTYS', 'hcnb', 30, WHT, track=.08)],
    photo=ph(0.5, 0.8, 1.0, 0.5), pb=(246, 222, 34), lg=WHT, lw=.8, order='LPTCF', tgap=10, credit=['A DOCUMENTARY'],
    ccol=(246, 222, 34), ft='c', fcol=(200, 206, 220), fin=SLIP)

# Adventures in Babysitting (1987): Chicago skyline at night, the gold italic title with "in Babysitting" in a sash
std('adventures-in-babysitting-1987', ('grad', [(0, (14, 18, 50)), (.6, (8, 10, 30)), (1, (4, 4, 10))]), (240, 196, 70),
    [T('ADVENTURES', 'herbi', 84, (244, 200, 76), outline=((90, 40, 10), 2)), T('IN BABYSITTING', 'herbi', 40, WHT, box=((40, 70, 160), 8, 6))],
    photo=ph(0.6, 0.45, 0.9, 1.15), pb=(240, 196, 70), lg=WHT, lw=.8, order='LPTCSF', tgap=10, credit=['ELISABETH SHUE'],
    ccol=(240, 196, 70), ft='b', vbox=(240, 196, 70), vink=(8, 10, 30), fcol=(200, 200, 220), fin=RENTAL, seed=1987,
    stick=BAR('32 89114', top='COMEDY', fill=(250, 214, 220), ink=(120, 20, 50)))

# Greedy People: small-town sheriff's-office green, a white slab like the poster's (typeset: stacked on the poster)
std('greedy-people-2024', ('grad', [(0, (90, 110, 80)), (.6, (50, 62, 44)), (1, (16, 20, 14))]), WHT,
    T('GREEDY PEOPLE', 'bonb', 92, WHT, bold=.6),
    photo=ph(0.5, 0.55, 1.0, 0.6), pb=(220, 200, 150), lg=WHT, lw=.5, order='LgPTF', ft='a', vbox=(220, 200, 150),
    vink=(16, 20, 14), fcol=(210, 214, 200), fin=SLIP)

# The Grifters (1990): black, the poster's yellow brush capitals with a red streak (typeset: they're slanted)
std('the-grifters-1990', ('solid', (10, 10, 10)), (246, 222, 30),
    T('THE GRIFTERS', 'herbi', 96, (246, 222, 34), shadow=((200, 30, 30), 3, 3), track=-.01),
    photo=ph(0.5, 0.3, 1.0, 0.75), pb=(246, 222, 34), studio=['A STEPHEN FREARS', 'FILM'], scol=(246, 222, 34), order='lPTCF',
    credit=['ANJELICA HUSTON', 'JOHN CUSACK', 'ANNETTE BENING'], ccol=WHT, ft='d', fcol=(176, 176, 176), fin=RENTAL, seed=1990)

# Rebel Ridge: dust-cream poster stock, heavy dark-brown capitals like the poster's (typeset: a rule runs through them)
std('rebel-ridge-2024', ('solid', (232, 216, 192)), (44, 30, 22),
    T('REBEL RIDGE', 'intbk', 92, (44, 30, 22), track=-.03),
    photo=ph(0.35, 0.38, 0.9, 1.25), pb=(44, 30, 22), lg=(44, 30, 22), lw=.8, order='LPTF', ft='a', fcol=(44, 30, 22), fin=SLIP)

# Blink Twice: black, the poster's chunky yellow capitals, Tatum behind the Polaroid
std('blink-twice-2024', ('solid', (12, 12, 12)), (246, 200, 30),
    L((0.04, 0.8, 0.96, 0.875), 104, (246, 202, 34), mode='key', key=(240, 196, 30), t=(70, 150), speck=.01),
    photo=ph(0.6, 0.35, 0.72, 1.6), pb=(246, 200, 30), lg=WHT, lw=.7, order='LTPCSF', credit=['A ZOË KRAVITZ', 'FILM'],
    ccol=(246, 200, 30), ft='b', vbox=(246, 200, 30), vink=(12, 12, 12), fcol=(190, 190, 190), fin=SLIP,
    stick=RWD(fill=(236, 122, 40), ink=(20, 16, 12)))

# What You Wish For: a Colombian villa at dusk, wide-spaced white capitals like the poster's
std('what-you-wish-for-2024', ('grad', [(0, (60, 90, 110)), (.6, (24, 36, 40)), (1, (8, 12, 12))]), WHT,
    T('WHAT YOU WISH FOR', 'adv', 64, WHT, track=.3, bold=.4),
    photo=ph(0.5, 0.5, 0.9, 0.45), pb=(214, 190, 150), lg=WHT, lw=.8, order='LPTF', ft='e', fcol=(190, 200, 204), fin=SLIP)

# Enter the Void (2010): Tokyo neon, the poster's glowing capitals (typeset with the same red-to-yellow neon)
std('enter-the-void-2010', ('grad', [(0, (160, 20, 120)), (.5, (60, 10, 90)), (1, (10, 4, 20))]), (250, 220, 60),
    T('ENTER THE VOID', 'intbk', 92, (250, 220, 60), grad=[(0, (250, 240, 120)), (1, (250, 60, 60))], soft=((250, 60, 160), 9, .9), track=.02),
    photo=ph(0.5, 0.85, 0.9, 1.4), pb=(250, 220, 60), studio=['A GASPAR NOÉ', 'FILM'], scol=(250, 220, 60), order='lPTCF',
    credit=['ADULTS ONLY'], ccol=(250, 120, 200), ft='a', vbox=(250, 220, 60), vink=(60, 10, 90), fcol=(230, 200, 230), fin=WORN)

# Wolfs: winter-diner white, the poster's magenta condensed capitals
std('wolfs-2024', ('solid', (244, 244, 242)), (204, 20, 100),
    L((0.2, 0.155, 0.8, 0.36), 120, (206, 22, 104), mode='key', key=(200, 20, 100), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.68, 1.0, 0.75), pb=(30, 30, 34), lg=(30, 30, 34), lw=.8, order='LPgTF', ft='b', vbox=(204, 20, 100),
    fcol=(30, 30, 34), fin=MINT, dotst=(['STAFF', 'PICK'], (30, 30, 34), (246, 243, 234)))

# In the Company of Men (1997): grey office sky, the poster's mustard lower-case slab, Eckhart in shades
std('in-the-company-of-men-1997', ('grad', [(0, (190, 196, 202)), (.6, (140, 146, 152)), (1, (60, 62, 66))]), (206, 150, 40),
    T('in the company of men', 'bonb', 84, (206, 150, 40), bold=.6),
    photo=ph(0.55, 0.25, 1.0, 0.65), pb=(30, 30, 34), studio=['A NEIL LABUTE', 'FILM'], scol=(30, 30, 34), order='lPTF', tgap=8,
    ft='c', fcol=(30, 30, 34), fin=RENTAL, seed=1997)

# Deadpool & Wolverine: Deadpool red into Wolverine yellow, the comic-book stencil capitals (typeset: over the costumes)
std('deadpool-wolverine-2024', ('grad', [(0, (180, 20, 24)), (.55, (110, 10, 14)), (.56, (230, 190, 30)), (1, (150, 110, 10))]), (226, 30, 34),
    [T('DEADPOOL', 'hcnb', 92, (232, 36, 40), outline=((20, 10, 10), 2.4), bold=.6), T('& WOLVERINE', 'hcnb', 92, (250, 210, 40), outline=((20, 10, 10), 2.4), bold=.6)],
    photo=ph(0.5, 0.3, 1.0, 0.85), pb=(250, 210, 40), lg=WHT, lw=.8, order='LPTF', tgap=8, ft='b', vbox=(20, 10, 10),
    vink=(250, 210, 40), fcol=WHT, fin=dict(SLIP, gloss=.09))

# The Wasp: black with a single red streak, a white italic serif like the poster's (typeset: the lift lost the small "The")
std('the-wasp-2024', ('solid', (10, 10, 10)), WHT,
    T('The Wasp', 'teri', 120, WHT),
    photo=ph(0.4, 0.2, 0.9, 0.9), pb=(200, 30, 30), lg=WHT, lw=.6, order='LPTF', ft='a', fcol=(180, 180, 180), fin=SLIP)

# The 4:30 Movie: 1980s multiplex blue, gold slab "4:30" with "the" and "movie" (typeset: over the cast collage)
std('the-4-30-movie-2024', ('grad', [(0, (90, 160, 210)), (.6, (40, 90, 150)), (1, (14, 30, 60))]), (246, 196, 60),
    TT([('THE', WHT), ('4:30', (246, 200, 66)), ('MOVIE', WHT)], 'bonb', 100, sp=.18),
    photo=ph(0.6, 0.2, 1.0, 1.05), pb=(246, 200, 66), lg=WHT, lw=.4, order='LTPCSF', credit=['A KEVIN SMITH', 'FILM'],
    ccol=(246, 200, 66), ft='d', vbox=(246, 200, 66), vink=(14, 30, 60), fcol=WHT, fin=WORN, stick=RWD(fill=(250, 226, 60)))

# Dune: Part Two: the poster's burnt-orange sun, wide hairline glyph-capitals (typeset like the poster's, which are too thin to lift)
std('dune-part-two-2024', ('grad', [(0, (120, 40, 20)), (.3, (230, 130, 40)), (.6, (190, 90, 30)), (1, (60, 24, 10))]), WHT,
    [T('DUNE', 'adv', 110, WHT, track=.6), T('PART TWO', 'adv', 26, WHT, track=.5)],
    photo=ph(0.5, 0.85, 0.9, 1.2), pb=WHT, lg=WHT, lw=.8, order='LPTCF', tgap=14, credit=['A DENIS VILLENEUVE', 'FILM'],
    ccol=WHT, ft='a', fcol=WHT, fin=dict(MINT, gloss=.1))

# It's What's Inside: party-house dark, chrome italic capitals (typeset: the poster's are chrome-on-photo)
std('it-s-what-s-inside-2024', ('grad', [(0, (50, 36, 30)), (.6, (26, 18, 16)), (1, (8, 6, 6))]), WHT,
    T("IT'S WHAT'S INSIDE", 'herbi', 80, WHT, grad=[(0, (250, 250, 252)), (.5, (180, 186, 196)), (1, (230, 234, 240))], outline=((30, 20, 20), 2)),
    photo=ph(0.5, 0.62, 1.0, 0.65), pb=(236, 120, 60), lg=WHT, lw=.6, order='LPTCF', credit=['A GREG JARDIN', 'FILM'],
    ccol=(236, 120, 60), ft='b', vbox=(236, 120, 60), vink=(8, 6, 6), fcol=(200, 196, 190), fin=SLIP)

# The Last Stop in Yuma County: desert-diner teal, the poster's red wood-type capitals (typeset: they're set on a wave)
std('the-last-stop-in-yuma-county-2024', ('grad', [(0, (150, 196, 186)), (.6, (200, 196, 160)), (1, (140, 110, 70))]), (190, 40, 30),
    [T('THE LAST STOP IN', 'bonb', 40, (190, 40, 30), track=.04), T('YUMA COUNTY', 'bonb', 76, (190, 40, 30), bold=.6)],
    photo=ph(0.5, 0.3, 1.0, 1.1), pb=(190, 40, 30), lg=(40, 30, 24), lw=.8, order='LPTCSF', tgap=8,
    credit=['A FRANCIS GALLUPPI', 'FILM'], ccol=(40, 30, 24), ft='e', vbox=(190, 40, 30), fcol=(40, 30, 24), fin=WORN,
    stick=flow(dot, 70, ['CRIME'], (60, 150, 80), (246, 243, 234), d=62))

# Rillington Place: a boxed BBC miniseries, sepia mugshots, tall white condensed capitals
std('rillington-place-2016', ('grad', [(0, (70, 60, 50)), (.6, (40, 34, 28)), (1, (14, 12, 10))]), WHT,
    L((0.06, 0.43, 0.95, 0.51), 64, WHT, mode='light', speck=.01),
    photo=ph(0.5, 0.18, 1.0, 0.45), pb=(220, 210, 190), lg=WHT, lw=.6, order='LPTCF', credit=['THE COMPLETE', 'MINISERIES'],
    ccol=(220, 210, 190), ft='a', fcol=(190, 180, 170), fin=SLIP)

# The Last Duel: parchment white, the slate-blue Roman capitals, the three of them in ink-black smoke
std('the-last-duel-2021', ('solid', (240, 238, 232)), (40, 60, 80),
    L([(0.43, 0.81, 0.57, 0.845), (0.15, 0.845, 0.85, 0.925)], 84, (40, 60, 80), mode='dark', speck=.01, gapf=.3),
    photo=ph(0.5, 0.25, 1.0, 0.8), pb=(40, 60, 80), lg=(40, 60, 80), lw=.6, order='LPTCF', credit=['A RIDLEY SCOTT', 'FILM'],
    ccol=(150, 30, 30), ft='b', fcol=(40, 60, 80), fin=SLIP)

# Into the Fire: The Lost Daughter: a boxed docuseries, Colorado-prairie grey, wide white capitals
std('into-the-fire-the-lost-daughter-2024', ('grad', [(0, (120, 126, 120)), (.6, (64, 66, 58)), (1, (20, 20, 18))]), WHT,
    [T('INTO THE FIRE', 'adv', 70, WHT, track=.12, bold=.4), T('THE LOST DAUGHTER', 'adv', 30, WHT, track=.2)],
    photo=ph(0.4, 0.35, 0.9, 0.5), pb=(200, 40, 40), lg=WHT, lw=.6, order='LPTCF', tgap=10,
    credit=['THE COMPLETE', 'DOCUSERIES'], ccol=(214, 200, 180), ft='c', fcol=(200, 200, 194), fin=MINT)

# Jailbreak: Love on the Run: two mugshot halves, white rounded capitals (typeset: over the faces)
std('jailbreak-love-on-the-run-2024', ('grad', [(0, (140, 124, 110)), (.6, (80, 68, 58)), (1, (24, 20, 16))]), WHT,
    [T('JAILBREAK', 'advb', 40, WHT, track=.2), T('LOVE ON THE RUN', 'advb', 76, WHT, track=.02)],
    photo=ph(0.5, 0.2, 1.0, 1.15), pb=WHT, lg=(214, 40, 40), lw=.7, order='LTPCSF', tgap=10,
    credit=['A TRUE-CRIME', 'DOCUMENTARY'], ccol=(240, 214, 200), ft='b', fcol=(220, 210, 200), fin=MINT,
    stick=flow(dot, 70, ['NEW', 'RELEASE'], (236, 130, 40), (30, 20, 10), d=62))

# Into the Night (1985): LA at night under a violet sky, a scrawled white script (typeset)
std('into-the-night-1985', ('grad', [(0, (90, 60, 160)), (.4, (30, 26, 70)), (1, (6, 6, 14))]), WHT,
    T('into the night', 'cho', 120, WHT),
    photo=ph(0.5, 0.5, 1.0, 0.6), pb=(200, 40, 60), lg=WHT, lw=.6, order='LPTCF', credit=['JEFF GOLDBLUM', 'MICHELLE PFEIFFER'],
    ccol=(200, 180, 240), ft='a', fcol=(180, 176, 200), fin=RENTAL, seed=1985)

# The Killer (2024): Paris-grey, the poster's blood-red italic capitals with the small stacked THE (typeset)
std('the-killer-2024', ('grad', [(0, (210, 210, 210)), (.6, (150, 150, 152)), (1, (40, 40, 44))]), (196, 20, 24),
    [T('THE', 'herbi', 40, (196, 20, 24)), T('KILLER', 'intbki', 130, (196, 20, 24), track=-.02)],
    photo=ph(0.6, 0.6, 1.0, 0.75), pb=(196, 20, 24), lg=(30, 30, 34), lw=.7, order='LPTCF', tgap=8,
    credit=['A JOHN WOO', 'FILM'], ccol=(30, 30, 34), ft='d', vbox=(196, 20, 24), fcol=(30, 30, 34), fin=SLIP)

# Killer Heat: Greek-island teal, huge cream serif capitals like the poster's (typeset: they fade into the sky)
std('killer-heat-2024', ('grad', [(0, (60, 160, 160)), (.6, (40, 110, 110)), (1, (14, 40, 40))]), (244, 236, 214),
    T('KILLER HEAT', 'dsc', 100, (244, 236, 214)),
    photo=ph(0.5, 0.75, 1.0, 1.25), pb=(244, 236, 214), lg=WHT, lw=.8, order='L-PTF', ft='a', fcol=(220, 236, 232), fin=SLIP)

# Brothers: road-trip orange, the poster's battered yellow capitals on black
std('brothers-2024', ('grad', [(0, (234, 150, 30)), (.6, (190, 110, 20)), (1, (80, 40, 8))]), (246, 230, 40),
    T('BROTHERS', 'hcnb', 140, (246, 232, 44), squeeze=.84, rough=.3, box=((20, 18, 14), 12, 10)),
    photo=ph(0.6, 0.25, 0.72, 1.6), pb=(20, 18, 14), lg=(20, 18, 14), lw=.7, order='LPTSF', ft='b', vbox=(20, 18, 14),
    vink=(246, 232, 44), fcol=(20, 18, 14), fin=WORN, stick=RWD())

# A Woman Under the Influence (1974): the dusty-rose still, black heavy capitals like the poster's (typeset: the lift broke up)
std('a-woman-under-the-influence-1974', ('grad', [(0, (200, 140, 140)), (.6, (150, 96, 96)), (1, (60, 34, 34))]), (20, 18, 18),
    [T('A WOMAN', 'intbk', 100, (20, 18, 18), track=-.03), T('UNDER THE INFLUENCE', 'dsc', 40, WHT)],
    photo=ph(0.5, 0.55, 1.0, 0.45), pb=(20, 18, 18), studio=['A JOHN CASSAVETES', 'FILM'], scol=(20, 18, 18), order='lPTCF',
    tgap=10, credit=['GENA ROWLANDS', 'PETER FALK'], ccol=WHT, ft='e', fcol=(30, 20, 20), fin=OLD, seed=1974)

# Joker: Folie à Deux: teal and clown-red, tall white condensed capitals (typeset: small on the poster)
std('joker-folie-a-deux-2024', ('grad', [(0, (40, 110, 116)), (.6, (20, 56, 60)), (1, (6, 16, 18))]), WHT,
    [T('JOKER', 'hcnb', 140, WHT, squeeze=.78, bold=.5), T('FOLIE À DEUX', 'hcnb', 36, (220, 40, 50), track=.2)],
    photo=ph(0.5, 0.45, 1.0, 1.4), pb=(220, 40, 50), lg=WHT, lw=.6, order='LPTF', tgap=10, ft='a', vbox=(220, 40, 50),
    fcol=(200, 214, 214), fin=SLIP)

# Woman of the Hour: 1970s game-show orange in the dark, a cream swash serif (typeset like the poster's)
std('woman-of-the-hour-2024', ('grad', [(0, (30, 20, 14)), (.5, (110, 50, 20)), (1, (14, 8, 6))]), (246, 226, 190),
    T('Woman of the Hour', 'terbi', 80, (246, 226, 190)),
    photo=ph(0.5, 0.5, 0.9, 1.0), pb=(240, 140, 40), lg=WHT, lw=.8, order='LTPSF', ft='b', vbox=(240, 140, 40), vink=(14, 8, 6),
    fcol=(220, 200, 180), fin=SLIP, stick=flow(dot, 70, ['STAFF', 'PICK'], (40, 110, 150), (246, 243, 234), d=62))

# A Different Man: black stage, a red condensed serif like the poster's (typeset: the lift broke up)
std('a-different-man-2024', ('solid', (10, 10, 10)), (200, 40, 30),
    T('A DIFFERENT MAN', 'dsc', 92, (206, 44, 34), squeeze=.8),
    photo=ph(0.5, 0.45, 1.0, 0.65), pb=(200, 40, 30), lg=WHT, lw=.6, order='LPTF', ft='c', fcol=(180, 180, 180), fin=SLIP)

# Magpie: dark teal close-up, yellow serif capitals like the poster's (typeset: the lift broke up)
std('magpie-2024', ('grad', [(0, (40, 90, 90)), (.6, (18, 40, 40)), (1, (6, 12, 12))]), (240, 200, 60),
    T('MAGPIE', 'terb', 120, (244, 206, 66), track=.08),
    photo=ph(0.4, 0.55, 1.0, 0.85), pb=(240, 200, 60), lg=WHT, lw=.8, order='LgPTF', ft='b', fcol=(190, 206, 206), fin=SLIP)

# My Old Ass: lakeside-cabin flannel blue, chunky yellow condensed capitals (typeset: stacked word by word on the poster)
std('my-old-ass-2024', ('grad', [(0, (50, 90, 170)), (.6, (30, 50, 100)), (1, (10, 16, 36))]), (250, 228, 30),
    T('MY OLD ASS', 'hcnb', 140, (250, 228, 30), squeeze=.8, bold=.6),
    photo=ph(0.2, 0.3, 0.6, 0.9), pb=(250, 228, 30), lg=WHT, lw=.8, order='LPTCF', credit=['A MEGAN PARK', 'FILM'],
    ccol=(250, 228, 30), ft='a', vbox=(250, 228, 30), vink=(30, 50, 100), fcol=WHT, fin=SLIP)

# The Servant (1963): black, a hand-mirror holding two faces, the poster's cream condensed capitals
std('the-servant-1963', ('solid', (10, 10, 10)), (236, 210, 180),
    L((0.08, 0.8, 0.93, 0.92), 100, (238, 212, 182), mode='key', key=(232, 204, 176), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.35, 1.0, 1.05), pb=(236, 210, 180), studio=['A JOSEPH LOSEY', 'FILM'], scol=(236, 210, 180), order='lPTCSF',
    credit=['DIRK BOGARDE', 'JAMES FOX'], ccol=WHT, ft='d', fcol=(180, 170, 160), fin=OLD, seed=1963,
    stick=PRC(['$2.99', 'DRAMA']))

# Topkapi (1964): Istanbul sky blue, a tall black hand-drawn title (typeset: it runs into the art)
std('topkapi-1964', ('grad', [(0, (70, 170, 230)), (.6, (230, 220, 200)), (1, (200, 120, 90))]), (20, 20, 20),
    T('Topkapi', 'dsc', 140, (20, 20, 20), squeeze=.8),
    photo=ph(0.5, 0.45, 1.0, 1.2), pb=(20, 20, 20), lg=(20, 20, 20), lw=.8, order='LPTCF',
    credit=['MELINA MERCOURI', 'PETER USTINOV'], ccol=(200, 40, 40), ft='a', fcol=(20, 20, 20), fin=OLD, seed=1964)

# The Critic: theatre-programme cream, wide black condensed capitals like the poster's (typeset: the lift broke up), McKellen under the marquee
std('the-critic-2024', ('solid', (240, 228, 206)), (20, 18, 16),
    T('THE CRITIC', 'hcnb', 104, (20, 18, 16), track=.3, bold=.5),
    photo=ph(0.5, 0.15, 0.72, 1.7), pb=(20, 18, 16), lg=(20, 18, 16), lw=.6, order='LPTF', ft='b', fcol=(20, 18, 16), fin=SLIP)

# What Jennifer Did: a true-crime documentary, a face split in shadow and red, wide white capitals
std('what-jennifer-did-2024', ('grad', [(0, (60, 14, 14)), (.6, (24, 6, 6)), (1, (6, 2, 2))]), WHT,
    T('WHAT JENNIFER DID', 'advb', 64, WHT, track=.12),
    photo=ph(0.4, 0.3, 1.0, 1.1), pb=(220, 40, 40), lg=WHT, lw=.7, order='LTPCSF', credit=['A TRUE-CRIME', 'DOCUMENTARY'],
    ccol=(220, 40, 40), ft='e', fcol=(190, 176, 176), fin=MINT, stick=RWD(fill=(236, 122, 40), ink=(20, 16, 12)))

# Trainwreck (2015): grey studio backdrop, the poster's yellow condensed capitals
std('trainwreck-2015', ('grad', [(0, (200, 200, 200)), (.6, (140, 140, 144)), (1, (50, 50, 54))]), (248, 220, 30),
    L((0.08, 0.04, 0.92, 0.155), 112, (250, 222, 34), mode='key', key=(240, 214, 40), t=(70, 160), speck=.01, outline=((40, 40, 44), 1.8)),
    photo=ph(0.5, 0.6, 0.9, 1.3), pb=(248, 220, 30), lg=(30, 30, 34), lw=.6, order='LPTF', ft='a', vbox=(248, 220, 30),
    vink=(30, 30, 34), fcol=(30, 30, 34), fin=WORN)

# An Inspector Calls (1954): black with a painted yellow glow, a yellow brush script (typeset: it's on a slant)
std('an-inspector-calls-1954', ('grad', [(0, (230, 200, 60)), (.25, (60, 50, 30)), (1, (10, 10, 10))]), (246, 222, 40),
    T('An Inspector Calls', 'curbi', 76, (246, 222, 40), outline=((20, 16, 10), 2)),
    photo=ph(0.5, 0.25, 0.9, 0.8), pb=(246, 222, 40), studio=['ALASTAIR SIM'], scol=(20, 16, 10), order='lPTCF',
    credit=['FROM THE PLAY BY', 'J. B. PRIESTLEY'], ccol=(246, 222, 40), ft='b', fcol=(180, 176, 160), fin=OLD, seed=1954)

# The Hitcher (1986): a highway under storm-blue sky, the slashed white capitals (typeset with a slant)
std('the-hitcher-1986', ('grad', [(0, (40, 70, 130)), (.5, (20, 34, 66)), (1, (6, 8, 14))]), WHT,
    [T('THE', 'herbi', 40, WHT), T('HITCHER', 'intbki', 120, WHT, rough=.4, track=-.02)],
    photo=ph(0.5, 0.15, 1.0, 0.5), pb=WHT, studio=['A ROBERT HARMON', 'FILM'], scol=(200, 60, 60), order='lPTCF', tgap=8,
    credit=['RUTGER HAUER', 'C. THOMAS HOWELL'], ccol=(200, 60, 60), ft='c', fcol=(170, 180, 200), fin=RENTAL, seed=1986)

# Juror #2: courthouse black and lamp-gold, the poster's gold serif
std('juror-2-2024', ('grad', [(0, (50, 36, 22)), (.6, (22, 16, 10)), (1, (6, 4, 2))]), (236, 206, 150),
    L((0.11, 0.29, 0.89, 0.4), 100, (238, 210, 156), mode='key', key=(232, 204, 150), t=(70, 160), speck=.01),
    photo=ph(0.5, 0.72, 0.72, 1.15), pb=(236, 206, 150), lg=WHT, lw=.6, order='LPTCF', credit=['A CLINT EASTWOOD', 'FILM'],
    ccol=(236, 206, 150), ft='b', vbox=(236, 206, 150), vink=(22, 16, 10), fcol=(210, 200, 186), fin=SLIP,
    dotst=(['DRAMA'], (220, 60, 100), (246, 243, 234)))

# Venom: The Last Dance: black symbiote tendrils, chrome capitals and a scrawled subtitle (typeset)
std('venom-the-last-dance-2024', ('grad', [(0, (60, 50, 60)), (.5, (24, 20, 26)), (1, (60, 10, 10))]), WHT,
    [T('VENOM', 'intbk', 120, WHT, grad=[(0, (250, 250, 252)), (.5, (150, 156, 170)), (1, (220, 224, 232))], outline=((10, 10, 12), 2)),
     T('THE LAST DANCE', 'herbi', 40, WHT, track=.06)],
    photo=ph(0.5, 0.4, 1.0, 0.6), pb=(200, 30, 30), lg=WHT, lw=.8, order='LPgTF', tgap=10, ft='a', vbox=(200, 30, 30),
    fcol=(200, 196, 200), fin=SLIP)

# Carry-On: airport-uniform blue, red spaced capitals like the poster's (typeset: the lift broke up)
std('carry-on-2024', ('grad', [(0, (80, 120, 150)), (.6, (36, 60, 80)), (1, (10, 18, 26))]), (220, 30, 30),
    T('CARRY-ON', 'hcnb', 96, (226, 34, 34), track=.3, bold=.5),
    photo=ph(0.5, 0.35, 1.0, 0.75), pb=(220, 30, 30), lg=WHT, lw=.8, order='LTPF', ft='d', vbox=(220, 30, 30),
    fcol=(200, 214, 224), fin=SLIP)

# The Order: white with the torn flag, the poster's blood-red condensed capitals
std('the-order-2024', ('solid', (246, 244, 240)), (170, 20, 24),
    L((0.09, 0.835, 0.91, 0.955), 116, (176, 22, 26), mode='key', key=(170, 20, 24), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.35, 0.84, 1.25), pb=(170, 20, 24), lg=(30, 30, 34), lw=.7, order='LPTF', ft='a', vbox=(170, 20, 24),
    fcol=(30, 30, 34), fin=SLIP)

# Gladiator II: arena embers, white Roman capitals with a gold II (typeset: they sit over the arena)
std('gladiator-ii-2024', ('grad', [(0, (60, 50, 40)), (.5, (100, 40, 16)), (1, (20, 8, 4))]), WHT,
    TT([('GLADIATOR', WHT), ('II', (226, 186, 90))], 'ter', 96, sp=.2, track=.08),
    photo=ph(0.5, 0.28, 0.8, 1.6), pb=(226, 186, 90), lg=WHT, lw=.6, order='LPTCSF', credit=['A RIDLEY SCOTT', 'FILM'],
    ccol=(226, 186, 90), ft='b', vbox=(226, 186, 90), vink=(20, 8, 4), fcol=(220, 206, 190), fin=dict(SLIP, gloss=.09),
    stick=flow(dot, 70, ['NEW', 'RELEASE'], (60, 150, 80), (246, 243, 234), d=62))

# Misery (1990): snowbound night blue, red serif capitals like the poster's (typeset: the speckled snow broke the lift), the farmhouse lit in the snow
std('misery-1990', ('grad', [(0, (40, 80, 120)), (.5, (12, 26, 46)), (1, (4, 8, 14))]), (210, 30, 34),
    T('MISERY', 'dsc', 112, (216, 34, 38), squeeze=.9),
    photo=ph(0.5, 0.8, 0.9, 0.45), pb=(210, 30, 34), lg=WHT, lw=.7, order='LPTF', ft='e', fcol=(170, 186, 206), fin=RENTAL,
    seed=1990)



# =====================================================================================
# Disney and Pixar: the white clamshell.  Ian's rule (16 Nov 2026): every Disney or Pixar film gets
# this box, laid out the way the 1990s Disney clamshell spines were: artwork running the full length,
# a black diamond at the head, the studio logo reading down, the title in the film's own logo lettering,
# a character portrait in a red diamond near the foot, then CC, VHS and the number.  The case itself
# (white caps, sleeve, extra height and thickness) is added by finish_vhs(kind='clam').
# =====================================================================================
def head_diamond(lines, h=150):
    """a tall black diamond with a silver sheen and keyline, holding plain type that reads down the spine"""
    def fn(im, W, y0, rng):
        cx, cy, rx, ry = W / 2 * S, (y0 + h / 2) * S, W * 0.27 * S, h / 2 * S
        m = Image.new('L', im.size, 0)
        pts = [(cx, cy - ry), (cx + rx, cy), (cx, cy + ry), (cx - rx, cy)]
        ImageDraw.Draw(m).polygon(pts, fill=255)
        yy, xx = np.mgrid[0:im.height, 0:im.width].astype(np.float32)
        t = (xx - cx + (yy - cy) * 0.55) / (rx * 0.9)  # slanted bands of sheen, as on foil
        sheen = 14 + 70 * np.exp(-((t + 0.25) / 0.22) ** 2) + 40 * np.exp(-((t - 0.55) / 0.16) ** 2)
        fill = Image.fromarray(np.dstack([sheen, sheen, sheen * 1.04, np.full_like(sheen, 255)]).clip(0, 255).astype(np.uint8), 'RGBA')
        fill.putalpha(m); im.alpha_composite(fill)
        d = ImageDraw.Draw(im)
        d.line(pts + [pts[0]], fill=(226, 228, 232, 255), width=int(1.8 * S), joint='curve')
        ims = []
        for t_, sz in lines:
            i_ = T(t_, 'terb', sz, (246, 246, 242), track=.03).render(1.0); p = int((10 + sz * 0.12) * S)
            ims.append(rot(i_.crop((p, p, i_.width - p, i_.height - p))))
        tot = sum(i.width for i in ims) + 3 * S * (len(ims) - 1)
        x = cx + tot / 2
        for i_ in ims:
            x -= i_.width; im.alpha_composite(i_, (int(x), int(cy - i_.height / 2))); x -= 3 * S
    return Fn(fn, h)


def head_emblem(path, h):
    """the head emblem placed from an image file in logos/ (Ian's photo of it, squared up); never redrawn"""
    src = Image.open(REPO + path).convert('RGBA')

    def fn(im, W, y0, rng):
        e = src.resize((int(h * S * src.width / src.height), int(h * S)), Image.LANCZOS).filter(ImageFilter.UnsharpMask(4, 90, 2))
        im.alpha_composite(e, (int(W * S / 2 - e.width / 2), int(y0 * S)))
    return Fn(fn, h)


def vlogo(id, color, length, path=None):
    """the studio's logo file from logos/, in one ink, turned to read down the spine"""
    src = Image.open(REPO + (path or FILMS[id]['logo'])).convert('RGBA')
    big = src.resize((int(length * S), int(length * S * src.height / src.width)), Image.LANCZOS)
    a = np.asarray(big).astype(np.float32) / 255
    m = np.clip((cv2.GaussianBlur(a[..., 3], (0, 0), 0.6) - 0.5) * 3 + 0.5, 0, 1)
    big = rot(colorize(Image.fromarray((m * 255).astype(np.uint8)), color))

    def fn(im, W, y0, rng):
        sh = Image.new('RGBA', big.size, (0, 0, 0, 0)); sh.putalpha(big.getchannel('A').point(lambda v: int(v * .55)))
        x, y = int(W * S / 2 - big.width / 2), int(y0 * S)
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(1.2 * S)), (x + S, y + S))
        im.alpha_composite(big, (x, y))
    return Fn(fn, length)


# Framing for face pictures whose face is off-centre or too big for the diamond (Ian, 26 Nov 2026):
# id -> (fx, fy, zoom): the point of the picture (fractions) put at the diamond's centre, and the scale
# relative to filling the frame (under 1 shows more of the picture; any gap is filled with a blurred copy).
FACE_FIT = {
    'ratatouille-2007': (.52, .44, .54),
    'lilo-stitch-2002': (.46, .50, .54),
    'the-jungle-book-1967': (.50, .52, .54),
    'chicken-little-2005': (.56, .58, .66),
    'lady-and-the-tramp-1955': (.62, .46, .70),
    'the-lion-king-1994': (.56, .42, .80),
    'toy-story-2-1999': (.58, .58, .74),
    'pinocchio-1940': (.50, .50, .72),
    'the-rescuers-down-under-1990': (.36, .46, .66),
    'zootopia-2016': (.46, .43, .68),
    'bambi-1942': (.50, .50, .72),
    'fantasia-2000-2000': (.48, .50, .72),
    'the-sword-in-the-stone-1963': (.50, .50, .70),
    'fantasia-1940': (.50, .50, .70),
    'brave-2012': (.54, .45, .58),
    'brother-bear-2003': (.56, .45, .62),
    'big-hero-6-2014': (.50, .50, .70),
    'inside-out-2015': (.52, .50, .62),
    'the-rescuers-1977': (.40, .52, .74),
    'the-wild-2006': (.50, .47, .46),
    'sleeping-beauty-1959': (.50, .56, .80),
}


def face_crop(path, w, h, squash=1.2, fit=None):
    """Ian's own face picture, filled into a w x h frame: cropped about its centre to the frame's shape,
    after letting a wide or tall picture squeeze by up to `squash` so less of it is cut away.
    With fit=(fx, fy, zoom) the picture is scaled to zoom x a full fill and centred on (fx, fy) instead."""
    img = Image.open(path).convert('RGB'); iw, ih = img.size
    if fit:
        fx, fy, zoom = fit; w, h = int(w), int(h)
        sc = max(w / iw, h / ih) * zoom; nw, nh = int(iw * sc), int(ih * sc)
        x, y = w / 2 - fx * nw, h / 2 - fy * nh
        x = int(min(0, max(w - nw, x)) if nw >= w else x)   # no gap where the picture is big enough
        y = int(min(0, max(h - nh, y)) if nh >= h else y)
        a = np.asarray(img.resize((nw, nh), Image.LANCZOS))
        # any gap is filled by carrying the picture's own edge outwards, softened so it reads as background
        pad = [max(0, y), max(0, h - y - nh), max(0, x), max(0, w - x - nw)]   # top, bottom, left, right
        if any(pad):
            big = cv2.copyMakeBorder(a, *pad, cv2.BORDER_REPLICATE)
            soft = cv2.GaussianBlur(big, (0, 0), w / 18)
            m = np.zeros(big.shape[:2], np.float32); m[pad[0]:pad[0] + nh, pad[2]:pad[2] + nw] = 1
            m = cv2.GaussianBlur(m, (0, 0), w / 40)[..., None]
            m = np.maximum(m, cv2.erode(np.pad(np.ones((nh, nw), np.float32), ((pad[0], pad[1]), (pad[2], pad[3]))), np.ones((3, 3)))[..., None])
            a = (big * m + soft * (1 - m)).astype(np.uint8)
            x, y = x - pad[2], y - pad[0]   # where the padded picture's corner sits in the frame
        return Image.fromarray(a).crop((-x, -y, -x + w, -y + h))
    a, r = w / h, iw / ih
    if r > a:   # wider than the frame: keep up to a*squash of the width, centred
        cw = min(iw, ih * a * squash); box = ((iw - cw) / 2, 0, (iw + cw) / 2, ih)
    else:       # taller than the frame
        ch_ = min(ih, iw / a * squash); box = (0, (ih - ch_) / 2, iw, (ih + ch_) / 2)
    return img.resize((int(w), int(h)), Image.LANCZOS, box=box)


def portrait(box, h, border=(214, 30, 40), inner=(250, 214, 60)):
    """a crop of the poster in a red diamond frame; `box` may instead be the path of a face picture
    (Ian's, in spinegen/faces/), which is used whole"""
    def fn(im, W, y0, rng):
        w_ = W * 0.80  # a true diamond: clearly taller than it is wide, not a square on its corner
        if isinstance(box, str):
            c = face_crop(box, w_ * S, h * S, fit=FACE_FIT.get(os.path.basename(box)[:-4]))
        else:
            cov = Image.open(CUR['cover']).convert('RGB'); cw, ch = cov.size
            c = cov.crop((int(box[0] * cw), int(box[1] * ch), int(box[2] * cw), int(box[3] * ch))).resize((int(w_ * S), int(h * S)), Image.LANCZOS)
        c = c.filter(ImageFilter.UnsharpMask(3, 60, 2)).convert('RGBA')
        m = Image.new('L', c.size, 0); d = ImageDraw.Draw(m)
        pts = [(c.width / 2, 0), (c.width, c.height / 2), (c.width / 2, c.height), (0, c.height / 2)]
        d.polygon(pts, fill=255); c.putalpha(m)
        d2 = ImageDraw.Draw(c)
        d2.line(pts + [pts[0]], fill=tuple(border) + (255,), width=int(4.5 * S), joint='curve')
        k = 0.93; q = [(c.width / 2 + (x - c.width / 2) * k, c.height / 2 + (y - c.height / 2) * k) for x, y in pts]
        d2.line(q + [q[0]], fill=tuple(inner) + (255,), width=int(1.2 * S))
        c.putalpha(m)
        im.alpha_composite(c, (int((W - w_) / 2 * S), int(y0 * S)))
    return Fn(fn, h)


def ccbox(col, w=30, h=20):
    def fn(im, W, y0, rng):
        d = ImageDraw.Draw(im)
        x0 = (W - w) / 2 * S
        d.rounded_rectangle([x0, y0 * S, x0 + w * S, (y0 + h) * S], radius=4 * S, fill=tuple(col) + (255,))
        t = T('CC', 'intxb', 13, (20, 20, 24) if sum(col) > 380 else (240, 240, 236)).render(1.0)
        p = int((10 + 13 * 0.12) * S); t = t.crop((p, p, t.width - p, t.height - p))
        im.alpha_composite(t, (int(W * S / 2 - t.width / 2), int((y0 + h / 2) * S - t.height / 2)))
    return Fn(fn, h)


EMBLEM = 'logos/classics-diamond.png'  # Ian's own photo of the clamshell head emblem; without the file a plain diamond is drawn
FACES = 'spinegen/faces/'  # Ian's own face pictures for the red diamond, <id>.png; one there beats the spec's poster crop


def disney(id, bg, title, face, lcol=(250, 214, 80), head=(('VHS', 30), ('2026', 21)), ink=WHT, cat=None, lpath=None, fin=None, studio=True, **kw):
    if os.path.exists(REPO + FACES + id + '.png'):
        face = REPO + FACES + id + '.png'
    W = int(round(w_for(FILMS[id].get('runtime')) * 1.15))  # a clamshell is a thicker box (1.26 was tried; Ian wanted it a tad slimmer)
    items = [Gap(4), Gap(10), (head_emblem(EMBLEM, int(W * .84)) if os.path.exists(REPO + EMBLEM) else head_diamond(head, int(W * .78))), Gap(22)] + ([vlogo(id, lcol, int(W * .62), lpath), Gap(22)] if studio else []) + [  # studio=False when the title logo already carries the studio's name
             Flex(.5), V(title if isinstance(title, list) else [title], gap=10), Flex(.7),
             portrait(face, int(W * 1.12)), Gap(16), ccbox(ink), Gap(12),
             tiny(['VHS'], ink, font='intsb', size=22, track=.04), Gap(8), catno(cat or catfor(id)[:4], ink, size=20)]
    kw.setdefault('side', 22)
    add(id, bg, items, fin=fin or dict(CLAM), W=W, notch=False, top=16, bot=26, **kw)


# Toy Story 5: bedroom-wall blue; the poster's own logo taken apart and laid along the spine the way the
# Toy Story tapes did it: TOY, then the red STORY plate, then the number.
def _soft(m, r=1.4):
    return np.clip((cv2.GaussianBlur(m.astype(np.float32), (0, 0), r) - 0.5) * 4 + 0.5, 0, 1)


def _biggest(m):
    n, lab, st, _ = cv2.connectedComponentsWithStats(m.astype(np.uint8), connectivity=8)
    return lab == (1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))) if n > 1 else m


def ts_letters(rgb):
    """yellow letters with their blue edge, off the sky and off the red plate"""
    r, g, b = [rgb[..., i].astype(np.int32) for i in range(3)]
    yel = (r > 170) & (g > 130) & (b < 130) & (r - b > 90)
    blu = (b > 110) & (r < 100) & (b - r > 70)
    m = cv2.morphologyEx((yel | blu).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    m = _biggest(m)
    filled = np.zeros_like(m, np.uint8)
    cs, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(filled, cs, -1, 1, -1)
    hole = (filled == 1) & ~(yel | blu) & (r > 95)  # the sky showing through the O stays a hole
    return rgb, _soft(filled.astype(bool) & ~cv2.erode(hole.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool))


def ts_plate(y0f, y1f):
    """the red plate with STORY on it; the bits of TOY and the 5 that overlap it are painted back to red"""
    def fn(rgb):
        r, g, b = [rgb[..., i].astype(np.int32) for i in range(3)]
        red = (r > 130) & (g < 80) & (b < 90)
        hull = np.zeros(red.shape, np.uint8)
        pts = cv2.findNonZero(_biggest(cv2.morphologyEx(red.astype(np.uint8), cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))).astype(np.uint8))
        cv2.fillConvexPoly(hull, cv2.convexHull(pts), 1)
        h = rgb.shape[0]
        band = np.zeros(red.shape, bool); band[int(y0f * h):int(y1f * h)] = True  # the rows holding STORY
        keep = red | (band & (hull == 1))
        out = rgb.copy(); out[(hull == 1) & ~keep] = np.median(rgb[red], axis=0).astype(np.uint8)
        return out, _soft(hull)
    return fn


disney('toy-story-5-2026', ('strip', dict(x0=.0, blur=14, wash=((36, 124, 242), .6))), fin=dict(CLAM, vivid=.3),
       title=LC([(0.375, 0.064, 0.625, 0.146), (0.380, 0.126, 0.610, 0.190), (0.450, 0.168, 0.550, 0.250)], 170, gapf=.05,
          cuts=[ts_letters, ts_plate(.30, .68), ts_letters]),
       face=ph(.335, .305, .19, 1.4))

# Hoppers: the poster's yellow all the way down, its glitchy black lettering
disney('hoppers-2026', ('grad', [(0, (255, 214, 28)), (.6, (255, 202, 18)), (1, (252, 178, 10))]), fin=dict(CLAM, vivid=.22),
       title=L(tb('hoppers-2026'), 120, (20, 18, 16), speck=.001), face=ph(.5, .305, .22, 1.4), lcol=(20, 18, 16), ink=(20, 18, 16))

# Zootopia 2: the film's own title logo (Ian supplied the image: logos/zootopia-2-title.png, kept on its
# night-blue field and feathered at the edges), on a spine graded to the same blues
disney('zootopia-2-2025', ('grad', [(0, (8, 8, 34)), (.5, (12, 12, 50)), (1, (10, 16, 46))]),
       Pic('logos/zootopia-2-title.png', 226), ph(.47, .705, .2, 1.4), lcol=WHT, side=4, studio=False)

# ----- 2024 Pixar clamshells -----
_lum3 = lambda a: a[..., 0] * .299 + a[..., 1] * .587 + a[..., 2] * .114


def key_cut(test, soft=1.4):
    """an LC cut: keep the pixels where test(rgb float 0..1 array) is true, in their own colours"""
    def fn(rgb):
        a = rgb.astype(np.float32) / 255
        m = test(a).astype(np.float32)
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        n, lab, st, _ = cv2.connectedComponentsWithStats((m > .5).astype(np.uint8))
        if n > 1:
            big = st[1:, cv2.CC_STAT_AREA].max(); keep = np.zeros(n, bool); keep[1:] = st[1:, cv2.CC_STAT_AREA] > big * .02
            m = m * keep[lab]
        return rgb, _soft(m, soft)
    return fn


def outline_cut(test, soft=1.2, close=2):
    """an LC cut for lettering drawn with a continuous coloured outline over a busy picture (The In-Laws):
    keeps the outline and everything it encloses, in their own colours"""
    def fn(rgb):
        a = rgb.astype(np.float32) / 255
        ol = test(a).astype(np.uint8)
        if close: ol = cv2.morphologyEx(ol, cv2.MORPH_CLOSE, np.ones((2 * close + 1, 2 * close + 1), np.uint8))
        pad = cv2.copyMakeBorder(1 - ol, 2, 2, 2, 2, cv2.BORDER_CONSTANT, value=1)
        cv2.floodFill(pad, np.zeros((pad.shape[0] + 2, pad.shape[1] + 2), np.uint8), (0, 0), 2)
        m = (pad[2:-2, 2:-2] != 2).astype(np.float32)
        n, lab, st, _ = cv2.connectedComponentsWithStats((m > .5).astype(np.uint8))
        if n > 1:
            big = st[1:, cv2.CC_STAT_AREA].max(); keep = np.zeros(n, bool); keep[1:] = st[1:, cv2.CC_STAT_AREA] > big * .03
            m = m * keep[lab]
        return rgb, _soft(m, soft)
    return fn


def or_cut(*fns):
    """an LC cut that keeps what any of the given cuts keeps"""
    def fn(rgb):
        return rgb, np.max(np.stack([f(rgb)[1] for f in fns]), 0)
    return fn


def _left(a, f):
    """mask of the left fraction f of a crop (for cuts that only apply to part of a box)"""
    return np.broadcast_to(np.arange(a.shape[1])[None, :] < a.shape[1] * f, a.shape[:2])


def fill_cut(ground=(0, 0, 0), tol=40, soft=1.2):
    """an LC cut for outlined lettering filled with pictures on a flat ground (The Bad Kids): keeps everything
    an outline encloses, in its own colours, and opens the counters that show the ground through them"""
    def fn(rgb):
        a = rgb.astype(np.float32)
        gnd = np.sqrt(((a - np.array(ground, np.float32)) ** 2).sum(axis=2)) < tol
        pad = cv2.copyMakeBorder(gnd.astype(np.uint8), 2, 2, 2, 2, cv2.BORDER_CONSTANT, value=1)
        cv2.floodFill(pad, np.zeros((pad.shape[0] + 2, pad.shape[1] + 2), np.uint8), (0, 0), 2)
        m = (pad[2:-2, 2:-2] != 2).astype(np.uint8)
        n, lab, st, _ = cv2.connectedComponentsWithStats((gnd & (m > 0)).astype(np.uint8), connectivity=4)
        hole = np.zeros(n, bool); hole[1:] = st[1:, cv2.CC_STAT_AREA] > 0.002 * m.size
        m[hole[lab]] = 0
        return rgb, _soft(m.astype(np.float32), soft)
    return fn

_sat = lambda a: a.max(2) - a.min(2)
_lum = lambda a: a @ np.array([.299, .587, .114], np.float32)

# Elemental: Element City night blue, the film's own title logo (Ian's image, logos/elemental-2023-title.png), Ember in the diamond
disney('elemental-2023', ('grad', [(0, (40, 60, 140)), (.5, (24, 30, 90)), (1, (10, 12, 40))]), fin=dict(CLAM, vivid=.2),
       title=Pic('logos/elemental-2023-title.png', 170), studio=False,
       face=ph(.59, .385, .2, 1.4), lcol=WHT)

# Inside Out 2: the emotions' blue-violet, the poster's white tilted logo, Joy in the diamond
disney('inside-out-2-2024', ('grad', [(0, (110, 90, 200)), (.5, (60, 60, 160)), (1, (24, 24, 70))]), fin=dict(CLAM, vivid=.2),
       title=LC([(0.27, 0.745, 0.76, 0.915)], 150, cuts=[key_cut(lambda a: (_lum(a) > .86) & (_sat(a) < .2))]),
       face=ph(.515, .43, .24, 1.4), lcol=WHT)

# Kitbull (a short): sketchbook white, the hand-lettered Kit / Bull cut off the poster, the kitten in the diamond
disney('kitbull-2019', ('grad', [(0, (250, 248, 240)), (.6, (240, 232, 214)), (1, (226, 214, 190))]), fin=dict(CLAM),
       title=LC([(0.77, 0.065, 0.97, 0.175), (0.77, 0.18, 0.97, 0.265)], 120, gapf=.12, cuts=[key_cut(lambda a: _lum(a) < .5), key_cut(lambda a: (_lum(a) < .9) & (_sat(a) > .05))]),
       face=ph(.46, .63, .26, 1.4), lcol=(30, 30, 34), ink=(30, 30, 34))

# Purl (a short): open-plan office grey, the pink yarn script cut off the poster, Purl herself in the diamond
disney('purl-2019', ('grad', [(0, (196, 204, 214)), (.6, (150, 158, 170)), (1, (90, 96, 106))]), fin=dict(CLAM, vivid=.15),
       title=LC([(0.32, 0.795, 0.69, 0.935)], 130, cuts=[key_cut(lambda a: (a[..., 0] > a[..., 1] + .12) & (_lum(a) > .45))]),
       face=ph(.53, .44, .26, 1.4), lcol=(30, 30, 40), ink=(30, 30, 40))


# =====================================================================================
# the 2023 shelf (films-2023.json).  Same approach as 2025 and 2024: lettering boxes given
# directly (checked with check_boxes.py), typeset where the lettering won't lift.
# =====================================================================================

# The Menu: the island restaurant's black, the white "the MENU", the chef over his guests
std('the-menu-2022', ('grad', [(0, (24, 22, 20)), (.6, (12, 11, 10)), (1, (4, 4, 4))]), WHT,
    [L((0.40, 0.035, 0.60, 0.10), 44, WHT, mode='light', speck=.01), L((0.22, 0.105, 0.78, 0.20), 110, WHT, mode='light', speck=.01)],
    tgap=6, photo=ph(0.5, 0.46, 0.675, 1.0), pb=(226, 214, 190), lg=WHT, lw=.8, order='LPTCF', credit=['A MARK MYLOD', 'FILM'],
    ccol=(226, 214, 190), ft='a', fcol=(180, 176, 170), fin=MINT)

# Double Jeopardy (1999): a real rental, midnight blue, the knife between the two faces, white serif capitals
std('double-jeopardy-1999', ('grad', [(0, (40, 40, 120)), (.5, (16, 16, 54)), (1, (4, 4, 14))]), WHT,
    L((0.07, 0.865, 0.93, 0.94), 66, WHT, mode='light', speck=.01),
    photo=ph(0.45, 0.3, 1.0, 0.65), pb=(200, 206, 240), lg=WHT, lw=.5, order='LPTSF', ft='d', vbox=(200, 206, 240),
    vink=(16, 16, 54), fcol=(190, 196, 230), fin=RENTAL, seed=1999,
    stick=BAR('12 0230', top='THRILLER', fill=(232, 228, 214), ink=(40, 40, 44)))

# The Banshees of Inisherin: Achill sky, the poster's olive-gold serif, the two men on the strand
std('the-banshees-of-inisherin-2022', ('grad', [(0, (226, 224, 196)), (.6, (196, 194, 160)), (1, (120, 118, 96))]), (110, 116, 40),
    L([(0.42, 0.125, 0.58, 0.19), (0.11, 0.185, 0.89, 0.27), (0.2, 0.265, 0.8, 0.33)], 92, (104, 112, 34), mode='key', key=(118, 124, 44), t=(60, 140), speck=.01, gapf=.18),
    photo=ph(0.5, 0.66, 1.0, 0.85), pb=(104, 112, 34), lg=(60, 62, 30), lw=.8, order='LPTF', ft='a', vbox=(104, 112, 34),
    vink=(226, 224, 196), fcol=(60, 62, 30), fin=MINT)

# Louis C.K.: Back to the Garden: a Garden show-bill, red card, white and black wood type
std('louis-c-k-back-to-the-garden-2023', ('solid', (196, 60, 42)), WHT,
    [L((0.03, 0.08, 0.97, 0.18), 70, WHT, mode='light', speck=.01), L((0.06, 0.185, 0.94, 0.28), 52, (34, 16, 14), mode='dark', speck=.01)],
    photo=ph(0.5, 0.58, 0.825, 0.9), pb=(240, 226, 200), studio=['STAND-UP', 'SPECIAL'], scol=(240, 226, 200), order='lTPF',
    tgap=10, ft='b', fcol=(250, 226, 210), fin=SLIP)

# Black Panther: Wakanda Forever: Talokan blue-black, silver capitals (typeset: thin, over the crowd), Shuri at the head
std('black-panther-wakanda-forever-2022', ('grad', [(0, (40, 50, 70)), (.6, (16, 22, 34)), (1, (4, 6, 10))]), WHT,
    [T('BLACK PANTHER', 'hcnb', 28, (210, 214, 224), track=.14),
     T('WAKANDA FOREVER', 'ter', 76, WHT, track=.04, bold=.4, grad=[(0, (252, 252, 254)), (.5, (170, 176, 196)), (1, (232, 234, 242))])],
    photo=ph(0.5, 0.15, 0.6, 1.05), pb=(150, 120, 220), lg=None, lw=.8, order='LPTF', tgap=10, ft='e', vbox=(150, 120, 220),
    vink=(16, 22, 34), fcol=(190, 196, 214), fin=SLIP)

# Nothing Lasts Forever: jeweller's skin tones, the diamond in the tweezers, white serif capitals
std('nothing-lasts-forever-2022', ('grad', [(0, (150, 110, 90)), (.6, (90, 62, 50)), (1, (30, 20, 16))]), WHT,
    [L((0.11, 0.69, 0.89, 0.765), 56, WHT, mode='light', speck=.01), L((0.1, 0.765, 0.9, 0.85), 56, WHT, mode='light', speck=.01)],
    photo=ph(0.5, 0.38, 0.72, 1.2), pb=(236, 230, 220), lg=WHT, lw=.8, order='LPTCSF', tgap=8, credit=['A JASON KOHN', 'FILM'],
    ccol=(236, 220, 200), ft='a', fcol=(220, 200, 186), fin=MINT, stick=PRC(['$0.99', 'DOCUMENTARY']))

# The Whale: the apartment's lamp-lit dark, the poster's pale sea-green serif
std('the-whale-2022', ('grad', [(0, (40, 60, 62)), (.6, (20, 30, 32)), (1, (6, 10, 10))]), (174, 218, 206),
    L((0.11, 0.815, 0.87, 0.895), 76, (176, 220, 208), mode='key', key=(170, 214, 202), t=(60, 140), speck=.01),
    photo=ph(0.4, 0.37, 0.7, 1.7), pb=(174, 218, 206), lg=WHT, lw=.5, order='LPTCF', credit=['A DARREN ARONOFSKY', 'FILM'],
    ccol=(174, 218, 206), ft='b', fcol=(170, 196, 192), fin=MINT)

# Identity (2003): storm-night cyan, white serif capitals, the faces in the rain
std('identity-2003', ('grad', [(0, (30, 90, 130)), (.5, (10, 34, 56)), (1, (4, 10, 18))]), WHT,
    L((0.09, 0.075, 0.93, 0.16), 76, WHT, mode='light', speck=.01),
    photo=ph(0.5, 0.55, 1.0, 1.1), pb=(170, 220, 240), lg=WHT, lw=.7, order='LPgTF', ft='c', vbox=(170, 220, 240),
    vink=(10, 34, 56), fcol=(180, 210, 226), fin=WORN, seed=2003)

# Gully: LA haze, the big chiselled white serif, the four of them
std('gully-2021', ('grad', [(0, (96, 110, 120)), (.6, (40, 44, 48)), (1, (10, 10, 12))]), WHT,
    L((0.03, 0.68, 0.97, 0.84), 100, WHT, mode='light', speck=.01),
    photo=ph(0.5, 0.32, 1.0, 0.9), pb=(236, 232, 226), lg=WHT, lw=.6, order='LPTF', ft='b', vbox=(236, 232, 226),
    vink=(40, 44, 48), fcol=(196, 196, 196), fin=SLIP)

# The Black Phone: basement brown-black, the Grabber's grin, red condensed capitals (typeset: the poster's are scratched and broke up)
std('the-black-phone-2022', ('grad', [(0, (70, 52, 40)), (.5, (30, 22, 16)), (1, (8, 6, 4))]), (214, 62, 44),
    [T('THE', 'hcnb', 30, (216, 64, 46), track=.1), T('BLACK PHONE', 'hcnb', 96, (216, 64, 46), squeeze=.86, bold=.6, rough=.5)],
    tgap=8, photo=ph(0.5, 0.32, 0.9, 0.8), pb=(214, 62, 44), lg=WHT, lw=.8, order='LPTSF', ft='a', vbox=(214, 62, 44),
    vink=(30, 22, 16), fcol=(200, 186, 176), fin=SLIP,
    stick=BAR('27 8612', top='HORROR', fill=(214, 230, 214), ink=(30, 60, 40)))

# Missing: laptop-screen blue, the hot-pink glitch lettering
std('missing-2023', ('grad', [(0, (40, 90, 150)), (.6, (16, 40, 76)), (1, (6, 12, 24))]), (240, 60, 100),
    L((0.08, 0.05, 0.92, 0.195), 104, (242, 64, 104), mode='key', key=(236, 56, 96), t=(70, 160), speck=.0005),
    photo=ph(0.5, 0.38, 0.75, 0.5), pb=(240, 60, 100), lg=WHT, lw=.8, order='LTPF', ft='d', vbox=(240, 60, 100),
    fcol=(190, 206, 226), fin=MINT)

# Triangle of Sadness: Mediterranean sky, cream serif capitals (typeset: they sit on the white sky), the yacht below
std('triangle-of-sadness-2022', ('grad', [(0, (150, 196, 226)), (.6, (60, 120, 170)), (1, (20, 44, 70))]), (250, 244, 226),
    T('TRIANGLE OF SADNESS', 'ter', 74, (250, 244, 226), squeeze=.8, bold=.5, shadow=((20, 44, 70), 2, 2)),
    photo=ph(0.5, 0.62, 1.0, 1.15), pb=(250, 244, 226), lg=WHT, lw=.8, order='LPTCF', credit=['A RUBEN ÖSTLUND', 'FILM'],
    ccol=(250, 244, 226), ft='a', vbox=(250, 244, 226), vink=(20, 44, 70), fcol=(220, 230, 240), fin=MINT)

# Tár: concert-hall black, the poster's grey block capitals
std('tar-2022', ('grad', [(0, (30, 30, 30)), (.6, (14, 14, 14)), (1, (4, 4, 4))]), (196, 196, 192),
    L((0.13, 0.49, 0.87, 0.685), 110, (200, 200, 196), mode='light', speck=.01),
    photo=ph(0.5, 0.24, 1.0, 0.6), pb=(200, 200, 196), lg=WHT, lw=.8, order='LPTF', ft='b', fcol=(170, 170, 166), fin=MINT)

# Chris Rock: Selective Outrage: the marquee-bulb red, cream condensed capitals (typeset: SELECTIVE is too small to lift)
std('chris-rock-selective-outrage-2023', ('grad', [(0, (150, 30, 24)), (.6, (80, 14, 12)), (1, (20, 4, 4))]), (244, 232, 180),
    [T('CHRIS ROCK', 'hcnb', 70, (246, 234, 184), bold=.6, shadow=((40, 6, 4), 3, 3)), T('SELECTIVE OUTRAGE', 'hcnb', 70, (246, 234, 184), bold=.6, shadow=((40, 6, 4), 3, 3))],
    photo=ph(0.55, 0.3, 0.9, 0.75), pb=(244, 232, 180), studio=['LIVE STAND-UP', 'SPECIAL'], scol=(244, 232, 180), order='lPTF',
    tgap=10, ft='e', fcol=(230, 200, 180), fin=MINT, dotst=(['NEW', 'RELEASE'], (30, 30, 34), (246, 243, 234)))

# The Fabelmans: a strip of home movies at the head, white Roman capitals on the dark
std('the-fabelmans-2022', ('grad', [(0, (60, 52, 40)), (.6, (26, 22, 18)), (1, (6, 6, 4))]), WHT,
    L((0.05, 0.84, 0.95, 0.925), 70, WHT, mode='light', speck=.01),
    photo=ph(0.5, 0.25, 0.9, 1.25), pb=(236, 226, 200), lg=None, lw=.6, order='LPTCF', credit=['A STEVEN SPIELBERG', 'FILM'],
    ccol=(236, 226, 200), ft='a', vbox=(236, 226, 200), vink=(26, 22, 18), fcol=(206, 196, 180), fin=MINT)

# Reality: interrogation-room blush, the poster's hot-pink block capitals
std('reality-2023', ('grad', [(0, (250, 236, 240)), (.6, (236, 214, 222)), (1, (190, 170, 180))]), (236, 110, 226),
    L((0.1, 0.12, 0.9, 0.305), 108, (232, 100, 224), mode='key', key=(240, 120, 236), t=(60, 120), speck=.01),
    photo=ph(0.5, 0.67, 0.6, 1.6), pb=(236, 110, 226), studio=['FIT VIA VI'], scol=(40, 40, 46), order='lPTF', ft='b',
    vbox=(236, 110, 226), fcol=(40, 40, 46), fin=MINT)

# John Wick: Chapter 4: Paris at sunrise, blazing orange, the red brush capitals (typeset: they sit on the sky's own orange)
std('john-wick-chapter-4-2023', ('grad', [(0, (220, 140, 50)), (.5, (130, 60, 20)), (1, (30, 10, 4))]), (230, 40, 30),
    [T('JOHN WICK', 'hcnb', 100, (232, 44, 32), squeeze=.8, bold=.6, rough=.4, outline=((40, 10, 4), 1.6)), T('CHAPTER 4', 'herbi', 34, WHT, track=.3)],
    photo=ph(0.5, 0.15, 0.6, 0.45), pb=(232, 44, 32), lg=WHT, lw=.8, order='L-PTF', tgap=10, ft='c', vbox=(232, 44, 32),
    fcol=(250, 220, 190), fin=SLIP)

# I Like Movies: a video store's beige carpet, the red signwriter's script
std('i-like-movies-2023', ('grad', [(0, (226, 214, 190)), (.6, (200, 186, 160)), (1, (130, 116, 96))]), (180, 34, 44),
    L((0.05, 0.04, 0.95, 0.215), 120, (186, 36, 46), mode='key', key=(180, 40, 50), t=(70, 150), speck=.01),
    photo=ph(0.47, 0.6, 0.75, 1.4), pb=(186, 36, 46), studio=['DIRECTED BY', 'CHANDLER LEVACK'], scol=(60, 40, 34),
    order='lPTSF', ft='b', vbox=(186, 36, 46), fcol=(60, 40, 34), fin=WORN, stick=RWD(fill=(236, 122, 40), ink=(20, 16, 12)))

# Tom Segura: Sledgehammer: stage black, red and cream heavy capitals (typeset: the lift lost the T's bar)
std('tom-segura-sledgehammer-2023', ('grad', [(0, (40, 36, 34)), (.6, (18, 16, 16)), (1, (6, 6, 6))]), (226, 40, 30),
    [T('TOM SEGURA', 'intbk', 70, (228, 44, 34), squeeze=.9), T('SLEDGEHAMMER', 'intbk', 50, (240, 228, 196), squeeze=.9)],
    photo=ph(0.48, 0.3, 0.9, 1.0), pb=(240, 228, 196), studio=['STAND-UP', 'SPECIAL'], scol=(240, 228, 196), order='lTPF',
    tgap=10, ft='a', fcol=(200, 196, 190), fin=MINT)

# Guardians of the Galaxy Vol. 3: the poster's cosmic pink-to-violet, white capitals keylined in black (typeset: the logo's outlines won't lift off white)
std('guardians-of-the-galaxy-vol-3-2023', ('grad', [(0, (60, 30, 110)), (.5, (180, 60, 120)), (1, (40, 16, 60))]), WHT,
    [T('GUARDIANS OF THE GALAXY', 'intbk', 70, WHT, squeeze=.86, outline=((20, 20, 24), 2.4), shadow=((20, 20, 24), 3, 3)),
     T('VOLUME 3', 'intbk', 30, (20, 20, 24), track=.2, box=(WHT, 8, 3))],
    photo=ph(0.5, 0.45, 1.0, 0.65), pb=WHT, lg=None, lw=.8, order='LPTF', tgap=10, ft='d', vbox=WHT, vink=(60, 30, 110),
    fcol=(230, 220, 236), fin=SLIP)

# Reptile: wire-mesh grey, the big white block capitals, Benicio behind the screen
std('reptile-2023', ('grad', [(0, (130, 130, 128)), (.6, (70, 70, 68)), (1, (20, 20, 20))]), WHT,
    L((0.06, 0.115, 0.94, 0.215), 104, WHT, mode='light', speck=.01),
    photo=ph(0.66, 0.47, 0.75, 0.85), pb=(236, 234, 228), lg=WHT, lw=.4, order='LPTF', ft='a', fcol=(200, 200, 196), fin=MINT)

# Falling Down (1993): a real rental, LA smog white, the poster's red capitals in their white box (typeset: thin, the lift broke), D-Fens with his briefcase
std('falling-down-1993', ('grad', [(0, (236, 232, 236)), (.6, (210, 204, 210)), (1, (150, 140, 140))]), (200, 30, 32),
    T('FALLING DOWN', 'intbk', 60, (204, 32, 34), squeeze=.9, box=(WHT, 8, 5, (204, 32, 34))),
    photo=ph(0.5, 0.4, 0.75, 0.9), pb=(200, 30, 32), lg=None, lw=.6, order='LPTSF', ft='b', vbox=(200, 30, 32),
    fcol=(40, 36, 36), fin=RENTAL, seed=1993, stick=BAR('51 6185', top='CRIME', fill=(214, 200, 168), ink=(52, 46, 40)))

# The Equalizer 3: Amalfi gold and the red slash, white heavy capitals (typeset: they run diagonally on the poster)
std('the-equalizer-3-2023', ('grad', [(0, (180, 130, 60)), (.5, (100, 50, 24)), (1, (20, 10, 4))]), WHT,
    [T('THE', 'intbk', 30, WHT, track=.1), TT([('EQUALIZER', WHT), ('3', (220, 36, 36))], 'intbk', 90, sp=.25, squeeze=.86)],
    photo=ph(0.17, 0.37, 0.5, 1.05), pb=(220, 36, 36), lg=WHT, lw=.7, order='LgPTF', tgap=8, ft='e', vbox=(220, 36, 36),
    fcol=(240, 214, 190), fin=SLIP)

# Heist 88: Chicago 1988, a payphone at night, gold spaced capitals and white numerals (typeset: spaced too wide to lift)
std('heist-88-2023', ('grad', [(0, (50, 46, 30)), (.6, (22, 20, 14)), (1, (6, 6, 4))]), (236, 196, 50),
    TT([('HEIST', (238, 198, 52)), ('88', WHT)], 'hcnb', 84, sp=.4, track=.35),
    photo=ph(0.6, 0.32, 0.6, 1.2), pb=(236, 196, 50), lg=None, lw=.5, order='LPTF', ft='a', vbox=(236, 196, 50),
    vink=(22, 20, 14), fcol=(200, 196, 180), fin=SLIP)

# Retribution: Berlin rush hour, steel teal, white heavy italic capitals (typeset: they run uphill on the poster)
std('retribution-2023', ('grad', [(0, (60, 90, 100)), (.6, (24, 38, 44)), (1, (6, 10, 12))]), WHT,
    T('RETRIBUTION', 'intbki', 84, WHT, squeeze=.9, shadow=((6, 10, 12), 3, 3)),
    photo=ph(0.45, 0.13, 0.75, 1.7), pb=(236, 140, 50), studio=['THE PICTURE COMPANY'], scol=WHT, order='lPTSF', ft='b',
    vbox=(236, 140, 50), vink=(24, 38, 44), fcol=(190, 206, 210), fin=SLIP,
    stick=flow(dot, 70, ['STAFF', 'PICK'], (236, 130, 40), (30, 20, 10), d=62))

# Fair Play: trading-floor night, thin white capitals spaced wide (typeset: hairline, over the faces)
std('fair-play-2023', ('grad', [(0, (40, 50, 56)), (.6, (18, 22, 26)), (1, (6, 6, 8))]), WHT,
    T('FAIR PLAY', 'her', 70, WHT, track=.5, bold=.3),
    photo=ph(0.5, 0.25, 1.0, 1.1), pb=(236, 232, 226), lg=WHT, lw=.8, order='LTPF', ft='c', fcol=(180, 186, 190), fin=MINT)

# Sound of Freedom: bright white, the heavy black FREEDOM (typeset: the figures stand on it)
std('sound-of-freedom-2023', ('grad', [(0, (252, 248, 240)), (.6, (236, 230, 220)), (1, (170, 164, 156))]), (16, 16, 16),
    [T('SOUND OF', 'her', 30, (16, 16, 16), track=.5), T('FREEDOM', 'intbk', 100, (16, 16, 16), squeeze=.8)],
    photo=ph(0.5, 0.25, 0.9, 1.3), pb=(16, 16, 16), studio=['ANGEL STUDIOS'], scol=(16, 16, 16), order='lPTF', tgap=10, ft='b',
    vbox=(16, 16, 16), fcol=(16, 16, 16), fin=MINT)

# Old Dads: whitewashed brick, the poster's royal-blue fat capitals, the three dads
std('old-dads-2023', ('grad', [(0, (240, 238, 234)), (.6, (220, 216, 210)), (1, (160, 154, 146))]), (30, 70, 190),
    L([(0.2, 0.1, 0.82, 0.215), (0.08, 0.215, 0.92, 0.33)], 110, (32, 72, 192), mode='key', key=(30, 70, 190), t=(70, 150), speck=.01, gapf=.22),
    photo=ph(0.5, 0.68, 1.0, 0.8), pb=(32, 72, 192), lg=None, lw=.8, order='LPTF', ft='a', vbox=(32, 72, 192), fcol=(30, 30, 34),
    fin=MINT)

# Oppenheimer: the Trinity fireball, burnt orange, thin capitals spaced wide (typeset: hairline over the flames)
std('oppenheimer-2023', ('grad', [(0, (200, 90, 20)), (.5, (100, 34, 8)), (1, (20, 6, 2))]), (246, 120, 50),
    T('OPPENHEIMER', 'her', 66, (248, 124, 52), track=.4, bold=.5),
    photo=ph(0.5, 0.4, 0.75, 0.5), pb=(248, 124, 52), lg=WHT, lw=.8, order='LPTCSF', credit=['A CHRISTOPHER NOLAN', 'FILM'],
    ccol=(248, 200, 160), ft='d', vbox=(248, 124, 52), vink=(20, 6, 2), fcol=(240, 200, 170), fin=dict(SLIP, gloss=.09),
    stick=RWD(fill=(250, 200, 220), ink=(110, 20, 60)))

# Quiz Lady: game-show sky blue, puffy cream capitals stacked on red and violet (typeset: the poster's are 3-D)
std('quiz-lady-2023', ('grad', [(0, (120, 176, 220)), (.6, (60, 110, 170)), (1, (20, 40, 70))]), (252, 240, 210),
    T('QUIZ LADY', 'popb', 92, (252, 240, 210), outline=((236, 70, 70), 2.5), shadow=((110, 70, 190), 6, 6)),
    photo=ph(0.25, 0.55, 0.675, 1.15), pb=(252, 240, 210), lg=WHT, lw=.5, order='LPgTF', ft='a', vbox=(236, 70, 70),
    fcol=(230, 236, 246), fin=MINT)

# The Foot Fist Way (2008): a strip-mall dojo's red, white and blue sunburst, fat cream lettering keylined in black (typeset)
std('the-foot-fist-way-2008', ('grad', [(0, (200, 40, 40)), (.5, (130, 24, 30)), (1, (30, 50, 110))]), (250, 244, 226),
    [T('THE', 'bonb', 30, (250, 244, 226), outline=((20, 20, 22), 1.6)), T('Foot Fist Way', 'bonb', 92, (250, 244, 226), outline=((20, 20, 22), 2.6), shadow=((20, 20, 22), 3, 3))],
    photo=ph(0.62, 0.2, 0.525, 0.6), pb=WHT, studio=['PARAMOUNT VANTAGE'], scol=WHT, order='lPTF', tgap=8, ft='b', vbox=WHT,
    vink=(130, 24, 30), fcol=(250, 230, 220), fin=WORN, seed=2008)

# The Mechanic (2011): rain-soaked street black, brushed-gold capitals like the poster's (typeset: the lift broke up)
std('the-mechanic-2011', ('grad', [(0, (60, 54, 40)), (.6, (24, 22, 16)), (1, (6, 6, 4))]), (214, 184, 100),
    [T('THE', 'hcnb', 28, (216, 186, 104), track=.2), T('MECHANIC', 'hcnb', 84, (216, 186, 104), bold=.6, track=.04, grad=[(0, (240, 214, 140)), (.6, (196, 160, 80)), (1, (150, 116, 50))])],
    tgap=6, photo=ph(0.5, 0.2, 0.9, 0.75), pb=(214, 184, 100), lg=WHT, lw=.8, order='LPTF', ft='e', vbox=(214, 184, 100),
    vink=(24, 22, 16), fcol=(200, 196, 180), fin=WORN, seed=2011)

# The Killer: the painted Paris night, teal and flare, the poster's white "THE K...ller"
std('the-killer-2023', ('grad', [(0, (40, 70, 70)), (.6, (16, 28, 30)), (1, (4, 8, 8))]), WHT,
    L((0.17, 0.805, 0.82, 0.915), 92, WHT, mode='light', speck=.005),
    photo=ph(0.5, 0.3, 0.9, 1.25), pb=(236, 230, 210), lg=None, lw=.6, order='LTPCSF', credit=['A DAVID FINCHER', 'FILM'],
    ccol=(236, 230, 210), ft='a', fcol=(180, 196, 196), fin=MINT,
    stick=flow(dot, 70, ['CRIME'], (40, 110, 150), (246, 243, 234), d=62))

# Your Lucky Day: the painted face behind the lottery ticket, yellow heavy italic capitals
std('your-lucky-day-2023', ('grad', [(0, (60, 90, 120)), (.6, (26, 36, 52)), (1, (8, 10, 16))]), (246, 214, 60),
    [L((0.2, 0.815, 0.8, 0.85), 26, (246, 214, 60), mode='light', speck=.01), L((0.02, 0.85, 0.98, 0.945), 64, WHT, mode='light', speck=.01)],
    photo=ph(0.5, 0.3, 0.7, 1.6), pb=(246, 214, 60), lg=None, lw=.6, order='LPTF', tgap=8, ft='b', vbox=(246, 214, 60),
    vink=(26, 36, 52), fcol=(196, 206, 220), fin=SLIP)

# The Art of Self-Defense (2019): the poster's karate-belt yellow, deep teal heavy capitals (typeset: the lift broke the D)
std('the-art-of-self-defense-2019', ('solid', (240, 200, 30)), (30, 84, 96),
    T('THE ART OF SELF-DEFENSE', 'intbk', 60, (28, 82, 94), squeeze=.86),
    photo=ph(0.72, 0.77, 0.675, 0.45), pb=(30, 84, 96), lg=None, lw=.5, order='L-PTF', ft='c', vbox=(30, 84, 96),
    vink=(240, 200, 30), fcol=(30, 84, 96), fin=WORN)

# Shaun of the Dead (2004): zombie-blood red, the cricket bat, the white horror-comic capitals
std('shaun-of-the-dead-2004', ('grad', [(0, (176, 30, 30)), (.6, (110, 14, 16)), (1, (30, 4, 4))]), WHT,
    L([(0.22, 0.67, 0.78, 0.765), (0.36, 0.76, 0.64, 0.81), (0.3, 0.805, 0.72, 0.905)], 84, WHT, mode='light', speck=.01, gapf=.2, valign='mid'),
    photo=ph(0.5, 0.3, 1.0, 0.6), pb=WHT, lg=None, lw=.5, order='LPTF', ft='b', vbox=WHT, vink=(110, 14, 16),
    fcol=(240, 210, 206), fin=WORN, seed=2004)

# Kingpin (1996): a bowling-alley rental, white with the red-and-orange cartoon capitals keylined in black (typeset: the poster's has a pin for the I)
std('kingpin-1996', ('grad', [(0, (246, 244, 238)), (.6, (226, 222, 214)), (1, (170, 164, 156))]), (226, 70, 40),
    T('KINGPIN', 'bonb', 100, (230, 78, 44), outline=((20, 20, 22), 2.6), shadow=((20, 20, 22), 3, 3), grad=[(0, (246, 150, 50)), (1, (214, 40, 36))]),
    photo=ph(0.5, 0.38, 1.0, 1.0), pb=(214, 40, 36), lg=(20, 20, 22), lw=.6, order='LPTSF', ft='a', vbox=(214, 40, 36),
    fcol=(20, 20, 22), fin=RENTAL, seed=1996, stick=PRC(['$0.99', 'COMEDY']))

# The Last Seduction (1994): smoke-brown black, the poster's red slab capitals
std('the-last-seduction-1994', ('grad', [(0, (60, 44, 36)), (.6, (24, 18, 14)), (1, (6, 4, 4))]), (220, 30, 36),
    L((0.04, 0.85, 0.96, 0.92), 76, (222, 34, 40), mode='key', key=(214, 34, 40), t=(70, 150), speck=.01),
    photo=ph(0.45, 0.22, 0.9, 0.65), pb=(222, 34, 40), lg=WHT, lw=.6, order='LPTCF', credit=['A JOHN DAHL', 'FILM'],
    ccol=(222, 34, 40), ft='d', vbox=(222, 34, 40), vink=(24, 18, 14), fcol=(200, 186, 176), fin=RENTAL, seed=1994)

# Badlands (1973): an old library copy, white card, the oxblood brush script, Kit with his rifle against the sunset
std('badlands-1973', ('grad', [(0, (244, 240, 230)), (.6, (226, 218, 200)), (1, (170, 158, 136))]), (160, 26, 40),
    L((0.08, 0.025, 0.92, 0.21), 130, (164, 28, 42), mode='key', key=(160, 30, 44), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.55, 1.0, 0.85), pb=(164, 28, 42), studio=['WARNER BROS.'], scol=(40, 34, 30), order='lTPCF',
    credit=['A TERRENCE MALICK', 'FILM'], ccol=(40, 34, 30), ft='a', fcol=(40, 34, 30), fin=OLD, seed=1973)

# Midnight Run (1988): a real rental, desert-highway sky blue, navy spaced MIDNIGHT and the red brush RUN (typeset)
std('midnight-run-1988', ('grad', [(0, (180, 204, 226)), (.6, (120, 150, 180)), (1, (60, 66, 76))]), (30, 40, 110),
    [T('MIDNIGHT', 'terb', 40, (30, 40, 110), track=.4), T('RUN', 'intbki', 110, (220, 36, 30), rough=.6, skew=-.1)],
    photo=ph(0.5, 0.55, 1.0, 0.9), pb=(220, 36, 30), lg=(30, 40, 110), lw=.6, order='LPTCF', tgap=8,
    credit=['ROBERT DE NIRO', 'CHARLES GRODIN'], ccol=(30, 40, 110), ft='b', vbox=(220, 36, 30), fcol=(30, 34, 50), fin=RENTAL,
    seed=1988)

# Things to Do in Denver When You're Dead (1995): black, the orange typewriter serif and the small red "when you're dead"
std('things-to-do-in-denver-when-you-re-dead-1995', ('grad', [(0, (50, 30, 14)), (.6, (20, 12, 6)), (1, (4, 2, 2))]), (236, 150, 40),
    [L((0.07, 0.8, 0.93, 0.86), 54, (238, 154, 44), mode='key', key=(232, 150, 44), t=(70, 150), speck=.01),
     L((0.3, 0.858, 0.78, 0.895), 30, (220, 50, 40), mode='key', key=(214, 50, 40), t=(70, 150), speck=.01)],
    photo=ph(0.5, 0.3, 0.9, 1.05), pb=(236, 150, 40), lg=WHT, lw=.7, order='LPTSF', tgap=8, ft='e', vbox=(236, 150, 40),
    vink=(20, 12, 6), fcol=(200, 180, 160), fin=RENTAL, seed=1995,
    stick=BAR('91 21310', top='DRAMA', fill=(220, 236, 250), ink=(20, 40, 80)))

# Sleuth (1972): ink-blue fingerprint whorls, the cream heavy capitals in quotes (typeset: the U is a fingerprint)
std('sleuth-1972', ('grad', [(0, (40, 50, 130)), (.6, (20, 24, 70)), (1, (6, 8, 20))]), (240, 226, 190),
    T('"SLEUTH"', 'intbk', 96, (242, 228, 192), shadow=((6, 8, 20), 3, 3)),
    photo=ph(0.27, 0.6, 0.75, 1.2), pb=(242, 228, 192), studio=['20TH CENTURY', 'FOX'], scol=(242, 228, 192), order='lPTCF',
    credit=['LAURENCE OLIVIER', 'MICHAEL CAINE'], ccol=(242, 228, 192), ft='a', fcol=(200, 204, 230), fin=OLD, seed=1972)

# Barbie: Malibu sky blue, the logo cut off the poster whole (pale letters on the hot-pink plate), Barbie in the Corvette
std('barbie-2023', ('grad', [(0, (60, 190, 240)), (.6, (40, 150, 220)), (1, (240, 150, 200))]), (236, 60, 160),
    LC([(0.07, 0.085, 0.93, 0.305)], 175, cuts=[key_cut(lambda a: a[..., 0] > a[..., 2] * .8 + .05)]),
    photo=ph(0.5, 0.73, 1.0, 0.65), pb=(236, 60, 160), lg=WHT, lw=.8, order='LPTCF', credit=['A GRETA GERWIG', 'FILM'], ccol=WHT,
    ft='b', vbox=(236, 60, 160), fcol=WHT, fin=MINT)

# Bye Bye Barry: Lions Honolulu blue, the white script and slab, Barry Sanders mid-cut
std('bye-bye-barry-2023', ('grad', [(0, (40, 100, 150)), (.6, (16, 44, 70)), (1, (4, 12, 20))]), WHT,
    L((0.13, 0.58, 0.87, 0.87), 140, WHT, mode='light', speck=.01),
    photo=ph(0.6, 0.28, 0.72, 1.1), pb=(180, 200, 214), lg=None, lw=.8, order='LPTCSF', credit=['A DOCUMENTARY'],
    ccol=(180, 200, 214), ft='c', fcol=(170, 190, 206), fin=MINT,
    stick=flow(dot, 70, ['NEW', 'RELEASE'], (220, 60, 100), (246, 243, 234), d=62))

# Unknown (2011): Berlin night teal, the ice-and-white italic capitals (typeset: the lift lost the pale UN), Liam Neeson in the snow
std('unknown-2011', ('grad', [(0, (30, 80, 90)), (.6, (12, 30, 36)), (1, (4, 8, 10))]), WHT,
    TT([('UN', (120, 180, 190)), ('KNOWN', WHT)], 'intbki', 80, sp=-.05, squeeze=.9),
    photo=ph(0.55, 0.18, 0.75, 1.3), pb=(160, 210, 220), lg=WHT, lw=.6, order='LPTF', ft='b', vbox=(160, 210, 220),
    vink=(12, 30, 36), fcol=(180, 200, 206), fin=WORN, seed=2011)

# American Movie (1999): Wisconsin winter-sky blue, the black condensed capitals, Mark and Mike
std('american-movie-1999', ('grad', [(0, (200, 226, 246)), (.6, (150, 190, 226)), (1, (70, 100, 140))]), (20, 20, 24),
    L((0.07, 0.075, 0.93, 0.155), 76, (20, 20, 24), mode='dark', speck=.01),
    photo=ph(0.5, 0.55, 1.0, 0.8), pb=(20, 20, 24), lg=(20, 20, 24), lw=.7, order='LTPCF', credit=['A CHRIS SMITH', 'FILM'],
    ccol=(20, 20, 24), ft='a', fcol=(20, 20, 24), fin=RENTAL, seed=1999)

# Sick of Myself: Oslo garden green, the fat white capitals, Signe in her bandages
std('sick-of-myself-2022', ('grad', [(0, (90, 120, 50)), (.6, (40, 56, 24)), (1, (10, 14, 6))]), WHT,
    L((0.13, 0.06, 0.87, 0.26), 110, WHT, mode='light', speck=.01),
    photo=ph(0.55, 0.55, 0.9, 0.5), pb=(220, 60, 70), lg=None, lw=.3, order='LPTCF', credit=['A KRISTOFFER BORGLI', 'FILM'],
    ccol=WHT, ft='d', vbox=(220, 60, 70), fcol=(220, 226, 206), fin=MINT)

# Carlito's Way (1993): a real rental, black, tall gold capitals (typeset: the poster's are stacked in two lines), Carlito in his leather coat
std('carlito-s-way-1993', ('grad', [(0, (30, 28, 34)), (.6, (12, 12, 16)), (1, (4, 4, 4))]), (176, 126, 50),
    T("CARLITO'S WAY", 'dsc', 100, (186, 136, 56), squeeze=.62, grad=[(0, (214, 170, 80)), (1, (150, 100, 36))]),
    photo=ph(0.6, 0.22, 0.675, 1.15), pb=(186, 136, 56), lg=WHT, lw=.6, order='LPTCSF', credit=['AL PACINO', 'SEAN PENN'],
    ccol=(186, 136, 56), ft='a', vbox=(186, 136, 56), vink=(12, 12, 16), fcol=(190, 180, 166), fin=RENTAL, seed=1993,
    stick=PRC(['$3.99', 'CRIME']))

# A Bronx Tale (1993): a real rental, Fordham Road night, the two faces at the head, the poster's red slab capitals
std('a-bronx-tale-1993', ('grad', [(0, (30, 28, 30)), (.6, (14, 12, 14)), (1, (4, 4, 4))]), (222, 44, 30),
    L((0.05, 0.885, 0.95, 0.955), 70, (224, 46, 32), mode='key', key=(220, 44, 30), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.3, 1.0, 0.6), pb=(224, 46, 32), lg=WHT, lw=.7, order='LPTCF', credit=['ROBERT DE NIRO'], ccol=WHT, ft='b',
    vbox=(224, 46, 32), fcol=(200, 196, 190), fin=RENTAL, seed=1993)

# Dogtooth (2009): the poster's plain cream, its red and blue wave framed at the head, black serif capitals
std('dogtooth-2009', ('solid', (242, 236, 220)), (34, 30, 30),
    L((0.18, 0.815, 0.82, 0.885), 70, (34, 30, 30), mode='dark', speck=.01),
    photo=ph(0.5, 0.4, 1.0, 0.75), pb=(34, 30, 30), lg=None, lw=.6, order='LPTCF', credit=['A YORGOS LANTHIMOS', 'FILM'],
    ccol=(170, 40, 50), ft='e', fcol=(34, 30, 30), fin=WORN, seed=2009)

# In the Land of Saints and Sinners: Donegal dusk, the cream stacked capitals, Liam with his shotgun
std('in-the-land-of-saints-and-sinners-2023', ('grad', [(0, (70, 74, 60)), (.6, (30, 32, 26)), (1, (8, 8, 6))]), (240, 228, 196),
    L((0.205, 0.755, 0.8, 0.925), 140, (242, 230, 198), mode='light', speck=.002),
    photo=ph(0.75, 0.17, 0.75, 1.25), pb=(242, 230, 198), lg=None, lw=.4, order='LgPTF', ft='a', vbox=(242, 230, 198),
    vink=(30, 32, 26), fcol=(200, 196, 180), fin=SLIP)

# Killers of the Flower Moon (206 min): a 2-tape set, Osage-red dust, white condensed capitals (typeset: they sit on the splattered red)
std('killers-of-the-flower-moon-2023', ('grad', [(0, (180, 60, 30)), (.5, (100, 30, 16)), (1, (24, 8, 4))]), (246, 236, 220),
    [T('KILLERS OF THE', 'hcnb', 44, (246, 236, 220), squeeze=.8, track=.06), T('FLOWER MOON', 'hcnb', 104, (246, 236, 220), squeeze=.72, bold=.4)],
    photo=ph(0.4, 0.35, 0.8, 1.6), pb=(246, 236, 220), lg=WHT, lw=.5, order='LPTCSF', tgap=10,
    credit=['A MARTIN SCORSESE', 'PICTURE'], ccol=(246, 236, 220),
    stick=flow(dot, 112, ['2-TAPE', 'SET'], (246, 236, 220), (100, 30, 16), d=104), ft='b', vbox=(246, 236, 220),
    vink=(100, 30, 16), fcol=(240, 220, 200), fin=SLIP, W=2 * w_for(115), notch_w=1.5 * w_for(115))  # 2-tape box like The Brutalist's

# Cat Person: the kiss in close-up, flesh pink, the poster's yellow lower-case
std('cat-person-2023', ('grad', [(0, (200, 140, 130)), (.6, (130, 80, 76)), (1, (40, 22, 20))]), (244, 234, 40),
    L((0.02, 0.16, 0.98, 0.28), 96, (246, 236, 44), mode='key', key=(240, 230, 40), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.62, 1.0, 0.45), pb=(246, 236, 44), lg=WHT, lw=.8, order='LTPSF', ft='c', vbox=(246, 236, 44),
    vink=(130, 80, 76), fcol=(240, 220, 214), fin=MINT, stick=RWD())

# Anatomy of a Fall: snow white, tall navy condensed capitals (typeset: the poster's are stacked four lines high), the body in the snow
std('anatomy-of-a-fall-2023', ('grad', [(0, (238, 238, 236)), (.6, (220, 220, 220)), (1, (160, 160, 166))]), (52, 60, 120),
    T('ANATOMY OF A FALL', 'hcnb', 104, (52, 60, 120), squeeze=.6, bold=.4),
    photo=ph(0.17, 0.53, 0.5, 1.4), pb=(52, 60, 120), lg=None, lw=.3, order='LPTF', ft='b', vbox=(52, 60, 120),
    fcol=(52, 60, 120), fin=MINT)

# Leave the World Behind: Long Island forest green, red spaced capitals (typeset: they sit on the road in the dark)
std('leave-the-world-behind-2023', ('grad', [(0, (70, 100, 90)), (.6, (24, 38, 34)), (1, (6, 10, 8))]), (210, 30, 30),
    T('LEAVE THE WORLD BEHIND', 'hcnb', 64, (236, 50, 40), track=.24, bold=.5),
    photo=ph(0.5, 0.42, 1.0, 1.0), pb=(214, 32, 32), lg=WHT, lw=.8, order='LPTF', ft='a', vbox=(214, 32, 32),
    fcol=(190, 206, 200), fin=MINT)

# Fast Charlie: Gulf Coast teal, the worn white capitals, Pierce Brosnan by the car
std('fast-charlie-2023', ('grad', [(0, (60, 150, 150)), (.6, (24, 70, 72)), (1, (6, 20, 22))]), WHT,
    L((0.17, 0.19, 0.83, 0.305), 96, WHT, mode='light', speck=.01),
    photo=ph(0.42, 0.55, 0.75, 0.65), pb=(240, 200, 120), lg=WHT, lw=.4, order='LPgTF', ft='d', vbox=(240, 200, 120),
    vink=(24, 70, 72), fcol=(200, 220, 220), fin=SLIP)

# Alcarràs: Catalan summer, peach-orchard gold, the family in the evening field
std('alcarras-2022', ('grad', [(0, (220, 170, 100)), (.6, (150, 90, 40)), (1, (50, 26, 10))]), (248, 232, 170),
    L((0.19, 0.745, 0.81, 0.855), 96, (250, 234, 176), mode='light', speck=.003),
    photo=ph(0.5, 0.45, 1.0, 0.85), pb=(250, 234, 176), lg=None, lw=.3, order='LPTCSF', credit=['A CARLA SIMÓN', 'FILM'],
    ccol=(250, 234, 176), ft='a', vbox=(250, 234, 176), vink=(150, 90, 40), fcol=(250, 230, 200), fin=MINT,
    stick=PRC(['$1.99', 'DRAMA']))

# The Holdovers: Barton Academy snow white, the poster's red seventies serif
std('the-holdovers-2023', ('grad', [(0, (246, 244, 238)), (.6, (230, 226, 216)), (1, (170, 162, 150))]), (196, 34, 30),
    L((0.05, 0.105, 0.93, 0.285), 140, (200, 36, 32), mode='key', key=(196, 36, 32), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.6, 1.0, 0.9), pb=(200, 36, 32), lg=(30, 30, 34), lw=.7, order='LPTF', ft='b', vbox=(200, 36, 32),
    fcol=(30, 30, 34), fin=SLIP)

# Killer Joe (2012): black, KILLER in thin glowing orange and JOE in white-hot (typeset with a glow), Joe in his hat
std('killer-joe-2012', ('grad', [(0, (40, 26, 16)), (.6, (14, 10, 6)), (1, (4, 2, 2))]), (246, 150, 50),
    TT([('KILLER', (250, 170, 70)), ('JOE', (255, 240, 210))], 'hcn', 110, sp=-.02, squeeze=.7, soft=((240, 120, 30), 9, .9)),
    photo=ph(0.45, 0.5, 1.0, 1.05), pb=(246, 150, 50), lg=None, lw=.7, order='LPTF', ft='e', vbox=(246, 150, 50),
    vink=(14, 10, 6), fcol=(200, 186, 170), fin=WORN, seed=2012)

# Ricky Gervais: Armageddon: stage-curtain red-black, white condensed name and the boxed ARMAGEDDON
std('ricky-gervais-armageddon-2023', ('grad', [(0, (80, 20, 20)), (.6, (30, 8, 8)), (1, (8, 2, 2))]), WHT,
    [L((0.21, 0.115, 0.79, 0.19), 70, WHT, mode='light', speck=.01), T('ARMAGEDDON', 'hcnb', 44, (20, 20, 20), squeeze=.8, box=(WHT, 8, 4))],
    photo=ph(0.63, 0.6, 0.9, 1.2), pb=WHT, studio=['STAND-UP', 'SPECIAL'], scol=WHT, order='lPTF', tgap=12, ft='a',
    fcol=(210, 196, 190), fin=MINT)

# How to Have Sex: Malia sunburn pink, the white heavy capitals stacked on the poster (typeset), Tara looking up
std('how-to-have-sex-2023', ('grad', [(0, (226, 150, 140)), (.6, (160, 90, 90)), (1, (50, 24, 30))]), WHT,
    T('HOW TO HAVE SEX', 'intbk', 80, WHT, squeeze=.86),
    photo=ph(0.62, 0.1, 0.75, 1.7), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['A MOLLY MANNING', 'WALKER FILM'], ccol=WHT,
    ft='b', vbox=WHT, vink=(160, 90, 90), fcol=(250, 230, 226), fin=MINT,
    dotst=(['STAFF', 'PICK'], (40, 110, 150), (246, 243, 234)))

# Heavenly Creatures (1994): a real rental, Christchurch blue-black, the white serif capitals, Juliet at the head
std('heavenly-creatures-1994', ('grad', [(0, (40, 46, 70)), (.6, (18, 20, 32)), (1, (4, 4, 8))]), WHT,
    L((0.06, 0.07, 0.94, 0.25), 120, WHT, mode='light', speck=.01),
    photo=ph(0.3, 0.55, 0.75, 1.1), pb=(214, 220, 236), lg=None, lw=.3, order='LPTCF', credit=['A PETER JACKSON', 'FILM'],
    ccol=(214, 220, 236), ft='c', vbox=(214, 220, 236), vink=(18, 20, 32), fcol=(190, 196, 214), fin=RENTAL, seed=1994)

# Sleeping with the Enemy (1991): a real rental, black, the condensed white lower-case and the red "enemy"
std('sleeping-with-the-enemy-1991', ('grad', [(0, (40, 30, 30)), (.6, (16, 12, 12)), (1, (4, 4, 4))]), WHT,
    L([(0.06, 0.085, 0.675, 0.17), (0.675, 0.085, 0.93, 0.17)], 84, [WHT, (220, 40, 40)], mode='light', speck=.01, gapf=.22),
    photo=ph(0.45, 0.55, 0.84, 1.3), pb=(220, 40, 40), lg=WHT, lw=.5, order='LTPCF', credit=['JULIA ROBERTS'], ccol=WHT, ft='b',
    vbox=(220, 40, 40), fcol=(200, 190, 186), fin=RENTAL, seed=1991)

# The Chaser (2008): Seoul night black, the hand over the face, the poster's red heavy italic capitals
std('the-chaser-2008', ('grad', [(0, (40, 36, 34)), (.6, (14, 12, 12)), (1, (4, 4, 4))]), (214, 30, 36),
    L((0.03, 0.09, 0.97, 0.22), 96, (216, 32, 38), mode='key', key=(210, 30, 36), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.55, 1.0, 0.8), pb=(216, 32, 38), studio=['SHOWBOX'], scol=WHT, order='lPTCF',
    credit=['A NA HONG-JIN', 'FILM'], ccol=WHT, ft='a', vbox=(216, 32, 38), fcol=(200, 196, 190), fin=WORN, seed=2008)

# To Catch a Killer: Baltimore night blue, the white heavy capitals stacked on the poster (typeset), Eleanor at the head
std('to-catch-a-killer-2023', ('grad', [(0, (40, 50, 100)), (.6, (16, 20, 44)), (1, (4, 6, 14))]), WHT,
    T('TO CATCH A KILLER', 'intbk', 80, WHT, squeeze=.86),
    photo=ph(0.33, 0.27, 0.75, 0.5), pb=(220, 60, 70), lg=WHT, lw=.8, order='LPTSF', ft='d', vbox=(220, 60, 70),
    fcol=(190, 196, 220), fin=SLIP, stick=RWD(fill=(236, 122, 40), ink=(20, 16, 12)))

# Dave Chappelle: The Dreamer: indigo stage dark, thin spaced capitals (typeset: hairline)
std('dave-chappelle-the-dreamer-2023', ('grad', [(0, (40, 34, 70)), (.6, (16, 14, 30)), (1, (4, 4, 8))]), WHT,
    [T('DAVE CHAPPELLE', 'her', 30, (200, 196, 220), track=.4), T('THE DREAMER', 'her', 70, WHT, track=.3, bold=.4)],
    photo=ph(0.75, 0.6, 0.75, 1.15), pb=WHT, studio=['STAND-UP', 'SPECIAL'], scol=WHT, order='lPTF', tgap=10, ft='a',
    fcol=(190, 186, 210), fin=MINT)


# =====================================================================================
# the 2022 shelf (films-2022.json).  Same approach again.  The Disney and Pixar films on it
# (Turning Red, Lightyear, Pinocchio, Hocus Pocus 2) are clamshells, made with disney().
# =====================================================================================

# Don't Look Up: the poster's cream, the black condensed capitals (typeset: the UP is filled with the cast), the cast
std('don-t-look-up-2021', ('grad', [(0, (248, 244, 234)), (.6, (234, 228, 214)), (1, (170, 162, 150))]), (24, 22, 22),
    T("DON'T LOOK UP", 'hcnb', 100, (24, 22, 22), squeeze=.8, bold=.6),
    photo=ph(0.5, 0.65, 1.0, 1.2), pb=(24, 22, 22), lg=(24, 22, 22), lw=.8, order='LPTCF', credit=['AN ADAM McKAY', 'FILM'],
    ccol=(24, 22, 22), ft='b', vbox=(24, 22, 22), fcol=(24, 22, 22), fin=MINT)

# The Batman: Gotham burning orange and black, the red stencil capitals (typeset: too small on the poster)
std('the-batman-2022', ('grad', [(0, (200, 100, 30)), (.5, (100, 40, 12)), (1, (12, 6, 4))]), (220, 30, 30),
    T('THE BATMAN', 'hcnb', 90, (226, 34, 32), squeeze=.8, bold=.6, rough=.4),
    photo=ph(0.45, 0.2, 0.72, 1.7), pb=(226, 34, 32), studio=['WARNER BROS.'], scol=(20, 10, 6), order='lPTCF',
    credit=['A MATT REEVES', 'FILM'], ccol=(250, 230, 210), ft='a', vbox=(226, 34, 32), fcol=(240, 210, 190),
    fin=dict(SLIP, gloss=.09), dotst=(['NEW', 'RELEASE'], (236, 130, 40), (30, 20, 10)))

# Ambulance: siren red, AMBU-LA-NCE in black with the red L and A (typeset), the two brothers
std('ambulance-2022', ('grad', [(0, (210, 30, 30)), (.6, (130, 14, 16)), (1, (30, 4, 4))]), WHT,
    TT([('AMBU', WHT), ('LA', (20, 20, 22)), ('NCE', WHT)], 'intbk', 80, sp=-.05, track=.06),
    photo=ph(0.5, 0.13, 1.0, 1.1), pb=WHT, lg=WHT, lw=.8, order='LPTF', ft='d', vbox=WHT, vink=(130, 14, 16),
    fcol=(250, 220, 220), fin=SLIP)

# The Alpinist: Patagonian ice white and blue, thin spaced capitals (typeset), Marc-André on the face
std('the-alpinist-2021', ('grad', [(0, (210, 222, 232)), (.6, (150, 170, 190)), (1, (50, 66, 84))]), (24, 40, 60),
    [T('THE', 'her', 30, (24, 40, 60), track=.4), T('ALPINIST', 'her', 70, (24, 40, 60), track=.3, bold=.5)],
    photo=ph(0.6, 0.25, 1.0, 1.3), pb=(24, 40, 60), lg=None, lw=.5, order='LTPCF', tgap=8, credit=['A DOCUMENTARY'],
    ccol=(24, 40, 60), ft='a', vbox=(24, 40, 60), fcol=(24, 40, 60), fin=MINT)

# Perfume: The Story of a Murderer (2006): black, the white Roman capitals, the petals
std('perfume-the-story-of-a-murderer-2006', ('grad', [(0, (40, 20, 24)), (.6, (14, 8, 10)), (1, (4, 2, 2))]), WHT,
    [L((0.09, 0.64, 0.91, 0.735), 76, WHT, mode='light', speck=.01), L((0.09, 0.735, 0.91, 0.765), 22, WHT, mode='light', speck=.002)],
    photo=ph(0.5, 0.28, 0.9, 0.8), pb=(190, 30, 40), lg=WHT, lw=.8, order='LPTCF', tgap=10, credit=['A TOM TYKWER', 'FILM'],
    ccol=(220, 180, 180), ft='b', vbox=(190, 30, 40), fcol=(200, 190, 190), fin=WORN, seed=2006)

# Spider-Man: No Way Home: the mirror-dimension swirl, red and blue capitals with the script subtitle (typeset)
std('spider-man-no-way-home-2021', ('grad', [(0, (50, 60, 110)), (.5, (24, 26, 60)), (1, (120, 30, 30))]), (226, 40, 40),
    [T('SPIDER-MAN', 'intbk', 80, (226, 40, 40), squeeze=.86, outline=((30, 60, 160), 2.4), shadow=((10, 10, 30), 3, 3)), T('No Way Home', 'cho', 44, WHT)],
    photo=ph(0.5, 0.22, 0.6, 0.5), pb=(226, 40, 40), lg=None, lw=.8, order='LPTSF', tgap=10, ft='e', vbox=(226, 40, 40),
    fcol=(200, 206, 230), fin=SLIP, stick=BAR('19 9411', top='ACTION', fill=(232, 228, 214), ink=(40, 40, 44)))

# The Outfit: Savile Row lamp-light, amber and black, gold wide capitals like the poster's (typeset: the lift broke up on the haze)
std('the-outfit-2022', ('grad', [(0, (120, 70, 30)), (.5, (50, 26, 10)), (1, (10, 6, 2))]), (206, 176, 104),
    [T('THE', 'adv', 26, (210, 180, 110), track=.3), T('OUTFIT', 'advb', 84, (210, 180, 110), track=.18, grad=[(0, (236, 210, 140)), (.6, (196, 160, 90)), (1, (150, 116, 60))])],
    photo=ph(0.42, 0.42, 0.75, 1.15), pb=(206, 176, 104), lg=WHT, lw=.8, order='LPTF', tgap=6, ft='a', vbox=(206, 176, 104),
    vink=(50, 26, 10), fcol=(220, 196, 170), fin=MINT)

# Mikey and Nicky (1976): an old library copy, the illustration's wash-paper beige, the hand-drawn black title
std('mikey-and-nicky-1976', ('grad', [(0, (226, 214, 196)), (.6, (210, 194, 170)), (1, (150, 134, 110))]), (24, 22, 20),
    L((0.07, 0.825, 0.93, 0.92), 76, (24, 22, 20), mode='dark', speck=.01),
    photo=ph(0.5, 0.35, 1.0, 0.6), pb=(24, 22, 20), lg=(24, 22, 20), lw=.4, order='LPTCF',
    credit=['PETER FALK', 'JOHN CASSAVETES'], ccol=(24, 22, 20), ft='b', fcol=(24, 22, 20), fin=OLD, seed=1976)

# All About My Mother (1999): the poster's flat Madrid blue and red, stacked black capitals with MOTHER in red (typeset)
std('all-about-my-mother-1999', ('solid', (70, 160, 226)), (16, 16, 18),
    TT([('ALL ABOUT MY', (16, 16, 18)), ('MOTHER', (210, 30, 34))], 'hcnb', 80, sp=.25, squeeze=.8, bold=.5),
    photo=ph(0.65, 0.2, 0.9, 0.75), pb=(16, 16, 18), lg=None, lw=.6, order='LPTCSF', credit=['A FILM BY', 'ALMODÓVAR'],
    ccol=(16, 16, 18), ft='c', vbox=(210, 30, 34), fcol=(16, 16, 18), fin=RENTAL, seed=1999, stick=PRC(['$0.99', 'COMEDY']))

# Hustle: a Philly gym's wood and blue seats, the big brushed-white capitals
std('hustle-2022', ('grad', [(0, (60, 70, 110)), (.6, (30, 30, 46)), (1, (90, 60, 30))]), WHT,
    L((0.02, 0.15, 0.975, 0.272), 104, (236, 236, 236), mode='light', speck=.01),
    photo=ph(0.5, 0.6, 0.72, 1.25), pb=(214, 40, 40), lg=None, lw=.4, order='LPgTF', ft='b', vbox=(214, 40, 40),
    fcol=(210, 210, 220), fin=MINT)

# Doctor Strange in the Multiverse of Madness: shattered-mirror red-black, white Strange and the red MADNESS (typeset: small and over the glass)
std('doctor-strange-in-the-multiverse-of-madness-2022', ('grad', [(0, (60, 50, 60)), (.5, (24, 14, 18)), (1, (70, 10, 14))]), WHT,
    [T('DOCTOR STRANGE', 'ter', 64, WHT, bold=.5), T('IN THE MULTIVERSE OF MADNESS', 'hcnb', 40, (226, 36, 36), squeeze=.8)],
    photo=ph(0.65, 0.35, 0.75, 1.6), pb=(226, 36, 36), lg=None, lw=.8, order='LTPF', tgap=10, ft='a', vbox=(226, 36, 36),
    fcol=(220, 206, 210), fin=SLIP)

# The Worst Person in the World: Oslo summer grey-green, the white serif in roman and italic (typeset: it sits on the trees)
std('the-worst-person-in-the-world-2021', ('grad', [(0, (150, 160, 150)), (.6, (80, 90, 80)), (1, (24, 28, 26))]), WHT,
    [T('THE WORST PERSON', 'teri', 56, WHT), T('IN THE WORLD', 'teri', 56, WHT)],
    photo=ph(0.45, 0.5, 0.75, 0.45), pb=WHT, lg=None, lw=.3, order='LPTCF', tgap=8, credit=['A JOACHIM TRIER', 'FILM'], ccol=WHT,
    ft='d', vbox=WHT, vink=(80, 90, 80), fcol=(226, 230, 226), fin=MINT)

# Volver (2006): Almodóvar's poster red with the flowers, black wood-type capitals (typeset: the lift broke on the print texture), Raimunda
std('volver-2006', ('solid', (220, 34, 34)), (16, 14, 14),
    T('VOLVER', 'bonb', 110, (16, 14, 14), track=.12, rough=.4),
    photo=ph(0.5, 0.5, 0.9, 1.4), pb=(16, 14, 14), lg=None, lw=.6, order='LPTSF', ft='a', vbox=(16, 14, 14), fcol=(16, 14, 14),
    fin=WORN, seed=2006, stick=BAR('35 7793', top='COMEDY', fill=(214, 230, 214), ink=(30, 60, 40)))

# The Heist of the Century: the tunnel's sewer green, the white condensed capitals (typeset: the lift lost the small THE and OF THE), the gang against the light
std('the-heist-of-the-century-2020', ('grad', [(0, (60, 90, 80)), (.6, (20, 34, 30)), (1, (4, 8, 6))]), WHT,
    TT([('THE', WHT), ('HEIST', WHT), ('OF THE', WHT), ('CENTURY', WHT)], 'hcnb', 84, sp=.3, squeeze=.7, bold=.6),
    photo=ph(0.5, 0.33, 1.0, 1.0), pb=(240, 220, 150), lg=None, lw=.6, order='LPTF', ft='b', vbox=(240, 220, 150),
    vink=(20, 34, 30), fcol=(200, 210, 206), fin=SLIP)

# Everything Everywhere All at Once: the poster's crowded colours behind navy stacked capitals (typeset: they sit on the pattern)
std('everything-everywhere-all-at-once-2022', ('grad', [(0, (236, 170, 60)), (.4, (220, 90, 70)), (.75, (60, 140, 160)), (1, (20, 40, 80))]), (20, 36, 100),
    T('EVERYTHING EVERYWHERE ALL AT ONCE', 'hcnb', 70, (20, 36, 100), squeeze=.8, bold=.5, outline=((250, 240, 220), 1.8)),
    photo=ph(0.5, 0.8, 0.6, 0.65), pb=(20, 36, 100), lg=None, lw=.6, order='LPTF', ft='e', vbox=(20, 36, 100),
    fcol=(20, 36, 100), fin=MINT)

# We Were Once Kids: Washington Square 1995, sun-washed brick, the white heavy capitals (typeset: they sit on the crowd)
std('we-were-once-kids-2021', ('grad', [(0, (170, 130, 100)), (.6, (90, 66, 50)), (1, (26, 18, 14))]), WHT,
    [T('WE WERE ONCE', 'intbk', 36, WHT), T('KIDS', 'intbk', 100, WHT)],
    photo=ph(0.5, 0.25, 1.0, 0.85), pb=WHT, lg=None, lw=.7, order='LPTCSF', tgap=8, credit=['A DOCUMENTARY'], ccol=WHT, ft='a',
    vbox=WHT, vink=(90, 66, 50), fcol=(236, 220, 206), fin=SLIP, stick=RWD(fill=(250, 200, 220), ink=(110, 20, 60)))

# Turning Red: a Disney clamshell.  Panda red, the poster's white TURNING RED cut off it, Mei's panda face in the diamond
disney('turning-red-2022', ('grad', [(0, (236, 80, 50)), (.5, (200, 50, 36)), (1, (120, 24, 20))]), fin=dict(CLAM, vivid=.2),
       title=LC([(0.62, 0.78, 0.9, 0.925)], 150, cuts=[key_cut(lambda a: _lum(a) > .8)]),
       face=ph(.52, .27, .45, 1.4), lcol=WHT)

# Lightyear: a Disney clamshell.  Deep-space blue, the poster's silver-and-blue logo cut off it, Buzz in the diamond
disney('lightyear-2022', ('grad', [(0, (40, 60, 150)), (.5, (20, 26, 80)), (1, (6, 8, 30))]), fin=dict(CLAM, vivid=.2),
       title=LC([(0.05, 0.875, 0.95, 0.95)], 120, cuts=[key_cut(lambda a: _lum(a) > .5)]),
       face=ph(.485, .235, .18, 1.4), lcol=WHT)

# Val: the torn-strip portrait, grey and skin, the yellow brush VAL
std('val-2021', ('grad', [(0, (176, 176, 172)), (.6, (100, 96, 90)), (1, (30, 28, 26))]), (246, 226, 30),
    L((0.26, 0.12, 0.74, 0.34), 120, (248, 228, 34), mode='key', key=(240, 220, 30), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.67, 1.0, 0.9), pb=(248, 228, 34), lg=WHT, lw=.5, order='LPTCF', credit=['A DOCUMENTARY'],
    ccol=(248, 228, 34), ft='b', vbox=(248, 228, 34), vink=(30, 28, 26), fcol=(230, 226, 220), fin=MINT)

# Open Your Eyes (1997): a real rental, Madrid sky white, black geometric capitals (typeset: stacked three high), Sofía
std('open-your-eyes-1997', ('grad', [(0, (236, 238, 240)), (.6, (214, 214, 216)), (1, (150, 150, 156))]), (16, 16, 18),
    T('OPEN YOUR EYES', 'advb', 80, (16, 16, 18), track=.06),
    photo=ph(0.55, 0.2, 0.75, 1.05), pb=(16, 16, 18), lg=(16, 16, 18), lw=.3, order='LPTCF',
    credit=['AN ALEJANDRO', 'AMENÁBAR FILM'], ccol=(16, 16, 18), ft='c', vbox=(16, 16, 18), fcol=(16, 16, 18), fin=RENTAL,
    seed=1997)

# Thor: Love and Thunder: the poster's 80s rainbow sky, a chrome THOR and the pink script (typeset: busy behind)
std('thor-love-and-thunder-2022', ('grad', [(0, (60, 60, 160)), (.5, (200, 70, 150)), (1, (240, 150, 60))]), WHT,
    [T('THOR', 'intbk', 100, WHT, grad=[(0, (250, 250, 255)), (.5, (150, 170, 220)), (1, (230, 236, 250))], outline=((30, 20, 60), 2.4)),
     T('LOVE AND THUNDER', 'herbi', 38, (255, 120, 200), outline=((30, 20, 60), 1.6))],
    photo=ph(0.38, 0.22, 0.525, 1.2), pb=WHT, lg=None, lw=.8, order='L-PTF', tgap=10, ft='b', vbox=WHT, vink=(60, 60, 160),
    fcol=(250, 230, 240), fin=SLIP)

# Perfect Blue (1998): a real rental, Mima's night-blue, the white spaced serif capitals
std('perfect-blue-1998', ('grad', [(0, (60, 70, 130)), (.6, (24, 28, 60)), (1, (6, 8, 18))]), WHT,
    L((0.07, 0.815, 0.93, 0.885), 64, WHT, mode='light', speck=.01),
    photo=ph(0.4, 0.25, 0.6, 1.7), pb=(200, 210, 240), lg=WHT, lw=.7, order='LTPSF', ft='a', vbox=(200, 210, 240),
    vink=(24, 28, 60), fcol=(180, 190, 220), fin=RENTAL, seed=1998,
    stick=BAR('51 6175', top='ANIMATION', fill=(220, 236, 250), ink=(20, 40, 80)))

# Kiki's Delivery Service (1989): Koriko's sea-blue sky, a white script like the poster's (typeset: the lift broke on the sky), Kiki on her broom (a Ghibli film, so a slipcase)
std('kiki-s-delivery-service-1989', ('grad', [(0, (60, 150, 220)), (.6, (30, 100, 180)), (1, (14, 46, 90))]), WHT,
    [T("KIKI'S", 'cho', 96, WHT), T('Delivery Service', 'cho', 50, WHT)],
    tgap=6, photo=ph(0.6, 0.6, 0.9, 1.1), pb=WHT, lg=None, lw=.6, order='LPTCF', credit=['A HAYAO MIYAZAKI', 'FILM'], ccol=WHT,
    ft='d', vbox=WHT, vink=(30, 100, 180), fcol=(220, 230, 244), fin=WORN, seed=1989)

# Vengeance: West Texas dust, a red diner script like the poster's (typeset: the lift broke up), Ben in his headphones
std('vengeance-2022', ('grad', [(0, (236, 222, 196)), (.6, (210, 190, 156)), (1, (150, 120, 90))]), (196, 30, 40),
    T('Vengeance', 'cho', 120, (204, 34, 44), outline=(WHT, 2.2), shadow=((90, 20, 20), 3, 3)),
    photo=ph(0.3, 0.2, 0.9, 1.3), pb=(200, 32, 44), lg=(30, 30, 34), lw=.7, order='LPTCF', credit=['A B.J. NOVAK', 'FILM'],
    ccol=(30, 30, 34), ft='a', vbox=(200, 32, 44), fcol=(30, 30, 34), fin=SLIP)

# Emily the Criminal: LA dusk teal, white stencilled capitals (typeset: stacked on her shoulder), Emily at the head
std('emily-the-criminal-2022', ('grad', [(0, (40, 110, 120)), (.6, (16, 46, 52)), (1, (4, 12, 14))]), WHT,
    [T('EMILY THE', 'hcnb', 44, WHT, track=.08), T('CRIMINAL', 'hcnb', 92, WHT, track=.06, bold=.4)],
    photo=ph(0.6, 0.3, 0.75, 0.8), pb=WHT, lg=WHT, lw=.4, order='LPTSF', tgap=8, ft='b', vbox=WHT, vink=(16, 46, 52),
    fcol=(196, 214, 216), fin=SLIP, stick=flow(dot, 70, ['STAFF', 'PICK'], (60, 150, 80), (246, 243, 234), d=62))

# Legend of the Guardians (2010): Ga'Hoole sunset bronze, silver serif capitals (typeset: small on the poster), Soren the barn owl
std('legend-of-the-guardians-the-owls-of-ga-hoole-2010', ('grad', [(0, (160, 120, 60)), (.6, (70, 50, 26)), (1, (16, 12, 6))]), (220, 216, 206),
    [T('LEGEND OF THE GUARDIANS', 'ter', 54, (226, 222, 212), track=.06, bold=.4), T("THE OWLS OF GA'HOOLE", 'ter', 26, (226, 222, 212), track=.3)],
    photo=ph(0.45, 0.6, 0.9, 0.5), pb=(226, 222, 212), lg=None, lw=.4, order='LPTCF', tgap=8, credit=['A ZACK SNYDER', 'FILM'],
    ccol=(226, 222, 212), ft='e', vbox=(226, 222, 212), vink=(70, 50, 26), fcol=(220, 206, 186), fin=WORN, seed=2010)

# The Skin I Live In (2011): the mask's flesh pink, hollow red capitals (typeset with a red outline), the eye in the mask
std('the-skin-i-live-in-2011', ('grad', [(0, (206, 160, 150)), (.6, (150, 100, 94)), (1, (60, 36, 34))]), (200, 30, 40),
    T('THE SKIN I LIVE IN', 'hcnb', 76, (250, 236, 230), track=.1, outline=((200, 30, 40), 2.4)),
    photo=ph(0.6, 0.33, 0.9, 1.15), pb=(200, 30, 40), lg=None, lw=.6, order='LPTF', ft='a', vbox=(200, 30, 40),
    fcol=(250, 236, 230), fin=WORN, seed=2011)

# Boiling Point: the kitchen's steel and flame, fat white capitals
std('boiling-point-2021', ('grad', [(0, (60, 56, 54)), (.6, (26, 24, 22)), (1, (60, 20, 8))]), WHT,
    L((0.05, 0.06, 0.95, 0.325), 130, WHT, mode='light', speck=.01),
    photo=ph(0.5, 0.62, 0.75, 0.6), pb=(240, 140, 40), lg=None, lw=.4, order='LPTSF', ft='b', vbox=(240, 140, 40),
    vink=(26, 24, 22), fcol=(214, 206, 200), fin=MINT, stick=RWD(fill=(250, 226, 60)))

# Funny Pages: the comic's red, the yellow hand-lettered title, Robert in the ink pot
std('funny-pages-2022', ('solid', (206, 30, 36)), (246, 214, 60),
    L((0.03, 0.03, 0.39, 0.2), 120, (248, 216, 64), mode='key', key=(240, 206, 60), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.72, 0.75, 0.75), pb=(20, 18, 18), lg=WHT, lw=.5, order='LPTCF', credit=['AN OWEN KLINE', 'FILM'],
    ccol=(20, 18, 18), ft='c', vbox=(20, 18, 18), fcol=(20, 18, 18), fin=SLIP)

# Pinocchio (2022): a Disney clamshell.  Geppetto's workshop amber, the poster's gold storybook logo cut off it, Pinocchio in the diamond
disney('pinocchio-2022', ('grad', [(0, (120, 80, 40)), (.5, (70, 44, 22)), (1, (30, 18, 10))]), fin=dict(CLAM, vivid=.2),
       title=LC([(0.1, 0.07, 0.9, 0.2)], 120, cuts=[key_cut(lambda a: _lum(a) > .45)]),
       face=ph(.8, .44, .2, 1.4), lcol=WHT)

# Bully (2001): Florida-swamp brown-black, the cream heavy capitals
std('bully-2001', ('grad', [(0, (70, 44, 20)), (.6, (34, 20, 8)), (1, (8, 4, 2))]), (240, 226, 190),
    L((0.34, 0.45, 0.98, 0.55), 96, (242, 228, 194), mode='light', speck=.01),
    photo=ph(0.25, 0.2, 0.5, 1.25), pb=(242, 228, 194), lg=WHT, lw=.7, order='LTPCF', credit=['A LARRY CLARK', 'FILM'],
    ccol=(242, 228, 194), ft='b', vbox=(242, 228, 194), vink=(34, 20, 8), fcol=(210, 196, 176), fin=WORN, seed=2001)

# Nine Queens (2000): the forged stamp sheet's sage green on charcoal, pale heavy capitals
std('nine-queens-2000', ('grad', [(0, (60, 62, 58)), (.6, (30, 30, 28)), (1, (8, 8, 8))]), (214, 222, 196),
    L((0.06, 0.815, 0.94, 0.895), 70, (216, 224, 198), mode='light', speck=.01),
    photo=ph(0.5, 0.4, 0.7, 1.6), pb=(216, 224, 198), lg=WHT, lw=.6, order='LPTF', ft='a', vbox=(216, 224, 198),
    vink=(30, 30, 28), fcol=(190, 196, 180), fin=RENTAL, seed=2000)

# The Voyeurs: Montreal window-light blue, the blush art-deco capitals
std('the-voyeurs-2021', ('grad', [(0, (50, 60, 130)), (.6, (20, 24, 60)), (1, (6, 6, 18))]), (250, 220, 214),
    L((0.14, 0.625, 0.86, 0.92), 150, (252, 224, 218), mode='light', speck=.01),
    photo=ph(0.65, 0.22, 0.75, 0.45), pb=(252, 224, 218), lg=WHT, lw=.5, order='LgPTF', ft='d', vbox=(252, 224, 218),
    vink=(20, 24, 60), fcol=(196, 200, 226), fin=MINT, dotst=(['THRILLER'], (200, 40, 40), (246, 243, 234)))

# A Perfect Murder (1998): a real rental, lamplit Manhattan red-black, white serif and the red MURDER (typeset: stepped across the poster)
std('a-perfect-murder-1998', ('grad', [(0, (90, 30, 14)), (.6, (36, 12, 6)), (1, (6, 2, 2))]), WHT,
    TT([('A PERFECT', WHT), ('MURDER', (220, 40, 30))], 'ter', 80, sp=.3, squeeze=.86, bold=.4),
    photo=ph(0.35, 0.3, 0.75, 1.4), pb=(220, 40, 30), lg=None, lw=.4, order='LPTCF',
    credit=['MICHAEL DOUGLAS', 'GWYNETH PALTROW'], ccol=WHT, ft='a', vbox=(220, 40, 30), fcol=(220, 200, 190), fin=RENTAL,
    seed=1998)

# To Die For (1995): a real rental, TV-news blue, hot-pink thin capitals like the poster's (typeset: the lift broke up), Suzanne in the spotlight
std('to-die-for-1995', ('grad', [(0, (40, 90, 140)), (.6, (16, 40, 66)), (1, (4, 10, 18))]), (236, 40, 160),
    T('TO DIE FOR', 'adv', 76, (240, 50, 170), track=.04, bold=.5),
    photo=ph(0.5, 0.2, 0.9, 1.0), pb=(240, 50, 170), lg=WHT, lw=.6, order='LPTCF', credit=['NICOLE KIDMAN'], ccol=WHT, ft='b',
    vbox=(240, 50, 170), fcol=(190, 210, 230), fin=RENTAL, seed=1995)

# Bodies Bodies Bodies: hurricane-party black, glow-stick cyan, violet and green capitals (typeset)
std('bodies-bodies-bodies-2022', ('grad', [(0, (30, 30, 50)), (.6, (12, 12, 20)), (1, (4, 4, 6))]), (60, 220, 240),
    TT([('BODIES', (60, 220, 240)), ('BODIES', (190, 80, 240)), ('BODIES', (110, 240, 60))], 'intbk', 70, sp=.2, soft=((120, 120, 240), 6, .5)),
    photo=ph(0.5, 0.35, 1.0, 0.65), pb=(110, 240, 60), lg=WHT, lw=.5, order='LPTCSF', credit=['A HALINA REIJN', 'FILM'],
    ccol=(60, 220, 240), ft='e', vbox=(190, 80, 240), fcol=(190, 190, 210), fin=MINT,
    stick=flow(dot, 70, ['NEW', 'RELEASE'], (40, 110, 150), (246, 243, 234), d=62))

# Watcher: Bucharest night, wide-spaced white capitals like the poster's (typeset: her face shows through them), Julia at the window
std('watcher-2022', ('grad', [(0, (40, 46, 50)), (.6, (16, 18, 20)), (1, (60, 10, 14))]), WHT,
    T('WATCHER', 'adv', 66, WHT, track=.4, bold=.4),
    photo=ph(0.5, 0.27, 0.75, 0.85), pb=(200, 30, 36), lg=None, lw=.6, order='LPTF', ft='a', vbox=(200, 30, 36),
    fcol=(190, 190, 194), fin=MINT)

# Presumed Innocent (1990): a real rental, courthouse white, spaced black serif capitals (typeset: small on the poster), Rusty at the head
std('presumed-innocent-1990', ('grad', [(0, (246, 244, 240)), (.6, (226, 222, 216)), (1, (160, 156, 150))]), (20, 20, 22),
    [T('PRESUMED', 'ter', 50, (20, 20, 22), track=.3), T('INNOCENT', 'ter', 72, (20, 20, 22), track=.06, bold=.4)],
    photo=ph(0.25, 0.45, 0.75, 0.9), pb=(20, 20, 22), lg=(20, 20, 22), lw=.6, order='LTPCF', tgap=8, credit=['HARRISON FORD'],
    ccol=(20, 20, 22), ft='b', vbox=(20, 20, 22), fcol=(20, 20, 22), fin=RENTAL, seed=1990)

# Dressed to Kill (1980): a worn old rental, black, the white wedge-serif capitals, the shower-room door
std('dressed-to-kill-1980', ('grad', [(0, (40, 30, 30)), (.6, (14, 10, 10)), (1, (4, 2, 2))]), WHT,
    L((0.05, 0.04, 0.95, 0.26), 120, WHT, mode='light', speck=.01),
    photo=ph(0.5, 0.62, 1.0, 1.05), pb=(200, 30, 34), lg=WHT, lw=.5, order='LPTCF', credit=['A BRIAN DE PALMA', 'FILM'],
    ccol=WHT, ft='c', fcol=(200, 190, 190), fin=OLD, seed=1980)

# Luckiest Girl Alive: watercolour grey, pale serif lower-case (typeset: it melts into the face), the eye
std('luckiest-girl-alive-2022', ('grad', [(0, (200, 200, 198)), (.6, (130, 130, 130)), (1, (40, 40, 42))]), WHT,
    T('Luckiest Girl Alive', 'terb', 84, WHT, shadow=((40, 40, 42), 2, 2)),
    photo=ph(0.5, 0.28, 0.75, 1.2), pb=WHT, lg=WHT, lw=.8, order='LPTSF', ft='b', vbox=WHT, vink=(40, 40, 42),
    fcol=(236, 236, 236), fin=MINT, stick=RWD())

# Bullet Train: Tokyo neon, red italic capitals keylined in white (typeset: they glow on the poster), Ladybug at the head
std('bullet-train-2022', ('grad', [(0, (40, 30, 90)), (.5, (150, 30, 90)), (1, (20, 10, 30))]), (236, 40, 50),
    [T('BULLET', 'intbki', 76, (238, 44, 54), outline=(WHT, 2), soft=((240, 60, 120), 8, .6)), T('TRAIN', 'intbki', 76, WHT, outline=((238, 44, 54), 2))],
    photo=ph(0.45, 0.45, 0.75, 1.7), pb=WHT, lg=WHT, lw=.6, order='LPTF', tgap=8, ft='a', vbox=(238, 44, 54),
    fcol=(230, 210, 230), fin=SLIP)

# Clerks III: Quick Stop yellow, the ransom-note black capitals (typeset), Dante and Randal at the counter
std('clerks-iii-2022', ('solid', (240, 210, 30)), (20, 20, 22),
    T('CLERKS III', 'intbk', 96, (20, 20, 22)),
    photo=ph(0.55, 0.55, 1.0, 1.1), pb=(20, 20, 22), lg=None, lw=.3, order='LPgTF', ft='d', vbox=(20, 20, 22),
    vink=(240, 210, 30), fcol=(20, 20, 22), fin=WORN)

# The Piano Teacher (2001): Vienna conservatory white, the black serif, the embrace on the tiled floor
std('the-piano-teacher-2001', ('grad', [(0, (244, 242, 238)), (.6, (226, 222, 216)), (1, (160, 156, 150))]), (20, 20, 22),
    L((0.22, 0.095, 0.78, 0.225), 104, (20, 20, 22), mode='dark', speck=.001),
    photo=ph(0.4, 0.6, 0.84, 1.3), pb=(20, 20, 22), lg=None, lw=.4, order='LPTCSF', credit=['A MICHAEL HANEKE', 'FILM'],
    ccol=(20, 20, 22), ft='a', vbox=(20, 20, 22), fcol=(20, 20, 22), fin=WORN, seed=2001, stick=PRC(['$1.99', 'DRAMA']))

# Top Gun: Maverick: Miramar sunset gold, the black winged logo, Maverick at the head
std('top-gun-maverick-2022', ('grad', [(0, (236, 196, 120)), (.6, (200, 150, 80)), (1, (90, 60, 30))]), (20, 20, 22),
    L((0.22, 0.785, 0.78, 0.895), 84, (20, 20, 22), mode='dark', speck=.001),
    photo=ph(0.55, 0.25, 0.75, 0.8), pb=(20, 20, 22), lg=(20, 20, 22), lw=.8, order='LPTF', ft='b', vbox=(20, 20, 22),
    vink=(236, 196, 120), fcol=(20, 20, 22), fin=SLIP)

# Hocus Pocus 2: a Disney clamshell.  Salem-night violet, the poster's gold logo (with its Disney mark, so no separate studio line) cut off it, Winifred in the diamond
disney('hocus-pocus-2-2022', ('grad', [(0, (90, 50, 140)), (.5, (50, 26, 90)), (1, (20, 10, 40))]), fin=dict(CLAM, vivid=.2),
       title=LC([(0.08, 0.6, 0.97, 0.88)], 150, cuts=[key_cut(lambda a: (a[..., 0] > a[..., 2] + .2) & (_lum(a) > .4))]),
       face=ph(.5, .235, .2, 1.4), lcol=WHT, studio=False)

# Poker Face: the card table's black and white, the white condensed capitals, the cards falling past the face
std('poker-face-2022', ('grad', [(0, (40, 40, 40)), (.6, (16, 16, 16)), (1, (120, 20, 24))]), WHT,
    L((0.61, 0.75, 0.91, 0.895), 110, WHT, mode='light', speck=.01),
    photo=ph(0.65, 0.25, 0.75, 0.5), pb=(200, 30, 36), lg=WHT, lw=.8, order='LTPF', ft='e', vbox=(200, 30, 36),
    fcol=(200, 200, 200), fin=SLIP)

# A Christmas Story Christmas: Cleveland snow cream inside the green frame, red and green tumbling script (typeset), Ralphie with his bags
std('a-christmas-story-christmas-2022', ('grad', [(0, (246, 240, 226)), (.6, (232, 224, 204)), (1, (40, 110, 60))]), (196, 30, 36),
    [T('A CHRISTMAS STORY', 'bonbi', 50, (196, 30, 36), outline=(WHT, 1.4)), T('CHRISTMAS', 'bonbi', 64, (40, 120, 60), outline=(WHT, 1.4))],
    photo=ph(0.68, 0.45, 0.525, 1.15), pb=(40, 120, 60), lg=(30, 30, 34), lw=.5, order='LPTF', tgap=8, ft='a',
    vbox=(196, 30, 36), fcol=(30, 30, 34), fin=SLIP, under=[frame((40, 120, 60), 8, 1.6)])

# Bandit: newsprint white and the red stripe, the poster's heavy red capitals
std('bandit-2022', ('grad', [(0, (240, 238, 234)), (.6, (220, 216, 210)), (1, (160, 150, 146))]), (226, 30, 40),
    L((0.12, 0.76, 0.89, 0.895), 104, (228, 32, 42), mode='key', key=(226, 30, 40), t=(70, 150), speck=.01),
    photo=ph(0.7, 0.15, 0.75, 0.6), pb=(228, 32, 42), lg=(30, 30, 34), lw=.4, order='L-PTF', ft='b', vbox=(228, 32, 42),
    fcol=(30, 30, 34), fin=SLIP, dotst=(['STAFF', 'PICK'], (220, 60, 100), (246, 243, 234)))

# Glass Onion: Greek-island blue, the poster's golden blackletter, the guests at the pool
std('glass-onion-a-knives-out-mystery-2022', ('grad', [(0, (40, 110, 200)), (.6, (20, 60, 120)), (1, (6, 20, 44))]), (246, 206, 40),
    L((0.09, 0.115, 0.91, 0.28), 120, (248, 210, 44), mode='key', key=(240, 204, 40), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.62, 1.0, 0.75), pb=(248, 210, 44), lg=WHT, lw=.6, order='LPTCF', credit=['A KNIVES OUT', 'MYSTERY'],
    ccol=(248, 210, 44), ft='c', vbox=(248, 210, 44), vink=(20, 60, 120), fcol=(200, 214, 236), fin=MINT)


# =====================================================================================
# the 2021 shelf (films-2021.json).  Same approach as 2022-2025: lettering boxes given here,
# checked over the posters first; typeset where the lift wouldn't come clean (comments say so).
# Credits and typed labels checked on IMDb (17 Nov 2026).  Soul (Pixar) and Cruella (Disney) are clamshells.
# =====================================================================================

# The Kid Detective: the poster's crime-scene yellow, the red condensed capitals, Abe at the head
std('the-kid-detective-2020', ('grad', [(0, (250, 200, 40)), (.55, (240, 160, 30)), (1, (150, 70, 20))]), (190, 24, 24),
    TT([('THE', (196, 26, 26)), ('KID DETECTIVE', (196, 26, 26))], 'hcnb', 92, sp=.25, squeeze=.74, bold=1.6, rough=.3),
    photo=ph(0.62, 0.2, 0.825, 0.5), pb=(196, 26, 26), lg=(30, 26, 22), lw=.6, order='LPTF', ft='c', vbox=(196, 26, 26),
    fcol=(30, 26, 22), fin=SLIP)

# The Little Things: night-time teal, the white lower-case serif, Rami Malek in the middle frame
std('the-little-things-2021', ('grad', [(0, (30, 70, 80)), (.6, (10, 26, 32)), (1, (60, 10, 14))]), WHT,
    L((0.05, 0.885, 0.97, 0.965), 66, WHT, mode='light', speck=.005),
    photo=ph(0.55, 0.45, 0.9, 1.15), pb=(214, 40, 40), lg=WHT, lw=.7, order='LPTSF', ft='b', vbox=(214, 40, 40),
    fcol=(190, 200, 204), fin=MINT, stick=BAR('12 0210', top='DRAMA', fill=(220, 236, 250), ink=(20, 40, 80)))

# Black Bear: the kaleidoscope's teal and red, the white spaced capitals, Aubrey Plaza at the centre
std('black-bear-2020', ('grad', [(0, (40, 80, 84)), (.6, (16, 30, 32)), (1, (110, 20, 24))]), WHT,
    L((0.12, 0.81, 0.89, 0.915), 84, WHT, mode='light', speck=.01),
    photo=ph(0.5, 0.55, 0.675, 0.6), pb=(200, 40, 40), lg=WHT, lw=.6, order='LPTF', ft='a', vbox=(200, 40, 40),
    fcol=(200, 210, 210), fin=MINT)

# Never Rarely Sometimes Always: the poster's putty panel, its grey condensed capitals lifted, Autumn's face
std('never-rarely-sometimes-always-2020', ('solid', (232, 228, 214)), (90, 86, 80),
    [L((0.045, 0.067, 0.722, 0.153), 64, (92, 88, 82), mode='dark'), L((0.041, 0.161, 0.958, 0.249), 64, (92, 88, 82), mode='dark')],
    tgap=10, photo=ph(0.62, 0.55, 0.825, 0.75), pb=(92, 88, 82), lg=(92, 88, 82), lw=.7, order='LTPCF',
    credit=['AN ELIZA HITTMAN', 'FILM'], ccol=(92, 88, 82), ft='d', vbox=(92, 88, 82), fcol=(92, 88, 82), fin=MINT)

# Promising Young Woman: white with the hot-pink condensed capitals, Cassie at the head
std('promising-young-woman-2020', ('grad', [(0, (250, 250, 248)), (.6, (240, 238, 236)), (1, (214, 206, 208))]), (222, 40, 96),
    L([(0.11, 0.47, 0.89, 0.58), (0.11, 0.575, 0.89, 0.66)], 84, (224, 42, 98), mode='key', key=(220, 40, 90), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.19, 0.5, 1.25), pb=(224, 42, 98), lg=(30, 30, 34), lw=.7, order='LPgTF', ft='a', vbox=(224, 42, 98),
    fcol=(30, 30, 34), fin=MINT)

# Nomadland: the Badlands at dusk, the orange heavy capitals off the sky, Fern in her camp chair (no logo file: the label in type)
std('nomadland-2021', ('grad', [(0, (226, 186, 150)), (.4, (180, 150, 120)), (.75, (110, 100, 70)), (1, (50, 44, 30))]), (236, 110, 30),
    L((0.05, 0.075, 0.95, 0.16), 96, (236, 112, 32), mode='key', key=(240, 120, 30), t=(70, 150), speck=.01, grow=.04),
    photo=ph(0.55, 0.6, 0.75, 1.6), pb=(236, 112, 32), studio=['SEARCHLIGHT', 'PICTURES'], scol=(40, 34, 26), order='lPTSF',
    ft='b', vbox=(236, 112, 32), fcol=(40, 34, 26), fin=MINT, stick=PRC(['$2.99', 'DRAMA']))

# Judas and the Black Messiah: protest-poster red, the white condensed capitals, Kaluuya at the head
std('judas-and-the-black-messiah-2021', ('grad', [(0, (200, 36, 30)), (.6, (120, 16, 14)), (1, (30, 6, 6))]), WHT,
    TT([('JUDAS', WHT), ('AND THE', WHT), ('BLACK MESSIAH', WHT)], 'hcnb', 84, sp=.25, squeeze=.82, bold=.6),
    photo=ph(0.62, 0.22, 0.825, 0.45), pb=WHT, lg=WHT, lw=.6, order='LPTF', ft='e', vbox=WHT, vink=(120, 16, 14),
    fcol=(240, 210, 206), fin=MINT)

# Shiva Baby: midnight violet, the poster's pink neon script cut off it in its own glow, Danielle with her bagel
std('shiva-baby-2021', ('grad', [(0, (60, 40, 90)), (.6, (26, 18, 44)), (1, (10, 6, 16))]), (250, 150, 220),
    LC([(0.02, 0.02, 0.97, 0.212)], 140, cuts=[key_cut(lambda a: _lum(a) > .45)]),
    photo=ph(0.46, 0.49, 0.51, 1.4), pb=(252, 170, 230), lg=WHT, lw=.6, order='LPTF', ft='a', vbox=(252, 170, 230),
    vink=(26, 18, 44), fcol=(210, 200, 226), fin=MINT)

# Sound of Metal: black, the fat white capitals, Ruben behind the kit
std('sound-of-metal-2020', ('grad', [(0, (60, 30, 28)), (.6, (22, 12, 12)), (1, (6, 4, 4))]), WHT,
    L([(0.18, 0.09, 0.8, 0.17), (0.06, 0.175, 0.95, 0.265)], 88, WHT, mode='light', speck=.01),
    photo=ph(0.53, 0.5, 0.675, 1.0), pb=WHT, lg=WHT, lw=.6, order='L-PTF', ft='b', vbox=WHT, vink=(22, 12, 12),
    fcol=(210, 200, 198), fin=MINT)

# Another Round: Copenhagen sky blue, the white ANOTHER over the heavy ROUND, Martin and the bottle
std('another-round-2020', ('grad', [(0, (90, 150, 196)), (.6, (40, 80, 120)), (1, (14, 24, 36))]), WHT,
    [T('ANOTHER', 'adv', 40, WHT, track=.08), L((0.14, 0.135, 0.86, 0.24), 96, WHT, mode='light', speck=.01)],
    tgap=8, photo=ph(0.4, 0.5, 0.75, 0.65), pb=WHT, lg=WHT, lw=.7, order='LPTSF', ft='c', vbox=WHT, vink=(40, 80, 120),
    fcol=(210, 222, 234), fin=MINT, stick=BAR('27 8592', top='DRAMA', fill=(232, 228, 214), ink=(40, 40, 44)))

# Mank: black and white, the white brush script lifted off the poster, Mank in the middle (no logo file: the label in type)
std('mank-2020', ('grad', [(0, (120, 120, 120)), (.5, (50, 50, 50)), (1, (10, 10, 10))]), WHT,
    L((0.3, 0.52, 0.83, 0.665), 150, WHT, mode='key', key=(250, 250, 250), t=(20, 50), shadow=((0, 0, 0), 3, 3)),
    photo=ph(0.48, 0.2, 0.75, 0.85), pb=WHT, studio=['NETFLIX'], scol=WHT, order='lPTCF', credit=['A DAVID FINCHER', 'FILM'],
    ccol=WHT, ft='b', vbox=WHT, vink=(50, 50, 50), fcol=(200, 200, 200), fin=MINT)

# I Care a Lot: the poster's flat teal, its cream italic I CARE A LOT. lifted word by word, Marla in her shades
std('i-care-a-lot-2021', ('solid', (98, 146, 146)), (250, 222, 196),
    L([(0.185, 0.105, 0.275, 0.25), (0.39, 0.25, 0.94, 0.4), (0.145, 0.45, 0.285, 0.59), (0.39, 0.632, 0.795, 0.78)], 92, (250, 222, 196), mode='key', key=(250, 222, 196), t=(40, 90), gapf=.3),
    photo=ph(0.7, 0.5, 0.5, 0.45), pb=(226, 52, 44), lg=WHT, lw=.6, order='LTPF', ft='a', vbox=(226, 52, 44),
    fcol=(250, 222, 196), fin=MINT)

# The Father: the flat's lamplight brown, the white spaced capitals, Anthony at the head
std('the-father-2020', ('grad', [(0, (120, 84, 50)), (.6, (50, 34, 20)), (1, (14, 10, 6))]), WHT,
    [L((0.44, 0.045, 0.56, 0.075), 22, WHT, mode='light', speck=.002), L((0.06, 0.08, 0.94, 0.155), 70, WHT, mode='light', speck=.005)],
    tgap=8, photo=ph(0.77, 0.42, 0.6, 1.05), pb=WHT, lg=WHT, lw=.6, order='LPTSF', ft='d', vbox=WHT, vink=(50, 34, 20),
    fcol=(220, 206, 190), fin=MINT, stick=PRC(['$0.99', 'DRAMA']))

# Nobody: black with the bloody knuckles, the poster's scuffed white NOBODY plate cut off it as it is, Hutch at the head
std('nobody-2021', ('grad', [(0, (50, 46, 44)), (.6, (18, 16, 16)), (1, (60, 10, 10))]), WHT,
    LC([(0.19, 0.795, 0.83, 0.935)], 120, cuts=[key_cut(lambda a: _lum(a) > .55)]),
    photo=ph(0.45, 0.26, 0.75, 1.2), pb=(190, 30, 30), lg=WHT, lw=.7, order='LPTF', ft='a', vbox=(190, 30, 30),
    fcol=(200, 196, 194), fin=SLIP)

# Minari: Arkansas sky and grass, the olive serif capitals, the family in the field
std('minari-2020', ('grad', [(0, (200, 226, 222)), (.45, (230, 220, 180)), (.75, (150, 170, 80)), (1, (60, 80, 30))]), (110, 96, 40),
    L((0.1, 0.14, 0.9, 0.28), 96, (112, 98, 40), mode='dark', speck=.01),
    photo=ph(0.5, 0.66, 1.0, 0.65), pb=(112, 98, 40), lg=(60, 56, 30), lw=.6, order='LPTCF',
    credit=['A LEE ISAAC CHUNG', 'FILM'], ccol=(60, 56, 30), ft='b', vbox=(112, 98, 40), fcol=(40, 40, 20), fin=MINT)

# Three Daughters (1961): an old art-house tape, the poster's magenta, its white hand-drawn title, one of the three faces (no logo file: Ray's company in type)
std('three-daughters-1961', ('solid', (196, 30, 150)), WHT,
    L([(0.04, 0.59, 0.62, 0.72), (0.03, 0.72, 0.97, 0.86)], 76, (248, 244, 246), mode='light', speck=.01, gapf=.35),
    photo=ph(0.78, 0.36, 0.51, 1.1), pb=WHT, studio=['SATYAJIT RAY', 'PRODUCTIONS'], scol=WHT, order='lPTCF',
    credit=['A SATYAJIT RAY', 'FILM'], ccol=WHT, ft='e', fcol=WHT, fin=OLD, seed=1961)

# Soul: a Pixar clamshell.  Night-city navy (darkened so the blue logo shows), the film's own title logo (Ian's image, logos/soul-2020-title.png), Joe in his hat on the stair
disney('soul-2020', ('grad', [(0, (24, 30, 70)), (.5, (12, 14, 36)), (1, (4, 6, 16))]), fin=dict(CLAM, vivid=.25),
       title=Pic('logos/soul-2020-title.png', 170), studio=False,
       face=ph(.37, .2, .2, 1.4), lcol=WHT)

# Friends: The Reunion: Central Perk's dark brick, the poster's F.R.I.E.N.D.S with its coloured dots and the yellow-brush THE REUNION cut off it, the six on the stoop
std('friends-the-reunion-2021', ('grad', [(0, (60, 54, 44)), (.6, (26, 22, 18)), (1, (8, 6, 6))]), WHT,
    LC([(0.03, 0.075, 0.985, 0.225)], 120),
    tgap=10, photo=ph(0.5, 0.62, 0.8, 1.3), pb=(250, 220, 50), lg=WHT, lw=.7, order='LPTSF', ft='a', vbox=(250, 220, 50),
    vink=(26, 22, 18), fcol=(210, 204, 196), fin=MINT, stick=PRC(['$1.99', 'DOCUMENTARY']))

# Wrath of Man: tailor's charcoal, the pale grey serif capitals, H at the head
std('wrath-of-man-2021', ('grad', [(0, (70, 70, 70)), (.6, (30, 30, 30)), (1, (8, 8, 8))]), (210, 206, 198),
    L([(0.09, 0.74, 0.76, 0.82), (0.76, 0.765, 0.92, 0.805), (0.28, 0.82, 0.92, 0.89)], 76, (214, 210, 202), mode='light', speck=.01),
    photo=ph(0.48, 0.18, 0.6, 0.8), pb=(214, 210, 202), lg=WHT, lw=.6, order='LPTF', ft='b', vbox=(214, 210, 202),
    vink=(30, 30, 30), fcol=(180, 178, 174), fin=SLIP)

# Cruella: a Disney clamshell.  Black and white, the poster's red brush CRUELLA cut off it, Estella in the diamond
disney('cruella-2021', ('grad', [(0, (60, 60, 62)), (.5, (24, 24, 26)), (1, (8, 8, 8))]), fin=dict(CLAM, vivid=.2),
       title=LC([(0.09, 0.49, 0.93, 0.84)], 150, cuts=[key_cut(lambda a: (a[..., 0] > .42) & (a[..., 0] > a[..., 1] + .25) & (a[..., 0] > a[..., 2] + .2), soft=1.0)]),
       face=ph(.52, .2, .2, 1.4), lcol=WHT)

# False Positive: hospital black, the thin white condensed capitals with the red I cut off the poster, Lucy at the centre
std('false-positive-2021', ('grad', [(0, (50, 50, 54)), (.6, (18, 18, 20)), (1, (6, 6, 6))]), WHT,
    LC([(0.2, 0.638, 0.8, 0.724)], 84, cuts=[key_cut(lambda a: (_lum(a) > .7) | ((a[..., 0] > .6) & (a[..., 1] < .3)))]),
    photo=ph(0.42, 0.37, 0.6, 0.5), pb=WHT, lg=WHT, lw=.5, order='LgPTF', ft='c', vbox=(220, 40, 40), fcol=(200, 200, 204),
    fin=MINT)

# Point Break (1991): a real rental, the big-wave blue, the white heavy capitals, Johnny and Bodhi
std('point-break-1991', ('grad', [(0, (40, 110, 160)), (.6, (14, 44, 70)), (1, (4, 14, 24))]), WHT,
    L((0.08, 0.585, 0.94, 0.69), 92, WHT, mode='light', speck=.01),
    photo=ph(0.47, 0.2, 1.0, 0.65), pb=WHT, lg=WHT, lw=.7, order='LTPCF', credit=['PATRICK SWAYZE', 'KEANU REEVES'], ccol=WHT,
    ft='b', vbox=WHT, vink=(14, 44, 70), fcol=(190, 210, 224), fin=RENTAL, seed=1991)

# Zola: the poster's peach-and-pink haze, the lilac @zola (typeset: a gradient), Zola at the head
std('zola-2021', ('grad', [(0, (250, 200, 190)), (.5, (236, 150, 170)), (1, (150, 80, 150))]), (130, 90, 200),
    T('@zola', 'popb', 120, (140, 100, 210), grad=[(0, (180, 160, 240)), (1, (110, 70, 190))]),
    photo=ph(0.3, 0.35, 0.6, 0.6), pb=(140, 100, 210), lg=(60, 30, 70), lw=.6, order='LPTF', ft='a', vbox=(140, 100, 210),
    fcol=(60, 30, 70), fin=MINT, dotst=(['NEW', 'RELEASE'], (30, 30, 34), (246, 243, 234)))

# Space Jam: A New Legacy: the poster's orange-to-violet, a chrome-blue SPACE JAM (typeset: it sits behind the Tunes), LeBron at the head
std('space-jam-a-new-legacy-2021', ('grad', [(0, (250, 140, 30)), (.5, (226, 60, 90)), (1, (110, 40, 190))]), (40, 90, 220),
    [T('SPACE JAM', 'intbk', 92, (60, 110, 230), squeeze=.84, grad=[(0, (130, 190, 255)), (.5, (40, 90, 220)), (1, (20, 40, 140))], outline=((14, 20, 60), 2.2)),
     T('A NEW LEGACY', 'intbk', 36, (250, 160, 30), track=.08, outline=((60, 20, 40), 1.4))],
    tgap=8, photo=ph(0.53, 0.3, 0.5, 0.75), pb=WHT, lg=WHT, lw=.7, order='LPTF', ft='d', vbox=WHT, vink=(226, 60, 90), fcol=WHT,
    fin=MINT)

# Woodstock 99: Peace, Love, and Rage: the poster's burnt orange, its white MUSIC BOX / WOODSTOCK 99: / PEACE, LOVE, AND RAGE block lifted, the stage and the crowd
std('woodstock-99-peace-love-and-rage-2021', ('grad', [(0, (226, 100, 40)), (.6, (170, 80, 40)), (1, (60, 40, 20))]), WHT,
    L((0.03, 0.125, 0.97, 0.28), 130, WHT, mode='light', speck=0),
    tgap=8, photo=ph(0.5, 0.6, 1.0, 0.8), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['A DOCUMENTARY'], ccol=WHT, ft='a',
    vbox=WHT, vink=(170, 80, 40), fcol=(250, 230, 210), fin=MINT)

# Those Who Wish Me Dead: wildfire orange and black, the poster's yellow condensed capitals lifted (stacked five high there, two lines here), Hannah at the head
std('those-who-wish-me-dead-2021', ('grad', [(0, (180, 70, 20)), (.5, (80, 24, 10)), (1, (12, 6, 4))]), (240, 196, 40),
    [L([(0.35, 0.238, 0.65, 0.322), (0.39, 0.328, 0.61, 0.411), (0.375, 0.417, 0.625, 0.5)], 80, (242, 198, 44), mode='key', key=(240, 190, 50), t=(70, 150)), L([(0.43, 0.507, 0.57, 0.588), (0.375, 0.594, 0.625, 0.676)], 80, (242, 198, 44), mode='key', key=(240, 190, 50), t=(70, 150))],
    photo=ph(0.86, 0.09, 0.28, 1.6), pb=(242, 198, 44), lg=WHT, lw=.6, order='LPgTF', ft='b', vbox=(242, 198, 44),
    vink=(80, 24, 10), fcol=(230, 210, 190), fin=MINT)

# The Suicide Squad: the poster's cream, its red cracked THE SUICIDE SQUAD cut off it (black keyline added back), the whole squad at the head
std('the-suicide-squad-2021', ('grad', [(0, (238, 230, 214)), (.6, (226, 214, 190)), (1, (170, 150, 120))]), (210, 30, 30),
    [LC([(0.36, 0.762, 0.64, 0.806)], 50, outline=((20, 18, 18), 1.6), cuts=[key_cut(lambda a: (a[..., 0] > .7) & (a[..., 1] < .4) & (a[..., 2] < .4))]), LC([(0.25, 0.806, 0.755, 0.95)], 140, outline=((20, 18, 18), 2.4), cuts=[key_cut(lambda a: (a[..., 0] > .7) & (a[..., 1] < .4) & (a[..., 2] < .4))])],
    tgap=8, photo=ph(0.5, 0.33, 1.0, 0.45), pb=(20, 18, 18), lg=(20, 18, 18), lw=.5, order='LPTCSF',
    credit=['A JAMES GUNN', 'FILM'], ccol=(20, 18, 18), ft='e', vbox=(214, 32, 32), fcol=(20, 18, 18), fin=SLIP,
    stick=RWD(fill=(236, 122, 40), ink=(20, 16, 12)))

# Pig: near-black and plum, the thin spaced serif P I G, Rob's eye
std('pig-2021', ('grad', [(0, (60, 40, 44)), (.6, (24, 16, 18)), (1, (6, 4, 4))]), (220, 210, 206),
    L((0.25, 0.81, 0.76, 0.91), 90, (226, 216, 212), mode='light', speck=.003),
    photo=ph(0.6, 0.33, 0.75, 1.4), pb=(226, 216, 212), lg=WHT, lw=.6, order='LPTF', ft='a', vbox=(226, 216, 212),
    vink=(24, 16, 18), fcol=(190, 180, 180), fin=MINT)

# Black Widow: the poster's red hourglass on black, the white brushed italic capitals and the red hourglass cut off it, Natasha at the head
std('black-widow-2021', ('grad', [(0, (180, 20, 24)), (.5, (70, 8, 10)), (1, (8, 4, 4))]), WHT,
    LC([(0.145, 0.8, 0.855, 0.88)], 100, cuts=[key_cut(lambda a: ((_lum(a) > .6) & (_sat(a) < .3)) | ((a[..., 0] > .8) & (a[..., 1] < .15)))]),
    photo=ph(0.5, 0.12, 0.5, 1.0), pb=(214, 30, 34), lg=WHT, lw=.7, order='LPTF', ft='b', vbox=(214, 30, 34),
    fcol=(220, 200, 200), fin=SLIP)

# Kate: Tokyo neon, a hollow cyan KATE like the sign (typeset: on the poster the car's roof hides the foot of the E, so a lift reads KATF), Kate at the head
std('kate-2021', ('grad', [(0, (40, 30, 70)), (.5, (100, 20, 70)), (1, (20, 6, 20))]), (60, 230, 240),
    T('KATE', 'adv', 130, (40, 30, 70), track=.08, outline=((80, 240, 250), 2.6), soft=((60, 220, 240), 8, .6)),
    photo=ph(0.63, 0.1, 0.525, 0.65), pb=(80, 240, 250), lg=WHT, lw=.6, order='LTPSF', ft='c', vbox=(250, 80, 180),
    fcol=(210, 200, 230), fin=MINT, stick=flow(dot, 70, ['STAFF', 'PICK'], (60, 150, 80), (246, 243, 234), d=62))

# Free Guy: Free City's sky, the poster's white FREE and blue GUY cut off it, Guy and his coffee
std('free-guy-2021', ('grad', [(0, (120, 170, 220)), (.5, (60, 100, 160)), (1, (20, 30, 60))]), WHT,
    LC([(0.075, 0.845, 0.925, 0.933)], 100, cuts=[key_cut(lambda a: (_lum(a) > .85) | ((a[..., 2] > .7) & (a[..., 0] < .4)))]),
    photo=ph(0.45, 0.3, 0.5, 0.85), pb=(40, 170, 240), lg=WHT, lw=.7, order='L-PTF', ft='b', vbox=(40, 170, 240),
    fcol=(210, 226, 240), fin=MINT)

# Road House (1989): a real rental, the Double Deuce's dark, the neon script logo (Ian's image, shared with the 2024 remake), Dalton at the head
std('road-house-1989', ('grad', [(0, (70, 74, 90)), (.5, (24, 26, 34)), (1, (60, 14, 16))]), (90, 230, 250),
    Pic('logos/road-house-title.png', 140),
    photo=ph(0.42, 0.15, 0.6, 0.9), pb=(150, 246, 255), lg=WHT, lw=.6, order='LPTCF', credit=['PATRICK SWAYZE'],
    ccol=(150, 246, 255), ft='a', vbox=(150, 246, 255), vink=(24, 26, 34), fcol=(200, 206, 214), fin=RENTAL, seed=1989)

# Man Push Cart (2006): a Manhattan night, the white wide-spaced MAN PUSH CART lifted word by word (stepped on the poster, one line here), Ahmad's cart
std('man-push-cart-2006', ('grad', [(0, (40, 54, 60)), (.6, (14, 20, 24)), (1, (4, 6, 8))]), WHT,
    L([(0.395, 0.104, 0.67, 0.163), (0.186, 0.168, 0.564, 0.229), (0.298, 0.232, 0.857, 0.296)], 64, WHT, mode='key', key=(236, 232, 220), t=(40, 90), speck=.03, gapf=1.3),
    photo=ph(0.5, 0.65, 0.9, 1.05), pb=WHT, lg=WHT, lw=.6, order='LPTF', ft='d', vbox=WHT, vink=(14, 20, 24),
    fcol=(190, 200, 204), fin=WORN, seed=2006)

# Deep Cover (1992): a real rental, the poster's blood red and black, the white condensed capitals, John's face
std('deep-cover-1992', ('grad', [(0, (160, 20, 20)), (.5, (70, 8, 8)), (1, (8, 2, 2))]), WHT,
    [L((0.335, 0.7, 0.665, 0.8), 96, WHT, mode='key', key=(245, 245, 245), t=(40, 100)), L((0.335, 0.8, 0.65, 0.882), 96, WHT, mode='key', key=(245, 245, 245), t=(40, 100))],
    photo=ph(0.62, 0.25, 0.75, 1.2), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['LAURENCE FISHBURNE', 'JEFF GOLDBLUM'],
    ccol=WHT, ft='a', vbox=WHT, vink=(70, 8, 8), fcol=(220, 196, 196), fin=RENTAL, seed=1992,
    over=[dot(262, ['NEW', 'JACK'], (250, 210, 40), (30, 20, 10), x=.72, d=62)])

# The Card Counter: casino-card white and red, the thin spaced capitals (typeset: the poster's are white and its C and D sit on the white wall, so they can't be lifted), William at the head
std('the-card-counter-2021', ('grad', [(0, (240, 234, 226)), (.6, (210, 200, 190)), (1, (90, 70, 60))]), (40, 36, 34),
    [T('THE', 'her', 28, (40, 36, 34), track=.6), T('CARD COUNTER', 'her', 56, (40, 36, 34), track=.4)],
    tgap=8, photo=ph(0.5, 0.22, 0.525, 1.7), pb=(200, 40, 40), lg=(40, 36, 34), lw=.6, order='LPTSF', ft='b', vbox=(200, 40, 40),
    fcol=(40, 36, 34), fin=MINT, stick=RWD(fill=(250, 226, 60)))

# The Guilty: the dispatch room's black, the red condensed capitals, the face made of 911 calls
std('the-guilty-2021', ('grad', [(0, (60, 30, 26)), (.6, (22, 12, 10)), (1, (6, 4, 4))]), (210, 30, 30),
    L((0.24, 0.825, 0.77, 0.915), 100, (214, 32, 32), mode='key', key=(200, 30, 30), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.4, 0.9, 1.1), pb=(214, 32, 32), lg=WHT, lw=.6, order='LPTF', ft='e', vbox=(214, 32, 32),
    fcol=(200, 190, 186), fin=MINT)

# Venom: Let There Be Carnage: symbiote blue-black, the chrome VENOM and the scratchy subtitle cut off the poster, Venom at the head
std('venom-let-there-be-carnage-2021', ('grad', [(0, (30, 70, 130)), (.5, (12, 26, 50)), (1, (4, 6, 12))]), (220, 224, 230),
    LC([(0.1, 0.7, 0.9, 0.94)], 200, cuts=[key_cut(lambda a: (_lum(a) > .3) & ~((a[..., 2] > a[..., 0] + .12) & (_sat(a) > .25)))]),
    tgap=8, photo=ph(0.72, 0.23, 0.5, 1.3), pb=(220, 40, 40), lg=WHT, lw=.6, order='LTPF', ft='a', vbox=(220, 40, 40),
    fcol=(190, 200, 214), fin=SLIP)

# Dune: Arrakis haze, the poster's spaced glyph lettering lifted, Paul at the head
std('dune-2021', ('grad', [(0, (150, 186, 190)), (.5, (110, 130, 130)), (.8, (190, 140, 90)), (1, (90, 60, 34))]), (30, 28, 26),
    L((0.06, 0.668, 0.94, 0.745), 110, (34, 32, 30), mode='dark', speck=0),
    photo=ph(0.52, 0.1, 0.5, 0.8), pb=(34, 32, 30), lg=(34, 32, 30), lw=.6, order='LgPTF', ft='b', vbox=(34, 32, 30),
    fcol=(34, 32, 30), fin=MINT)

# No Time to Die: the gun-barrel black and white, the gold stencil capitals cut off the poster in two lines, Bond at the head
std('no-time-to-die-2021', ('grad', [(0, (236, 236, 236)), (.35, (40, 40, 40)), (1, (6, 6, 6))]), (200, 160, 70),
    [LC([(0.528, 0.633, 0.692, 0.7), (0.528, 0.7, 0.828, 0.764)], 80, gapf=.2, valign='base', margin=0, cuts=[key_cut(lambda a: (a[..., 0] > .5) & (a[..., 1] > .35) & (a[..., 2] < .4) & (_sat(a) > .25))] * 2), LC([(0.61, 0.763, 0.78, 0.827), (0.695, 0.826, 0.882, 0.89)], 80, gapf=.2, valign='base', margin=0, cuts=[key_cut(lambda a: (a[..., 0] > .5) & (a[..., 1] > .35) & (a[..., 2] < .4) & (_sat(a) > .25))] * 2)],
    tgap=8, photo=ph(0.4, 0.16, 0.525, 0.5), pb=(204, 164, 74), lg=(20, 20, 20), lw=.6, order='LPTF', ft='c',
    vbox=(204, 164, 74), vink=(20, 20, 20), fcol=(200, 196, 190), fin=SLIP, dotst=(['ACTION'], (200, 40, 40), (246, 243, 234)))

# The Unforgivable: prison grey-green, the white heavy THE UNFORGIVABLE lifted off the poster, Ruth's face
std('the-unforgivable-2021', ('grad', [(0, (90, 96, 90)), (.6, (40, 42, 40)), (1, (12, 12, 12))]), WHT,
    L((0.18, 0.75, 0.82, 0.89), 120, WHT, mode='key', key=(245, 245, 245), t=(40, 100)),
    photo=ph(0.55, 0.4, 0.75, 1.15), pb=WHT, lg=WHT, lw=.6, order='LPTF', ft='b', vbox=WHT, vink=(40, 42, 40),
    fcol=(200, 204, 200), fin=MINT)


# =====================================================================================
# the 2019 shelf (films-2019.json).  Same approach as 2021-2025.  Credits and typed labels
# checked on IMDb (17 Nov 2026).  Toy Story 4 (Pixar) is a clamshell.
# =====================================================================================

# Boy Erased: the poster's warm lamplight gold, the white serif capitals lifted off the coat, Jared between his parents
std('boy-erased-2018', ('grad', [(0, (190, 150, 70)), (.6, (100, 76, 36)), (1, (30, 22, 10))]), WHT,
    [L((0.395, 0.68, 0.608, 0.737), 60, WHT, mode='light', cut=(.25, .55), speck=0), L((0.295, 0.738, 0.704, 0.795), 60, WHT, mode='light', cut=(.25, .55), speck=0)],
    tgap=8, photo=ph(0.51, 0.38, 0.5, 0.85), pb=WHT, lg=WHT, lw=.6, order='LPTF', ft='a', vbox=WHT, vink=(100, 76, 36),
    fcol=(236, 222, 196), fin=MINT)

# The Favourite: the poster's cream, the brown engraved capitals, the three of them in the frame
std('the-favourite-2018', ('solid', (236, 228, 212)), (90, 74, 50),
    [T('THE', 'ter', 26, (92, 76, 52), track=.6), L((0.1, 0.11, 0.92, 0.23), 80, (92, 76, 52), mode='dark', speck=.01)],
    tgap=8, photo=ph(0.6, 0.55, 0.75, 0.9), pb=(92, 76, 52), lg=(92, 76, 52), lw=.6, order='LPTF', ft='b', vbox=(92, 76, 52),
    fcol=(92, 76, 52), fin=MINT)

# Cold War: black and white, the white condensed capitals, Wiktor and Zula
std('cold-war-2018', ('grad', [(0, (60, 60, 60)), (.5, (20, 20, 20)), (1, (6, 6, 6))]), WHT,
    L((0.16, 0.69, 0.84, 0.84), 100, WHT, mode='light', speck=.01),
    photo=ph(0.52, 0.27, 0.75, 1.05), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['A PAWEŁ PAWLIKOWSKI', 'FILM'], ccol=WHT,
    ft='c', vbox=WHT, vink=(20, 20, 20), fcol=(200, 200, 200), fin=MINT,
    dotst=(['NEW', 'RELEASE'], (30, 30, 34), (246, 243, 234)))

# Green Book: the car's turquoise, the thin white capitals lifted off the sky, Tony and Don in the car
std('green-book-2018', ('grad', [(0, (40, 140, 160)), (.6, (20, 110, 130)), (1, (8, 50, 60))]), WHT,
    L((0.07, 0.182, 0.93, 0.266), 70, WHT, mode='light', cut=(.25, .55), speck=0),
    photo=ph(0.5, 0.68, 0.9, 1.2), pb=WHT, lg=WHT, lw=.6, order='LTPF', ft='b', vbox=WHT, vink=(20, 110, 130),
    fcol=(210, 236, 240), fin=MINT)

# Shoplifters: the woodblock-print sand and indigo, a white italic like the poster's (typeset: the poster's is set sideways inside a framed panel of waves, and white on the sand here would vanish), the family at the shore
std('shoplifters-2018', ('grad', [(0, (222, 210, 184)), (.6, (200, 186, 160)), (1, (160, 150, 130))]), (40, 50, 96),
    T('Shoplifters', 'teri', 92, (36, 46, 92)),
    photo=ph(0.42, 0.42, 0.72, 1.7), pb=(36, 46, 92), lg=(36, 46, 92), lw=.6, order='LPTCF',
    credit=['A HIROKAZU KOREEDA', 'FILM'], ccol=(36, 46, 92), ft='a', vbox=(36, 46, 92), fcol=(36, 46, 92), fin=MINT)

# Border: the Swedish forest's dark green, the yellow geometric capitals, Tina in her uniform
std('border-2018', ('grad', [(0, (30, 50, 30)), (.6, (12, 22, 12)), (1, (4, 8, 4))]), (240, 220, 40),
    L((0.08, 0.11, 0.92, 0.25), 90, (242, 222, 44), mode='key', key=(240, 220, 40), t=(70, 150), speck=.01),
    photo=ph(0.43, 0.45, 0.5, 1.1), pb=(242, 222, 44), lg=WHT, lw=.6, order='LPTCF', credit=['AN ALI ABBASI', 'FILM'],
    ccol=(242, 222, 44), ft='d', vbox=(242, 222, 44), vink=(12, 22, 12), fcol=(200, 210, 196), fin=MINT)

# The Ballad of Buster Scruggs: the poster's red tooled leather, its cream western script cut off it (the gun barrels it twines through left behind)
std('the-ballad-of-buster-scruggs-2018', ('grad', [(0, (170, 40, 30)), (.6, (110, 24, 18)), (1, (50, 10, 8))]), (240, 220, 180),
    LC([(0.165, 0.1, 0.89, 0.66)], 260, cuts=[key_cut(lambda a: (a[..., 0] > .65) & (a[..., 1] > .5) & (a[..., 2] > .35))]),
    tgap=4, lg=(242, 222, 184), lw=.6, order='LTCSF', credit=['A FILM BY', 'JOEL & ETHAN COEN'], ccol=(242, 222, 184), ft='a',
    vbox=(242, 222, 184), vink=(110, 24, 18), fcol=(230, 200, 180), fin=SLIP, stick=RWD())

# Minding the Gap: black torn tape, the white hand lettering lifted off the poster's black strip, Zack skating
std('minding-the-gap-2018', ('grad', [(0, (40, 40, 44)), (.6, (16, 16, 18)), (1, (6, 6, 6))]), WHT,
    L((0.055, 0.562, 0.94, 0.682), 90, WHT, mode='light'),
    photo=ph(0.5, 0.13, 1.0, 0.8), pb=WHT, lg=WHT, lw=.5, order='LPTCF', credit=['A BING LIU', 'FILM'], ccol=WHT, ft='b',
    vbox=WHT, vink=(16, 16, 18), fcol=(200, 200, 204), fin=MINT)

# A Star Is Born: stage-light black, the gold serif capitals cut off the poster word by word (stepped there, one line here), Jack and Ally
std('a-star-is-born-2018', ('grad', [(0, (70, 70, 70)), (.6, (30, 30, 30)), (1, (10, 10, 10))]), (196, 150, 50),
    LC([(0.223, 0.145, 0.351, 0.208), (0.145, 0.202, 0.631, 0.303), (0.51, 0.301, 0.693, 0.402), (0.378, 0.398, 0.917, 0.5)], 76, gapf=.5, valign='base', margin=0, cuts=[key_cut(lambda a: (a[..., 0] > .5) & (a[..., 0] > a[..., 2] + .18) & (a[..., 1] > .33))] * 4),
    photo=ph(0.42, 0.72, 0.9, 0.5), pb=(200, 156, 56), lg=WHT, lw=.6, order='LPgTF', ft='e', vbox=(200, 156, 56),
    vink=(30, 30, 30), fcol=(210, 210, 210), fin=MINT)

# Free Solo: El Capitan's granite and the forest far below, the white spaced capitals lifted off the trees, Alex on the wall
std('free-solo-2018', ('grad', [(0, (150, 130, 110)), (.5, (70, 80, 60)), (1, (20, 30, 20))]), WHT,
    [L((0.245, 0.658, 0.755, 0.735), 70, WHT, mode='light', cut=(.3, .6), speck=0), L((0.15, 0.74, 0.85, 0.842), 70, WHT, mode='light', cut=(.3, .6), speck=0)],
    photo=ph(0.48, 0.3, 0.825, 1.15), pb=WHT, lg=WHT, lw=.7, order='LPTCF', credit=['A DOCUMENTARY'], ccol=WHT, ft='a', vbox=WHT,
    vink=(70, 80, 60), fcol=(220, 220, 210), fin=MINT)

# Roma: black and white, the big yellow serif capitals, the family on the beach
std('roma-2018', ('grad', [(0, (226, 226, 224)), (.6, (190, 190, 188)), (1, (130, 130, 128))]), (232, 190, 40),
    L((0.13, 0.67, 0.88, 0.9), 110, (234, 192, 44), mode='key', key=(232, 190, 40), t=(70, 150), speck=.01),
    photo=ph(0.55, 0.38, 0.9, 0.6), pb=(234, 192, 44), lg=(20, 20, 20), lw=.6, order='LPTCSF',
    credit=['AN ALFONSO CUARÓN', 'FILM'], ccol=(20, 20, 20), ft='b', vbox=(234, 192, 44), vink=(20, 20, 20),
    fcol=(220, 220, 220), fin=MINT, stick=flow(dot, 70, ['STAFF', 'PICK'], (60, 150, 80), (246, 243, 234), d=62))

# Spider-Man: Into the Spider-Verse: the upside-down city blue, the poster's red comic SPIDER-MAN and its subtitle cut off it, Miles falling
std('spider-man-into-the-spider-verse-2018', ('grad', [(0, (30, 40, 90)), (.5, (60, 110, 180)), (1, (200, 220, 240))]), (226, 30, 40),
    [LC([(0.13, 0.77, 0.875, 0.892)], 84), L((0.265, 0.896, 0.735, 0.924), 26, WHT, mode='light', speck=0)],
    tgap=8, photo=ph(0.45, 0.4, 0.75, 0.75), pb=(228, 32, 42), lg=(14, 14, 20), lw=.6, order='LPTF', ft='c', vbox=(228, 32, 42),
    fcol=(20, 30, 60), fin=MINT)

# Can You Ever Forgive Me?: the poster's typing-paper cream, typewriter lettering (typeset: the poster's battered typewriter letters lift, but at spine size they lose the F and the M), the typewriter at the head
std('can-you-ever-forgive-me-2018', ('grad', [(0, (236, 228, 210)), (.6, (210, 200, 180)), (1, (120, 110, 96))]), (30, 28, 26),
    T('Can You Ever Forgive Me?', 'monob', 54, (30, 28, 26), track=.02, rough=.3),
    photo=ph(0.5, 0.62, 1.0, 1.25), pb=(30, 28, 26), lg=(30, 28, 26), lw=.6, order='LPTF', ft='b', vbox=(30, 28, 26),
    fcol=(30, 28, 26), fin=MINT)

# mid90s: LA sky blue, the big white serif lower case lifted off the poster, Stevie at the head
std('mid90s-2018', ('grad', [(0, (150, 180, 210)), (.5, (120, 100, 80)), (1, (50, 36, 26))]), WHT,
    L((0.035, 0.585, 0.965, 0.745), 120, WHT, mode='key', key=(252, 252, 252), t=(25, 60)),
    photo=ph(0.5, 0.28, 0.48, 1.6), pb=WHT, lg=WHT, lw=.5, order='LTPCF', credit=['A JONAH HILL', 'FILM'], ccol=WHT, ft='a',
    vbox=WHT, vink=(120, 100, 80), fcol=(230, 220, 210), fin=MINT)

# Bohemian Rhapsody: the poster's violet-to-gold Live Aid sky, its yellow BOHEMIAN and thin gold RHAPSODY lifted, Freddie on stage
std('bohemian-rhapsody-2018', ('grad', [(0, (140, 50, 200)), (.45, (200, 70, 150)), (.75, (240, 160, 40)), (1, (120, 60, 10))]), (246, 214, 50),
    [L((0.13, 0.17, 0.87, 0.255), 70, (248, 216, 54), mode='key', key=(246, 210, 50), t=(70, 150), speck=.01), L((0.205, 0.274, 0.8, 0.346), 50, (248, 216, 54), mode='key', key=(240, 200, 60), t=(60, 130), speck=0)],
    tgap=8, photo=ph(0.5, 0.68, 0.825, 0.45), pb=(248, 216, 54), lg=WHT, lw=.6, order='LPTSF', ft='d', vbox=(248, 216, 54),
    vink=(120, 60, 10), fcol=WHT, fin=SLIP, stick=RWD(fill=(250, 200, 220), ink=(110, 20, 60)))

# Triple Frontier: the poster's torn-paper white, dark distressed capitals (typeset: on the poster FRONTIER dissolves into the treeline, so a lift comes off half-faded), the five of them
std('triple-frontier-2019', ('grad', [(0, (230, 230, 226)), (.6, (200, 200, 196)), (1, (110, 110, 104))]), (34, 36, 34),
    T('TRIPLE FRONTIER', 'intbk', 74, (34, 36, 34), squeeze=.84, rough=.6),
    photo=ph(0.5, 0.22, 1.0, 1.4), pb=(34, 36, 34), lg=(34, 36, 34), lw=.6, order='L-PTF', ft='a', vbox=(34, 36, 34),
    fcol=(34, 36, 34), fin=MINT)

# Guava Island: the jungle black, the poster's red hand-cut GUAVA ISLAND cut off it, Deni and Kofi
std('guava-island-2019', ('grad', [(0, (20, 50, 46)), (.6, (8, 16, 16)), (1, (4, 6, 6))]), (214, 70, 60),
    LC([(0.21, 0.022, 0.75, 0.19), (0.155, 0.186, 0.808, 0.356)], 90, gapf=.2, valign='base', margin=0, cuts=[key_cut(lambda a: (a[..., 0] > .6) & (a[..., 1] < .45) & (a[..., 2] < .45))] * 2),
    photo=ph(0.45, 0.62, 0.75, 1.0), pb=(40, 140, 120), lg=WHT, lw=.6, order='LPTF', ft='b', vbox=(216, 72, 62),
    vink=(8, 16, 16), fcol=(170, 200, 190), fin=MINT)

# The Boy Band Con: the poster's flat orange, its cream outlined THE BOY BAND CON and the subtitle lifted (stacked there, one line here)
std('the-boy-band-con-the-lou-pearlman-story-2019', ('solid', (240, 90, 20)), (250, 236, 220),
    [L([(0.05, 0.095, 0.2, 0.15), (0.055, 0.152, 0.285, 0.234), (0.055, 0.236, 0.36, 0.315), (0.05, 0.317, 0.285, 0.4)], 70, (252, 238, 222), mode='light', speck=0, gapf=.35), L((0.055, 0.433, 0.415, 0.454), 22, (252, 238, 222), mode='light', speck=0)],
    tgap=8, photo=ph(0.75, 0.68, 0.675, 0.65), pb=(252, 238, 222), lg=(20, 18, 16), lw=.6, order='LPTCF',
    credit=['A DOCUMENTARY'], ccol=(20, 18, 16), ft='e', vbox=(20, 18, 16), fcol=(20, 18, 16), fin=MINT)

# Extremely Wicked, Shockingly Evil and Vile: courtroom black, the poster's yellow EXTREMELY / WICKED, SHOCKINGLY EVIL AND VILE lifted, Ted at the head
std('extremely-wicked-shockingly-evil-and-vile-2019', ('grad', [(0, (30, 40, 60)), (.6, (14, 18, 28)), (1, (4, 6, 10))]), (248, 210, 40),
    [L((0.035, 0.05, 0.965, 0.143), 66, (248, 212, 44), mode='key', key=(240, 210, 50), t=(70, 150)), L((0.03, 0.147, 0.965, 0.307), 66, (248, 212, 44), mode='key', key=(240, 210, 50), t=(70, 150))],
    tgap=8, photo=ph(0.52, 0.6, 0.6, 0.85), pb=(248, 212, 44), lg=WHT, lw=.6, order='LPTF', ft='a', vbox=(248, 212, 44),
    vink=(14, 18, 28), fcol=(190, 196, 210), fin=MINT, dotst=(['DRAMA'], (200, 40, 40), (246, 243, 234)))

# Unicorn Store: the lawn's green, the poster's rainbow-sheen UNICORN STORE cut off it in its own colours, Kit in her paint
std('unicorn-store-2017', ('grad', [(0, (60, 110, 50)), (.6, (26, 50, 22)), (1, (8, 16, 6))]), (200, 170, 240),
    LC([(0.1, 0.18, 0.91, 0.355)], 110, cuts=[key_cut(lambda a: _lum(a) > .6)]),
    photo=ph(0.5, 0.66, 0.75, 0.9), pb=(250, 200, 230), lg=WHT, lw=.6, order='LgPTF', ft='b', vbox=(250, 200, 230),
    vink=(26, 50, 22), fcol=(200, 220, 190), fin=MINT)

# Dolemite Is My Name: the poster's cream and seventies orange-teal stripes, black slab capitals (typeset: the poster's climb a slanted baseline across dark photo stripes, which a lift picks up with them), Rudy in his white suit
std('dolemite-is-my-name-2019', ('grad', [(0, (240, 232, 216)), (.35, (40, 140, 140)), (.7, (210, 90, 30)), (1, (90, 36, 14))]), (20, 18, 16),
    T('DOLEMITE IS MY NAME', 'intbk', 72, (20, 18, 16), squeeze=.84, outline=((244, 236, 220), 2.0)),
    photo=ph(0.52, 0.13, 0.5, 1.05), pb=(20, 18, 16), lg=(20, 18, 16), lw=.6, order='LTPF', ft='c', vbox=(20, 18, 16), fcol=WHT,
    fin=MINT)

# Greenberg: white, the small green GREENBERG lifted off the poster, Roger looking up
std('greenberg-2010', ('solid', (244, 244, 240)), (30, 110, 60),
    L((0.27, 0.278, 0.73, 0.327), 84, (30, 112, 62), mode='dark'),
    photo=ph(0.5, 0.85, 0.6, 1.2), pb=(30, 112, 62), lg=(30, 30, 30), lw=.6, order='LPTF', ft='b', vbox=(30, 112, 62),
    fcol=(30, 30, 30), fin=SLIP, seed=2010)

# Good Boys: the poster's flat red, the fat white GOOD BOYS with the devil horns, the three of them looking up
std('good-boys-2019', ('solid', (214, 40, 30)), WHT,
    L([(0.14, 0.17, 0.86, 0.305), (0.14, 0.305, 0.86, 0.43)], 100, WHT, mode='light', speck=.01),
    photo=ph(0.5, 0.88, 1.0, 0.65), pb=WHT, lg=WHT, lw=.6, order='LPTSF', ft='a', vbox=WHT, vink=(214, 40, 30), fcol=WHT,
    fin=MINT, stick=flow(dot, 70, ['NEW', 'RELEASE'], (40, 110, 150), (246, 243, 234), d=62))

# Twinsters: the bedsheet white, the slate-blue thin capitals lifted off the poster, Sam and Anaïs in bed
std('twinsters-2015', ('grad', [(0, (236, 238, 240)), (.6, (200, 204, 208)), (1, (150, 154, 160))]), (40, 54, 80),
    L((0.105, 0.108, 0.895, 0.218), 76, (42, 56, 82), mode='dark'),
    photo=ph(0.5, 0.82, 1.0, 1.1), pb=(42, 56, 82), studio=['SMALL PACKAGE', 'FILMS'], scol=(42, 56, 82), order='lPTCF',
    credit=['A DOCUMENTARY'], ccol=(42, 56, 82), ft='d', vbox=(42, 56, 82), fcol=(42, 56, 82), fin=SLIP)

# Booksmart: the poster's denim blue, the yellow slab lower case lifted, Amy and Molly
std('booksmart-2019', ('grad', [(0, (230, 226, 220)), (.35, (40, 70, 130)), (1, (14, 24, 50))]), (248, 220, 40),
    L((0.02, 0.51, 0.98, 0.604), 100, (250, 222, 44), mode='key', key=(254, 234, 47), t=(60, 120)),
    photo=ph(0.5, 0.2, 1.0, 0.45), pb=(250, 222, 44), lg=(30, 30, 34), lw=.6, order='LPTF', ft='a', vbox=(250, 222, 44),
    vink=(14, 24, 50), fcol=(200, 210, 230), fin=MINT)

# Three Identical Strangers: the poster's yellow, its black jigsaw-tile THREE / IDENTICAL / STRANGERS cut off it as tiles and set end to end, the three brothers
std('three-identical-strangers-2018', ('solid', (246, 214, 30)), (20, 18, 14),
    LC([(0.045, 0.112, 0.955, 0.285), (0.045, 0.285, 0.955, 0.452), (0.045, 0.452, 0.955, 0.625)], 70, gapf=.04, margin=0, cuts=[key_cut(lambda a: _lum(a) > -1)] * 3),
    photo=ph(0.5, 0.88, 0.9, 0.6), pb=(20, 18, 14), lg=(20, 18, 14), lw=.5, order='LPTCF', credit=['A DOCUMENTARY'],
    ccol=(20, 18, 14), ft='b', vbox=(20, 18, 14), vink=(246, 214, 30), fcol=(20, 18, 14), fin=MINT)

# Stop Making Sense (1984): an old tape, the stage black, the poster's thin red STOP / MAKING / SENSE lifted (stacked there, one line here), David in the big suit
std('stop-making-sense-1984', ('grad', [(0, (40, 36, 34)), (.6, (14, 12, 12)), (1, (4, 4, 4))]), (220, 40, 30),
    L([(0.55, 0.665, 0.93, 0.813), (0.55, 0.813, 0.93, 0.861), (0.55, 0.86, 0.93, 0.955)], 76, (224, 44, 34), mode='key', key=(233, 38, 24), t=(60, 130), speck=0),
    photo=ph(0.4, 0.35, 0.9, 0.5), pb=(224, 44, 34), studio=['TALKING HEADS'], scol=(220, 214, 200), order='lPTCSF',
    credit=['A JONATHAN DEMME', 'FILM'], ccol=(220, 214, 200), ft='e', fcol=(220, 214, 200), fin=OLD, seed=1984,
    stick=BAR('59 5336', top='DOCUMENTARY', fill=(214, 230, 214), ink=(30, 60, 40)))

# Over the Garden Wall: the autumn wood's dusk, the poster's gold storybook OVER THE GARDEN WALL cut off it, Wirt and Greg
std('over-the-garden-wall-2014', ('grad', [(0, (120, 110, 60)), (.5, (60, 50, 26)), (1, (20, 16, 8))]), (210, 160, 70),
    LC([(0.1, 0.775, 0.9, 0.965)], 140, cuts=[key_cut(lambda a: (_lum(a) > .22) & (a[..., 0] > a[..., 2] + .1))]),
    tgap=8, photo=ph(0.5, 0.5, 0.6, 1.15), pb=(214, 166, 76), lg=WHT, lw=.6, order='LTPF', ft='a', vbox=(214, 166, 76),
    vink=(60, 50, 26), fcol=(210, 200, 180), fin=SLIP)

# I Love You, Now Die: the poster's slatted blue face, its white heavy title and red subtitle lifted, Michelle
std('i-love-you-now-die-the-commonwealth-v-michelle-carter-2019', ('grad', [(0, (80, 90, 120)), (.6, (30, 34, 50)), (1, (8, 10, 16))]), WHT,
    [L((0.02, 0.705, 0.98, 0.762), 60, WHT, mode='light'), L((0.02, 0.762, 0.98, 0.786), 18, (220, 70, 70), mode='key', key=(200, 40, 40), t=(80, 170), speck=0)],
    tgap=8, photo=ph(0.45, 0.25, 0.9, 0.6), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['A DOCUMENTARY'], ccol=WHT, ft='b',
    vbox=WHT, vink=(30, 34, 50), fcol=(190, 196, 210), fin=MINT)

# The Lunchbox: the poster's warm cream, its red script the Lunch and dark BOX cut off it, Saajan and his tiffin
std('the-lunchbox-2013', ('grad', [(0, (240, 228, 200)), (.6, (220, 200, 160)), (1, (150, 110, 70))]), (190, 30, 30),
    LC([(0.03, 0.125, 0.655, 0.265)], 120, cuts=[key_cut(lambda a: (_lum(a) < .3) | ((a[..., 0] > .55) & (a[..., 1] < .3)))]),
    photo=ph(0.45, 0.45, 0.6, 0.75), pb=(190, 30, 30), lg=(40, 30, 24), lw=.6, order='LPgTF', ft='c', vbox=(190, 30, 30),
    fcol=(40, 30, 24), fin=SLIP)

# Mommy Dead and Dearest: the poster's cream wallpaper, its black capitals lifted off the crime-scene tape and set back on yellow, mother and daughter
std('mommy-dead-and-dearest-2017', ('grad', [(0, (240, 234, 220)), (.6, (220, 210, 190)), (1, (160, 150, 130))]), (20, 18, 16),
    [L((0.1, 0.63, 0.9, 0.712), 60, (20, 18, 16), mode='dark', plate=((246, 222, 40), 10, 6)), L((0.165, 0.745, 0.815, 0.828), 60, (20, 18, 16), mode='dark', plate=((246, 222, 40), 10, 6))],
    photo=ph(0.5, 0.25, 1.0, 0.8), pb=(20, 18, 16), lg=(20, 18, 16), lw=.6, order='LPTCSF', credit=['A DOCUMENTARY'],
    ccol=(20, 18, 16), ft='b', vbox=(20, 18, 16), fcol=(20, 18, 16), fin=MINT, stick=PRC(['$2.99', 'CRIME']))

# Titus (1999): a real rental, the poster's electric blue, the spaced white Roman capitals, Titus in his helmet (no logo file: its company in type)
std('titus-1999', ('grad', [(0, (40, 150, 230)), (.5, (20, 80, 160)), (1, (6, 20, 50))]), WHT,
    L((0.035, 0.122, 0.96, 0.22), 90, WHT, mode='light'),
    photo=ph(0.5, 0.6, 0.66, 1.6), pb=WHT, studio=['CLEAR BLUE SKY', 'PRODUCTIONS'], scol=WHT, order='lPTCF',
    credit=['ANTHONY HOPKINS', 'JESSICA LANGE'], ccol=WHT, ft='a', vbox=WHT, vink=(20, 80, 160), fcol=(200, 220, 240),
    fin=RENTAL, seed=1999)

# Leaving Neverland: the old photo's dark, the white heavy capitals lifted off it, the boy in the hat
std('leaving-neverland-2019', ('grad', [(0, (90, 40, 40)), (.6, (30, 16, 16)), (1, (8, 4, 4))]), WHT,
    [L((0.345, 0.525, 0.92, 0.596), 66, WHT, mode='key', key=(252, 252, 252), t=(30, 70)), L((0.028, 0.594, 0.972, 0.67), 66, WHT, mode='key', key=(252, 252, 252), t=(30, 70))],
    photo=ph(0.6, 0.3, 0.75, 0.45), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['A DOCUMENTARY'], ccol=WHT, ft='d', vbox=WHT,
    vink=(30, 16, 16), fcol=(210, 196, 196), fin=MINT)

# The Big Sick: Chicago sky, the yellow fat big sick lifted off the family (its thin THE, half on the giraffe, typeset), Kumail and Emily
std('the-big-sick-2017', ('grad', [(0, (190, 210, 226)), (.5, (120, 140, 160)), (1, (40, 50, 60))]), (246, 230, 30),
    [T('THE', 'her', 34, (246, 230, 30), track=.1), L((0.09, 0.735, 0.93, 0.875), 120, (246, 230, 30), mode='key', key=(245, 235, 40), t=(90, 180), outline=((40, 40, 40), 1.4))],
    photo=ph(0.5, 0.38, 0.72, 1.4), pb=(246, 230, 30), lg=WHT, lw=.6, order='LPTF', ft='a', vbox=(246, 230, 30),
    vink=(40, 50, 60), fcol=WHT, fin=MINT)

# Sleepers (1996): a real rental, black, the spaced gold serif capitals, the four of them
std('sleepers-1996', ('grad', [(0, (40, 36, 30)), (.6, (14, 12, 10)), (1, (4, 4, 4))]), (210, 170, 90),
    L((0.04, 0.322, 0.965, 0.392), 76, (214, 174, 96), mode='light'),
    photo=ph(0.5, 0.72, 1.0, 0.75), pb=(214, 174, 96), lg=WHT, lw=.6, order='LPTCSF', credit=['ROBERT DE NIRO', 'BRAD PITT'],
    ccol=(214, 174, 96), ft='b', vbox=(214, 174, 96), vink=(14, 12, 10), fcol=(190, 180, 160), fin=RENTAL, seed=1996,
    stick=BAR('75 3718', top='CRIME', fill=(220, 236, 250), ink=(20, 40, 80)))

# English Vinglish: the poster's yellow-green, its black heavy capitals with the red Devanagari letters cut off it as they are, Shashi with her arms out
std('english-vinglish-2012', ('grad', [(0, (236, 230, 120)), (.6, (190, 190, 80)), (1, (100, 100, 40))]), (20, 18, 16),
    [LC([(0.028, 0.068, 0.97, 0.183)], 70, cuts=[key_cut(lambda a: (_lum(a) < .3) | ((a[..., 0] > .55) & (a[..., 1] < .3)))]), LC([(0.058, 0.183, 0.934, 0.302)], 70, cuts=[key_cut(lambda a: (_lum(a) < .3) | ((a[..., 0] > .55) & (a[..., 1] < .3)))])],
    photo=ph(0.5, 0.5, 0.675, 0.65), pb=(200, 30, 30), lg=(20, 18, 16), lw=.6, order='LTPF', ft='e', vbox=(200, 30, 30),
    fcol=(20, 18, 16), fin=SLIP)

# Living Dolls: the poster's white, the grey heavy capitals and red subtitle lifted, the painted nesting dolls
std('living-dolls-2013', ('grad', [(0, (246, 244, 240)), (.6, (226, 222, 216)), (1, (170, 160, 156))]), (70, 70, 74),
    [L((0.148, 0.802, 0.845, 0.862), 70, (72, 72, 76), mode='dark'), L((0.142, 0.864, 0.846, 0.887), 18, (210, 40, 70), mode='key', key=(220, 50, 80), t=(60, 140), speck=0)],
    tgap=8, photo=ph(0.5, 0.5, 1.0, 0.85), pb=(210, 40, 70), lg=(72, 72, 76), lw=.6, order='LPTCF', credit=['A DOCUMENTARY'],
    ccol=(72, 72, 76), ft='a', vbox=(210, 40, 70), fcol=(72, 72, 76), fin=MINT)

# All the Money in the World: Rome by flashbulb, the cream engraved capitals lifted, Gail in the press scrum
std('all-the-money-in-the-world-2017', ('grad', [(0, (60, 70, 50)), (.6, (20, 24, 18)), (1, (6, 6, 4))]), (236, 228, 206),
    [L([(0.363, 0.66, 0.634, 0.696), (0.163, 0.702, 0.834, 0.786)], 62, (238, 230, 208), mode='light'), L([(0.382, 0.792, 0.614, 0.827), (0.162, 0.833, 0.837, 0.918)], 62, (238, 230, 208), mode='light')],
    tgap=8, photo=ph(0.45, 0.3, 0.6, 0.9), pb=(238, 230, 208), lg=WHT, lw=.6, order='LPTF', ft='b', vbox=(238, 230, 208),
    vink=(20, 24, 18), fcol=(200, 196, 180), fin=MINT)

# Shot Caller: prison-yard black, grey distressed capitals (typeset: the poster's letters lift, but they are scratched so heavily that at spine size they read as noise), Money's face
std('shot-caller-2017', ('grad', [(0, (60, 60, 60)), (.6, (22, 22, 22)), (1, (6, 6, 6))]), (200, 200, 200),
    T('SHOT CALLER', 'hcnb', 92, (206, 206, 206), squeeze=.76, bold=1.0, rough=.6),
    photo=ph(0.5, 0.17, 0.525, 1.05), pb=(206, 206, 206), lg=WHT, lw=.6, order='LPTCSF', credit=['A RIC ROMAN WAUGH', 'FILM'],
    ccol=(206, 206, 206), ft='c', vbox=(206, 206, 206), vink=(22, 22, 22), fcol=(180, 180, 180), fin=SLIP, stick=RWD())

# The Problem with Apu: Springfield yellow, the red The Problem with and the black APU lifted, Hari in his glasses
std('the-problem-with-apu-2017', ('solid', (250, 210, 30)), (20, 18, 16),
    [L((0.274, 0.438, 0.724, 0.482), 36, (200, 40, 30), mode='key', key=(200, 40, 30), t=(70, 150), speck=0), L((0.314, 0.503, 0.684, 0.615), 110, (20, 18, 16), mode='dark')],
    tgap=8, photo=ph(0.55, 0.9, 0.4, 1.2), pb=(20, 18, 16), lg=(20, 18, 16), lw=.6, order='L-PTF', ft='b', vbox=(20, 18, 16),
    vink=(250, 210, 30), fcol=(20, 18, 16), fin=MINT)

# Police Story (1985): an import rental, black capitals on the yellow police tape (typeset: on the poster they are printed on two crossed, tilted strips of tape), Jackie with his gun
std('police-story-1985', ('grad', [(0, (90, 96, 90)), (.6, (40, 44, 40)), (1, (14, 14, 12))]), (20, 18, 16),
    T('POLICE STORY', 'hcnb', 76, (20, 18, 16), squeeze=.8, bold=.8, box=((246, 222, 40), 10, 6)),
    photo=ph(0.4, 0.15, 0.675, 1.7), pb=(246, 222, 40), lg=WHT, lw=.6, order='LPTCF', credit=['JACKIE CHAN'],
    ccol=(246, 222, 40), ft='a', vbox=(246, 222, 40), vink=(20, 18, 16), fcol=(200, 200, 190), fin=RENTAL, seed=1985)

# The Wife: Stockholm night and pink blossom, thin spaced white capitals, Joan
std('the-wife-2017', ('grad', [(0, (60, 50, 70)), (.6, (22, 18, 26)), (1, (60, 20, 40))]), WHT,
    [L((0.44, 0.718, 0.58, 0.746), 26, WHT, mode='light', speck=0), L((0.278, 0.744, 0.73, 0.805), 90, WHT, mode='light')],
    tgap=8, photo=ph(0.3, 0.3, 0.6, 1.1), pb=(220, 120, 160), lg=WHT, lw=.6, order='LPTF', ft='d', vbox=(220, 120, 160),
    fcol=(220, 210, 220), fin=MINT)

# The Old Man & the Gun: the poster's cream, its red serif lettering lifted (stacked there, one line here), Forrest tipping his hat
std('the-old-man-the-gun-2018', ('solid', (240, 232, 214)), (180, 50, 40),
    L([(0.114, 0.117, 0.384, 0.22), (0.178, 0.216, 0.445, 0.295), (0.104, 0.292, 0.447, 0.4)], 76, (182, 52, 42), mode='key', key=(180, 50, 40), t=(70, 150), gapf=.3),
    photo=ph(0.65, 0.13, 0.48, 0.45), pb=(182, 52, 42), lg=(40, 50, 70), lw=.6, order='LTPSF', ft='a', vbox=(182, 52, 42),
    fcol=(40, 50, 70), fin=MINT, stick=flow(dot, 70, ['STAFF', 'PICK'], (236, 130, 40), (30, 20, 10), d=62))

# A Serious Man (2009): Minnesota sky, the poster's white and bronze serif capitals cut off it, Larry on the roof
std('a-serious-man-2009', ('grad', [(0, (120, 150, 170)), (.6, (170, 190, 200)), (1, (90, 90, 90))]), WHT,
    LC([(0.448, 0.117, 0.583, 0.2), (0.086, 0.212, 0.945, 0.314), (0.292, 0.327, 0.741, 0.41)], 80, gapf=.25, valign='base', margin=0, cuts=[key_cut(lambda a: (_lum(a) > .85) | ((a[..., 0] > .45) & (a[..., 0] > a[..., 2] + .2)))] * 3),
    photo=ph(0.75, 0.65, 0.6, 0.8), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['A FILM BY', 'JOEL & ETHAN COEN'], ccol=WHT,
    ft='b', vbox=WHT, vink=(90, 90, 90), fcol=WHT, fin=SLIP, seed=2009)

# Taking Lives (2004): murky green-black, the scratchy cream serif, Illeana's face
std('taking-lives-2004', ('grad', [(0, (60, 70, 50)), (.6, (20, 24, 16)), (1, (6, 6, 4))]), (230, 220, 190),
    L((0.18, 0.13, 0.89, 0.197), 74, (232, 222, 192), mode='light'),
    photo=ph(0.6, 0.4, 0.675, 0.5), pb=(232, 222, 192), lg=WHT, lw=.6, order='LPTF', ft='e', vbox=(232, 222, 192),
    vink=(20, 24, 16), fcol=(190, 190, 170), fin=WORN, seed=2004)

# One Hour Photo (2002): a real rental, the photo lab's white, the navy rounded capitals, Sy and the negatives
std('one-hour-photo-2002', ('grad', [(0, (246, 246, 246)), (.6, (222, 222, 224)), (1, (160, 160, 170))]), (30, 50, 100),
    L([(0.053, 0.188, 0.647, 0.272), (0.055, 0.274, 0.429, 0.358)], 70, (30, 52, 104), mode='dark', gapf=.3),
    photo=ph(0.58, 0.65, 0.6, 1.15), pb=(30, 52, 104), lg=(30, 52, 104), lw=.6, order='LgPTF', ft='a', vbox=(30, 52, 104),
    fcol=(30, 52, 104), fin=RENTAL, seed=2002)

# We Live in Public: black, the white rounded capitals, the wall of pods
std('we-live-in-public-2009', ('grad', [(0, (40, 40, 44)), (.6, (14, 14, 16)), (1, (4, 4, 4))]), WHT,
    L((0.02, 0.142, 0.98, 0.199), 60, WHT, mode='light'),
    photo=ph(0.5, 0.55, 1.0, 0.6), pb=(240, 130, 40), lg=WHT, lw=.6, order='LPTCSF', credit=['AN ONDI TIMONER', 'FILM'],
    ccol=WHT, ft='b', vbox=(240, 130, 40), fcol=(200, 200, 204), fin=SLIP, seed=2009,
    stick=BAR('99 12811', top='DOCUMENTARY', fill=(250, 214, 60), ink=(30, 24, 20)))

# Mike Tyson: Undisputed Truth: black, the poster's white MIKE TYSON and red UNDISPUTED TRUTH cut off it, the tattooed head
std('mike-tyson-undisputed-truth-2013', ('grad', [(0, (40, 40, 40)), (.6, (14, 14, 14)), (1, (4, 4, 4))]), WHT,
    [LC([(0.224, 0.562, 0.904, 0.678), (0.224, 0.68, 0.782, 0.767)], 60, gapf=.25, valign='base', margin=0, cuts=[key_cut(lambda a: (_lum(a) > .85) | ((a[..., 0] > .55) & (a[..., 1] < .3)))] * 2), LC([(0.224, 0.771, 0.936, 0.822), (0.224, 0.822, 0.782, 0.912)], 60, gapf=.25, valign='base', margin=0, cuts=[key_cut(lambda a: (_lum(a) > .85) | ((a[..., 0] > .55) & (a[..., 1] < .3)))] * 2)],
    photo=ph(0.65, 0.25, 0.75, 0.75), pb=(214, 30, 30), lg=WHT, lw=.6, order='LPTF', ft='c', vbox=(214, 30, 30),
    fcol=(200, 200, 200), fin=SLIP)

# Perfect Bid: the game show's navy, the poster's yellow blocky PERFECT BID and its subtitle cut off it, Ted at his podium (no logo file: its company in type)
std('perfect-bid-the-contestant-who-knew-too-much-2017', ('grad', [(0, (30, 40, 120)), (.6, (14, 18, 60)), (1, (6, 8, 26))]), (250, 220, 40),
    LC([(0.017, 0.014, 0.984, 0.196)], 100, cuts=[key_cut(lambda a: (a[..., 0] > .7) & (a[..., 1] > .65) & (a[..., 2] < .45))]),
    tgap=8, photo=ph(0.35, 0.43, 0.525, 1.25), pb=(250, 222, 44), studio=['FORTYFPS', 'PRODUCTIONS'], scol=(250, 222, 44),
    order='lPTCF', credit=['A DOCUMENTARY'], ccol=WHT, ft='b', vbox=(250, 222, 44), vink=(14, 18, 60), fcol=(200, 206, 230),
    fin=MINT)

# McCabe & Mrs. Miller (1971): an old tape, Presbyterian Church mud and rain, the poster's cream circus-poster lettering lifted, McCabe in his fur coat
std('mccabe-mrs-miller-1971', ('grad', [(0, (150, 140, 120)), (.6, (90, 76, 60)), (1, (30, 24, 18))]), (240, 230, 210),
    L((0.045, 0.415, 0.982, 0.78), 150, (242, 232, 212), mode='light', outline=((60, 40, 30), 1.8)),
    photo=ph(0.45, 0.2, 0.6, 0.5), pb=(242, 232, 212), lg=WHT, lw=.6, order='LPTCF', credit=['WARREN BEATTY', 'JULIE CHRISTIE'],
    ccol=(242, 232, 212), ft='a', fcol=(230, 220, 200), fin=OLD, seed=1971)

# Miami Vice (2006): ocean-night blue, the poster's white MIAMI VICE in its blue box cut off it, Crockett in his shades
std('miami-vice-2006', ('grad', [(0, (40, 60, 110)), (.6, (16, 24, 50)), (1, (4, 6, 14))]), WHT,
    LC([(0.245, 0.845, 0.805, 0.955)], 130),
    photo=ph(0.3, 0.48, 0.6, 0.45), pb=WHT, lg=WHT, lw=.6, order='LTPSF', ft='d', vbox=WHT, vink=(16, 24, 50),
    fcol=(190, 200, 220), fin=WORN, seed=2006, stick=PRC(['$3.99', 'ACTION']))

# Small Town Crime: the poster's off-white, its red SMALL TOWN (skull for the O) and blue CRIME cut off it, stacked there and in one line here, Mike in his suit
std('small-town-crime-2018', ('grad', [(0, (238, 236, 230)), (.6, (214, 210, 204)), (1, (150, 146, 140))]), (180, 40, 40),
    LC([(0.058, 0.586, 0.313, 0.654), (0.058, 0.654, 0.313, 0.716), (0.058, 0.716, 0.313, 0.785)], 84, gapf=.3, valign='base', margin=0, cuts=[key_cut(lambda a: (_sat(a) > .25) & (_lum(a) < .65) & (a[..., 0] > a[..., 2]))] * 2 + [key_cut(lambda a: (a[..., 2] > a[..., 0] + .08) & (_lum(a) < .6))]),
    photo=ph(0.55, 0.12, 0.5, 1.4), pb=(182, 42, 42), lg=(30, 30, 30), lw=.6, order='LPTF', ft='a', vbox=(182, 42, 42),
    fcol=(30, 30, 30), fin=MINT)

# Den of Thieves: LA steel blue, the poster's red heavy capitals lifted off its white band and set back on one, Big Nick in his vest
std('den-of-thieves-2018', ('grad', [(0, (90, 110, 130)), (.6, (34, 42, 50)), (1, (10, 12, 14))]), (220, 30, 30),
    L((0.086, 0.485, 0.906, 0.59), 84, (220, 30, 30), mode='key', key=(220, 30, 30), t=(70, 150), plate=(WHT, 10, 6)),
    photo=ph(0.6, 0.8, 0.6, 1.0), pb=WHT, lg=WHT, lw=.6, order='LPgTF', ft='b', vbox=(220, 30, 30), fcol=(200, 206, 214),
    fin=MINT)

# The Bits of Yesterday: the retro-game neon on green, magenta and pink capitals (typeset: the poster is a small, soft image and its title runs into the green artwork, so cuts come out ragged and lose THE and OF) (no logo file: its company in type)
std('the-bits-of-yesterday-2018', ('grad', [(0, (40, 160, 90)), (.5, (30, 60, 80)), (1, (20, 10, 40))]), (250, 60, 200),
    [T('THE BITS OF', 'intbki', 36, (250, 120, 220)), T('YESTERDAY', 'intbki', 84, (250, 60, 200), outline=((30, 10, 40), 1.8))],
    tgap=8, photo=ph(0.5, 0.45, 0.75, 0.65), pb=(250, 60, 200), studio=['DREAM CASE', 'PRODUCTIONS'], scol=WHT, order='lPTCF',
    credit=['A DOCUMENTARY'], ccol=WHT, ft='e', vbox=(250, 60, 200), fcol=WHT, fin=MINT)

# The Equalizer 2: explosion amber and smoke, the yellow heavy capitals (typeset: on the poster the I of EQUALIZER is the falling 2, so a lift reads EQUAL ZER), McCall with his gun
std('the-equalizer-2-2018', ('grad', [(0, (230, 140, 40)), (.5, (110, 60, 20)), (1, (20, 14, 10))]), (250, 210, 40),
    TT([('THE', (250, 212, 44)), ('EQUALIZER 2', (250, 212, 44))], 'intbk', 80, sp=.25, squeeze=.84, outline=((40, 20, 10), 1.6)),
    photo=ph(0.25, 0.14, 0.6, 0.85), pb=(250, 212, 44), lg=WHT, lw=.6, order='LPTSF', ft='a', vbox=(250, 212, 44),
    vink=(20, 14, 10), fcol=(230, 210, 190), fin=MINT, stick=RWD())

# The Magnificent Seven (2016): the poster's grey-white, its white THE MAGNIFICENT SEVEN lifted off the red splash and set back on red, the seven walking
std('the-magnificent-seven-2016', ('grad', [(0, (200, 30, 30)), (.5, (120, 16, 16)), (1, (30, 6, 6))]), WHT,
    L((0.12, 0.17, 0.88, 0.288), 70, WHT, mode='key', key=(250, 250, 250), t=(30, 70), plate=((190, 30, 30), 10, 6)),
    photo=ph(0.5, 0.68, 1.0, 0.9), pb=WHT, lg=WHT, lw=.6, order='LPTF', ft='b', vbox=WHT, vink=(120, 16, 16),
    fcol=(236, 210, 206), fin=SLIP, seed=2016)

# Bound by Honor (1993): a 2-tape rental set, East LA red and black, the poster's red BLOOD in BLOOD out block cut off it as it is (the US title BOUND BY HONOR typeset under it: it isn't on this poster), the three cousins
std('bound-by-honor-1993', ('grad', [(0, (160, 20, 20)), (.5, (60, 8, 8)), (1, (6, 2, 2))]), (226, 30, 30),
    [LC([(0.186, 0.471, 0.814, 0.65)], 150, cuts=[key_cut(lambda a: (a[..., 0] > .6) & (a[..., 1] < .35))]), T('BOUND BY HONOR', 'herb', 32, (244, 236, 220), track=.2)],
    photo=ph(0.5, 0.15, 1.0, 0.6), pb=(230, 34, 34), lg=WHT, lw=.5, order='LPTCSF', tgap=10,
    credit=['A TAYLOR HACKFORD', 'FILM'], ccol=WHT, stick=flow(dot, 112, ['2-TAPE', 'SET'], (240, 230, 210), (60, 8, 8), d=104),
    ft='c', vbox=WHT, vink=(60, 8, 8), fcol=(220, 196, 196), fin=RENTAL, seed=1993, W=2 * w_for(115), notch_w=1.5 * w_for(115))  # 190 minutes: a 2-tape box

# The Act of Killing: the poster's magenta, the white heavy capitals, the giant fish and the dancers
std('the-act-of-killing-2012', ('grad', [(0, (180, 40, 120)), (.6, (110, 20, 80)), (1, (40, 8, 30))]), WHT,
    L([(0.04, 0.22, 0.98, 0.32), (0.3, 0.32, 0.98, 0.42)], 80, WHT, mode='light', speck=.01),
    photo=ph(0.5, 0.8, 1.0, 0.75), pb=WHT, lg=WHT, lw=.6, order='LTPCF', credit=['A DOCUMENTARY'], ccol=WHT, ft='b', vbox=WHT,
    vink=(110, 20, 80), fcol=(236, 210, 226), fin=SLIP)

# At the Heart of Gold: Inside the USA Gymnastics Scandal: the poster's white, its black AT THE and gold HEART OF GOLD cut off it word by word (stacked there, one line here) and the subtitle lifted, the gymnast mid-air
std('at-the-heart-of-gold-inside-the-usa-gymnastics-scandal-2019', ('grad', [(0, (246, 244, 240)), (.6, (226, 222, 214)), (1, (170, 160, 140))]), (20, 18, 16),
    [LC([(0.795, 0.209, 0.932, 0.301), (0.71, 0.314, 0.932, 0.406), (0.575, 0.418, 0.932, 0.511), (0.786, 0.522, 0.931, 0.617), (0.641, 0.627, 0.932, 0.721)], 70, gapf=.25, valign='base', margin=0, cuts=[key_cut(lambda a: _lum(a) < .3), key_cut(lambda a: _lum(a) < .3), key_cut(lambda a: (a[..., 0] > .5) & (a[..., 0] > a[..., 2] + .15) & (_lum(a) < .85)), key_cut(lambda a: (a[..., 0] > .5) & (a[..., 0] > a[..., 2] + .15) & (_lum(a) < .85)), key_cut(lambda a: (a[..., 0] > .5) & (a[..., 0] > a[..., 2] + .15) & (_lum(a) < .85))]), L([(0.468, 0.747, 0.932, 0.79), (0.275, 0.796, 0.935, 0.839)], 22, (20, 18, 16), mode='dark', gapf=.4)],
    tgap=8, photo=ph(0.4, 0.15, 0.6, 0.65), pb=(190, 160, 90), lg=(20, 18, 16), lw=.6, order='LPTCF', credit=['A DOCUMENTARY'],
    ccol=(20, 18, 16), ft='a', vbox=(190, 160, 90), fcol=(20, 18, 16), fin=MINT)

# Camp Hollywood (2004): LA sky blue, the red heavy capitals, the motel pool (no logo file: its company in type)
std('camp-hollywood-2004', ('grad', [(0, (180, 214, 230)), (.6, (120, 170, 190)), (1, (40, 70, 60))]), (180, 30, 30),
    [L((0.308, 0.103, 0.645, 0.197), 76, (182, 32, 32), mode='key', key=(170, 40, 40), t=(70, 150)), L((0.116, 0.219, 0.86, 0.316), 76, (182, 32, 32), mode='key', key=(170, 40, 40), t=(70, 150))],
    photo=ph(0.5, 0.82, 0.9, 1.1), pb=(182, 32, 32), studio=['INTERLOPER FILMS'], scol=(30, 40, 50), order='lPTCSF',
    credit=['A DOCUMENTARY'], ccol=(30, 40, 50), ft='d', vbox=(182, 32, 32), fcol=(230, 236, 236), fin=SLIP, seed=2004,
    stick=BAR('32 88614', top='DOCUMENTARY', fill=(220, 236, 250), ink=(20, 40, 80)))

# Parasite: the lawn's green, the white serif PARASITE lifted off the poster, the family in the garden
std('parasite-2019', ('grad', [(0, (60, 80, 70)), (.5, (70, 120, 50)), (1, (20, 40, 14))]), WHT,
    L((0.025, 0.65, 0.972, 0.745), 84, WHT, mode='key', key=(250, 250, 250), t=(30, 70)),
    photo=ph(0.5, 0.3, 1.0, 0.9), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['A BONG JOON HO', 'FILM'], ccol=WHT, ft='a',
    vbox=WHT, vink=(70, 120, 50), fcol=(220, 230, 214), fin=MINT)

# Once Upon a Time in America (1984): an old tape, the Manhattan Bridge haze, the poster's black art-deco ONCE UPON A TIME IN AMERICA block lifted, the boys under the bridge
std('once-upon-a-time-in-america-1984', ('grad', [(0, (240, 220, 180)), (.5, (180, 130, 70)), (1, (50, 30, 14))]), (20, 16, 12),
    [L((0.287, 0.168, 0.71, 0.259), 50, (20, 16, 12), mode='dark'), L((0.25, 0.259, 0.8, 0.405), 90, (20, 16, 12), mode='dark')],
    tgap=8, photo=ph(0.5, 0.75, 0.9, 0.8), pb=(20, 16, 12), lg=(20, 16, 12), lw=.6, order='LPTCF',
    credit=['ROBERT DE NIRO', 'JAMES WOODS'], ccol=(240, 220, 190), ft='b', vbox=(240, 220, 190), vink=(50, 30, 14),
    fcol=(240, 220, 190), fin=OLD, seed=1984)

# Under the Skin: starfield black, teal spaced capitals, her face in the dark
std('under-the-skin-2014', ('grad', [(0, (20, 30, 50)), (.6, (6, 10, 18)), (1, (2, 2, 4))]), (90, 170, 190),
    L((0.05, 0.89, 0.945, 0.949), 56, (96, 176, 196), mode='light'),
    photo=ph(0.5, 0.25, 0.675, 0.5), pb=(96, 176, 196), lg=WHT, lw=.6, order='LPTF', ft='e', vbox=(96, 176, 196),
    vink=(6, 10, 18), fcol=(160, 180, 196), fin=SLIP)

# A Separation (2011): Tehran dust brown, white heavy capitals, Simin
std('a-separation-2011', ('grad', [(0, (150, 120, 90)), (.6, (80, 60, 44)), (1, (26, 20, 14))]), WHT,
    L((0.035, 0.054, 0.942, 0.125), 70, WHT, mode='key', key=(250, 250, 250), t=(30, 70)),
    photo=ph(0.4, 0.5, 0.675, 1.15), pb=WHT, lg=WHT, lw=.6, order='LPTCSF', credit=['AN ASGHAR FARHADI', 'FILM'], ccol=WHT,
    ft='a', vbox=WHT, vink=(80, 60, 44), fcol=(226, 216, 204), fin=SLIP,
    stick=BAR('40 80515', top='DRAMA', fill=(214, 200, 168), ink=(52, 46, 40)))

# Marriage Story: the poster's cream, the black serif lower case, Charlie and Nicole
std('marriage-story-2019', ('solid', (240, 232, 216)), (20, 18, 16),
    L((0.03, 0.81, 0.97, 0.945), 80, (20, 18, 16), mode='dark', speck=.01),
    photo=ph(0.5, 0.35, 0.9, 0.6), pb=(20, 18, 16), lg=(20, 18, 16), lw=.6, order='L-PTF', ft='b', vbox=(20, 18, 16),
    fcol=(20, 18, 16), fin=MINT)

# Dheepan: the estate's brick red, white heavy capitals, Dheepan on the roof's edge
std('dheepan-2015', ('grad', [(0, (210, 90, 80)), (.6, (150, 50, 44)), (1, (50, 16, 14))]), WHT,
    L((0.158, 0.04, 0.84, 0.138), 100, WHT, mode='key', key=(250, 250, 250), t=(25, 60)),
    photo=ph(0.55, 0.65, 0.75, 0.75), pb=WHT, lg=WHT, lw=.6, order='LTPCF', credit=['A JACQUES AUDIARD', 'FILM'], ccol=WHT,
    ft='c', vbox=WHT, vink=(150, 50, 44), fcol=(240, 220, 214), fin=SLIP)

# Apollo 11: launch-pad dusk, thin white capitals, the Saturn V on the pad
std('apollo-11-2019', ('grad', [(0, (60, 40, 60)), (.5, (130, 90, 110)), (1, (30, 20, 26))]), WHT,
    L((0.087, 0.849, 0.869, 0.94), 90, WHT, mode='light'),
    photo=ph(0.45, 0.5, 0.75, 1.25), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['A DOCUMENTARY'], ccol=WHT, ft='b', vbox=WHT,
    vink=(60, 40, 60), fcol=(220, 210, 220), fin=MINT)

# Eyes Wide Shut (1999): a real rental, the poster's deep violet, the mint slab capitals, the kiss in the mirror
std('eyes-wide-shut-1999', ('grad', [(0, (80, 40, 90)), (.6, (44, 20, 50)), (1, (14, 6, 16))]), (160, 220, 190),
    L((0.03, 0.835, 0.97, 0.925), 84, (164, 222, 194), mode='key', key=(150, 210, 180), t=(70, 150), speck=.01),
    photo=ph(0.5, 0.4, 0.75, 1.6), pb=(164, 222, 194), lg=WHT, lw=.6, order='LPTSF', ft='a', vbox=(164, 222, 194),
    vink=(44, 20, 50), fcol=(210, 200, 214), fin=RENTAL, seed=1999, stick=PRC(['$3.99', 'DRAMA']))

# Love Actually (2003): the poster's white and red ribbon, its red love and black actually cut off it, the cast in their boxes
std('love-actually-2003', ('grad', [(0, (250, 248, 246)), (.6, (236, 232, 228)), (1, (190, 180, 176))]), (210, 30, 30),
    LC([(0.025, 0.815, 0.972, 0.949)], 92, cuts=[key_cut(lambda a: (_lum(a) < .3) | ((a[..., 0] > .55) & (a[..., 1] < .3)))]),
    photo=ph(0.3, 0.12, 0.75, 0.45), pb=(214, 30, 30), lg=(30, 28, 28), lw=.6, order='LPTF', ft='d', vbox=(214, 30, 30),
    fcol=(30, 28, 28), fin=WORN, seed=2003, over=[dot(262, ['HOLIDAY'], (40, 120, 60), x=.72, d=62)])

# The Celebration (1998): a Dogme tape, white, the black spaced serif capitals, the family at the party
std('the-celebration-1998', ('solid', (244, 242, 238)), (20, 18, 16),
    [T('THE', 'ter', 26, (20, 18, 16), track=.3), L((0.07, 0.12, 0.93, 0.195), 70, (20, 18, 16), mode='dark', speck=.01)],
    tgap=8, photo=ph(0.5, 0.6, 0.8, 1.4), pb=(20, 18, 16), lg=(20, 18, 16), lw=.6, order='LPTF', ft='a', vbox=(20, 18, 16),
    fcol=(20, 18, 16), fin=WORN, seed=1998)

# Klaus: Smeerensburg's snowy night blue, the poster's orange script Klaus cut off it, Klaus himself
std('klaus-2019', ('grad', [(0, (40, 60, 90)), (.6, (20, 30, 50)), (1, (8, 12, 20))]), (240, 140, 50),
    LC([(0.285, 0.37, 0.735, 0.497)], 150, outline=((244, 230, 200), 1.6), cuts=[key_cut(lambda a: (a[..., 0] > .55) & (a[..., 1] < .55) & (a[..., 2] < .45))]),
    photo=ph(0.4, 0.78, 0.6, 1.0), pb=(244, 146, 56), lg=WHT, lw=.6, order='LgPTF', ft='b', vbox=(244, 146, 56),
    vink=(20, 30, 50), fcol=(200, 210, 224), fin=MINT)

# 48 Hrs. (1982): a real rental, San Francisco night, the poster's white digital-clock 48 HRS. cut off it with its red edge, Reggie and Jack
std('48-hrs-1982', ('grad', [(0, (30, 30, 60)), (.6, (12, 12, 26)), (1, (4, 4, 8))]), (240, 40, 50),
    LC([(0.19, 0.048, 0.825, 0.155)], 110, cuts=[key_cut(lambda a: _lum(a) > .75)], outline=((240, 40, 60), 1.4)),
    photo=ph(0.5, 0.45, 1.0, 0.65), pb=(244, 44, 54), lg=WHT, lw=.6, order='LPTCF', credit=['NICK NOLTE', 'EDDIE MURPHY'],
    ccol=WHT, ft='e', vbox=(244, 44, 54), vink=(12, 12, 26), fcol=(190, 196, 220), fin=RENTAL, seed=1982)

# Hustlers: club-light violet, the pink neon capitals (typeset: on the poster the letters are stacked one above another as a sign, a glowing tube each, and over the photos), Destiny at the head
std('hustlers-2019', ('grad', [(0, (60, 30, 110)), (.6, (26, 12, 50)), (1, (8, 4, 16))]), (250, 120, 220),
    T('HUSTLERS', 'adv', 96, (252, 160, 236), track=.1, soft=((240, 60, 200), 8, .8)),
    photo=ph(0.17, 0.09, 0.5, 0.85), pb=(252, 160, 236), lg=WHT, lw=.6, order='LPTSF', ft='a', vbox=(252, 160, 236),
    vink=(26, 12, 50), fcol=(210, 196, 230), fin=MINT, stick=RWD())

# Joker: the Bronx stairs' dun and shadow, the white distressed capitals, Arthur dancing
std('joker-2019', ('grad', [(0, (150, 140, 110)), (.5, (70, 60, 44)), (1, (20, 16, 12))]), WHT,
    L((0.31, 0.79, 0.69, 0.93), 110, WHT, mode='light', speck=.01),
    photo=ph(0.45, 0.5, 0.75, 0.9), pb=(210, 40, 30), lg=WHT, lw=.6, order='LTPF', ft='b', vbox=(210, 40, 30),
    fcol=(220, 210, 196), fin=SLIP)

# Shirkers: the poster's pink-to-violet sky, its white stencil SHIRKERS lifted, Sandi on the scooter
std('shirkers-2018', ('grad', [(0, (240, 110, 210)), (.5, (150, 100, 230)), (1, (40, 50, 160))]), WHT,
    L((0.077, 0.03, 0.929, 0.254), 92, WHT, mode='key', key=(252, 252, 252), t=(25, 60), outline=((60, 30, 90), 1.6)),
    photo=ph(0.5, 0.62, 0.9, 1.05), pb=WHT, lg=WHT, lw=.6, order='LPTF', ft='c', vbox=WHT, vink=(40, 50, 160), fcol=WHT,
    fin=MINT)

# True Grit (2010): weathered barn-board brown, the poster's white outlined slab TRUE GRIT cut off it, Rooster with his eye patch
std('true-grit-2010', ('grad', [(0, (110, 90, 70)), (.6, (50, 40, 30)), (1, (14, 10, 8))]), WHT,
    LC([(0.133, 0.447, 0.903, 0.668)], 150, cuts=[key_cut(lambda a: _lum(a) > .78)], outline=((30, 24, 18), 2.2)),
    photo=ph(0.3, 0.17, 0.48, 1.2), pb=WHT, lg=WHT, lw=.6, order='LPTF', ft='b', vbox=WHT, vink=(50, 40, 30),
    fcol=(220, 210, 196), fin=SLIP, seed=2010)

# Inside Llewyn Davis: Greenwich Village winter grey, the teal condensed capitals, Llewyn with the cat
std('inside-llewyn-davis-2013', ('grad', [(0, (220, 220, 214)), (.6, (180, 180, 174)), (1, (110, 110, 104))]), (40, 100, 110),
    [L((0.326, 0.095, 0.672, 0.19), 44, (40, 102, 112), mode='dark'), L((0.107, 0.192, 0.891, 0.277), 80, (40, 102, 112), mode='dark')],
    tgap=8, photo=ph(0.5, 0.65, 0.6, 1.7), pb=(40, 102, 112), lg=(30, 30, 30), lw=.6, order='LPTSF', ft='a', vbox=(40, 102, 112),
    fcol=(30, 30, 30), fin=SLIP, stick=PRC(['$1.99', 'DRAMA']))

# Toy Story 4: a Pixar clamshell.  Carnival-night blue; the poster's logo taken apart and laid along the spine (TOY, the red STORY plate, the 4) like Toy Story 5's; Woody in the diamond
disney('toy-story-4-2019', ('strip', dict(x0=.0, blur=14, wash=((36, 90, 200), .6))), fin=dict(CLAM, vivid=.3),
       title=LC([(0.3, 0.11, 0.68, 0.225), (0.32, 0.21, 0.66, 0.29), (0.37, 0.28, 0.58, 0.39)], 170, gapf=.05,
          cuts=[ts_letters, ts_plate(.30, .68), ts_letters]),
       face=ph(.5, .47, .19, 1.4))

# Cinemania (2003): black, the poster's red neon cine and yellow MANIA cut off it, Jack outside Film Forum
std('cinemania-2003', ('grad', [(0, (40, 36, 34)), (.6, (14, 12, 12)), (1, (4, 4, 4))]), (230, 60, 40),
    LC([(0.054, 0.616, 0.945, 0.784)], 120, cuts=[key_cut(lambda a: (_sat(a) > .4) & (a[..., 0] > .55))]),
    photo=ph(0.5, 0.3, 0.72, 1.1), pb=(246, 230, 60), lg=WHT, lw=.6, order='LPTCF', credit=['A DOCUMENTARY'], ccol=WHT, ft='d',
    vbox=(232, 64, 44), fcol=(200, 196, 190), fin=WORN, seed=2003)


# =====================================================================================
# the 2020 shelf (films-2020.json).  Same approach as 2019 and 2021; most titles typeset this time
# (each comment says where a title was lifted off the poster instead).  Credits and typed labels
# checked on IMDb (17 Nov 2026).  Six long films are 2-tape boxes (185 minutes and over).
# =====================================================================================
TWO = dict(W=2 * w_for(115), notch_w=1.5 * w_for(115))
TWOST = lambda fill, ink: flow(dot, 112, ['2-TAPE', 'SET'], fill, ink, d=104)

# Last Year at Marienbad (1961): an old art-house tape, the hotel's silvered greys, the poster's black engraved capitals lifted off their white panel and set back on one, the garden
std('last-year-at-marienbad-1961', ('grad', [(0, (160, 160, 158)), (.6, (80, 80, 78)), (1, (20, 20, 20))]), (20, 20, 20),
    L((0.29, 0.28, 0.715, 0.375), 120, (20, 20, 20), mode='dark', plate=((244, 242, 236), 10, 6)),
    photo=ph(0.5, 0.7, 0.5, 1.6), pb=(244, 242, 236), lg=WHT, lw=.6, order='LPTCF', credit=['AN ALAIN RESNAIS', 'FILM'],
    ccol=WHT, ft='b', fcol=(230, 230, 226), fin=OLD, seed=1961)

# Pain and Glory: Almodóvar's red, the white condensed Pain & Glory lifted off the poster, Salvador in profile
std('pain-and-glory-2019', ('grad', [(0, (214, 30, 30)), (.6, (150, 16, 18)), (1, (50, 6, 6))]), WHT,
    L([(0.571, 0.527, 0.879, 0.648), (0.572, 0.644, 0.897, 0.786)], 92, WHT, mode='key', key=(250, 250, 250), t=(30, 70), gapf=.3),
    photo=ph(0.3, 0.4, 0.6, 0.45), pb=WHT, lg=WHT, lw=.6, order='LPTF', ft='c', vbox=WHT, vink=(150, 16, 18),
    fcol=(250, 220, 220), fin=MINT)

# Blue Collar (1978): an old tape, factory white, the poster's navy heavy BLUE COLLAR lifted, the three of them in the car-press
std('blue-collar-1978', ('grad', [(0, (244, 242, 238)), (.6, (222, 220, 214)), (1, (160, 156, 150))]), (30, 40, 140),
    L([(0.068, 0.516, 0.414, 0.592), (0.067, 0.595, 0.62, 0.673)], 80, (30, 40, 140), mode='key', key=(30, 50, 160), t=(70, 150), gapf=.3),
    photo=ph(0.5, 0.25, 0.54, 1.4), pb=(30, 40, 140), lg=(30, 40, 140), lw=.6, order='LPTSF', ft='b', fcol=(30, 40, 140),
    fin=OLD, seed=1978, stick=BAR('12 0200', top='DRAMA', fill=(250, 214, 220), ink=(120, 20, 50)))

# The Bridge on the River Kwai (1957): an old tape, jungle green, the poster's khaki heavy capitals lifted, Nicholson and Shears (no logo file: the studio in type)
std('the-bridge-on-the-river-kwai-1957', ('grad', [(0, (60, 70, 50)), (.6, (26, 30, 20)), (1, (8, 10, 6))]), (200, 180, 110),
    [L((0.055, 0.092, 0.938, 0.166), 36, (214, 194, 124), mode='key', key=(200, 170, 100), t=(60, 130)), L([(0.062, 0.165, 0.94, 0.319), (0.064, 0.321, 0.937, 0.496)], 84, (214, 194, 124), mode='key', key=(200, 170, 100), t=(90, 170), close=2, gapf=.25)],
    tgap=8, photo=ph(0.5, 0.75, 0.675, 1.0), pb=(214, 194, 124), studio=['COLUMBIA PICTURES'], scol=(220, 210, 180),
    order='lTPCF', credit=['WILLIAM HOLDEN', 'ALEC GUINNESS'], ccol=(220, 210, 180), ft='a', fcol=(220, 210, 180), fin=OLD,
    seed=1957)

# Bad Lieutenant (1992): a real rental, the poster's mustard yellow, its red heavy BAD and small LIEUTENANT cut off it, the gun at you
std('bad-lieutenant-1992', ('grad', [(0, (230, 190, 60)), (.6, (190, 140, 30)), (1, (80, 50, 10))]), (180, 30, 30),
    [LC([(0.062, 0.061, 0.952, 0.3)], 120, cuts=[key_cut(lambda a: (a[..., 0] > .45) & (a[..., 1] < .3))]), LC([(0.06, 0.3, 0.53, 0.365)], 40, cuts=[key_cut(lambda a: (a[..., 0] > .45) & (a[..., 1] < .3))])],
    photo=ph(0.6, 0.55, 0.675, 0.65), pb=(182, 30, 30), lg=(30, 20, 10), lw=.6, order='LPTF', ft='d', vbox=(182, 30, 30),
    fcol=(30, 20, 10), fin=RENTAL, seed=1992)

# Once Upon a Time in Hollywood: the painted poster's orange sunset, its yellow ONCE UPON A TIME IN... and white HOLLYWOOD cut off it, Cliff, Rick and Sharon
std('once-upon-a-time-in-hollywood-2019', ('grad', [(0, (240, 140, 50)), (.5, (200, 70, 30)), (1, (60, 20, 10))]), (250, 220, 60),
    LC([(0.198, 0.597, 0.79, 0.726)], 150, cuts=[key_cut(lambda a: (_lum(a) > .82) | ((a[..., 0] > .8) & (a[..., 1] > .7) & (a[..., 2] < .4)))], outline=((60, 20, 10), 1.6)),
    photo=ph(0.5, 0.15, 1.0, 0.85), pb=(250, 222, 64), lg=WHT, lw=.6, order='LPgTF', ft='a', vbox=(250, 222, 64),
    vink=(60, 20, 10), fcol=(250, 220, 200), fin=SLIP)

# Harlem Nights (1989): a real rental, the club's red, red and white art-deco capitals (typeset: on the poster HARLEM runs across and NIGHTS runs down the side, at right angles), Quick in his hat
std('harlem-nights-1989', ('grad', [(0, (120, 20, 26)), (.6, (50, 8, 10)), (1, (10, 4, 4))]), WHT,
    TT([('HARLEM', (230, 60, 60)), ('NIGHTS', WHT)], 'adv', 84, sp=.25, track=.04, bold=.5),
    photo=ph(0.6, 0.55, 0.6, 0.9), pb=WHT, lg=WHT, lw=.6, order='LPTSF', ft='b', vbox=WHT, vink=(50, 8, 10),
    fcol=(230, 200, 200), fin=RENTAL, seed=1989, stick=PRC(['$1.99', 'COMEDY']))

# The Two Popes: the Vatican garden's green, the white condensed capitals, the two at their table
std('the-two-popes-2019', ('grad', [(0, (120, 130, 90)), (.6, (60, 70, 40)), (1, (20, 24, 12))]), WHT,
    L((0.1, 0.42, 0.9, 0.5), 90, WHT, mode='light', speck=.01),
    photo=ph(0.5, 0.8, 0.6, 1.05), pb=WHT, lg=WHT, lw=.6, order='LPTF', ft='e', vbox=WHT, vink=(60, 70, 40),
    fcol=(220, 226, 210), fin=MINT)

# The Asphalt Jungle (1950): an old tape, black, yellow brush capitals (typeset: the poster's are painted on a steep slant over the city), Angela on the sofa
std('the-asphalt-jungle-1950', ('grad', [(0, (40, 36, 30)), (.6, (14, 12, 10)), (1, (4, 4, 4))]), (246, 220, 40),
    T('THE ASPHALT JUNGLE', 'bonb', 70, (248, 222, 44), rough=.6),
    photo=ph(0.3, 0.7, 0.6, 1.2), pb=(220, 40, 120), lg=WHT, lw=.6, order='LPTCF', credit=['A JOHN HUSTON', 'PICTURE'],
    ccol=(248, 222, 44), ft='a', fcol=(220, 214, 200), fin=OLD, seed=1950)

# To Catch a Thief (1955): an old tape, the Riviera teal, the poster's ALFRED HITCHCOCK'S and white TO CATCH A THIEF lifted, John and Frances
std('to-catch-a-thief-1955', ('grad', [(0, (40, 120, 130)), (.6, (16, 60, 66)), (1, (4, 20, 22))]), WHT,
    [L((0.255, 0.446, 0.787, 0.472), 22, (250, 220, 60), mode='light', speck=0), L((0.04, 0.474, 0.97, 0.518), 64, WHT, mode='key', key=(240, 232, 205), t=(40, 90))],
    tgap=8, photo=ph(0.25, 0.25, 0.675, 0.65), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['CARY GRANT', 'GRACE KELLY'],
    ccol=WHT, ft='b', fcol=(220, 230, 230), fin=OLD, seed=1955)

# The Bank Job (2008): London-vault blue, the poster's chrome THE BANK JOB lifted, the streak of light through it included, Terry at the head
std('the-bank-job-2008', ('grad', [(0, (80, 110, 140)), (.6, (30, 40, 56)), (1, (8, 12, 16))]), WHT,
    L((0.085, 0.685, 0.87, 0.88), 170, WHT, mode='light', cut=(.2, .5)),
    photo=ph(0.25, 0.15, 0.525, 1.1), pb=WHT, lg=WHT, lw=.6, order='LPTSF', ft='c', vbox=WHT, vink=(30, 40, 56),
    fcol=(200, 210, 220), fin=SLIP, seed=2008, stick=BAR('27 8582', top='THRILLER', fill=(214, 200, 168), ink=(52, 46, 40)))

# Dunkirk: the beach's steel grey and smoke, the white spaced DUNKIRK lifted, the soldier on the mole
std('dunkirk-2017', ('grad', [(0, (140, 150, 156)), (.6, (60, 66, 72)), (1, (16, 18, 20))]), WHT,
    L((0.205, 0.84, 0.785, 0.88), 80, WHT, mode='light', cut=(.2, .5)),
    photo=ph(0.6, 0.45, 0.75, 1.3), pb=WHT, lg=WHT, lw=.6, order='LTPCF', credit=['A CHRISTOPHER NOLAN', 'FILM'], ccol=WHT,
    ft='b', vbox=WHT, vink=(60, 66, 72), fcol=(210, 214, 218), fin=SLIP)

# Alanis: the room's red light, the white condensed ALANIS lifted off the poster, Alanis on the bed
std('alanis-2017', ('grad', [(0, (200, 70, 80)), (.6, (120, 30, 40)), (1, (30, 8, 10))]), WHT,
    L((0.216, 0.745, 0.778, 0.952), 110, WHT, mode='key', key=(252, 252, 252), t=(30, 70)),
    photo=ph(0.45, 0.15, 0.525, 0.8), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['AN ANAHÍ BERNERI', 'FILM'], ccol=WHT,
    ft='a', vbox=WHT, vink=(120, 30, 40), fcol=(240, 210, 214), fin=MINT)

# Notting Hill (1999): a real rental, the poster's white, its navy and blue serif Notting Hill cut off it, Anna's face
std('notting-hill-1999', ('grad', [(0, (246, 246, 248)), (.6, (226, 228, 234)), (1, (170, 174, 186))]), (30, 40, 110),
    LC([(0.132, 0.105, 0.826, 0.199)], 84, cuts=[key_cut(lambda a: (a[..., 2] > a[..., 0] + .2) & (_lum(a) < .65))]),
    photo=ph(0.45, 0.4, 0.75, 0.5), pb=(30, 40, 110), lg=(30, 40, 110), lw=.6, order='LPTF', ft='d', vbox=(30, 40, 110),
    fcol=(30, 40, 110), fin=RENTAL, seed=1999, over=[dot(262, ['ROM', 'COM'], (220, 60, 90), x=.72, d=62)])

# Hearts and Minds (1974): an old tape, the poster's paper white, its red HEARTS and black & MINDS cut off it, the woodcut (no logo file: its company in type)
std('hearts-and-minds-1974', ('grad', [(0, (238, 232, 222)), (.6, (220, 212, 198)), (1, (150, 140, 124))]), (20, 18, 16),
    LC([(0.214, 0.074, 0.783, 0.158), (0.221, 0.167, 0.774, 0.252)], 80, gapf=.25, valign='base', margin=0, cuts=[key_cut(lambda a: (a[..., 0] > .55) & (a[..., 1] < .35))] + [key_cut(lambda a: _lum(a) < .3)]),
    photo=ph(0.5, 0.65, 0.9, 1.15), pb=(20, 18, 16), studio=['BBS PRODUCTIONS'], scol=(20, 18, 16), order='lPTCF',
    credit=['A DOCUMENTARY'], ccol=(20, 18, 16), ft='a', fcol=(20, 18, 16), fin=OLD, seed=1974)

# The Barkley Marathons: forest dark with the poster's yellow border, its yellow THE BARKLEY MARATHONS block cut off it, Laz at the gate (no company to name: left off)
std('the-barkley-marathons-the-race-that-eats-its-young-2014', ('grad', [(0, (60, 70, 40)), (.6, (24, 28, 16)), (1, (8, 10, 6))]), (240, 220, 40),
    LC([(0.049, 0.028, 0.949, 0.337)], 200, cuts=[key_cut(lambda a: (a[..., 0] > .7) & (a[..., 1] > .6) & (a[..., 2] < .35))]),
    tgap=8, photo=ph(0.8, 0.5, 0.5, 0.6), pb=(242, 222, 44), order='PTCSF', credit=['A DOCUMENTARY'], ccol=(242, 222, 44),
    ft='b', vbox=(242, 222, 44), vink=(24, 28, 16), fcol=(200, 206, 190), fin=SLIP, under=[frame((242, 222, 44), 8, 1.6)],
    stick=BAR('35 7773', top='DOCUMENTARY', fill=(232, 228, 214), ink=(40, 40, 44)))

# The Lighthouse: storm grey, the white serif THE LIGHTHOUSE lifted off the poster, Ephraim at the head
std('the-lighthouse-2019', ('grad', [(0, (120, 120, 120)), (.6, (50, 50, 50)), (1, (10, 10, 10))]), WHT,
    [L((0.405, 0.823, 0.597, 0.873), 30, WHT, mode='light'), L((0.045, 0.88, 0.956, 0.951), 80, WHT, mode='light')],
    tgap=8, photo=ph(0.84, 0.45, 0.5, 0.75), pb=WHT, lg=WHT, lw=.6, order='L-PTF', ft='e', vbox=WHT, vink=(50, 50, 50),
    fcol=(200, 200, 200), fin=MINT)

# Abducted in Plain Sight: the poster's red halftone, its black slab capitals lifted, Jan as a girl (no logo file: the label in type)
std('abducted-in-plain-sight-2017', ('grad', [(0, (230, 60, 50)), (.6, (190, 30, 30)), (1, (80, 10, 10))]), (20, 16, 16),
    [L((0.037, 0.036, 0.972, 0.148), 90, (20, 16, 16), mode='key', key=(20, 16, 16), t=(60, 130)), L((0.118, 0.144, 0.942, 0.212), 40, (20, 16, 16), mode='key', key=(20, 16, 16), t=(60, 130))],
    tgap=8, photo=ph(0.5, 0.6, 0.9, 1.25), pb=WHT, studio=['NETFLIX'], scol=WHT, order='lPTCF', credit=['A DOCUMENTARY'],
    ccol=WHT, ft='a', vbox=WHT, vink=(190, 30, 30), fcol=WHT, fin=MINT)

# The Good Liar: the poster's black and white, its red condensed THE GOOD LIAR lifted (stacked there, one line here), Betty and Roy
std('the-good-liar-2019', ('grad', [(0, (60, 60, 60)), (.6, (22, 22, 22)), (1, (6, 6, 6))]), (180, 30, 34),
    L([(0.05, 0.311, 0.333, 0.453), (0.055, 0.457, 0.441, 0.602), (0.058, 0.607, 0.381, 0.749)], 94, (190, 34, 38), mode='key', key=(160, 30, 36), t=(70, 150), gapf=.3),
    photo=ph(0.62, 0.17, 0.675, 0.5), pb=(190, 34, 38), lg=WHT, lw=.6, order='LTPF', ft='b', vbox=(190, 34, 38),
    fcol=(200, 200, 200), fin=MINT)

# Uncut Gems: black, the white condensed Uncut Gems lifted off the poster, Howard with his rings
std('uncut-gems-2019', ('grad', [(0, (40, 40, 44)), (.6, (14, 14, 16)), (1, (4, 4, 4))]), WHT,
    L((0.045, 0.124, 0.513, 0.194), 100, WHT, mode='light'),
    photo=ph(0.5, 0.66, 0.525, 0.45), pb=(90, 200, 170), lg=WHT, lw=.6, order='LPTF', ft='c', vbox=(90, 200, 170),
    vink=(14, 14, 16), fcol=(190, 190, 196), fin=MINT)

# Ford v Ferrari: Le Mans morning grey, the poster's blue FORD and red FERRARI cut off it, the GT40
std('ford-v-ferrari-2019', ('grad', [(0, (226, 228, 230)), (.6, (190, 194, 200)), (1, (90, 96, 106))]), (30, 30, 34),
    LC([(0.41, 0.588, 0.935, 0.657)], 92, cuts=[key_cut(lambda a: ((a[..., 2] > a[..., 0] + .1) & (_lum(a) < .8)) | ((a[..., 0] > .5) & (a[..., 1] < .35)) | (_lum(a) < .3))]),
    photo=ph(0.5, 0.85, 0.8, 0.6), pb=(30, 30, 34), lg=(30, 30, 34), lw=.6, order='LPTF', ft='b', vbox=(210, 40, 40),
    fcol=(30, 30, 34), fin=MINT, dotst=(['NEW', 'RELEASE'], (40, 110, 150), (246, 243, 234)))

# Jojo Rabbit: the poster's red, white condensed capitals on a black band (typeset: on the poster the band is torn and tilted, and the cast stand over its ends), Jojo in his cap
std('jojo-rabbit-2019', ('grad', [(0, (220, 40, 40)), (.6, (160, 20, 24)), (1, (50, 8, 8))]), WHT,
    T('JOJO RABBIT', 'hcnb', 90, WHT, squeeze=.74, bold=.6, box=((20, 18, 18), 10, 6)),
    photo=ph(0.51, 0.26, 0.5, 1.0), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['A TAIKA WAITITI', 'FILM'], ccol=WHT, ft='a',
    vbox=WHT, vink=(160, 20, 24), fcol=(250, 220, 220), fin=MINT)

# Won't You Be My Neighbor?: the poster's sky blue, its white rounded lettering lifted, Fred in his red cardigan
std('won-t-you-be-my-neighbor-2018', ('grad', [(0, (40, 110, 210)), (.6, (20, 60, 150)), (1, (8, 20, 60))]), WHT,
    [L((0.062, 0.057, 0.836, 0.142), 40, WHT, mode='light'), L((0.239, 0.14, 0.937, 0.226), 80, WHT, mode='light')],
    tgap=8, photo=ph(0.72, 0.38, 0.525, 0.65), pb=(220, 40, 40), lg=WHT, lw=.6, order='LPTCF', credit=['A DOCUMENTARY'],
    ccol=WHT, ft='d', vbox=(220, 40, 40), fcol=(210, 220, 240), fin=MINT)

# A Rainy Day in New York: the umbrella's red on grey, the white serif title lifted off the umbrella, the kiss under it (no logo file: its company in type)
std('a-rainy-day-in-new-york-2019', ('grad', [(0, (210, 50, 50)), (.6, (150, 30, 30)), (1, (60, 60, 64))]), WHT,
    L((0.2, 0.43, 0.75, 0.68), 160, WHT, mode='light'),
    photo=ph(0.65, 0.2, 0.6, 0.85), pb=WHT, studio=['GRAVIER', 'PRODUCTIONS'], scol=WHT, order='lPTF', ft='a', vbox=WHT,
    vink=(150, 30, 30), fcol=(230, 220, 220), fin=MINT)

# Little Women: Concord's dusk green, the white hand-drawn LITTLE WOMEN lifted off the poster, the March sisters at the window
std('little-women-2019', ('grad', [(0, (60, 90, 80)), (.6, (24, 36, 32)), (1, (8, 12, 10))]), WHT,
    L((0.294, 0.717, 0.705, 0.881), 120, WHT, mode='light'),
    photo=ph(0.5, 0.15, 0.75, 0.9), pb=WHT, lg=WHT, lw=.6, order='LPTSF', ft='b', vbox=WHT, vink=(24, 36, 32),
    fcol=(210, 220, 214), fin=MINT, stick=RWD(fill=(250, 226, 60)))

# Richard Jewell: the press scrum's grey, the black serif capitals lifted off the poster's white sky, Richard in the crowd
std('richard-jewell-2019', ('grad', [(0, (226, 226, 224)), (.6, (170, 170, 168)), (1, (60, 60, 58))]), (20, 20, 20),
    [L((0.104, 0.107, 0.89, 0.2), 76, (20, 20, 20), mode='dark', speck=0), L((0.2, 0.206, 0.81, 0.304), 76, (20, 20, 20), mode='dark', speck=0)],
    photo=ph(0.35, 0.6, 0.675, 1.05), pb=(20, 20, 20), lg=(20, 20, 20), lw=.6, order='LPTCF',
    credit=['A CLINT EASTWOOD', 'FILM'], ccol=WHT, ft='e', vbox=WHT, vink=(20, 20, 20), fcol=WHT, fin=MINT)

# Sincerely Louis C.K.: the club's black, the white chalk handwriting lifted off the poster, Louis on the stage (a stand-up special, said in type)
std('sincerely-louis-c-k-2020', ('grad', [(0, (40, 40, 40)), (.6, (14, 14, 14)), (1, (4, 4, 4))]), WHT,
    L((0.05, 0.05, 0.95, 0.39), 170, (236, 236, 232), mode='light', speck=0),
    photo=ph(0.5, 0.7, 0.75, 1.2), pb=WHT, studio=['STAND-UP SPECIAL'], scol=WHT, order='lPTF', ft='a', vbox=WHT,
    vink=(14, 14, 14), fcol=(190, 190, 190), fin=MINT)

# Murmur of the Heart (1971): an old art-house tape, aubergine black, the cream serif MURMUR OF THE HEART lifted off the poster, Laurent with the cigar (no logo file: its company in type)
std('murmur-of-the-heart-1971', ('grad', [(0, (60, 30, 40)), (.6, (30, 14, 20)), (1, (10, 4, 6))]), (232, 214, 160),
    L([(0.409, 0.611, 0.923, 0.697), (0.409, 0.701, 0.923, 0.796)], 62, (234, 216, 164), mode='key', key=(220, 190, 120), t=(60, 130), gapf=.3, speck=0),
    photo=ph(0.5, 0.18, 0.45, 1.7), pb=(234, 216, 164), studio=['NOUVELLES ÉDITIONS', 'DE FILMS'], scol=(234, 216, 164),
    order='lTPF', ft='b', fcol=(220, 206, 170), fin=OLD, seed=1971)

# Knives Out: Harlan's library brown, the poster's yellow serif Knives cut off it (Out typeset in a like face: on the poster the cast stand over its foot), the family round the chair
std('knives-out-2019', ('grad', [(0, (90, 60, 40)), (.6, (40, 24, 16)), (1, (12, 6, 4))]), (246, 210, 30),
    [LC([(0.116, 0.103, 0.941, 0.3)], 120, cuts=[key_cut(lambda a: (a[..., 0] > .75) & (a[..., 1] > .6) & (a[..., 2] < .3))]), T('Out', 'pagb', 120, (248, 212, 34))],
    photo=ph(0.5, 0.67, 0.9, 1.1), pb=(248, 212, 34), lg=WHT, lw=.6, order='LPTCSF', credit=['A RIAN JOHNSON', 'FILM'],
    ccol=(248, 212, 34), ft='c', vbox=(248, 212, 34), vink=(40, 24, 16), fcol=(220, 200, 180), fin=MINT,
    stick=flow(dot, 70, ['STAFF', 'PICK'], (30, 30, 34), (246, 243, 234), d=62))

# Bad Boys for Life: Miami sunset and the Porsche, the poster's chrome-white BAD BOYS FOR LIFE lifted, Mike and Marcus
std('bad-boys-for-life-2020', ('grad', [(0, (240, 150, 60)), (.5, (130, 60, 70)), (1, (30, 20, 40))]), WHT,
    [L((0.22, 0.44, 0.78, 0.53), 86, WHT, mode='key', key=(240, 240, 240), t=(30, 80), outline=((20, 20, 30), 1.8)), L((0.35, 0.53, 0.66, 0.6), 40, WHT, mode='key', key=(240, 240, 240), t=(30, 80))],
    tgap=8, photo=ph(0.5, 0.1, 1.0, 0.45), pb=WHT, lg=WHT, lw=.6, order='LgPTF', ft='b', vbox=WHT, vink=(130, 60, 70), fcol=WHT,
    fin=MINT)

# Waking Ned (1998): a real rental, the poster's sunny cream and green, its green serif waking neD Devine lifted, the old men on the hill
std('waking-ned-1998', ('grad', [(0, (240, 226, 180)), (.6, (210, 200, 150)), (1, (90, 110, 50))]), (60, 110, 40),
    L([(0.099, 0.065, 0.818, 0.342), (0.016, 0.336, 0.933, 0.49)], 110, (60, 110, 40), mode='key', key=(70, 120, 50), t=(60, 130), gapf=.3),
    photo=ph(0.5, 0.8, 0.8, 0.8), pb=(60, 110, 40), lg=(40, 50, 30), lw=.6, order='LPTF', ft='a', vbox=(60, 110, 40),
    fcol=(240, 236, 220), fin=RENTAL, seed=1998)

# The Gentlemen: white, the gold spaced serif THE GENTLEMEN lifted off the poster, the gang
std('the-gentlemen-2020', ('grad', [(0, (246, 244, 240)), (.6, (226, 222, 214)), (1, (150, 140, 120))]), (150, 120, 40),
    [L((0.36, 0.047, 0.634, 0.103), 30, (152, 122, 42), mode='dark'), L((0.0, 0.105, 1.0, 0.172), 70, (152, 122, 42), mode='key', key=(170, 130, 60), t=(60, 130), speck=0)],
    tgap=8, photo=ph(0.5, 0.6, 1.0, 0.5), pb=(152, 122, 42), lg=(30, 30, 30), lw=.6, order='LPTCF',
    credit=['A GUY RITCHIE', 'FILM'], ccol=(30, 30, 30), ft='d', vbox=(152, 122, 42), fcol=(30, 30, 30), fin=MINT)

# The Last Dance: arena-floor white, the black spaced condensed capitals and the red rule lifted off the poster, the Bulls walking out
std('the-last-dance-2020', ('grad', [(0, (244, 244, 244)), (.6, (210, 210, 210)), (1, (120, 120, 120))]), (20, 20, 20),
    L((0.03, 0.18, 0.961, 0.276), 70, (20, 20, 20), mode='dark'),
    photo=ph(0.5, 0.62, 0.8, 1.15), pb=(206, 30, 40), lg=(20, 20, 20), lw=.6, order='LPTCSF',
    credit=['THE COMPLETE', 'DOCUSERIES'], ccol=(206, 30, 40), ft='a', vbox=(206, 30, 40), fcol=WHT, fin=MINT,
    stick=RWD(fill=(236, 122, 40), ink=(20, 16, 12)))

# Jasper Mall: mall-ceiling white, the poster's teal serif with its pink stripes cut off it, the walkers by the flag
std('jasper-mall-2020', ('grad', [(0, (240, 240, 236)), (.6, (210, 214, 214)), (1, (120, 130, 130))]), (30, 150, 170),
    LC([(0.037, 0.092, 0.945, 0.242)], 120, cuts=[key_cut(lambda a: (a[..., 2] > a[..., 0] + .15) | ((a[..., 0] > .6) & (a[..., 1] < .5) & (a[..., 2] > .5)))]),
    photo=ph(0.5, 0.75, 1.0, 0.6), pb=(220, 100, 180), lg=(30, 30, 30), lw=.6, order='LPTCF', credit=['A DOCUMENTARY'],
    ccol=(30, 30, 30), ft='b', vbox=(30, 152, 172), fcol=WHT, fin=MINT)

# Palm Springs: the pool's turquoise and desert sky, the poster's pink neon script cut off it, Nyles and Sarah on their floats
std('palm-springs-2020', ('grad', [(0, (120, 200, 230)), (.5, (40, 190, 200)), (1, (10, 90, 110))]), (250, 120, 210),
    LC([(0.045, 0.145, 0.956, 0.324)], 130, cuts=[key_cut(lambda a: (a[..., 0] > .8) & (a[..., 2] > .6) & (a[..., 1] < .8))]),
    photo=ph(0.5, 0.72, 1.0, 0.75), pb=(252, 150, 226), lg=WHT, lw=.6, order='LTPF', ft='e', vbox=(252, 150, 226),
    vink=(10, 90, 110), fcol=WHT, fin=MINT)

# sex, lies, and videotape (1989): a real rental, black, the white rounded lower case lifted word by word off the poster's black bands, Graham's eyes
std('sex-lies-and-videotape-1989', ('grad', [(0, (40, 40, 44)), (.6, (14, 14, 16)), (1, (4, 4, 4))]), WHT,
    L([(0.342, 0.029, 0.66, 0.096), (0.342, 0.257, 0.664, 0.34), (0.359, 0.504, 0.645, 0.572), (0.105, 0.746, 0.896, 0.828)], 60, WHT, mode='key', key=(250, 250, 250), t=(30, 70), gapf=.35, speck=0),
    photo=ph(0.5, 0.36, 0.9, 0.35), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['A STEVEN SODERBERGH', 'FILM'], ccol=WHT,
    ft='a', vbox=WHT, vink=(14, 14, 16), fcol=(190, 190, 196), fin=RENTAL, seed=1989)

# The Weight of Gold: black, the white heavy THE WEIGHT OF GOLD lifted (stacked there, one line here), Michael's face
std('the-weight-of-gold-2020', ('grad', [(0, (50, 50, 50)), (.6, (18, 18, 18)), (1, (4, 4, 4))]), WHT,
    L([(0.044, 0.648, 0.592, 0.753), (0.045, 0.753, 0.511, 0.861), (0.048, 0.86, 0.543, 0.967)], 76, WHT, mode='key', key=(250, 250, 250), t=(30, 70), gapf=.3),
    photo=ph(0.65, 0.3, 0.54, 1.6), pb=(214, 180, 90), lg=WHT, lw=.6, order='LPTCF', credit=['A DOCUMENTARY'],
    ccol=(214, 180, 90), ft='b', vbox=(214, 180, 90), vink=(18, 18, 18), fcol=(190, 190, 190), fin=MINT)

# The Count of Monte Cristo (2002): Château d'If torch-red, the white script and caps lifted off the poster, Edmond and Mercédès
std('the-count-of-monte-cristo-2002', ('grad', [(0, (170, 50, 20)), (.6, (70, 20, 8)), (1, (10, 4, 2))]), WHT,
    L((0.04, 0.742, 0.76, 0.962), 170, WHT, mode='key', key=(245, 245, 245), t=(40, 90), speck=0),
    tgap=6, photo=ph(0.55, 0.45, 0.6, 0.45), pb=WHT, lg=WHT, lw=.6, order='LPTSF', ft='c', vbox=WHT, vink=(70, 20, 8),
    fcol=(230, 200, 190), fin=WORN, seed=2002, stick=PRC(['$0.99', 'ADVENTURE']))

# Unbelievable: the poster's mist teal, the white spaced brushed capitals lifted, Marie in her red jacket
std('unbelievable-2019', ('grad', [(0, (150, 180, 180)), (.6, (90, 110, 110)), (1, (40, 30, 26))]), WHT,
    L((0.103, 0.388, 0.899, 0.458), 70, WHT, mode='key', key=(250, 250, 250), t=(30, 70)),
    photo=ph(0.4, 0.75, 0.54, 1.4), pb=(200, 60, 40), lg=WHT, lw=.6, order='LPTF', ft='b', vbox=(200, 60, 40), fcol=WHT,
    fin=MINT)

# Defending Jacob: dim kitchen green-black, the white spaced DEFENDING JACOB lifted off the poster, Jacob between his parents
std('defending-jacob-2020', ('grad', [(0, (60, 70, 60)), (.6, (22, 26, 22)), (1, (6, 8, 6))]), WHT,
    L((0.037, 0.858, 0.958, 0.904), 62, WHT, mode='light'),
    photo=ph(0.6, 0.35, 0.6, 1.0), pb=WHT, lg=WHT, lw=.6, order='LPgTF', ft='a', vbox=WHT, vink=(22, 26, 22),
    fcol=(190, 196, 190), fin=MINT)

# The Irishman: a 2-tape box (209 minutes), slate blue-grey, the poster's red serif THE IRISHMAN cut off it, Frank, Russell and Jimmy
std('the-irishman-2019', ('grad', [(0, (70, 80, 90)), (.6, (30, 34, 40)), (1, (8, 10, 12))]), (200, 30, 30),
    LC([(0.43, 0.147, 0.931, 0.237)], 150, cuts=[key_cut(lambda a: (a[..., 0] > .5) & (a[..., 1] < .3))]),
    photo=ph(0.55, 0.47, 0.9, 0.65), pb=(204, 34, 34), lg=WHT, lw=.5, order='LPTCSF', tgap=10,
    credit=['A MARTIN SCORSESE', 'PICTURE'], ccol=WHT, stick=TWOST((204, 34, 34), WHT), ft='d', vbox=WHT, vink=(30, 34, 40),
    fcol=(200, 206, 214), fin=MINT, **TWO)

# El Camino: A Breaking Bad Movie: the poster's red, the white condensed EL CAMINO in its keyline box and the subtitle lifted, Jesse
std('el-camino-a-breaking-bad-movie-2019', ('grad', [(0, (180, 30, 24)), (.6, (100, 14, 10)), (1, (24, 4, 2))]), WHT,
    [L((0.19, 0.703, 0.81, 0.845), 110, WHT, mode='light', speck=0), L((0.19, 0.85, 0.81, 0.893), 22, WHT, mode='light', speck=0)],
    tgap=8, photo=ph(0.52, 0.2, 0.675, 0.85), pb=WHT, lg=WHT, lw=.6, order='LPTF', ft='a', vbox=WHT, vink=(100, 14, 10),
    fcol=(240, 210, 206), fin=MINT)

# Class Action Park: storm grey, the sign's rainbow capitals (typeset: on the poster they are 3-D blocks standing out from a tilted sign, so a cut brings the sign with them), the park's sign (no logo file: the label in type)
std('class-action-park-2020', ('grad', [(0, (110, 116, 120)), (.6, (60, 66, 70)), (1, (30, 40, 30))]), WHT,
    TT([('CLASS', (240, 70, 140)), ('ACTION', (250, 200, 40)), ('PARK', (60, 180, 240))], 'popb', 76, sp=.2, outline=((20, 20, 30), 1.8)),
    photo=ph(0.4, 0.32, 0.75, 0.9), pb=WHT, studio=['HBO MAX'], scol=WHT, order='lTPCSF', credit=['A DOCUMENTARY'], ccol=WHT,
    ft='b', vbox=WHT, vink=(60, 66, 70), fcol=WHT, fin=MINT,
    stick=flow(dot, 70, ['DOCUMENTARY'], (236, 130, 40), (30, 20, 10), d=62))

# Basic Instinct (1992): a real rental, the poster's blue-white, its red BASIC and black INSTINCT (the ice pick for its I) cut off it, Nick and Catherine
std('basic-instinct-1992', ('grad', [(0, (200, 214, 230)), (.6, (150, 170, 196)), (1, (40, 54, 80))]), (200, 30, 30),
    LC([(0.099, 0.722, 0.914, 0.922)], 170, cuts=[key_cut(lambda a: (_lum(a) < .25) | ((a[..., 0] > .6) & (a[..., 1] < .3)))]),
    photo=ph(0.5, 0.35, 0.9, 1.05), pb=(204, 30, 30), lg=(20, 20, 24), lw=.6, order='LPTF', ft='e', vbox=(204, 30, 30), fcol=WHT,
    fin=RENTAL, seed=1992)

# A Simple Favor: the poster's pink and teal blocks, the thin grey A Simple Favor lifted, Emily with her martini
std('a-simple-favor-2018', ('grad', [(0, (244, 190, 190)), (.5, (200, 214, 214)), (1, (40, 180, 190))]), (70, 70, 74),
    L([(0.13, 0.335, 0.205, 0.385), (0.035, 0.38, 0.342, 0.432), (0.09, 0.432, 0.342, 0.487)], 76, (50, 50, 54), mode='dark', speck=0, gapf=.35, grow=.06),
    photo=ph(0.55, 0.15, 0.45, 1.2), pb=(72, 72, 76), lg=(30, 30, 30), lw=.6, order='L-PTF', ft='a', vbox=(72, 72, 76),
    fcol=(30, 30, 30), fin=MINT)

# Don't F**k with Cats: screen black, the poster's yellow block capitals lifted, the cat on the video
std('don-t-f-k-with-cats-hunting-an-internet-killer-2019', ('grad', [(0, (30, 40, 50)), (.6, (12, 16, 20)), (1, (4, 4, 6))]), (246, 214, 40),
    [L((0.046, 0.851, 0.959, 0.905), 70, (248, 216, 44), mode='key', key=(240, 210, 50), t=(70, 150)), L((0.046, 0.907, 0.958, 0.941), 26, (248, 216, 44), mode='key', key=(240, 210, 50), t=(70, 150))],
    tgap=8, photo=ph(0.6, 0.4, 0.6, 1.7), pb=(248, 216, 44), lg=WHT, lw=.6, order='LPTCF', credit=['THE COMPLETE', 'DOCUSERIES'],
    ccol=(248, 216, 44), ft='b', vbox=(248, 216, 44), vink=(12, 16, 20), fcol=(190, 196, 206), fin=MINT)

# Fatal Attraction (1987): a real rental, black and the torn red, the poster's red script Fatal and white ATTRACTION cut off it, Dan and Alex
std('fatal-attraction-1987', ('grad', [(0, (40, 40, 60)), (.6, (14, 14, 22)), (1, (4, 4, 6))]), WHT,
    LC([(0.148, 0.745, 0.933, 0.918)], 150, cuts=[key_cut(lambda a: (_lum(a) > .85) | ((a[..., 0] > .7) & (a[..., 1] < .25)))]),
    tgap=6, photo=ph(0.4, 0.3, 0.9, 1.1), pb=(226, 30, 40), lg=WHT, lw=.6, order='LPTSF', ft='c', vbox=(226, 30, 40),
    fcol=(200, 200, 210), fin=RENTAL, seed=1987, stick=BAR('91 21010', top='THRILLER', fill=(250, 214, 60), ink=(30, 24, 20)))

# A Time to Kill (1996): a real rental, Canton night black, the poster's red condensed A TIME TO KILL cut off it in its two lines, Ellen at the head
std('a-time-to-kill-1996', ('grad', [(0, (40, 30, 30)), (.6, (14, 10, 10)), (1, (4, 4, 4))]), (210, 30, 30),
    LC([(0.085, 0.267, 0.514, 0.443), (0.085, 0.445, 0.537, 0.622)], 94, gapf=.25, valign='base', margin=0, cuts=[key_cut(lambda a: (a[..., 0] > .6) & (a[..., 1] < .3))] * 2),
    photo=ph(0.6, 0.15, 0.35, 0.9), pb=(214, 32, 32), lg=WHT, lw=.6, order='LPTF', ft='b', vbox=(214, 32, 32),
    fcol=(200, 196, 196), fin=RENTAL, seed=1996)

# Sorry, Wrong Number (1948): an old tape, the poster's lemon yellow, red slab capitals (typeset: the poster's climb in a diagonal stair over Leona and the phone cord), Leona at the telephone
std('sorry-wrong-number-1948', ('grad', [(0, (246, 226, 70)), (.6, (230, 200, 50)), (1, (140, 110, 20))]), (200, 40, 40),
    T('SORRY, WRONG NUMBER', 'bonb', 64, (204, 42, 42)),
    photo=ph(0.2, 0.72, 0.6, 0.8), pb=(204, 42, 42), lg=(30, 26, 20), lw=.6, order='LPTCF',
    credit=['BARBARA STANWYCK', 'BURT LANCASTER'], ccol=(30, 26, 20), ft='a', fcol=(30, 26, 20), fin=OLD, seed=1948)

# The Dreamers (2003): the poster's Paris pink, the white rough capitals lifted off it, Isabelle at the head
std('the-dreamers-2003', ('grad', [(0, (200, 80, 130)), (.6, (120, 40, 80)), (1, (30, 10, 20))]), WHT,
    L((0.051, 0.108, 0.837, 0.184), 70, WHT, mode='light'),
    photo=ph(0.5, 0.45, 0.675, 0.5), pb=WHT, lg=WHT, lw=.6, order='LTPCF', credit=['A BERNARDO BERTOLUCCI', 'FILM'], ccol=WHT,
    ft='d', vbox=WHT, vink=(120, 40, 80), fcol=(240, 210, 226), fin=WORN, seed=2003)

# Runaway Jury (2003): the courthouse black and sepia, the white serif RUNAWAY JURY lifted, Nick at the head
std('runaway-jury-2003', ('grad', [(0, (70, 56, 40)), (.6, (26, 20, 14)), (1, (6, 4, 4))]), WHT,
    [L((0.231, 0.792, 0.742, 0.845), 44, WHT, mode='light'), L((0.43, 0.846, 0.958, 0.959), 100, WHT, mode='light')],
    tgap=6, photo=ph(0.4, 0.45, 0.675, 1.15), pb=WHT, lg=WHT, lw=.6, order='LPTSF', ft='a', vbox=WHT, vink=(26, 20, 14),
    fcol=(220, 206, 190), fin=WORN, seed=2003, stick=BAR('99 12911', top='DRAMA', fill=(214, 230, 214), ink=(30, 60, 40)))

# The Pelican Brief (1993): a real rental, sepia gold, the white serif THE PELICAN BRIEF lifted off the poster, Darby at the screen
std('the-pelican-brief-1993', ('grad', [(0, (170, 110, 50)), (.6, (80, 50, 20)), (1, (20, 12, 6))]), WHT,
    [L((0.44, 0.064, 0.565, 0.084), 26, WHT, mode='light', speck=0), L((0.136, 0.083, 0.854, 0.151), 72, WHT, mode='light')],
    tgap=6, photo=ph(0.55, 0.4, 0.675, 0.6), pb=WHT, lg=WHT, lw=.6, order='LPTF', ft='b', vbox=WHT, vink=(80, 50, 20),
    fcol=(230, 210, 190), fin=RENTAL, seed=1993)

# Icarus: the poster's flat red, its yellow ICARUS with the backwards white R cut off it, the puppet-master's hand
std('icarus-2017', ('solid', (226, 30, 30)), (250, 210, 40),
    LC([(0.113, 0.398, 0.886, 0.529)], 110, cuts=[key_cut(lambda a: ((a[..., 0] > .8) & (a[..., 1] > .65) & (a[..., 2] < .4)) | (_lum(a) > .85))]),
    photo=ph(0.5, 0.12, 0.75, 0.75), pb=(20, 18, 18), lg=WHT, lw=.6, order='LPTCF', credit=['A DOCUMENTARY'], ccol=WHT, ft='e',
    vbox=(20, 18, 18), fcol=WHT, fin=MINT)

# Blow Out (1981): an old tape, black, the white heavy capitals, Jack and the microphone (no logo file: its company in type)
std('blow-out-1981', ('grad', [(0, (40, 40, 50)), (.6, (14, 14, 18)), (1, (4, 4, 6))]), WHT,
    L((0.09, 0.83, 0.91, 0.935), 96, WHT, mode='light', speck=.01),
    photo=ph(0.75, 0.35, 0.675, 1.25), pb=WHT, studio=['FILMWAYS PICTURES'], scol=WHT, order='lPTF', ft='a',
    fcol=(200, 200, 206), fin=OLD, seed=1981)

# X-Men: First Class: Cuban-crisis teal, the silver X-MEN FIRST CLASS lifted off the poster, the class on the beach
std('x-men-first-class-2011', ('grad', [(0, (50, 90, 100)), (.6, (16, 30, 36)), (1, (4, 8, 10))]), (220, 224, 230),
    [L((0.189, 0.79, 0.815, 0.871), 90, WHT, mode='light'), L((0.189, 0.872, 0.815, 0.908), 40, (200, 206, 214), mode='light')],
    tgap=8, photo=ph(0.5, 0.35, 1.0, 0.5), pb=(230, 190, 60), lg=WHT, lw=.6, order='LgPTF', ft='b', vbox=(230, 190, 60),
    vink=(16, 30, 36), fcol=(190, 200, 206), fin=SLIP, seed=2011)

# Exit Through the Gift Shop: gallery white, the poster's red dripping spray-paint lettering cut off it, the rat with the paint can
std('exit-through-the-gift-shop-2010', ('solid', (244, 242, 238)), (200, 30, 30),
    LC([(0.03, 0.005, 0.99, 0.197), (0.03, 0.197, 0.99, 0.408), (0.03, 0.408, 0.99, 0.57), (0.03, 0.57, 0.99, 0.736)], 90, gapf=.25, valign='base', margin=0, cuts=[key_cut(lambda a: (a[..., 0] > .55) & (a[..., 1] < .35) & (a[..., 2] < .35))] * 4),
    photo=ph(0.8, 0.85, 0.525, 0.45), pb=(20, 18, 18), lg=(20, 18, 18), lw=.6, order='LPTCSF', credit=['A BANKSY FILM'],
    ccol=(20, 18, 18), ft='c', vbox=(204, 32, 32), fcol=(20, 18, 18), fin=SLIP, seed=2010, stick=PRC(['$0.99', 'DOCUMENTARY']))

# The Body (2012): the morgue's dark teal, the white heavy THE BODY lifted, Mayka between the two men
std('the-body-2012', ('grad', [(0, (40, 60, 60)), (.6, (14, 20, 20)), (1, (4, 6, 6))]), WHT,
    L((0.214, 0.71, 0.783, 0.773), 100, WHT, mode='light'),
    photo=ph(0.48, 0.2, 0.525, 1.4), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['AN ORIOL PAULO', 'FILM'], ccol=WHT, ft='b',
    vbox=WHT, vink=(14, 20, 20), fcol=(190, 200, 200), fin=SLIP)

# Logan: the dust-orange sun, the white heavy LOGAN lifted off the poster, Logan and Laura
std('logan-2017', ('grad', [(0, (210, 110, 40)), (.5, (110, 50, 20)), (1, (20, 10, 6))]), WHT,
    L((0.124, 0.831, 0.819, 0.924), 120, WHT, mode='light'),
    photo=ph(0.5, 0.2, 0.525, 1.0), pb=WHT, lg=WHT, lw=.6, order='LTPF', ft='a', vbox=WHT, vink=(110, 50, 20),
    fcol=(240, 220, 200), fin=SLIP)

# The Death of Stalin: the white plate, the poster's red heavy THE DEATH OF STALIN (with its star) lifted, the committee
std('the-death-of-stalin-2017', ('grad', [(0, (246, 244, 240)), (.6, (230, 226, 220)), (1, (170, 160, 150))]), (210, 30, 30),
    [L((0.04, 0.721, 0.961, 0.788), 60, (214, 32, 32), mode='key', key=(220, 30, 30), t=(70, 150)), L((0.036, 0.79, 0.961, 0.925), 120, (214, 32, 32), mode='key', key=(220, 30, 30), t=(70, 150))],
    photo=ph(0.55, 0.35, 1.0, 0.65), pb=(214, 32, 32), lg=(30, 26, 24), lw=.6, order='LPTCF',
    credit=['AN ARMANDO IANNUCCI', 'FILM'], ccol=(30, 26, 24), ft='d', vbox=(214, 32, 32), fcol=(30, 26, 24), fin=SLIP)

# Captain Marvel: cosmic red and blue, gold-and-red capitals (typeset: the poster's are beveled red on a red glow, and no cut separates them), Carol at the head
std('captain-marvel-2019', ('grad', [(0, (40, 50, 120)), (.5, (150, 30, 50)), (1, (30, 10, 20))]), (250, 200, 80),
    [T('CAPTAIN', 'intbk', 40, (250, 204, 90), track=.12), T('MARVEL', 'intbk', 100, (220, 40, 40), outline=((250, 204, 90), 2.0))],
    tgap=8, photo=ph(0.5, 0.12, 0.525, 0.85), pb=(250, 204, 90), lg=WHT, lw=.6, order='LPTSF', ft='a', vbox=(250, 204, 90),
    vink=(150, 30, 50), fcol=WHT, fin=SLIP, stick=flow(dot, 70, ['NEW', 'RELEASE'], (30, 30, 34), (246, 243, 234), d=62))

# ----- the 2020 Marvel run (Marvel Studios: slipcases, like Deadpool & Wolverine) -----

# Captain America: The First Avenger (2011): the poster's war-smoke grey, silver capitals (typeset: the poster's chrome sits on a speckled grey of the same tone, and a lift comes off as specks), Steve at the head
std('captain-america-the-first-avenger-2011', ('grad', [(0, (150, 150, 150)), (.6, (60, 60, 62)), (1, (16, 16, 18))]), (220, 224, 230),
    [T('CAPTAIN AMERICA', 'intbk', 66, WHT, squeeze=.86, grad=[(0, (250, 250, 255)), (.5, (150, 156, 170)), (1, (230, 232, 240))], outline=((20, 24, 40), 1.4)), T('THE FIRST AVENGER', 'herb', 22, WHT, track=.3)],
    tgap=8, photo=ph(0.45, 0.12, 0.5, 0.9), pb=(200, 40, 40), lg=WHT, lw=.6, order='LPTF', ft='b', vbox=(200, 40, 40),
    fcol=(210, 210, 214), fin=SLIP, seed=2011)

# Thor (2011): Asgard night, the red Roman THOR lifted off the poster, Thor with the hammer
std('thor-2011', ('grad', [(0, (30, 40, 70)), (.6, (12, 16, 30)), (1, (4, 6, 10))]), (200, 30, 30),
    L((0.157, 0.096, 0.861, 0.197), 120, (210, 34, 34), mode='key', key=(190, 30, 30), t=(70, 150)),
    photo=ph(0.5, 0.47, 0.525, 1.05), pb=(210, 34, 34), lg=WHT, lw=.6, order='LPTF', ft='e', vbox=(210, 34, 34),
    fcol=(190, 196, 210), fin=SLIP, seed=2011)

# Thor: The Dark World: Svartalfheim teal-grey, the steel THOR / THE DARK WORLD logo cut off the poster, Thor at the head
std('thor-the-dark-world-2013', ('grad', [(0, (90, 120, 120)), (.6, (30, 42, 44)), (1, (8, 12, 12))]), (210, 214, 220),
    LC([(0.08, 0.78, 0.92, 0.935)], 140),
    tgap=8, photo=ph(0.52, 0.27, 0.5, 1.2), pb=(200, 206, 214), lg=WHT, lw=.6, order='LPgTF', ft='a', vbox=(200, 206, 214),
    vink=(30, 42, 44), fcol=(190, 200, 200), fin=SLIP)

# Thor: Ragnarok: Sakaar's eighties blue and green, the poster's orange THOR and rainbow RAGNAROK cut off it, Thor at the head
std('thor-ragnarok-2017', ('grad', [(0, (40, 80, 180)), (.5, (30, 50, 110)), (1, (20, 60, 40))]), (250, 150, 40),
    LC([(0.1, 0.82, 0.9, 0.935)], 140),
    tgap=8, photo=ph(0.47, 0.45, 0.5, 1.7), pb=(250, 160, 40), lg=WHT, lw=.6, order='LPTSF', ft='b', vbox=(250, 160, 40),
    vink=(30, 50, 110), fcol=WHT, fin=SLIP, stick=RWD(fill=(250, 200, 220), ink=(110, 20, 60)))

# The Intouchables (2011): the poster's warm black and green, the cream The Intouchables lifted, Philippe and Driss
std('the-intouchables-2011', ('grad', [(0, (60, 70, 50)), (.6, (24, 26, 20)), (1, (6, 6, 4))]), (240, 226, 190),
    L([(0.44, 0.81, 0.565, 0.862), (0.44, 0.866, 0.95, 0.928)], 76, (242, 228, 192), mode='light', speck=0),
    tgap=6, photo=ph(0.74, 0.2, 0.675, 1.1), pb=(242, 228, 192), lg=WHT, lw=.6, order='LPTF', ft='c', vbox=(242, 228, 192),
    vink=(24, 26, 20), fcol=(210, 206, 190), fin=SLIP, seed=2011)

# Doctor Strange (2016): the mirror city's sky, the gold engraved DOCTOR STRANGE cut off the poster, Strange in the portal
std('doctor-strange-2016', ('grad', [(0, (120, 160, 200)), (.5, (50, 70, 110)), (1, (14, 18, 30))]), (230, 180, 70),
    [LC([(0.28, 0.785, 0.72, 0.84)], 44), LC([(0.08, 0.838, 0.92, 0.93)], 90)],
    tgap=6, photo=ph(0.5, 0.3, 0.75, 1.3), pb=(234, 186, 76), lg=WHT, lw=.6, order='LTPF', ft='b', vbox=(234, 186, 76),
    vink=(50, 70, 110), fcol=(200, 210, 224), fin=SLIP)

# Avengers: Infinity War: Titan's fire red and orange, the poster's gold AVENGERS / INFINITY WAR logo cut off it, the whole line-up
std('avengers-infinity-war-2018', ('grad', [(0, (220, 100, 40)), (.5, (130, 30, 30)), (1, (30, 8, 10))]), (240, 190, 80),
    LC([(0.1, 0.77, 0.9, 0.93)], 140),
    tgap=8, photo=ph(0.5, 0.4, 1.0, 0.8), pb=(244, 196, 86), lg=WHT, lw=.6, order='LPTF', ft='a', vbox=(244, 196, 86),
    vink=(130, 30, 30), fcol=(240, 210, 190), fin=SLIP)

# Guardians of the Galaxy Vol. 2: the cosmic purple and orange, the poster's blue GUARDIANS OF THE GALAXY and red VOL. 2 cut off it, Peter at the head
std('guardians-of-the-galaxy-vol-2-2017', ('grad', [(0, (60, 40, 120)), (.5, (180, 70, 90)), (1, (40, 20, 60))]), (100, 180, 240),
    LC([(0.08, 0.775, 0.95, 0.975)], 170),
    tgap=8, photo=ph(0.5, 0.25, 0.6, 0.5), pb=(250, 200, 80), lg=WHT, lw=.6, order='LPTCF', credit=['A JAMES GUNN', 'FILM'],
    ccol=WHT, ft='d', vbox=(250, 200, 80), vink=(60, 40, 120), fcol=WHT, fin=SLIP,
    dotst=(['STAFF', 'PICK'], (60, 150, 80), (246, 243, 234)))

# Avengers: Age of Ultron: Sokovia's ash grey and blue, the poster's red AVENGERS / AGE OF ULTRON logo cut off it, the team charging
std('avengers-age-of-ultron-2015', ('grad', [(0, (180, 186, 190)), (.5, (70, 80, 100)), (1, (14, 18, 26))]), (200, 30, 30),
    LC([(0.1, 0.768, 0.9, 0.94)], 140),
    tgap=8, photo=ph(0.5, 0.35, 0.96, 1.15), pb=(206, 32, 32), lg=WHT, lw=.6, order='LPTCF', credit=['A JOSS WHEDON', 'FILM'],
    ccol=WHT, ft='a', vbox=(206, 32, 32), fcol=(200, 206, 214), fin=SLIP, seed=2015)

# Avengers: Endgame (181 minutes, one tape like Oppenheimer): the poster's violet, its blue AVENGERS / ENDGAME logo cut off it, the survivors
std('avengers-endgame-2019', ('grad', [(0, (80, 60, 160)), (.5, (40, 30, 90)), (1, (10, 8, 26))]), (180, 190, 230),
    LC([(0.18, 0.76, 0.82, 0.9)], 140),
    tgap=8, photo=ph(0.5, 0.25, 0.9, 0.6), pb=(190, 200, 240), lg=WHT, lw=.6, order='L-PTF', ft='b', vbox=(190, 200, 240),
    vink=(40, 30, 90), fcol=(200, 200, 226), fin=SLIP)

# Iron Man 2 (2010): Stark red and gold on black, the poster's red metal IRON MAN 2 cut off it, the helmet
std('iron-man-2-2010', ('grad', [(0, (60, 60, 64)), (.6, (20, 20, 22)), (1, (6, 6, 6))]), (210, 30, 30),
    LC([(0.1, 0.85, 0.9, 0.955)], 96),
    photo=ph(0.6, 0.15, 0.525, 0.75), pb=(230, 180, 60), lg=WHT, lw=.6, order='LPTF', ft='e', vbox=(214, 34, 34),
    fcol=(200, 200, 204), fin=SLIP, seed=2010)

# Captain America: Civil War: the shield's steel and red, the poster's CAPTAIN AMERICA over steel CIVIL WAR cut off it, Steve and Tony face to face
std('captain-america-civil-war-2016', ('grad', [(0, (150, 160, 176)), (.5, (70, 80, 100)), (1, (16, 18, 26))]), (200, 30, 30),
    LC([(0.27, 0.425, 0.73, 0.55)], 150),
    tgap=8, photo=ph(0.5, 0.2, 1.0, 0.6), pb=(206, 34, 34), lg=WHT, lw=.6, order='LPTF', ft='a', vbox=(206, 34, 34),
    fcol=(210, 214, 220), fin=SLIP, seed=2016)

# Ant-Man and the Wasp: the poster's red-and-gold slash on white, red ANT-MAN and gold WASP (typeset: the poster's run up a steep diagonal), Hope at the head
std('ant-man-and-the-wasp-2018', ('grad', [(0, (244, 240, 236)), (.4, (230, 120, 60)), (1, (130, 20, 20))]), (200, 30, 30),
    TT([('ANT-MAN', (206, 32, 32)), ('AND THE', (40, 30, 30)), ('WASP', (240, 180, 40))], 'intbki', 72, sp=.2, squeeze=.84, outline=((40, 20, 20), 1.4)),
    photo=ph(0.5, 0.15, 0.5, 1.6), pb=(206, 32, 32), lg=(30, 30, 30), lw=.6, order='LPTSF', ft='b', vbox=(206, 32, 32), fcol=WHT,
    fin=SLIP, stick=RWD())

# Manhattan Murder Mystery (1993): a real rental, the poster's royal blue night, yellow condensed capitals (typeset: on the poster MURDER is printed upside down, which reads as a misprint on a spine), the four in their frames
std('manhattan-murder-mystery-1993', ('grad', [(0, (40, 60, 180)), (.6, (20, 30, 110)), (1, (6, 10, 30))]), (246, 230, 50),
    T('MANHATTAN MURDER MYSTERY', 'hcnb', 70, (248, 232, 54), squeeze=.76),
    photo=ph(0.5, 0.25, 1.0, 0.45), pb=(248, 232, 54), lg=WHT, lw=.6, order='LTPF', ft='c', vbox=(248, 232, 54),
    vink=(20, 30, 110), fcol=(210, 214, 240), fin=RENTAL, seed=1993)

# Wild Tales: the poster's white and black, its red WILD TALES lifted, the bride at the wedding
std('wild-tales-2014', ('grad', [(0, (246, 244, 240)), (.6, (226, 222, 216)), (1, (60, 56, 52))]), (210, 30, 30),
    L((0.059, 0.206, 0.934, 0.36), 92, (214, 32, 32), mode='key', key=(200, 30, 30), t=(70, 150)),
    photo=ph(0.6, 0.65, 0.6, 1.4), pb=(214, 32, 32), lg=(30, 30, 30), lw=.6, order='LgPTF', ft='b', vbox=(214, 32, 32), fcol=WHT,
    fin=SLIP)

# Incendies (2010): the poster's red, the white wide capitals, Nawal's face
std('incendies-2010', ('grad', [(0, (220, 30, 30)), (.6, (160, 16, 18)), (1, (50, 6, 6))]), WHT,
    L((0.08, 0.79, 0.92, 0.885), 76, WHT, mode='light', speck=.01),
    photo=ph(0.5, 0.3, 0.75, 1.0), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['A DENIS VILLENEUVE', 'FILM'], ccol=WHT, ft='a',
    vbox=WHT, vink=(160, 16, 18), fcol=(250, 220, 220), fin=SLIP, seed=2010)

# Tangerines: the dark orchard, the poster's orange brushed TANGERINES lifted, Ivo
std('tangerines-2013', ('grad', [(0, (70, 70, 50)), (.6, (26, 26, 18)), (1, (6, 6, 4))]), (240, 140, 30),
    L((0.042, 0.039, 0.955, 0.184), 92, (242, 146, 36), mode='key', key=(235, 140, 40), t=(70, 150)),
    photo=ph(0.6, 0.35, 0.675, 0.65), pb=(242, 146, 36), lg=WHT, lw=.6, order='LPTSF', ft='d', vbox=(242, 146, 36),
    vink=(26, 26, 18), fcol=(200, 200, 184), fin=SLIP,
    stick=BAR('56 64417', top='DRAMA', fill=(214, 230, 214), ink=(30, 60, 40)))

# Mary and Max (2009): the black, the white curly Mary and Max. lifted off the poster, Max at his typewriter
std('mary-and-max-2009', ('grad', [(0, (70, 70, 70)), (.6, (24, 24, 24)), (1, (6, 6, 6))]), WHT,
    L((0.214, 0.082, 0.805, 0.382), 150, WHT, mode='light'),
    photo=ph(0.5, 0.65, 0.9, 0.85), pb=(200, 40, 40), lg=WHT, lw=.6, order='LPTF', ft='a', vbox=(200, 40, 40),
    fcol=(200, 200, 200), fin=SLIP, seed=2009)

# Barry Lyndon (1975): an old 2-tape box, the poster's ivory, its black BARRY LYNDON cartouche with the pistol lifted, the vines and lovers
std('barry-lyndon-1975', ('grad', [(0, (244, 238, 222)), (.6, (226, 216, 194)), (1, (160, 146, 120))]), (20, 18, 16),
    L((0.295, 0.292, 0.678, 0.484), 220, (20, 18, 16), mode='dark'),
    photo=ph(0.2, 0.15, 0.4, 0.9), pb=(20, 18, 16), lg=(20, 18, 16), lw=.5, order='LPTCSF', tgap=10,
    credit=['A STANLEY KUBRICK', 'FILM'], ccol=(20, 18, 16), stick=TWOST((20, 18, 16), (244, 238, 222)), ft='b',
    vbox=(20, 18, 16), fcol=(20, 18, 16), fin=OLD, seed=1975, **TWO)

# Three Colours: White (1994): the poster's white, the grey-blue heavy capitals, Dominique
std('three-colors-white-1994', ('solid', (246, 246, 244)), (110, 150, 160),
    [L((0.321, 0.251, 0.678, 0.278), 24, (110, 150, 160), mode='dark', speck=0), L((0.277, 0.278, 0.72, 0.419), 110, (110, 152, 162), mode='dark')],
    tgap=8, photo=ph(0.4, 0.72, 0.675, 1.05), pb=(110, 152, 162), lg=(30, 30, 30), lw=.6, order='LPTCF',
    credit=['A FILM BY', 'KIEŚLOWSKI'], ccol=(30, 30, 30), ft='e', vbox=(110, 152, 162), fcol=(30, 30, 30), fin=WORN, seed=1994)

# Three Colours: Red (1994): the poster's red, the pale heavy capitals, Valentine and the judge
std('three-colors-red-1994', ('grad', [(0, (210, 40, 50)), (.6, (150, 20, 30)), (1, (50, 6, 10))]), (244, 210, 210),
    [L((0.255, 0.114, 0.746, 0.149), 24, (246, 214, 214), mode='light', speck=0), L((0.313, 0.146, 0.686, 0.236), 120, (246, 214, 214), mode='light')],
    tgap=8, photo=ph(0.6, 0.6, 0.675, 1.2), pb=(246, 214, 214), lg=WHT, lw=.6, order='LPTCF', credit=['A FILM BY', 'KIEŚLOWSKI'],
    ccol=(246, 214, 214), ft='a', vbox=(246, 214, 214), vink=(150, 20, 30), fcol=(246, 214, 214), fin=WORN, seed=1994)

# My Father and My Son: the poster's whitewashed wall, its cream My Father (at the top) and and My Son (at the foot) lifted, father and son at the table
std('my-father-and-my-son-2005', ('grad', [(0, (180, 150, 100)), (.6, (110, 90, 60)), (1, (30, 24, 16))]), (246, 230, 190),
    [L((0.022, 0.036, 0.638, 0.118), 62, (248, 232, 194), mode='light'), L((0.257, 0.906, 0.972, 0.988), 62, (248, 232, 194), mode='light')],
    photo=ph(0.25, 0.51, 0.6, 1.7), pb=(248, 232, 194), lg=WHT, lw=.6, order='LPTCSF', credit=['A FILM BY', 'ÇAĞAN IRMAK'],
    ccol=(248, 232, 194), ft='b', vbox=(248, 232, 194), vink=(110, 90, 60), fcol=(230, 220, 200), fin=WORN, seed=2005,
    stick=BAR('64 56318', top='DRAMA', fill=(250, 214, 220), ink=(120, 20, 50)))

# Andhadhun: the poster's piano-key blue, cyan capitals (typeset: the poster's are a white stencil slanted down the keyboard), Akash and Sophie
std('andhadhun-2018', ('grad', [(0, (246, 246, 244)), (.5, (120, 210, 236)), (1, (20, 120, 170))]), (30, 170, 220),
    T('ANDHADHUN', 'intbk', 92, (30, 172, 222), squeeze=.86, rough=.5, outline=((20, 40, 60), 1.4)),
    photo=ph(0.6, 0.15, 0.675, 1.1), pb=(30, 172, 222), lg=(30, 30, 30), lw=.6, order='LTPF', ft='c', vbox=(30, 172, 222),
    fcol=WHT, fin=SLIP)

# Hotel Rwanda (2004): the poster's dusk peach, its dark red HOTEL and black RWANDA cut off it, Paul at the head
std('hotel-rwanda-2004', ('grad', [(0, (240, 210, 170)), (.6, (210, 160, 110)), (1, (110, 70, 40))]), (20, 18, 16),
    LC([(0.645, 0.745, 0.94, 0.87)], 170, cuts=[key_cut(lambda a: _lum(a) < .45)]),
    photo=ph(0.5, 0.15, 0.675, 1.3), pb=(20, 18, 16), lg=(20, 18, 16), lw=.6, order='LPTF', ft='b', vbox=(20, 18, 16),
    fcol=(20, 18, 16), fin=WORN, seed=2004)

# Three Colours: Blue (1993): the pool's deep blue, the pale blue heavy capitals, Julie
std('three-colors-blue-1993', ('grad', [(0, (30, 70, 140)), (.6, (12, 30, 70)), (1, (4, 10, 24))]), (90, 180, 230),
    [L((0.255, 0.114, 0.745, 0.148), 24, (220, 230, 240), mode='light', speck=0), L((0.263, 0.146, 0.74, 0.237), 120, (96, 186, 236), mode='light')],
    tgap=8, photo=ph(0.5, 0.55, 0.675, 0.8), pb=(96, 186, 236), lg=WHT, lw=.6, order='LPTCF', credit=['A FILM BY', 'KIEŚLOWSKI'],
    ccol=(220, 230, 240), ft='a', vbox=(96, 186, 236), vink=(12, 30, 70), fcol=(200, 210, 226), fin=WORN, seed=1993)

# Amadeus (1984): an old tape, black, the white engraved capitals, the masked figure
std('amadeus-1984', ('grad', [(0, (120, 50, 70)), (.4, (40, 16, 24)), (1, (6, 4, 4))]), WHT,
    L((0.073, 0.845, 0.918, 0.926), 100, WHT, mode='light'),
    photo=ph(0.5, 0.25, 0.75, 0.5), pb=WHT, lg=WHT, lw=.6, order='LPTCSF', credit=['A MILOŠ FORMAN', 'FILM'], ccol=WHT, ft='d',
    fcol=(220, 210, 210), fin=OLD, seed=1984, stick=PRC(['$3.99', 'DRAMA']))

# Children of Heaven (1997): the poster's sky blue with the goldfish, orange serif capitals, the fish
std('children-of-heaven-1997', ('grad', [(0, (60, 150, 230)), (.6, (30, 100, 190)), (1, (10, 30, 50))]), (240, 130, 40),
    L((0.287, 0.878, 0.71, 0.983), 90, (244, 136, 44), mode='key', key=(230, 120, 40), t=(70, 150)),
    photo=ph(0.6, 0.3, 0.75, 1.15), pb=(244, 136, 44), lg=WHT, lw=.6, order='LPTCF', credit=['A MAJID MAJIDI', 'FILM'], ccol=WHT,
    ft='a', vbox=(244, 136, 44), vink=(30, 100, 190), fcol=WHT, fin=WORN, seed=1997)

# Alone in the Wilderness Part II: Twin Lakes' blue and green, the white serif lettering and PART II lifted off the poster, Dick by the lake
std('alone-in-the-wilderness-part-ii-2011', ('grad', [(0, (90, 140, 150)), (.5, (60, 90, 50)), (1, (20, 30, 14))]), WHT,
    L([(0.072, 0.063, 0.863, 0.22), (0.281, 0.224, 0.837, 0.255)], 90, WHT, mode='key', key=(250, 250, 250), t=(25, 60), gapf=.3),
    tgap=6, photo=ph(0.6, 0.62, 0.675, 0.6), pb=WHT, studio=['BOB SWERER', 'PRODUCTIONS'], scol=WHT, order='lPTCF',
    credit=['A DOCUMENTARY'], ccol=WHT, ft='b', vbox=WHT, vink=(60, 90, 50), fcol=(220, 230, 214), fin=SLIP)

# Gangs of Wasseypur - Part 1: the faded Bollywood-print colours, red hand-painted capitals (typeset: the poster's arch over a collage of painted signs the same red, and a cut brings the signs too), Sardar
std('gangs-of-wasseypur-part-1-2012', ('grad', [(0, (180, 170, 140)), (.5, (70, 90, 90)), (1, (20, 24, 24))]), (190, 30, 30),
    [T('GANGS OF WASSEYPUR', 'bonb', 62, (196, 34, 34), outline=((250, 240, 220), 1.4)), T('PART 1', 'herb', 26, WHT, track=.2)],
    tgap=8, photo=ph(0.4, 0.45, 0.75, 0.75), pb=(196, 34, 34), studio=['JAR PICTURES'], scol=(30, 30, 30), order='lPTCF',
    credit=['AN ANURAG KASHYAP', 'FILM'], ccol=WHT, ft='e', vbox=(196, 34, 34), fcol=WHT, fin=SLIP)

# X-Men: Days of Future Past: the burning sky, the silver X-MEN and subtitle lifted off the poster, the two casts
std('x-men-days-of-future-past-2014', ('grad', [(0, (170, 130, 80)), (.5, (70, 50, 40)), (1, (14, 10, 8))]), (220, 224, 230),
    [L((0.14, 0.828, 0.865, 0.898), 92, WHT, mode='light'), L((0.14, 0.902, 0.865, 0.927), 26, WHT, mode='light', speck=0)],
    tgap=8, photo=ph(0.68, 0.14, 0.5, 1.25), pb=(220, 224, 230), lg=WHT, lw=.6, order='LTPSF', ft='a', vbox=(220, 224, 230),
    vink=(70, 50, 40), fcol=(220, 210, 200), fin=SLIP, stick=flow(dot, 70, ['ACTION'], (30, 30, 34), (246, 243, 234), d=62))

# Your Name: Makoto Shinkai's summer sky, the white handwritten your name. lifted off the poster, Taki and Mitsuha
std('your-name-2016', ('grad', [(0, (80, 150, 230)), (.6, (40, 100, 200)), (1, (20, 50, 100))]), WHT,
    L((0.112, 0.245, 0.887, 0.364), 130, WHT, mode='key', key=(250, 250, 250), t=(20, 50)),
    photo=ph(0.75, 0.75, 0.48, 1.6), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['A MAKOTO SHINKAI', 'FILM'], ccol=WHT, ft='b',
    vbox=WHT, vink=(40, 100, 200), fcol=WHT, fin=SLIP)

# Capernaum: Beirut sky blue, white spaced capitals, Zain on the road
std('capernaum-2018', ('grad', [(0, (60, 160, 200)), (.6, (40, 90, 110)), (1, (30, 24, 20))]), WHT,
    L((0.094, 0.135, 0.904, 0.19), 72, WHT, mode='light'),
    photo=ph(0.45, 0.55, 0.75, 0.45), pb=WHT, lg=WHT, lw=.6, order='LPgTF', ft='c', vbox=WHT, vink=(40, 90, 110),
    fcol=(220, 226, 230), fin=MINT)

# Metropolis (1927): an old tape, the robot's silver-black, the poster's yellow deco METROPOLIS lifted, Maria the machine
std('metropolis-1927', ('grad', [(0, (70, 70, 72)), (.6, (24, 24, 26)), (1, (6, 6, 6))]), (230, 220, 60),
    L((0.282, 0.812, 0.715, 0.955), 140, (232, 222, 64), mode='key', key=(230, 210, 70), t=(70, 150)),
    photo=ph(0.45, 0.35, 0.75, 1.4), pb=(232, 222, 64), lg=WHT, lw=.6, order='LPTCF', credit=['A FRITZ LANG', 'FILM'],
    ccol=(232, 222, 64), ft='b', fcol=(210, 210, 200), fin=OLD, seed=1927)

# Drishyam: the monsoon green-grey, the poster's scratched white DRISHYAM lifted, Vijay and his family
std('drishyam-2015', ('grad', [(0, (70, 90, 60)), (.6, (28, 36, 24)), (1, (8, 10, 6))]), WHT,
    L((0.222, 0.403, 0.87, 0.482), 92, WHT, mode='light'),
    photo=ph(0.5, 0.12, 0.48, 1.0), pb=(220, 180, 60), lg=WHT, lw=.6, order='LPTF', ft='a', vbox=(220, 180, 60),
    vink=(28, 36, 24), fcol=(210, 216, 200), fin=SLIP)

# Elite Squad (2007): the poster's BOPE red, the white slab ELITE SQUAD lifted, Nascimento with his gun
std('elite-squad-2007', ('grad', [(0, (200, 30, 30)), (.6, (130, 16, 16)), (1, (30, 6, 6))]), WHT,
    L([(0.417, 0.422, 0.97, 0.511), (0.294, 0.516, 0.972, 0.604)], 84, WHT, mode='light', gapf=.3),
    photo=ph(0.27, 0.75, 0.525, 0.65), pb=WHT, lg=WHT, lw=.6, order='LPTSF', ft='d', vbox=WHT, vink=(130, 16, 16),
    fcol=(240, 210, 206), fin=WORN, seed=2007, stick=BAR('88 32021', top='DRAMA', fill=(232, 228, 214), ink=(40, 40, 44)))

# M (1931): an old tape, black, the red M chalked on the poster's hand cut off it, the hand
std('m-1931', ('grad', [(0, (40, 36, 34)), (.6, (14, 12, 12)), (1, (4, 4, 4))]), (200, 40, 40),
    LC([(0.25, 0.48, 0.75, 0.72)], 200, cuts=[key_cut(lambda a: (a[..., 0] > .5) & (a[..., 1] < .3) & (a[..., 2] < .3))]),
    photo=ph(0.5, 0.3, 0.6, 0.85), pb=(204, 44, 44), lg=WHT, lw=.6, order='LPTCF', credit=['PETER LORRE', 'A FRITZ LANG FILM'],
    ccol=(220, 214, 204), ft='a', fcol=(220, 214, 204), fin=OLD, seed=1931)

# Talk to Her: the poster's black and red, red talk, white to and blue her (typeset: on the poster the red talk and to sit on Lydia's red half, the same red, so a cut takes the background with them), Alicia and Lydia
std('talk-to-her-2002', ('grad', [(0, (40, 40, 50)), (.6, (16, 16, 22)), (1, (60, 10, 14))]), WHT,
    TT([('talk', (220, 40, 40)), ('to', WHT), ('her', (60, 170, 230))], 'schb', 100, sp=.15, outline=((20, 20, 30), 1.4)),
    photo=ph(0.3, 0.3, 0.75, 0.9), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['A FILM BY', 'ALMODÓVAR'], ccol=WHT, ft='b',
    vbox=WHT, vink=(180, 40, 40), fcol=(230, 220, 220), fin=WORN, seed=2002)

# Ray (2004): stage black and the spotlight, the white script Ray lifted off the poster, Ray at the piano
std('ray-2004', ('grad', [(0, (60, 80, 110)), (.6, (16, 22, 32)), (1, (4, 6, 8))]), WHT,
    L((0.254, 0.745, 0.867, 0.93), 180, WHT, mode='light'),
    photo=ph(0.4, 0.4, 0.75, 1.05), pb=WHT, lg=WHT, lw=.6, order='LTPF', ft='e', vbox=WHT, vink=(16, 22, 32),
    fcol=(190, 200, 214), fin=WORN, seed=2004)

# Shutter Island (2010): the storm's grey-black, the poster's red SHUTTER ISLAND lifted, Teddy and the match
std('shutter-island-2010', ('grad', [(0, (50, 56, 60)), (.6, (16, 18, 20)), (1, (4, 4, 4))]), (210, 30, 30),
    L([(0.283, 0.745, 0.686, 0.796), (0.316, 0.789, 0.659, 0.852)], 84, (214, 32, 32), mode='key', key=(200, 30, 30), t=(70, 150), gapf=.3),
    photo=ph(0.5, 0.15, 0.75, 1.2), pb=(214, 32, 32), lg=WHT, lw=.6, order='LPTSF', ft='a', vbox=(214, 32, 32),
    fcol=(200, 200, 204), fin=SLIP, seed=2010, stick=PRC(['$2.99', 'DRAMA']))

# Portrait of a Lady on Fire: Brittany night, the white handwritten portrait of a lady on fire lifted off the poster, Héloïse with her dress alight
std('portrait-of-a-lady-on-fire-2019', ('grad', [(0, (40, 34, 30)), (.6, (14, 12, 10)), (1, (40, 16, 6))]), WHT,
    L((0.237, 0.302, 0.764, 0.684), 170, WHT, mode='light'),
    photo=ph(0.5, 0.85, 0.675, 0.65), pb=(240, 160, 60), lg=WHT, lw=.6, order='LPTCF', credit=['A CÉLINE SCIAMMA', 'FILM'],
    ccol=WHT, ft='b', vbox=(240, 160, 60), vink=(14, 12, 10), fcol=(210, 200, 190), fin=MINT)

# The Great Dictator (1940): an old tape, the poster's lemon yellow, its red THE Great DICTATOR cut off it, Hynkel with the globe
std('the-great-dictator-1940', ('grad', [(0, (246, 236, 140)), (.6, (236, 220, 110)), (1, (160, 140, 60))]), (200, 30, 40),
    [LC([(0.027, 0.345, 0.56, 0.6)], 150, cuts=[key_cut(lambda a: (a[..., 0] > .5) & (a[..., 1] < .45) & (a[..., 2] < .45))]), LC([(0.027, 0.6, 0.963, 0.72)], 90, cuts=[key_cut(lambda a: (a[..., 0] > .5) & (a[..., 1] < .45) & (a[..., 2] < .45))])],
    photo=ph(0.6, 0.15, 0.45, 1.1), pb=(200, 30, 40), studio=['CHARLES CHAPLIN', 'PRODUCTIONS'], scol=(40, 30, 20),
    order='lPTCF', credit=['CHARLES CHAPLIN'], ccol=(40, 30, 20), ft='c', fcol=(40, 30, 20), fin=OLD, seed=1940)

# Warriors of the Wind (1984): the US cut of Nausicaä, but the poster is Nausicaä's, so the spine is too: Ghibli sky blue, its white NAUSICAÄ / OF THE VALLEY OF THE WIND lifted, Nausicaä on the Ohmu shell
std('warriors-of-the-wind-1984', ('grad', [(0, (60, 140, 220)), (.5, (150, 200, 230)), (1, (190, 170, 130))]), WHT,
    [L((0.092, 0.088, 0.909, 0.19), 84, WHT, mode='light', speck=0, outline=((30, 60, 120), 1.4)), L((0.072, 0.193, 0.923, 0.229), 26, WHT, mode='light', speck=0)],
    tgap=8, photo=ph(0.6, 0.53, 0.6, 1.3), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['A HAYAO MIYAZAKI', 'FILM'],
    ccol=(30, 50, 90), ft='b', vbox=(30, 50, 90), fcol=(30, 50, 90), fin=WORN, seed=1984)

# The Last Samurai (2003): the battlefield's red haze, the pale serif THE LAST SAMURAI lifted off the poster, Algren in armour
std('the-last-samurai-2003', ('grad', [(0, (220, 120, 70)), (.5, (130, 50, 30)), (1, (20, 8, 6))]), (240, 180, 130),
    [L((0.431, 0.751, 0.591, 0.784), 30, (244, 186, 136), mode='light', speck=0), L([(0.369, 0.786, 0.665, 0.861), (0.236, 0.857, 0.793, 0.934)], 76, (244, 186, 136), mode='light', gapf=.3)],
    tgap=6, photo=ph(0.4, 0.18, 0.6, 0.8), pb=(244, 186, 136), lg=WHT, lw=.6, order='LPTSF', ft='a', vbox=(244, 186, 136),
    vink=(130, 50, 30), fcol=(240, 210, 190), fin=WORN, seed=2003, stick=PRC(['$3.99', 'DRAMA']))

# Das Boot (1981): the sea's deep blue, white roughed slab capitals (typeset: the poster's scribble-textured letters are drawn on a white plate of the same tone, so a lift comes off as one white block), the U-boat in the periscope
std('das-boot-1981', ('grad', [(0, (40, 100, 160)), (.6, (16, 44, 76)), (1, (4, 12, 22))]), WHT,
    [T('DAS BOOT', 'bonb', 96, WHT, rough=.8), T('A WOLFGANG PETERSEN FILM', 'herb', 20, WHT, track=.2)],
    tgap=8, photo=ph(0.5, 0.4, 0.825, 0.5), pb=WHT, lg=WHT, lw=.6, order='LPTF', ft='d', fcol=(200, 210, 224), fin=OLD,
    seed=1981)

# City Lights (1931): an old tape, the poster's sky blue and ring yellow, its green City Lights lifted, the Tramp in the ring
std('city-lights-1931', ('grad', [(0, (60, 140, 160)), (.6, (30, 80, 100)), (1, (10, 26, 30))]), (60, 140, 60),
    L((0.06, 0.845, 0.928, 0.993), 110, (90, 170, 80), mode='key', key=(110, 150, 60), t=(60, 130), outline=((240, 230, 140), 2.0)),
    photo=ph(0.5, 0.25, 0.6, 1.15), pb=(240, 230, 140), studio=['CHARLES CHAPLIN', 'PRODUCTIONS'], scol=WHT, order='lPTCF',
    credit=['CHARLES CHAPLIN'], ccol=WHT, ft='a', fcol=(220, 230, 230), fin=OLD, seed=1931)

# Judgment at Nuremberg (1961): an old 2-tape box, black, the white condensed Judgment at Nuremberg lifted, the faces in the dark
std('judgment-at-nuremberg-1961', ('grad', [(0, (50, 50, 50)), (.6, (16, 16, 16)), (1, (4, 4, 4))]), WHT,
    L((0.13, 0.834, 0.869, 0.919), 90, WHT, mode='light'),
    photo=ph(0.5, 0.35, 0.75, 0.6), pb=WHT, studio=['UNITED ARTISTS'], scol=WHT, order='lTPSF', tgap=10,
    stick=TWOST(WHT, (16, 16, 16)), ft='b', vbox=WHT, vink=(16, 16, 16), fcol=(200, 200, 200), fin=OLD, seed=1961, **TWO)

# To Be or Not to Be (1942): an old tape, the poster's sunny yellow, its blue TO BE / NOT and red or / to cut off it, Carole and Jack
std('to-be-or-not-to-be-1942', ('grad', [(0, (246, 236, 150)), (.6, (236, 222, 120)), (1, (160, 140, 70))]), (30, 40, 140),
    LC([(0.164, 0.657, 0.656, 0.849)], 140, cuts=[key_cut(lambda a: ((a[..., 2] > .35) & (a[..., 0] < .35)) | ((a[..., 0] > .55) & (a[..., 1] < .3)))]),
    photo=ph(0.5, 0.3, 0.9, 0.75), pb=(30, 40, 140), studio=['UNITED ARTISTS'], scol=(30, 40, 140), order='lPTCF',
    credit=['CAROLE LOMBARD', 'JACK BENNY'], ccol=(30, 40, 140), ft='e', fcol=(30, 40, 140), fin=OLD, seed=1942)

# My Neighbor Totoro (1988): a Ghibli tape (a slipcase), the rainy night's blue-green, the white My Neighbor TOTORO lifted off the poster, Totoro at the bus stop
std('my-neighbor-totoro-1988', ('grad', [(0, (60, 90, 70)), (.6, (24, 40, 30)), (1, (8, 14, 10))]), WHT,
    L((0.13, 0.1, 0.87, 0.275), 130, WHT, mode='key', key=(250, 250, 250), t=(30, 70), speck=0),
    tgap=6, photo=ph(0.62, 0.65, 0.825, 1.25), pb=WHT, lg=WHT, lw=.6, order='LPTCSF', credit=['A HAYAO MIYAZAKI', 'FILM'],
    ccol=WHT, ft='a', vbox=WHT, vink=(24, 40, 30), fcol=(210, 220, 214), fin=WORN, seed=1988, stick=PRC(['$0.99', 'FANTASY']))

# Deliverance (1972): an old tape, the poster's white, its blue-to-black heavy Deliverance cut off it, the hand and the bow
std('deliverance-1972', ('grad', [(0, (210, 226, 236)), (.6, (170, 196, 214)), (1, (90, 110, 130))]), (30, 50, 130),
    LC([(0.285, 0.88, 0.985, 0.955)], 84, cuts=[key_cut(lambda a: _lum(a) < .75)]),
    photo=ph(0.5, 0.5, 0.675, 1.6), pb=(30, 52, 134), lg=(30, 52, 134), lw=.6, order='L-PTF', ft='b', fcol=(30, 52, 134),
    fin=OLD, seed=1972)

# Life of Brian (1979): an old tape, the starry night, orange stone capitals (typeset: on the poster LIFE OF BRIAN is a 3-D block of bricks seen from below, falling diagonally), the Wise Men's camels
std('life-of-brian-1979', ('grad', [(0, (30, 30, 60)), (.6, (10, 10, 24)), (1, (4, 4, 8))]), (246, 160, 40),
    TT([('LIFE', (248, 170, 50)), ('of', (248, 210, 60)), ('BRIAN', (248, 170, 50))], 'bonb', 96, sp=.15, outline=((120, 40, 10), 1.8)),
    photo=ph(0.25, 0.7, 0.6, 0.45), pb=(248, 170, 50), lg=WHT, lw=.6, order='LPTF', ft='c', fcol=(200, 200, 214), fin=OLD,
    seed=1979)

# Downfall (2004): the bunker's grey, the poster's red stencil DOWNFALL lifted, Hitler under his cap
std('downfall-2004', ('grad', [(0, (60, 60, 60)), (.6, (20, 20, 20)), (1, (4, 4, 4))]), (220, 30, 30),
    L((0.037, 0.764, 0.969, 0.884), 104, (224, 32, 32), mode='key', key=(220, 30, 30), t=(70, 150)),
    photo=ph(0.5, 0.2, 0.675, 1.4), pb=(224, 32, 32), lg=WHT, lw=.6, order='LPTF', ft='b', vbox=(224, 32, 32),
    fcol=(200, 200, 200), fin=WORN, seed=2004)

# The King of Kong: A Fistful of Quarters: the arcade cabinet's navy, orange capitals (typeset: the poster's two lines arch over and under the portraits on curved banners), Steve and Billy
std('the-king-of-kong-a-fistful-of-quarters-2007', ('grad', [(0, (30, 70, 160)), (.6, (16, 34, 80)), (1, (6, 12, 30))]), (246, 160, 40),
    [T('THE KING OF KONG', 'intbk', 66, (248, 166, 46), squeeze=.86), T('A FISTFUL OF QUARTERS', 'herb', 24, (248, 166, 46), track=.1)],
    tgap=8, photo=ph(0.5, 0.32, 1.0, 1.0), pb=(248, 166, 46), lg=WHT, lw=.6, order='LPTCF', credit=['A DOCUMENTARY'], ccol=WHT,
    ft='a', vbox=(248, 166, 46), vink=(16, 34, 80), fcol=(200, 210, 230), fin=WORN, seed=2007)

# Cinema Paradiso (1988): the projection booth's black and gold, the poster's gold art-deco cinema PARADISO cut off it, Totò's smile
std('cinema-paradiso-1988', ('grad', [(0, (60, 40, 20)), (.6, (20, 14, 8)), (1, (4, 4, 2))]), (240, 214, 130),
    LC([(0.131, 0.62, 0.855, 0.884)], 170, cuts=[key_cut(lambda a: (a[..., 0] > .55) & (a[..., 0] > a[..., 2] + .2) & (_lum(a) > .4))]),
    tgap=6, photo=ph(0.6, 0.22, 0.75, 0.65), pb=(244, 218, 134), lg=WHT, lw=.6, order='LPTCSF',
    credit=['A GIUSEPPE TORNATORE', 'FILM'], ccol=(244, 218, 134), ft='d', vbox=(244, 218, 134), vink=(20, 14, 8),
    fcol=(210, 200, 180), fin=RENTAL, seed=1988, stick=PRC(['$1.99', 'DRAMA']))

# Sherlock, Jr. (1924): an old tape, the poster's ink-wash grey, its painted SHERLOCK, JR. lifted, Buster with the magnifying glass
std('sherlock-jr-1924', ('grad', [(0, (226, 222, 214)), (.6, (190, 184, 172)), (1, (100, 94, 84))]), (40, 40, 40),
    L((0.042, 0.157, 0.961, 0.253), 80, (40, 40, 40), mode='dark'),
    photo=ph(0.5, 0.5, 0.75, 0.85), pb=(40, 40, 40), lg=(40, 40, 40), lw=.6, order='LTPCF', credit=['BUSTER KEATON'],
    ccol=(40, 40, 40), ft='a', fcol=(40, 40, 40), fin=OLD, seed=1924)

# Andrei Rublev (1966): an old tape (183 minutes, one tape), the poster's white wash, thin spaced capitals (typeset: the poster's run across the monk's dark robe, so the middle letters vanish into it), the monk under the halo
std('andrei-rublev-1966', ('grad', [(0, (240, 238, 232)), (.6, (216, 212, 204)), (1, (140, 134, 124))]), (30, 30, 30),
    T('ANDREI RUBLEV', 'her', 60, (30, 30, 30), track=.4),
    photo=ph(0.48, 0.2, 0.6, 0.9), pb=(30, 30, 30), lg=(30, 30, 30), lw=.6, order='LPTCF',
    credit=['AN ANDREI TARKOVSKY', 'FILM'], ccol=(30, 30, 30), ft='b', fcol=(30, 30, 30), fin=OLD, seed=1966)

# Cinderella Man (2005): the arena's dark, the cream serif Cinderella Man lifted off the poster, Jim and Mae
std('cinderella-man-2005', ('grad', [(0, (40, 70, 60)), (.6, (14, 26, 22)), (1, (4, 8, 6))]), (240, 230, 210),
    L((0.072, 0.799, 0.937, 0.869), 84, (242, 232, 212), mode='light'),
    photo=ph(0.4, 0.2, 0.75, 1.05), pb=(242, 232, 212), lg=WHT, lw=.6, order='LgPTF', ft='e', vbox=(242, 232, 212),
    vink=(14, 26, 22), fcol=(200, 210, 204), fin=WORN, seed=2005)

# The Invisible Guest: the flooded lake's grey-blue, the thin spaced THE INVISIBLE GUEST lifted, the man standing on the water
std('the-invisible-guest-2017', ('grad', [(0, (200, 212, 222)), (.6, (160, 176, 190)), (1, (90, 104, 118))]), (40, 50, 60),
    L((0.091, 0.094, 0.909, 0.137), 56, (40, 50, 60), mode='dark', speck=0),
    photo=ph(0.5, 0.42, 0.6, 1.2), pb=(40, 50, 60), lg=(40, 50, 60), lw=.6, order='LPTCSF', credit=['AN ORIOL PAULO', 'FILM'],
    ccol=WHT, ft='a', vbox=WHT, vink=(40, 50, 60), fcol=WHT, fin=SLIP, stick=RWD(fill=(250, 200, 220), ink=(110, 20, 60)))

# The Elephant Man (1980): an old tape, black, the white circus lettering THE ELEPHANT MAN lifted off the poster, John in his hood
std('the-elephant-man-1980', ('grad', [(0, (50, 50, 50)), (.6, (16, 16, 16)), (1, (4, 4, 4))]), WHT,
    L((0.194, 0.709, 0.8, 0.92), 140, WHT, mode='light'),
    photo=ph(0.4, 0.3, 0.6, 1.7), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['A DAVID LYNCH', 'FILM'], ccol=WHT, ft='b',
    fcol=(200, 200, 200), fin=OLD, seed=1980)

# Midnight Cowboy (1969): an old tape, the poster's colour-wheel circles, its pale orange MIDNIGHT COWBOY lifted, Joe and Ratso walking
std('midnight-cowboy-1969', ('grad', [(0, (240, 80, 120)), (.4, (200, 60, 140)), (.75, (60, 180, 160)), (1, (20, 40, 40))]), (250, 220, 120),
    L((0.125, 0.128, 0.875, 0.17), 70, (252, 224, 200), mode='key', key=(245, 225, 205), t=(30, 70), outline=((60, 20, 30), 1.6)),
    photo=ph(0.5, 0.65, 0.9, 1.1), pb=(252, 224, 124), lg=WHT, lw=.6, order='LPTF', ft='c', fcol=WHT, fin=OLD, seed=1969)

# Bound (1996): the poster's white, its black heavy BOUND lifted, Violet and Corky tied together
std('bound-1996', ('grad', [(0, (246, 244, 240)), (.6, (220, 216, 210)), (1, (140, 136, 130))]), (20, 18, 18),
    L((0.062, 0.745, 0.942, 0.93), 120, (20, 18, 18), mode='dark'),
    photo=ph(0.5, 0.3, 0.72, 1.3), pb=(20, 18, 18), lg=(20, 18, 18), lw=.6, order='LPTF', ft='b', vbox=(20, 18, 18),
    fcol=(20, 18, 18), fin=RENTAL, seed=1996)

# Stalker (1979): an old tape, the Zone's grey-green dunes, the white heavy STALKER lifted off the poster, the Stalker in the Room
std('stalker-1979', ('grad', [(0, (150, 170, 150)), (.6, (80, 96, 80)), (1, (20, 26, 20))]), WHT,
    L((0.177, 0.111, 0.837, 0.196), 100, WHT, mode='light'),
    photo=ph(0.45, 0.45, 0.75, 0.8), pb=WHT, lg=WHT, lw=.6, order='LTPSF', ft='a', fcol=(220, 226, 220), fin=OLD, seed=1979,
    stick=PRC(['$3.99', 'SCI-FI']))

# The Gold Rush (1925): an old tape, the cabin's brown gloom, the gold THE GOLD RUSH lifted off the poster, the Tramp in his hut
std('the-gold-rush-1925', ('grad', [(0, (130, 100, 50)), (.6, (70, 50, 24)), (1, (20, 14, 6))]), (246, 206, 60),
    L([(0.585, 0.304, 0.808, 0.362), (0.49, 0.361, 0.896, 0.441), (0.5, 0.443, 0.891, 0.52)], 80, (248, 210, 64), mode='key', key=(245, 200, 70), t=(70, 150), gapf=.3),
    photo=ph(0.25, 0.15, 0.6, 0.5), pb=(248, 210, 64), studio=['CHARLES CHAPLIN', 'PRODUCTIONS'], scol=(248, 210, 64),
    order='lPTCF', credit=['CHARLES CHAPLIN'], ccol=WHT, ft='d', fcol=(230, 210, 180), fin=OLD, seed=1925)

# Modern Times (1936): an old tape, the poster's white, its black MODERN TIMES lifted, the Tramp with the cogs for eyes
std('modern-times-1936', ('grad', [(0, (246, 246, 244)), (.6, (222, 220, 216)), (1, (150, 146, 140))]), (20, 18, 18),
    L((0.258, 0.929, 0.74, 0.962), 76, (20, 18, 18), mode='dark'),
    photo=ph(0.5, 0.5, 0.825, 1.15), pb=(20, 18, 18), studio=['CHARLES CHAPLIN', 'PRODUCTIONS'], scol=(20, 18, 18),
    order='lPTCF', credit=['CHARLES CHAPLIN'], ccol=(20, 18, 18), ft='a', fcol=(20, 18, 18), fin=OLD, seed=1936)

# The Passion of Joan of Arc (1928): an old tape, the poster's grey, its spaced THE PASSION OF JOAN OF ARC lifted, Joan in her crown of rope
std('the-passion-of-joan-of-arc-1928', ('grad', [(0, (60, 60, 60)), (.6, (20, 20, 20)), (1, (4, 4, 4))]), (220, 216, 206),
    [L((0.1, 0.84, 0.9, 0.888), 36, (190, 188, 182), mode='key', key=(130, 130, 130), t=(30, 70), speck=0), L((0.18, 0.888, 0.82, 0.95), 70, (222, 218, 208), mode='light')],
    tgap=8, photo=ph(0.55, 0.3, 0.75, 0.6), pb=(222, 218, 208), studio=['SOCIÉTÉ GÉNÉRALE', 'DES FILMS'], scol=(222, 218, 208),
    order='lPTCF', credit=['A CARL TH. DREYER', 'FILM'], ccol=(222, 218, 208), ft='b', fcol=(200, 196, 190), fin=OLD, seed=1928)

# The Kid (1921): an old tape, the slum wall's grey, white brushed capitals (typeset: on the poster THE KID is painted letter above letter down the wall, so a lift would come out stacked sideways), the Tramp and the Kid
std('the-kid-1921', ('grad', [(0, (110, 110, 108)), (.6, (50, 50, 48)), (1, (14, 14, 14))]), WHT,
    T('THE KID', 'bonb', 120, WHT, rough=.8),
    photo=ph(0.25, 0.45, 0.6, 0.75), pb=WHT, studio=['CHARLES CHAPLIN', 'PRODUCTIONS'], scol=WHT, order='lPTCSF',
    credit=['CHARLES CHAPLIN', 'JACKIE COOGAN'], ccol=WHT, ft='e', fcol=(210, 210, 206), fin=OLD, seed=1921,
    stick=PRC(['$0.99', 'COMEDY']))

# The Circus (1928): an old tape, the poster's circus cream, its blue CIRCUS cut off it (its small thE is too faint to cut, so THE is typeset), the Tramp and the lion
std('the-circus-1928', ('grad', [(0, (240, 180, 60)), (.6, (210, 110, 40)), (1, (110, 40, 20))]), (190, 30, 30),
    [T('THE', 'bonb', 40, (30, 40, 120)), LC([(0.44, 0.145, 0.92, 0.215)], 92, cuts=[key_cut(lambda a: (a[..., 2] > a[..., 0] + .12) & (_lum(a) < .55))])],
    photo=ph(0.6, 0.55, 0.75, 1.25), pb=(30, 40, 120), studio=['CHARLES CHAPLIN', 'PRODUCTIONS'], scol=(30, 40, 120),
    order='lPTCF', credit=['CHARLES CHAPLIN'], ccol=(30, 40, 120), ft='a', fcol=(40, 20, 10), fin=OLD, seed=1928)

# The General (1926): an old tape, the poster's pale sky, its black script The and red GENERAL cut off it, Buster on the engine
std('the-general-1926', ('grad', [(0, (190, 214, 220)), (.6, (150, 180, 190)), (1, (70, 90, 100))]), (210, 40, 50),
    LC([(0.117, 0.6, 0.924, 0.895)], 150, cuts=[key_cut(lambda a: ((a[..., 0] > .6) & (a[..., 1] < .35)) | (_lum(a) < .25))]),
    tgap=4, photo=ph(0.4, 0.3, 0.5, 1.6), pb=(214, 42, 52), studio=['BUSTER KEATON', 'PRODUCTIONS'], scol=(20, 20, 30),
    order='lPTCF', credit=['BUSTER KEATON'], ccol=(20, 20, 30), ft='b', fcol=(20, 20, 30), fin=OLD, seed=1926)

# Rang De Basanti: the sky's blue and white, the poster's saffron Basanti cut off it (its white Rang De is lost in the clouds, so it is typeset), the friends leaping
std('rang-de-basanti-2006', ('grad', [(0, (150, 180, 210)), (.6, (90, 110, 120)), (1, (20, 30, 20))]), WHT,
    [T('Rang De', 'cho', 60, WHT, outline=((40, 40, 60), 1.4)), LC([(0.095, 0.1, 0.954, 0.204)], 120, cuts=[key_cut(lambda a: (a[..., 0] > .7) & (a[..., 1] > .45) & (a[..., 2] < .4))])],
    photo=ph(0.5, 0.65, 1.0, 0.45), pb=(246, 170, 40), lg=WHT, lw=.6, order='LPgTF', ft='c', vbox=(246, 170, 40),
    vink=(90, 110, 120), fcol=WHT, fin=WORN, seed=2006)

# Hamilton: the poster's gold, its white wide serif HAMILTON lifted (black keyline added: the poster sets it across the star), Hamilton on the star
std('hamilton-2025', ('grad', [(0, (236, 180, 60)), (.6, (210, 150, 40)), (1, (120, 80, 20))]), WHT,
    L((0.032, 0.546, 0.967, 0.616), 80, WHT, mode='light', outline=((20, 18, 16), 1.6)),
    photo=ph(0.5, 0.27, 0.5, 1.4), pb=(20, 18, 16), lg=(20, 18, 16), lw=.6, order='LTPF', ft='b', vbox=(20, 18, 16),
    fcol=(20, 18, 16), fin=MINT)

# Ben-Hur (1959): an old 2-tape box, the poster's ochre, carved stone capitals (typeset: the poster's BEN-HUR is a carved monument in perspective, lit like the temple and chariots around it, so a cut takes them too), the chariot race
std('ben-hur-1959', ('grad', [(0, (240, 190, 70)), (.6, (210, 150, 40)), (1, (110, 70, 20))]), (60, 56, 56),
    T('BEN-HUR', 'bonb', 160, (230, 226, 220), outline=((50, 40, 30), 2.4), shadow=((60, 40, 20), 5, 5)),
    photo=ph(0.5, 0.72, 1.0, 1.0), pb=(50, 40, 30), lg=(50, 40, 30), lw=.5, order='LPTSF', tgap=10,
    stick=TWOST((50, 40, 30), (240, 190, 70)), ft='a', vbox=(50, 40, 30), fcol=(50, 40, 30), fin=OLD, seed=1959, **TWO)

# Dangal: the Haryana dust, the poster's white weathered DANGAL lifted, Mahavir and his girls
std('dangal-2016', ('grad', [(0, (190, 160, 120)), (.6, (110, 80, 50)), (1, (30, 20, 12))]), WHT,
    L((0.05, 0.78, 0.94, 0.94), 110, WHT, mode='key', key=(238, 232, 215), t=(30, 70)),
    photo=ph(0.5, 0.35, 1.0, 0.65), pb=WHT, lg=WHT, lw=.6, order='LPTSF', ft='d', vbox=WHT, vink=(110, 80, 50),
    fcol=(240, 226, 210), fin=SLIP, stick=RWD(fill=(250, 226, 60)))

# Grindhouse (2007): a 2-tape box, the poster's torn cream, its red GRINDHOUSE lifted (the two titles typeset under it: they are small and tilted on the poster), the double bill
std('grindhouse-2007', ('grad', [(0, (230, 220, 190)), (.6, (200, 180, 150)), (1, (120, 90, 60))]), (190, 30, 30),
    [L((0.073, 0.078, 0.922, 0.173), 150, (196, 32, 32), mode='key', key=(200, 30, 30), t=(70, 150)), T('PLANET TERROR  ·  DEATH PROOF', 'hcnb', 40, (20, 18, 16), track=.08)],
    photo=ph(0.5, 0.5, 1.0, 0.85), pb=(196, 32, 32), lg=(20, 18, 16), lw=.5, order='LPTSF', tgap=10,
    stick=TWOST((196, 32, 32), WHT), ft='a', vbox=(196, 32, 32), fcol=(20, 18, 16), fin=RENTAL, seed=2007, **TWO)

# Witness (1985): a real rental, black, the poster's red heavy WITNESS lifted, John Book
std('witness-1985', ('grad', [(0, (60, 40, 30)), (.6, (20, 14, 10)), (1, (4, 4, 4))]), (220, 50, 30),
    L((0.081, 0.793, 0.924, 0.908), 100, (224, 54, 32), mode='key', key=(230, 45, 20), t=(70, 150)),
    photo=ph(0.5, 0.2, 0.675, 0.9), pb=(224, 54, 32), lg=WHT, lw=.6, order='LPTF', ft='b', vbox=(224, 54, 32),
    fcol=(210, 200, 196), fin=RENTAL, seed=1985)

# Anand (1971): the poster's orange, its blue curly Anand with the white keyline cut off it, Rajesh Khanna smiling
std('anand-1971', ('solid', (240, 90, 20)), (30, 50, 170),
    LC([(0.101, 0.092, 0.926, 0.254)], 120, cuts=[key_cut(lambda a: ((a[..., 2] > .45) & (a[..., 0] < .35)) | (_lum(a) > .85))]),
    photo=ph(0.5, 0.62, 0.75, 1.05), pb=(30, 50, 176), studio=['RUPAM CHITRA'], scol=(30, 50, 176), order='lPTF', ft='e',
    fcol=(30, 30, 40), fin=OLD, seed=1971)

# Hachi: A Dog's Tale: the garden's green, the white HACHI / A DOG'S TALE lifted off the poster, Parker and Hachi
std('hachi-a-dog-s-tale-2009', ('grad', [(0, (90, 130, 70)), (.6, (40, 60, 30)), (1, (10, 16, 8))]), WHT,
    L((0.33, 0.315, 0.96, 0.4), 110, WHT, mode='key', key=(250, 250, 250), t=(25, 60)),
    tgap=6, photo=ph(0.68, 0.7, 0.675, 1.2), pb=WHT, lg=WHT, lw=.6, order='LPTF', ft='a', vbox=WHT, vink=(40, 60, 30),
    fcol=(220, 230, 210), fin=SLIP, seed=2009)

# Come and See (1985): an old tape, the marsh's grey-green, the poster's pale blue COME AND SEE lifted, Flyora's face
std('come-and-see-1985', ('grad', [(0, (150, 190, 210)), (.5, (80, 90, 70)), (1, (20, 24, 18))]), (190, 214, 214),
    L((0.133, 0.874, 0.86, 0.918), 84, (196, 220, 220), mode='key', key=(150, 190, 200), t=(50, 110), outline=((30, 40, 40), 1.2)),
    photo=ph(0.5, 0.32, 0.75, 1.7), pb=(196, 220, 220), lg=WHT, lw=.6, order='LTPCSF', credit=['AN ELEM KLIMOV', 'FILM'],
    ccol=WHT, ft='b', fcol=(220, 226, 220), fin=OLD, seed=1985, stick=PRC(['$2.99', 'DRAMA']))

# The Bandit (1996): the night's black and the fireworks, the white spaced THE BANDIT lifted off the poster, Baran
std('the-bandit-1996', ('grad', [(0, (60, 40, 30)), (.6, (20, 14, 10)), (1, (4, 4, 4))]), WHT,
    [L((0.398, 0.753, 0.597, 0.784), 30, WHT, mode='light', speck=0), L((0.148, 0.809, 0.851, 0.856), 76, WHT, mode='light')],
    tgap=8, photo=ph(0.5, 0.38, 0.675, 1.1), pb=WHT, studio=['ARTCAM', 'INTERNATIONAL'], scol=WHT, order='lPTF', ft='c',
    vbox=WHT, vink=(20, 14, 10), fcol=(210, 200, 196), fin=WORN, seed=1996)

# Shithouse: the poster's red-orange, its cream heavy S#!% HOUSE lifted, Alex and Maggie
std('shithouse-2020', ('grad', [(0, (230, 100, 50)), (.6, (190, 60, 40)), (1, (80, 20, 14))]), (250, 232, 200),
    L([(0.035, 0.061, 0.963, 0.304), (0.035, 0.318, 0.959, 0.522)], 92, (252, 234, 204), mode='key', key=(250, 235, 210), t=(40, 90), gapf=.25),
    photo=ph(0.55, 0.75, 0.66, 0.9), pb=(252, 234, 204), studio=['CMR PRODUCTIONS'], scol=(252, 234, 204), order='lPTCF',
    credit=['A COOPER RAIFF', 'FILM'], ccol=(252, 234, 204), ft='b', vbox=(252, 234, 204), vink=(190, 60, 40),
    fcol=(252, 234, 204), fin=MINT)

# Kajillionaire: the poster's pale pink, its black spaced KAJILLIONAIRE lifted, Old Dolio in the collage
std('kajillionaire-2020', ('grad', [(0, (246, 220, 214)), (.6, (236, 200, 196)), (1, (190, 150, 146))]), (30, 28, 28),
    L((0.104, 0.06, 0.902, 0.121), 70, (30, 28, 28), mode='dark'),
    photo=ph(0.5, 0.45, 0.675, 1.15), pb=(30, 28, 28), lg=(30, 28, 28), lw=.6, order='LPTSF', ft='a', vbox=(30, 28, 28),
    fcol=(30, 28, 28), fin=MINT, stick=RWD(fill=(236, 122, 40), ink=(20, 16, 12)))

# The Firm (1993): a real rental, black, the white serif THE FIRM lifted off the poster, Mitch's face
std('the-firm-1993', ('grad', [(0, (60, 60, 70)), (.6, (18, 18, 22)), (1, (4, 4, 6))]), WHT,
    [L((0.136, 0.655, 0.351, 0.71), 40, WHT, mode='light'), L((0.067, 0.709, 0.418, 0.796), 120, WHT, mode='light')],
    tgap=6, photo=ph(0.55, 0.3, 0.75, 0.6), pb=WHT, lg=WHT, lw=.6, order='L-PTF', ft='b', vbox=WHT, vink=(18, 18, 22),
    fcol=(200, 200, 206), fin=RENTAL, seed=1993)

# Borat Subsequent Moviefilm: the White House lawn, the poster's yellow Cyrillic-style BORAT SUBSEQUENT MOVIEFILM lifted, Borat and Tutar
std('borat-subsequent-moviefilm-delivery-of-prodigious-bribe-to-american-regime-for-make-benefit-once-glorious-nation-of-kazakhstan-2020', ('grad', [(0, (120, 170, 200)), (.5, (80, 130, 60)), (1, (20, 40, 14))]), (240, 200, 30),
    [L((0.168, 0.645, 0.87, 0.812), 140, (242, 204, 34), mode='key', key=(220, 190, 40), t=(60, 130), outline=((60, 50, 10), 1.6)), L((0.205, 0.81, 0.76, 0.915), 70, (242, 204, 34), mode='key', key=(220, 190, 40), t=(60, 130), outline=((60, 50, 10), 1.6))],
    tgap=8, photo=ph(0.38, 0.3, 0.675, 0.75), pb=(242, 204, 34), studio=['AMAZON STUDIOS'], scol=WHT, order='lPTF', ft='e',
    vbox=(242, 204, 34), vink=(20, 40, 14), fcol=WHT, fin=MINT)

# Holiday (2018): the sea's pale teal, the poster's magenta spaced HOLIDAY lifted, Sascha on the yacht
std('holiday-2018', ('grad', [(0, (220, 240, 236)), (.6, (150, 210, 210)), (1, (60, 120, 130))]), (220, 30, 190),
    L((0.057, 0.051, 0.942, 0.138), 90, (224, 34, 196), mode='key', key=(225, 30, 200), t=(70, 150)),
    photo=ph(0.5, 0.62, 0.675, 1.25), pb=(224, 34, 196), lg=(30, 30, 30), lw=.6, order='LTPCF',
    credit=['AN ISABELLA EKLÖF', 'FILM'], ccol=(30, 30, 30), ft='a', vbox=(224, 34, 196), fcol=(30, 30, 30), fin=MINT)

# Quiz: the studio's confetti dark, yellow heavy capitals (typeset: on the poster the I runs into a bright patch of shirt and confetti, and every lift lost it), Charles with his head in his hands
std('quiz-2020', ('grad', [(0, (40, 90, 110)), (.6, (16, 34, 44)), (1, (4, 10, 14))]), (246, 200, 40),
    T('QUIZ', 'intbk', 130, (248, 204, 44)),
    photo=ph(0.55, 0.35, 0.825, 1.6), pb=(248, 204, 44), lg=WHT, lw=.6, order='LPTCSF', credit=['THE COMPLETE', 'SERIES'],
    ccol=(248, 204, 44), ft='b', vbox=(248, 204, 44), vink=(16, 34, 44), fcol=(196, 210, 214), fin=MINT, stick=RWD())

# You Were Never Really Here: the bokeh's amber, white spaced capitals (typeset: on the poster the lettering glows into the lit dress behind it, and the E's of NEVER are lost in a lift), Joe and Nina
std('you-were-never-really-here-2017', ('grad', [(0, (180, 80, 30)), (.5, (80, 40, 20)), (1, (20, 30, 20))]), WHT,
    T('YOU WERE NEVER REALLY HERE', 'hcnb', 60, WHT, track=.25),
    photo=ph(0.5, 0.2, 0.675, 0.45), pb=WHT, lg=WHT, lw=.6, order='LPTF', ft='c', vbox=WHT, vink=(80, 40, 20),
    fcol=(230, 210, 196), fin=SLIP)

# The Fresh Prince of Bel-Air Reunion: the poster's cream, green capitals with the pink graffiti glow (typeset: the poster's logo is a tall stacked block whose words overlap, so it shrinks to a smudge across a spine and can't be split into lines)
std('the-fresh-prince-of-bel-air-reunion-2020', ('grad', [(0, (200, 196, 190)), (.6, (120, 116, 110)), (1, (30, 28, 26))]), (120, 240, 60),
    [TT([('Fresh', (130, 246, 70)), ('Prince', (130, 246, 70))], 'intbki', 76, sp=.15, outline=((240, 80, 200), 2.4)), T('of Bel-Air  REUNION', 'herbi', 34, (40, 220, 220), outline=((40, 20, 60), 1.2))],
    tgap=8, photo=ph(0.5, 0.8, 1.0, 1.4), pb=(240, 80, 200), lg=(30, 28, 26), lw=.6, order='LPTF', ft='b', vbox=(240, 80, 200),
    fcol=WHT, fin=MINT)


# =====================================================================================
# the 2017 shelf (films-2017.json).  Same approach as 2019-2021: titles mostly typeset (each
# comment says so), credits and typed labels from IMDb (17 Nov 2026).  Finding Dory (Pixar) is a clamshell;
# Rogue One (Lucasfilm) is a slipcase like the Marvel films.
# =====================================================================================

# Elle: black, the cream distressed capitals, Michèle at the edge of the frame
std('elle-2016', ('grad', [(0, (50, 46, 44)), (.6, (18, 16, 16)), (1, (4, 4, 4))]), (236, 226, 210),
    L((0.5, 0.225, 0.93, 0.405), 130, (238, 228, 212), mode='light', speck=.02),
    photo=ph(0.15, 0.1, 0.5, 0.6), pb=(200, 40, 40), lg=WHT, lw=.6, order='LPTF', ft='b', vbox=(200, 40, 40),
    fcol=(200, 196, 190), fin=SLIP)

# The Night Of: the city at night from above, white spaced capitals, the streets
std('the-night-of-2016', ('grad', [(0, (50, 56, 54)), (.6, (16, 20, 18)), (1, (4, 6, 6))]), WHT,
    L((0.06, 0.56, 0.96, 0.615), 64, WHT, mode='light'),
    photo=ph(0.5, 0.3, 0.9, 0.75), pb=WHT, lg=WHT, lw=.6, order='LPTCSF', credit=['THE COMPLETE', 'SERIES'], ccol=WHT, ft='e',
    vbox=WHT, vink=(16, 20, 18), fcol=(190, 200, 196), fin=MINT,
    stick=BAR('12 0170', top='CRIME', fill=(232, 228, 214), ink=(40, 40, 44)))

# Alone in the Wilderness (2004): Twin Lakes' mountains, the white serif lettering, Dick by his cabin (no logo file: its company in type)
std('alone-in-the-wilderness-2004', ('grad', [(0, (110, 150, 200)), (.5, (60, 90, 60)), (1, (20, 30, 16))]), WHT,
    L([(0.34, 0.02, 0.89, 0.115), (0.47, 0.115, 0.67, 0.165), (0.09, 0.155, 0.955, 0.25)], 66, WHT, mode='key', key=(252, 252, 252), t=(15, 45), speck=.03),
    photo=ph(0.55, 0.7, 0.75, 1.25), pb=WHT, studio=['BOB SWERER', 'PRODUCTIONS'], scol=WHT, order='lPTCF',
    credit=['DICK PROENNEKE'], ccol=WHT, ft='a', vbox=WHT, vink=(60, 90, 60), fcol=(220, 230, 214), fin=WORN, seed=2004)

# Weiner: the tabloid grey, the red heavy capitals, Anthony on the street
std('weiner-2016', ('grad', [(0, (220, 220, 218)), (.6, (170, 170, 168)), (1, (80, 80, 78))]), (220, 40, 40),
    L((0.08, 0.82, 0.97, 0.92), 110, (222, 42, 42), mode='key', key=(228, 60, 60), t=(70, 150)),
    photo=ph(0.5, 0.22, 0.675, 1.6), pb=(222, 42, 42), lg=(30, 30, 30), lw=.6, order='LTPCF', credit=['A DOCUMENTARY'],
    ccol=(30, 30, 30), ft='b', vbox=(222, 42, 42), fcol=WHT, fin=MINT)

# Finding Dory: a Pixar clamshell.  Ocean blue, the poster's white FINDING DORY cut off it, Dory in the diamond
disney('finding-dory-2016', ('grad', [(0, (40, 140, 220)), (.5, (20, 80, 170)), (1, (6, 30, 80))]), fin=dict(CLAM, vivid=.25),
       title=LC([(0.2, 0.32, 0.82, 0.46)], 150, cuts=[key_cut(lambda a: (_lum(a) > .78) & (_sat(a) < .25))]),
       face=ph(.55, .53, .2, 1.4), lcol=WHT)

# Hunt for the Wilderpeople: the bush green, the white antler lettering, Ricky and Hec
std('hunt-for-the-wilderpeople-2016', ('grad', [(0, (110, 160, 120)), (.6, (50, 80, 50)), (1, (14, 24, 14))]), WHT,
    L((0.0, 0.875, 1.0, 0.99), 76, WHT, mode='light'),
    photo=ph(0.6, 0.3, 0.75, 0.45), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['A TAIKA WAITITI', 'FILM'], ccol=WHT, ft='c',
    vbox=WHT, vink=(50, 80, 50), fcol=(220, 230, 214), fin=MINT)

# True Story: black and white, the yellow stencil capitals, Christian and Michael
std('true-story-2015', ('grad', [(0, (70, 70, 70)), (.6, (24, 24, 24)), (1, (6, 6, 6))]), (240, 200, 40),
    L((0.0, 0.81, 0.99, 0.935), 96, (242, 204, 44), mode='key', key=(236, 196, 40), t=(70, 150)),
    photo=ph(0.5, 0.35, 0.8, 1.4), pb=(242, 204, 44), lg=WHT, lw=.6, order='LPTCSF', credit=['JONAH HILL', 'JAMES FRANCO'],
    ccol=WHT, ft='b', vbox=(242, 204, 44), vink=(24, 24, 24), fcol=(200, 200, 200), fin=SLIP,
    stick=BAR('19 9361', top='CRIME', fill=(250, 214, 60), ink=(30, 24, 20)))

# Sour Grapes: the poster's art-deco bottles, cream and wine red, the red-on-cream SOUR GRAPES (no logo file: its company in type)
std('sour-grapes-2016', ('grad', [(0, (240, 220, 190)), (.5, (200, 120, 90)), (1, (60, 20, 20))]), (190, 40, 30),
    L([(0.12, 0.41, 0.48, 0.505), (0.13, 0.515, 0.49, 0.6)], 76, (194, 44, 32), mode='key', key=(200, 50, 40), t=(110, 190)),
    photo=ph(0.5, 0.12, 0.7, 0.75), pb=(194, 44, 32), studio=['METFILM', 'PRODUCTION'], scol=(60, 30, 20), order='lPTCF',
    credit=['A DOCUMENTARY'], ccol=WHT, ft='a', vbox=(194, 44, 32), fcol=WHT, fin=MINT)

# Manchester by the Sea: the harbour's winter blue, the slate thin capitals, Lee and Randi
std('manchester-by-the-sea-2016', ('grad', [(0, (210, 226, 236)), (.6, (170, 190, 204)), (1, (100, 116, 130))]), (50, 70, 90),
    [L((0.1, 0.09, 0.9, 0.175), 64, (52, 72, 92), mode='dark'), L((0.38, 0.17, 0.91, 0.245), 34, (52, 72, 92), mode='dark')],
    tgap=6, photo=ph(0.5, 0.65, 0.9, 0.65), pb=(52, 72, 92), lg=(52, 72, 92), lw=.6, order='LPTF', ft='d', vbox=(52, 72, 92),
    fcol=(40, 50, 60), fin=MINT)

# Moonlight: the poster's blue and violet, thin white glowing capitals, the three faces as one
std('moonlight-2016', ('grad', [(0, (60, 120, 200)), (.5, (110, 70, 170)), (1, (20, 20, 50))]), WHT,
    L((0.06, 0.82, 0.94, 0.91), 76, WHT, mode='light'),
    photo=ph(0.5, 0.3, 0.75, 0.85), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['A BARRY JENKINS', 'FILM'], ccol=WHT, ft='a',
    vbox=WHT, vink=(110, 70, 170), fcol=(220, 220, 240), fin=MINT, dotst=(['NEW', 'RELEASE'], (30, 30, 34), (246, 243, 234)))

# Arrival: Montana mist grey, the spaced thin capitals, Louise
std('arrival-2016', ('grad', [(0, (180, 186, 186)), (.6, (100, 106, 104)), (1, (30, 32, 30))]), WHT,
    L((0.06, 0.89, 0.96, 0.945), 76, WHT, mode='light'),
    photo=ph(0.55, 0.25, 0.6, 0.9), pb=WHT, lg=WHT, lw=.6, order='LPgTF', ft='b', vbox=WHT, vink=(100, 106, 104),
    fcol=(220, 226, 224), fin=MINT)

# The Girl on the Train: the rain-streaked window's teal, white spaced capitals, Rachel at the glass
std('the-girl-on-the-train-2016', ('grad', [(0, (60, 100, 100)), (.6, (20, 36, 36)), (1, (6, 10, 10))]), WHT,
    L((0.06, 0.565, 0.94, 0.61), 50, WHT, mode='light'),
    photo=ph(0.7, 0.2, 0.675, 1.05), pb=WHT, lg=WHT, lw=.6, order='LPTF', ft='e', vbox=WHT, vink=(20, 36, 36),
    fcol=(200, 214, 214), fin=MINT)

# Captain Fantastic: the Pacific Northwest sky, white stencil capitals, the family by the bus
std('captain-fantastic-2016', ('grad', [(0, (90, 140, 200)), (.6, (60, 80, 100)), (1, (40, 24, 20))]), WHT,
    L([(0.19, 0.105, 0.84, 0.195), (0.14, 0.195, 0.89, 0.285)], 76, WHT, mode='key', key=(250, 250, 250), t=(50, 110), grow=.2, gapf=.4),
    photo=ph(0.4, 0.7, 0.72, 1.2), pb=WHT, lg=WHT, lw=.6, order='LPTSF', ft='a', vbox=WHT, vink=(60, 80, 100),
    fcol=(220, 220, 226), fin=MINT, stick=RWD())

# The Founder: the arches' red and yellow, cream condensed capitals, Ray in his suit
std('the-founder-2016', ('solid', (210, 30, 30)), (250, 236, 210),
    L([(0.12, 0.13, 0.195, 0.18), (0.185, 0.12, 0.87, 0.25)], 96, [(250, 200, 40), (250, 236, 210)], mode='light'),
    photo=ph(0.5, 0.6, 0.6, 1.7), pb=(250, 200, 40), lg=WHT, lw=.6, order='LTPF', ft='b', vbox=(250, 200, 40),
    vink=(210, 30, 30), fcol=(250, 236, 210), fin=MINT, under=[frame((250, 200, 40), 8, 2.4)])

# Aguirre, the Wrath of God (1972): an old tape, the jungle's dark green, the yellow gothic capitals, Aguirre in his helmet
std('aguirre-the-wrath-of-god-1972', ('grad', [(0, (60, 80, 70)), (.6, (20, 30, 24)), (1, (6, 8, 6))]), (226, 220, 50),
    [L((0.28, 0.075, 0.72, 0.195), 84, (230, 224, 54), mode='key', key=(228, 214, 60), t=(70, 150)), L((0.3, 0.193, 0.71, 0.245), 36, (230, 224, 54), mode='key', key=(228, 214, 60), t=(70, 150))],
    tgap=6, photo=ph(0.3, 0.72, 0.675, 1.1), pb=(230, 224, 54), lg=WHT, lw=.6, order='LPTCF',
    credit=['KLAUS KINSKI', 'A WERNER HERZOG FILM'], ccol=(230, 224, 54), ft='c', fcol=(200, 210, 200), fin=OLD, seed=1972)

# Betting on Zero: blender white, the green heavy capitals, the cash in the jug
std('betting-on-zero-2016', ('grad', [(0, (244, 244, 240)), (.6, (220, 222, 216)), (1, (150, 160, 150))]), (30, 130, 60),
    L([(0.29, 0.812, 0.69, 0.868), (0.28, 0.865, 0.71, 0.92)], 70, (30, 132, 62), mode='light'),
    photo=ph(0.5, 0.2, 0.75, 1.3), pb=(30, 132, 62), lg=(30, 30, 30), lw=.6, order='LPTCF', credit=['A DOCUMENTARY'],
    ccol=(30, 30, 30), ft='b', vbox=(30, 132, 62), fcol=(30, 30, 30), fin=MINT)

# Paterson: the bedroom's dark blue, the white handwriting, Paterson and Laura asleep
std('paterson-2016', ('grad', [(0, (40, 50, 80)), (.6, (14, 18, 30)), (1, (4, 6, 10))]), WHT,
    L((0.24, 0.8, 0.76, 0.895), 100, WHT, mode='light'),
    photo=ph(0.55, 0.45, 0.825, 0.8), pb=WHT, lg=WHT, lw=.6, order='LPTCSF', credit=['A JIM JARMUSCH', 'FILM'], ccol=WHT, ft='a',
    vbox=WHT, vink=(14, 18, 30), fcol=(190, 196, 214), fin=MINT,
    stick=flow(dot, 70, ['STAFF', 'PICK'], (60, 150, 80), (246, 243, 234), d=62))

# Hacksaw Ridge: the smoke's grey-white, dark spaced capitals, Desmond carrying a man
std('hacksaw-ridge-2016', ('grad', [(0, (226, 228, 224)), (.6, (196, 200, 194)), (1, (130, 136, 130))]), (40, 44, 40),
    L([(0.28, 0.445, 0.71, 0.505), (0.36, 0.515, 0.64, 0.58)], 64, (40, 44, 40), mode='light', grow=.08),
    photo=ph(0.55, 0.18, 0.675, 0.5), pb=(40, 44, 40), lg=(40, 44, 40), lw=.6, order='LPTF', ft='d', vbox=WHT, vink=(40, 44, 40),
    fcol=WHT, fin=SLIP)

# Eating You Alive: the prescription-pad grey, black and white heavy capitals, the fork in the O (no logo file: its company in type)
std('eating-you-alive-2016', ('grad', [(0, (200, 204, 204)), (.6, (150, 156, 156)), (1, (60, 120, 50))]), (20, 20, 20),
    L([(0.14, 0.045, 0.85, 0.215), (0.19, 0.215, 0.86, 0.415), (0.13, 0.44, 0.9, 0.66)], 92, [(20, 20, 20), WHT, (20, 20, 20)], mode=['key', 'light', 'key'], key=(25, 25, 25), t=(60, 130)),
    photo=ph(0.12, 0.89, 0.2, 1.15), pb=(20, 20, 20), studio=['SMALLBOX', 'ENTERTAINMENT'], scol=(20, 20, 20), order='lPTCF',
    credit=['A DOCUMENTARY'], ccol=WHT, ft='a', vbox=(20, 20, 20), fcol=WHT, fin=MINT)

# Wonder Woman: the Themysciran sunset orange, white spaced capitals, Diana with her sword
std('wonder-woman-2017', ('grad', [(0, (240, 170, 70)), (.5, (200, 90, 40)), (1, (60, 20, 14))]), WHT,
    L((0.1, 0.76, 0.92, 0.83), 66, WHT, mode='light'),
    photo=ph(0.5, 0.45, 0.675, 0.6), pb=(230, 190, 90), lg=WHT, lw=.6, order='LPTSF', ft='b', vbox=(230, 190, 90),
    vink=(200, 90, 40), fcol=WHT, fin=SLIP, stick=RWD(fill=(250, 200, 220), ink=(110, 20, 60)))

# The Bad Kids: black, the photo-filled THE BAD KIDS cut off the poster in its own colours (no picture: the poster is all title) (no logo file: the label in type)
std('the-bad-kids-2016', ('grad', [(0, (40, 40, 44)), (.6, (14, 14, 16)), (1, (4, 4, 4))]), (220, 60, 70),
    LC([(0.02, 0.15, 0.98, 0.48), (0.02, 0.48, 0.98, 0.81)], 150, gapf=.12, cuts=[fill_cut(), fill_cut()]),
    studio=['LOW KEY PICTURES'], scol=WHT, order='lTCF', credit=['A DOCUMENTARY'], ccol=WHT, ft='e', vbox=WHT, vink=(14, 14, 16),
    fcol=(190, 190, 196), fin=MINT)

# Rogue One: A Star Wars Story (Lucasfilm, a slipcase like the Marvel films): Scarif blue-grey, the framed ROGUE ONE / A STAR WARS STORY logo lifted off the poster (copper there, cream here), Jyn
std('rogue-one-a-star-wars-story-2016', ('grad', [(0, (120, 150, 160)), (.6, (40, 56, 66)), (1, (10, 14, 18))]), (230, 220, 200),
    L((0.225, 0.728, 0.775, 0.803), 120, (232, 222, 202), mode='key', key=(123, 76, 51), t=(100, 170), speck=0),
    tgap=8, photo=ph(0.48, 0.2, 0.6, 1.25), pb=(232, 222, 202), lg=WHT, lw=.6, order='LTPF', ft='a', vbox=(232, 222, 202),
    vink=(40, 56, 66), fcol=(200, 210, 214), fin=SLIP)

# Jim & Andy: The Great Beyond: the poster's beige, white heavy capitals, Jim upside down
std('jim-andy-the-great-beyond-featuring-a-very-special-contractually-obligated-mention-of-tony-clifton-2017', ('grad', [(0, (220, 200, 170)), (.6, (190, 160, 130)), (1, (110, 80, 60))]), WHT,
    [L((0.16, 0.755, 0.84, 0.84), 84, WHT, mode='light', outline=((90, 60, 40), 1.4)), L((0.34, 0.84, 0.66, 0.875), 26, (60, 40, 30), mode='light')],
    tgap=8, photo=ph(0.5, 0.35, 0.6, 1.6), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['A DOCUMENTARY'], ccol=(60, 40, 30),
    ft='b', vbox=WHT, vink=(110, 80, 60), fcol=WHT, fin=MINT)

# Cameraperson: black, the cream condensed capitals, the road through the trees
std('cameraperson-2016', ('grad', [(0, (40, 44, 36)), (.6, (14, 16, 12)), (1, (4, 4, 4))]), (230, 226, 210),
    L((0.15, 0.745, 0.85, 0.845), 84, (232, 228, 212), mode='light'),
    photo=ph(0.5, 0.45, 0.825, 0.45), pb=(232, 228, 212), lg=WHT, lw=.6, order='L-PTF', ft='c', vbox=(232, 228, 212),
    vink=(14, 16, 12), fcol=(190, 196, 186), fin=MINT, dotst=(['DOCUMENTARY'], (200, 40, 40), (246, 243, 234)))

# Logan Lucky: the poster's cream and the race-car yellow, the yellow-over-red italic capitals (keyed off the cream), the Logans on the car
std('logan-lucky-2017', ('grad', [(0, (236, 232, 220)), (.6, (220, 214, 196)), (1, (160, 150, 120))]), (210, 30, 30),
    L((0.07, 0.807, 0.95, 0.885), 90, (214, 32, 32), mode='nkey', key=(228, 224, 210), t=(25, 70), grad=[(0, (244, 186, 30)), (.5, (244, 186, 30)), (.52, (226, 32, 26)), (1, (226, 32, 26))]),
    photo=ph(0.5, 0.35, 0.8, 1.4), pb=(214, 32, 32), lg=(30, 30, 30), lw=.6, order='LPTF', ft='b', vbox=(214, 32, 32),
    fcol=(30, 30, 30), fin=MINT)


# =====================================================================================
# the 2018 shelf (films-2018.json).  Same approach as 2017.  Coco, Incredibles 2 and the short Bao
# (Pixar) are clamshells; The Last Jedi (Lucasfilm) and the Marvel films are slipcases.
# =====================================================================================

# Tokyo Idols: Akihabara pink and neon, the pink TOKYO IDOLS cut off the poster in its own pink-to-orange (the idol stands in front of the O, so it keeps her outline), the idol on stage
std('tokyo-idols-2017', ('grad', [(0, (230, 80, 170)), (.5, (120, 60, 160)), (1, (30, 30, 80))]), (250, 110, 190),
    LC([(0.06, 0.13, 0.94, 0.272), (0.08, 0.29, 0.86, 0.43)], 100, outline=(WHT, 1.6), cuts=[key_cut(lambda a: (_sat(a) > .5) & (_lum(a) > .35) & (a[..., 0] > .8))] * 2),
    photo=ph(0.5, 0.67, 0.6, 1.1), pb=(250, 230, 60), lg=WHT, lw=.6, order='LPTCF', credit=['A DOCUMENTARY'], ccol=WHT, ft='e',
    vbox=(250, 230, 60), vink=(120, 60, 160), fcol=WHT, fin=MINT)

# The Florida Project: the motel sky's teal, the white script, Moonee running
std('the-florida-project-2017', ('grad', [(0, (90, 180, 190)), (.6, (60, 140, 160)), (1, (200, 150, 180))]), WHT,
    [L((0.17, 0.25, 0.8, 0.475), 120, WHT, mode='key', key=(250, 250, 250), t=(25, 60)), L((0.19, 0.465, 0.85, 0.635), 100, WHT, mode='key', key=(250, 250, 250), t=(25, 60))],
    tgap=4, photo=ph(0.6, 0.86, 0.5, 0.9), pb=(240, 120, 180), lg=WHT, lw=.6, order='LPTCSF', credit=['A SEAN BAKER', 'FILM'],
    ccol=WHT, ft='a', vbox=(240, 120, 180), fcol=WHT, fin=MINT,
    stick=BAR('12 0180', top='DRAMA', fill=(250, 214, 60), ink=(30, 24, 20)))

# Coco: a Pixar clamshell.  The Land of the Dead's violet, the poster's papel-picado COCO cut off it, Dante in the diamond
disney('coco-2017', ('grad', [(0, (90, 60, 140)), (.5, (50, 30, 90)), (1, (20, 14, 40))]), fin=dict(CLAM, vivid=.25),
       title=LC([(0.14, 0.8, 0.86, 0.9)], 150, cuts=[key_cut(lambda a: (_sat(a) > .45) & (_lum(a) > .3))]),
       face=ph(.73, .32, .2, 1.4), lcol=WHT)

# Darkest Hour: black, the white heavy condensed capitals, Churchill with his cigar
std('darkest-hour-2017', ('grad', [(0, (50, 50, 50)), (.6, (16, 16, 16)), (1, (4, 4, 4))]), WHT,
    L((0.13, 0.775, 0.87, 0.85), 96, WHT, mode='light'),
    photo=ph(0.42, 0.2, 0.6, 0.8), pb=WHT, lg=WHT, lw=.6, order='LPTF', ft='b', vbox=WHT, vink=(16, 16, 16),
    fcol=(200, 200, 200), fin=MINT)

# My Friend Dahmer: the poster's faded cream, the red heavy capitals, Jeff in his glasses
std('my-friend-dahmer-2017', ('grad', [(0, (236, 226, 214)), (.6, (220, 206, 190)), (1, (160, 140, 120))]), (200, 40, 40),
    L([(0.59, 0.575, 0.95, 0.612), (0.57, 0.608, 0.97, 0.68)], 92, (204, 44, 44), mode='key', key=(200, 50, 50), t=(70, 150)),
    photo=ph(0.62, 0.27, 0.5, 0.5), pb=(204, 44, 44), lg=(50, 40, 30), lw=.6, order='LTPF', ft='c', vbox=(204, 44, 44),
    fcol=(50, 40, 30), fin=MINT)

# Murder on the Orient Express (2017): the dining car's teal night, pale blue spaced capitals, Poirot
std('murder-on-the-orient-express-2017', ('grad', [(0, (40, 80, 100)), (.6, (14, 30, 40)), (1, (4, 10, 14))]), (150, 210, 230),
    [L((0.06, 0.06, 0.93, 0.14), 50, (156, 214, 234), mode='light'), L((0.06, 0.14, 0.94, 0.2), 40, (156, 214, 234), mode='light')],
    photo=ph(0.25, 0.47, 0.6, 1.15), pb=(156, 214, 234), lg=WHT, lw=.6, order='LPTF', ft='b', vbox=(156, 214, 234),
    vink=(14, 30, 40), fcol=(190, 210, 220), fin=MINT)

# Three Billboards Outside Ebbing, Missouri: the Missouri dusk, red stencil THREE BILLBOARDS, the billboards
std('three-billboards-outside-ebbing-missouri-2017', ('grad', [(0, (40, 50, 70)), (.6, (16, 20, 30)), (1, (60, 20, 14))]), (226, 70, 50),
    [L((0.29, 0.37, 0.99, 0.5), 130, (230, 74, 52), mode='light', cut=(.2, .5)), L((0.455, 0.5, 0.82, 0.66), 90, (230, 74, 52), mode='light', cut=(.2, .5), speck=0)],
    tgap=8, photo=ph(0.5, 0.87, 0.9, 0.5), pb=(230, 74, 52), lg=WHT, lw=.6, order='LPgTF', ft='a', vbox=(230, 74, 52),
    fcol=(200, 200, 210), fin=MINT, dotst=(['NEW', 'RELEASE'], (30, 30, 34), (246, 243, 234)))

# Call Me by Your Name: the poster's flat blue, the yellow handwriting, Elio and Oliver
std('call-me-by-your-name-2017', ('solid', (30, 100, 200)), (246, 220, 40),
    L((0.05, 0.09, 0.95, 0.345), 170, (248, 222, 44), mode='key', key=(232, 222, 50), t=(70, 150)),
    photo=ph(0.4, 0.8, 0.9, 0.75), pb=(248, 222, 44), lg=WHT, lw=.6, order='LPTF', ft='d', vbox=(248, 222, 44),
    vink=(30, 100, 200), fcol=WHT, fin=MINT)

# Lady Bird: the poster's white with the stained-glass border, the red blackletter, Christine
std('lady-bird-2017', ('grad', [(0, (244, 242, 236)), (.6, (226, 222, 214)), (1, (170, 160, 150))]), (176, 30, 30),
    L((0.08, 0.06, 0.9, 0.19), 100, (180, 32, 32), mode='key', key=(190, 40, 40), t=(70, 150)),
    photo=ph(0.62, 0.58, 0.6, 1.25), pb=(180, 32, 32), lg=(40, 30, 30), lw=.6, order='LPTCF', credit=['A GRETA GERWIG', 'FILM'],
    ccol=(40, 30, 30), ft='a', vbox=(180, 32, 32), fcol=(40, 30, 30), fin=MINT, under=[frame((60, 120, 180), 8, 2.0)])

# Spider-Man: Homecoming: Queens sky blue, red SPIDER-MAN and the script Homecoming, Peter crouched
std('spider-man-homecoming-2017', ('grad', [(0, (130, 180, 220)), (.5, (60, 90, 140)), (1, (20, 24, 40))]), (220, 40, 40),
    [L((0.13, 0.86, 0.78, 0.917), 80, (224, 44, 44), mode='light', outline=((20, 20, 30), 1.8)), L((0.22, 0.913, 0.71, 0.955), 40, WHT, mode='light')],
    tgap=6, photo=ph(0.35, 0.45, 0.675, 1.6), pb=(224, 44, 44), lg=WHT, lw=.6, order='LPTF', ft='b', vbox=(224, 44, 44),
    fcol=(210, 220, 236), fin=SLIP)

# I, Tonya: the rink-wall white, the pink heavy capitals, Tonya in her costume
std('i-tonya-2017', ('grad', [(0, (246, 244, 244)), (.6, (226, 222, 224)), (1, (170, 160, 166))]), (230, 40, 110),
    L((0.04, 0.095, 0.93, 0.208), 104, (232, 44, 114), mode='key', key=(230, 50, 120), t=(70, 150)),
    photo=ph(0.4, 0.45, 0.675, 0.45), pb=(232, 44, 114), lg=(30, 30, 30), lw=.6, order='LPTSF', ft='e', vbox=(232, 44, 114),
    fcol=(30, 30, 30), fin=MINT, stick=RWD())

# The Shape of Water: underwater teal, the pale serif capitals, Elisa and the creature
std('the-shape-of-water-2017', ('grad', [(0, (40, 120, 120)), (.6, (14, 50, 54)), (1, (4, 16, 18))]), (210, 230, 220),
    L((0.15, 0.827, 0.86, 0.88), 66, (214, 234, 224), mode='key', key=(195, 199, 168), t=(50, 110)),
    photo=ph(0.5, 0.45, 0.75, 1.4), pb=(214, 234, 224), lg=WHT, lw=.6, order='LTPCF', credit=['A GUILLERMO DEL TORO', 'FILM'],
    ccol=(214, 234, 224), ft='a', vbox=(214, 234, 224), vink=(14, 50, 54), fcol=(190, 210, 206), fin=MINT)

# Get Out: the poster's black and white split, its heavy capitals lifted (GET white off the black half, OUT black off the white half), Chris in the chair
std('get-out-2017', ('grad', [(0, (60, 60, 60)), (.6, (18, 18, 18)), (1, (4, 4, 4))]), WHT,
    L([(0.145, 0.105, 0.491, 0.178), (0.497, 0.105, 0.846, 0.178)], 120, WHT, mode=['key', 'dark'], key=(245, 245, 245), t=(40, 90), gapf=.12),
    photo=ph(0.45, 0.45, 0.675, 1.0), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['A JORDAN PEELE', 'FILM'], ccol=WHT, ft='b',
    vbox=WHT, vink=(18, 18, 18), fcol=(200, 200, 200), fin=MINT)

# The Keepers: the old photo's black, the cream serif, Sister Cathy
std('the-keepers-2017', ('grad', [(0, (50, 46, 40)), (.6, (18, 16, 14)), (1, (4, 4, 4))]), (240, 232, 200),
    L([(0.26, 0.035, 0.62, 0.145), (0.05, 0.14, 0.93, 0.27)], 100, (242, 234, 202), mode='key', key=(250, 250, 210), t=(22, 45)),
    photo=ph(0.48, 0.45, 0.6, 0.65), pb=(242, 234, 202), lg=WHT, lw=.6, order='LPTCF', credit=['THE COMPLETE', 'DOCUSERIES'],
    ccol=(242, 234, 202), ft='c', vbox=(242, 234, 202), vink=(18, 16, 14), fcol=(200, 196, 186), fin=MINT)

# The Imposter (2012): the arrivals hall's blue-grey, white heavy capitals, the hooded figure
std('the-imposter-2012', ('grad', [(0, (60, 80, 110)), (.6, (20, 28, 40)), (1, (4, 6, 10))]), WHT,
    L([(0.06, 0.835, 0.16, 0.865), (0.06, 0.86, 0.95, 0.955)], 92, WHT, mode='light', valign='base'),
    tgap=6, photo=ph(0.5, 0.45, 0.675, 0.85), pb=WHT, lg=WHT, lw=.6, order='LPTCSF', credit=['A BART LAYTON', 'FILM'], ccol=WHT,
    ft='b', vbox=WHT, vink=(20, 28, 40), fcol=(190, 200, 214), fin=SLIP, stick=PRC(['$1.99', 'DOCUMENTARY']))

# A Murder in the Park: black and blood red, the poster's red and white condensed capitals cut off its dark band in their own colours, Anthony's face (no logo file: its company in type)
std('a-murder-in-the-park-2015', ('grad', [(0, (60, 40, 36)), (.6, (20, 12, 10)), (1, (4, 2, 2))]), (220, 30, 30),
    LC([(0.06, 0.625, 0.94, 0.695)], 84, cuts=[key_cut(lambda a: ((_lum(a) > .68) & (_sat(a) < .22)) | ((_sat(a) > .38) & (a[..., 0] > .42) & (a[..., 0] > a[..., 1] * 1.6)))]),
    photo=ph(0.6, 0.18, 0.75, 0.9), pb=(224, 32, 32), studio=['TRANSITION', 'STUDIOS'], scol=WHT, order='lPTCF',
    credit=['A DOCUMENTARY'], ccol=WHT, ft='a', vbox=(224, 32, 32), fcol=(200, 196, 196), fin=MINT)

# Amanda Knox: her face's warm grey, white spaced capitals, her eyes
std('amanda-knox-2016', ('grad', [(0, (150, 130, 120)), (.6, (80, 66, 60)), (1, (24, 20, 18))]), WHT,
    L((0.06, 0.55, 0.95, 0.615), 66, WHT, mode='key', key=(250, 250, 250), t=(30, 80), speck=0),
    photo=ph(0.5, 0.27, 0.7, 1.05), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['A DOCUMENTARY'], ccol=WHT, ft='d', vbox=WHT,
    vink=(80, 66, 60), fcol=(230, 220, 214), fin=MINT)

# The Witness (2015): the torn newsprint white, grey spaced capitals, Kitty's portrait (no logo file: its company in type)
std('the-witness-2015', ('grad', [(0, (236, 236, 232)), (.6, (210, 210, 206)), (1, (140, 140, 136))]), (60, 60, 60),
    L([(0.21, 0.428, 0.29, 0.447), (0.21, 0.447, 0.81, 0.512)], 76, (60, 60, 60), mode='key', key=(250, 250, 250), t=(18, 40), speck=0),
    tgap=6, photo=ph(0.55, 0.24, 0.48, 1.2), pb=(60, 60, 60), studio=['FIVE MORE MINUTES', 'PRODUCTIONS'], scol=(60, 60, 60),
    order='lPTCSF', credit=['A DOCUMENTARY'], ccol=(60, 60, 60), ft='a', vbox=(60, 60, 60), fcol=(30, 30, 30), fin=MINT,
    stick=BAR('43 6944', top='DOCUMENTARY', fill=(214, 200, 168), ink=(52, 46, 40)))

# Annihilation: the Shimmer's violet-blue, white spaced capitals, Lena in the light
std('annihilation-2018', ('grad', [(0, (30, 40, 90)), (.5, (60, 50, 140)), (1, (8, 10, 24))]), WHT,
    L((0.09, 0.865, 0.91, 0.935), 66, WHT, mode='light'),
    photo=ph(0.5, 0.5, 0.6, 1.7), pb=(160, 200, 255), lg=WHT, lw=.6, order='LPTCF', credit=['AN ALEX GARLAND', 'FILM'], ccol=WHT,
    ft='b', vbox=(160, 200, 255), vink=(30, 40, 90), fcol=(200, 206, 230), fin=MINT)

# Film Stars Don't Die in Liverpool: the lamplit amber, cream wide capitals, Gloria's blonde hair
std('film-stars-don-t-die-in-liverpool-2017', ('grad', [(0, (150, 100, 50)), (.6, (60, 36, 18)), (1, (14, 8, 4))]), (246, 236, 210),
    [L((0.04, 0.255, 0.96, 0.343), 58, (248, 238, 212), mode='key', key=(234, 234, 220), t=(22, 50)), L([(0.04, 0.462, 0.96, 0.518), (0.04, 0.635, 0.96, 0.725)], 40, (248, 238, 212), mode='key', key=(234, 234, 220), t=(22, 50), speck=0, gapf=.6)],
    tgap=8, photo=ph(0.5, 0.9, 0.4, 0.85), pb=(248, 238, 212), lg=WHT, lw=.6, order='LTPF', ft='e', vbox=(248, 238, 212),
    vink=(60, 36, 18), fcol=(220, 206, 190), fin=MINT)

# Phantom Thread: the House of Woodcock's black, the pale serif capitals, Alma in the gown
std('phantom-thread-2017', ('grad', [(0, (60, 60, 60)), (.6, (20, 20, 20)), (1, (4, 4, 4))]), (230, 226, 216),
    L([(0.23, 0.78, 0.8, 0.845), (0.23, 0.84, 0.8, 0.905)], 72, (232, 228, 218), mode='light'),
    photo=ph(0.55, 0.38, 0.6, 1.3), pb=(232, 228, 218), lg=WHT, lw=.6, order='L-PTF', ft='a', vbox=(232, 228, 218),
    vink=(20, 20, 20), fcol=(200, 200, 196), fin=MINT)

# The Post: the newsroom's dusk, white heavy lower case, Kay at the typewriter
std('the-post-2017', ('grad', [(0, (60, 70, 70)), (.6, (22, 26, 26)), (1, (6, 8, 8))]), WHT,
    L((0.045, 0.08, 0.65, 0.165), 100, WHT, mode='light'),
    photo=ph(0.7, 0.4, 0.675, 0.8), pb=WHT, lg=WHT, lw=.6, order='LPTSF', ft='b', vbox=WHT, vink=(22, 26, 26),
    fcol=(200, 206, 206), fin=MINT, stick=flow(dot, 70, ['STAFF', 'PICK'], (200, 40, 40), (246, 243, 234), d=62))

# The Commuter: the train's blue, white italic condensed capitals, Michael on the platform
std('the-commuter-2018', ('grad', [(0, (60, 90, 130)), (.6, (20, 30, 50)), (1, (6, 8, 14))]), WHT,
    L((0.13, 0.5, 0.88, 0.605), 84, WHT, mode='light'),
    photo=ph(0.45, 0.12, 0.525, 0.5), pb=(240, 190, 50), lg=WHT, lw=.6, order='LPTF', ft='c', vbox=(240, 190, 50),
    vink=(20, 30, 50), fcol=(196, 206, 220), fin=MINT)

# We Need to Talk About Kevin (2011): black, the small red line and white heavy KEVIN, Eva and Kevin
std('we-need-to-talk-about-kevin-2011', ('grad', [(0, (50, 40, 36)), (.6, (16, 12, 10)), (1, (4, 4, 4))]), WHT,
    [L((0.13, 0.2, 0.87, 0.235), 28, (226, 60, 50), mode='light'), L((0.13, 0.235, 0.87, 0.355), 110, WHT, mode='light')],
    tgap=6, photo=ph(0.5, 0.67, 0.72, 1.15), pb=(226, 60, 50), lg=WHT, lw=.6, order='LPTCF',
    credit=['TILDA SWINTON', 'JOHN C. REILLY'], ccol=WHT, ft='b', vbox=(226, 60, 50), fcol=(200, 196, 196), fin=SLIP, seed=2011)

# Andre the Giant: the old photo's amber, the gold GIANT lifted off the poster (ANDRE THE typeset: it sits on his skin, the same gold), Andre with his arms folded
std('andre-the-giant-2018', ('grad', [(0, (120, 90, 50)), (.6, (50, 36, 20)), (1, (14, 10, 6))]), (230, 210, 100),
    [T('ANDRE THE', 'hcnb', 40, (234, 214, 104), squeeze=.8), L((0.08, 0.605, 0.93, 0.835), 120, (234, 214, 104), mode='key', key=(222, 206, 110), t=(45, 95), close=2)],
    tgap=6, photo=ph(0.5, 0.15, 0.675, 0.6), pb=(234, 214, 104), lg=WHT, lw=.6, order='LPTCF', credit=['A DOCUMENTARY'],
    ccol=(234, 214, 104), ft='a', vbox=(234, 214, 104), vink=(50, 36, 20), fcol=(220, 206, 186), fin=MINT)

# The Cheshire Murders (2013): white, the black typewriter capitals, the house in the snapshot
std('the-cheshire-murders-2013', ('grad', [(0, (244, 244, 242)), (.6, (222, 222, 218)), (1, (150, 150, 146))]), (30, 30, 30),
    [L((0.345, 0.682, 0.46, 0.714), 28, (30, 30, 30), mode='dark', speck=0), L([(0.2, 0.712, 0.74, 0.768), (0.255, 0.767, 0.79, 0.82)], 56, (30, 30, 30), mode='dark')],
    tgap=6, photo=ph(0.5, 0.33, 0.825, 0.75), pb=(30, 30, 30), lg=(30, 30, 30), lw=.6, order='LTPCSF', credit=['A DOCUMENTARY'],
    ccol=(30, 30, 30), ft='d', vbox=(30, 30, 30), fcol=(30, 30, 30), fin=SLIP,
    stick=BAR('59 5326', top='DOCUMENTARY', fill=(250, 214, 60), ink=(30, 24, 20)))

# Mercury 13: the poster's night navy, the rocket and the orange smoke, the black serif on cream
std('mercury-13-2018', ('grad', [(0, (20, 24, 70)), (.6, (10, 12, 40)), (1, (4, 4, 16))]), (240, 236, 220),
    L((0.1, 0.885, 0.9, 0.965), 80, (20, 20, 24), mode='dark', plate=((242, 238, 224), 10, 6)),
    photo=ph(0.5, 0.4, 0.825, 1.25), pb=(240, 120, 50), lg=WHT, lw=.6, order='LPTCF', credit=['A DOCUMENTARY'], ccol=WHT, ft='a',
    vbox=(240, 120, 50), vink=(10, 12, 40), fcol=(200, 200, 220), fin=MINT)

# Before Sunrise (1995): a real rental, the poster's cream, the gold spaced serif capitals, Jesse and Céline
std('before-sunrise-1995', ('grad', [(0, (244, 236, 214)), (.6, (230, 220, 194)), (1, (170, 150, 120))]), (190, 150, 70),
    L([(0.27, 0.2, 0.75, 0.255), (0.27, 0.255, 0.75, 0.31)], 66, (150, 110, 40), mode='key', key=(170, 130, 60), t=(60, 120)),
    photo=ph(0.5, 0.72, 0.6, 1.6), pb=(192, 152, 72), lg=(60, 50, 40), lw=.6, order='LPTCF',
    credit=['ETHAN HAWKE', 'JULIE DELPY'], ccol=(60, 50, 40), ft='b', vbox=(192, 152, 72), fcol=(60, 50, 40), fin=RENTAL,
    seed=1995)

# Before Midnight (2013): the Peloponnese sky, the white and gold serif capitals cut off the poster in their own colours, Jesse and Céline walking
std('before-midnight-2013', ('grad', [(0, (60, 120, 160)), (.6, (40, 70, 60)), (1, (14, 20, 14))]), WHT,
    LC([(0.17, 0.11, 0.83, 0.195), (0.09, 0.193, 0.91, 0.28)], 76, gapf=.25, cuts=[key_cut(lambda a: (_lum(a) > .82) & (_sat(a) < .2)), key_cut(lambda a: (_sat(a) > .45) & (a[..., 0] > .65) & (a[..., 2] < .45))]),
    photo=ph(0.5, 0.6, 0.825, 0.45), pb=(240, 200, 60), lg=WHT, lw=.6, order='LPTF', ft='e', vbox=(240, 200, 60),
    vink=(40, 70, 60), fcol=(210, 220, 210), fin=SLIP)

# Before Sunset (2004): the Seine at sunset, gold serif, Jesse and Céline by the river
std('before-sunset-2004', ('grad', [(0, (40, 30, 20)), (.5, (110, 70, 20)), (1, (14, 10, 6))]), (240, 200, 60),
    L((0.22, 0.135, 0.78, 0.275), 140, (242, 202, 64), mode='light'),
    photo=ph(0.5, 0.62, 0.7, 1.4), pb=(242, 202, 64), lg=WHT, lw=.6, order='LPTCSF', credit=['ETHAN HAWKE', 'JULIE DELPY'],
    ccol=(242, 202, 64), ft='a', vbox=(242, 202, 64), vink=(40, 30, 20), fcol=(220, 206, 180), fin=WORN, seed=2004,
    stick=PRC(['$1.99', 'DRAMA']))

# The Rachel Divide: the silhouette's black and white, the red condensed capitals (no logo file: the label in type)
std('the-rachel-divide-2018', ('grad', [(0, (40, 40, 40)), (.6, (14, 14, 14)), (1, (4, 4, 4))]), (200, 40, 40),
    [L((0.26, 0.195, 0.4, 0.23), 40, (204, 44, 44), mode='light', speck=0), L((0.09, 0.23, 0.56, 0.345), 90, (204, 44, 44), mode='key', key=(190, 40, 40), t=(70, 150))],
    tgap=6, photo=ph(0.45, 0.7, 0.75, 1.0), pb=WHT, studio=['NETFLIX'], scol=WHT, order='lPTCF', credit=['A DOCUMENTARY'],
    ccol=WHT, ft='b', vbox=(204, 44, 44), fcol=(200, 200, 200), fin=MINT)

# Malcolm X (1992): an old 2-tape box (202 minutes), the poster's red X on grey, white thin capitals, Malcolm
std('malcolm-x-1992', ('grad', [(0, (200, 30, 30)), (.6, (120, 16, 16)), (1, (30, 4, 4))]), WHT,
    L((0.01, 0.15, 1.0, 0.25), 150, WHT, mode='key', key=(250, 250, 250), t=(25, 60)),
    photo=ph(0.5, 0.6, 1.0, 0.65), pb=WHT, lg=WHT, lw=.5, order='LPTCSF', tgap=10,
    credit=['DENZEL WASHINGTON', 'A SPIKE LEE JOINT'], ccol=WHT, stick=TWOST(WHT, (120, 16, 16)), ft='c', vbox=WHT,
    vink=(120, 16, 16), fcol=(240, 210, 206), fin=RENTAL, seed=1992, **TWO)

# Star Wars: The Last Jedi (Lucasfilm, a slipcase): the poster's red, the black STAR WARS logo cut off it (THE LAST JEDI typeset: its thin red line is lost against the red), Luke
std('star-wars-the-last-jedi-2017', ('grad', [(0, (200, 30, 30)), (.6, (110, 14, 14)), (1, (20, 4, 4))]), (20, 18, 18),
    [LC([(0.26, 0.64, 0.72, 0.81)], 150), T('THE LAST JEDI', 'herb', 30, WHT, track=.25)],
    tgap=8, photo=ph(0.5, 0.12, 0.6, 0.85), pb=WHT, lg=WHT, lw=.6, order='LTPF', ft='b', vbox=WHT, vink=(110, 14, 14),
    fcol=(240, 210, 206), fin=SLIP)

# A Fantastic Woman: the poster's pink-to-blue light, white condensed capitals, Marina
std('a-fantastic-woman-2017', ('grad', [(0, (60, 70, 200)), (.5, (220, 70, 120)), (1, (240, 130, 70))]), WHT,
    L((0.08, 0.85, 0.92, 0.93), 76, WHT, mode='key', key=(250, 250, 250), t=(25, 60)),
    photo=ph(0.6, 0.4, 0.75, 0.9), pb=WHT, lg=WHT, lw=.6, order='LgPTF', ft='a', vbox=WHT, vink=(220, 70, 120), fcol=WHT,
    fin=MINT)

# Everybody Wants Some!! (2016): the 1980 front lawn, the cream-and-orange script cut off the poster in its own colours, the team piled up
std('everybody-wants-some-2016', ('grad', [(0, (150, 180, 200)), (.5, (110, 100, 70)), (1, (40, 30, 20))]), (246, 140, 40),
    LC([(0.08, 0.78, 0.93, 0.945)], 130, cuts=[key_cut(lambda a: ((_sat(a) > .5) & (a[..., 0] > .7)) | ((_lum(a) > .88) & (_sat(a) < .15)))]),
    photo=ph(0.5, 0.4, 1.0, 1.05), pb=(248, 146, 44), lg=WHT, lw=.6, order='LPTCSF', credit=['A RICHARD LINKLATER', 'FILM'],
    ccol=WHT, ft='d', vbox=(248, 146, 44), vink=(40, 30, 20), fcol=WHT, fin=SLIP, stick=PRC(['$2.99', 'COMEDY']))

# The Purge (2013): black and violet, the white distressed capitals, the grinning mask
std('the-purge-2013', ('grad', [(0, (60, 40, 80)), (.6, (20, 12, 28)), (1, (4, 2, 6))]), WHT,
    [L((0.13, 0.035, 0.87, 0.09), 40, WHT, mode='light'), L((0.14, 0.095, 0.9, 0.215), 110, WHT, mode='light')],
    tgap=6, photo=ph(0.6, 0.6, 0.75, 1.2), pb=WHT, lg=WHT, lw=.6, order='LPTF', ft='a', vbox=WHT, vink=(20, 12, 28),
    fcol=(200, 196, 210), fin=SLIP)

# Good Time: Queens night, the poster's scan-lined neon GOOD TIME cut off it in its own red and white, Connie in the jar
std('good-time-2017', ('grad', [(0, (60, 20, 50)), (.6, (20, 8, 20)), (1, (4, 2, 4))]), (120, 240, 90),
    LC([(0.08, 0.835, 0.91, 0.93)], 100, cuts=[key_cut(lambda a: ((_sat(a) > .5) & (a[..., 0] > .6)) | (_lum(a) > .78))]),
    photo=ph(0.5, 0.2, 0.6, 1.1), pb=(130, 246, 100), lg=WHT, lw=.6, order='LPTSF', ft='e', vbox=(130, 246, 100),
    vink=(20, 8, 20), fcol=(200, 190, 200), fin=MINT, stick=RWD(fill=(236, 122, 40), ink=(20, 16, 12)))

# Playtime (1967): an old tape, the poster's grey-white grid, the green deco PlayTime, Hulot in the lobby
std('playtime-1967', ('grad', [(0, (236, 234, 226)), (.6, (216, 214, 204)), (1, (150, 146, 136))]), (40, 140, 110),
    L((0.19, 0.815, 0.77, 0.935), 100, (42, 144, 112), mode='key', key=(40, 150, 120), t=(60, 130)),
    photo=ph(0.85, 0.57, 0.525, 1.3), pb=(42, 144, 112), lg=(40, 40, 40), lw=.6, order='LPTCF',
    credit=['A JACQUES TATI', 'FILM'], ccol=(40, 40, 40), ft='a', fcol=(40, 40, 40), fin=OLD, seed=1967)

# Red Sparrow: the poster's red, white spaced condensed capitals (typeset: on the poster they climb at an angle across her coat), Dominika
std('red-sparrow-2018', ('grad', [(0, (200, 30, 30)), (.6, (100, 12, 12)), (1, (20, 4, 4))]), WHT,
    T('RED SPARROW', 'hcnb', 84, WHT, squeeze=.74, track=.2),
    photo=ph(0.55, 0.15, 0.6, 0.8), pb=WHT, lg=WHT, lw=.6, order='LTPF', ft='b', vbox=WHT, vink=(100, 12, 12),
    fcol=(240, 210, 206), fin=MINT)

# Thoroughbreds: the lawn's cream, black spaced serif capitals, Lily and Amanda
std('thoroughbreds-2018', ('grad', [(0, (240, 230, 216)), (.6, (220, 206, 190)), (1, (110, 140, 90))]), (30, 30, 30),
    L((0.04, 0.07, 0.95, 0.13), 64, (30, 30, 30), mode='dark'),
    photo=ph(0.6, 0.3, 0.675, 0.5), pb=(200, 40, 40), lg=(30, 30, 30), lw=.6, order='LPTF', ft='c', vbox=(200, 40, 40),
    fcol=(30, 30, 30), fin=MINT)

# Ready Player One: the OASIS's electric blue, the outlined white capitals (typeset: the chrome logo sits in the crowd's glare and a cut loses letters), the crowd
std('ready-player-one-2018', ('grad', [(0, (40, 60, 150)), (.5, (90, 60, 170)), (1, (14, 16, 40))]), WHT,
    T('READY PLAYER ONE', 'popb', 66, (40, 60, 150), outline=(WHT, 2.4), soft=((120, 160, 255), 6, .5)),
    photo=ph(0.5, 0.25, 0.9, 1.15), pb=WHT, lg=WHT, lw=.6, order='LPTCF', credit=['A STEVEN SPIELBERG', 'FILM'], ccol=WHT,
    ft='b', vbox=WHT, vink=(40, 60, 150), fcol=(200, 206, 230), fin=SLIP, dotst=(['ADVENTURE'], (60, 150, 80), (246, 243, 234)))

# Isle of Dogs: the poster's white, the red slab capitals, Atari and the dogs in their cage
std('isle-of-dogs-2018', ('grad', [(0, (246, 244, 240)), (.6, (226, 222, 214)), (1, (150, 140, 130))]), (190, 40, 40),
    L((0.14, 0.765, 0.86, 0.86), 80, (194, 42, 42), mode='key', key=(190, 50, 40), t=(70, 150)),
    photo=ph(0.4, 0.3, 0.825, 0.6), pb=(194, 42, 42), lg=(30, 30, 30), lw=.6, order='LPTCF', credit=['A WES ANDERSON', 'FILM'],
    ccol=(30, 30, 30), ft='a', vbox=(194, 42, 42), fcol=(30, 30, 30), fin=MINT)

# Super Troopers 2: the orange sunset, the gold badge logo cut off the poster in its own colours, the troopers and the flag
std('super-troopers-2-2018', ('grad', [(0, (240, 150, 40)), (.5, (180, 80, 20)), (1, (50, 20, 6))]), (240, 200, 80),
    LC([(0.1, 0.45, 0.9, 0.81)], 150),
    photo=ph(0.6, 0.2, 0.72, 0.75), pb=(244, 206, 86), lg=WHT, lw=.6, order='LPgTF', ft='d', vbox=(244, 206, 86),
    vink=(180, 80, 20), fcol=WHT, fin=MINT)

# The Tale: the motel's marbled brown, white spaced capitals, Jennifer and young Jenny
std('the-tale-2018', ('grad', [(0, (150, 120, 80)), (.6, (80, 60, 36)), (1, (24, 18, 10))]), WHT,
    [L((0.49, 0.06, 0.69, 0.105), 34, WHT, mode='light'), L((0.49, 0.11, 0.9, 0.19), 100, WHT, mode='light')],
    tgap=6, photo=ph(0.5, 0.72, 0.9, 1.25), pb=WHT, lg=WHT, lw=.6, order='LPTF', ft='a', vbox=WHT, vink=(80, 60, 36),
    fcol=(230, 220, 204), fin=MINT)

# Tully: Marlo's tired face, the pink script with its sticker stars (typeset: the script is pink on her pink skin and tilted; every lift lost letters)
std('tully-2018', ('grad', [(0, (200, 170, 150)), (.6, (130, 100, 90)), (1, (50, 36, 30))]), (240, 100, 160),
    T('Tully', 'cho', 150, (244, 110, 170), outline=(WHT, 1.4)),
    photo=ph(0.4, 0.55, 0.75, 1.6), pb=(244, 110, 170), lg=WHT, lw=.6, order='LPTSF', ft='b', vbox=(244, 110, 170), fcol=WHT,
    fin=MINT, stick=flow(dot, 70, ['NEW', 'RELEASE'], (236, 130, 40), (30, 20, 10), d=62))

# Black Panther: Wakanda's night teal, the silver-blue BLACK PANTHER cut off the poster in its own colours, T'Challa at the head
std('black-panther-2018', ('grad', [(0, (40, 90, 120)), (.6, (14, 30, 44)), (1, (4, 8, 14))]), (190, 200, 230),
    LC([(0.27, 0.73, 0.7, 0.8), (0.18, 0.79, 0.82, 0.91)], 100, gapf=.2),
    photo=ph(0.5, 0.12, 0.525, 0.45), pb=(196, 206, 236), lg=WHT, lw=.6, order='LPTF', ft='e', vbox=(196, 206, 236),
    vink=(14, 30, 44), fcol=(190, 200, 210), fin=SLIP)

# Blade Runner 2049: the orange haze and the blue neon, the fiery BLADE RUNNER 2049 cut off the poster in its own colours, K
std('blade-runner-2049-2017', ('grad', [(0, (50, 70, 90)), (.5, (180, 80, 30)), (1, (30, 14, 6))]), (246, 140, 40),
    LC([(0.15, 0.73, 0.85, 0.96)], 150),
    photo=ph(0.35, 0.15, 0.675, 1.4), pb=(248, 146, 44), lg=WHT, lw=.6, order='LTPF', ft='a', vbox=(248, 146, 44),
    vink=(30, 14, 6), fcol=(220, 206, 200), fin=SLIP)

# American Animals: the poster's flat orange, cream heavy condensed capitals, the four in their animal masks
std('american-animals-2018', ('solid', (220, 80, 40)), (250, 236, 210),
    [L((0.07, 0.15, 0.94, 0.3), 90, (252, 238, 212), mode='key', key=(250, 242, 222), t=(40, 90)), L((0.07, 0.3, 0.94, 0.446), 90, (252, 238, 212), mode='key', key=(250, 242, 222), t=(40, 90))],
    photo=ph(0.45, 0.75, 0.75, 1.0), pb=(252, 238, 212), lg=WHT, lw=.6, order='LPTCF', credit=['A BART LAYTON', 'FILM'],
    ccol=(252, 238, 212), ft='b', vbox=(252, 238, 212), vink=(220, 80, 40), fcol=(252, 238, 212), fin=MINT)

# Eighth Grade: the phone-glow pink, the yellow heavy capitals, Kayla
std('eighth-grade-2018', ('grad', [(0, (240, 210, 210)), (.6, (210, 150, 150)), (1, (120, 60, 60))]), (246, 230, 30),
    [L((0.05, 0.415, 0.93, 0.55), 84, (248, 232, 34), mode='key', key=(248, 232, 30), t=(60, 130), outline=((120, 60, 60), 1.4)), L((0.05, 0.55, 0.93, 0.685), 84, (248, 232, 34), mode='key', key=(248, 232, 30), t=(60, 130), outline=((120, 60, 60), 1.4))],
    photo=ph(0.7, 0.2, 0.675, 0.65), pb=(248, 232, 34), lg=WHT, lw=.6, order='LPTCSF', credit=['A BO BURNHAM', 'FILM'],
    ccol=(60, 30, 30), ft='c', vbox=(248, 232, 34), vink=(120, 60, 60), fcol=WHT, fin=MINT,
    stick=RWD(fill=(250, 200, 220), ink=(110, 20, 60)))

# BlacKkKlansman: the flag's black and white stripes, the black italic capitals, Ron in his coat
std('blackkklansman-2018', ('grad', [(0, (244, 244, 242)), (.6, (222, 222, 218)), (1, (150, 150, 146))]), (20, 20, 20),
    L((0.07, 0.03, 0.96, 0.105), 76, (20, 20, 20), mode='dark'),
    photo=ph(0.5, 0.4, 0.675, 0.85), pb=(20, 20, 20), lg=(20, 20, 20), lw=.6, order='L-PTF', ft='b', vbox=(20, 20, 20),
    fcol=(20, 20, 20), fin=MINT, under=[frame((200, 30, 30), 8, 2.0)])

# Incredibles 2: a Pixar clamshell.  Supersuit red, the poster's white INCREDIBLES 2 cut off it, Elastigirl in the diamond
disney('incredibles-2-2018', ('grad', [(0, (220, 50, 30)), (.5, (160, 26, 18)), (1, (60, 10, 8))]), fin=dict(CLAM, vivid=.25),
       title=LC([(0.22, 0.85, 0.78, 0.95)], 140, cuts=[key_cut(lambda a: (_lum(a) > .75) & (_sat(a) < .3))]),
       face=ph(.37, .44, .18, 1.4), lcol=WHT)

# Bao (a short): a Pixar clamshell.  Steamer-paper cream, the poster's black brush bao lifted off it, the dumpling in the diamond
disney('bao-2018', ('grad', [(0, (244, 236, 220)), (.6, (234, 222, 200)), (1, (210, 190, 160))]), fin=dict(CLAM, vivid=.15),
       title=L((0.1, 0.04, 0.82, 0.2), 140, (24, 22, 20), mode='dark', speck=.01),
       face=ph(.56, .69, .22, 1.4), lcol=(24, 22, 20), ink=(24, 22, 20))


# =====================================================================================
# the 2016 shelf (films-2016.json).  Same approach as 2017 and 2018.  Zootopia (Disney Animation) and
# The Jungle Book (Walt Disney Pictures) are clamshells; the Star Wars films (Lucasfilm) are slipcases.
# The Hateful Eight (188 min) is a 2-tape box and O.J.: Made in America (467 min) a box set.
# =====================================================================================

# Sicario: the poster's desert cream, black stencil capitals, Kate's double exposure
std('sicario-2015', ('grad', [(0, (236, 226, 206)), (.6, (210, 196, 170)), (1, (120, 100, 76))]), (24, 22, 20),
    L((0.09, 0.83, 0.9, 0.92), 110, (24, 22, 20), mode='dark'),
    photo=ph(0.5, 0.38, 0.8, 1.4), pb=(24, 22, 20), lg=(24, 22, 20), lw=.6, order='LTPF', ft='a', vbox=(24, 22, 20),
    fcol=(24, 22, 20), fin=SLIP)

# Goodnight Mommy: black, white and red art-deco capitals, the bandaged head
std('goodnight-mommy-2015', ('grad', [(0, (30, 30, 30)), (.6, (10, 10, 10)), (1, (4, 4, 4))]), WHT,
    L([(0.0, 0.035, 1.0, 0.125), (0.19, 0.12, 0.81, 0.215)], 76, [WHT, (220, 40, 40)], mode=['light', 'key'], key=(210, 30, 30), t=(70, 150)),
    photo=ph(0.5, 0.62, 0.7, 1.15), pb=(220, 40, 40), lg=WHT, lw=.6, order='LPTF', ft='b', vbox=(220, 40, 40),
    fcol=(200, 200, 200), fin=SLIP)

# The Lobster: the poster's cream, black heavy capitals, David's head over the empty embrace
std('the-lobster-2015', ('solid', (240, 236, 226)), (20, 18, 18),
    L((0.16, 0.81, 0.83, 0.89), 90, (20, 18, 18), mode='dark'),
    photo=ph(0.5, 0.42, 1.0, 0.85), pb=(20, 18, 18), lg=(20, 18, 18), lw=.6, order='LPTCF',
    credit=['A YORGOS LANTHIMOS', 'FILM'], ccol=(20, 18, 18), ft='e', vbox=(20, 18, 18), fcol=(20, 18, 18), fin=SLIP,
    dotst=(['STAFF', 'PICK'], (200, 40, 40)))

# 20 Feet from Stardom: the stage lights' dark, the poster's magenta 20 FEET FROM and white STARDOM cut off it in their own colours and laid in one line, Darlene singing (no logo file: the label in type)
std('20-feet-from-stardom-2013', ('grad', [(0, (60, 30, 50)), (.6, (20, 10, 18)), (1, (4, 2, 4))]), (230, 40, 160),
    LC([(0.078, 0.673, 0.2, 0.732), (0.078, 0.733, 0.367, 0.79), (0.078, 0.79, 0.394, 0.85), (0.075, 0.851, 0.61, 0.91)], 74, gapf=.25, valign='base', margin=0, cuts=[key_cut(lambda a: (_sat(a) > .35) & (a[..., 0] > .4) & (a[..., 0] > a[..., 1] * 1.5)), key_cut(lambda a: (_sat(a) > .35) & (a[..., 0] > .4) & (a[..., 0] > a[..., 1] * 1.5)), key_cut(lambda a: (_sat(a) > .35) & (a[..., 0] > .4) & (a[..., 0] > a[..., 1] * 1.5)), key_cut(lambda a: (_lum(a) > .75) & (_sat(a) < .2))]),
    photo=ph(0.6, 0.3, 0.7, 1.2), pb=(234, 44, 164), lg=WHT, lw=.6, order='LPTCF', credit=['A DOCUMENTARY'], ccol=WHT, ft='a',
    vbox=(234, 44, 164), fcol=(210, 200, 210), fin=SLIP)

# Chef (2014): the poster's taco-truck yellow, the red block capitals, the crew at the window
std('chef-2014', ('solid', (248, 196, 30)), (214, 40, 30),
    L((0.17, 0.075, 0.83, 0.225), 140, (218, 44, 32), mode='key', key=(220, 50, 40), t=(70, 150)),
    photo=ph(0.5, 0.48, 1.0, 0.55), pb=(218, 44, 32), lg=(40, 30, 20), lw=.6, order='LPTF', ft='b', vbox=(218, 44, 32),
    fcol=(40, 30, 20), fin=SLIP)

# Room (2015): the overcast sky, the yellow keyline ROOM, Ma and Jack
std('room-2015', ('grad', [(0, (130, 150, 170)), (.6, (70, 80, 90)), (1, (30, 34, 30))]), (246, 220, 40),
    L((0.19, 0.77, 0.82, 0.9), 100, (248, 222, 44), mode='key', key=(240, 210, 40), t=(70, 150)),
    photo=ph(0.62, 0.38, 0.76, 1.3), pb=(248, 222, 44), lg=WHT, lw=.6, order='LTPF', ft='c', vbox=(248, 222, 44),
    vink=(30, 34, 40), fcol=(210, 214, 220), fin=SLIP)

# The Danish Girl: the teal of the paintings, the cream spaced serif capitals, Lili
std('the-danish-girl-2015', ('grad', [(0, (40, 90, 100)), (.6, (16, 36, 40)), (1, (4, 10, 12))]), (236, 226, 206),
    L((0.06, 0.77, 0.91, 0.83), 64, (238, 228, 208), mode='light'),
    photo=ph(0.5, 0.3, 1.0, 0.85), pb=(238, 228, 208), lg=WHT, lw=.6, order='LgPTF', ft='b', vbox=(238, 228, 208),
    vink=(16, 36, 40), fcol=(200, 210, 206), fin=SLIP)

# The Big Short: white, the poster's gold THE and SHORT and black BIG cut off it in their own colours, the four in the boxes
std('the-big-short-2015', ('grad', [(0, (246, 244, 240)), (.6, (226, 222, 214)), (1, (150, 140, 120))]), (20, 18, 18),
    LC([(0.37, 0.668, 0.735, 0.752), (0.3, 0.748, 0.86, 0.868), (0.27, 0.865, 0.91, 0.945)], 96, gapf=.2, valign='base', cuts=[key_cut(lambda a: (_sat(a) > .25) & (a[..., 0] > .45) & (_lum(a) < .85)), key_cut(lambda a: _lum(a) < .3), key_cut(lambda a: (_sat(a) > .25) & (a[..., 0] > .45) & (_lum(a) < .85))]),
    photo=ph(0.45, 0.36, 0.8, 1.1), pb=(20, 18, 18), lg=(20, 18, 18), lw=.6, order='LPTF', ft='a', vbox=(20, 18, 18),
    fcol=(20, 18, 18), fin=SLIP)

# Spotlight: the newsroom's grey-white, the gold serif capitals, the Globe team
std('spotlight-2015', ('grad', [(0, (70, 74, 76)), (.6, (30, 32, 34)), (1, (8, 8, 10))]), (200, 160, 50),
    L((0.035, 0.805, 0.95, 0.93), 86, (206, 166, 54), mode='key', key=(220, 180, 60), t=(70, 150)),
    photo=ph(0.6, 0.36, 0.8, 0.85), pb=(206, 166, 54), lg=(30, 30, 30), lw=.6, order='LTPF', ft='d', vbox=(206, 166, 54),
    vink=(30, 30, 30), fcol=WHT, fin=SLIP)

# Brooklyn (2015): the harbour sky, cream spaced capitals, Eilis at the rail
std('brooklyn-2015', ('grad', [(0, (110, 150, 170)), (.6, (50, 70, 80)), (1, (16, 24, 30))]), (240, 232, 214),
    L((0.09, 0.075, 0.91, 0.15), 76, (242, 234, 216), mode='light'),
    photo=ph(0.55, 0.6, 0.8, 1.15), pb=(242, 234, 216), lg=WHT, lw=.6, order='LPTF', ft='a', vbox=(242, 234, 216),
    vink=(50, 70, 80), fcol=(210, 220, 224), fin=SLIP, dotst=(['NEW', 'RELEASE'], (40, 110, 150)))

# Anomalisa: the poster's misty grey, the black handwriting, Michael
std('anomalisa-2015', ('grad', [(0, (210, 210, 208)), (.6, (170, 170, 168)), (1, (80, 80, 78))]), (30, 30, 30),
    L((0.11, 0.12, 0.91, 0.24), 110, (30, 30, 30), mode='dark'),
    photo=ph(0.47, 0.44, 0.6, 1.0), pb=(30, 30, 30), lg=(30, 30, 30), lw=.6, order='LPgTF', ft='b', vbox=(30, 30, 30), fcol=WHT,
    fin=SLIP)

# Whiplash (2014): black, the red wide capitals, Andrew at the kit
std('whiplash-2014', ('grad', [(0, (40, 40, 44)), (.6, (14, 14, 16)), (1, (4, 4, 4))]), (220, 30, 30),
    L((0.02, 0.21, 0.97, 0.31), 90, (224, 32, 32), mode='key', key=(210, 30, 30), t=(70, 150)),
    photo=ph(0.5, 0.53, 0.9, 0.6), pb=(224, 32, 32), lg=WHT, lw=.6, order='LTPF', ft='e', vbox=(224, 32, 32),
    fcol=(200, 200, 204), fin=SLIP)

# Steve Jobs: white, black lower case, Steve with his hand at his chin
std('steve-jobs-2015', ('grad', [(0, (246, 246, 246)), (.6, (226, 226, 226)), (1, (150, 150, 150))]), (20, 20, 20),
    L((0.04, 0.772, 0.74, 0.882), 100, (20, 20, 20), mode='light'),
    photo=ph(0.4, 0.4, 0.6, 1.6), pb=(20, 20, 20), lg=(20, 20, 20), lw=.6, order='LPTF', ft='a', vbox=(20, 20, 20),
    fcol=(20, 20, 20), fin=SLIP)

# The Hateful Eight (2015): an old 2-tape box, the snow's white, the poster's red THE and EIGHT and black HATEFUL cut off it in their own colours, the stagecoach men in the snow
std('the-hateful-eight-2015', ('grad', [(0, (236, 236, 236)), (.6, (210, 210, 210)), (1, (130, 130, 130))]), (190, 30, 30),
    [LC([(0.245, 0.738, 0.41, 0.797), (0.21, 0.798, 0.79, 0.889)], 190, gapf=.2, valign='base', margin=0, cuts=[key_cut(lambda a: (_sat(a) > .4) & (a[..., 0] > .45)), key_cut(lambda a: _lum(a) < .3)]), LC([(0.305, 0.889, 0.695, 0.979)], 190, margin=0, cuts=[key_cut(lambda a: (_sat(a) > .4) & (a[..., 0] > .45))])],
    photo=ph(0.5, 0.3, 1.0, 0.55), pb=(20, 18, 18), lg=(20, 18, 18), lw=.5, order='LPTCSF', tgap=10,
    credit=['A QUENTIN TARANTINO', 'FILM'], ccol=(20, 18, 18), stick=TWOST((194, 32, 32), WHT), ft='b', vbox=(20, 18, 18),
    fcol=(20, 18, 18), fin=SLIP, **TWO)

# The Revenant: frozen forest blue, the pale spaced capitals, Glass's eye
std('the-revenant-2015', ('grad', [(0, (100, 130, 150)), (.6, (40, 54, 64)), (1, (10, 14, 18))]), (210, 226, 236),
    L((0.07, 0.062, 0.91, 0.136), 64, (214, 230, 240), mode='dark'),
    photo=ph(0.5, 0.5, 0.8, 1.15), pb=(214, 230, 240), lg=WHT, lw=.6, order='LTPF', ft='c', vbox=(214, 230, 240),
    vink=(40, 54, 64), fcol=(200, 210, 216), fin=SLIP)

# Barbershop: The Next Cut: the shop's white, the poster's red BARBERSHOP logo cut off it with its pole (THE NEXT CUT typeset: its thin letters break up), the crew
std('barbershop-the-next-cut-2016', ('grad', [(0, (244, 244, 242)), (.6, (222, 222, 220)), (1, (150, 150, 150))]), (200, 30, 40),
    [LC([(0.1, 0.055, 0.86, 0.168)], 90), T('THE NEXT CUT', 'herbi', 30, (20, 20, 30), track=.12)],
    tgap=6, photo=ph(0.5, 0.53, 1.0, 0.8), pb=(204, 32, 42), lg=(20, 20, 30), lw=.6, order='LPTF', ft='b', vbox=(204, 32, 42),
    fcol=(20, 20, 30), fin=MINT)

# The Jungle Book (2016): a Disney clamshell.  Jungle green, the poster's gold storybook title cut off it, Bagheera in the diamond
disney('the-jungle-book-2016', ('grad', [(0, (40, 90, 60)), (.5, (20, 50, 30)), (1, (6, 20, 10))]), fin=dict(CLAM, vivid=.25),
       title=LC([(0.09, 0.808, 0.87, 0.932)], 120, cuts=[key_cut(lambda a: (_sat(a) > .3) & (a[..., 0] > .55) & (a[..., 1] > .45))]),
       face=ph(.6, .58, .13, 1.4), lcol=WHT)

# Champs: the ring's black, silver heavy capitals, the fighter's gloves (no logo file: its company in type)
std('champs-2015', ('grad', [(0, (60, 40, 40)), (.6, (20, 14, 14)), (1, (4, 4, 4))]), (220, 220, 220),
    L((0.08, 0.76, 0.93, 0.915), 110, WHT, mode='light', grad=[(0, (250, 250, 250)), (.5, (150, 150, 156)), (1, (230, 230, 236))]),
    photo=ph(0.5, 0.38, 0.7, 1.0), pb=(200, 40, 40), studio=['BERT MARCUS', 'PRODUCTIONS'], scol=WHT, order='lPTCF',
    credit=['A DOCUMENTARY'], ccol=WHT, ft='a', vbox=(200, 40, 40), fcol=(200, 196, 196), fin=SLIP)

# Iverson: black, the gold condensed capitals, the cornrows (no logo file: its company in type)
std('iverson-2014', ('grad', [(0, (50, 50, 50)), (.6, (16, 16, 16)), (1, (4, 4, 4))]), (220, 170, 70),
    L((0.07, 0.115, 0.94, 0.235), 100, (224, 174, 74), mode='light'),
    photo=ph(0.5, 0.62, 0.9, 0.85), pb=(224, 174, 74), studio=['214 FILMS'], scol=WHT, order='lPTCF', credit=['A DOCUMENTARY'],
    ccol=WHT, ft='d', vbox=(224, 174, 74), vink=(16, 16, 16), fcol=(200, 200, 200), fin=SLIP)

# Star Wars: The Force Awakens (Lucasfilm, a slipcase): the poster's starfield, the yellow outlined STAR WARS / THE FORCE AWAKENS lifted off it, Rey and Kylo
std('star-wars-the-force-awakens-2015', ('grad', [(0, (30, 30, 50)), (.6, (10, 10, 18)), (1, (4, 4, 6))]), (246, 220, 40),
    L((0.25, 0.74, 0.8, 0.935), 140, (248, 222, 44), mode='light'),
    tgap=8, photo=ph(0.5, 0.38, 0.62, 1.6), pb=(248, 222, 44), lg=WHT, lw=.6, order='L-PTF', ft='a', vbox=(248, 222, 44),
    vink=(10, 10, 18), fcol=(200, 200, 210), fin=SLIP)

# Spring, Summer, Fall, Winter... and Spring (2003): white, black serif, the temple on the lake
std('spring-summer-fall-winter-and-spring-2003', ('grad', [(0, (244, 244, 240)), (.6, (222, 224, 218)), (1, (150, 160, 150))]), (20, 20, 20),
    [L([(0.148, 0.138, 0.482, 0.188), (0.092, 0.185, 0.708, 0.241)], 44, (20, 20, 20), mode='dark'), L([(0.373, 0.239, 0.795, 0.286), (0.473, 0.287, 0.902, 0.334)], 44, (20, 20, 20), mode='dark')],
    photo=ph(0.5, 0.56, 0.8, 0.62), pb=(20, 20, 20), lg=(20, 20, 20), lw=.6, order='LPTCSF', credit=['A FILM BY', 'KIM KI-DUK'],
    ccol=(20, 20, 20), ft='b', vbox=(20, 20, 20), fcol=(20, 20, 20), fin=WORN, seed=2003,
    stick=BAR('791.43 KIM', top='FOREIGN', fill=(236, 230, 206), ink=(60, 40, 30)))

# Trumbo: Hollywood night blue, the white spaced capitals, Dalton in his white suit
std('trumbo-2015', ('grad', [(0, (40, 60, 90)), (.6, (14, 22, 34)), (1, (4, 6, 10))]), WHT,
    L((0.07, 0.03, 0.93, 0.13), 80, WHT, mode='light'),
    photo=ph(0.5, 0.5, 1.0, 0.8), pb=WHT, lg=WHT, lw=.6, order='LPTF', ft='e', vbox=WHT, vink=(14, 22, 34), fcol=(200, 206, 220),
    fin=SLIP)

# Four Weddings and a Funeral (1994): a real rental, confetti white, the red serif, Charles and Carrie
std('four-weddings-and-a-funeral-1994', ('grad', [(0, (246, 244, 240)), (.6, (230, 226, 220)), (1, (170, 160, 150))]), (170, 30, 40),
    [L((0.485, 0.105, 0.935, 0.226), 110, (174, 32, 42), mode='key', key=(180, 40, 45), t=(70, 150)), L((0.485, 0.24, 0.935, 0.31), 80, (174, 32, 42), mode='key', key=(180, 40, 45), t=(70, 150))],
    photo=ph(0.4, 0.6, 0.6, 1.5), pb=(174, 32, 42), lg=(30, 30, 30), lw=.6, order='LPTCSF',
    credit=['HUGH GRANT', 'ANDIE MacDOWELL'], ccol=(30, 30, 30), stick=RWD(fill=(250, 236, 120)), ft='a', vbox=(174, 32, 42),
    fcol=(30, 30, 30), fin=RENTAL, seed=1994)

# Post Tenebras Lux (2012): the poster's flat red and teal, the pink rounded lettering, the red figure
std('post-tenebras-lux-2012', ('grad', [(0, (40, 30, 90)), (.5, (60, 150, 200)), (1, (200, 50, 40))]), (240, 120, 160),
    L((0.03, 0.525, 0.98, 0.615), 76, (244, 126, 166), mode='key', key=(225, 70, 80), t=(70, 150)),
    photo=ph(.5, .3, .4, 1.0), pb=(244, 126, 166), lg=WHT, lw=.6, order='LPTCF', credit=['UNA PELÍCULA DE', 'CARLOS REYGADAS'],
    ccol=WHT, ft='b', vbox=(244, 126, 166), vink=(40, 30, 90), fcol=WHT, fin=SLIP)

# Only God Forgives: Bangkok neon pink and blue, the white condensed capitals, Julian
std('only-god-forgives-2013', ('grad', [(0, (220, 40, 120)), (.5, (110, 40, 160)), (1, (20, 20, 60))]), WHT,
    L((0.085, 0.72, 0.915, 0.812), 80, WHT, mode='light'),
    photo=ph(0.4, 0.38, 0.6, 1.1), pb=WHT, lg=WHT, lw=.6, order='LPTF', ft='c', vbox=WHT, vink=(110, 40, 160),
    fcol=(230, 210, 230), fin=SLIP)

# Deadpool (2016): white, the poster's red stencil DEADPOOL cut off it in its own colours (the top of his head shows under the PO), Deadpool's mask
std('deadpool-2016', ('grad', [(0, (244, 244, 244)), (.6, (220, 220, 220)), (1, (140, 140, 140))]), (170, 20, 30),
    LC([(0.08, 0.075, 0.925, 0.188)], 100, cuts=[key_cut(lambda a: _lum(a) < .8)]),
    photo=ph(0.5, 0.55, 0.7, 1.2), pb=(174, 22, 32), lg=(20, 20, 20), lw=.6, order='LPTSF', ft='b', vbox=(174, 22, 32),
    fcol=(20, 20, 20), fin=SLIP, stick=RWD(fill=(244, 240, 226), ink=(150, 20, 24)))

# The Great Beauty: black, the yellow condensed capitals, Jep under the statue
std('the-great-beauty-2013', ('grad', [(0, (50, 46, 40)), (.6, (16, 14, 12)), (1, (4, 4, 4))]), (246, 230, 40),
    L((0.045, 0.11, 0.955, 0.195), 80, (248, 232, 44), mode='key', key=(240, 225, 50), t=(70, 150)),
    photo=ph(0.5, 0.5, 1.0, 0.85), pb=(248, 232, 44), lg=WHT, lw=.6, order='LgPTF', ft='a', vbox=(248, 232, 44),
    vink=(16, 14, 12), fcol=(200, 196, 190), fin=SLIP, dotst=(['STAFF', 'PICK'], (200, 160, 40), (16, 14, 12)))

# Zootopia (2016): a Disney clamshell.  The city's blue sky, the film's own title logo (Ian's image, logos/zootopia-2016-title.png), Clawhauser in the diamond
disney('zootopia-2016', ('grad', [(0, (90, 170, 230)), (.5, (40, 100, 170)), (1, (14, 40, 80))]), fin=dict(CLAM, vivid=.25),
       title=Pic('logos/zootopia-2016-title.png', 170), studio=False,
       face=ph(.82, .77, .17, 1.4), lcol=WHT)

# Spring Breakers: the poster's neon pink and violet, the scrawled neon lettering, the girls
std('spring-breakers-2013', ('grad', [(0, (200, 60, 160)), (.5, (100, 30, 110)), (1, (30, 10, 40))]), WHT,
    L((0.03, 0.685, 0.84, 0.9), 170, WHT, mode='key', key=(255, 235, 250), t=(40, 80), close=3, outline=((250, 120, 220), 1.2)),
    photo=ph(0.55, 0.34, 0.9, 0.85), pb=(250, 140, 220), lg=WHT, lw=.6, order='LPTCF', credit=['A HARMONY KORINE', 'FILM'],
    ccol=WHT, ft='d', vbox=(250, 140, 220), vink=(100, 30, 110), fcol=WHT, fin=SLIP)

# The Deep Blue Sea (2011): dim grey-blue, white condensed capitals, Hester and Freddie
std('the-deep-blue-sea-2011', ('grad', [(0, (60, 70, 80)), (.6, (20, 24, 28)), (1, (4, 6, 8))]), WHT,
    L((0.075, 0.835, 0.935, 0.945), 84, WHT, mode='light'),
    photo=ph(0.55, 0.4, 0.7, 1.3), pb=WHT, lg=WHT, lw=.6, order='LPTF', ft='a', vbox=WHT, vink=(20, 24, 28),
    fcol=(196, 200, 206), fin=SLIP)

# Skyfall: white, the black spaced SKYFALL lifted off the poster, Bond with his gun
std('skyfall-2012', ('grad', [(0, (246, 246, 246)), (.6, (224, 224, 224)), (1, (150, 150, 150))]), (20, 20, 20),
    L((0.09, 0.135, 0.91, 0.215), 76, (20, 20, 20), mode='dark'),
    photo=ph(0.45, 0.87, 0.9, 0.4), pb=(20, 20, 20), lg=(20, 20, 20), lw=.6, order='LTPF', ft='b', vbox=(20, 20, 20),
    fcol=(20, 20, 20), fin=SLIP)

# The Cabin in the Woods: fog grey, the black serif, the cabin folding in on itself
std('the-cabin-in-the-woods-2012', ('grad', [(0, (210, 210, 206)), (.6, (150, 150, 146)), (1, (50, 50, 48))]), (20, 20, 20),
    L((0.25, 0.763, 0.75, 0.915), 170, (20, 20, 20), mode='dark', speck=0),
    tgap=6, photo=ph(0.5, 0.36, 0.62, 1.1), pb=(20, 20, 20), lg=(20, 20, 20), lw=.6, order='LPTCF',
    credit=['A DREW GODDARD', 'FILM'], ccol=WHT, ft='e', vbox=WHT, vink=(20, 20, 20), fcol=WHT, fin=SLIP)

# Zero Dark Thirty: night-vision dark, white condensed capitals, Maya
std('zero-dark-thirty-2012', ('grad', [(0, (70, 74, 70)), (.6, (24, 26, 24)), (1, (6, 6, 6))]), WHT,
    L((0.09, 0.815, 0.91, 0.905), 84, WHT, mode='light'),
    photo=ph(0.5, 0.45, 0.5, 1.7), pb=WHT, lg=WHT, lw=.6, order='LPTF', ft='a', vbox=WHT, vink=(24, 26, 24),
    fcol=(200, 204, 200), fin=SLIP)

# Star Wars: Episode III (Lucasfilm, a slipcase): Mustafar fire and black, the gold engraved STAR WARS EPISODE III / REVENGE OF THE SITH cut off the poster, Anakin
std('star-wars-episode-iii-revenge-of-the-sith-2005', ('grad', [(0, (200, 80, 20)), (.5, (80, 26, 10)), (1, (10, 4, 2))]), (230, 190, 100),
    LC([(0.09, 0.755, 0.9, 0.91), (0.1, 0.93, 0.89, 0.965)], 100, cuts=[key_cut(lambda a: (_lum(a) > .45) & (a[..., 0] > a[..., 2]))] * 2),
    tgap=8, photo=ph(0.5, 0.38, 0.8, 1.0), pb=(234, 196, 106), lg=WHT, lw=.6, order='LPgTF', ft='b', vbox=(234, 196, 106),
    vink=(80, 26, 10), fcol=(220, 200, 180), fin=WORN, seed=2005)

# Mission: Impossible - Ghost Protocol (2011): Dubai dust gold, the poster's red and white italic capitals cut off it in their own colours, Ethan
std('mission-impossible-ghost-protocol-2011', ('grad', [(0, (230, 170, 80)), (.5, (120, 70, 30)), (1, (20, 12, 6))]), (220, 30, 30),
    LC([(0.04, 0.73, 0.91, 0.895)], 110, cuts=[key_cut(lambda a: ((_sat(a) > .5) & (a[..., 0] > .6) & (a[..., 1] < .35)) | (_lum(a) > .88))]),
    tgap=8, photo=ph(0.5, 0.36, 1.0, 0.85), pb=(224, 32, 32), lg=WHT, lw=.6, order='LPTF', ft='c', vbox=(224, 32, 32),
    fcol=(240, 220, 200), fin=SLIP, seed=2011)

# Woman in the Dunes (1964): an old tape, white, the black brush lettering, the ink-wash figure
std('woman-in-the-dunes-1964', ('grad', [(0, (244, 242, 236)), (.6, (226, 222, 212)), (1, (160, 150, 130))]), (20, 18, 16),
    L((0.39, 0.04, 0.96, 0.405), 180, (20, 18, 16), mode='dark', speck=0),
    photo=ph(0.5, 0.68, 0.95, 0.8), pb=(20, 18, 16), lg=(20, 18, 16), lw=.6, order='LPTCSF',
    credit=['A FILM BY', 'HIROSHI TESHIGAHARA'], ccol=(20, 18, 16),
    stick=BAR('791.43 TES', top='FOREIGN', fill=(232, 228, 214), ink=(40, 40, 44)), ft='b', fcol=(20, 18, 16), fin=OLD,
    seed=1964)

# Tokyo Story (1953): an old tape, the grey of the harbour, white spaced capitals, the old couple
std('tokyo-story-1953', ('grad', [(0, (150, 150, 150)), (.6, (70, 70, 70)), (1, (16, 16, 16))]), WHT,
    [L((0.22, 0.748, 0.78, 0.803), 60, WHT, mode='light'), L((0.225, 0.826, 0.78, 0.882), 60, WHT, mode='light')],
    photo=ph(0.4, 0.38, 0.6, 1.1), pb=WHT, lg=WHT, lw=.6, order='LPTCSF', credit=['A FILM BY', 'YASUJIRŌ OZU'], ccol=WHT,
    stick=PRC(['$2.99', 'CLASSIC']), ft='a', fcol=(220, 220, 220), fin=OLD, seed=1953)

# O.J.: Made in America: a box set (467 minutes), the poster's newsprint grey, the black condensed O.J.: MADE IN AMERICA lifted off it, the flag-painted hand
std('o-j-made-in-america-2016', ('grad', [(0, (220, 220, 218)), (.6, (180, 180, 178)), (1, (90, 90, 88))]), (20, 20, 20),
    L((0.1, 0.83, 0.9, 0.948), 150, (20, 20, 20), mode='dark'),
    photo=ph(0.5, 0.36, 0.6, 1.15), pb=(190, 30, 40), lg=(20, 20, 20), lw=.5, order='LPTCSF', tgap=10,
    credit=['THE COMPLETE DOCUSERIES', 'AN EZRA EDELMAN FILM'], ccol=(20, 20, 20),
    stick=flow(dot, 112, ['BOX', 'SET'], (190, 30, 40), WHT, d=104), ft='d', vbox=(20, 20, 20), fcol=(20, 20, 20), fin=MINT,
    **TWO)

# 10 Cloverfield Lane: the storm sky's green-black, white heavy condensed capitals, Michelle
std('10-cloverfield-lane-2016', ('grad', [(0, (60, 80, 70)), (.6, (18, 24, 20)), (1, (4, 6, 4))]), WHT,
    L((0.535, 0.265, 0.955, 0.483), 160, WHT, mode='light'),
    tgap=8, photo=ph(0.72, 0.72, 0.45, 1.2), pb=WHT, lg=WHT, lw=.6, order='LpTPF', ft='a', vbox=WHT, vink=(18, 24, 20),
    fcol=(196, 206, 200), fin=SLIP, photo2=ph(0.28, 0.5, 0.5, 1.0))

# Punch-Drunk Love (2002): black and the colour wash, white tall serif, the kiss in the doorway
std('punch-drunk-love-2002', ('grad', [(0, (30, 30, 50)), (.5, (20, 20, 30)), (1, (40, 80, 160))]), WHT,
    L((0.08, 0.795, 0.92, 0.893), 70, WHT, mode='key', key=(252, 252, 252), t=(30, 70)),
    photo=ph(0.5, 0.33, 0.6, 1.2), pb=(120, 170, 240), lg=WHT, lw=.6, order='LPTF', ft='b', vbox=(120, 170, 240),
    vink=(20, 20, 30), fcol=(200, 200, 220), fin=WORN, seed=2002, dotst=(['STAFF', 'PICK'], (40, 80, 160)))

# These Birds Walk: the dusty sky's peach, the pale ochre capitals (typeset: on the poster they are thin see-through outlines over the boy, and a lift loses THESE), the boy mid-leap
std('these-birds-walk-2012', ('grad', [(0, (236, 222, 196)), (.6, (220, 190, 150)), (1, (160, 120, 80))]), (190, 140, 60),
    T('THESE BIRDS WALK', 'her', 66, (160, 110, 40), track=.1, bold=.4),
    photo=ph(0.55, 0.3, 0.6, 1.15), pb=(160, 110, 40), lg=(40, 30, 20), lw=.6, order='LPTCF', credit=['A DOCUMENTARY'],
    ccol=(40, 30, 20), ft='e', vbox=(160, 110, 40), fcol=(40, 30, 20), fin=SLIP)

# Doubt (2008): black, white blackletter D and spaced OUBT, Sister Aloysius
std('doubt-2008', ('grad', [(0, (40, 40, 44)), (.6, (14, 14, 16)), (1, (4, 4, 4))]), WHT,
    L((0.21, 0.488, 0.74, 0.574), 100, WHT, mode='light'),
    photo=ph(0.5, 0.18, 1.0, 0.5), pb=WHT, lg=WHT, lw=.6, order='L-PTF', ft='a', vbox=WHT, vink=(14, 14, 16),
    fcol=(200, 200, 204), fin=WORN, seed=2008)

# A Girl Walks Home Alone at Night: the poster's red and black, its red condensed capitals lifted off the black chador and set on a black panel, the girl in her chador
std('a-girl-walks-home-alone-at-night-2014', ('solid', (226, 20, 20)), (20, 18, 18),
    [L((0.255, 0.614, 0.755, 0.69), 70, (226, 20, 20), mode='nkey', key=(12, 10, 10), t=(40, 90), plate=((16, 14, 14), 10, 6)), L([(0.255, 0.695, 0.755, 0.781), (0.326, 0.784, 0.69, 0.872)], 70, (226, 20, 20), mode='nkey', key=(12, 10, 10), t=(40, 90), plate=((16, 14, 14), 10, 6))],
    photo=ph(0.5, 0.25, 0.45, 1.2), pb=(20, 18, 18), lg=WHT, lw=.6, order='LPTCF', credit=['AN ANA LILY AMIRPOUR', 'FILM'],
    ccol=(20, 18, 18), ft='b', vbox=(20, 18, 18), fcol=(20, 18, 18), fin=SLIP)

# Before the Devil Knows You're Dead (2007): black, white heavy capitals, Andy and Hank
std('before-the-devil-knows-you-re-dead-2007', ('grad', [(0, (50, 50, 50)), (.6, (16, 16, 16)), (1, (4, 4, 4))]), WHT,
    L((0.04, 0.355, 0.6, 0.64), 180, WHT, mode='key', key=(245, 245, 245), t=(80, 160), speck=0),
    tgap=8, photo=ph(0.68, 0.13, 0.6, 0.65), pb=WHT, lg=WHT, lw=.6, order='LPTF', ft='c', vbox=WHT, vink=(16, 16, 16),
    fcol=(200, 200, 200), fin=WORN, seed=2007)

# The Savages (2007): the poster's winter blue-grey, the white SAVAGES with its black shadow lifted off the poster and set back on its red band, Wendy and Jon on the bench
std('the-savages-2007', ('grad', [(0, (200, 214, 222)), (.6, (170, 186, 196)), (1, (110, 120, 130))]), WHT,
    L((0.06, 0.69, 0.94, 0.805), 80, WHT, mode='key', key=(250, 250, 250), t=(40, 90), shadow=((20, 20, 20), 3, 3), plate=((220, 30, 60), 12, 8)),
    photo=ph(0.5, 0.46, 0.8, 0.8), pb=(220, 30, 60), lg=(30, 30, 30), lw=.6, order='LPTF', ft='b', vbox=(220, 30, 60),
    fcol=(30, 30, 30), fin=WORN, seed=2007)

# Clouds of Sils Maria: the Maloja snake's mist, white spaced capitals, Maria and Valentine
std('clouds-of-sils-maria-2014', ('grad', [(0, (180, 214, 220)), (.6, (100, 140, 150)), (1, (30, 50, 56))]), WHT,
    L((0.15, 0.665, 0.85, 0.822), 150, WHT, mode='key', key=(252, 252, 252), t=(20, 45), speck=0),
    photo=ph(0.6, 0.3, 0.7, 1.2), pb=WHT, lg=WHT, lw=.6, order='LgPTF', ft='a', vbox=WHT, vink=(100, 140, 150), fcol=WHT,
    fin=SLIP)

# Bridesmaids (2011): the brick wall's red-brown, white heavy capitals, the bridal party in pink; title: the film's own title logo (Ian's image, logos/bridesmaids-2011-title.png, on one line, at Ian's ask)
std('bridesmaids-2011', ('grad', [(0, (140, 70, 60)), (.6, (70, 34, 30)), (1, (20, 10, 8))]), WHT,
    Pic('logos/bridesmaids-2011-title.png', 86),
    photo=ph(0.5, 0.68, 1.0, 0.6), pb=(240, 80, 160), lg=WHT, lw=.6, order='LPTSF', ft='d', vbox=(240, 80, 160),
    vink=(70, 34, 30), fcol=(230, 210, 206), fin=SLIP, seed=2011, stick=RWD(fill=(250, 200, 220), ink=(110, 20, 60)))

# King Jack: the hazy violet, the white thin capitals with the drawn crown, Jack
std('king-jack-2015', ('grad', [(0, (150, 130, 160)), (.6, (80, 66, 90)), (1, (20, 16, 24))]), WHT,
    L((0.13, 0.81, 0.885, 0.945), 90, WHT, mode='key', key=(252, 252, 252), t=(20, 50)),
    photo=ph(0.6, 0.35, 0.6, 1.1), pb=WHT, lg=WHT, lw=.6, order='LPTF', ft='a', vbox=WHT, vink=(80, 66, 90),
    fcol=(220, 210, 226), fin=SLIP)

# Tamasha: the poster's carnival colours, the red-and-gold TAMASHA cut off it in its own colours, Ved and Tara laughing
std('tamasha-2015', ('grad', [(0, (230, 180, 80)), (.5, (160, 100, 40)), (1, (40, 24, 10))]), (220, 50, 30),
    LC([(0.02, 0.765, 0.98, 0.94)], 110),
    photo=ph(0.5, 0.52, 0.9, 0.6), pb=(224, 54, 32), lg=WHT, lw=.6, order='LPTF', ft='b', vbox=(224, 54, 32), vink=(40, 24, 10),
    fcol=WHT, fin=SLIP)

# The Nice Guys: the poster's 70s orange frames, the striped disco the nice guys cut off it, Healy and March
std('the-nice-guys-2016', ('grad', [(0, (240, 230, 200)), (.4, (240, 150, 50)), (.8, (200, 70, 30)), (1, (60, 20, 10))]), WHT,
    LC([(0.23, 0.375, 0.46, 0.448), (0.23, 0.445, 0.74, 0.535), (0.37, 0.53, 0.74, 0.605)], 80, gapf=.2, valign='base', margin=0, outline=((60, 50, 140), 1.4), cuts=[key_cut(lambda a: _lum(a) > .85)] * 3),
    photo=ph(0.5, 0.2, 0.9, 0.45), pb=(60, 50, 140), lg=(40, 30, 20), lw=.6, order='LPgTF', ft='e', vbox=(60, 50, 140), fcol=WHT,
    fin=MINT)

# Howl's Moving Castle (2004): a Ghibli tape (a slipcase), the hills' green and the castle, the gold serif capitals
std('howl-s-moving-castle-2004', ('grad', [(0, (50, 70, 80)), (.5, (30, 44, 26)), (1, (10, 14, 8))]), (230, 200, 110),
    L((0.1, 0.845, 0.9, 0.953), 90, (226, 196, 110), mode='key', key=(200, 170, 80), t=(60, 130)),
    photo=ph(0.45, 0.45, 0.8, 1.1), pb=(234, 206, 116), lg=WHT, lw=.6, order='LPTCF', credit=['A HAYAO MIYAZAKI', 'FILM'],
    ccol=WHT, ft='a', vbox=(234, 206, 116), vink=(60, 80, 50), fcol=(220, 220, 210), fin=WORN, seed=2004,
    dotst=(['ANIME'], (220, 60, 100)))

# Scarface (1983): an old 2-hour-50 rental, the poster's black and white split, the red condensed capitals, Tony
std('scarface-1983', ('grad', [(0, (244, 244, 244)), (.5, (220, 220, 220)), (1, (30, 30, 30))]), (200, 20, 30),
    L((0.115, 0.43, 0.89, 0.632), 120, (210, 30, 30), mode='key', key=(200, 30, 30), t=(70, 150)),
    photo=ph(.6, .2, .45, 1.0), pb=(20, 20, 20), lg=(20, 20, 20), lw=.6, order='LPTCSF', credit=['AL PACINO'], ccol=(20, 20, 20),
    stick=BAR('15 01983', top='CRIME', fill=(220, 236, 250), ink=(20, 40, 80)), ft='b', vbox=(204, 22, 32), fcol=WHT, fin=RENTAL,
    seed=1983)

# The In-Laws (1979): an old tape, the wedding-cake blue, the poster's white-and-pink the in-laws cut off it in its own colours, the two of them on the cake
std('the-in-laws-1979', ('grad', [(0, (140, 200, 230)), (.6, (200, 226, 236)), (1, (220, 220, 220))]), (230, 100, 170),
    LC([(0.04, 0.52, 0.965, 0.665)], 120, cuts=[or_cut(outline_cut(lambda a: (_sat(a) > .25) & (a[..., 0] > .6) & (a[..., 2] > .45) & (a[..., 1] < a[..., 0] - .15), close=0), key_cut(lambda a: ((((_sat(a) > .25) & (a[..., 0] > .6) & (a[..., 2] > .45) & (a[..., 1] < a[..., 0] - .15))) | ((_lum(a) > .93) & (_sat(a) < .08))) & _left(a, .24) & (np.arange(a.shape[0])[:, None] < a.shape[0] * .62)))]),
    photo=ph(0.5, 0.2, 0.5, 1.0), pb=(236, 110, 180), lg=(30, 30, 40), lw=.6, order='LPTCSF',
    credit=['PETER FALK', 'ALAN ARKIN'], ccol=(30, 30, 40), stick=PRC(['$0.99', 'COMEDY']), ft='c', fcol=(30, 30, 40), fin=OLD,
    seed=1979)

# About Elly (2009): the Caspian grey-green, white condensed capitals, Sepideh (no logo file: its company in type)
std('about-elly-2009', ('grad', [(0, (130, 150, 140)), (.6, (60, 70, 66)), (1, (16, 20, 18))]), WHT,
    L((0.435, 0.432, 0.962, 0.512), 90, WHT, mode='key', key=(210, 230, 234), t=(30, 70)),
    photo=ph(0.5, 0.88, 1.0, 0.35), pb=WHT, studio=['SIMAYE MEHR'], scol=WHT, order='lPTCF',
    credit=['AN ASGHAR FARHADI', 'FILM'], ccol=WHT, ft='b', vbox=WHT, vink=(60, 70, 66), fcol=(220, 226, 222), fin=WORN,
    seed=2009)

# Manhattan (1979): an old tape, white, the black skyline capitals, the couple on the bench under the bridge
std('manhattan-1979', ('grad', [(0, (244, 244, 244)), (.6, (222, 222, 222)), (1, (140, 140, 140))]), (20, 20, 20),
    L((0.18, 0.638, 0.82, 0.825), 130, (20, 20, 20), mode='dark'),
    photo=ph(0.5, 0.2, 1.0, 0.55), pb=(20, 20, 20), lg=(20, 20, 20), lw=.6, order='LPTCF',
    credit=['WOODY ALLEN', 'DIANE KEATON'], ccol=(20, 20, 20), ft='a', fcol=(20, 20, 20), fin=OLD, seed=1979)

# Trainspotting (1996): a real rental, the poster's orange and white, the white heavy lower case on orange, Renton
std('trainspotting-1996', ('solid', (230, 90, 20)), WHT,
    L((0.045, 0.878, 0.94, 0.983), 90, WHT, mode='key', key=(250, 250, 250), t=(30, 80)),
    photo=ph(0.55, 0.38, 0.6, 1.15), pb=WHT, lg=WHT, lw=.6, order='LPTSF', stick=RWD(), ft='d', vbox=WHT, vink=(230, 90, 20),
    fcol=WHT, fin=RENTAL, seed=1996)

# Blade Runner (1982): an old tape, the poster's night and neon, the red stencil capitals, Deckard
std('blade-runner-1982', ('grad', [(0, (40, 30, 30)), (.5, (16, 14, 20)), (1, (60, 20, 10))]), (226, 40, 30),
    L((0.045, 0.885, 0.96, 0.942), 90, (220, 40, 40), mode='key', key=(220, 50, 40), t=(70, 150)),
    photo=ph(0.6, 0.3, 0.6, 1.4), pb=(230, 44, 32), lg=WHT, lw=.6, order='LPTCSF', credit=['HARRISON FORD'], ccol=WHT,
    stick=BAR('10 01982', top='SCI-FI', fill=(250, 214, 60), ink=(30, 24, 20)), ft='a', fcol=(200, 196, 196), fin=OLD, seed=1982)

# Dawg Fight: white, black wide-spaced capitals, the backyard fighters
std('dawg-fight-2015', ('grad', [(0, (244, 244, 244)), (.6, (220, 220, 220)), (1, (140, 140, 140))]), (20, 20, 20),
    L((0.055, 0.21, 0.95, 0.26), 64, (20, 20, 20), mode='dark'),
    photo=ph(0.5, 0.78, 1.0, 0.6), pb=(20, 20, 20), lg=(20, 20, 20), lw=.6, order='LPTCF', credit=['A BILLY CORBEN', 'FILM'],
    ccol=(20, 20, 20), ft='b', vbox=(20, 20, 20), fcol=(20, 20, 20), fin=SLIP)

# Parched: the Rajasthan dusk orange, the gold serif capitals, Rani dancing
std('parched-2015', ('grad', [(0, (220, 140, 70)), (.5, (130, 70, 30)), (1, (30, 14, 6))]), (236, 216, 150),
    L((0.03, 0.815, 0.97, 0.918), 90, (226, 196, 110), mode='key', key=(210, 180, 100), t=(60, 130)),
    photo=ph(0.62, 0.38, 0.6, 1.15), pb=(240, 220, 154), lg=WHT, lw=.6, order='LPTCF', credit=['A LEENA YADAV', 'FILM'],
    ccol=WHT, ft='e', vbox=(240, 220, 154), vink=(130, 70, 30), fcol=WHT, fin=SLIP)

# The Handmaiden: black with the gold keyline, cream spaced capitals, Sook-hee and Lady Hideko
std('the-handmaiden-2016', ('grad', [(0, (40, 34, 30)), (.6, (14, 12, 10)), (1, (4, 4, 4))]), (230, 220, 190),
    [L((0.43, 0.06, 0.57, 0.088), 30, (226, 216, 196), mode='light'), L((0.05, 0.088, 0.95, 0.15), 76, (226, 216, 196), mode='light')],
    tgap=6, photo=ph(0.5, 0.42, 1.0, 0.8), pb=(200, 170, 90), lg=WHT, lw=.6, order='LPTCF', credit=['A PARK CHAN-WOOK', 'FILM'],
    ccol=(232, 222, 192), ft='a', vbox=(200, 170, 90), vink=(14, 12, 10), fcol=(200, 196, 186), fin=MINT,
    under=[frame((200, 170, 90), 8, 1.4)])

# The Scavengers (1992): the poster is Boca de Lixo's, so the spine is too: white, its black serif BOCA DE LIXO lifted (THE SCAVENGERS typeset under it: the English title isn't on the poster), the balloons and the vulture
std('the-scavengers-1992', ('grad', [(0, (246, 246, 244)), (.6, (224, 224, 220)), (1, (150, 150, 146))]), (20, 20, 20),
    [L((0.12, 0.05, 0.86, 0.11), 76, (20, 20, 20), mode='dark'), T('THE SCAVENGERS', 'her', 26, (20, 20, 20), track=.3)],
    tgap=8, photo=ph(0.5, 0.48, 0.7, 1.4), pb=(20, 20, 20), order='PTCF', credit=['UM FILME DE', 'EDUARDO COUTINHO'],
    ccol=(20, 20, 20), ft='b', fcol=(20, 20, 20), fin=OLD, seed=1992)

# Pink (2016): the courtroom's dark, the poster's hot-pink PINK with its clenched fists cut off it in its own colours, Deepak (no logo file: its company in type)
std('pink-2016', ('grad', [(0, (50, 40, 40)), (.6, (18, 14, 14)), (1, (4, 4, 4))]), (240, 30, 150),
    LC([(0.225, 0.7, 0.775, 0.845)], 130, cuts=[key_cut(lambda a: (_sat(a) > .4) & (a[..., 0] > .45) & (a[..., 2] > .25) & (a[..., 1] < a[..., 0] * .55))]),
    photo=ph(0.5, 0.25, 0.5, 1.5), pb=(244, 34, 156), studio=['NH STUDIOZ'], scol=WHT, order='lPTF', ft='c', vbox=(244, 34, 156),
    fcol=(200, 196, 196), fin=SLIP)

# Salaam Bombay! (1988): an old tape, black, white and grey serif capitals, Krishna at the window
std('salaam-bombay-1988', ('grad', [(0, (50, 40, 30)), (.6, (16, 12, 10)), (1, (4, 4, 4))]), WHT,
    L([(0.08, 0.1, 0.59, 0.17), (0.365, 0.168, 0.91, 0.235)], 76, [WHT, (190, 190, 190)], mode='light', gapf=.35),
    photo=ph(0.5, 0.52, 1.0, 0.85), pb=WHT, lg=WHT, lw=.6, order='LPTCSF', credit=['A FILM BY', 'MIRA NAIR'], ccol=WHT,
    stick=PRC(['$1.99', 'FOREIGN']), ft='b', fcol=(210, 200, 190), fin=OLD, seed=1988)


# =====================================================================================
# 2026 arrivals of 26 Nov 2026 (after key_cut, which two of them use)
# =====================================================================================

# Akira (1988): the poster's pale sky, AKIRA cut off it in its own black and red, Kaneda's bike up top.
# Credit from IMDb (director Katsuhiro Otomo); no logo file, so no studio line.
std('akira-1988', ('grad', [(0, (232, 238, 242)), (.6, (214, 224, 232)), (1, (176, 196, 214))]), (20, 20, 24),
    LC([(0.17, 0.675, 0.86, 0.92)], 150, cuts=[key_cut(lambda a: (_lum3(a) < .45) | ((a[..., 0] > .35) & (a[..., 1] < .3) & (a[..., 2] < .3)))]),
    photo=ph(0.5, 0.42, 0.44, 1.5), pb=(200, 30, 36), order='PTCSF', credit=['A FILM BY', 'KATSUHIRO ŌTOMO'], ccol=(150, 24, 30),
    stick=RWD(), ft='c', fcol=(20, 20, 24), fin=RENTAL, seed=1988)

# In the Line of Fire (1993): night-dark, the red stepped title cut off the poster and run on one line,
# Eastwood up top.  Label and cast from IMDb (Columbia Pictures; Clint Eastwood, John Malkovich).
# PARKED: the red title has dark scan lines through every letter on the poster, so key lifts (with gap
# closing) and a colour cut all came out broken; typeset in a heavy grotesque until Ian supplies the logo.
std('in-the-line-of-fire-1993', ('grad', [(0, (30, 32, 38)), (.6, (14, 14, 18)), (1, (6, 6, 8))]), (220, 30, 30),
    T('IN THE LINE OF FIRE', 'intbk', 86, (226, 30, 30), squeeze=.9, track=-.01),
    photo=ph(0.4, 0.27, 0.62, 1.25), pb=(220, 30, 30), studio=['COLUMBIA', 'PICTURES'], scol=(206, 206, 210), order='lPTCF',
    credit=['EASTWOOD', 'MALKOVICH'], ccol=(206, 206, 210), ft='b', fcol=(180, 180, 186), fin=RENTAL, seed=1993)

# Sundays (Los domingos, 2025): the poster's warm brown, its cream SUNDAYS lifted, her face below the title.
# Credit from IMDb (writer-director Alauda Ruiz de Azúa), in the film's own Spanish.
std('sundays-2025', ('grad', [(0, (92, 56, 44)), (.6, (62, 36, 28)), (1, (30, 16, 12))]), (240, 220, 170),
    L((0.255, 0.772, 0.755, 0.838), 92, (242, 224, 176), mode='key', key=(236, 214, 160), t=(55, 120), speck=.01),
    photo=ph(0.5, 0.36, 0.86, 1.15), pb=(236, 214, 160), order='TPCF', credit=['UNA PELÍCULA DE', 'ALAUDA RUIZ DE AZÚA'], ccol=(236, 214, 160),
    ft='d', fcol=(236, 214, 160), fin=MINT)

# Mystery Train (1989): the poster's midnight navy, the white condensed title lifted, the couple under the
# Memphis neon.  Label from IMDb's company credits (JVC Entertainment).
std('mystery-train-1989', ('solid', (14, 34, 64)), WHT,
    L((0.035, 0.065, 0.965, 0.215), 120, WHT, mode='light', speck=.01),
    photo=ph(0.55, 0.6, 1.0, 0.9), pb=(226, 60, 60), studio=['JVC'], scol=(206, 214, 230), order='lPTSF',
    stick=PRC(['$1.99', '2 NIGHTS']), ft='a', fcol=(206, 214, 230), fin=RENTAL, seed=1989)

# You Can See Everything (2026): skin-and-shadow warm dark, the two white lines lifted and joined, the blue eye.
# Label from IMDb (A24); a new-release dot over the picture.
# PARKED: the white lettering sits on near-white skin, so a white key lift and a white-and-unsaturated cut
# both lost letters (the T of EVERYTHING, the feet of the rest); typeset until Ian supplies the logo.
std('you-can-see-everything-2026', ('grad', [(0, (196, 160, 136)), (.35, (120, 90, 76)), (1, (26, 20, 18))]), WHT,
    T('YOU CAN SEE EVERYTHING', 'intsb', 84, WHT, track=-.01),
    photo=ph(0.6, 0.2, 0.9, 0.55), pb=WHT, studio=['A24'], scol=WHT, order='lPTF',
    dotst=(['NEW', 'RELEASE'], (250, 206, 40), (30, 30, 34)), ft='e', fcol=(236, 226, 216), fin=MINT)



# =====================================================================================
# 2026 arrivals of 1-13 Dec 2026
# =====================================================================================

# Extra Geography (2026): the poster's dark panelled wood, its sky-blue condensed serif cut whole and kept stacked
# (the two lines interlock on the poster: the a of Extra runs into the g of Geography, so they can't be split into
# one line), the two girls on the bed below the title.  Credit from IMDb (director Molly Manners).
std('extra-geography-2026', ('grad', [(0, (52, 38, 26)), (.6, (36, 26, 18)), (1, (18, 12, 8))]), (135, 189, 233),
    LC([(0.05, 0.255, 0.74, 0.548)], 230, cuts=[key_cut(lambda a: (a[..., 2] > .7) & (a[..., 2] - a[..., 0] > .12))]),
    photo=ph(0.45, 0.76, 0.7, 0.75), pb=(135, 189, 233), order='TPCF', credit=['A FILM BY', 'MOLLY MANNERS'], ccol=(150, 196, 236),
    ft='c', fcol=(190, 210, 230), fin=MINT, side=4)

# The Gallerist (2026): the poster's red, its cream THE / Gallerist lifted onto one line, Portman up top.
# No logo file and no line under the title.
std('the-gallerist-2026', ('grad', [(0, (170, 16, 30)), (.6, (140, 10, 24)), (1, (70, 6, 14))]), (254, 235, 173),
    L([(0.44, 0.716, 0.6, 0.763), (0.18, 0.77, 0.82, 0.858)], 92, (254, 235, 173), mode='key', key=(254, 235, 173), t=(60, 130), gapf=.3),
    photo=ph(0.27, 0.3, 0.55, 1.3), pb=(254, 235, 173), order='PTSF', stick=RWD(), ft='a', fcol=(250, 226, 180), fin=MINT)

# My Brother's Killer (2026): black, the man under the red light up top.  Credit from IMDb (director Rachel
# Mason), worded as the poster's own "a Rachel Mason film".
# PARKED: MY BROTHER'S is printed see-through over the rainbow-lit jacket, so a luminance lift and a colour-key
# cut both took the jacket with the letters (KILLER alone was clean); typeset in condensed caps in the poster's
# lavender and pink until Ian supplies the logo.
std('my-brother-s-killer-2026', ('solid', (8, 8, 10)), (226, 44, 104),
    TT([("MY BROTHER'S", (128, 116, 206)), ('KILLER', (226, 44, 104))], 'hcnb', 104, sp=.25),
    photo=ph(0.66, 0.33, 0.56, 1.05), pb=(226, 44, 104), order='PTCF', credit=['A RACHEL MASON', 'FILM'], ccol=(150, 140, 214),
    ft='e', fcol=(180, 176, 200), fin=MINT)

# Robot Dreams (2023): the marquee's cream into the sky's pale blue, the red ROBOT / DREAMS lifted onto one line,
# Dog and Robot on the sidewalk up top.  No logo file; a family dot (IMDb's genre) over the picture.
std('robot-dreams-2023', ('grad', [(0, (250, 244, 230)), (.6, (226, 236, 240)), (1, (180, 214, 232))]), (215, 45, 15),
    L([(0.35, 0.072, 0.645, 0.167), (0.313, 0.165, 0.678, 0.261)], 110, (215, 45, 15), mode='key', key=(215, 45, 15), t=(70, 150), gapf=.3),
    photo=ph(0.55, 0.64, 0.7, 1.2), pb=(215, 45, 15), order='PTF', dotst=(['FAMILY'], (60, 120, 200)),
    ft='d', fcol=(60, 70, 90), fin=MINT)

# Swimming Pool (2003): white card, the blue SWIMMING / POOL lifted onto one line, Rampling up top.
# Cast from IMDb (Charlotte Rampling, Ludivine Sagnier).
std('swimming-pool-2003', ('grad', [(0, (250, 250, 248)), (.7, (236, 242, 246)), (1, (196, 222, 238))]), (3, 90, 155),
    L([(0.025, 0.762, 0.475, 0.818), (0.025, 0.822, 0.475, 0.93)], 100, (3, 90, 155), mode='key', key=(3, 90, 155), t=(70, 150), gapf=.3),
    photo=ph(0.2, 0.2, 0.45, 1.2), pb=(3, 90, 155), order='PTCF', credit=['RAMPLING', 'SAGNIER'], ccol=(3, 90, 155),
    ft='b', fcol=(3, 90, 155), fin=SLIP, seed=2003)

# The Swimming Pool (La Piscine, 1969), on Ian's French poster (14 Dec 2026): the poster's white paper, its heavy black
# "la piscine" lifted, Delon's glare up top in a wide crop; Deray's credit as the poster prints it.
std('the-swimming-pool-1969', ('grad', [(0, (246, 244, 238)), (.6, (236, 232, 222)), (1, (170, 164, 150))]), (18, 18, 18),
    L((0.345, 0.89, 0.87, 0.957), 92, (18, 18, 18), mode='key', key=(15, 15, 15), t=(45, 105), speck=.016),
    photo=ph(0.5, 0.3, 0.9, 1.0), pb=(18, 18, 18), order='PTCF', credit=['UN FILM DE', 'JACQUES DERAY'], ccol=(18, 18, 18),
    ft='c', fcol=(18, 18, 18), fin=OLD, seed=1969)



# the Vault (vault-<decade>.json): its specs live in vault.py, in this same namespace
exec(compile(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'vault.py'), encoding='utf8').read(), 'vault.py', 'exec'))


# (Spine cut from the first poster, kept in spinegen/covers/ since Ian's new one-sheet replaced it on 14 Dec 2026.)
# Call Northside 777 (1948, a 2026 arrival of 13 Dec 2026; here, after vault.py, because it uses plate_cut): noir-dark, the yellow panel cut whole with its red CALL NORTHSIDE 777 and levelled,
# Stewart in his fedora up top; an ex-rental barcode.  (The whole yellow panel cut with plate_cut took Stewart's
# legs along with it, so the red lettering is cut alone, its script Call kept over NORTHSIDE 777 as on the poster,
# and levelled.)
std('call-northside-777-1948', ('grad', [(0, (255, 250, 120)), (.6, (250, 238, 90)), (1, (220, 196, 60))]), (230, 30, 10),
    LC([(0.04, 0.5, 0.95, 0.79)], 200, cuts=[comp_cut(lambda a: (a[..., 0] > .6) & (a[..., 1] < .35) & (a[..., 2] < .3), rot=-11.7)]),
    photo=ph(0.72, 0.25, 0.5, 1.4), pb=(40, 34, 30), order='PTSF', stick=BAR('48 07770', top='CRIME'), ft='a', fcol=(40, 34, 30),
    fin=RENTAL, seed=1948, cover='../spinegen/covers/call-northside-777-1948.jpg')


# ---- 2026 arrivals of 14-17 Dec 2026 (no logo files: director lines from the films' data) ----
# Point Blank (1967): black like the poster's ground, the red POINT / BLANK lifted onto one line, Marvin's
# upturned profile at the head in a tall crop.
std('point-blank-1967', ('grad', [(0, (20, 18, 18)), (.6, (12, 11, 11)), (1, (4, 4, 4))]), (214, 58, 62),
    L([(0.488, 0.789, 0.898, 0.859), (0.488, 0.858, 0.954, 0.927)], 110, (214, 58, 62), mode='key', key=(214, 58, 62), t=(70, 150), gapf=.3, valign='base'),
    photo=ph(0.74, 0.19, 0.52, 1.15), pb=(214, 58, 62), order='PTCSF', credit=['A JOHN BOORMAN FILM'], ccol=(226, 220, 210),
    stick=RWD(fill=(236, 226, 210), ink=(20, 16, 12)), ft='b', fcol=(214, 58, 62), fin=RENTAL, seed=1967)

# The Green Man (1956): the poster's yellow, its hand-lettered green THE / GREEN / MAN lifted onto one line,
# Alastair Sim's grin below the title.
std('the-green-man-1956', ('grad', [(0, (252, 228, 30)), (.6, (246, 218, 20)), (1, (214, 182, 16))]), (40, 120, 60),
    L([(0.028, 0.516, 0.139, 0.555), (0.028, 0.560, 0.469, 0.648), (0.214, 0.662, 0.498, 0.743)], 110, (30, 110, 56), mode='key', key=(40, 125, 60), t=(80, 160), gapf=.3, valign='base', speck=0),
    photo=ph(0.7, 0.45, 0.4, 1.1), pb=(150, 60, 140), order='TPCF', credit=['A ROBERT DAY FILM'], ccol=(30, 40, 30),
    ft='d', fcol=(30, 40, 30), fin=OLD, seed=1956)

# The Only Living Pickpocket in New York (2026): the dusk sky's slate blue, the two white lines lifted and
# joined, Turturro in his overcoat at the head.
std('the-only-living-pickpocket-in-new-york-2026', ('grad', [(0, (120, 140, 160)), (.5, (70, 78, 86)), (1, (36, 30, 26))]), WHT,
    L([(0.213, 0.088, 0.768, 0.140), (0.060, 0.142, 0.926, 0.194)], 110, WHT, mode='light', gapf=.35, valign='base', speck=.01),
    photo=ph(0.56, 0.41, 0.5, 1.1), pb=(236, 180, 90), order='PTCF', credit=['A FILM BY NOAH SEGAN'], ccol=(236, 228, 214),
    dotst=(['NEW', 'RELEASE'], (226, 70, 50)), ft='a', fcol=(236, 228, 214), fin=MINT)


# =====================================================================================
# Arrivals of 19-22 Dec 2026: 54 films in one CSV, most of them seen in earlier years and rated late, so their
# tapes sit on the 2020-2025 shelves and in the Vault as well as on 2026 (here, after vault.py, for comp_cut).
# No logo files (the VCR fetches none), so no studio marks and no typed studio labels; director lines come from
# the films' own TMDB data.  Every title is lifted or cut off its poster unless the comment says otherwise.
# =====================================================================================
def rect_cut(rgb):
    """an LC cut that keeps the whole box: a title printed on its own straight-edged plate"""
    return rgb, np.ones(rgb.shape[:2], np.float32)


def ccw_cut(cut):
    """an LC cut for lettering that already reads down the poster (Style Wars): cut, then turned level"""
    def fn(rgb):
        c, al = cut(rgb)
        return np.ascontiguousarray(np.rot90(c)), np.ascontiguousarray(np.rot90(al))
    return fn


def small_cut(cut, f):
    """an LC cut shrunk by f, so a tall piece doesn't make its neighbours tiny when a line is scaled together"""
    def fn(rgb):
        c, al = cut(rgb); sz = (max(1, int(c.shape[1] * f)), max(1, int(c.shape[0] * f)))
        return cv2.resize(c, sz, interpolation=cv2.INTER_AREA), cv2.resize(al.astype(np.float32), sz, interpolation=cv2.INTER_AREA)
    return fn


_wh = lambda v: (lambda a: a.min(2) > v)
_red = lambda a: (a[..., 0] > .5) & (a[..., 1] < .36) & (a[..., 2] < .36)
_gold = lambda a: (a[..., 0] > .42) & (a[..., 0] - a[..., 2] > .2)

# My Night at Maud's (1969): the poster's cream card, its small spaced capitals set as two lines so they hold at shelf size
std('my-night-at-maud-s-1969', ('grad', [(0, (240, 230, 208)), (.7, (228, 216, 190)), (1, (170, 158, 136))]), (40, 34, 30),
    [L((.19, .24, .495, .3), 56, (40, 34, 30), mode='key', key=(50, 42, 36), t=(75, 150)), L((.495, .24, .86, .3), 56, (40, 34, 30), mode='key', key=(50, 42, 36), t=(75, 150), speck=0, grow=.12)],
    photo=ph(.3, .71, .6, .8), pb=(40, 34, 30), order='PTCF', credit=['UN FILM D’ÉRIC', 'ROHMER'], ft='d', fin=OLD, seed=1969, tgap=26)
# Sidewalls (2011): white, the black lowercase lifted, a slice of the crowd below it
std('sidewalls-2011', ('solid', (246, 246, 244)), (16, 16, 18), L((0, .06, 1, .21), 120, (16, 16, 18), mode='key', key=(5, 5, 5), t=(80, 170)),
    photo=ph(.5, .62, .5, 1.75), pb=(16, 16, 18), order='TPCF', credit=['UNA PELÍCULA DE', 'GUSTAVO TARETTO'], ft='b', fin=SLIP)
# How the Grinch Stole Christmas! (1966): tree green, the white and red lettering cut line by line
_gr = lambda a: _red(a) | (a.min(2) > .7)
std('how-the-grinch-stole-christmas-1966', ('grad', [(0, (0, 120, 66)), (.6, (0, 92, 52)), (1, (0, 48, 30))]), WHT,
    [LC([(0, .12, .75, .35)], 86, cuts=[comp_cut(_gr, keep=lambda x, y: .28 < y < .63, minf=.03)]), LC([(0, .12, .75, .35)], 86, cuts=[comp_cut(_gr, keep=lambda x, y: .63 < y < .9 and x < .93, minf=.03)])],
    photo=ph(.68, .46, .46, 1.0), pb=(226, 40, 40), dotst=(['FAMILY'], (250, 190, 30), (30, 30, 30)), order='PTF', ft='c', fin=OLD, seed=1966, side=8)
# Louis C.K.: Live at the Beacon Theater (2011): stage navy, the white lines lifted
std('louis-c-k-live-at-the-beacon-theater-2011', ('grad', [(0, (34, 34, 74)), (.6, (18, 18, 40)), (1, (6, 6, 14))]), WHT,
    [L((.26, .6, .99, .722), 92, WHT, mode='key', key=(255, 255, 255), t=(70, 150)), L([(.26, .752, .99, .857), (.26, .862, .99, .93)], 44, (206, 210, 226), mode='key', key=(255, 255, 255), t=(80, 160))],
    photo=ph(.42, .26, .8, .72), pb=(206, 210, 226), order='PTF', ft='a', fin=SLIP)
# John Mulaney: New in Town (2012): brick orange, the pink NEW IN TOWN and blue name keyed
std('john-mulaney-new-in-town-2012', ('grad', [(0, (196, 104, 58)), (.6, (150, 70, 40)), (1, (70, 34, 24))]), (246, 208, 232),
    [L([(.045, .045, .345, .1455), (.045, .146, .176, .245), (.045, .2455, .43, .341)], 90, (246, 208, 232), mode='key', key=(246, 208, 232), t=(60, 120), gapf=.3), L([(.177, .146, .345, .195), (.177, .1955, .472, .2455)], 48, (150, 214, 244), mode='key', key=(150, 214, 244), t=(70, 130), gapf=.3)],
    photo=ph(.75, .2, .5, 1.2), pb=(246, 208, 232), studio=['STAND-UP', 'SPECIAL'], order='PTlF', ft='e', fin=SLIP)
# John Mulaney: The Comeback Kid (2015): the poster's paper, blue title and the name on its mustard plate
std('john-mulaney-the-comeback-kid-2015', ('grad', [(0, (228, 222, 210)), (.7, (216, 208, 194)), (1, (170, 160, 144))]), (16, 116, 170),
    [L((.155, .848, .865, .935), 88, (16, 116, 170), mode='key', key=(20, 125, 175), t=(80, 150)), L((.13, .755, .87, 0.848), 38, (236, 228, 212), mode='key', key=(236, 228, 214), t=(50, 100), plate=((214, 158, 44), 12, 8))],
    photo=ph(.48, .25, .72, 1.0), pb=(16, 116, 170), order='PTF', ft='b', fin=MINT, tgap=24)
# Anthony Jeselnik: Fire in the Maternity Ward (2019): fire red to gold; the white line lifted, his name cut from the halftone by its smoothness
std('anthony-jeselnik-fire-in-the-maternity-ward-2019', ('grad', [(0, (206, 120, 14)), (.35, (168, 60, 22)), (1, (84, 20, 24))]), WHT,
    [L((.05, .287, .985, .347), 66, WHT, mode='key', key=(255, 255, 250), t=(80, 150), speck=0), LC([(.05, .138, .97, .208), (.05, .209, .97, .282)], 54, gapf=.3, margin=0, cuts=[comp_cut(lambda a: cv2.morphologyEx(a[..., 0], cv2.MORPH_OPEN, np.ones((21, 21), np.uint8)) > .84, minf=.1)] * 2)],
    photo=ph(.5, .61, .62, 1.1), pb=(252, 196, 10), order='TPF', ft='a', fcol=(250, 226, 180), fin=MINT)
# CODA (2021): sky blue down to the dock's gold, the thin white title lifted
std('coda-2021', ('grad', [(0, (56, 150, 204)), (.55, (120, 178, 204)), (1, (226, 184, 112))]), WHT, L((.2, .18, .8, .31), 118, WHT, mode='key', key=(255, 255, 255), t=(60, 125), grow=.12),
    photo=ph(.55, .67, .86, .6), pb=WHT, order='PTF', dotst=(['DRAMA'], (214, 70, 50)), ft='d', fcol=(30, 50, 70), fin=MINT)
# Anthony Jeselnik: Bones and All (2024): black, the gold lettering cut in its own colours
std('anthony-jeselnik-bones-and-all-2024', ('grad', [(0, (70, 8, 10)), (.5, (28, 8, 8)), (1, (8, 6, 6))]), (238, 184, 74),
    [LC([(.19, .845, .82, .9)], 76, cuts=[key_cut(_gold)]), LC([(.19, .68, .79, .757), (.19, .76, .795, .842)], 56, cuts=[comp_cut(lambda a: _gold(a) & (a[..., 1] > .3), minf=.05)] * 2)],
    photo=ph(.55, .27, .6, .9), pb=(238, 184, 74), order='PTCF', credit=['STAND-UP SPECIAL'], ft='c', fin=MINT)
# Pee-wee as Himself (2025): grey suit, the white and sky-blue title lifted, the bow tie in the mirror
std('pee-wee-as-himself-2025', ('grad', [(0, (112, 112, 122)), (.6, (82, 82, 94)), (1, (40, 40, 50))]), WHT,
    LC([(.03, .02, .463, .095), (.467, .02, .97, .095)], 84, gapf=.3, cuts=[key_cut(_wh(.78)), key_cut(lambda a: (a[..., 2] > .8) & (a[..., 2] - a[..., 0] > .12))]),
    photo=ph(.71, .37, .52, 1.3), pb=(206, 30, 40), order='PTF', dotst=(['DOCU'], (206, 30, 40)), ft='a', fin=MINT)
# Style Wars (1984): black, the title already runs down the poster: cut and turned, a strip of tagged cars at the head
std('style-wars-1984', ('solid', (10, 10, 12)), WHT, LC([(.83, .095, 1, .66)], 128, cuts=[ccw_cut(key_cut(_wh(.45)))]),
    photo=ph(.4, .49, .76, 1.55), pb=(60, 60, 64), order='PTF', ft='e', fin=RENTAL, seed=1984)
# Christmas Every Day (1996): white card, the red serif lifted as two lines
std('christmas-every-day-1996', ('grad', [(0, (250, 250, 248)), (.7, (240, 238, 234)), (1, (206, 200, 194))]), (182, 28, 8),
    [L((.02, .595, .98, .735), 72, (182, 28, 8), mode='key', key=(184, 28, 6), t=(80, 150)), L((.02, .733, .98, .905), 88, (182, 28, 8), mode='key', key=(184, 28, 6), t=(80, 150))],
    photo=ph(.5, .17, .84, .55), pb=(182, 28, 8), order='PTSF', stick=RWD(fill=(40, 110, 60), ink=(250, 246, 236)), ft='b', fin=RENTAL, seed=1996)

# The Green River Killer: Mind of a Monster (2020): the wall's pale grey, the dark lettering lifted
std('the-green-river-killer-mind-of-a-monster-2020', ('grad', [(0, (222, 222, 216)), (.7, (200, 200, 192)), (1, (130, 134, 128))]), (24, 38, 42),
    [L([(.53, .775, .95, .825), (.53, .825, .95, .908)], 84, (24, 38, 42), mode='key', key=(22, 36, 40), t=(80, 150)), L((.53, .927, .95, .977), 42, (24, 38, 42), mode='key', key=(22, 36, 40), t=(90, 170))],
    photo=ph(.36, .48, .72, .62), pb=(24, 38, 42), order='PTF', ft='c', fin=MINT)
# Black Bird (2022): cell-block black, the worn white serif lifted
std('black-bird-2022', ('grad', [(0, (46, 52, 46)), (.5, (20, 24, 24)), (1, (6, 7, 8))]), (226, 228, 232),
    L([(.15, .74, .87, .82), (.24, .835, .77, .915)], 86, (226, 228, 232), mode='key', key=(232, 234, 240), t=(80, 150), gapf=.7),
    photo=ph(.55, .32, .8, .85), pb=(150, 150, 130), order='TPF', ft='d', fin=MINT)
# A Fish Called Wanda (1988): white, the blue serif lifted from between its rules onto one line
std('a-fish-called-wanda-1988', ('solid', (248, 248, 246)), (38, 98, 168),
    L([(.475, .083, .545, .1265), (.2, .1325, .8, .1835), (.33, .1905, .7, .238)], 82, (38, 98, 168), mode='key', key=(50, 105, 170), t=(75, 150), gapf=.4),
    photo=ph(.5, .46, .62, .98), pb=(38, 98, 168), order='PTF', ft='b', fcol=(30, 40, 60), fin=RENTAL, seed=1988)
# To Live and Die in L.A. (1985): sunset orange into black, LIVE / DIE lifted white, the scrawled red LA cut whole
std('to-live-and-die-in-l-a-1985', ('grad', [(0, (244, 150, 30)), (.5, (226, 104, 20)), (.8, (90, 34, 14)), (1, (10, 8, 8))]), WHT,
    LC([(.185, .3135, .225, .3295), (.1, .3295, .3, .3895), (.165, .3895, .24, .4005), (.1, .402, .3, .461), (.15, .463, .205, .481), (.06, .447, .37, .588)], 118, gapf=.12, valign='mid', margin=0,
       cuts=[key_cut(_wh(.7))] * 5 + [small_cut(comp_cut(lambda a: ((a[..., 0] > .7) & (a[..., 1] < .27)), minf=.03, close=5), .6)]),
    photo=ph(.58, .68, .42, 1.4), pb=(20, 14, 12), order='PTCF', credit=['A WILLIAM', 'FRIEDKIN FILM'], ft='a', fcol=(250, 210, 150), fin=RENTAL, seed=1985)
# Gosford Park (2001): butler's navy, the white serif lifted onto one line, the roses at the head
std('gosford-park-2001', ('grad', [(0, (16, 18, 44)), (.6, (8, 10, 28)), (1, (4, 4, 14))]), WHT,
    L([(.155, .262, .845, .342), (.33, .337, .7, .418)], 80, WHT, mode='key', key=(255, 255, 255), t=(90, 170), gapf=.35),
    photo=ph(.5, .1, 1.0, .3), pb=(222, 180, 50), order='PTCF', credit=['A ROBERT ALTMAN', 'FILM'], ccol=(222, 180, 50), ft='c', fcol=(222, 180, 50), fin=SLIP, seed=2001)
# Youth in Revolt (2009): cardboard, the ransom-note letters cut whole
std('youth-in-revolt-2009', ('grad', [(0, (204, 150, 88)), (.7, (188, 130, 70)), (1, (130, 84, 44))]), (30, 24, 22),
    LC([(.05, .858, .95, .965)], 112, cuts=[comp_cut(lambda a: np.sqrt(((a - np.array([.76, .53, .29], np.float32)) ** 2).sum(2)) > .27, close=9, fillh=True, minf=.05)]),
    photo=ph(.42, .43, .84, .95), pb=(206, 34, 40), order='PTF', ft='e', fin=SLIP)
# Chris Claremont's X-Men (2018): black, the halftone yellow cut whole, his name lifted beside it
std('chris-claremont-s-x-men-2018', ('grad', [(0, (12, 12, 26)), (.6, (6, 6, 12)), (1, (2, 2, 4))]), (252, 204, 10),
    [LC([(.12, .121, .88, .262)], 104, cuts=[comp_cut(lambda a: (a[..., 0] > .35) & (a[..., 1] > .25) & (a[..., 2] < .3), close=9, minf=.02)]), L((.12, .06, .88, .119), 44, WHT, mode='key', key=(255, 255, 255), t=(90, 170), speck=0)],
    photo=ph(.55, .62, .9, .72), pb=(252, 204, 10), order='TPCF', credit=['A DOCUMENTARY BY', 'PATRICK MEANEY'], ccol=WHT, ft='b', fin=MINT)
# A Beautiful Day in the Neighborhood (2019): cardigan red, the fine white capitals lifted as two lines
std('a-beautiful-day-in-the-neighborhood-2019', ('grad', [(0, (176, 28, 44)), (.6, (140, 18, 34)), (1, (62, 8, 18))]), WHT,
    [L([(.1, .75, .15, .77), (.045, .772, .72, .816)], 54, WHT, mode='key', key=(255, 255, 255), t=(70, 140), speck=0, grow=.1), L([(.1, .82, .23, .84), (.235, .82, .96, .864)], 54, WHT, mode='key', key=(255, 255, 255), t=(70, 140), speck=0, grow=.1)],
    photo=ph(.5, .27, .64, 1.25), pb=WHT, order='PTF', ft='a', fin=MINT, tgap=24)
# The Mystery of D.B. Cooper (2020): the poster's orange, its stencilled cream words lifted as two lines
std('the-mystery-of-d-b-cooper-2020', ('grad', [(0, (244, 104, 50)), (.7, (232, 88, 38)), (1, (150, 50, 22))]), (244, 232, 212),
    [L([(.06, .208, .42, .317), (.06, .32, .8, .43), (.06, .432, .4, .54)], 66, (244, 232, 212), mode='key', key=(244, 230, 210), t=(80, 150), gapf=.3), L([(.06, .548, .4, .655), (.06, .66, .68, .768)], 66, (244, 232, 212), mode='key', key=(244, 230, 210), t=(80, 150), gapf=.3)],
    photo=ph(.51, .1, .5, .55), pb=(30, 26, 26), order='PTCF', credit=['A FILM BY', 'JOHN DOWER'], ccol=(40, 24, 20), ft='d', fcol=(40, 24, 20), fin=MINT)
# Murdered and Missing in Montana (2021): cold teal, the yellow line and white slab lifted
std('murdered-and-missing-in-montana-2021', ('grad', [(0, (92, 164, 172)), (.5, (32, 88, 112)), (1, (10, 28, 48))]), (246, 236, 50),
    [L((.03, .49, .98, .5385), 50, (246, 236, 50), mode='key', key=(246, 236, 50), t=(80, 150)), LC([(.3, .54, .363, .565), (.365, .54, .92, .585)], 72, gapf=.2, cuts=[key_cut(lambda a: (a[..., 0] > .6) & (a[..., 2] < .5)), comp_cut(_wh(.68), minf=.01)])],
    photo=ph(.5, .22, .7, 1.05), pb=WHT, order='PTF', ft='b', fin=MINT, tgap=18)
# Girl in the Picture (2022): old-photo brown, the yellow capitals lifted onto one line
std('girl-in-the-picture-2022', ('grad', [(0, (120, 96, 52)), (.5, (72, 54, 28)), (1, (26, 18, 10))]), (226, 220, 76),
    L([(.32, .35, .665, .462), (.19, .47, .665, .582), (.04, .586, .665, .71)], 84, (226, 220, 76), mode='key', key=(226, 220, 76), t=(55, 105), gapf=.4),
    photo=ph(.85, .5, .3, 1.6), pb=(226, 220, 76), order='PTCF', credit=['A TRUE-CRIME', 'DOCUMENTARY'], ft='e', fin=MINT)
# South Park: Joining the Panderverse (2023): snow blue; the white block letters cut and edged in the poster's own shadow blue
std('south-park-joining-the-panderverse-2023', ('grad', [(0, (150, 206, 232)), (.6, (104, 160, 200)), (1, (60, 84, 130))]), WHT,
    [LC([(.1, .528, .9, .652), (.07, .655, .93, .812)], 92, gapf=.2, margin=0, outline=((58, 62, 108), 3), cuts=[comp_cut(_wh(.93), top=5), comp_cut(_wh(.93), top=4)]), LC([(.075, .814, .928, .854)], 40, margin=0, outline=((40, 44, 80), 2), cuts=[comp_cut(_wh(.8), keep=lambda x, y: y < .8, minf=.05)])],
    photo=ph(.5, .26, .84, .7), pb=WHT, order='PTF', dotst=(['COMEDY'], (240, 110, 30)), ft='c', fcol=(20, 30, 60), fin=MINT)

# The Lie: The Murder of Grace Millane (2024): mosaic slate, THE LIE on its red plate, the line below lifted white
std('the-lie-the-murder-of-grace-millane-2024', ('grad', [(0, (92, 120, 130)), (.5, (40, 58, 66)), (1, (12, 20, 26))]), WHT,
    [LC([(.0775, .7915, .7625, .909)], 104, cuts=[rect_cut]), L((.075, .92, .775, .957), 36, WHT, mode='key', key=(255, 255, 255), t=(90, 170), speck=0)],
    photo=ph(.76, .4, .48, 1.3), pb=(206, 28, 36), order='TPF', ft='a', fin=MINT)
# Hot Rod (2007): white, the red arch of the title lifted with its black shadow, Rod and his jump
std('hot-rod-2007', ('solid', (248, 248, 246)), (218, 32, 38), LC([(.06, .075, .93, .245)], 132, cuts=[comp_cut(lambda a: (a[..., 0] > .6) & (a[..., 1] < .4) & (a[..., 2] < .4), minf=.1)], outline=((26, 22, 24), 1.2)),
    photo=ph(.5, .43, .7, 1.0), pb=(218, 32, 38), order='PTF', ft='b', fcol=(26, 22, 24), fin=SLIP)
# Total Recall (1990): deep space, the white capitals lifted onto one line, the blue eye
std('total-recall-1990', ('grad', [(0, (20, 60, 110)), (.4, (8, 18, 40)), (1, (2, 2, 6))]), WHT,
    L([(.06, .495, .46, .6), (.04, .602, .48, .69)], 92, WHT, mode='key', key=(255, 255, 255), t=(90, 170), gapf=.45),
    photo=ph(.72, .31, .56, .7), pb=(80, 160, 210), order='PTCSF', credit=['A PAUL', 'VERHOEVEN FILM'], ccol=(150, 200, 230), stick=RWD(), ft='d', fcol=(150, 200, 230), fin=RENTAL, seed=1990)
# The Rocky Horror Picture Show (1975): black, the dripping red cut line by line, the lips
_rh = lambda a: (a[..., 0] > .33)
std('the-rocky-horror-picture-show-1975', ('solid', (8, 6, 8)), (214, 16, 20),
    LC([(.03, .055, .97, .345)], 165, cuts=[key_cut(_rh)]),
    photo=ph(.5, .56, .94, .62), pb=(214, 16, 20), order='PTSF', stick=BAR('75 01313', top='CULT', fill=(226, 190, 60)), ft='a', fin=RENTAL, seed=1975, side=6)
# The Last Boy Scout (1991): black under the fireball, THE LAST in its gold and the brushed red cut with its gold edge
std('the-last-boy-scout-1991', ('grad', [(0, (232, 160, 50)), (.3, (120, 60, 20)), (.6, (24, 14, 10)), (1, (6, 5, 5))]), (232, 86, 56),
    LC([(.37, .841, .84, .876), (.19, .886, 1, .993)], 108, gapf=.2, margin=0, cuts=[key_cut(lambda a: (a[..., 0] > .55) & (a[..., 1] > .45) & (a[..., 2] < .55)), key_cut(lambda a: (a[..., 0] > .45) & (a[..., 0] - a[..., 2] > .15))]),
    photo=ph(.55, .28, .9, .95), pb=(20, 12, 10), order='PTSF', stick=PRC(['$2.50', 'ACTION']), ft='e', fcol=(236, 190, 90), fin=RENTAL, seed=1991)
# True Lies (1994): black, True / grenade / Lies cut whole
std('true-lies-1994', ('grad', [(0, (40, 40, 48)), (.4, (14, 14, 18)), (1, (4, 4, 5))]), WHT,
    LC([(.04, .1, .95, .268)], 116, cuts=[comp_cut(lambda a: a.max(2) > .2, minf=.02, close=5)]),
    photo=ph(.6, .5, .64, 1.1), pb=(206, 24, 30), order='PTCF', credit=['A JAMES CAMERON', 'FILM'], ft='c', fin=RENTAL, seed=1994)
# Oh, Hello on Broadway (2017): theatre dark, the marquee bulbs cut in their own light
std('oh-hello-on-broadway-2017', ('grad', [(0, (92, 46, 26)), (.5, (44, 20, 22)), (1, (12, 6, 10))]), (250, 226, 180),
    [LC([(.02, .775, .98, .895)], 84, cuts=[key_cut(lambda a: a @ np.array([.3, .59, .11], np.float32) > .42)]), LC([(.02, .902, .98, .99)], 60, margin=0, cuts=[key_cut(lambda a: a @ np.array([.3, .59, .11], np.float32) > .42)])],
    photo=ph(.5, .36, .62, 1.6), pb=(250, 200, 110), order='PTF', ft='d', fin=MINT)
# Wind River (2017): night-snow navy, the white serif lifted onto one line
std('wind-river-2017', ('grad', [(0, (170, 182, 200)), (.35, (52, 66, 96)), (1, (10, 18, 38))]), WHT,
    L([(.31, .733, .69, .789), (.24, .7895, .71, .843)], 88, WHT, mode='key', key=(255, 255, 255), t=(80, 160), gapf=.3),
    photo=ph(.5, .28, 1.0, .72), pb=WHT, order='TPCF', credit=['A TAYLOR', 'SHERIDAN FILM'], ft='a', fin=MINT)
# The Bob's Burgers Movie (2022): mustard yellow, the three signs overlap on the poster, so they are cut whole and kept stacked
_by = lambda a: np.sqrt(((a - np.array([.965, .875, .15], np.float32)) ** 2).sum(2)) > .3
std('the-bob-s-burgers-movie-2022', ('solid', (246, 223, 38)), (30, 24, 22),
    LC([(.19, .685, .82, .892)], 170, cuts=[comp_cut(_by, fillh=True, top=1, close=5)]),
    photo=ph(.5, .38, .84, 1.0), pb=(206, 34, 40), order='PTF', ft='b', fin=MINT, side=4)
# 50 Seconds: The Fernando Báez Sosa Case (2025): the photo's grey-green, its yellow plate and the white lines lifted
std('50-seconds-the-fernando-baez-sosa-case-2025', ('grad', [(0, (150, 130, 104)), (.5, (92, 98, 96)), (1, (34, 38, 42))]), WHT,
    [LC([(.0865, .8315, .449, .8825), (.455, .834, .58, .8785)], 66, gapf=.2, cuts=[rect_cut, key_cut(_wh(.8))]), L((.075, .885, .935, .95), 52, WHT, mode='key', key=(255, 255, 255), t=(70, 130), speck=0)],
    photo=ph(.55, .3, .56, 1.15), pb=(250, 206, 40), order='PTF', ft='e', fin=MINT)
# Caddyshack (1980): fairway green, the yellow slab lifted, the foursome
std('caddyshack-1980', ('grad', [(0, (10, 122, 66)), (.6, (4, 92, 48)), (1, (2, 44, 26))]), (228, 226, 26),
    L((0, .76, 1, .885), 126, (228, 226, 26), mode='key', key=(226, 224, 30), t=(90, 160)),
    photo=ph(.5, .5, .72, .9), pb=(228, 226, 26), order='PTSF', stick=BAR('80 01972', top='COMEDY', fill=(236, 232, 214)), ft='a', fin=RENTAL, seed=1980)
# Waiting... (2005): white plate, the ketchup script cut in its own gloss
std('waiting-2005', ('grad', [(0, (248, 246, 242)), (.7, (240, 238, 232)), (1, (214, 210, 204))]), (190, 20, 16),
    LC([(0, .495, 1, .7)], 150, cuts=[comp_cut(lambda a: (a[..., 0] > .3) & (a[..., 0] - a[..., 1] > .25) & (a[..., 0] - a[..., 2] > .25), minf=.008, close=9, keep=lambda x, y: not (y > .72 and .3 < x < .93))]),
    photo=ph(.4, .27, .8, .62), pb=(190, 20, 16), order='PTF', ft='c', fcol=(60, 20, 16), fin=SLIP)

# Cruel Gun Story (1964): brushed grey, the pale italic lifted onto one line
std('cruel-gun-story-1964', ('grad', [(0, (120, 126, 118)), (.5, (78, 84, 80)), (1, (26, 28, 28))]), (232, 234, 222),
    L([(.52, .085, 1, .16), (.52, .165, .84, .238), (.52, .242, 1, .315)], 78, (232, 234, 222), mode='key', key=(228, 232, 220), t=(45, 85), gapf=.35),
    photo=ph(.26, .42, .5, 1.4), pb=(232, 234, 222), order='PTCF', credit=['A FILM BY', 'TAKUMI FURUKAWA'], ft='b', fin=OLD, seed=1964)
# Twilight (1998): white, the tall black serif lifted, the gun-shaped portrait below
std('twilight-1998', ('solid', (248, 246, 246)), (14, 14, 14), L((.39, .835, .96, .965), 118, (14, 14, 14), mode='key', key=(5, 5, 5), t=(90, 180), speck=0),
    photo=ph(.52, .33, .5, 1.7), pb=(14, 14, 14), order='TPSF', stick=PRC(['$1.99', '2 NIGHTS']), ft='d', fin=RENTAL, seed=1998)
# Venom (2018): black, the chrome lettering cut in its own metal
std('venom-2018', ('grad', [(0, (52, 60, 84)), (.4, (20, 24, 36)), (1, (4, 4, 8))]), (206, 212, 222),
    LC([(.25, .81, .74, .963)], 160, cuts=[comp_cut(lambda a: a.max(2) > .25, close=9, fillh=False, minf=.12)]),
    photo=ph(.5, .42, .9, 1.15), pb=(150, 160, 180), order='PTF', ft='e', fin=MINT)
# John Wick: Chapter 3 - Parabellum (2019): neon orange to magenta, JOHN 3 WICK cut, the white lines lifted
_pu = lambda a: (a[..., 0] < .55) & (a[..., 1] < .27) & (a[..., 2] > .22)
std('john-wick-chapter-3-parabellum-2019', ('grad', [(0, (250, 178, 40)), (.5, (244, 96, 60)), (1, (190, 10, 84))]), WHT,
    [LC([(.165, .517, .437, .608), (.44, .485, .562, .6185), (.562, .517, .84, .608)], 122, gapf=.05, cuts=[comp_cut(_pu, minf=.2), comp_cut(_wh(.8), top=1), comp_cut(_pu, minf=.2)]),
     L([(.34, .447, .67, .4835), (.27, .6195, .74, .656)], 34, WHT, mode='key', key=(255, 255, 255), t=(80, 140), gapf=1.2, speck=0)],
    photo=ph(.66, .17, .5, 1.0), pb=(70, 24, 100), order='PTF', ft='a', fcol=(60, 16, 70), fin=MINT, tgap=8)
# No Sudden Move (2021): green-black, the white italic slab lifted from its three steps onto one line
std('no-sudden-move-2021', ('grad', [(0, (10, 62, 66)), (.5, (8, 38, 42)), (1, (3, 12, 14))]), WHT,
    L([(.085, .655, .3, .713), (.21, .722, .81, .783), (.555, .788, .97, .848)], 84, WHT, mode='key', key=(255, 255, 255), t=(70, 140), gapf=.45, speck=0),
    photo=ph(.5, .28, .92, .65), pb=(120, 180, 176), order='PTCF', credit=['DIRECTED BY', 'STEVEN SODERBERGH'], ccol=(170, 206, 204), ft='c', fin=MINT)
# The Surfer (2025): sunburnt red, the yellow script and its dark shadow cut whole, kept stacked as on the poster
std('the-surfer-2025', ('grad', [(0, (214, 74, 36)), (.6, (190, 48, 34)), (1, (110, 22, 22))]), (250, 190, 36),
    LC([(.23, .793, .83, .967)], 160, cuts=[comp_cut(lambda a: (a[..., 1] > .48) | (a[..., 0] < .33), close=5, minf=.03)]),
    photo=ph(.5, .43, .74, 1.2), pb=(250, 190, 36), order='PTF', ft='b', fin=MINT, side=6)
# The Idiots (1998): grass green, the plain white capitals lifted, the three heads from behind
std('the-idiots-1998', ('grad', [(0, (104, 130, 40)), (.5, (48, 78, 22)), (1, (14, 26, 8))]), WHT,
    L((.05, .795, .945, .9), 96, WHT, mode='key', key=(255, 255, 255), t=(55, 110)),
    photo=ph(.36, .2, .62, .7), pb=WHT, order='PTCF', credit=['EN FILM AF', 'LARS VON TRIER'], ft='d', fin=RENTAL, seed=1998)
# Houseguest (1995): sky, the red title cut with its blue roof and edge
std('houseguest-1995', ('grad', [(0, (150, 184, 222)), (.5, (206, 222, 238)), (1, (240, 240, 240))]), (222, 28, 40),
    LC([(.05, .675, .72, .785)], 112, cuts=[comp_cut(lambda a: ((a[..., 0] > .6) & (a[..., 1] < .45)) | ((a[..., 2] - a[..., 0] > .28)), close=3, minf=.02)]),
    photo=ph(.33, .38, .56, .8), pb=(222, 28, 40), order='TPSF', stick=RWD(fill=(250, 214, 60)), ft='a', fcol=(24, 60, 120), fin=RENTAL, seed=1995)
# The Bad Guys (2022): white into the haze, the hand-lettered orange cut word by word
_or = lambda a: (a[..., 0] > .75) & (a[..., 1] < .62) & (a[..., 2] < .4)
std('the-bad-guys-2022', ('grad', [(0, (250, 248, 240)), (.6, (248, 232, 190)), (1, (226, 176, 90))]), (240, 106, 32),
    LC([(.24, .07, .74, .33)] * 3, 108, gapf=.18, cuts=[comp_cut(_or, keep=lambda x, y: y < .55 and x < .25, minf=.01), comp_cut(_or, keep=lambda x, y: y < .52 and x >= .25), comp_cut(_or, keep=lambda x, y: y >= .52)]),
    photo=ph(.5, .65, .72, .75), pb=(240, 106, 32), order='PTF', dotst=(['FAMILY'], (30, 110, 160)), ft='e', fcol=(70, 36, 16), fin=MINT)
# See How They Run (2022): programme cream, the claret lettering cut and levelled as two lines
_cl = lambda a: (a[..., 0] > .42) & (a[..., 1] < .3) & (a[..., 2] < .32)
std('see-how-they-run-2022', ('grad', [(0, (248, 238, 222)), (.7, (240, 226, 204)), (1, (196, 176, 148))]), (166, 10, 30),
    [LC([(.2, .48, .78, .67)], 82, cuts=[comp_cut(_cl, keep=lambda x, y: y < .53 - .12 * (x - .5), rot=-8, minf=.08)]), LC([(.2, .48, .78, .67)], 82, cuts=[comp_cut(_cl, keep=lambda x, y: y >= .53 - .12 * (x - .5), rot=-8, minf=.08)])],
    photo=ph(.5, .29, .9, .6), pb=(166, 10, 30), order='PTF', ft='c', fcol=(60, 20, 24), fin=MINT)
# Fight or Flight (2025): the poster's blue, the slanted yellow cut and levelled onto one line
_ye = lambda a: (a[..., 0] > .65) & (a[..., 1] > .65) & (a[..., 2] < .45)
std('fight-or-flight-2025', ('grad', [(0, (0, 164, 192)), (.6, (0, 134, 166)), (1, (0, 62, 92))]), (232, 226, 50),
    LC([(.15, .05, .84, .4)] * 2, 112, gapf=.3, valign='base', cuts=[comp_cut(_ye, keep=lambda x, y: y < .5 - .45 * (x - .5) and y < .7, rot=-19, minf=.05), comp_cut(_ye, keep=lambda x, y: y >= .5 - .45 * (x - .5) and y < .9 and x > .27, rot=-19, minf=.05)]),
    photo=ph(.28, .535, .5, 1.0), pb=(232, 226, 50), order='PTF', ft='b', fin=MINT)
# Den of Thieves 2: Pantera (2025): concrete white, the red title lifted, PANTERA knocked out of its bar
_dr = lambda a: (a[..., 0] > .4) & (a[..., 1] < .3) & (a[..., 2] < .32)
std('den-of-thieves-2-pantera-2025', ('grad', [(0, (238, 236, 234)), (.7, (218, 214, 212)), (1, (150, 146, 146))]), (172, 24, 30),
    [L((.17, .795, .82, .885), 92, (172, 24, 30), mode='key', key=(172, 26, 32), t=(70, 130)), LC([(.3, .887, .705, .917)], 40, cuts=[key_cut(_dr)])],
    photo=ph(.5, .34, .8, 1.0), pb=(24, 22, 22), order='PTF', ft='d', fcol=(30, 26, 26), fin=MINT, tgap=20)

# Memory (2022): night blue; the letters fade on the poster, so each is lifted against its own ground, the bullet hole as the O
std('memory-2022', ('grad', [(0, (50, 66, 88)), (.5, (20, 26, 38)), (1, (4, 5, 8))]), (220, 226, 234),
    L([(.06, .22, .15, .285), (.225, .22, .29, .285), (.36, .22, .455, .285), (.5, .205, .65, .29), (.7, .22, .785, .285), (.85, .22, .945, .285)], 104, (220, 226, 234), mode='light', gapf=.42, valign='mid', speck=.01),
    photo=ph(.4, .51, .6, 1.0), pb=(130, 146, 168), order='PTF', ft='a', fin=MINT)
# The Pickup (2025): white, the green title cut in its own colour.  PARKED: banknotes and a cap cross the K, U and P
# on the poster, so the cut has bites out of those letters until Ian supplies the logo.
_gn = lambda a: (a[..., 1] > .28) & (a[..., 1] - a[..., 0] > .15) & (a[..., 1] - a[..., 2] > .15)
std('the-pickup-2025', ('grad', [(0, (246, 246, 244)), (.7, (232, 234, 230)), (1, (178, 184, 178))]), (10, 124, 16),
    LC([(.12, .075, .29, .1), (.05, .112, .96, .275)], 124, gapf=.12, cuts=[key_cut(_gn), comp_cut(_gn, minf=.05)]),
    photo=ph(.5, .52, .84, .85), pb=(10, 124, 16), order='TPF', ft='c', fcol=(20, 50, 24), fin=MINT)
# Absolution (2024): concrete dark, the white slanted title cut and levelled
std('absolution-2024', ('grad', [(0, (124, 114, 106)), (.45, (58, 52, 52)), (1, (16, 14, 16))]), WHT,
    LC([(.02, .455, .97, .7)], 116, cuts=[comp_cut(_wh(.78), rot=-9, minf=.08)]),
    photo=ph(.5, .22, .6, 1.0), pb=(196, 40, 40), order='PTF', ft='e', fin=MINT)
# Amsterdam (2022): bottle green to black, the gold capitals lifted
std('amsterdam-2022', ('grad', [(0, (10, 74, 48)), (.5, (8, 40, 28)), (1, (6, 10, 8))]), (244, 190, 66),
    L((.08, .75, .93, .85), 98, (244, 190, 66), mode='key', key=(244, 190, 66), t=(90, 160)),
    photo=ph(.5, .22, .98, .8), pb=(244, 190, 66), order='PTCF', credit=['A DAVID O.', 'RUSSELL FILM'], ft='a', fin=MINT)
# Drop (2025): alarm red, the cream block lifted
std('drop-2025', ('grad', [(0, (244, 8, 14)), (.6, (206, 4, 14)), (1, (60, 0, 8))]), (244, 242, 228),
    L((.24, .735, .76, .92), 142, (244, 242, 228), mode='key', key=(242, 240, 228), t=(110, 200)),
    photo=ph(.55, .3, .6, 1.5), pb=(40, 60, 220), order='PTF', ft='b', fin=MINT)
# Happy Gilmore 2 (2025): black, the gold HAPPY GILMORE II cut in its own gradient
std('happy-gilmore-2-2025', ('grad', [(0, (24, 24, 26)), (.6, (12, 12, 14)), (1, (4, 4, 5))]), (246, 180, 40),
    LC([(.07, .795, .93, .88)], 92, cuts=[comp_cut(lambda a: a[..., 0] > .33, opn=1, minf=.02)]),
    photo=ph(.5, .37, .78, .95), pb=(246, 180, 40), order='PTF', dotst=(['COMEDY'], (40, 130, 60)), ft='d', fin=MINT)

# My 100,000 Lovers (2005, added by hand with Ian's poster, 22 Dec 2026): the poster's black, its plain white capitals
# lifted, one of the three subjects above the title and one below it.
std('my-100-000-lovers-2005', ('grad', [(0, (18, 16, 18)), (.6, (10, 9, 10)), (1, (3, 3, 4))]), WHT,
    L((.2, .59, .81, .66), 84, WHT, mode='key', key=(255, 255, 255), t=(90, 180), speck=0),
    photo=ph(.61, .405, .36, .98), photo2=ph(.37, .843, .46, .74), pb=(240, 110, 160), order='PTpF', ft='c', fin=SLIP, seed=2005)

# =====================================================================================
# Arrivals of 22-25 Dec 2026: nine films in one CSV. Five were seen long ago and sit in the Vault, Death in Apartment 603
# on 2025, the rest on 2026. No logo files; director lines from the films' own TMDB data (Harlan County's is on its poster).
# =====================================================================================
# School for Scoundrels (1960): the poster's cyan, the red hand-cut lettering taken off as two words on one line
_sr = lambda a: (a[..., 0] > .6) & (a[..., 1] < .3)
std('school-for-scoundrels-1960', ('grad', [(0, (0, 168, 208)), (.7, (0, 156, 196)), (1, (0, 104, 140))]), (224, 12, 4),
    LC([(.04, .03, .95, .335)] * 2, 118, gapf=.14, valign='base', cuts=[comp_cut(_sr, keep=lambda x, y: y < .57), comp_cut(_sr, keep=lambda x, y: y >= .57)]),
    photo=ph(.5, .52, .3, 1.35), pb=WHT, order='PTCF', credit=['A ROBERT HAMER', 'COMEDY'], ccol=WHT, ft='b', fcol=WHT, fin=OLD, seed=1960)
# Death in Apartment 603 (2025): the photograph's midnight blue, both lines lifted in their own colours
std('death-in-apartment-603-what-happened-to-ellen-greenberg-2025', ('grad', [(0, (74, 74, 158)), (.4, (26, 24, 104)), (1, (6, 6, 44))]), WHT,
    [L((.21, .15, .985, .197), 64, (240, 74, 72), mode='key', key=(236, 72, 72), t=(80, 150), speck=0), L((.385, .206, .985, .234), 36, WHT, mode='key', key=(255, 255, 255), t=(90, 190), speck=0)],
    photo=ph(.33, .45, .62, 1.1), pb=(240, 74, 72), order='PTCF', credit=['THE COMPLETE', 'DOCUSERIES'], ft='e', fin=MINT, tgap=16)
# Goldfinger (1964): the poster's brown-black, its cream slab lifted with the quotation marks, Bond and the golden arm
std('goldfinger-1964', ('grad', [(0, (40, 20, 10)), (.5, (28, 13, 6)), (1, (12, 5, 2))]), (255, 236, 208),
    L((.28, .81, .94, .866), 96, (255, 236, 208), mode='key', key=(255, 238, 214), t=(110, 210), speck=0),
    photo=ph(.5, .41, .44, .66), pb=(212, 160, 70), order='TPSF', stick=PRC(['$1.99', '2 NIGHTS']), ft='d', fcol=(226, 178, 92), fin=RENTAL, seed=1964)
# The Sound of Music (1965): white, the magenta lettering cut whole and kept in its steps, Maria mid-leap
std('the-sound-of-music-1965', ('grad', [(0, (252, 252, 250)), (.75, (244, 246, 246)), (1, (150, 176, 120))]), (164, 0, 74),
    LC([(.165, .152, .845, .325)], 168, cuts=[comp_cut(lambda a: (a[..., 0] - a[..., 1] > .2) & (a[..., 1] < .6), minf=.02, opn=1)]),
    photo=ph(.36, .56, .56, 1.25), pb=(164, 0, 74), order='PTF', ft='a', fcol=(110, 0, 52), fin=OLD, seed=1965, side=6)
# Invasion of the Body Snatchers (1956): orange into yellow, the brushed black lettering cut with its white edge, kept as set
std('invasion-of-the-body-snatchers-1956', ('grad', [(0, (232, 78, 30)), (.5, (242, 112, 34)), (1, (250, 192, 50))]), (20, 14, 12),
    LC([(.04, .415, .96, .572)], 160, cuts=[comp_cut(lambda a: (a.min(2) > .5) | (a.max(2) < .3), keep=lambda x, y: not (x > .3 and y > .72), minf=.004, opn=1)]),
    photo=ph(.47, .735, .46, 1.12), pb=(20, 14, 12), order='PTF', ft='c', fin=RENTAL, seed=1956, side=6)
# King Kong (1933): black, the yellow letters taken off their arch one by one and set level. A figure's arm hides the foot
# of KONG's G on the poster, so that corner is filled in (gfix) before the cut
_ky = lambda a: (a[..., 0] > .8) & (a[..., 1] > .7) & (a[..., 2] < .4)
_k1, _k2 = (.005, .33, .5, .705), (.44, .55, .995, .765)
def gfix(cut, box, pts, col, margin=6):
    """an LC cut with a polygon (poster fractions) painted in first, where the artwork covers a corner of a letter"""
    def fn(rgb):
        cw, ch = Image.open(CUR['cover']).size; k = rgb.shape[1] / ((int(box[2] * cw) + margin) - max(0, int(box[0] * cw) - margin))
        ox, oy = max(0, int(box[0] * cw) - margin), max(0, int(box[1] * ch) - margin); rgb = rgb.copy()
        cv2.fillPoly(rgb, [np.int32([((x * cw - ox) * k, (y * ch - oy) * k) for x, y in pts])], col); return cut(rgb)
    return fn
_gp = [(.8005, .7165), (.8, .729), (.803, .74), (.81, .749), (.821, .7555), (.834, .758), (.848, .7565), (.862, .751), (.887, .727), (.8555, .7215), (.849, .7295), (.843, .7325), (.8385, .7305), (.837, .7255), (.838, .717)]
std('king-kong-1933', ('grad', [(0, (196, 48, 16)), (.3, (70, 16, 10)), (.55, (14, 8, 10)), (1, (6, 6, 16))]), (255, 224, 0),
    LC([_k1, _k2], 150, gapf=.3, cuts=[seq_cut(_ky, _k1, [(.101, .638), (.165, .571), (.26, .506), (.401, .463)]), gfix(seq_cut(_ky, _k2, [(.511, .638), (.642, .629), (.769, .645), (.874, .68)]), _k2, _gp, (255, 224, 0))]),
    photo=ph(.38, .145, .62, .68), pb=(255, 224, 0), order='PTF', ft='a', fin=OLD, seed=1933)
# A Hard Day's Night (1964): white, the fat black letters cut word by word onto one line, all four Beatles at the head
_hb = lambda a: a.max(2) < .4
_hn = (.015, .485, .985, .8)
std('a-hard-day-s-night-1964', ('solid', (250, 250, 248)), (14, 14, 14),
    LC([_hn] * 4, 122, gapf=.12, cuts=[comp_cut(_hb, keep=lambda x, y: x < .137, minf=.01), comp_cut(_hb, keep=lambda x, y: .137 < x < .53 and .05 < y < .4, minf=.05),
        comp_cut(_hb, keep=lambda x, y: .137 < x < .53 and y > .5, minf=.05), comp_cut(_hb, keep=lambda x, y: x > .55 and y > .2, minf=.01)]),
    photo=ph(.25, .41, .44, .5), photo2=ph(.745, .415, .46, .5), pb=(14, 14, 14), order='PpTF', ft='b', fin=OLD, seed=1964)
# Harlan County U.S.A. (1976): newsprint grey-white, the black gothic lifted, the picket-line photograph run tall
std('harlan-county-u-s-a-1976', ('grad', [(0, (232, 230, 224)), (.7, (222, 220, 214)), (1, (160, 158, 154))]), (18, 18, 18),
    L((.02, .905, .985, .953), 62, (18, 18, 18), mode='key', key=(16, 16, 16), t=(80, 170), speck=0),
    photo=ph(.55, .65, .62, 1.05), pb=(18, 18, 18), order='TPCF', credit=['DIRECTED BY', 'BARBARA KOPPLE'], ft='d', fin=OLD, seed=1976)
# Fast Times at Ridgemont High (1982): the logo's yellow, FAST TIMES cut with its black shadow, the line under it lifted
# white off the purple plate (Spicoli's hair crosses the plate itself)
def _ft(a):
    r = ((a[..., 0] > .55) & (a[..., 1] < .55) & (a[..., 2] < .5)).astype(np.uint8)
    r = cv2.morphologyEx(r, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))
    return (r > 0) | ((a.max(2) < .34) & (cv2.dilate(r, np.ones((45, 45), np.uint8)) > 0))  # the black only where it edges the red
std('fast-times-at-ridgemont-high-1982', ('grad', [(0, (255, 226, 70)), (.7, (252, 212, 50)), (1, (226, 160, 30))]), (84, 62, 150),
    [LC([(.13, .062, .92, .222)], 112, cuts=[comp_cut(_ft, minf=.05)]),
     L((.2, .2, .785, .252), 44, WHT, mode='key', key=(255, 255, 255), t=(60, 130), speck=0, outline=((84, 62, 150), 4))],
    photo=ph(.5, .5, .62, 1.15), pb=(84, 62, 150), order='PTSF', stick=RWD(), ft='e', fin=RENTAL, seed=1982, tgap=5)

# =====================================================================================
# Arrivals of 27 Dec 2026: two for the Vault. No logo files, so no studio mark.
# =====================================================================================
# The Breakfast Club (1985): the poster's lavender backdrop, its wide-spaced thick-and-thin maroon capitals lifted; split
# over two lines, since all on one they come out too small to read. The whole Saturday detention at the head
_bc = dict(mode='key', key=(128, 22, 36), t=(60, 185), speck=0, k=1)
std('the-breakfast-club-1985', ('grad', [(0, (200, 182, 198)), (.45, (222, 212, 222)), (1, (204, 200, 200))]), (118, 16, 32),
    [L([(.05, .845, .2, .872), (.238, .845, .695, .872)], 44, (118, 16, 32), gapf=1.1, **_bc), L((.737, .845, .94, .872), 62, (118, 16, 32), **_bc)],
    photo=ph(.51, .505, .9, 1.02), pb=(118, 16, 32), order='PTCF', credit=['A JOHN', 'HUGHES FILM'], ft='d', fin=RENTAL, seed=1985, tgap=16)
# The Taking of Pelham 1 2 3 (2009): the poster's black band, its scratched white capitals cut with their wear; Washington
# above the title and Travolta below it, as on the poster
_pw = lambda a: a.max(2) > .42
std('the-taking-of-pelham-1-2-3-2009', ('grad', [(0, (16, 16, 20)), (.6, (6, 6, 8)), (1, (2, 2, 3))]), WHT,
    [LC([(.19, .412, .838, .4455)], 42, cuts=[key_cut(_pw)], margin=3), LC([(.085, .4505, .845, .511), (.516, .5155, .914, .586)], 84, gapf=.5, cuts=[key_cut(_pw)] * 2, margin=2)],
    photo=ph(.25, .19, .5, 1.1), photo2=ph(.745, .765, .5, .8), pb=(240, 130, 30), order='PTpF', ft='b', fin=SLIP, seed=2009, tgap=12)

# =====================================================================================
# Arrivals of 31 Dec 2026: the last two tapes of 2026. No logo files, so no studio mark.
# =====================================================================================
# The Further Mis-Adventures of Cliff Booth (2026): the poster's amber into burnt brown, both lines lifted in their cream
# with the black drop shadow, the sunglasses kept as the two Os
_cb = dict(mode='key', key=(243, 204, 82), t=(60, 125), speck=0, shadow=((18, 10, 4), 3, 3))
std('the-further-mis-adventures-of-cliff-booth-2026', ('grad', [(0, (226, 140, 20)), (.4, (164, 84, 14)), (.75, (96, 44, 10)), (1, (34, 16, 6))]), (250, 212, 92),
    [L((.21, .864, .79, .8835), 44, (250, 212, 92), **_cb), L((.177, .8855, .82, .929), 116, (250, 212, 92), **_cb)],
    photo=ph(.5, .31, .56, 1.3), pb=(250, 176, 40), order='PTF', ft='b', fin=MINT, tgap=16)
# Boomerang! (1947): the poster's blue, its yellow script cut free of the tagline ribbon. The word climbs the poster with
# its stems upright, so it is slid level, not turned. The ribbon crosses the g's tail, so the tail is brought to the stem's
# own thickness, moved up and joined on; the B is brought down in size so the other letters can be bigger
def boom_cut(box, slope, bf, by, tf=.75):
    """slope: the climb taken out; bf: the B's scale; by: its top against the other letters' (poster px); tf: the tail's scale"""
    def fn(rgb):
        cw, ch = Image.open(CUR['cover']).size; k = 4; ox, oy = int(box[0] * cw), int(box[1] * ch)
        P = lambda pts: [np.int32([((x - ox) * k, (y - oy) * k) for x, y in pts])]
        a = rgb.astype(np.float32) / 255
        m = ((a[..., 0] > .6) & (a[..., 1] > .55) & (a[..., 2] < .5)).astype(np.uint8)
        cv2.fillPoly(m, P([(640, 642), (696.5, 629), (722, 625.5), (760, 618), (760, 696), (716.5, 693), (682, 698), (640, 708)]), 0)
        lab = cv2.connectedComponents(m)[1]
        at = lambda x, y: (lab == lab[int((y - oy) * k), int((x - ox) * k)]).astype(np.uint8)
        b, word, tail = at(90, 900), at(715, 600), at(700, 760)
        (tx, ty), (sx, sy) = [((x - ox) * k, (y - oy) * k) for x, y in [(699.5, 699), (713.5, 600)]]  # the tail's top, and where on the stem it goes
        word |= cv2.warpAffine(tail, np.float32([[tf, 0, sx - tf * tx], [0, tf, sy - tf * ty]]), tail.shape[::-1])
        def level(q, f):
            h, w = q.shape; al = cv2.warpAffine(_soft(q.astype(np.float32), 1.4), np.float32([[1, 0, 0], [slope, 1, 0]]), (w, int(h + slope * w))); ys, xs = np.where(al > .3)
            al = al[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
            return cv2.resize(al, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
        b, word = level(b, bf), level(word, 1)
        gap = int(-14 * k); y = int(by * k); top = max(0, -y)
        out = np.zeros((max(b.shape[0] + y, word.shape[0]) + top, b.shape[1] + gap + word.shape[1]), np.float32)
        out[top + y:top + y + b.shape[0], :b.shape[1]] = b; part = out[top:top + word.shape[0], b.shape[1] + gap:]; np.maximum(part, word, out=part)
        return np.full(out.shape + (3,), (255, 226, 8), np.uint8), out
    return fn
_bm = (.027, .345, .97, .9)
std('boomerang-1947', ('grad', [(0, (0, 74, 136)), (.6, (0, 56, 112)), (1, (4, 24, 58))]), (255, 226, 8),
    LC([_bm], 168, margin=0, outline=((8, 14, 26), 1.6), cuts=[boom_cut(_bm, .57, .56, -22)]),
    photo=ph(.705, .19, .42, 1.08), pb=(238, 236, 214), order='PTSF', stick=PRC(['$0.99', '1 NIGHT']), ft='d', fcol=(238, 236, 214), fin=OLD, seed=1947, side=8)

# The Recommendations shelf: its own file, run in this namespace
exec(compile(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'recs.py'), encoding='utf8').read(), 'recs.py', 'exec'))

if __name__ == '__main__':
    for k in (sys.argv[1:] or list(SPECS)):
        im = build(SPECS[k])
        print(k, im.size, round(im.width / im.height, 4))
    # keep posters/spines.json (each picture's size, read by the shelf to lay out before the pictures load) current
    exec(compile(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'manifest.py'), encoding='utf8').read(), 'manifest.py', 'exec'), {'__file__': os.path.join(os.path.dirname(os.path.abspath(__file__)), 'manifest.py')})
