#!/usr/bin/env python3
"""Maakt de donderdagvideo 'Husselnaam raden' voor PullDistrict (1080x1920, 30 fps, met geluid).
De letters van een Pokémon-naam vallen door elkaar in beeld, worden nog een keer gehusseld,
daarna komen twee hints, een aftelling en de onthulling waarin de tegels op hun plek schuiven.
Daarna schuiven de tegels omhoog en verschijnt de afbeelding (transparante PNG uit Toms Drive,
map "Donderdag - Husselnaam") op een spotlight-achtergrond.
Gebruik:
  python3 hussel_video.py "NAAM" "HINT" uit.mp4 [AFBEELDING.png] [SEED]
  bijv. python3 hussel_video.py "Salamence" "Type: draak" social/hussel-2026-12-17.mp4 salamence.png
De tweede hint is altijd de eerste letter.
Vereist: Python 3, Pillow, numpy, ffmpeg. Hergebruikt functies uit beurzen_video.py.
"""
import sys, os, wave, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beurzen_video as bv
from beurzen_video import (W, H, FPS, INK, INK2, COPPER, BONE, MUTED, font, ease, spaced, mark, met_alpha,
                           achtergrond, ffmpeg_pipe, zorg_voor_fonts)

DUUR = 15.0
T_VAL = 1.0                     # eerste tegel valt in beeld
VAL_STAP = 0.11                 # tijd tussen tegels
T_HUSSEL = 3.0                  # tegels husselen nog een keer
T_HINT1, T_HINT2 = 4.4, 5.8     # hint, eerste letter
T_TEL = [6.8, 7.5, 8.2]         # 3, 2, 1
T_REVEAL, REVEAL_STAP = 8.9, 0.09
T_OMHOOG = 10.4                 # tegels schuiven omhoog, afbeelding verschijnt
T_BEELD = 10.65
UIT, IN_OUTRO = 12.9, 13.3
RIJ_Y = 720                     # bovenkant eerste rij tegels in de raadfase
RIJ_Y_TOP = 210                 # bovenkant eerste rij tegels bij de afbeelding
PX, PY, PW, PH = 80, 0, 860, 0  # spotlightvlak, PY en PH volgen uit het aantal rijen


