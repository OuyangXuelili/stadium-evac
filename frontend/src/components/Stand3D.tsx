import { useEffect, useRef, useState } from 'react'
import * as THREE from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'
import type { CameraPlan, Frames, Hotspot, Incident, Layout, Plan, Point } from '../lib/api'
import { exitColor, zoneAt } from '../lib/scale'
import { vi } from '../lib/api'

type Props = {
  layout: Layout
  blocked: string[]
  /** Độ dốc tính từ lối ra đi vào, số âm là thấp dần về phía sân cỏ */
  slope: number
  people?: Frames['frames'][number]
  plan?: Plan
  cameras?: CameraPlan
  spots?: Hotspot[]
  incident?: Incident
  showLeds?: boolean
  now?: number
  /** Có đủ mọi ghế thì mới đánh được số hàng; trang kết quả chỉ có ghế có người */
  allSeats?: boolean
  label: string
  className?: string
}
const VIEWS = { back: 'Từ hành lang', pitch: 'Từ sân cỏ', top: 'Từ trên' }
type View = keyof typeof VIEWS

const css = (name: string) => new THREE.Color(getComputedStyle(document.documentElement).getPropertyValue(name).trim())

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

function sign(text: string, color: string) {
  const canvas = document.createElement('canvas')
  canvas.width = 320
  canvas.height = 104
  paint(canvas, text, color)
  const map = new THREE.CanvasTexture(canvas)
  map.colorSpace = THREE.SRGBColorSpace
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map, depthTest: false }))
  sprite.scale.set(4.6, 1.5, 1)
  return sprite
}

