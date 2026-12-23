export type Point = [number, number]
/** Mặt bằng đọc từ bản vẽ, đơn vị mét */
export type Drawing = {
  source: string
  concourse: Point[]
  obstacles: Point[][]
  aisles: [number, number, number][]
  seats: Point[]
  doors: Point[]
}
export type Part = 'concourse' | 'aisles' | 'seats' | 'doors' | 'obstacles'
export type Imported = {
  layers: { name: string; count: number }[]
  mapping: Partial<Record<Part, string | null>>
  unit: string | null
  drawing: Drawing | null
  error: string | null
}
export type Mode = 'nearest' | 'plan'
/** Khu nào đi lối ra nào */
export type Plan = Record<string, string>
export type Layout = {
  outline: Point[]
  holes: Point[][]
  aisles: Point[][]
  exits: Record<string, Point[]>
  bounds: [number, number, number, number]
  seats: Point[]
  zones: Record<string, number>
  usual: Plan
  /** Lối được phép chỉ cho từng khu */
  choices: Record<string, string[]>
  suggested: Plan
}
export type Facts = {
  limit?: number; limit_source?: string; design_seats?: number; source?: string; url?: string; slope?: number; notes?: string[]
}
export type Product = {
  venue: string
  stand: { id: string; name: string }
  version_id: string
  confirmed_at: number
  facts: Facts
  rows: number
  blocks: number
  layout: Layout
}
export type Group = 'adult' | 'young' | 'older' | 'child' | 'assisted' | 'wheelchair'
export type Headcount = {
  id: string
  name: string
  source: 'full' | 'files' | 'sample'
  created: number
  sold: number | null
  scanned: number | null
  camera: number | null
  chosen: 'tickets' | 'camera' | 'full' | null
  reason: string | null
  notes: string[]
  groups: Partial<Record<Group, number>> | null
  total: number | null
  simulated: number | null
  stale: boolean
}
type Spread = { mean: number; min: number; max: number }
export type Run = {
  id: string
  seed: number
  status: 'queued' | 'running' | 'done' | 'failed' | 'canceled'
  remaining: number
  sim_time: number
  summary: null | {
    total_time: number; remaining: number; half_time: number; t95?: number
    mean_wait: number; peak_density: number; used: Record<string, number>
    cameras?: { step: number; miss: number; real: Record<string, number[]>; seen: Record<string, number[]>; total: number; counted: number; gap: number }
  }
  error: string | null
}
/** Gộp các lượt đã thoát hết; lượt còn người kẹt đếm riêng ở stuck. */
export type Hotspot = {
  place: string; label: string; lane: boolean; runs: number; slow_runs: number; dead: boolean
  flow: number | null; last: number | null
  wait: number; queue: number; lasting: number; stuck: number; at: Point
}
export type Camera = {
  id: string; kind: 'count' | 'view'; door: string | null; at: Point; height: number
  heading: number | null; reach: number; width?: number; seats?: number
}
export type CameraPlan = { cameras: Camera[]; count: number; view: number; angle: number; covered: number; twice: number; blind: Point[] }
export type Stats = {
  hotspots: Hotspot[] | null
  count: number
  stuck: number
  total_time: Spread | null
  half_time: number | null
  t95: number | null
  mean_wait: number | null
  peak_density: number | null
  groups: Partial<Record<Group, { people: number; total_time: Spread; t95: number }>>
  pairs: { count: number; max_gap: number; apart: number } | null
}
export type Verdict = {
  state: 'running' | 'stuck' | 'failed' | 'over' | 'few' | 'ok' | 'done' | 'unsure' | 'noted'
  limit: number | null
  within: number | null
  count: number
  needed: number
  fit: null | { mean: number; spread: number; error: number; bound: number; factor: number | null; runs_needed: number; precise: boolean }
  checks: { name: string; ok: boolean | null; found: string }[]
  notes: string[]
}
export type Approval = { status: 'draft' | 'pending' | 'approved' | 'returned'; reason: string | null; author_id: string }
export type Option = {
  id: string
  scenario_id: string
  context: string
  created: string
  request: { blocked: string[]; mode: Mode; plan: Plan | null }
  people: number
  runs: Run[]
  stats: Stats | null
  verdict: Verdict
  approval: Approval | null
  stale: boolean
  old_core: boolean // có lượt chạy bằng phiên bản mô phỏng cũ
}
export type Outcome = Pick<Option, 'id' | 'stats' | 'verdict' | 'approval'>
export type ScenarioRow = {
  id: string; name: string; people: number; blocked: string[]; stale: boolean
  results: Partial<Record<Mode, Outcome>>
}
export type ScenarioPage = {
  scenario: { id: string; name: string; people: number; blocked: string[] }
  stale: boolean
  headcount: Headcount | null
  facts: Facts
  layout: Layout
  version: { id: string; stand_id: string }
  cameras: CameraPlan
}
type Seat = [number, number, number]
export type Support = {
  rows: { seat: Seat; need: 'assisted' | 'wheelchair'; mate: Seat | null; exit: string | null; staff: boolean }[]
  staff: number
  outside: number
}
export type Role = 'admin' | 'engineer' | 'reviewer' | 'viewer'
export type Me = { member_id: string; id: string; role: Role; csrf: string }
/** Mỗi người: x, y, trạng thái (0 đang đi, 1 đứng chờ, 2 còn ngồi) */
export type Frames = { fps: number; frames: [number, number, number][][] }