def kop():
    img = Image.new('RGBA', (W, 480), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = mark(78)
    img.paste(m, (80, 40), m)
    d.text((180, 44), 'PULLDISTRICT', font=font('Archivo', 46, 900, 118), fill=BONE)
    spaced(d, (182, 100), 'SINGLES & SEALED', font('JetBrainsMono', 20, 700), COPPER, 6)
    spaced(d, (80, 200), 'HUSSELNAAM', font('JetBrainsMono', 30, 700), COPPER, 9)
    f = font('Archivo', 120, 900, 118)
    d.text((74, 244), 'WELKE', font=f, fill=BONE)
    d.text((74, 362), 'POKÉMON?', font=f, fill=COPPER)
    return img


def tegel(letter, sz, stijl):
    """stijl: 'gewoon' (kaartvlak), 'hint' (koperen rand) of 'goed' (koper gevuld)."""
    img = Image.new('RGBA', (sz, sz), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    r = int(sz * 0.16)
    d.rounded_rectangle((0, int(sz * 0.06), sz - 1, sz - 1), radius=r, fill=(14, 15, 16, 255))  # dikte
    vul = COPPER if stijl == 'goed' else INK2
    rand = COPPER if stijl in ('hint', 'goed') else (64, 66, 70)
    d.rounded_rectangle((0, 0, sz - 1, int(sz * 0.94)), radius=r, fill=vul + (255,), outline=rand + (255,),
                        width=max(3, sz // 30) if stijl == 'hint' else 2)
    f = font('Archivo', int(sz * 0.62), 900, 112)
    kleur = INK if stijl == 'goed' else (COPPER if stijl == 'hint' else BONE)
    bb = d.textbbox((0, 0), letter, font=f)
    d.text(((sz - (bb[2] - bb[0])) / 2 - bb[0], (sz * 0.94 - (bb[3] - bb[1])) / 2 - bb[1]), letter, font=f, fill=kleur)
    return img


def plekken(n, y0=RIJ_Y):
    """Posities (x, y) per tegelplek en tegelgrootte. Tot 5 letters één rij, anders twee."""
    rijen = [n] if n <= 5 else [math.ceil(n / 2), n // 2]
    per = max(rijen)
    gap = 14
    sz = min(170, int((860 - gap * (per - 1)) / per))
    pos = []
    for ri, aantal in enumerate(rijen):
        breed = aantal * sz + (aantal - 1) * gap
        x0 = 80 + (860 - breed) / 2
        for i in range(aantal):
            pos.append((x0 + i * (sz + gap), y0 + ri * (sz + 30)))
    return pos, sz, len(rijen)


def hussel(letters, rng, verboden, moeilijk=True):
    """Permutatie (perm[plek] = letterindex) die de naam zo goed mogelijk verbergt: geen letter op zijn
    eigen plek, geen lettercombinaties uit de echte naam naast elkaar, de eerste letter niet vooraan,
    en anders dan eerdere husselingen."""
    n = len(letters)
    echt = {letters[i] + letters[i + 1] for i in range(n - 1)}
    klinker = set('AEIOUYÉ')
    beste = None
    for _ in range(4000):
        p = list(rng.permutation(n))
        w = [letters[i] for i in p]
        score = 3 * sum(w[i] == letters[i] for i in range(n))
        score += sum(any(p[i] == v[i] for v in verboden) for i in range(n))
        if moeilijk:
            score += 2 * sum(w[i] + w[i + 1] in echt for i in range(n - 1))
            score += 3 * (w[0] == letters[0])
            # niet te uitspreekbaar: klinker-medeklinker-afwisseling verraadt woorddelen
            score += sum((w[i] in klinker) != (w[i + 1] in klinker) for i in range(n - 1)) * 0.3
        if beste is None or score < beste[0]: beste = (score, p)
    return beste[1]


def spotlight(w, h):
    """Achtergrondvlak voor de afbeelding: kaartvlak met koperen gloed, ring en logo-watermerk."""
    img = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    masker = Image.new('L', (w, h), 0)
    ImageDraw.Draw(masker).rounded_rectangle((0, 0, w - 1, h - 1), radius=48, fill=255)
    vlak = Image.new('RGBA', (w, h), INK2 + (255,))
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.hypot((xx - w / 2) / (w * 0.55), (yy - h * 0.48) / (h * 0.55))
    gl = np.clip(1 - r, 0, 1) ** 1.6
    arr = np.array(vlak).astype(float)
    for c in range(3):
        arr[..., c] = arr[..., c] * (1 - 0.75 * gl) + COPPER[c] * 0.75 * gl
    vlak = Image.fromarray(arr.astype(np.uint8))
    d = ImageDraw.Draw(vlak)
    cx, cy = w / 2, h * 0.48
    for rr, a in [(h * 0.40, 70), (h * 0.47, 40)]:
        d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=BONE + (a,), width=3)
    wm = met_alpha(mark(int(h * 1.1)), 0.06)
    vlak.alpha_composite(wm, (int(w - h * 0.75), int(h * 0.15)))
    vlak.putalpha(masker)
    img.alpha_composite(vlak)
    ImageDraw.Draw(img).rounded_rectangle((0, 0, w - 1, h - 1), radius=48, outline=COPPER + (255,), width=4)
    return img


def stralen(w, h, hoek):
    """Langzaam draaiende lichtstralen achter de Pokémon."""
    img = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(img)
    cx, cy, R = w / 2, h * 0.48, max(w, h)
    for k in range(12):
        a0 = math.radians(hoek + k * 30)
        a1 = a0 + math.radians(11)
        d.polygon([(cx, cy), (cx + R * math.cos(a0), cy + R * math.sin(a0)), (cx + R * math.cos(a1), cy + R * math.sin(a1))], fill=34)
    return img


def label(tekst, kleur=COPPER, sz=34):
    img = Image.new('RGBA', (W, 60), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f = font('JetBrainsMono', sz, 700)
    tw = sum(d.textlength(c, font=f) + 6 for c in tekst) - 6
    spaced(d, ((W - 60 - tw) / 2, 10), tekst, f, kleur, 6)
    return img


def teller(n):
    img = Image.new('RGBA', (220, 220), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, 219, 219), radius=44, fill=INK + (235,), outline=COPPER + (255,), width=6)
    f = font('Archivo', 150, 900, 112)
    bb = d.textbbox((0, 0), str(n), font=f)
    d.text(((220 - (bb[2] - bb[0])) / 2 - bb[0], (220 - (bb[3] - bb[1])) / 2 - bb[1]), str(n), font=f, fill=COPPER)
    return img


def outro():
    img = Image.new('RGBA', (W, 700), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = mark(170)
    img.paste(m, ((W - 170) // 2, 0), m)
    f = font('Archivo', 116, 900, 118)
    for i, regel in enumerate(['GOED', 'GERADEN?']):
        tw = d.textlength(regel, font=f)
        d.text(((W - tw) / 2, 220 + i * 118), regel, font=f, fill=BONE if i == 0 else COPPER)
    fm = font('JetBrainsMono', 30, 700)
    t = 'ELKE DONDERDAG EEN NIEUWE'
    tw = sum(d.textlength(c, font=fm) + 4 for c in t)
    spaced(d, ((W - tw) / 2, 490), t, fm, MUTED, 4)
    fw = font('Archivo', 52, 800, 110)
    t = 'pulldistrict.nl'
    tw = d.textlength(t, font=fw)
    d.text(((W - tw) / 2, 570), t, font=fw, fill=BONE)
    return img


SR = 44100


def deuntje(pad, n_letters):
    """Eigen, rechtenvrij donderdagdeuntje (100 BPM, F majeur, speels): speeldoos-melodie, woodblock,
    shaker en een huppelende bas. Tik per vallende tegel, rammel bij het husselen, oplopende
    speeldoos-noten per tegel bij de onthulling."""
    n = int(SR * DUUR)
    t = np.arange(n) / SR
    mix = np.zeros(n)
    rng = np.random.default_rng(5)
    beat = 60 / 100
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)

    def plak(sig, start, gain):
        i = int(start * SR)
        j = min(n, i + len(sig))
        if 0 <= i < n: mix[i:j] += sig[:j - i] * gain

    def speeldoos(m, dur=0.9):
        tt = np.arange(int(dur * SR)) / SR
        f = hz(m)
        sig = (np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(2 * np.pi * f * 4.07 * tt) * np.exp(-tt * 14)
               + 0.15 * np.sin(2 * np.pi * f * 2 * tt)) * np.exp(-tt * 4.5)
        return sig * np.minimum(1, tt / 0.002)

    def bas(m, dur):
        tt = np.arange(int(dur * SR)) / SR
        f = hz(m)
        ph = (f * tt) % 1
        tri = 4 * np.abs(ph - 0.5) - 1
        return tri * np.exp(-tt * 5) * np.minimum(1, tt / 0.005) * np.minimum(1, (dur - tt) / 0.02)

    def woodblock(f=1100, dur=0.08):
        tt = np.arange(int(dur * SR)) / SR
        return (np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(2 * np.pi * f * 1.6 * tt)) * np.exp(-tt * 70)

    tk = np.arange(int(0.3 * SR)) / SR
    kick = np.sin(2 * np.pi * np.cumsum(50 + 90 * np.exp(-tk * 35)) / SR) * np.exp(-tk * 10)
    tsh = np.arange(int(0.07 * SR)) / SR
    shaker = np.diff(rng.standard_normal(len(tsh) + 1)) * np.sin(np.pi * tsh / tsh[-1]) ** 2
    tsn = np.arange(int(0.12 * SR)) / SR
    rim = (np.sin(2 * np.pi * 820 * tsn) * 0.6 + rng.standard_normal(len(tsn)) * 0.3) * np.exp(-tsn * 45)

    # INTRO (0 tot 1.0 s): speeldoos-loopje omhoog
    for i, m in enumerate([77, 81, 84, 89]):
        plak(speeldoos(m, 0.8), 0.08 + i * 0.16, 0.20)

    # tegels vallen: woodblock per tegel, toonhoogte loopt op
    for i in range(n_letters):
        plak(woodblock(900 + 60 * i), T_VAL + i * VAL_STAP + 0.18, 0.28)

    # GROOVE (1.0 tot 7.3 s): huppelende bas, kick, rim, shaker met swing
    T0, T_SPAN = T_VAL, T_TEL[0]
    basloop = [53, 53, 57, 60, 58, 58, 55, 60]          # F F A C | Bb Bb G C
    melodie = [(0, 84), (0.75, 81), (1.5, 84), (2, 86), (3, 84), (4, 82), (4.75, 81), (5.5, 79), (6, 77)]
    k, b = T0, 0
    while k < T_SPAN - 0.01:
        plak(kick, k, 0.45 if b % 2 == 0 else 0.25)
        if b % 2 == 1: plak(rim, k, 0.16)
        plak(shaker, k, 0.06); plak(shaker, k + beat * 0.62, 0.09)   # swing
        m = basloop[b % len(basloop)]
        plak(bas(m, beat * 0.45), k, 0.32); plak(bas(m + 12, beat * 0.25), k + beat * 0.62, 0.14)
        b += 1; k += beat
    for start in (T0 + 2 * beat, T0 + 10 * beat):
        for bt, m in melodie:
            if start + bt * beat < T_SPAN - 0.2 and not (T_HUSSEL - 0.2 < start + bt * beat < T_HUSSEL + 0.6):
                plak(speeldoos(m, 0.7), start + bt * beat, 0.13)

    # HUSSEL: rammel + whoosh
    tw = np.arange(int(0.6 * SR)) / SR
    r = np.convolve(rng.standard_normal(len(tw)), np.ones(10) / 10, mode='same')
    plak(r * np.sin(np.pi * tw / tw[-1]) ** 2, T_HUSSEL - 0.1, 0.28)
    for i in range(7):
        plak(woodblock(700 + 150 * (i % 3), 0.05), T_HUSSEL + i * 0.06, 0.12)
    # hints: kleine bel
    for th in (T_HINT1, T_HINT2):
        plak(speeldoos(89, 0.6), th, 0.16); plak(speeldoos(96, 0.5), th + 0.08, 0.08)

    # SPANNING (7.3 tot 9.4 s): woodblock-tik per tel, stijgende shaker
    for tt in T_TEL:
        plak(woodblock(1400, 0.1), tt, 0.35); plak(kick, tt, 0.3)
    seg = (t >= T_SPAN) & (t < T_REVEAL)
    x = (t[seg] - T_SPAN) / (T_REVEAL - T_SPAN)
    ruis = np.diff(rng.standard_normal(seg.sum() + 1))
    mix[seg] += ruis * 0.05 * x ** 2 * (0.5 + 0.5 * np.sin(2 * np.pi * 8 * t[seg]) ** 2)
    mix[seg] += np.sin(2 * np.pi * hz(41) * t[seg]) * 0.08 * x

    # ONTHULLING: per tegel een oplopende noot uit F majeur, daarna akkoord
    schaal = [77, 79, 81, 82, 84, 86, 88, 89, 91, 93, 94, 96]
    for i in range(n_letters):
        plak(speeldoos(schaal[i % len(schaal)], 0.6), T_REVEAL + i * REVEAL_STAP, 0.15)
    T_AKK = T_REVEAL + n_letters * REVEAL_STAP + 0.15
    plak(kick, T_AKK, 0.6)
    for m in (77, 81, 84, 89):
        plak(speeldoos(m, 1.6), T_AKK, 0.10)
    plak(bas(41, 1.0), T_AKK, 0.35)
    # AFBEELDING: whoosh omhoog en sprankelend speeldoos-glissando
    tw = np.arange(int(0.5 * SR)) / SR
    r = np.convolve(rng.standard_normal(len(tw)), np.ones(6) / 6, mode='same')
    plak(r * np.sin(np.pi * tw / tw[-1]) ** 2, T_OMHOOG, 0.2)
    for i, m in enumerate([89, 93, 96, 101]):
        plak(speeldoos(m, 0.9), T_BEELD + i * 0.05, 0.10)
    plak(kick, T_BEELD, 0.4)
    k, b = T_AKK + beat, 1
    while k < IN_OUTRO - 0.05:
        plak(shaker, k, 0.06); plak(shaker, k + beat * 0.62, 0.08)
        if b % 2 == 1: plak(rim, k, 0.12)
        b += 1; k += beat

    # OUTRO: speeldoos-loopje omlaag dat oplost op F
    for i, m in enumerate([89, 84, 81, 77]):
        plak(speeldoos(m, 0.8), IN_OUTRO + i * 0.14, 0.18)
    plak(kick, IN_OUTRO + 0.6, 0.5)
    for m in (65, 72, 77, 81):
        plak(speeldoos(m, 2.0), IN_OUTRO + 0.6, 0.10)
    plak(bas(41, 1.6), IN_OUTRO + 0.6, 0.3)

    mix *= np.minimum(1, (DUUR - t) / 0.8)
    mix = np.tanh(mix * 1.4) * 0.85
    with wave.open(pad, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())


def main(naam, hint, uit, foto=None, seed=None):
    zorg_voor_fonts()
    letters = [c for c in naam.upper() if c.isalpha() or c in 'ÉÈ']
    n = len(letters)
    rng = np.random.default_rng(int(seed) if seed else sum(map(ord, naam)))
    perm_a = hussel(letters, rng, [], moeilijk=False)
    perm_b = hussel(letters, rng, [perm_a])  # perm[p] = welke letter op plek p staat; dit is de eindhusseling
    pos, sz, rijen = plekken(n)
    pos_top, _, _ = plekken(n, RIJ_Y_TOP)
    bg, kp, ot = achtergrond(), kop(), outro()
    gew = [tegel(c, sz, 'gewoon') for c in letters]
    hnt = tegel(letters[0], sz, 'hint')
    goed = [tegel(c, sz, 'goed') for c in letters]
    l_raad = label('RAAD MEE IN DE COMMENTS')
    l_hint1 = label('HINT · ' + hint.upper())
    l_hint2 = label('HINT · BEGINT MET ' + letters[0])
    l_antw = label('HET ANTWOORD')
    tellers = [teller(k) for k in (3, 2, 1)]
    onder = RIJ_Y + rijen * (sz + 30)
    plek_a = {perm_a[p]: p for p in range(n)}
    plek_b = {perm_b[p]: p for p in range(n)}
    t_klaar = T_REVEAL + (n - 1) * REVEAL_STAP + 0.35
    T_AKK = T_REVEAL + n * REVEAL_STAP + 0.15

    # spotlightvlak en afbeelding
    py = RIJ_Y_TOP + rijen * (sz + 30) + 20
    ph = min(1400 - py, 860)
    vlak = spotlight(PW, ph)
    art = None
    if foto:
        art = Image.open(foto).convert('RGBA')
        art = art.crop(art.getbbox())
        sch = min((PW - 140) / art.width, (ph - 120) / art.height)
        art = art.resize((int(art.width * sch), int(art.height * sch)), Image.LANCZOS)
        schaduw = Image.new('RGBA', (art.width, 80), (0, 0, 0, 0))
        ImageDraw.Draw(schaduw).ellipse((art.width * 0.15, 10, art.width * 0.85, 70), fill=(0, 0, 0, 120))
        schaduw = schaduw.filter(ImageFilter.GaussianBlur(14))
    vonken = [(rng.uniform(40, PW - 40), rng.uniform(40, ph - 40), rng.uniform(0, 6.28), rng.uniform(4, 9)) for _ in range(16)]

    wav = uit + '.wav'
    deuntje(wav, n)
    ff = ffmpeg_pipe(uit, wav)
    for fi in range(int(DUUR * FPS)):
        t = fi / FPS
        fr = bg.copy()
        weg = ease((t - UIT) / 0.4)
        om = ease((t - T_OMHOOG) / 0.5) if art is not None else 0.0
        # kop (maakt plaats voor de afbeelding)
        a = ease((t - 0.15) / 0.6) * (1 - weg) * (1 - om)
        if a > 0:
            laag = met_alpha(kp, a)
            fr.paste(laag, (0, int(110 + 40 * (1 - ease((t - 0.15) / 0.6)))), laag)
        # spotlight + afbeelding
        if art is not None and t >= T_OMHOOG + 0.1:
            pv = ease((t - T_OMHOOG - 0.1) / 0.45) * (1 - weg)
            if pv > 0:
                laag = vlak.copy()
                st = stralen(PW, ph, t * 14)
                glans = Image.new('RGBA', (PW, ph), BONE + (0,))
                glans.putalpha(Image.composite(st, Image.new('L', (PW, ph), 0), vlak.getchannel('A')))
                laag.alpha_composite(glans)
                dv = ImageDraw.Draw(laag)
                for (vx, vy, ph0, sp) in vonken:
                    k = (math.sin(t * sp + ph0) + 1) / 2
                    r = 2 + 5 * k
                    dv.line((vx - r * 2, vy, vx + r * 2, vy), fill=BONE + (int(200 * k),), width=2)
                    dv.line((vx, vy - r * 2, vx, vy + r * 2), fill=BONE + (int(200 * k),), width=2)
                pb_ = ease((t - T_BEELD) / 0.5)
                if pb_ > 0:
                    bounce = 1 + 0.12 * math.sin(math.pi * min(1, (t - T_BEELD) / 0.5)) * (1 - pb_ * 0.5)
                    zweef = math.sin((t - T_BEELD) * 2.2) * 8
                    s2 = (0.6 + 0.4 * pb_) * bounce
                    a2 = art.resize((max(1, int(art.width * s2)), max(1, int(art.height * s2))), Image.LANCZOS)
                    ax = (PW - a2.width) // 2
                    ay = int(ph * 0.48 - a2.height / 2 + zweef)
                    sc = met_alpha(schaduw.resize((a2.width, 80)), pb_)
                    laag.alpha_composite(sc, (ax, min(ph - 80, ay + a2.height - 50)))
                    laag.alpha_composite(met_alpha(a2, pb_), (ax, ay))
                schaal = 0.92 + 0.08 * pv
                lw, lh = int(PW * schaal), int(ph * schaal)
                laag = met_alpha(laag.resize((lw, lh), Image.LANCZOS), pv)
                fr.paste(laag, (PX + (PW - lw) // 2, int(py + (ph - lh) / 2 + 40 * (1 - pv) - 60 * weg)), laag)
        # tegels
        if weg < 1:
            for i in range(n):
                pa, pb = plek_a[i], plek_b[i]
                t_in = T_VAL + pa * VAL_STAP
                if t < t_in: continue
                p_val = ease((t - t_in) / 0.28)
                x, y = pos[pa]
                y -= (1 - p_val) * 260
                h = ease((t - T_HUSSEL - 0.03 * pa) / 0.45)
                if h > 0:
                    x = pos[pa][0] + (pos[pb][0] - pos[pa][0]) * h
                    y = pos[pa][1] + (pos[pb][1] - pos[pa][1]) * h - math.sin(math.pi * h) * (120 if pb > pa else -120)
                r = ease((t - T_REVEAL - i * REVEAL_STAP) / 0.35)
                if r > 0:
                    x = pos[pb][0] + (pos[i][0] - pos[pb][0]) * r
                    y = pos[pb][1] + (pos[i][1] - pos[pb][1]) * r - math.sin(math.pi * r) * 150
                if om > 0:
                    y = pos[i][1] + (pos_top[i][1] - pos[i][1]) * om
                if T_VAL + n * VAL_STAP + 0.3 < t < T_REVEAL and not (T_HUSSEL - 0.05 < t < T_HUSSEL + 0.6):
                    y += math.sin(t * 3.2 + i * 1.3) * 5
                if r >= 0.5: img = goed[i]
                elif i == 0 and t >= T_HINT2: img = hnt
                else: img = gew[i]
                s = 1.0
                if i == 0 and T_HINT2 <= t < T_HINT2 + 0.3: s += 0.12 * math.sin(math.pi * (t - T_HINT2) / 0.3)
                if 0 < r < 1: s += 0.1 * math.sin(math.pi * r)
                if s != 1.0:
                    k = int(sz * s); img = img.resize((k, k), Image.LANCZOS); x -= (k - sz) / 2; y -= (k - sz) / 2
                laag = met_alpha(img, p_val * (1 - weg))
                fr.paste(laag, (int(x), int(y - 60 * weg)), laag)
        # labels
        if t >= T_REVEAL + 0.2:
            lb, la = l_antw, ease((t - T_REVEAL - 0.2) / 0.4)
        elif t >= T_HINT2:
            lb, la = l_hint2, ease((t - T_HINT2) / 0.35)
        elif t >= T_HINT1:
            lb, la = l_hint1, ease((t - T_HINT1) / 0.35)
        else:
            lb, la = l_raad, ease((t - (T_VAL + n * VAL_STAP + 0.2)) / 0.4)
        la *= (1 - weg)
        if la > 0:
            ly_r = onder + 30 + 20 * (1 - la)
            ly = ly_r + (RIJ_Y_TOP - 80 - ly_r) * om
            laag = met_alpha(lb, la)
            fr.paste(laag, (0, int(ly - 60 * weg)), laag)
        # aftellen
        for i, tt in enumerate(T_TEL):
            eind = T_TEL[i + 1] if i < 2 else T_REVEAL
            if tt <= t < eind:
                p = ease((t - tt) / 0.25)
                k = max(1, int(220 * (0.7 + 0.3 * p)))
                c = met_alpha(tellers[i].resize((k, k), Image.LANCZOS), p)
                fr.paste(c, ((W - 60 - k) // 2, onder + 160 + (220 - k) // 2), c)
        fl = max(0.0, 1 - (t - T_AKK) / 0.3) * 0.25
        if t >= T_AKK and fl > 0:
            fr = Image.blend(fr, Image.new('RGB', (W, H), BONE), fl)
        p = ease((t - IN_OUTRO) / 0.7)
        if p > 0:
            laag = met_alpha(ot, p)
            fr.paste(laag, (0, int(560 + 50 * (1 - p))), laag)
        ff.stdin.write(fr.tobytes())
    ff.stdin.close(); ff.wait()
    os.remove(wav)


if __name__ == '__main__':
    main(*sys.argv[1:6])
