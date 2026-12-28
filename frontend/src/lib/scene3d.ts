/** Dựng khán đài và người trong three.js, dùng chung cho bản một khu và cả tầng.
 * Nhận: mặt bằng và vị trí tính bằng mét. Trả: vật thể 3D. */
import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import type { Camera, Frames, Group, Hotspot, Layout, Point } from './api'
import { GROUPS, vi } from './api'
import { exitColor, zoneAt } from './scale'

/** Độ cao mặt sàn tại một điểm của mặt bằng, mét. */
export type Height = (x: number, y: number) => number
/** Độ dốc cầu thang đi xuống giữa hàng ghế. Bản vẽ mặt bằng không ghi, đặt 30 độ chỉ để hiển thị. */
const STAIR_SLOPE = Math.tan(Math.PI / 6)
const steep = (slope: number) => Math.tan((slope * Math.PI) / 180)

/** Mặt sàn: hành lang ở 0, bậc khán đài theo độ dốc, lòng cầu thang giữa hàng ghế thì đi xuống. */
export function terrain(layout: Layout, slope: number): Height {
  const row = (y: number) => Math.max(0, y) * steep(slope)
  return (x, y) => {
    const w = layout.wells.find((s) => Math.abs(x - s.x) <= s.width / 2 + 0.05 && y > s.mouth && y <= s.back + 0.1)
    return w ? row(w.mouth) - (y - w.mouth) * STAIR_SLOPE : row(y)
  }
}

export const css = (name: string) => new THREE.Color(getComputedStyle(document.documentElement).getPropertyValue(name).trim())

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

/** wide: bề ngang nhãn, để tên dài không bị cắt */
export function sign(text: string, color: string, wide = 320) {
  const canvas = document.createElement('canvas')
  canvas.width = wide
  canvas.height = 104
  paint(canvas, text, color)
  const map = new THREE.CanvasTexture(canvas)
  map.colorSpace = THREE.SRGBColorSpace
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map, depthTest: false }))
  sprite.scale.set((4.6 * wide) / 320, 1.5, 1)
  return sprite
}

export function paint(canvas: HTMLCanvasElement, text: string, color: string) {
  const g = canvas.getContext('2d')!
  g.clearRect(0, 0, canvas.width, canvas.height)
  g.font = "700 50px 'Plus Jakarta Sans Variable', 'Segoe UI', sans-serif"
  // nền ôm theo chữ, không rộng hơn khung
  const w = Math.min(canvas.width - 8, Math.max(312, g.measureText(text).width + 70))
  g.fillStyle = color
  g.beginPath()
  g.roundRect((canvas.width - w) / 2, 4, w, 96, 48)
  g.fill()
  g.fillStyle = '#fff'
  g.textAlign = 'center'
  g.textBaseline = 'middle'
  g.fillText(text, canvas.width / 2, 54)
}

export const blockOf = (zone: string) => zone.split('-')[0]

/** Nhãn tên khối ở giữa khối ghế; lúc phát lại thì ghi thêm số người còn trong khối. */
export function blockSigns(layout: Layout, height: Height) {
  const color = getComputedStyle(document.documentElement).getPropertyValue('--ink2').trim()
  const seats: Record<string, Point[]> = {}
  for (const p of layout.seats) (seats[blockOf(zoneAt(layout, p[0], p[1]))] ??= []).push(p)
  const group = new THREE.Group()
  const labels = Object.entries(seats).map(([name, list]) => {
    const [xs, ys] = [list.map((p) => p[0]), list.map((p) => p[1])]
    const [x, y] = [(Math.min(...xs) + Math.max(...xs)) / 2, (Math.min(...ys) + Math.max(...ys)) / 2]
    const canvas = document.createElement('canvas')
    canvas.width = 560
    canvas.height = 104
    const map = new THREE.CanvasTexture(canvas)
    map.colorSpace = THREE.SRGBColorSpace
    const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map, depthTest: false }))
    sprite.scale.set(7.54, 1.4, 1)
    sprite.position.set(x, height(x, y) + 1.8, -y)
    group.add(sprite)
    return { name, canvas, map, text: '' }
  })
  /** left: số người còn trong từng khối, bỏ trống khi không phát */
  const write = (left?: Record<string, number>) => {
    for (const l of labels) {
      const text = left ? `Khối ${l.name}: ${vi(left[l.name] ?? 0)} người` : `Khối ${l.name}`
      if (text === l.text) continue
      l.text = text
      paint(l.canvas, text, color)
      l.map.needsUpdate = true
    }
  }
  write()
  return { group, write }
}

