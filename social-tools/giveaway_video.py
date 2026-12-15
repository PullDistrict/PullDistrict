#!/usr/bin/env python3
"""Maakt een giveaway-video voor PullDistrict (1080x1920, 30 fps, 25 s, met eigen geluid).
Energiek: stuiterende GIVEAWAY-titel, tromgeroffel naar de mijlpaal, confetti, prijs, stappen, outro.
Gebruik:
  python3 giveaway_video.py FOTO.jpg "MIJLPAAL" "PRIJS REGEL 1" "PRIJS REGEL 2" "DEADLINE" uit.mp4 ["WINNAAR"]
  bijv. ... box.jpg 100 "GEM VOL 7" "BOOSTER BOX" "MEEDOEN T/M DI 22 DEC" social/giveaway-2026-12-16.mp4 "WINNAAR BEKEND WO 23 DEC"
  Optioneel daarna: "STAP 1|STAP 2|STAP 3" en een extra kader "MEER KANS?|regel|regel" (bijv. TikTok-versie).
De foto komt altijd uit Toms Google Drive. Vereist: Python 3, Pillow, numpy, ffmpeg.
Hergebruikt beurzen_video.py (huisstijl, ffmpeg_pipe); eigen vrolijk geluid op 124 BPM.
"""
import sys, os
from PIL import Image, ImageDraw, ImageOps, ImageFilter
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beurzen_video as bv
from beurzen_video import (W, H, FPS, INK, INK2, COPPER, BONE, MUTED, font, ease, spaced, mark, met_alpha,
                           achtergrond, ffmpeg_pipe, zorg_voor_fonts)

DUUR = 25.0
bv.DUUR = DUUR                       # geluid() gebruikt de duur uit beurzen_video
T_TEL0, T_TEL1 = 1.6, 4.4            # teller 0 -> mijlpaal (tromgeroffel)
T_FOTO, T_STAP0, T_STAPDT = 6.2, 12.0, 1.3
UIT, IN_OUTRO = 19.6, 20.0
BPM = 124
LX0, LX1 = 80, 940


