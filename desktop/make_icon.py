"""生成应用图标 desktop/app_icon.ico（多尺寸 16/32/48/64/128/256）

设计：深青绿圆角方底 + 白色账本横线 + 浅青绿上升趋势线 + 铜金书签。
纯 Pillow 绘制，无外部依赖，可重复运行。
"""
from PIL import Image, ImageDraw


def rounded_rect(draw, box, radius, fill):
    draw.rounded_rectangle(box, radius=radius, fill=fill)


def make_icon(size: int) -> Image.Image:
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    m = max(1, size // 16)
    # 圆角方底（深青绿 #245B54）
    rounded_rect(d, [m, m, size - m, size - m], size // 6, (36, 91, 84, 255))
    # 账本横线（白色，略带透明）
    lines = 3
    top = int(size * 0.34)
    bottom = int(size * 0.70)
    left = int(size * 0.26)
    right = int(size * 0.74)
    gap = (bottom - top) / (lines + 1)
    for i in range(1, lines + 1):
        y = int(top + gap * i)
        d.line([(left, y), (right, y)], fill=(255, 255, 255, 230), width=max(1, size // 28))
    # 上升趋势线（浅青绿 #74B7A8）
    d.line(
        [(int(size * 0.30), int(size * 0.66)), (int(size * 0.46), int(size * 0.50)),
         (int(size * 0.60), int(size * 0.58)), (int(size * 0.74), int(size * 0.36))],
        fill=(116, 183, 168, 255), width=max(2, size // 18), joint="curve",
    )
    # 铜金书签（#A66F2B）右侧竖条
    bx = int(size * 0.70)
    bw = max(2, size // 9)
    d.rectangle([bx, int(size * 0.20), bx + bw, int(size * 0.78)], fill=(166, 111, 43, 255))
    return img


def main() -> None:
    import os
    sizes = [16, 32, 48, 64, 128, 256]
    # 注意：必须从最大尺寸的图保存——Pillow 的 ICO 编码会把 sizes 钳制到
    # 不超过基图尺寸；若从 16px 图保存，产物只含 16x16 一个尺寸。
    base = make_icon(256)
    out = os.path.join(os.path.dirname(__file__), "app_icon.ico")
    base.save(out, sizes=[(s, s) for s in sizes], format="ICO")
    print("wrote", out)


if __name__ == "__main__":
    main()
