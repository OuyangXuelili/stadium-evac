/** Thanh thời gian thoát hết so với mốc.
 * Nhận: kết quả các lượt, mốc. Trả: một thanh ngang có vạch mốc. */
import { clock } from '../lib/api'
import type { Stats } from '../lib/api'

/** Khoảng thời gian thoát hết của các lượt, đặt cạnh vạch mốc. */
export function TimeBar({ outcome, limit, end }: { outcome?: { stats: Pick<Stats, 'total_time'> | null }; limit?: number; end: number }) {
  const time = outcome?.stats?.total_time
  const at = (s: number) => `${Math.min(100, (s / end) * 100)}%`
  return <div className="timebar" role="img"
    aria-label={time ? `Ra hết sau ${clock(time.min)} đến ${clock(time.max)}${limit ? `, mốc ${clock(limit)}` : ''}` : 'Chưa có kết quả'}>
    {time && <i className={limit && time.max > limit ? 'range bad' : 'range'}
      style={{ left: at(time.min), width: `max(6px, calc(${at(time.max)} - ${at(time.min)}))` }} />}
    {limit && <i className="limit" style={{ left: at(limit) }} />}
  </div>
}
