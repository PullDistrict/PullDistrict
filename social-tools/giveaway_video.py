#!/usr/bin/env python3
"""Maakt een giveaway-video voor PullDistrict (1080x1920, 30 fps, 15 s, met eigen geluid).
Mijlpaal-teller, foto van de prijs, de stappen om mee te doen en een outro.
Gebruik:
  python3 giveaway_video.py FOTO.jpg "MIJLPAAL" "PRIJS REGEL 1" "PRIJS REGEL 2" "DEADLINE" uit.mp4 ["WINNAAR"]
  bijv. ... box.jpg 100 "GEM VOL 7" "BOOSTER BOX" "MEEDOEN T/M ZO 20 DEC" social/giveaway-2026-12-16.mp4 "WINNAAR BEKEND WO 23 DEC"
De foto komt altijd uit Toms Google Drive. Vereist: Python 3, Pillow, numpy, ffmpeg.
Hergebruikt beurzen_video.py (huisstijl, geluid, ffmpeg_pipe).
"""
import sys, os
from PIL import Image, ImageDraw, ImageOps
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import beurzen_video as bv
from beurzen_video import (W, H, FPS, INK, INK2, COPPER, BONE, MUTED, font, ease, spaced, mark, met_alpha,
                           achtergrond, ffmpeg_pipe, zorg_voor_fonts)

DUUR = 15.0
bv.DUUR = DUUR                       # geluid() gebruikt de duur uit beurzen_video
T_TEL0, T_TEL1 = 0.9, 2.6            # teller 0 -> mijlpaal
T_FOTO, T_STAP0, T_STAPDT = 3.6, 7.2, 0.8
UIT, IN_OUTRO = 11.4, 11.9
LX0, LX1 = 80, 940


