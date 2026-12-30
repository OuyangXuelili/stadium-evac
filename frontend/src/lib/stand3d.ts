/** Dựng khán đài từ mặt bằng: bậc, lối bậc, ghế, tường và lan can hành lang, khung cửa lối ra, chỗ cho khán giả.
 * Nhận: mặt bằng tính bằng mét, độ dốc. Trả: vật thể 3D.
 * Tường và lan can đặt đúng đường viền trên mặt bằng. Cột, dầm đỡ, kiểu ghế, màu bê tông là minh họa. */
import * as THREE from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import type { Frames, Group, Layout, Point } from './api'
import { GROUPS } from './api'
import { Label, sign } from './labels3d'
import { waysOf } from './motion'
import { Crowd } from './people3d'
import { exitColor } from './scale'
import { css, steep, terrain } from './scene3d'
import type { Height } from './scene3d'

/** Cắt đa giác, giữ phần y <= 0: hành lang và các đường hầm. */
function below(ring: Point[]) {
  const kept: Point[] = []
  ring.forEach((p, i) => {
    const q = ring[(i + 1) % ring.length]
    if (p[1] <= 0) kept.push(p)
    if (p[1] <= 0 !== q[1] <= 0) kept.push([p[0] + ((0 - p[1]) / (q[1] - p[1])) * (q[0] - p[0]), 0])
  })
  return kept
}

/** Mỗi chỗ là một xe lăn và người đi cùng, trong mô phỏng tính là một khối. */
export const chairPlaces = (layout: Layout) => layout.bays.reduce((n, b) => n + b.places, 0)
const CHAIR = (Object.keys(GROUPS) as Group[]).indexOf('wheelchair')

/** Tấm đánh dấu một khoang xe lăn, nằm theo độ dốc. */
export function bayPlate(b: { left: number; right: number; near: number; far: number; places: number }, height: Height, note: string, lift = 0.1) {
  const group = new THREE.Group()
  const mid = (b.near + b.far) / 2
  const plate = new THREE.Mesh(new THREE.BoxGeometry(b.right - b.left, 0.1, b.far - b.near),
    new THREE.MeshBasicMaterial({ color: css('--focus'), transparent: true, opacity: 0.45, depthWrite: false }))
  plate.position.set((b.left + b.right) / 2, height(0, mid) + lift, -mid)
  plate.rotation.x = -Math.atan(height(0, 1))
  const text = sign(`Xe lăn ${b.places} chỗ${note}`, getComputedStyle(document.documentElement).getPropertyValue('--focus').trim(), 2)
  text.position.copy(plate.position).add(new THREE.Vector3(0, 2.6, 0))
  group.add(plate, text)
  return group
}

