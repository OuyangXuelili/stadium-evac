/** Dữ liệu của một trận đã tới những gì, xem trước khi chốt số người. Tự hỏi lại khi trận còn mở.
 * Nhận: đợt nhận, khu cần xem (trống là mọi khu), tên gọi của khu. Trả: bảng vé, cổng, camera theo khu, mọi chỗ phải sửa và điều cần lưu ý. */
import { vi } from '../../lib/api'
import type { Arrived as Got, Intake } from '../../lib/api'
import { useLoad } from '../../lib/useLoad'

export function Arrived({ item, area, nameOf = (code) => `Khu ${code}` }: { item: Intake; area?: string; nameOf?: (code: string) => string }) {
  const { data, error, reload } = useLoad<Got>(`/intakes/${item.id}/arrived`, () => (item.closed_at ? 0 : 5000))
  if (error && !data) return <p className="note">Chưa xem được dữ liệu đã tới. <button type="button" className="link" onClick={reload}>Thử lại</button></p>
  if (!data) return null
  const rows = data.by_area.filter((a) => !area || a.area === area)
  const none = [!data.tickets && 'danh sách vé', !data.events && 'lượt quét cổng', !data.camera && 'số camera đếm'].filter(Boolean)
  // máy chủ bản cũ không trả phần settlement; các chỗ phải sửa có danh sách riêng, còn thiếu dữ liệu gì thì đã nói ở dòng trên
  const here = (v: { area: string | null }) => !area || !v.area || v.area === area
  const stop = (data.settlement?.blockers ?? []).filter((v) => here(v) && !['must_fix', 'no_tickets', 'no_events'].includes(v.code))
  const notice = (data.settlement?.notices ?? []).filter(here)
  const fix = [...data.must_fix].sort((a, b) => a.localeCompare(b, 'vi', { numeric: true })) // máy chủ trả không theo thứ tự ghế
  return <section className="arrived"><h2>Dữ liệu đã tới</h2>
    <table><thead><tr><th>Khu</th><th className="num">Vé bán</th><th className="num">Qua cổng</th><th className="num">Camera</th></tr></thead>
      <tbody>{rows.map((a) => <tr key={a.area}><th scope="row">{nameOf(a.area)}</th><td className="num">{vi(a.tickets)}</td><td className="num">{vi(a.entered)}</td>
        <td className="num">{a.camera == null ? 'chưa gửi' : vi(a.camera)}</td></tr>)}</tbody></table>
    {none.length > 0 && <p className="note">Còn thiếu {none.join(', ')}.</p>}
    {data.entered_without_ticket > 0 && <p className="note">{vi(data.entered_without_ticket)} lượt quét không khớp vé nào.</p>}
    {stop.length > 0 && <ul className="notes bad">{stop.map((v) => <li key={v.reason}>{v.reason}</li>)}</ul>}
    {fix.length > 0 && <div className="error" role="alert"><strong>Bên gửi phải sửa {vi(fix.length)} chỗ rồi mới chốt được:</strong>
      <div className="many" tabIndex={0} role="region" aria-label="Các chỗ phải sửa"><ul>{fix.map((x) => <li key={x}>{x}</li>)}</ul></div></div>}
    {notice.length > 0 && <details><summary>{vi(notice.length)} điều cần lưu ý</summary><ul className="notes">{notice.map((v) => <li key={v.reason}>{v.reason}</li>)}</ul></details>}
  </section>
}
