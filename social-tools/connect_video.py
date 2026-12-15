#!/usr/bin/env python3
"""Maakt de maandagvideo 'Connecting artworks' voor PullDistrict (1080x1920, 30 fps, met geluid).
Kaart 1 komt in beeld, kaart 2 schuift ernaast, de artworks klikken aan elkaar en de camera zoomt in op de naad.
Gebruik:
  python3 connect_video.py LINKS.png "NAAM LINKS" "NR LINKS" RECHTS.png "NAAM RECHTS" "NR RECHTS" "SET" uit.mp4 [ZY] [ZOOM] ["KOP1|KOP2"]
  ZY = hoogte van het zoompunt op de kaart (0 boven, 1 onder, standaard 0.5); bij oude kaarten met een artvak bijv. 0.3.
  ZOOM = inzoomfactor (standaard 1.45). KOP = openingstitel, standaard "DIT BOS|LOOPT DOOR...".
  ART = "x0,y0,x1,y1" (fracties van de kaart): knip bij kaarten met een artvak beide artvakken uit en toon ze
        als een doorlopend panorama in plaats van de zoom, bijv. "0.093,0.125,0.907,0.491" voor oude kaarten.
  bijv. ... deerling.png "Deerling" "165/162" sawsbuck.png "Sawsbuck" "166/162" "Temporal Forces" social/connecting-2026-12-14.mp4
De kaartfoto's komen altijd uit Toms Google Drive. Vereist: Python 3, Pillow, numpy, ffmpeg.
Hergebruikt beurzen_video.py (huisstijl); eigen maandag-deuntje.
"""
import sys, os, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beurzen_video import (W, H, FPS, DUUR, INK, INK2, COPPER, BONE, MUTED, font, ease, spaced, mark, met_alpha,
                           achtergrond, ffmpeg_pipe, zorg_voor_fonts)
from gradecard_video import logo_balk, titel, tekst_midden

# tijdlijn
T_K1, T_VRAAG, T_K2, T_KLIK, T_ZOOM, UIT, IN_OUTRO = 0.9, 2.6, 3.6, 5.4, 6.4, 11.3, 11.8
KH = 600                          # kaarthoogte
KY = 650                          # bovenkant kaarten
LX0, LX1 = 80, 940                # veilige marges (links 80, rechts 140)
MX = (LX0 + LX1) // 2             # midden van het veilige vlak
SR = 44100


def kaartlaag(pad):
    k = Image.open(pad).convert('RGB')
    kw, kh = k.size
    cw = int(kw * KH / kh)
    k = k.resize((cw, KH), Image.LANCZOS).convert('RGBA')
    m = Image.new('L', (cw, KH), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, cw - 1, KH - 1), radius=int(cw * 0.045), fill=255)
    k.putalpha(m)
    return k


def schaduw(cw):
    s = Image.new('RGBA', (cw + 160, KH + 160), (0, 0, 0, 0))
    ImageDraw.Draw(s).rounded_rectangle((80, 95, 80 + cw, 95 + KH), radius=36, fill=(0, 0, 0, 150))
    return s.filter(ImageFilter.GaussianBlur(28))


