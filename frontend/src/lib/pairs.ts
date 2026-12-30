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

type Timed = { seed: number; time: number | null }
/** Cùng cách tính, cho lượt chạy chung cả khán đài: lượt có người bị chặn tại chỗ vẫn tính tới người cuối ra được. */
export function gainsOf(before: Timed[], after: Timed[]) {
  const first = new Map(before.flatMap((r) => (r.time == null ? [] : [[r.seed, r.time] as const])))
  return after.flatMap((r) => (r.time != null && first.has(r.seed) ? [first.get(r.seed)! - r.time] : []))
}
