/** Thiết bị trên khán đài: camera đếm người ở miệng hầm, camera bao quát, đèn LED chỉ đường.
 * Vị trí, hướng, vùng nhìn và trạng thái lấy từ mô phỏng; hình thân máy chỉ để nhận ra thiết bị.
 * Nhận: danh sách thiết bị, mặt sàn. Trả: vật thể 3D, hàm ghi số và hàm cho nó chuyển động. */
import * as THREE from 'three'
import { vi } from './api'
import type { Lamp, Layout, NamedCamera } from './api'
import { GLOW } from './effects3d'
import type { Tick } from './effects3d'
import { exitColor } from './scale'
import { Label } from './labels3d'
import { css } from './scene3d'
import type { Height } from './scene3d'

const shell = () => new THREE.MeshStandardMaterial({ color: '#f1f4f3', roughness: 0.4 })
const glass = () => new THREE.MeshStandardMaterial({ color: '#141d1a', roughness: 0.2 })
function put(to: THREE.Object3D, shape: THREE.BufferGeometry, paint: THREE.Material, x: number, y: number, z: number) {
  const mesh = new THREE.Mesh(shape, paint)
  mesh.position.set(x, y, z)
  mesh.castShadow = true
  to.add(mesh)
  return mesh
}
/** Tấm bo góc, dày deep, mặt trước ở +z. */
function plate(w: number, h: number, round: number, deep: number) {
  const s = new THREE.Shape()
  const [x, y] = [w / 2, h / 2]
  s.moveTo(-x + round, -y).lineTo(x - round, -y).quadraticCurveTo(x, -y, x, -y + round).lineTo(x, y - round).quadraticCurveTo(x, y, x - round, y)
    .lineTo(-x + round, y).quadraticCurveTo(-x, y, -x, y - round).lineTo(-x, -y + round).quadraticCurveTo(-x, -y, -x + round, -y)
  return new THREE.ExtrudeGeometry(s, { depth: deep, bevelEnabled: false, curveSegments: 5 })
}

/** Camera đếm: treo trên khung ngang miệng hầm, cố định, nhìn thẳng xuống vạch đếm. Thân máy vẽ to hơn thật để từ xa còn nhận ra.
 * write: số cộng dồn của từng lối, bỏ trống thì chỉ ghi tên máy. */
