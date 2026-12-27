"""用新素材拼出云来村静态样张（480×336），地图布局与 index.html 中的 village1 一致。

用法：python art-src/tools/make_sample.py
"""
from PIL import Image, ImageDraw, ImageFilter

from pixelize import ROOT, OUT

W, H, T = 20, 14, 24


def village():
    g = [["#" if x in (0, W - 1) or y in (0, H - 1) else "." for x in range(W)] for y in range(H)]

    def rect(x, y, w, h, c):
        for j in range(y, y + h):
            for i in range(x, x + w):
                if 0 <= i < W and 0 <= j < H:
                    g[j][i] = c
    for r in ((1, 1, 3, 2), (1, 5, 2, 3), (1, 11, 3, 2), (16, 10, 3, 2)):
        rect(*r, ",")
    rect(8, 1, 2, 12, "=")
    rect(1, 6, 16, 1, "=")
    houses = [(10, 1, 3), (15, 1, 4), (11, 8, 4), (14, 11, 4)]
    for x, y, w in houses:
        rect(x, y, w, 2, "H")
    g[6][0] = g[13][9] = "="
    return g, houses


def load(path):
    return Image.open(OUT / path).convert("RGBA")


def cells(path):
    im = load(path)
    return [im.crop((i, 0, i + T, T)) for i in range(0, im.width, T)]


def shadow(layer, cx, base, rx, ry, a=80):
    ImageDraw.Draw(layer).ellipse((cx - rx + 2, base - ry, cx + rx + 2, base + ry), fill=(27, 35, 32, a))


def main():
    g, houses = village()
    grass, path, tall = cells("tiles/village-grass.png"), cells("tiles/village-path.png"), cells("tiles/village-tallgrass.png")
    im = Image.new("RGBA", (W * T, H * T))

    def road(x, y):
        return not (0 <= x < W and 0 <= y < H) or g[y][x] == "="

    for y in range(H):
        for x in range(W):
            px = (x * T, y * T)
            if g[y][x] == "=":
                m = sum(1 << i for i, (dx, dy) in enumerate(((0, -1), (1, 0), (0, 1), (-1, 0))) if road(x + dx, y + dy))
                im.paste(path[m], px)
                for k, (dx, dy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
                    if road(x + dx, y) and road(x, y + dy) and not road(x + dx, y + dy):
                        im.alpha_composite(path[16 + k], px)
            else:
                h = (x * 73 + y * 151 + x * y * 37) % 23
                im.paste(grass[4 if h == 3 else 5 if h == 11 else h % 4], px)

    things = []  # (脚底 y, 图, 左上角)
    shade = Image.new("RGBA", im.size)

    def put(img, cx, base, rx, ry=4):
        things.append((base, img, (round(cx - img.width / 2), base - img.height)))
        if rx:
            shadow(shade, cx, base - 2, rx, ry)

    pine = load("objects/pine.png")
    pine_flip = pine.transpose(Image.FLIP_LEFT_RIGHT)
    for y in range(H):
        for x in range(W):
            if g[y][x] == "#":
                h = (x * 31 + y * 57 + x * y * 13) % 7
                # 底排树只露树冠，避免挡住最下面两行的房门和人物
                drop = 34 if y == H - 1 else 0
                put(pine_flip if h % 2 else pine, x * T + 12 + h - 3, y * T + T + h + drop, 12)
            if g[y][x] == ",":
                things.append((y * T + T, tall[((x * 5 + y * 3) % 3) * 2], (x * T, y * T)))
    for x, y, w in houses:
        put(load("buildings/house-a.png" if w == 4 else "buildings/house-a-small.png"), (x + w / 2) * T, (y + 2) * T + 2, w * T // 2, 5)
    put(load("objects/well.png"), 3 * T + 12, 9 * T + 26, 15)
    put(load("objects/sign.png"), 2 * T + 12, 5 * T + 24, 6, 2)
    put(load("actors/hero-front.png"), 9 * T, 9 * T + 22, 8, 3)
    put(load("actors/hero-side.png"), 5 * T + 12, 6 * T + 21, 8, 3)
    put(load("actors/hero-back.png"), 12 * T + 12, 6 * T + 21, 8, 3)

    im.alpha_composite(shade)
    for _, img, pos in sorted(things, key=lambda t: t[0]):
        box = (max(0, -pos[0]), max(0, -pos[1]), min(img.width, im.width - pos[0]), min(img.height, im.height - pos[1]))
        im.alpha_composite(img.crop(box), (pos[0] + box[0], pos[1] + box[1]))

    # 清晨暖光：左上偏亮，右下偏冷
    light = Image.new("L", (16, 12))
    light.putdata([max(0, 70 - (x + y) * 4) for y in range(12) for x in range(16)])
    warm = Image.new("RGBA", im.size, (255, 214, 140, 0))
    warm.putalpha(light.resize(im.size, Image.BICUBIC).filter(ImageFilter.GaussianBlur(12)).point(lambda v: v * 6 // 10))
    im.alpha_composite(warm)

    dest = ROOT / "art-src" / "samples" / "village.png"
    dest.parent.mkdir(parents=True, exist_ok=True)
    im.convert("RGB").save(dest, optimize=True)
    im.convert("RGB").resize((im.width * 3, im.height * 3), Image.NEAREST).save(dest.with_name("village@3x.png"), optimize=True)
    print("样张已生成", dest)


if __name__ == "__main__":
    main()