/** Khung khán đài: bậc, lối bậc, cầu thang, hành lang, lối ra, ghế. code: tên khu ghi trước số lối. ground: cao độ đáy khối. */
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
  const text = sign(`Xe lăn ${b.places} chỗ${note}`, getComputedStyle(document.documentElement).getPropertyValue('--focus').trim(), 760)
  text.position.copy(plate.position).add(new THREE.Vector3(0, 2.6, 0))
  group.add(plate, text)
  return group
}

export function standBody(layout: Layout, blocked: string[], slope: number, ground: number, code = '') {
  const group = new THREE.Group()
  const height = terrain(layout, slope)
  const rowTop = (y: number) => Math.max(0, y) * steep(slope)
  const towardExit = slope < 0 // ghế quay lưng về lối ra
  const solid = (color: THREE.ColorRepresentation) => new THREE.MeshStandardMaterial({ color, roughness: 0.9 })
  const concrete = solid('#dde1dd')
  const stair = solid('#b3bbb5')
  const block = (left: number, right: number, y: number, deep: number, top: number, m: THREE.Material) => {
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(right - left, top - ground, deep), m)
    mesh.position.set((left + right) / 2, (top + ground) / 2, -y)
    group.add(mesh)
  }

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
  for (const y of ys) {
    const xs = extent(y)
    if (!xs.length) continue
    // chừa lòng cầu thang đi xuống, để thấy người ở trong
    const open = layout.wells.filter((w) => y > w.mouth && y < w.back).sort((a, b) => a.x - b.x)
    const cuts = [Math.min(...xs), ...open.flatMap((w) => [w.x - w.width / 2, w.x + w.width / 2]), Math.max(...xs)]
    for (let i = 0; i < cuts.length; i += 2) block(cuts[i], cuts[i + 1], y, pitch, rowTop(y), concrete)
    for (const [l, r, end] of aisles) {
      const w = layout.wells.find((well) => well.x > l && well.x < r && y > well.mouth && y < well.landing)
      if (y > end) continue
      if (!w) block(l, r, y, pitch * 0.98, rowTop(y) + 0.03, stair)
      // ngang cầu thang thì đi bằng hai lối phụ hai bên
      else for (const side of [-1, 1]) {
        const [a, b] = [w.x + side * (w.width / 2 + 0.165), w.x + side * (w.width / 2 + 0.165 + w.side)]
        block(Math.min(a, b), Math.max(a, b), y, pitch * 0.98, rowTop(y) + 0.03, stair)
      }
    }
  }

  // Hành lang và đường hầm, có viền để thấy đường đi
  const floor = below(layout.outline)
  if (floor.length > 2 && !layout.wells.length) {
    const shape = new THREE.Shape(floor.map(([x, y]) => new THREE.Vector2(x, y)))
    for (const hole of layout.holes.map(below)) if (hole.length > 2) shape.holes.push(new THREE.Path(hole.map(([x, y]) => new THREE.Vector2(x, y))))
    const flat = new THREE.ExtrudeGeometry(shape, { depth: 0.2, bevelEnabled: false }).rotateX(-Math.PI / 2).translate(0, -0.2, 0)
    group.add(new THREE.Mesh(flat, solid('#e4e7e3')))
    group.add(new THREE.LineSegments(new THREE.EdgesGeometry(flat), new THREE.LineBasicMaterial({ color: '#98a29c' })))
  }

  const style = getComputedStyle(document.documentElement)
  const doors: Record<string, THREE.Mesh> = {}
  for (const [door, ring] of Object.entries(layout.exits)) {
    const shut = blocked.includes(door)
    const color = style.getPropertyValue(shut ? '--bad' : exitColor(door)).trim()
    const xs = ring.map((p) => p[0])
    const [l, r, y] = [Math.min(...xs), Math.max(...xs), Math.min(...ring.map((p) => p[1]))]
    const bar = new THREE.Mesh(new THREE.BoxGeometry(r - l, shut ? 1.8 : 0.12, 0.2), new THREE.MeshBasicMaterial({ color }))
    const base = height((l + r) / 2, y)
    bar.position.set((l + r) / 2, base + (shut ? 0.9 : 0.06), -y)
    const name = `${layout.wells.length ? 'Thang' : 'Lối'} ${code}${door}`
    const text = sign(shut ? `${name} chặn` : name, color, code || layout.wells.length ? 400 : 320)
    text.position.set((l + r) / 2, layout.wells.length ? rowTop(y) + 4.5 : 3.2, layout.wells.length ? -y - 3 : -y)
    doors[door] = bar
    group.add(bar, text)
  }

  const part = (w: number, h: number, d: number, x: number, y: number, z: number) => new THREE.BoxGeometry(w, h, d).translate(x, y, z)
  const chair = mergeGeometries([part(0.4, 0.07, 0.36, 0, 0.4, 0), part(0.4, 0.42, 0.06, 0, 0.62, towardExit ? 0.18 : -0.18), part(0.08, 0.38, 0.2, 0, 0.19, 0)])
  const seats = new THREE.InstancedMesh(chair, solid('#ffffff'), layout.seats.length)
  const at = new THREE.Object3D()
  layout.seats.forEach(([x, y], i) => {
    at.position.set(x, height(x, y), -y)
    at.updateMatrix()
    seats.setMatrixAt(i, at.matrix)
  })
  const body = mergeGeometries([new THREE.CapsuleGeometry(0.17, 0.75, 3, 8).translate(0, 0.72, 0), new THREE.SphereGeometry(0.13, 8, 6).translate(0, 1.5, 0)])
  const crowd = new THREE.InstancedMesh(body, new THREE.MeshStandardMaterial({ roughness: 0.6, emissive: '#ffffff', emissiveIntensity: 0 }), layout.seats.length + chairPlaces(layout))
  crowd.frustumCulled = false
  crowd.count = 0
  group.add(seats, crowd)
  // bậc của cầu thang đi xuống
  const dark = solid('#8d9791')
  for (const w of layout.wells) {
    const n = Math.round((w.back - w.mouth) / 0.3)
    for (let i = 0; i < n; i++) {
      const y = w.mouth + ((i + 0.5) * (w.back - w.mouth)) / n
      const step = new THREE.Mesh(new THREE.BoxGeometry(w.width, 0.17, (w.back - w.mouth) / n), i % 2 ? dark : stair)
      step.position.set(w.x, height(w.x, y) - 0.085, -y)
      group.add(step)
    }
  }
  return { group, height, seats, crowd, doors }
}

