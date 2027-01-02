/** Trang phiếu phân luồng và phiếu hỗ trợ của một phương án.
 * Nhận: phương án, mặt bằng. Trả: hai phiếu để in, cột bên cạnh để gửi duyệt, duyệt hoặc trả lại. */
import { useEffect, useState } from 'react'
import { blockedText, call, chooseStand, clock, doorText, glue, seatName, tone, verdictText, vi, zoneName } from '../../lib/api'
import type { Layout, Me, Option, Product, Seat, Support, TierOption } from '../../lib/api'
import { wordOf } from './chosen'
import { Next } from '../../components/Guide'
import { Icon } from '../../components/Icon'
import { Trouble } from '../../components/Trouble'
import { exitColor } from '../../lib/scale'
import { isMine, isSendable, paperOf, STATES, widePaper } from './sheet'
import type { Paper } from './sheet'
import { useLoad } from '../../lib/useLoad'

const ends = (o: Paper) => o.stats?.total_time && clock(o.stats.total_time.max)

/** Cột quyết định: đang duyệt cái gì, số nào quan trọng, bấm gì. */
function Decision({ paper: option, ready, me, reload }: { paper: Paper; /** Phiếu đã hiện đủ để đọc, chưa thì chưa cho duyệt */ ready: boolean; me: Me; reload: () => void }) {
  const [refusing, setRefusing] = useState(false)
  const [reason, setReason] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const sheet = option.approval
  const own = isMine(option, me.id)
  const judging = !option.stale && !own && me.role === 'reviewer' && sheet.status === 'pending'
  async function send(action: string) {
    setBusy(true)
    setError('')
    try {
      await call(`/options/${option.id}/${action}`, action === 'reject' ? { reason } : {})
      setRefusing(false)
      reload() // nút vẫn khóa tới khi trạng thái mới về, tải lại phiếu cả khán đài mất vài giây
    } catch (e) {
      setError((e as Error).message)
      setBusy(false)
    }
  }
  const limit = option.verdict.limit
  return <aside className="decision noprint">
    <p className="state" data-state={option.stale ? 'off' : sheet.status}>{option.stale ? 'Đã hết hiệu lực' : STATES[sheet.status]}</p>
    <h2>{judging ? 'Duyệt cho nhân viên làm theo phiếu này?' : 'Phiếu cho nhân viên'}</h2>
    <dl>
      <div><dt>Mô phỏng</dt><dd className={tone(option.verdict)}>{wordOf(option.verdict)}</dd></div>
      {ends(option) && <div><dt>Lượt lâu nhất</dt><dd>{ends(option)}{limit && <small>mốc {clock(limit)}</small>}</dd></div>}
    </dl>
    {option.verdict.notes.length > 0 && <><h3>Cần xem lại trước khi duyệt</h3><ul className="notes">{option.verdict.notes.map((n) => <li key={n}>{glue(n)}</li>)}</ul></>}
    {sheet.reason && <p className="refused"><strong>Lý do trả lại:</strong> {sheet.reason}</p>}
    {!option.stale && own && me.role === 'engineer' && (sheet.status === 'draft' || sheet.status === 'returned') && (option.oldCore
      ? <p className="note">Phiếu dựa trên phiên bản mô phỏng cũ. Chạy lại kịch bản rồi mới gửi duyệt được.</p> : isSendable(option)
      ? <><button className="primary" disabled={busy} onClick={() => send('submit')}>Gửi trưởng ban an toàn duyệt</button><p className="note">Gửi rồi thì phiếu khóa lại, chờ duyệt xong mới in được.</p></>
      : <p className="note">Gửi duyệt được khi có ít nhất {option.verdict.needed} lượt và lượt nào cũng ra hết.</p>)}
    {!option.stale && own && sheet.status === 'pending' && <p className="note">Trưởng ban an toàn đọc phiếu ở mục Phiếu cho nhân viên bằng tài khoản của họ. Người soạn không tự duyệt được.</p>}
    {judging && option.verdict.state === 'over' && <p className="refused">Có lượt ra hết sau mốc. Nên trả lại để đổi phương án trước khi cho nhân viên làm theo.</p>}
    {judging && option.verdict.state === 'unsure' && <p className="refused">Mô phỏng ra sát mốc nên chưa kết luận được. Nên trả lại để chạy thêm lượt trước khi cho nhân viên làm theo.</p>}
    {judging && (!refusing ? <div className="acts">
      <button className="primary" disabled={busy || !ready} onClick={() => send('approve')}><Icon name="check" />Duyệt phiếu</button>
      <button type="button" disabled={busy} onClick={() => setRefusing(true)}>Trả lại để sửa</button>
    </div> : <form className="stack" onSubmit={(e) => {
      e.preventDefault()
      send('reject')
    }}>
      <label><span>Cần sửa gì? Người soạn sẽ đọc câu này</span><textarea autoFocus required maxLength={500} rows={3} value={reason} onChange={(e) => setReason(e.target.value)} /></label>
      <div className="acts"><button className="primary" disabled={busy || !reason.trim()}>Trả lại</button><button type="button" onClick={() => setRefusing(false)}>Thôi</button></div>
    </form>)}
    {!option.stale && sheet.status === 'approved' && <button className="primary" onClick={() => window.print()}>In hai phiếu</button>}
    <p className="note">{option.film === option.why ? <a href={option.why}>Xem vì sao có kết luận này và hình khán giả thoát ra</a> : <><a href={option.film}>Xem khán giả thoát ra</a> hoặc <a href={option.why}>vì sao có kết luận này</a></>}.</p>
    {me.role === 'reviewer' && !judging && <a className="button" href="#/phieu">Về danh sách phiếu</a>}
    {busy && <p className="note" role="status">Đang lưu, chờ vài giây…</p>}
    {error && <p role="alert" className="error">{error}</p>}
  </aside>
}

