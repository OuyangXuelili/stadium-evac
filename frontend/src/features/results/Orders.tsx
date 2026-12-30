/** Thứ tự cho ra và kết quả theo từng khu vé.
 * Nhận: thứ tự đang chọn, các phương án. Trả: ô chọn thứ tự, bảng thời gian từng khu. */
import { useState } from 'react'
import { CLASSES, clock, MODES, orderText, tone, verdictText, vi } from '../../lib/api'
import type { Option, Priority, SeatClass, Slice, Tier } from '../../lib/api'
import { gains } from '../../lib/pairs'

/** Các thứ tự được phép. VIP chỉ để so sánh: chưa hướng dẫn nào đã đọc cho khách VIP ra trước. */
const ORDERS: { name: string; order: Tier[][]; fire?: boolean; vip?: boolean }[] = [
  { name: 'Mọi người ra cùng lúc', order: [] },
  { name: 'Người khó đi lại ra trước', order: [['khuyet_tat']] },
  { name: 'Khối có cháy và người khó đi lại ra trước', order: [['nguy_hiem', 'khuyet_tat']], fire: true },
  { name: 'Khách VIP ra trước, chỉ để so sánh', order: [['vip']], vip: true },
  { name: 'Khối có cháy, người khó đi lại, rồi khách VIP', order: [['nguy_hiem', 'khuyet_tat'], ['vip']], fire: true, vip: true },
]

export function OrderFields({ fire, vip, value, onChange }: {
  fire: boolean; vip: boolean; value: Priority | null; onChange: (v: Priority | null) => void
}) {
  const open = ORDERS.filter((o) => (fire || !o.fire) && (vip || !o.vip))
  const at = Math.max(0, open.findIndex((o) => JSON.stringify(o.order) === JSON.stringify(value?.order ?? [])))
  return <>
    <label><span>Ai ra trước</span><select value={at} onChange={(e) => {
      const { order } = open[+e.target.value]
      onChange(order.length ? { order, head_start: value?.head_start ?? 0 } : null)
    }}>{open.map((o, i) => <option key={o.name} value={i}>{o.name}</option>)}</select></label>
    {value && <label><span>Đợt sau được báo chậm hơn (giây)</span>
      <input type="number" min={1} max={300} required value={value.head_start || ''} onChange={(e) => onChange({ ...value, head_start: e.target.valueAsNumber || 0 })} />
      <small>Chưa có nguồn cho con số này. Hãy chạy thử vài mức.</small></label>}
  </>
}

/** Mỗi thứ tự ra một dòng, so với khi mọi người ra cùng lúc ở cùng cách đi. */
export function OrderResult({ options }: { options: Option[] }) {
  const [shown, setShown] = useState('')
  const seen = new Set<string>()
  const ordered = options.filter((o) => {
    const key = JSON.stringify([o.request.mode, o.request.priority])
    return o.request.priority && !seen.has(key) && seen.add(key)
  })
  if (!ordered.length) return null
  const open = ordered.find((o) => o.id === shown) ?? ordered[0]
  return <section>
    <h2>Ai ra trước</h2>
    <div className="scroll" tabIndex={0} role="region" aria-label="So các thứ tự ra"><table>
      <thead><tr><th>Thứ tự</th><th>Cách đi</th><th className="num">Ra hết, trung bình</th><th>So với ra cùng lúc</th><th>Kết quả</th></tr></thead>
      <tbody>{ordered.map((o) => <tr key={o.id}>
        <th scope="row"><button type="button" aria-pressed={o === open} onClick={() => setShown(o.id)}>{orderText(o.request.priority)}</button></th>
        <td>{MODES[o.request.mode].name}</td><td className="num">{o.stats?.total_time ? clock(o.stats.total_time.mean) : '–'}</td>
        <td>{compared(options.find((p) => !p.request.priority && p.request.mode === o.request.mode && p.stats), o)}</td>
        <td className={tone(o.verdict)}>{verdictText(o.verdict, o.stats)}</td></tr>)}</tbody></table></div>
    {open.stats && <Slices title="Kết quả từng đợt" parts={Object.entries(open.stats.ranks).map(([k, v]) => [`Đợt ${+k + 1}`, v])} />}
  </section>
}

function compared(plain: Option | undefined, o: Option) {
  if (!plain) return 'Chưa chạy cách ra cùng lúc'
  const each = gains(plain, o)
  if (each.length < o.verdict.needed) return `Mới có ${each.length} cặp lượt, cần ${o.verdict.needed}`
  const mean = clock(Math.abs(each.reduce((a, b) => a + b, 0) / each.length))
  return each.every((g) => g > 0) ? `Nhanh hơn ${mean}` : each.every((g) => g < 0) ? `Chậm hơn ${mean}` : 'Chưa khác rõ'
}

function Slices({ title, parts }: { title: string; parts: [string, Slice][] }) {
  if (!parts.length) return null
  return <><h3>{title}</h3>
    <div className="scroll" tabIndex={0} role="region" aria-label={title}><table>
      <thead><tr><th /><th className="num">Người</th><th className="num">95% đã ra, trung bình</th><th className="num">Người cuối ra, trung bình</th><th className="num">Lâu nhất</th><th>Thời hạn riêng</th></tr></thead>
      <tbody>{parts.map(([name, p]) => <tr key={name}><th scope="row">{name}</th><td className="num">{vi(p.people)}</td><td className="num">{clock(p.t95)}</td>
        <td className="num">{clock(p.total_time.mean)}</td><td className="num">{clock(p.total_time.max)}</td>
        <td className={p.limit ? (p.within ? 'good' : 'bad') : ''}>{p.limit ? `${clock(p.limit)}: ${p.within ? 'kịp' : 'không kịp'}` : 'Không có'}</td></tr>)}</tbody></table></div></>
}

/** Kết quả theo hạng vé và theo khu. Khán đài chưa chia khu thì không hiện gì. */
export function AreaResult({ options }: { options: Option[] }) {
  const each = options.filter((o) => o.stats && Object.keys(o.stats.areas).length > 1)
  if (!each.length) return null
  return <section><h2>Theo loại vé và khu</h2>{each.map((o) => <div key={o.id}>
    <Slices title={`${MODES[o.request.mode].name}, theo loại vé`} parts={Object.entries(o.stats!.classes).map(([k, v]) => [CLASSES[k as SeatClass], v])} />
    <Slices title={`${MODES[o.request.mode].name}, theo khu`} parts={Object.entries(o.stats!.areas)} />
  </div>)}</section>
}
