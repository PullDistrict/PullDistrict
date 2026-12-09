#!/usr/bin/env python3
"""Maakt de video 'Beurzen van de maand' voor PullDistrict (1080x1920, 30 fps, met geluid).
Gebruik:
  maandagenda:        python3 beurzen_video.py beurzen.json JJJJ-MM uit.mp4 [POSTDATUM JJJJ-MM-DD]
  eerstvolgende beurs: python3 beurzen_video.py beurzen.json volgende uit.mp4 [POSTDATUM JJJJ-MM-DD]
  (Bij volgende: alle beurzen in hetzelfde weekend komen samen in beeld.)
Beurzen voor de postdatum krijgen een vinkje "geweest". Vereist: Python 3, Pillow, numpy, ffmpeg.
"""
import json, sys, math, subprocess, wave, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HIER = os.path.dirname(os.path.abspath(__file__))
FONTS = os.path.join(HIER, 'fonts')
FONT_URLS = {  # Google Fonts (OFL), worden bij de eerste run opgehaald
    'Archivo': 'https://raw.githubusercontent.com/google/fonts/main/ofl/archivo/Archivo%5Bwdth,wght%5D.ttf',
    'InterTight': 'https://raw.githubusercontent.com/google/fonts/main/ofl/intertight/InterTight%5Bwght%5D.ttf',
    'JetBrainsMono': 'https://raw.githubusercontent.com/google/fonts/main/ofl/jetbrainsmono/JetBrainsMono%5Bwght%5D.ttf',
}


def zorg_voor_fonts():
    os.makedirs(FONTS, exist_ok=True)
    for naam, url in FONT_URLS.items():
        pad = os.path.join(FONTS, naam + '.ttf')
        if not os.path.exists(pad):
            subprocess.run(['curl', '-sSfL', '-o', pad, url], check=True)
W, H, FPS, DUUR = 1080, 1920, 30, 14.0
INK, INK2, COPPER, BONE, MUTED = (23, 24, 26), (31, 33, 36), (200, 135, 63), (244, 241, 236), (155, 150, 143)
MND_LANG = ['JANUARI', 'FEBRUARI', 'MAART', 'APRIL', 'MEI', 'JUNI', 'JULI', 'AUGUSTUS', 'SEPTEMBER', 'OKTOBER', 'NOVEMBER', 'DECEMBER']
MND = ['JAN', 'FEB', 'MRT', 'APR', 'MEI', 'JUN', 'JUL', 'AUG', 'SEP', 'OKT', 'NOV', 'DEC']
DAGK = ['ma', 'di', 'wo', 'do', 'vr', 'za', 'zo']


def font(naam, size, wght, wdth=None):
    f = ImageFont.truetype(os.path.join(FONTS, naam + '.ttf'), size)
    f.set_variation_by_axes([wght, wdth] if wdth else [wght])
    return f


def ease(t):  # ease-out cubic, t geklemd 0..1
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def spaced(d, xy, tekst, f, fill, spacing):
    x, y = xy
    for ch in tekst:
        d.text((x, y), ch, font=f, fill=fill)
        x += d.textlength(ch, font=f) + spacing
    return x


def mark(size, boven=BONE):
    """Beeldmerk: vier chevrons, viewBox 600."""
    s = size / 600
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    w = max(1, round(73.5 * s))
    paden = [([(132, 48), (300, 184.5), (468, 48)], boven), ([(132, 552), (300, 415.5), (468, 552)], boven),
             ([(48, 132), (184.5, 300), (48, 468)], COPPER), ([(552, 132), (415.5, 300), (552, 468)], COPPER)]
    h = 73.5 / 2
    for pts, kleur in paden:  # chevron als polygoon: butt caps, miter join
        (ax, ay), (bx, by), (cx, cy) = pts
        def norm(px, py, qx, qy):
            dx, dy = qx - px, qy - py; l = math.hypot(dx, dy); return -dy / l, dx / l
        n1, n2 = norm(ax, ay, bx, by), norm(bx, by, cx, cy)
        mx, my = n1[0] + n2[0], n1[1] + n2[1]
        k = h / (mx * n1[0] + my * n1[1])
        poly = [(ax + n1[0] * h, ay + n1[1] * h), (bx + mx * k, by + my * k), (cx + n2[0] * h, cy + n2[1] * h),
                (cx - n2[0] * h, cy - n2[1] * h), (bx - mx * k, by - my * k), (ax - n1[0] * h, ay - n1[1] * h)]
        d.polygon([(x * s, y * s) for x, y in poly], fill=kleur)
    return img