export function counters(cameras: NamedCamera[], height: Height, layout: Layout) {
  const group = new THREE.Group()
  const blue = css('--e1')
  const steel = new THREE.MeshStandardMaterial({ color: '#c3ccd0', roughness: 0.4, metalness: 0.25 })
  const housing = new THREE.MeshStandardMaterial({ color: '#1c2a31', roughness: 0.42 })
  const lens = new THREE.MeshBasicMaterial({ color: '#7fb0ff', toneMapped: false })
  const made = cameras.map((c) => {
    const [x, y] = c.at
    const wide = (c.width ?? 2 * c.reach) / cameras.filter((o) => o.door === c.door).length
    const floor = height(x, y)
    const gate = new THREE.Group()
    gate.position.set(x, floor, -y)
    const top = c.height + 0.32
    for (const side of [-1, 1]) {
      put(gate, new THREE.BoxGeometry(0.1, top, 0.1), steel, side * (wide / 2 + 0.05), top / 2, 0)
      put(gate, new THREE.BoxGeometry(0.24, 0.04, 0.24), steel, side * (wide / 2 + 0.05), 0.02, 0)
    }
    put(gate, new THREE.BoxGeometry(wide + 0.2, 0.13, 0.13), steel, 0, top, 0)
    // thân máy hai ống kính, loại đếm người nhìn xuống
    put(gate, new THREE.CylinderGeometry(0.07, 0.07, 0.14, 10), housing, 0, top - 0.12, 0)
    put(gate, plate(1.02, 0.5, 0.2, 0.24).rotateX(-Math.PI / 2), housing, 0, c.height - 0.08, 0)
    for (const side of [-1, 1]) {
      put(gate, new THREE.CylinderGeometry(0.13, 0.15, 0.1, 20), glass(), side * 0.27, c.height - 0.13, 0)
      put(gate, new THREE.TorusGeometry(0.135, 0.022, 8, 24).rotateX(Math.PI / 2), lens, side * 0.27, c.height - 0.17, 0).castShadow = false
      put(gate, new THREE.CircleGeometry(0.075, 20).rotateX(-Math.PI / 2), lens, side * 0.27, c.height + 0.165, 0).castShadow = false
    }
    // vùng đếm trên sàn, vạch đếm ở giữa, chùm nhìn từ ống kính xuống
    const deep = Math.min(2 * c.reach, 2.2)
    const see = (opacity: number) => new THREE.MeshBasicMaterial({ color: blue, transparent: true, opacity, side: THREE.DoubleSide, depthWrite: false, toneMapped: false })
    const zone = new THREE.Mesh(new THREE.PlaneGeometry(wide, deep).rotateX(-Math.PI / 2), see(0.2))
    zone.position.y = 0.07
    const line = new THREE.Mesh(new THREE.BoxGeometry(wide, 0.05, 0.14), new THREE.MeshBasicMaterial({ color: '#fff', toneMapped: false }))
    line.position.y = 0.1
    const sweep = new THREE.Mesh(new THREE.PlaneGeometry(wide, 0.34).rotateX(-Math.PI / 2), see(0.4))
    sweep.position.y = 0.09
    const from = new THREE.Vector3(0, c.height - 0.16, 0)
    const feet = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]) => new THREE.Vector3((a * wide) / 2, 0.08, (b * deep) / 2))
    const beam = new THREE.BufferGeometry().setFromPoints(feet.flatMap((p, i) => [from, p, feet[(i + 1) % 4]]))
    beam.setAttribute('color', new THREE.Float32BufferAttribute(feet.flatMap(() => [1, 1, 1, 1, 1, 1, 1, 0.2, 1, 1, 1, 0.2]), 4))
    const cone = new THREE.Mesh(beam, new THREE.MeshBasicMaterial({ color: '#4f8bff', vertexColors: true, transparent: true, opacity: 0.22, side: THREE.DoubleSide, depthWrite: false, toneMapped: false }))
    const edges = new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(feet.flatMap((p, i) => [from, p, p, feet[(i + 1) % 4]])), new THREE.LineBasicMaterial({ color: '#4f8bff', transparent: true, opacity: 0.75, toneMapped: false }))
    gate.add(zone, sweep, line, cone, edges)
    const text = new Label(`#${blue.getHexString()}`, 'eye', 2)
    // nhãn nằm ngay trên thân máy; cầu thang giữa hàng ghế thì nổi lên trên miệng thang
    text.position.set(0, layout.wells.length ? 4.9 : top + 0.75, 0)
    text.write('', c.name)
    gate.add(text)
    group.add(gate)
    return { c, zone, line, sweep, deep, text, count: -1, flash: 0 }
  })
  let time = 0
  return { group, write(seen?: Record<string, number>) {
    for (const m of made) {
      const n = seen?.[m.c.door ?? '']
      // một lối có nhiều máy thì số là của cả lối, ghi ở máy đầu
      const mine = n != null && !/\.(?!1$)\d+$/.test(m.c.id)
      m.text.write(mine ? m.c.name : '', mine ? vi(n) : m.c.name)
      m.text.more = mine ? `${m.c.name}: ${vi(n)} người đã qua lối ${m.c.door}` : `${m.c.name}, đếm người ra lối ${m.c.door}`
      if (n != null && n > m.count && m.count >= 0) m.flash = time
      m.count = n ?? -1
    }
  }, tick: ((now) => {
    time = now
    for (const m of made) {
      // số vừa nhảy thì vùng đếm sáng lên rồi dịu xuống
      const part = m.flash ? Math.max(0, 1 - (now - m.flash) / 0.7) : 0
      m.zone.material.opacity = 0.2 + 0.36 * part
      m.line.material.color.set('#fff').lerp(blue, part)
      const way = (now * 0.35) % 1
      m.sweep.position.z = (way - 0.5) * m.deep * 0.84
      m.sweep.material.opacity = 0.42 * Math.sin(way * Math.PI)
    }
  }) as Tick }
}

