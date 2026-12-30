/** Khung vẽ three.js dùng chung cho bản một khu và cả tầng: máy quay, ánh sáng, mặt sàn, mặt cỏ, vòng chỗ nghẽn.
 * Nhận: mặt bằng tính bằng mét. Trả: khung vẽ và vật thể 3D. */
import * as THREE from 'three'
import { dropFrame, nextFrame } from './beat'
import { PAINTED } from './film'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import type { Hotspot, Layout } from './api'
import { Label, layLabels } from './labels3d'
import type { Placed } from './labels3d'
import { Crowd } from './people3d'
import { roamer } from './roam3d'
import type { Roam, Room } from './roam3d'
import { still, tween } from './tween'

/** Độ cao mặt sàn tại một điểm của mặt bằng, mét. */
export type Height = (x: number, y: number) => number
/** Độ dốc cầu thang đi xuống giữa hàng ghế. Bản vẽ mặt bằng không ghi, đặt 30 độ chỉ để hiển thị. */
const STAIR_SLOPE = Math.tan(Math.PI / 6)
export const steep = (slope: number) => Math.tan((slope * Math.PI) / 180)

/** Mặt sàn: hành lang ở 0, bậc khán đài theo độ dốc, lòng cầu thang giữa hàng ghế thì đi xuống. */
export function terrain(layout: Layout, slope: number): Height {
  // khu có cầu thang giữa hàng ghế: qua hết lối bậc là đường hầm và hành lang phía sau, sàn phẳng ngang bậc trên cùng
  const top = layout.wells.length ? Math.max(...layout.aisles.flat().map((p) => p[1])) : Infinity
  const row = (y: number) => Math.min(top, Math.max(0, y)) * steep(slope)
  return (x, y) => {
    const w = layout.wells.find((s) => Math.abs(x - s.x) <= s.width / 2 + 0.05 && y > s.mouth && y <= s.back + 0.1)
    return w ? row(w.mouth) - (y - w.mouth) * STAIR_SLOPE : row(y)
  }
}

export const css = (name: string) => new THREE.Color(getComputedStyle(document.documentElement).getPropertyValue(name).trim())

