/** Trang phiếu phân luồng và phiếu hỗ trợ của một phương án.
 * Nhận: phương án, mặt bằng. Trả: hai phiếu để in, nút gửi duyệt và duyệt. */
import { useEffect, useState } from 'react'
import { blockedText, call, clock, isActive, seatName, verdictText, vi, zoneName } from '../../lib/api'
import type { Layout, Me, Option, Product, Support } from '../../lib/api'
import { Next, StandPicker } from '../../components/Guide'
import { exitColor } from '../../lib/scale'
import { STATES } from './sheet'


function Decision({ option, me, reload }: { option: Option; me: Me; reload: () => void }) {
  const [reason, setReason] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const sheet = option.approval!
  const own = me.id === sheet.author_id
  const { needed, count } = option.verdict
  const ready = option.runs.length >= needed && count === option.runs.length
  async function send(action: string) {
    setBusy(true)
    setError('')
    try {
      await call(`/options/${option.id}/${action}`, action === 'reject' ? { reason } : {})
      reload()
    } catch (e) { setError((e as Error).message) }
    finally { setBusy(false) }
  }
  return <div className="decision noprint">
    <strong>{STATES[sheet.status]}{option.stale && ', đã hết hiệu lực'}</strong>
    {sheet.reason && <p>Lý do trả lại: {sheet.reason}</p>}
    {!option.stale && own && me.role === 'engineer' && (sheet.status === 'draft' || sheet.status === 'returned') && (option.old_core
      ? <p className="note">Phiếu dựa trên phiên bản mô phỏng cũ. Chạy lại kịch bản rồi mới gửi duyệt được.</p> : ready
      ? <button className="primary" disabled={busy} onClick={() => send('submit')}>Gửi duyệt</button>
      : <p className="note">Gửi duyệt được khi có ít nhất {needed} lượt và lượt nào cũng ra hết.</p>)}
    {!option.stale && !own && me.role === 'reviewer' && sheet.status === 'pending' && <>
      <button className="primary" disabled={busy} onClick={() => send('approve')}>Duyệt</button>
      <input aria-label="Lý do trả lại" type="text" placeholder="Lý do trả lại" maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} />
      <button disabled={busy || !reason.trim()} onClick={() => send('reject')}>Trả lại</button>
    </>}
    {!option.stale && sheet.status === 'approved' && <button onClick={() => window.print()}>In hai phiếu</button>}
    {error && <p role="alert" className="error">{error}</p>}
  </div>
}

/** Hai phiếu đầu ra của một phương án: phân luồng và hỗ trợ. */
export function Sheets({ option, layout, rows, me, reload }: { option: Option; layout: Layout; rows: number; me: Me; reload: () => void }) {
  const [support, setSupport] = useState<Support | null>(null)
  const [error, setError] = useState('')
  const status = option.approval!.status
  useEffect(() => {
    const abort = new AbortController()
    call<Support>(`/options/${option.id}/support`, undefined, abort.signal).then(setSupport)
      .catch((e: Error) => { if (!abort.signal.aborted) setError(e.message) })
    return () => abort.abort()
  }, [option.id, status])
  const mark = option.stale ? 'Hết hiệu lực, không sử dụng' : status === 'approved' ? 'Đã duyệt' : 'Chưa duyệt, không sử dụng'
  const time = option.stats?.total_time
  const plan = Object.entries(option.request.plan ?? {}).filter(([z]) => layout.zones[z])
  return <section className="sheets">
    <div className="bar noprint"><h2>Phiếu cho nhân viên</h2></div>
    <Decision option={option} me={me} reload={reload} />
    <article className="sheet">
      <h2>Phiếu phân luồng<small>{option.context}. {mark}</small></h2>
      <p>{blockedText(option.request.blocked)}. {vi(option.people)} người.{!isActive(option) && time && ` Mô phỏng ${option.stats!.count} lượt, lâu nhất ${clock(time.max)}. ${verdictText(option.verdict, option.stats)}.`}</p>
      <table><thead><tr><th>Khu</th><th className="num">Người</th><th>Hướng dẫn đi</th></tr></thead>
        <tbody>{plan.map(([z, d]) => <tr key={z}><td>{zoneName(z, rows)}</td><td className="num">{vi(layout.zones[z])}</td>
          <td><i className="dot" style={{ background: `var(${exitColor(d)})` }} />Lối {d}{d !== z.split('-')[0] && <small>Đi ngang hàng ghế sang khối {d}</small>}</td></tr>)}</tbody></table>
    </article>
    {error && <p className="error" role="alert">{error}</p>}
    {support && <article className="sheet">
      <h2>Phiếu hỗ trợ<small>{option.context}. {mark}</small></h2>
      <p>{support.rows.length ? `${support.rows.length} người cần giúp, cần cử ít nhất ${support.staff} nhân viên.` : 'Chưa có ai đăng ký hỗ trợ.'} Đây là số tối thiểu, nhân viên vẫn phải quan sát tại chỗ.</p>
      {support.outside > 0 && <p className="bad">{support.outside} người dùng xe lăn chưa có lối ra trên mặt bằng. Phải thống nhất lối không bậc với sân trước khi dùng phiếu.</p>}
      {support.rows.length > 0 && <table><thead><tr><th>Ghế</th><th>Cần gì</th><th>Ai đi cùng</th><th>Lối</th></tr></thead>
        <tbody>{support.rows.map((r) => <tr key={r.seat.join()}><td>{seatName(r.seat)}</td>
          <td>{r.need === 'wheelchair' ? 'Dùng xe lăn' : 'Người dẫn đi'}</td>
          <td>{r.mate && seatName(r.mate)}{r.staff && <strong>{r.mate ? ', thêm nhân viên' : 'Cử nhân viên'}</strong>}</td>
          <td>{r.exit ? `Lối ${r.exit}` : 'Chưa có'}</td></tr>)}</tbody></table>}
    </article>}
  </section>
}

export function SheetList({ items, product }: { items: Option[]; product: Product }) {
  return <>
    <div className="head"><h1>Phiếu cho nhân viên<small>Phiếu phân luồng và phiếu hỗ trợ cho nhân viên tại sân. Bấm vào tên kịch bản để đọc, gửi duyệt, duyệt hoặc in.</small></h1><StandPicker product={product} /></div>
    {items.length ? <table><thead><tr><th>Kịch bản</th><th>Kết quả mô phỏng</th><th>Trạng thái</th></tr></thead>
      <tbody>{items.map((o) => <tr key={o.id}><td><a href={`#/kich-ban/${o.scenario_id}/phieu`}>{o.context}</a><small>{new Date(o.created).toLocaleString('vi')}</small></td>
        <td>{verdictText(o.verdict, o.stats)}</td><td>{STATES[o.approval!.status]}{o.stale && ', hết hiệu lực'}</td></tr>)}</tbody></table>
      : <Next text="Chưa có phiếu nào. Chạy một kịch bản có chọn cách đi “Theo phiếu” thì phiếu tự có." href="#/" button="Về trang đầu" />}
  </>
}
