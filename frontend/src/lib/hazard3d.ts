/** Vẽ sự cố trong three.js: vùng cháy, vật rơi, đèn LED. Dùng chung cho bản một khu và cả tầng.
 * Nhận: sự cố của một khu, đang trước, sau lúc bị chặn hay sau khi đèn đổi hướng. Trả: vật thể 3D và hàm cho nó chuyển động. */
import * as THREE from 'three'
import { clock, isFire } from './api'
import type { Layout, Point, Scene } from './api'
import { blaze, dice, embers, haze, outline, puffs, rubble, scorch, SETTLED } from './effects3d'
import type { Effect, Tick } from './effects3d'
import { guides } from './devices3d'
import { airAt } from './scenes'
import type { Phase } from './scenes'
import type { Height } from './scene3d'
import { sign } from './labels3d'
import { css } from './scene3d'

/** Khán đài đang có sự cố. slope: độ, chairs: ghế đã dựng. */
export type Site = { layout: Layout; height: Height; slope: number; chairs: THREE.InstancedMesh }

const boundsOf = (ring: Point[]) => {
  const [xs, ys] = [ring.map((p) => p[0]), ring.map((p) => p[1])]
  return [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)]
}
/** Khối bao quanh chỗ bị chặn, để máy quay tới gần. */
export function boxOf(ring: Point[], height: Height) {
  const [l, r, b, t] = boundsOf(ring)
  const ups = [height(l, b), height(r, t)]
  return new THREE.Box3(new THREE.Vector3(l, Math.min(...ups), -t), new THREE.Vector3(r, Math.max(...ups) + 2, -b))
}
/** Mép trái, mép phải của vùng ở tung độ y. */
const spanOf = (ring: Point[]) => (y: number): [number, number] | undefined => {
  const xs = ring.flatMap((p, i) => {
    const q = ring[(i + 1) % ring.length]
    return p[1] <= y !== q[1] <= y ? [p[0] + ((y - p[1]) / (q[1] - p[1])) * (q[0] - p[0])] : []
  })
  return xs.length ? [Math.min(...xs), Math.max(...xs)] : undefined
}

/** Đám cháy: bậc cháy sém, ghế cháy đen, lửa, cột khói, và lớp khói nếu người dùng đã nhập số. */
function fire(ring: Point[], site: Site, seed: number, level: ReturnType<typeof airAt>): Effect[] {
  const { layout, height } = site
  const [l, r, b, t] = boundsOf(ring)
  const span = spanOf(ring)
  const roll = dice(seed)
  const rows = [...new Set(layout.seats.map((p) => p[1]))].sort((a, z) => a - z).filter((y, i, all) => !i || y - all[i - 1] > 0.2)
  const pitch = Math.min(1.2, ...rows.slice(1).map((y, i) => y - rows[i]))
  const treads = rows.filter((y) => y > b && y < t).flatMap((y) => {
    const s = span(y)
    return s ? [[...s, y - pitch / 2, y + pitch / 2, height(l - 0.01, y)]] : []
  })
  const inner = 0.02
  const [low, up] = [span(b + inner) ?? [l, r], span(t - inner) ?? [l, r]]
  const tall = Math.min(5.6, 2.9 + Math.min(r - l, t - b) * 0.6)
  const spread = (n: number, core: number, lift: number, size: () => number[]) => Array.from({ length: n }, () => {
    const y = b + (t - b) * (core + (1 - 2 * core) * roll())
    const s = span(y) ?? [l, r]
    const x = s[0] + (s[1] - s[0]) * (core + (1 - 2 * core) * roll())
    return { at: [x, height(x, y) + lift, -y], size: size(), seed: roll() }
  })
  const smoke = spread(Math.min(48, 26 + Math.round((r - l) * (t - b) * 0.8)), 0.24, tall * 0.42, () => [0.85 + 0.6 * roll(), 0.8])
  const made: Effect[] = [blaze([l, r, b, t], [...low, ...up], Math.tan((site.slope * Math.PI) / 180), tall),
    puffs(smoke, { rise: 10, low: '#17120f', high: '#5d5f60', thick: 0.86, lit: '#a63a08' }),
    embers(spread(34, 0.15, 0.8, () => [0.02 + 0.025 * roll(), 0]), 6.5)]
  if (treads.length) made.unshift(scorch(treads))
  // ghế trong vùng cháy đổi sang màu than, vẽ chồm lên ghế thật một chút
  const burnt = layout.seats.flatMap(([x, y], i) => {
    const s = y > b && y < t && span(y)
    return s && x > s[0] && x < s[1] ? [i] : []
  })
  if (burnt.length) {
    const coal = new THREE.InstancedMesh(site.chairs.geometry.clone().scale(1.05, 1.02, 1.05), new THREE.MeshStandardMaterial({ color: '#191513', roughness: 1, emissive: '#ff4a0a', emissiveIntensity: 0.07, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -8 }), burnt.length)
    const m = new THREE.Matrix4()
    burnt.forEach((seat, i) => {
      site.chairs.getMatrixAt(seat, m)
      coal.setMatrixAt(i, m)
    })
    made.push({ body: coal })
  }
  if (level?.reach != null) {
    if (level.smoke) made.push(haze([l, r, b, t], level.reach, level.smoke, layout.bounds, Math.tan((site.slope * Math.PI) / 180)))
    // ranh giới khói: hình chữ nhật nới ra đúng bán kính đã nhập, góc bo tròn
    const [x0, y0, x1, y1] = layout.bounds
    const edge = [[r, t, 0], [l, t, 90], [l, b, 180], [r, b, 270]].flatMap(([x, y, from]) => Array.from({ length: 9 }, (_, i): Point => {
      const a = ((from + (i / 8) * 90) * Math.PI) / 180
      return [Math.min(x1, Math.max(x0, x + Math.cos(a) * level.reach!)), Math.min(y1, Math.max(y0, y + Math.sin(a) * level.reach!))]
    }))
    made.push({ body: outline(edge, height, css('--ink2'), { wide: 0.09, dashed: true, alpha: 0.8 }) })
  }
  return made
}

