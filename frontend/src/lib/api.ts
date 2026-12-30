/** Gọi API, kiểu dữ liệu API trả về, và cách ghi các số thành chữ.
 * Nhận: đường dẫn, dữ liệu gửi. Trả: dữ liệu có kiểu, hoặc lỗi kèm câu báo. */
import { showsOld, withoutOld } from './old'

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
export type Mode = 'nearest' | 'plan' | 'led'
/** Khu nào đi lối ra nào */
export type Plan = Record<string, string>
export type Layout = {
  outline: Point[]
  holes: Point[][]
  aisles: Point[][]
  exits: Record<string, Point[]>
  bounds: [number, number, number, number]
  /** Mọi ghế của khu, có người hay không */
  seats: Point[]
  /** Ghế có người trong kịch bản; trang chưa gắn với kịch bản nào thì không có */
  taken?: Point[] | null
  zones: Record<string, number>
  usual: Plan
  /** Lối được phép chỉ cho từng khu */
  choices: Record<string, string[]>
  suggested: Plan
  /** Mỗi lối bậc có hầm riêng */
  tunnels: boolean
  /** Cầu thang đi xuống nằm giữa hàng ghế; khi có thì trục y đi từ sát sân lên */
  wells: Well[]
  /** Khoang xe lăn có trong mô phỏng: hai mép, mép sau, chiều sâu, số chỗ, lối ra đi cùng vạch */
  bays: { left: number; right: number; rear: number; depth: number; places: number; door: string }[]
}
/** x: trục. mouth, wall, back, landing: miệng, hết phần mở hai bên, đáy, hết chỗ rẽ phía trên */
export type Well = { x: number; aisle: number; width: number; side: number; mouth: number; wall: number; back: number; landing: number }
export type Facts = {
  limit?: number; limit_source?: string; design_seats?: number; source?: string; url?: string; slope?: number; notes?: string[]
  /** Chỗ của khu trong hệ tọa độ chung cả tầng: trục x dọc khán đài, trục y từ hành lang ra sân */
  place?: { code: string; label?: string; x: number; y: number; turn: 0 | 180 }
  /** Khoang xe lăn đề xuất, chỉ vẽ, chưa nằm trong lượt chạy */
  /** đoạn sàn nối với khu khác, trong hệ tọa độ chung */
  links?: { left: number; right: number; near: number; far: number; source: string }[]
  bays?: { left: number; right: number; near: number; far: number; places: number }[]
}
export type TierArea = {
  id: string; name: string; facts: Facts; layout: Layout
  cameras: CameraPlan
  replay: null | { scenario_id: string; name: string; people: number; old_core: boolean; hotspots: Hotspot[] | null; runs: { id: string; seed: number; total_time: number; remaining: number }[] }
}
export type WholeTier = { venue: string; areas: TierArea[] }
/** Một lượt chạy chung cả tầng. by_area: vùng bị chặn và đèn của từng khu, theo tọa độ riêng của khu */
export type TierRun = {
  id: string; seed: number; engine_version?: string; status: Run['status']; error: string | null; remaining: number; sim_time: number; total_time: number | null; chairs_waiting: number | null
  incident: null | Hazard & { led?: boolean; lit?: number | null; hit: number; cut_off: number; rerouted: number; exposure?: Exposure; by_area: Record<string, { area: Point[]; leds: Lamp[]; items?: (Place & { area: Point[] })[] }> }
}
/** Phương án chạy chung: người khu này sang được lối ra của khu bên cạnh. Tên lối có mã khu đứng trước. */
export type TierOption = {
  id: string; name: string; created: string; people: number; shut: string[]; where: string | string[] | null; incident: Hazard | null; led: boolean; share: number
  /** Theo phiếu phân luồng; khi cháy: mã các khu ra trước và số giây khu khác chờ thêm */
  plan?: boolean; first?: string[]; head_start?: number
  areas: Record<string, { people: number; limit: number | null; last_out: number; last_min: number; last_max: number; remaining: number; to_other: number; door?: number }>
  exits: Record<string, number>; hotspots: Record<string, Hotspot[]>; stuck: number; stale: boolean; old_core: boolean; runs: TierRun[]
  /** Cùng tiêu chí với kịch bản một khu, xét từng khu; khu kém nhất quyết định. areas: trạng thái riêng của mỗi khu */
  verdict: Verdict & { areas: Record<string, Verdict['state']> }
  /** Tình huống không cháy, không vật rơi thì có phiếu cho nhân viên */
  can_sheet: boolean; approval: Approval | null
}
export type TierFrames = { fps: number; areas: Record<string, Frames['frames']> }
export type Product = {
  venue: string
  stand: { id: string; name: string }
  /** Các khu đã nạp, để chọn khu cần xem */
  stands: { id: string; name: string }[]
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
  source: 'full' | 'files' | 'sample' | 'mix' | 'events' | 'api'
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
  /** Đợt nhận dữ liệu qua API mà lần chốt này lấy số từ đó. */
  intake_id?: string | null
  /** Phút đầu và phút cuối có người vào, rời ghế. */
  events: [number, number] | null | false
  at: number | null
  stale: boolean
}
/** Một trận đang gửi vé, cổng, camera qua API. Giờ tính bằng giây, trống là chưa có. */
export type Intake = { id: string; name: string; match_date: string; areas: string[]; opened_at: number; closed_at: number | null; last_received_at: number | null }
/** Dữ liệu của một đợt đã tới tới lúc này. camera ở by_area: null là lối của khu chưa gửi số nào. must_fix khác rỗng thì chưa chốt được */
export type Arrived = {
  tickets: number; events: number; camera: number; entered_without_ticket: number; must_fix: string[]
  by_area: { area: string; tickets: number; entered: number; in_seat: number; left_seat: number; camera: number | null }[]
  /** Chốt lúc này được chưa. blockers: mọi lý do chưa được. notices: chốt được nhưng nên biết */
  settlement?: { allowed: boolean; blockers: IntakeNote[]; notices: IntakeNote[] }
}
type IntakeNote = { area: string | null; code: string; reason: string }
export type Spread = { mean: number; min: number; max: number }
export type Run = {
  id: string
  seed: number
  engine_version?: string
  status: 'queued' | 'running' | 'done' | 'failed' | 'canceled'
  remaining: number
  sim_time: number
  summary: null | {
    total_time: number; remaining: number; half_time: number; t95?: number
    mean_wait: number; peak_density: number; used: Record<string, number>
    incident?: Incident & { hit: number; cut_off: number; rerouted: number; last_out: number } | null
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
/** Tên camera cho người đọc: Cam 1, Cam 2… theo thứ tự trong phương án. Mã của máy chủ (D1, Q1) chỉ dùng khi gửi dữ liệu. */
export const withNames = (all: Camera[], from = 0) => all.map((c, i) => ({ ...c, name: `Cam ${from + i + 1}` }))
export type NamedCamera = ReturnType<typeof withNames>[number]
export type SeatClass = 'vip' | 'standard' | 'wheelchair'
/** Cửa chỉ mở một phần. side là phía còn mở. */
export type Narrowed = { door: string; width: number; side: 'trai' | 'phai' }
export type Tier = 'nguy_hiem' | 'khuyet_tat' | 'vip'
/** Các đợt ra; ai không thuộc đợt nào thì ra cuối. head_start: mỗi đợt sau được báo chậm hơn chừng này giây. */
export type Priority = { order: Tier[][]; head_start: number }
/** Số người theo khu, nhóm và chỗ đang đứng tại một giờ. */
export type AtRow = { area: string; seat_class: SeatClass; status: 'in_seat' | 'left_seat' | 'entered' | 'not_entered'; person_group: Group; people: number }
/** Vật rơi chặn một khoảng lối bậc. Hàng 1 gần lối ra nhất, at là giây sau hiệu lệnh. */
export type Fallen = { aisle: number; row_from: number; row_to: number; at: number
  /** Chỉ khu có cầu thang giữa hàng ghế: vật rơi chặn một trong hai lối phụ cạnh cầu thang, bỏ trống là chặn cả bề ngang */
  side?: '' | 'trai' | 'phai' }
/** Vùng cháy chọn trên mặt bằng, mét theo trục ngang. Không đi qua được từ giây at. */
export type FireArea = { kind: 'fire'; left: number; right: number; row_from: number; row_to: number; at: number
  /** Mét, tới gần chừng này thì biết lối đã bị chặn. Lượt cũ không có, khi đó là 5. */
  see?: number
  /** Khói, khí độc, nhiệt do người dùng nhập. Không có thì chỉ tính mất lối đi. */
  air?: Air | null }
/** Đám cháy từ giây at tới mốc kế tiếp. null là chưa có số, phần đó không được tính. */
export type AirLevel = { at: number } & Record<'power' | 'reach' | 'smoke' | 'co' | 'co2' | 'o2', number | null>
/** source: số lấy từ đâu. radiative: phần công suất thành bức xạ, từ 0 đến 1. */
export type Air = { source: string; radiative: number | null; levels: AirLevel[] }
/** Bao nhiêu người đi trong khói, thấy dưới 10 m, chịu nhiệt trên 2,5 kW/m², không tự đi được vì khí độc. */
export type Exposure = Record<'in_smoke' | 'dim' | 'hot' | 'down' | 'max_dose' | 'max_heat', number>
/** Một chỗ bị chặn giữa chừng. */
export type Place = Fallen | FireArea
/** Nhiều chỗ trong một kịch bản, mỗi chỗ có giờ riêng. */
export type Several = { kind: 'several'; items: Place[] }
export type Hazard = Place | Several
const isSeveral = <T extends object>(h: T): h is Extract<T, { kind: 'several' }> => 'kind' in h && h.kind === 'several'
export const placesOf = (h?: Hazard | null): Place[] => (!h ? [] : isSeveral(h) ? h.items : [h])
/** Dạng gửi lên máy chủ: một chỗ thì gửi thẳng, để trùng với kịch bản đã lưu từ trước. */
export const hazardOf = (items: Place[]): Hazard | null => (items.length > 1 ? { kind: 'several', items } : items[0] ?? null)
/** Toàn cháy, toàn vật rơi, hay có cả hai. */
export const mixOf = (h?: Hazard | Incident | null): 'fire' | 'fallen' | 'mixed' => {
  const all = !h ? [] : isSeveral(h) ? h.items : [h]
  return all.every(isFire) ? 'fire' : all.some(isFire) ? 'mixed' : 'fallen'
}
/** Cách gọi sự cố và người bị đúng chỗ đó, dùng giữa câu. */
export const WORDS = {
  fire: { what: 'cháy', hit: 'kẹt trong vùng cháy' },
  fallen: { what: 'vật rơi', hit: 'ở đúng chỗ vật rơi' },
  mixed: { what: 'cháy và vật rơi', hit: 'ở đúng chỗ cháy hoặc vật rơi' },
}
export const isFire = (h?: object | null): h is FireArea => !!h && 'kind' in h && h.kind === 'fire'
export type Lamp = { id: string; aisle: number | string; side: 'trai' | 'phai' | 'ham'; at: Point; to: number | string; shut: boolean
  /** Mũi tên quay về đâu trên mặt bằng, vectơ đơn vị. Khu có hầm riêng không có, tự suy từ lối */
  dir?: Point }
type Seen = {
  led: boolean; area: Point[]; lit: number | null; leds: Lamp[]
  power: { count: number; watt: number; hours: number; total_watt: number; battery_wh: number } | null
}
/** Một chỗ bị chặn kèm vùng và đèn, đủ để vẽ. name: tên ghi trên hình khi có nhiều chỗ. */
export type Scene = Place & Seen & { name?: string }
/** stages: mỗi lần có thêm chỗ bị chặn thì đèn tính lại hướng. hit: chặng đó thêm bao nhiêu người ở đúng chỗ. */
export type Incident = Scene | Seen & { kind: 'several'; at: number; items: (Place & { area: Point[] })[]; stages: { at: number; lit: number | null; leds: Lamp[]; hit?: number }[] }
export type Order = Scene & Fallen & { status: 'proposed' | 'confirmed'; people: number }
export type CameraPlan = { cameras: Camera[]; count: number; view: number; angle: number; covered: number; twice: number; blind: Point[] }
/** Kết quả của một phần khán giả. limit: thời hạn riêng của khu, nếu có. */
export type Slice = { people: number; total_time: Spread; t95: number; limit?: number; within?: boolean; remaining?: number }
/** Cách đi của một nhóm người: tốc độ đường phẳng, lúc đứng dậy, số người đổi lối, số người có cặp và bị cách xa. Lượt cũ không có. */
export type GroupSlice = Slice & { speed?: number; start?: number; switched?: number; paired?: number; apart?: number }
export type Stats = {
  incident?: { runs: number; hit: number; cut_off: number; rerouted: number; last_out: number; last_max: number; exposure?: Exposure | null } | null
  hotspots: Hotspot[] | null
  count: number
  stuck: number
  total_time: Spread | null
  half_time: number | null
  t95: number | null
  mean_wait: number | null
  peak_density: number | null
  groups: Partial<Record<Group, GroupSlice>>
  areas: Record<string, Slice>
  classes: Partial<Record<SeatClass, Slice>>
  ranks: Record<string, Slice>
  pairs: { count: number; max_gap: number; apart: number } | null
  /** Chỗ xe lăn, và bao nhiêu xe phải chờ nhân viên vì lối không bậc bị đóng */
  chairs?: { places: number; waiting: number } | null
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
  request: { blocked: string[]; mode: Mode; plan: Plan | null; incident?: Hazard | null; priority?: Priority | null }
  people: number
  runs: Run[]
  stats: Stats | null
  verdict: Verdict
  approval: Approval | null
  stale: boolean
  old_core: boolean // có lượt chạy bằng phiên bản mô phỏng cũ
}
export type Outcome = Pick<Option, 'id' | 'stats' | 'verdict' | 'approval' | 'old_core'>
export type ScenarioRow = {
  id: string; name: string; people: number; groups: Headcount['groups']; blocked: string[]; incident: Hazard | null; narrowed: Narrowed[]; stale: boolean
  results: Partial<Record<Mode, Outcome>>
}
export type ScenarioPage = {
  scenario: { id: string; name: string; people: number; blocked: string[]; incident: Hazard | null; narrowed: Narrowed[] | null }
  stale: boolean
  headcount: Headcount | null
  facts: Facts
  layout: Layout
  areas: { name: string; seat_class: SeatClass; doors: string[]; step_free: boolean; time_limit: number | null }[]
  version: { id: string; stand_id: string }
  cameras: CameraPlan
}
export type Seat = [number, number, number]
export type Support = {
  rows: { seat: Seat; need: 'assisted' | 'wheelchair'; mate: Seat | null; exit: string | null; staff: boolean }[]
  staff: number
  outside: number
  /** Chỗ ngồi là giả định: kín ghế, dữ liệu mẫu, hoặc chỉ có camera đếm nên không biết ai ngồi đâu */
  assumed: boolean
}
export type Role = 'admin' | 'engineer' | 'reviewer' | 'viewer'
export type Me = { member_id: string; id: string; role: Role; csrf: string }
/** Mỗi người: x, y, trạng thái (0 đang đi, 1 đứng chờ, 2 còn ngồi) */
/** Mỗi người: x, y, trạng thái, và số thứ tự nhóm theo GROUPS (lượt cũ không có). */
export type Frames = { fps: number; frames: [x: number, y: number, state: number, group?: number][][] }

/** Máy chủ chưa chạy hoặc mất mạng: nên thử lại, khác với lỗi do dữ liệu nhập. */
export class ServerDown extends Error {}

/** Dữ liệu đã tải của từng đường dẫn, để quay lại trang cũ thì hiện ngay rồi mới hỏi lại máy chủ. Ghi gì mới, đổi khu hay đổi tài khoản thì bỏ hết. */
export const loaded = new Map<string, unknown>()

let csrf = ''
export function identify(user: Me) {
  csrf = user.csrf
  loaded.clear()
}

const STAND = 'khu'
/** Khu đang xem, nhớ riêng trên từng trình duyệt. Chưa chọn thì máy chủ dùng khu mặc định. */
export function chooseStand(id: string) {
  localStorage.setItem(STAND, id)
  loaded.clear()
  window.dispatchEvent(new Event('stand'))
}

export type Queue = { queued: number; running: number; workers: number; slots: number; same_core: boolean }

/** at: hỏi cho khu khác với khu đang xem. */
export async function call<T>(path: string, body?: unknown, signal?: AbortSignal, method = 'POST', at = localStorage.getItem(STAND)): Promise<T> {
  let response: Response
  const stand: Record<string, string> = at ? { 'X-Stand': at } : {}
  try {
    response = await fetch('/api/v1' + path, {
      signal,
      ...(body === undefined
        ? { headers: stand }
        : {
            method,
            headers: {
              ...stand,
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
  if (body !== undefined) loaded.clear()
  const got = await response.json()
  return body === undefined && !showsOld() ? withoutOld(path, got) as T : got
}

export const MODES: Record<Mode, { name: string; hint: string }> = {
  nearest: { name: 'Khán giả tự đi', hint: 'Ra lối của khối mình. Lối đó bị chặn thì sang lối mở gần nhất.' },
  plan: { name: 'Theo phiếu', hint: 'Nhân viên hướng dẫn từng nửa khối đi một lối.' },
  led: { name: 'LED đổi hướng', hint: 'Khi vật rơi, đèn LED chạy pin ở lối bậc chỉ sang lối còn thông.' },
}
export const CLASSES: Record<SeatClass, string> = { vip: 'Khách VIP', standard: 'Ghế thường', wheelchair: 'Khu xe lăn' }
const TIERS: Record<Tier, string> = { nguy_hiem: 'người ở khối có cháy', khuyet_tat: 'người khó đi lại', vip: 'khách VIP' }
/** "Đợt 1: người ở khối có cháy và người khó đi lại. Mỗi đợt sau chậm hơn 30 giây" */
export const orderText = (p?: Priority | null) => (p
  ? `${p.order.map((level, i) => `Đợt ${i + 1}: ${level.map((t) => TIERS[t]).join(' và ')}`).join('. ')}. Đợt sau chậm hơn ${vi(p.head_start)} giây` : 'Mọi người ra cùng lúc')
export const narrowText = (all?: Narrowed[] | null) => (all ?? []).map((n) => `. Cửa ${n.door} chỉ mở ${vi(n.width, 2)} m`).join('')
/** Các cách đi đem so trong một kịch bản: có vật rơi thì so có LED và không LED; có cháy thì so với lúc không cháy. */
export const modesOf = (incident?: Hazard | null): Mode[] => (!incident ? ['nearest', 'plan'] : mixOf(incident) === 'fire' ? ['nearest'] : ['nearest', 'led'])
const placeText = (f: Place) => (isFire(f) ? `. Cháy ở hàng ${f.row_from} đến ${f.row_to}, từ mét ${vi(f.left, 1)} đến ${vi(f.right, 1)}, lúc ${clock(f.at)}` : `. Vật rơi chặn lối bậc ${f.aisle}, hàng ${f.row_from} đến ${f.row_to}, lúc ${clock(f.at)}`)
export const fallenText = (f?: Hazard | null) => placesOf(f).map(placeText).join('')
/** Câu ngắn nói lượt chạy chung là tình huống gì. */
export const tierText = (o: TierOption) => `${blockedText(o.shut)}${placesOf(o.incident).map((h, i) => `. Khu ${Array.isArray(o.where) ? o.where[i] : o.where}: ${placeText(h).slice(2)}`).join('')}${o.led ? ', có LED đổi hướng' : ''}`
/** Chênh lệch giây: số dương là LED nhanh hơn. */
export const gapText = (s: number) => (Math.round(s) === 0 ? 'bằng nhau' : `${s > 0 ? 'nhanh hơn' : 'chậm hơn'} ${Math.abs(Math.round(s))} giây`)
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
/** Tên lối để đọc: "2", "A2", "VIP 1". Mã máy chủ dùng là A-2, VIP-1. */
export const doorText = (code: string) => code.replace(/^(?:(\w+)-)?xe-lan-(\d+)$/, (_, area?: string, n?: string) => `Khoang xe lăn ${n}${area ? ` khu ${area}` : ''}`).replace(/^(\w)-/, '$1').replace('-', ' ')
export const blockedText = (blocked: string[]) => (blocked.length ? `Chặn lối ${blocked.map(doorText).join(', ')}` : 'Mở mọi lối ra')
export const isActive = (o: Option) => o.verdict.state === 'running'

export const vi = (x: number, digits = 0) =>
  x.toLocaleString('vi', { minimumFractionDigits: digits, maximumFractionDigits: digits })
/** Số trung bình: 18 chứ không 18,0; 7,3 thì giữ một số lẻ. */
/** Số người trung bình các lượt, viết tròn người: 7,3 người thì không ai hình dung được. */
/** Số người trung bình: tròn thì bỏ phần lẻ, "0 người" chứ không "0,0 người". */
export const many = (x: number) => vi(x, Math.abs(x - Math.round(x)) < 0.05 ? 0 : 1)
/** Giữ "lối bậc 2", "khu A" trên cùng một dòng. */
export const glue = (text: string) => text.replace(/(lối bậc|lối ra|lối|khối|khu|hàng|tới|đến) (?=[\dA-Z])/gi, (_, w: string) => `${w.replace(' ', '\u00a0')}\u00a0`)
export const mean1 = (x: number) => (x > 0 && x < 1 ? 'chưa tới 1' : vi(Math.round(x)))
/** 443 thành "7 phút 23 giây" */
export function clock(seconds: number) {
  const s = Math.round(seconds)
  const minutes = Math.floor(s / 60)
  return [minutes && `${minutes}\u00a0phút`, (s % 60 || !minutes) && `${s % 60}\u00a0giây`].filter(Boolean).join(' ')
}
export const passed = ({ state }: Verdict) => state === 'ok' || state === 'noted'
export function verdictText({ state, limit, within, count, needed, fit, notes }: Verdict, stats: Pick<Stats, 'stuck' | 'total_time'> | null) {
  const longest = stats?.total_time?.max
  switch (state) {
    case 'running': return 'Đang chạy'
    case 'stuck': return `Không đạt: ${stats?.stuck} lượt có người không ra được`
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
/** Giờ trong ngày của một mốc tính bằng giây. */
export const hour = (at: number) => new Date(at * 1000).toLocaleTimeString('vi', { hour: '2-digit', minute: '2-digit' })
/** 12 ký tự đầu của mã lõi, cùng cách ghi với tài liệu kiểm chứng. */
export const coreOf = (version: string) => version.split('/').at(-1)!.slice(0, 12)
