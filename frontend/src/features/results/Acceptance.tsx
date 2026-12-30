/** Kết luận của một kịch bản.
 * Nhận: các phương án đã chạy. Trả: đạt hay chưa, dùng phiếu nào, nút chạy thêm lượt khi thiếu. */
import { useState } from 'react'
import { call, clock, glue, MODES, passed, vi } from '../../lib/api'
import type { Option, Verdict } from '../../lib/api'
import { chosen, wordOf } from './chosen'

/** Máy chủ ghi mốc theo giây, đổi sang phút cho khớp chữ ở mọi chỗ khác. */
const timed = (text: string) => text.replace(/\b(\d{2,}) giây/g, (_, s) => clock(+s))

type Check = Verdict['checks'][number]
const said = (c: Check) => <span className={c.ok == null ? '' : c.ok ? 'good' : 'bad'}>{c.ok == null ? 'Chưa có' : c.ok ? 'Đạt' : 'Chưa đạt'}</span>

/** Từng tiêu chí đã xét và những điều cần xem lại. Cả khán đài thì mỗi khu một cột, máy chủ ghi tên khu ở đầu tiêu chí. */
export function Checks({ verdict: v, areas }: { verdict: Verdict; areas?: string[] }) {
  const split = v.checks.map((c) => ({ c, area: areas?.find((a) => c.name.startsWith(`${a}: `)) }))
  const names = [...new Set(split.map(({ c, area }) => (area ? c.name.slice(area.length + 2) : c.name)))]
  return <>
    <div className="scroll" tabIndex={0} role="region" aria-label="Các tiêu chí nghiệm thu">
      {areas ? <table className="by-area"><thead><tr><th>Tiêu chí</th>{areas.map((a) => <th key={a}>{a}</th>)}</tr></thead>
        <tbody>{names.map((n) => <tr key={n}><th scope="row">{timed(n[0].toUpperCase() + n.slice(1))}</th>{areas.map((a) => {
          const c = split.find((x) => x.area === a && x.c.name === `${a}: ${n}`)?.c
          return <td key={a}>{c && (c.ok == null ? <small>{c.found.replace(/^./, (x) => x.toUpperCase())}</small> : <>{said(c)}<small>{c.found === '0 lượt' ? 'chưa lượt nào ra hết để tính' : timed(c.found)}</small></>)}</td>
        })}</tr>)}</tbody></table>
        : <table><thead><tr><th>Tiêu chí</th><th>Đo được</th><th>Kết quả</th></tr></thead>
          <tbody>{v.checks.map((c) => <tr key={c.name}><th scope="row">{timed(c.name)}</th><td>{timed(c.found)}</td><td>{said(c)}</td></tr>)}</tbody></table>}
    </div>
    {v.notes.length > 0 && <><h3>Cần xem lại</h3><ul className="notes">{v.notes.map((n) => <li key={n}>{glue(n)}</li>)}</ul></>}
  </>
}

export function Acceptance({ options, engineer, reload }: { options: Option[]; engineer: boolean; reload: () => void }) {
  const [error, setError] = useState('')
  const { option, why } = chosen(options)
  if (!option) return null
  const { verdict: v, stats } = option
  const good = passed(v)
  const word = wordOf(v)
  const more = v.fit?.runs_needed && (v.state === 'unsure' || v.state === 'few') ? v.fit.runs_needed - option.runs.length : 0
  return <section className="panel acceptance">
    <h2>Kết quả nghiệm thu</h2>
    {options.some((o) => o.old_core) && <p className="bad">Kết quả này từ phiên bản mô phỏng cũ. Chạy lại cả hai cách đi rồi mới dùng để kết luận.</p>}
    <p className={`result ${good ? 'good' : word === 'Không đạt' ? 'bad' : ''}`}>{word}</p>
    <p>{v.state === 'running' ? `Đang xét cách đi: ${MODES[option.request.mode].name.toLowerCase()}.` : `Cách đi được chọn: ${MODES[option.request.mode].name.toLowerCase()}. ${why}`}{v.fit && ` Thời gian nghiệm thu ${clock(v.fit.bound)}${v.limit ? `, mốc ${clock(v.limit)}` : ''}.`}</p>
    <Checks verdict={v} />
    {v.fit && <p className="note">Trung bình {clock(v.fit.mean)}, sai số {vi(v.fit.error, 1)} giây sau {v.count} lượt
      {stats?.total_time && `, lâu nhất ${clock(stats.total_time.max)}`}. {v.fit.factor == null ? 'Đã đủ 65 lượt nên thời gian nghiệm thu là lượt lâu nhất'
      : `Thời gian nghiệm thu là trung bình cộng ${vi(v.fit.factor, 2)} lần độ lệch chuẩn`}. Mức này được đặt để 95% số lần
      sơ tán theo mô hình xong trước nó; khi kiểm tra bằng số liệu sinh ngẫu nhiên, xác suất kết luận đạt sai khoảng 5%.</p>}
    {more > 0 && engineer && !option.stale && !option.old_core && <button type="button" onClick={() => call(`/options/${option.id}/extend`, {}).then(reload).catch((e: Error) => setError(e.message))}>
      Chạy thêm {more} lượt để kết luận</button>}
    {error && <p className="error" role="alert">{error}</p>}
  </section>
}