function paint(canvas: HTMLCanvasElement, text: string, color: string) {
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

const blockOf = (zone: string) => zone.split('-')[0]

/** Nhãn tên khối ở giữa khối ghế; lúc phát lại thì ghi thêm số người còn trong khối. */
function blockSigns(layout: Layout, height: (y: number) => number) {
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
    sprite.position.set(x, height(y) + 1.8, -y)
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

type Stage = {
  scene: THREE.Scene
  seats: THREE.InstancedMesh
  crowd: THREE.InstancedMesh
  height: (y: number) => number
  look: (view: View) => void
  /** Đặt mắt ở một ghế, nhìn ra sân hoặc về phía lối ra */
  sit: (seat: number, toward: 'pitch' | 'exit') => void
  count: (left?: Record<string, number>) => void
  draw: () => void
}

function build(box: HTMLElement, { layout, blocked, slope }: Pick<Props, 'layout' | 'blocked' | 'slope'>, onPick: (seat: number | null) => void) {
  const [x0, y0, x1, y1] = layout.bounds
  const rise = Math.tan((slope * Math.PI) / 180)
  const height = (y: number) => Math.max(0, y) * rise
  const ground = Math.min(0, height(y1)) - 0.6
  const renderer = new THREE.WebGLRenderer({ antialias: true })
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5))
  box.append(renderer.domElement)
  const scene = new THREE.Scene()
  scene.background = css('--card')
  scene.add(new THREE.HemisphereLight('#ffffff', '#c4cac5', 2.3))
  const sun = new THREE.DirectionalLight('#ffffff', 1.3)
  sun.position.set(x0 - 20, 40, 10)
  scene.add(sun)

  const solid = (color: THREE.ColorRepresentation) => new THREE.MeshStandardMaterial({ color, roughness: 0.9 })
  const concrete = solid('#dde1dd')
  const stair = solid('#b3bbb5')
  const block = (left: number, right: number, y: number, deep: number, top: number, m: THREE.Material) => {
    const mesh = new THREE.Mesh(new THREE.BoxGeometry(right - left, top - ground, deep), m)
    mesh.position.set((left + right) / 2, (top + ground) / 2, -y)
    scene.add(mesh)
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
    if (xs.length) block(Math.min(...xs), Math.max(...xs), y, pitch, height(y), concrete)
    for (const [l, r, end] of aisles) if (y <= end) block(l, r, y, pitch * 0.98, height(y) + 0.03, stair)
  }

  // Hành lang và đường hầm, có viền để thấy đường đi
  const floor = below(layout.outline)
  if (floor.length > 2) {
    const shape = new THREE.Shape(floor.map(([x, y]) => new THREE.Vector2(x, y)))
    for (const hole of layout.holes.map(below)) if (hole.length > 2) shape.holes.push(new THREE.Path(hole.map(([x, y]) => new THREE.Vector2(x, y))))
    const flat = new THREE.ExtrudeGeometry(shape, { depth: 0.2, bevelEnabled: false }).rotateX(-Math.PI / 2).translate(0, -0.2, 0)
    scene.add(new THREE.Mesh(flat, solid('#e4e7e3')))
    scene.add(new THREE.LineSegments(new THREE.EdgesGeometry(flat), new THREE.LineBasicMaterial({ color: '#98a29c' })))
  }

  // Mặt cỏ trước khán đài
  if (slope < 0) {
    const grass = new THREE.Mesh(new THREE.PlaneGeometry(x1 - x0 + 8, 11), solid('#b4cbb2'))
    grass.rotation.x = -Math.PI / 2
    grass.position.set((x0 + x1) / 2, ground, -(y1 + 7.5))
    const line = new THREE.Mesh(new THREE.PlaneGeometry(x1 - x0 + 8, 0.15), new THREE.MeshBasicMaterial({ color: '#ffffff' }))
    line.rotation.x = -Math.PI / 2
    line.position.set((x0 + x1) / 2, ground + 0.02, -(y1 + 4.5))
    scene.add(grass, line)
  }

  const style = getComputedStyle(document.documentElement)
  for (const [door, ring] of Object.entries(layout.exits)) {
    const shut = blocked.includes(door)
    const color = style.getPropertyValue(shut ? '--bad' : exitColor(door)).trim()
    const xs = ring.map((p) => p[0])
    const [l, r, y] = [Math.min(...xs), Math.max(...xs), Math.min(...ring.map((p) => p[1]))]
    const bar = new THREE.Mesh(new THREE.BoxGeometry(r - l, shut ? 1.8 : 0.12, 0.2), new THREE.MeshBasicMaterial({ color }))
    bar.position.set((l + r) / 2, shut ? 0.9 : 0.06, -y)
    const text = sign(shut ? `Lối ${door} chặn` : `Lối ${door}`, color)
    text.position.set((l + r) / 2, 3.2, -y)
    scene.add(bar, text)
  }

  const part = (w: number, h: number, d: number, x: number, y: number, z: number) => new THREE.BoxGeometry(w, h, d).translate(x, y, z)
  const chair = mergeGeometries([part(0.4, 0.07, 0.36, 0, 0.4, 0), part(0.4, 0.42, 0.06, 0, 0.62, slope < 0 ? 0.18 : -0.18), part(0.08, 0.38, 0.2, 0, 0.19, 0)])
  const seats = new THREE.InstancedMesh(chair, solid('#ffffff'), layout.seats.length)
  const at = new THREE.Object3D()
  layout.seats.forEach(([x, y], i) => {
    at.position.set(x, height(y), -y)
    at.updateMatrix()
    seats.setMatrixAt(i, at.matrix)
  })
  const body = mergeGeometries([new THREE.CapsuleGeometry(0.17, 0.75, 3, 8).translate(0, 0.72, 0), new THREE.SphereGeometry(0.13, 8, 6).translate(0, 1.5, 0)])
  const crowd = new THREE.InstancedMesh(body, new THREE.MeshStandardMaterial({ roughness: 0.6, emissive: '#ffffff', emissiveIntensity: 0 }), layout.seats.length)
  crowd.frustumCulled = false
  crowd.count = 0
  const signs = blockSigns(layout, height)
  scene.add(seats, crowd, signs.group)

  const camera = new THREE.PerspectiveCamera(38, 1, 0.2, 400)
  // Lăn chuột là cuộn trang; giữ Ctrl mới phóng to
  renderer.domElement.addEventListener('wheel', (e) => { if (!e.ctrlKey) e.stopImmediatePropagation() })
  const controls = new OrbitControls(camera, renderer.domElement)
  controls.maxPolarAngle = Math.PI * 0.49
  controls.minDistance = 6
  controls.maxDistance = 110
  controls.zoomSpeed = 0.7
  // Chỉ vẽ khi có gì đổi, máy yếu vẫn mát
  let queued = 0
  const draw = () => { queued ||= requestAnimationFrame(() => {
    queued = 0
    renderer.render(scene, camera)
  }) }
  controls.addEventListener('change', draw)
  const [cx, wide] = [(x0 + x1) / 2, Math.max(x1 - x0, y1 - y0)]
  const look = (view: View) => {
    controls.reset() // bỏ phần xoay còn dở, để nút góc nhìn luôn ra đúng góc
    controls.minDistance = 6
    controls.maxPolarAngle = Math.PI * 0.49
    camera.fov = 38
    camera.updateProjectionMatrix()
    signs.group.visible = true
    const far = (wide * 0.72) / Math.tan((camera.fov * Math.PI) / 360) / Math.min(1.5, Math.max(0.7, camera.aspect))
    const [y, target] = [(y0 + y1) / 2, height(y1) / 2]
    controls.target.set(cx, target, -y)
    const dir = view === 'top' ? [0, 1, 0.001] : view === 'pitch' ? [0.22, 0.5, -1] : [-0.2, 0.8, 0.9]
    camera.position.copy(new THREE.Vector3(...dir).normalize().multiplyScalar(far * (view === 'top' ? 1.15 : 1))).add(controls.target)
    controls.update()
    draw()
  }
  const sit = (seat: number, toward: 'pitch' | 'exit') => {
    const [x, y] = layout.seats[seat]
    controls.reset()
    controls.minDistance = 0.1
    controls.maxPolarAngle = Math.PI
    camera.fov = 65
    camera.updateProjectionMatrix()
    signs.group.visible = false
    const eye = new THREE.Vector3(x, height(y) + (toward === 'exit' ? 1.6 : 1.2), -y) // đứng dậy tìm lối, ngồi xem trận đấu
    // cửa mở gần nhất theo đường chim bay, chỉ để chọn hướng nhìn
    const doors = Object.entries(layout.exits).filter(([d]) => !blocked.includes(d)).map(([, ring]) =>
      new THREE.Vector3(ring.reduce((n, p) => n + p[0], 0) / ring.length, 1, -ring.reduce((n, p) => n + p[1], 0) / ring.length))
    const goal = toward === 'exit' ? doors.reduce((a, b) => (a.distanceTo(eye) <= b.distanceTo(eye) ? a : b))
      : new THREE.Vector3(x, slope < 0 ? ground : eye.y, -(y1 + 12))
    camera.position.copy(eye)
    controls.target.copy(eye).add(goal.sub(eye).normalize().multiplyScalar(0.5))
    controls.update()
    draw()
  }
  // Bấm vào ghế để chọn; kéo để xoay thì không tính là bấm
  let pressed = [0, 0]
  const ray = new THREE.Raycaster()
  renderer.domElement.addEventListener('pointerdown', (e) => { pressed = [e.clientX, e.clientY] })
  renderer.domElement.addEventListener('pointerup', (e) => {
    if (Math.hypot(e.clientX - pressed[0], e.clientY - pressed[1]) > 5) return
    const r = renderer.domElement.getBoundingClientRect()
    ray.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, 1 - ((e.clientY - r.top) / r.height) * 2), camera)
    onPick(ray.intersectObject(seats)[0]?.instanceId ?? null)
  })
  let first = true
  const watch = new ResizeObserver(([{ contentRect: { width, height: h } }]) => {
    if (!width || !h) return
    renderer.setSize(width, h)
    camera.aspect = width / h
    camera.updateProjectionMatrix()
    if (first) look('back')
    first = false
    draw()
  })
  watch.observe(box)
  const stage: Stage = { scene, seats, crowd, height, look, sit, count: signs.write, draw }
  return { stage, dispose() {
    watch.disconnect()
    cancelAnimationFrame(queued)
    controls.dispose()
    scene.traverse((o) => {
      const mesh = o as THREE.Mesh
      mesh.geometry?.dispose()
      for (const m of [mesh.material].flat()) {
        if (m && 'map' in m) (m.map as THREE.Texture | null)?.dispose()
        m?.dispose()
      }
    })
    renderer.dispose()
    renderer.domElement.remove()
  } }
}

