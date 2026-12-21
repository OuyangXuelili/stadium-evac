export type Spec = {
  rows: number
  aisles: number
  seats_per_side: number
  aisle_width: number
  concourse_depth: number
  doors: number
  door_width: number
}
/** Mặt bằng đọc từ bản vẽ, đơn vị mét */
export type Drawing = {
  source: string
  concourse: Point[]
  obstacles: Point[][]
  aisles: [number, number, number][]
  seats: Point[]
  doors: Point[]
}
export type AnySpec = Spec | Drawing
export const isDrawing = (s: AnySpec): s is Drawing => 'concourse' in s
export const describe = (s: AnySpec) => isDrawing(s)
  ? `Bản vẽ ${s.source} · ${s.aisles.length} lối đi · ${s.doors.length} cửa · ${vi(s.seats.length)} chỗ`
  : `${s.rows} hàng ghế · ${s.aisles} cầu thang · ${s.doors} cửa · ${vi(s.rows * s.aisles * s.seats_per_side * 2)} chỗ`
export type Part = 'concourse' | 'aisles' | 'seats' | 'doors' | 'obstacles'
export type Imported = {
  layers: { name: string; count: number }[]
  mapping: Partial<Record<Part, string | null>>
  unit: string | null
  drawing: Drawing | null
  error: string | null
}
export type Mode = 'nearest' | 'plan' | 'reroute'
export type Plan = Record<string, string>
export type Point = [number, number]
export type Layout = {
  outline: Point[]
  holes: Point[][]
  aisles: Point[][]
  exits: Record<string, Point[]>
  bounds: [number, number, number, number]
  seats: Point[]
  zones: Record<string, number>
  suggested: Plan
}
export type OptionRequest = {
  spec: AnySpec
  blocked: string[]
  people: number | null
  mode: Mode
  plan: Plan | null
}
export type Summary = {
  total_time: number
  evacuated: number
  remaining: number
  switched: number
  half_time: number
  t95?: number
  mean_wait: number
  peak_density: number
  peak_door: string
  used: Record<string, number>
}
export type Run = {
  id: string
  seed: number
  status: 'queued' | 'running' | 'done' | 'failed' | 'canceled'
  remaining: number
  sim_time: number
  summary: Summary | null
  error: string | null
}
/** Gộp các lượt đã thoát hết; lượt còn người kẹt đếm riêng ở stuck. */
export type Stats = {
  count: number
  stuck: number
  total_time: { mean: number; min: number; max: number } | null
  half_time: number | null
  t95?: number | null
  mean_wait: number | null
  peak_density: number | null
}
export type Role = 'admin' | 'engineer' | 'reviewer' | 'viewer'
export type Me = { member_id: string; id: string; role: Role; csrf: string }
export type Item = { id: string; name: string }
export type Version = { id: string; stand_id: string; spec: AnySpec; confirmed_at: number | null }
export type Scenario = Item & { version_id: string; people: number; blocked: string[] }
export type Option = {
  scenario_id: string | null
  context?: string
  stale: boolean
  approval: null | {
    status: 'draft' | 'pending' | 'approved' | 'returned'
    reason: string | null
    author_id: string
  }
  id: string
  created: string
  request: OptionRequest
  people: number
  runs: Run[]
  stats: Stats | null
}
export type Overview = {
  venues: number; stands: number; scenarios: number; pending: number; approved: number
  stand_list: { id: string; name: string; venue: string; spec: AnySpec | null }[]
  recent: Option[]
}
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
    const message = Array.isArray(detail)
      ? detail.map((d) => String(d.msg).replace('Value error, ', '')).join('. ')
      : detail
    throw new Error(message || `Máy chủ báo lỗi ${response.status}`)
  }
  return response.json()
}

export const getLayout = (spec: AnySpec, blocked: string[], signal?: AbortSignal) =>
  call<Layout>('/layout', { spec, blocked }, signal)
export const cancelOption = (id: string) => call<Option>(`/options/${id}/cancel`, {})
export const getFrames = (id: string) => call<Frames>(`/runs/${id}/frames`)

export const MODES: Record<Mode, { name: string; hint: string }> = {
  nearest: { name: 'Đi cửa gần nhất', hint: 'Không có hướng dẫn' },
  plan: { name: 'Theo phiếu phân luồng', hint: 'Mỗi khu được chỉ một cửa' },
  reroute: { name: 'Tự đổi cửa', hint: 'Lý tưởng: ai cũng thấy hàng chờ ở mọi cửa' },
}

export function zoneName(zone: string) {
  const [aisle, half] = zone.split('-')
  return `Cầu thang ${aisle}, ${half === 'duoi' ? 'các hàng dưới' : 'các hàng trên'}`
}

export function optionName(option: Option) {
  const { blocked = [], mode = 'nearest' } = option.request
  return `${blocked.length ? `Chặn cửa ${blocked.join(', ')}` : 'Mở hết cửa'}: ${(MODES[mode]?.name ?? 'Phương án cũ').toLowerCase()}`
}

export const isActive = (o: Option) => o.runs.some((r) => r.status === 'queued' || r.status === 'running')

export const vi = (x: number, digits = 0) =>
  x.toLocaleString('vi', { minimumFractionDigits: digits, maximumFractionDigits: digits })
