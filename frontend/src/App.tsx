import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { call, describe, identify, isDrawing, ServerDown } from './lib/api'
import type { Item, Me, Overview as OverviewData, Role, Scenario, Version } from './lib/api'
import { Import } from './pages/Import'
import { Overview, Plan } from './pages/Overview'
import { Results } from './pages/Results'
import { Setup } from './pages/Setup'
import { Steps } from './components/Steps'
import './App.css'

const roles = { admin: 'Quản trị', engineer: 'Kỹ sư', reviewer: 'Người duyệt', viewer: 'Người xem' }
type Member = { id: string; email: string; role: Role }
type VenueData = { venue: Item; stands: Item[] }
type StandData = { stand: Item & { venue_id: string; current_id: string }; versions: Version[]; scenarios: Scenario[] }
type ScenarioData = { scenario: Scenario; version: Version; stale: boolean }

function Form({ children, button, save }: {
  children: ReactNode; button: string; save: (values: FormData) => Promise<void>
}) {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  return <form className="entry" onSubmit={async e => {
    e.preventDefault()
    const form = e.currentTarget
    setBusy(true)
    setError('')
    try {
      await save(new FormData(form))
      form.reset()
    } catch (err) { setError((err as Error).message) }
    finally { setBusy(false) }
  }}>
    {children}
    <button className="primary" disabled={busy}>{busy ? 'Đang gửi…' : button}</button>
    {error && <p role="alert" className="error">{error}</p>}
  </form>
}

function Credentials({ create = false }: { create?: boolean }) {
  return <>
    <label>Tên đăng nhập<input type="text" name="email" required autoComplete="username" autoCapitalize="none" spellCheck={false} maxLength={254} /></label>
    <label>{create ? 'Mật khẩu (ít nhất 10 ký tự)' : 'Mật khẩu'}
      <input type="password" required name="password" minLength={create ? 10 : 1} maxLength={256}
        autoComplete={create ? 'new-password' : 'current-password'} /></label>
  </>
}

function Load<T>({ path, children }: { path: string; children: (data: T, reload: () => void) => ReactNode }) {
  const [data, setData] = useState<T>()
  const [error, setError] = useState('')
  const [revision, setRevision] = useState(0)
  const reload = () => setRevision(r => r + 1)
  useEffect(() => {
    const abort = new AbortController()
    call<T>(path, undefined, abort.signal).then(value => {
      setData(value)
      setError('')
    }).catch(e => { if (!abort.signal.aborted) setError(e.message) })
    return () => abort.abort()
  }, [path, revision])
  if (error) return <p role="alert" className="error">{error} <button onClick={reload}>Thử lại</button></p>
  return data ? children(data, reload) : <p role="status">Đang tải…</p>
}

function Directory({ items, type, create }: { items: Item[]; type: string; create?: string }) {
  const label = type === 'venues' ? 'sân' : 'khán đài'
  return <>
    {items.length ? <ul className="directory">{items.map(i =>
      <li key={i.id}><a className="card" href={`#/${type}/${i.id}`}>{i.name}</a></li>)}</ul> : <p>Chưa có {label}.</p>}
    {create && <Form button={'Thêm ' + label} save={async values => {
      const item = await call<Item>(create, Object.fromEntries(values))
      location.hash = '/' + type + '/' + item.id
    }}><label>Tên {label}<input type="text" required name="name" maxLength={120} /></label></Form>}
  </>
}

