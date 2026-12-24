/** Trang cả tầng: các khu chiếu cùng lúc.
 * Nhận: các khu và lượt kín ghế của từng khu. Trả: bản 3D cả tầng, bảng kết quả từng khu. */
import { lazy, Suspense, useEffect, useMemo, useState } from 'react'
import { call, clock, vi } from '../lib/api'
import type { Frames, WholeTier as Data } from '../lib/api'
import { PlayerBar } from '../components/Player'
import { TimeBar } from '../components/TimeBar'
import { DeadSpots } from '../components/Twin'
import { usePlayer } from '../lib/player'

const Tier3D = lazy(() => import('../components/Tier3D'))

export function WholeTier({ data }: { data: Data }) {
  // xếp theo vị trí thật dọc khán đài
  const areas = useMemo(() => data.areas.toSorted((a, b) => middle(a) - middle(b)), [data])
  // chiếu lượt lâu nhất của mỗi khu, không chọn lượt đẹp
  const runs = useMemo(() => areas.map((a) => a.replay?.runs.reduce((x, y) => (y.total_time > x.total_time ? y : x))), [areas])
  const [frames, setFrames] = useState<Record<string, Frames>>({})
  const [error, setError] = useState('')
  const [bays, setBays] = useState(true)
  const [spots, setSpots] = useState(true)
  const [cameras, setCameras] = useState(true)
  const end = Math.max(1, ...runs.map((r) => r?.total_time ?? 0))
  const player = usePlayer(end)
  const now = Math.min(player.now, end)
  useEffect(() => {
    const abort = new AbortController()
    for (const run of runs) if (run) call<Frames>(`/runs/${run.id}/frames`, undefined, abort.signal)
      .then((f) => setFrames((all) => ({ ...all, [run.id]: f })))
      .catch((e: Error) => { if (!abort.signal.aborted) setError(e.message) })
    return () => abort.abort()
  }, [runs])
  // khung hình cuối chụp ngay trước khi người cuối cùng ra, nên hết giờ của lượt thì lấy khung trống phía sau
  const at = (r: NonNullable<(typeof runs)[number]>) => (now >= r.total_time - 0.05 && !r.remaining ? Infinity : Math.floor(now * frames[r.id].fps))
  const step = runs.map((r) => (r && frames[r.id] ? at(r) : -1)).join()
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const people = useMemo(() => runs.map((r) => (r && frames[r.id] ? frames[r.id].frames[at(r)] ?? [] : undefined)), [runs, frames, step])

  if (areas.length < 2) return <>
    <h1>Cả tầng</h1>
    <p>Chưa đủ hai khu có vị trí trên mặt bằng chung. Kỹ sư cần thêm mục place vào file cấu hình của từng khu rồi nạp lại.</p>
  </>
  const loaded = people.every(Boolean)
  const scale = 1.1 * Math.max(end, ...areas.flatMap((a) => [a.facts.limit ?? 0, ...(a.replay?.runs.map((x) => x.total_time) ?? [])]))
  const total = areas.reduce((n, a) => n + (a.replay?.people ?? 0), 0)
  const inside = people.reduce((n, p) => n + (p?.length ?? 0), 0)
  return <>
    <h1>Cả tầng<small>{data.venue}</small></h1>
    <p>{areas.length} khu đặt đúng vị trí trên bản vẽ. Mỗi khu được mô phỏng riêng rồi chiếu cùng lúc, nên chưa tính việc người của các khu gặp nhau ở hành lang.</p>
    {error && <p className="error" role="alert">{error}</p>}
    <PlayerBar player={player} end={end} />
    <p className="note counters" role="status">{loaded ? `Còn ${vi(inside)} trong ${vi(total)} người chưa ra` : 'Đang tải từng người…'}</p>
    <div className="layers" role="group" aria-label="Lớp hiển thị">
      <label><input type="checkbox" checked={spots} onChange={() => setSpots(!spots)} />Điểm chết</label>
      <label><input type="checkbox" checked={cameras} onChange={() => setCameras(!cameras)} />Camera đếm người</label>
    </div>
    <Suspense fallback={<div className="stage tall"><p className="wait" role="status">Đang dựng 3D…</p></div>}>
      <Tier3D areas={areas} people={people} showBays={bays} showSpots={spots} showCameras={cameras} label="Mô hình 3D cả tầng" />
    </Suspense>
    <p className="legend">
      <span><i className="dot sit" />Còn ngồi</span><span><i className="dot move" />Đang đi</span><span><i className="dot wait" />Đứng chờ</span>
      <span><i className="dot seat" />Ghế trống</span><span><i className="dot seat-vip" />Ghế trống khu VIP</span>
      {areas.some((a) => a.facts.links?.length) && <span><i className="dot link" />Hành lang nối hai khu, lượt đang chiếu chưa dùng</span>}
      {areas.some((a) => a.facts.bays?.length) && <label><input type="checkbox" checked={bays} onChange={() => setBays(!bays)} />Khoang xe lăn đề xuất, chưa có trong lượt đang chiếu</label>}
    </p>
    <div className="scroll" tabIndex={0} role="region" aria-label="Kết quả từng khu"><table>
      <thead><tr><th>Khu</th><th>Số người</th><th>Chưa ra lúc này</th><th>Lượt đang chiếu</th><th>Trung bình các lượt</th><th>Mốc</th><th>So với mốc</th><th>Kịch bản</th></tr></thead>
      <tbody>{areas.map((a, i) => {
        const [r, run] = [a.replay, runs[i]]
        if (!r || !run) return <tr key={a.id}><th scope="row">{a.facts.place!.label ?? a.name}</th><td colSpan={7}>Chưa có lượt kín ghế, mở hết lối</td></tr>
        const mean = r.runs.reduce((n, x) => n + x.total_time, 0) / r.runs.length
        return <tr key={a.id}><th scope="row">{a.facts.place!.label ?? a.name}</th><td className="whole">{vi(r.people)}</td><td className="whole">{people[i] ? vi(people[i].length) : '…'}</td>
          <td>Lượt {run.seed}, {clock(run.total_time)}{run.remaining > 0 && `, kẹt ${vi(run.remaining)} người`}</td>
          <td>{clock(mean)}, {r.runs.length} lượt{r.runs.length < 10 && ', chưa đủ 10'}</td>
          <td>{a.facts.limit ? <>{clock(a.facts.limit)}, {run.total_time > a.facts.limit ? 'lượt này vượt' : 'lượt này kịp'}</> : 'Chưa có'}</td>
          <td><TimeBar outcome={{ stats: { total_time: { mean, min: Math.min(...r.runs.map((x) => x.total_time)), max: Math.max(...r.runs.map((x) => x.total_time)) } } }} limit={a.facts.limit} end={scale} /></td>
          <td>{r.name}{r.old_core && ', phiên bản mô phỏng cũ'}</td></tr>
      })}</tbody>
    </table></div>
    <h2>Điểm chết từng khu</h2>
    {areas.map((a) => a.replay && <div key={a.id}><h3>{a.facts.place!.label ?? a.name}</h3><DeadSpots spots={a.replay.hotspots ?? []} /></div>)}
    <p className="note">Điểm chết là lối bậc có từ 5 người đứng chờ liên tục 60 giây trở lên, lặp lại ở ít nhất 8 trong 10 lượt, hoặc là chỗ có người kẹt lại. Ngưỡng này do nhóm đề xuất.</p>
    <h2>Camera từng khu</h2>
    <div className="scroll" tabIndex={0} role="region" aria-label="Camera từng khu"><table>
      <thead><tr><th>Khu</th><th>Camera đếm người</th><th>Camera bao quát</th><th>Ghế camera bao quát thấy được</th></tr></thead>
      <tbody>{areas.map((a) => <tr key={a.id}><th scope="row">{a.facts.place!.label ?? a.name}</th><td>{a.cameras.count}</td><td>{a.cameras.view}</td><td>{vi(a.cameras.covered * 100, 1)}%</td></tr>)}</tbody>
    </table></div>
    <p className="note">Mỗi khu đang chiếu lượt lâu nhất. Độ dốc khán đài và cầu thang chỉ để hiển thị. Độ dốc cầu thang khu VIP là giả định 30 độ, vì bản vẽ mặt bằng không ghi.{areas.some((a) => a.layout.wells.length) && ' Khu VIP tính giờ tới đáy cầu thang, còn mốc thiết kế tính tới chỗ xa hơn, nên kịp ở đây chưa chắc kịp mốc.'}</p>
  </>
}

function middle({ facts, layout }: Data['areas'][number]) {
  const { x, turn } = facts.place!
  const half = (layout.bounds[0] + layout.bounds[2]) / 2
  return turn ? x - half : x + half
}
