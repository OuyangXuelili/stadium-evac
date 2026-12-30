/** Vật rơi và đèn chỉ dẫn.
 * Nhận: phương án, sự cố, thời điểm đang chiếu. Trả: kết quả có và không có đèn, hướng đèn, ô nhập chỗ vật rơi. */
import { useState } from 'react'
import { call, clock, gapText, isFire, mixOf, vi } from '../../lib/api'
import type { Fallen, Incident, Lamp, Layout, Option, Order, Run } from '../../lib/api'
import { namesOf } from '../../lib/hazards'
import { besideWell } from '../../lib/scale'
import { ExposureText } from './Smoke'

const RANGE = (f: { row_from: number; row_to: number; side?: Fallen['side'] }) => (f.row_from === f.row_to ? `hàng ${f.row_from}` : `hàng ${f.row_from} đến ${f.row_to}`) + (f.side ? `, lối phụ bên ${f.side === 'trai' ? 'trái' : 'phải'}` : '')

/** Kết quả của kịch bản vật rơi: có LED và không LED, từng cặp lượt cùng khán giả. */
export function FallenResult({ options }: { options: Option[] }) {
  const each = options.flatMap((o) => (o.stats?.incident ? [{ o, s: o.stats.incident }] : []))
  if (!each.length) return null
  const mixed = mixOf(each[0].o.request.incident) === 'mixed'
  const out = (o?: Option) => new Map(o?.runs.flatMap((r) => (r.summary?.incident ? [[r.seed, r.summary.incident.last_out] as const] : [])))
  const [without, led] = [out(options.find((o) => o.request.mode === 'nearest')), out(options.find((o) => o.request.mode === 'led'))]
  const pairs = [...led].flatMap(([seed, t]) => (without.has(seed) ? [without.get(seed)! - t] : []))
  const [least, most] = [Math.min(...pairs), Math.max(...pairs)]
  return <section>
    <h2>{mixed ? 'Khi có cháy và vật rơi' : 'Khi vật rơi chặn lối'}</h2>
    <div className="scroll" tabIndex={0} role="region" aria-label="Có LED và không LED"><table>
      <thead><tr><th />{each.map(({ o }) => <th key={o.id}>{o.request.mode === 'led' ? 'LED đổi hướng' : 'Không có LED'}</th>)}</tr></thead>
      <tbody>
        <tr><th scope="row">Người cuối ra được, trung bình</th>{each.map(({ o, s }) => <td key={o.id}>{clock(s.last_out)}</td>)}</tr>
        <tr><th scope="row">Người cuối ra được, lâu nhất</th>{each.map(({ o, s }) => <td key={o.id}>{clock(s.last_max)}</td>)}</tr>
        <tr><th scope="row">Đang ở đúng chỗ {mixed && 'cháy hoặc '}vật rơi</th>{each.map(({ o, s }) => <td key={o.id} className={s.hit ? 'bad' : ''}>{vi(s.hit, 1)} người</td>)}</tr>
        <tr><th scope="row">Bị cô lập, cần cứu hộ</th>{each.map(({ o, s }) => <td key={o.id} className={s.cut_off ? 'bad' : ''}>{vi(s.cut_off, 1)} người</td>)}</tr>
        <tr><th scope="row">Đổi sang lối khác</th>{each.map(({ o, s }) => <td key={o.id}>{vi(s.rerouted, 1)} người</td>)}</tr>
        <tr><th scope="row">Số lượt</th>{each.map(({ o, s }) => <td key={o.id}>{s.runs}</td>)}</tr>
      </tbody></table></div>
    {pairs.length > 0 && <p>{pairs.length < 10 ? `Mới so được ${pairs.length} cặp lượt, cần 10 cặp để nói LED có giúp nhanh hơn không.`
      : least > 0 ? `Có LED thì người cuối ra sớm hơn ở cả ${pairs.length} cặp lượt.`
      : most < 0 ? `Có LED thì người cuối ra muộn hơn ở cả ${pairs.length} cặp lượt.`
      : `Chưa khác rõ: qua ${pairs.length} cặp lượt, có LED từ ${gapText(least)} đến ${gapText(most)}.`}</p>}
    {each.map(({ o, s }) => s.exposure && <div key={o.id}><h3>{o.request.mode === 'led' ? 'LED đổi hướng' : 'Không có LED'}: khói, khí độc và nhiệt</h3><ExposureText runs={[s.exposure]} digits={1} /></div>)}
    <p className="note">Người ở đúng chỗ {mixed && 'cháy hoặc '}vật rơi được đếm riêng, không coi là đã thoát. {each.some(({ s }) => s.exposure) ? 'Khói, khí độc và nhiệt tính theo số đã nhập, chưa tính thương tích.' : 'Mô phỏng chỉ tính việc mất lối đi, chưa tính lửa, khói và thương tích.'}</p>
  </section>
}

/** Đèn đang chỉ sang đâu, viết thành câu. */
function lampText(leds: Lamp[]) {
  const groups = new Map<string, number>()
  for (const l of leds.filter((l) => l.to !== l.aisle)) groups.set(`${l.aisle}|${l.to}|${l.shut ? 1 : 0}`, (groups.get(`${l.aisle}|${l.to}|${l.shut ? 1 : 0}`) ?? 0) + 1)
  return !groups.size ? 'LED giữ nguyên hướng.' : `LED chạy pin: ${[...groups].map(([k, n]) => {
    const [aisle, to, shut] = k.split('|')
    return `${n} đèn ở lối bậc ${aisle}${shut === '1' ? ', phía trên chỗ chặn,' : ''} chỉ sang lối ${to}`
  }).join('; ')}.`
}
const WAITING = 'LED chạy pin, đang chờ người trực xác nhận hướng mới.'