/** Camera bao quát: loại vòm trên cột, cố định, hướng theo hồ sơ, vùng thấy trải trên mặt bậc, nhạt dần ra xa. */
export function watchers(cameras: NamedCamera[], angle: number, height: Height, bounds: Layout['bounds']) {
  const group = new THREE.Group()
  const blue = css('--e1')
  const [left, , right, top] = bounds
  for (const c of cameras) {
    const [x, y] = c.at
    const tall = Math.max(0.5, c.height - height(x, y))
    const pole = new THREE.Group()
    pole.position.set(x, c.height, -y)
    put(pole, new THREE.CylinderGeometry(0.05, 0.07, tall, 10), shell(), 0, -tall / 2, 0)
    put(pole, new THREE.CylinderGeometry(0.2, 0.22, 0.06, 16), shell(), 0, -tall + 0.03, 0)
    const head = new THREE.Group()
    put(head, new THREE.CylinderGeometry(0.27, 0.3, 0.16, 20), shell(), 0, 0.02, 0)
    put(head, new THREE.SphereGeometry(0.24, 20, 10, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2), glass(), 0, -0.06, 0)
    put(head, new THREE.CylinderGeometry(0.07, 0.07, 0.05, 14).rotateX(Math.PI / 2.6), shell(), 0, -0.17, 0.17)
    head.rotation.y = Math.PI / 2 + ((c.heading ?? 0) * Math.PI) / 180
    head.scale.setScalar(1.5) // to hơn thật một chút, để từ xa còn nhận ra
    pole.add(head)
    const text = new Label(`#${blue.getHexString()}`, 'solid', 4).write(c.name)
    text.position.set(0, 1, 0)
    pole.add(text)
    const [from, turn] = c.heading == null ? [0, 360] : [c.heading - angle / 2, angle]
    const [points, fades] = [[new THREE.Vector3(x, height(x, y) + 0.14, -y)], [1]]
    const n = 32
    for (let i = 0; i <= n; i++) {
      const a = ((from + (turn * i) / n) * Math.PI) / 180
      const px = Math.min(right, Math.max(left, x + Math.cos(a) * c.reach))
      const py = Math.min(top, y + Math.sin(a) * c.reach)
      points.push(new THREE.Vector3(px, height(px, py) + 0.14, -py))
      fades.push(0.25)
    }
    const fan = new THREE.BufferGeometry().setFromPoints(points)
    fan.setIndex(Array.from({ length: n }, (_, i) => [0, i + 1, i + 2]).flat())
    fan.setAttribute('color', new THREE.Float32BufferAttribute(fades.flatMap((f) => [1, 1, 1, f]), 4))
    const eye = new THREE.Vector3(x, c.height, -y)
    const thin = (opacity: number) => new THREE.LineBasicMaterial({ color: blue, transparent: true, opacity })
    group.add(pole, new THREE.Mesh(fan, new THREE.MeshBasicMaterial({ color: blue, vertexColors: true, transparent: true, opacity: 0.2, side: THREE.DoubleSide, depthWrite: false })),
      new THREE.Line(new THREE.BufferGeometry().setFromPoints([...points, points[0]]), thin(0.45)),
      new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints([eye, points[1], eye, points[n + 1]]), thin(0.35)))
  }
  return group
}

/** Giữ hướng cũ, chờ người trực xác nhận, đã đổi hướng. */
export type LedPhase = 'before' | 'fallen' | 'lit'

/** Đèn LED chỉ đường: hai dải sáng chạy dọc mép lối bậc, mũi tên sáng trên mặt bậc và biển nhỏ ở đúng chỗ từng đèn. Màu theo lối đang chỉ tới.
 * Phía bị chặn: chưa có hướng mới, hoặc không có đường vòng, thì tắt. */
