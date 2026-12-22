"""Tao ban ve DXF mau (don vi mm) de thu phan nhap ban ve: uv run python -m scripts.make_dxf"""
from pathlib import Path

import ezdxf

OUT = Path(__file__).parents[2] / "frontend" / "public" / "khan-dai-mau.dxf"
ROWS, ROW_DEPTH = 9, 800
AISLES = [(3600, 1200, 6, 6), (10900, 1500, 6, 6), (19200, 1500, 6, 6), (26500, 1200, 6, 6)]  # tam, rong, ghe trai, ghe phai
DOORS = [(3600, 1200), (11500, 1800), (18600, 1800), (26500, 1200)]  # tam, rong
WIDTH, DEPTH = 30100, 6000
COLUMNS = [(7500, -3300), (15050, -3300), (22600, -3300)]


def main() -> None:
    doc = ezdxf.new("R2010", setup=True)
    doc.header["$INSUNITS"] = 4
    for name, color in [("HANH_LANG", 8), ("LOI_DI", 3), ("GHE", 5), ("CUA", 1), ("VAT_CAN", 6), ("GHI_CHU", 7)]:
        doc.layers.add(name, color=color)
    seat = doc.blocks.new("GHE_450")
    seat.add_lwpolyline([(-225, -200), (225, -200), (225, 200), (-225, 200)], close=True)
    seat.add_line((-225, 140), (225, 140))
    msp = doc.modelspace()

    def rect(x0, y0, x1, y1, layer):
        msp.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True, dxfattribs={"layer": layer})

    def text(value, x, y, size=350):
        msp.add_text(value, height=size, dxfattribs={"layer": "GHI_CHU"}).set_placement((x, y))

    rect(0, -DEPTH, WIDTH, 0, "HANH_LANG")
    for n, (cx, w, left, right) in enumerate(AISLES, 1):
        rect(cx - w / 2, 0, cx + w / 2, ROWS * ROW_DEPTH, "LOI_DI")
        text(f"Loi di {n}", cx - 700, ROWS * ROW_DEPTH + 250)
        for r in range(ROWS):
            y = r * ROW_DEPTH + 425
            for s in range(left):
                msp.add_blockref("GHE_450", (cx - w / 2 - 250 - 500 * s, y), dxfattribs={"layer": "GHE"})
            for s in range(right):
                msp.add_blockref("GHE_450", (cx + w / 2 + 250 + 500 * s, y), dxfattribs={"layer": "GHE"})
    for n, (cx, w) in enumerate(DOORS, 1):
        rect(cx - w / 2, -DEPTH - 200, cx + w / 2, -DEPTH, "CUA")
        text(f"Cua {n} - {w} mm", cx - 1300, -DEPTH - 800)
    for x, y in COLUMNS:
        rect(x - 300, y - 300, x + 300, y + 300, "VAT_CAN")
    text("KHAN DAI MAU - ban ve gia dinh, don vi mm", 0, ROWS * ROW_DEPTH + 1300, 500)
    doc.saveas(OUT)
    print(OUT, len(msp.query('INSERT[layer=="GHE"]')), "ghe")


if __name__ == "__main__":
    main()
