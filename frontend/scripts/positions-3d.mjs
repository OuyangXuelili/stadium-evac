/** Dựng từng khu bằng đúng code của bản 3D rồi đọc lại chỗ đứng của ghế, người, lối ra. Dùng cho backend/scripts/measure_offset.py.
 * Nhận (stdin): JSON [{layout, slope, place, people}]. Trả (stdout): JSON [{seats, people, exits}], tọa độ mặt bằng chung, mét. */
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'

// không có trình duyệt: nhãn chữ và màu không ảnh hưởng tới vị trí
const pen = new Proxy({}, { get: (_, k) => (k === 'measureText' ? () => ({ width: 0 }) : () => {}), set: () => true })
globalThis.document = { documentElement: {}, createElement: () => ({ getContext: () => pen }) }
globalThis.getComputedStyle = () => ({ getPropertyValue: () => '#888888' })

const chunks = []
for await (const c of process.stdin) chunks.push(c)
const server = await createServer({ root: fileURLToPath(new URL('..', import.meta.url)), server: { middlewareMode: true, ws: false }, appType: 'custom', logLevel: 'error', optimizeDeps: { noDiscovery: true } })
const { putArea, placePeople, standBody } = await server.ssrLoadModule('/src/lib/scene3d.ts')
const { Matrix4, Vector3 } = await server.ssrLoadModule('three')

const out = JSON.parse(Buffer.concat(chunks)).map(({ layout, slope, place, people }) => {
  const { group, height, seats, crowd, doors } = standBody(layout, [], slope, -20)
  putArea(group, place, 0)
  placePeople(crowd, people, height, layout.seats.length)
  group.updateMatrixWorld(true)
  const m = new Matrix4()
  const plan = (v) => { v.applyMatrix4(group.matrixWorld); return [v.x, -v.z] } // trục z của three.js ngược chiều trục y của mặt bằng
  const all = (mesh) => Array.from({ length: mesh.count }, (_, i) => { mesh.getMatrixAt(i, m); return plan(new Vector3().setFromMatrixPosition(m)) })
  return { seats: all(seats), people: all(crowd), exits: Object.fromEntries(Object.entries(doors).map(([k, bar]) => [k, plan(bar.position.clone())])) }
})
await server.close()
process.stdout.write(JSON.stringify(out))