export function guides(lamps: Lamp[], phase: LedPhase, height: Height, layout: Layout) {
  const group = new THREE.Group()
  const rows = layout.seats.map((p) => p[1])
  const top = rows.reduce((a, b) => Math.max(a, b), 0) + 0.4
  const states = lamps.map((lamp) => {
    const to = phase === 'lit' ? lamp.to : lamp.aisle
    const turned = phase === 'lit' && String(lamp.to) !== String(lamp.aisle)
    const off = lamp.shut && !turned && phase !== 'before'
    // sang lối khác thì chỉ dọc hàng ghế, không thì chỉ xuống lối ra
    const way = lamp.dir && (turned || phase === 'lit' || !lamp.shut) ? new THREE.Vector3(lamp.dir[0], 0, -lamp.dir[1])
      : !turned ? new THREE.Vector3(0, 0, 1) : new THREE.Vector3(+to > +lamp.aisle ? 1 : -1, 0, 0)
    return { lamp, turned, off, way, color: css(exitColor(String(to))) }
  })
  /** 0 tắt, 1 giữ hướng, 2 vừa đổi hướng */
  const power = (s: (typeof states)[number]) => (s.off ? 0 : s.turned ? 2 : 1)

  // dải sáng: mỗi đèn lo đoạn từ hàng của nó tới đèn kế tiếp cùng bên
  const strips: { at: number[]; color: number[]; along: number[]; flow: number[]; across: number[] } = { at: [], color: [], along: [], flow: [], across: [] }
  const marks: { x: number; y: number; s: (typeof states)[number] }[] = []
  for (const s of states) {
    if (s.lamp.side === 'ham') continue
    const [x, y] = s.lamp.at
    const next = states.filter((o) => o.lamp.aisle === s.lamp.aisle && o.lamp.side === s.lamp.side && o.lamp.at[0] === x && o.lamp.at[1] > y + 0.1).map((o) => o.lamp.at[1])
    const far = next.length ? Math.min(...next) : Math.min(top, y + 3.2)
    // bên kia lối đi: để biết phía nào là lòng lối, và mũi tên nằm giữa hai dải
    const pair = states.find((o) => o.lamp.side !== s.lamp.side && o.lamp.side !== 'ham' && Math.abs(o.lamp.at[1] - y) < 0.1 && Math.abs(o.lamp.at[0] - x) < 1.6)
    const inner = pair ? Math.sign(pair.lamp.at[0] - x) : s.lamp.side === 'trai' ? 1 : -1
    if (s.lamp.side === 'trai') for (let v = y; v < far - 0.2; v += 0.8) marks.push({ x: pair ? (x + pair.lamp.at[0]) / 2 : x + 0.5, y: v, s })
    const n = Math.max(1, Math.round((far - y) / 0.4))
    const flow = s.off ? 0 : s.turned ? 2 : s.way.z >= 0 ? 1 : -1
    // [mép ngoài, mép trong, cao mép ngoài, cao mép trong, độ loang]: mặt trên của nẹp, mặt trong của nẹp, vệt sáng hắt xuống bậc
    for (const [a0, a1, h0, h1, soft] of [[-0.06, 0.05, 0.26, 0.26, 0], [0.05, 0.05, 0.26, 0.04, 0], [0.05, 0.56, 0.14, 0.12, 1]]) for (let i = 0; i < n; i++) {
      const [a, b] = [y - 0.4 + ((far - y) * i) / n, y - 0.4 + ((far - y) * (i + 1)) / n]
      const [p, q] = [a, b].map((v) => height(x, Math.max(0, v)))
      const quad = [[x + inner * a0, p + h0, -a, a, 0], [x + inner * a1, p + h1, -a, a, 1], [x + inner * a1, q + h1, -b, b, 1], [x + inner * a0, q + h0, -b, b, 0]]
      for (const k of [0, 1, 2, 0, 2, 3]) {
        strips.at.push(...quad[k].slice(0, 3))
        strips.color.push(s.color.r, s.color.g, s.color.b)
        strips.along.push(quad[k][3])
        strips.flow.push(flow)
        strips.across.push(soft ? quad[k][4] : -1)
      }
    }
  }
  const time = { value: 0 }
  // đèn giữ hướng: vệt sáng chạy về phía lối ra. Đã đổi hướng: cả dải sáng đều. Tắt: xám tối.
  if (strips.at.length) {
    const shape = new THREE.BufferGeometry()
    for (const [name, size] of [['at', 3], ['color', 3], ['along', 1], ['flow', 1], ['across', 1]] as const) shape.setAttribute(name === 'at' ? 'position' : name, new THREE.Float32BufferAttribute(strips[name], size))
    const mesh = new THREE.Mesh(shape, new THREE.ShaderMaterial({ ...GLOW, side: THREE.DoubleSide, uniforms: { time },
      vertexShader: 'attribute vec3 color; attribute float along, flow, across; varying vec3 c; varying float a, f, w; void main() { c = pow(color, vec3(1. / 2.2)); a = along; f = flow; w = across; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }',
      fragmentShader: /* glsl */`uniform float time; varying vec3 c; varying float a, f, w;
      void main() {
        float run = fract(a / 2.4 + time * .55 * sign(f));
        float on = f == 0. ? 0. : f > 1.5 ? 1. : .55 + .45 * smoothstep(.5, 0., run);
        if (w >= 0.) { float g = on * pow(1. - w, 2.) * .5; gl_FragColor = vec4(c * g, g * .35); return; }
        vec3 k = f == 0. ? vec3(.13, .17, .19) : mix(c, vec3(1.), .5 * on);
        gl_FragColor = vec4(k, 1.);
      }` }))
    mesh.raycast = () => {}
    mesh.renderOrder = 2
    group.add(mesh)
  }

  const [at, tilt] = [new THREE.Object3D(), new THREE.Matrix4()]
  // mũi tên sáng nằm trên mặt bậc, nối nhau thành dòng chảy về phía lối ra
  if (marks.length) {
    const flat = new THREE.InstancedMesh(new THREE.PlaneGeometry(1.15, 1.15), new THREE.ShaderMaterial({ ...GLOW, side: THREE.DoubleSide, uniforms: { time },
      vertexShader: 'attribute vec2 way; varying vec2 v, q; varying vec3 c; void main() { v = uv * 2. - 1.; c = pow(instanceColor, vec3(1. / 2.2)); q = way; gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(position, 1.); }',
      fragmentShader: /* glsl */`uniform float time; varying vec2 v, q; varying vec3 c;
      void main() {
        vec2 p = vec2(abs(v.x), v.y);
        float d = abs(p.y - .26 + p.x * .78) * .79;
        float body = smoothstep(.155, .125, d) * smoothstep(.62, .58, p.x);
        float halo = exp(-d * 7.) * smoothstep(1., .35, length(v));
        float beat = q.y < .5 ? 0. : .42 + .58 * smoothstep(.55, 0., fract(q.x - time * .9));
        vec3 k = q.y < .5 ? vec3(.2, .25, .27) : mix(c, vec3(1.), .55 * beat);
        float a = body * (q.y < .5 ? .55 : .5 + .5 * beat), g = halo * beat * .5;
        gl_FragColor = vec4(k * a + c * g, a + g * .3);
      }` }), marks.length)
    const ways: number[] = []
    marks.forEach(({ x, y, s }, i) => {
      const up = new THREE.Vector3(0, 1, height(x, y + 0.5) - height(x, y - 0.5)).normalize()
      const along = s.way.clone().addScaledVector(up, -s.way.dot(up)).normalize()
      at.quaternion.setFromRotationMatrix(tilt.makeBasis(along.clone().cross(up), along, up))
      at.position.set(x, height(x, y) + 0.17, -y)
      at.scale.setScalar(s.turned ? 1.12 : 0.86)
      at.updateMatrix()
      flat.setMatrixAt(i, at.matrix)
      flat.setColorAt(i, s.color)
      ways.push(s.turned ? (i % 2) * 0.5 : ((y / 2.4) * Math.sign(s.way.z || 1)) % 1, power(s))
    })
    flat.geometry.setAttribute('way', new THREE.InstancedBufferAttribute(new Float32Array(ways), 2))
    flat.frustumCulled = false
    flat.raycast = () => {}
    flat.renderOrder = 2
    group.add(flat)
  }

  // biển nhỏ ở đúng chỗ từng đèn: giữ hướng thì thấp và tối, đổi hướng thì cao lên, cả mặt sáng màu lối mới
  const count = states.length * 2
  const post = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.025, 0.035, 1, 8).translate(0, 0.5, 0), new THREE.MeshStandardMaterial({ color: '#53626a', roughness: 0.5 }), states.length)
  const back = new THREE.InstancedMesh(plate(0.74, 0.74, 0.16, 0.08).translate(0, 0, -0.05), new THREE.MeshStandardMaterial({ color: '#17232a', roughness: 0.45 }), count)
  const lit = () => new THREE.MeshBasicMaterial({ side: THREE.DoubleSide, toneMapped: false })
  const face = new THREE.InstancedMesh(new THREE.ShapeGeometry(new THREE.Shape(new THREE.Path().absarc(0, 0, 0.3, 0, Math.PI * 2, false).getPoints(28))).translate(0, 0, 0.04), lit(), count)
  const s = new THREE.Shape([[0, 0.23], [0.21, 0.01], [0.075, 0.01], [0.075, -0.21], [-0.075, -0.21], [-0.075, 0.01], [-0.21, 0.01]].map(([x, y]) => new THREE.Vector2(x, y)))
  const arrow = new THREE.InstancedMesh(new THREE.ShapeGeometry(s).translate(0, 0, 0.05), lit(), count)
  const halo = new THREE.InstancedMesh(new THREE.PlaneGeometry(2.2, 2.2).translate(0, 0, 0.06), new THREE.ShaderMaterial({ ...GLOW, uniforms: { time },
    vertexShader: 'attribute float on; varying vec2 v; varying vec3 c; varying float o; void main() { v = uv * 2. - 1.; c = pow(instanceColor, vec3(1. / 2.2)); o = on; gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(position, 1.); }',
    fragmentShader: 'uniform float time; varying vec2 v; varying vec3 c; varying float o; void main() { float a = pow(max(0., 1. - length(v)), 2.2) * o * (.75 + .25 * sin(time * 3.4)); gl_FragColor = vec4(c * a, a * .4); }' }), count)
  // hai mặt dựng chụm như biển chữ A, để đứng phía nào cũng đọc được; mũi tên mặt nào cũng chỉ đúng cùng một hướng
  const looks = [1, -1].map((z) => new THREE.Vector3(0, 0.6, 0.8 * z))
  const [ons, white, unlit] = [[] as number[], new THREE.Color('#fff'), new THREE.Color('#4a5a62')]
  states.forEach(({ lamp, off, turned, way, color }, i) => {
    const [x, y] = lamp.at
    const [base, size, tall] = [height(x, y), turned ? 1.05 : 0.5, turned ? 1.35 : 0.72]
    at.quaternion.identity()
    at.scale.set(1, tall, 1)
    at.position.set(x, base, -y)
    at.updateMatrix()
    post.setMatrixAt(i, at.matrix)
    looks.forEach((look, side) => {
      const k = i * 2 + side
      const along = way.clone().addScaledVector(look, -way.dot(look)).normalize()
      at.quaternion.setFromRotationMatrix(tilt.makeBasis(along.clone().cross(look), along, look))
      at.scale.setScalar(size)
      at.position.set(x, base + tall + 0.1, -y).addScaledVector(look, size * 0.26)
      at.updateMatrix()
      for (const m of [back, face, arrow, halo]) m.setMatrixAt(k, at.matrix)
      face.setColorAt(k, off ? new THREE.Color('#25333a') : color)
      arrow.setColorAt(k, off ? unlit : white)
      halo.setColorAt(k, color)
      ons.push(off ? 0 : turned ? 0.8 : 0.22)
    })
  })
  halo.geometry.setAttribute('on', new THREE.InstancedBufferAttribute(new Float32Array(ons), 1))
  halo.renderOrder = 3
  for (const m of [post, back, face, arrow, halo]) {
    m.frustumCulled = false
    m.raycast = () => {}
    group.add(m)
  }
  return { group, tick: ((now) => { time.value = now }) as Tick }
}
