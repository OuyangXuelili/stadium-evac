/** Khán giả trong hình 3D: dáng ngồi, đứng, bước đi; áo tô theo trạng thái trong mô phỏng.
 * Nhận: vị trí, trạng thái, hướng đi của từng người. Trả: vật thể 3D.
 * Dáng người, màu da, màu tóc là minh họa. Vị trí, trạng thái lấy từ mô phỏng. */
import * as THREE from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'

const [SKIN, HAIR] = ['#d9a583', '#5a4636']
/** Tô một khối: màu cố định, hoặc lấy màu trạng thái nhân với độ đậm. */
function paint(shape: THREE.BufferGeometry, look: string | number) {
  const n = shape.attributes.position.count
  const c = new THREE.Color(typeof look === 'string' ? look : '#fff')
  shape.setAttribute('part', new THREE.Float32BufferAttribute(Array.from({ length: n }, () => [c.r, c.g, c.b, typeof look === 'number' ? look : 0]).flat(), 4))
  return shape
}
type Spot = [x: number, y: number, z: number]
/** Khúc tay, khúc chân nối hai khớp. */
function limb(a: Spot, b: Spot, thick: number, thin: number, look: string | number) {
  const [from, to] = [new THREE.Vector3(...a), new THREE.Vector3(...b)]
  const way = to.clone().sub(from)
  return paint(new THREE.CylinderGeometry(thin, thick, way.length(), 5, 1, true)
    .applyQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), way.clone().normalize()))
    .translate(...from.add(to).multiplyScalar(0.5).toArray()), look)
}
const [SHIRT, SLEEVE, TROUSERS] = [1, 0.86, 0.42]
/** Mặt quay về +z. hip: cao độ hông. swing: chân trái đưa ra trước bao nhiêu mét, null là ngồi. */
function figure(hip: number, swing: number | null) {
  const lean = swing ? 0.05 : swing === null ? -0.03 : 0
  const chest = new THREE.CylinderGeometry(0.215, 0.15, 0.52, 8, 1).scale(1, 1, 0.62).translate(0, hip + 0.28, lean)
  const parts = [paint(chest, SHIRT),
    paint(new THREE.SphereGeometry(0.21, 8, 4, 0, Math.PI * 2, 0, Math.PI / 2).scale(1, 0.42, 0.62).translate(0, hip + 0.535, lean), SHIRT),
    paint(new THREE.SphereGeometry(0.115, 8, 6).scale(0.92, 1.12, 1).translate(0, hip + 0.76, lean + 0.02), SKIN),
    paint(new THREE.SphereGeometry(0.128, 8, 4, 0, Math.PI * 2, 0, Math.PI * 0.52).scale(0.95, 1, 1.02).rotateX(-0.42).translate(0, hip + 0.785, lean), HAIR)]
  for (const side of [-1, 1]) {
    const x = side * 0.095
    if (swing === null) {
      // ngồi: đùi đưa ra trước, cẳng chân thả xuống, tay để trên đùi
      parts.push(limb([x, hip, 0.02], [x * 1.25, hip + 0.02, 0.4], 0.085, 0.07, TROUSERS), limb([x * 1.25, hip + 0.03, 0.4], [x * 1.25, 0.02, 0.42], 0.065, 0.05, TROUSERS),
        limb([side * 0.24, hip + 0.48, -0.02], [side * 0.27, hip + 0.2, 0.06], 0.052, 0.045, SLEEVE), limb([side * 0.27, hip + 0.2, 0.06], [side * 0.15, hip + 0.1, 0.3], 0.042, 0.035, SKIN))
      continue
    }
    const step = side * swing
    parts.push(limb([x, hip + 0.03, 0], [x, hip * 0.52, step * 0.62 + (swing ? 0.05 : 0)], 0.09, 0.066, TROUSERS), limb([x, hip * 0.52, step * 0.62 + (swing ? 0.05 : 0)], [x, 0.02, step * 1.15], 0.064, 0.05, TROUSERS),
      limb([side * 0.24, hip + 0.48, lean], [side * 0.29, hip + 0.22, lean - step * 0.45], 0.054, 0.045, SLEEVE), limb([side * 0.29, hip + 0.22, lean - step * 0.45], [side * 0.27, hip - 0.02, lean - step * 0.75 + (swing ? 0.1 : 0.03)], 0.042, 0.035, SKIN))
  }
  return mergeGeometries(parts)
}

/** Kèm hình ở nhịp bước còn lại, để card đồ họa đưa chân dần từ nhịp này sang nhịp kia. */
function pose(shape: THREE.BufferGeometry, other = shape) {
  return shape.setAttribute('other', other.attributes.position.clone())
}
/** Người ngồi, đứng chờ, đang bước. */
const POSES = [() => pose(figure(0.46, null)), () => pose(figure(0.86, 0)), () => pose(figure(0.84, 0.26), figure(0.84, -0.26))]
const [SIT, STAND, WALK] = [0, 1, 2]

