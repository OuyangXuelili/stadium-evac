/** Lượt chạy chung cả tầng.
 * Nhận: các khu, phương án đang chọn. Trả: ô tạo lượt chạy mới, bảng kết quả từng khu, số người mỗi lối ra. */
import { useState } from 'react'
import { call, clock, isFire, vi } from '../lib/api'
import type { Fallen, FireArea, TierArea, TierOption } from '../lib/api'
import { fallenArea, fireAround } from '../lib/scale'
import { Form } from '../lib/Load'
import { FireFields } from './Fire'
import { ExposureText } from './Smoke'
import { FallenFields } from './Leds'
import { StandMap } from './StandMap'

const code = (a: TierArea) => a.facts.place!.code
const nameOf = (a: TierArea) => a.facts.place!.label ?? a.name
const levelsOf = (a: TierArea) => [...new Set(a.layout.seats.map((p) => p[1]))].sort((x, y) => x - y).filter((y, i, all) => !i || y - all[i - 1] > 0.2)

export function TierForm({ areas, onMade }: { areas: TierArea[]; onMade: (o: TierOption) => void }) {
  const [shut, setShut] = useState<string[]>([])
  const [where, setWhere] = useState(code(areas[0]))
  const [danger, setDanger] = useState<Fallen | FireArea | null>(null)
  const [led, setLed] = useState(false)
  const [share, setShare] = useState(100)
  const [repeats, setRepeats] = useState(1)
  const [name, setName] = useState<string | null>(null)
  const area = areas.find((a) => code(a) === where)!
  const levels = levelsOf(area)
  const rows = levels.length
  const sides = [area.layout.bounds[0], area.layout.bounds[2]].map((x, i) => (i ? Math.floor(x * 10) : Math.ceil(x * 10)) / 10) as [number, number]
  const doors = areas.flatMap((a) => Object.keys(a.layout.exits).map((d) => `${code(a)}-${d}`))
  const toggle = (door: string) => {
    const next = shut.includes(door) ? shut.filter((d) => d !== door) : [...shut, door].sort()
    if (next.length < doors.length) setShut(next)
  }
  const start = (kind: string, a = area) => {
    const [n, [l, r]] = [levelsOf(a).length, [a.layout.bounds[0], a.layout.bounds[2]]]
    const mid = Math.ceil(n / 2)
    setDanger(kind === 'fire' ? fireAround((l + r) / 2, mid, { kind: 'fire', left: 0, right: 4, row_from: 1, row_to: Math.min(4, n), at: 60, see: 10 }, [Math.ceil(l * 10) / 10, Math.floor(r * 10) / 10], n)
      : kind ? { aisle: 1, row_from: mid, row_to: Math.min(n, mid + 2), at: 60 } : null)
  }
  const kind = isFire(danger) ? 'fire' : danger ? 'fallen' : ''
  const auto = ['Cả tầng', shut.length ? `chặn lối ${shut.join(', ')}` : 'mở mọi lối', kind === 'fire' && `cháy ở khu ${where}`, kind === 'fallen' && `vật rơi ở khu ${where}${led ? ', có LED' : ''}`].filter(Boolean).join(', ')
  return <section className="panel">
    <h2>Chạy chung các khu</h2>
    <div className="split">
      <div>
        <div className="tabs" role="group" aria-label="Khu đang xem">{areas.map((a) => <button key={a.id} type="button" aria-pressed={code(a) === where} onClick={() => {
          setWhere(code(a))
          if (kind) start(kind, a) // số lối bậc và số hàng mỗi khu một khác
        }}>{nameOf(a)}</button>)}</div>
        <p>Bấm vào lối ra trên hình để chặn hoặc mở lại. Người của khu bị chặn hết lối sẽ đi dọc hành lang sang khu bên cạnh.</p>
        <StandMap layout={area.layout} blocked={shut.filter((d) => d.startsWith(`${where}-`)).map((d) => d.slice(where.length + 1))} fallen={danger ? fallenArea(area.layout, danger) : undefined} onToggleDoor={(d) => toggle(`${where}-${d}`)}
          onPick={isFire(danger) ? (x, y) => setDanger(fireAround(x, levels.reduce((best, v, i) => (Math.abs(v - y) < Math.abs(levels[best] - y) ? i : best), 0) + 1, danger, sides, rows)) : undefined} label={`Chọn lối ra bị chặn, ${nameOf(area)}`} />
      </div>
      <Form className="stack" button="Chạy" save={async () => {
        onMade(await call<TierOption>('/product/tier/options', { name: name ?? auto, shut, where: danger ? where : null, incident: danger, led: kind === 'fallen' && led, share: share / 100, repeats }))
        setName(null)
      }}>
        <div role="group" aria-label="Lối ra bị chặn" className="doors">{doors.map((d) => <button key={d} type="button" aria-pressed={shut.includes(d)} onClick={() => toggle(d)}>{d}: {shut.includes(d) ? 'chặn' : 'mở'}</button>)}</div>
        <label><span>Sự cố ở {nameOf(area)}</span><select value={kind} onChange={(e) => start(e.target.value)}>
          <option value="">Không có</option><option value="fire">Cháy một vùng</option><option value="fallen">Vật rơi xuống lối bậc</option></select></label>
        {isFire(danger) && <FireFields value={danger} rows={rows} bounds={sides} onChange={setDanger} />}
        {danger && !isFire(danger) && <>
          <FallenFields value={danger} layout={area.layout} rows={rows} onChange={setDanger} />
          <label><span>Rơi sau hiệu lệnh (giây)</span><input type="number" min={1} max={1800} required value={danger.at || ''} onChange={(e) => setDanger({ ...danger, at: e.target.valueAsNumber || 0 })} /></label>
          <label className="check"><input type="checkbox" checked={led} onChange={() => setLed(!led)} />Đèn LED đổi hướng sau khi vật rơi</label>
        </>}
        <label><span>Lấy bao nhiêu % khán giả</span><input type="number" min={5} max={100} required value={share || ''} onChange={(e) => setShare(e.target.valueAsNumber || 0)} /></label>
        <label><span>Số lượt</span><input type="number" min={1} max={20} required value={repeats || ''} onChange={(e) => setRepeats(e.target.valueAsNumber || 0)} /></label>
        <p className="note">Mọi ghế đều có người. Đủ khán giả thì một lượt tốn nhiều giờ máy; muốn xem thử trước thì giảm phần trăm, nhưng số đo khi đó không dùng để kết luận.</p>
        <label><span>Tên</span><input type="text" required maxLength={120} value={name ?? auto} onChange={(e) => setName(e.target.value)} /></label>
      </Form>
    </div>
  </section>
}

