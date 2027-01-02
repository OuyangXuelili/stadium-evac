/** Đăng nhập, chọn khu và chuyển trang.
 * Nhận: địa chỉ trang đang mở. Trả: trang tương ứng. */
import { useEffect, useState } from 'react'
import { call, identify, isActive, ServerDown } from './lib/api'
import { showsOld, toggleOld } from './lib/old'
import { pickable, ROLES } from './lib/roles'
import type { Headcount, Me, Option, Product, Role, ScenarioPage, ScenarioRow, WholeTier as TierData } from './lib/api'
import { Form, Load } from './lib/Load'
import { Ask } from './features/ask/Ask'
import { Audience } from './features/audience/Audience'
import { Icon } from './components/Icon'
import { Duty } from './features/incidents/Duty'
import { Flow } from './features/flow/Flow'
import { Scenario } from './features/results/Scenario'
import { Scenarios } from './features/scenarios/Scenarios'
import { SheetList, WideSheet } from './features/results/Sheets'
import { StandPage } from './features/stands/StandPage'
import { WholeTier } from './features/runs/WholeTier'
import { codeOf, titleOf } from './lib/whole'
import './App.css'

type Member = { id: string; email: string; role: Role }

function Credentials({ create = false }: { create?: boolean }) {
  return <>
    <label><span>Tên đăng nhập</span><input type="text" name="email" required autoComplete="username" autoCapitalize="none" spellCheck={false} maxLength={254} /></label>
    <label><span>{create ? 'Mật khẩu, ít nhất 10 ký tự' : 'Mật khẩu'}</span>
      <input type="password" required name="password" minLength={create ? 10 : 1} maxLength={256} autoComplete={create ? 'new-password' : 'current-password'} /></label>
  </>
}

function Members({ items, me, reload }: { items: Member[]; me: Me; reload: () => void }) {
  const choices = (now?: Role) => pickable(now).map((key) => <option key={key} value={key}>{ROLES[key]}</option>)
  return <>
    <h1>Tài khoản<small>Người lập và chạy phương án là {ROLES.engineer.toLowerCase()}. Người đọc kết quả rồi duyệt phiếu là {ROLES.reviewer.toLowerCase()}.</small></h1>
    <table><thead><tr><th>Tên đăng nhập</th><th>Việc ở sân</th></tr></thead>
      <tbody>{items.map((m) => <tr key={m.id}><td>{m.email}</td><td>{me.member_id === m.id ? ROLES[m.role]
        : <Form button="Đổi" save={async (v) => {
          await call('/members/' + m.id, Object.fromEntries(v), undefined, 'PATCH')
          reload()
        }}><select key={m.role} name="role" aria-label={'Việc của ' + m.email} defaultValue={m.role}>{choices(m.role)}</select></Form>}</td></tr>)}</tbody></table>
    <section className="panel">
      <h2>Thêm tài khoản</h2>
      <Form button="Tạo tài khoản" save={async (v) => {
        await call('/members', Object.fromEntries(v))
        reload()
      }}><Credentials create /><label><span>Việc ở sân</span><select name="role" defaultValue="engineer">{choices()}</select></label></Form>
    </section>
  </>
}

const busy = (options: Option[]) => (options.some(isActive) ? 3000 : 0)