/** Lớp camera và điểm chết, tách riêng để bật tắt mà không dựng lại khán đài. */
function overlay(layout: Layout, height: (y: number) => number, cameras?: CameraPlan, spots?: Hotspot[]) {
  const group = new THREE.Group()
  const blue = css('--e1')
  const [left, , right, top] = layout.bounds
  for (const c of cameras?.cameras ?? []) {
    const [x, y] = c.at
    const box = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.35, 0.5), new THREE.MeshBasicMaterial({ color: blue }))
    box.position.set(x, c.height, -y)
    const pole = new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(x, 0, -y), new THREE.Vector3(x, c.height, -y)]), new THREE.LineBasicMaterial({ color: blue }))
    const text = sign(c.id, `#${blue.getHexString()}`)
    text.scale.set(3.4, 1.1, 1)
    text.position.set(x, c.height + 0.9, -y)
    // vùng nhìn thấy, trải trên mặt sàn hoặc mặt bậc
    const [from, turn] = c.heading == null ? [0, 360] : [c.heading - cameras!.angle / 2, cameras!.angle]
    const points = [new THREE.Vector3(x, height(y) + 0.12, -y)]
    const n = 24
    for (let i = 0; i <= n; i++) {
      const a = ((from + (turn * i) / n) * Math.PI) / 180
      const px = Math.min(right, Math.max(left, x + Math.cos(a) * c.reach))
      const py = Math.min(top, y + Math.sin(a) * c.reach)
      points.push(new THREE.Vector3(px, height(py) + 0.12, -py))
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
    ring.position.set(x, height(y) + 0.15, -y)
    const text = sign(`Chết ${i + 1}`, `#${red.getHexString()}`)
    text.scale.set(3.2, 1.04, 1)
    text.position.set(x, height(y) + 3, -y)
    group.add(ring, text)
  })
  return group
}

