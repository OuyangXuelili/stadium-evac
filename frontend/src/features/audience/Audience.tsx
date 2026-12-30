/** Trang số khán giả: đợt nhận qua API từ vé, cổng, camera, và các lần đã chốt.
 * Nhận: các lần chốt đã có. Trả: lần chốt mới. */
import { useState } from 'react'
import { call, GROUPS, vi } from '../../lib/api'
import type { AtRow, Group, Headcount, Me, Product } from '../../lib/api'
import { Next, RoleNote, StandPicker } from '../../components/Guide'
import { Intakes } from './Intakes'
import { isCounted, isUsable, originOf } from '../../lib/ready'
import { Form } from '../../lib/Load'

/** Nguồn của một lần chốt. Nộp file và đặt tay là cách cũ, chỉ còn để xem lại. */
const ORIGINS: Record<Headcount['source'], string> = { api: 'Nhận qua API', full: 'Kín ghế', sample: 'Dữ liệu giả lập để thử', events: 'Danh sách theo giờ', files: 'Nộp file, bản cũ', mix: 'Đặt tay từng nhóm, bản cũ' }
const clock = (m: number) => `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`
const DAY = 24 * 60
const PLACES = { in_seat: 'Ở ghế', left_seat: 'Đã rời ghế', entered: 'Vào sân, chưa ngồi', not_entered: 'Chưa vào' }
export function Groups({ groups, total }: { groups: Headcount['groups']; total: number }) {
  return <table className="groups"><tbody>{(Object.keys(GROUPS) as Group[]).filter((g) => groups?.[g]).map((g) => {
    const n = groups![g]!
    return <tr key={g}><th scope="row">{GROUPS[g]}</th><td className="num">{vi(n)}</td>
      <td className="share"><i style={{ width: `${(n / total) * 100}%` }} /></td><td className="num">{vi((n / total) * 100, 1)}%</td></tr>
  })}</tbody></table>
}

export function Choose({ item, reload }: { item: Headcount; reload: () => void }) {
  const inside = item.scanned ?? item.sold ?? 0
  const seen = item.camera ?? 0
  return <div className="choose">
    <p className="bad"><strong>Vé và camera lệch {vi(Math.abs((seen - inside) / inside) * 100, 1)}%, quá ngưỡng 5%.</strong> {seen < inside
      ? 'Có thể khách còn ở hành lang, hoặc camera đếm sót.' : 'Có thể có người ngồi sai khán đài, hoặc camera đếm trùng.'}</p>
    <Form button="Chốt số người" save={async (v) => {
      await call(`/headcounts/${item.id}/choose`, Object.fromEntries(v))
      reload()
    }}>
      <label><span>Dùng số của</span><select name="source"><option value="tickets">Vé: {vi(inside)} người</option><option value="camera">Camera: {vi(seen)} người</option></select></label>
      <label><span>Lý do</span><input type="text" name="reason" required minLength={3} maxLength={500} /></label>
    </Form>
  </div>
}

/** Đổi giờ sự cố thì danh sách khách đổi theo. */
function AtTime({ item, me, reload }: { item: Headcount; me: Me; reload: () => void }) {
  const [first, last] = item.events as [number, number]
  const [at, setAt] = useState(clock(last % DAY))
  // trận qua nửa đêm: 00:05 nằm trước giờ đầu tiên có dữ liệu thì hiểu là của ngày hôm sau
  const moment = (text: string) => {
    const [h, m] = text.split(':').map(Number)
    const found = h * 60 + m
    return clock(found < first && found + DAY <= last ? found + DAY : found)
  }
  const [found, setFound] = useState<{ at: string; rows: AtRow[] } | null>(null)
  const states = Object.keys(PLACES) as (keyof typeof PLACES)[]
  const count = (area: string, state: string) => found!.rows.filter((r) => (!area || r.area === area) && r.status === state).reduce((n, r) => n + r.people, 0)
  const areas = found ? [...new Set(found.rows.map((r) => r.area))] : []
  return <div className="choose">
    <Form button="Xem lúc này" save={async (v) => setFound(await call(`/headcounts/${item.id}/at/${moment(String(v.get('at')))}`))}>
      <label><span>Giờ xảy ra sự cố</span><input type="time" name="at" required value={at} onChange={(e) => {
        setAt(e.target.value)
        setFound(null)
      }} /><small>Có dữ liệu từ {clock(first)} đến {clock(last % DAY)}{last >= DAY && ' hôm sau'}</small></label>
    </Form>
    {found && <>
      <div className="scroll" tabIndex={0} role="region" aria-label={`Khán giả lúc ${found.at}`}><table>
        <thead><tr><th>Khu</th>{states.map((s) => <th key={s} className="num">{PLACES[s]}</th>)}</tr></thead>
        <tbody>{[...areas, ...(areas.length > 1 ? [''] : [])].map((a) => <tr key={a}><td>{a === 'chung' ? 'Cả khu' : a || 'Cộng'}</td>{states.map((s) => <td key={s} className="num">{vi(count(a, s))}</td>)}</tr>)}</tbody></table></div>
      {me.role === 'engineer' && count('', 'in_seat') > 0 && <Form button={`Dùng ${vi(count('', 'in_seat'))} người ở ghế cho kịch bản`} save={async () => {
        await call(`/headcounts/${item.id}/snapshot`, { at: found.at, name: `${item.name}, lúc ${found.at}`.slice(0, 120) })
        reload()
      }}>{null}</Form>}
    </>}
  </div>
}

