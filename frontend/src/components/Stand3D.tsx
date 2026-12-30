/** Bản 3D của một khu.
 * Nhận: mặt bằng, vị trí từng người, camera, chỗ nghẽn, sự cố. Trả: khung 3D xoay được. */
import { useEffect, useEffectEvent, useRef, useState } from 'react'
import * as THREE from 'three'
import type { CameraPlan, Frames, Hotspot, Incident, Layout, Plan, Scene } from '../lib/api'
import { hazard, phaseOf, scenesOf } from '../lib/hazard3d'
import { exitColor, zoneAt } from '../lib/scale'
import { bayPlate, blockOf, blockSigns, chairPlaces, css, free, openStage, overlay, pitchSide, placePeople, standBody } from '../lib/scene3d'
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
  /** Các chỗ đang đặt, để xem trước khi chạy. Dùng thay cho incident. */
  preview?: Scene[]
  /** Chỉ tô nhóm người này, số thứ tự theo GROUPS */
  group?: number
  showLeds?: boolean
  now?: number
  /** Bấm vào một lối ra */
  onDoor?: (door: string) => void
  /** Bấm lên khán đài, ghế hay lối bậc đều được, tọa độ mét. Có hàm này thì bấm ghế không mở phần nhìn từ ghế. */
  onSpot?: (x: number, y: number) => void
  label: string
  className?: string
}
const VIEWS = { back: 'Từ hành lang', pitch: 'Từ sân cỏ', top: 'Từ trên' }
type View = keyof typeof VIEWS

/** Máy quay đang đứng đâu, nhìn vào đâu. */
type Eye = { from: THREE.Vector3; to: THREE.Vector3 }

type Stage = {
  scene: THREE.Scene
  seats: THREE.InstancedMesh
  crowd: THREE.InstancedMesh
  /** Hình các chỗ bị chặn, để bấm trúng hình là trúng chỗ đó */
  marks: THREE.Group
  height: Height
  look: (view: View) => void
  zoom: (k: number) => void
  /** Đặt mắt ở một ghế, nhìn ra sân hoặc về phía lối ra */
  sit: (seat: number, toward: 'pitch' | 'exit') => void
  count: (left?: Record<string, number>) => void
  draw: () => void
}

function build(box: HTMLElement, { layout, blocked, slope }: Pick<Props, 'layout' | 'blocked' | 'slope'>, onPick: (seat: number | null, door: string | null, spot: [number, number] | null) => void, wants: () => boolean, places: () => boolean, keep?: Eye) {
  const [x0, y0, x1, y1] = layout.bounds
  const top = Math.max(0, y1) * Math.tan((slope * Math.PI) / 180)
  const ground = Math.min(0, top) - 0.6
  const view = openStage(box, x0 - 20, () => {
    look('back')
    ready = true
    if (!keep) return
    camera.position.copy(keep.from)
    controls.target.copy(keep.to)
    controls.update()
  })
  let ready = false
  let sitting = false
  const { scene, camera, controls, draw } = view
  const { group, height, seats, crowd } = standBody(layout, blocked, slope, ground)
  const marks = new THREE.Group()
  scene.add(marks)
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
    sitting = false
    signs.group.visible = true
    const far = (wide * 0.72) / Math.tan((38 * Math.PI) / 360) / Math.min(1.5, Math.max(0.7, camera.aspect))
    const back = layout.wells.length ? -1 : 1 // khu có cầu thang giữa hàng ghế thì trục y đi từ sân lên
    view.aim(new THREE.Vector3(cx, top / 2, -(y0 + y1) / 2),
      name === 'top' ? [0, 1, 0.001] : name === 'pitch' ? [0.22, 0.5, -back] : [-0.2, 0.8, 0.9 * back], far * (name === 'top' ? 1.15 : 1))
  }
  const sit = (seat: number, toward: 'pitch' | 'exit') => {
    const [x, y] = layout.seats[seat]
    view.stop()
    sitting = true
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
  const aimAt = (e: PointerEvent) => {
    const r = view.canvas.getBoundingClientRect()
    ray.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, 1 - ((e.clientY - r.top) / r.height) * 2), camera)
  }
  // vùng bấm của lối ra cao và rộng hơn cửa, ôm cả nhãn; không vẽ ra
  const unseen = new THREE.MeshBasicMaterial({ visible: false })
  const hits = Object.entries(layout.exits).map(([door, ring]) => {
    const [xs, y] = [ring.map((p) => p[0]), Math.min(...ring.map((p) => p[1]))]
    const [l, r, base] = [Math.min(...xs), Math.max(...xs), height((Math.min(...xs) + Math.max(...xs)) / 2, y)]
    const tall = layout.wells.length ? 7 : 4.5
    const box = new THREE.Mesh(new THREE.BoxGeometry(Math.max(r - l, 4.6), tall, 2), unseen)
    box.position.set((l + r) / 2, base + tall / 2, -y)
    box.name = door
    scene.add(box)
    return box
  })
  // chỗ bấm trên phần có hàng ghế; hành lang và nhãn thì bỏ qua
  const rows = layout.seats.map((p) => p[1])
  const [low, high] = [rows.reduce((a, b) => Math.min(a, b)) - 0.6, rows.reduce((a, b) => Math.max(a, b)) + 0.6]
  const spotAt = (): [number, number] | null => {
    const p = [...ray.intersectObject(marks), ...ray.intersectObject(group)].find((h) => h.object instanceof THREE.Mesh)?.point
    return p && -p.z >= low && -p.z <= high ? [p.x, -p.z] : null
  }
  const doorAt = () => ray.intersectObjects(hits, false)[0]?.object.name ?? null
  view.canvas.addEventListener('pointermove', (e) => {
    if (e.buttons || !wants()) return
    aimAt(e)
    view.canvas.style.cursor = doorAt() ? 'pointer' : places() && spotAt() ? 'crosshair' : ''
  })
  view.canvas.addEventListener('pointerdown', (e) => { pressed = [e.clientX, e.clientY] })
  view.canvas.addEventListener('pointerup', (e) => {
    if (Math.hypot(e.clientX - pressed[0], e.clientY - pressed[1]) > 5) return
    aimAt(e)
    onPick(ray.intersectObject(seats)[0]?.instanceId ?? null, wants() ? doorAt() : null, spotAt())
  })
  const stage: Stage = { scene, seats, crowd, marks, height, look, zoom: view.zoom, sit, count: signs.write, draw }
  const eye = (): Eye | undefined => (!ready || sitting ? undefined : { from: camera.position.clone(), to: controls.target.clone() })
  return { stage, eye, dispose: view.dispose }
}