function Page({ path: asked, me }: { path: string; me: Me }) {
  const step = asked.match(/^\/buoc\/([\w-]+)$/)?.[1]
  const home = asked === '/' || !!step
  if (home && me.role === 'engineer') return <Flow me={me} step={step} />
  // người duyệt vào thẳng danh sách phiếu, vai khác vào trang khu
  const path = home ? me.role === 'reviewer' ? '/phieu' : '/khan-dai' : asked
  if (path === '/tai-khoan' && me.role === 'admin') return <Load<Member[]> path="/members">{(items, reload) => <Members items={items} me={me} reload={reload} />}</Load>
  const paper = path.match(/^\/ca-tang\/(\w+)\/phieu$/)
  if (paper) return <Load<TierData> path="/product/tier">{(data) => <WideSheet key={paper[1]} id={paper[1]} me={me} areas={data.areas.map((a) => ({ code: codeOf(a), name: titleOf(a) }))} />}</Load>
  const whole = path.match(/^\/ca-tang(?:\/(\w+))?$/)
  if (whole) return <Load<TierData> path="/product/tier">{(data) => <WholeTier key={whole[1]} data={data} me={me} open={whole[1]} />}</Load>
  if (path === '/phieu') return <Load<Product> path="/product">{(product) => <SheetList product={product} me={me} />}</Load>
  if (path === '/truc') return <Duty me={me} />
  if (path === '/hoi') return <Ask me={me} />
  if (path === '/khan-gia') return <Load<Product> path="/product">{(product) => <Load<Headcount[]> path="/headcounts">{(items, reload) =>
    <Audience items={items} product={product} me={me} reload={reload} />}</Load>}</Load>
  const [making, from] = path.match(/^\/kich-ban\/tao(?:\/(\w+))?$/) ?? []
  const [, id, tab, sheet] = (!making && path.match(/^\/kich-ban\/(\w+)(?:\/([\w-]+)(?:\/(\w+))?)?$/)) || []
  if (path !== '/khan-dai' && path !== '/kich-ban' && !making && !id) return <div className="trouble page"><h1>Không có trang này</h1><p>Địa chỉ có thể đã cũ hoặc gõ sai.</p><a className="button primary" href="#/">Về trang đầu</a></div>
  // sửa từ một kịch bản đã có: nạp kịch bản đó trước để điền sẵn
  if (from) return <Load<Product> path="/product">{(product) => <Load<Headcount[]> path="/headcounts">{(heads) => <Load<ScenarioPage> path={`/scenarios/${from}`}>{(data) =>
    <Scenarios key={from} items={[]} heads={heads} product={product} me={me} making from={data} />}</Load>}</Load>}</Load>
  return <Load<Product> path="/product">{(product) => id
    ? <Load<ScenarioPage> path={`/scenarios/${id}`}>{(data) => <Load<Option[]> path={`/scenarios/${id}/comparison`} every={busy}>{(options, again) =>
      <Scenario data={data} options={options} product={product} me={me} tab={tab} sheetId={sheet} reload={again} />}</Load>}</Load>
    : path === '/khan-dai' ? <StandPage data={product} me={me} />
    : <Load<Headcount[]> path="/headcounts">{(heads) => <Load<ScenarioRow[]> path="/scenarios">{(items) =>
      <Scenarios items={items} heads={heads} product={product} me={me} making={!!making} />}</Load>}</Load>}</Load>
}

/** Đổi phần xem trong cùng một kịch bản thì vẫn là một trang, không tải lại. */
const pageOf = (path: string) => (isFlow(path) ? '/' : path.split('/').slice(0, 3).join('/'))
const isFlow = (path: string) => !path || path === '/' || path.startsWith('/buoc/')

/** Các trang phụ, cho ai muốn mở thẳng một mục. Việc chính đi theo luồng ở trang đầu. */
const OTHERS = [['/hoi', 'Hỏi số liệu'], ['/kich-ban', 'Kịch bản đã lưu'], ['/phieu', 'Phiếu cho nhân viên'], ['/khan-gia', 'Số khán giả'], ['/khan-dai', 'Mặt bằng khu'], ['/ca-tang', 'Số liệu cả khán đài']]

/** Dấu của ứng dụng: bậc khán đài và lối đi xuống. */
const Mark = () => <svg className="logo" viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="9" /><path d="M7 9h5v5h5v5h5v5M22 24l3.5-3.5M22 24l-3.5-3.5" /></svg>

/** Hình trang trí ở trang đăng nhập: các hàng ghế cong, mỗi màu một lối ra. */
const Bowl = () => <svg className="bowl" viewBox="0 0 600 600" preserveAspectRatio="xMidYMid slice" aria-hidden="true">{Array.from({ length: 15 }, (_, r) => {
  const far = 190 + r * 30
  const n = Math.round(far / 13)
  return <g key={r} style={{ '--row': r } as React.CSSProperties}>{Array.from({ length: n }, (_, i) => {
    const turn = Math.PI * (0.96 + (0.6 * (i + 0.5)) / n)
    const block = Math.floor((i / n) * 5)
    const aisle = Math.abs(((i / n) * 5) % 1 - 0.5) < 0.05
    return aisle ? null : <circle key={i} cx={(640 + far * Math.cos(turn)).toFixed(1)} cy={(700 + far * Math.sin(turn)).toFixed(1)} r="5" style={{ fill: `var(--e${(block % 4) + 1})` }} />
  })}</g>
})}</svg>