/** Vật rơi và đèn LED. Mũi tên lấy màu của lối đang chỉ tới; đèn ở phía bị chặn mà chưa đổi hướng thì tắt. */
function hazard(inc: Incident, phase: Phase, height: (y: number) => number, showLeds: boolean) {
  const group = new THREE.Group()
  const red = css('--bad')
  const xs = inc.area.map((p) => p[0])
  const ys = inc.area.map((p) => p[1])
  const [l, r, b, t] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)]
  if (phase !== 'before') {
    // vị trí từng thanh cố định theo thứ tự, để hình không nhảy khi vẽ lại
    const beam = new THREE.MeshStandardMaterial({ color: '#7d5a4a', roughness: 1 })
    const n = Math.max(4, Math.round((t - b) * 3))
    for (let i = 0; i < n; i++) {
      const y = b + ((i + 0.5) / n) * (t - b)
      const mesh = new THREE.Mesh(new THREE.BoxGeometry((r - l) * 1.05, 0.16, 0.22), beam)
      mesh.position.set((l + r) / 2, height(y) + 0.25 + 0.18 * (i % 3), -y)
      mesh.rotation.set(0.2 * ((i % 2) * 2 - 1), 0.55 * (((i * 7) % 5) / 2 - 1), 0.22 * (((i * 3) % 5) / 2 - 1))
      group.add(mesh)
    }
    const text = sign('Vật rơi', `#${red.getHexString()}`)
    text.scale.set(3.6, 1.17, 1)
    text.position.set((l + r) / 2, height((b + t) / 2) + 2.6, -(b + t) / 2)
    group.add(text)
  }
  if (showLeds) for (const lamp of inc.leds) {
    const to = phase === 'lit' ? lamp.to : lamp.aisle
    const off = phase === 'fallen' && lamp.shut
    const [x, y] = lamp.at
    const paint = new THREE.MeshBasicMaterial({ color: off ? css('--sit') : css(exitColor(String(to))) })
    const side = lamp.side === 'trai' ? -0.12 : lamp.side === 'phai' ? 0.12 : 0
    const strip = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.7, 0.14), paint)
    strip.position.set(x + side, height(y) + 0.35, -y)
    const arrow = new THREE.Mesh(new THREE.ConeGeometry(0.3, 0.75, 4), paint)
    arrow.position.set(x + side, height(y) + 1, -y)
    // mũi tên nằm ngang: sang lối khác thì chỉ dọc hàng ghế, không thì chỉ xuống lối ra
    if (to === lamp.aisle) arrow.rotation.x = Math.PI / 2
    else arrow.rotation.z = to > lamp.aisle ? -Math.PI / 2 : Math.PI / 2
    group.add(strip, arrow)
  }
  return group
}

type Phase = 'before' | 'fallen' | 'lit'

function clear(s: Stage, group: THREE.Group) {
  s.scene.remove(group)
  group.traverse((o) => {
    const mesh = o as THREE.Mesh
    mesh.geometry?.dispose()
    for (const m of [mesh.material].flat()) {
      if (m && 'map' in m) (m.map as THREE.Texture | null)?.dispose()
      m?.dispose()
    }
  })
  s.draw()
}

