/** Trang hỏi đáp bằng lời về số liệu đã có.
 * Nhận: người đang dùng. Trả: ô hỏi, các câu trả lời kèm nguồn; chưa có khóa thì chỉ cách bật. */
import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Icon } from '../../components/Icon'
import { doorText } from '../../lib/api'
import type { Me } from '../../lib/api'
import { Load } from '../../lib/Load'
import { ask, sourcesOf } from './talk'
import type { Answer, Ready, Turn } from './talk'
import './ask.css'

const EXAMPLES = ['Cả khán đài có những kịch bản nào?', 'KB-01 có đạt không?', 'KB-02 ùn nhất ở đâu?', 'Ở KB-01, đi theo phiếu có nhanh hơn tự đi không?']

export function Ask({ me }: { me: Me }) {
  return <Load<Ready> path="/questions">{(ready, reload) => (ready.on ? <Talk me={me} model={ready.model} /> : <Off why={ready.why} retry={reload} />)}</Load>
}

export function Off({ why, retry }: { why: string; retry: () => void }) {
  return <section className="asking">
    <h1>Hỏi đáp chưa bật<small>{why.replace(/[.]$/, '')}.</small></h1>
    <ol>
      <li>Mở file <code>backend\.env</code> trên máy chạy API, thêm dòng <code>GEMINI_API_KEY=</code> rồi dán khóa vào ngay sau dấu bằng.</li>
      <li>Đóng cửa sổ tên API rồi mở lại bằng <code>run.cmd</code>.</li>
    </ol>
    <p className="note">Khóa chỉ để trong file đó, đừng dán vào trang này. Các phần khác của web vẫn dùng bình thường.</p>
    <button type="button" onClick={retry}><Icon name="again" />Kiểm tra lại</button>
  </section>
}

function Talk({ me, model }: { me: Me; model: string }) {
  const [turns, setTurns] = useState<Turn[]>([])
  const [text, setText] = useState('')
  const box = useRef<HTMLInputElement>(null)
  const leave = useRef<AbortController>(null)
  const waiting = turns.some((t) => !t.answer && !t.error)
  useEffect(() => {
    const abort = leave.current = new AbortController()
    return () => abort.abort()
  }, [])

  async function send(question: string, earlier = turns) {
    const signal = leave.current?.signal
    const id = Date.now()
    setTurns([...earlier, { id, question }])
    setText('')
    const got = await ask(question, earlier, signal)
    if (signal?.aborted) return
    setTurns((all) => all.map((t) => (t.id === id ? { ...t, ...got } : t)))
    box.current?.focus()
  }
  function submit(e: FormEvent) {
    e.preventDefault()
    if (text.trim() && !waiting) send(text.trim())
  }
  return <section className="asking">
    <h1>Hỏi số liệu<small>Chỉ trả lời bằng số đã có trong hệ thống. Chưa có số thì nói là chưa có.</small></h1>
    <Turns me={me} turns={turns} again={(t) => send(t.question, turns.filter((x) => x.id !== t.id))} />
    {!turns.length && <div className="examples">{EXAMPLES.map((q) => <button key={q} type="button" onClick={() => send(q)}>{q}</button>)}</div>}
    <form onSubmit={submit}>
      <input ref={box} value={text} onChange={(e) => setText(e.target.value)} maxLength={500} aria-label="Câu hỏi" placeholder="Ví dụ: KB-02 có đạt không?" autoComplete="off" autoFocus />
      <button className="primary" disabled={waiting || !text.trim()}>{waiting ? 'Đang trả lời…' : 'Hỏi'}</button>
    </form>
    <p className="note">Câu hỏi, tên kịch bản, số liệu đã gộp và ghi chú nguồn của mặt bằng được gửi tới mô hình {model}. Mã vé và danh sách khách thì không.</p>
  </section>
}

export function Turns({ me, turns, again }: { me: Me; turns: Turn[]; again: (t: Turn) => void }) {
  return <div className="talks" role="log" aria-live="polite">{turns.map((t, i) => <article key={t.id}>
    <h2>{t.question}</h2>
    {t.answer ? <Said me={me} said={t.answer} />
      : t.error ? <div className="trouble" role="alert"><p>{t.error.replace(/[.]$/, '')}.</p>{i === turns.length - 1 && <button type="button" onClick={() => again(t)}><Icon name="again" />Hỏi lại</button>}</div>
      : <p className="wait" role="status">Đang tra số liệu…</p>}
  </article>)}</div>
}

function Said({ me, said }: { me: Me; said: Answer }) {
  const from = sourcesOf(said)
  return <>
    <p className="said">{said.answer}</p>
    {said.warnings.length > 0 && <ul className="notes">{said.warnings.map((w) => <li key={w}>{w}</li>)}</ul>}
    {said.draft && <p className="draft"><strong>Bản nháp, chưa lưu:</strong> {said.draft.name}, {said.draft.blocked.length ? `chặn lối ${said.draft.blocked.map(doorText).join(', ')}` : 'mở mọi lối ra'}.
      {me.role === 'engineer' && <> <a href="#/kich-ban/tao">Mở trang tạo kịch bản</a></>}</p>}
    <p className="note">{from.length ? `Nguồn: ${from.join('; ')}.` : 'Câu này không dùng số liệu nào.'}{said.by_rule && ' Câu ghép sẵn từ số liệu, vì mô hình viết số chưa khớp.'}</p>
  </>
}
