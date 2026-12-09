#!/usr/bin/env python3
"""Maakt de zondagvideo 'Zoom-in raden' voor PullDistrict (1080x1920, 30 fps, met geluid).
Gebruik:
  python3 zoomin_video.py FOTO.jpg "NAAM" "SET" "NUMMER" FX FY uit.mp4 [SX SY]
FX en FY (0..1) zijn het midden van de laatste zoomstap; SX en SY (optioneel) het
detail waarop de video begint. Kies punten in de artwork, niet de naam. De kaartfoto komt altijd uit Toms Google Drive.
Vereist: Python 3, Pillow, numpy, ffmpeg. Hergebruikt functies uit beurzen_video.py.
"""
import sys, os
from PIL import Image, ImageDraw, ImageFilter
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beurzen_video as bv
from beurzen_video import (W, H, FPS, INK, INK2, COPPER, BONE, MUTED, font, ease, spaced, mark, met_alpha,
                           achtergrond, geluid, ffmpeg_pipe, zorg_voor_fonts)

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
    bv.DUUR = DUUR
    geluid(wav, [0.6] + T_STAP + [T_REVEAL, IN_OUTRO], T_REVEAL, T_TEL, [IN_OUTRO + 0.3])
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