/** Gom mọi mặt phẳng vào một khối, mỗi đỉnh mang độ sáng riêng: chân bậc tối, mép bậc sáng. Một lần vẽ thay cho hàng trăm lần. */
class Slabs {
  private at: number[] = []
  private up: number[] = []
  private tone: number[] = []
  /** Bốn đỉnh ngược chiều kim đồng hồ nhìn từ ngoài, kèm độ sáng từng đỉnh */
  quad(p: number[][], tones: number[], color: THREE.Color) {
    const [a, b, c] = p.map((v) => new THREE.Vector3(...v))
    const n = b.sub(a).cross(c.sub(a)).normalize()
    for (const k of [0, 1, 2, 0, 2, 3]) {
      this.at.push(...p[k])
      this.up.push(n.x, n.y, n.z)
      this.tone.push(color.r * tones[k], color.g * tones[k], color.b * tones[k])
    }
  }
  /** Khối hộp. y0, y1 theo mặt bằng. high: bậc cao hơn nằm phía y nhỏ (-1), phía y lớn (1), hay không có (0). */
  box(l: number, r: number, y0: number, y1: number, low: number, top: number, color: THREE.Color, high = 0, lip = 1.1) {
    if (r - l < 0.01 || y1 - y0 < 0.001) return
    const deep = y1 - y0
    const cuts = high ? [0, 0.07, 0.62, 1] : [0, 1]
    const shade = high ? [lip, 1, 0.94, 0.62] : [1, 1]
    // cuts tính từ mép ngoài của bậc vào tới chân bậc trên
    const at = (k: number) => (high < 0 ? y1 - k * deep : y0 + k * deep)
    for (let i = 0; i + 1 < cuts.length; i++) {
      const [a, b] = [at(cuts[i]), at(cuts[i + 1])]
      const [ta, tb] = [shade[i] === lip && i === 0 ? lip : shade[i], i === 0 && high ? lip : shade[i + 1]]
      const flat = [[l, top, -a], [r, top, -a], [r, top, -b], [l, top, -b]]
      this.quad(a < b ? flat : flat.reverse(), a < b ? [ta, ta, tb, tb] : [tb, tb, ta, ta], color)
    }
    const side = (x: number, out: number) => {
      const wall = [[x, low, -y0], [x, low, -y1], [x, top, -y1], [x, top, -y0]]
      this.quad(out > 0 ? wall : wall.reverse(), out > 0 ? [0.72, 0.72, 0.92, 0.92] : [0.92, 0.92, 0.72, 0.72], color)
    }
    side(r, 1)
    side(l, -1)
    this.quad([[l, low, -y0], [r, low, -y0], [r, top, -y0], [l, top, -y0]], [0.66, 0.66, 0.95, 0.95], color)
    this.quad([[r, low, -y1], [l, low, -y1], [l, top, -y1], [r, top, -y1]], [0.66, 0.66, 0.95, 0.95], color)
  }
  mesh(m: THREE.Material) {
    const shape = new THREE.BufferGeometry()
    shape.setAttribute('position', new THREE.Float32BufferAttribute(this.at, 3))
    shape.setAttribute('normal', new THREE.Float32BufferAttribute(this.up, 3))
    shape.setAttribute('color', new THREE.Float32BufferAttribute(this.tone, 3))
    const mesh = new THREE.Mesh(shape, m)
    mesh.castShadow = mesh.receiveShadow = true
    return mesh
  }
}
/** Bê tông: màu theo đỉnh, loang nhẹ theo chỗ để mảng lớn không phẳng lì như nhựa. */
function concrete() {
  const m = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.94 })
  m.onBeforeCompile = (s) => {
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 spot;').replace('#include <begin_vertex>', '#include <begin_vertex>\nspot = position;')
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>
      varying vec3 spot;
      float h3(vec3 p) { p = fract(p * .3183 + .1); p *= 17.; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
      float n3(vec3 x) { vec3 i = floor(x), f = fract(x); f = f * f * (3. - 2. * f);
        return mix(mix(mix(h3(i), h3(i + vec3(1, 0, 0)), f.x), mix(h3(i + vec3(0, 1, 0)), h3(i + vec3(1, 1, 0)), f.x), f.y),
          mix(mix(h3(i + vec3(0, 0, 1)), h3(i + vec3(1, 0, 1)), f.x), mix(h3(i + vec3(0, 1, 1)), h3(i + vec3(1, 1, 1)), f.x), f.y), f.z); }`)
      .replace('#include <color_fragment>', '#include <color_fragment>\ndiffuseColor.rgb *= .93 + .1 * n3(spot * .55) + .05 * n3(spot * vec3(3.1, 1.3, 3.1));')
  }
  m.customProgramCacheKey = () => 'be-tong'
  return m
}

/** Lan can: cột mảnh và hai thanh ngang, theo từng đoạn [từ, tới] đã có cao độ. */
function rails(runs: [THREE.Vector3, THREE.Vector3][], tall = 1.02) {
  const parts: THREE.BufferGeometry[] = []
  const bar = (a: THREE.Vector3, b: THREE.Vector3, thick: number) => {
    const way = b.clone().sub(a)
    if (way.length() < 0.02) return
    parts.push(new THREE.CylinderGeometry(thick, thick, way.length(), 5, 1, true).applyQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), way.clone().normalize()))
      .translate(...a.clone().add(b).multiplyScalar(0.5).toArray()))
  }
  const lift = (v: THREE.Vector3, h: number) => v.clone().setY(v.y + h)
  for (const [a, b] of runs) {
    bar(lift(a, tall), lift(b, tall), 0.032)
    bar(lift(a, tall * 0.55), lift(b, tall * 0.55), 0.018)
    const n = Math.max(1, Math.round(a.distanceTo(b) / 1.6))
    for (let i = 0; i <= n; i++) {
      const p = a.clone().lerp(b, i / n)
      bar(p, lift(p, tall), 0.024)
    }
  }
  if (!parts.length) return new THREE.Group()
  const mesh = new THREE.Mesh(mergeGeometries(parts), new THREE.MeshStandardMaterial({ color: '#75848a', roughness: 0.38, metalness: 0.35 }))
  mesh.castShadow = true
  return mesh
}

/** Ghế sân vận động: lòng ghế và lưng ghế cong, chân bắt vào bậc. back: lưng ghế nằm phía nào. */
function seatShape(back: number) {
  /** Tấm cong hai mặt: bẻ hai mép ra trước. */
  const shell = (w: number, h: number, bend: number) => {
    const sheet = new THREE.PlaneGeometry(w, h, 4, 2)
    const p = sheet.attributes.position
    for (let i = 0; i < p.count; i++) p.setZ(i, (p.getX(i) / (w / 2)) ** 2 * bend)
    sheet.computeVertexNormals()
    const other = sheet.clone()
    other.setIndex([...sheet.index!.array].reverse())
    const n = other.attributes.normal
    for (let i = 0; i < n.count; i++) n.setXYZ(i, -n.getX(i), -n.getY(i), -n.getZ(i))
    other.translate(0, 0, -0.025)
    return [sheet, other]
  }
  const parts = [...shell(0.44, 0.44, 0.07).map((g) => g.rotateX(-0.2).translate(0, 0.65, -0.17)),
    ...shell(0.42, 0.4, 0.05).map((g) => g.rotateX(-Math.PI / 2 + 0.06).translate(0, 0.42, 0.04)),
    new THREE.BoxGeometry(0.4, 0.05, 0.05).translate(0, 0.4, 0.22), new THREE.BoxGeometry(0.07, 0.38, 0.16).translate(0, 0.19, -0.08)]
  const chair = mergeGeometries(parts.map((g) => { g.deleteAttribute('uv'); return g }))
  return back > 0 ? chair.rotateY(Math.PI) : chair
}

/** Đường hầm dự phòng phía sau khu có cầu thang giữa hàng ghế: từ đầu lối bậc ra hành lang, đọc từ đường viền. l, r: hai mép; y0, y1: đầu ở lối bậc và đầu ở hành lang. */
export function tunnelsOf({ aisles, outline, wells }: Layout) {
  if (!wells.length) return []
  const top = Math.max(...aisles.flat().map((p) => p[1]))
  const sides = outline.flatMap((p, i) => {
    const q = outline[(i + 1) % outline.length]
    const [y0, y1] = [Math.min(p[1], q[1]), Math.max(p[1], q[1])]
    return Math.abs(p[0] - q[0]) < 0.01 && y0 <= top + 0.01 && y1 > top + 1 ? [{ x: p[0], y0, y1 }] : []
  }).sort((a, b) => a.x - b.x)
  return sides.flatMap((a, i) => (i % 2 || !sides[i + 1] ? [] : [{ l: a.x, r: sides[i + 1].x, y0: a.y0, y1: a.y1 }]))
}

/** Khung khán đài: bậc, lối bậc, cầu thang, hành lang, lối ra, ghế. code: tên khu ghi trước số lối. ground: cao độ mặt đất.
 * joined: đầu nào liền với khu bên cạnh thì không dựng lan can và cột ở đầu đó. halls: hành lang thông sang khu khác ở các hoành độ này. */
export function standBody(layout: Layout, blocked: string[], slope: number, ground: number, code = '', joined = { l: false, r: false }, halls: number[] = []) {
  const group = new THREE.Group()
  const height = terrain(layout, slope)
  const rowTop = (y: number) => Math.max(0, y) * steep(slope)
  const towardExit = slope < 0 // ghế quay lưng về lối ra
  const high = slope < 0 ? -1 : 1 // bậc cao hơn nằm phía nào
  const [pale, tread, core, pillar] = ['#dcdfdb', '#c3c8c4', '#8a9592', '#c6cdca'].map((c) => new THREE.Color(c))
  const slabs = new Slabs()

  // Bậc khán đài: mỗi hàng ghế một bậc, dài theo mặt bằng vì ghế trống không có trong danh sách
  const used = [...new Set(layout.seats.map((p) => p[1]))].sort((a, b) => a - b)
  const pitch = Math.min(1.2, ...used.slice(1).map((y, i) => y - used[i]).filter((d) => d > 0.3))
  const count = Math.round((used[used.length - 1] - used[0]) / pitch) + 1
  const ys = Array.from({ length: count }, (_, i) => used[0] + i * pitch)
  const extent = (y: number) => layout.outline.flatMap((p, i) => {
    const q = layout.outline[(i + 1) % layout.outline.length]
    return p[1] <= y !== q[1] <= y ? [p[0] + ((y - p[1]) / (q[1] - p[1])) * (q[0] - p[0])] : []
  })
  const aisles = layout.aisles.map((a) => {
    const [xs, ay] = [a.map((p) => p[0]), a.map((p) => p[1])]
    return [Math.min(...xs), Math.max(...xs), Math.max(...ay)]
  })
  const drop = Math.abs(pitch * steep(slope)) + 0.42 // bề dày tấm bậc
  const under = 0.85 // phần lõi thụt vào, để thấy dầm và cột đỡ
  const wells = layout.wells.length > 0
  const rowsAt = ys.flatMap((y) => {
    const xs = extent(y)
    return xs.length ? [{ y, l: Math.min(...xs), r: Math.max(...xs) }] : []
  })
  for (const { y, l: left, r: right } of rowsAt) {
    const [a0, a1] = [y - pitch / 2, y + pitch / 2]
    // chừa lòng cầu thang đi xuống, để thấy người ở trong
    const open = layout.wells.filter((w) => y > w.mouth && y < w.back).sort((a, b) => a.x - b.x)
    const cuts = [left, ...open.flatMap((w) => [w.x - w.width / 2, w.x + w.width / 2]), right]
    for (let i = 0; i < cuts.length; i += 2) {
      slabs.box(cuts[i], cuts[i + 1], a0, a1, rowTop(y) - drop, rowTop(y), pale, high)
      slabs.box(cuts[i] + (i || joined.l ? 0 : under), cuts[i + 1] - (i + 2 < cuts.length || joined.r ? 0 : under), a0, a1, ground, rowTop(y) - drop, core)
    }
    /** Lối bậc chia đôi mỗi hàng, đúng nhịp bước chân. */
    const walk = (l: number, r: number) => {
      for (const half of [-1, 1]) {
        const mid = y + (half * pitch) / 4
        slabs.box(l, r, mid - pitch / 4, mid + pitch / 4, rowTop(y) - 0.3, rowTop(mid) + 0.03, tread, high, 1.3)
      }
    }
    for (const [l, r, end] of aisles) {
      const w = layout.wells.find((well) => well.x > l && well.x < r && y > well.mouth && y < well.landing)
      if (y > end) continue
      if (!w) walk(l, r)
      // ngang cầu thang thì đi bằng hai lối phụ hai bên
      else for (const side of [-1, 1]) {
        const [a, b] = [w.x + side * (w.width / 2 + 0.165), w.x + side * (w.width / 2 + 0.165 + w.side)]
        walk(Math.min(a, b), Math.max(a, b))
      }
    }
  }
  // Dầm nghiêng và cột đỡ ở hai đầu khán đài
  const [first, last] = [rowsAt[0], rowsAt[rowsAt.length - 1]]
  for (const [side, inset] of [['l', 0.2], ['r', -0.55]] as const) {
    if (joined[side]) continue
    for (const row of rowsAt) slabs.box(row[side] + inset, row[side] + inset + 0.35, row.y - pitch / 2, row.y + pitch / 2, rowTop(row.y) - drop - 0.55, rowTop(row.y) - drop, pillar)
    const n = Math.max(1, Math.round((last.y - first.y) / 4.4))
    for (let i = 0; i <= n; i++) {
      const row = rowsAt[Math.round((i / n) * (rowsAt.length - 1))]
      slabs.box(row[side] + inset, row[side] + inset + 0.35, row.y - 0.2, row.y + 0.2, ground, rowTop(row.y) - drop, pillar)
    }
  }

  const fence: [THREE.Vector3, THREE.Vector3][] = []
  // Lan can theo mép ngoài khán đài: hàng sát sân và hai đầu
  const [near, far] = slope < 0 ? [last, first] : [first, last]
  const lip = near.y + (slope < 0 ? 1 : -1) * (pitch / 2 - 0.05)
  const level = (x: number, y: number, z: number) => new THREE.Vector3(x, rowTop(z), -y)
  fence.push([level(near.l + 0.05, lip, near.y), level(near.r - 0.05, lip, near.y)])
  for (const s of ['l', 'r'] as const) if (!joined[s]) fence.push([level(near[s] + (s === 'l' ? 0.05 : -0.05), lip, near.y), level(far[s] + (s === 'l' ? 0.05 : -0.05), far.y, far.y)])
  for (const w of layout.wells) for (const s of [-1, 1]) {
    const x = w.x + s * (w.width / 2 + 0.08)
    fence.push([level(x, w.wall, w.wall), level(x, w.back, w.back)])
  }

  // Hành lang và đường hầm, tường thấp dựng đúng đường viền mặt bằng, cắt ngang tầm hông để thấy người bên trong
  const floor = below(layout.outline)
  if (floor.length > 2 && !wells) {
    const shape = new THREE.Shape(floor.map(([x, y]) => new THREE.Vector2(x, y)))
    const holes = layout.holes.map(below).filter((h) => h.length > 2)
    for (const hole of holes) shape.holes.push(new THREE.Path(hole.map(([x, y]) => new THREE.Vector2(x, y))))
    const flat = new THREE.ExtrudeGeometry(shape, { depth: 0.35, bevelEnabled: false }).rotateX(-Math.PI / 2).translate(0, -0.35, 0)
    const hall = new THREE.Mesh(flat, new THREE.MeshStandardMaterial({ color: '#d9dfdb', roughness: 0.85 }))
    hall.castShadow = hall.receiveShadow = true
    group.add(hall)
    const doorAt = (x: number, y: number) => Object.values(layout.exits).some((ring) => {
      const [xs, zs] = [ring.map((p) => p[0]), ring.map((p) => p[1])]
      return x > Math.min(...xs) && x < Math.max(...xs) && Math.abs(y - Math.min(...zs)) < 0.05
    })
    for (const ring of [floor, ...holes]) ring.forEach(([x0, y0], i) => {
      const [x1, y1] = ring[(i + 1) % ring.length]
      const [mx, my] = [(x0 + x1) / 2, (y0 + y1) / 2]
      if (Math.hypot(x1 - x0, y1 - y0) < 0.3 || (Math.abs(y0) < 0.05 && Math.abs(y1) < 0.05) || doorAt(mx, my) || (Math.abs(x1 - x0) < 0.05 && halls.some((x) => Math.abs(x - x0) < 0.4))) return
      const t = 0.07
      slabs.box(Math.min(x0, x1) - t, Math.max(x0, x1) + t, Math.min(y0, y1) - t, Math.max(y0, y1) + t, -0.35, 0.92, pale)
    })
    // khối đỡ dưới hành lang: tầng dưới thụt vào, sàn giữa các đường hầm thấp hơn mặt hành lang
    const [fx, fy] = [floor.map((p) => p[0]), Math.min(...floor.map((p) => p[1]))]
    const [l, r] = [Math.min(...fx), Math.max(...fx)]
    slabs.box(l + 0.1, r - 0.1, fy + 1.5, 0.4, -1.3, -0.9, pillar)
    slabs.box(l + under, r - under, fy + 1.5 + under, 0.6, ground, -1.3, core)
    const n = Math.max(1, Math.round((r - l) / 4))
    for (let i = 0; i <= n; i++) {
      const x = l + 0.3 + ((r - l - 0.6) * i) / n
      slabs.box(x - 0.18, x + 0.18, fy + 1.6, fy + 1.96, ground, -1.3, pillar)
    }
  }
  for (const t of tunnelsOf(layout)) {
    const up = height(t.l, t.y1)
    slabs.box(t.l - 0.1, t.r + 0.1, t.y0, t.y1, up - 0.35, up, pale)
    slabs.box(t.l + 0.15, t.r - 0.15, t.y0, t.y1, ground, up - 0.35, core)
    for (const x of [t.l, t.r]) slabs.box(x - 0.07, x + 0.07, t.y0, t.y1, up - 0.35, up + 0.92, pale)
    // bình thường đóng, mất một cầu thang của khu thì mới mở
    if (!blocked.length) slabs.box(t.l, t.r, t.y0 + 0.3, t.y0 + 0.4, up, up + 1.1, pillar)
  }
  const steps = slabs.mesh(concrete())
  group.add(steps, rails(fence))

  const style = getComputedStyle(document.documentElement)
  const doors: Record<string, THREE.Mesh> = {}
  for (const [door, ring] of Object.entries(layout.exits)) {
    const shut = blocked.includes(door)
    const color = style.getPropertyValue(shut ? '--bad' : exitColor(door)).trim()
    const xs = ring.map((p) => p[0])
    const [l, r, y] = [Math.min(...xs), Math.max(...xs), Math.min(...ring.map((p) => p[1]))]
    // khung cửa màu của lối; bị chặn thì có thêm tấm chắn đỏ
    const paint = new THREE.MeshStandardMaterial({ color, roughness: 0.5 })
    const base = height((l + r) / 2, y)
    const gate = new THREE.Group()
    gate.position.set((l + r) / 2, base, -y)
    const beam = (w: number, h: number, x: number, up: number, deep = 0.24) => {
      const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, deep), paint)
      mesh.position.set(x, up, 0)
      mesh.castShadow = true
      gate.add(mesh)
    }
    const [wide, tall] = [r - l, 2.3]
    for (const side of [-1, 1]) beam(0.13, tall, (side * wide) / 2, tall / 2)
    beam(wide + 0.13, 0.42, 0, tall + 0.1, 0.3) // hộp biển tên lối
    const mat = new THREE.Mesh(new THREE.BoxGeometry(wide, 0.05, 1.3), new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.35 }))
    mat.position.set(0, 0.04, wells ? 0 : -0.75)
    const barrier = new THREE.Mesh(new THREE.BoxGeometry(wide, 1.7, 0.12).translate(0, 0.85, 0), paint)
    barrier.visible = shut
    gate.add(mat, barrier)
    const name = `${wells ? 'Thang' : 'Lối'} ${code}${door}`
    const text = sign(shut ? `${name} chặn` : name, color, shut ? 0.7 : 1)
    text.position.set((l + r) / 2, wells ? rowTop(y) + 4.5 : base + 3.3, wells ? -y - 3 : -y)
    doors[door] = barrier
    group.add(gate, text)
  }

  const seats = new THREE.InstancedMesh(seatShape(towardExit ? 1 : -1), new THREE.MeshStandardMaterial({ roughness: 0.48 }), layout.seats.length)
  seats.castShadow = seats.receiveShadow = true
  const at = new THREE.Object3D()
  layout.seats.forEach(([x, y], i) => {
    at.position.set(x, height(x, y), -y)
    at.updateMatrix()
    seats.setMatrixAt(i, at.matrix)
  })
  const crowd = new Crowd(layout.seats.length + chairPlaces(layout))
  group.add(seats, crowd)
  // bậc của cầu thang đi xuống
  const [stair, dark] = ['#b4bfba', '#939f9a'].map((color) => new THREE.MeshStandardMaterial({ color, roughness: 0.9 }))
  for (const w of layout.wells) {
    const n = Math.round((w.back - w.mouth) / 0.3)
    for (let i = 0; i < n; i++) {
      const y = w.mouth + ((i + 0.5) * (w.back - w.mouth)) / n
      const step = new THREE.Mesh(new THREE.BoxGeometry(w.width, 0.17, (w.back - w.mouth) / n), i % 2 ? dark : stair)
      step.position.set(w.x, height(w.x, y) - 0.085, -y)
      step.receiveShadow = true
      group.add(step)
    }
  }
  /** Chưa biết ai đang đi hướng nào thì: ngồi quay ra sân, trong hàng ghế quay về lối bậc gần nhất, còn lại quay về lối ra. */
  const face = (x: number, y: number, state: number) => {
    if (state === 2) return slope < 0 ? Math.PI : 0
    if (y <= 0 || aisles.some(([l, r]) => x >= l && x <= r)) return 0
    const mid = aisles.map(([l, r]) => (l + r) / 2).reduce((a, b) => (Math.abs(b - x) < Math.abs(a - x) ? b : a))
    return mid > x ? Math.PI / 2 : -Math.PI / 2
  }
  return { group, height, seats, crowd, doors, face, steps }
}

/** Hành lang nối các khu, lấy đúng đoạn sàn trong hồ sơ: sàn và tường thấp hai bên. */
export function corridor(k: { left: number; right: number; near: number; far: number }, ground: number, mouths: [number, number][] = []) {
  const [pale, core, pillar] = ['#d9dfdb', '#8f9b97', '#cfd6d2'].map((c) => new THREE.Color(c))
  const slabs = new Slabs()
  slabs.box(k.left, k.right, k.near, k.far, -0.35, 0, pale)
  slabs.box(k.left, k.right, k.near - 0.07, k.near + 0.07, -0.35, 0.92, pale)
  // tường phía khán đài chừa miệng các đường hầm
  const cuts = [k.left, ...mouths.toSorted((a, b) => a[0] - b[0]).flat(), k.right]
  for (let i = 0; i < cuts.length; i += 2) slabs.box(cuts[i], cuts[i + 1], k.far - 0.07, k.far + 0.07, -0.35, 0.92, pale)
  slabs.box(k.left, k.right, k.near + 1.6, k.far, -1.3, -0.9, pillar)
  slabs.box(k.left, k.right, k.near + 2, k.far, ground, -1.3, core)
  return new THREE.Group().add(slabs.mesh(concrete()))
}

/** Phần giữa hai khu chưa có bản vẽ: khối mờ cho liền mắt, có chữ nói rõ là minh họa. l, r, near, far: mét trên mặt bằng chung. */
export function ghost(l: number, r: number, near: number, far: number, slope: number, ground: number) {
  const front = -far * steep(slope)
  const side = new THREE.Shape([[near, 0], [far, front], [far, ground], [near, ground]].map(([y, up]) => new THREE.Vector2(y, up)))
  const shape = new THREE.ExtrudeGeometry(side, { depth: r - l, bevelEnabled: false }).rotateY(Math.PI / 2).translate(l, 0, 0)
  const body = new THREE.Mesh(shape, new THREE.MeshStandardMaterial({ color: '#c3cdc8', transparent: true, opacity: 0.38, roughness: 1, depthWrite: false }))
  const text = new Label('', 'plain', 3).write('Chưa có bản vẽ, vẽ minh họa')
  text.position.set((l + r) / 2, front / 2 + 2, -(near + far) / 2)
  return new THREE.Group().add(body, text)
}

/** Đặt một khu vào mặt bằng chung: gốc của khu ở (x, y), quay 0 hoặc 180 độ. Phải khớp evac/join.py. base: cao độ gốc của khu. */
export function putArea(group: THREE.Object3D, place: { x: number; y: number; turn: number }, base: number) {
  group.position.set(place.x, base, -place.y)
  if (place.turn) group.rotation.y = Math.PI
}

/** Đặt từng người của một khung hình lên mặt sàn, màu theo trạng thái ngồi, đi, đứng chờ. group: chỉ tô nhóm này, người khác màu nhạt. */
export function placePeople({ crowd, height, face }: Pick<ReturnType<typeof standBody>, 'crowd' | 'height' | 'face'>, people: Frames['frames'][number], group?: number) {
  const tones = ['--move3d', '--wait3d', '--sit3d'].map(css)
  const faint = css('--seat')
  const ways = waysOf(people)
  crowd.place(people.map(([x, y, state, kind], i) => {
    const way = state === 0 && ways ? ways[i] : NaN
    return { at: [x, height(x, y) + 0.02, -y], turn: Number.isNaN(way) ? face(x, y, state) : way, state,
      wide: kind === CHAIR ? 1.7 : 1, tone: group == null || kind === group ? tones[state] : faint } // xe lăn: một khối gồm cả người đi cùng
  }))
}