type Line = { key: string; name: string; people: number; door: string; dot: string; note?: string }
type Need = { key: string; seat: string; need: string; mate: string | null; staff: boolean; exit: string | null }

/** Hai tờ để in và cột quyết định, dùng chung cho phiếu một khu và phiếu cả khán đài. */
function Papers({ paper, me, lines, needs, staff, outside, assumed, error, reload }: {
  paper: Paper; me: Me; lines: Line[] | null; needs: Need[] | null; staff: number; outside: number; assumed: boolean; error: string; reload: () => void
}) {
  const mark = paper.stale ? 'Hết hiệu lực, không sử dụng' : paper.approval.status === 'approved' ? 'Đã duyệt' : 'Chưa duyệt, không sử dụng'
  const time = paper.stats?.total_time
  return <section className="sheets review">
    <div>
    <article className="sheet">
      <h2>Phiếu phân luồng<small>{paper.title}. {mark}</small></h2>
      <p>{!paper.title.toLowerCase().includes(blockedText(paper.blocked).toLowerCase()) && `${blockedText(paper.blocked)}. `}{vi(paper.people)} người.{paper.verdict.state !== 'running' && time && ` Mô phỏng ${paper.verdict.count} lượt, lâu nhất ${clock(time.max)}. ${verdictText(paper.verdict, paper.stats)}.`}</p>
      {lines ? <table><thead><tr><th>Khu</th><th className="num">Người</th><th>Hướng dẫn đi</th></tr></thead>
        <tbody>{lines.map((l) => <tr key={l.key}><td>{l.name}</td><td className="num">{vi(l.people)}</td>
          <td><i className="dot" style={{ background: `var(${exitColor(l.dot)})` }} />Lối {l.door}{l.note && <small>{l.note}</small>}</td></tr>)}</tbody></table>
        : !error && <p className="wait" role="status">Đang soạn phiếu…</p>}
    </article>
    {error && <p className="error" role="alert">{error}</p>}
    {needs && <article className="sheet">
      <h2>Phiếu hỗ trợ<small>{paper.title}. {mark}</small></h2>
      <p>{needs.length ? `${needs.length} người cần giúp. ${staff ? `Cần cử ít nhất ${staff} nhân viên.` : 'Ai cũng có người đi cùng, chưa phải cử thêm nhân viên.'}` : 'Chưa có ai đăng ký hỗ trợ.'} Nhân viên vẫn phải quan sát tại chỗ.</p>
      {assumed && needs.length > 0 && <p className="bad"><strong>Chỗ ngồi là giả định.</strong> Lần chốt này không có vé của từng người, nên ghế dưới đây chỉ để tập dượt. Trận thật phải soạn lại phiếu từ vé.</p>}
      {outside > 0 && <p className="bad">{outside} người dùng xe lăn chưa có lối ra trên mặt bằng. Phải thống nhất lối không bậc với sân trước khi dùng phiếu.</p>}
      {needs.length > 0 && <table><thead><tr><th>Ghế</th><th>Cần gì</th><th>Ai đi cùng</th><th>Lối</th></tr></thead>
        <tbody>{needs.map((r) => <tr key={r.key}><td>{r.seat}</td>
          <td>{r.need === 'wheelchair' ? 'Dùng xe lăn' : 'Người dẫn đi'}</td>
          <td>{r.mate}{r.staff && <strong>{r.mate ? ', thêm nhân viên' : 'Cử nhân viên'}</strong>}</td>
          <td>{r.exit ? `Lối ${r.exit}` : 'Chưa có'}</td></tr>)}</tbody></table>}
    </article>}
    </div>
    <Decision key={paper.id + paper.approval.status} paper={paper} ready={!!lines && !!needs} me={me} reload={reload} />
  </section>
}

