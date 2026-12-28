/** Lượt chạy chung cả tầng.
 * Nhận: các khu, phương án đang chọn. Trả: ô tạo lượt chạy mới, bảng kết quả từng khu, số người mỗi lối ra. */
import { useState } from 'react'
import { call, clock, hazardOf, isFire, mixOf, vi, WORDS } from '../../lib/api'
import type { Place, TierArea, TierOption } from '../../lib/api'
import { labelsOf, previewOf } from '../../lib/hazards'
import type { Tool } from '../../lib/hazards'
import { fallenArea } from '../../lib/scale'
import { Form } from '../../lib/Load'
import { usePlacing } from '../../lib/placing'
import { HazardList, ToolPicker } from '../incidents/Hazards'
import { ExposureText } from '../incidents/Smoke'
import { StandMap } from '../../components/StandMap'

const code = (a: TierArea) => a.facts.place!.code
const nameOf = (a: TierArea) => a.facts.place!.label ?? a.name

export function TierForm({ areas, onMade }: { areas: TierArea[]; onMade: (o: TierOption) => void }) {
  const [shut, setShut] = useState<string[]>([])
  const [where, setWhere] = useState(code(areas[0]))
  const [items, setItems] = useState<{ where: string; place: Place }[]>([])
  const [tool, setTool] = useState<Tool | null>(null)
  const [led, setLed] = useState(false)
  const [share, setShare] = useState(100)
  const [repeats, setRepeats] = useState(1)
  const [name, setName] = useState<string | null>(null)
  const area = areas.find((a) => code(a) === where)!
  const doors = areas.flatMap((a) => Object.keys(a.layout.exits).map((d) => `${code(a)}-${d}`))
  const toggle = (door: string) => {
    const next = shut.includes(door) ? shut.filter((d) => d !== door) : [...shut, door].sort()
    if (next.length < doors.length) setShut(next)
  }
  const here = items.flatMap((h) => (h.where === where ? [h.place] : []))
  // chỉ đổi phần của khu đang xem, các khu khác giữ nguyên
  const setHere = (next: Place[]) => setItems([...items.filter((h) => h.where !== where), ...next.map((place) => ({ where, place }))])
  const placing = usePlacing(area.layout, here, tool, setHere)
  const incident = hazardOf(items.map((h) => h.place))
  const falls = items.some((h) => !isFire(h.place))
  const codes = (fire: boolean) => [...new Set(items.filter((h) => isFire(h.place) === fire).map((h) => h.where))].join(', ')
  const auto = ['Cả tầng', shut.length ? `chặn lối ${shut.join(', ')}` : 'mở mọi lối', codes(true) && `cháy ở khu ${codes(true)}`, codes(false) && `vật rơi ở khu ${codes(false)}${led ? ', có LED' : ''}`].filter(Boolean).join(', ').slice(0, 120)
  return <section className="panel">
    <h2>Chạy chung các khu</h2>
    <div className="split">
      <div>
        <div className="tabs" role="group" aria-label="Khu đang xem">{areas.map((a) => <button key={a.id} type="button" aria-pressed={code(a) === where} onClick={() => setWhere(code(a))}>{nameOf(a)}</button>)}</div>
        <p>{tool ? `Bấm lên khán đài để đặt ${tool === 'fire' ? 'vùng cháy' : 'chỗ vật rơi'}, kéo để tự vẽ cỡ, bấm lại vào chỗ đã đặt để bỏ. ` : ''}Bấm vào lối ra trên hình để chặn hoặc mở lại. Người của khu bị chặn hết lối sẽ đi dọc hành lang sang khu bên cạnh.</p>
        <StandMap layout={area.layout} blocked={shut.filter((d) => d.startsWith(`${where}-`)).map((d) => d.slice(where.length + 1))} fallen={here.flatMap((h) => fallenArea(area.layout, h))} names={labelsOf(previewOf(area.layout, here))} onToggleDoor={(d) => toggle(`${where}-${d}`)}
          onPick={placing.press} onDraw={placing.draw} label={`Chọn lối ra bị chặn, ${nameOf(area)}`} />
      </div>
      <Form className="stack" button="Chạy" save={async () => {
        onMade(await call<TierOption>('/product/tier/options', { name: name ?? auto, shut, where: items.length > 1 ? items.map((h) => h.where) : items[0]?.where ?? null, incident, led: falls && led, share: share / 100, repeats }))
        setName(null)
      }}>
        <div role="group" aria-label="Lối ra bị chặn" className="doors">{doors.map((d) => <button key={d} type="button" aria-pressed={shut.includes(d)} onClick={() => toggle(d)}>{d}: {shut.includes(d) ? 'chặn' : 'mở'}</button>)}</div>
        <fieldset><legend>Cháy và vật rơi ở {nameOf(area)}</legend>
          <ToolPicker tool={tool} onTool={setTool} />
          <HazardList key={where} layout={area.layout} items={here} placing={placing} tool={tool} onItems={setHere} />
          {items.length > here.length && <p className="note">Khu khác cũng đang có: {areas.filter((a) => code(a) !== where && items.some((h) => h.where === code(a))).map((a) => `${nameOf(a)} ${items.filter((h) => h.where === code(a)).length} chỗ`).join(', ')}.</p>}
        </fieldset>
        {falls && <label className="check"><input type="checkbox" checked={led} onChange={() => setLed(!led)} />Đèn LED đổi hướng sau khi vật rơi</label>}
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
    {seen.length > 0 && <p>{WORDS[mixOf(option.incident)].hit.replace(/^./, (c) => c.toUpperCase())}: {vi(mean((i) => i.hit), digits)} người. Hết đường ra, cần cứu hộ: {vi(mean((i) => i.cut_off), digits)} người. Đổi sang lối khác: {vi(mean((i) => i.rerouted), digits)} người.</p>}
    {exposed.length > 0 && <ExposureText runs={exposed} digits={digits} />}
    {Object.keys(option.exits).length > 0 && <p>Số người ra từng lối: {Object.entries(option.exits).map(([d, n]) => `${d} ${vi(n)}`).join('; ')}.</p>}
    {option.stuck > 0 && <p className="bad">{option.stuck} lượt có người kẹt lại ngoài số nói trên, chưa dùng được để kết luận.</p>}
    {waiting > 0 && <p>{waiting} xe lăn ở lại khoang chờ nhân viên vì lối không bậc bị đóng.</p>}
    <p className="note">{done} lượt đã xong{done < 10 && ', chưa đủ 10 lượt để kết luận'}.{option.old_core && ' Chạy bằng phiên bản mô phỏng cũ.'}{option.stale && ' Mặt bằng đã đổi từ lúc chạy.'}{option.share < 1 && ' Lượt này chỉ lấy một phần khán giả nên thời gian ngắn hơn thật.'}</p>
  </>
}
