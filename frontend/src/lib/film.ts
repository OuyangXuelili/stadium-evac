/** Quay video ngay trong trình duyệt từ khung 3D đang chiếu, không cần cài thêm gì.
 * Nhận: khung vẽ 3D, chữ cần ghi ở từng lúc. Trả: file mp4 hoặc webm, tùy trình duyệt. Hình là đúng khung hình web đang chiếu, chỉ ghép thêm chữ. */
import { flushSync } from 'react-dom'
import { clock, vi } from './api'
import { takeOver } from './beat'
import { toMp4 } from './mp4'
import type { Shot } from './mp4'

/** Sự kiện khung 3D phát ra ngay sau mỗi lần vẽ; chỉ lúc đó mới đọc được hình của WebGL. */
export const PAINTED = 'painted'
export type Caption = { title: string; mode: string; source: string; now: number; end: number; left: number;
  /** Số người ở đúng chỗ sự cố, không còn trong hình nhưng cũng không ra được; hitText nói vì sao */
  hit: number; hitText: string; people: number; limit?: number; seed: number
  /** Chiếu nhanh mấy lần, ghi lên hình để người xem biết */
  rate: number; note?: string; warn?: boolean }

const [W, H, HEAD, FOOT] = [1600, 900, 104, 92]
const FPS = 30
const PRESS: VideoEncoderConfig = { codec: 'avc1.640028', width: W, height: H, framerate: FPS, bitrate: 6_000_000 }
const KINDS = ['video/mp4;codecs=avc1.640028', 'video/webm;codecs=vp9', 'video/webm']

/** Nhường cho trang nhận cú bấm giữa hai hình. Không dùng setTimeout vì tab ẩn bị hãm còn một lần mỗi giây. */
const breathe = () => new Promise<void>((go) => {
  const { port1, port2 } = new MessageChannel()
  port1.onmessage = () => {
    port1.close()
    go()
  }
  port2.postMessage(0)
})

export const canFilm = () => typeof MediaRecorder !== 'undefined' && KINDS.some((k) => MediaRecorder.isTypeSupported(k))

/** Bắt đầu quay. Hàm trả về dùng để kết thúc và lấy file. */
export function startFilm(canvas: HTMLCanvasElement, told: () => Caption): () => Promise<Blob> {
  const sheet = Object.assign(document.createElement('canvas'), { width: W, height: H })
  const g = sheet.getContext('2d')!
  const css = getComputedStyle(document.documentElement)
  const [ink, soft, good, bad] = ['--ink', '--ink2', '--green', '--red'].map((v, i) => css.getPropertyValue(v).trim() || ['#10201a', '#55645d', '#0b7a55', '#c3352b'][i])
  const face = getComputedStyle(document.body).fontFamily
  const write = (text: string, x: number, y: number, size: number, color: string, weight = 400, align: CanvasTextAlign = 'left', room?: number) => {
    Object.assign(g, { font: `${weight} ${size}px ${face}`, fillStyle: color, textAlign: align })
    g.fillText(text, x, y, room)
  }
  const draw = () => {
    const c = told()
    const at = Math.min(c.now, c.end)
    const over = c.limit != null && at > c.limit && c.left > 0
    g.fillStyle = '#f4f7f5'
    g.fillRect(0, 0, W, H)
    const [rw, rh] = [W, H - HEAD - FOOT]
    const k = Math.max(rw / canvas.width, rh / canvas.height) // phủ kín khung, cắt bớt mép
    const [w, h] = [canvas.width * k, canvas.height * k]
    g.save()
    g.beginPath()
    g.rect(0, HEAD, rw, rh)
    g.clip()
    g.drawImage(canvas, (W - w) / 2, HEAD + (rh - h) / 2, w, h)
    g.restore()
    write(c.title, 32, 46, 30, ink, 700, 'left', 1080)
    write(c.mode + (c.note ? '.' : ''), 32, 82, 22, soft, 500)
    const used = g.measureText(c.mode + '. ').width
    if (c.note) write(c.note, 32 + used, 82, 22, c.warn ? bad : '#6d3fd1', 600)
    write(clock(at), W - 32, 48, 34, over ? bad : ink, 700, 'right')
    if (c.rate !== 1) {
      const wide = g.measureText(clock(c.end)).width
      write(`Chiếu nhanh x${c.rate}`, W - 56 - wide, 46, 24, ink, 700, 'right')
    }
    const lost = c.hit ? `${vi(c.hit)} người ${c.hitText}` : ''
    write([c.left ? `Còn ${vi(c.left)} trên ${vi(c.people)} người chưa ra` : lost ? 'Những người khác đã ra hết' : 'Mọi người đã ra hết', lost].filter(Boolean).join(', '),
      W - 32, 84, 22, lost ? bad : c.left ? soft : good, 500, 'right')
    // thanh thời gian kèm vạch mốc
    const [x, y, long] = [32, H - 62, W - 64]
    const scale = Math.max(c.end, (c.limit ?? 0) * 1.05)
    g.fillStyle = '#d9e1dc'
    g.fillRect(x, y, long, 10)
    g.fillStyle = over ? bad : good
    g.fillRect(x, y, (at / scale) * long, 10)
    if (c.limit) {
      const m = x + (c.limit / scale) * long
      g.fillStyle = ink
      g.fillRect(m - 1.5, y - 8, 3, 26)
      write(`Mốc ${clock(c.limit)}`, m - 8, y - 12, 18, ink, 600, 'right')
    }
    write(c.source, 32, H - 18, 17, soft, 400, 'left', W - 64)
  }
  let [ended, painted] = [false, false]
  const copy = () => {
    draw()
    painted = true
  }
  canvas.addEventListener(PAINTED, copy)
  const film = (async () => {
    const able = typeof VideoEncoder !== 'undefined' && (await VideoEncoder.isConfigSupported(PRESS).catch(() => null))?.supported
    try { return await (able ? byFrame : live)(sheet, () => painted, () => ended) } finally { canvas.removeEventListener(PAINTED, copy) }
  })()
  film.catch(() => {}) // lỗi được báo ở chỗ lấy file
  return () => {
    ended = true
    return film
  }
}

