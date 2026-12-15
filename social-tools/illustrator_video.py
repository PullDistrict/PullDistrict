#!/usr/bin/env python3
"""Maakt de vrijdagvideo 'Illustrator in de spotlight' voor PullDistrict (1080x1920, 30 fps, met geluid).
Ongeveer 30 seconden: intro met de naam van de illustrator en een waaier van de kaarten,
daarna de top 5 (aftellen van 5 naar 1) met langzame zoom over de artwork, en een outro.
Gebruik:
  python3 illustrator_video.py "ILLUSTRATOR" "KORTE ZIN OVER DE STIJL" uit.mp4 \
      FOTO1 "NAAM1" "SET1 · JAAR" ... FOTO5 "NAAM5" "SET5 · JAAR"
  (kaart 1 is de topper; de video telt af van 5 naar 1)
Kaartafbeeldingen: Toms Google Drive of images.pokemontcg.io (door Tom toegestaan).
Vereist: Python 3, Pillow, numpy, ffmpeg. Hergebruikt beurzen_video.py (huisstijl); eigen vrijdag-deuntje.
"""
import sys, os, wave, textwrap
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beurzen_video import (W, H, FPS, INK, INK2, COPPER, BONE, MUTED, font, ease, spaced, mark, met_alpha,
                           achtergrond, ffmpeg_pipe, zorg_voor_fonts)

DUUR = 30.0
T_START = 3.0
STAP = 5.0
T_OUTRO = T_START + 5 * STAP   # 28.0
KH = 820
KY = 400
LX0, LX1 = 80, 940


def midden(d, y, tekst, f, kleur):
    d.text(((W - d.textlength(tekst, font=f)) / 2, y), tekst, font=f, fill=kleur)


def spaced_midden(d, y, tekst, f, kleur, sp):
    tw = sum(d.textlength(c, font=f) + sp for c in tekst) - sp
    spaced(d, ((W - tw) / 2, y), tekst, f, kleur, sp)


