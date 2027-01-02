#!/usr/bin/env python3
"""Zoom-in raden, snelle versie (1080x1920, 30 fps, 11 s, naadloze loop, met geluid).
De kaart vult vanaf het eerste beeld het hele scherm. Drie rondes: 3, 2 en 1 punt.
Gebruik:
  python3 zoomin2_video.py FOTO.jpg "NAAM" "SET" "NUMMER" X1,Y1,Z1 X2,Y2,Z2 X3,Y3,Z3 uit.mp4
X en Y (0..1) = midden van de ronde, Z = deel van de kaartbreedte dat in beeld is.
Kies ronde 1 op een detail zonder de Pokemon. De foto komt altijd van Tom en Tim zelf.
"""
import sys, os, math, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from beurzen_video import (W, H, FPS, INK, COPPER, BONE, MUTED, font, ease, spaced, mark, met_alpha,
                           ffmpeg_pipe, zorg_voor_fonts)

DUUR, BEAT = 11.0, 0.5               # 120 BPM, alles valt op de tel
RONDE = [0.0, 2.5, 5.0]
T_REVEAL, T_LOOP = 7.5, 10.4
SR = 44100
R = 80                               # linkermarge


def veer(t):
    """0 naar 1 met een kleine doorschiet."""
    if t <= 0: return 0.0
    if t >= 1: return 1.0
    return 1 - math.exp(-6 * t) * math.cos(9 * t)


def verloop():
    """Donkere randen boven en onder zodat tekst altijd leesbaar is."""
    y = np.arange(H)
    a = np.clip((820 - y) / 560, 0, 1) ** 0.8 * 215 + np.clip((y - 1050) / 500, 0, 1) * 190
    img = Image.new('RGBA', (W, H), INK + (255,))
    img.putalpha(Image.fromarray(np.repeat(np.clip(a, 0, 255).astype(np.uint8)[:, None], W, 1)))
    return img


def kop():
    img = Image.new('RGBA', (W, 420), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = mark(56)
    img.paste(m, (R, 0), m)
    d.text((R + 74, 5), 'PULLDISTRICT', font=font('Archivo', 36, 900, 118), fill=BONE)
    f = font('Archivo', 122, 900, 92)
    d.text((R - 6, 104), 'WELKE KAART', font=f, fill=BONE)
    d.text((R - 6, 222), 'IS DIT?', font=f, fill=COPPER)
    return img


def punten(n):
    """Groot blok: hoeveel punten je nu nog kunt pakken."""
    img = Image.new('RGBA', (560, 200), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, 559, 199), fill=COPPER + (255,))
    f = font('Archivo', 190, 900, 112)
    d.text((34, 100), str(n), font=f, fill=INK, anchor='lm')
    x = 34 + d.textlength(str(n), font=f) + 30
    d.text((x, 72), 'PUNTEN' if n > 1 else 'PUNT', font=font('Archivo', 66, 900, 112), fill=INK, anchor='lm')
    d.text((x, 136), 'als je het nu weet', font=font('InterTight', 36, 700), fill=INK, anchor='lm')
    return img


