/** Chạy chung cả khán đài: các khu nằm liền nhau, người khu này sang được lối của khu bên.
 * Nhận: các khu, bản nháp, các phương án đã chạy. Trả: tên lối có mã khu, câu tình huống, phương án trùng, kết luận từng khu. */
import { blockedText, call, clock, doorText, hazardOf, isFire, mean1, mixOf, placesOf, vi } from './api'
import type { Hazard, Headcount, Intake, Place, TierArea, TierOption } from './api'
import { incidentOf, isPlacing, placesText, sameHazard } from '../features/flow/draft'
import type { Draft } from '../features/flow/draft'

/** Mã của lựa chọn Cả khán đài ở bước đầu. */
export const WHOLE = 'ca-khan-dai'
export const codeOf = (a: TierArea) => a.facts.place!.code
export const titleOf = (a: TierArea) => a.facts.place!.label ?? a.name
/** Xếp theo vị trí thật dọc khán đài. */
export const alongStand = (areas: TierArea[]) => areas.toSorted((a, b) => middle(a) - middle(b))
function middle({ facts, layout }: TierArea) {
  const { x, turn } = facts.place!
  const half = (layout.bounds[0] + layout.bounds[2]) / 2
  return turn ? x - half : x + half
}
/** Mọi lối ra, tên có mã khu đứng trước: A-1, A-2, VIP-1. */
export const doorsOf = (areas: TierArea[]) => areas.flatMap((a) => Object.keys(a.layout.exits).map((d) => `${codeOf(a)}-${d}`))
export const seatsOf = (areas: TierArea[]) => areas.reduce((n, a) => n + a.layout.seats.length, 0)
const chairsOf = (areas: TierArea[]) => areas.reduce((n, a) => n + a.layout.bays.reduce((k, b) => k + b.places, 0), 0)

/** Các chỗ đã đặt ở một khu. */
export const placesAt = (d: Draft, code: string) => d.items.filter((_, i) => d.where[i] === code)
/** Đổi các chỗ của một khu, các khu khác giữ nguyên. */
export function withPlaces(d: Draft, code: string, next: Place[]): Pick<Draft, 'items' | 'where'> {
  const rest = d.items.flatMap((item, i) => (d.where[i] === code ? [] : [{ item, at: d.where[i] }]))
  const all = [...rest, ...next.map((item) => ({ item, at: code }))]
  return { items: all.map((h) => h.item), where: all.map((h) => h.at) }
}

/** "Khu A: vật rơi chặn lối bậc 1, chặn lối B-2" */
export function wideText(d: Draft, areas: TierArea[]) {
  const doors = blockedText(d.blocked)
  if (!isPlacing(d) || !d.items.length) return doors
  const each = areas.flatMap((a) => {
    const here = placesAt(d, codeOf(a))
    return here.length ? [`${titleOf(a)}: ${placesText(here).replace(/^./, (c) => c.toLowerCase())}`] : []
  })
  return `${each.join('. ')}${d.blocked.length ? `, ${doors.replace('Chặn', 'chặn')}` : ''}`
}

/** Số người đem chạy. heads: lần chốt của từng khu; bỏ trống là kín ghế. */
export type WideCrowd = { name: string; heads: Record<string, Headcount> | null; intake?: Intake }
export const simulatedOf = (c: WideCrowd, areas: TierArea[]) => (c.heads ? Object.values(c.heads).reduce((n, h) => n + (h.simulated ?? 0), 0) : seatsOf(areas))
export const totalOf = (c: WideCrowd, areas: TierArea[]) => (c.heads ? Object.values(c.heads).reduce((n, h) => n + (h.total ?? 0), 0) : seatsOf(areas) + chairsOf(areas))

