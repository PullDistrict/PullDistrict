#!/usr/bin/env python3
"""Maakt de zaterdagvideo 'Top 5 chase cards' voor PullDistrict (1080x1920, 30 fps, met geluid).
Ongeveer 30 seconden: intro met setlogo, aftellen van 5 naar 1 (kaart + naam + Cardmarket NM-prijs), outro.
Gebruik:
  python3 top5_video.py SETLOGO.png "SETNAAM" "PRIJSMAAND" uit.mp4 \
      FOTO1 "NAAM1" "NR1" PRIJS1  FOTO2 "NAAM2" "NR2" PRIJS2  ...  FOTO5 "NAAM5" "NR5" PRIJS5
  (kaart 1 is de duurste; de video telt af van 5 naar 1)
Kaartfoto's en setlogo komen altijd uit Toms Google Drive. Vereist: Python 3, Pillow, numpy, ffmpeg.
Hergebruikt beurzen_video.py (huisstijl); eigen zaterdag-deuntje.
"""
import sys, os, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beurzen_video as bv
from beurzen_video import (W, H, FPS, INK, INK2, COPPER, BONE, MUTED, font, ease, spaced, mark, met_alpha,
                           achtergrond, ffmpeg_pipe, zorg_voor_fonts)

DUUR = 30.0
T_START = 2.5            # eerste kaart (#5)
STAP = 5.0               # tijd per kaart (Tom: lang genoeg om de art te bekijken)
T_OUTRO = T_START + 5 * STAP   # 27.5
KH = 700                 # kaarthoogte
KY = 470                 # bovenkant kaart
LX0, LX1 = 80, 940       # veilige marges (links 80, rechts 140)


def euro(v):
    v = float(v)
    s = f'{v:,.0f}' if (v >= 100 or v % 1 == 0) else f'{v:,.2f}'
    return '€ ' + s.replace(',', 'X').replace('.', ',').replace('X', '.')


def midden(d, y, tekst, f, kleur, breedte=W, x0=0):
    d.text((x0 + (breedte - d.textlength(tekst, font=f)) / 2, y), tekst, font=f, fill=kleur)


