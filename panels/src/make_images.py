# パネルの飾りの漢字（孤・鳩・問）と、画像の切り抜きを作る。
# python フォルダで： .venv\Scripts\python.exe ..\panels\src\make_images.py
import math, os, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
IMG = os.path.join(HERE, "img")
N = 1000
C = "#007888"      # 青緑（パネルの色）
WARM = "#E8891C"   # だいだい（選ばれたことば）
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


# 孤：はなればなれの点。それぞれが小さな輪の中にいて、だれともつながらない
m = mask("孤", 800)
dots, rings = "", ""
s = 30
for j, y in enumerate(range(8, N, 26)):
    for x in range(8 + (j % 2) * s // 2, N, s):
        if m[y, x] and random.random() < 0.8:
            dots += circle(x, y, 5.5)
            rings += circle(x, y, 11.5)
save("k_alone", f'<path d="{dots}" fill="{C}"/><path d="{rings}" stroke="{C}" stroke-width="2.2" fill="none"/>')

# 鳩：右上へ飛んでいく短い線。ところどころ、だいだいの光
m = mask("鳩", 800)
o, w = "", ""
for j, y in enumerate(range(6, N, 17)):
    for x in range(6 + (j % 2) * 10, N, 21):
        if m[y, x] and m[max(y - 9, 0), min(x + 15, N - 1)]:
            seg = f"M{x} {y}l15 -9"
            if random.random() < 0.07:
                w += seg
            else:
                o += seg
save("k_fly", f'<path d="{o}" stroke="{C}" stroke-width="5.5" stroke-linecap="round" fill="none"/>'
              f'<path d="{w}" stroke="{WARM}" stroke-width="5.5" stroke-linecap="round" fill="none"/>')

# 問：点と点がつながる網（ことばのつながりが、また動き出す）。ところどころ、だいだいの点
m = mask("問", 700)
P = []
ys, xs = np.nonzero(m)
idx = list(range(len(ys)))
random.shuffle(idx)
for i in idx[:60000]:
    x, y = int(xs[i]), int(ys[i])
    if all((x - a) ** 2 + (y - b) ** 2 > 25 ** 2 for a, b in P):
        P.append((x, y))
e = ""
for i, (x, y) in enumerate(P):
    for a, b in P[i + 1:]:
        if (x - a) ** 2 + (y - b) ** 2 < 52 ** 2:
            if all(m[int(y + (b - y) * t / 8), int(x + (a - x) * t / 8)] for t in range(9)):
                e += f"M{x} {y}L{a} {b}"
d, warm = "", ""
for x, y in P:
    r = random.choice([4.5, 5, 5.5, 6.5, 9.5])
    if random.random() < 0.08:
        warm += circle(x, y, r + 2)
    else:
        d += circle(x, y, r)
save("k_link", f'<path d="{e}" stroke="{C}" stroke-width="3" fill="none"/><path d="{d}" fill="{C}"/>'
               f'<path d="{warm}" fill="{WARM}"/>')

# 研究所の絵：上の文字（「2127年、コトバから…」）を切り落とす
im = Image.open(os.path.join(IMG, "lab_orb.jpg"))
im.crop((0, 250, im.width, im.height)).save(os.path.join(IMG, "lab_orb_crop.jpg"), quality=92)

print("できた：k_alone.svg k_fly.svg k_link.svg lab_orb_crop.jpg")