def kop():
    img = Image.new('RGBA', (W, 180), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = mark(78)
    img.paste(m, (80, 40), m)
    d.text((180, 44), 'PULLDISTRICT', font=font('Archivo', 46, 900, 118), fill=BONE)
    spaced(d, (182, 100), 'SINGLES & SEALED', font('JetBrainsMono', 20, 700), COPPER, 6)
    return img


def titel(mijlpaal, n):
    """Teller 'n VOLGERS' met 'BEDANKT VOOR' erboven."""
    img = Image.new('RGBA', (W, 340), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    spaced(d, (80, 0), 'BEDANKT VOOR', font('JetBrainsMono', 34, 700), COPPER, 9)
    fg = font('Archivo', 196, 900, 108)
    d.text((66, 40), str(n), font=fg, fill=COPPER)
    gx = 66 + d.textlength(str(mijlpaal), font=fg) + 30
    d.text((gx, 160), 'VOLGERS', font=font('Archivo', 66, 900, 112), fill=BONE)
    spaced(d, (80, 270), 'OP INSTAGRAM', font('JetBrainsMono', 38, 700), BONE, 9)
    return img


def letters_giveaway(size=136):
    """Losse letters van GIVEAWAY met koperen schaduw, voor de stuiter-animatie."""
    f = font('Archivo', size, 900, 112)
    d0 = ImageDraw.Draw(Image.new('RGBA', (10, 10)))
    uit, x = [], 0
    for ch in 'GIVEAWAY':
        w = int(d0.textlength(ch, font=f)) + 14
        img = Image.new('RGBA', (w, size + 40), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.text((8, 10), ch, font=f, fill=COPPER)
        d.text((0, 0), ch, font=f, fill=BONE)
        uit.append((img, x)); x += w - 14
    return uit, x


def foto_kaart(pad, regel1, regel2):
    """Vrijstaande foto van de prijs met koperen gloed erachter, prijsnaam eronder."""
    fw, fh = 860, 700
    img = Image.new('RGBA', (fw, fh + 150), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if pad and os.path.exists(pad):
        f = vrijstaand(ImageOps.exif_transpose(Image.open(pad)).convert('RGB'))
        f = ImageOps.contain(f, (fw - 120, fh - 40), Image.LANCZOS)
        x, y = (fw - f.width) // 2, (fh - f.height) // 2
        gloed = Image.new('L', (fw, fh), 0)
        ImageDraw.Draw(gloed).ellipse((x - 120, y + 40, x + f.width + 120, y + f.height - 40), fill=150)
        gloed = gloed.filter(ImageFilter.GaussianBlur(70))
        laag = Image.new('RGBA', (fw, fh), COPPER + (0,)); laag.putalpha(gloed)
        img.alpha_composite(laag, (0, 0))
        schaduw = Image.new('RGBA', (fw, fh), (0, 0, 0, 0))
        sa = Image.new('L', (fw, fh), 0); sa.paste(f.getchannel('A').point(lambda v: v * 0.6), (x + 14, y + 18))
        schaduw.putalpha(sa.filter(ImageFilter.GaussianBlur(14)))
        img.alpha_composite(schaduw, (0, 0))
        img.alpha_composite(f, (x, y))
    else:
        d.rectangle((0, 0, fw - 1, fh - 1), fill=INK2 + (255,), outline=COPPER + (255,), width=4)
        tekst = 'FOTO VAN DE BOX'
        fm = font('JetBrainsMono', 34, 700)
        tw = sum(d.textlength(c, font=fm) + 6 for c in tekst)
        spaced(d, ((fw - tw) / 2, fh / 2 - 20), tekst, fm, MUTED, 6)
    d.text((0, fh + 26), regel1, font=font('Archivo', 64, 900, 118), fill=BONE)
    d.text((0, fh + 92), regel2, font=font('Archivo', 50, 900, 118), fill=COPPER)
    return img


CONFETTI_KLEUREN = [COPPER, BONE, (226, 170, 100), (155, 150, 143)]


def maak_confetti(n=70, seed=3):
    rng = np.random.default_rng(seed)
    return [dict(x=rng.uniform(0, W), y0=rng.uniform(-H, H), v=rng.uniform(60, 140), w=rng.uniform(10, 22),
                 h=rng.uniform(5, 10), rot=rng.uniform(0, 6.3), vr=rng.uniform(-3, 3), zw=rng.uniform(20, 60),
                 fz=rng.uniform(0.5, 1.5), kleur=CONFETTI_KLEUREN[rng.integers(len(CONFETTI_KLEUREN))],
                 a=rng.uniform(0.35, 0.8)) for _ in range(n)]


def maak_burst(n=60, seed=5, cx=330, cy=760):
    rng = np.random.default_rng(seed)
    uit = []
    for _ in range(n):
        hoek = rng.uniform(-np.pi, 0.15) ; snel = rng.uniform(500, 1300)
        uit.append(dict(cx=cx, cy=cy, vx=np.cos(hoek) * snel, vy=np.sin(hoek) * snel, w=rng.uniform(12, 24),
                        h=rng.uniform(6, 11), rot=rng.uniform(0, 6.3), vr=rng.uniform(-8, 8),
                        kleur=CONFETTI_KLEUREN[rng.integers(3)]))
    return uit


def snipper(d, x, y, w, h, rot, kleur, a):
    c, s_ = np.cos(rot), np.sin(rot)
    pts = [(x + px * c - py * s_, y + px * s_ + py * c) for px, py in [(-w/2, -h/2), (w/2, -h/2), (w/2, h/2), (-w/2, h/2)]]
    d.polygon(pts, fill=kleur + (int(255 * a),))


def ster(d, x, y, r, a):
    k = BONE + (int(255 * a),)
    d.polygon([(x, y - r), (x + r * 0.18, y - r * 0.18), (x + r, y), (x + r * 0.18, y + r * 0.18), (x, y + r),
               (x - r * 0.18, y + r * 0.18), (x - r, y), (x - r * 0.18, y - r * 0.18)], fill=k)


def feest_laag(t, confetti, bursts, sterren, dicht=1.0):
    laag = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(laag)
    for c in confetti:
        y = (c['y0'] + c['v'] * t) % (H + 100) - 50
        x = c['x'] + c['zw'] * np.sin(c['fz'] * t + c['rot'])
        snipper(d, x, y, c['w'], c['h'] * abs(np.cos(c['rot'] + c['vr'] * t * 0.5)) + 1, c['rot'] + c['vr'] * t * 0.3,
                c['kleur'], c['a'] * dicht)
    for burst, t_b in bursts:
        dt = t - t_b
        if 0 <= dt < 2.6:
            a = 1 - max(0, dt - 1.6) / 1.0
            for b in burst:
                x = b['cx'] + b['vx'] * dt * 0.9
                y = b['cy'] + b['vy'] * dt + 1100 * dt * dt
                snipper(d, x, y, b['w'], b['h'], b['rot'] + b['vr'] * dt, b['kleur'], a)
    for (sx, sy, r, fase) in sterren:
        a = max(0, np.sin(t * 3.0 + fase)) ** 3 * 0.95
        if a > 0.02: ster(d, sx, sy, r * (0.6 + 0.4 * a), a)
    return laag


def vrijstaand(f, drempel=232):
    """Witte achtergrond (verbonden met de rand) transparant maken, met zachte rand."""
    a = np.asarray(f).astype(int)
    wit = (a.min(axis=2) >= drempel).astype(np.uint8) * 255
    m = Image.fromarray(wit).convert('L').copy()
    for xy in [(0, 0), (m.width - 1, 0), (0, m.height - 1), (m.width - 1, m.height - 1)]:
        if m.getpixel(xy) == 255: ImageDraw.floodfill(m, xy, 128)
    achter = (np.asarray(m) == 128)
    alpha = Image.fromarray(np.where(achter, 0, 255).astype(np.uint8), 'L')
    alpha = alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.5))
    uit = f.convert('RGBA'); uit.putalpha(alpha)
    return uit.crop(alpha.getbbox())


def stap(nr, tekst):
    img = Image.new('RGBA', (LX1 - LX0, 130), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, LX1 - LX0 - 1, 119), fill=INK2 + (255,), outline=(60, 61, 63, 255), width=2)
    d.rectangle((0, 0, 7, 119), fill=COPPER + (255,))
    fn = font('Archivo', 80, 900, 112)
    d.text((40, 10), str(nr), font=fn, fill=COPPER)
    d.line((120, 26, 120, 94), fill=(70, 71, 73), width=2)
    for sz in range(44, 28, -2):
        ft = font('InterTight', sz, 700)
        if d.textlength(tekst, font=ft) <= LX1 - LX0 - 180: break
    d.text((150, 60 - sz * 0.62), tekst, font=ft, fill=BONE)
    return img


def extra_kaart(regels):
    """Koperen kader rechts naast de box, bijv. MEER KANS? | Doe ook mee op | Instagram @Pull_District."""
    w, h = 410, 300
    img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, w - 1, h - 1), fill=(40, 34, 28, 235), outline=COPPER + (255,), width=4)
    for sz in range(56, 30, -2):
        ft = font('Archivo', sz, 900, 112)
        if d.textlength(regels[0], font=ft) <= w - 56: break
    d.text((28, 30), regels[0], font=ft, fill=COPPER)
    y = 110
    for i, r in enumerate(regels[1:]):
        for sz in range(44 if i else 34, 22, -2):
            f = font('InterTight', sz, 800 if i else 600)
            if d.textlength(r, font=f) <= w - 56: break
        d.text((28, y), r, font=f, fill=BONE); y += sz + 22
    return img