def antwoord(naam, setnaam, nummer):
    img = Image.new('RGBA', (W, 400), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for sz in range(118, 40, -4):
        f = font('Archivo', sz, 900, 112)
        if d.textlength(naam.upper(), font=f) <= 860: break
    d.text((R - 4, 0), naam.upper(), font=f, fill=BONE)
    d.text((R, sz + 22), f'{setnaam} · {nummer}', font=font('InterTight', 40, 600), fill=(205, 200, 192))
    return img


def vraag():
    img = Image.new('RGBA', (W, 190), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((R, 0, 940, 170), fill=COPPER + (255,))
    d.text((R + 36, 55), 'HOEVEEL PUNTEN HAD JIJ?', font=font('Archivo', 50, 900, 104), fill=INK, anchor='lm')
    d.text((R + 36, 120), 'Zet 3, 2, 1 of 0 in de comments', font=font('InterTight', 40, 700), fill=INK, anchor='lm')
    return img


def muziek(pad):
    """Vrolijke, zelfgemaakte beat in C majeur die naadloos doorloopt."""
    n = int(SR * DUUR)
    mix = np.zeros(n)
    rng = np.random.default_rng(3)
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)

    def plak(sig, start, gain):          # wat voorbij het einde klinkt, loopt door aan het begin
        idx = (int(start * SR) + np.arange(len(sig))) % n
        np.add.at(mix, idx, sig * gain)

    def toon(m, dur, demping, boven=0.35):
        t = np.arange(int(dur * SR)) / SR
        s = np.sin(2 * np.pi * hz(m) * t) + boven * np.sin(4 * np.pi * hz(m) * t) * np.exp(-t * 8)
        s += boven * 0.5 * np.sin(8 * np.pi * hz(m) * t) * np.exp(-t * 30)
        uit = np.minimum(1, (dur - t) / 0.03)
        return s * np.exp(-t * demping) * np.minimum(1, t / 0.003) * uit

    t = np.arange(int(0.3 * SR)) / SR
    kick = np.sin(2 * np.pi * np.cumsum(48 + 120 * np.exp(-t * 35)) / SR) * np.exp(-t * 10)
    t = np.arange(int(0.18 * SR)) / SR
    clap = np.convolve(rng.standard_normal(len(t)), np.ones(3) / 3, 'same') * np.exp(-t * 24)
    t = np.arange(int(0.05 * SR)) / SR
    shaker = np.diff(rng.standard_normal(len(t) + 1)) * np.sin(np.pi * t / 0.05) ** 2
    t = np.arange(int(0.4 * SR)) / SR
    zwiep = np.convolve(rng.standard_normal(len(t)), np.ones(10) / 10, 'same') * np.sin(np.pi * t / 0.4) ** 2

    akk = [(48, 64, 67, 72), (45, 64, 69, 72), (41, 65, 69, 72), (43, 65, 67, 71)]  # C Am F G
    hook = [76, 79, 84, 79, 81, 79, 76, 74]
    for b in range(int(DUUR / BEAT)):
        s = b * BEAT
        bas, *rest = akk[(b // 2) % 4]
        aftel = 12 <= b < 15            # laatste drie tellen voor het antwoord
        if aftel:
            plak(kick, s, 0.55); plak(toon(72 + 2 * (b - 12), 0.3, 9), s, 0.22)
            plak(clap, s + BEAT / 2, 0.06 + 0.05 * (b - 12))
            continue
        plak(kick, s, 0.6)
        if b % 2: plak(clap, s, 0.2)
        plak(shaker, s + BEAT / 2, 0.05)
        plak(toon(bas, 0.45, 5, 0.5), s, 0.3); plak(toon(bas + 12, 0.2, 9, 0.5), s + BEAT / 2, 0.16)
        for m in rest: plak(toon(m, 0.4, 7), s + BEAT / 2, 0.075)
        plak(toon(hook[b % 8], 0.5, 7), s, 0.15)
        if b % 2 == 0: plak(toon(hook[(b + 3) % 8], 0.35, 9), s + BEAT * 0.75, 0.09)
    for s in RONDE[1:] + [T_REVEAL, T_LOOP + 0.25]: plak(zwiep, s - 0.25, 0.3)
    for i, m in enumerate((72, 76, 79, 84)):  # feestelijk akkoord bij het antwoord
        plak(toon(m, 1.8, 2.2), T_REVEAL + i * 0.03, 0.16)
    plak(clap, T_REVEAL, 0.35)
    mix = np.tanh(mix * 1.25) * 0.85
    with wave.open(pad, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((mix * 32767).astype(np.int16).tobytes())


def main(foto, naam, setnaam, nummer, r1, r2, r3, uit):
    zorg_voor_fonts()
    rondes = [tuple(map(float, r.split(','))) for r in (r1, r2, r3)]
    kaart = Image.open(foto).convert('RGB')
    kaart = kaart.resize((kaart.width * 2, kaart.height * 2), Image.LANCZOS).filter(ImageFilter.UnsharpMask(3, 90, 2))
    kw, kh = kaart.size
    kopl, vl = kop(), verloop()
    pt = [punten(n) for n in (3, 2, 1)]
    ant, vr = antwoord(naam, setnaam, nummer), vraag()

    def uitsnede(cx, cy, z, dx=0, dy=0):
        bw = z * kw; bh = bw * H / W
        x0 = min(max(cx * kw - bw / 2 + dx * bw, 0), kw - bw)
        y0 = min(max(cy * kh - bh / 2 + dy * bw, 0.15 * kh), kh - bh)  # de naam bovenaan blijft buiten beeld
        return kaart.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + bw, y0 + bh))

    # achtergrond en kaart voor het antwoord
    wazig = uitsnede(0.5, 0.45, 0.7).resize((W // 8, H // 8)).filter(ImageFilter.GaussianBlur(7)).resize((W, H), Image.BICUBIC)
    wazig = Image.blend(wazig, Image.new('RGB', (W, H), INK), 0.55)
    ch = 830; cw = int(kw * ch / kh)
    groot = kaart.resize((cw, ch), Image.LANCZOS).convert('RGBA')
    masker = Image.new('L', (cw * 2, ch * 2), 0)
    ImageDraw.Draw(masker).rounded_rectangle((0, 0, cw * 2 - 1, ch * 2 - 1), radius=int(cw * 0.09), fill=255)
    masker = masker.resize((cw, ch), Image.LANCZOS)
    groot.putalpha(masker)
    schaduw = Image.new('RGBA', (cw + 160, ch + 160), (0, 0, 0, 0))
    ImageDraw.Draw(schaduw).rounded_rectangle((80, 100, 80 + cw, 100 + ch), radius=40, fill=(0, 0, 0, 190))
    schaduw = schaduw.filter(ImageFilter.GaussianBlur(34))
    yy, xx = np.mgrid[0:ch, 0:cw]
    KX, KY = (R + 940 - cw) // 2, 215

    def raadbeeld(t):
        i = sum(t >= s for s in RONDE) - 1
        dt = t - RONDE[i]
        x, y, z = rondes[i]
        drift = 1 + 0.28 * dt / 2.5                          # camera staat nooit stil
        if i:                                                # klap vanuit de vorige ronde
            px, py, pz = rondes[i - 1]
            v = veer(dt / 0.55)
            x, y = px + (x - px) * v, py + (y - py) * v
            zz = pz * 1.28 * (z / (pz * 1.28)) ** v * drift
        else:
            zz = z * drift
        schok = 0.018 * math.exp(-dt * 9) * math.sin(dt * 70) if i else 0
        fr = uitsnede(x, y, zz, schok, schok * 0.6)
        fr.paste(vl, (0, 0), vl)
        fr.paste(kopl, (0, 130), kopl)
        # puntenblok, ploft binnen per ronde (ronde 1 staat er vanaf beeld 1)
        s = 1 + (0.22 * math.exp(-dt * 9) * math.cos(dt * 22) if i else 0)
        if t >= 6.0: s += 0.07 * math.exp(-((t - 6.0) % BEAT) * 10)
        b = pt[i].resize((int(560 * s), int(200 * s)), Image.BICUBIC)
        fr.paste(b, (R, 1190 - b.height // 2), b)
        # tijdbalk
        d = ImageDraw.Draw(fr)
        d.rectangle((R, 1316, 940, 1338), fill=(70, 71, 73))
        d.rectangle((R, 1316, R + int(860 * (1 - t / T_REVEAL)), 1338), fill=BONE)
        if i and dt < 0.16:
            fr = Image.blend(fr, Image.new('RGB', (W, H), BONE), 0.45 * (1 - dt / 0.16))
        return fr

    wav = uit + '.wav'
    muziek(wav)
    ff = ffmpeg_pipe(uit, wav)
    eerste = raadbeeld(0)
    for fi in range(int(DUUR * FPS)):
        t = fi / FPS
        if t < T_REVEAL:
            fr = raadbeeld(t)
        else:
            dt = t - T_REVEAL
            fr = wazig.copy()
            # kaart draait om zijn as naar voren
            hoek = (1 - ease(dt / 0.5)) * math.pi
            br = max(0.03, abs(math.cos(hoek)))
            sch = 0.75 + 0.25 * veer(dt / 0.6) + 0.006 * dt
            k = groot
            g = (dt - 0.55) / 0.9                            # glans over de kaart
            g2 = (dt - 1.9) / 0.9
            for q in (g, g2):
                if 0 < q < 1:
                    midden = -0.3 + 1.6 * q
                    band = np.exp(-(((xx / cw + yy / ch * 0.35) - midden) / 0.09) ** 2) * 130
                    licht = Image.new('RGBA', (cw, ch), (255, 250, 240, 255))
                    licht.putalpha(Image.fromarray((band * (np.asarray(masker) / 255)).astype(np.uint8)))
                    k = Image.alpha_composite(k, licht)
            w2, h2 = max(2, int(cw * sch * br)), int(ch * sch)
            mx, my = KX + cw // 2, KY + ch // 2
            sl = schaduw.resize((w2 + 160, h2 + 160))
            fr.paste(sl, (mx - sl.width // 2, my - sl.height // 2), sl)
            k = k.resize((w2, h2), Image.BICUBIC)
            fr.paste(k, (mx - w2 // 2, my - h2 // 2), k)
            d = ImageDraw.Draw(fr)
            q = ease((dt - 0.15) / 0.3)
            if q > 0:
                l = met_alpha(ant, q)
                fr.paste(l, (int(-60 * (1 - q)), 1075), l)
            q = (dt - 0.9) / 0.45
            if q > 0:
                s = 0.8 + 0.2 * veer(q)
                l = met_alpha(vr.resize((int(W * s), int(190 * s)), Image.BICUBIC), ease(q * 2))
                fr.paste(l, (int(510 - 510 * s), int(1355 - 95 * s)), l)
            m = mark(56)
            fr.paste(m, (R, 130), m)
            d.text((R + 74, 135), 'PULLDISTRICT', font=font('Archivo', 36, 900, 118), fill=BONE)
            if dt < 0.2:
                fr = Image.blend(fr, Image.new('RGB', (W, H), BONE), 0.8 * (1 - dt / 0.2))
            # terug naar het eerste beeld: nieuwe beeld schuift snel omhoog in
            if t > T_LOOP:
                u = (t - T_LOOP) / (DUUR - T_LOOP)
                u = u * u * (3 - 2 * u)
                off = int(H * (1 - u))
                nieuw = Image.new('RGB', (W, H))
                nieuw.paste(fr, (0, off - H)); nieuw.paste(eerste, (0, off))
                fr = nieuw
        ff.stdin.write(fr.tobytes())
    ff.stdin.close()
    if ff.wait(): sys.exit('ffmpeg mislukt')
    os.remove(wav)


if __name__ == '__main__':
    if len(sys.argv) != 9: sys.exit(__doc__)
    main(*sys.argv[1:])