/** Máy chủ chưa chạy hoặc mất mạng: nên thử lại, khác với lỗi do dữ liệu nhập. */
export class ServerDown extends Error {}

let csrf = ''
export function identify(user: Me) { csrf = user.csrf }

export async function call<T>(path: string, body?: unknown, signal?: AbortSignal, method = 'POST'): Promise<T> {
  let response: Response
  try {
    response = await fetch('/api/v1' + path, {
      signal,
      ...(body === undefined
        ? {}
        : {
            method,
            headers: {
              'X-CSRF-Token': path === '/auth/login' ? 'login' : csrf,
              ...(body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
            },
            body: body instanceof FormData ? body : JSON.stringify(body),
          }),
    })
  } catch (e) {
    if (signal?.aborted) throw e
    throw new ServerDown('Không kết nối được máy chủ')
  }
  if (response.status >= 502) throw new ServerDown('Máy chủ chưa sẵn sàng')
  if (!response.ok) {
    if (response.status === 401 && path !== '/auth/login') window.dispatchEvent(new Event('expired'))
    const detail = (await response.json().catch(() => null))?.detail
    throw new Error(typeof detail === 'string' ? detail : `Máy chủ báo lỗi ${response.status}`)
  }
  return response.json()
}

export const MODES: Record<Mode, { name: string; hint: string }> = {
  nearest: { name: 'Khán giả tự đi', hint: 'Ra lối của khối mình. Lối đó bị chặn thì sang lối mở gần nhất.' },
  plan: { name: 'Theo phiếu', hint: 'Nhân viên hướng dẫn từng nửa khối đi một lối.' },
}
export const GROUPS: Record<Group, string> = {
  adult: 'Người lớn', young: 'Người trẻ', older: 'Người già', child: 'Trẻ em',
  assisted: 'Cần người đi kèm', wheelchair: 'Dùng xe lăn',
}

/** "2-trai-duoi" thành "Khối 2, nửa trái, hàng 1 đến 11" */
export function zoneName(zone: string, rows?: number) {
  const [block, ...rest] = zone.split('-')
  const side = rest.includes('trai') ? ', nửa trái' : rest.includes('phai') ? ', nửa phải' : ''
  const low = rest.includes('duoi')
  const middle = rows && Math.floor(rows / 2)
  return `Khối ${block}${side}, ${middle ? (low ? `hàng 1 đến ${middle}` : `hàng ${middle + 1} đến ${rows}`) : low ? 'các hàng gần lối ra' : 'các hàng xa lối ra'}`
}
export const seatName = ([block, row, n]: Seat) => `Khối ${block}, hàng ${row}, ghế ${n}`
export const blockedText = (blocked: string[]) => (blocked.length ? `Chặn lối ${blocked.join(', ')}` : 'Mở mọi lối ra')
export const isActive = (o: Option) => o.verdict.state === 'running'

export const vi = (x: number, digits = 0) =>
  x.toLocaleString('vi', { minimumFractionDigits: digits, maximumFractionDigits: digits })
/** 443 thành "7 phút 23 giây" */
export function clock(seconds: number) {
  const s = Math.round(seconds)
  const minutes = Math.floor(s / 60)
  return [minutes && `${minutes} phút`, (s % 60 || !minutes) && `${s % 60} giây`].filter(Boolean).join(' ')
}
export const passed = ({ state }: Verdict) => state === 'ok' || state === 'noted'
export function verdictText({ state, limit, within, count, needed, fit, notes }: Verdict, stats: Stats | null) {
  const longest = stats?.total_time?.max
  switch (state) {
    case 'running': return 'Đang chạy'
    case 'stuck': return `Không đạt: ${stats?.stuck} lượt còn người kẹt`
    case 'failed': return 'Chưa đủ kết quả: có lượt lỗi hoặc đã hủy'
    case 'over': return `Không đạt: ${count - (within ?? 0)} trong ${count} lượt vượt mốc, lâu nhất ${clock(longest ?? 0)}`
    case 'few': return `${limit ? 'Trong mốc, nhưng mới' : 'Mới'} chạy ${count} lượt. Cần ${needed} lượt để kết luận`
    case 'unsure': return `Chưa kết luận: cần thêm ${Math.max(1, fit!.runs_needed - count)} lượt`
    case 'noted': return `Đạt, có ${notes.length} việc cần xem lại`
    case 'ok': return `Đạt: cả ${count} lượt ra hết trong ${clock(limit ?? 0)}`
    default: return `Đã chạy ${count} lượt`
  }
}
export const tone = ({ state }: Verdict) =>
  state === 'ok' || state === 'noted' ? 'good' : state === 'over' || state === 'stuck' || state === 'failed' ? 'bad' : ''
