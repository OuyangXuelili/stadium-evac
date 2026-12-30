/** Số liệu đi kèm bản chiếu.
 * Nhận: lượt đang chiếu, chỗ nghẽn, phương án camera, số đếm trực tiếp. Trả: các bảng số ở từng lối, chỗ nghẽn, camera, thử tình huống. */
import { useEffect, useEffectEvent, useState } from 'react'
import { call, clock, many, vi, withNames } from '../../lib/api'
import type { CameraPlan, Hotspot, Option, Run, ScenarioPage } from '../../lib/api'

/** Số ở từng lối tại thời điểm đang chiếu: camera báo bao nhiêu, thực tế trong mô phỏng bao nhiêu. */
export function Counters({ run, now, name }: { run: Run; now: number; name: string }) {
  const c = run.summary?.cameras
  if (!c) return null
  const at = (xs: number[]) => xs[Math.min(xs.length, Math.floor(now / c.step)) - 1] ?? 0
  return <div className="scroll" tabIndex={0} role="region" aria-label={`Camera, ${name}`}><table className="counters">
    <thead><tr><th>Camera</th>{Object.keys(c.seen).map((d) => <th key={d} className="num">{d.startsWith('XL') ? d : 'Lối ' + d}</th>)}<th className="num">Cộng</th></tr></thead>
    <tbody>{([['Camera đếm', c.seen], ['Người đã qua', c.real]] as const).map(([label, rows]) => <tr key={label}><th scope="row">{label}</th>
      {Object.entries(rows).map(([d, xs]) => <td key={d} className="num">{vi(at(xs))}</td>)}
      <td className="num">{vi(Object.values(rows).reduce((n, xs) => n + at(xs), 0))}</td></tr>)}</tbody>
  </table></div>
}

export function DeadSpots({ spots }: { spots: Hotspot[] }) {
  if (!spots.length) return <p className="note">Lần chạy này chưa có dữ liệu chỗ nghẽn. Hãy chạy lại kịch bản.</p>
  const main = spots.filter((h) => h.lane || h.dead)
  // chạy chung cả khán đài thì máy chủ chưa đo lưu lượng từng chỗ: bỏ cột, không để cả cột gạch ngang
  const measured = main.some((h) => h.flow != null || h.last != null)
  const seats = spots.filter((h) => h.place.startsWith('ghe') && h.lasting >= 1).sort((a, b) => b.lasting - a.lasting).slice(0, 4)
  return <>
    <div className="scroll" tabIndex={0} role="region" aria-label="Chỗ nghẽn"><table>
      <thead><tr><th>Chỗ nghẽn</th><th className="num">Hàng chờ liên tục</th><th className="num">Đông nhất</th>{measured && <><th className="num">Cho qua</th><th className="num">Người cuối qua lúc</th></>}<th>Kết luận</th></tr></thead>
      <tbody>{main.map((h) => <tr key={h.place}><th scope="row">{h.label}</th><td className="num">{clock(h.lasting)}</td><td className="num">{vi(h.queue)} người</td>
        {measured && <><td className="num">{h.flow == null ? '–' : `${vi(h.flow, 1)} người/giây`}</td><td className="num">{h.last == null ? '–' : clock(h.last)}</td></>}
        <td className={h.dead ? 'bad' : ''}>{h.stuck ? `Có người kẹt, ${h.stuck} lần` : h.dead ? `Nghẽn lâu, ${h.slow_runs} trong ${h.runs} lượt` : 'Không nghẽn lâu'}</td></tr>)}</tbody>
    </table></div>
    {seats.length > 0 && <p>Ghế phải chờ lâu nhất: {seats.map((h) => `${h.label.replace('Hàng ghế ', '')} (${clock(h.lasting)})`).join('; ')}.</p>}
  </>
}

export function CameraList({ plan }: { plan: CameraPlan }) {
  return <>
    <p>{plan.count} camera đếm người ở miệng hầm và {plan.view} camera bao quát, tổng {plan.count + plan.view}. Camera bao quát thấy {many(plan.covered * 100)}% số ghế.</p>
    <div className="scroll" tabIndex={0} role="region" aria-label="Danh sách camera"><table>
      <thead><tr><th>Camera</th><th>Việc</th><th className="num">Ngang (m)</th><th className="num">Dọc (m)</th><th className="num">Cao (m)</th><th>Nhìn thấy</th></tr></thead>
      <tbody>{withNames(plan.cameras).map((c) => <tr key={c.id}><th scope="row">{c.name}</th><td>{c.kind === 'count' ? c.door?.startsWith('XL') ? 'Đếm xe lăn ra lối phẳng' : `Đếm người ra lối ${c.door}` : 'Nhìn bao quát hàng ghế'}</td>
        <td className="num">{vi(c.at[0], 1)}</td><td className="num">{vi(c.at[1], 1)}</td><td className="num">{vi(c.height, 1)}</td>
        <td>{c.kind === 'count' ? `hầm rộng ${vi(c.width!, 2)} m` : `${vi(c.seats!)} ghế, xa tới ${vi(c.reach, 1)} m`}</td></tr>)}</tbody>
    </table></div>
    <p className="note">Dọc tính từ chân khán đài, số âm là về phía hành lang. Độ cao camera bao quát 5,5 m và mức đếm sót 1% là giả định, phải đo lại tại chỗ.</p>
  </>
}