export function Audience({ items, product, me, reload }: { items: Headcount[]; product: Product; me: Me; reload: () => void }) {
  async function settle(source: 'full' | 'sample', name: string) {
    const form = new FormData()
    form.set('name', name)
    form.set('source', source)
    await call('/headcounts', form)
    reload()
  }
  const ready = items.find((h) => isUsable(h) && isCounted(h))
  return <>
    <div className="head"><h1>Số khán giả<small>Số người luôn đếm từ vé hoặc camera, không gõ tay. Trận gửi dữ liệu qua API thì số tự có ở bước Số người; chưa nối thì mở một đợt nhận ở đây.</small></h1><StandPicker product={product} /></div>
    <RoleNote me={me} />
    {ready && me.role === 'engineer' && <Next text={`Số đang dùng được: ${vi(ready.total!)} người, ${originOf(ready)} (${ready.name}).`} href="#/buoc/so-nguoi" button="Dùng cho mô phỏng" />}
    <Intakes me={me} onSettled={reload} />
    {me.role === 'engineer' && <section className="panel trial">
      <h2>Thử khi chưa có trận</h2>
      <Form button="Dùng kín ghế" save={() => settle('full', 'Kín ghế')}><p><strong>Kín ghế.</strong> Trường hợp đông nhất: {vi(product.layout.seats.length)} người, đúng bằng số ghế trên mặt bằng, hệ thống tự tính.</p></Form>
      <Form button="Tạo dữ liệu giả lập" save={() => settle('sample', 'Dữ liệu giả lập')}><p><strong>Dữ liệu giả lập.</strong> Chỉ để thử, không phải số của trận nào: bán 97% vé, 3% người mua không đến, camera đếm hụt 1%.</p></Form>
    </section>}
    {!items.length && <p className="note">Chưa chốt lần nào.</p>}
    {items.map((h) => <section key={h.id} className="count">
      <div className="bar"><h2>{h.name}</h2><span className="note">{h.source === 'events' ? `Danh sách lúc ${clock(h.at!)}` : ORIGINS[h.source]}, {new Date(h.created * 1000).toLocaleString('vi')}</span></div>
      {h.stale && <p className="bad">Chốt trên mặt bằng cũ, không dùng được nữa.</p>}
      {h.source !== 'full' && h.source !== 'mix' && <dl className="facts row">
        <div><dt>Vé đã bán</dt><dd>{h.sold == null ? '–' : vi(h.sold)}</dd></div>
        <div><dt>Đã quét ở cổng</dt><dd>{h.scanned == null ? 'Không có' : vi(h.scanned)}</dd></div>
        <div><dt>Camera đếm</dt><dd>{h.camera == null ? 'Không có' : vi(h.camera)}</dd></div>
      </dl>}
      {h.total == null ? me.role === 'engineer' ? <Choose item={h} reload={reload} /> : <p className="bad">Vé và camera lệch quá 5%, chờ người điều phối chọn nguồn.</p> : <>
        <p><strong>Chốt {vi(h.total)} người</strong>{`, ${originOf(h)}`}{h.reason && `. Lý do: ${h.reason}`}</p>
        <Groups groups={h.groups} total={h.total} />
        {h.simulated !== h.total && <p className="bad">{vi(h.total - h.simulated!)} người dùng xe lăn và đi kèm chưa mô phỏng được, vì mặt bằng chưa có khu xe lăn và lối không bậc. Họ nằm trong phiếu hỗ trợ.</p>}
      </>}
      {h.events && !h.stale && <AtTime item={h} me={me} reload={reload} />}
      {h.notes.length > 0 && <ul className="notes">{h.notes.map((n) => <li key={n}>{n}</li>)}</ul>}
    </section>)}
  </>
}