/** Áo lấy màu trạng thái; da và tóc đậm nhạt khác nhau một chút giữa người này với người kia. */
function cloth(glow: { value: number }) {
  const m = new THREE.MeshStandardMaterial({ roughness: 0.78 })
  m.onBeforeCompile = (s) => {
    s.uniforms.glow = glow
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec4 part; attribute vec3 other; attribute float stride; varying vec4 vPart;')
      .replace('#include <begin_vertex>', `#include <begin_vertex>
        transformed = mix(position, other, stride);
        float kin = fract(sin(float(gl_InstanceID) * 12.9898) * 43758.5453);
        vPart = vec4(part.a > 0. ? instanceColor * part.a * (.93 + .14 * kin) : part.rgb * (.45 + .65 * kin), part.a);`)
    s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying vec4 vPart; uniform float glow;')
      .replace('#include <color_fragment>', 'diffuseColor.rgb = vPart.rgb;')
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += vPart.rgb * glow * step(.01, vPart.a);')
  }
  m.customProgramCacheKey = () => 'khan-gia'
  return m
}

/** Vệt tối dưới chân, để người đứng trên sàn chứ không lơ lửng. */
function feet(most: number) {
  const mesh = new THREE.InstancedMesh(new THREE.PlaneGeometry(0.95, 0.95).rotateX(-Math.PI / 2), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -3, polygonOffsetUnits: -3,
    vertexShader: 'varying vec2 v; void main() { v = uv * 2. - 1.; gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(position, 1.); }',
    fragmentShader: 'varying vec2 v; void main() { float a = smoothstep(1., .1, length(v)); gl_FragColor = vec4(.03, .07, .06, a * a * .42); }' }), most)
  mesh.renderOrder = 1
  return mesh
}

const spot = new THREE.Object3D()
/** most: nhiều nhất bao nhiêu người. */
export class Crowd extends THREE.Group {
  private poses: THREE.InstancedMesh[]
  private shade: THREE.InstancedMesh
  /** Từng người đang bước tới đâu: 0 là chân trái trước, 1 là chân phải trước */
  private stride: THREE.InstancedBufferAttribute
  private glow = { value: 0.1 }
  private list: { pose: number; m: THREE.Matrix4; tone: THREE.Color; down: boolean; stride: number }[] = []
  private shown = 0
  constructor(most: number) {
    super()
    const paintwork = cloth(this.glow)
    this.poses = POSES.map((make) => new THREE.InstancedMesh(make(), paintwork, most))
    this.shade = feet(most)
    this.stride = new THREE.InstancedBufferAttribute(new Float32Array(most), 1)
    this.poses.forEach((m, i) => m.geometry.setAttribute('stride', i === WALK ? this.stride : new THREE.InstancedBufferAttribute(new Float32Array(most), 1)))
    for (const m of [...this.poses, this.shade]) {
      m.frustumCulled = false
      m.count = 0
      m.raycast = () => {}
      this.add(m)
    }
    // có sẵn bảng màu từ đầu, vì chương trình vẽ luôn đọc nó
    for (const m of this.poses) m.setColorAt(0, new THREE.Color())
  }
  /** Đang hiện bao nhiêu người đầu danh sách */
  get count() { return this.shown }
  set count(n: number) {
    this.shown = Math.min(n, this.list.length, this.shade.instanceMatrix.count)
    const used = this.poses.map(() => 0)
    let flat = 0
    for (let i = 0; i < this.shown; i++) {
      const p = this.list[i]
      const k = used[p.pose]++
      this.poses[p.pose].setMatrixAt(k, p.m)
      this.poses[p.pose].setColorAt(k, p.tone)
      if (p.pose === WALK) this.stride.setX(k, p.stride)
      if (!p.down) this.shade.setMatrixAt(flat++, p.m)
    }
    this.poses.forEach((m, i) => {
      m.count = used[i]
      m.instanceMatrix.needsUpdate = true
      m.instanceColor!.needsUpdate = true
    })
    this.stride.needsUpdate = true
    this.shade.count = flat
    this.shade.instanceMatrix.needsUpdate = true
  }
  /** at: chân ở đâu. turn: quay mặt về hướng nào, radian. pose: đi thì nhịp bước lấy theo quãng đường, nên đứng lại là chân cũng dừng. */
  place(people: { at: Spot; turn: number; state: number; wide: number; tone: THREE.Color }[]) {
    // dùng lại các ô đã có, vì hàm này chạy ở mọi hình khi đang chiếu
    while (this.list.length < people.length) this.list.push({ pose: 0, m: new THREE.Matrix4(), tone: people[0].tone, down: false, stride: 0 })
    this.list.length = people.length
    people.forEach(({ at, turn, state, wide, tone }, i) => {
      const one = this.list[i]
      spot.position.set(...at)
      spot.rotation.y = turn
      spot.scale.set(wide, 1, wide)
      spot.updateMatrix()
      one.m.copy(spot.matrix)
      one.pose = state === 2 ? SIT : state === 1 ? STAND : WALK
      one.stride = 0.5 + 0.5 * Math.sin((at[0] + at[2]) * 1.5 * Math.PI)
      one.tone = tone
      one.down = state === 2
    })
    this.count = people.length
  }
  /** Trời tối thì áo tự sáng lên một chút, để màu trạng thái vẫn đọc được. */
  dusk(k: number) { this.glow.value = 0.1 + 0.3 * k }
}
