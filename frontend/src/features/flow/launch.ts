/** Đưa bản nháp của luồng chính vào chạy.
 * Nhận: khu, bản nháp, số người. Trả: mã kịch bản, hàm xếp lượt. */
import { call, modesOf } from '../../lib/api'
import type { Headcount, Product } from '../../lib/api'
import { incidentOf, nameOf } from './draft'
import type { Draft } from './draft'

/** Tạo kịch bản từ bản nháp nếu chưa có, rồi xếp các lượt vào hàng đợi. Trả mã kịch bản. */
export async function launch(product: Product, draft: Draft, head: Headcount, known?: string) {
  const incident = incidentOf(draft)
  const id = known ?? (await call<{ id: string }>(`/stand-versions/${product.version_id}/scenarios`, {
    name: nameOf(draft, head), blocked: draft.blocked, headcount_id: head.id, incident, narrowed: [] })).id
  return { id, run: async () => {
    for (const mode of modesOf(incident)) await call(`/scenarios/${id}/runs`, { mode, repeats: draft.repeats, plan: null, priority: null })
  } }
}
