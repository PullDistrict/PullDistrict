#!/usr/bin/env python3
"""Maakt een 'rad van fortuin' video voor de giveaway-winnaar (1080x1920, 30 fps, 16 s, met eigen geluid).
Het rad draait ongeveer 10 seconden met alle namen en stopt op de winnaar (die Tom en Tim zelf geloot hebben).
Gebruik:
  python3 rad_video.py namen.txt WINNAAR "PRIJS REGEL 1" "PRIJS REGEL 2" uit.mp4
  bijv. ... namen.txt momandmilantcg "GEM VOL 7" "BOOSTER BOX · PSYDUCK" social/giveaway-winnaar-2026-12-23.mp4
namen.txt: een naam per regel. Vereist: Python 3, Pillow, numpy, ffmpeg.
Hergebruikt beurzen_video.py (huisstijl, ffmpeg_pipe) en giveaway_video.py (confetti, sterren).
"""
import sys, os, math, wave
from PIL import Image, ImageDraw
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beurzen_video as bv
from beurzen_video import (W, H, FPS, INK, INK2, COPPER, BONE, MUTED, font, ease, spaced, mark, met_alpha,
                           achtergrond, ffmpeg_pipe, zorg_voor_fonts)
import giveaway_video as gv

DUUR = 16.0
T_START, T_STOP = 1.2, 11.2          # rad draait ~10 s
T_KAART, T_OUTRO = 12.2, 14.4
R = 430                              # straal van het rad
CX, CY = 80 + R, 1000                # binnen marges links 80 / rechts 140
DONKER2 = (44, 46, 50)
KOPER2 = (168, 110, 50)


