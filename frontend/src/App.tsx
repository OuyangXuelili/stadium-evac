/** Đăng nhập, chọn khu và chuyển trang.
 * Nhận: địa chỉ trang đang mở. Trả: trang tương ứng. */
import { useEffect, useState } from 'react'
import { call, identify, isActive, ServerDown } from './lib/api'
import type { Headcount, Me, Option, Product, Role, ScenarioPage, ScenarioRow, WholeTier as TierData } from './lib/api'
import { Form, Load } from './lib/Load'
import { Audience } from './pages/Audience'
import { Scenario } from './pages/Scenario'
import { Scenarios } from './pages/Scenarios'
import { SheetList } from './pages/Sheets'
import { StandPage } from './pages/StandPage'
import { WholeTier } from './pages/WholeTier'
import './App.css'

const roles = { admin: 'Quản trị', engineer: 'Kỹ sư', reviewer: 'Người duyệt', viewer: 'Người xem' }
type Member = { id: string; email: string; role: Role }

function Credentials({ create = false }: { create?: boolean }) {
  return <>
    <label><span>Tên đăng nhập</span><input type="text" name="email" required autoComplete="username" autoCapitalize="none" spellCheck={false} maxLength={254} /></label>
    <label><span>{create ? 'Mật khẩu, ít nhất 10 ký tự' : 'Mật khẩu'}</span>
      <input type="password" required name="password" minLength={create ? 10 : 1} maxLength={256} autoComplete={create ? 'new-password' : 'current-password'} /></label>
  </>
}

function Members({ items, me, reload }: { items: Member[]; me: Me; reload: () => void }) {
  const choices = Object.entries(roles).map(([key, name]) => <option key={key} value={key}>{name}</option>)
  return <>
    <h1>Tài khoản</h1>
    <table><thead><tr><th>Tên đăng nhập</th><th>Vai trò</th></tr></thead>
      <tbody>{items.map((m) => <tr key={m.id}><td>{m.email}</td><td>{me.member_id === m.id ? roles[m.role]
        : <Form button="Đổi vai trò" save={async (v) => {
          await call('/members/' + m.id, Object.fromEntries(v), undefined, 'PATCH')
          reload()
        }}><select key={m.role} name="role" aria-label={'Vai trò của ' + m.email} defaultValue={m.role}>{choices}</select></Form>}</td></tr>)}</tbody></table>
    <section className="panel">
      <h2>Thêm tài khoản</h2>
      <Form button="Tạo tài khoản" save={async (v) => {
        await call('/members', Object.fromEntries(v))
        reload()
      }}><Credentials create /><label><span>Vai trò</span><select name="role" defaultValue="viewer">{choices}</select></label></Form>
    </section>
  </>
}

const busy = (options: Option[]) => (options.some(isActive) ? 3000 : 0)

function Page({ path, me }: { path: string; me: Me }) {
  if (path === '/tai-khoan' && me.role === 'admin') return <Load<Member[]> path="/members">{(items, reload) => <Members items={items} me={me} reload={reload} />}</Load>
  if (path === '/ca-tang') return <Load<TierData> path="/product/tier">{(data) => <WholeTier data={data} me={me} />}</Load>
  if (path === '/phieu') return <Load<Option[]> path="/approvals">{(items) => <SheetList items={items} />}</Load>
  if (path === '/khan-gia') return <Load<Headcount[]> path="/headcounts">{(items, reload) => <Audience items={items} me={me} reload={reload} />}</Load>
  const id = path.match(/^\/kich-ban\/(\w+)$/)?.[1]
  if (path !== '/' && path !== '/kich-ban' && !id) return <p>Không tìm thấy trang. <a href="#/">Về trang khán đài</a></p>
  return <Load<Product> path="/product">{(product, reload) => id
    ? <Load<ScenarioPage> path={`/scenarios/${id}`}>{(data) => <Load<Option[]> path={`/scenarios/${id}/comparison`} every={busy}>{(options, again) =>
      <Scenario data={data} options={options} rows={product.rows} me={me} reload={again} />}</Load>}</Load>
    : path === '/' ? <StandPage data={product} me={me} reload={reload} />
    : <Load<Headcount[]> path="/headcounts">{(heads) => <Load<ScenarioRow[]> path="/scenarios">{(items) =>
      <Scenarios items={items} heads={heads} product={product} me={me} />}</Load>}</Load>}</Load>
}

export default function App() {
  const [me, setMe] = useState<Me | null>()
  const [path, setPath] = useState(location.hash.slice(1))
  const [error, setError] = useState('')
  function open(user: Me) {
    identify(user)
    setMe(user)
    setError('')
  }
  useEffect(() => {
    const expired = () => setMe(null)
    const navigate = () => {
      setPath(location.hash.slice(1))
      window.scrollTo(0, 0)
      document.querySelector('main')?.focus()
    }
    window.addEventListener('expired', expired)
    window.addEventListener('hashchange', navigate)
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
    }
  }, [])
  if (me === undefined) return <main role="status">{error || 'Đang tải…'}</main>
  if (!me) return <main tabIndex={-1} className="login">
    <h1>Sơ tán khán đài</h1>
    <p>Mô phỏng sơ tán và chuẩn bị phiếu cho nhân viên.</p>
    {error && <p role="alert" className="error">{error}</p>}
    <Form className="stack" button="Đăng nhập" save={async (v) => open(await call<Me>('/auth/login', Object.fromEntries(v)))}><Credentials /></Form>
  </main>
  const page = path || '/'
  const links = [['/', 'Khán đài'], ['/ca-tang', 'Cả tầng'], ['/khan-gia', 'Khán giả'], ['/kich-ban', 'Kịch bản'], ['/phieu', 'Phiếu'],
    ...(me.role === 'admin' ? [['/tai-khoan', 'Tài khoản']] : [])]
  return <>
    <header className="top">
      <a className="brand" href="#/">Sơ tán khán đài</a>
      <nav>{links.map(([href, name]) => <a key={href} href={'#' + href}
        aria-current={(href === '/' ? page === '/' : page.startsWith(href)) ? 'page' : undefined}>{name}</a>)}</nav>
      <span className="who">{roles[me.role]}<button onClick={() => call('/auth/logout', {}).then(() => {
        location.hash = ''
        setMe(null)
      }).catch((e) => setError(e.message))}>Đăng xuất</button></span>
    </header>
    <main tabIndex={-1}>
      {error && <p role="alert" className="error">{error}</p>}
      <Page key={page} path={page} me={me} />
    </main>
  </>
}
