"""把单体源图（洋红底）转成符合 docs/art-spec.md 的像素素材。

用法：
  python art-src/tools/pixelize.py            处理 JOBS 中的全部素材
  python art-src/tools/pixelize.py well sign  只处理指定素材

流程：按背景色抠图 → 裁边 → 每格取主色缩小 → 映射到总色板 → 清理碎片 → 验收。
"""
import sys
from collections import deque
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "art-src" / "source"
OUT = ROOT / "assets" / "world"

PALETTE = {
    "dark": ["#1b2320", "#2c3d2a", "#38483b"],
    "grass": ["#3f5a34", "#56753f", "#78913f", "#9dac5c"],
    "path": ["#6b5238", "#94744b", "#b9965f", "#d8bb82"],
    "forest": ["#22352a", "#33503a", "#4c6b48", "#6d8658"],
    "cave": ["#1c2229", "#2d3640", "#475360", "#6c7a86"],
    "wood": ["#3a261b", "#5e3f2a", "#87603c", "#b08a58"],
    "red": ["#4a1f1b", "#7a2e26", "#a8453a"],
    "fire": ["#8a3a1a", "#d9702a", "#f4b04a", "#ffe6a0"],
    "poison": ["#2f2145", "#573a7d", "#8a5fb5", "#c39be0"],
    "mist": ["#5d7567", "#97afa0", "#c5dcd9", "#e1ebe4"],
    "skin": ["#9a5a38", "#d9965f", "#f3bd8a"],
    "teal": ["#12383a", "#1f5a56", "#2f7d72", "#58a394"],
    "ink": ["#14161a", "#2a2c33", "#43464f"],
    "gold": ["#8a6a2c", "#d0a24a"],
    "cream": ["#cfc6b4", "#f4eddc"],
    "plaster": ["#c9ad80", "#e6d0a2"],
    "stone": ["#5b5a56", "#85827a", "#aca79b"],
    "roof": ["#2a2a2e", "#3f3e42", "#5a5757"],
    "pink": ["#b5566e", "#eaa0b0"],
    "rouge": ["#8f2f45", "#c9506a"],
    "blue": ["#1e2a4a", "#35508a", "#6fa3cf"],
}

