import io

import ezdxf
import pytest

from scripts import make_dxf
from evac.layout.drawing import DrawingError, build_drawing, convert, guess, read
from evac.simulate import run
from evac.layout.stand import StandSpec, build_stand


def draw(spec=StandSpec(rows=3, aisles=2, seats_per_side=3, doors=2), scale=1000.0, units=4, turn=0, skip=()):
    """Ve lai mot khan dai dung tu kich thuoc, de so voi mat bang goc."""
    stand = build_stand(spec)
    doc = ezdxf.new()
    doc.header["$INSUNITS"] = units
    msp = doc.modelspace()

    def at(x, y):
        for _ in range(turn):
            x, y = -y, x
        return x * scale + 5000, y * scale - 700

    def rect(x0, y0, x1, y1, layer):
        if layer not in skip:
            msp.add_lwpolyline([at(x0, y0), at(x1, y0), at(x1, y1), at(x0, y1)], close=True, dxfattribs={"layer": layer})

    rect(0, -stand.depth, stand.width, 0, "Hành lang")
    for a in stand.aisles:
        rect(*a.bounds, "Lối đi")
    for e in stand.exits.values():
        x0, _, x1, _ = e.bounds
        rect(x0, -stand.depth - 0.2, x1, -stand.depth, "Cửa")
    for x, y in stand.seats:
        msp.add_point(at(x, y), dxfattribs={"layer": "Ghế"})
    out = io.StringIO()
    doc.write(out)
    return stand, out.getvalue().encode()


@pytest.mark.parametrize("turn", range(4))
def test_drawing_gives_same_stand_as_numbers(turn):
    stand, data = draw(turn=turn)
    layers, unit = read(data)
    built = build_drawing(convert(layers, guess(layers), unit))
    assert unit == "mm" and len(built.seats) == len(stand.seats)
    assert built.walkable.symmetric_difference(stand.walkable).area < 0.1
    assert list(built.exits) == list(stand.exits)


def test_sample_file_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(make_dxf, "OUT", tmp_path / "a.dxf")
    make_dxf.main()
    layers, unit = read((tmp_path / "a.dxf").read_bytes())
    stand = build_drawing(convert(layers, guess(layers), unit))
    assert len(stand.seats) == 432 and len(stand.exits) == 4 and len(stand.walkable.interiors) >= 3
    result = run(stand, ["2", "3", "4"], tmp_path / "a.sqlite", people=40)
    assert result.remaining == 0


def test_clear_errors():
    _, data = draw(skip=("Cửa",))
    layers, unit = read(data)
    with pytest.raises(DrawingError, match="cửa"):
        convert(layers, guess(layers), unit)
    _, data = draw()
    layers, _ = read(data)
    with pytest.raises(DrawingError, match="đơn vị"):
        convert(layers, guess(layers), "m")
    with pytest.raises(DrawingError, match="DWG"):
        read(b"AC1032" + bytes(50))
    with pytest.raises(DrawingError, match="Không đọc được"):
        read(b"khong phai dxf")


def test_rejects_overlapping_seats():
    _, data = draw()
    layers, unit = read(data)
    d = convert(layers, guess(layers), unit)
    x, y = d["seats"][0]
    with pytest.raises(DrawingError, match="sát nhau"):
        build_drawing(d | {"seats": d["seats"] + [(x + 0.2, y)]})


def test_rejects_blocked_seats():
    _, data = draw()
    layers, unit = read(data)
    d = convert(layers, guess(layers), unit)
    wall = [(-1, -3), (50, -3), (50, -2), (-1, -2)]
    with pytest.raises(DrawingError):
        build_drawing(d | {"obstacles": [wall]})
