"""Hàng ghế có nối từ khối này sang khối kia không.

Khán đài có hầm riêng thì muốn đổi lối phải đi ngang hàng ghế. Nhưng có khán đài giữa hai khối là khoảng trống hoặc lan can: không đi
ngang được. Khi đó người của khối có lối ra bị đóng phải xuống hầm của mình rồi đi dọc hành lang sang cửa khác. Trước đây chỗ này bị
bỏ sót: họ được dẫn tới hàng ghế của mình ở khối bên kia, nên đi vòng qua hành lang rồi leo ngược hầm bên đó, đâm vào dòng người đang ra.

Nhận: Stand, hai lối bậc, độ cao hàng ghế. Trả: có đi ngang được không."""
from shapely import LineString

from ..movement.engine import shortest_way
from .stand import Stand

BELOW = -0.5  # mét: đường ngắn nhất xuống thấp hơn mức này là đã vào hầm


def linked(stand: Stand, a: int, b: int, y: float) -> bool:
    """Từ lối bậc a sang lối bậc b (đếm từ 0) ở độ cao y, không phải xuống hầm."""
    if a == b or not stand.tunnels or stand.wells:
        return True
    key = min(a, b), max(a, b), round(y, 2)
    if key not in stand.linked:
        ends = [(stand.lanes[i], y) for i in key[:2]]
        stand.linked[key] = stand.walkable.buffer(0.01).covers(LineString(ends)) or min(p[1] for p in shortest_way(stand.walkable, *ends)) > BELOW
    return stand.linked[key]
