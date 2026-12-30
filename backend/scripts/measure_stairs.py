"""Do toc do xuong cau thang tu quy dao HERMES TU11-TU14: uv run python -m scripts.measure_stairs <file zip txt> [file csv]

Du lieu: https://doi.org/10.34735/ped.2009.5 (CC BY 4.0). Cot: id, khung hinh, x, y, z (cm), 16 khung/giay.
Chi tinh nguoi di tron doan y = 0..4 m, de khong lan luc dung cho va luc ra khoi cau thang.
Co file csv thi ghi them toc do theo mat do, moi giay mot dong, do bang PedPy trong o 1,2 m x 3 m giua cau thang.
"""
import csv
import io
import sys
import zipfile

import numpy as np
import pandas as pd
import pedpy
from shapely import box

FPS, START, END = 16, 0.0, 4.0
AREA = pedpy.MeasurementArea(box(0.1, 0.5, 1.3, 3.5))  # cau thang rong 1,2 m


def by_density(name: str, data: np.ndarray) -> list[tuple]:
    """(luot, giay, nguoi/m2, m/s theo phuong ngang, so nguoi trong o), moi giay mot dong.
    Bo phan dau: khi bat dau da co nguoi dung san tren bac cho hieu lenh, chi tinh tu luc nhung nguoi do ra khoi o do."""
    inside = data[(data[:, 3] > 0.5) & (data[:, 3] < 3.5)]
    first = inside[inside[:, 1] < FPS, 0]
    begin = inside[np.isin(inside[:, 0], first), 1].max(initial=-1)
    paths = pedpy.TrajectoryData(pd.DataFrame(data[:, :4], columns=["id", "frame", "x", "y"]).astype({"id": int, "frame": int}), frame_rate=FPS)
    density = pedpy.compute_classic_density(traj_data=paths, measurement_area=AREA)["density"]
    # toc do trung binh trong 1 giay quanh moi khung hinh, tinh theo huong xuong cau thang
    speed = pedpy.compute_individual_speed(traj_data=paths, frame_step=FPS // 2, movement_direction=np.array([0, 1]),
                                           speed_calculation=pedpy.SpeedCalculation.BORDER_SINGLE_SIDED)
    mean = pedpy.compute_mean_speed_per_frame(traj_data=paths, individual_speed=speed, measurement_area=AREA)["speed"]
    return [(name, f // FPS, round(density[f], 3), round(mean[f], 3), round(density[f] * AREA.area))
            for f in density.index if f % FPS == 0 and f > begin and density[f] > 0]


rows = []

with zipfile.ZipFile(sys.argv[1]) as z:
    for name in sorted(z.namelist()):
        data = np.loadtxt(io.BytesIO(z.read(name)))
        data[:, 2:] /= 100
        speeds, slopes = [], []
        for person in np.unique(data[:, 0]):
            t = data[data[:, 0] == person]
            t = t[np.argsort(t[:, 1])]
            y = t[:, 3]
            if y[0] >= START - 0.5 or y[-1] <= END:
                continue
            a, b = np.argmax(y > START), np.argmax(y > END)
            speeds.append((y[b] - y[a]) / ((t[b, 1] - t[a, 1]) / FPS))
            slopes.append(-np.polyfit(y[a:b], t[a:b, 4], 1)[0])
        slope = np.degrees(np.arctan(np.median(slopes)))
        print(f"{name}: {len(speeds)} nguoi, theo phuong ngang {np.mean(speeds):.2f} m/s, "
              f"do lech chuan {np.std(speeds, ddof=1):.2f}, do doc {slope:.0f} do")
        rows += by_density(name.removesuffix(".txt").upper(), data)
if len(sys.argv) > 2:
    with open(sys.argv[2], "w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f).writerows([("luot", "giay", "mat_do_nguoi_m2", "toc_do_ngang_m_s", "so_nguoi"), *rows])
