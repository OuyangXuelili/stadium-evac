/** Bản 3D của một khu.
 * Nhận: mặt bằng, vị trí từng người, camera, điểm chết, sự cố. Trả: khung 3D xoay được. */
import { useEffect, useRef, useState } from 'react'
import * as THREE from 'three'
import { isFire } from '../lib/api'
import type { CameraPlan, Frames, Hotspot, Incident, Layout, Plan } from '../lib/api'
import { exitColor, zoneAt } from '../lib/scale'
import { bayPlate, blockOf, blockSigns, chairPlaces, css, free, openStage, overlay, pitchSide, placePeople, sign, standBody } from '../lib/scene3d'
import type { Height } from '../lib/scene3d'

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
  /** Chỉ tô nhóm người này, số thứ tự theo GROUPS */
  group?: number
  showLeds?: boolean
  now?: number
  /** Có đủ mọi ghế thì mới đánh được số hàng; trang kết quả chỉ có ghế có người */
  allSeats?: boolean
  label: string
  className?: string
}
const VIEWS = { back: 'Từ hành lang', pitch: 'Từ sân cỏ', top: 'Từ trên' }
type View = keyof typeof VIEWS

type Stage = {
  scene: THREE.Scene
  seats: THREE.InstancedMesh
  crowd: THREE.InstancedMesh
  height: Height
  look: (view: View) => void
  /** Đặt mắt ở một ghế, nhìn ra sân hoặc về phía lối ra */
  sit: (seat: number, toward: 'pitch' | 'exit') => void
  count: (left?: Record<string, number>) => void
  draw: () => void
}

function build(box: HTMLElement, { layout, blocked, slope }: Pick<Props, 'layout' | 'blocked' | 'slope'>, onPick: (seat: number | null) => void) {
  const [x0, y0, x1, y1] = layout.bounds
  const top = Math.max(0, y1) * Math.tan((slope * Math.PI) / 180)
  const ground = Math.min(0, top) - 0.6
  const view = openStage(box, x0 - 20, () => look('back'))
  const { scene, camera, controls, draw } = view
  const { group, height, seats, crowd } = standBody(layout, blocked, slope, ground)
  const signs = blockSigns(layout, height)
  scene.add(group, signs.group)
  for (const b of layout.bays) scene.add(bayPlate({ ...b, near: b.rear, far: b.rear + b.depth }, height, ', vị trí đề xuất'))
  if (slope < 0) scene.add(pitchSide(x0, x1, y1, ground))
  if (layout.wells.length) {
    // hàng 1 sát sân: sân cỏ nằm phía dưới, trước hàng 1
    const pitch = pitchSide(x0, x1, 0, ground)
    pitch.rotation.y = Math.PI
    pitch.position.x = x0 + x1
    scene.add(pitch)
  }

  const [cx, wide] = [(x0 + x1) / 2, Math.max(x1 - x0, y1 - y0)]
  const look = (name: View) => {
    signs.group.visible = true
    const far = (wide * 0.72) / Math.tan((38 * Math.PI) / 360) / Math.min(1.5, Math.max(0.7, camera.aspect))
    const back = layout.wells.length ? -1 : 1 // khu có cầu thang giữa hàng ghế thì trục y đi từ sân lên
    view.aim(new THREE.Vector3(cx, top / 2, -(y0 + y1) / 2),
      name === 'top' ? [0, 1, 0.001] : name === 'pitch' ? [0.22, 0.5, -back] : [-0.2, 0.8, 0.9 * back], far * (name === 'top' ? 1.15 : 1))
  }
  const sit = (seat: number, toward: 'pitch' | 'exit') => {
    const [x, y] = layout.seats[seat]
    controls.reset()
    controls.minDistance = 0.1
    controls.maxPolarAngle = Math.PI
    camera.fov = 65
    camera.updateProjectionMatrix()
    signs.group.visible = false
    const eye = new THREE.Vector3(x, height(x, y) + (toward === 'exit' ? 1.6 : 1.2), -y) // đứng dậy tìm lối, ngồi xem trận đấu
    // cửa mở gần nhất theo đường chim bay, chỉ để chọn hướng nhìn
    const doors = Object.entries(layout.exits).filter(([d]) => !blocked.includes(d)).map(([, ring]) =>
      new THREE.Vector3(ring.reduce((n, p) => n + p[0], 0) / ring.length, 1, -ring.reduce((n, p) => n + p[1], 0) / ring.length))
    const goal = toward === 'exit' ? doors.reduce((a, b) => (a.distanceTo(eye) <= b.distanceTo(eye) ? a : b))
      : layout.wells.length ? new THREE.Vector3(x, ground, 12) : new THREE.Vector3(x, slope < 0 ? ground : eye.y, -(y1 + 12))
    camera.position.copy(eye)
    controls.target.copy(eye).add(goal.sub(eye).normalize().multiplyScalar(0.5))
    controls.update()
    draw()
  }
  // Bấm vào ghế để chọn; kéo để xoay thì không tính là bấm
  let pressed = [0, 0]
  const ray = new THREE.Raycaster()
  view.canvas.addEventListener('pointerdown', (e) => { pressed = [e.clientX, e.clientY] })
  view.canvas.addEventListener('pointerup', (e) => {
    if (Math.hypot(e.clientX - pressed[0], e.clientY - pressed[1]) > 5) return
    const r = view.canvas.getBoundingClientRect()
    ray.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, 1 - ((e.clientY - r.top) / r.height) * 2), camera)
    onPick(ray.intersectObject(seats)[0]?.instanceId ?? null)
  })
  const stage: Stage = { scene, seats, crowd, height, look, sit, count: signs.write, draw }
  return { stage, dispose: view.dispose }
}

