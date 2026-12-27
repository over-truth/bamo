"""按 index.html 实际用字裁剪字体，输出到 assets/fonts/。改过剧情或界面文字后重新运行。

用法：python art-src/tools/build_fonts.py <NotoSerifSC 可变字体.ttf> <MaShanZheng-Regular.ttf>
依赖：pip install fonttools brotli
字体来源：https://github.com/google/fonts 的 ofl/notoserifsc 与 ofl/mashanzheng（均为 SIL OFL 1.1）
"""
import sys
from pathlib import Path

from fontTools.subset import Options, Subsetter
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "fonts"


def build(src, name, chars, weights=None):
    font = TTFont(src)
    options = Options()
    options.flavor = "woff2"
    options.layout_features = ["kern", "tnum", "locl", "vert", "vrt2"]
    subsetter = Subsetter(options)
    subsetter.populate(unicodes=chars)
    subsetter.subset(font)
    if weights:
        font = instantiateVariableFont(font, {"wght": weights})
    font.flavor = "woff2"
    OUT.mkdir(parents=True, exist_ok=True)
    font.save(OUT / name)
    missing = "".join(chr(c) for c in sorted(chars - set(TTFont(OUT / name).getBestCmap())))
    print(f"{name}  {(OUT / name).stat().st_size / 1024:.0f} KB  缺字：{missing or '无'}")


if __name__ == "__main__":
    text = (ROOT / "index.html").read_text(encoding="utf-8")
    used = {ord(c) for c in text if c >= " "} | set(range(0x20, 0x7F))
    build(sys.argv[1], "noto-serif-sc.woff2", used, (400, 700))
    build(sys.argv[2], "ma-shan-zheng.woff2", {c for c in used if 0x4E00 <= c <= 0x9FFF})