function StandPage({ data, reload, engineer }: { data: StandData; reload: () => void; engineer: boolean }) {
  const { stand, versions, scenarios } = data
  const [editing, setEditing] = useState<string | null>(null)
  const [error, setError] = useState('')
  const current = versions.find(v => v.id === stand.current_id)
  const editor = versions.find(v => v.id === editing)
  return <>
    <a href={'#/venues/' + stand.venue_id}>Quay lại sân</a>
    <h1>Khán đài {stand.name}</h1>
    <Steps at={current ? 1 : 0} />
    {current && <section className="card current">
      <h2>Mặt bằng đang dùng</h2>
      <p className="note">{describe(current.spec)}</p>
      <Plan spec={current.spec} label={`Mặt bằng ${stand.name}`} />
      {engineer && editing !== 'scenario' && <button className="primary" onClick={() => setEditing('scenario')}>Lập kịch bản</button>}
    </section>}
    {editing === 'scenario' && current && <section className="card">
      <h2>Kịch bản mới</h2>
      <Setup version={current} onSaved={id => { location.hash = '/scenarios/' + id }} />
    </section>}
    {scenarios.length > 0 && <>
      <h2>Kịch bản</h2>
      <ul className="directory">{scenarios.map(s => <li key={s.id}><a className="card" href={'#/scenarios/' + s.id}>{s.name}
        <small>{s.people} người · {s.blocked.length ? 'chặn cửa ' + s.blocked.join(', ') : 'mở hết cửa'}{s.version_id !== current?.id && ' · mặt bằng cũ'}</small>
      </a></li>)}</ul>
    </>}
    {error && <p className="error" role="alert">{error}</p>}
    {versions.length > 0 && <>
      <h2>Các phiên bản mặt bằng</h2>
      {versions.map((v, index) => <section key={v.id} className="version">
        <strong>Bản {versions.length - index} · {v.id === current?.id ? 'Đang dùng' : v.confirmed_at ? 'Bản cũ' : 'Nháp'}</strong>
        <p>{describe(v.spec)}</p>
        {!v.confirmed_at && <div className="draft"><Plan spec={v.spec} label={`Mặt bằng bản ${versions.length - index}`} /></div>}
        {engineer && !v.confirmed_at && <div className="actions">
          <button className="primary" onClick={async () => {
            try {
              await call('/stand-versions/' + v.id + '/confirm', {})
              setEditing(null)
              setError('')
              reload()
            } catch (e) { setError((e as Error).message) }
          }}>Xác nhận bản {versions.length - index}</button>
          {!isDrawing(v.spec) && <button onClick={() => setEditing(v.id)}>Sửa kích thước</button>}
          {current && <small>Phiếu của bản đang dùng sẽ lỗi thời.</small>}
        </div>}
      </section>)}
    </>}
    {engineer && <section className="card add">
      <h2>{versions.length ? 'Đổi mặt bằng' : 'Tạo mặt bằng'}</h2>
      <p className="note">{versions.length ? 'Bản mới là bản nháp, chỉ dùng sau khi bạn xác nhận.' : 'Chọn một trong hai cách.'}</p>
      <div className="tabs" role="group" aria-label="Cách tạo mặt bằng">
        <button aria-pressed={editing === 'file'} onClick={() => setEditing('file')}>Nhập bản vẽ DXF</button>
        <button aria-pressed={editing === 'new'} onClick={() => setEditing('new')}>Nhập kích thước</button>
      </div>
      {editing === 'file' && <Import standId={stand.id} onSaved={() => { setEditing(null); reload() }} />}
      {(editing === 'new' || editor) && <Setup key={editing} initial={current?.spec} standId={stand.id}
        version={editor} onSaved={() => { setEditing(null); reload() }} />}
    </section>}
  </>
}