export default function App() {
  const [me, setMe] = useState<Me | null>()
  const [path, setPath] = useState(location.hash.slice(1))
  const [error, setError] = useState('')
  const [stand, setStand] = useState(0)
  // bước đang làm dở ở luồng chính, để quay lại đúng chỗ
  const [left, setLeft] = useState(() => (isFlow(path) ? path || '/' : '/'))
  function open(user: Me) {
    identify(user)
    setMe(user)
    setError('')
  }
  useEffect(() => {
    const expired = () => setMe(null)
    // đổi khu thì mọi trang tải lại theo khu mới
    const move = () => setStand((n) => n + 1)
    let shown = pageOf(location.hash.slice(1))
    const navigate = () => {
      const next = location.hash.slice(1)
      setPath(next)
      if (isFlow(next)) setLeft(next || '/')
      if (pageOf(next) === shown) return
      shown = pageOf(next)
      window.scrollTo(0, 0)
      document.querySelector('main')?.focus()
    }
    window.addEventListener('expired', expired)
    window.addEventListener('hashchange', navigate)
    window.addEventListener('stand', move)
    const abort = new AbortController()
    let timer: ReturnType<typeof setTimeout>
    const check = () => call<Me>('/auth/me', undefined, abort.signal).then(open).catch((e) => {
      if (abort.signal.aborted) return
      if (e instanceof ServerDown) {
        setError('Đang chờ máy chủ khởi động…')
        timer = setTimeout(check, 2000)
        return
      }
      setMe(null)
      setError(e.message === 'Vui lòng đăng nhập lại' ? '' : e.message)
    })
    check()
    return () => {
      clearTimeout(timer)
      abort.abort()
      window.removeEventListener('expired', expired)
      window.removeEventListener('hashchange', navigate)
      window.removeEventListener('stand', move)
    }
  }, [])
  if (me === undefined) return <main role="status">{error || 'Đang tải…'}</main>
  if (!me) return <div className="gate">
    <main tabIndex={-1} className="login">
      <span className="brand"><Mark />Sơ tán khán đài</span>
      <h1>Đăng nhập</h1>
      <p>Mô phỏng sơ tán và chuẩn bị phiếu cho nhân viên.</p>
      {error && <p role="alert" className="error">{error}</p>}
      <Form className="stack" button="Đăng nhập" save={async (v) => open(await call<Me>('/auth/login', Object.fromEntries(v)))}><Credentials /></Form>
      <p className="note">Chưa có tài khoản thì nhờ người quản lý tài khoản tạo giúp.</p>
    </main>
    <Bowl />
  </div>
  const page = path || '/'
  const duty = page === '/truc'
  const working = (isFlow(page) || duty) && me.role === 'engineer'
  const others = [...OTHERS, ...(me.role === 'admin' ? [['/tai-khoan', 'Tài khoản']] : [])]
  return <div className={working ? 'app working' : 'app'}>
    <header className="top">
      <a className="brand" href="#/"><Mark /><span>Sơ tán khán đài</span></a>
      {me.role === 'engineer' && !isFlow(page) && <a className="button" href={'#' + left}><Icon name="back" />Quay lại mô phỏng</a>}
      {me.role === 'engineer' && !duty && <a className="alarm" href="#/truc"><Icon name="fallen" />Báo vật rơi</a>}
      <details className="menu" key={page}>
        <summary><Icon name="list" />Mục khác</summary>
        <nav aria-label="Các mục khác">{others.map(([href, name]) => <a key={href} href={'#' + href} aria-current={page.startsWith(href) ? 'page' : undefined}>{name}</a>)}
          <span className="note">{ROLES[me.role]}</span>{me.role === 'engineer' && <button onClick={toggleOld}>{showsOld() ? 'Ẩn kết quả cũ' : 'Hiện kết quả cũ'}</button>}<button onClick={() => call('/auth/logout', {}).then(() => {
        location.hash = ''
        setMe(null)
      }).catch((e) => setError(e.message))}>Đăng xuất</button></nav>
      </details>
    </header>
    <main tabIndex={-1}>
      {error && <p role="alert" className="error">{error}</p>}
      <Page key={working && !duty ? '/' : pageOf(page) + stand} path={page} me={me} />
    </main>
  </div>
}
