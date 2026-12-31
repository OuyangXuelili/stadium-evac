/** Bản 3D cả khán đài: nhiều khu trong một khung hình, mỗi khu ở đúng chỗ của nó trên mặt bằng chung.
 * Nhận: các khu kèm vị trí, khung hình, lối bị chặn, sự cố của từng khu. Trả: khung 3D xoay được, bấm được lối ra và chỗ xảy ra sự cố. */
import { useEffect, useEffectEvent, useRef, useState } from 'react'
import * as THREE from 'three'
import type { Frames, Hotspot, Incident, Point, Scene, TierArea } from '../lib/api'
import { isFire, vi, withNames } from '../lib/api'
import type { Couple } from '../lib/couples'
import { counters } from '../lib/devices3d'
import { boxOf, hazard, SETTLED } from '../lib/hazard3d'
import { Label } from '../lib/labels3d'
import { picker } from '../lib/pick3d'
import { css, free, openStage, overlay, pitchSide } from '../lib/scene3d'
import { airAt, phaseOf, scenesOf } from '../lib/scenes'
import { bayPlate, chairPlaces, corridor, tunnelsOf, ghost, placePeople, putArea, standBody } from '../lib/stand3d'
import { still, tween } from '../lib/tween'
import { codeOf, titleOf } from '../lib/whole'
import { Drawn } from '../features/incidents/Drawn'
import { Icon } from './Icon'
import { Views } from './Stand3D'
import type { View } from './Stand3D'
import type { Roam } from '../lib/roam3d'

type People = Frames['frames'][number]
type Tap = { area: number; door: string | null; spot: Point | null }
type Eye = { from: THREE.Vector3; to: THREE.Vector3 }
type Stage = {
  show: (people: (People | undefined)[], fill?: boolean) => void
  /** Tô ghế theo lối ra quen thuộc của từng khối, lúc đang chọn khu; không thì ghế trơn */
  paint: () => void
  bays: (on: boolean) => void; spots: (on: boolean) => void; cameras: (on: boolean) => void
  look: (view: View, area?: number) => void; zoom: (k: number) => void; roam: () => void; near: (area: number, ring: Point[]) => void
  /** Sự cố của từng khu, vẽ lại khi vật rơi hoặc đèn đổi hướng. preview: đang đặt, chưa chạy. */
  incident: (all: Scene[][], now: number, preview: boolean) => void
  couples: (all: Couple[]) => void
}
/** Hai khu cách nhau dưới mức này thì coi là liền, mét. */
const TOUCH = 0.6
/** Khu nằm từ đâu tới đâu trên mặt bằng chung. Khu quay 180 độ có trục y đi từ sát sân lên. */
function spanOf(a: TierArea) {
  const place = a.facts.place!
  const [x0, y0, x1, y1] = a.layout.bounds
  const rise = Math.tan((Math.abs(a.facts.slope ?? 0) * Math.PI) / 180)
  const [left, right, near, far] = place.turn ? [place.x - x1, place.x - x0, place.y - y1, place.y - y0] : [place.x + x0, place.x + x1, place.y + y0, place.y + y1]
  return { left, right, near, far, base: place.turn ? -place.y * rise : 0, front: -far * rise }
}

