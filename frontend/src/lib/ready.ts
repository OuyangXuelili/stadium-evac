/** Xét một kịch bản đã có kết quả chưa, một lần chốt còn dùng được không.
 * Nhận: kịch bản, lần chốt. Trả: đúng hoặc sai. */
import type { Headcount, ScenarioRow } from './api'

export const hasResult = (s: ScenarioRow) => Object.values(s.results).some((o) => o?.stats)
export const isUsable = (h: Headcount) => h.total != null && !h.stale