/** Đèn và các chỗ bị chặn tại thời điểm đang chiếu. */
export function LedState({ inc, now }: { inc: Incident; now: number }) {
  if ('stages' in inc) {
    const names = namesOf(inc.items)
    const stage = inc.stages.findLast((s) => s.at <= now)
    const shut = inc.items.some((h) => h.at <= now)
    return <div className="note" role="status">
      <ul className="plain">{inc.items.map((h, i) => <li key={names[i]} className={h.at <= now ? 'bad' : undefined}>{names[i]}, {isFire(h) ? RANGE(h) : `lối bậc ${h.aisle}, ${RANGE(h)}`}: {h.at <= now ? 'đã bị chặn' : `sẽ bị chặn lúc ${clock(h.at)}`}</li>)}</ul>
      {shut && inc.led && <p className="bad">{!stage || stage.lit == null || now < stage.lit ? WAITING : lampText(stage.leds)}</p>}
    </div>
  }
  if (isFire(inc)) return now < inc.at ? <p className="note" role="status">Vùng cháy sẽ chặn hàng {inc.row_from} đến {inc.row_to} lúc {clock(inc.at)}.</p>
    : <p className="bad" role="status">Vùng cháy đã chặn hàng {inc.row_from} đến {inc.row_to}. Ai đang đi về phía đó, tới gần {vi(inc.see ?? 5)} m thì đổi sang lối gần nhất còn thông.</p>
  if (now < inc.at) return <p className="note" role="status">Vật sẽ rơi xuống lối bậc {inc.aisle}, {RANGE(inc)}, lúc {clock(inc.at)}.</p>
  return <p className="bad" role="status">Mất điện, lối bậc {inc.aisle} bị chặn ở {RANGE(inc)}. {!inc.led ? 'Không có LED, khán giả tới gần hoặc gặp người quay lại mới biết.'
    : inc.lit == null || now < inc.lit ? WAITING : lampText(inc.leds)}</p>
}

/** Vòng ngược của bản sao số: báo chỗ bị chặn, máy tính hướng đèn, người trực xác nhận rồi đèn mới đổi. */
export function LedDesk({ scenario, run, now, layout, rows, order, onOrder }: {
  scenario: string; run: Run; now: number; layout: Layout; rows: number; order: Order | null; onOrder: (o: Order | null) => void
}) {
  const [place, setPlace] = useState<Omit<Fallen, 'at'>>({ aisle: 1, row_from: Math.ceil(rows / 2), row_to: Math.min(rows, Math.ceil(rows / 2) + 2) })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function ask(path: string, body: unknown) {
    setBusy(true)
    setError('')
    try { onOrder(await call<Order>(`/scenarios/${scenario}/leds${path}`, body)) } catch (e) { setError((e as Error).message) }
    setBusy(false)
  }
  const turned = order?.leds.filter((l) => l.to !== l.aisle) ?? []
  return <div className="whatif">
    <h3>Báo vật rơi và đổi hướng LED</h3>
    <FallenFields value={place} layout={layout} rows={rows} onChange={setPlace} />
    <div className="doors">
      <button type="button" disabled={busy} onClick={() => ask('', { ...place, run_id: run.id, at: now })}>Tính hướng đèn lúc {clock(now)}</button>
      {order?.status === 'proposed' && <button type="button" className="primary" disabled={busy} onClick={() => ask('/confirm', {})}>Xác nhận, đổi hướng đèn</button>}
      {order && <button type="button" onClick={() => onOrder(null)}>Bỏ khỏi hình</button>}
    </div>
    {order && <p role="status">{order.status === 'confirmed' ? 'Đã phát lệnh cho bộ điều khiển đèn. ' : 'Đề xuất, đèn chưa đổi. '}
      {turned.length ? `${turned.length} trong ${order.leds.length} đèn chỉ sang lối bậc khác` : 'Mọi đèn giữ nguyên hướng'}, tính cho {vi(order.people)} người còn trong khán đài.</p>}
    {error && <p className="error" role="alert">{error}</p>}
    <p className="note">Vị trí người lấy từ lượt mô phỏng đang chiếu. Chưa nối đèn thật: bộ điều khiển đèn sẽ đọc lệnh ở /scenarios/…/leds, chỉ thấy lệnh đã xác nhận.</p>
  </div>
}

export function FallenFields<T extends Omit<Fallen, 'at'>>({ value, layout, rows, onChange }: {
  value: T; layout: Layout; rows: number; onChange: (v: T) => void
}) {
  const pick = (n: number, from = 1) => Array.from({ length: n - from + 1 }, (_, i) => <option key={i} value={from + i}>{from + i}</option>)
  // đổi chỗ thì bên đã chọn có thể không còn nghĩa
  const set = (v: T) => onChange(v.side && !besideWell(layout, v) ? { ...v, side: '' } : v)
  return <div className="doors">
    <label>Lối bậc <select value={value.aisle} onChange={(e) => set({ ...value, aisle: +e.target.value })}>{pick(layout.aisles.length)}</select></label>
    <label>từ hàng <select value={value.row_from} onChange={(e) => set({ ...value, row_from: +e.target.value, row_to: Math.max(value.row_to, +e.target.value) })}>{pick(rows)}</select></label>
    <label>đến hàng <select value={value.row_to} onChange={(e) => set({ ...value, row_to: +e.target.value })}>{pick(rows, value.row_from)}</select></label>
    {besideWell(layout, value) && <label>chặn <select value={value.side ?? ''} onChange={(e) => onChange({ ...value, side: e.target.value as Fallen['side'] })}>
      <option value="">cả lòng thang và hai lối phụ</option><option value="trai">lối phụ bên trái</option><option value="phai">lối phụ bên phải</option></select></label>}
  </div>
}
