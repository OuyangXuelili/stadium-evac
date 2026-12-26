/** Bấm, kéo, thêm, đổi cỡ các chỗ cháy và vật rơi bằng đúng code của giao diện. Dùng cho backend/tests/test_places.py.
 * Nhận (stdin): JSON {layout, steps: [[lệnh, ...tham số]]}. Trả (stdout): JSON các chỗ sau từng bước. */
import { fileURLToPath } from 'node:url'
import { createServer } from 'vite'

const chunks = []
for await (const c of process.stdin) chunks.push(c)
const { layout, steps } = JSON.parse(Buffer.concat(chunks))
const server = await createServer({ root: fileURLToPath(new URL('..', import.meta.url)), server: { middlewareMode: true, ws: false }, appType: 'custom', logLevel: 'error', optimizeDeps: { noDiscovery: true } })
const { add, draw, namesOf, press, resize } = await server.ssrLoadModule('/src/lib/hazards.ts')
const { hazardOf } = await server.ssrLoadModule('/src/lib/api.ts')

let items = []
const out = steps.map(([what, ...rest]) => {
  if (what === 'press') items = press(layout, items, ...rest).items
  if (what === 'draw') items = draw(layout, items, ...rest)
  if (what === 'add') items = add(layout, items, ...rest)
  if (what === 'resize') items = items.map((h, i) => (i === rest[0] ? resize(layout, h, rest[1]) : h))
  if (what === 'clear') items = []
  return { items, names: namesOf(items), hazard: hazardOf(items) }
})
await server.close()
process.stdout.write(JSON.stringify(out))