/** Vùng cháy, vật rơi và đèn LED. Mũi tên lấy màu của lối đang chỉ tới; đèn ở phía bị chặn mà chưa đổi hướng thì tắt.
 * now: giây đang chiếu, để lấy đúng mốc khói. bright: có đèn hắt ánh lửa ra xung quanh, chỉ vài đám đầu tiên để máy yếu vẫn mượt. */
export function hazard(inc: Scene, phase: Phase, site: Site, showLeds: boolean, now: number, bright = true): { group: THREE.Group; tick?: Tick } {
  const { height } = site
  const group = new THREE.Group()
  const ticks: Tick[] = []
  if (inc.area.length > 0) { // cả tầng: khu này có thể chỉ có đèn, vùng bị chặn nằm ở khu khác
    const burning = isFire(inc)
    const [l, r, b, t] = boundsOf(inc.area)
    const on = phase !== 'before'
    const color = css(burning ? '--heat' : '--bad')
    const seed = Math.round(l * 97 + b * 31 + (r - l) * 7)
    if (on) for (const one of burning ? fire(inc.area, site, seed, airAt(inc.air, now)) : [rubble(b, t, spanOf(inc.area), height, seed)]) {
      group.add(one.body)
      if (one.tick) ticks.push(one.tick)
    }
    group.add(outline(inc.area, height, color, { dashed: !on }))
    const [x, y] = [(l + r) / 2, (b + t) / 2]
    const top = Math.max(height(l, b), height(r, t), height(x, y))
    if (burning && bright) {
      // đèn luôn có sẵn từ trước lúc cháy, để lúc bắt lửa không bị khựng vì dựng lại vật liệu
      const glow = new THREE.PointLight('#ff7a2a', 0, 15, 1.6)
      glow.position.set(x, height(x, y) + 1.9, -y)
      group.add(glow)
      const power = 8 + Math.min(10, (r - l) * (t - b) * 0.45)
      if (on) ticks.push((time, age) => { glow.intensity = Math.min(1, age / 0.9) * power * (0.82 + 0.12 * Math.sin(time * 9.1) + 0.1 * Math.sin(time * 14.3 + 1.7)) })
    }
    if (!burning && on) {
      // vùng sáng nhẹ quanh đống đổ, để mắt tìm thấy ngay cả lúc mất điện
      const spot = new THREE.PointLight('#fff3e2', 7, 6, 1.4)
      spot.position.set(x, height(x, y) + 2.6, -y)
      group.add(spot)
    }
    const what = inc.name ?? (burning ? 'Vùng cháy' : 'Vật rơi')
    // đèn đang ở trạng thái nào thì ghi luôn trên nhãn, vì chỗ này là chỗ đang được nhìn
    const lights = inc.leds.length && showLeds ? phase === 'lit' ? inc.leds.some((l) => l.to !== l.aisle) ? ', đèn đã đổi hướng' : ', đèn giữ nguyên hướng' : phase === 'fallen' && inc.lit != null ? ', đèn chờ xác nhận' : '' : ''
    const text = sign(on ? what + lights : `${what}, ${clock(inc.at)}`, `#${color.getHexString()}`, 0)
    // nhãn đứng trên cao, có que chỉ xuống, để không che chính chỗ đang xảy ra
    const lift = on ? (burning ? 5.4 : 4.6) : 2.6
    const low = on ? (burning ? 2.7 : 1) : 0.2 // que dừng trên ngọn lửa, trên đống đổ
    text.position.set(x, top + lift, -y)
    const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, lift - low, 6).translate(0, (lift + low) / 2, 0), new THREE.MeshBasicMaterial({ color, toneMapped: false }))
    stem.position.set(x, top, -y)
    stem.raycast = () => {}
    group.add(text, stem)
  }
  if (showLeds && inc.leds.length) {
    const lights = guides(inc.leds, phase, height, site.layout)
    group.add(lights.group)
    ticks.push(lights.tick)
  }
  return { group, tick: ticks.length ? (time, age) => { for (const one of ticks) one(time, age) } : undefined }
}
export { SETTLED }
