/** Phiếu cho nhân viên, của một khu hay của cả khán đài thì các trang đọc cùng một dạng.
 * Nhận: phương án của máy chủ. Trả: phiếu, tên trạng thái, gửi duyệt được chưa. */
import type { Approval, Option, Spread, TierOption, Verdict } from '../../lib/api'
import { doorsRead } from '../../lib/whole'

export const STATES = { draft: 'Nháp', pending: 'Chờ duyệt', approved: 'Đã duyệt', returned: 'Trả lại' }

export type Paper = {
  id: string; title: string; created: string; people: number; blocked: string[]
  approval: Approval; stale: boolean; oldCore: boolean; verdict: Verdict
  /** Số lượt đã xếp, số lượt xong mà còn người kẹt, giờ ra hết qua các lượt */
  runs: number; stats: { stuck: number; total_time: Spread | null } | null
  href: string; film: string; why: string
}

export const paperOf = (o: Option): Paper => ({
  id: o.id, title: o.context, created: o.created, people: o.people, blocked: o.request.blocked, approval: o.approval!, stale: o.stale, oldCore: o.old_core,
  verdict: o.verdict, runs: o.runs.length, stats: o.stats, href: `#/kich-ban/${o.scenario_id}/phieu/${o.id}`, film: `#/kich-ban/${o.scenario_id}/xem`, why: `#/kich-ban/${o.scenario_id}/ket-luan`,
})

/** Phương án chạy trước khi máy chủ biết soạn phiếu cho cả khán đài thì chưa có dòng nào, coi như nháp chưa ai gửi. */
const NEW: Approval = { status: 'draft', reason: null, author_id: '' }
export function widePaper(o: TierOption): Paper {
  const done = o.runs.filter((r) => r.status === 'done')
  const times = done.filter((r) => !r.remaining).map((r) => r.total_time!)
  return {
    id: o.id, title: doorsRead(o.name), created: o.created, people: o.people, blocked: o.shut, approval: o.approval ?? NEW, stale: o.stale, oldCore: o.old_core,
    verdict: o.verdict, runs: o.runs.length, href: `#/ca-tang/${o.id}/phieu`, film: `#/ca-tang/${o.id}`, why: `#/ca-tang/${o.id}`,
    stats: done.length ? { stuck: done.length - times.length, total_time: times.length ? { mean: times.reduce((n, t) => n + t, 0) / times.length, min: Math.min(...times), max: Math.max(...times) } : null } : null,
  }
}

const waiting = (p: Paper) => p.approval.status === 'draft' || p.approval.status === 'returned'
export const isMine = (p: Paper, id: string) => !p.approval.author_id || p.approval.author_id === id
/** Gửi duyệt được khi đủ lượt, lượt nào cũng ra hết, và không phải kết quả của phiên bản mô phỏng cũ. */
export const isSendable = (p: Paper) => !p.stale && !p.oldCore && waiting(p) && p.runs >= p.verdict.needed && p.verdict.count === p.runs && !p.stats?.stuck