function build(box: HTMLElement, areas: TierArea[], shut: string[], hotspots: Record<string, Hotspot[]> | undefined, shot: View,
  onTap: (tap: Tap) => void, wants: () => { doors: boolean; spots: boolean; areas: boolean }, onRoam: (now: Roam) => void, keep?: Eye, moved = false): { stage: Stage; eye: () => Eye | undefined; dispose: () => void } {
  const parts = areas.map((a) => ({ a, place: a.facts.place!, ...spanOf(a) }))
  const [left, right] = [Math.min(...parts.map((p) => p.left)), Math.max(...parts.map((p) => p.right))]
  const [near, far] = [Math.min(...parts.map((p) => p.near)), Math.max(...parts.map((p) => p.far))]
  const ground = Math.min(...parts.map((p) => p.front)) - 0.6
  let ready = false
  const view = openStage(box, left - 20, () => {
    look(shot, undefined, !keep)
    ready = true
    if (!keep) return
    view.camera.position.copy(keep.from)
    view.controls.target.copy(keep.to)
    if (moved) queueMicrotask(() => look(shot))
    view.controls.update()
  }, onRoam, (n) => look((['back', 'pitch', 'top'] as const)[n - 1]))
  const bays = new THREE.Group()
  const links = areas.flatMap((a) => a.facts.links ?? [])
  const beside = (x: number, side: 'left' | 'right') => parts.some((p) => Math.abs((side === 'left' ? p.right : p.left) - x) < TOUCH)
  let numbered = 0 // số camera nối tiếp từ khu này sang khu kia, không trùng tên
  const made = parts.map(({ a, place, base, left: l, right: r, far: f, near: n }) => {
    const code = place.code.length > 1 ? place.code + ' ' : place.code
    const ends = [beside(l, 'left'), beside(r, 'right')]
    const body = standBody(a.layout, shut.filter((d) => d.startsWith(`${place.code}-`)).map((d) => d.slice(place.code.length + 1)), a.facts.slope ?? 0, ground - base, code,
      place.turn ? { l: ends[1], r: ends[0] } : { l: ends[0], r: ends[1] }, links.flatMap((k) => [k.left, k.right]).map((x) => (place.turn ? place.x - x : x - place.x)))
    const { group, height, seats } = body
    putArea(group, place, base)
    const spots = overlay(height, (hotspots ? hotspots[place.code] : a.replay?.hotspots)?.filter((h) => h.dead), code)
    // cả khán đài chỉ hiện camera đếm người; camera bao quát xem ở từng kịch bản
    const cameras = counters(withNames(a.cameras.cameras.filter((c) => c.kind === 'count'), numbered), height, a.layout).group
    numbered += a.cameras.cameras.filter((c) => c.kind === 'count').length
    const marks = new THREE.Group()
    group.add(spots, cameras, marks)
    const taps = picker(a.layout, body, marks)
    // khoang có trong mô phỏng thì luôn đánh dấu, khoang mới đề xuất thì người xem tự bật
    for (const b of a.layout.bays) group.add(bayPlate({ ...b, near: b.rear, far: b.rear + b.depth }, height, ''))
    for (const b of a.facts.bays ?? []) {
      const plate = bayPlate(b, height, ', đề xuất', 1.9)
      plate.position.set(place.x, base, -place.y)
      bays.add(plate)
    }
    // tên khu đứng ở hàng sát sân, không che chỗ đang xem
    const title = new Label('', 'plain', 0.8)
    title.position.set((l + r) / 2, (place.turn ? base : -f * Math.tan((Math.abs(a.facts.slope ?? 0) * Math.PI) / 180)) + 2, -f - 0.6)
    view.scene.add(group, title)
    return { a, group, height, body, chairs: seats, title, spots, cameras, marks, taps, label: titleOf(a), seats: a.layout.seats.length + chairPlaces(a.layout), l, r, n, f }
  })
  const mouths = parts.flatMap(({ a, place }) => tunnelsOf(a.layout).map((t): Point => (place.turn ? [place.x - t.r, place.x - t.l] : [place.x + t.l, place.x + t.r])))
  for (const k of links) view.scene.add(corridor(k, ground, mouths.filter(([l, r]) => l > k.left && r < k.right)))
  // giữa hai khu còn hở thì vẽ mờ cho liền mắt, ghi rõ là minh họa
  const order = made.toSorted((a, b) => a.l - b.l)
  order.slice(1).forEach((b, i) => {
    const a = order[i]
    if (b.l - a.r < TOUCH) return
    const slope = Math.max(...[a, b].map((m) => Math.abs(m.a.facts.slope ?? 0)))
    view.scene.add(ghost(a.r, b.l, Math.max(0, a.n, b.n), Math.min(a.f, b.f), slope, ground))
  })
  view.scene.add(bays, pitchSide(left, right, far, ground))
  view.shade(ground)
  view.scene.updateMatrixWorld()
  const inner = made.map((m) => m.group.matrixWorld.clone().invert())
  const probe = new THREE.Vector3()
  const floorAt = (x: number, z: number) => {
    const i = made.findIndex((m) => x > m.l && x < m.r && -z > m.n && -z < m.f)
    if (i < 0) return ground
    probe.set(x, 0, z).applyMatrix4(inner[i])
    return made[i].height(probe.x, -probe.z) + made[i].group.position.y
  }
  view.room(floorAt, ground)
  // mỗi cặp là hai chấm trên đầu và một vạch nối, to hơn người thật để nhìn từ xa vẫn thấy
  const glow = () => new THREE.MeshBasicMaterial({ toneMapped: false })
  const [dots, bars] = [new THREE.InstancedMesh(new THREE.SphereGeometry(0.32, 10, 8), glow(), 2400), new THREE.InstancedMesh(new THREE.BoxGeometry(0.17, 0.17, 1), glow(), 1200)]
  for (const m of [dots, bars]) {
    m.count = 0
    m.frustumCulled = false
    m.raycast = () => {}
    m.setColorAt(0, new THREE.Color())
    view.scene.add(m)
  }
  const [near2, apart2, mark] = [new THREE.Color('#6d3fd1'), new THREE.Color('#d3261b'), new THREE.Object3D()]

  const look = (name: View, area?: number, enter = false) => {
    const p = area == null ? undefined : parts[area]
    const [l, r, n, f, front] = p ? [p.left, p.right, p.near, p.far, p.front] : [left, right, near, far, ground]
    const seen = [l, r].flatMap((x) => [new THREE.Vector3(x, 2.4, -Math.max(n, p ? 0 : -1)), new THREE.Vector3(x, front + (name === 'pitch' ? 3.4 : 2), -f), new THREE.Vector3(x, Math.max(ground, front - 1), -f), new THREE.Vector3(x, 0, -n)])
    view.aim(seen, name === 'top' ? [0, 1, 0.001] : name === 'pitch' ? (p ? [0.12, 0.74, -0.9] : [0.04, 0.66, -1]) : [-0.05, 0.9, 1], 260, enter)
  }
  const near3 = (area: number, ring: Point[]) => {
    const m = made[area]
    m.group.updateMatrixWorld()
    view.aim(boxOf(ring, m.height).applyMatrix4(m.group.matrixWorld).expandByVector(new THREE.Vector3(3, 0.5, 2)), [0.35, 0.86, -0.85], undefined, false, 1100)
  }

  // bấm vào lối ra, vào chỗ trên hàng ghế, hoặc vào khu; kéo để xoay thì không tính là bấm
  let pressed = [0, 0]
  const ray = new THREE.Raycaster()
  const aimAt = (e: PointerEvent) => {
    const r = view.canvas.getBoundingClientRect()
    ray.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, 1 - ((e.clientY - r.top) / r.height) * 2), view.camera)
  }
  const tapAt = (quick: boolean): Tap | null => {
    if (wants().doors) for (const [area, m] of made.entries()) {
      const door = m.taps.doorAt(ray)
      if (door) return { area, door, spot: null }
    }
    // tia có thể xuyên qua hai khu, lấy khu ở trước
    const hit = made.map((m, area) => ({ area, spot: m.taps.spotAt(ray, quick) })).filter((h) => h.spot).sort((a, b) => a.spot!.far - b.spot!.far)[0]
    return hit ? { area: hit.area, door: null, spot: hit.spot!.at } : null
  }
  view.canvas.addEventListener('pointermove', (e) => {
    const now = wants()
    if (e.buttons || (!now.doors && !now.spots && !now.areas)) return
    aimAt(e)
    const tap = tapAt(true)
    view.canvas.style.cursor = !tap ? '' : tap.door || now.areas ? 'pointer' : now.spots ? 'crosshair' : ''
  })
  view.canvas.addEventListener('pointerdown', (e) => { pressed = [e.clientX, e.clientY] })
  view.canvas.addEventListener('pointerup', (e) => {
    if (Math.hypot(e.clientX - pressed[0], e.clientY - pressed[1]) > 5) return
    aimAt(e)
    const tap = tapAt(false)
    if (tap) onTap(tap)
  })

  // bấm đúp là bay lại gần chỗ vừa bấm
  view.canvas.addEventListener('dblclick', (e) => {
    aimAt(e as PointerEvent)
    const tap = tapAt(false)
    if (!tap?.spot || wants().areas) return
    const m = made[tap.area]
    view.visit(new THREE.Vector3(tap.spot[0], m.height(...tap.spot) + 0.8, -tap.spot[1]).applyMatrix4(m.group.matrixWorld))
  })

  let drawn = ''
  let halt = () => {}
  let filling = () => {}
  let dark: boolean | null = null
  let before: Map<string, string> | null = null
  let clock = 0
  const write = (people: (People | undefined)[]) => made.forEach((m, i) => {
    const n = people[i]?.length
    m.title.write(m.label, n == null ? `${vi(m.seats)} ghế` : n ? `còn ${vi(n)} người` : 'đã ra hết')
  })
  return { stage: {
    look, near: near3, zoom: view.zoom, roam: view.roam,
    paint() {
      const plain = css('--seat3d')
      for (const { a, chairs } of made) {
        a.layout.seats.forEach((_, i) => chairs.setColorAt(i, plain)) // một màu dịu, để người trên ghế nổi lên
        chairs.instanceColor!.needsUpdate = true
      }
      view.draw()
    },
    incident(scenes, now, preview) {
      const key = JSON.stringify(scenes.map((list) => list.map((one) => [one.area, one.lit, one.at, one.name, phaseOf(one, now), isFire(one) && airAt(one.air, now)])))
      const step = now - clock
      clock = now
      if (key === drawn) return
      drawn = key
      for (const m of made) for (const old of [...m.marks.children]) {
        old.removeFromParent()
        free(old)
      }
      halt()
      halt = () => {}
      const was = before
      before = new Map(scenes.flatMap((list, i) => list.filter((one) => one.area.length).map((one): [string, string] => [i + JSON.stringify(one.area), phaseOf(one, now)])))
      let lit = 0
      const live = scenes.flatMap((list, i) => list.map((one) => {
        const { a, height, chairs, marks } = made[i]
        const part = hazard(one, phaseOf(one, now), { layout: a.layout, height, slope: a.facts.slope ?? 0, chairs }, true, now, isFire(one) && lit++ < 3)
        marks.add(part.group)
        const old = was?.get(i + JSON.stringify(one.area))
        // chỉ chỗ mới xảy ra ngay trước mắt mới bùng lên hay rơi xuống
        const born = one.area.length > 0 && phaseOf(one, now) !== 'before' && (preview ? !!was && !old : old === 'before' && step > 0 && step <= 6)
        return { ...part, born }
      }))
      if (still()) live.forEach((p) => p.tick?.(2, 99))
      else if (live.some((p) => p.tick)) {
        let began: number | undefined
        halt = view.animate((time) => {
          began ??= time
          const age = time - began
          for (const p of live) p.tick?.(time, p.born ? age : age + 99)
          if (age < SETTLED + 0.1 && live.some((p) => p.born)) view.cast()
        })
      }
      // vật rơi làm mất điện thì cảnh tối đi, để thấy đèn chạy pin; đang đặt thì giữ ban ngày
      const night = !preview && scenes.some((list) => list.some((one) => one.area.length > 0 && !isFire(one) && phaseOf(one, now) !== 'before'))
      if (night !== dark) view.dusk(night, dark === null)
      dark = night
      view.cast()
      view.draw()
    },
    couples(all) {
      all.slice(0, 1200).forEach(({ a, b, apart }, i) => {
        const [p, q] = [a, b].map(([x, y]) => new THREE.Vector3(x, floorAt(x, -y) + 2.15, -y))
        for (const [k, at] of [p, q].entries()) {
          mark.position.copy(at)
          mark.rotation.set(0, 0, 0)
          mark.scale.setScalar(apart ? 1.7 : 1)
          mark.updateMatrix()
          dots.setMatrixAt(i * 2 + k, mark.matrix)
          dots.setColorAt(i * 2 + k, apart ? apart2 : near2)
        }
        mark.position.lerpVectors(p, q, 0.5)
        mark.lookAt(q)
        mark.scale.set(1, 1, Math.max(0.01, p.distanceTo(q)))
        mark.updateMatrix()
        bars.setMatrixAt(i, mark.matrix)
        bars.setColorAt(i, apart ? apart2 : near2)
      })
      bars.count = Math.min(all.length, 1200)
      dots.count = bars.count * 2
      for (const m of [dots, bars]) {
        m.instanceMatrix.needsUpdate = true
        m.instanceColor!.needsUpdate = true
      }
      view.draw()
    },
    bays(on) {
      bays.visible = on
      view.draw()
    },
    spots(on) {
      made.forEach((m) => { m.spots.visible = on })
      view.draw()
    },
    cameras(on) {
      made.forEach((m) => { m.cameras.visible = on })
      view.draw()
    },
    show(people, fill) {
      filling()
      made.forEach((m, i) => placePeople(m.body, people[i] ?? []))
      write(people)
      view.draw()
      if (!fill || still() || !people.some((p) => p?.length)) return
      // khán giả vào ghế dần, các khu cùng lúc
      const all = made.map((m) => m.body.crowd.count)
      filling = tween(1100, (part) => {
        made.forEach((m, i) => { m.body.crowd.count = Math.round(all[i] * (1 - (1 - part) ** 2)) })
        view.draw()
      })
    },
  }, eye: () => (ready ? view.eye() : undefined), dispose() {
    halt()
    filling()
    view.dispose()
  } }
}