/** Đặt một khu vào mặt bằng chung: gốc của khu ở (x, y), quay 0 hoặc 180 độ. Phải khớp evac/join.py. base: cao độ gốc của khu. */
export function putArea(group: THREE.Object3D, place: { x: number; y: number; turn: number }, base: number) {
  group.position.set(place.x, base, -place.y)
  if (place.turn) group.rotation.y = Math.PI
}

const at = new THREE.Object3D()
/** Đặt từng người của một khung hình lên mặt sàn, màu theo trạng thái ngồi, đi, đứng chờ. group: chỉ tô nhóm này, người khác màu nhạt. */
export function placePeople(crowd: THREE.InstancedMesh, people: Frames['frames'][number], height: Height, most: number, group?: number) {
  const tones = ['--move', '--wait', '--sit'].map(css)
  const faint = css('--seat')
  crowd.count = Math.min(people.length, most)
  for (let i = 0; i < crowd.count; i++) {
    const [x, y, state, kind] = people[i]
    at.position.set(x, height(x, y) + (state === 2 ? 0.05 : 0), -y)
    const wide = kind === CHAIR ? 2.4 : 1 // một khối gồm xe lăn và người đi cùng
    at.scale.set(wide, state === 2 ? 0.72 : 1, wide)
    at.updateMatrix()
    crowd.setMatrixAt(i, at.matrix)
    crowd.setColorAt(i, group == null || kind === group ? tones[state] : faint)
  }
  at.scale.set(1, 1, 1)
  crowd.instanceMatrix.needsUpdate = true
  if (crowd.instanceColor) crowd.instanceColor.needsUpdate = true
}

