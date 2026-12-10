#!/usr/bin/env python3
"""Maakt de vrijdagvideo 'Kleurpalet raden' voor PullDistrict (1080x1920, 30 fps, met geluid).
Gebruik:
  python3 kleurpalet_video.py FOTO.jpg "NAAM" "SET" "NUMMER" "HINT 1" "HINT 2" uit.mp4
Het palet (6 kleuren) wordt uit de artwork van de kaartfoto gehaald (k-means), de naambalk
en de rand van de kaart tellen niet mee. De kaartfoto komt altijd uit Toms Google Drive.
Vereist: Python 3, Pillow, numpy, ffmpeg. Hergebruikt functies uit beurzen_video.py.
"""
import sys, os, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beurzen_video as bv
from beurzen_video import (W, H, FPS, INK, INK2, COPPER, BONE, MUTED, font, ease, spaced, mark, met_alpha,
                           achtergrond, ffmpeg_pipe, zorg_voor_fonts)

DUUR = bv.DUUR  # 14 s
K = 6
BX, BY, BW, BH, GAP = 80, 640, 860, 104, 14   # paletbalken binnen de veilige zone
T_BALK = [1.0 + i * 0.55 for i in range(K)]   # balk 1..6 schuift in
T_HINT = [4.8, 6.3]
T_TEL = [7.3, 7.9, 8.5]
T_REVEAL, UIT, IN_OUTRO = 9.1, 11.4, 11.9


def palet(kaart):
    """6 hoofdkleuren uit de artwork, gesorteerd op aandeel."""
    w, h = kaart.size
    a = np.asarray(kaart.crop((int(w * .06), int(h * .09), int(w * .94), int(h * .55))).resize((220, 220)))
    a = a.reshape(-1, 3).astype(float)
    rng = np.random.default_rng(0)
    c = a[rng.choice(len(a), K, replace=False)]
    for _ in range(40):
        lab = ((a[:, None] - c[None]) ** 2).sum(2).argmin(1)
        c = np.array([a[lab == i].mean(0) if (lab == i).any() else c[i] for i in range(K)])
    aandeel = np.bincount(lab, minlength=K) / len(lab)
    volg = np.argsort(-aandeel)
    return [(tuple(int(v) for v in c[i]), aandeel[i]) for i in volg]