/** Mặt cỏ cắt sọc và vạch biên trước khán đài, mờ dần ra xa. far: mép khán đài phía sân. */
export function pitchSide(x0: number, x1: number, far: number, ground: number) {
  const [wide, deep, near] = [x1 - x0 + 26, 24, far + 2]
  const canvas = document.createElement('canvas')
  canvas.width = 1024
  canvas.height = 512
  const g = canvas.getContext('2d')!
  const stripes = Math.max(6, Math.round(wide / 5))
  for (let i = 0; i < stripes; i++) {
    g.fillStyle = i % 2 ? '#4f9c50' : '#62b05c'
    g.fillRect((i * 1024) / stripes, 0, 1024 / stripes + 1, 512)
  }
  g.fillStyle = '#fff'
  g.fillRect(0, 512 - (2.4 / deep) * 512, 1024, 4)
  g.globalCompositeOperation = 'destination-in'
  const fade = (x: number, y: number, stops: [number, number][]) => {
    const paint = g.createLinearGradient(0, 0, x, y)
    for (const [at, alpha] of stops) paint.addColorStop(at, `rgb(0 0 0 / ${alpha})`)
    g.fillStyle = paint
    g.fillRect(0, 0, 1024, 512)
  }
  fade(0, 512, [[0, 0], [0.75, 1], [1, 1]])
  fade(1024, 0, [[0, 0], [0.22, 1], [0.78, 1], [1, 0]])
  const map = new THREE.CanvasTexture(canvas)
  map.colorSpace = THREE.SRGBColorSpace
  map.anisotropy = 4
  const grass = new THREE.Mesh(new THREE.PlaneGeometry(wide, deep), new THREE.MeshBasicMaterial({ map, transparent: true, depthWrite: false, toneMapped: false }))
  grass.name = 'co'
  grass.rotation.x = -Math.PI / 2
  grass.position.set((x0 + x1) / 2, ground + 0.02, -(near + deep / 2))
  return new THREE.Group().add(grass)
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
/** onRoam: báo khi vào, thoát, đổi tốc độ bay tự do. onPreset: bấm phím số lúc đang bay. */
export function openStage(box: HTMLElement, lightX: number, onReady: () => void, onRoam: (now: Roam) => void = () => {}, onPreset: (n: number) => void = () => {}) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true })
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5))
  box.append(renderer.domElement)
  // giữ đúng màu trạng thái và màu lối, chỉ nén chỗ quá sáng
  renderer.toneMapping = THREE.NeutralToneMapping
  const scene = new THREE.Scene()
  // nền trong suốt, màu nền do CSS của khung lo
  const sky = new THREE.HemisphereLight('#dfeaf8', '#a9ab9c', 1.7)
  const sun = new THREE.DirectionalLight('#ffe9c9', 2.9)
  scene.add(sky, sun, sun.target)
  /** Trời đang tối bao nhiêu: 0 là ban ngày, 1 là lúc mất điện buổi tối */
  let gloom = 0
  const lights = [[sky.color, '#dfeaf8', '#aebfd6'], [sky.groundColor, '#a9ab9c', '#56616b'], [sun.color, '#ffe9c9', '#b3c4e2']].map(([own, day, night]) => ({ own: own as THREE.Color, day: new THREE.Color(day as string), night: new THREE.Color(night as string) }))
  const grey = new THREE.Color('#5a6a80')
  const mood = (k: number) => {
    gloom = k
    for (const l of lights) l.own.lerpColors(l.day, l.night, k)
    sky.intensity = 1.7 - 0.7 * k
    sun.intensity = 2.9 - 2.2 * k
    scene.traverse((o) => {
      if (o instanceof Crowd) o.dusk(k)
      else if (o.name === 'co') ((o as THREE.Mesh).material as THREE.MeshBasicMaterial).color.set('#fff').lerp(grey, k)
    })
    draw()
  }
  let dimming = () => {}
  /** Tối đi khi mất điện, sáng lại khi kéo về trước đó. */
  const dusk = (on: boolean, jump = false) => {
    dimming()
    const from = gloom
    if (jump || still()) return mood(+on)
    if (from !== +on) dimming = tween(900, (part) => mood(from + (+on - from) * part))
  }
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = THREE.PCFShadowMap
  renderer.shadowMap.autoUpdate = false // khán đài đứng yên, bóng chỉ tính lại khi dựng xong
  const camera = new THREE.PerspectiveCamera(38, 1, 0.2, 400)
  // Lăn chuột là cuộn trang; giữ Ctrl mới phóng to
  renderer.domElement.addEventListener('wheel', (e) => { if (!e.ctrlKey) e.stopImmediatePropagation() })
  const controls = new OrbitControls(camera, renderer.domElement)
  controls.zoomSpeed = 0.7
  let queued = 0
  let placed: Placed = []
  const paint = () => {
    placed = layLabels(scene, camera, renderer.domElement.clientHeight || 1)
    renderer.render(scene, camera)
    renderer.domElement.dispatchEvent(new Event(PAINTED)) // lib/film.ts chép hình ở đây
  }
  const draw = () => { queued ||= nextFrame(() => {
    queued = 0
    paint()
  }) }
  // Lửa và khói phải vẽ liên tục: chừng 30 hình mỗi giây, dừng khi khung đã cuộn khỏi màn hình
  const moving = new Set<(time: number) => void>()
  let [beating, last, slow] = [0, 0, 0]
  const beat = (t: number) => {
    beating = nextFrame(beat)
    if (t - last < (roam.on ? 12 : 30)) return // đang tự bay thì cần mượt hơn
    const took = t - last
    last = t
    const seen = box.getBoundingClientRect()
    if (seen.bottom < 0 || seen.top > innerHeight) return
    // máy vẽ không kịp thì bớt độ nét chứ không để giật
    slow = took > 55 && took < 1000 ? slow + 1 : Math.max(0, slow - 1)
    if (slow > 12 && renderer.getPixelRatio() > 0.8) {
      renderer.setPixelRatio(renderer.getPixelRatio() > 1 ? 1 : 0.75)
      slow = 0
    }
    for (const step of moving) step(t / 1000)
    dropFrame(queued)
    queued = 0
    paint()
  }
  /** Vẽ liên tục cho tới khi gọi hàm trả về. step nhận đồng hồ chung, giây. */
  const animate = (step: (time: number) => void) => {
    moving.add(step)
    beating ||= nextFrame(beat)
    return () => {
      moving.delete(step)
      if (moving.size) return
      dropFrame(beating)
      beating = 0
    }
  }
  /** Tính lại bóng đổ ở lần vẽ tới, khi có vật mới rơi xuống. */
  const cast = () => { renderer.shadowMap.needsUpdate = true }
  controls.addEventListener('change', draw)
  // rê chuột vào nhãn thu gọn thì nhãn mở ra đủ chữ
  let hot: Label | undefined
  renderer.domElement.addEventListener('pointermove', (e) => {
    if (e.buttons) return
    const box = renderer.domElement.getBoundingClientRect()
    const [x, y] = [e.clientX - box.left, e.clientY - box.top]
    const next = placed.find(({ label, at }) => label.more && Math.abs(at[0] - x) <= at[2] + 4 && Math.abs(at[1] - y) <= at[3] + 4)?.label
    if (next === hot) return
    hot?.point(false)
    next?.point(true)
    hot = next
    draw()
  })
  let flight = () => {}
  /** Chỗ máy quay đang bay tới, trống là đang đứng yên */
  let goal: { from: THREE.Vector3; to: THREE.Vector3 } | null = null
  /** dừng máy quay đang bay, khi người xem tự xoay hoặc chọn chỗ khác */
  const stop = () => {
    roam.leave()
    flight()
    goal = null
  }
  let room: Room | undefined
  const roam = roamer({ camera, canvas: renderer.domElement, target: controls.target, animate, room: () => room, tell: onRoam, preset: onPreset, left() {
    // xoay tiếp quanh chỗ đang nhìn: điểm mặt sàn gần nhất trên đường nhìn
    const way = controls.target.clone().sub(camera.position).normalize()
    way.setY(Math.min(way.y, -0.06)).normalize()
    let far = 6.1
    while (room && far < 45 && camera.position.y + way.y * far > room.floor(camera.position.x + way.x * far, camera.position.z + way.z * far)) far += 0.5
    controls.target.copy(camera.position).addScaledVector(way, far)
    controls.enabled = true
    controls.update()
    draw()
  } })
  /** Bay tự do bằng phím và chuột, bấm lần nữa hoặc Esc thì thôi. */
  const roamAround = () => {
    if (roam.on) return roam.leave()
    stop()
    controls.enabled = false
    controls.minDistance = 6
    controls.maxPolarAngle = Math.PI * 0.49
    const [from, to] = [camera.fov, 55]
    if (from !== to) flight = tween(still() ? 1 : 320, (part) => {
      camera.fov = from + (to - from) * part
      camera.updateProjectionMatrix()
    })
    roam.enter()
  }
  /** Bay lại gần một điểm, giữ nguyên hướng đang nhìn. */
  const visit = (spot: THREE.Vector3) => {
    stop()
    const [from, before] = [camera.position.clone(), controls.target.clone()]
    const back = from.clone().sub(before).normalize()
    controls.target.copy(spot)
    camera.position.copy(back).multiplyScalar(11).add(spot)
    controls.update()
    draw()
    if (!still()) fly(from, before, 750)
  }
  controls.addEventListener('start', stop)
  /** Bay từ góc cũ tới góc vừa đặt, đi chậm hai đầu nhanh ở giữa, để người xem không mất phương hướng. */
  const fly = (from: THREE.Vector3, seen: THREE.Vector3, takes: number) => {
    const [to, end] = [camera.position.clone().sub(controls.target), controls.target.clone()]
    goal = { from: camera.position.clone(), to: end }
    const [a, b] = [from.clone().sub(seen), to].map((v) => new THREE.Spherical().setFromVector3(v))
    const move = (part: number) => {
      const k = part < 0.5 ? 4 * part ** 3 : 1 - (2 - 2 * part) ** 3 / 2
      controls.target.lerpVectors(seen, end, k)
      // quay quanh trục đứng theo đường ngắn, không lao xuyên qua khán đài
      const turn = ((b.theta - a.theta + Math.PI * 3) % (Math.PI * 2)) - Math.PI
      camera.position.setFromSphericalCoords(a.radius + (b.radius - a.radius) * k, a.phi + (b.phi - a.phi) * k, a.theta + turn * k).add(controls.target)
      controls.update()
      draw()
      if (part === 1) goal = null
    }
    move(0)
    flight = tween(takes, move)
  }
  /** Lại gần hoặc lùi xa, k nhỏ hơn 1 là lại gần. */
  const zoom = (k: number) => {
    stop()
    camera.position.sub(controls.target).multiplyScalar(k).add(controls.target)
    controls.update()
    draw()
  }
  /** bỏ phần xoay còn dở, để nút góc nhìn luôn ra đúng góc */
  /** Bay tới chỗ nhìn thấy trọn khối hộp, hoặc trọn các điểm, từ hướng dir. most: lùi xa nhất được bao nhiêu mét. */
  const aim = (seen: THREE.Box3 | THREE.Vector3[], dir: [number, number, number], most = 110, enter = false, takes = 850) => {
    const corners = Array.isArray(seen) ? seen : Array.from({ length: 8 }, (_, i) => new THREE.Vector3(i & 1 ? seen.max.x : seen.min.x, i & 2 ? seen.max.y : seen.min.y, i & 4 ? seen.max.z : seen.min.z))
    const target = new THREE.Box3().setFromPoints(corners).getCenter(new THREE.Vector3())
    const back = new THREE.Vector3(...dir).normalize()
    const right = new THREE.Vector3(0, 1, 0).cross(back).normalize()
    const up = back.clone().cross(right)
    // phần khung trống sau khi trừ hàng nút ở trên, thanh phát lại ở dưới, thẻ bên trái
    const own = getComputedStyle(box)
    const [tall, dock, side] = [box.clientHeight || 1, parseFloat(own.getPropertyValue('--dock')) || 0, parseFloat(own.getPropertyValue('--aside')) || 0]
    fit(box.clientWidth, box.clientHeight) // khung có thể vừa đổi cỡ mà chưa kịp báo
    const head = parseFloat(own.getPropertyValue('--head')) || 64
    const free = Math.max(0.3, 1 - (head + dock) / tall)
    // khít khung: thu dần khoảng cách tới khi các góc vừa chạm mép phần khung trống, mỗi lần lại dời tâm về giữa hình
    const [wideTan, tallTan] = [Math.tan((38 * Math.PI) / 360) * camera.aspect * 0.94 * Math.max(0.4, 1 - side / (tall * camera.aspect)), Math.tan((38 * Math.PI) / 360) * free * 0.96]
    let far = 6
    for (let turn = 0; turn < 6; turn++) {
      far = Math.max(6, ...corners.map((c) => {
        const p = c.clone().sub(target)
        return p.dot(back) + Math.max(Math.abs(p.dot(right)) / wideTan, Math.abs(p.dot(up)) / tallTan)
      }))
      const [xs, ys] = [right, up].map((axis) => corners.map((c) => { const p = c.clone().sub(target); return p.dot(axis) / (far - p.dot(back)) }))
      target.addScaledVector(right, ((Math.min(...xs) + Math.max(...xs)) / 2) * far * 0.8).addScaledVector(up, ((Math.min(...ys) + Math.max(...ys)) / 2) * far * 0.8)
    }
    shift = [-side / 2, (dock - head) / 2]
    camera.setViewOffset(tall * camera.aspect, tall, ...shift, tall * camera.aspect, tall)
    stop()
    const [from, before] = [camera.position.clone(), controls.target.clone()]
    controls.reset()
    controls.minDistance = 6
    controls.maxDistance = Math.max(most, far * 1.6)
    controls.maxPolarAngle = Math.PI * 0.49
    camera.fov = 38
    camera.updateProjectionMatrix()
    controls.target.copy(target)
    camera.position.copy(back).multiplyScalar(far).add(target)
    controls.update()
    draw()
    if (still()) return
    if (!first) fly(from, before, takes)
    // lần đầu mở: hạ từ xa và cao xuống đúng chỗ
    else if (enter) fly(new THREE.Vector3(dir[0] - 0.5, dir[1] + 0.7, dir[2]).normalize().multiplyScalar(far * 1.45).add(target), target, 1300)
  }
  let first = true
  /** Dời hình ngang, dọc bao nhiêu điểm ảnh để tránh các hàng nút và thẻ bên trái */
  let shift: [number, number] = [0, 0]
  const fit = (width: number, height: number) => {
    if (!width || !height) return
    renderer.setSize(width, height)
    camera.aspect = width / height
    if (camera.view?.enabled) camera.setViewOffset(width, height, ...shift, width, height)
    camera.updateProjectionMatrix()
  }
  const watch = new ResizeObserver(([{ contentRect: { width, height } }]) => {
    if (!width || !height) return
    fit(width, height)
    if (first) onReady()
    first = false
    draw()
  })
  watch.observe(box)
  /** Đặt đèn vừa khít khối vừa dựng và đổ bóng lên mặt đất. */
  const shade = (ground: number) => {
    const bound = new THREE.Box3()
    scene.traverse((o) => { if (o instanceof THREE.Mesh && o.castShadow && !(o instanceof THREE.InstancedMesh)) bound.expandByObject(o) })
    const [mid, size] = [bound.getCenter(new THREE.Vector3()), bound.getSize(new THREE.Vector3()).length() / 2 + 3]
    sun.target.position.copy(mid)
    sun.position.set(mid.x + (lightX < 0 ? -0.55 : 0.55) * size, mid.y + 1.5 * size, mid.z + 0.5 * size)
    sun.castShadow = true
    sun.shadow.mapSize.set(2048, 2048)
    sun.shadow.radius = 5
    sun.shadow.normalBias = 0.05
    sun.shadow.bias = -0.0012
    Object.assign(sun.shadow.camera, { left: -size, right: size, top: size, bottom: -size, near: 0.1, far: size * 4 })
    sun.shadow.camera.updateProjectionMatrix()
    const land = new THREE.Mesh(new THREE.PlaneGeometry(size * 6, size * 6), new THREE.ShadowMaterial({ color: '#23413a', opacity: 0.16 }))
    land.rotation.x = -Math.PI / 2
    land.position.set(mid.x, ground - 0.02, mid.z)
    land.receiveShadow = true
    scene.add(land)
    renderer.shadowMap.needsUpdate = true
    draw()
  }
  const eye = () => goal ?? { from: camera.position.clone(), to: controls.target.clone() }
  return { scene, shade, dusk, eye, visit, roam: roamAround, room(floor: Room['floor'], ground: number) {
    // được bay ra ngoài khán đài một đoạn, đủ để nhìn toàn cảnh
    const bound = new THREE.Box3()
    scene.traverse((o) => { if (o instanceof THREE.Mesh && o.castShadow && !(o instanceof THREE.InstancedMesh)) bound.expandByObject(o) })
    bound.expandByVector(new THREE.Vector3(45, 0, 45))
    bound.min.y = ground
    bound.max.y += 45
    room = { floor, box: bound }
  }, camera, controls, canvas: renderer.domElement, draw, animate, cast, aim, zoom, stop, dispose() {
    watch.disconnect()
    dimming()
    stop()
    dropFrame(beating)
    dropFrame(queued)
    controls.dispose()
    free(scene)
    renderer.dispose()
    renderer.domElement.remove()
  } }
}

/** Chỗ nghẽn: vòng mảnh trên sàn và số trong vòng tròn. Rê chuột vào số thì hiện tên, bảng Chỗ nghẽn và số liệu dùng cùng số. */
export function overlay(height: Height, spots?: Hotspot[], code = '') {
  const group = new THREE.Group()
  const red = css('--bad')
  spots?.forEach((h, i) => {
    const [x, y] = h.at
    const ring = new THREE.Mesh(new THREE.RingGeometry(0.8, 0.85, 56), new THREE.MeshBasicMaterial({ color: red, side: THREE.DoubleSide, depthTest: false, transparent: true, opacity: 0.6, toneMapped: false }))
    ring.rotation.x = -Math.PI / 2
    ring.position.set(x, height(x, y) + 0.15, -y)
    const text = new Label(`#${red.getHexString()}`, 'pin', 4).write(`${i + 1}`)
    text.more = `Chỗ nghẽn ${code}${i + 1}`
    text.position.set(x, height(x, y) + 2.3, -y)
    group.add(ring, text)
  })
  return group
}