def met_alpha(img, a):
    if a >= 1: return img
    img = img.copy()
    img.putalpha(img.getchannel('A').point(lambda v: int(v * max(0, a))))
    return img


# ---------- vaste lagen ----------
def achtergrond():
    bg = Image.new('RGB', (W, H), INK)
    gloed = Image.new('L', (W, H), 0)
    ImageDraw.Draw(gloed).ellipse((420, 1250, 1500, 2300), fill=60)
    gloed = gloed.filter(ImageFilter.GaussianBlur(220))
    bg = Image.composite(Image.new('RGB', (W, H), COPPER), bg, gloed)
    wm = met_alpha(mark(1100), 0.05)
    bg.paste(wm, (380, 520), wm)
    return bg


def kop(maand_idx, jaar):
    img = Image.new('RGBA', (W, 520), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = mark(78)
    img.paste(m, (80, 40), m)
    d.text((180, 44), 'PULLDISTRICT', font=font('Archivo', 46, 900, 118), fill=BONE)
    spaced(d, (182, 100), 'SINGLES & SEALED', font('JetBrainsMono', 20, 700), COPPER, 6)
    spaced(d, (80, 230), 'BEURSAGENDA', font('JetBrainsMono', 30, 700), COPPER, 9)
    titel = font('Archivo', 150 if len(MND_LANG[maand_idx]) <= 7 else 118, 900, 118)
    d.text((74, 280), MND_LANG[maand_idx], font=titel, fill=BONE)
    d.text((80, 430), str(jaar), font=font('Archivo', 66, 900, 118), fill=COPPER)
    return img


def kaart(b, geweest=False):
    import datetime
    dt = datetime.date.fromisoformat(b['datum'])
    cw, ch = 860, 210
    img = Image.new('RGBA', (cw, ch), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, cw - 1, ch - 1), fill=INK2 + (255,), outline=(60, 61, 63, 255), width=2)
    d.rectangle((0, 0, 7, ch - 1), fill=COPPER + (255,))
    fd = font('Archivo', 96, 900, 112)
    dag = str(dt.day)
    tw = d.textlength(dag, font=fd)
    d.text((40 + (130 - tw) / 2, 30), dag, font=fd, fill=BONE)
    fm = font('JetBrainsMono', 28, 700)
    mw = d.textlength(MND[dt.month - 1], font=fm) + 2 * 4
    spaced(d, (40 + (130 - mw) / 2, 140), MND[dt.month - 1], fm, COPPER, 4)
    d.line((200, 36, 200, ch - 36), fill=(70, 71, 73), width=2)
    naam = b['naam'].upper()
    ruimte = cw - 240 - (130 if geweest else 30)
    opties = [(sz, 108) for sz in range(58, 42, -2)] + [(sz, 78) for sz in range(54, 30, -2)]
    for sz, wd in opties:  # eerst kleiner, dan smaller lettertype
        fn = font('Archivo', sz, 800, wd)
        if d.textlength(naam, font=fn) <= ruimte: break
    d.text((236, 46), naam, font=fn, fill=BONE)
    meta = ' · '.join(x for x in [DAGK[dt.weekday()], b.get('plaats') or b.get('locatie'), b.get('stand')] if x)
    d.text((238, 128), meta, font=font('JetBrainsMono', 30, 500), fill=MUTED)
    if geweest:  # kaart gedimd, vinkje komt als aparte laag
        a = img.getchannel('A')
        img = Image.blend(img.convert('RGB'), Image.new('RGB', img.size, INK), 0.45).convert('RGBA')
        img.putalpha(a)
    return img


