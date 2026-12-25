"""LHF · 2026-12-25 · 构建阶段绘制拾光的多尺寸桌面图标。"""
from pathlib import Path
from PIL import Image, ImageDraw


def make_icon():
    icon = Image.new("RGBA", (256, 256))
    draw = ImageDraw.Draw(icon)
    draw.rounded_rectangle((4, 4, 251, 251), radius=60, fill="#076d60")
    draw.rounded_rectangle((40, 64, 198, 203), radius=27, fill="#65c8aa")
    draw.rounded_rectangle((55, 47, 215, 186), radius=27, fill="#f5fcf4")
    draw.ellipse((79, 71, 126, 118), fill="#e5ae56")
    draw.polygon([(66, 163), (103, 126), (127, 149), (162, 104), (204, 156), (204, 174), (66, 174)],
                 fill="#20a587")
    draw.ellipse((140, 138, 231, 229), fill="#114e49", outline="white", width=7)
    draw.polygon([(174, 163), (174, 204), (206, 184)], fill="#ffffff")
    icon.save(Path(__file__).with_name("liveshelf.ico"), sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])


if __name__ == "__main__":
    make_icon()
