/** Quay một lượt từ đầu tới hết rồi tự lưu file.
 * Nhận: đồng hồ phát lại, giây cuối, chữ ghi trên hình lúc này. Trả: đang quay hay không, nút bật tắt. */
import { useEffect, useEffectEvent, useRef, useState } from 'react'
import { coreOf, mixOf, placesOf, vi, WORDS } from './api'
import type { Incident, TierOption } from './api'
import { canFilm, saveFilm, startFilm } from './film'
import type { Caption } from './film'
import type { usePlayer } from './player'
import { tween } from './tween'
import { wayName } from './whole'

const HOLD = 2500 // mili giây đứng lại ở hình cuối

export function useFilm(player: ReturnType<typeof usePlayer>, end: number, caption: () => Caption) {
  const [on, setOn] = useState(false)
  const [error, setError] = useState('')
  const stop = useRef<(() => Promise<Blob>) | null>(null)
  const told = useEffectEvent(caption)
  const begin = useEffectEvent(() => {
    const canvas = document.querySelector<HTMLCanvasElement>('.stage canvas')
    if (!canvas) return
    player.setNow(0)
    player.setPlaying(true)
    stop.current = startFilm(canvas, () => told())
  })
  const finish = useEffectEvent(() => {
    player.setPlaying(false)
    const [c, take] = [caption(), stop.current]
    stop.current = null
    take?.().then((film) => saveFilm(film, `${c.title} ${c.mode}`, `seed-${c.seed}`))
      .catch(() => setError('Chưa quay được video. Tải lại trang rồi quay lại, hoặc dùng Chrome, Edge bản mới.'))
  })
  useEffect(() => {
    if (!on) return
    begin()
    return () => finish()
  }, [on])
  const over = on && player.now >= end
  useEffect(() => {
    if (!over) return
    return tween(HOLD, (part) => { if (part === 1) setOn(false) })
  }, [over])
  return { on, error, toggle() {
    setError('')
    setOn(!on)
  } }
}

/** Quay một lượt chạy chung cả khán đài, dùng ở luồng năm bước và ở trang số liệu. Trả thêm chỗ máy quay cần bay tới. */
export function useTierFilm({ player, end, option, run, left, limit, ready, note, warn }: {
  player: ReturnType<typeof usePlayer>; end: number; option?: TierOption; run?: TierOption['runs'][number]; left: number; limit?: number; ready: boolean; note?: string; warn?: boolean }) {
  const now = Math.min(player.now, end)
  // người ở đúng chỗ sự cố biến khỏi khung hình từ lúc nó xảy ra
  const event = placesOf(option?.incident)[0]?.at ?? 40
  const hit = run?.incident && now >= event ? run.incident.hit : 0
  const film = useFilm(player, end, () => ({
    title: option!.name + (option!.share < 1 ? `, thử với ${vi(option!.share * 100)}% khán giả` : ''), mode: wayName(option!), now, end, left, hit, hitText: hit ? WORDS[mixOf(run!.incident as unknown as Incident)].hit : '', people: option!.people, limit, seed: run!.seed, rate: player.rate, note, warn,
    source: `Chiếu lại từ kết quả mô phỏng, thời gian trên hình là thời gian mô phỏng. Seed ${run!.seed}, lõi ${coreOf(run!.engine_version ?? '')}, mã lượt ${run!.id.slice(0, 8)}` }))
  const near = !!option?.incident || !!option?.shut.length
  // nhìn từ sân cho thấy đủ khán giả, lại gần chỗ có chuyện, rồi nhìn từ hành lang tới lúc hết người
  // mở mọi lối thì nhìn đủ các khu trước, chỉ lại gần một khu lúc các lối bậc đông
  const [from, to] = near ? [event - 15, event + 130] : [120, 230]
  const tour: 'open' | 'near' | 'whole' | undefined = !film.on ? undefined : now < event - 15 ? 'open' : now >= from && now < to ? 'near' : 'whole'
  return { tour, film: run && ready && canFilm() ? film : undefined }
}
