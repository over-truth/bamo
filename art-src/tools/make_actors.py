"""由站立图推出行走帧，并绘制背剑图层。

用法：python art-src/tools/make_actors.py（需先运行 pixelize.py）

输出（每格 32×40，顺序为 正面、侧面、背面，各 3 帧：站立、迈左、迈右）：
  hero.png / xiaoyue.png   9 格
  hero-swords.png          9 格：木剑、钨龙剑、镇魔剑 × 正、侧、背。正面和侧面画在人物身后，背面画在身前
"""
from PIL import Image

from pixelize import OUT, PALETTE, hex_rgb

FW, FH, FOOT = 32, 40, 38
CLEAR = (0, 0, 0, 0)


def c(group, i):
    return tuple(hex_rgb(PALETTE[group][i])) + (255,)


def step(im, view, phase, hem):
    """上身下沉 1px，露出的脚按方向抬起或前后错开。"""
    legs = im.crop((0, hem, FW, FOOT))
    body = im.crop((0, 0, FW, hem))
    out = Image.new("RGBA", im.size, CLEAR)
    if view == "side":
        ahead, behind = ((3, 0), (-3, -1)) if phase == 0 else ((2, -1), (-2, 0))
        for dx, dy in (behind, ahead):
            out.alpha_composite(legs.crop((3, 0, FW - 3, legs.height)), (3 + dx, hem + dy))
    else:
        for side in (0, 1):
            half = legs.crop((side * FW // 2, 0, (side + 1) * FW // 2, legs.height))
            out.alpha_composite(half, (side * FW // 2, hem - (2 if side == phase else 0)))
    out.alpha_composite(body, (0, 1))
    return out


def strip(name, hem):
    frames = []
    for view in ("front", "side", "back"):
        im = Image.open(OUT / "actors" / f"{name}-{view}.png").convert("RGBA")
        frames += [im, step(im, view, 0, hem), step(im, view, 1, hem)]
    save(frames, f"{name}.png")


def save(frames, name):
    sheet = Image.new("RGBA", (FW * len(frames), FH), CLEAR)
    for i, f in enumerate(frames):
        sheet.paste(f, (i * FW, 0))
    sheet.save(OUT / "actors" / name, optimize=True)
    colors = {col for _, col in sheet.getcolors(4096) if col[3]}
    print(f"{'通过' if len(colors) <= 24 else '失败'}  {name:16} {len(frames)} 格  颜色 {len(colors)}/24")


def line(im, a, b, light, dark):
    n = max(abs(b[0] - a[0]), abs(b[1] - a[1]))
    for i in range(n + 1):
        x, y = round(a[0] + (b[0] - a[0]) * i / n), round(a[1] + (b[1] - a[1]) * i / n)
        im.putpixel((x, y), light)
        im.putpixel((x + 1, y), dark)


def sword(view, sheath, grip, guard):
    im = Image.new("RGBA", (FW, FH), CLEAR)
    pommel, hilt, tip = {"front": ((6, 11), (10, 18), (22, 33)), "side": ((8, 12), (11, 19), (7, 31)),
                         "back": ((25, 11), (21, 18), (10, 32))}[view]
    line(im, hilt, tip, *sheath)
    line(im, pommel, hilt, *grip)
    for dx in range(-1, 3):
        im.putpixel((hilt[0] + dx, hilt[1]), guard)
    im.putpixel(pommel, guard)
    return im


if __name__ == "__main__":
    strip("hero", 34)
    strip("xiaoyue", 33)
    kinds = [((c("wood", 2), c("wood", 1)), (c("wood", 1), c("wood", 0)), c("wood", 3)),
             ((c("blue", 2), c("blue", 1)), (c("blue", 1), c("blue", 0)), c("mist", 3)),
             ((c("gold", 1), c("gold", 0)), (c("red", 2), c("red", 1)), c("fire", 3))]
    save([sword(v, *k) for k in kinds for v in ("front", "side", "back")], "hero-swords.png")
