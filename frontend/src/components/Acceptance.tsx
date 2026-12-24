/** Kết luận của một kịch bản.
 * Nhận: các phương án đã chạy. Trả: đạt hay chưa, dùng phiếu nào, nút chạy thêm lượt khi thiếu. */
import { useState } from 'react'
import { call, clock, MODES, passed, vi } from '../lib/api'
import type { Option } from '../lib/api'
import { gains } from '../lib/pairs'

/** Mỗi kịch bản một kết quả: lấy phiếu khi tự đi không đạt, hoặc khi phiếu nhanh hơn ở mọi cặp lượt. */
function chosen(options: Option[]) {
  const self = options.find((o) => o.request.mode === 'nearest')
  const plan = options.find((o) => o.request.mode !== 'nearest')
  if (!self || !plan) return { option: self ?? plan, why: '' }
  const pairs = gains(self, plan)
  const by = plan.request.mode === 'led' ? 'LED' : 'Phiếu'
  const failed = (o: Option) => o.verdict.state === 'over' || o.verdict.state === 'stuck'
  if (failed(self) && !failed(plan)) return { option: plan, why: 'Khán giả tự đi thì không đạt.' }
  if (failed(self)) return { option: self, why: `${by === 'LED' ? 'Có LED' : 'Đi theo phiếu'} cũng không đạt.` }
  if (pairs.length < plan.verdict.needed) return { option: self, why: `Chưa đủ cặp lượt để nói ${by === 'LED' ? by : 'phiếu'} nhanh hơn.` }
  if (passed(plan.verdict) && pairs.every((g) => g > 0)) return { option: plan, why: `${by} nhanh hơn ở mọi cặp lượt.` }
  return { option: self, why: `${by} không nhanh hơn ở mọi cặp lượt.` }
}

export function Acceptance({ options, engineer, reload }: { options: Option[]; engineer: boolean; reload: () => void }) {
  const [error, setError] = useState('')
  const { option, why } = chosen(options)
  if (!option) return null
  const { verdict: v, stats } = option
  const good = passed(v)
  const word = good ? 'Đạt' : v.state === 'over' || v.state === 'stuck' ? 'Không đạt' : v.state === 'running' ? 'Đang chạy' : 'Chưa kết luận'
  const more = v.fit?.runs_needed && (v.state === 'unsure' || v.state === 'few') ? v.fit.runs_needed - option.runs.length : 0
  return <section className="panel acceptance">
    <h2>Kết quả nghiệm thu</h2>
    {options.some((o) => o.old_core) && <p className="bad">Kết quả này từ phiên bản mô phỏng cũ. Chạy lại cả hai cách đi rồi mới dùng để kết luận.</p>}
    <p className={`result ${good ? 'good' : word === 'Không đạt' ? 'bad' : ''}`}>{word}</p>
    <p>{v.state === 'running' ? `Đang xét cách đi: ${MODES[option.request.mode].name.toLowerCase()}.` : `Cách đi được chọn: ${MODES[option.request.mode].name.toLowerCase()}. ${why}`}{v.fit && ` Thời gian nghiệm thu ${clock(v.fit.bound)}${v.limit ? `, mốc ${clock(v.limit)}` : ''}.`}</p>
    <div className="scroll" tabIndex={0} role="region" aria-label="Các tiêu chí nghiệm thu">
      <table><thead><tr><th>Tiêu chí</th><th>Đo được</th><th>Kết quả</th></tr></thead>
        <tbody>{v.checks.map((c) => <tr key={c.name}><th scope="row">{c.name}</th><td>{c.found}</td>
          <td className={c.ok == null ? '' : c.ok ? 'good' : 'bad'}>{c.ok == null ? 'Chưa có' : c.ok ? 'Đạt' : 'Chưa đạt'}</td></tr>)}</tbody></table>
    </div>
    {v.notes.length > 0 && <><h3>Cần xem lại</h3><ul>{v.notes.map((n) => <li key={n}>{n}</li>)}</ul></>}
    {v.fit && <p className="note">Trung bình {vi(v.fit.mean)} giây, sai số {vi(v.fit.error, 1)} giây sau {v.count} lượt
      {stats?.total_time && `, lâu nhất ${vi(stats.total_time.max)} giây`}. {v.fit.factor == null ? 'Đã đủ 65 lượt nên thời gian nghiệm thu là lượt lâu nhất'
      : `Thời gian nghiệm thu là trung bình cộng ${vi(v.fit.factor, 2)} lần độ lệch chuẩn`}. Mức này được đặt để 95% số lần
      sơ tán theo mô hình xong trước nó; khi kiểm tra bằng số liệu sinh ngẫu nhiên, xác suất kết luận đạt sai khoảng 5%.</p>}
    {more > 0 && engineer && !option.stale && !option.old_core && <button type="button" onClick={() => call(`/options/${option.id}/extend`, {}).then(reload).catch((e: Error) => setError(e.message))}>
      Chạy thêm {more} lượt để kết luận</button>}
    {error && <p className="error" role="alert">{error}</p>}
  </section>
}