# 名称: (源图, 输出, 画框宽, 画框高, 实体高, 底部留白, 最大颜色数, 可用色组)
JOBS = {
    "house-a": ("house-a.jpg", "buildings/house-a.png", 104, 88, None, 2, 20,
                "ink roof wood plaster stone cream"),
    "temple": ("building-temple.jpg", "buildings/temple.png", 104, 88, None, 2, 24, "ink blue cave red wood plaster stone gold"),
    "inn": ("building-inn.jpg", "buildings/inn.png", 104, 88, None, 2, 24, "ink roof wood stone fire red blue"),
    "chief-house": ("building-chief.jpg", "buildings/chief-house.png", 112, 88, None, 2, 20, "ink roof wood plaster stone cream"),
    "cottage": ("building-cottage.jpg", "buildings/cottage.png", 80, 80, None, 2, 22, "ink wood path plaster stone gold rouge"),
    "cottage-wide": ("building-cottage.jpg", "buildings/cottage-wide.png", 104, 88, None, 2, 22, "ink wood path plaster stone gold rouge"),
    "stall-goods": ("building-stall-goods.jpg", "buildings/stall-goods.png", 56, 56, None, 2, 22, "ink wood blue cream grass plaster fire"),
    "stall-pawn": ("building-stall-pawn.jpg", "buildings/stall-pawn.png", 56, 72, None, 2, 22, "ink roof wood stone red gold"),
    "firewood": ("decor-firewood.jpg", "objects/firewood.png", 32, 32, 28, 2, 14, "ink wood path stone"),
    "laundry": ("decor-laundry.jpg", "objects/laundry.png", 48, 40, None, 2, 16, "ink path blue cream red"),
    "lantern": ("decor-lantern.jpg", "objects/lantern.png", 24, 56, 50, 2, 16, "ink wood stone red fire"),
    "bush": ("decor-bush.jpg", "objects/bush.png", 32, 24, 20, 2, 12, "dark grass pink"),
    "pine": ("pine.jpg", "objects/pine.png", 48, 64, 62, 1, 16, "dark grass forest wood"),
    "well": ("well.jpg", "objects/well.png", 40, 40, 38, 1, 16, "ink cave stone wood path mist"),
    "sign": ("sign.jpg", "objects/sign.png", 24, 32, 30, 1, 12, "wood path"),
    "chest-closed": ("chest-closed.jpg", "objects/chest-closed.png", 24, 24, None, 1, 12, "ink wood gold"),
    "chest-open": ("chest-open.jpg", "objects/chest-open.png", 24, 24, None, 1, 12, "ink wood gold"),
    "hero-front": ("hero-front.jpg", "actors/hero-front.png", 32, 40, 36, 2, 24, "ink teal gold cream skin"),
    "hero-back": ("hero-back.jpg", "actors/hero-back.png", 32, 40, 36, 2, 24, "ink teal gold cream skin"),
    "hero-side": ("hero-side.jpg", "actors/hero-side.png", 32, 40, 36, 2, 24, "ink teal gold cream skin"),
    "pot": ("pot.jpg", "objects/pot.png", 24, 32, 26, 2, 14, "wood fire grass dark cream"),
    "pot-empty": ("pot-empty.jpg", "objects/pot-empty.png", 24, 32, 18, 2, 12, "wood fire dark"),
    "old-tree": ("old-tree.jpg", "objects/old-tree.png", 48, 64, 62, 1, 16, "dark forest wood stone"),
    "hollow-tree": ("hollow-tree.jpg", "objects/hollow-tree.png", 48, 64, None, 1, 16, "dark grass forest wood ink"),
    "torch": ("torch.jpg", "objects/torch.png", 24, 40, 38, 2, 14, "ink cave fire stone"),
    "crystal": ("crystal.jpg", "objects/crystal.png", 32, 32, 29, 2, 14, "ink cave blue mist"),
    "bones": ("bones.jpg", "objects/bones.png", 24, 24, None, 3, 10, "ink stone cream path"),
    "roots": ("roots.jpg", "objects/roots.png", 32, 24, None, 2, 12, "ink wood grass"),
    "mushrooms": ("mushrooms.jpg", "objects/mushrooms.png", 24, 24, 20, 2, 12, "ink poison grass wood stone cream"),
    "snake-cave": ("snake-cave.jpg", "objects/snake-cave.png", 128, 104, None, 1, 16, "ink cave stone forest grass"),
    "cage": ("cage.jpg", "objects/cage.png", 40, 48, None, 1, 10, "ink stone wood"),
    "altar": ("altar.jpg", "objects/altar.png", 72, 56, None, 2, 14, "cave stone teal mist"),
    "sword-spot": ("sword-spot.jpg", "objects/sword-spot.png", 24, 32, 28, 1, 14, "ink wood gold grass mist blue"),
    "xiaoyue-front": ("xiaoyue-front.jpg", "actors/xiaoyue-front.png", 32, 40, 35, 2, 24, "ink pink rouge cream skin gold"),
    "xiaoyue-side": ("xiaoyue-side.jpg", "actors/xiaoyue-side.png", 32, 40, 35, 2, 24, "ink pink rouge cream skin gold"),
    "xiaoyue-back": ("xiaoyue-back.jpg", "actors/xiaoyue-back.png", 32, 40, 35, 2, 24, "ink pink rouge cream skin gold"),
    "npc-master": ("master.jpg", "actors/npc-master.png", 32, 40, 36, 2, 20, "ink cream skin blue mist wood"),
    "npc-medicine": ("medicine.jpg", "actors/npc-medicine.png", 32, 40, 34, 2, 20, "poison cream skin wood grass"),
    "npc-grandma": ("grandma.jpg", "actors/npc-grandma.png", 32, 40, 33, 2, 20, "ink stone roof skin wood cream path"),
    "npc-chief": ("chief.jpg", "actors/npc-chief.png", 32, 40, 36, 2, 20, "ink gold wood cream skin"),
    "npc-child": ("child.jpg", "actors/npc-child.png", 32, 40, 27, 2, 20, "ink fire cream skin wood"),
    "npc-wangshen": ("wangshen.jpg", "actors/npc-wangshen.png", 32, 40, 35, 2, 20, "ink red skin wood dark cream"),
    "npc-waiter": ("waiter.jpg", "actors/npc-waiter.png", 32, 40, 35, 2, 20, "ink forest mist gold cream skin"),
    "npc-auntie": ("auntie.jpg", "actors/npc-auntie.png", 32, 40, 35, 2, 20, "ink rouge cream skin fire wood"),
    "npc-farmer": ("farmer.jpg", "actors/npc-farmer.png", 32, 40, 35, 2, 20, "ink grass wood skin path stone"),
    "npc-merchant": ("merchant.jpg", "actors/npc-merchant.png", 32, 40, 36, 2, 20, "ink blue skin wood gold"),
    "npc-pawn": ("pawn.jpg", "actors/npc-pawn.png", 32, 40, 35, 2, 20, "ink wood skin cream stone gold"),
    "npc-girl": ("girl.jpg", "actors/npc-girl.png", 32, 40, 34, 2, 20, "ink gold fire cream skin wood"),
    "enemy-light": ("light-beast.jpg", "actors/enemy-light.png", 32, 40, None, 2, 20, "ink blue fire cream mist"),
    "enemy-rat": ("cave-rat.jpg", "actors/enemy-rat.png", 32, 40, None, 2, 16, "ink stone skin red pink cream"),
    "enemy-snakeling": ("small-snake.jpg", "actors/enemy-snakeling.png", 32, 40, None, 2, 18, "dark grass poison wood"),
    "boss-guardian": ("guardian.jpg", "actors/boss-guardian.png", 48, 56, 54, 2, 24, "ink stone gold fire"),
    "boss-snake": ("snake-boss.jpg", "actors/boss-snake.png", 48, 56, None, 2, 26, "ink teal forest poison gold cream"),
    "battle-bee": ("battle-bee.jpg", "../battle/enemy-bee.png", 96, 96, 72, 2, 24, "ink gold fire cream mist red wood stone"),
    "battle-wolf": ("battle-wolf.jpg", "../battle/enemy-wolf.png", 96, 96, 60, 2, 24, "ink stone roof cream fire red"),
    "battle-bandit": ("battle-bandit.jpg", "../battle/enemy-bandit.png", 96, 96, 80, 2, 24, "ink wood skin red stone cream"),
    "battle-rat": ("cave-rat.jpg", "../battle/enemy-caveRat.png", 96, 96, 62, 2, 24, "ink stone skin red pink cream"),
    "battle-snakeling": ("small-snake.jpg", "../battle/enemy-smallSnake.png", 96, 96, 80, 2, 24, "dark grass poison wood"),
    "battle-light": ("light-beast.jpg", "../battle/enemy-lightBeast.png", 96, 96, 82, 2, 24, "ink blue fire cream mist gold"),
    "battle-guardian": ("guardian.jpg", "../battle/enemy-guardian.png", 128, 128, 120, 2, 32, "ink stone gold fire"),
    "battle-snake": ("snake-boss.jpg", "../battle/enemy-snake.png", 128, 128, 124, 2, 32, "ink teal forest poison gold cream"),
    "battle-altar": ("altar.jpg", "../battle/altar.png", 168, 112, None, 1, 16, "cave stone teal mist"),
}