/** Đổi tình huống ngay tại đây: chặn lối khác, giữ nguyên khán giả, rồi chạy lại. */
export function WhatIf({ data, options }: { data: ScenarioPage; options: Option[] }) {
  const { scenario, headcount, layout, version } = data
  const doors = Object.keys(layout.exits)
  const [blocked, setBlocked] = useState(scenario.blocked)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const same = blocked.slice().sort().join() === scenario.blocked.slice().sort().join()
  async function start() {
    setBusy(true)
    setError('')
    try {
      const name = `${headcount!.name}, ${blocked.length ? `chặn lối ${blocked.slice().sort().join(', ')}` : 'mở mọi lối'}`
      const made = await call<{ id: string }>(`/stand-versions/${version.id}/scenarios`, { name, blocked, headcount_id: headcount!.id, narrowed: (scenario.narrowed ?? []).filter((n) => !blocked.includes(n.door)) })
      for (const mode of ['nearest', 'plan']) await call(`/scenarios/${made.id}/runs`, { mode, repeats: Math.max(10, options[0]?.runs.length ?? 10), plan: null })
      location.hash = `#/kich-ban/${made.id}`
    } catch (e) { setError((e as Error).message) }
    setBusy(false)
  }
  if (!headcount) return null
  return <div className="whatif">
    <h3>Thử tình huống khác</h3>
    <div role="group" aria-label="Lối ra bị chặn" className="doors">{doors.map((d) => <label key={d}><input type="checkbox" checked={blocked.includes(d)}
      onChange={() => setBlocked(blocked.includes(d) ? blocked.filter((x) => x !== d) : [...blocked, d])} />Chặn lối {d}</label>)}</div>
    <button type="button" disabled={busy || same || blocked.length === doors.length} onClick={start}>{busy ? 'Đang tạo…' : 'Tạo và chạy tình huống này'}</button>
    <p className="note">Giữ nguyên {vi(scenario.people)} người đang ngồi, chỉ đổi lối ra. Kết quả thành một kịch bản mới.</p>
    {error && <p className="error" role="alert">{error}</p>}
  </div>
}

type Reading = { at: number; out: Record<string, number>; age: number } | null

/** Nhận số camera trực tiếp, đưa bản 3D tới đúng thời điểm đó và báo lối nào chậm hơn mô phỏng. */
export function Live({ scenario, run, onTime }: { scenario: string; run?: Run; onTime: (at: number) => void }) {
  const [on, setOn] = useState(false)
  const [reading, setReading] = useState<Reading>(null)
  const [error, setError] = useState('')
  const show = useEffectEvent((r: Reading) => {
    setReading(r)
    setError('')
    if (r) onTime(r.at)
  })
  useEffect(() => {
    if (!on) return
    let stopped = false
    const ask = () => call<Reading>(`/scenarios/${scenario}/live`).then((r) => { if (!stopped) show(r) }).catch((e: Error) => setError(e.message))
    ask()
    const id = setInterval(ask, 1000)
    return () => {
      stopped = true
      clearInterval(id)
    }
  }, [on, scenario])
  const c = run?.summary?.cameras
  if (!c) return null
  const rows = reading ? Object.entries(c.real).filter(([door]) => !door.startsWith('XL') || door in reading.out).map(([door, xs]) => {
    const due = xs[Math.min(xs.length, Math.floor(reading.at / c.step)) - 1] ?? 0
    const gap = (reading.out[door] ?? 0) - due
    return { door, seen: reading.out[door] ?? 0, due, gap, late: gap < -Math.max(5, due * 0.1) }
  }) : []
  const late = rows.filter((r) => r.late)
  return <div className="live">
    <label><input type="checkbox" checked={on} onChange={() => setOn(!on)} />Nhận số camera trực tiếp</label>
    {on && !reading && <p className="note" role="status">Chưa có camera nào gửi số.</p>}
    {on && reading && <>
      <p role="status" className={late.length ? 'bad' : 'good'}>{late.length
        ? `Giây ${vi(reading.at)}: ${late.map((r) => `lối ${r.door} chậm hơn mô phỏng ${vi(-r.gap)} người`).join(', ')}. Cho người tới xem lối này.`
        : `Giây ${vi(reading.at)}: các lối đang ra đúng như mô phỏng.`}{reading.age > 30 && ` Số đã cũ ${clock(reading.age)}.`}</p>
      <div className="scroll" tabIndex={0} role="region" aria-label="Camera trực tiếp"><table className="counters">
        <thead><tr><th>Lối</th><th className="num">Camera báo</th><th className="num">Mô phỏng</th><th className="num">Lệch</th></tr></thead>
        <tbody>{rows.map((r) => <tr key={r.door}><th scope="row">{r.door}</th><td className="num">{vi(r.seen)}</td><td className="num">{vi(r.due)}</td>
          <td className={`num ${r.late ? 'bad' : ''}`}>{vi(r.gap)}</td></tr>)}</tbody></table></div>
    </>}
    {error && <p className="error" role="alert">{error}</p>}
  </div>
}