/** Hai phiếu đầu ra của một phương án ở một khu. */
export function Sheets({ option, layout, rows, me, reload }: { option: Option; layout: Layout; rows: number; me: Me; reload: () => void }) {
  const [support, setSupport] = useState<Support | null>(null)
  const [error, setError] = useState('')
  const status = option.approval!.status
  useEffect(() => {
    const abort = new AbortController()
    call<Support>(`/options/${option.id}/support`, undefined, abort.signal).then(setSupport)
      .catch((e: Error) => { if (!abort.signal.aborted) setError(e.message) })
    return () => abort.abort()
  }, [option.id, status])
  const lines = linesOf(Object.entries(option.request.plan ?? {}).filter(([z]) => layout.zones[z]), layout.zones, rows)
    .map((l): Line => ({ ...l, dot: l.door, note: l.door === l.from ? undefined : `Đi ngang hàng ghế sang khối ${l.door}` }))
  const needs = support && support.rows.map((r): Need => ({ ...r, key: r.seat.join(), seat: seatName(r.seat), mate: r.mate && seatName(r.mate) }))
  return <Papers paper={paperOf(option)} me={me} lines={lines} needs={needs} staff={support?.staff ?? 0} outside={support?.outside ?? 0} assumed={!!support?.assumed} error={error} reload={reload} />
}

/** Phiếu cả khán đài của máy chủ: chỗ nào đã đi lối nào trong mô phỏng. half, rows trống là cả khối, mọi hàng. other: vài người đi theo người thân nên ra lối khác. */
type WideLines = {
  lines: { area: string; block: number; half: 'trai' | 'phai' | null; rows: [number, number] | null; exit: string; people: number; other: number }[]
  rows: { area: string; seat: Seat; need: Support['rows'][number]['need']; mate: Seat | null; exit: string | null; staff: boolean }[]
  staff: number; outside: number; assumed: boolean
}

