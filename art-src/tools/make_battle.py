"""生成战斗素材：人物图条（按武器换剑刃颜色）与背景。

用法：python art-src/tools/make_battle.py

输出到 assets/battle/：
  hero.png       4 列（待机、出剑、施法、倒地）× 3 行（木剑、钨龙剑、镇魔剑），每格 96×64，脚底中心在 x=40
  xiaoyue.png    3 列（待机、出剑、倒地）
  bg-*.png       480×270，地平线约在一半高度。背景有天光渐变，单独取 96 色，不套总色板
"""
import numpy as np
from PIL import Image

from pixelize import JOBS, OUT, PALETTE, SRC, ROOT, components, hex_rgb, pixelize

FW, FH, AX = 96, 64, 40
DEST = ROOT / "assets" / "battle"
TMP = ROOT / "art-src" / ".tmp"
HERO = [("idle", 56), ("attack", 50), ("cast", 58), ("down", 46)]
MOON = [("idle", 56), ("attack", 48), ("down", 45)]
BLADES = [[("wood", 1), ("wood", 2), ("wood", 3), ("path", 3)],
          [("blue", 1), ("blue", 2), ("mist", 2), ("mist", 3)],
          [("gold", 0), ("gold", 1), ("fire", 2), ("fire", 3)]]


def frame(who, pose, height, groups):
    name = f"battle-{who}-{pose}"
    JOBS[name] = (f"{name}.jpg", f"../../art-src/.tmp/{name}.png", FW, FH, height, 2, 24, groups)
    pixelize(name)
    a = np.array(Image.open(TMP / f"{name}.png"))
    feet = np.nonzero(a[FH - 6:FH - 2, :, 3].any(0))[0]
    dx = AX - round((feet[0] + feet[-1]) / 2)
    cols = np.nonzero(a[..., 3].any(0))[0]
    assert cols[0] + dx >= 0 and cols[-1] + dx < FW, name
    return np.roll(a, dx, 1)


def blade(a, colors):
    """只给最大的一块剑刃色换色，衣领和鞋底不受影响。"""
    mist = [tuple(hex_rgb(c)) for c in PALETTE["mist"]]
    mask = np.zeros(a.shape[:2], bool)
    for m in mist:
        mask |= (a[..., :3] == m).all(-1) & (a[..., 3] > 0)
    part = max(components(mask), key=len)
    out = a.copy()
    for y, x in part:
        out[y, x, :3] = hex_rgb(PALETTE[colors[mist.index(tuple(a[y, x, :3]))][0]][colors[mist.index(tuple(a[y, x, :3]))][1]])
    return out


def save(rows, name):
    im = Image.fromarray(np.concatenate([np.concatenate(r, 1) for r in rows], 0))
    im.save(DEST / name, optimize=True)
    print("输出", name, im.size)


def background(name, gamma):
    """gamma 小于 1 时提亮暗部，深色衣服站在洞里和林中才看得清。
    取色用 MAXCOVERAGE：默认的中位切分会丢掉面积小但鲜艳的颜色，火光和毒光会变灰。"""
    im = Image.open(SRC / f"{name}.jpg").convert("RGB")
    h = round(im.width * 270 / 480)
    top = (im.height - h) // 2
    im = im.crop((0, top, im.width, top + h)).resize((480, 270), Image.BOX)
    im = im.point([round(255 * (v / 255) ** gamma) for v in range(256)] * 3)
    im.quantize(96, Image.MAXCOVERAGE, kmeans=4, dither=Image.NONE).save(DEST / f"{name}.png", optimize=True)
    print("输出", name)


if __name__ == "__main__":
    DEST.mkdir(parents=True, exist_ok=True)
    TMP.mkdir(exist_ok=True)
    hero = [frame("hero", p, h, "ink teal gold cream skin mist") for p, h in HERO]
    save([[blade(f, b) for f in hero] for b in BLADES], "hero.png")
    save([[frame("xiaoyue", p, h, "ink pink rouge cream skin gold stone") for p, h in MOON]], "xiaoyue.png")
    for bg, gamma in (("bg-village", 1), ("bg-cave", .74), ("bg-forest", .7), ("bg-altar", .85), ("bg-lair", .78)):
        background(bg, gamma)
    for f in TMP.glob("*"):
        f.unlink()
    TMP.rmdir()