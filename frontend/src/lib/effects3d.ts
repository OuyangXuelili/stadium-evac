/** Ngọn lửa, khói, mảnh vỡ cho hình 3D. Chỉ để nhìn cho ra sự việc: vùng bị chặn, giờ bắt đầu và bán kính khói lấy từ mô phỏng,
 * còn dáng lửa, cột khói, hình từng mảnh vỡ là minh họa. Lửa không lan ra ngoài vùng đã chọn.
 * Nhận: các chỗ trên mặt sàn, mét. Trả: vật thể 3D, kèm hàm cho nó chuyển động. */
import * as THREE from 'three'
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js'

/** time: đồng hồ chung, giây. age: đã bao nhiêu giây từ lúc sự cố xảy ra trên màn hình. */
export type Tick = (time: number, age: number) => void
export type Effect = { body: THREE.Object3D; tick?: Tick }

/** Số ngẫu nhiên lặp lại được, để vẽ lại thì mảnh nào vẫn nằm chỗ đó. */
export function dice(seed: number) {
  let a = seed | 0
  return () => {
    a = (a + 0x6d2b79f5) | 0
    let t = Math.imul(a ^ (a >>> 15), 1 | a)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

const NOISE = /* glsl */`
float hash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float noise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  f = f * f * (3. - 2. * f);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}
float fbm(vec2 p) { return noise(p) * .53 + noise(p * 2.03 + 7.1) * .29 + noise(p * 4.1 + 3.7) * .18; }`
/** Màu ra đã nhân sẵn độ đục; phần sáng vượt độ đục thì cộng thêm vào nền, nên chồng nhau không cần xếp thứ tự. */
export const GLOW = { transparent: true, depthWrite: false, premultipliedAlpha: true, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor } as const

/** Một tấm vuông cho mỗi đốm, luôn quay mặt về máy quay. */
function cards(list: { at: number[]; size: number[]; seed: number }[], vertex: string, fragment: string, uniforms: Record<string, THREE.IUniform>) {
  const shape = new THREE.InstancedBufferGeometry()
  shape.setAttribute('position', new THREE.Float32BufferAttribute([-1, 0, 0, 1, 0, 0, 1, 1, 0, -1, 1, 0], 3))
  shape.setIndex([0, 1, 2, 0, 2, 3])
  shape.setAttribute('at', new THREE.InstancedBufferAttribute(new Float32Array(list.flatMap((c) => c.at)), 3))
  shape.setAttribute('size', new THREE.InstancedBufferAttribute(new Float32Array(list.flatMap((c) => c.size)), 2))
  shape.setAttribute('seed', new THREE.InstancedBufferAttribute(new Float32Array(list.map((c) => c.seed)), 1))
  const mesh = new THREE.Mesh(shape, new THREE.ShaderMaterial({ ...GLOW, uniforms, vertexShader: vertex, fragmentShader: fragment, side: THREE.DoubleSide }))
  mesh.frustumCulled = false
  mesh.raycast = () => {} // bấm xuyên qua, trúng khán đài phía sau
  return mesh
}

/** Bảng nhiễu dựng sẵn một lần: mỗi lần tra ra một giá trị nhiễu ba chiều, nhẹ hơn nhiều so với tính tại chỗ. */
let grain: THREE.DataTexture | undefined
function noiseMap() {
  if (grain) return grain
  const roll = dice(7)
  const flat = Uint8Array.from({ length: 65536 }, () => roll() * 255)
  const at = (x: number, y: number) => flat[(y & 255) * 256 + (x & 255)]
  grain = new THREE.DataTexture(Uint8Array.from({ length: 65536 * 4 }, (_, i) => {
    const [x, y] = [(i >> 2) & 255, i >> 10]
    return i & 1 ? at(x + 37, y + 17) : at(x, y)
  }), 256, 256)
  grain.wrapS = grain.wrapT = THREE.RepeatWrapping
  grain.magFilter = grain.minFilter = THREE.LinearFilter
  grain.needsUpdate = true
  return grain
}
/** Số lát cắt qua khối lửa. Mỗi lát được che đúng bởi ghế và người đứng trước nó. */
const SLICES = 36

/** Khối lửa đặc: cắt thành nhiều lát vuông góc với hướng nhìn, lát nào cũng tính độ nóng tại chỗ.
 * area: [trái, phải, dưới, trên], edge: mép trái, phải ở đầu dưới rồi ở đầu trên. rise: mét cao lên ở mỗi mét đi vào. tall: ngọn cao nhất, mét. */
export function blaze(area: number[], edge: number[], rise: number, tall: number): Effect {
  const [l, r, b, t] = area
  const lean = Math.hypot(1, rise)
  const [along, off] = [new THREE.Vector3(0, rise / lean, -1 / lean), new THREE.Vector3(0, 1 / lean, rise / lean)]
  const slip = (tall * Math.abs(rise)) / lean // ngọn lửa đứng thẳng, còn bậc thì nghiêng
  const half = new THREE.Vector3((r - l) / 2, ((t - b) * lean + slip) / 2, tall / lean / 2)
  const foot = (y: number) => Math.max(0, y) * rise
  const mid = new THREE.Vector3((l + r) / 2, (foot(b) + foot(t)) / 2 + tall / 2, -(b + t) / 2)
  const uniforms = { time: { value: 0 }, grow: { value: 1 }, map: { value: noiseMap() }, area: { value: new THREE.Vector4(...area) }, edge: { value: new THREE.Vector4(...edge) }, mid: { value: mid }, size: { value: half }, along: { value: along }, off: { value: off }, rise: { value: rise }, tall: { value: tall } }
  const shape = new THREE.InstancedBufferGeometry()
  shape.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3))
  shape.setIndex([0, 1, 2, 0, 2, 3])
  shape.setAttribute('layer', new THREE.InstancedBufferAttribute(Float32Array.from({ length: SLICES }, (_, i) => (i + 0.5) / SLICES), 1))
  const body = new THREE.Mesh(shape, new THREE.ShaderMaterial({ ...GLOW, uniforms, side: THREE.DoubleSide,
    vertexShader: /* glsl */`
    attribute float layer; uniform vec3 mid, size, along, off; varying vec3 p, dir; varying float gap;
    float reach(vec3 way) { return abs(way.x) * size.x + abs(dot(way, along)) * size.y + abs(dot(way, off)) * size.z; }
    void main() {
      mat3 back = transpose(mat3(modelMatrix));
      vec3 right = back * vec3(viewMatrix[0][0], viewMatrix[1][0], viewMatrix[2][0]);
      vec3 up = back * vec3(viewMatrix[0][1], viewMatrix[1][1], viewMatrix[2][1]);
      vec3 ahead = -back * vec3(viewMatrix[0][2], viewMatrix[1][2], viewMatrix[2][2]);
      float deep = reach(ahead);
      gap = 2. * deep / ${SLICES}.;
      p = mid + ahead * mix(deep, -deep, layer) + right * position.x * reach(right) + up * position.y * reach(up);
      dir = p - (inverse(modelMatrix) * vec4(cameraPosition, 1.)).xyz;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(p, 1.);
    }`,
    fragmentShader: /* glsl */`
    uniform sampler2D map; uniform float time, grow, rise, tall; uniform vec4 area, edge; varying vec3 p, dir; varying float gap;
    float n3(vec3 x) {
      vec3 i = floor(x), f = fract(x);
      f = f * f * (3. - 2. * f);
      vec2 two = texture2D(map, (i.xy + vec2(37., 17.) * i.z + f.xy + .5) / 256.).rg;
      return mix(two.x, two.y, f.z);
    }
    void main() {
      // mỗi điểm ảnh lệch một chút, để không lộ từng lát
      float grit = fract(sin(dot(floor(gl_FragCoord.xy), vec2(12.9898, 78.233))) * 43758.5453);
      vec3 at = p + normalize(dir) * (grit - .5) * gap * .5;
      float y = -at.z, h = at.y - max(0., y) * rise;
      if (h < 0. || h > tall) discard;
      float part = clamp((y - area.z) / (area.w - area.z), 0., 1.);
      float inside = min(min(at.x - mix(edge.x, edge.z, part), mix(edge.y, edge.w, part) - at.x), min(y - area.z, area.w - y));
      if (inside < 0.) discard;
      // chỗ này bốc cao, chỗ kia lụi xuống, đổi dần theo thời gian
      float fuel = n3(vec3(at.x * .85, time * .55, y * .85)) * .65 + n3(vec3(at.x * 2.1, time * .9 + 9., y * 2.1)) * .35;
      float top = tall * grow * (.34 + .66 * smoothstep(0., 1.2, inside)) * (.3 + 1.15 * fuel);
      float k = h / max(.05, top);
      vec3 q = vec3(at.x * 1.5, h * .95 - time * 2.6, y * 1.5);
      q.xz += (n3(q * .7 + 3.) - .5) * 1.5 * min(1., h);
      float n = n3(q) * .54 + n3(q * 2.1 + 5.) * .32 + n3(q * 3.9 + 11.) * .14;
      float body = 1. - k + (n - .5) * (1. + 1.7 * min(1.2, k));
      float d = smoothstep(.1, .62, body) * smoothstep(0., .22, inside + (n - .5) * .3) * smoothstep(1., .8, h / tall);
      // sát ghế thì lửa thưa hơn, để còn thấy ghế đang cháy
      d *= .5 + .5 * smoothstep(0., .4, h);
      if (d < .004) discard;
      float hot = clamp(body * .82 + (n - .42) * .9 - k * .18, 0., 1.);
      vec3 c = mix(vec3(.3, .035, .01), vec3(.88, .2, .02), smoothstep(.08, .36, hot));
      c = mix(c, vec3(1., .5, .07), smoothstep(.34, .6, hot));
      c = mix(c, vec3(1., .85, .42), smoothstep(.6, .92, hot));
      float a = 1. - exp(-d * gap * (2.4 + 4.6 * hot));
      gl_FragColor = vec4(c * a * 1.12, a * (.72 + .28 * (1. - hot)));
    }` }))
  body.frustumCulled = false
  body.raycast = () => {} // bấm xuyên qua, trúng khán đài phía sau
  body.renderOrder = 4
  return { body, tick(time, age) {
    uniforms.time.value = time
    uniforms.grow.value = 1 - (1 - Math.min(1, age / 1.1)) ** 3
  } }
}