/** Dựng từng hình: đồng hồ của trang chỉ đi tiếp khi hình trước đã vẽ xong, nên máy chậm hay đang bận video vẫn đủ 30 hình mỗi giây. */
async function byFrame(sheet: HTMLCanvasElement, painted: () => boolean, ended: () => boolean) {
  const shots: Shot[] = []
  let setup: Uint8Array | undefined
  let broken: unknown
  const encoder = new VideoEncoder({ error: (e) => { broken = e }, output(chunk, about) {
    const d = about?.decoderConfig?.description
    if (d) setup ??= new Uint8Array(ArrayBuffer.isView(d) ? d.buffer.slice(d.byteOffset, d.byteOffset + d.byteLength) : d)
    const data = new Uint8Array(chunk.byteLength)
    chunk.copyTo(data)
    shots.push({ data, key: chunk.type === 'key' })
  } })
  encoder.configure(PRESS)
  const beat = takeOver()
  try {
    for (let n = 0; !ended() && !broken; await breathe()) {
      // lượt đầu đổi giờ, lượt sau vẽ đúng giờ vừa đổi
      flushSync(() => beat.step(1000 / FPS))
      flushSync(() => beat.step(0))
      if (!painted()) continue // khung 3D chưa vẽ hình nào, đừng mở đầu bằng hình trống
      const frame = new VideoFrame(sheet, { timestamp: Math.round((n * 1e6) / FPS), duration: Math.round(1e6 / FPS) })
      encoder.encode(frame, { keyFrame: n++ % (FPS * 2) === 0 })
      frame.close()
      while (encoder.encodeQueueSize > 4 && !broken) await breathe()
    }
    if (!broken) await encoder.flush()
  } finally {
    beat.back()
    if (encoder.state !== 'closed') encoder.close()
  }
  if (broken || !setup) throw broken ?? new Error('Chưa quay được hình nào')
  return toMp4(shots, setup, W, H, FPS)
}

/** Trình duyệt không nén được từng hình thì quay thẳng theo giờ thật; máy chậm thì video này kém mượt. */
async function live(sheet: HTMLCanvasElement, painted: () => boolean, ended: () => boolean) {
  const type = KINDS.find((k) => MediaRecorder.isTypeSupported(k))!
  const recorder = new MediaRecorder(sheet.captureStream(FPS), { mimeType: type, videoBitsPerSecond: 10_000_000 })
  const parts: Blob[] = []
  recorder.ondataavailable = (e) => parts.push(e.data)
  const until = async (ok: () => boolean) => { while (!ok()) await new Promise((go) => setTimeout(go, 30)) }
  await until(() => painted() || ended())
  recorder.start(1000)
  await until(ended)
  await new Promise((done) => {
    recorder.onstop = done
    recorder.stop()
  })
  recorder.stream.getTracks().forEach((t) => t.stop())
  return new Blob(parts, { type: type.split(';')[0] })
}

export function saveFilm(film: Blob, name: string, tail: string) {
  const url = URL.createObjectURL(film)
  const plain = name.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/đ/gi, 'd').replace(/[^\w]+/g, '-').replace(/^-|-$/g, '').toLowerCase().slice(0, 110)
  Object.assign(document.createElement('a'), { href: url, download: `${plain}-${tail}.${film.type.includes('mp4') ? 'mp4' : 'webm'}` }).click()
  setTimeout(() => URL.revokeObjectURL(url), 60_000)
}
