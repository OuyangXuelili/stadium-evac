/** Nhãn chữ nổi trong hình 3D, có thứ bậc: sự cố to và đậm nhất, lối ra và camera nhỏ hơn, chỗ nghẽn chỉ là số trong vòng tròn.
 * Nhận: chữ, màu, hạng. Trả: nhãn luôn giữ một cỡ trên màn hình; rê chuột vào nhãn thu gọn thì hiện đủ chữ. */
import * as THREE from 'three'
import { vi } from './api'
import type { Layout, Point } from './api'
import { zoneAt } from './scale'
import type { Height } from './scene3d'

/** Nhãn vẽ gấp ba cỡ thật để nét trên màn hình đậm điểm. */
const SHARP = 3
/** main: sự cố. solid: lối ra, nền màu. plain: nền trắng. pin: số trong vòng tròn. eye: số camera đếm, có hình camera. */
type Look = 'main' | 'solid' | 'plain' | 'pin' | 'eye'
const SIZE = { main: 13.5, solid: 12, plain: 12, pin: 11.5, eye: 13 }
const TALL = { main: 29, solid: 23, plain: 24, pin: 21, eye: 25 }
const DEEP = '#10201a'

/** rank: chồng nhau thì nhãn hạng nhỏ hơn được hiện. */
export class Label extends THREE.Sprite {
  readonly size = { w: 0, h: 0 }
  readonly rank: number
  /** Đang rê chuột vào */
  private hot = false
  private now = ''
  private text = ''
  private bold = ''
  /** Chữ đầy đủ khi rê chuột, trống là nhãn này không thu gọn */
  more = ''
  private tone: string
  private look: Look
  constructor(tone: string, look: Look, rank: number) {
    super(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(document.createElement('canvas')), depthTest: false, sizeAttenuation: false, toneMapped: false }))
    this.material.map!.colorSpace = THREE.SRGBColorSpace
    this.renderOrder = 20 - rank
    this.rank = rank
    this.tone = tone
    this.look = look
  }
  /** bold: phần số đứng sau, đậm hơn */
  write(text: string, bold = '') {
    this.text = text
    this.bold = bold
    return this.draw()
  }
  /** Trả về có phải vẽ lại không. */
  point(hot: boolean) {
    if (hot === this.hot || !this.more) return false
    this.hot = hot
    this.draw()
    return true
  }
  private draw() {
    const open = this.hot && !!this.more
    const [text, bold] = open ? [this.more, ''] : [this.text, this.bold]
    const look = open && this.look === 'pin' ? 'solid' : this.look
    const now = [text, bold, look].join('|')
    if (this.now === now) return this
    this.now = now
    const canvas = document.createElement('canvas')
    const g = canvas.getContext('2d')!
    const font = (weight: number) => { g.font = `${weight} ${SIZE[look] * SHARP}px 'Plus Jakarta Sans Variable', 'Segoe UI', sans-serif` }
    const light = look === 'main' || look === 'solid'
    const weight = light || look === 'pin' ? 700 : 600
    font(weight)
    const first = text ? g.measureText(text).width : 0
    font(700)
    const gap = bold && text ? 5 * SHARP : 0
    const second = bold ? g.measureText(bold).width : 0
    const [h, edge] = [TALL[look] * SHARP, 6 * SHARP]
    const icon = look === 'eye' ? 19 * SHARP : 0
    const w = look === 'pin' ? Math.max(h, first + 10 * SHARP) : first + gap + second + icon + (look === 'main' ? 26 : 18) * SHARP
    canvas.width = Math.ceil(w + 2 * edge)
    canvas.height = h + 2 * edge
    g.shadowColor = look === 'main' ? 'rgb(16 32 26 / .38)' : 'rgb(16 32 26 / .22)'
    g.shadowBlur = (look === 'main' ? 5 : 3) * SHARP
    g.shadowOffsetY = SHARP
    g.fillStyle = light ? this.tone : '#fff'
    g.beginPath()
    g.roundRect(edge, edge, w, h, look === 'main' ? 9 * SHARP : h / 2)
    g.fill()
    g.shadowColor = 'transparent'
    if (look === 'pin') {
      g.lineWidth = 1.75 * SHARP
      g.strokeStyle = this.tone
      g.stroke()
    }
    g.textBaseline = 'middle'
    const y = edge + h / 2 + SHARP * 0.6
    if (icon) eye(g, edge + 9 * SHARP, edge + h / 2, this.tone)
    const x = look === 'pin' ? edge + (w - first) / 2 : edge + icon + (look === 'main' ? 13 : 9) * SHARP
    font(weight)
    g.fillStyle = light ? '#fff' : look === 'pin' ? this.tone : bold ? '#55645d' : DEEP
    if (text) g.fillText(text, x, y)
    font(700)
    g.fillStyle = light ? '#fff' : DEEP
    if (bold) g.fillText(bold, x + first + gap, y)
    this.size.w = canvas.width / SHARP
    this.size.h = canvas.height / SHARP
    // khung vẽ đổi cỡ thì phải thay cả tấm ảnh, không ghi đè lên tấm cũ được
    this.material.map!.dispose()
    this.material.map = new THREE.CanvasTexture(canvas)
    this.material.map.colorSpace = THREE.SRGBColorSpace
    this.material.needsUpdate = true
    return this
  }
}
/** Hình camera nhỏ, cùng nét với bộ biểu tượng của trang. */
function eye(g: CanvasRenderingContext2D, x: number, mid: number, tone: string) {
  const u = SHARP
  g.fillStyle = tone
  g.beginPath()
  g.roundRect(x, mid - 4.5 * u, 10 * u, 9 * u, 2.4 * u)
  g.fill()
  g.beginPath()
  g.moveTo(x + 10.8 * u, mid - 1.4 * u)
  g.lineTo(x + 15 * u, mid - 4 * u)
  g.lineTo(x + 15 * u, mid + 4 * u)
  g.lineTo(x + 10.8 * u, mid + 1.4 * u)
  g.fill()
}

