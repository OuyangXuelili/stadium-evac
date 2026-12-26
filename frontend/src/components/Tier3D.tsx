/** Bản 3D cả tầng.
 * Nhận: các khu kèm vị trí trên mặt bằng chung, khung hình của từng khu. Trả: khung 3D xoay được, nút góc nhìn từng khu. */
import { useEffect, useEffectEvent, useRef, useState } from 'react'
import * as THREE from 'three'
import type { Frames, Hotspot, Incident, TierArea } from '../lib/api'
import { vi } from '../lib/api'
import { hazard, phaseOf, scenesOf } from '../lib/hazard3d'
import { bayPlate, chairPlaces, css, free, openStage, overlay, paint, pitchSide, placePeople, putArea, standBody } from '../lib/scene3d'

type People = Frames['frames'][number]
const VIEWS = { back: 'Từ hành lang', pitch: 'Từ sân cỏ', top: 'Từ trên' }
type View = keyof typeof VIEWS
type Stage = { show: (people: (People | undefined)[]) => void; bays: (on: boolean) => void; spots: (on: boolean) => void; cameras: (on: boolean) => void; look: (view: View, area?: number) => void; zoom: (k: number) => void
  /** Sự cố của từng khu, vẽ lại khi vật rơi hoặc đèn đổi hướng */
  incident: (all: (Incident | undefined)[], now: number) => void }

/** Nhãn lớn đặt trên một khu, chữ đổi được. */
function banner(color: string) {
  const canvas = document.createElement('canvas')
  canvas.width = 900
  canvas.height = 104
  const map = new THREE.CanvasTexture(canvas)
  map.colorSpace = THREE.SRGBColorSpace
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map, depthTest: false }))
  sprite.scale.set(27, 3.12, 1)
  let last = ''
  return { sprite, write(text: string) {
    if (text === last) return
    last = text
    paint(canvas, text, color)
    map.needsUpdate = true
  } }
}

