/** So hai cách đi theo từng cặp lượt cùng seed.
 * Nhận: hai phương án. Trả: số giây chênh của từng cặp. */
import type { Option } from './api'

const escaped = (o: Option) =>
  new Map(o.runs.flatMap((r) => (r.summary && !r.summary.remaining ? [[r.seed, r.summary.total_time] as const] : [])))

/** Tự đi trừ theo phiếu, từng cặp lượt cùng seed (cùng khán giả, cùng phản ứng). Số dương là phiếu nhanh hơn. */
export function gains(self: Option, plan: Option) {
  const before = escaped(self)
  return [...escaped(plan)].flatMap(([seed, t]) => (before.has(seed) ? [before.get(seed)! - t] : []))
}
