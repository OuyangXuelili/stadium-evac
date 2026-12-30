/** Ẩn kết quả cũ khỏi mọi trang: lượt chạy trên mặt bằng cũ và lượt của phiên bản mô phỏng cũ. Chỉ ẩn trên web, database giữ nguyên. */
import type { Option, ScenarioRow, WholeTier } from './api'

const KEY = 'hien-ket-qua-cu'
/** Người dùng đang bật xem lại kết quả cũ, nhớ riêng trên từng trình duyệt. */
export const showsOld = () => localStorage.getItem(KEY) === '1'
export function toggleOld() {
  if (showsOld()) localStorage.removeItem(KEY)
  else localStorage.setItem(KEY, '1')
  location.reload()
}

const isNow = (o: Pick<Option, 'stale' | 'old_core'>) => !o.stale && !o.old_core

function row(s: ScenarioRow): ScenarioRow[] {
  const all = Object.entries(s.results)
  const now = all.filter(([, o]) => !o?.old_core)
  // kịch bản chưa chạy lần nào thì vẫn hiện, để còn chạy
  return s.stale || (all.length > 0 && !now.length) ? [] : [{ ...s, results: Object.fromEntries(now) }]
}

/** Lọc câu trả lời của máy chủ theo đường dẫn. Đường dẫn khác thì trả nguyên. */
export function withoutOld(path: string, got: unknown): unknown {
  if (path === '/product/tier/options' || path === '/approvals' || /^\/scenarios\/\w+\/comparison$/.test(path)) return (got as Option[]).filter(isNow)
  if (path === '/scenarios') return (got as ScenarioRow[]).flatMap(row)
  if (/^\/scenarios\/\w+\/before-fire$/.test(path)) return got && isNow(got as Option) ? got : null
  if (path === '/product/tier') {
    const tier = got as WholeTier
    return { ...tier, areas: tier.areas.map((a) => (a.replay?.old_core ? { ...a, replay: null } : a)) }
  }
  return got
}