/** Trang phiếu của cả khán đài. */
export function WideSheet({ id, areas, me }: { id: string; areas: { code: string; name: string }[]; me: Me }) {
  const { data: options, error: lost, reload } = useLoad<TierOption[]>('/product/tier/options', (all) => (all.some((o) => o.id === id && o.verdict.state === 'running') ? 3000 : 0))
  const { data: sheet, error } = useLoad<WideLines>(`/product/tier/options/${id}/sheet`)
  const option = options?.find((o) => o.id === id)
  if (!option) return lost || options ? <Trouble text={lost || 'Không tìm thấy phiếu này, có thể mặt bằng đã đổi'} retry={reload} page /> : <p className="wait" role="status">Đang tải phiếu…</p>
  const paper = widePaper(option)
  const nameOf = (code: string) => areas.find((a) => a.code === code)?.name ?? code
  const lines = sheet && sheet.lines.map((l): Line => {
    const home = `${l.area}-${l.block}`
    const [to] = l.exit.split('-')
    return {
      key: [l.area, l.block, l.half, l.rows].join(), people: l.people, door: doorText(l.exit), dot: l.exit.split('-')[1],
      name: `${nameOf(l.area)}, khối ${l.block}${l.half ? `, ${l.half === 'trai' ? 'nửa trái' : 'nửa phải'}` : ''}${l.rows ? `, hàng ${l.rows[0]} đến ${l.rows[1]}` : ''}`,
      note: [l.exit !== home && (to === l.area ? `Sang lối của khối ${l.exit.split('-')[1]}` : `Đi sang ${nameOf(to)}`), l.other > 0 && `${l.other} người đi theo người thân ở lối khác`].filter(Boolean).join('. ') || undefined,
    }
  })
  const needs = sheet && sheet.rows.map((r): Need => ({ ...r, key: [r.area, ...r.seat].join(), seat: `${nameOf(r.area)}, ${seatName(r.seat).toLowerCase()}`, mate: r.mate && seatName(r.mate), exit: r.exit && doorText(r.exit) }))
  return <>
    <a className="up" href="#/phieu"><Icon name="back" />Mọi phiếu</a>
    <h1>{paper.title}<small>{vi(paper.people)} người được mô phỏng, {areas.length} khu nối liền</small></h1>
    <Papers paper={paper} me={me} lines={lines ?? null} needs={needs ?? null} staff={sheet?.staff ?? 0} outside={sheet?.outside ?? 0} assumed={!!sheet?.assumed} error={error} reload={reload} />
  </>
}

/** Gộp các phần khối đi cùng một lối, để nhân viên đọc một dòng thay vì bốn: cả khối, rồi tới từng nửa. */
function linesOf(plan: [string, string][], people: Record<string, number>, rows: number) {
  const lines: { key: string; name: string; door: string; from: string; people: number }[] = []
  const add = (group: [string, string][], name: string) => lines.push({ key: group[0][0], name, door: group[0][1], from: group[0][0].split('-')[0], people: group.reduce((n, [z]) => n + people[z], 0) })
  const alike = (group: [string, string][]) => new Set(group.map(([, d]) => d)).size === 1
  const split = (group: [string, string][], part: number) => Object.entries(group.reduce<Record<string, [string, string][]>>((all, one) => {
    const key = one[0].split('-')[part]
    return { ...all, [key]: [...all[key] ?? [], one] }
  }, {}))
  for (const [block, zones] of split(plan, 0)) {
    if (alike(zones)) {
      add(zones, `Khối ${block}, cả khối`)
      continue
    }
    for (const [, half] of split(zones, 1)) {
      if (half.length > 1 && alike(half)) add(half, `Khối ${block}, ${half[0][0].includes('trai') ? 'nửa trái' : 'nửa phải'}`)
      else for (const one of half) add([one], zoneName(one[0], rows))
    }
  }
  return lines
}

type Row = { paper: Paper; area: string; stand?: string }
/** Phiếu của mọi khu và của cả khán đài. Máy chủ trả theo từng khu, nên hỏi lần lượt rồi gộp, để không ai phải đổi khu mới thấy phiếu đang chờ mình. */
function useSheets(product: Product) {
  const [rows, setRows] = useState<Row[] | null>(null)
  const [error, setError] = useState('')
  const [turn, setTurn] = useState(0)
  useEffect(() => {
    const abort = new AbortController()
    const single = product.stands.map((s) => call<Option[]>('/approvals', undefined, abort.signal, 'GET', s.id).then((all) => all.map((o): Row => ({ paper: paperOf(o), stand: s.id, area: s.name }))))
    const wide = call<TierOption[]>('/product/tier/options', undefined, abort.signal).then((all) => all.filter((o) => o.can_sheet).map((o): Row => ({ paper: widePaper(o), area: 'Cả khán đài' })))
    Promise.all([wide, ...single]).then((all) => {
      // nháp mà chưa lượt nào xong thì chưa có gì để đọc
      setRows(all.flat().filter(({ paper: p }) => p.approval.status !== 'draft' || p.stats).sort((a, b) => b.paper.created.localeCompare(a.paper.created)))
      setError('')
    }).catch((e: Error) => { if (!abort.signal.aborted) setError(e.message) })
    return () => abort.abort()
  }, [product, turn])
  return { rows, error, retry: () => setTurn(turn + 1) }
}

