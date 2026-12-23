# パネルの右上の漢字（問・答）と、前の漢字（距・育・技。距と育はスライドで使っている）と、画像の切り抜きを作る。
# python フォルダで： .venv\Scripts\python.exe ..\panels\src\make_images.py
# 3枚目の kotoha_side.png（横向きのコトハ、背景は透明）と kotoha_four.jpg（画面に映す 4面の映像）は、
# 12/15 のパネル（KOTOHA_panels_A3_draft.pdf の 1枚目）から取り出したもの。
# 2枚目の kotoha_icon.png は、ステータスモニターのアイコン（python/monitor/img/icon.png）を写したもの。
import os, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, "img")
N = 1000
C = "#007888"      # 青緑（パネルの色）
WARM = "#E8891C"   # だいだい（ことばの玉）
random.seed(7)


def mask(ch, wt):
    f = ImageFont.truetype("C:/Windows/Fonts/NotoSansJP-VF.ttf", 1000)
    f.set_variation_by_axes([wt])
    im = Image.new("L", (1600, 1600))
    ImageDraw.Draw(im).text((300, 200), ch, font=f, fill=255)
    im = im.crop(im.getbbox())
    return np.array(im.resize((N, N))) > 127


def save(name, body):
    with open(os.path.join(IMG, f"{name}.svg"), "w", encoding="utf-8") as f:
        f.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{N}" height="{N}" '
                f'viewBox="-10 -10 {N + 20} {N + 20}">{body}</svg>')


def circle(x, y, r):
    return f"M{x - r:.1f} {y:.1f}a{r:.1f} {r:.1f} 0 1 0 {2 * r:.1f} 0a{r:.1f} {r:.1f} 0 1 0 {-2 * r:.1f} 0"


# 距：左は点がつまっていて、右へ行くほど点がまばらになる（人と人の距離が、少しずつはなれていく）
m = mask("距", 800)
d = ""
for j, y in enumerate(range(8, N, 24)):
    for x in range(8 + (j % 2) * 12, N, 24):
        if m[y, x] and random.random() < 0.95 - 0.7 * x / N:
            d += circle(x, y, 7)
save("k_far", f'<path d="{d}" fill="{C}"/>')

# 育：小さな点のあいだに、ところどころ大きなだいだいの玉（みんなのことばで育つ）
m = mask("育", 800)
d, w = "", ""
for j, y in enumerate(range(8, N, 26)):
    for x in range(8 + (j % 2) * 13, N, 26):
        if m[y, x]:
            if random.random() < 0.09:
                w += circle(x, y, 13)
            else:
                d += circle(x, y, random.choice([4.5, 5.5, 6.5, 8]))
save("k_grow", f'<path d="{d}" fill="{C}"/><path d="{w}" fill="{WARM}"/>')

# 技：たて・よこの線と、はしの点（電子回路のような線）
m = mask("技", 800)
lines, dots = "", ""
S = 30
for y in range(10, N, S):
    for x in range(10, N, S):
        if not m[y, x]:
            continue
        if x + S < N and m[y, x + S] and random.random() < 0.6:
            lines += f"M{x} {y}H{x + S}"
        if y + S < N and m[y + S, x] and random.random() < 0.6:
            lines += f"M{x} {y}V{y + S}"
        if random.random() < 0.12:
            dots += circle(x, y, 9)
save("k_tech", f'<path d="{lines}" stroke="{C}" stroke-width="6" stroke-linecap="round" fill="none"/>'
               f'<path d="{dots}" fill="{C}"/>')

# 問・答：パネルの右上（2026-12-24、koki）。デザインは「距」「育」とまったく同じで、字だけちがう
for ch, name in (("問", "k_toi"), ("问", "k_toi_zh")):      # 问 は中国語版（translate.py）で使う
    m = mask(ch, 800)
    d = ""
    for j, y in enumerate(range(8, N, 24)):
        for x in range(8 + (j % 2) * 12, N, 24):
            if m[y, x] and random.random() < 0.95 - 0.7 * x / N:
                d += circle(x, y, 7)
    save(name, f'<path d="{d}" fill="{C}"/>')

m = mask("答", 800)
d, w = "", ""
for j, y in enumerate(range(8, N, 26)):
    for x in range(8 + (j % 2) * 13, N, 26):
        if m[y, x]:
            if random.random() < 0.09:
                w += circle(x, y, 13)
            else:
                d += circle(x, y, random.choice([4.5, 5.5, 6.5, 8]))
save("k_kotae", f'<path d="{d}" fill="{C}"/><path d="{w}" fill="{WARM}"/>')

# 研究所の絵：上の文字（「2127年、コトバから…」）を切り落とす
im = Image.open(os.path.join(IMG, "lab_orb.jpg"))
im.crop((0, 250, im.width, im.height)).save(os.path.join(IMG, "lab_orb_crop.jpg"), quality=92)

print("できた：k_far.svg k_grow.svg k_tech.svg k_toi.svg k_kotae.svg lab_orb_crop.jpg")