const same = (a: string[], b: string[]) => a.slice().sort().join() === b.slice().sort().join()
const listOf = (where: TierOption['where']) => (Array.isArray(where) ? where : where ? [where] : [])
const usable = (o: TierOption) => o.share === 1 && !o.stale && o.runs.some((r) => r.status !== 'failed' && r.status !== 'canceled')
/** Các phương án đã chạy đúng tình huống này với đúng chừng ấy người, nhiều lượt xong nhất đứng trước. Máy chủ chưa trả mã lần chốt nên phải so theo số người. */
export function alreadyWide(d: Draft, crowd: WideCrowd, areas: TierArea[], options: TierOption[]) {
  const people = simulatedOf(crowd, areas)
  const most = crowd.heads ? people : people + chairsOf(areas) // kín ghế thì máy chủ tính thêm xe lăn trong khoang
  return options.filter((o) => usable(o) && !o.old_core && o.people >= people && o.people <= most && same(o.shut, d.blocked) && sameWhere(o.incident, listOf(o.where), incidentOf(d), d.where))
    .sort((a, b) => doneOf(b) - doneOf(a))
}
function sameWhere(a: Hazard | null, at: string[], b: Hazard | null, bt: string[]) {
  const [x, y] = [placesOf(a), placesOf(b)]
  if (x.length !== y.length) return false
  const codes = [...new Set([...at, ...bt])]
  return !x.length || codes.every((c) => sameHazard(hazardOf(x.filter((_, i) => at[i] === c)), hazardOf(y.filter((_, i) => bt[i] === c))))
}
export const doneOf = (o: TierOption) => o.runs.filter((r) => r.status === 'done').length
export const isBusy = (o: TierOption) => o.runs.some((r) => r.status === 'queued' || r.status === 'running')
export type Way = 'nearest' | 'plan' | 'led' | 'first'
const WAYS: Way[] = ['nearest', 'plan', 'led', 'first']
export const wayOf = (o: Pick<TierOption, 'led' | 'plan' | 'first'>): Way => (o.led ? 'led' : o.plan ? 'plan' : o.first?.length ? 'first' : 'nearest')
/** Cách đi đem so với tự đi: có vật rơi thì đèn LED, không có sự cố thì phiếu phân luồng. Cháy chưa có cách nào hệ thống tự đề xuất. */
export const triesOf = (d: Draft): Way[] => (!isPlacing(d) || !d.items.length ? ['nearest', 'plan'] : d.items.some((h) => !isFire(h)) ? ['nearest', 'led'] : ['nearest'])
/** Mỗi cách đi lấy phương án nhiều lượt xong nhất. */
export const waysOf = (found: TierOption[]) => WAYS.flatMap((way) => found.find((o) => wayOf(o) === way) ?? [])
export const wayName = (o: Pick<TierOption, 'led' | 'plan' | 'first' | 'head_start'>) => ({ nearest: 'Khán giả tự đi', plan: 'Đi theo phiếu phân luồng', led: 'Có đèn LED đổi hướng',
  first: `Khu ${o.first?.join(', ')} ra trước, khu khác chờ ${o.head_start} giây` })[wayOf(o)]
export const wayShort: Record<Way, string> = { nearest: 'Tự đi', plan: 'Theo phiếu', led: 'Có đèn LED', first: 'Khu cháy ra trước' }
/** Các phương án cùng tình huống nhưng khác cách đi. Không so hai phiên bản mô phỏng với nhau. */
export function pairOf(o: TierOption, options: TierOption[]) {
  const twins = options.filter((t) => t.id !== o.id && wayOf(t) !== wayOf(o) && t.people === o.people && usable(t) && t.old_core === o.old_core && same(t.shut, o.shut) && sameWhere(t.incident, listOf(t.where), o.incident, listOf(o.where)))
    .sort((a, b) => doneOf(b) - doneOf(a))
  return waysOf([o, ...twins])
}

/** Xếp các lượt vào hàng đợi. Trả các phương án vừa tạo. */
export async function launchWide(d: Draft, crowd: WideCrowd, areas: TierArea[], ways: Way[]) {
  const incident = incidentOf(d)
  const headcounts = crowd.heads ? Object.fromEntries(Object.entries(crowd.heads).map(([code, h]) => [code, h.id])) : {}
  const made: TierOption[] = []
  for (const way of ways) made.push(await call<TierOption>('/product/tier/options', {
    name: `${wideText(d, areas)}, ${crowd.name.toLowerCase()}${way === 'led' ? ', có LED' : way === 'plan' ? ', theo phiếu' : ''}`.slice(0, 120), shut: d.blocked, incident,
    where: !incident ? null : d.items.length > 1 ? d.where : d.where[0], led: way === 'led', plan: way === 'plan', headcounts, share: 1, repeats: d.repeats }))
  return made
}