function clear(s: Stage, group: THREE.Group) {
  group.removeFromParent()
  free(group)
  s.draw()
}

/** Khán đài dựng khối từ mặt bằng và độ dốc trong hồ sơ; người là vị trí thật của lượt chạy. */
export default function Stand3D({ layout, blocked, slope, people, plan, cameras, spots, incident, preview, group, showLeds = true, now = 0, onDoor, onSpot, label, className = '' }: Props) {
  const box = useRef<HTMLDivElement>(null)
  const stage = useRef<Stage>(null)
  const [failed, setFailed] = useState(false)
  const [seat, setSeat] = useState<number | null>(null)
  const shut = blocked.join()
  // cùng một khán đài thì dựng lại vẫn giữ góc người xem đang nhìn
  const place = [...layout.bounds, slope].join()
  const last = useRef<{ place: string; eye?: Eye }>(null)
  const pick = useEffectEvent((n: number | null, door: string | null, spot: [number, number] | null) => {
    if (door) onDoor?.(door)
    else if (onSpot) {
      if (spot) onSpot(...spot)
    } else setSeat(n)
  })
  const wants = useEffectEvent(() => !!onDoor)
  const places = useEffectEvent(() => !!onSpot)

  useEffect(() => {
    try {
      const made = build(box.current!, { layout, blocked: shut ? shut.split(',') : [], slope },
        (n, door, spot) => pick(n, door, spot), () => wants(), () => places(), last.current?.place === place ? last.current.eye : undefined)
      stage.current = made.stage
      return () => {
        last.current = { place, eye: made.eye() ?? (last.current?.place === place ? last.current.eye : undefined) }
        made.dispose()
        setSeat(null)
      }
    } catch { queueMicrotask(() => setFailed(true)) }
  }, [layout, shut, slope, place])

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

  const scenes = preview ?? scenesOf(incident, now)
  const key = JSON.stringify(scenes.map((one) => [one.area, one.leds, one.name, phaseOf(one, now)]))
  useEffect(() => {
    const s = stage.current
    if (!s || !scenes.length) return
    const group = new THREE.Group()
    group.add(...scenes.map((one) => hazard(one, phaseOf(one, now), s.height, showLeds)))
    s.marks.add(group)
    s.draw()
    return () => clear(s, group)
    // scenes được dựng lại ở mỗi lần vẽ, key cho biết nội dung có đổi không
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [layout, shut, slope, key, showLeds])

  if (failed) return <p className="error">Trình duyệt này không mở được 3D. Hãy xem ở chế độ mặt bằng.</p>
  const picked = seat == null ? null : layout.seats[seat]
  const block = picked && blockOf(zoneAt(layout, picked[0], picked[1]))
  // cùng cách đánh số hàng với evac/audience.py: tính trong từng khối, hàng 1 gần lối ra nhất
  const row = picked && layout.seats.filter((p) => blockOf(zoneAt(layout, p[0], p[1])) === block).map((p) => p[1])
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
      <button type="button" aria-label="Phóng to" onClick={() => stage.current?.zoom(0.8)}>+</button>
      <button type="button" aria-label="Thu nhỏ" onClick={() => stage.current?.zoom(1.25)}>−</button>
    </div>
  </div>
}