def kop():
    img = Image.new('RGBA', (W, 480), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = mark(78)
    img.paste(m, (80, 40), m)
    d.text((180, 44), 'PULLDISTRICT', font=font('Archivo', 46, 900, 118), fill=BONE)
    spaced(d, (182, 100), 'SINGLES & SEALED', font('JetBrainsMono', 20, 700), COPPER, 6)
    spaced(d, (80, 210), 'GIVEAWAY 100 VOLGERS', font('JetBrainsMono', 30, 700), COPPER, 8)
    d.text((70, 250), 'WIE WINT?', font=font('Archivo', 132, 900, 118), fill=BONE)
    return img


def maak_rad(namen):
    s = 2  # supersampling
    r = R * s
    n = len(namen)
    seg = 360 / n
    img = Image.new('RGBA', (2 * r, 2 * r), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    kleuren = [INK2, COPPER, DONKER2, KOPER2]
    for i in range(n):
        # PIL-hoeken: 0 = rechts, met de klok mee. Segment i begint bij 'boven' + i*seg.
        a0 = -90 + i * seg
        d.pieslice((0, 0, 2 * r - 1, 2 * r - 1), a0, a0 + seg, fill=kleuren[i % 4])
    # dunne scheidingslijnen
    for i in range(n):
        a = math.radians(-90 + i * seg)
        d.line([(r, r), (r + r * math.cos(a), r + r * math.sin(a))], fill=INK + (255,), width=2 * s)
    # namen radiaal, van binnen naar buiten
    r_in, r_uit = 92 * s, (R - 22) * s
    ruimte = r_uit - r_in
    for i, naam in enumerate(namen):
        size = 27 * s
        f = font('InterTight', size, 700)
        while d.textlength(naam, font=f) > ruimte and size > 14 * s:
            size -= s; f = font('InterTight', size, 700)
        tw = d.textlength(naam, font=f)
        laag = Image.new('RGBA', (2 * r, 2 * r), (0, 0, 0, 0))
        dl = ImageDraw.Draw(laag)
        kleur = INK if i % 2 == 1 else BONE
        dl.text((r + r_uit - tw, r), naam, font=f, fill=kleur, anchor='lm')
        phi = (i + 0.5) * seg                     # met de klok mee vanaf boven
        laag = laag.rotate(90 - phi, resample=Image.BICUBIC)
        img.alpha_composite(laag)
    # rand en naaf
    d.ellipse((0, 0, 2 * r - 1, 2 * r - 1), outline=COPPER + (255,), width=12 * s)
    d.ellipse((r - 80 * s, r - 80 * s, r + 80 * s, r + 80 * s), fill=INK + (255,), outline=COPPER + (255,), width=6 * s)
    m = mark(96 * s)
    img.paste(m, (r - 48 * s, r - 48 * s), m)
    return img.resize((2 * R, 2 * R), Image.LANCZOS)


def lampjes(t, n=24, stop=False):
    """Lampjes rond het rad; lopen rond tijdens het draaien, knipperen samen bij de winnaar."""
    laag = Image.new('RGBA', (2 * R + 60, 2 * R + 60), (0, 0, 0, 0))
    d = ImageDraw.Draw(laag)
    c = R + 30
    for k in range(n):
        a = 2 * math.pi * k / n
        x, y = c + (R + 8) * math.sin(a), c - (R + 8) * math.cos(a)
        if stop:
            aan = int(t * 6) % 2 == 0
        else:
            aan = (k + int(t * 10)) % 3 == 0
        kl = BONE + (255,) if aan else MUTED + (120,)
        d.ellipse((x - 7, y - 7, x + 7, y + 7), fill=kl)
    return laag


def wijzer():
    img = Image.new('RGBA', (90, 110), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(6, 4), (84, 4), (45, 104)], fill=INK + (255,))
    d.polygon([(14, 10), (76, 10), (45, 92)], fill=BONE + (255,))
    return img


def winnaar_kaart(winnaar, regel1, regel2):
    img = Image.new('RGBA', (860, 600), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, 859, 599), 36, fill=INK2 + (245,), outline=COPPER + (255,), width=6)
    spaced(d, (60, 56), 'DE WINNAAR IS', font('JetBrainsMono', 34, 700), COPPER, 9)
    naam = '@' + winnaar
    size = 96
    f = font('Archivo', size, 900, 100)
    while d.textlength(naam, font=f) > 740 and size > 40:
        size -= 2; f = font('Archivo', size, 900, 100)
    d.text((56, 110 + (96 - size) // 2), naam, font=f, fill=BONE)
    d.text((60, 250), 'GEFELICITEERD!', font=font('Archivo', 62, 900, 118), fill=COPPER)
    spaced(d, (62, 350), 'JE WINT', font('JetBrainsMono', 26, 700), MUTED, 6)
    d.text((60, 388), regel1, font=font('Archivo', 44, 900, 112), fill=BONE)
    d.text((60, 440), regel2, font=font('Archivo', 34, 800, 110), fill=COPPER)
    spaced(d, (62, 522), 'WE STUREN JE EEN DM!', font('JetBrainsMono', 30, 700), BONE, 6)
    return img


def outro():
    img = Image.new('RGBA', (W, 680), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = mark(150)
    img.paste(m, ((W - 150) // 2, 0), m)
    f = font('Archivo', 104, 900, 118)
    for i, regel in enumerate(['BEDANKT', 'ALLEMAAL!']):
        tw = d.textlength(regel, font=f)
        d.text(((W - tw) / 2, 190 + i * 108), regel, font=f, fill=BONE if i == 0 else COPPER)
    fm = font('JetBrainsMono', 30, 700)
    t = 'VOLGENDE GIVEAWAY BIJ'
    tw = sum(d.textlength(c, font=fm) + 5 for c in t)
    spaced(d, ((W - tw) / 2, 440), t, fm, MUTED, 5)
    fv = font('Archivo', 78, 900, 118)
    tw = d.textlength('250 VOLGERS', font=fv)
    d.text(((W - tw) / 2, 482), '250 VOLGERS', font=fv, fill=BONE)
    fw = font('Archivo', 46, 800, 110)
    tw = d.textlength('pulldistrict.nl', font=fw)
    d.text(((W - tw) / 2, 600), 'pulldistrict.nl', font=fw, fill=COPPER)
    return img


# ---------- beweging ----------
def hoek_op(t, totaal):
    """Draaihoek (graden, met de klok mee): snel op gang, dan heel lang uitlopen."""
    if t <= T_START: return 0.0
    p = min(1.0, (t - T_START) / (T_STOP - T_START))
    # korte aanloop (eerste 8%), daarna ease-out quartic
    a = 0.08
    if p < a:
        q = p / a
        return totaal * 0.06 * q * q
    q = (p - a) / (1 - a)
    return totaal * (0.06 + 0.94 * (1 - (1 - q) ** 4))


# ---------- geluid: eigen deuntje voor het rad ----------
SR = 44100


def geluid(pad, tikken, t_stop):
    """Vrolijk deuntje in F majeur, 120 BPM: zachte marimba-melodie, bas en beat, zachte houtjes als tik."""
    n = int(SR * DUUR); t = np.arange(n) / SR
    mix = np.zeros(n); rng = np.random.default_rng(23)
    bpm = 120; beat = 60 / bpm

    def plak(sig, start, gain):
        i = int(start * SR); j = min(n, i + len(sig))
        if 0 <= i < n: mix[i:j] += sig[:j - i] * gain

    def env(dur, k): tt = np.arange(int(dur * SR)) / SR; return tt, np.exp(-tt * k)

    def marimba(f, dur=0.5):
        tt, e = env(dur, 9)
        return (np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(2 * np.pi * 4 * f * tt) * np.exp(-tt * 30)) * e

    tk, ek = env(0.25, 14)
    kick = np.sin(2 * np.pi * np.cumsum(55 + 90 * np.exp(-tk * 35)) / SR) * ek
    th, eh = env(0.04, 90); hat = np.diff(rng.standard_normal(len(th) + 1)) * eh
    tc, ec = env(0.15, 28)
    clap = sum(np.roll(rng.standard_normal(len(tc)) * ec, int(k * 0.01 * SR)) for k in range(3)) / 3
    # F - C - Dm - Bb
    grond = [87.31, 65.41, 73.42, 58.27]
    akk = [[349.2, 440.0, 523.3], [329.6, 392.0, 523.3], [349.2, 440.0, 587.3], [349.2, 466.2, 587.3]]
    # vrolijke melodie (achtsten), per maat
    mel = [[698.5, 0, 880.0, 1046.5, 880.0, 0, 698.5, 784.0],
           [784.0, 0, 659.3, 784.0, 1046.5, 0, 784.0, 659.3],
           [880.0, 0, 698.5, 880.0, 1174.7, 0, 1046.5, 880.0],
           [932.3, 0, 880.0, 784.0, 698.5, 0, 784.0, 0]]
    k, b = 0.0, 0
    while k < DUUR - 0.6:
        maat = (b // 4) % 4
        plak(kick, k, 0.4)
        if b % 2 == 1: plak(clap, k, 0.12)
        plak(hat, k + beat / 2, 0.035)
        tb, eb = env(beat * 0.5, 7)
        plak(np.sin(2 * np.pi * grond[maat] * tb) * eb, k + beat / 2, 0.22)
        plak(np.sin(2 * np.pi * grond[maat] * tb) * eb, k, 0.18)
        # akkoord zacht op elke tel
        for f in akk[maat]:
            plak(marimba(f / 2, 0.4), k, 0.025)
        # melodie
        for j in range(2):
            f = mel[maat][(b % 4) * 2 + j]
            if f: plak(marimba(f), k + j * beat / 2, 0.07 if k < t_stop else 0.09)
        k += beat; b += 1
    # zachte houtjes-tik, nooit sneller dan 12 per seconde
    tw_, ew = env(0.05, 70)
    hout = np.sin(2 * np.pi * 1100 * tw_) * ew
    laatst = -1
    for s in tikken:
        if s - laatst >= 0.085:
            plak(hout, s, 0.06); laatst = s
    # onthulling: vrolijk belletjes-arpeggio en een zachte shaker
    for j, f in enumerate([698.5, 880.0, 1046.5, 1396.9, 1760.0, 2093.0]):
        plak(marimba(f, 1.0), t_stop + j * 0.07, 0.09)
    ts = np.arange(int(1.2 * SR)) / SR
    plak(np.diff(rng.standard_normal(len(ts) + 1)) * np.exp(-ts * 3) * 0.5, t_stop, 0.08)
    # ding bij de outro
    for j, f in enumerate([1046.5, 1396.9]):
        plak(marimba(f, 1.2), T_OUTRO + 0.1 + j * 0.1, 0.08)
    mix *= np.minimum(1, (DUUR - t) / 0.8) * np.minimum(1, t / 0.02)
    mix = np.tanh(mix * 1.3) * 0.75
    with wave.open(pad, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix * 32767).astype(np.int16).tobytes())


def main(namen_pad, winnaar, regel1, regel2, uit, alleen_frames=None):
    zorg_voor_fonts()
    namen = [r.strip() for r in open(namen_pad, encoding='utf-8') if r.strip()]
    if winnaar not in namen:
        sys.exit(f'winnaar {winnaar} staat niet in de namenlijst')
    # vaste, door elkaar gehusselde volgorde zodat de winnaar niet opvalt
    rng = np.random.default_rng(2026)
    namen = [namen[i] for i in rng.permutation(len(namen))]
    n = len(namen); seg = 360 / n; w = namen.index(winnaar)
    # eindhoek: winnaar-segment onder de wijzer, net iets uit het midden, na 7 volle rondes
    phi_doel = (w + 0.38) * seg
    totaal = 7 * 360 + (360 - phi_doel) % 360

    bg = achtergrond(); kp = kop(); rad = maak_rad(namen); wz = wijzer()
    kaart = winnaar_kaart(winnaar, regel1, regel2); ot = outro()
    confetti = gv.maak_confetti(60, seed=11)
    burst1 = gv.maak_burst(70, seed=4, cx=CX, cy=CY - 200)
    burst2 = gv.maak_burst(60, seed=8, cx=CX + 200, cy=CY)
    sterren = [(150, 560, 20, 0.0), (930, 640, 16, 1.5), (960, 1300, 22, 3.0), (140, 1380, 14, 4.2)]
    # hoogtepunt van het winnaarsegment voor de markering
    gloed = Image.new('RGBA', rad.size, (0, 0, 0, 0))
    ImageDraw.Draw(gloed).pieslice((0, 0, 2 * R - 1, 2 * R - 1), -90 + w * seg, -90 + (w + 1) * seg, fill=BONE + (110,))

    # tikmomenten: elke keer dat een scheidingslijn de wijzer passeert
    tikken, vorige = [], 0
    for i in range(int(DUUR * 600)):
        tt = i / 600
        k = int(hoek_op(tt, totaal) // seg)
        if k != vorige: tikken.append(tt); vorige = k
    wav = uit + '.wav'
    geluid(wav, tikken, T_STOP)
    ff = None if alleen_frames else ffmpeg_pipe(uit, wav)
    frames = alleen_frames if alleen_frames else range(int(DUUR * FPS))
    for fi in frames:
        t = fi / FPS
        fr = bg.copy().convert('RGBA')
        # confetti na de onthulling
        if t >= T_STOP:
            fr.alpha_composite(gv.feest_laag(t - T_STOP, confetti, [(burst1, 0.0), (burst2, 0.25)], sterren,
                                             dicht=min(1, (t - T_STOP) / 0.6)))
        ka = ease(t / 0.6)
        fr.alpha_composite(met_alpha(kp, ka), (0, int(-30 * (1 - ka))))
        # rad
        verdwijn = 1 - ease((t - T_OUTRO) / 0.5) if t > T_OUTRO else 1.0
        if verdwijn > 0.01:
            s_in = gv.stuiter(t / 0.8)
            hoek = hoek_op(t, totaal)
            r_img = rad.rotate(-hoek, resample=Image.BICUBIC)
            if t >= T_STOP and int((t - T_STOP) * 6) % 2 == 0 and t < T_KAART:
                r_img.alpha_composite(gloed.rotate(-hoek, resample=Image.BICUBIC))
            dim = 1.0 if t < T_KAART - 0.3 else 1 - 0.65 * ease((t - (T_KAART - 0.3)) / 0.5)
            r_img = met_alpha(r_img, dim * verdwijn)
            gv.schaal_plak(fr, r_img, CX, CY, s_in)
            lp = lampjes(t, stop=t >= T_STOP)
            gv.schaal_plak(fr, met_alpha(lp, dim * verdwijn), CX, CY, s_in)
            # wijzer bovenaan, wiebelt mee bij elke tik
            wiebel = 0
            if T_START < t < T_STOP:
                laatst = max([x for x in tikken if x <= t] or [0])
                wiebel = 14 * math.exp(-(t - laatst) * 25)
            wr = wz.rotate(wiebel, resample=Image.BICUBIC, expand=True)
            wr = met_alpha(wr, s_in * dim * verdwijn)
            fr.alpha_composite(wr, (int(CX - wr.width / 2), int(CY - R - 70)))
        # winnaarkaart
        if T_KAART <= t < T_OUTRO + 0.5:
            p = gv.stuiter((t - T_KAART) / 0.6)
            a = min(1, (t - T_KAART) / 0.25) * (1 - ease((t - T_OUTRO) / 0.5) if t > T_OUTRO else 1)
            gv.schaal_plak(fr, kaart, CX, CY, p, a)
        if t >= T_OUTRO + 0.2:
            p = ease((t - T_OUTRO - 0.2) / 0.6)
            laag = met_alpha(ot, p)
            fr.alpha_composite(laag, (0, int(620 + 50 * (1 - p))))
        fr = fr.convert('RGB')
        if alleen_frames:
            fr.save(f'{uit}-{fi}.png')
        else:
            ff.stdin.write(fr.tobytes())
    if ff:
        ff.stdin.close(); ff.wait()
    os.remove(wav)


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) < 5:
        sys.exit(__doc__)
    extra = [int(x) for x in a[5].split(',')] if len(a) > 5 else None
    main(a[0], a[1], a[2], a[3], a[4], extra)
