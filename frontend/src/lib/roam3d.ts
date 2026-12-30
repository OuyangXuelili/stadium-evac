/** Bay tự do trong hình 3D: đi bằng phím, nhìn bằng chuột, như góc nhìn thứ nhất trong trò chơi.
 * Nhận: máy quay, khung vẽ, cao độ mặt sàn. Trả: hàm vào, hàm thoát. Chỉ đổi chỗ đứng nhìn, không đụng tới mô phỏng đang chiếu. */
import * as THREE from 'three'

/** Đang bay thì có tốc độ, mét mỗi giây, và chuột có bị giữ trong khung không; không bay thì trống. */
export type Roam = { speed: number; held: boolean } | null
/** Mặt sàn cao bao nhiêu ở một chỗ, và khoảng không được bay trong đó. */
export type Room = { floor: (x: number, z: number) => number; box: THREE.Box3 }
type Keys = 'ahead' | 'back' | 'left' | 'right' | 'up' | 'down'
// theo vị trí phím chứ không theo chữ, để bộ gõ tiếng Việt đang bật vẫn dùng được
const KEYS: Record<string, Keys> = { KeyW: 'ahead', ArrowUp: 'ahead', KeyS: 'back', ArrowDown: 'back', KeyA: 'left', ArrowLeft: 'left', KeyD: 'right', ArrowRight: 'right', Space: 'up', ShiftLeft: 'down', ShiftRight: 'down' }
/** Mắt luôn cao hơn sàn chừng này, mét. */
const EYE = 1.6
const [SLOWEST, FASTEST] = [1.5, 40]
const typing = (t: EventTarget | null) => t instanceof HTMLElement && (t.isContentEditable || /^(INPUT|SELECT|TEXTAREA)$/.test(t.tagName))

type Tools = {
  camera: THREE.PerspectiveCamera; canvas: HTMLCanvasElement
  /** Điểm máy quay đang nhìn, dời theo khi bay để lúc thoát thì xoay tiếp được từ đúng chỗ đó */
  target: THREE.Vector3
  animate: (step: (time: number) => void) => () => void
  room: () => Room | undefined
  tell: (now: Roam) => void
  /** Phím 1 tới 3: các góc nhìn có sẵn */
  preset: (n: number) => void
  /** Thoát xong thì trả lại quyền xoay cho chuột */
  left: () => void
}
export function roamer({ camera, canvas, target, animate, room, tell, preset, left }: Tools) {
  const down = new Set<Keys>()
  const [speed, want, way, side] = Array.from({ length: 4 }, () => new THREE.Vector3())
  const look = new THREE.Euler(0, 0, 0, 'YXZ')
  let [on, held, pace, last] = [false, false, 7, 0]
  let halt = () => {}
  const say = () => tell(on ? { speed: pace, held } : null)

  const step = (time: number) => {
    const took = last ? Math.min(0.1, time - last) : 0
    last = time
    way.set(-Math.sin(look.y), 0, -Math.cos(look.y))
    side.set(-way.z, 0, way.x)
    const has = (k: Keys) => +down.has(k)
    want.set(0, 0, 0).addScaledVector(way, has('ahead') - has('back')).addScaledVector(side, has('right') - has('left'))
    if (want.lengthSq() > 1) want.normalize()
    want.y = has('up') - has('down')
    // lướt nhẹ khi bắt đầu và khi dừng
    speed.lerp(want.multiplyScalar(pace), 1 - Math.exp(-took * 11))
    const at = camera.position.addScaledVector(speed, took)
    const r = room()
    if (r) {
      r.box.clampPoint(at, at)
      const low = r.floor(at.x, at.z) + EYE
      // leo bậc thì nhấc dần lên, không giật từng nấc
      if (at.y < low) at.y = Math.max(low - EYE / 2, at.y + (low - at.y) * (1 - Math.exp(-took * 14)))
    }
    camera.quaternion.setFromEuler(look)
    target.set(0, 0, -10).applyQuaternion(camera.quaternion).add(at)
  }
  const turn = (e: PointerEvent) => {
    if (!held && !e.buttons) return
    e.stopImmediatePropagation()
    const k = (0.0023 * camera.fov) / 55
    look.y -= THREE.MathUtils.clamp(e.movementX, -200, 200) * k
    look.x = THREE.MathUtils.clamp(look.x - THREE.MathUtils.clamp(e.movementY, -200, 200) * k, -1.5, 1.5)
  }
  const key = (e: KeyboardEvent) => {
    if (typing(e.target) || e.ctrlKey || e.metaKey || e.altKey) return
    const press = e.type === 'keydown'
    const move = KEYS[e.code]
    const view = /^Digit([1-3])$/.exec(e.code)
    if (!move && !view && e.code !== 'Escape') return
    e.preventDefault()
    e.stopPropagation()
    if (move) down[press ? 'add' : 'delete'](move)
    else if (press && view) preset(+view[1])
    else if (press) leave()
  }
  const wheel = (e: WheelEvent) => {
    if (e.ctrlKey || (!held && e.target !== canvas)) return
    e.preventDefault()
    e.stopImmediatePropagation()
    pace = Math.min(FASTEST, Math.max(SLOWEST, pace * (e.deltaY < 0 ? 1.2 : 1 / 1.2)))
    say()
  }
  const lock = () => {
    const now = document.pointerLockElement === canvas
    if (held && !now) return leave() // trình duyệt tự nhả chuột khi bấm Esc
    held = now
    say()
  }
  const rest = () => down.clear()
  const wire = (how: 'addEventListener' | 'removeEventListener') => {
    window[how]('keydown', key as EventListener, true)
    window[how]('keyup', key as EventListener, true)
    window[how]('blur', rest)
    window[how]('wheel', wheel as EventListener, { capture: true, passive: false } as AddEventListenerOptions)
    canvas[how]('pointermove', turn as EventListener, true)
    document[how]('pointerlockchange', lock)
  }
  function leave() {
    if (!on) return
    on = false
    wire('removeEventListener')
    halt()
    if (held && document.pointerLockElement === canvas) document.exitPointerLock()
    held = false
    down.clear()
    left()
    say()
  }
  const enter = () => {
    if (on) return
    on = true
    last = 0
    speed.set(0, 0, 0)
    look.setFromQuaternion(camera.quaternion)
    look.z = 0
    // nút vừa bấm còn giữ con trỏ bàn phím thì phím cách sẽ bấm lại nút đó
    ;(document.activeElement as HTMLElement | null)?.blur?.()
    wire('addEventListener')
    halt = animate(step)
    say()
    // khung nhúng hoặc trình duyệt không cho giữ chuột thì vẫn nhìn quanh được bằng cách kéo
    try { (canvas.requestPointerLock?.() as Promise<void> | undefined)?.catch?.(() => {}) } catch { /* kéo chuột để nhìn */ }
  }
  return { enter, leave, get on() { return on } }
}
