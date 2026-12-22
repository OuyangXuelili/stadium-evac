"""Do toc do xuong cau thang tu quy dao HERMES TU11-TU14: uv run python -m scripts.measure_stairs <file zip txt>

Du lieu: https://doi.org/10.34735/ped.2009.5 (CC BY 4.0). Cot: id, khung hinh, x, y, z (cm), 16 khung/giay.
Chi tinh nguoi di tron doan y = 0..4 m, de khong lan luc dung cho va luc ra khoi cau thang.
"""
import io
import sys
import zipfile

import numpy as np

FPS, START, END = 16, 0.0, 4.0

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