export function TierResult({ option, areas }: { option: TierOption; areas: TierArea[] }) {
  const seen = option.runs.flatMap((r) => (r.incident ? [r.incident] : []))
  const mean = (get: (i: (typeof seen)[number]) => number) => seen.reduce((n, i) => n + get(i), 0) / seen.length
  const done = option.runs.filter((r) => r.status === 'done').length
  const exposed = seen.flatMap((i) => (i.exposure ? [i.exposure] : []))
  const digits = done > 1 ? 1 : 0
  const waiting = Math.max(0, ...option.runs.map((r) => r.chairs_waiting ?? 0))
  return <>
    <div className="scroll" tabIndex={0} role="region" aria-label="Kết quả từng khu khi chạy chung"><table>
      <thead><tr><th>Khu</th><th>Số người</th><th>Người cuối ra</th><th>Mốc</th><th>Sang lối khu khác</th><th>Không ra được</th></tr></thead>
      <tbody>{areas.map((a) => {
        const r = option.areas[code(a)]
        return <tr key={a.id}><th scope="row">{nameOf(a)}</th>{!r ? <td colSpan={5}>Chưa có số</td> : <>
          <td className="whole">{vi(r.people)}</td><td>{clock(r.last_out)}{done > 1 && <small> từ {clock(r.last_min)} đến {clock(r.last_max)}</small>}</td>
          <td>{!r.limit ? 'Chưa có' : <>{clock(r.limit)}{option.share === 1 && (r.last_max > r.limit ? ', có lượt vượt' : ', kịp')}</>}</td>
          <td>{vi(r.to_other)} người</td><td className={r.remaining ? 'bad' : ''}>{vi(r.remaining, digits)} người</td></>}</tr>
      })}</tbody></table></div>
    {seen.length > 0 && <p>{isFire(option.incident) ? 'Trong vùng cháy lúc vùng bị chặn' : 'Ở đúng chỗ vật rơi'}: {vi(mean((i) => i.hit), digits)} người. Hết đường ra, cần cứu hộ: {vi(mean((i) => i.cut_off), digits)} người. Đổi sang lối khác: {vi(mean((i) => i.rerouted), digits)} người.</p>}
    {exposed.length > 0 && <ExposureText runs={exposed} digits={digits} />}
    {Object.keys(option.exits).length > 0 && <p>Số người ra từng lối: {Object.entries(option.exits).map(([d, n]) => `${d} ${vi(n)}`).join('; ')}.</p>}
    {option.stuck > 0 && <p className="bad">{option.stuck} lượt có người kẹt lại ngoài số nói trên, chưa dùng được để kết luận.</p>}
    {waiting > 0 && <p>{waiting} xe lăn ở lại khoang chờ nhân viên vì lối không bậc bị đóng.</p>}
    <p className="note">{done} lượt đã xong{done < 10 && ', chưa đủ 10 lượt để kết luận'}.{option.old_core && ' Chạy bằng phiên bản mô phỏng cũ.'}{option.stale && ' Mặt bằng đã đổi từ lúc chạy.'}{option.share < 1 && ' Lượt này chỉ lấy một phần khán giả nên thời gian ngắn hơn thật.'}</p>
  </>
}