def kop():
    img = Image.new('RGBA', (W, 180), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = mark(78)
    img.paste(m, (80, 40), m)
    d.text((180, 44), 'PULLDISTRICT', font=font('Archivo', 46, 900, 118), fill=BONE)
    spaced(d, (182, 100), 'SINGLES & SEALED', font('JetBrainsMono', 20, 700), COPPER, 6)
    return img


def titel(mijlpaal, n):
    """GIVEAWAY + teller 'n VOLGERS'."""
    img = Image.new('RGBA', (W, 420), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    spaced(d, (80, 0), 'BEDANKT VOOR', font('JetBrainsMono', 30, 700), COPPER, 9)
    fg = font('Archivo', 196, 900, 108)
    d.text((66, 30), str(n), font=fg, fill=COPPER)
    gx = 66 + d.textlength(str(mijlpaal), font=fg) + 30
    d.text((gx, 150), 'VOLGERS', font=font('Archivo', 66, 900, 112), fill=BONE)
    return img


def giveaway_label():
    img = Image.new('RGBA', (W, 170), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((74, 0), 'GIVEAWAY', font=font('Archivo', 126, 900, 112), fill=BONE)
    return img


def foto_kaart(pad, regel1, regel2):
    """Foto in een kaartvlak met koperen rand, prijsnaam eronder."""
    fw, fh = 860, 700
    img = Image.new('RGBA', (fw, fh + 150), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, fw - 1, fh - 1), fill=INK2 + (255,), outline=COPPER + (255,), width=4)
    if pad and os.path.exists(pad):
        f = ImageOps.exif_transpose(Image.open(pad)).convert('RGB')
        f = ImageOps.contain(f, (fw - 40, fh - 40), Image.LANCZOS)
        img.paste(f, ((fw - f.width) // 2, (fh - f.height) // 2))
    else:
        tekst = 'FOTO VAN DE BOX'
        fm = font('JetBrainsMono', 34, 700)
        tw = sum(d.textlength(c, font=fm) + 6 for c in tekst)
        spaced(d, ((fw - tw) / 2, fh / 2 - 20), tekst, fm, MUTED, 6)
    d.text((0, fh + 26), regel1, font=font('Archivo', 64, 900, 118), fill=BONE)
    d.text((0, fh + 92), regel2, font=font('Archivo', 50, 900, 118), fill=COPPER)
    return img


def stap(nr, tekst):
    img = Image.new('RGBA', (LX1 - LX0, 130), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, LX1 - LX0 - 1, 119), fill=INK2 + (255,), outline=(60, 61, 63, 255), width=2)
    d.rectangle((0, 0, 7, 119), fill=COPPER + (255,))
    fn = font('Archivo', 80, 900, 112)
    d.text((40, 10), str(nr), font=fn, fill=COPPER)
    d.line((120, 26, 120, 94), fill=(70, 71, 73), width=2)
    for sz in range(44, 28, -2):
        ft = font('InterTight', sz, 700)
        if d.textlength(tekst, font=ft) <= LX1 - LX0 - 180: break
    d.text((150, 60 - sz * 0.62), tekst, font=ft, fill=BONE)
    return img


def deadline_balk(deadline, winnaar=''):
    img = Image.new('RGBA', (W, 120), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    spaced(d, (82, 0), deadline, font('JetBrainsMono', 32, 700), COPPER, 6)
    if winnaar:
        spaced(d, (82, 56), winnaar, font('JetBrainsMono', 32, 700), BONE, 6)
    return img


def outro():
    img = Image.new('RGBA', (W, 640), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = mark(170)
    img.paste(m, ((W - 170) // 2, 0), m)
    f = font('Archivo', 140, 900, 118)
    tw = d.textlength('SUCCES!', font=f)
    d.text(((W - tw) / 2, 230), 'SUCCES!', font=f, fill=COPPER)
    fl, fh = font('JetBrainsMono', 28, 700), font('InterTight', 46, 700)
    for i, (plat, handle) in enumerate([('INSTAGRAM', '@Pull_District'), ('TIKTOK', '@PullDistrict')]):
        y = 420 + i * 70
        lw = sum(d.textlength(c, font=fl) + 4 for c in plat)
        hw = d.textlength(handle, font=fh)
        x = (W - (lw + 24 + hw)) / 2
        spaced(d, (x, y + 12), plat, fl, MUTED, 4)
        d.text((x + lw + 24, y), handle, font=fh, fill=BONE)
    fw = font('Archivo', 44, 800, 110)
    tw = d.textlength('pulldistrict.nl', font=fw)
    d.text(((W - tw) / 2, 590), 'pulldistrict.nl', font=fw, fill=COPPER)
    return img


def main(foto, mijlpaal, regel1, regel2, deadline, uit, winnaar=''):
    zorg_voor_fonts()
    mijlpaal = int(mijlpaal)
    bg, kp, ga, ot = achtergrond(), kop(), giveaway_label(), outro()
    fk = foto_kaart(foto, regel1, regel2)
    stappen = [stap(1, 'Volg ons op Instagram én TikTok'), stap(2, 'Tag 2 vrienden in de comments'),
               stap(3, 'Like deze video')]
    dl = deadline_balk(deadline, winnaar)
    tellers = {}
    T_STAPPEN = [T_STAP0 + i * T_STAPDT for i in range(3)]
    T_DL = T_STAPPEN[-1] + 0.8

    wav = uit + '.wav'
    tik_t = [T_TEL0 + i * (T_TEL1 - T_TEL0) / 10 for i in range(10)]
    bv.geluid(wav, [0.6, T_FOTO] + T_STAPPEN + [IN_OUTRO], IN_OUTRO, tik_t + T_STAPPEN,
              [T_TEL1 + 0.05, T_FOTO + 0.5])
    ff = ffmpeg_pipe(uit, wav)
    for fi in range(int(DUUR * FPS)):
        t = fi / FPS
        fr = bg.copy()
        weg = ease((t - UIT) / 0.5)
        a = ease((t - 0.2) / 0.6) * (1 - weg)
        if a > 0:
            laag = met_alpha(kp, a)
            fr.paste(laag, (0, int(90 - 60 * weg)), laag)
        # fase 1: GIVEAWAY + teller, schuift weg als de foto komt
        f1 = 1 - ease((t - (T_FOTO - 0.3)) / 0.5)
        if f1 > 0 and t >= 0.4:
            p = ease((t - 0.4) / 0.5)
            laag = met_alpha(ga, p * f1)
            fr.paste(laag, (int(80 * (1 - p)), int(400 - 80 * (1 - f1))), laag)
            n = round(mijlpaal * ease((t - T_TEL0) / (T_TEL1 - T_TEL0))) if t >= T_TEL0 else 0
            if n not in tellers: tellers[n] = titel(mijlpaal, n)
            c = tellers[n]
            if t >= T_TEL1:
                s = 1 + 0.08 * (1 - ease((t - T_TEL1) / 0.35))
                if s != 1: c = c.resize((int(W * s), int(420 * s)), Image.LANCZOS)
            laag = met_alpha(c, f1 * ease((t - T_TEL0 + 0.3) / 0.3))
            fr.paste(laag, (int(-(laag.width - W) * 0.1), int(600 - (laag.height - 420) / 2 - 80 * (1 - f1))), laag)
        # fase 2: foto van de prijs (bovenaan), krimpt als de stappen komen
        p = ease((t - T_FOTO) / 0.7)
        if p > 0 and weg < 1:
            krimp = ease((t - (T_STAP0 - 0.6)) / 0.6)
            s = (0.92 + 0.08 * p) * (1 - 0.45 * krimp)
            laag = fk.resize((int(fk.width * s), int(fk.height * s)), Image.LANCZOS)
            laag = met_alpha(laag, p * (1 - weg))
            y = int(300 + 60 * (1 - p) - 30 * krimp - 60 * weg)
            fr.paste(laag, (80, y), laag)
        # fase 3: stappen + deadline
        for i, st in enumerate(stappen):
            p = ease((t - T_STAPPEN[i]) / 0.5)
            if p <= 0 or weg >= 1: continue
            laag = met_alpha(st, p * (1 - weg))
            fr.paste(laag, (int(80 + 160 * (1 - p)), int(790 + i * 150 - 60 * weg)), laag)
        p = ease((t - T_DL) / 0.5)
        if p > 0 and weg < 1:
            laag = met_alpha(dl, p * (1 - weg))
            fr.paste(laag, (0, int(1250 + 30 * (1 - p) - 60 * weg)), laag)
        p = ease((t - IN_OUTRO) / 0.7)
        if p > 0:
            laag = met_alpha(ot, p)
            fr.paste(laag, (0, int(560 + 50 * (1 - p))), laag)
        ff.stdin.write(fr.tobytes())
    ff.stdin.close(); ff.wait()
    os.remove(wav)


if __name__ == '__main__':
    main(*sys.argv[1:8])