def kop():
    img = Image.new('RGBA', (W, 480), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = mark(78)
    img.paste(m, (80, 40), m)
    d.text((180, 44), 'PULLDISTRICT', font=font('Archivo', 46, 900, 118), fill=BONE)
    spaced(d, (182, 100), 'SINGLES & SEALED', font('JetBrainsMono', 20, 700), COPPER, 6)
    spaced(d, (80, 200), 'KLEURPALET RADEN', font('JetBrainsMono', 30, 700), COPPER, 9)
    f = font('Archivo', 80, 900, 118)
    d.text((74, 248), 'WELKE KAART', font=f, fill=BONE)
    d.text((74, 336), 'HOORT HIERBIJ?', font=f, fill=COPPER)
    return img


def balk(kleur, aandeel):
    img = Image.new('RGBA', (BW, BH), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, BW - 1, BH - 1), radius=18, fill=kleur + (255,))
    licht = 0.299 * kleur[0] + 0.587 * kleur[1] + 0.114 * kleur[2]
    tk = INK if licht > 140 else BONE
    f = font('JetBrainsMono', 30, 700)
    spaced(d, (34, BH // 2 - 20), '#%02X%02X%02X' % kleur, f, tk, 4)
    p = f'{round(aandeel * 100)}%'
    tw = sum(d.textlength(ch, font=f) + 4 for ch in p)
    spaced(d, (BW - 34 - tw, BH // 2 - 20), p, f, tk, 4)
    return img


def label(tekst, kleur=COPPER, sz=28):
    img = Image.new('RGBA', (W, 60), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    spaced(d, (BX, 10), tekst, font('JetBrainsMono', sz, 700), kleur, 6)
    return img


def teller(n):
    img = Image.new('RGBA', (240, 240), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((0, 0, 239, 239), fill=INK + (240,), outline=COPPER + (255,), width=6)
    f = font('Archivo', 160, 900, 112)
    tw = d.textlength(str(n), font=f)
    d.text(((240 - tw) / 2, 18), str(n), font=f, fill=COPPER)
    return img


def onthulling(naam, setnaam, nummer):
    img = Image.new('RGBA', (W, 260), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    spaced(d, (82, 0), 'HET ANTWOORD', font('JetBrainsMono', 28, 700), COPPER, 8)
    naam = naam.upper()
    for sz, wd in [(sz, 118) for sz in range(104, 60, -4)] + [(sz, 90) for sz in range(70, 40, -4)]:
        f = font('Archivo', sz, 900, wd)
        if d.textlength(naam, font=f) <= 860: break
    d.text((76, 44), naam, font=f, fill=BONE)
    spaced(d, (82, 70 + sz), (setnaam + ' · ' + nummer).upper(), font('JetBrainsMono', 28, 700), MUTED, 4)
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
    t = 'ELKE VRIJDAG EEN NIEUW PALET'
    tw = sum(d.textlength(c, font=fm) + 4 for c in t)
    spaced(d, ((W - tw) / 2, 490), t, fm, MUTED, 4)
    fw = font('Archivo', 52, 800, 110)
    t = 'pulldistrict.nl'
    tw = d.textlength(t, font=fw)
    d.text(((W - tw) / 2, 570), t, font=fw, fill=BONE)
    return img


SR = 44100


def deuntje(pad):
    """Eigen, rechtenvrij vrijdagdeuntje (100 BPM, D dorisch): marimba-achtige plops per kleur,
    zachte pad, lichte beat, whoosh bij hints, tikken bij aftellen, ding bij de onthulling."""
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

    def marimba(m, dur=0.6):
        tt = np.arange(int(dur * SR)) / SR
        f = hz(m)
        sig = (np.sin(2 * np.pi * f * tt) * np.exp(-tt * 7) + 0.35 * np.sin(2 * np.pi * f * 4 * tt) * np.exp(-tt * 30)
               + 0.15 * np.sin(2 * np.pi * f * 10 * tt) * np.exp(-tt * 60))
        return sig * np.minimum(1, tt / 0.002)

    def bel(m, dur=1.6):
        tt = np.arange(int(dur * SR)) / SR
        f = hz(m)
        return (np.sin(2 * np.pi * f * tt) + 0.4 * np.sin(2 * np.pi * f * 2.76 * tt) * np.exp(-tt * 6)) * np.exp(-tt * 2.5)

    def pad_akkoord(noten, start, eind, gain):
        seg = (t >= start) & (t < eind)
        x = t[seg] - start
        env = np.minimum(1, x / 0.6) * np.minimum(1, (eind - t[seg]) / 0.6)
        s = sum(np.sin(2 * np.pi * hz(m) * t[seg]) + 0.3 * np.sin(2 * np.pi * hz(m) * 1.005 * t[seg]) for m in noten)
        mix[seg] += s * env * gain

    tk = np.arange(int(0.3 * SR)) / SR
    kick = np.sin(2 * np.pi * np.cumsum(50 + 90 * np.exp(-tk * 35)) / SR) * np.exp(-tk * 10)
    th = np.arange(int(0.04 * SR)) / SR
    hat = np.diff(rng.standard_normal(len(th) + 1)) * np.exp(-th * 90)
    tr = np.arange(int(0.12 * SR)) / SR
    rim = (np.sin(2 * np.pi * 900 * tr) * 0.6 + rng.standard_normal(len(tr)) * 0.3) * np.exp(-tr * 45)

    # pad: Dm7, G, Dm7, Am (elk 2 maten) tot het aftellen
    akk = [(50, 57, 60, 65), (55, 59, 62, 67), (50, 57, 60, 65), (57, 60, 64, 69)]
    for i, a in enumerate(akk):
        s = 0.2 + i * 8 * beat * 0.5
        pad_akkoord(a, s, min(s + 8 * beat * 0.5 + 0.3, T_TEL[0]), 0.018)

    # beat: kick op 1 en 3, rim op 2 en 4, hats met lichte swing
    k, b = 0.2, 0
    while k < T_TEL[0] - 0.05:
        if b % 4 in (0, 2): plak(kick, k, 0.5)
        else: plak(rim, k, 0.12)
        plak(hat, k, 0.04); plak(hat, k + beat * 0.58, 0.03)
        b += 1; k += beat

    # plop per kleurbalk: stijgende dorische reeks
    for tt, m in zip(T_BALK, [62, 65, 69, 71, 72, 76]):
        plak(marimba(m), tt, 0.32); plak(marimba(m + 12, 0.3), tt + 0.02, 0.08)

    # whoosh bij hints
    tw = np.arange(int(0.5 * SR)) / SR
    for st in T_HINT:
        r = np.convolve(rng.standard_normal(len(tw)), np.ones(10) / 10, mode='same')
        plak(r * np.sin(np.pi * tw / tw[-1]) ** 2, st - 0.2, 0.22)
        plak(marimba(81, 0.4), st + 0.1, 0.12)

    # aftellen: tik + lage drone en riser
    for tt in T_TEL:
        plak(marimba(86, 0.15), tt, 0.25); plak(kick, tt, 0.3)
    seg = (t >= T_TEL[0]) & (t < T_REVEAL)
    x = (t[seg] - T_TEL[0]) / (T_REVEAL - T_TEL[0])
    mix[seg] += np.sin(2 * np.pi * hz(38) * t[seg]) * 0.12 * x
    mix[seg] += np.convolve(rng.standard_normal(seg.sum()), np.ones(6) / 6, mode='same') * 0.09 * x ** 2

    # onthulling: ding + D majeur-kleuring (picardie) + kick
    plak(kick, T_REVEAL, 0.75)
    for m in (74, 78, 81, 86):
        plak(bel(m, 2.0), T_REVEAL, 0.09)
    for m in (50, 57, 62, 66):
        plak(marimba(m, 1.2), T_REVEAL, 0.14)
    pad_akkoord((50, 57, 62, 66), T_REVEAL, IN_OUTRO + 0.4, 0.015)
    k, b = T_REVEAL + beat, 1
    while k < IN_OUTRO - 0.05:
        if b % 2 == 0: plak(kick, k, 0.4)
        else: plak(rim, k, 0.1)
        plak(hat, k, 0.035)
        b += 1; k += beat

    # outro-jingle die oplost op D
    for i, m in enumerate([69, 71, 72, 76, 74]):
        plak(marimba(m, 0.5), IN_OUTRO + i * 0.14, 0.28)
    plak(kick, IN_OUTRO + 0.75, 0.55)
    for m in (62, 69, 74):
        plak(bel(m, 2.2), IN_OUTRO + 0.75, 0.1)
    plak(marimba(50, 1.5), IN_OUTRO + 0.75, 0.3)

    mix *= np.minimum(1, (DUUR - t) / 0.8)
    mix = np.tanh(mix * 1.3) * 0.85
    with wave.open(pad, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())


def main(foto, naam, setnaam, nummer, hint1, hint2, uit):
    zorg_voor_fonts()
    kaart = Image.open(foto).convert('RGB')
    kw, kh = kaart.size
    kleuren = palet(kaart)
    bg, kp, ot = achtergrond(), kop(), outro()
    balken = [balk(c, a) for c, a in kleuren]
    hints = [label('HINT 1 · ' + hint1.upper()), label('HINT 2 · ' + hint2.upper())]
    l_raad = label('RAAD MEE IN DE COMMENTS', MUTED)
    tellers = [teller(n) for n in (3, 2, 1)]
    onth = onthulling(naam, setnaam, nummer)
    ch = 800; cw = int(kw * ch / kh)
    groot = kaart.resize((cw, ch), Image.LANCZOS).convert('RGBA')
    masker = Image.new('L', (cw, ch), 0)
    ImageDraw.Draw(masker).rounded_rectangle((0, 0, cw - 1, ch - 1), radius=int(cw * 0.045), fill=255)
    groot.putalpha(masker)
    schaduw = Image.new('RGBA', (cw + 120, ch + 120), (0, 0, 0, 0))
    ImageDraw.Draw(schaduw).rounded_rectangle((60, 70, 60 + cw, 70 + ch), radius=40, fill=(0, 0, 0, 150))
    schaduw = schaduw.filter(ImageFilter.GaussianBlur(28))
    KX, KY = 80 + (860 - cw) // 2, 230
    # mini-palet naast elkaar onder de kaart na de onthulling
    SW = (860 - (K - 1) * 10) // K
    mini = Image.new('RGBA', (860, 34), (0, 0, 0, 0))
    dm = ImageDraw.Draw(mini)
    for i, (c, _) in enumerate(kleuren):
        dm.rounded_rectangle((i * (SW + 10), 0, i * (SW + 10) + SW, 33), radius=10, fill=c + (255,))

    wav = uit + '.wav'
    deuntje(wav)
    ff = ffmpeg_pipe(uit, wav)
    for fi in range(int(DUUR * FPS)):
        t = fi / FPS
        fr = bg.copy()
        weg = ease((t - UIT) / 0.5)
        voor = ease((t - T_REVEAL) / 0.45)
        a = ease((t - 0.2) / 0.6) * (1 - voor)
        if a > 0:
            laag = met_alpha(kp, a)
            fr.paste(laag, (0, int(110 + 40 * (1 - ease((t - 0.2) / 0.6)))), laag)
        # paletbalken schuiven één voor één in
        if voor < 1:
            for i, b in enumerate(balken):
                p = ease((t - T_BALK[i]) / 0.45)
                if p <= 0: continue
                laag = met_alpha(b, p * (1 - voor))
                fr.paste(laag, (int(BX - 120 * (1 - p)), BY + i * (BH + GAP)), laag)
            yl = BY + K * (BH + GAP) + 16
            la = ease((t - T_BALK[-1] - 0.3) / 0.4) * (1 - voor)
            if la > 0 and t < T_HINT[0]:
                laag = met_alpha(l_raad, la); fr.paste(laag, (0, yl), laag)
            for i, hl in enumerate(hints):
                ha = ease((t - T_HINT[i]) / 0.4) * (1 - voor)
                if ha > 0:
                    laag = met_alpha(hl, ha)
                    fr.paste(laag, (int(-60 * (1 - ha)), yl + i * 56), laag)
            for i, tt in enumerate(T_TEL):
                eind = T_TEL[i + 1] if i < 2 else T_REVEAL
                if tt <= t < eind:
                    p = ease((t - tt) / 0.25)
                    sz = max(1, int(240 * (0.7 + 0.3 * p)))
                    c = met_alpha(tellers[i].resize((sz, sz), Image.LANCZOS), p)
                    fr.paste(c, (BX + BW // 2 - sz // 2, BY + (K * (BH + GAP)) // 2 - sz // 2), c)
        if voor > 0:
            p = voor * (1 - weg)
            sch = 0.88 + 0.12 * voor
            w2, h2 = int(cw * sch), int(ch * sch)
            k = met_alpha(groot.resize((w2, h2), Image.LANCZOS), p)
            s = met_alpha(schaduw, p)
            kx, ky = KX + (cw - w2) // 2, KY + (ch - h2) // 2 - int(60 * weg)
            fr.paste(s, (kx - 60, ky - 60), s)
            fr.paste(k, (kx, ky), k)
            q = ease((t - T_REVEAL - 0.25) / 0.5) * (1 - weg)
            if q > 0:
                laag = met_alpha(mini, q)
                fr.paste(laag, (80, int(KY + ch + 34 - 60 * weg)), laag)
                laag = met_alpha(onth, q)
                fr.paste(laag, (0, int(KY + ch + 110 + 30 * (1 - q) - 60 * weg)), laag)
            fl = max(0.0, 1 - (t - T_REVEAL) / 0.3) * 0.35
            if t >= T_REVEAL and fl > 0:
                fr = Image.blend(fr, Image.new('RGB', (W, H), BONE), fl)
        p = ease((t - IN_OUTRO) / 0.7)
        if p > 0:
            laag = met_alpha(ot, p)
            fr.paste(laag, (0, int(560 + 50 * (1 - p))), laag)
        ff.stdin.write(fr.tobytes())
    ff.stdin.close(); ff.wait()
    os.remove(wav)


if __name__ == '__main__':
    main(*sys.argv[1:8])
