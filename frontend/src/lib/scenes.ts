/** Sự cố đang ở giai đoạn nào tại giây đang chiếu. Không dính tới three.js, để trang mở nhanh khi chưa cần 3D.
 * Nhận: sự cố trong kết quả, giây đang chiếu. Trả: từng chỗ để vẽ, giai đoạn, mốc khói. */
import { isFire, placesOf } from './api'
import type { Air, Hazard, Incident, Scene } from './api'
import { namesOf } from './hazards'

export type Phase = 'before' | 'fallen' | 'lit'
export const phaseOf = (inc: Scene | undefined, now: number): Phase =>
  !inc || now < inc.at ? 'before' : inc.lit != null && now >= inc.lit ? 'lit' : 'fallen'

/** Tách sự cố thành từng chỗ để vẽ. Nhiều chỗ thì đèn lấy theo chặng đang diễn ra. */
export function scenesOf(inc: Incident | null | undefined, now: number): Scene[] {
  if (!inc) return []
  if (!('stages' in inc)) return [inc]
  const plain = { led: inc.led, lit: null, leds: [], power: null }
  const names = namesOf(inc.items)
  const stage = inc.stages.findLast((s) => s.at <= now) ?? inc.stages[0]
  return [...inc.items.map((h, i): Scene => ({ ...h, ...plain, name: names[i] })),
    ...(stage?.leds.length ? [{ aisle: 0, row_from: 0, row_to: 0, ...plain, ...stage, area: [] } as Scene] : [])]
}

/** Mốc khói đang có hiệu lực, cùng cách lấy với evac/exposure.py. */
export const airAt = (air: Air | null | undefined, now: number) => air?.levels.findLast((v) => v.at <= now)

/** Kết quả lượt chạy không chép lại số khói đã nhập, nên lấy từ kịch bản, đúng thứ tự từng chỗ. */
export function withAir(inc: Incident | null | undefined, asked: Hazard | null | undefined): Incident | undefined {
  if (!inc) return undefined
  const from = placesOf(asked)
  const fill = <T extends object>(h: T, i: number): T => {
    const source = from[i]
    return isFire(h) && !h.air && isFire(source) && source.air ? { ...h, air: source.air } : h
  }
  return 'stages' in inc ? { ...inc, items: inc.items.map(fill) } : fill(inc, 0)
}