const NONE: never[] = [] // giữ nguyên một vật, để 3D không dựng lại mỗi lần vẽ

type Props = { areas: TierArea[]; people: (People | undefined)[]; showBays?: boolean; showSpots?: boolean; showCameras?: boolean
  /** Lối bị chặn, tên kèm mã khu. hotspots: chỗ ùn của lượt chạy chung, bỏ trống thì lấy theo từng khu */
  shut?: string[]; incidents?: (Incident | undefined)[]; now?: number; hotspots?: Record<string, Hotspot[]>
  /** Các chỗ đang đặt ở từng khu, dùng thay cho incidents */
  preview?: Scene[][]
  /** Các cặp đi cùng cần đánh dấu lúc này */
  couples?: Couple[]
  /** Khu đang chọn, máy quay bay tới khu đó khi đổi; -1 là cả khán đài */
  picked?: number; onPick?: (area: number) => void
  /** Bấm vào lối ra của một khu. onSpot: bấm lên hàng ghế, tọa độ mét của khu đó */
  onDoor?: (area: number, door: string) => void; onSpot?: (area: number, x: number, y: number) => void
  /** Máy quay tự bay: open là cả khán đài nhìn từ sân, near là lại gần chỗ có sự cố, lối bị chặn hay khoang xe lăn, whole là cả khán đài nhìn từ hành lang */
  tour?: 'open' | 'near' | 'whole'
  shot?: View; docked?: boolean; fill?: boolean; quiet?: boolean; label: string }

