"""水墨层素材：立绘、头像、物品图标、标题图。

用法：python art-src/tools/make_ink.py [portraits|icons|title ...]，不带参数时全部重做。

源图是纯色底。先拟合背景色（四边略有明暗变化），只抠掉与画面边缘连通的背景，
再在边界附近按颜色差算半透明，并把背景色从半透明像素里减掉，深浅面板上都不留灰边。
"""
import io
import sys
from collections import deque

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from pixelize import ROOT, SRC

OUT = ROOT / "assets"
PW, PH = 576, 768

# 名称: (是否左右翻转, 放大倍数, 取景中心 x 占原图宽度的比例, 顶部起点 y 占原图高度的比例)
# 倍数用来把各人的头统一到差不多大；主角和小月朝右，其余朝左
PORTRAITS = {
    "hero": (False, 1.0, .5, 0),
    "xiaoyue": (False, 1.2, .48, .02),
    "hero-fierce": (False, 1.0, .5, 0),   # 表情与各自的常态同一取景，切换时人不会跳
    "hero-smile": (False, 1.0, .5, 0),
    "xiaoyue-pout": (False, 1.2, .48, .02),
    "xiaoyue-smile": (False, 1.2, .48, .02),
    "master": (False, 1.18, .5, .05),
    "medicine": (True, 1.12, .52, .05),
    "grandma": (True, 1.1, .5, .08),
    "girl": (False, 1.06, .5, .07),
    "chief": (False, 1.04, .5, .04),
    "merchant": (False, 1.14, .53, .05),
    "pawn": (True, 1.04, .5, .04),
    "wangshen": (False, 1.12, .5, .06),
    "auntie": (True, 1.16, .5, .05),
    "waiter": (False, 1.0, .5, .04),
    "farmer": (False, 1.06, .52, .06),
    "child": (True, .86, .5, -.163),
    "guardian": (True, 1.0, .5, .01),
    "snake": (False, 1.0, .5, 0),
}
AVATARS = {"hero": (.33, .05, .42), "xiaoyue": (.33, .03, .42)}   # 从成品立绘上裁：左、上、边长（占宽度）
ICONS = ["woodSword", "tungLong", "zhenmo", "cloth", "bronze", "silk", "qingyin", "huitan",
         "feihuang", "lingzhi", "zhuxian", "jincan"]
TRANSPOSE = {"tungLong"}   # 剑尖统一朝右上；沿主对角线翻，左上受光不变