/** Vùng cháy, vật rơi và đèn LED. Mũi tên lấy màu của lối đang chỉ tới; đèn ở phía bị chặn mà chưa đổi hướng thì tắt. */
function hazard(inc: Incident, phase: Phase, height: Height, showLeds: boolean) {
  const group = new THREE.Group()
  const red = css('--bad')
  const xs = inc.area.map((p) => p[0])
  const ys = inc.area.map((p) => p[1])
  const [l, r, b, t] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)]
  if (isFire(inc)) {
    // tấm đỏ trong suốt nằm theo độ dốc, chỉ cho biết vùng không đi qua được, không phải hình ngọn lửa
    const [h0, h1] = [b, t].map((y) => Math.max(height(l, y), height(r, y))) // giữa vùng có thể là lòng cầu thang, thấp hơn hàng ghế
    const on = phase !== 'before'
    const [deep, thick] = [Math.hypot(t - b, h1 - h0) / (t - b), on ? 1.1 : 0.08]
    const shape = new THREE.Shape(inc.area.map(([x, y]) => new THREE.Vector2(x - (l + r) / 2, (y - (b + t) / 2) * deep)))
    const plate = new THREE.Mesh(new THREE.ExtrudeGeometry(shape, { depth: thick, bevelEnabled: false }).translate(0, 0, -thick / 2), new THREE.MeshBasicMaterial({ color: css('--heat'), transparent: true, opacity: on ? 0.6 : 0.3, depthWrite: false }))
    plate.position.set((l + r) / 2, (h0 + h1) / 2 + (on ? 0.6 : 0.15), -(b + t) / 2)
    plate.rotation.x = Math.atan2(h1 - h0, t - b) - Math.PI / 2
    const text = sign(on ? 'Vùng cháy' : 'Sẽ cháy', `#${css('--heat').getHexString()}`, 380)
    text.position.set((l + r) / 2, Math.max(h0, h1) + 2.6, -(b + t) / 2)
    group.add(plate, text)
  } else if (phase !== 'before') {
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
    const text = sign('Vật rơi', `#${red.getHexString()}`)
    text.scale.set(3.6, 1.17, 1)
    text.position.set((l + r) / 2, height((l + r) / 2, (b + t) / 2) + 2.6, -(b + t) / 2)
    group.add(text)
  }
  if (showLeds) for (const lamp of inc.leds) {
    const to = phase === 'lit' ? lamp.to : lamp.aisle
    const off = phase === 'fallen' && lamp.shut
    const [x, y] = lamp.at
    const paint = new THREE.MeshBasicMaterial({ color: off ? css('--sit') : css(exitColor(String(to))) })
    const side = lamp.side === 'trai' ? -0.12 : lamp.side === 'phai' ? 0.12 : 0
    const strip = new THREE.Mesh(new THREE.BoxGeometry(0.14, 0.7, 0.14), paint)
    strip.position.set(x + side, height(x, y) + 0.35, -y)
    const arrow = new THREE.Mesh(new THREE.ConeGeometry(0.3, 0.75, 4), paint)
    arrow.position.set(x + side, height(x, y) + 1, -y)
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
  free(group)
  s.draw()
}

/** Khán đài dựng khối từ mặt bằng và độ dốc trong hồ sơ; người là vị trí thật của lượt chạy. */
export default function Stand3D({ layout, blocked, slope, people, plan, cameras, spots, incident, group, showLeds = true, now = 0, allSeats = false, label, className = '' }: Props) {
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
    const list = people ?? []
    placePeople(s.crowd, list, s.height, layout.seats.length + chairPlaces(layout), group)
    const left: Record<string, number> = {}
    // y <= 0 là đã vào hầm hoặc hành lang; trong lòng cầu thang cũng là đã rời khối
    const inside = (x: number, y: number) => layout.wells.some((w) => Math.abs(x - w.x) <= w.width / 2 && y > w.wall && y <= w.back)
    for (const [x, y] of list) if (y > 0 && !inside(x, y)) {
      const b = blockOf(zoneAt(layout, x, y))
      left[b] = (left[b] ?? 0) + 1
    }
    s.count(people && left)
    s.draw()
  }, [layout, shut, slope, people, group])

  const marks = spots?.map((h) => h.place).join()
  useEffect(() => {
    const s = stage.current
    if (!s) return
    const group = overlay(layout, s.height, cameras?.cameras, cameras?.angle, spots)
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
