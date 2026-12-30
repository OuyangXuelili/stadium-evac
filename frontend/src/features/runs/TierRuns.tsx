/** Kết quả chạy chung cả khán đài.
 * Nhận: các khu, phương án đang chọn. Trả: bảng kết quả từng khu, số người mỗi lối ra. */
import { clock, doorText, many, mixOf, vi, WORDS } from '../../lib/api'
import type { TierArea, TierOption } from '../../lib/api'
import { codeOf, titleOf } from '../../lib/whole'
import { ExposureText } from '../incidents/Smoke'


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
        const r = option.areas[codeOf(a)]
        return <tr key={a.id}><th scope="row">{titleOf(a)}</th>{!r ? <td colSpan={5}>Chưa có số</td> : <>
          <td className="whole">{vi(r.people)}</td><td>{clock(r.last_out)}{done > 1 && <small> từ {clock(r.last_min)} đến {clock(r.last_max)}</small>}</td>
          <td>{!r.limit ? 'Chưa có' : <>{clock(r.limit)}{option.share === 1 && (r.last_max > r.limit ? ', có lượt vượt' : ', kịp')}</>}</td>
          <td>{vi(r.to_other)} người</td><td className={r.remaining ? 'bad' : ''}>{many(r.remaining)} người</td></>}</tr>
      })}</tbody></table></div>
    {seen.length > 0 && <p>{WORDS[mixOf(option.incident)].hit.replace(/^./, (c) => c.toUpperCase())}: {many(mean((i) => i.hit))} người. Hết đường ra, cần cứu hộ: {many(mean((i) => i.cut_off))} người. Đổi sang lối khác: {many(mean((i) => i.rerouted))} người.</p>}
    {exposed.length > 0 && <ExposureText runs={exposed} digits={digits} />}
    {Object.keys(option.exits).length > 0 && <dl className="outs"><dt>Số người ra từng lối</dt>{Object.entries(option.exits).map(([d, n]) => <dd key={d}>{doorText(d)} <b>{vi(n)}</b></dd>)}</dl>}
    {option.stuck > 0 && <p className="bad">{option.stuck} lượt có người kẹt lại ngoài số nói trên, chưa dùng được để kết luận.</p>}
    {waiting > 0 && <p>{waiting} xe lăn ở lại khoang chờ nhân viên vì lối không bậc bị đóng.</p>}
    <p className="note">Số trung bình của {done} lượt{done < 10 && ', chưa đủ 10 lượt để kết luận'}.{option.old_core && ' Chạy bằng phiên bản mô phỏng cũ.'}{option.stale && ' Mặt bằng đã đổi từ lúc chạy.'}{option.share < 1 && ' Lượt này chỉ lấy một phần khán giả nên thời gian ngắn hơn thật.'}</p>
  </>
}
