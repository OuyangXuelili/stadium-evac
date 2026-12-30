/** Xét một kịch bản đã có kết quả chưa, một lần chốt còn dùng được không.
 * Nhận: kịch bản, lần chốt. Trả: đúng hoặc sai. */
import type { Headcount, ScenarioRow } from './api'

export const hasResult = (s: ScenarioRow) => Object.values(s.results).some((o) => o?.stats)
export const isUsable = (h: Headcount) => h.total != null && !h.stale

/** Số người này đếm từ đâu, để chỗ nào ghi số thì ghi kèm nguồn. Không nguồn nào là số gõ tay, trừ bản chốt cũ kiểu mix. */
export function originOf(h: Pick<Headcount, 'source' | 'chosen' | 'scanned'>) {
  if (h.source === 'full') return 'kín ghế, tính từ số ghế trên mặt bằng'
  if (h.source === 'mix') return 'số đặt tay từ bản cũ'
  const by = h.chosen === 'camera' ? 'theo camera đếm' : h.chosen === 'tickets' ? h.scanned == null ? 'theo vé' : 'theo vé đã quét cổng' : 'vé và camera đang lệch, chưa chọn nguồn'
  return h.source === 'sample' ? `${by}, dữ liệu giả lập để thử` : by
}
/** Dùng được cho lượt chạy mới: số phải đếm từ vé, camera hoặc kín ghế. Bản đặt tay cũ chỉ còn để xem lại. */
export const isCounted = (h: Headcount) => h.source !== 'mix'