/** Tàn lửa bay lên rồi tắt. */
export function embers(list: { at: number[]; size: number[]; seed: number }[], rise: number): Effect {
  const uniforms = { time: { value: 0 }, age: { value: 99 }, rise: { value: rise } }
  const body = cards(list, /* glsl */`
    attribute vec3 at; attribute vec2 size; attribute float seed; uniform float time, age, rise; varying vec2 v; varying float left;
    void main() {
      float life = fract(time * (.22 + .2 * seed) + seed * 17.);
      left = (1. - life) * step(.5, age);
      v = vec2(position.x, position.y * 2. - 1.);
      vec4 mid = modelMatrix * vec4(at, 1.);
      mid.xyz += vec3(sin(life * 9. + seed * 40.) * .35 + life * life * rise * .2, life * rise, cos(life * 7. + seed * 23.) * .35);
      vec4 eye = viewMatrix * mid;
      eye.xy += v * size.x;
      gl_Position = projectionMatrix * eye;
    }`, /* glsl */`
    varying vec2 v; varying float left;
    void main() {
      float a = smoothstep(1., .2, length(v)) * smoothstep(0., .35, left);
      gl_FragColor = vec4(mix(vec3(1., .28, .04), vec3(1., .82, .4), left) * a, a * .2);
    }`, uniforms)
  body.renderOrder = 6
  return { body, tick(time, age) {
    uniforms.time.value = time
    uniforms.age.value = age
  } }
}