def deadline_balk(deadline, winnaar=''):
    img = Image.new('RGBA', (W, 120), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    spaced(d, (82, 0), deadline, font('JetBrainsMono', 32, 700), COPPER, 6)
    if winnaar:
        spaced(d, (82, 56), winnaar, font('JetBrainsMono', 32, 700), BONE, 6)
    return img


def outro():
    img = Image.new('RGBA', (W, 640), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = mark(170)
    img.paste(m, ((W - 170) // 2, 0), m)
    f = font('Archivo', 140, 900, 118)
    tw = d.textlength('SUCCES!', font=f)
    d.text(((W - tw) / 2, 230), 'SUCCES!', font=f, fill=COPPER)
    fl, fh = font('JetBrainsMono', 28, 700), font('InterTight', 46, 700)
    for i, (plat, handle) in enumerate([('INSTAGRAM', '@Pull_District'), ('TIKTOK', '@PullDistrict')]):
        y = 420 + i * 70
        lw = sum(d.textlength(c, font=fl) + 4 for c in plat)
        hw = d.textlength(handle, font=fh)
        x = (W - (lw + 24 + hw)) / 2
        spaced(d, (x, y + 12), plat, fl, MUTED, 4)
        d.text((x + lw + 24, y), handle, font=fh, fill=BONE)
    fw = font('Archivo', 44, 800, 110)
    tw = d.textlength('pulldistrict.nl', font=fw)
    d.text(((W - tw) / 2, 590), 'pulldistrict.nl', font=fw, fill=COPPER)
    return img


# ---------- geluid: vrolijk en energiek, zelf gemaakt ----------
SR = 44100


def geluid_feest(pad, t_pops, t_kraak, t_rof, t_riser, t_chime, t_hoorn):
    import wave
    n = int(SR * DUUR); t = np.arange(n) / SR
    mix = np.zeros(n); rng = np.random.default_rng(9)
    beat = 60 / BPM

    def plak(sig, start, gain):
        i = int(start * SR); j = min(n, i + len(sig))
        if 0 <= i < n: mix[i:j] += sig[:j - i] * gain

    def env(dur, k): tt = np.arange(int(dur * SR)) / SR; return tt, np.exp(-tt * k)
    tk, ek = env(0.3, 11)
    kick = np.sin(2 * np.pi * np.cumsum(50 + 120 * np.exp(-tk * 35)) / SR) * ek
    tc, ec = env(0.18, 26)
    clap = sum(np.roll(rng.standard_normal(len(tc)) * ec, int(k * 0.011 * SR)) for k in range(3)) / 2
    th, eh = env(0.05, 80); hat = np.diff(rng.standard_normal(len(th) + 1)) * eh
    to, eo = env(0.22, 14); ohat = np.diff(rng.standard_normal(len(to) + 1)) * eo
    # crash
    tcr, ecr = env(2.2, 2.2); crash = np.diff(rng.standard_normal(len(tcr) + 1)) * ecr
    # beat vanaf het begin, tijdens tromgeroffel alleen hihats
    k, b = 0.0, 0
    while k < DUUR - 0.8:
        rof = t_rof[0] <= k < t_rof[1]
        if not rof:
            plak(kick, k, 0.6)
            if b % 2 == 1: plak(clap, k, 0.22)
            plak(ohat, k + beat / 2, 0.06)
        plak(hat, k, 0.05); plak(hat, k + beat / 4, 0.03); plak(hat, k + 3 * beat / 4, 0.03)
        k += beat; b += 1
    # bas en akkoordstoten: C - G - Am - F, majeur en vrolijk
    grond = [65.41, 98.0, 110.0, 87.31]
    akk = [[261.6, 329.6, 392.0], [246.9, 293.7, 392.0], [261.6, 329.6, 440.0], [261.6, 349.2, 440.0]]
    k, b = 0.0, 0
    while k < DUUR - 0.8:
        i = (b // 4) % 4
        if not (t_rof[0] <= k < t_rof[1]):
            tb, eb = env(beat * 0.45, 6)
            plak(np.sign(np.sin(2 * np.pi * grond[i] * tb)) * eb * 0.5 + np.sin(2 * np.pi * grond[i] * tb) * eb, k + beat / 2, 0.16)
            if b % 2 == 0:
                ts, es = env(0.16, 18)
                stab = sum(((ts * f) % 1 * 2 - 1) for f in akk[i])
                stab = np.convolve(stab, np.ones(8) / 8, mode='same') * es
                plak(stab, k + (beat * 0.75 if b % 4 == 2 else 0), 0.05)
        k += beat; b += 1
    # tromgeroffel dat versnelt en aanzwelt
    tr, er = env(0.07, 40); slag = (rng.standard_normal(len(tr)) * 0.7 + np.sin(2 * np.pi * 200 * tr)) * er
    s = t_rof[0]
    while s < t_rof[1]:
        q = (s - t_rof[0]) / (t_rof[1] - t_rof[0])
        plak(slag, s, 0.12 + 0.25 * q)
        s += 0.11 - 0.07 * q
    for tk_ in t_kraak:
        plak(crash, tk_, 0.22); plak(kick, tk_, 0.8)
        tb, eb = env(0.9, 4); plak(np.sin(2 * np.pi * np.cumsum(40 + 30 * np.exp(-tb * 8)) / SR) * eb, tk_, 0.5)
    # riser voor de prijs
    for tr_ in t_riser:
        dur = 1.0; tt = np.arange(int(dur * SR)) / SR
        ruis = rng.standard_normal(len(tt))
        kern = np.ones(6) / 6
        r = np.convolve(ruis, kern, mode='same') * (tt / dur) ** 2
        r += 0.3 * np.sin(2 * np.pi * np.cumsum(300 + 1500 * (tt / dur) ** 2) / SR) * (tt / dur) ** 2
        plak(r, tr_ - dur, 0.12)
    # sprankelend belletjes-arpeggio bij de prijs
    for tc_ in t_chime:
        for j, f in enumerate([1046.5, 1318.5, 1568.0, 2093.0, 2637.0]):
            tb, eb = env(0.8, 5)
            plak((np.sin(2 * np.pi * f * tb) + 0.3 * np.sin(2 * np.pi * 2 * f * tb)) * eb, tc_ + j * 0.06, 0.07)
    # pop bij elke stap, steeds hoger
    for j, tp in enumerate(t_pops):
        tb, eb = env(0.18, 22)
        f0 = 500 * 1.26 ** j
        plak(np.sin(2 * np.pi * np.cumsum(f0 * 2.2 * np.exp(-tb * 25) + f0) / SR) * eb, tp, 0.3)
        tb, eb = env(0.35, 9)
        plak(np.sin(2 * np.pi * f0 * 2 * tb) * eb, tp + 0.05, 0.08)
    # feestelijke toeter
    for th_ in t_hoorn:
        tb = np.arange(int(0.7 * SR)) / SR
        f = 440 + 220 * np.minimum(1, tb / 0.12) + 12 * np.sin(2 * np.pi * 7 * tb)
        toet = ((np.cumsum(f) / SR) % 1 * 2 - 1) * np.minimum(1, tb / 0.03) * np.exp(-np.maximum(0, tb - 0.4) * 10)
        plak(np.convolve(toet, np.ones(5) / 5, mode='same'), th_, 0.09)
    mix *= np.minimum(1, (DUUR - t) / 0.8) * np.minimum(1, t / 0.02)
    mix = np.tanh(mix * 1.5) * 0.78
    with wave.open(pad, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32767).astype(np.int16).tobytes())


def maak_stralen(r=900, n=16):
    """Draaiende koperen lichtstralen achter de prijs."""
    img = Image.new('RGBA', (2 * r, 2 * r), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i in range(n):
        a0 = 2 * np.pi * i / n; a1 = a0 + np.pi / n
        d.polygon([(r, r), (r + r * np.cos(a0), r + r * np.sin(a0)), (r + r * np.cos(a1), r + r * np.sin(a1))],
                  fill=COPPER + (60,))
    yy, xx = np.mgrid[0:2 * r, 0:2 * r]
    afstand = np.sqrt((xx - r) ** 2 + (yy - r) ** 2) / r
    vervaag = np.clip(1 - afstand, 0, 1) ** 1.5
    al = (np.asarray(img.getchannel('A')).astype(float) * vervaag).astype(np.uint8)
    img.putalpha(Image.fromarray(al).convert('L'))
    return img


def stuiter(x):
    """0..1 met overshoot (back-out)."""
    x = max(0.0, min(1.0, x)); c = 2.2
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def schaal_plak(fr, laag, cx, cy, s, a=1.0):
    if s <= 0.01 or a <= 0.01: return
    l = laag.resize((max(1, int(laag.width * s)), max(1, int(laag.height * s))), Image.BILINEAR) if s != 1 else laag
    l = met_alpha(l, a)
    fr.paste(l, (int(cx - l.width / 2), int(cy - l.height / 2)), l)


def main(foto, mijlpaal, regel1, regel2, deadline, uit, winnaar='', stappen_tekst='', extra=''):
    zorg_voor_fonts()
    mijlpaal = int(mijlpaal)
    bg, kp, ot = achtergrond(), kop(), outro()
    letters, lw = letters_giveaway()
    fk = foto_kaart(foto, regel1, regel2)
    win = Image.new('RGBA', (W, 60), (0, 0, 0, 0))
    spaced(ImageDraw.Draw(win), (82, 0), 'WIN DEZE BOX!', font('JetBrainsMono', 38, 700), COPPER, 9)
    teksten = stappen_tekst.split('|') if stappen_tekst else ['Volg @Pull_District op Instagram',
                                                               'Tag 3 vrienden onder onze Insta-post',
                                                               'Like de giveaway-post op Instagram']
    stappen = [stap(i + 1, tx) for i, tx in enumerate(teksten)]
    ek = extra_kaart(extra.split('|')) if extra else None
    dl = deadline_balk(deadline, winnaar)
    confetti = maak_confetti(90)
    rng = np.random.default_rng(11)
    sterren = [(rng.uniform(60, W - 60), rng.uniform(200, 1500), rng.uniform(16, 34), rng.uniform(0, 6.3)) for _ in range(18)]
    T_STAPPEN = [T_STAP0 + i * T_STAPDT * (3 / max(3, len(stappen))) for i in range(len(stappen))]
    T_DL = T_STAPPEN[-1] + 1.0
    stralen = maak_stralen()
    bursts = [(maak_burst(70, 1, 540, 330), 0.25), (maak_burst(80, 5, 330, 700), T_TEL1),
              (maak_burst(60, 8, 540, 750), T_FOTO + 0.1), (maak_burst(90, 2, 540, 900), IN_OUTRO)]
    tellers = {}
    wav = uit + '.wav'
    geluid_feest(wav, T_STAPPEN + [T_DL] + ([T_DL + 1.0] if extra else []), [0.2, T_TEL1, IN_OUTRO], (T_TEL0, T_TEL1), [T_FOTO],
                 [T_FOTO + 0.05], [T_TEL1 + 0.05, IN_OUTRO + 0.1])
    ff = ffmpeg_pipe(uit, wav)
    beat = 60 / BPM
    for fi in range(int(DUUR * FPS)):
        t = fi / FPS
        # schok bij de knallen
        schok = 0
        for tk_ in (0.2, T_TEL1, IN_OUTRO):
            if 0 <= t - tk_ < 0.25: schok = max(schok, (1 - (t - tk_) / 0.25) * 14)
        fr = bg.copy()
        flits = max([0] + [1 - (t - tk_) / 0.18 for tk_ in (0.2, T_TEL1) if 0 <= t - tk_ < 0.18])
        if flits > 0: fr = Image.blend(fr, Image.new('RGB', (W, H), COPPER), 0.35 * flits)
        fl = feest_laag(t, confetti, bursts, sterren)
        fr.paste(fl, (0, 0), fl)
        weg = ease((t - UIT) / 0.4)
        dx = int(schok * np.sin(t * 90)); dy = int(schok * np.cos(t * 77))
        if weg < 1:
            a = ease((t - 0.0) / 0.3) * (1 - weg)
            laag = met_alpha(kp, a); fr.paste(laag, (dx, 60 + dy), laag)
        # GIVEAWAY: letters stuiteren erin, daarna golf en puls op de beat
        if weg < 1:
            puls = 1 + 0.05 * max(0, 1 - ((t % beat) / beat) * 4)
            x0 = (W - lw) / 2
            for i, (img, lx) in enumerate(letters):
                p = (t - 0.2 - i * 0.05) / 0.35
                if p <= 0: continue
                s = stuiter(p) * puls
                golf = 10 * np.sin(t * 6 - i * 0.7) if t > 1.0 else 0
                schaal_plak(fr, img, x0 + lx + img.width / 2 + dx, 320 + golf + dy - 40 * weg, s, 1 - weg)
        # fase 1: teller
        f1 = 1 - ease((t - (T_FOTO - 0.3)) / 0.4)
        if f1 > 0 and t >= T_TEL0 - 0.3:
            n = round(mijlpaal * ((t - T_TEL0) / (T_TEL1 - T_TEL0)) ** 1.6) if t >= T_TEL0 else 0
            n = min(n, mijlpaal)
            if n not in tellers: tellers[n] = titel(mijlpaal, n)
            s = 1 + 0.18 * (1 - ease((t - T_TEL1) / 0.4)) if t >= T_TEL1 else 1
            schaal_plak(fr, tellers[n], W / 2 + dx, 470 + 165 + dy - 60 * (1 - f1), s, f1 * ease((t - T_TEL0 + 0.3) / 0.3))
        # fase 2: prijs stuitert erin, krimpt later
        p = (t - T_FOTO) / 0.5
        if p > 0 and weg < 1:
            krimp = ease((t - (T_STAP0 - 0.5)) / 0.5)
            wiebel = 0.03 * np.sin(t * 7) * (1 - krimp)
            s = stuiter(p) * (1 - 0.58 * krimp) * (1 + wiebel)
            a = min(1, p * 3) * (1 - weg)
            wa = a * (1 - krimp)
            if wa > 0:
                l = met_alpha(win, wa); fr.paste(l, (dx, 430 + dy), l)
            ra = a * (1 - krimp) * min(1, p)
            if ra > 0.01:
                rl = met_alpha(stralen.rotate(t * 12, resample=Image.BILINEAR), ra)
                fr.paste(rl, (int(80 + 430 - rl.width / 2 + dx), int(500 + 350 - rl.height / 2 + dy)), rl)
            hoog = fk.height * s
            schaal_plak(fr, fk, 80 + fk.width * s / 2 + dx, 500 + hoog / 2 - 20 * krimp + dy - 40 * weg, s, a)
        # fase 3: stappen ploppen erin
        for i, st in enumerate(stappen):
            p = (t - T_STAPPEN[i]) / 0.35
            if p <= 0 or weg >= 1: continue
            s = stuiter(p)
            schaal_plak(fr, st, LX0 + st.width / 2 + dx, (930 + i * 132 if len(stappen) > 3 else 950 + i * 150) + dy - 40 * weg, s, min(1, p * 2) * (1 - weg))
        p = (t - T_DL) / 0.35
        if p > 0 and weg < 1:
            schaal_plak(fr, dl, W / 2 + dx, (1465 if len(stappen) > 3 else 1405) + dy - 40 * weg, stuiter(p), min(1, p * 2) * (1 - weg))
        p = (t - (T_DL + 1.0)) / 0.4
        if ek is not None and p > 0 and weg < 1:
            puls = 1 + 0.03 * max(0, 1 - ((t % beat) / beat) * 4)
            schaal_plak(fr, ek, 530 + ek.width / 2 + dx, 520 + ek.height / 2 + dy - 40 * weg, stuiter(p) * puls,
                        min(1, p * 2) * (1 - weg))
        p = (t - IN_OUTRO) / 0.45
        if p > 0:
            schaal_plak(fr, ot, W / 2 + dx, 560 + 320 + dy, stuiter(p), min(1, p * 2))
        ff.stdin.write(fr.tobytes())
    ff.stdin.close(); ff.wait()
    os.remove(wav)


if __name__ == '__main__':
    main(*sys.argv[1:10])
