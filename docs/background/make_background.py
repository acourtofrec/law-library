"""Separation of church and state background, version 2 (GRAM, 2026-12-01).

Church side (left): crucifix on the mountain; a father, mother and child with
CHURCH RIGHTS beneath; Magna Carta (1215) under church rights; habeas corpus;
the word UNALIENABLE; the 1612 King James title page.
A river runs between the two sides (in place of the crack).
State side (right): the Declaration, the 13-star flag, and the Constitution at
the bottom labeled STATE LIMITATIONS.

Texts quoted are public domain: Magna Carta 1215 (Latin, clauses 1 and 39);
U.S. Constitution Art. I, sec. 9, cl. 2; Declaration of Independence.
The family is a drawn silhouette (no photograph). Source photos for the
crucifix, Bible page, Declaration and Constitution are GRAM's uploads.

Usage: python make_background.py <uploads_dir> <out_dir>
"""
import math
import random
import sys

from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

U = sys.argv[1] if len(sys.argv) > 1 else "/mnt/user-data/uploads/"
OUT = sys.argv[2] if len(sys.argv) > 2 else "."
FONT = "/usr/share/fonts/truetype/liberation/LiberationSerif-"
CRUCIFIX, KJV, DECL, CONST = "3dd33376-image.jpg", "bea83118-image.jpg", "3c95b17c-image.jpg", "71463f32-image.jpg"
PAPER = 236


def font(style, size):
    return ImageFont.truetype(FONT + style + ".ttf", size)


def load(f, c=1.12):
    im = ImageOps.grayscale(Image.open(U + f))
    return ImageEnhance.Contrast(im).enhance(c)


def fit(im, w=None, h=None):
    if w and h:
        s = min(w / im.width, h / im.height)
    elif w:
        s = w / im.width
    else:
        s = h / im.height
    return im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)