/** Khói bốc thành cột rồi tan, hoặc bụi tung một lần (once). rise: bay cao bao nhiêu mét. */
export function puffs(list: { at: number[]; size: number[]; seed: number }[], { rise, low, high, thick, once = 0, lit = '#000' }: { rise: number; low: string; high: string; thick: number; once?: number; lit?: string }): Effect {
  const uniforms = { time: { value: 0 }, age: { value: 99 }, rise: { value: rise }, thick: { value: thick }, once: { value: once }, lit: { value: new THREE.Color(lit).convertLinearToSRGB() }, low: { value: new THREE.Color(low).convertLinearToSRGB() }, high: { value: new THREE.Color(high).convertLinearToSRGB() } }
  const body = cards(list, /* glsl */`
    attribute vec3 at; attribute vec2 size; attribute float seed; uniform float time, age, rise, once; varying vec2 v; varying float s, life, born;
    void main() {
      v = vec2(position.x, position.y * 2. - 1.); s = seed;
      float turn = time * (.13 + .05 * seed) + seed * 7.;
      life = once > 0. ? clamp(age / once - seed * .12, 0., 1.) : fract(turn);
      // vòng nào bắt đầu trước lúc sự cố xảy ra thì chưa có khói
      born = once > 0. ? step(.001, life) : smoothstep(0., .4, age - life / (.13 + .05 * seed) + .4);
      vec4 mid = modelMatrix * vec4(at, 1.);
      float go = once > 0. ? 1. - pow(1. - life, 3.) : life;
      float way = seed * 40.;
      mid.xyz += vec3(cos(way) * go * size.y + go * go * rise * .16, go * rise, sin(way) * go * size.y);
      vec4 eye = viewMatrix * mid;
      eye.xy += v * size.x * (.55 + 1.75 * go);
      gl_Position = projectionMatrix * eye;
    }`, /* glsl */`
    uniform float time, thick; uniform vec3 low, high, lit; varying vec2 v; varying float s, life, born; ${NOISE}
    void main() {
      vec2 q = v * 1.7 + s * 19. + vec2(0., -time * .14);
      float n = fbm(q);
      float r = length(v), a = smoothstep(1., .25, r + (n - .5) * 1.25) * smoothstep(1., .72, r) * thick * born; // mép tấm luôn trong suốt, lại gần không lộ khung vuông
      a *= smoothstep(0., .1, life) * pow(1. - life, 1.2);
      // cuộn khói có khối: phía hướng nắng sáng hơn, phía khuất tối hơn
      float lump = clamp((n - fbm(q + vec2(-.22, .34))) * 2.2 + v.y * .16, -.35, .35);
      vec3 c = mix(low, high, clamp(life * 1.35 + (n - .5) * .4, 0., 1.)) * (1. + lump);
      c += lit * smoothstep(.2, 0., life) * (.6 + .4 * n); // chân cột hắt màu lửa
      gl_FragColor = vec4(c * a, a);
    }`, uniforms)
  body.renderOrder = 5
  return { body, tick(time, age) {
    uniforms.time.value = time
    uniforms.age.value = age
    body.visible = !once || age < once * 1.2
  } }
}

