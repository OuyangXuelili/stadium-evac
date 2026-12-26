/** Phần chỉ đường: việc nên làm tiếp, tài khoản này làm được gì, đang xem khu nào.
 * Nhận: người dùng, các kịch bản, các khu. Trả: một dòng chỉ dẫn kèm một nút. */
import { chooseStand } from '../lib/api'
import type { Me, Product, ScenarioRow } from '../lib/api'
import { hasResult } from '../lib/ready'

/** Một câu nói đang ở đâu, một nút để đi tiếp. */
export function Next({ text, href, button }: { text: string; href?: string; button?: string }) {
  return <div className="next" role="status">
    <p>{text}</p>
    {href && <a className="button primary" href={href}>{button}</a>}
  </div>
}

/** Trang đầu của người không lập phương án: xem kết quả nào, hoặc vì sao chưa có. */
export function NextStep({ me, items }: { me: Me; items: ScenarioRow[] }) {
  const [done] = items.filter((s) => !s.stale && hasResult(s))
  if (done) return <Next text={`Kết quả gần đây: ${done.name}.`} href={`#/kich-ban/${done.id}/xem`} button="Xem kết quả" />
  if (me.role === 'admin') return <RoleNote me={me} />
  return <Next text="Khu này chưa có kết quả. Người điều phối chạy mô phỏng xong thì kết quả hiện ở đây." />
}

/** Trang chỉ xem thì nói rõ vì sao không có nút và ai làm được. */
export function RoleNote({ me }: { me: Me }) {
  if (me.role === 'engineer') return null
  if (me.role === 'admin') return <Next text="Tài khoản này chỉ dùng để quản lý tài khoản. Muốn lập và chạy phương án thì đăng nhập bằng tài khoản Điều phối sơ tán."
    href="#/tai-khoan" button="Tạo tài khoản điều phối" />
  return <p className="note">{me.role === 'reviewer' ? 'Bạn xem được kết quả và duyệt phiếu. Tạo và chạy kịch bản là việc của người điều phối.'
    : 'Tài khoản này chỉ xem. Tạo và chạy kịch bản là việc của người điều phối.'}</p>
}

/** Đổi khu đang làm việc, có ở mọi trang phụ thuộc vào khu. */
export function StandPicker({ product }: { product: Product }) {
  if (product.stands.length < 2) return null
  return <label className="pick stand"><span>Khu đang xem</span><select value={product.stand.id} onChange={(e) => chooseStand(e.target.value)}>
    {product.stands.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
}