/** Số lượt cần để kết luận, cùng mức với chạy một khu. */
export const NEEDED = 10
/** Kết luận của máy chủ, viết cho người đọc: khu nào làm hỏng, thiếu gì. Tiêu chí là của máy chủ, giống kịch bản một khu. */
export function wideVerdict(o: TierOption, areas: TierArea[]): { tone: '' | 'good' | 'bad'; word: string; why: string } {
  const { verdict: v } = o
  const done = doneOf(o)
  const who = areas.filter((a) => v.areas[codeOf(a)] === v.state).map(titleOf).join(', ')
  if (!done) return { tone: '', word: isBusy(o) ? 'Đang chạy' : 'Chưa có kết quả', why: o.runs.find((r) => r.error)?.error ?? '' }
  const left = Object.values(o.areas).reduce((n, r) => n + r.remaining, 0)
  // vài lượt mới có người kẹt thì nói đúng mấy lượt: 1 lượt kẹt 83 người không phải là lượt nào cũng kẹt 8 người
  const kept = o.runs.filter((r) => r.status === 'done').map((r) => r.remaining).filter((n) => n > 0)
  const some = kept.length > 0 && kept.length < done ? kept.length > 1 ? `${kept.length} trong ${done} lượt còn người không tự ra được, nhiều nhất ${vi(Math.max(...kept))} người` : `1 trong ${done} lượt còn ${vi(kept[0])} người không tự ra được` : ''
  const last = left > 0 ? `${some || `Trung bình mỗi lượt còn ${mean1(left)} người không tự ra được`}, những người khác ra hết sau ${clock(slowest(o))}` : `Khán giả ra hết sau ${clock(slowest(o))}`
  switch (v.state) {
    case 'stuck': return { tone: 'bad', word: 'Không đạt', why: `${some || `${done > 1 ? 'Trung bình mỗi lượt còn' : 'Còn'} ${mean1(left)} người không tự ra được`}, cần người tới cứu.` }
    case 'over': return { tone: 'bad', word: 'Không đạt', why: `${who} có lượt vượt mốc.` }
    case 'failed': return { tone: 'bad', word: 'Chưa đủ kết quả', why: 'Có lượt lỗi hoặc đã hủy nên chưa kết luận được.' }
    case 'running': return { tone: '', word: 'Đang chạy', why: `${last}, tính theo các lượt đã xong.` }
    case 'few': return { tone: '', word: 'Chưa kết luận', why: `Cả ${done > 1 ? `${done} lượt` : 'lượt này'} đều kịp mốc, nhưng cần ${v.needed} lượt mới kết luận được.` }
    case 'unsure': return { tone: '', word: 'Chưa kết luận', why: `Lượt nào cũng kịp mốc, nhưng ${who} ra sát mốc quá, thêm vài lượt nữa mới nói chắc được.` }
    case 'done': return { tone: '', word: `Đã chạy ${done} lượt`, why: 'Các khu chưa có mốc thời gian để so.' }
    default: return { tone: 'good', word: 'Đạt', why: `Khu nào cũng ra hết trước mốc, ở cả ${done} lượt.` }
  }
}
/** Khu ra sau cùng của một phương án, theo trung bình các lượt. */
export const slowest = (o: TierOption) => Math.max(0, ...Object.values(o.areas).map((r) => r.last_out))
export const hazardWord = (o: TierOption) => (mixOf(o.incident) === 'fire' ? 'cháy' : 'vật rơi')
/** Tên cũ ghi lối theo mã máy chủ, đổi sang cách đọc. Mã kịch bản KB-01 giữ nguyên. */
export const doorsRead = (name: string) => name.replace(/\b(?!KB-)[A-Z]+-\d/g, doorText)
/** Tên cũ có chữ Cả tầng, Cả khán đài đứng đầu; ở danh sách của cả khán đài thì thừa. */
export const shortName = (o: TierOption) => doorsRead(o.name).replace(/^Cả (tầng|khán đài),? */, '').replace(/^./, (c) => c.toUpperCase())
/** Một dòng cho danh sách kết quả đã có. */
export function wideLine(o: TierOption, areas: TierArea[]) {
  const v = wideVerdict(o, areas)
  return `${v.word}${doneOf(o) ? `, khu cuối ra hết sau ${clock(slowest(o))}` : ''}`
}
