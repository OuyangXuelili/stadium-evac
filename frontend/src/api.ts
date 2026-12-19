export type Spec = {
  rows: number
  aisles: number
  seats_per_side: number
  aisle_width: number
  concourse_depth: number
  doors: number
  door_width: number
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
  spec: Spec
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
  mean_wait: number | null
  peak_density: number | null
}
export type Option = {
  id: string
  created: string
  request: OptionRequest
  people: number
  runs: Run[]
  stats: Stats | null
}
/** Mỗi người: x, y, trạng thái (0 đang đi, 1 đứng chờ, 2 còn ngồi) */
export type Frames = { fps: number; frames: [number, number, number][][] }

/** Máy chủ chưa chạy hoặc mất mạng: nên thử lại, khác với lỗi do dữ liệu nhập. */
export class ServerDown extends Error {}

async function call<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  let response: Response
  try {
    response = await fetch('/api' + path, {
      signal,
      ...(body === undefined
        ? {}
        : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }),
    })
  } catch (e) {
    if (signal?.aborted) throw e
    throw new ServerDown('Không kết nối được máy chủ')
  }
  if (response.status >= 502) throw new ServerDown('Máy chủ chưa sẵn sàng')
  if (!response.ok) {
    const detail = (await response.json().catch(() => null))?.detail
    const message = Array.isArray(detail)
      ? detail.map((d) => String(d.msg).replace('Value error, ', '')).join('. ')
      : detail
    throw new Error(message || `Máy chủ báo lỗi ${response.status}`)
  }
  return response.json()
}

export const getLayout = (spec: Spec, blocked: string[], signal?: AbortSignal) =>
  call<Layout>('/layout', { spec, blocked }, signal)
export const createOption = (request: OptionRequest & { repeats: number }) => call<Option>('/options', request)
export const listOptions = () => call<Option[]>('/options')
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
  const { blocked, mode } = option.request
  return `${blocked.length ? `Chặn cửa ${blocked.join(', ')}` : 'Mở hết cửa'}: ${MODES[mode].name.toLowerCase()}`
}

export const isActive = (o: Option) => o.runs.some((r) => r.status === 'queued' || r.status === 'running')

export const vi = (x: number, digits = 0) =>
  x.toLocaleString('vi', { minimumFractionDigits: digits, maximumFractionDigits: digits })