/** Lớp khói phủ quanh vùng cháy đúng bán kính người dùng nhập.
 * Càng nhìn xuyên qua nhiều mét khói thì càng đục, theo 1 - exp(-K·L), K là độ dày khói (1/m); vẽ nhạt đi để còn thấy người bên trong.
 * area: [trái, phải, dưới, trên] của vùng cháy. room: khung của khán đài, khói không vẽ ra ngoài. rise: mét cao lên ở mỗi mét đi vào. */
export function haze(area: number[], reach: number, thick: number, room: number[], rise: number): Effect {
  const tall = 2.6
  const [l, r] = [Math.max(room[0], area[0] - reach), Math.min(room[2], area[1] + reach)]
  const [b, t] = [Math.max(room[1], area[2] - reach), Math.min(room[3], area[3] + reach)]
  const floors = [b, t].map((y) => Math.max(0, y) * rise)
  const [down, up] = [Math.min(...floors), Math.max(...floors) + tall]
  const uniforms = { time: { value: 0 }, show: { value: 1 }, area: { value: new THREE.Vector4(...area) }, reach: { value: reach }, thick: { value: thick }, rise: { value: rise }, tall: { value: tall } }
  const body = new THREE.Mesh(new THREE.BoxGeometry(r - l, up - down, t - b).translate((l + r) / 2, (down + up) / 2, -(b + t) / 2), new THREE.ShaderMaterial({ ...GLOW, uniforms, side: THREE.BackSide, depthTest: false,
    vertexShader: /* glsl */`varying vec3 spot, eye; void main() { spot = position; eye = (inverse(modelMatrix) * vec4(cameraPosition, 1.)).xyz; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`,
    fragmentShader: /* glsl */`
    uniform float time, show, reach, thick, rise, tall; uniform vec4 area; varying vec3 spot, eye; ${NOISE}
    const vec3 LO = vec3(${[l, down, -t].map((n) => n.toFixed(3)).join()}), HI = vec3(${[r, up, -b].map((n) => n.toFixed(3)).join()});
    void main() {
      vec3 dir = normalize(spot - eye), far = (HI - eye) / dir, near = (LO - eye) / dir, first = min(far, near);
      float from = max(0., max(first.x, max(first.y, first.z))), to = length(spot - eye), piece = (to - from) / 20., seen = 0.;
      for (int i = 0; i < 20; i++) {
        vec3 p = eye + dir * (from + (float(i) + .5) * piece);
        float up = p.y - max(0., -p.z) * rise;
        if (up < 0.) break;
        vec2 out_ = max(vec2(area.x - p.x, area.z + p.z), vec2(p.x - area.y, -p.z - area.w));
        float gone = length(max(out_, 0.));
        float in_ = smoothstep(reach, reach - .35, gone) * smoothstep(tall, tall * .55, up);
        seen += in_ * piece * (.7 + .6 * noise(p.xz * .5 + vec2(time * .12, p.y * .6)));
      }
      float a = .72 * (1. - exp(-thick * seen * .6)) * show;
      gl_FragColor = vec4(vec3(.36, .37, .38) * a, a);
    }` }))
  body.raycast = () => {}
  body.renderOrder = 3
  return { body, tick(time, age) {
    uniforms.time.value = time
    uniforms.show.value = Math.min(1, age / 1.2)
  } }
}