/** Khán đài dựng khối từ mặt bằng và độ dốc trong hồ sơ; người là vị trí thật của lượt chạy. */
export default function Stand3D({ layout, blocked, slope, people, plan, cameras, spots, incident, showLeds = true, now = 0, allSeats = false, label, className = '' }: Props) {
  const box = useRef<HTMLDivElement>(null)
  const stage = useRef<Stage>(null)
  const [failed, setFailed] = useState(false)
  const [seat, setSeat] = useState<number | null>(null)
  const shut = blocked.join()

  useEffect(() => {
    try {
      const made = build(box.current!, { layout, blocked: shut ? shut.split(',') : [], slope }, setSeat)
      stage.current = made.stage
      return () => {
        made.dispose()
        setSeat(null)
      }
    } catch { queueMicrotask(() => setFailed(true)) }
  }, [layout, shut, slope])

  const playing = !!people
  useEffect(() => {
    const s = stage.current
    if (!s) return
    const plain = css('--seat')
    const colors: Record<string, THREE.Color> = {}
    layout.seats.forEach(([x, y], i) => {
      const door = plan?.[zoneAt(layout, x, y)]
      s.seats.setColorAt(i, door && !playing ? (colors[door] ??= css(exitColor(door)).lerp(new THREE.Color('#fff'), 0.3)) : plain)
    })
    s.seats.instanceColor!.needsUpdate = true
    s.draw()
  }, [layout, shut, slope, plan, playing])

  useEffect(() => {
    const s = stage.current
    if (!s) return
    const tones = ['--move', '--wait', '--sit'].map(css)
    const at = new THREE.Object3D()
    const list = people ?? []
    s.crowd.count = Math.min(list.length, layout.seats.length)
    for (let i = 0; i < s.crowd.count; i++) {
      const [x, y, state] = list[i]
      at.position.set(x, s.height(y) + (state === 2 ? 0.05 : 0), -y)
      at.scale.set(1, state === 2 ? 0.72 : 1, 1)
      at.updateMatrix()
      s.crowd.setMatrixAt(i, at.matrix)
      s.crowd.setColorAt(i, tones[state])
    }
    const left: Record<string, number> = {}
    // y <= 0 là đã vào hầm hoặc hành lang
    for (const [x, y] of list) if (y > 0) {
      const b = blockOf(zoneAt(layout, x, y))
      left[b] = (left[b] ?? 0) + 1
    }
    s.count(people && left)
    s.crowd.instanceMatrix.needsUpdate = true
    if (s.crowd.instanceColor) s.crowd.instanceColor.needsUpdate = true
    s.draw()
  }, [layout, shut, slope, people])

  const marks = spots?.map((h) => h.place).join()
  useEffect(() => {
    const s = stage.current
    if (!s) return
    const group = overlay(layout, s.height, cameras, spots)
    s.scene.add(group)
    s.draw()
    return () => clear(s, group)
    // spots là mảng mới ở mỗi lần vẽ, marks cho biết nội dung có đổi không
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [layout, shut, slope, cameras, marks])

  const phase: Phase = !incident || now < incident.at ? 'before' : incident.lit != null && now >= incident.lit ? 'lit' : 'fallen'
  const key = incident && JSON.stringify([incident.area, incident.leds])
  useEffect(() => {
    const s = stage.current
    if (!s || !incident) return
    const group = hazard(incident, phase, s.height, showLeds)
    s.scene.add(group)
    s.draw()
    return () => clear(s, group)
    // incident được dựng lại ở mỗi lần vẽ, key cho biết nội dung có đổi không
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [layout, shut, slope, key, phase, showLeds])

  if (failed) return <p className="error">Trình duyệt này không mở được 3D. Hãy xem ở chế độ mặt bằng.</p>
  const picked = seat == null ? null : layout.seats[seat]
  const block = picked && blockOf(zoneAt(layout, picked[0], picked[1]))
  // cùng cách đánh số hàng với evac/audience.py: tính trong từng khối, hàng 1 gần lối ra nhất
  const row = picked && allSeats && layout.seats.filter((p) => blockOf(zoneAt(layout, p[0], p[1])) === block).map((p) => p[1])
    .sort((a, b) => a - b).filter((y, i, all) => !i || y - all[i - 1] > 0.2).filter((y) => y <= picked[1] + 0.001).length
  return <div className={`stage ${className}`}>
    <div ref={box} className="canvas" role="img" aria-label={label} />
    {picked && <div className="views seat" role="group" aria-label="Nhìn từ ghế đã chọn">
      <strong>Khối {block}{row ? `, hàng ${row}` : ''}</strong>
      <button type="button" onClick={() => stage.current?.sit(seat!, 'pitch')}>Nhìn ra sân</button>
      <button type="button" onClick={() => stage.current?.sit(seat!, 'exit')}>Nhìn về lối ra</button>
    </div>}
    <div className="views" role="group" aria-label="Góc nhìn">
      {(Object.keys(VIEWS) as View[]).map((v) => <button key={v} type="button" onClick={() => stage.current?.look(v)}>{VIEWS[v]}</button>)}
    </div>
  </div>
}