function Page({ path, me }: { path: string; me: Me }) {
  const engineer = me.role === 'engineer'
  if (path === '/overview') return <Load<OverviewData> path={path}>{data => <Overview data={data} me={me} />}</Load>
  if (path === '/venues') return <Load<Item[]> path={path}>{items => <>
    <h1>Danh sách sân</h1>
    <Directory items={items} type="venues" create={engineer ? path : undefined} />
  </>}</Load>
  if (path === '/members' && me.role === 'admin') return <Load<Member[]> path={path}>{(items, reload) => <>
    <h1>Tài khoản trong đơn vị</h1>
    <Form button="Tạo tài khoản" save={async values => {
      await call(path, Object.fromEntries(values))
      reload()
    }}>
      <Credentials create />
      <label>Vai trò<select name="role" defaultValue="viewer">
        {Object.entries(roles).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
      </select></label>
    </Form>
    <table><thead><tr><th>Email</th><th>Vai trò</th></tr></thead>
      <tbody>{items.map(m => <tr key={m.email}><td>{m.email}</td><td>{me.member_id === m.id ? roles[m.role] : <Form button="Đổi vai trò" save={async values => {
          await call('/members/' + m.id, Object.fromEntries(values), undefined, 'PATCH')
          reload()
        }}><select key={m.role} name="role" aria-label={'Vai trò của ' + m.email} defaultValue={m.role}>
          {Object.entries(roles).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
        </select></Form>}</td></tr>)}</tbody>
    </table>
  </>}</Load>
  if (path === '/archive' || path === '/approvals') return <>
    <h1>{path === '/archive' ? 'Phương án trước nâng cấp' : 'Phiếu phân luồng'}</h1>
    <Results me={me} source={path} />
  </>
  if (/^\/venues\/\w+$/.test(path)) return <Load<VenueData> path={path}>{({ venue, stands }) => <>
    <h1>{venue.name}</h1>
    <h2>Khán đài</h2>
    <Directory items={stands} type="stands" create={engineer ? path + '/stands' : undefined} />
  </>}</Load>
  if (/^\/stands\/\w+$/.test(path)) return <Load<StandData> path={path}>{(data, reload) =>
    <StandPage data={data} reload={reload} engineer={engineer} />}</Load>
  if (/^\/scenarios\/\w+$/.test(path)) return <Load<ScenarioData> path={path}>{data => <>
    <a href={'#/stands/' + data.version.stand_id}>Quay lại khán đài</a>
    <h1>{data.scenario.name}</h1>
    <p>{data.scenario.people} khán giả · {data.scenario.blocked.length ? 'Chặn cửa ' + data.scenario.blocked.join(', ') : 'Mở hết cửa'}</p>
    {data.stale && <p className="error">Khán đài đã có bản mới. Kịch bản này chỉ để đối chiếu.</p>}
    <Results me={me} source={path + '/comparison'} {...data} />
  </>}</Load>
  return <p>Không tìm thấy trang.</p>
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
    const check = () => call<Me>('/auth/me', undefined, abort.signal).then(open).catch(e => {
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
  if (!me) return <main tabIndex={-1}>
    {error && <p role="alert" className="error">{error}</p>}
    <section className="login card">
      <h1>Mô phỏng sơ tán khán đài</h1>
      <p className="note">Thử trước các phương án thoát người và chọn cách nhanh nhất.</p>
      <Form button="Đăng nhập" save={async values => open(await call<Me>('/auth/login', Object.fromEntries(values)))}>
        <Credentials />
      </Form>
    </section>
  </main>
  const page = path || '/overview'
  const section = /^\/(venues|stands|scenarios)/.test(page) ? '/venues' : page
  const links = [
    ['/overview', 'Tổng quan'],
    ['/venues', 'Sân và khán đài'],
    ['/approvals', me.role === 'reviewer' ? 'Duyệt phiếu' : 'Phiếu phân luồng'],
    ['/archive', 'Kho cũ'],
    ...(me.role === 'admin' ? [['/members', 'Tài khoản']] : []),
  ]
  return <div className="shell">
    <aside>
      <strong className="brand">Sơ tán khán đài</strong>
      <nav>{links.map(([href, name]) =>
        <a key={href} href={'#' + href} aria-current={section === href ? 'page' : undefined}>{name}</a>)}</nav>
      <div className="who">
        <small>{roles[me.role]}</small>
        <button onClick={() => call('/auth/logout', {}).then(() => {
          location.hash = ''
          setMe(null)
        }).catch(e => setError(e.message))}>Đăng xuất</button>
      </div>
    </aside>
    <main tabIndex={-1}>
      {error && <p role="alert" className="error">{error}</p>}
      <Page key={page} path={page} me={me} />
    </main>
  </div>
}
