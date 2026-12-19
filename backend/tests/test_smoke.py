"""Kiem tra nhanh: cac thu vien da cai chay duoc voi nhau (phong nho, 40 nguoi)."""
import ezdxf
import jupedsim as jps
import pandas as pd
import pedpy
from fastapi import FastAPI
from fastapi.testclient import TestClient
from shapely import Polygon, box


def test_cad_to_pedpy(tmp_path):
    # 1. File CAD (.dxf) -> mat bang 2D
    dxf = tmp_path / "room.dxf"
    doc = ezdxf.new()
    doc.modelspace().add_lwpolyline([(0, 0), (12, 0), (12, 8), (0, 8)], close=True)
    doc.saveas(dxf)
    line = ezdxf.readfile(dxf).modelspace().query("LWPOLYLINE").first
    room = Polygon(line.get_points("xy"))
    assert room.is_valid and room.area == 96

    # 2. Dat nguoi, hai cua; 3. mo phong va ghi quy dao
    db = tmp_path / "run.sqlite"
    sim = jps.Simulation(
        model=jps.CollisionFreeSpeedModelV2(),
        geometry=room,
        dt=0.05,
        trajectory_writer=jps.SqliteTrajectoryWriter(output_file=db, every_nth_frame=2),
    )
    left = sim.add_exit_stage(box(0, 3, 0.5, 5))
    right = sim.add_exit_stage(box(11.5, 3, 12, 5))
    to_left = sim.add_journey(jps.JourneyDescription([left]))
    to_right = sim.add_journey(jps.JourneyDescription([right]))
    agents = [
        sim.add_agent(
            jps.CollisionFreeSpeedModelV2AgentParameters(
                position=(4 + 0.6 * (i % 8), 2 + 0.8 * (i // 8)),
                journey_id=to_left,
                stage_id=left,
                radius=0.15,
            )
        )
        for i in range(40)
    ]
    sim.iterate(20)
    for agent in agents[::2]:  # doi mot nua sang cua con lai
        sim.switch_agent_journey(agent, to_right, right)
    while sim.agent_count() and sim.elapsed_time() < 120:
        sim.iterate()
    assert sim.agent_count() == 0
    sim._writer.close()

    # 4. PedPy phan tich
    traj = pedpy.load_trajectory_from_jupedsim_sqlite(trajectory_file=db)
    assert traj.data.id.nunique() == 40
    last_x = traj.data.sort_values("frame").groupby("id").x.last()
    assert (last_x > 6).sum() == 20
    area = pedpy.MeasurementArea([(1, 2.5), (3, 2.5), (3, 5.5), (1, 5.5)])
    density = pedpy.compute_classic_density(traj_data=traj, measurement_area=area)
    assert density.density.max() > 0
    n_t, _ = pedpy.compute_n_t(
        traj_data=traj, measurement_line=pedpy.MeasurementLine([(1, 2), (1, 6)])
    )
    assert n_t.cumulative_pedestrians.max() == 20


def test_excel(tmp_path):
    f = tmp_path / "so_ve.xlsx"
    pd.DataFrame({"khu": ["A", "B"], "so_nguoi": [100, 200]}).to_excel(f, index=False)
    assert pd.read_excel(f).so_nguoi.sum() == 300


def test_api():
    app = FastAPI()
    app.get("/health")(lambda: {"ok": True})
    assert TestClient(app).get("/health").json() == {"ok": True}