def naamlabel(naam, nr):
    img = Image.new('RGBA', (430, 110), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    tekst_midden(d, 0, naam.upper(), font('Archivo', 44, 900, 118), BONE, 430)
    fm = font('JetBrainsMono', 24, 700)
    tw = sum(d.textlength(c, font=fm) + 4 for c in nr)
    spaced(d, ((430 - tw) / 2, 60), nr, fm, COPPER, 4)
    return img


def setlabel(setnaam):
    img = Image.new('RGBA', (W, 50), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    t = setnaam.upper()
    fm = font('JetBrainsMono', 24, 700)
    tw = sum(d.textlength(c, font=fm) + 6 for c in t)
    spaced(d, (MX - tw / 2, 8), t, fm, MUTED, 6)
    return img


def outro():
    img = Image.new('RGBA', (W, 700), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = mark(170)
    img.paste(m, ((W - 170) // 2, 0), m)
    f = font('Archivo', 100, 900, 118)
    for i, regel in enumerate(['WELK DUO', 'MOET HIERNA?']):
        tekst_midden(d, 220 + i * 108, regel, f, BONE if i == 0 else COPPER)
    fm = font('JetBrainsMono', 30, 700)
    t = 'LAAT HET WETEN IN DE COMMENTS'
    tw = sum(d.textlength(c, font=fm) + 4 for c in t)
    spaced(d, ((W - tw) / 2, 476), t, fm, MUTED, 4)
    tekst_midden(d, 556, 'pulldistrict.nl', font('Archivo', 52, 800, 110), BONE)
    return img


def geluid(pad):
    """Eigen, rechtenvrij maandag-deuntje (100 BPM, Es majeur, anders dan de andere dagen): kalimba-melodie,
    zachte pad, rimshot en borstel-hihat, synthetische vogeltjes (bos-thema), whoosh bij elke schuif,
    een houten 'klik' plus glinsterend ding als de artworks aan elkaar passen."""
    n = int(SR * DUUR)
    t = np.arange(n) / SR
    mix = np.zeros(n)
    rng = np.random.default_rng(14)
    beat = 60 / 100
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    tt_ = lambda d: np.arange(int(d * SR)) / SR

    def plak(sig, start, gain):
        i = int(start * SR); j = min(n, i + len(sig))
        if 0 <= i < n: mix[i:j] += sig[:j - i] * gain

    def kalimba(m, dur=0.9):
        tt = tt_(dur); f = hz(m)
        sig = (np.sin(2 * np.pi * f * tt) * np.exp(-tt * 5)
               + 0.25 * np.sin(2 * np.pi * f * 5.4 * tt) * np.exp(-tt * 25)
               + 0.12 * np.sin(2 * np.pi * f * 2 * tt) * np.exp(-tt * 9))
        return sig * np.minimum(1, tt / 0.003)

    def pad_(ms, dur):
        tt = tt_(dur)
        sig = sum(np.sin(2 * np.pi * hz(m) * tt + 0.3 * np.sin(2 * np.pi * 0.4 * tt)) for m in ms)
        sig += 0.5 * sum(np.sin(2 * np.pi * hz(m) * 1.003 * tt) for m in ms)
        return sig * np.minimum(1, tt / 0.6) * np.minimum(1, (dur - tt) / 0.6) / len(ms)

    def bas(m, dur):
        tt = tt_(dur)
        return np.sin(2 * np.pi * hz(m) * tt) * np.exp(-tt * 1.5) * np.minimum(1, tt / 0.01)

    def bel(m, dur=1.8):
        tt = tt_(dur); f = hz(m)
        return (np.sin(2 * np.pi * f * tt) + 0.4 * np.sin(2 * np.pi * f * 2.76 * tt) * np.exp(-tt * 5)) * np.exp(-tt * 2.2)

    def vogel(start, gain):
        d = 0.09
        for i in range(rng.integers(2, 4)):
            tt = tt_(d)
            f = 3200 + 1400 * np.sin(np.pi * tt / d) + rng.uniform(-200, 200)
            plak(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / d) ** 2, start + i * 0.12, gain)

    tk = tt_(0.25)
    kick = np.sin(2 * np.pi * np.cumsum(48 + 110 * np.exp(-tk * 35)) / SR) * np.exp(-tk * 12)
    tr = tt_(0.06)
    rim = np.sin(2 * np.pi * 1700 * tr) * np.exp(-tr * 70) + 0.4 * rng.standard_normal(len(tr)) * np.exp(-tr * 90)
    tb = tt_(0.12)
    borstel = np.convolve(rng.standard_normal(len(tb)), [1, -0.8], mode='same') * np.exp(-tb * 30)
    th = tt_(0.12)
    hout = np.sin(2 * np.pi * 700 * th) * np.exp(-th * 40) + 0.5 * np.sin(2 * np.pi * 1450 * th) * np.exp(-th * 60)

    def whoosh(d=0.55):
        tt = tt_(d)
        r = np.convolve(rng.standard_normal(len(tt)), np.ones(8) / 8, mode='same')
        return r * np.sin(np.pi * tt / d) ** 2

    akk = [(39, [63, 67, 70]), (36, [60, 63, 67]), (32, [60, 63, 68]), (34, [62, 65, 70])]  # Es Cm As Bes
    melodie = [(0, 75), (0.5, 79), (1, 82), (2, 80), (2.5, 79), (3, 75), (4, 77), (4.5, 79), (5, 77), (6, 74), (7, 75)]

    def groove(van, tot, met_melodie=True):
        k, b = van, 0
        while k < tot - 0.01:
            maat = (b // 4) % 4
            grond, akkoord = akk[maat]
            if b % 4 == 0:
                plak(kick, k, 0.5); plak(bas(grond, beat * 3.8), k, 0.3)
                plak(pad_(akkoord, beat * 4), k, 0.07)
            if b % 4 == 2: plak(kick, k, 0.35)
            if b % 4 in (1, 3): plak(rim, k, 0.16)
            plak(borstel, k + beat / 2, 0.05)
            if b % 2 == 1: plak(borstel, k + beat * 0.75, 0.03)
            b += 1; k += beat
        if met_melodie:
            for start in np.arange(van, tot - 0.1, 8 * beat):
                for bt, m in melodie:
                    if start + bt * beat < tot - 0.1: plak(kalimba(m), start + bt * beat, 0.16)

    # INTRO: kalimba-loopje omhoog en vogeltjes
    for i, m in enumerate([63, 67, 70, 75, 79]):
        plak(kalimba(m, 0.6), 0.05 + i * 0.13, 0.2)
    vogel(0.2, 0.025)
    plak(whoosh(), T_K1 - 0.35, 0.1)

    groove(T_K1, T_KLIK)
    plak(whoosh(0.6), T_K2 - 0.3, 0.2)                 # kaart 2 schuift in
    plak(whoosh(0.5), T_KLIK - 0.45, 0.16)             # kaarten schuiven tegen elkaar
    # KLIK: houten tik + glinsterend Es-akkoord
    plak(hout, T_KLIK, 0.5); plak(kick, T_KLIK, 0.55)
    for i, m in enumerate([75, 79, 82, 87, 91]):
        plak(bel(m, 2.2), T_KLIK + i * 0.05, 0.06)
    vogel(T_KLIK + 0.6, 0.03)
    groove(T_KLIK + beat * 2, IN_OUTRO)
    vogel(8.6, 0.02)

    # OUTRO: kalimba lost op op Es
    for i, m in enumerate([82, 79, 75, 77, 79, 87]):
        plak(kalimba(m, 0.9), IN_OUTRO + i * 0.12, 0.2)
    plak(kick, IN_OUTRO + 0.72, 0.45); plak(bas(39, 1.8), IN_OUTRO + 0.72, 0.3)
    plak(pad_([63, 67, 70, 75], 2.0), IN_OUTRO + 0.72, 0.09)

    mix *= np.minimum(1, (DUUR - t) / 0.8)
    mix = np.tanh(mix * 1.3) * 0.85
    with wave.open(pad, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())


def main(f1, naam1, nr1, f2, naam2, nr2, setnaam, uit, zy='0.5', zoom='1.45', kop='DIT BOS|LOOPT DOOR...', art=''):
    zy, zoom = float(zy), float(zoom)
    kop1, kop2 = kop.split('|')
    zorg_voor_fonts()
    k1, k2 = kaartlaag(f1), kaartlaag(f2)
    pano = None
    if art:
        zoom = 1.0
        fx0, fy0, fx1, fy1 = map(float, art.split(','))
        delen = []
        for f in (f1, f2):
            im = Image.open(f).convert('RGB')
            w_, h_ = im.size
            delen.append(im.crop((int(fx0 * w_), int(fy0 * h_), int(fx1 * w_), int(fy1 * h_))))
        hh = min(d.height for d in delen)
        delen = [d.resize((int(d.width * hh / d.height), hh), Image.LANCZOS) for d in delen]
        pw = sum(d.width for d in delen)
        pano = Image.new('RGB', (pw, hh))
        pano.paste(delen[0], (0, 0)); pano.paste(delen[1], (delen[0].width, 0))
        PB = 1000                                   # panoramabreedte in beeld
        pano = pano.resize((PB, int(hh * PB / pw)), Image.LANCZOS).convert('RGBA')
        pm = Image.new('L', pano.size, 0)
        ImageDraw.Draw(pm).rounded_rectangle((0, 0, pano.width - 1, pano.height - 1), radius=22, fill=255)
        pano.putalpha(pm)
        ps = Image.new('RGBA', (pano.width + 160, pano.height + 160), (0, 0, 0, 0))
        ImageDraw.Draw(ps).rounded_rectangle((80, 95, 80 + pano.width, 95 + pano.height), radius=30, fill=(0, 0, 0, 170))
        ps = ps.filter(ImageFilter.GaussianBlur(28))
        rand = Image.new('RGBA', pano.size, (0, 0, 0, 0))
        ImageDraw.Draw(rand).rounded_rectangle((0, 0, pano.width - 1, pano.height - 1), radius=22, outline=COPPER + (255,), width=5)
    c1, c2 = k1.width, k2.width
    s1, s2 = schaduw(c1), schaduw(c2)
    # eindpositie: samen gecentreerd, zonder kier
    X1 = MX - (c1 + c2) // 2
    X2 = X1 + c1
    bg, lb, ot = achtergrond(), logo_balk(), outro()
    t1 = titel('CONNECTING ARTWORKS', kop1, kop2)
    t2 = titel('CONNECTING ARTWORKS', 'TWEE KAARTEN,', 'EEN ARTWORK')
    l1, l2, sl = naamlabel(naam1, nr1), naamlabel(naam2, nr2), setlabel(setnaam)
    LY = KY + KH + 40

    wav = uit + '.wav'
    geluid(wav)
    ff = ffmpeg_pipe(uit, wav)
    for fi in range(int(DUUR * FPS)):
        t = fi / FPS
        fr = bg.copy()
        weg = ease((t - UIT) / 0.5)
        dy = -int(60 * weg)
        a = ease((t - 0.15) / 0.5) * (1 - weg)
        if a > 0:
            l = met_alpha(lb, a); fr.paste(l, (0, 100 + dy), l)
        a1 = ease((t - 0.3) / 0.5) * (1 - ease((t - T_KLIK) / 0.3))
        a2 = ease((t - T_KLIK - 0.1) / 0.4) * (1 - weg)
        for img, a, off in ((t1, a1, 30 * (1 - ease((t - 0.3) / 0.5))), (t2, a2, 30 * (1 - ease((t - T_KLIK - 0.1) / 0.4)))):
            if a > 0:
                l = met_alpha(img, a); fr.paste(l, (0, int(230 + off) + dy), l)

        # kaartenlaag op transparant canvas, zodat we hem als geheel kunnen inzoomen
        laag = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        p1 = ease((t - T_K1) / 0.6)
        # kaart 1: eerst in het midden, schuift dan naar links
        naar_links = ease((t - T_K2) / 0.7)
        x1 = int((MX - c1 // 2) + (X1 - 40 - (MX - c1 // 2)) * naar_links)
        # kaart 2: komt van rechts buiten beeld, eerst met kier, dan dicht
        p2 = ease((t - T_K2) / 0.7)
        dicht = ease((t - (T_KLIK - 0.5)) / 0.5)
        x1 = x1 + int(40 * dicht)
        x2 = int(W + 40 + (X2 + 40 - W - 40) * p2) - int(40 * dicht)
        if p1 > 0:
            yo = int(140 * (1 - p1))
            sa = met_alpha(s1, p1); laag.alpha_composite(sa, (x1 - 80, KY - 80 + yo))
            ka = met_alpha(k1, p1); laag.alpha_composite(ka, (x1, KY + yo))
        if p2 > 0:
            laag.alpha_composite(s2, (x2 - 80, KY - 80))
            laag.alpha_composite(k2, (x2, KY))
        # koperen lijn trekt over de naad bij de klik
        if t >= T_KLIK:
            q = ease((t - T_KLIK) / 0.45)
            vervaag = 1 - ease((t - T_KLIK - 1.2) / 0.8)
            if vervaag > 0:
                d = ImageDraw.Draw(laag)
                y_eind = KY + int(KH * q)
                for breedte, alpha in ((18, 60), (8, 140), (4, 255)):
                    d.line((X2, KY, X2, y_eind), fill=COPPER + (int(alpha * vervaag),), width=breedte)
        # zoom op de naad
        z = 1 + (zoom - 1) * ease((t - T_ZOOM) / 3.6) * (1 - ease((t - 9.9) / 0.9))
        if z > 1.001:
            cx, cy = X2, KY + int(KH * zy)      # zoompunt: de naad
            v = (z - 1) / (zoom - 1)          # het zoompunt schuift naar het midden van het beeld
            tx, ty = cx + (MX - cx) * v, cy + (1000 - cy) * v
            bx, by = cx - tx / z, cy - ty / z
            laag = laag.resize((W, H), Image.LANCZOS, box=(bx, by, bx + W / z, by + H / z))
        ap = 0
        if pano is not None:
            ap = ease((t - T_ZOOM) / 0.6) * (1 - ease((t - 10.0) / 0.6))
            if ap > 0:
                laag = met_alpha(laag, 1 - ap)
        if weg > 0:
            laag = met_alpha(laag, 1 - weg)
        fr.paste(laag, (0, dy), laag)
        if ap > 0:  # panorama van beide artvakken, langzaam iets groter
            sc = 0.9 + 0.1 * ease((t - T_ZOOM) / 3.6)
            pw_, ph_ = int(pano.width * sc), int(pano.height * sc)
            pi = Image.alpha_composite(pano, rand).resize((pw_, ph_), Image.LANCZOS)
            psh = ps.resize((ps.width * pw_ // pano.width, ps.height * ph_ // pano.height))
            px, py = (W - pw_) // 2, 1000 - ph_ // 2
            sh = met_alpha(psh, ap); fr.paste(sh, (px - (psh.width - pw_) // 2, py - (psh.height - ph_) // 2 + 15), sh)
            pi = met_alpha(pi, ap); fr.paste(pi, (px, py), pi)
        # flitsje bij de klik
        if T_KLIK <= t < T_KLIK + 0.25:
            fr = Image.blend(fr, Image.new('RGB', (W, H), BONE), 0.25 * (1 - (t - T_KLIK) / 0.25))
        # namen en set onder de kaarten (na de klik, verdwijnen tijdens de zoom)
        a = ease((t - T_KLIK - 0.3) / 0.4) * (1 - ease((t - T_ZOOM - 0.4) / 0.4))
        a = max(a, ease((t - 10.8) / 0.4)) * (1 - weg) if t >= T_KLIK else 0
        if a > 0:
            for img, cx in ((l1, X1 + c1 // 2), (l2, X2 + c2 // 2)):
                l = met_alpha(img, a); fr.paste(l, (cx - 215, LY + dy), l)
            l = met_alpha(sl, a); fr.paste(l, (0, LY + 120 + dy), l)
        p = ease((t - IN_OUTRO) / 0.7)
        if p > 0:
            l = met_alpha(ot, p); fr.paste(l, (0, int(560 + 50 * (1 - p))), l)
        ff.stdin.write(fr.tobytes())
    ff.stdin.close(); ff.wait()
    os.remove(wav)


if __name__ == '__main__':
    main(*sys.argv[1:13])