def soft_mask(size, fade=0.35, power=4.0):
    """Rounded, very soft edge: full strength in the middle, dissolving smoothly to nothing."""
    w, h = size
    small = (max(8, w // 4), max(8, h // 4))
    m = Image.new("L", small, 0)
    px = m.load()
    for y in range(small[1]):
        for x in range(small[0]):
            nx, ny = (2 * x / (small[0] - 1) - 1), (2 * y / (small[1] - 1) - 1)
            r = (abs(nx) ** power + abs(ny) ** power) ** (1 / power)   # superellipse distance
            t = min(1.0, max(0.0, (1 - r) / fade))
            px[x, y] = int(255 * t * t * (3 - 2 * t))                  # smoothstep falloff
    return m.resize(size, Image.BICUBIC).filter(ImageFilter.GaussianBlur(max(2, min(w, h) // 40)))


def tone(im, lo=40, hi=236):
    """Match every piece to the same tonal range so nothing looks pasted on."""
    im = ImageOps.autocontrast(im, cutoff=1)
    return im.point(lambda v: int(lo + (hi - lo) * v / 255))


def paste(bg, im, xy, edge=50, mode="multiply", fade=0.35):
    """Blend a piece in: multiply lets the white of paper and sky disappear into the background."""
    im = tone(im)
    x, y = xy
    box = (max(0, x), max(0, y), min(bg.width, x + im.width), min(bg.height, y + im.height))
    piece = im.crop((box[0] - x, box[1] - y, box[2] - x, box[3] - y))
    region = bg.crop(box)
    blended = ImageChops.multiply(region, piece) if mode == "multiply" else piece
    mask = soft_mask(im.size, fade).crop((box[0] - x, box[1] - y, box[2] - x, box[3] - y))
    bg.paste(blended, box[:2], mask)


def wrap(draw, text, f, width):
    words, lines, line = text.split(), [], ""
    for w in words:
        t = (line + " " + w).strip()
        if draw.textlength(t, font=f) <= width:
            line = t
        else:
            lines.append(line)
            line = w
    lines.append(line)
    return lines


def centered(d, cx, y, text, f, fill):
    d.text((cx - d.textlength(text, font=f) / 2, y), text, font=f, fill=fill)


def parchment(w, h, title, sub, body, cite, scale=1.0):
    """A parchment panel set in type from a public-domain text."""
    im = Image.new("L", (w, h), 226)
    rnd = random.Random(7)
    px = im.load()
    for _ in range(w * h // 9):           # paper grain
        x, y = rnd.randrange(w), rnd.randrange(h)
        px[x, y] = max(0, px[x, y] - rnd.randrange(6, 22))
    im = im.filter(ImageFilter.GaussianBlur(0.6))
    d = ImageDraw.Draw(im)
    m = round(10 * scale)
    d.rectangle([m, m, w - m, h - m], outline=120, width=max(1, round(2 * scale)))
    d.rectangle([m + 5, m + 5, w - m - 5, h - m - 5], outline=160, width=1)
    ft, fs, fb, fc = (font("Bold", round(34 * scale)), font("Italic", round(15 * scale)),
                      font("Italic", round(16 * scale)), font("Regular", round(13 * scale)))
    y = m + round(16 * scale)
    centered(d, w / 2, y, title, ft, 40)
    y += round(42 * scale)
    if sub:
        centered(d, w / 2, y, sub, fs, 70)
        y += round(26 * scale)
    for para in body:
        for line in wrap(d, para, fb, w - 2 * m - round(28 * scale)):
            d.text((m + round(14 * scale), y), line, font=fb, fill=55)
            y += round(20 * scale)
        y += round(8 * scale)
    centered(d, w / 2, h - m - round(26 * scale), cite, fc, 90)
    return im


def family(w, h):
    """Father, mother and child walking hand in hand, silhouetted against a sunrise."""
    S = 4                                   # draw large, then shrink for smooth edges
    W, H = w * S, h * S
    im = Image.new("L", (W, H), PAPER)
    d = ImageDraw.Draw(im)
    hz = H * 0.80                           # horizon
    for r in range(int(W * 0.62), 0, -6):   # sun glow
        v = int(PAPER + (255 - PAPER) * (1 - r / (W * 0.62)) ** 1.6)
        d.ellipse([W / 2 - r, hz - r, W / 2 + r, hz + r], fill=min(255, v))
    for k in range(-6, 7):                  # faint rays
        a = math.pi / 2 + k * 0.17
        d.line([(W / 2, hz), (W / 2 + math.cos(a) * W, hz - math.sin(a) * W)], fill=246, width=S * 3)
    d.rectangle([0, hz, W, H], fill=150)
    d.line([(0, hz), (W, hz)], fill=110, width=S * 2)
    ink = 28

    def figure(cx, height, kind):
        g = hz + height * 0.02
        top = g - height
        hd = height * (0.16 if kind == "child" else 0.125)
        d.ellipse([cx - hd * 0.45, top, cx + hd * 0.45, top + hd], fill=ink)                    # head
        if kind == "mother":
            d.ellipse([cx + hd * 0.05, top + hd * 0.05, cx + hd * 0.75, top + hd * 0.65], fill=ink)  # hair bun
        neck = top + hd * 0.95
        sh = height * (0.13 if kind != "child" else 0.16)                                       # half shoulder width
        waist = top + height * (0.47 if kind != "child" else 0.50)
        if kind == "mother":
            hem = g - height * 0.22
            d.polygon([(cx - sh * 0.75, neck), (cx + sh * 0.75, neck), (cx + sh * 0.55, waist),
                       (cx + sh * 1.25, hem), (cx - sh * 1.25, hem), (cx - sh * 0.55, waist)], fill=ink)
            d.chord([cx - sh * 1.25, hem - sh * 0.3, cx + sh * 1.25, hem + sh * 0.3], 0, 180, fill=ink)
            legs = hem
        else:
            d.polygon([(cx - sh, neck + hd * 0.15), (cx + sh, neck + hd * 0.15), (cx + sh * 0.7, waist),
                       (cx - sh * 0.7, waist)], fill=ink)
            d.ellipse([cx - sh * 1.05, neck, cx - sh * 0.55, neck + sh * 0.7], fill=ink)      # rounded shoulders
            d.ellipse([cx + sh * 0.55, neck, cx + sh * 1.05, neck + sh * 0.7], fill=ink)
            legs = waist
        lw = sh * (0.32 if kind != "mother" else 0.2)
        d.polygon([(cx - sh * 0.62, legs), (cx - sh * 0.02, legs), (cx - sh * 0.15, g), (cx - sh * 0.15 - lw * 1.6, g)], fill=ink)
        d.polygon([(cx + sh * 0.02, legs), (cx + sh * 0.62, legs), (cx + sh * 0.15 + lw * 1.6, g), (cx + sh * 0.15, g)], fill=ink)
        return dict(lsh=(cx - sh * 0.9, neck + sh * 0.35), rsh=(cx + sh * 0.9, neck + sh * 0.35), h=height)

    def arm(a, b, width):
        mx, my = (a[0] + b[0]) / 2, max(a[1], b[1]) + width * 1.5
        pts = [(a[0] + (mx - a[0]) * t * 2 if t < .5 else mx + (b[0] - mx) * (t - .5) * 2,
                a[1] + (my - a[1]) * t * 2 if t < .5 else my + (b[1] - my) * (t - .5) * 2) for t in [i / 12 for i in range(13)]]
        d.line(pts, fill=ink, width=int(width), joint="curve")

    fa = figure(W * 0.27, H * 0.66, "father")
    mo = figure(W * 0.73, H * 0.60, "mother")
    ch = figure(W * 0.50, H * 0.36, "child")
    aw = H * 0.028
    hand_l = (W * 0.41, hz - H * 0.20)
    hand_r = (W * 0.59, hz - H * 0.20)
    arm(fa["rsh"], hand_l, aw); arm(ch["lsh"], hand_l, aw * 0.8)
    arm(mo["lsh"], hand_r, aw * 0.85); arm(ch["rsh"], hand_r, aw * 0.8)
    d.line([fa["lsh"], (fa["lsh"][0] - W * 0.03, fa["lsh"][1] + H * 0.24)], fill=ink, width=int(aw))
    d.line([mo["rsh"], (mo["rsh"][0] + W * 0.03, mo["rsh"][1] + H * 0.22)], fill=ink, width=int(aw * 0.85))
    return im.resize((w, h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(0.4))


def label(bg, cx, y, text, size):
    f = font("Bold", size)
    halo = Image.new("L", bg.size, 0)
    hd = ImageDraw.Draw(halo)
    tw = hd.textlength(text, font=f)
    hd.text((cx - tw / 2, y), text, font=f, fill=255, stroke_width=max(6, size // 3), stroke_fill=255)
    halo = halo.filter(ImageFilter.GaussianBlur(size // 3))
    bg.paste(Image.new("L", bg.size, 246), (0, 0), halo)
    ImageDraw.Draw(bg).text((cx - tw / 2, y), text, font=f, fill=28)


def flag(w):
    h = round(w * 0.53)
    fl = Image.new("L", (w, h), 245)
    fd = ImageDraw.Draw(fl)
    sh = h / 13
    for i in range(13):
        if i % 2 == 0:
            fd.rectangle([0, round(i * sh), w, round((i + 1) * sh)], fill=95)
    cw, chh = round(w * 0.4), round(sh * 7)
    fd.rectangle([0, 0, cw, chh], fill=45)
    R = chh * 0.33
    for k in range(13):
        a = -math.pi / 2 + 2 * math.pi * k / 13
        sx, sy = cw / 2 + R * math.cos(a), chh / 2 + R * math.sin(a)
        r1, r2 = w * 0.016, w * 0.0065
        fd.polygon([(sx + (r1 if j % 2 == 0 else r2) * math.cos(-math.pi / 2 + math.pi * j / 5),
                     sy + (r1 if j % 2 == 0 else r2) * math.sin(-math.pi / 2 + math.pi * j / 5)) for j in range(10)],
                   fill=245)
    return fl.rotate(-3, expand=True, fillcolor=PAPER)


def river(bg, x_center, width, amp, waves):
    """A high-flowing stream between the two sides: long current streaks, ripples, white water
    and soft banks that fade into the paper."""
    W, H = bg.size
    rnd = random.Random(3)

    def cx(y):
        return x_center + amp * math.sin(y / H * math.pi * waves) + amp * 0.35 * math.sin(y / H * math.pi * waves * 2.7 + 1)

    span = int(width * 1.9)
    # 1) water texture: noise stretched along the flow, so it reads as moving water
    n = Image.effect_noise((max(8, span // 3), max(8, H // 26)), 60).resize((span, H), Image.BICUBIC)
    n2 = Image.effect_noise((max(8, span // 6), max(8, H // 60)), 45).resize((span, H), Image.BICUBIC)
    tex = ImageChops.add(n, n2, scale=2.0).filter(ImageFilter.GaussianBlur(1.2))
    tex = ImageOps.autocontrast(tex).point(lambda v: int(120 + v * 0.42))
    td = ImageDraw.Draw(tex)
    # 2) current lines: long, gently weaving glints that run with the flow
    for _ in range(int(span * H / 900)):
        x0 = rnd.uniform(0.08, 0.92) * span
        y0 = rnd.randrange(-40, H)
        L = rnd.randrange(40, 160)
        ph = rnd.uniform(0, 6.28)
        pts = [(x0 + 3 * math.sin(ph + k / 14), y0 + k) for k in range(0, L, 4)]
        td.line(pts, fill=rnd.choice([205, 225, 245, 255]), width=rnd.choice([1, 1, 2]))
    # 3) a few dark troughs between the glints for depth
    for _ in range(int(span * H / 2600)):
        x0 = rnd.uniform(0.1, 0.9) * span
        y0 = rnd.randrange(-40, H)
        L = rnd.randrange(60, 200)
        td.line([(x0 + 2 * math.sin(k / 18), y0 + k) for k in range(0, L, 5)], fill=95, width=2)
    tex = tex.filter(ImageFilter.GaussianBlur(1.1))
    # 4) bend it along the river's course, shade the banks darker
    layer = Image.new("L", (W, H), PAPER)
    mask = Image.new("L", (W, H), 0)
    lp, mp, tp = layer.load(), mask.load(), tex.load()
    for y in range(H):
        c = cx(y)
        for i in range(span):
            x = int(c - span / 2 + i)
            if 0 <= x < W:
                t = abs(i - span / 2) / (width / 2)          # 0 centre, 1 edge of water
                if t <= 1:
                    v = tp[i, y] * (0.80 + 0.20 * (1 - t ** 3))
                    lp[x, y] = int(v)
                    mp[x, y] = 255
                elif t <= 1.9:                               # bank: wet edge fading into paper
                    k = (t - 1) / 0.9
                    lp[x, y] = int(95 + (PAPER - 95) * k ** 0.6)
                    mp[x, y] = int(255 * (1 - k) ** 1.4)
    bg.paste(layer, (0, 0), mask.filter(ImageFilter.GaussianBlur(3)))


def finish(bg):
    rnd = random.Random(11)
    noise = Image.effect_noise(bg.size, 18).point(lambda v: 128 + (v - 128) // 3)
    bg = ImageChops.add(bg, noise, scale=1.0, offset=-128)
    vig = soft_mask(bg.size, fade=0.9, power=2.2).point(lambda v: 205 + v * 50 // 255)
    return ImageChops.multiply(bg, vig)


def build(W, H, tall):
    bg = Image.new("L", (W, H), PAPER)
    if tall:   # phone / portrait tablet: left column 0-350, river ~350-430, right 430-780
        L0, L1, R0, R1, RX, RW = 0, 345, 435, W, 390, 74
        paste(bg, fit(load(CRUCIFIX), w=345, h=520), (0, 0), 60)
        paste(bg, family(330, 300), (8, 530), 30, mode='normal', fade=0.3)
        label(bg, 173, 838, "CHURCH RIGHTS", 30)
        paste(bg, parchment(330, 340, "MAGNA CARTA", "A.D. 1215", [
            "Anglicana ecclesia libera sit, et habeat jura sua integra, et libertates suas illesas.",
            "Nullus liber homo capiatur, vel imprisonetur ... nisi per legale judicium parium suorum vel per legem terre.",
        ], "Clauses 1 and 39", 0.82), (8, 890), 14)
        paste(bg, parchment(330, 250, "HABEAS CORPUS", None, [
            "The Privilege of the Writ of Habeas Corpus shall not be suspended, unless when in Cases of "
            "Rebellion or Invasion the public Safety may require it.",
        ], "U.S. Const. art. I, § 9, cl. 2", 0.82), (8, 1245), 14)
        d = ImageDraw.Draw(bg)
        centered(d, 173, 1510, "UNALIENABLE", font("Bold", 44), 30)
        centered(d, 173, 1562, "endowed by their Creator", font("Italic", 20), 60)
        paste(bg, fit(load(KJV, 1.05), w=150), (100, 1596), 30)
        paste(bg, fit(load(DECL), w=345, h=640), (R0, 0), 50)
        paste(bg, flag(330), (R0 + 5, 680), 25)
        con = fit(load(CONST), w=345)
        paste(bg, con, (R0, H - con.height), 50)
        label(bg, (R0 + R1) / 2, H - con.height - 30, "STATE LIMITATIONS", 26)
        river(bg, RX, RW, 10, 3)
        return finish(bg)
    else:      # landscape: church 0-880, river ~880-1040, state 1040-1920
        paste(bg, fit(load(CRUCIFIX), h=700), (10, 0), 70)
        paste(bg, family(420, 330), (440, 20), 30, mode='normal', fade=0.3)
        label(bg, 650, 365, "CHURCH RIGHTS", 40)
        paste(bg, parchment(420, 330, "MAGNA CARTA", "A.D. 1215", [
            "Anglicana ecclesia libera sit, et habeat jura sua integra, et libertates suas illesas.",
            "Nullus liber homo capiatur, vel imprisonetur ... nisi per legale judicium parium suorum vel per legem terre.",
        ], "Clauses 1 and 39", 1.0), (440, 430), 14)
        paste(bg, parchment(400, 240, "HABEAS CORPUS", None, [
            "The Privilege of the Writ of Habeas Corpus shall not be suspended, unless when in Cases of "
            "Rebellion or Invasion the public Safety may require it.",
        ], "U.S. Const. art. I, § 9, cl. 2", 0.95), (20, 715), 14)
        paste(bg, fit(load(KJV, 1.05), h=300), (460, 775), 40)
        d = ImageDraw.Draw(bg)
        centered(d, 230, 968, "UNALIENABLE", font("Bold", 58), 30)
        centered(d, 230, 1034, "endowed by their Creator", font("Italic", 24), 60)
        paste(bg, fit(load(DECL), h=560), (1060, 10), 60)
        paste(bg, flag(330), (1520, 60), 25)
        con = fit(load(CONST), h=640)
        paste(bg, con, (1480, H - con.height), 60)
        label(bg, 1480 + con.width / 2, H - con.height - 40, "STATE LIMITATIONS", 40)
        river(bg, 960, 150, 22, 2)
    return finish(bg)


if __name__ == "__main__":
    build(780, 1688, True).convert("RGB").save(f"{OUT}/background-tall.jpg", quality=80, optimize=True, progressive=True)
    build(1920, 1080, False).convert("RGB").save(f"{OUT}/background-wide.jpg", quality=80, optimize=True, progressive=True)
