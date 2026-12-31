/** Các cặp đi cùng của một lượt, để người xem thấy ai đi với ai và còn đi cạnh nhau không.
 * Nhận: đường đi có mã người của từng cặp, giây đang chiếu. Trả: chỗ đứng của hai người trong mỗi cặp còn đủ cả hai trên khán đài. */
import { useEffect, useState } from 'react'
import { call } from './api'
import type { Point } from './api'

type Track = { start: number; xy: Point[] }
export type Couples = { fps: number; apart: number; pairs: [number, number][]; tracks: Record<string, Track> }
export type Couple = { a: Point; b: Point; apart: boolean }

function at({ start, xy }: Track, frame: number): Point | undefined {
  const i = Math.floor(frame) - start
  const [p, q] = [xy[i], xy[i + 1] ?? xy[i]]
  const part = frame - Math.floor(frame)
  return p && [p[0] + (q[0] - p[0]) * part, p[1] + (q[1] - p[1]) * part]
}

export const couplesAt = ({ fps, apart, pairs, tracks }: Couples, now: number): Couple[] => pairs.flatMap(([one, two]) => {
  const [a, b] = [at(tracks[one], now * fps), at(tracks[two], now * fps)]
  return a && b ? [{ a, b, apart: Math.hypot(a[0] - b[0], a[1] - b[1]) > apart }] : []
})

/** Lượt không ghi đường đi của cặp thì trống, web vẫn chiếu như thường. */
export function useCouples(run?: string) {
  const [got, setGot] = useState<{ run: string; all: Couples }>()
  useEffect(() => {
    if (!run) return
    const abort = new AbortController()
    call<Couples>(`/runs/${run}/pairs`, undefined, abort.signal).then((all) => setGot({ run, all })).catch(() => {})
    return () => abort.abort()
  }, [run])
  return got && got.run === run ? got.all : undefined
}
