"""程序绘制村庄、瘴气林与洞窟的地面瓦片（24×24），保证无缝且只用总色板。

用法：python art-src/tools/make_tiles.py

输出：
  village-grass.png      6 格：4 种草地 + 2 种小花
  village-path.png      20 格：第 0-15 格按四邻掩码（上1 右2 下4 左8，置位表示该侧也是路），
                                第 16-19 格为内角补草（左上、右上、右下、左下），透明底
  village-tallgrass.png  6 格：3 种 × 2 帧摇摆，透明底
  forest-ground.png / forest-path.png / forest-poison.png  排列与村庄相同，地面为 4 格
  cave-floor.png         4 格
  cave-wall.png         32 格：两组，每组 16 格按四邻掩码（置位表示该侧也是岩壁）；下侧临空时露出正面
"""
import random
from pathlib import Path

from PIL import Image

from pixelize import PALETTE, OUT, hex_rgb

T = 24
G0, G1, G2, G3 = (tuple(hex_rgb(c)) + (255,) for c in PALETTE["grass"])
P0, P1, P2, P3 = (tuple(hex_rgb(c)) + (255,) for c in PALETTE["path"])
PINK0, PINK1 = (tuple(hex_rgb(c)) + (255,) for c in PALETTE["pink"])
CREAM = tuple(hex_rgb(PALETTE["cream"][1])) + (255,)
GOLD = tuple(hex_rgb(PALETTE["fire"][2])) + (255,)
STONE = tuple(hex_rgb(PALETTE["stone"][2])) + (255,)
CLEAR = (0, 0, 0, 0)
VILLAGE = (G0, G1, G2, G3), (P0, P1, P2, P3)


def color(group, i):
    return tuple(hex_rgb(PALETTE[group][i])) + (255,)


FOREST = tuple(color("forest", i) for i in range(4)), (color("wood", 0), color("wood", 1), color("path", 0), color("path", 1))
C0, C1, C2, C3 = (color("cave", i) for i in range(4))


def use(theme):
    """切换草地与路面用色，之后的绘制函数都按该主题取色。"""
    global G0, G1, G2, G3, P0, P1, P2, P3
    (G0, G1, G2, G3), (P0, P1, P2, P3) = theme


def wrap(im, x, y, c):
    im.putpixel((x % T, y % T), c)


def grass(seed, blades=9, flowers=()):
    rnd = random.Random(seed)
    im = Image.new("RGBA", (T, T), G1)
    for _ in range(3):  # 成片的浅色与深色草皮，环绕取模保证无缝
        cx, cy, c = rnd.randrange(T), rnd.randrange(T), rnd.choice([G0, G2])
        for _ in range(5):
            wrap(im, cx + rnd.randint(-4, 4), cy + rnd.randint(-2, 2), c)
    for _ in range(blades):  # 小草簇：两短一长
        x, y = rnd.randrange(T), rnd.randrange(T)
        wrap(im, x, y, G0)
        wrap(im, x, y - 1, G2)
        wrap(im, x + 1, y, G0)
        if rnd.random() < .5:
            wrap(im, x + 1, y - 1, G2)
            wrap(im, x + 1, y - 2, G3)
    for x, y, c in flowers:
        wrap(im, x, y + 2, G0)
        for dx, dy in ((0, -1), (-1, 0), (1, 0), (0, 1)):
            wrap(im, x + dx, y + dy, c)
        wrap(im, x, y, GOLD)
    return im


def edge_depth(side, t):
    """边缘起伏：两端固定为 2，相邻瓦片才能接上。"""
    wave = {0: "223343322333443322333222", 1: "222333443332233344332222",
            2: "233344333223333443322322", 3: "222334433322233443332232"}[side]
    return int(wave[t]) if 0 < t < T - 1 else 2


def path(mask, seed):
    rnd = random.Random(seed)
    im = grass(seed + 50, blades=5)
    inside = [[True] * T for _ in range(T)]
    for y in range(T):
        for x in range(T):
            dist = [(y, 0, x), (T - 1 - x, 1, y), (T - 1 - y, 2, x), (x, 3, y)]
            open_sides = [(d, s, t) for d, s, t in dist if not mask >> s & 1]
            if any(d < edge_depth(s, t) for d, s, t in open_sides):
                inside[y][x] = False
            for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):  # 外角倒圆
                if not mask >> a & 1 and not mask >> b & 1 and dist[a][0] + dist[b][0] < 10:
                    inside[y][x] = False
    for y in range(T):
        for x in range(T):
            if not inside[y][x]:
                continue
            def out(dx, dy):
                u, v = x + dx, y + dy
                return 0 <= u < T and 0 <= v < T and not inside[v][u]
            if out(0, -1) or out(-1, 0):
                c = P0  # 光从左上来，草沿在路面投下暗边
            elif out(0, 1) or out(1, 0) or out(-1, -1):
                c = P1
            else:
                c = P2
            im.putpixel((x, y), c)
    for _ in range(9):
        x, y = rnd.randrange(3, T - 4), rnd.randrange(3, T - 3)
        c = rnd.choice([P1, P3, P3])
        for dx in range(rnd.randint(1, 3)):
            if im.getpixel((x + dx, y)) == P2:
                im.putpixel((x + dx, y), c)
    if rnd.random() < .5:  # 零星碎石
        x, y = rnd.randrange(6, T - 7), rnd.randrange(6, T - 7)
        if all(im.getpixel((x + d, y)) in (P2, P3) for d in (0, 1)):
            im.putpixel((x, y), STONE)
            im.putpixel((x + 1, y), P1)
    return im


