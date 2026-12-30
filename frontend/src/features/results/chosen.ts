/** Chọn cách đi để kết luận cho một kịch bản, và chữ kết luận.
 * Nhận: các phương án đã chạy. Trả: phương án được chọn kèm lý do, chữ Đạt hay Không đạt. */
import { passed } from '../../lib/api'
import type { Option, Verdict } from '../../lib/api'
import { gains } from '../../lib/pairs'

/** Mỗi kịch bản một kết quả: lấy phiếu khi tự đi không đạt, hoặc khi phiếu nhanh hơn ở mọi cặp lượt. */
export function chosen(options: Option[]) {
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
  return { option: self, why: pairs.some((g) => g > 0) ? `${by} chưa chắc nhanh hơn: có lượt nhanh, có lượt chậm.` : `${by} không nhanh hơn.` }
}

export const wordOf = (v: Verdict) => (passed(v) ? 'Đạt' : v.state === 'over' || v.state === 'stuck' ? 'Không đạt' : v.state === 'running' ? 'Đang chạy' : 'Chưa kết luận')