/** Mặt bậc cháy sém, kẽ nứt còn hồng. treads: từng dải mặt bậc nằm trong vùng cháy [trái, phải, dưới, trên, cao độ]. */
export function scorch(treads: number[][]): Effect {
  const uniforms = { time: { value: 0 }, show: { value: 1 } }
  const parts = treads.map(([l, r, b, t, up]) => new THREE.PlaneGeometry(r - l, t - b).rotateX(-Math.PI / 2).translate((l + r) / 2, up + 0.05, -(b + t) / 2))
  const [l, r, b, t] = [Math.min(...treads.map((p) => p[0])), Math.max(...treads.map((p) => p[1])), Math.min(...treads.map((p) => p[2])), Math.max(...treads.map((p) => p[3]))]
  const body = new THREE.Mesh(mergeGeometries(parts), new THREE.ShaderMaterial({ ...GLOW, uniforms,
    vertexShader: 'varying vec3 p; void main() { p = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragmentShader: /* glsl */`
    uniform float time, show; varying vec3 p; ${NOISE}
    void main() {
      vec2 q = vec2(p.x, -p.z);
      vec2 in_ = min(q - vec2(${l.toFixed(3)}, ${b.toFixed(3)}), vec2(${r.toFixed(3)}, ${t.toFixed(3)}) - q);
      float n = fbm(q * 2.4), a = smoothstep(0., .45, min(in_.x, in_.y) + (n - .5) * .5) * .88 * show;
      float crack = smoothstep(.06, 0., abs(fbm(q * 3.1 + 4.) - .5)) * (.55 + .45 * noise(q * 1.5 + time * .7));
      vec3 c = mix(vec3(.09, .075, .07), vec3(.2, .17, .15), n) + vec3(1., .33, .05) * crack * .9;
      gl_FragColor = vec4(c * a, a);
    }` }))
  body.renderOrder = 1
  body.raycast = () => {}
  return { body, tick(time, age) {
    uniforms.time.value = time
    uniforms.show.value = Math.min(1, age / 1.5)
  } }
}

/** Dải viền nằm theo mặt sàn, chỉ đúng ranh giới mô hình dùng. dashed: chưa xảy ra. */
export function outline(ring: [number, number][], height: (x: number, y: number) => number, color: THREE.Color, { wide = 0.12, dashed = false, alpha = 0.95 } = {}) {
  const at: number[] = []
  const put = (x: number, y: number) => new THREE.Vector3(x, height(x, y) + 0.16, -y)
  ring.forEach(([x, y], i) => {
    const [x1, y1] = ring[(i + 1) % ring.length]
    const long = Math.hypot(x1 - x, y1 - y)
    if (long < 0.001) return
    const [dx, dy] = [(x1 - x) / long, (y1 - y) / long]
    const n = Math.max(1, Math.round(long / 0.35))
    for (let k = 0; k < n; k++) {
      if (dashed && k % 2) continue
      const [a, b] = [(k / n) * long - wide / 2, ((k + 1) / n) * long + (dashed ? 0 : wide / 2)]
      const [p, q, r, s] = [[a, 1], [b, 1], [b, -1], [a, -1]].map(([along, side]) => put(x + dx * along - dy * side * wide / 2, y + dy * along + dx * side * wide / 2))
      at.push(...p.toArray(), ...q.toArray(), ...r.toArray(), ...p.toArray(), ...r.toArray(), ...s.toArray())
    }
  })
  const shape = new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(at, 3))
  const line = new THREE.Mesh(shape, new THREE.MeshBasicMaterial({ color, side: THREE.DoubleSide, transparent: true, opacity: alpha, depthTest: false, depthWrite: false }))
  line.renderOrder = 2
  return line
}

/** Tôn sóng bị cong, dài w, rộng d. */
function sheet(w: number, d: number, bend: number) {
  const shape = new THREE.PlaneGeometry(w, d, Math.max(12, Math.round(w / 0.035)), 8).rotateX(-Math.PI / 2)
  const p = shape.attributes.position
  for (let i = 0; i < p.count; i++) {
    const [x, z] = [p.getX(i) / w, p.getZ(i) / d]
    p.setY(i, Math.sin((p.getX(i) / 0.14) * Math.PI) * 0.022 + bend * (x * x * 0.9 + x * z * 0.8) + bend * 0.35 * Math.sin(z * 5))
  }
  shape.computeVertexNormals()
  return shape
}

/** Đoạn dàn thép ba thanh có thanh giằng, dài long, nằm dọc trục z. */
function truss(long: number, wide: number) {
  const bar = (a: THREE.Vector3, b: THREE.Vector3, thick: number) => {
    const way = b.clone().sub(a)
    return new THREE.CylinderGeometry(thick, thick, way.length(), 6).applyQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), way.clone().normalize())).translate(...a.clone().add(b).multiplyScalar(0.5).toArray())
  }
  const rails = [[-wide / 2, 0], [wide / 2, 0], [0, wide * 0.8]]
  const spot = (rail: number, z: number) => new THREE.Vector3(rails[rail][0], rails[rail][1], z)
  const n = Math.max(2, Math.round(long / (wide * 1.1)))
  const parts = rails.map((_, k) => bar(spot(k, -long / 2), spot(k, long / 2), 0.05))
  for (let i = 0; i < n; i++) {
    const [a, b] = [(i / n - 0.5) * long, ((i + 1) / n - 0.5) * long]
    for (const [p, q] of [[0, 1], [1, 2], [2, 0]]) parts.push(bar(spot(p, i % 2 ? b : a), spot(q, i % 2 ? a : b), 0.026))
  }
  return mergeGeometries(parts)
}

/** Đống đổ: dàn thép, tôn mái, đèn pha, vụn bê tông, nằm gọn trong vùng bị chặn.
 * span: mép trái, mép phải của vùng ở tung độ y, trống nếu y nằm ngoài. low, high: đầu và cuối vùng. */
export function rubble(low: number, high: number, span: (y: number) => [number, number] | undefined, height: (x: number, y: number) => number, seed: number): Effect {
  const roll = dice(seed)
  const body = new THREE.Group()
  const long = high - low
  const waves = [0, 1, 2].map(() => new THREE.Group()) // rơi trước, rơi giữa, rơi sau
  body.add(...waves)
  const steel = new THREE.MeshStandardMaterial({ color: '#f2f4f2', roughness: 0.4, emissive: '#8fa0a6', emissiveIntensity: 0.22 })
  const roof = new THREE.MeshStandardMaterial({ color: '#6d9cc4', roughness: 0.42, emissive: '#28475f', emissiveIntensity: 0.35, side: THREE.DoubleSide })
  const rust = new THREE.MeshStandardMaterial({ color: '#a4532f', roughness: 0.7 })
  /** Đống đổ cao nhất ở giữa, thoải dần ra hai đầu */
  const heap = (y: number) => 0.42 * Math.sin(Math.PI * Math.min(1, Math.max(0, (y - low) / long))) ** 0.7
  const add = (wave: number, mesh: THREE.Mesh, x: number, y: number, up: number, [rx, ry, rz]: number[]) => {
    const lean = Math.atan2(height(x, y + 0.3) - height(x, y - 0.3), 0.6)
    mesh.position.set(x, height(x, y) + up, -y)
    mesh.rotation.set(lean + rx, ry, rz, 'YXZ')
    mesh.castShadow = mesh.receiveShadow = true
    waves[wave].add(mesh)
  }
  // vụn bê tông và thạch cao rải khắp vùng, dày ở giữa
  const count = Math.min(320, Math.round(long * 80))
  const stone = new THREE.IcosahedronGeometry(1, 0)
  const bits = new THREE.InstancedMesh(stone, new THREE.MeshStandardMaterial({ roughness: 0.95, flatShading: true }), count)
  const [at, tone] = [new THREE.Object3D(), new THREE.Color()]
  for (let i = 0; i < count; i++) {
    const y = low + roll() * long
    const side = span(y) ?? span((low + high) / 2) ?? [0, 0]
    const size = 0.05 + 0.2 * roll() ** 2.4
    const x = side[0] + size + roll() * Math.max(0, side[1] - side[0] - 2 * size)
    at.position.set(x, height(x, y) + size * 0.5 + heap(y) * roll(), -y)
    at.rotation.set(roll() * 6, roll() * 6, roll() * 6)
    at.scale.set(size * (0.8 + roll() * 0.7), size * (0.5 + roll() * 0.5), size)
    at.updateMatrix()
    bits.setMatrixAt(i, at.matrix)
    bits.setColorAt(i, tone.set(['#b9bbb5', '#9da19c', '#d0cfc6', '#7b807d', '#a48a74'][Math.floor(roll() * 5)]))
  }
  bits.castShadow = bits.receiveShadow = true
  bits.frustumCulled = false
  waves[2].add(bits)
  const n = Math.max(1, Math.round(long / 0.95))
  for (let i = 0; i < n; i++) {
    const y = low + ((i + 0.5) / n) * long
    const side = span(y)
    if (!side) continue
    const wide = side[1] - side[0]
    const [w, d] = [wide * 0.92, Math.min(1.15, (long / n) * 1.05)]
    add(i % 2, new THREE.Mesh(sheet(w, d, 0.3 + 0.3 * roll()), roof), (side[0] + side[1]) / 2, y, 0.3 + heap(y) * 0.8, [(roll() - 0.5) * 0.8, (roll() - 0.5) * 0.7, (roll() - 0.5) * 0.7])
  }
  const mid = (low + high) / 2
  const side = span(mid) ?? span(low + 0.01) ?? span(high - 0.01)
  if (side) {
    const wide = side[1] - side[0]
    const girth = Math.min(0.58, wide * 0.5)
    const along = long >= wide
    const reach = (along ? long : wide) * 0.94
    add(1, new THREE.Mesh(truss(reach, girth), steel), (side[0] + side[1]) / 2, mid, 0.72, [0.2, along ? Math.atan2(wide - girth, long) * 0.7 : Math.PI / 2 - 0.1, 0.5])
    for (let i = 0; i < Math.max(2, Math.round(long / 0.8)); i++) {
      const pipe = new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.045, Math.min(1.9, wide * 1.05), 8).rotateZ(Math.PI / 2), i % 2 ? steel : rust)
      add(0, pipe, (side[0] + side[1]) / 2, low + long * (0.15 + 0.7 * roll()), 0.62, [0, (roll() - 0.5) * 0.9, (roll() - 0.5) * 0.35])
    }
    // đèn pha treo rơi theo mái
    const lamp = new THREE.Group()
    lamp.add(new THREE.Mesh(new THREE.BoxGeometry(0.44, 0.34, 0.16), new THREE.MeshStandardMaterial({ color: '#30383a', roughness: 0.5 })),
      new THREE.Mesh(new THREE.PlaneGeometry(0.37, 0.27).translate(0, 0, 0.082), new THREE.MeshStandardMaterial({ color: '#dfe9ec', roughness: 0.15 })))
    const y = low + long * 0.72
    lamp.position.set(side[0] + wide * 0.32, height(side[0], y) + 0.78, -y)
    lamp.rotation.set(-0.85, 0.5, 0.35)
    lamp.children.forEach((m) => { m.castShadow = true })
    waves[2].add(lamp)
  }
  body.add(hatch(low, high, span, height))
  const dusty = Array.from({ length: 16 }, () => {
    const y = low + roll() * long
    const s = span(y) ?? [0, 0]
    return { at: [(s[0] + s[1]) / 2, height(s[0], y) + 0.3, -y], size: [0.7 + 0.5 * roll(), 0.9 + roll()], seed: roll() }
  })
  const dust = puffs(dusty, { rise: 1.5, low: '#c9c3b8', high: '#e4e1da', thick: 0.6, once: 1.9 })
  body.add(dust.body)
  return { body, tick(time, age) {
    waves.forEach((w, i) => {
      const part = Math.min(1, Math.max(0, age - i * 0.07) / FALL)
      w.position.y = 8 * (1 - part * part) // rơi nhanh dần như vật thật
    })
    dust.tick!(time, age - FALL)
    dust.body.visible &&= age >= FALL
  } }
}
/** Gạch chéo đỏ trắng trên mặt bậc, phủ đúng vùng bị chặn, để nhìn từ xa vẫn thấy chỗ không đi được. */
function hatch(low: number, high: number, span: (y: number) => [number, number] | undefined, height: (x: number, y: number) => number) {
  const at: number[] = []
  const n = Math.max(2, Math.round((high - low) / 0.2))
  for (let i = 0; i < n; i++) {
    const [a, b] = [low + ((high - low) * i) / n, low + ((high - low) * (i + 1)) / n]
    const side = span((a + b) / 2)
    if (!side) continue
    const [l, r] = side
    const [p, q] = [height(l, a) + 0.13, height(l, b) + 0.13]
    for (const [x, u, z] of [[l, p, a], [r, p, a], [r, q, b], [l, p, a], [r, q, b], [l, q, b]]) at.push(x, u, -z)
  }
  const mesh = new THREE.Mesh(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(at, 3)), new THREE.ShaderMaterial({ transparent: true, depthWrite: false, side: THREE.DoubleSide,
    vertexShader: 'varying vec3 p; void main() { p = position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
    fragmentShader: 'varying vec3 p; void main() { float s = smoothstep(.46, .54, abs(fract((p.x - p.z) * 1.45) * 2. - 1.)); gl_FragColor = vec4(mix(vec3(.84, .2, .16), vec3(.97), s), .82); }' }))
  mesh.renderOrder = 1
  mesh.raycast = () => {}
  return mesh
}
/** Giây rơi từ mái xuống trên màn hình. */
const FALL = 0.55
/** Từ lúc rơi tới lúc mọi mảnh nằm yên, để biết khi nào thôi tính lại bóng đổ. */
export const SETTLED = FALL + 0.25