/** Nhãn nền màu, chữ trắng. rank 0 là sự cố. */
export const sign = (text: string, color: string, rank = 1) => new Label(color, rank ? 'solid' : 'main', rank).write(text)

export type Placed = { label: Label; at: [x: number, y: number, w: number, h: number] }[]
/** Giữ cỡ nhãn theo màn hình và ẩn nhãn bị nhãn quan trọng hơn che. tall: chiều cao khung, điểm ảnh. Trả: chỗ từng nhãn đang hiện. */
export function layLabels(scene: THREE.Scene, camera: THREE.PerspectiveCamera, tall: number): Placed {
  const unit = (2 * Math.tan((camera.fov * Math.PI) / 360)) / tall
  const wide = tall * camera.aspect
  const shown: Label[] = []
  scene.traverseVisible((o) => { if (o instanceof Label) shown.push(o) })
  const spot = new THREE.Vector3()
  const placed: Placed = []
  for (const label of shown.sort((a, b) => a.rank - b.rank)) {
    label.scale.set(label.size.w * unit, label.size.h * unit, 1)
    label.getWorldPosition(spot).project(camera)
    const [at, y, w, h] = [((spot.x + 1) / 2) * wide, ((1 - spot.y) / 2) * tall, label.size.w / 2 - 6, label.size.h / 2 - 6]
    // chỗ còn trong khung mà nhãn tràn mép thì đẩy nhãn vào, cho đọc đủ chữ
    const x = at > 0 && at < wide && wide > 2 * w + 20 ? Math.min(wide - w - 10, Math.max(w + 10, at)) : at
    label.center.set(0.5 + (at - x) / label.size.w, 0.5)
    const clear = placed.every(({ at: [px, py, pw, ph] }) => Math.abs(px - x) >= pw + w || Math.abs(py - y) >= ph + h)
    label.material.opacity = clear ? 1 : 0
    if (clear) placed.push({ label, at: [x, y, w, h] })
  }
  return placed
}

export const blockOf = (zone: string) => zone.split('-')[0]

/** Nhãn tên khối ở hàng ghế sát sân. Lúc phát lại thì chỉ hiện ở khối đang rê chuột, kèm số người còn trong khối. */
export function blockSigns(layout: Layout, height: Height) {
  const seats: Record<string, Point[]> = {}
  for (const p of layout.seats) (seats[blockOf(zoneAt(layout, p[0], p[1]))] ??= []).push(p)
  const group = new THREE.Group()
  const labels = Object.entries(seats).map(([name, list]) => {
    const [xs, ys] = [list.map((p) => p[0]), list.map((p) => p[1])]
    const [x, near, far] = [(Math.min(...xs) + Math.max(...xs)) / 2, Math.min(...ys), Math.max(...ys)]
    const y = height(x, near) < height(x, far) ? near : far // hàng sát sân, để không che chỗ đang xem
    const label = new Label(DEEP, 'plain', 3)
    label.position.set(x, height(x, y) + 1.5, -y)
    group.add(label)
    return { name, label }
  })
  let [playing, near] = [false, '']
  const show = () => { for (const l of labels) l.label.visible = !playing || l.name === near }
  return { group,
    /** left: số người còn trong từng khối, bỏ trống khi không phát */
    write(left?: Record<string, number>) {
      playing = !!left
      for (const l of labels) l.label.write(`Khối ${l.name}`, left ? `còn ${vi(left[l.name] ?? 0)} người` : '')
      show()
    },
    /** Khối đang rê chuột. Trả về có đổi không. */
    point(name: string) {
      if (name === near) return false
      near = name
      show()
      return playing
    } }
}
