/** Bản 3D của một khu.
 * Nhận: mặt bằng, vị trí từng người, camera, chỗ nghẽn, sự cố. Trả: khung 3D xoay được. */
import { useEffect, useEffectEvent, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import * as THREE from 'three'
import type { CameraPlan, Frames, Hotspot, Incident, Layout, Plan, Point, Scene } from '../lib/api'
import { Icon } from './Icon'
import { boxOf, hazard, SETTLED } from '../lib/hazard3d'
import { airAt, phaseOf, scenesOf } from '../lib/scenes'
import type { Phase } from '../lib/scenes'
import { Drawn } from '../features/incidents/Drawn'
import { counters, watchers } from '../lib/devices3d'
import { picker } from '../lib/pick3d'
import { exitColor, zoneAt } from '../lib/scale'
import { isFire, vi } from '../lib/api'
import { still, tween } from '../lib/tween'
import { blockOf, blockSigns } from '../lib/labels3d'
import { bayPlate, placePeople, standBody } from '../lib/stand3d'
import { css, free, openStage, overlay, pitchSide } from '../lib/scene3d'
import type { Height } from '../lib/scene3d'
import type { Roam } from '../lib/roam3d'

type Props = {
  layout: Layout
  blocked: string[]
  /** Độ dốc tính từ lối ra đi vào, số âm là thấp dần về phía sân cỏ */
  slope: number
  people?: Frames['frames'][number]
  plan?: Plan
  cameras?: CameraPlan
  /** Số camera đã đếm được ở từng lối tới lúc đang chiếu */
  counts?: Record<string, number>
  /** Vẽ cả camera bao quát, không chỉ camera đếm */
  watching?: boolean
  spots?: Hotspot[]
  incident?: Incident
  /** Các chỗ đang đặt, để xem trước khi chạy. Dùng thay cho incident. */
  preview?: Scene[]
  /** Chỉ tô nhóm người này, số thứ tự theo GROUPS */
  group?: number
  showLeds?: boolean
  now?: number
  /** Trang tự ghi dòng nói phần nào là minh họa, nên hình không ghi nữa */
  quiet?: boolean
  /** Bấm vào một lối ra */
  onDoor?: (door: string) => void
  /** Bấm lên khán đài, ghế hay lối bậc đều được, tọa độ mét. Có hàm này thì bấm ghế không mở phần nhìn từ ghế. */
  onSpot?: (x: number, y: number) => void
  /** Góc nhìn hợp với bước đang làm, đổi thì máy quay bay sang */
  shot?: View
  /** Đang có thanh phát lại che phía dưới, nên phải lùi ra cho thấy trọn khán đài */
  docked?: boolean
  /** Cho khán giả vào ghế dần dần ở lần hiện đầu tiên */
  fill?: boolean
  label: string
  className?: string
}
const VIEWS = { back: 'Từ hành lang', pitch: 'Từ sân cỏ', top: 'Từ trên' }
const LOOKS = { back: 'hall', pitch: 'grass', top: 'top' } as const
export type View = keyof typeof VIEWS
const FILLING = 1100 // mili giây cho cả khán đài ngồi vào ghế

/** Máy quay đang đứng đâu, nhìn vào đâu. */
type Eye = { from: THREE.Vector3; to: THREE.Vector3 }

type Stage = {
  scene: THREE.Scene
  seats: THREE.InstancedMesh
  body: ReturnType<typeof standBody>
  /** Hình các chỗ bị chặn, để bấm trúng hình là trúng chỗ đó */
  marks: THREE.Group
  height: Height
  look: (view: View) => void
  /** Tới gần một chỗ bị chặn */
  near: (ring: Point[]) => void
  zoom: (k: number) => void
  /** Vào hoặc thoát bay tự do */
  roam: () => void
  /** Đặt mắt ở một ghế, nhìn ra sân hoặc về phía lối ra */
  sit: (seat: number, toward: 'pitch' | 'exit') => void
  count: (left?: Record<string, number>) => void
  /** Tấm chắn của lối vừa bị chặn dựng lên từ mặt sàn */
  raise: (door: string) => void
  draw: () => void
  animate: (step: (time: number) => void) => () => void
  /** Tính lại bóng đổ */
  cast: () => void
  /** Mất điện: cảnh tối đi */
  dusk: (on: boolean, jump?: boolean) => void
}

function build(box: HTMLElement, { layout, blocked, slope }: Pick<Props, 'layout' | 'blocked' | 'slope'>, onPick: (seat: number | null, door: string | null, spot: [number, number] | null) => void, wants: () => boolean, places: () => boolean, shot: View, onRoam: (now: Roam) => void, keep?: Eye, moved = false) {
  const [x0, y0, x1, y1] = layout.bounds
  const top = Math.max(0, y1) * Math.tan((slope * Math.PI) / 180)
  const ground = Math.min(0, top) - 0.6
  const view = openStage(box, x0 - 20, () => {
    look(shot, !keep)
    ready = true
    if (!keep) return
    camera.position.copy(keep.from)
    controls.target.copy(keep.to)
    // vừa dựng lại hình vừa đổi khung (mở kết quả): bay từ góc cũ sang góc mới, đừng đứng nguyên góc cũ
    if (moved) queueMicrotask(() => look(shot))
    controls.update()
  }, onRoam, (n) => look((Object.keys(VIEWS) as View[])[n - 1]))
  let ready = false
  let sitting = false
  const { scene, camera, controls, draw } = view
  const body = standBody(layout, blocked, slope, ground)
  const { group, height, seats, doors: barriers } = body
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
  view.shade(ground)
  view.room((x, z) => (x > x0 && x < x1 && -z > y0 && -z < y1 ? height(x, -z) : ground), ground)

  const look = (name: View, enter = false) => {
    sitting = false
    signs.group.visible = true
    const back = layout.wells.length ? -1 : 1 // khu có cầu thang giữa hàng ghế thì trục y đi từ sân lên
    // bốn góc hàng ghế ở đúng cao độ của nó, rồi hành lang và nhãn lối ra
    const rowsTop = (y: number) => Math.max(0, y) * Math.tan((slope * Math.PI) / 180)
    const [high, low] = layout.wells.length ? [y1, y0] : [y0, y1]
    const seen = [x0, x1].flatMap((x) => [[rowsTop(low) + 1.3, low], [rowsTop(high) + (name === 'pitch' ? 4.4 : 2.6), high], [Math.max(ground, rowsTop(high) - 1.6), high]].map(([up, y]) => new THREE.Vector3(x, up, -y)))
    view.aim(seen, name === 'top' ? [0, 1, 0.001] : name === 'pitch' ? [0.2, 0.74, -0.9 * back] : [-0.27, 0.9, 0.93 * back], undefined, enter)
  }
  const near = (ring: Point[]) => {
    sitting = false
    signs.group.visible = true
    const back = layout.wells.length ? -1 : 1
    // nhìn từ phía sân lên, vì từ hành lang thì lưng ghế che mất lối bậc; lùi đủ xa để thấy người quanh đó tìm đường khác
    const seen = boxOf(ring, height).expandByVector(new THREE.Vector3(2.4, 0.5, 1.6))
    view.aim(seen, [0.4, 0.86, -0.85 * back], undefined, false, 1100)
  }
  const sit = (seat: number, toward: 'pitch' | 'exit') => {
    const [x, y] = layout.seats[seat]
    view.stop()
    sitting = true
    controls.reset()
    controls.minDistance = 0.1
    controls.maxPolarAngle = Math.PI
    camera.fov = 65
    camera.clearViewOffset()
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
  const taps = picker(layout, body, marks)
  view.canvas.addEventListener('pointermove', (e) => {
    if (e.buttons) return
    aimAt(e)
    const over = taps.spotAt(ray, true)?.at
    if (signs.point(over ? blockOf(zoneAt(layout, ...over)) : '')) draw()
    if (!wants()) return
    view.canvas.style.cursor = taps.doorAt(ray) ? 'pointer' : places() && over ? 'crosshair' : ''
  })
  view.canvas.addEventListener('pointerdown', (e) => { pressed = [e.clientX, e.clientY] })
  view.canvas.addEventListener('pointerup', (e) => {
    if (Math.hypot(e.clientX - pressed[0], e.clientY - pressed[1]) > 5) return
    aimAt(e)
    onPick(ray.intersectObject(seats)[0]?.instanceId ?? null, wants() ? taps.doorAt(ray) : null, taps.spotAt(ray)?.at ?? null)
  })
  // bấm đúp là bay lại gần chỗ vừa bấm
  view.canvas.addEventListener('dblclick', (e) => {
    aimAt(e as PointerEvent)
    const to = taps.spotAt(ray)?.at
    if (to && !sitting) view.visit(new THREE.Vector3(to[0], height(...to) + 0.8, -to[1]))
  })
  let rising = () => {}
  const raise = (door: string) => {
    if (!barriers[door] || still()) return
    barriers[door].scale.y = 0.02
    rising = tween(320, (part) => {
      barriers[door].scale.y = Math.max(0.02, 1 - (1 - part) ** 4)
      draw()
    })
  }
  const stage: Stage = { raise, scene, seats, body, marks, height, look, near, zoom: view.zoom, sit, roam() {
    sitting = false
    signs.group.visible = true
    view.roam()
  }, count: signs.write, draw, animate: view.animate, cast: view.cast, dusk: view.dusk }
  const eye = (): Eye | undefined => (!ready || sitting ? undefined : view.eye())
  return { stage, eye, dispose() {
    rising()
    view.dispose()
  } }
}

function clear(s: Stage, group: THREE.Group) {
  group.removeFromParent()
  free(group)
  s.draw()
}

/** Khán đài dựng khối từ mặt bằng và độ dốc trong hồ sơ; người là vị trí thật của lượt chạy. */
export default function Stand3D({ layout, blocked, slope, people, plan, cameras, counts, watching = true, spots, incident, preview, group, showLeds = true, now = 0, onDoor, onSpot, shot: asked, docked = false, fill = false, quiet = false, label, className = '' }: Props) {
  // không nói rõ thì có sự cố nhìn từ phía sân, vì từ hành lang lưng ghế che mất lối bậc
  const shot = asked ?? (incident ? 'pitch' : 'back')
  const box = useRef<HTMLDivElement>(null)
  const stage = useRef<Stage>(null)
  const [failed, setFailed] = useState(false)
  const [seat, setSeat] = useState<number | null>(null)
  const [turn, setTurn] = useState(0)
  const [roam, setRoam] = useState<Roam>(null)
  const shut = blocked.join()
  // cùng một khán đài thì dựng lại vẫn giữ góc người xem đang nhìn
  const place = [...layout.bounds, slope].join()
  const last = useRef<{ place: string; eye?: Eye }>(null)
  const was = useRef({ shut, shot, docked })
  const aim = useEffectEvent(() => shot)
  const shifted = useEffectEvent(() => was.current.shot !== shot || was.current.docked !== docked)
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
        (n, door, spot) => pick(n, door, spot), () => wants(), () => places(), aim(), setRoam, last.current?.place === place ? last.current.eye : undefined, shifted())
      stage.current = made.stage
      for (const d of shut.split(',')) if (d && !was.current.shut.split(',').includes(d) && last.current?.place === place) made.stage.raise(d)
      was.current.shut = shut
      return () => {
        last.current = { place, eye: made.eye() ?? (last.current?.place === place ? last.current.eye : undefined) }
        made.dispose()
        setSeat(null)
      }
    } catch { queueMicrotask(() => setFailed(true)) }
  }, [layout, shut, slope, place])

  useEffect(() => {
    if (was.current.shot === shot && was.current.docked === docked) return
    Object.assign(was.current, { shot, docked })
    stage.current?.look(shot)
  }, [shot, docked])

  const filled = useRef(false)
  useEffect(() => { if (!fill) filled.current = false }, [fill])
  const playing = !!people
  useEffect(() => {
    const s = stage.current
    if (!s) return
    const plain = css('--seat3d')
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
    const { crowd } = s.body
    placePeople(s.body, list, group)
    const left: Record<string, number> = {}
    // y <= 0 là đã vào hầm hoặc hành lang; trong lòng cầu thang cũng là đã rời khối
    const inside = (x: number, y: number) => layout.wells.some((w) => Math.abs(x - w.x) <= w.width / 2 && y > w.wall && y <= w.back)
    for (const [x, y] of list) if (y > 0 && !inside(x, y)) {
      const b = blockOf(zoneAt(layout, x, y))
      left[b] = (left[b] ?? 0) + 1
    }
    s.count(people && left)
    s.draw()
    if (!fill || filled.current || !list.length || still()) return
    // khán giả vào ghế lần lượt, mỗi hàng một nhịp
    const all = crowd.count
    crowd.count = 0
    return tween(FILLING, (part) => {
      crowd.count = Math.round(all * (1 - (1 - part) ** 2))
      s.draw()
      if (part === 1) filled.current = true
    })
  }, [layout, shut, slope, people, group, fill])

  const marks = spots?.map((h) => h.place).join()
  useEffect(() => {
    const s = stage.current
    if (!s) return
    const group = overlay(s.height, spots)
    s.scene.add(group)
    s.draw()
    return () => clear(s, group)
    // spots là mảng mới ở mỗi lần vẽ, marks cho biết nội dung có đổi không
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [layout, shut, slope, marks])

  const gates = useRef<ReturnType<typeof counters>>(null)
  useEffect(() => {
    const s = stage.current
    if (!s || !cameras) return
    const made = counters(cameras.cameras.filter((c) => c.kind === 'count'), s.height, layout)
    const group = new THREE.Group().add(made.group)
    if (watching) group.add(watchers(cameras.cameras.filter((c) => c.kind === 'view'), cameras.angle, s.height, layout.bounds))
    gates.current = made
    s.scene.add(group)
    s.cast()
    s.draw()
    const halt = still() ? () => {} : s.animate((time) => made.tick(time, 99))
    return () => {
      halt()
      gates.current = null
      clear(s, group)
    }
  }, [layout, shut, slope, cameras, watching])
  const told = JSON.stringify(counts)
  useEffect(() => {
    gates.current?.write(told ? JSON.parse(told) : undefined)
    stage.current?.draw()
  }, [layout, shut, slope, cameras, watching, told])

  const scenes = preview ?? scenesOf(incident, now)
  const key = JSON.stringify(scenes.map((one) => [one.area, one.leds, one.name, phaseOf(one, now), isFire(one) && airAt(one.air, now)]))
  /** Lần vẽ trước chỗ nào đã xảy ra rồi, để chỉ chỗ mới mới cháy bùng hay rơi xuống. */
  const known = useRef<Map<string, Phase>>(null)
  const clockWas = useRef(now)
  useEffect(() => {
    const s = stage.current
    const step = now - clockWas.current // đang chiếu thì nhích từng chút, kéo thanh thời gian thì nhảy xa
    const before = known.current
    known.current = new Map(scenes.filter((one) => one.area.length).map((one) => [JSON.stringify(one.area), phaseOf(one, now)]))
    if (!s || !scenes.length) return
    const group = new THREE.Group()
    const site = { layout, height: s.height, slope, chairs: s.seats }
    // chỗ nào vừa xảy ra ngay trước mắt: mới đặt, hoặc đang chiếu tới đúng giây đó. Kéo thanh thời gian thì không tính.
    const fresh = scenes.filter((one) => {
      const was = before?.get(JSON.stringify(one.area))
      return one.area.length > 0 && phaseOf(one, now) !== 'before' && (preview ? !!before && !was : was === 'before' && step > 0 && step <= 6)
    })
    let lit = 0
    const parts = scenes.map((one) => ({ ...hazard(one, phaseOf(one, now), site, showLeds, now, isFire(one) && lit++ < 3), born: fresh.includes(one) }))
    group.add(...parts.map((p) => p.group))
    s.marks.add(group)
    s.cast()
    let halt = () => {}
    const live = parts.filter((p) => p.tick)
    if (still()) live.forEach((p) => p.tick!(2, 99))
    else if (live.length) {
      let began: number | undefined
      const move = (time: number) => {
        began ??= time
        const age = time - began
        for (const p of live) p.tick!(time, p.born ? age : age + 99)
        if (fresh.length && age < SETTLED + 0.1) s.cast()
      }
      halt = s.animate(move)
    }
    s.draw()
    return () => {
      halt()
      clear(s, group)
    }
    // scenes được dựng lại ở mỗi lần vẽ, key cho biết nội dung có đổi không
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [layout, shut, slope, key, showLeds])
  useEffect(() => { clockWas.current = now }, [now])

  // vật rơi làm mất điện thì cảnh tối đi, để thấy đèn chạy pin; chưa chạy thì giữ ban ngày cho dễ đặt
  const dark = !preview && scenes.some((one) => one.area.length > 0 && !isFire(one) && phaseOf(one, now) !== 'before')
  const lights = useRef(false)
  useEffect(() => {
    stage.current?.dusk(dark, !lights.current)
    lights.current = true
  }, [layout, shut, slope, dark])

  if (failed) return <p className="error">Trình duyệt này không mở được 3D. Hãy xem ở chế độ mặt bằng.</p>
  const spotsHit = scenes.filter((one) => one.area.length)
  const picked = seat == null ? null : layout.seats[seat]
  const block = picked && blockOf(zoneAt(layout, picked[0], picked[1]))
  // cùng cách đánh số hàng với evac/audience.py: tính trong từng khối, hàng 1 gần lối ra nhất
  const row = picked && layout.seats.filter((p) => blockOf(zoneAt(layout, p[0], p[1])) === block).map((p) => p[1])
    .sort((a, b) => a - b).filter((y, i, all) => !i || y - all[i - 1] > 0.2).filter((y) => y <= picked[1] + 0.001).length
  return <div className={`stage ${className}`} data-dark={dark || undefined}>
    <div ref={box} className="canvas" role="img" aria-label={label} />
    {picked && <div className="views seat" role="group" aria-label="Nhìn từ ghế đã chọn">
      <strong>Khối {block}{row ? `, hàng ${row}` : ''}</strong>
      <button type="button" onClick={() => stage.current?.sit(seat!, 'pitch')}>Nhìn ra sân</button>
      <button type="button" onClick={() => stage.current?.sit(seat!, 'exit')}>Nhìn về lối ra</button>
    </div>}
    <Views onLook={(v) => stage.current?.look(v)} onZoom={(k) => stage.current?.zoom(k)} onRoam={() => stage.current?.roam()} roaming={roam}>
      {spotsHit.length > 0 && <button type="button" className="to" onClick={() => {
        stage.current?.near(spotsHit[turn % spotsHit.length].area)
        setTurn(turn + 1)
      }}><Icon name={isFire(spotsHit[turn % spotsHit.length]) ? 'fire' : 'fallen'} />{spotsHit.length > 1 ? `Tới ${(spotsHit[turn % spotsHit.length].name ?? 'chỗ bị chặn').toLowerCase()}` : isFire(spotsHit[0]) ? 'Tới chỗ cháy' : 'Tới chỗ vật rơi'}</button>}
    </Views>
    {!quiet && <Drawn scenes={spotsHit.filter((one) => phaseOf(one, now) !== 'before')} now={now} counting={!!counts} />}
  </div>
}

/** Hàng nút góc nhìn và phóng to, dùng chung với bản cả tầng. children: nút riêng của từng khu. */
export function Views({ onLook, onZoom, onRoam, roaming, children }: { onLook: (v: View) => void; onZoom: (k: number) => void; onRoam: () => void; roaming: Roam; children?: ReactNode }) {
  return <>
    <div className="views" role="group" aria-label="Góc nhìn">
    {(Object.keys(VIEWS) as View[]).map((v) => <button key={v} type="button" title={VIEWS[v]} onClick={() => onLook(v)}><Icon name={LOOKS[v]} />{VIEWS[v]}</button>)}
    {children}
    <span className="zoom"><button type="button" aria-label="Phóng to" onClick={() => onZoom(0.8)}><Icon name="plus" /></button>
      <button type="button" aria-label="Thu nhỏ" onClick={() => onZoom(1.25)}><Icon name="minus" /></button></span>
    </div>
    <button type="button" className="roam" aria-pressed={!!roaming} title="Đi lại bằng phím W A S D, nhìn quanh bằng chuột" onClick={onRoam}><Icon name="fly" />Bay tự do</button>
    {roaming && <p className="keys" role="status">
      <span><kbd>W</kbd><kbd>A</kbd><kbd>S</kbd><kbd>D</kbd>đi</span><span><kbd>Phím cách</kbd>lên</span><span><kbd>Shift</kbd>xuống</span>
      <span>{roaming.held ? 'Rê chuột' : 'Kéo chuột'} để nhìn</span><span>Lăn chuột đổi tốc độ, đang {vi(roaming.speed, 1)} m/s</span><span><kbd>Esc</kbd>thoát</span>
    </p>}
  </>
}