def logo_balk():
    img = Image.new('RGBA', (W, 130), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = mark(78)
    img.paste(m, (80, 10), m)
    d.text((180, 14), 'PULLDISTRICT', font=font('Archivo', 46, 900, 118), fill=BONE)
    spaced(d, (182, 70), 'SINGLES & SEALED', font('JetBrainsMono', 20, 700), COPPER, 6)
    return img


def intro_titel(naam, zin):
    img = Image.new('RGBA', (W, 520), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    spaced_midden(d, 0, 'ILLUSTRATOR IN DE SPOTLIGHT', font('JetBrainsMono', 28, 700), COPPER, 7)
    for sz in range(130, 60, -4):
        f = font('Archivo', sz, 900, 118)
        if max(d.textlength(w, font=f) for w in naam.upper().split()) <= LX1 - LX0: break
    y = 60
    for w in naam.upper().split():
        midden(d, y, w, f, BONE)
        y += int(sz * 1.02)
    fz = font('InterTight', 34, 500)
    for regel in textwrap.wrap(zin, 40):
        midden(d, y + 20, regel, fz, MUTED)
        y += 46
    return img


def kop_klein(naam):
    img = Image.new('RGBA', (W, 80), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x = spaced(d, (82, 20), 'TOP 5 VAN ', font('JetBrainsMono', 28, 700), MUTED, 6)
    spaced(d, (x, 20), naam.upper(), font('JetBrainsMono', 28, 700), COPPER, 6)
    return img


def kaart_beeld(pad, kh):
    k = Image.open(pad).convert('RGBA')
    cw = int(k.width * kh / k.height)
    k = k.resize((cw, kh), Image.LANCZOS)
    m = Image.new('L', (cw, kh), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, cw - 1, kh - 1), radius=int(cw * 0.045), fill=255)
    a = Image.composite(k.getchannel('A'), Image.new('L', (cw, kh), 0), m) if 'A' in k.getbands() else m
    k.putalpha(a)
    sch = Image.new('RGBA', (cw + 160, kh + 160), (0, 0, 0, 0))
    ImageDraw.Draw(sch).rounded_rectangle((80, 95, 80 + cw, 95 + kh), radius=40, fill=(0, 0, 0, 170))
    return k, sch.filter(ImageFilter.GaussianBlur(30))


def info(n, naam, setjaar):
    img = Image.new('RGBA', (W, 230), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fr = font('Archivo', 150, 900, 118)
    d.text((LX0 - 4, -24), str(n), font=fr, fill=COPPER if n == 1 else BONE)
    x = LX0 + d.textlength(str(n), font=fr) + 30
    for sz in range(66, 30, -2):
        f = font('Archivo', sz, 900, 112)
        if d.textlength(naam.upper(), font=f) <= LX1 - x: break
    d.text((x, 14), naam.upper(), font=f, fill=BONE)
    spaced(d, (x + 2, 30 + sz), setjaar.upper(), font('JetBrainsMono', 26, 700), MUTED, 4)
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
    spaced_midden(d, 480, 'ELKE VRIJDAG EEN NIEUWE ILLUSTRATOR', font('JetBrainsMono', 28, 700), MUTED, 4)
    midden(d, 560, 'pulldistrict.nl', font('Archivo', 52, 800, 110), BONE)
    return img


SR = 44100


def geluid(pad):
    """Eigen, rechtenvrij vrijdagdeuntje: 100 BPM, Bes majeur, warme e-piano-akkoorden met tremolo,
    zachte sub-bas, brush-hats en rim, whoosh bij elke kaart, klokje bij nummer 1."""
    n = int(SR * DUUR)
    t = np.arange(n) / SR
    mix = np.zeros(n)
    rng = np.random.default_rng(21)
    beat = 60 / 100
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)

    def plak(sig, start, gain):
        i = int(start * SR)
        j = min(n, i + len(sig))
        if 0 <= i < n: mix[i:j] += sig[:j - i] * gain

    def epiano(m, dur):
        tt = np.arange(int(dur * SR)) / SR
        f = hz(m)
        sig = (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * f * 2 * tt) * np.exp(-tt * 3)
               + 0.12 * np.sin(2 * np.pi * f * 7.1 * tt) * np.exp(-tt * 25))
        env = np.minimum(1, tt / 0.006) * np.exp(-tt * 1.4) * np.minimum(1, (dur - tt) / 0.15)
        return sig * env * (1 + 0.12 * np.sin(2 * np.pi * 5 * tt))

    def klok(m, dur=2.2):
        tt = np.arange(int(dur * SR)) / SR
        f = hz(m)
        return (np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(2 * np.pi * f * 3.01 * tt) * np.exp(-tt * 4)) * np.exp(-tt * 2)

    def sub(m, dur):
        tt = np.arange(int(dur * SR)) / SR
        return np.sin(2 * np.pi * hz(m) * tt) * np.minimum(1, tt / 0.01) * np.exp(-tt * 1.8)

    tk = np.arange(int(0.3 * SR)) / SR
    kick = np.sin(2 * np.pi * np.cumsum(48 + 80 * np.exp(-tk * 30)) / SR) * np.exp(-tk * 9)
    tb = np.arange(int(0.12 * SR)) / SR
    brush = np.convolve(rng.standard_normal(len(tb)), np.ones(4) / 4, mode='same') * np.exp(-tb * 30)
    tr = np.arange(int(0.1 * SR)) / SR
    rim = (np.sin(2 * np.pi * 1100 * tr) * 0.5 + rng.standard_normal(len(tr)) * 0.25) * np.exp(-tr * 50)

    # akkoorden per maat: Bes maj7, Gm7, Es maj7, F (sus naar maj)
    akk = [((46,), (62, 65, 69, 72)), ((43,), (62, 65, 67, 70)), ((39,), (58, 62, 63, 67)), ((41,), (60, 63, 65, 69))]
    maat = 4 * beat
    k, i = 0.0, 0
    while k < T_OUTRO + 0.5:
        bas, noten = akk[i % 4]
        for m in noten:
            plak(epiano(m, maat * 0.95), k, 0.045)
        plak(sub(bas[0], maat * 0.9), k, 0.20)
        plak(sub(bas[0] + 12, beat), k + 2.5 * beat, 0.08)
        k += maat; i += 1

    # beat vanaf de eerste kaart, intro alleen e-piano en brush
    k, b = 0.0, 0
    while k < T_OUTRO - 0.05:
        if k >= T_START - 0.05:
            if b % 4 == 0 or (b % 4 == 2): plak(kick, k, 0.42)
            if b % 4 in (1, 3): plak(rim, k, 0.10)
        plak(brush, k, 0.05); plak(brush, k + beat * 0.6, 0.035)
        b += 1; k += beat

    # whoosh bij elke kaart, klein motiefje bij elk nummer, klok bij nummer 1
    tw = np.arange(int(0.5 * SR)) / SR
    motief = [74, 77, 79, 81, 82]
    for j in range(5):
        t0 = T_START + j * STAP
        r = np.convolve(rng.standard_normal(len(tw)), np.ones(10) / 10, mode='same')
        plak(r * np.sin(np.pi * tw / tw[-1]) ** 2, t0 - 0.35, 0.2)
        plak(epiano(motief[j], 0.6), t0 + 0.45, 0.10)
        plak(epiano(motief[j] + 5, 0.6), t0 + 0.65, 0.08)
    t1 = T_START + 4 * STAP
    for m in (82, 86, 89):
        plak(klok(m), t1 + 0.45, 0.08)
    plak(kick, t1 + 0.45, 0.5)

    # outro: opgaand loopje dat oplost op Bes
    for i2, m in enumerate([70, 74, 77, 81, 82]):
        plak(epiano(m, 0.7), T_OUTRO + 0.1 + i2 * 0.13, 0.12)
    for m in (58, 65, 70, 74):
        plak(epiano(m, 2.0), T_OUTRO + 0.8, 0.07)
    plak(sub(34, 2.0), T_OUTRO + 0.8, 0.25)
    plak(klok(82), T_OUTRO + 0.8, 0.06)

    mix *= np.minimum(1, t / 0.4) * np.minimum(1, (DUUR - t) / 1.0)
    mix = np.tanh(mix * 1.4) * 0.85
    with wave.open(pad, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())


def main(naam, zin, uit, *kaarten):
    zorg_voor_fonts()
    assert len(kaarten) == 15, 'geef 5 kaarten: FOTO NAAM "SET · JAAR"'
    lijst = [kaarten[i:i + 3] for i in range(0, 15, 3)]  # index 0 = nummer 1
    bg, lb, ot, it, kk = achtergrond(), logo_balk(), outro(), intro_titel(naam, zin), kop_klein(naam)
    items = []
    for i, (foto, kn, sj) in enumerate(lijst):
        k, sch = kaart_beeld(foto, KH)
        items.append(dict(n=i + 1, k=k, sch=sch, info=info(i + 1, kn, sj), foto=foto))
    volgorde = items[::-1]
    # waaier voor de intro
    waaier = []
    for j, it_ in enumerate(volgorde):
        k, _ = kaart_beeld(it_["foto"], 400)
        waaier.append(k.rotate((j - 2) * -9, resample=Image.BICUBIC, expand=True))

    wav = uit + '.wav'
    geluid(wav)
    ff = ffmpeg_pipe(uit, wav)
    for fi in range(int(DUUR * FPS)):
        t = fi / FPS
        fr = bg.copy()
        weg = ease((t - (T_OUTRO - 0.4)) / 0.4)
        a = ease((t - 0.1) / 0.5) * (1 - weg)
        if a > 0:
            l = met_alpha(lb, a); fr.paste(l, (0, 100), l)
        # intro
        uit_i = ease((t - (T_START - 0.45)) / 0.35)
        a = ease((t - 0.2) / 0.5) * (1 - uit_i)
        if a > 0:
            l = met_alpha(it, a); fr.paste(l, (0, int(300 + 30 * (1 - a))), l)
        for j, w_ in enumerate(waaier):
            a = ease((t - 0.6 - j * 0.12) / 0.45) * (1 - uit_i)
            if a <= 0: continue
            cx = W // 2 - 30 + (j - 2) * 125
            cy = 1180 + abs(j - 2) * 22 + int(60 * (1 - a))
            l = met_alpha(w_, a); fr.paste(l, (cx - w_.width // 2, cy - w_.height // 2), l)
        # kleine kop tijdens aftellen
        a = ease((t - T_START + 0.3) / 0.4) * (1 - weg)
        if a > 0:
            l = met_alpha(kk, a); fr.paste(l, (0, 260), l)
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
            sc = 1 + 0.06 * max(0.0, min(1.0, (t - t0) / STAP))
            if it_['n'] == 1:
                sc += 0.03 * max(0, 1 - abs(t - t0 - 0.45) / 0.35)
            kk_ = k.resize((int(cw * sc), int(KH * sc)), Image.BICUBIC)
            KX = (W - 60 - cw) // 2
            xo = int(560 * (1 - pin)) - int(560 * pout)
            ox = (kk_.width - cw) // 2; oy = (kk_.height - KH) // 2
            s = met_alpha(sch, a); fr.paste(s, (KX - 80 + xo, KY - 80), s)
            c = met_alpha(kk_, a); fr.paste(c, (KX - ox + xo, KY - oy), c)
            ai = ease((t - t0 - 0.35) / 0.35) * (1 - pout)
            if ai > 0:
                l = met_alpha(it_['info'], ai); fr.paste(l, (int(-40 * (1 - ai)), KY + KH + 50), l)
            if it_['n'] == 1 and t0 + 0.45 <= t < t0 + 0.75:
                fr = Image.blend(fr, Image.new('RGB', (W, H), BONE), 0.28 * (1 - (t - t0 - 0.45) / 0.3))
        p = ease((t - T_OUTRO) / 0.7)
        if p > 0:
            l = met_alpha(ot, p); fr.paste(l, (0, int(560 + 50 * (1 - p))), l)
        ff.stdin.write(fr.tobytes())
    ff.stdin.close(); ff.wait()
    os.remove(wav)


if __name__ == '__main__':
    main(*sys.argv[1:])