def fit_background(a):
    """用四边像素拟合一次平面，反复剔除偏离大的点（衣摆会碰到画面边缘）。"""
    h, w, _ = a.shape
    y, x = np.mgrid[0:h, 0:w]
    edge = np.zeros((h, w), bool)
    m = max(6, w // 60)
    edge[:m] = edge[:, :m] = edge[:, -m:] = True
    basis = np.stack([np.ones_like(x), x / w, y / h, (x / w) ** 2, (y / h) ** 2], -1).astype(np.float32)
    B, C = basis[edge], a[edge]
    keep = np.abs(C - np.median(C[: w * m], 0)).max(-1) < 40
    for _ in range(4):
        k, *_ = np.linalg.lstsq(B[keep], C[keep], rcond=None)
        keep = np.abs(C - B @ k).max(-1) < 14
    return basis @ k


def flood(mask):
    """mask 中与四边连通的部分。"""
    h, w = mask.shape
    seen = np.zeros_like(mask)
    q = deque()
    for x in range(w):
        q.extend(((0, x), (h - 1, x)))
    for y in range(h):
        q.extend(((y, 0), (y, w - 1)))
    while q:
        y, x = q.popleft()
        if 0 <= y < h and 0 <= x < w and mask[y, x] and not seen[y, x]:
            seen[y, x] = True
            q.extend(((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)))
    return seen


def matte(path, lo=7, hi=46, holes=True):
    a = np.asarray(Image.open(path).convert("RGB")).astype(np.float32)
    bg = fit_background(a)
    d = np.sqrt(((a - bg) ** 2).sum(-1))
    d = np.asarray(Image.fromarray(np.clip(d, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.8))).astype(np.float32)
    out = flood(d < 15)
    if holes:   # 臂弯、剑环里透出来的背景：颜色几乎等于背景的整块
        core = Image.fromarray(((d < 9) * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(9)).filter(ImageFilter.MaxFilter(11))
        out |= (np.asarray(core) > 0) & (d < 15)
    near = np.asarray(Image.fromarray((out * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))) > 0
    soft = np.clip((d - lo) / (hi - lo), 0, 1)
    alpha = np.where(near, soft, 1.0)
    alpha[out & (d < lo + 2)] = 0
    k = np.maximum(alpha, .08)[..., None]
    rgb = np.clip((a - (1 - k) * bg) / k, 0, 255)
    return Image.fromarray(np.dstack([rgb, alpha * 255]).astype(np.uint8))


def fade(im):
    """底部和两侧化开，被画面截断的衣摆不留直边。"""
    a = np.asarray(im).copy()
    h, w = a.shape[:2]
    y, x = np.arange(h)[:, None] / h, np.arange(w)[None] / w
    f = np.clip((1 - y) / .16, 0, 1) * np.clip(np.minimum(x, 1 - x) / .07, 0, 1)
    a[..., 3] = (a[..., 3] * f).astype(np.uint8)
    return Image.fromarray(a)


def portraits():
    dest = OUT / "portraits"
    dest.mkdir(parents=True, exist_ok=True)
    for name, (flip, zoom, cx, top) in PORTRAITS.items():
        im = matte(SRC / f"portrait-{name}.jpg")
        if flip:
            im = im.transpose(Image.FLIP_LEFT_RIGHT)
            cx = 1 - cx
        w, h = im.size
        cw = w / zoom
        ch = cw * PH / PW
        x0, y0 = cx * w - cw / 2, top * h
        im = fade(im.crop((round(x0), round(y0), round(x0 + cw), round(y0 + ch))).resize((PW, PH), Image.LANCZOS))
        im.save(dest / f"{name}.webp", quality=84, method=6)
        if name in AVATARS:
            l, t, s = (round(v * PW) for v in AVATARS[name])
            im.crop((l, t, l + s, t + s)).resize((96, 96), Image.LANCZOS).save(dest / f"{name}-face.webp", quality=88, method=6)
        print("立绘", name, (dest / f"{name}.webp").stat().st_size // 1024, "KB")


def icons():
    dest = OUT / "items"
    dest.mkdir(parents=True, exist_ok=True)
    for name in ICONS:
        im = matte(SRC / f"icon-{name}.jpg", lo=12, hi=48)
        if name in TRANSPOSE:
            im = im.transpose(Image.TRANSPOSE)
        box = Image.fromarray(((np.asarray(im)[..., 3] > 90) * 255).astype(np.uint8)).getbbox()
        im = im.crop(box)
        s = 116 / max(im.size)
        im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
        cv = Image.new("RGBA", (128, 128))
        cv.paste(im, ((128 - im.width) // 2, (128 - im.height) // 2))
        cv.save(dest / f"{name}.webp", quality=88, method=6)
    print("图标", len(ICONS))


def title():
    dest = OUT / "title"
    dest.mkdir(parents=True, exist_ok=True)
    im = Image.open(SRC / "title-wide.jpg").convert("RGB")
    if im.width > 1920:
        im = im.resize((1920, round(im.height * 1920 / im.width)), Image.LANCZOS)
    im.save(dest / "keyart.webp", quality=84, method=6)
    Image.open(SRC / "ending-wide.jpg").convert("RGB").save(dest / "ending.webp", quality=84, method=6)
    # 网站图标：朱砂底、书法「拔」字
    from fontTools.ttLib import TTFont
    font = TTFont(OUT / "fonts" / "ma-shan-zheng.woff2")
    font.flavor = None
    buf = io.BytesIO()
    font.save(buf)
    for size in (32, 180):
        ic = Image.new("RGB", (720, 720), "#a8322a")
        buf.seek(0)
        ImageDraw.Draw(ic).text((360, 360), "拔", font=ImageFont.truetype(buf, 620), fill="#efe6d2", anchor="mm")
        ic.resize((size, size), Image.LANCZOS).save(dest / f"icon-{size}.png", optimize=True)
    print("标题", im.size, (dest / "keyart.webp").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    for job in sys.argv[1:] or ["portraits", "icons", "title"]:
        {"portraits": portraits, "icons": icons, "title": title}[job]()