def vinkje():
    img = Image.new('RGBA', (96, 96), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((0, 0, 95, 95), fill=COPPER + (255,))
    d.line([(26, 50), (42, 66), (71, 34)], fill=INK + (255,), width=10, joint='curve')
    return img


def label_geweest():
    img = Image.new('RGBA', (140, 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f = font('JetBrainsMono', 20, 700)
    tw = sum(d.textlength(c, font=f) + 4 for c in 'GEWEEST')
    spaced(d, ((140 - tw) / 2, 6), 'GEWEEST', f, COPPER, 4)
    return img


def outro():
    img = Image.new('RGBA', (W, 700), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = mark(170)
    img.paste(m, ((W - 170) // 2, 0), m)
    f = font('Archivo', 128, 900, 118)
    for i, regel in enumerate(['KOM', 'LANGS!']):
        tw = d.textlength(regel, font=f)
        d.text(((W - tw) / 2, 220 + i * 128), regel, font=f, fill=BONE if i == 0 else COPPER)
    fm = font('JetBrainsMono', 32, 700)
    t = 'KOPEN · VERKOPEN · TRADEN'
    tw = sum(d.textlength(c, font=fm) + 4 for c in t)
    spaced(d, ((W - tw) / 2, 510), t, fm, MUTED, 4)
    fw = font('Archivo', 52, 800, 110)
    t = 'pulldistrict.nl'
    tw = d.textlength(t, font=fw)
    d.text(((W - tw) / 2, 590), t, font=fw, fill=BONE)
    return img


# ---------- geluid ----------
SR = 44100


def geluid(pad, inzetten, ding_t, tikken=(), dingen=()):
    n = int(SR * DUUR)
    t = np.arange(n) / SR
    mix = np.zeros(n)
    bpm = 100; beat = 60 / bpm
    rng = np.random.default_rng(7)

    def plak(sig, start, gain):
        i = int(start * SR)
        j = min(n, i + len(sig))
        if i < n: mix[i:j] += sig[:j - i] * gain

    tk = np.arange(int(0.35 * SR)) / SR
    kick = np.sin(2 * np.pi * np.cumsum(45 + 90 * np.exp(-tk * 30)) / SR) * np.exp(-tk * 9)
    th = np.arange(int(0.06 * SR)) / SR
    hat = np.diff(rng.standard_normal(len(th) + 1)) * np.exp(-th * 70)
    ts = np.arange(int(0.2 * SR)) / SR
    snare = (rng.standard_normal(len(ts)) * 0.6 + np.sin(2 * np.pi * 190 * ts)) * np.exp(-ts * 22)
    b = 0; k = 0.0
    while k < DUUR - 0.5:
        if k >= 0.9:  # beat start na het logo
            if b % 4 in (0, 2): plak(kick, k, 0.55)
            if b % 4 in (1, 3): plak(snare, k, 0.16)
            plak(hat, k, 0.05); plak(hat, k + beat / 2, 0.035)
        b += 1; k += beat
    # pad: Am7 -> Fmaj7, zachte zaagtand met lowpass
    akkoorden = [[110, 130.81, 164.81, 196.0], [87.31, 110, 130.81, 164.81]]
    padsig = np.zeros(n)
    for i, akk in enumerate(akkoorden * 4):
        s, e = i * beat * 4, (i + 1) * beat * 4
        if s >= DUUR: break
        seg = (t >= s) & (t < e)
        for f in akk:
            for det in (-0.6, 0.6):
                padsig[seg] += ((t[seg] * (f + det)) % 1 * 2 - 1)
    kern = np.ones(60) / 60
    padsig = np.convolve(padsig, kern, mode='same')
    padsig *= np.minimum(1, t / 1.2)
    mix += padsig * 0.035
    # whoosh per inzet
    tw_ = np.arange(int(0.45 * SR)) / SR
    for s in inzetten:
        ruis = rng.standard_normal(len(tw_))
        env = np.sin(np.pi * tw_ / tw_[-1]) ** 2
        ruis = np.convolve(ruis, np.ones(12) / 12, mode='same')
        plak(ruis * env, s - 0.15, 0.22)
    # tik bij elk vinkje
    ttk = np.arange(int(0.12 * SR)) / SR
    tik = (np.sin(2 * np.pi * 1600 * ttk) + 0.6 * np.sin(2 * np.pi * 2400 * ttk)) * np.exp(-ttk * 45)
    for s in tikken:
        plak(tik, s, 0.22)
    # ding bij de outro
    tdg = np.arange(int(1.6 * SR)) / SR
    ding = (np.sin(2 * np.pi * 880 * tdg) + 0.5 * np.sin(2 * np.pi * 1320 * tdg) + 0.25 * np.sin(2 * np.pi * 1760 * tdg)) * np.exp(-tdg * 3.5)
    plak(ding, ding_t, 0.18)
    for s in dingen:
        plak(ding, s, 0.12)
    mix *= np.minimum(1, (DUUR - t) / 1.0)  # fade out
    mix = np.tanh(mix * 1.4) * 0.8
    data = (mix * 32767).astype(np.int16)
    with wave.open(pad, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(data.tobytes())


# ---------- render ----------
def main(json_pad, maand, uit, vandaag=None):
    zorg_voor_fonts()
    import datetime
    vandaag = datetime.date.fromisoformat(vandaag) if vandaag else datetime.date.today()
    jaar, m = map(int, maand.split('-'))
    beurzen = sorted([b for b in json.load(open(json_pad, encoding='utf-8'))['beurzen'] if b['datum'].startswith(maand)],
                     key=lambda b: b['datum'])
    if not beurzen: sys.exit('Geen beurzen in ' + maand)
    beurzen = beurzen[:4]
    bg, kp, ot = achtergrond(), kop(m - 1, jaar), outro()
    geweest = [datetime.date.fromisoformat(b['datum']) < vandaag for b in beurzen]
    kaarten = [kaart(b, g) for b, g in zip(beurzen, geweest)]
    vk, lg = vinkje(), label_geweest()
    y0 = 800 if len(kaarten) <= 3 else 760
    stap = 240 if len(kaarten) <= 3 else 225
    inzet = [1.7 + 0.75 * i for i in range(len(kaarten))]
    UIT, IN_OUTRO = 10.0, 10.5

    wav = uit + '.wav'
    tik_t = [inzet[i] + 0.45 for i, g in enumerate(geweest) if g]
    geluid(wav, [0.6] + inzet + [IN_OUTRO], IN_OUTRO, tik_t)
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                           '-r', str(FPS), '-i', '-', '-i', wav, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18',
                           '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', uit],
                          stdin=subprocess.PIPE)
    for fi in range(int(DUUR * FPS)):
        t = fi / FPS
        fr = bg.copy()
        weg = ease((t - UIT) / 0.5)
        # kop
        a = ease((t - 0.2) / 0.6) * (1 - weg)
        if a > 0:
            laag = met_alpha(kp, a)
            fr.paste(laag, (0, int(170 + 40 * (1 - ease((t - 0.2) / 0.6)) - 60 * weg)), laag)
        # kaarten
        for i, k in enumerate(kaarten):
            p = ease((t - inzet[i]) / 0.55)
            a = p * (1 - weg)
            if a <= 0: continue
            laag = met_alpha(k, a)
            kx, ky = int(80 + 160 * (1 - p)), int(y0 + i * stap - 60 * weg)
            fr.paste(laag, (kx, ky), laag)
            if geweest[i]:
                q = ease((t - inzet[i] - 0.45) / 0.25) * (1 - weg)
                if q > 0:
                    sz = max(1, int(96 * (0.6 + 0.4 * q)))
                    v = met_alpha(vk.resize((sz, sz), Image.LANCZOS), q)
                    fr.paste(v, (kx + 860 - 70 - sz // 2, ky + 82 - sz // 2), v)
                    l = met_alpha(lg, q)
                    fr.paste(l, (kx + 860 - 140, ky + 146), l)
        # outro
        p = ease((t - IN_OUTRO) / 0.7)
        if p > 0:
            laag = met_alpha(ot, p)
            fr.paste(laag, (0, int(560 + 50 * (1 - p))), laag)
        ff.stdin.write(fr.tobytes())
    ff.stdin.close(); ff.wait()
    os.remove(wav)


def ffmpeg_pipe(uit, wav):
    return subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                             '-r', str(FPS), '-i', '-', '-i', wav, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18',
                             '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', uit],
                            stdin=subprocess.PIPE)


def kop_volgende(eyebrow, dagen):
    """Logo, eyebrow en grote countdown. Geeft (kop-laag, functie die de countdown-laag voor een getal maakt)."""
    img = Image.new('RGBA', (W, 260), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = mark(78)
    img.paste(m, (80, 40), m)
    d.text((180, 44), 'PULLDISTRICT', font=font('Archivo', 46, 900, 118), fill=BONE)
    spaced(d, (182, 100), 'SINGLES & SEALED', font('JetBrainsMono', 20, 700), COPPER, 6)
    spaced(d, (80, 210), eyebrow, font('JetBrainsMono', 30, 700), COPPER, 9)
    fg, fk = font('Archivo', 330, 900, 112), font('Archivo', 96, 900, 118)

    def teller(n):
        c = Image.new('RGBA', (W, 420), (0, 0, 0, 0))
        dc = ImageDraw.Draw(c)
        if n == 0:
            dc.text((74, 40), 'VANDAAG!', font=font('Archivo', 150, 900, 118), fill=COPPER)
            return c
        dc.text((80, 0), 'NOG', font=fk, fill=BONE)
        getal = str(n)
        dc.text((66, 60), getal, font=fg, fill=COPPER)
        gx = 66 + dc.textlength(getal, font=fg) + 30
        dc.text((gx, 255), 'DAG' if n == 1 else 'DAGEN', font=fk, fill=BONE)
        return c
    return img, teller


def strip_en_cta():
    img = Image.new('RGBA', (W, 250), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    fm = font('JetBrainsMono', 30, 700)
    spaced(d, (82, 0), 'KOPEN · VERKOPEN · TRADEN', fm, MUTED, 5)
    d.rectangle((80, 70, 940, 230), outline=COPPER + (255,), width=3, fill=(40, 34, 28, 255))
    d.text((116, 96), 'COLLECTIE MEE?', font=font('Archivo', 54, 900, 118), fill=COPPER)
    d.text((118, 164), 'Wij doen ter plekke een eerlijk bod.', font=font('InterTight', 36, 500), fill=BONE)
    return img


def volgende(json_pad, uit, vandaag):
    """Video 'eerstvolgende beurs', met alle beurzen van hetzelfde weekend."""
    zorg_voor_fonts()
    import datetime
    vandaag = datetime.date.fromisoformat(vandaag) if vandaag else datetime.date.today()
    alle = sorted([b for b in json.load(open(json_pad, encoding='utf-8'))['beurzen']
                   if datetime.date.fromisoformat(b['datum']) >= vandaag], key=lambda b: b['datum'])
    if not alle: sys.exit('Geen komende beurzen')
    d0 = datetime.date.fromisoformat(alle[0]['datum'])
    weekend = [b for b in alle if (datetime.date.fromisoformat(b['datum']) - d0).days <= 2
               and datetime.date.fromisoformat(b['datum']).isocalendar()[1] == d0.isocalendar()[1]][:3]
    dagen = (d0 - vandaag).days
    if len(weekend) > 1:
        eyebrow = ('DIT' if dagen <= 4 else 'VOLGEND') + ' WEEKEND · ' + str(len(weekend)) + ' BEURZEN'
    else:
        eyebrow = 'VOLGENDE BEURS'
    bg, ot, cta = achtergrond(), outro(), strip_en_cta()
    kp, teller = kop_volgende(eyebrow, dagen)
    kaarten = [kaart(b) for b in weekend]
    start = min(dagen + 6, 99) if dagen > 0 else 0
    reeks = list(range(start, dagen - 1, -1)) if dagen > 0 else [0]
    tellers = {n: teller(n) for n in set(reeks)}
    T_TEL0, T_STAP = 0.9, 0.22
    tik_t = [T_TEL0 + i * T_STAP for i in range(len(reeks))]
    t_tel_klaar = tik_t[-1]
    stap = 225
    y_kaart = 820
    inzet = [t_tel_klaar + 0.6 + 0.6 * i for i in range(len(kaarten))]
    y_cta = y_kaart + len(kaarten) * stap + 10
    T_CTA = inzet[-1] + 0.9
    UIT, IN_OUTRO = 10.0, 10.5

    wav = uit + '.wav'
    geluid(wav, [0.6] + inzet + [IN_OUTRO], IN_OUTRO, tik_t, [t_tel_klaar + 0.05, T_CTA + 0.2])
    ff = ffmpeg_pipe(uit, wav)
    for fi in range(int(DUUR * FPS)):
        t = fi / FPS
        fr = bg.copy()
        weg = ease((t - UIT) / 0.5)
        a = ease((t - 0.2) / 0.6) * (1 - weg)
        if a > 0:
            laag = met_alpha(kp, a)
            fr.paste(laag, (0, int(130 + 40 * (1 - ease((t - 0.2) / 0.6)) - 60 * weg)), laag)
        if t >= T_TEL0 and weg < 1:
            idx = min(len(reeks) - 1, int((t - T_TEL0) / T_STAP))
            c = tellers[reeks[idx]]
            klaar = t >= t_tel_klaar
            schaal = 1 + 0.08 * (1 - ease((t - t_tel_klaar) / 0.35)) if klaar else 1
            if schaal != 1:
                c = c.resize((int(W * schaal), int(420 * schaal)), Image.LANCZOS)
            laag = met_alpha(c, (1 - weg) * ease((t - T_TEL0) / 0.2))
            fr.paste(laag, (int(-(laag.width - W) * 0.1), int(400 - (laag.height - 420) / 2 - 60 * weg)), laag)
        for i, k in enumerate(kaarten):
            p = ease((t - inzet[i]) / 0.55)
            a = p * (1 - weg)
            if a <= 0: continue
            laag = met_alpha(k, a)
            fr.paste(laag, (int(80 + 160 * (1 - p)), int(y_kaart + i * stap - 60 * weg)), laag)
        p = ease((t - T_CTA) / 0.6)
        if p > 0 and weg < 1:
            laag = met_alpha(cta, p * (1 - weg))
            fr.paste(laag, (0, int(y_cta + 40 * (1 - p) - 60 * weg)), laag)
        p = ease((t - IN_OUTRO) / 0.7)
        if p > 0:
            laag = met_alpha(ot, p)
            fr.paste(laag, (0, int(560 + 50 * (1 - p))), laag)
        ff.stdin.write(fr.tobytes())
    ff.stdin.close(); ff.wait()
    os.remove(wav)


if __name__ == '__main__':
    if len(sys.argv) > 2 and sys.argv[2] == 'volgende':
        volgende(sys.argv[1], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else None)
    else:
        main(*sys.argv[1:5])
