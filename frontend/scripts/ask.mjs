/** Dựng trang hỏi đáp bằng đúng code của giao diện, máy chủ là giả. Dùng cho backend/tests/test_ask_web.py.
 * Nhận (stdin): JSON {off, turns, role, replies: [{status, body}], question, earlier}. Trả (stdout): JSON {off, turns, sent, got}. */
import { fileURLToPath } from 'node:url'
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { createServer } from 'vite'

const chunks = []
for await (const c of process.stdin) chunks.push(c)
const given = JSON.parse(Buffer.concat(chunks))
const sent = []
globalThis.localStorage = { getItem: () => null }
globalThis.fetch = async (url, init) => {
  sent.push({ url, method: init.method, body: JSON.parse(init.body) })
  const { status, body } = given.replies.shift()
  return new Response(JSON.stringify(body), { status })
}
const server = await createServer({ root: fileURLToPath(new URL('..', import.meta.url)), server: { middlewareMode: true, ws: false }, appType: 'custom', logLevel: 'error', optimizeDeps: { noDiscovery: true } })
const { Off, Turns } = await server.ssrLoadModule('/src/features/ask/Ask.tsx')
const { ask } = await server.ssrLoadModule('/src/features/ask/talk.ts')

const show = (part, props) => renderToStaticMarkup(createElement(part, props))
const got = []
while (given.replies.length) got.push(await ask(given.question, given.earlier))
const out = { off: show(Off, { why: given.off, retry() {} }), turns: show(Turns, { me: { role: given.role }, turns: given.turns, again() {} }), sent, got }
await server.close()
process.stdout.write(JSON.stringify(out))
