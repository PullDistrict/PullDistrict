#!/usr/bin/env python3
"""Maakt de dinsdagvideo 'Grade card of the week' voor PullDistrict (1080x1920, 30 fps, met geluid).
Raw kaart met raw prijs, spanning, slab eromheen, onthulling van de PSA 10 prijs en de multiplier.
Gebruik:
  python3 gradecard_video.py FOTO.jpg "NAAM" "SET" "NUMMER" RAW_EUR PSA10_EUR "PRIJSDATUM" uit.mp4
  bijv. ... altaria.jpg "Altaria" "Crown Zenith" "GG19/GG70" 13 455 "9 dec 2026" social/grade-card-2026-12-15.mp4
De kaartfoto komt altijd uit Toms Google Drive. Vereist: Python 3, Pillow, numpy, ffmpeg.
Hergebruikt beurzen_video.py (huisstijl) en zoomin_video.py (deuntje).
"""
import sys, os, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import zoomin_video as zv
from beurzen_video import (W, H, FPS, DUUR, INK, INK2, COPPER, BONE, MUTED, font, ease, spaced, mark, met_alpha,
                           achtergrond, ffmpeg_pipe, zorg_voor_fonts)

# tijdlijn (sluit aan op het deuntje uit zoomin_video: whoosh op 3.6 en 6.0, spanning 6.9 tot 9.0)
T_KAART, T_RAW, T_VRAAG, T_SLAB, T_REVEAL, UIT, IN_OUTRO = 0.9, 1.7, 3.6, 6.0, 9.0, 11.3, 11.8
T_TEL = [6.9, 7.6, 8.3]
KH = 660                          # kaarthoogte
KY = 630                          # bovenkant kaart
LX0, LX1 = 80, 940                # veilige marges (links 80, rechts 140)


def euro(v):
    v = float(v)
    s = f'{v:,.0f}' if v >= 100 else (f'{v:,.2f}' if v % 1 else f'{v:,.0f}')
    return '€ ' + s.replace(',', 'X').replace('.', ',').replace('X', '.')


def tekst_midden(d, y, tekst, f, kleur, breedte=W, x0=0):
    tw = d.textlength(tekst, font=f)
    d.text((x0 + (breedte - tw) / 2, y), tekst, font=f, fill=kleur)


def logo_balk():
    img = Image.new('RGBA', (W, 130), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = mark(78)
    img.paste(m, (80, 10), m)
    d.text((180, 14), 'PULLDISTRICT', font=font('Archivo', 46, 900, 118), fill=BONE)
    spaced(d, (182, 70), 'SINGLES & SEALED', font('JetBrainsMono', 20, 700), COPPER, 6)
    return img


def titel(eyebrow, regel1, regel2):
    img = Image.new('RGBA', (W, 260), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    spaced(d, (82, 0), eyebrow, font('JetBrainsMono', 28, 700), COPPER, 8)
    f = font('Archivo', 84, 900, 118)
    d.text((76, 44), regel1, font=f, fill=BONE)
    d.text((76, 134), regel2, font=f, fill=COPPER)
    return img


def slab(cw, naam, setnaam, nummer):
    """Generieke slab (geen merklogo's): helder plastic met label bovenaan."""
    p, lab = 26, 120
    sw, sh = cw + 2 * p, KH + 2 * p + lab
    img = Image.new('RGBA', (sw, sh), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, sw - 1, sh - 1), radius=28, fill=(220, 225, 232, 46), outline=(235, 238, 242, 210), width=5)
    d.rounded_rectangle((p - 6, lab + p - 6, sw - p + 5, sh - p + 5), radius=22, outline=(235, 238, 242, 120), width=3)
    # label
    d.rounded_rectangle((14, 14, sw - 15, lab - 2), radius=14, fill=BONE + (255,))
    d.rectangle((14, lab - 14, sw - 15, lab - 2), fill=COPPER + (255,))
    fl = font('JetBrainsMono', 22, 700)
    d.text((34, 30), naam.upper(), font=font('Archivo', 30, 900, 112), fill=INK)
    d.text((34, 70), (setnaam + ' ' + nummer).upper(), font=fl, fill=(90, 88, 84))
    fg = font('Archivo', 64, 900, 112)
    tw = d.textlength('10', font=fg)
    d.text((sw - 34 - tw, 20), '10', font=fg, fill=INK)
    t = 'GEM MINT'
    d.text((sw - 34 - tw - 14 - d.textlength(t, font=fl), 30), t, font=fl, fill=(90, 88, 84))
    return img, p, lab


def prijsvak(label, bedrag, accent=False):
    bw, bh = 410, 120
    img = Image.new('RGBA', (bw, bh), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, bw - 1, bh - 1), radius=18, fill=INK2 + (255,),
                        outline=(COPPER if accent else (60, 61, 63)) + (255,), width=4 if accent else 2)
    spaced(d, (26, 16), label, font('JetBrainsMono', 22, 700), COPPER if accent else MUTED, 5)
    d.text((24, 44), bedrag, font=font('Archivo', 60, 900, 112), fill=COPPER if accent else BONE)
    return img


