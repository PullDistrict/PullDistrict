#!/usr/bin/env python3
"""Maakt de zondagvideo 'Zoom-in raden' voor PullDistrict (1080x1920, 30 fps, met geluid).
Gebruik:
  python3 zoomin_video.py FOTO.jpg "NAAM" "SET" "NUMMER" FX FY uit.mp4 [SX SY]
FX en FY (0..1) zijn het midden van de laatste zoomstap; SX en SY (optioneel) het
detail waarop de video begint. Kies punten in de artwork, niet de naam. De kaartfoto komt altijd uit Toms Google Drive.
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
VX, VY, VS = 130, 600, 760          # zoomvenster (vierkant) binnen de veilige zone
T_STAP = [0.9, 3.6, 6.0]            # start van zoomstap 1, 2, 3
ZOOM = [0.17, 0.40, 0.68]           # deel van de kaartbreedte dat in beeld is
T_TEL = [6.9, 7.6, 8.3]             # 3, 2, 1
T_REVEAL, UIT, IN_OUTRO = 9.0, 11.3, 11.8


def kop():
    img = Image.new('RGBA', (W, 480), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = mark(78)
    img.paste(m, (80, 40), m)
    d.text((180, 44), 'PULLDISTRICT', font=font('Archivo', 46, 900, 118), fill=BONE)
    spaced(d, (182, 100), 'SINGLES & SEALED', font('JetBrainsMono', 20, 700), COPPER, 6)
    spaced(d, (80, 200), 'ZOOM-IN RADEN', font('JetBrainsMono', 30, 700), COPPER, 9)
    f = font('Archivo', 104, 900, 118)
    d.text((74, 248), 'WELKE KAART', font=f, fill=BONE)
    d.text((74, 350), 'IS DIT?', font=f, fill=COPPER)
    return img


def vizier():
    """Kader met koperen hoeken rond het zoomvenster."""
    m = 18
    img = Image.new('RGBA', (VS + 2 * m, VS + 2 * m), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((m - 2, m - 2, m + VS + 1, m + VS + 1), outline=(60, 61, 63, 255), width=2)
    L, w, e = 70, 6, VS + 2 * m - 1
    for (x, y, dx, dy) in [(0, 0, 1, 1), (e, 0, -1, 1), (0, e, 1, -1), (e, e, -1, -1)]:
        d.line([(x, y + dy * L), (x, y), (x + dx * L, y)], fill=COPPER + (255,), width=w)
    return img, m


def label(tekst, kleur=COPPER, sz=28):
    img = Image.new('RGBA', (W, 60), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    spaced(d, (VX, 10), tekst, font('JetBrainsMono', sz, 700), kleur, 6)
    return img


def teller(n):
    img = Image.new('RGBA', (260, 260), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((0, 0, 259, 259), fill=INK + (235,), outline=COPPER + (255,), width=6)
    f = font('Archivo', 170, 900, 112)
    tw = d.textlength(str(n), font=f)
    d.text(((260 - tw) / 2, 22), str(n), font=f, fill=COPPER)
    return img


def onthulling(naam, setnaam, nummer):
    img = Image.new('RGBA', (W, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    spaced(d, (82, 0), 'HET ANTWOORD', font('JetBrainsMono', 28, 700), COPPER, 8)
    naam = naam.upper()
    for sz, wd in [(sz, 118) for sz in range(110, 60, -4)] + [(sz, 90) for sz in range(70, 40, -4)]:
        f = font('Archivo', sz, 900, wd)
        if d.textlength(naam, font=f) <= 860: break
    d.text((76, 44), naam, font=f, fill=BONE)
    spaced(d, (82, 70 + sz), (setnaam + ' · ' + nummer).upper(), font('JetBrainsMono', 30, 700), MUTED, 4)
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
    t = 'ELKE ZONDAG EEN NIEUWE'
    tw = sum(d.textlength(c, font=fm) + 4 for c in t)
    spaced(d, ((W - tw) / 2, 490), t, fm, MUTED, 4)
    fw = font('Archivo', 52, 800, 110)
    t = 'pulldistrict.nl'
    tw = d.textlength(t, font=fw)
    d.text(((W - tw) / 2, 570), t, font=fw, fill=BONE)
    return img


SR = 44100


def deuntje(pad):
    """Eigen, rechtenvrij deuntje (100 BPM, A mineur): intro-jingle, groove met hook,
    spanning bij het aftellen, ding bij de onthulling en een outro-jingle."""
    n = int(SR * DUUR)
    t = np.arange(n) / SR
    mix = np.zeros(n)
    rng = np.random.default_rng(11)
    beat = 60 / 100
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)

    def plak(sig, start, gain):
        i = int(start * SR)
        j = min(n, i + len(sig))
        if 0 <= i < n: mix[i:j] += sig[:j - i] * gain

    def pluck(m, dur=0.35, helder=1.0):
        tt = np.arange(int(dur * SR)) / SR
        f = hz(m)
        sig = (np.sin(2 * np.pi * f * tt) + 0.5 * helder * np.sin(4 * np.pi * f * tt)
               + 0.25 * helder * np.sin(6 * np.pi * f * tt)) * np.exp(-tt * 9)
        return sig * np.minimum(1, tt / 0.004)

    def bel(m, dur=1.4):
        tt = np.arange(int(dur * SR)) / SR
        f = hz(m)
        return (np.sin(2 * np.pi * f * tt) + 0.4 * np.sin(2 * np.pi * f * 2.76 * tt) * np.exp(-tt * 6)) * np.exp(-tt * 3)

    tk = np.arange(int(0.35 * SR)) / SR
    kick = np.sin(2 * np.pi * np.cumsum(45 + 110 * np.exp(-tk * 30)) / SR) * np.exp(-tk * 8)
    ts = np.arange(int(0.2 * SR)) / SR
    snare = (rng.standard_normal(len(ts)) * 0.7 + 0.6 * np.sin(2 * np.pi * 190 * ts)) * np.exp(-ts * 20)
    th = np.arange(int(0.05 * SR)) / SR
    hat = np.diff(rng.standard_normal(len(th) + 1)) * np.exp(-th * 80)
    clap = np.concatenate([rng.standard_normal(int(0.012 * SR)) * 0.6, np.zeros(int(0.008 * SR))] * 2
                          + [rng.standard_normal(int(0.15 * SR)) * np.exp(-np.arange(int(0.15 * SR)) / SR * 25)])

    # INTRO (0 tot 0.9 s): snelle opgaande arpeggio + whoosh, afgesloten met kick en bel
    for i, m in enumerate([69, 72, 76, 79, 81]):
        plak(pluck(m, 0.4), 0.05 + i * 0.13, 0.30)
    plak(kick, 0.9, 0.7); plak(bel(81), 0.9, 0.16); plak(clap, 0.9, 0.18)

    # GROOVE (0.9 tot 6.9 s): drums, bas en een hook die terugkomt
    T0, T_SPAN = 0.9, 6.9
    bas = [45, 45, 41, 41, 48, 48, 43, 43]          # A A F F C C G G (per halve maat)
    hook = [(0, 76), (0.5, 79), (1, 81), (1.75, 79), (2.5, 76), (3, 74), (3.5, 72)]  # in beats, herhaalt per 2 maten
    k, b = T0, 0
    while k < T_SPAN - 0.01:
        if b % 4 in (0, 2): plak(kick, k, 0.55)
        if b % 4 in (1, 3): plak(snare, k, 0.15); plak(clap, k, 0.10)
        plak(hat, k, 0.05); plak(hat, k + beat / 2, 0.035)
        m = bas[(b // 2) % len(bas)]
        plak(pluck(m, beat * 0.9, 0.3), k, 0.30); plak(pluck(m, beat * 0.4, 0.3), k + beat / 2, 0.16)
        b += 1; k += beat
    for start in (T0, T0 + 8 * beat):
        for bt, m in hook:
            if start + bt * beat < T_SPAN - 0.1: plak(pluck(m, 0.45), start + bt * beat, 0.16)

    # whoosh bij elke zoomstap
    tw = np.arange(int(0.45 * SR)) / SR
    for st in T_STAP[1:]:
        r = np.convolve(rng.standard_normal(len(tw)), np.ones(12) / 12, mode='same')
        plak(r * np.sin(np.pi * tw / tw[-1]) ** 2, st - 0.15, 0.25)

    # SPANNING (6.9 tot 9.0 s): alleen tikken, lage drone en een riser
    for tt in T_TEL:
        plak(pluck(93, 0.12), tt, 0.25); plak(kick, tt, 0.35)
    seg = (t >= T_SPAN) & (t < T_REVEAL)
    x = (t[seg] - T_SPAN) / (T_REVEAL - T_SPAN)
    mix[seg] += np.sin(2 * np.pi * hz(33) * t[seg]) * 0.12 * x
    ruis = np.convolve(rng.standard_normal(seg.sum()), np.ones(8) / 8, mode='same')
    mix[seg] += ruis * 0.10 * x ** 2

    # ONTHULLING (9.0 s): ding + akkoord + kick
    plak(kick, T_REVEAL, 0.8); plak(clap, T_REVEAL, 0.2)
    for m in (81, 88, 93):
        plak(bel(m, 1.8), T_REVEAL, 0.11)
    for m in (57, 60, 64, 69):
        plak(pluck(m, 1.6, 0.6), T_REVEAL, 0.10)
    # groove kort terug tot de outro
    k, b = T_REVEAL + beat, 1
    while k < IN_OUTRO - 0.05:
        if b % 2 == 0: plak(kick, k, 0.45)
        else: plak(snare, k, 0.12)
        plak(hat, k, 0.04); plak(hat, k + beat / 2, 0.03)
        b += 1; k += beat

    # OUTRO (11.8 s): jingle die oplost op A
    for i, m in enumerate([76, 79, 81, 84, 88]):
        plak(pluck(m, 0.5), IN_OUTRO + i * 0.12, 0.26)
    plak(kick, IN_OUTRO + 0.6, 0.6)
    for m in (69, 76, 81):
        plak(bel(m, 2.0), IN_OUTRO + 0.6, 0.12)
    for m in (45, 57):
        plak(pluck(m, 1.8, 0.3), IN_OUTRO + 0.6, 0.25)

    mix *= np.minimum(1, (DUUR - t) / 0.8)
    mix = np.tanh(mix * 1.3) * 0.85
    with wave.open(pad, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())


def zoom_op(t):
    """Breedte-fractie van de kaart in beeld (stapsgewijs uitzoomen met zachte drift) en voortgang 0..1."""
    z = ZOOM[0]
    for i in range(1, 3):
        z += (ZOOM[i] - ZOOM[i - 1]) * ease((t - T_STAP[i]) / 0.5)
    return z * (1 + 0.04 * min(1, max(0, t - T_STAP[0]) / 8)), (z - ZOOM[0]) / (ZOOM[2] - ZOOM[0])


def main(foto, naam, setnaam, nummer, fx, fy, uit, sx=None, sy=None):
    zorg_voor_fonts()
    fx, fy = float(fx), float(fy)
    sx, sy = float(sx if sx else fx), float(sy if sy else fy)
    kaart = Image.open(foto).convert('RGB')
    kw, kh = kaart.size
    bg, kp, ot = achtergrond(), kop(), outro()
    vz, vm = vizier()
    l_raad = label('RAAD MEE IN DE COMMENTS')
    l_hint = label('HINT · SET: ' + setnaam.upper())
    tellers = [teller(n) for n in (3, 2, 1)]
    onth = onthulling(naam, setnaam, nummer)
    # volledige kaart voor de onthulling, met afgeronde hoeken en schaduw
    ch = 840; cw = int(kw * ch / kh)
    groot = kaart.resize((cw, ch), Image.LANCZOS).convert('RGBA')
    masker = Image.new('L', (cw, ch), 0)
    ImageDraw.Draw(masker).rounded_rectangle((0, 0, cw - 1, ch - 1), radius=int(cw * 0.045), fill=255)
    groot.putalpha(masker)
    schaduw = Image.new('RGBA', (cw + 120, ch + 120), (0, 0, 0, 0))
    ImageDraw.Draw(schaduw).rounded_rectangle((60, 70, 60 + cw, 70 + ch), radius=40, fill=(0, 0, 0, 150))
    schaduw = schaduw.filter(ImageFilter.GaussianBlur(28))
    KX, KY = 80 + (860 - cw) // 2, 300

    wav = uit + '.wav'
    deuntje(wav)
    ff = ffmpeg_pipe(uit, wav)
    for fi in range(int(DUUR * FPS)):
        t = fi / FPS
        fr = bg.copy()
        weg = ease((t - UIT) / 0.5)
        voor = ease((t - T_REVEAL) / 0.45)  # 0 = zoomfase, 1 = onthuld
        # kop (verdwijnt bij de onthulling)
        a = ease((t - 0.2) / 0.6) * (1 - voor)
        if a > 0:
            laag = met_alpha(kp, a)
            fr.paste(laag, (0, int(110 + 40 * (1 - ease((t - 0.2) / 0.6)))), laag)
        # zoomvenster
        a = ease((t - T_STAP[0]) / 0.4) * (1 - voor)
        if a > 0:
            z, v = zoom_op(t)
            zb = z * kw
            cx, cy = sx + (fx - sx) * v, sy + (fy - sy) * v
            x0 = min(max(cx * kw - zb / 2, 0), kw - zb)
            y0 = min(max(cy * kh - zb / 2, kh * 0.09), kh - zb)
            venster = kaart.resize((VS, VS), Image.BICUBIC, box=(x0, y0, x0 + zb, y0 + zb)).convert('RGBA')
            laag = met_alpha(venster, a)
            fr.paste(laag, (VX, VY), laag)
            laag = met_alpha(vz, a)
            fr.paste(laag, (VX - vm, VY - vm), laag)
            # labels onder het venster
            lb = l_hint if t >= T_STAP[1] else l_raad
            la = a * (ease((t - T_STAP[1]) / 0.4) if t >= T_STAP[1] else ease((t - 1.3) / 0.4))
            if la > 0:
                laag = met_alpha(lb, la)
                fr.paste(laag, (0, VY + VS + 40), laag)
            # aftellen 3, 2, 1
            for i, tt in enumerate(T_TEL):
                eind = T_TEL[i + 1] if i < 2 else T_REVEAL
                if tt <= t < eind:
                    p = ease((t - tt) / 0.25)
                    sz = max(1, int(260 * (0.7 + 0.3 * p)))
                    c = met_alpha(tellers[i].resize((sz, sz), Image.LANCZOS), p * a)
                    fr.paste(c, (VX + VS - 150 - sz // 2, VY - 60 - sz // 2 + 40), c)
        # onthulling
        if voor > 0:
            p = voor * (1 - weg)
            sch = 0.88 + 0.12 * voor
            w2, h2 = int(cw * sch), int(ch * sch)
            k = met_alpha(groot.resize((w2, h2), Image.LANCZOS), p)
            s = met_alpha(schaduw, p)
            kx, ky = KX + (cw - w2) // 2, KY + (ch - h2) // 2 - int(60 * weg)
            fr.paste(s, (kx - 60, ky - 60), s)
            fr.paste(k, (kx, ky), k)
            q = ease((t - T_REVEAL - 0.3) / 0.5) * (1 - weg)
            if q > 0:
                laag = met_alpha(onth, q)
                fr.paste(laag, (0, int(KY + ch + 40 + 30 * (1 - q) - 60 * weg)), laag)
            # korte flits
            fl = max(0.0, 1 - (t - T_REVEAL) / 0.3) * 0.35
            if t >= T_REVEAL and fl > 0:
                fr = Image.blend(fr, Image.new('RGB', (W, H), BONE), fl)
        # outro
        p = ease((t - IN_OUTRO) / 0.7)
        if p > 0:
            laag = met_alpha(ot, p)
            fr.paste(laag, (0, int(560 + 50 * (1 - p))), laag)
        ff.stdin.write(fr.tobytes())
    ff.stdin.close(); ff.wait()
    os.remove(wav)


if __name__ == '__main__':
    main(*sys.argv[1:10])