/** Mặt cỏ và vạch biên trước khán đài. far: mép khán đài phía sân. */
export function pitchSide(x0: number, x1: number, far: number, ground: number) {
  const group = new THREE.Group()
  const grass = new THREE.Mesh(new THREE.PlaneGeometry(x1 - x0 + 8, 11), new THREE.MeshStandardMaterial({ color: '#b4cbb2', roughness: 0.9 }))
  grass.rotation.x = -Math.PI / 2
  grass.position.set((x0 + x1) / 2, ground, -(far + 7.5))
  const line = new THREE.Mesh(new THREE.PlaneGeometry(x1 - x0 + 8, 0.15), new THREE.MeshBasicMaterial({ color: '#ffffff' }))
  line.rotation.x = -Math.PI / 2
  line.position.set((x0 + x1) / 2, ground + 0.02, -(far + 4.5))
  group.add(grass, line)
  return group
}

export function free(root: THREE.Object3D) {
  root.traverse((o) => {
    const mesh = o as THREE.Mesh
    mesh.geometry?.dispose()
    for (const m of [mesh.material].flat()) {
      if (m && 'map' in m) (m.map as THREE.Texture | null)?.dispose()
      m?.dispose()
    }
  })
}

/** Khung vẽ, máy quay và nút xoay. Chỉ vẽ khi có gì đổi, máy yếu vẫn mát. */
export function openStage(box: HTMLElement, lightX: number, onReady: () => void) {
  const renderer = new THREE.WebGLRenderer({ antialias: true })
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5))
  box.append(renderer.domElement)
  const scene = new THREE.Scene()
  scene.background = css('--card')
  scene.add(new THREE.HemisphereLight('#ffffff', '#c4cac5', 2.3))
  const sun = new THREE.DirectionalLight('#ffffff', 1.3)
  sun.position.set(lightX, 40, 10)
  scene.add(sun)
  const camera = new THREE.PerspectiveCamera(38, 1, 0.2, 400)
  // Lăn chuột là cuộn trang; giữ Ctrl mới phóng to
  renderer.domElement.addEventListener('wheel', (e) => { if (!e.ctrlKey) e.stopImmediatePropagation() })
  const controls = new OrbitControls(camera, renderer.domElement)
  controls.zoomSpeed = 0.7
  let queued = 0
  const draw = () => { queued ||= requestAnimationFrame(() => {
    queued = 0
    renderer.render(scene, camera)
  }) }
  controls.addEventListener('change', draw)
  let flight = 0
  /** dừng máy quay đang bay, khi người xem tự xoay hoặc chọn chỗ khác */
  const stop = () => cancelAnimationFrame(flight)
  controls.addEventListener('start', stop)
  /** Bay từ góc cũ tới góc vừa đặt trong nửa giây, để người xem không mất phương hướng. */
  const fly = (from: THREE.Vector3, seen: THREE.Vector3) => {
    const [to, goal] = [camera.position.clone().sub(controls.target), controls.target.clone()]
    const away = from.clone().sub(seen)
    const began = performance.now()
    const tick = (t: number) => {
      const part = Math.min(1, Math.max(0, (t - began) / 500))
      const k = part * part * (3 - 2 * part)
      controls.target.lerpVectors(seen, goal, k)
      const dir = away.clone().normalize().lerp(to.clone().normalize(), k).normalize()
      camera.position.copy(dir.multiplyScalar(away.length() + (to.length() - away.length()) * k)).add(controls.target)
      controls.update()
      draw()
      if (part < 1) flight = requestAnimationFrame(tick)
    }
    tick(began)
  }
  /** Lại gần hoặc lùi xa, k nhỏ hơn 1 là lại gần. */
  const zoom = (k: number) => {
    stop()
    camera.position.sub(controls.target).multiplyScalar(k).add(controls.target)
    controls.update()
    draw()
  }
  /** bỏ phần xoay còn dở, để nút góc nhìn luôn ra đúng góc */
  const aim = (target: THREE.Vector3, dir: [number, number, number], far: number, most = 110) => {
    stop()
    const [from, seen] = [camera.position.clone(), controls.target.clone()]
    controls.reset()
    controls.minDistance = 6
    controls.maxDistance = most
    controls.maxPolarAngle = Math.PI * 0.49
    camera.fov = 38
    camera.updateProjectionMatrix()
    controls.target.copy(target)
    camera.position.copy(new THREE.Vector3(...dir).normalize().multiplyScalar(far)).add(target)
    controls.update()
    draw()
    if (!first && !matchMedia('(prefers-reduced-motion: reduce)').matches) fly(from, seen)
  }
  let first = true
  const watch = new ResizeObserver(([{ contentRect: { width, height } }]) => {
    if (!width || !height) return
    renderer.setSize(width, height)
    camera.aspect = width / height
    camera.updateProjectionMatrix()
    if (first) onReady()
    first = false
    draw()
  })
  watch.observe(box)
  return { scene, camera, controls, canvas: renderer.domElement, draw, aim, zoom, stop, dispose() {
    watch.disconnect()
    stop()
    cancelAnimationFrame(queued)
    controls.dispose()
    free(scene)
    renderer.dispose()
    renderer.domElement.remove()
  } }
}