def inner_corner(k):
    im = Image.new("RGBA", (T, T), CLEAR)
    for y in range(4):
        for x in range(4):
            if x + y > 3:
                continue
            u, v = (x if k in (0, 3) else T - 1 - x), (y if k in (0, 1) else T - 1 - y)
            im.putpixel((u, v), (P0 if k == 0 else P1) if x + y == 3 else G1 if (x + y) % 2 == 0 else G0)
    return im


def tallgrass(seed, sway, tip=None):
    rnd = random.Random(seed)
    im = Image.new("RGBA", (T, T), CLEAR)
    blades = sorted((rnd.randint(12, 23), x + rnd.randint(-1, 1)) for x in list(range(1, T, 2)) * 2)
    for base, x in blades:
        height = rnd.randint(8, 12)
        lean = rnd.choice([-1, 0, 0, 1])
        for i in range(height):
            top = i / height
            dx = round(lean * top * 2 + (sway if top > .55 else 0))
            u, v = x + dx, base - i
            if 0 <= u < T and 0 <= v < T:
                im.putpixel((u, v), G0 if top < .35 else G1 if top < .6 else G2 if top < .88 else tip or G3)
                if tip and top >= .7 and i == height - 1:
                    im.putpixel((u, v), color("poison", 3))
    return im


def cave_floor(seed):
    rnd = random.Random(seed)
    im = Image.new("RGBA", (T, T), C1)
    for _ in range(4):  # 磨平的石面
        cx, cy = rnd.randrange(T), rnd.randrange(T)
        for _ in range(9):
            wrap(im, cx + rnd.randint(-4, 4), cy + rnd.randint(-2, 2), C2)
    for _ in range(2):  # 裂缝
        x, y = rnd.randrange(T), rnd.randrange(T)
        for _ in range(rnd.randint(4, 8)):
            wrap(im, x, y, C0)
            x, y = x + rnd.choice([0, 1, 1]), y + rnd.choice([-1, 0, 1])
    for _ in range(3):  # 碎石
        x, y = rnd.randrange(T), rnd.randrange(T)
        wrap(im, x, y, C3)
        wrap(im, x + 1, y, C2)
        wrap(im, x, y + 1, C0)
        wrap(im, x + 1, y + 1, C0)
    return im


def cave_wall(mask, seed):
    rnd = random.Random(seed)
    im = Image.new("RGBA", (T, T), C0)
    for _ in range(5):  # 顶面只有零星棱线，与亮的正面拉开
        x, y = rnd.randrange(2, T - 5), rnd.randrange(2, T - 2)
        for dx in range(rnd.randint(2, 4)):
            im.putpixel((x + dx, y), C1)
    lip = 7
    if not mask >> 2 & 1:  # 正面：泰森多边形岩块，左右边界用固定种子点，相邻瓦片能接上
        edge = [(0, 11), (0, 19), (T, 11), (T, 19)]
        seeds = edge + [(rnd.randint(4, 8), rnd.randint(9, 13)), (rnd.randint(12, 19), rnd.randint(8, 12)),
                        (rnd.randint(5, 10), rnd.randint(17, 21)), (rnd.randint(14, 19), rnd.randint(16, 21))]
        for x in range(T):
            top = lip + (0 if x in (0, T - 1) else (x * 5 + seed) % 7 // 5)
            for y in range(top, T):
                near = sorted(((x - u) ** 2 + ((y - v) * 1.3) ** 2, u, v) for u, v in seeds)
                (d0, u, v), (d1, *_) = near[0], near[1]
                lit = (x - u) + (y - v) * 1.4
                c = C0 if d1 ** .5 - d0 ** .5 < .9 else C3 if lit < -2.5 else C1 if lit > 4 else C2
                if y == top:
                    c = C3
                if y == T - 1:
                    c = C0
                im.putpixel((x, y), c)
    if not mask & 1:
        for x in range(T):
            im.putpixel((x, 0), C3 if x % 5 else C2)
            im.putpixel((x, 1), C2)
    for bit, x in ((3, 0), (1, T - 1)):
        if not mask >> bit & 1:
            for y in range(T):
                im.putpixel((x, y), C2 if bit == 3 else C0)
    return im


def sheet(tiles, name):
    im = Image.new("RGBA", (T * len(tiles), T), CLEAR)
    for i, t in enumerate(tiles):
        im.paste(t, (i * T, 0))
    dest = OUT / "tiles" / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    im.save(dest, optimize=True)
    colors = {c for _, c in im.getcolors(4096) if c[3]}
    print(f"{'通过' if len(colors) <= 16 else '失败'}  {name:24} {len(tiles)} 格  颜色 {len(colors)}/16")


if __name__ == "__main__":
    sheet([grass(11), grass(23), grass(37, 5), grass(41, 12),
           grass(53, 7, [(7, 8, PINK1), (16, 15, PINK1)]),
           grass(67, 7, [(6, 15, CREAM), (15, 7, CREAM), (18, 18, PINK0)])], "village-grass.png")
    sheet([path(m, 100 + m) for m in range(16)] + [inner_corner(k) for k in range(4)], "village-path.png")
    sheet([tallgrass(s, w) for s in (5, 6, 7) for w in (0, 1)], "village-tallgrass.png")
    use(FOREST)
    sheet([grass(s, b) for s, b in ((211, 9), (223, 6), (237, 5), (241, 11))], "forest-ground.png")
    sheet([path(m, 300 + m) for m in range(16)] + [inner_corner(k) for k in range(4)], "forest-path.png")
    sheet([tallgrass(s, w, color("poison", 2)) for s in (15, 16, 17) for w in (0, 1)], "forest-poison.png")
    use(VILLAGE)
    sheet([cave_floor(s) for s in (301, 302, 303, 304)], "cave-floor.png")
    sheet([cave_wall(m, 400 + m + v * 40) for v in (0, 1) for m in range(16)], "cave-wall.png")