def hex_rgb(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def to_lab(rgb):
    c = np.asarray(rgb, float) / 255
    c = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
    xyz = c @ np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]]).T
    xyz = xyz / np.array([.95047, 1, 1.08883])
    f = np.where(xyz > .008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def components(mask):
    seen = np.zeros_like(mask)
    h, w = mask.shape
    for sy, sx in zip(*np.nonzero(mask)):
        if seen[sy, sx]:
            continue
        comp, queue = [], deque([(sy, sx)])
        seen[sy, sx] = True
        while queue:
            y, x = queue.popleft()
            comp.append((y, x))
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    v, u = y + dy, x + dx
                    if 0 <= v < h and 0 <= u < w and mask[v, u] and not seen[v, u]:
                        seen[v, u] = True
                        queue.append((v, u))
        yield comp


def pixelize(name):
    src, out, fw, fh, body_h, foot, max_colors, groups = JOBS[name]
    rgb = np.array(Image.open(SRC / src).convert("RGB"))
    border = np.concatenate([rgb[:12].reshape(-1, 3), rgb[-12:].reshape(-1, 3),
                             rgb[:, :12].reshape(-1, 3), rgb[:, -12:].reshape(-1, 3)])
    lab = to_lab(rgb)
    solid = np.linalg.norm(lab - to_lab(np.median(border, 0)), axis=-1) > 38
    rows, cols = np.nonzero(solid.mean(1) > .004)[0], np.nonzero(solid.mean(0) > .004)[0]
    y0, y1, x0, x1 = rows[0], rows[-1] + 1, cols[0], cols[-1] + 1
    lab, solid = lab[y0:y1, x0:x1], solid[y0:y1, x0:x1]
    sh, sw = solid.shape

    if body_h is None:
        th = min(fh - foot, round(fw * sh / sw))
    else:
        th = body_h
    tw = round(th * sw / sh)
    if tw > fw:
        tw, th = fw, round(fw * sh / sw)

    pal = np.array([hex_rgb(c) for g in groups.split() for c in PALETTE[g]])
    pal_lab = to_lab(pal)

    def quantize(pool):
        index = np.full((th, tw), -1)
        ys, xs = np.linspace(0, sh, th + 1), np.linspace(0, sw, tw + 1)
        for j in range(th):
            for i in range(tw):
                # 只取格子中部，避开源图像素之间被 JPEG 弄脏的边界
                a, b, c, d = ys[j], ys[j + 1], xs[i], xs[i + 1]
                my, mx = (b - a) * .12, (d - c) * .12
                cell = np.s_[int(a + my):max(int(a + my) + 1, int(b - my)),
                             int(c + mx):max(int(c + mx) + 1, int(d - mx))]
                keep = solid[cell]
                if keep.mean() < .5:
                    continue
                px = lab[cell][keep]
                dist = np.linalg.norm(px[:, None] - pal_lab[pool][None], axis=-1)
                index[j, i] = pool[np.bincount(dist.argmin(1), minlength=len(pool)).argmax()]
        return index

    pool = np.arange(len(pal))
    index = quantize(pool)
    used, count = np.unique(index[index >= 0], return_counts=True)
    if len(used) > max_colors:
        index = quantize(used[np.argsort(-count)[:max_colors]])

    for comp in components(index >= 0):
        if len(comp) < 6:
            for p in comp:
                index[p] = -1

    frame = np.zeros((fh, fw, 4), np.uint8)
    ox, oy = (fw - tw) // 2, fh - foot - th
    ys, xs = np.nonzero(index >= 0)
    frame[ys + oy, xs + ox, :3] = pal[index[ys, xs]]
    frame[ys + oy, xs + ox, 3] = 255
    path = OUT / out
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(frame).save(path, optimize=True)
    check(name, frame, fw, fh, max_colors)


def check(name, frame, fw, fh, max_colors):
    a = frame[..., 3]
    colors = len(np.unique(frame[a > 0][:, :3], axis=0))
    parts = len(list(components(a > 0)))
    ok = frame.shape[:2] == (fh, fw) and set(np.unique(a)) <= {0, 255} and colors <= max_colors and parts == 1
    print(f"{'通过' if ok else '失败'}  {name:14} {fw}x{fh}  颜色 {colors}/{max_colors}  连通块 {parts}")


if __name__ == "__main__":
    for job in sys.argv[1:] or JOBS:
        pixelize(job)
