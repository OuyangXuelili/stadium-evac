/** Phương án đang lập dở ở luồng chính, giữ lại khi mở trang khác rồi quay về.
 * Nhận: lựa chọn của từng bước. Trả: bản nháp, tên kịch bản, kịch bản đã có trùng với nó. */
import { blockedText, hazardOf, isFire, placesOf } from '../../lib/api'
import type { Hazard, Headcount, Place, Product, ScenarioRow } from '../../lib/api'
import { hasResult } from '../../lib/ready'

/** Mở hết lối, chặn lối, đang đặt vùng cháy, đang đặt chỗ vật rơi. Hai loại sau đặt chung được trong một tình huống. */
export type Kind = 'open' | 'shut' | 'fire' | 'fallen'
/** Tên và một câu giải thích của từng loại tình huống. */
export const KINDS: Record<Kind, [string, string]> = {
  open: ['Mở hết lối ra', 'Trận bình thường, để làm mốc so sánh'],
  shut: ['Chặn lối ra', 'Một hay nhiều lối không dùng được'],
  fire: ['Có cháy', 'Một hay nhiều vùng ghế không đi qua được'],
  fallen: ['Vật rơi', 'Chặn lối bậc, so có và không có đèn LED'],
}
export type Draft = {
  stand: string; kind: Kind; blocked: string[]; items: Place[]
  /** Chạy chung cả khán đài. Khi đó tên lối có mã khu, và where ghi từng chỗ trong items nằm ở khu nào */
  wide: boolean; where: string[]
  head: string | null; repeats: number
  /** Kịch bản đang xem kết quả; cả khán đài thì là mã phương án chạy chung */
  scenario: string | null
}
export const blank = (stand: string): Draft => ({ stand, kind: 'open', blocked: [], items: [], wide: false, where: [], head: null, repeats: 1, scenario: null })

const KEY = 'phuong-an-dang-lap'
/** Giữ trong thẻ trình duyệt này, nên bấm tải lại trang giữa chừng vẫn ở đúng bước. */
export function recall(who: string): Draft | null {
  try {
    const kept = JSON.parse(sessionStorage.getItem(KEY) ?? 'null') as { who: string; draft: Draft } | null
    return kept?.who === who ? { ...blank(kept.draft.stand), ...kept.draft } : null
  } catch { return null }
}
export function keep(who: string, draft: Draft) {
  try { sessionStorage.setItem(KEY, JSON.stringify({ who, draft })) } catch { /* trình duyệt chặn lưu thì chỉ mất bản nháp khi tải lại trang */ }
}

/** Đang ở tình huống cháy hoặc vật rơi. */
export const isPlacing = (d: Draft) => d.kind === 'fire' || d.kind === 'fallen'
/** Đã đặt ít nhất một chỗ, và mọi ô số của từng chỗ đã điền. */
export const filled = (d: Draft) => !isPlacing(d) || (d.items.length > 0 && d.items.every((h) => {
  const air = isFire(h) ? h.air : null
  return Object.values(h).every((v) => typeof v !== 'number' || Number.isFinite(v)) && h.at >= 1
    && (!air || (air.source.trim().length >= 3 && air.levels.every((v) => Number.isFinite(v.at))))
}))

export const incidentOf = (d: Draft): Hazard | null => (isPlacing(d) ? hazardOf(d.items) : null)
/** "Cháy ở hàng 3 đến 6; hàng 10 đến 12, vật rơi ở lối bậc 1, 3" */
export function placesText(items: Place[]) {
  const rows = items.filter(isFire).map((f) => `hàng ${f.row_from} đến ${f.row_to}`)
  const lanes = [...new Set(items.flatMap((f) => (isFire(f) ? [] : [f.aisle])))].sort((a, b) => a - b)
  const text = [rows.length && `cháy ở ${rows.join('; ')}`, lanes.length && `vật rơi chặn lối bậc ${lanes.join(', ')}`].filter(Boolean).join(', ')
  return text.charAt(0).toUpperCase() + text.slice(1)
}

export function situationText(d: Draft) {
  const doors = blockedText(d.blocked)
  return isPlacing(d) && d.items.length ? `${placesText(d.items)}${d.blocked.length ? `, ${doors.toLowerCase()}` : ''}` : doors
}
export const nameOf = (d: Draft, head: Headcount) => `${situationText(d)}, ${head.name.charAt(0).toLowerCase()}${head.name.slice(1)}`.slice(0, 120)

/** Khóa xếp theo tên, để so được dù máy chủ trả khóa theo thứ tự khác. */
const plain = (v: unknown): unknown => (Array.isArray(v) ? v.map(plain) : v && typeof v === 'object' ? Object.entries(v).filter(([, w]) => w).sort(([p], [q]) => (p < q ? -1 : 1)).map(([k, w]) => [k, plain(w)]) : v || null)
export const sameHazard = (a: Hazard | null, b: Hazard | null) => {
  // side và air bỏ trống thì máy chủ có thể trả về rỗng hoặc null, coi như nhau. Đặt trước đặt sau cũng coi như nhau
  const [x, y] = [a, b].map((h) => placesOf(h).map((p) => JSON.stringify((isFire(p) ? ['kind', 'left', 'right', 'row_from', 'row_to', 'at', 'see', 'air'] : ['aisle', 'row_from', 'row_to', 'at', 'side'])
    .map((k) => plain((p as Record<string, unknown>)[k])))).sort().join())
  return x === y
}
/** Số người từng nhóm giống nhau; nhóm không có ai coi như không ghi. */
const sameGroups = (a: Headcount['groups'], b: Headcount['groups']) => JSON.stringify(plain(a)) === JSON.stringify(plain(b))
/** Kịch bản đã có kết quả hoặc đang chạy với đúng tình huống này và đúng khán giả ấy. Cùng tổng số mà khác nhóm người thì kết quả khác, không dùng lại được. */
export const already = (d: Draft, head: Headcount, items: ScenarioRow[]) => items.filter((s) => !s.stale && (hasResult(s) || Object.values(s.results).some((o) => o?.verdict.state === 'running')) && !s.narrowed.length
  && s.people === head.simulated && sameGroups(s.groups, head.groups) && s.blocked.slice().sort().join() === d.blocked.slice().sort().join() && sameHazard(s.incident, incidentOf(d))).sort((a, b) => +hasResult(b) - +hasResult(a))[0]

/** Khu này thử được những tình huống nào: cháy và vật rơi cần mỗi lối bậc có hầm hoặc cầu thang riêng. */
export const kindsOf = ({ layout }: Product): Kind[] => ['open', 'shut', ...(layout.tunnels ? ['fire' as const, 'fallen' as const] : [])]