function build(box: HTMLElement, areas: TierArea[], shut: string[], hotspots: Record<string, Hotspot[]> | undefined, onPick: (area: number) => void): { stage: Stage; dispose: () => void } {
  const ink = getComputedStyle(document.documentElement).getPropertyValue('--ink2').trim()
  const parts = areas.map((a) => {
    const place = a.facts.place!
    const rise = Math.tan((Math.abs(a.facts.slope ?? 0) * Math.PI) / 180)
    const [x0, y0, x1, y1] = a.layout.bounds
    // khu quay 180 độ có trục y đi từ sát sân lên, nên gốc nằm ở chân khán đài
    const [left, right, near, far] = place.turn ? [place.x - x1, place.x - x0, place.y - y1, place.y - y0] : [place.x + x0, place.x + x1, place.y + y0, place.y + y1]
    return { a, place, left, right, near, far, base: place.turn ? -place.y * rise : 0, front: -far * rise }
  })
  const [left, right] = [Math.min(...parts.map((p) => p.left)), Math.max(...parts.map((p) => p.right))]
  const [near, far] = [Math.min(...parts.map((p) => p.near)), Math.max(...parts.map((p) => p.far))]
  const ground = Math.min(...parts.map((p) => p.front)) - 0.6
  const view = openStage(box, left - 20, () => look('back'))
  const bays = new THREE.Group()
  const made = parts.map(({ a, place, base, left: l, right: r }) => {
    const { group, height, seats, crowd } = standBody(a.layout, shut.filter((d) => d.startsWith(`${place.code}-`)).map((d) => d.slice(place.code.length + 1)), a.facts.slope ?? 0, ground - base, place.code.length > 1 ? place.code + ' ' : place.code)
    putArea(group, place, base)
    // nhãn lối ra lớn hơn vì đứng xa hơn
    group.traverse((o) => { if (o instanceof THREE.Sprite) o.scale.multiplyScalar(1.7) })
    const spots = overlay(a.layout, height, [], 0, (hotspots ? hotspots[place.code] : a.replay?.hotspots)?.filter((h) => h.dead), place.code.length > 1 ? place.code + ' ' : place.code)
    // cả tầng chỉ hiện camera đếm người; camera bao quát xem ở từng kịch bản
    const cameras = overlay(a.layout, height, a.cameras.cameras.filter((c) => c.kind === 'count'), a.cameras.angle)
    spots.traverse((o) => { if (o instanceof THREE.Sprite) o.scale.multiplyScalar(1.7) })
    // mã camera trùng chỗ với nhãn chỗ nghẽn nên không ghi
    cameras.traverse((o) => { if (o instanceof THREE.Sprite) o.visible = false })
    group.add(spots, cameras)
    const tint = css(a.layout.wells.length ? '--seat-vip' : '--seat')
    a.layout.seats.forEach((_, i) => seats.setColorAt(i, tint))
    for (const b of a.facts.bays ?? []) {
      const plate = bayPlate(b, height, ', đề xuất', 1.9)
      plate.position.set(place.x, base, -place.y)
      plate.traverse((o) => { if (o instanceof THREE.Sprite) o.scale.multiplyScalar(1.25) })
      bays.add(plate)
    }
    for (const k of a.facts.links ?? []) {
      const hall = new THREE.Mesh(new THREE.BoxGeometry(k.right - k.left, 0.2, k.far - k.near), new THREE.MeshLambertMaterial({ color: css('--link') }))
      hall.position.set((k.left + k.right) / 2, -0.1, -(k.near + k.far) / 2)
      view.scene.add(hall)
    }
    const title = banner(ink)
    title.sprite.position.set((l + r) / 2, 7, -(near + far) / 2 - 6)
    view.scene.add(group, title.sprite)
    return { group, height, crowd, chairs: seats, title, spots, cameras, label: place.label ?? a.name, seats: a.layout.seats.length + chairPlaces(a.layout) }
  })
  view.scene.add(bays, pitchSide(left, right, far, ground))

  const look = (name: View, area?: number) => {
    // nhìn gần một khu thì thu nhãn lại, nhãn của khu khác thì ẩn
    made.forEach((m, i) => {
      m.title.sprite.visible = area == null || area === i
      m.title.sprite.scale.set(27, 3.12, 1).multiplyScalar(area == null ? 1 : 0.55)
    })
    const p = area == null ? undefined : parts[area]
    const [l, r] = p ? [p.left, p.right] : [left, right]
    const [n, f] = p ? [p.near, p.far] : [near, far]
    const aspect = Math.max(0.6, view.camera.aspect)
    const wide = Math.max(r - l + 6, (f - n + (p ? 2 : 10)) * aspect)
    const distance = (wide / 2 / Math.tan((38 * Math.PI) / 360) / aspect) * (name === 'top' ? 1.05 : 1.12)
    view.aim(new THREE.Vector3((l + r) / 2, ground / 2, -(n + f) / 2),
      name === 'top' ? [0, 1, 0.001] : name === 'pitch' ? (p ? [0.05, 1, -0.75] : [0.08, 0.55, -1]) : [-0.08, 0.85, 0.9], distance, 260)
  }
  let drawn = ''
  let marks: THREE.Group[] = []
  // bấm vào ghế của khu nào thì chọn khu đó; kéo để xoay thì không tính là bấm
  let pressed = [0, 0]
  const ray = new THREE.Raycaster()
  view.canvas.addEventListener('pointerdown', (e) => { pressed = [e.clientX, e.clientY] })
  view.canvas.addEventListener('pointerup', (e) => {
    if (Math.hypot(e.clientX - pressed[0], e.clientY - pressed[1]) > 5) return
    const r = view.canvas.getBoundingClientRect()
    ray.setFromCamera(new THREE.Vector2(((e.clientX - r.left) / r.width) * 2 - 1, 1 - ((e.clientY - r.top) / r.height) * 2), view.camera)
    const hit = ray.intersectObjects(made.map((m) => m.chairs), false)[0]?.object
    const i = made.findIndex((m) => m.chairs === hit)
    if (i >= 0) onPick(i)
  })
  return { stage: {
    look,
    zoom: view.zoom,
    incident(all, now) {
      const scenes = all.map((inc) => scenesOf(inc, now))
      const key = JSON.stringify(scenes.map((list) => list.map((one) => [one.area, one.lit, one.at, phaseOf(one, now)])))
      if (key === drawn) return
      drawn = key
      for (const m of marks) {
        m.removeFromParent()
        free(m)
      }
      marks = scenes.flatMap((list, i) => list.map((one) => {
        const group = hazard(one, phaseOf(one, now), made[i].height, true)
        made[i].group.add(group)
        return group
      }))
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
    show(people) {
      made.forEach((m, i) => {
        const list = people[i]
        placePeople(m.crowd, list ?? [], m.height, m.seats)
        m.title.write(list ? `${m.label}: ${vi(list.length)} người` : `${m.label}: ${vi(m.seats)} ghế`)
      })
      view.draw()
    },
  }, dispose: view.dispose }
}

const NONE: never[] = [] // giữ nguyên một vật, để 3D không dựng lại mỗi lần vẽ

/** Nhiều khu trong một khung hình, mỗi khu ở đúng chỗ của nó trên mặt bằng chung. people: khung hình của từng khu, cùng thứ tự với areas. */
export default function Tier3D({ areas, people, showBays, showSpots, showCameras, shut = NONE, incidents = NONE, now = 0, hotspots, picked, onPick, label }: { areas: TierArea[]; people: (People | undefined)[]; showBays: boolean; showSpots: boolean; showCameras: boolean
  /** Lối bị chặn, tên kèm mã khu. hotspots: chỗ ùn của lượt chạy chung, bỏ trống thì lấy theo từng khu */
  shut?: string[]; incidents?: (Incident | undefined)[]; now?: number; hotspots?: Record<string, Hotspot[]>
  /** Khu đang chọn, máy quay bay tới khu đó khi đổi */
  picked?: number; onPick?: (area: number) => void; label: string }) {
  const box = useRef<HTMLDivElement>(null)
  const stage = useRef<Stage>(null)
  const [failed, setFailed] = useState(false)
  const pick = useEffectEvent((i: number) => onPick?.(i))
  const before = useRef(picked)
  useEffect(() => {
    try {
      const made = build(box.current!, areas, shut, hotspots, (i) => pick(i))
      stage.current = made.stage
      return made.dispose
    } catch { queueMicrotask(() => setFailed(true)) }
  }, [areas, shut, hotspots])
  useEffect(() => { stage.current?.show(people) }, [areas, shut, hotspots, people])
  useEffect(() => {
    if (picked == null || picked < 0 || picked === before.current) return
    before.current = picked
    stage.current?.look(areas[picked].layout.wells.length ? 'pitch' : 'back', picked)
  }, [areas, picked])
  useEffect(() => { stage.current?.bays(showBays) }, [areas, shut, hotspots, showBays])
  useEffect(() => { stage.current?.spots(showSpots) }, [areas, shut, hotspots, showSpots])
  useEffect(() => { stage.current?.cameras(showCameras) }, [areas, shut, hotspots, showCameras])
  useEffect(() => { stage.current?.incident(incidents, now) }, [areas, shut, hotspots, incidents, now])
  if (failed) return <p className="error">Trình duyệt này không mở được 3D.</p>
  return <div className="stage tall">
    <div ref={box} className="canvas" role="img" aria-label={label} />
    <div className="views" role="group" aria-label="Góc nhìn">
      {(Object.keys(VIEWS) as View[]).map((v) => <button key={v} type="button" onClick={() => stage.current?.look(v)}>{VIEWS[v]}</button>)}
      {areas.map((a, i) => <button key={a.id} type="button" onClick={() => stage.current?.look(a.layout.wells.length ? 'pitch' : 'back', i)}>{a.facts.place!.code === 'VIP' ? 'Khu VIP' : `Khu ${a.facts.place!.code}`}</button>)}
      <button type="button" aria-label="Phóng to" onClick={() => stage.current?.zoom(0.8)}>+</button>
      <button type="button" aria-label="Thu nhỏ" onClick={() => stage.current?.zoom(1.25)}>−</button>
    </div>
  </div>
}
