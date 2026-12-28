/** Vẽ sự cố trong three.js: vùng cháy, vật rơi, đèn LED. Dùng chung cho bản một khu và cả tầng.
 * Nhận: sự cố của một khu, đang trước, sau lúc bị chặn hay sau khi đèn đổi hướng. Trả: vật thể 3D. */
import * as THREE from 'three'
import type { Incident, Scene } from './api'
import { isFire } from './api'
import { namesOf } from './hazards'
import type { Height } from './scene3d'
import { css, sign } from './scene3d'
import { exitColor } from './scale'

export type Phase = 'before' | 'fallen' | 'lit'
export const phaseOf = (inc: Scene | undefined, now: number): Phase =>
  !inc || now < inc.at ? 'before' : inc.lit != null && now >= inc.lit ? 'lit' : 'fallen'
const UP = new THREE.Vector3(0, 1, 0)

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

/** Vùng cháy, vật rơi và đèn LED. Mũi tên lấy màu của lối đang chỉ tới; đèn ở phía bị chặn mà chưa đổi hướng thì tắt. */
export function hazard(inc: Scene, phase: Phase, height: Height, showLeds: boolean) {
  const group = new THREE.Group()
  const red = css('--bad')
  const has = inc.area.length > 0 // cả tầng: khu này có thể chỉ có đèn, vùng bị chặn nằm ở khu khác
  const xs = inc.area.map((p) => p[0])
  const ys = inc.area.map((p) => p[1])
  const [l, r, b, t] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)]
  if (has && isFire(inc)) {
    // tấm đỏ trong suốt nằm theo độ dốc, chỉ cho biết vùng không đi qua được, không phải hình ngọn lửa
    const [h0, h1] = [b, t].map((y) => Math.max(height(l, y), height(r, y))) // giữa vùng có thể là lòng cầu thang, thấp hơn hàng ghế
    const on = phase !== 'before'
    const [deep, thick] = [Math.hypot(t - b, h1 - h0) / (t - b), on ? 1.1 : 0.08]
    const shape = new THREE.Shape(inc.area.map(([x, y]) => new THREE.Vector2(x - (l + r) / 2, (y - (b + t) / 2) * deep)))
    const plate = new THREE.Mesh(new THREE.ExtrudeGeometry(shape, { depth: thick, bevelEnabled: false }).translate(0, 0, -thick / 2), new THREE.MeshBasicMaterial({ color: css('--heat'), transparent: true, opacity: on ? 0.6 : 0.3, depthWrite: false }))
    plate.position.set((l + r) / 2, (h0 + h1) / 2 + (on ? 0.6 : 0.15), -(b + t) / 2)
    plate.rotation.x = Math.atan2(h1 - h0, t - b) - Math.PI / 2
    const text = sign(inc.name ?? (on ? 'Vùng cháy' : 'Sẽ cháy'), `#${css('--heat').getHexString()}`, 380)
    text.position.set((l + r) / 2, Math.max(h0, h1) + 2.6, -(b + t) / 2)
    group.add(plate, text)
  } else if (has && phase !== 'before') {
    // vị trí từng thanh cố định theo thứ tự, để hình không nhảy khi vẽ lại
    const beam = new THREE.MeshStandardMaterial({ color: '#7d5a4a', roughness: 1 })
    const n = Math.max(4, Math.round((t - b) * 3))
    for (let i = 0; i < n; i++) {
      const y = b + ((i + 0.5) / n) * (t - b)
      const mesh = new THREE.Mesh(new THREE.BoxGeometry((r - l) * 1.05, 0.16, 0.22), beam)
      mesh.position.set((l + r) / 2, height((l + r) / 2, y) + 0.25 + 0.18 * (i % 3), -y)
      mesh.rotation.set(0.2 * ((i % 2) * 2 - 1), 0.55 * (((i * 7) % 5) / 2 - 1), 0.22 * (((i * 3) % 5) / 2 - 1))
      group.add(mesh)
    }
    const text = sign(inc.name ?? 'Vật rơi', `#${red.getHexString()}`)
    text.scale.set(3.6, 1.17, 1)
    text.position.set((l + r) / 2, height((l + r) / 2, (b + t) / 2) + 2.6, -(b + t) / 2)
    group.add(text)
  }
  if (showLeds) for (const lamp of inc.leds) {
    const to = phase === 'lit' ? lamp.to : lamp.aisle
    const off = lamp.shut && (phase === 'fallen' || (phase === 'lit' && lamp.to === lamp.aisle)) // phía bị chặn mà không có đường vòng thì tắt
    const [x, y] = lamp.at
    const paint = new THREE.MeshBasicMaterial({ color: off ? css('--sit') : css(exitColor(String(to))) })
    const side = lamp.side === 'trai' ? -0.12 : lamp.side === 'phai' ? 0.12 : 0
    const strip = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.7, 0.14), paint)
    strip.position.set(x + side, height(x, y) + 0.35, -y)
    const arrow = new THREE.Mesh(new THREE.ConeGeometry(0.3, 0.75, 4), paint)
    arrow.position.set(x + side, height(x, y) + 1, -y)
    // mũi tên nằm ngang: sang lối khác thì chỉ dọc hàng ghế, không thì chỉ xuống lối ra
    if (lamp.dir && (to !== lamp.aisle || phase === 'lit' || !lamp.shut)) arrow.quaternion.setFromUnitVectors(UP, new THREE.Vector3(lamp.dir[0], 0, -lamp.dir[1]))
    else if (to === lamp.aisle) arrow.rotation.x = Math.PI / 2
    else arrow.rotation.z = +to > +lamp.aisle ? -Math.PI / 2 : Math.PI / 2
    group.add(strip, arrow)
  }
  return group
}