function SheetRow({ row: { paper: p, stand, area } }: { row: Row }) {
  return <li><a href={p.href} onClick={() => { if (stand) chooseStand(stand) }}>
    <span><strong>{p.title}</strong><small>{area}. {vi(p.people)} người. {new Date(p.created).toLocaleString('vi', { dateStyle: 'short', timeStyle: 'short' })}</small></span>
    <span className={tone(p.verdict)}>{verdictText(p.verdict, p.stats)}</span>
    <span className="state" data-state={p.stale ? 'off' : p.approval.status}>{p.stale ? 'Hết hiệu lực' : STATES[p.approval.status]}</span><Icon name="into" /></a></li>
}

/** Danh sách phiếu: việc đang chờ mình ở trên cùng, phần còn lại gập xuống dưới. */
export function SheetList({ product, me }: { product: Product; me: Me }) {
  const { rows: all, error, retry } = useSheets(product)
  const rows = all && (me.role === 'viewer' ? all.filter(({ paper: p }) => p.approval.status === 'approved') : all)
  if (error) return <Trouble text={error} retry={retry} page />
  if (!rows) return <p className="wait" role="status">Đang tải phiếu…</p>
  const live = rows.filter(({ paper: p }) => !p.stale)
  const boss = me.role === 'reviewer'
  const mine = live.filter(({ paper: p }) => (boss ? p.approval.status === 'pending' : p.approval.status === 'returned'))
  const fit = boss ? [] : live.filter(({ paper: p }) => p.approval.status === 'draft' && p.verdict.state !== 'over' && isMine(p, me.id) && isSendable(p))
  const rest = rows.filter((r) => !mine.includes(r) && !fit.includes(r)).filter(({ paper: p }) => !boss || p.approval.status !== 'draft')
  return <>
    <h1>{boss ? mine.length ? `${mine.length} phiếu chờ bạn duyệt` : 'Không có phiếu nào chờ duyệt' : 'Phiếu cho nhân viên'}<small>{boss ? 'Mở từng phiếu để xem nhân viên phải làm gì, mô phỏng cho kết quả ra sao, rồi duyệt hoặc trả lại.' : 'Mỗi phiếu có hai tờ: phân luồng và hỗ trợ. Trưởng ban an toàn duyệt xong thì in phát cho nhân viên.'}</small></h1>
    {mine.length > 0 && <>{!boss && <h2>Bị trả lại, cần bạn sửa</h2>}<ul className="sheet-list">{mine.map((r) => <SheetRow key={r.paper.id} row={r} />)}</ul></>}
    {fit.length > 0 && <><h2>Gửi duyệt được</h2><ul className="sheet-list">{fit.map((r) => <SheetRow key={r.paper.id} row={r} />)}</ul></>}
    {rest.length > 0 && <><h2>{mine.length || fit.length || boss ? 'Các phiếu khác' : 'Mọi phiếu'}</h2><ul className="sheet-list">{rest.map((r) => <SheetRow key={r.paper.id} row={r} />)}</ul></>}
    {!rows.length && <Next text={boss ? 'Người điều phối chưa gửi phiếu nào. Có phiếu mới thì phiếu hiện ở đây.' : me.role === 'engineer' ? 'Chưa có phiếu nào. Chạy tình huống mở hoặc chặn lối thì phiếu tự có.' : 'Chưa có phiếu nào.'} href={me.role === 'engineer' ? '#/' : undefined} button="Bắt đầu mô phỏng" />}
  </>
}