/** Lớp camera và chỗ nghẽn, tách riêng để bật tắt mà không dựng lại khán đài. angle: góc nhìn của camera, độ. */
export function overlay(layout: Layout, height: Height, cameras: Camera[] = [], angle = 0, spots?: Hotspot[], code = '') {
  const group = new THREE.Group()
  const blue = css('--e1')
  const [left, , right, top] = layout.bounds
  for (const c of cameras) {
    const [x, y] = c.at
    const box = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.35, 0.5), new THREE.MeshBasicMaterial({ color: blue }))
    box.position.set(x, c.height, -y)
    const pole = new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(x, 0, -y), new THREE.Vector3(x, c.height, -y)]), new THREE.LineBasicMaterial({ color: blue }))
    const text = sign(c.id, `#${blue.getHexString()}`)
    text.scale.set(3.4, 1.1, 1)
    text.position.set(x, c.height + 0.9, -y)
    // vùng nhìn thấy, trải trên mặt sàn hoặc mặt bậc
    const [from, turn] = c.heading == null ? [0, 360] : [c.heading - angle / 2, angle]
    const points = [new THREE.Vector3(x, height(x, y) + 0.12, -y)]
    const n = 24
    for (let i = 0; i <= n; i++) {
      const a = ((from + (turn * i) / n) * Math.PI) / 180
      const px = Math.min(right, Math.max(left, x + Math.cos(a) * c.reach))
      const py = Math.min(top, y + Math.sin(a) * c.reach)
      points.push(new THREE.Vector3(px, height(px, py) + 0.12, -py))
    }
    const fan = new THREE.BufferGeometry().setFromPoints(points)
    fan.setIndex(Array.from({ length: n }, (_, i) => [0, i + 1, i + 2]).flat())
    group.add(box, pole, text, new THREE.Mesh(fan, new THREE.MeshBasicMaterial({
      color: blue, transparent: true, opacity: c.kind === 'count' ? 0.3 : 0.1, side: THREE.DoubleSide, depthWrite: false })))
  }
  const red = css('--bad')
  spots?.forEach((h, i) => {
    const [x, y] = h.at
    const ring = new THREE.Mesh(new THREE.RingGeometry(0.95, 1.25, 32), new THREE.MeshBasicMaterial({ color: red, side: THREE.DoubleSide, depthTest: false }))
    ring.rotation.x = -Math.PI / 2
    ring.position.set(x, height(x, y) + 0.15, -y)
    const text = sign(`Nghẽn ${code}${i + 1}`, `#${red.getHexString()}`)
    text.scale.set(3.2, 1.04, 1)
    text.position.set(x, height(x, y) + 3, -y)
    group.add(ring, text)
  })
  return group
}
