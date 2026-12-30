/** Dữ liệu và lựa chọn của luồng năm bước khi chạy chung cả khán đài.
 * Nhận: các khu, bản nháp, bước đang mở. Trả: số người đem chạy, phương án đã có, lượt đang chiếu, vị trí từng người ở từng khu. */
import { useMemo, useState } from 'react'
import { call, isFire, placesOf, vi } from './api'
import type { Frames, Headcount, Incident, Intake, Place, Scene, TierArea, TierFrames, TierOption } from './api'
import { filled } from '../features/flow/draft'
import type { Draft } from '../features/flow/draft'
import { add, press, previewOf } from './hazards'
import type { Tool } from './hazards'
import { peopleAt } from './motion'
import { gainsOf } from './pairs'
import { useFrames } from './useFrames'
import { useLoad } from './useLoad'
import { alongStand, alreadyWide, codeOf, isBusy, NEEDED, pairOf, placesAt, titleOf, wayOf, wideText, withPlaces } from './whole'
import type { Way, WideCrowd } from './whole'

const FULL: WideCrowd = { name: 'Kín ghế', heads: null }
export const KEEP_FULL = 'kin-ghe'

export function useWhole({ on, areas: all, draft, change, tool, showing, intakes, film = '' }: {
  on: boolean; areas: TierArea[] | null; draft: Draft; change: (part: Partial<Draft>) => void; tool: Tool | null
  /** Đang ở bước kết quả */
  showing: boolean; intakes?: Intake[]
  /** Mã lượt người xem tự chọn để chiếu; trống thì chiếu lượt lâu nhất */
  film?: string
}) {
  const areas = useMemo(() => (all ? alongStand(all) : []), [all])
  const { data: options, error, reload } = useLoad<TierOption[]>(on ? '/product/tier/options' : null, (list) => (list.some(isBusy) ? 3000 : 0))

  // số người: trận đang gửi dữ liệu trước, không có thì kín ghế
  const live = intakes?.find((i) => !i.closed_at && i.last_received_at)
  const source = draft.head === KEEP_FULL ? undefined : draft.head ?? live?.id
  const { data: settled, reload: reloadHeads } = useLoad<({ area: string } & Headcount)[]>(on && source ? `/intakes/${source}/headcounts` : null)
  // chốt lại nhiều lần thì lấy lần cuối của mỗi khu
  const heads = settled && Object.fromEntries(settled.filter((h) => !h.stale).map((h) => [h.area, h as Headcount]))
  const match = intakes?.find((i) => i.id === source)
  const got: WideCrowd | null = match && heads && Object.keys(heads).length ? { name: match.name, heads, intake: match } : null
  const crowd = source ? got : intakes || draft.head ? FULL : null
  const torn = Object.values(crowd?.heads ?? {}).filter((h) => h.total == null)
  /** Khu chưa có ai theo dữ liệu nhận được: máy chủ sẽ hiểu là kín ghế, nên phải chặn lại chứ không chạy nhầm. */
  const empty = crowd?.heads ? areas.filter((a) => !crowd.heads![codeOf(a)]) : []
  const ready = !!crowd && !torn.length && !empty.length

  const found = useMemo(() => (crowd && ready && options ? alreadyWide(draft, crowd, areas, options) : []), [draft, crowd, ready, options, areas])

  const option = showing ? options?.find((o) => o.id === draft.scenario) : undefined
  const ways = option && options ? pairOf(option, options) : []
  const [way, setWay] = useState<Way | null>(null)
  const pairs = ways.length > 1 ? gainsOf(...ways.slice(0, 2).map((o) => o.runs.map((r) => ({ seed: r.seed, time: r.total_time }))) as [Timed[], Timed[]]) : []
  const best = ways.find((o) => o === ways[1] && pairs.length >= NEEDED && pairs.every((g) => g > 0)) ?? ways.find((o) => wayOf(o) === 'nearest' && o.runs.some((r) => r.status === 'done')) ?? ways[0]
  const shown = ways.find((o) => wayOf(o) === way) ?? best
  // chiếu lượt lâu nhất, không chọn lượt đẹp
  const run = shown?.runs.find((r) => r.id === film && r.status === 'done') ?? shown?.runs.filter((r) => r.status === 'done').reduce<TierOption['runs'][number] | undefined>((x, y) => (x && x.total_time! >= y.total_time! ? x : y), undefined)
  const { frames, error: noFrames } = useFrames<TierFrames>(run?.id)
  const incidents = useMemo(() => areas.map((a) => {
    const here = run?.incident?.by_area[codeOf(a)]
    // lượt có cháy chỉ ghi vùng cháy, còn hàng nào thì nằm ở tình huống đã đặt
    return here && { ...(option?.incident && !('items' in option.incident) ? option.incident : {}), ...run!.incident!, ...here } as unknown as Incident
  // hỏi lại tiến độ thì run là vật mới dù nội dung không đổi
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }), [areas, run?.id])
  // hỏi lại tiến độ thì phương án là vật mới; chỉ đổi khi sang phương án khác hoặc có thêm lượt xong, để 3D không dựng lại
  const ready3 = shown?.runs.filter((r) => r.status === 'done').length
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const [hotspots, shut] = useMemo(() => [shown?.hotspots, shown?.shut ?? []], [shown?.id, ready3])
  const placed = useMemo((): Scene[][] => areas.map((a) => previewOf(a.layout, placesAt(draft, codeOf(a)))), [areas, draft])

  const setPlaces = (code: string, next: Place[]) => change({ ...withPlaces(draft, code, next), scenario: null })
  const areaOf = (code: string) => areas.find((a) => codeOf(a) === code)!
  return {
    areas, options, error: error || noFrames, reload, live, crowd, torn, empty, ready, match, heads, reloadHeads, found, option, ways, pairs, shown, run, frames, incidents, placed, setWay,
    text: wideText(draft, areas),
    done: filled(draft) && (draft.kind !== 'shut' || draft.blocked.length > 0),
    /** Khu chưa chia hầm hay cầu thang riêng cho từng lối bậc thì máy chủ không thử cháy, vật rơi được. */
    can: (i: number) => areas[i].layout.tunnels,
    spot: tool ? (i: number, x: number, y: number) => {
      const a = areas[i]
      if (a.layout.tunnels) setPlaces(codeOf(a), press(a.layout, placesAt(draft, codeOf(a)), tool, x, y).items)
    } : undefined,
    addAt: (code: string) => { if (tool) setPlaces(code, add(areaOf(code).layout, placesAt(draft, code), tool)) },
    setPlaces,
    hotspots, shut,
    left: frames && Array.from({ length: Math.max(0, ...Object.values(frames.areas).map((f) => f.length)) }, (_, i) => Object.values(frames.areas).reduce((n, f) => n + (f[i]?.length ?? 0), 0)),
    settle: async (i: Intake) => {
      const { headcounts } = await call<{ headcounts: ({ area: string } & Headcount)[] }>(`/intakes/${i.id}/headcounts`, { name: i.name.slice(0, 100) })
      if (!headcounts.length) throw new Error(`Trận ${i.name} chưa có ai ở khán đài này`)
      reloadHeads()
    },
    /** Tên khu có chỗ cháy, vật rơi, để ghi trên thẻ sự cố. */
    struck: incidents.flatMap((inc, i) => (inc && ('stages' in inc ? inc.items.length : inc.area.length) ? [{ inc, area: areas[i] }] : [])),
    summary: areas.map((a) => `${titleOf(a)} ${vi(a.layout.seats.length)} ghế`).join(', '),
    fires: placesOf(option?.incident).some(isFire),
  }
}
/** Vị trí mọi người ở từng khu tại giây now. */
export function spreadAt(areas: TierArea[], run: TierOption['runs'][number] | undefined, frames: TierFrames | undefined, now: number) {
  if (!run || !frames) return undefined
  // người bị chặn tại chỗ đã rời khung hình từ lúc xảy ra sự cố, nên không còn ai khác kẹt thì khung cuối là trống
  const over = now >= run.total_time! - 0.05 && run.remaining <= (run.incident?.hit ?? 0)
  return areas.map((a) => (over ? [] : peopleAt(partOf(frames, codeOf(a)), now)))
}
/** Mỗi khu là một danh sách khung hình riêng; giữ nguyên vật để không tính lại đường đi. */
const parts = new WeakMap<TierFrames, Record<string, Frames>>()
function partOf(frames: TierFrames, code: string): Frames {
  const known = parts.get(frames) ?? {}
  parts.set(frames, known)
  return (known[code] ??= { fps: frames.fps, frames: frames.areas[code] ?? [] })
}
type Timed = { seed: number; time: number | null }
export type Whole = ReturnType<typeof useWhole>