def logo_balk():
    img = Image.new('RGBA', (W, 130), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = mark(78)
    img.paste(m, (80, 10), m)
    d.text((180, 14), 'PULLDISTRICT', font=font('Archivo', 46, 900, 118), fill=BONE)
    spaced(d, (182, 70), 'SINGLES & SEALED', font('JetBrainsMono', 20, 700), COPPER, 6)
    return img


def schaal_breed(img, maxw, maxh):
    r = min(maxw / img.width, maxh / img.height)
    return img.resize((max(1, int(img.width * r)), max(1, int(img.height * r))), Image.LANCZOS)


def intro_titel():
    img = Image.new('RGBA', (W, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f = font('Archivo', 118, 900, 118)
    midden(d, 0, 'TOP 5', f, BONE)
    midden(d, 120, 'CHASE CARDS', font('Archivo', 92, 900, 118), COPPER)
    return img


def kop_klein(setlogo):
    """Kop tijdens het aftellen: label links, klein setlogo rechts."""
    img = Image.new('RGBA', (W, 150), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    spaced(d, (82, 30), 'TOP 5 CHASE CARDS', font('JetBrainsMono', 28, 700), COPPER, 7)
    lg = schaal_breed(setlogo, 300, 130)
    img.paste(lg, (LX1 - lg.width, (150 - lg.height) // 2), lg)
    return img


def kaart_beeld(pad):
    k = Image.open(pad).convert('RGB')
    cw = int(k.width * KH / k.height)
    k = k.resize((cw, KH), Image.LANCZOS)
    if k.width < 400:  # kleine foto: iets verscherpen na opschalen
        k = k.filter(ImageFilter.UnsharpMask(radius=2, percent=80, threshold=2))
    k = k.convert('RGBA')
    m = Image.new('L', (cw, KH), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, cw - 1, KH - 1), radius=int(cw * 0.045), fill=255)
    k.putalpha(m)
    sch = Image.new('RGBA', (cw + 160, KH + 160), (0, 0, 0, 0))
    ImageDraw.Draw(sch).rounded_rectangle((80, 95, 80 + cw, 95 + KH), radius=40, fill=(0, 0, 0, 170))
    return k, sch.filter(ImageFilter.GaussianBlur(30))


def rang(n):
    img = Image.new('RGBA', (260, 230), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((0, 0), '#', font=font('Archivo', 90, 900, 118), fill=MUTED)
    d.text((62, -28), str(n), font=font('Archivo', 230, 900, 118), fill=COPPER if n == 1 else BONE)
    return img


def info(naam, nr, prijs, maand, top):
    img = Image.new('RGBA', (W, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for sz in range(64, 30, -2):
        f = font('Archivo', sz, 900, 112)
        if d.textlength(naam.upper(), font=f) <= LX1 - LX0: break
    d.text((LX0, 0), naam.upper(), font=f, fill=BONE)
    spaced(d, (LX0 + 2, 78), nr, font('JetBrainsMono', 26, 700), MUTED, 4)
    # prijsvak rechts
    bw, bh = 330, 118
    x0 = LX1 - bw
    d.rounded_rectangle((x0, 120, LX1, 120 + bh), radius=18, fill=INK2 + (255,),
                        outline=COPPER + (255,), width=4 if top else 2)
    spaced(d, (x0 + 24, 134), 'NEAR MINT', font('JetBrainsMono', 20, 700), COPPER, 5)
    d.text((x0 + 22, 160), euro(prijs), font=font('Archivo', 62, 900, 112), fill=COPPER if top else BONE)
    spaced(d, (LX0 + 2, 150), 'PRIJSINDICATIE', font('JetBrainsMono', 22, 700), MUTED, 4)
    spaced(d, (LX0 + 2, 184), maand.upper(), font('JetBrainsMono', 22, 700), MUTED, 4)
    return img


def outro():
    img = Image.new('RGBA', (W, 700), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = mark(170)
    img.paste(m, ((W - 170) // 2, 0), m)
    f = font('Archivo', 104, 900, 118)
    for i, regel in enumerate(['WELKE IS', 'JOUW FAVORIET?']):
        g = f
        while d.textlength(regel, font=g) > LX1 - LX0 + 40:
            g = font('Archivo', g.size - 4, 900, 118)
        midden(d, 220 + i * 110, regel, g, BONE if i == 0 else COPPER)
    fm = font('JetBrainsMono', 30, 700)
    t = 'ELKE ZATERDAG EEN NIEUWE TOP 5'
    tw = sum(d.textlength(c, font=fm) + 4 for c in t)
    spaced(d, ((W - tw) / 2, 480), t, fm, MUTED, 4)
    midden(d, 560, 'pulldistrict.nl', font('Archivo', 52, 800, 110), BONE)
    return img


SR = 44100


def geluid(pad):
    """Eigen, rechtenvrij zaterdag-deuntje (100 BPM, F majeur): warme pluck-synth, zachte pad,
    shaker en rimshot, whoosh bij elke kaart, tik bij elke prijs en een groot ding bij nummer 1."""
    n = int(SR * DUUR)
    t = np.arange(n) / SR
    mix = np.zeros(n)
    rng = np.random.default_rng(11)
    beat = 60 / 100
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    tt_ = lambda d: np.arange(int(d * SR)) / SR

    def plak(sig, start, gain):
        i = int(start * SR); j = min(n, i + len(sig))
        if 0 <= i < n: mix[i:j] += sig[:j - i] * gain

    def pluck(m, dur=0.4):
        tt = tt_(dur); f = hz(m)
        saw = sum(np.sin(2 * np.pi * f * k * tt) / k * np.exp(-tt * (6 + 5 * k)) for k in range(1, 7))
        return saw * np.minimum(1, tt / 0.003)

    def pad_(ms, dur):
        tt = tt_(dur)
        sig = sum(np.sin(2 * np.pi * hz(m) * tt + 0.3 * np.sin(2 * np.pi * 0.5 * tt)) for m in ms)
        return sig * np.minimum(1, tt / 0.6) * np.minimum(1, (dur - tt) / 0.6)

    def bel(m, dur=1.6):
        tt = tt_(dur); f = hz(m)
        return (np.sin(2 * np.pi * f * tt) + 0.4 * np.sin(2 * np.pi * f * 2.76 * tt) * np.exp(-tt * 5)) * np.exp(-tt * 2.2)

    tk = tt_(0.3)
    kick = np.sin(2 * np.pi * np.cumsum(48 + 120 * np.exp(-tk * 35)) / SR) * np.exp(-tk * 9)
    tr = tt_(0.06)
    rim = (np.sin(2 * np.pi * 1700 * tr) * 0.6 + np.diff(rng.standard_normal(len(tr) + 1)) * 0.4) * np.exp(-tr * 70)
    ts = tt_(0.08)
    shaker = np.diff(rng.standard_normal(len(ts) + 1)) * np.sin(np.pi * ts / 0.08) ** 2
    ttk = tt_(0.05)
    tik = np.sin(2 * np.pi * 2600 * ttk) * np.exp(-ttk * 80)

    def whoosh(d=0.45):
        tt = tt_(d)
        r = np.convolve(rng.standard_normal(len(tt)), np.ones(8) / 8, mode='same')
        return r * np.sin(np.pi * tt / d) ** 2

    # INTRO: oplopende pluck-arpeggio
    for i, m in enumerate([65, 69, 72, 77, 81]):
        plak(pluck(m, 0.5), 0.1 + i * 0.12, 0.2)
    plak(bel(77, 1.5), 0.75, 0.06)

    # GROOVE: F - Dm - Bb - C, per maat; pad eronder
    akk = [(41, [65, 69, 72]), (38, [62, 65, 69]), (34, [62, 65, 70]), (36, [64, 67, 72])]
    riff = [(0, 72), (0.75, 74), (1.5, 77), (2.5, 76), (3, 72)]
    k, b = 0.9, 0
    while k < T_OUTRO - 0.05:
        maat = (b // 4) % 4
        grond, akkoord = akk[maat]
        if b % 4 == 0:
            plak(kick, k, 0.55)
            plak(pad_(akkoord, beat * 4), k, 0.035)
            plak(pluck(grond, beat * 1.5), k, 0.22)
            if (b // 4) % 2 == 0:
                for bt, m in riff: plak(pluck(m, 0.45), k + bt * beat, 0.11)
        if b % 4 == 2: plak(kick, k, 0.4); plak(pluck(grond, beat), k, 0.18)
        if b % 4 in (1, 3): plak(rim, k, 0.22)
        for s8 in range(2): plak(shaker, k + s8 * beat / 2, 0.05 if s8 else 0.035)
        b += 1; k += beat

    # per kaart: whoosh + tik bij de prijs; nummer 1 krijgt stilte, opbouw en een groot ding
    for i in range(5):
        tk0 = T_START + i * STAP
        plak(whoosh(), tk0 - 0.25, 0.2)
        plak(tik, tk0 + 0.75, 0.45)
    t1 = T_START + 4 * STAP
    seg = (t >= t1 - 0.6) & (t < t1)
    x = (t[seg] - (t1 - 0.6)) / 0.6
    mix[seg] += np.convolve(rng.standard_normal(seg.sum()), np.ones(5) / 5, mode='same') * 0.12 * x ** 2
    for m in (77, 81, 84, 89):
        plak(bel(m, 2.2), t1 + 0.75, 0.07)
    plak(kick, t1 + 0.75, 0.6)

    # OUTRO: pluck-riff die oplost op F
    for i, m in enumerate([84, 81, 77, 79, 81, 89]):
        plak(pluck(m, 0.6), T_OUTRO + 0.1 + i * 0.12, 0.18)
    plak(kick, T_OUTRO + 0.82, 0.5); plak(pad_([53, 65, 69, 72], 2.0), T_OUTRO + 0.82, 0.05)

    mix *= np.minimum(1, (DUUR - t) / 0.8)
    mix = np.tanh(mix * 1.3) * 0.85
    with wave.open(pad, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())


def main(setlogo, setnaam, maand, uit, *kaarten):
    zorg_voor_fonts()
    assert len(kaarten) == 20, 'geef 5 kaarten: FOTO NAAM NR PRIJS'
    lijst = [kaarten[i:i + 4] for i in range(0, 20, 4)]  # index 0 = nummer 1
    logo = Image.open(setlogo).convert('RGBA')
    bg, lb, ot, it, kk = achtergrond(), logo_balk(), outro(), intro_titel(), kop_klein(logo)
    groot_logo = schaal_breed(logo, 760, 430)
    items = []
    for i, (foto, naam, nr, prijs) in enumerate(lijst):
        k, sch = kaart_beeld(foto)
        items.append(dict(n=i + 1, k=k, sch=sch, rang=rang(i + 1), info=info(naam, nr, prijs, maand, i == 0)))
    volgorde = items[::-1]  # 5 .. 1

    wav = uit + '.wav'
    geluid(wav)
    ff = ffmpeg_pipe(uit, wav)
    for fi in range(int(DUUR * FPS)):
        t = fi / FPS
        fr = bg.copy()
        weg = ease((t - (T_OUTRO - 0.4)) / 0.4)
        # logo-balk
        a = ease((t - 0.1) / 0.5) * (1 - weg)
        if a > 0:
            l = met_alpha(lb, a); fr.paste(l, (0, 100), l)
        # intro: titel + groot setlogo
        uit_i = ease((t - (T_START - 0.45)) / 0.35)
        a = ease((t - 0.25) / 0.5) * (1 - uit_i)
        if a > 0:
            l = met_alpha(it, a); fr.paste(l, (0, int(330 + 30 * (1 - a))), l)
        a = ease((t - 0.6) / 0.5) * (1 - uit_i)
        if a > 0:
            s = 0.85 + 0.15 * a
            g = groot_logo.resize((int(groot_logo.width * s), int(groot_logo.height * s)), Image.LANCZOS)
            g = met_alpha(g, a); fr.paste(g, ((W - g.width) // 2, 700 + (430 - g.height) // 2), g)
            spaced_l = Image.new('RGBA', (W, 60), (0, 0, 0, 0)); dd = ImageDraw.Draw(spaced_l)
            fm = font('JetBrainsMono', 26, 700); txt = 'CARDMARKET · NEAR MINT'
            tw = sum(dd.textlength(c, font=fm) + 5 for c in txt)
            spaced(dd, ((W - tw) / 2, 10), txt, fm, MUTED, 5)
            l = met_alpha(spaced_l, a); fr.paste(l, (0, 1180), l)
        # kleine kop tijdens aftellen
        a = ease((t - T_START + 0.3) / 0.4) * (1 - weg)
        if a > 0:
            l = met_alpha(kk, a); fr.paste(l, (0, 250), l)
        # kaarten
        for j, it_ in enumerate(volgorde):
            t0 = T_START + j * STAP
            t1 = t0 + STAP if j < 4 else T_OUTRO
            if not (t0 - 0.3 <= t < t1 + 0.35): continue
            pin = ease((t - t0 + 0.3) / 0.45)
            pout = ease((t - t1) / 0.35)
            a = pin * (1 - pout)
            if a <= 0: continue
            k, sch = it_['k'], it_['sch']
            cw = k.width
            KX = LX1 - cw - 10
            xo = int(520 * (1 - pin)) - int(520 * pout)
            # nummer 1: lichte puls
            sc = 1 + 0.05 * max(0.0, min(1.0, (t - t0) / STAP))  # langzaam inzoomen
            if it_['n'] == 1:
                sc += 0.035 * max(0, 1 - abs(t - t0 - 0.75) / 0.35)
            kk_, ss_ = k, sch
            if sc != 1.0:
                kk_ = k.resize((int(cw * sc), int(KH * sc)), Image.LANCZOS)
            ox = (kk_.width - cw) // 2; oy = (kk_.height - KH) // 2
            s = met_alpha(ss_, a); fr.paste(s, (KX - 80 + xo, KY - 80), s)
            c = met_alpha(kk_, a); fr.paste(c, (KX - ox + xo, KY - oy), c)
            # rangnummer links, schuift op na de kaart
            ar = ease((t - t0 - 0.1) / 0.35) * (1 - pout)
            if ar > 0:
                r = met_alpha(it_['rang'], ar); fr.paste(r, (LX0 - int(40 * (1 - ar)), KY + 10), r)
            # info + prijs
            ai = ease((t - t0 - 0.45) / 0.35) * (1 - pout)
            if ai > 0:
                l = met_alpha(it_['info'], ai); fr.paste(l, (0, KY + KH + 30 + int(20 * (1 - ai))), l)
            # flits bij nummer 1
            if it_['n'] == 1 and t0 + 0.75 <= t < t0 + 1.05:
                fr = Image.blend(fr, Image.new('RGB', (W, H), BONE), 0.3 * (1 - (t - t0 - 0.75) / 0.3))
        # outro
        p = ease((t - T_OUTRO) / 0.7)
        if p > 0:
            l = met_alpha(ot, p); fr.paste(l, (0, int(560 + 50 * (1 - p))), l)
        ff.stdin.write(fr.tobytes())
    ff.stdin.close(); ff.wait()
    os.remove(wav)


if __name__ == '__main__':
    main(*sys.argv[1:])
