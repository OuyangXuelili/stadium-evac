"""Bộ chuyển khán đài: mặt bằng khán đài và danh sách khán giả -> định dạng chung (place.py).

Nhận: Stand, khán giả, phiếu, lối mở. Trả: Place."""
from ..audience import PARAMS, Person, aisle_of
from ..params import raw
from .place import Dich, Diem, Doan, Nguoi, Place, ring
from .rows import linked
from .stairwell import network, rear_network, route
from .stand import Stand
from .zones import usual_exit, zone_of

FOOT = 0.2  # mét trên chân lối bậc: đi qua đây rồi mới hướng ra cửa


def to_place(stand: Stand, open_exits: list[str], audience: list[Person] | None = None,
             seats: list[tuple[float, float]] | None = None, plan: dict[str, str] | None = None,
             params: dict | None = None, way: str = "len") -> Place:
    """audience: khán giả có nhóm và người đi cùng. Không có thì mỗi chỗ trong seats là một người không rõ nhóm.
    plan: {khu: cửa}; khu không có trong phiếu đi cửa gần nhất.
    way: từ ghế ra cửa thì đi len hay xuong bậc. params: thay bộ thông số mặc định, dùng khi đối chiếu thí nghiệm."""
    params = params or PARAMS
    if audience is not None:
        seats = [stand.seats[p.seat] for p in audience]
    seats = stand.seats if seats is None else seats
    points, parts, goals, people = {}, {}, {}, []
    if stand.wells:
        points, parts, goals = network(stand.wells, stand.aisles[0].bounds[3])
        if stand.rear:
            points, parts, goals = (a | b for a, b in zip((points, parts, goals), rear_network(stand.wells, stand.aisles[0].bounds[3], stand.rear)))
    for i, (lane, area) in enumerate(() if stand.wells else zip(stand.lanes, stand.aisles), 1):
        left, low, right, high = area.bounds
        points[f"dau-{i}"] = Diem((lane, high))
        # Có hầm riêng thì phải qua chân lối bậc: JuPedSim tìm đường ngắn hơn nên chạy nhanh hơn nhiều.
        # Hành lang chung thì không bắt qua, để người ta tự cắt chéo ra cửa.
        points[f"chan-{i}"] = Diem((lane, FOOT), 0.8 if stand.tunnels else 0.0)
        parts[f"loi-bac-{i}"] = Doan(f"dau-{i}", f"chan-{i}", right - left, "bac", ring(area)["ngoai"], way)
    for name, area in () if stand.wells else stand.exits.items():
        goals[name] = Dich(f"chan-{name}" if stand.tunnels else "chan-1", ring(area)["ngoai"])
    index = {p.seat: i for i, p in enumerate(audience or [])}
    for i, (x, y) in enumerate(seats):
        person = audience[i] if audience is not None else None
        zone = zone_of(stand, x, y)
        mate = index.get(person.mate) if person else None
        # hai người đi cùng ngồi hai bên ranh giới khu vẫn ra một lối: người xét sau theo lối của người xét trước
        door = people[mate].dich if mate is not None and mate < i else (plan or {}).get(zone) or usual_exit(stand, x, open_exits)
        if stand.wells:
            into, path = route(stand.wells, stand.walkable, x, y, door)
        else:
            own = aisle_of(stand, x)
            lane = int(door) - 1 if stand.tunnels else own
            if linked(stand, own, lane, y):
                into, path = (stand.lanes[lane], y), [f"loi-bac-{lane + 1}"]
            else:  # hàng ghế không nối sang khối kia: xuống hầm của mình, rồi đi dọc hành lang
                hall = f"hanh-lang-{own + 1}-{door}"
                into, path = (stand.lanes[own], y), [f"loi-bac-{own + 1}", hall]
                # điểm cuối có bán kính 0 nên không ai bị bắt đi qua, chỉ để biết còn bao xa
                points[f"cua-{door}"] = Diem((stand.lanes[lane], -stand.depth), 0.0)
                parts[hall] = Doan(f"chan-{own + 1}", f"cua-{door}", stand.depth)
        people.append(Nguoi((x, y), into, zone, path, door,
                            person and person.group, mate,
                            person.delay if person else 0.0))
    source = raw("khan_dai")
    return Place(
        ten="Khán đài", loai="khan-dai", vung=ring(stand.walkable), diem=points, doan=parts, dich=goals, nguoi=people,
        thong_so=params, ve={"du_phong": list(stand.rear)} if stand.rear else {}, chan=[*(d for d in stand.exits if d not in open_exits), *stand.rear], moc=params["moc"],
        nguon={"mat_bang": "Bản vẽ hoặc kích thước nhập trên web", "nguoi": "Danh sách khán giả đã chốt trên web",
               "thong_so": "evac/thong_so/khan_dai.json", "moc": source["moc"]["nguon"]})