/** people: khung hình của từng khu, cùng thứ tự với areas. */
export default function Tier3D({ areas, people, showBays = false, showSpots = false, showCameras = false, shut = NONE, incidents = NONE, now = 0, hotspots, preview, picked, onPick, onDoor, onSpot, tour, couples = NONE, shot = 'back', docked = false, fill = false, quiet = false, label }: Props) {
  const box = useRef<HTMLDivElement>(null)
  const stage = useRef<Stage>(null)
  const [failed, setFailed] = useState(false)
  const [turn, setTurn] = useState(0)
  const [roam, setRoam] = useState<Roam>(null)
  const tap = useEffectEvent(({ area, door, spot }: Tap) => {
    if (door) onDoor?.(area, door)
    else if (onSpot && spot) onSpot(area, ...spot)
    else onPick?.(area)
  })
  const wants = useEffectEvent(() => ({ doors: !!onDoor, spots: !!onSpot, areas: !!onPick }))
  const aim = useEffectEvent(() => shot)
  const was = useRef({ picked, shot, docked })
  const shifted = useEffectEvent(() => was.current.shot !== shot || was.current.docked !== docked)
  const closed = shut.join()
  const last = useRef<{ areas: TierArea[]; eye?: Eye }>(null)
  useEffect(() => {
    try {
      const made = build(box.current!, areas, closed ? closed.split(',') : [], hotspots, aim(), (t) => tap(t), () => wants(), setRoam, last.current?.areas === areas ? last.current.eye : undefined, shifted())
      stage.current = made.stage
      return () => {
        last.current = { areas, eye: made.eye() }
        made.dispose()
      }
    } catch { queueMicrotask(() => setFailed(true)) }
  }, [areas, closed, hotspots])
  useEffect(() => {
    const old = was.current
    if (old.picked === picked && old.shot === shot && old.docked === docked) return
    was.current = { picked, shot, docked }
    if (picked != null && picked >= 0 && old.picked !== picked) stage.current?.look(areas[picked].layout.wells.length ? 'pitch' : shot, picked)
    else stage.current?.look(shot)
  }, [areas, picked, shot, docked])
  useEffect(() => { stage.current?.paint() }, [areas, closed, hotspots])
  const filled = useRef(false)
  useEffect(() => {
    stage.current?.show(people, fill && !filled.current)
    if (people.some((p) => p?.length)) filled.current = fill
  }, [areas, closed, hotspots, people, fill])
  useEffect(() => { stage.current?.couples(couples) }, [areas, closed, hotspots, couples])
  useEffect(() => { stage.current?.bays(showBays) }, [areas, closed, hotspots, showBays])
  useEffect(() => { stage.current?.spots(showSpots) }, [areas, closed, hotspots, showSpots])
  useEffect(() => { stage.current?.cameras(showCameras) }, [areas, closed, hotspots, showCameras])
  const scenes = preview ?? incidents.map((inc) => scenesOf(inc, now))
  const drawing = useEffectEvent(() => stage.current?.incident(areas.map((_, i) => scenes[i] ?? []), now, !!preview))
  useEffect(() => { drawing() }, [areas, closed, hotspots, incidents, preview, now])
  const fly = useEffectEvent(() => {
    if (!tour) return
    const at = scenes.findIndex((list) => list.some((one) => one.area.length))
    const area = [areas.findIndex((a) => shut.some((d) => d.startsWith(`${codeOf(a)}-`))), areas.findIndex((a) => a.layout.bays.length), 0].find((i) => i >= 0)!
    if (tour !== 'near') stage.current?.look(tour === 'open' ? 'pitch' : 'back')
    else if (at >= 0) stage.current?.near(at, scenes[at].find((one) => one.area.length)!.area)
    else stage.current?.look(shot, area)
  })
  useEffect(() => { fly() }, [tour])
  if (failed) return <p className="error">Trình duyệt này không mở được 3D. Hãy xem ở chế độ mặt bằng.</p>
  const struck = scenes.flatMap((list, area) => list.filter((one) => one.area.length).map((one) => ({ one, area })))
  const next = struck[turn % (struck.length || 1)]
  const dark = !preview && struck.some(({ one }) => !isFire(one) && phaseOf(one, now) !== 'before')
  return <div className="stage tall" data-dark={dark || undefined}>
    <div ref={box} className={tour ? 'canvas filming' : 'canvas'} role="img" aria-label={label} />
    <Views onLook={(v) => stage.current?.look(v)} onZoom={(k) => stage.current?.zoom(k)} onRoam={() => stage.current?.roam()} roaming={roam}>
      {next ? <button type="button" className="to" onClick={() => {
        stage.current?.near(next.area, next.one.area)
        setTurn(turn + 1)
      }}><Icon name={isFire(next.one) ? 'fire' : 'fallen'} />{struck.length > 1 ? 'Tới chỗ kế tiếp' : isFire(next.one) ? 'Tới chỗ cháy' : 'Tới chỗ vật rơi'}</button>
        : !onPick && areas.map((a, i) => <button key={a.id} type="button" onClick={() => stage.current?.look(a.layout.wells.length ? 'pitch' : shot, i)}>{codeOf(a) === 'VIP' ? 'Khu VIP' : `Khu ${codeOf(a)}`}</button>)}
    </Views>
    {!quiet && <Drawn scenes={struck.map(({ one }) => one).filter((one) => phaseOf(one, now) !== 'before')} now={now} />}
  </div>
}