def multiplier(x, schaal=1.0):
    s = int(300 * schaal)
    img = Image.new('RGBA', (300, 300), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((6, 6, 293, 293), fill=COPPER + (255,), outline=BONE + (255,), width=6)
    spaced(d, (82, 58), 'CIRCA', font('JetBrainsMono', 24, 700), INK, 5)
    t = f'x{x}'
    for sz in range(130, 50, -6):
        f = font('Archivo', sz, 900, 112)
        if d.textlength(t, font=f) <= 230: break
    tekst_midden(d, 150 - sz * 0.62, t, f, INK, 300)
    return img.resize((max(1, s), max(1, s)), Image.LANCZOS) if s != 300 else img


def outro():
    img = Image.new('RGBA', (W, 700), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = mark(170)
    img.paste(m, ((W - 170) // 2, 0), m)
    f = font('Archivo', 104, 900, 118)
    for i, regel in enumerate(['GRADEN OF', 'RAW HOUDEN?']):
        tekst_midden(d, 220 + i * 110, regel, f, BONE if i == 0 else COPPER)
    fm = font('JetBrainsMono', 30, 700)
    t = 'ELKE DINSDAG EEN NIEUWE'
    tw = sum(d.textlength(c, font=fm) + 4 for c in t)
    spaced(d, ((W - tw) / 2, 480), t, fm, MUTED, 4)
    tekst_midden(d, 560, 'pulldistrict.nl', font('Archivo', 52, 800, 110), BONE)
    return img


def geluid(pad, mult):
    """Deuntje uit zoomin_video, plus een oplopende teller-ratel en een 'kassa'-ding bij de multiplier."""
    zv.T_STAP, zv.T_TEL, zv.T_REVEAL, zv.IN_OUTRO = [T_KAART, T_VRAAG, T_SLAB], T_TEL, T_REVEAL, IN_OUTRO
    zv.deuntje(pad)
    with wave.open(pad, 'rb') as w:
        mix = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float) / 32767
    mix = mix.copy()
    SR = zv.SR
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)

    def plak(sig, start, gain):
        i = int(start * SR); j = min(len(mix), i + len(sig))
        mix[i:j] += sig[:j - i] * gain

    def tik(m, dur=0.06):
        tt = np.arange(int(dur * SR)) / SR
        return np.sin(2 * np.pi * hz(m) * tt) * np.exp(-tt * 60)
    # ratel tijdens het optellen van de multiplier (9.3 tot 10.3 s), toonhoogte loopt op
    n = 16
    for i in range(n):
        p = i / (n - 1)
        plak(tik(84 + int(p * 12)), 9.3 + (1 - (1 - p) ** 2) * 1.0, 0.18)
    # kassa-ding bij het eindgetal
    tt = np.arange(int(1.2 * SR)) / SR
    for m in (96, 100, 103):
        plak(np.sin(2 * np.pi * hz(m) * tt) * np.exp(-tt * 5), 10.35, 0.07)
    mix = np.tanh(mix * 1.1) * 0.9
    with wave.open(pad, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(mix, -1, 1) * 32767).astype(np.int16).tobytes())


def main(foto, naam, setnaam, nummer, raw, psa, datum, uit):
    zorg_voor_fonts()
    raw, psa = float(raw), float(psa)
    mult = max(1, round(psa / raw))
    kaart = Image.open(foto).convert('RGB')
    kw, kh = kaart.size
    cw = int(kw * KH / kh)
    k = kaart.resize((cw, KH), Image.LANCZOS).convert('RGBA')
    masker = Image.new('L', (cw, KH), 0)
    ImageDraw.Draw(masker).rounded_rectangle((0, 0, cw - 1, KH - 1), radius=int(cw * 0.045), fill=255)
    k.putalpha(masker)
    schaduw = Image.new('RGBA', (cw + 160, KH + 160), (0, 0, 0, 0))
    ImageDraw.Draw(schaduw).rounded_rectangle((80, 95, 80 + cw, 95 + KH), radius=40, fill=(0, 0, 0, 160))
    schaduw = schaduw.filter(ImageFilter.GaussianBlur(30))
    KX = LX0 + (LX1 - LX0 - cw) // 2

    bg, lb, ot = achtergrond(), logo_balk(), outro()
    t1 = titel('GRADE CARD OF THE WEEK', 'RAW KAART,', 'RAW PRIJS')
    t2 = titel('GRADE CARD OF THE WEEK', 'EN ALS HIJ EEN', '10 SCOORT?')
    sl, sp, slab_lab = slab(cw, naam, setnaam, nummer)
    v_raw = prijsvak('RAW · NEAR MINT', euro(raw))
    v_vraag = prijsvak('PSA 10', '€ ???', accent=True)
    v_psa = prijsvak('PSA 10', euro(psa), accent=True)
    rl = Image.new('RGBA', (W, 50), (0, 0, 0, 0))
    spaced(ImageDraw.Draw(rl), (82, 8), f'PRIJSINDICATIE · {datum.upper()}', font('JetBrainsMono', 22, 700), MUTED, 4)
    PY = 1330  # prijsvakken (onder de kaart, binnen de bovenste 75 procent)

    wav = uit + '.wav'
    geluid(wav, mult)
    ff = ffmpeg_pipe(uit, wav)
    for fi in range(int(DUUR * FPS)):
        t = fi / FPS
        fr = bg.copy()
        weg = ease((t - UIT) / 0.5)
        dy = -int(60 * weg)
        # logo
        a = ease((t - 0.15) / 0.5) * (1 - weg)
        if a > 0:
            l = met_alpha(lb, a); fr.paste(l, (0, 100 + dy), l)
        # titel 1 -> titel 2
        a1 = ease((t - 0.3) / 0.5) * (1 - ease((t - T_VRAAG) / 0.3))
        a2 = ease((t - T_VRAAG - 0.15) / 0.4) * (1 - weg)
        for img, a, off in ((t1, a1, 30 * (1 - ease((t - 0.3) / 0.5))), (t2, a2, 30 * (1 - ease((t - T_VRAAG - 0.15) / 0.4)))):
            if a > 0:
                l = met_alpha(img, a); fr.paste(l, (0, int(230 + off) + dy), l)
        # kaart (komt van onder in, kantelt licht)
        p = ease((t - T_KAART) / 0.6)
        if p > 0:
            pa = p * (1 - weg)
            yo = int(140 * (1 - p)) + dy
            # spanning: licht trillen tijdens het aftellen
            if T_TEL[0] <= t < T_REVEAL:
                yo += int(3 * np.sin(t * 70))
            s = met_alpha(schaduw, pa); fr.paste(s, (KX - 80, KY - 80 + yo), s)
            c = met_alpha(k, pa); fr.paste(c, (KX, KY + yo), c)
            # slab schuift eroverheen
            q = ease((t - T_SLAB) / 0.5)
            if q > 0:
                sy = KY - sp - slab_lab + yo - int(500 * (1 - q))
                s2 = met_alpha(sl, q * (1 - weg)); fr.paste(s2, (KX - sp, sy), s2)
                if 0 < t - T_SLAB - 0.45 < 0.15:  # klik-flits
                    fr = Image.blend(fr, Image.new('RGB', (W, H), BONE), 0.12)
        # prijsvakken
        a = ease((t - T_RAW) / 0.4) * (1 - weg)
        if a > 0:
            l = met_alpha(v_raw, a); fr.paste(l, (LX0, PY + int(20 * (1 - a)) + dy), l)
            l = met_alpha(rl, a); fr.paste(l, (0, PY + 136 + dy), l)
        a = ease((t - T_VRAAG - 0.3) / 0.4) * (1 - weg)
        if a > 0:
            vak = v_psa if t >= T_REVEAL else v_vraag
            if T_TEL[0] <= t < T_REVEAL:  # ??? pulseert
                vak = met_alpha(vak, 0.65 + 0.35 * abs(np.sin(t * 6)))
            l = met_alpha(vak, a); fr.paste(l, (LX1 - 410, PY + int(20 * (1 - a)) + dy), l)
        # flits bij de onthulling
        if T_REVEAL <= t < T_REVEAL + 0.3:
            fr = Image.blend(fr, Image.new('RGB', (W, H), BONE), 0.35 * (1 - (t - T_REVEAL) / 0.3))
        # multiplier telt op en ploft
        if t >= T_REVEAL + 0.3 and weg < 1:
            p = min(1.0, (t - T_REVEAL - 0.3) / 1.0)
            x = max(1, round(1 + (mult - 1) * (1 - (1 - p) ** 2)))
            pop = 1 + 0.18 * max(0, 1 - abs(t - 10.35) / 0.2)
            sch = ease((t - T_REVEAL - 0.3) / 0.3) * pop
            m = met_alpha(multiplier(x, sch), 1 - weg)
            mx, my = KX + cw - 150, KY + KH - 330
            fr.paste(m, (mx - m.width // 2 + 150, my - m.height // 2 + 150 + dy), m)
        # outro
        p = ease((t - IN_OUTRO) / 0.7)
        if p > 0:
            l = met_alpha(ot, p); fr.paste(l, (0, int(560 + 50 * (1 - p))), l)
        ff.stdin.write(fr.tobytes())
    ff.stdin.close(); ff.wait()
    os.remove(wav)


if __name__ == '__main__':
    main(*sys.argv[1:9])
