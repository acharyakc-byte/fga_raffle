import { useState, useEffect, useCallback, useId, cloneElement } from 'react'
import { createPortal } from 'react-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './api'
import { TicketStack, TicketsModal } from './Tickets'
import './styles.css'

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const money = (c) => '$' + (c / 100).toFixed(2).replace(/\.00$/, '')

function nextThursday() {
  const d = new Date(); d.setHours(20, 0, 0, 0)
  while (d.getDay() !== 4 || d < new Date()) d.setDate(d.getDate() + 1)
  return d
}

function confetti() {
  const c = document.createElement('canvas')
  c.style.cssText = 'position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:99'
  c.width = innerWidth; c.height = innerHeight
  document.body.appendChild(c)
  const x = c.getContext('2d'), cols = ['#ff4d6d', '#ffb703', '#7c3aed', '#06d6a0', '#4cc9f0']
  const ps = Array.from({ length: 140 }, () => ({ x: c.width / 2, y: c.height / 3, vx: (Math.random() - .5) * 16, vy: Math.random() * -14 - 2, s: Math.random() * 8 + 4, col: cols[Math.random() * 5 | 0], r: Math.random() * 6 }))
  let t = 0
  ;(function f() {
    x.clearRect(0, 0, c.width, c.height)
    ps.forEach((p) => { p.vy += .35; p.x += p.vx; p.y += p.vy; p.r += .2; x.fillStyle = p.col; x.save(); x.translate(p.x, p.y); x.rotate(p.r); x.fillRect(-p.s / 2, -p.s / 2, p.s, p.s * .6); x.restore() })
    if (++t < 150) requestAnimationFrame(f); else c.remove()
  })()
}

function Countdown() {
  const [now, setNow] = useState(Date.now())
  useEffect(() => { const i = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(i) }, [])
  const s = Math.max(0, (nextThursday() - now) / 1000 | 0)
  const parts = [[s / 86400 | 0, 'days'], [s % 86400 / 3600 | 0, 'hrs'], [s % 3600 / 60 | 0, 'min'], [s % 60, 'sec']]
  return <div className="cd">{parts.map(([n, l]) => <div key={l}><b>{String(n).padStart(2, '0')}</b><small>{l}</small></div>)}</div>
}

const TONES = ['pink', 'yellow', 'blue', 'green']

/* ---------- form field: label above, red * when required, optional hint (same look as the dashboard forms) ---------- */
function Field({ label, required, hint, children }) {
  const id = useId()
  return (
      <div className="field">
        <label className="field-label" htmlFor={id}>{label}{required && <span className="req" aria-hidden="true"> *</span>}</label>
        {cloneElement(children, { id, 'aria-required': required || undefined, 'aria-describedby': hint ? id + '-hint' : undefined })}
        {hint && <p className="field-hint" id={id + '-hint'}>{hint}</p>}
      </div>
  )
}

const ArrowIcon = () => (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
)

/* ---------- raffle details popup (opened by the (i) icon) ---------- */
const fmtDate = (iso) => iso
    ? new Date(iso).toLocaleString(undefined, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric', hour: 'numeric', minute: '2-digit' })
    : 'To be announced'

function RaffleInfoModal({ r, onClose }) {
  useEffect(() => {
    const key = (e) => e.key === 'Escape' && onClose()
    addEventListener('keydown', key)
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => { removeEventListener('keydown', key); document.body.style.overflow = prev }
  }, [onClose])

  return createPortal(
      <div className="modal-bg" onClick={onClose}>
        <div className="modal" role="dialog" aria-modal="true" aria-label={`About ${r.title}`} onClick={(e) => e.stopPropagation()}>
          <div className="modal-head"><b>{r.title}</b><button className="btn g" onClick={onClose} aria-label="Close">✕</button></div>
          <div className="info-body">
            <dl className="info-list">
              <dt>Draw date</dt><dd>{fmtDate(r.draw_at)}</dd>
              <dt>Ticket price</dt><dd>{money(r.price_cents)}</dd>
              <dt>Tickets</dt><dd>{r.cap} in this draw · {r.cap - r.sold} left</dd>
              <dt>Prizes</dt><dd><ol>{r.prizes.map((p, i) => <li key={i}>{p.name}{p.value ? ` – ${p.value}` : ''}</li>)}</ol></dd>
            </dl>
            <h4>Terms and conditions</h4>
            <div className="terms">{r.terms || 'No additional terms for this raffle.'}</div>
          </div>
        </div>
      </div>,
      document.body
  )
}

/* ---------- one raffle card on the public site ---------- */
/* ---------- prizes as a podium (2nd | 1st | 3rd) ---------- */
const ICONS = {
  trophy: <><path d="M6 9H4.5a2.5 2.5 0 0 1 0-5H6" /><path d="M18 9h1.5a2.5 2.5 0 0 0 0-5H18" /><path d="M4 22h16" /><path d="M10 14.66V17c0 .55-.47.98-.97 1.21C7.85 18.75 7 20.24 7 22" /><path d="M14 14.66V17c0 .55.47.98.97 1.21C16.15 18.75 17 20.24 17 22" /><path d="M18 2H6v7a6 6 0 0 0 12 0V2Z" /></>,
  medal: <><path d="M7.21 15 2.66 7.14a2 2 0 0 1 .13-2.2L4.4 2.8A2 2 0 0 1 6 2h12a2 2 0 0 1 1.6.8l1.6 2.14a2 2 0 0 1 .14 2.2L16.79 15" /><path d="M11 12 5.12 2.2" /><path d="m13 12 5.88-9.8" /><path d="M8 7h8" /><circle cx="12" cy="17" r="5" /></>,
  award: <><circle cx="12" cy="8" r="6" /><path d="M15.477 12.89 17 22l-5-3-5 3 1.523-9.11" /></>,
}
const Icon = ({ name, size = 20 }) => (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{ICONS[name]}</svg>
)
const Chevron = () => (
    <svg className="chev" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="m6 9 6 6 6-6" /></svg>
)
const ORDINAL = ['1st', '2nd', '3rd']
const TIER = ['gold', 'silver', 'bronze']
const TIER_ICON = ['trophy', 'medal', 'award']
const fmtShort = (iso) => iso ? new Date(iso + 'T00:00:00').toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' }) : ''

function Podium({ prizes }) {
  const top = prizes.slice(0, 3), rest = prizes.slice(3)
  const order = top.length >= 3 ? [1, 0, 2] : top.length === 2 ? [1, 0] : [0]   // 2nd | 1st | 3rd
  if (!top.length) return null
  return (
      <div className="podium-wrap">
        <div className="podium">
          {order.map((i) => (
              <div className={'podium-col ' + TIER[i]} key={i}>
                <span className="podium-icon"><Icon name={TIER_ICON[i]} size={i === 0 ? 22 : 18} /></span>
                <b className="podium-value">{top[i].value || top[i].name}</b>
                <span className="podium-name">{top[i].value ? top[i].name : `${ORDINAL[i]} prize`}</span>
                <div className="podium-bar"><span>{i + 1}</span></div>
              </div>
          ))}
        </div>
        {rest.length > 0 && (
            <ul className="podium-rest">
              {rest.map((p, j) => <li key={j}><b>{j + 4}th</b> {p.name}{p.value ? ` – ${p.value}` : ''}</li>)}
            </ul>
        )}
      </div>
  )
}

function RaffleCard({ r }) {
  const queryClient = useQueryClient()   // the shared cache of data fetched from the server
  const [q, setQ] = useState(1), [first, setFirst] = useState(''), [last, setLast] = useState(''), [email, setEmail] = useState('')
  const [err, setErr] = useState(''), [busy, setBusy] = useState(false)
  const [done, setDone] = useState(null)   // last purchase: { email, emailed, tickets: [{number, name}] }
  const [open, setOpen] = useState(null)   // null = closed, otherwise { email, tickets } (tickets null = ask for the email first)

  const [showDetails, setShowDetails] = useState(false)   // raffle details popup (the (i) icon)
  const left = r.cap - r.sold
  const qty = Math.max(1, Math.min(q, left))
  const info = { title: r.title, tone: r.tone, price: r.price_cents, prizes: r.prizes }
  const name = `${first.trim()} ${last.trim()}`.trim()          // the API takes one name field
  const ready = Boolean(first.trim() && last.trim() && email.trim())

  async function buy() {
    setErr(''); setDone(null); setBusy(true)
    try {
      const res = await api.buy(r.id, { name, email, qty })   // the server emails the PDF before it answers
      setDone({ email, emailed: res.emailed, tickets: res.tickets.map((n) => ({ number: n, name })) })
      confetti(); queryClient.invalidateQueries({ queryKey: ['raffles'] })   // "the raffle list is out of date: fetch it again"
    } catch (e) { setErr(e.message) }
    setBusy(false)
  }

  return (
      <div className="raffle-card">
        <div className="raffle-head">
          <div>
            <div className="raffle-titlerow">
              <h3 className="raffle-title">{r.title}</h3>
              <button className="info-btn" aria-label={`More about ${r.title}`} title="Draw date and terms" onClick={() => setShowDetails(true)}>i</button>
            </div>
            {r.subtitle && <p className="raffle-sub">{r.subtitle}</p>}
          </div>
          <div className="price-pill">{money(r.price_cents)}<small>per ticket</small></div>
        </div>
        <div className="raffle-body">
          <Podium prizes={r.prizes} />
          <details className="acc">
            <summary className="acc-head">
              <span className="acc-title">Get your tickets</span>
              <span className="acc-right">
            <span className={'pill' + (left <= 10 ? ' low' : '')}>{left < 1 ? 'Sold out' : `${left} left`}</span>
            <Chevron />
          </span>
            </summary>
            <div className="acc-body">
              <div className="form-stack">
                <div className="form-grid">
                  <Field label="First name" required><input autoComplete="given-name" value={first} onChange={(e) => setFirst(e.target.value)} /></Field>
                  <Field label="Last name" required><input autoComplete="family-name" value={last} onChange={(e) => setLast(e.target.value)} /></Field>
                </div>
                <Field label="Email address" required hint="Your tickets are emailed to this address as a PDF.">
                  <input type="email" autoComplete="email" placeholder="you@example.com" value={email} onChange={(e) => setEmail(e.target.value)} />
                </Field>
                {left > 1 && (
                    <div className="field">
                      <span className="field-label">Number of tickets</span>
                      <div className="chips">
                        {[1, 3, 5, 10].filter((n) => n <= left).map((n) => (
                            <button key={n} className={'chip' + (qty === n ? ' on' : '')} onClick={() => setQ(n)}>{n}</button>
                        ))}
                      </div>
                    </div>
                )}
              </div>
              <div className="form-foot">
                <div className="buyrow">
                  <div className="qty"><button aria-label="One fewer ticket" onClick={() => setQ(Math.max(1, qty - 1))}>−</button><b>{qty}</b><button aria-label="One more ticket" onClick={() => setQ(Math.min(left, qty + 1))}>+</button></div>
                  <button className="btn buybtn" disabled={busy || !ready || left < 1} onClick={buy}>
                    {busy ? 'Booking…' : left < 1 ? 'Sold out' : <>{`Buy ${qty} ticket${qty > 1 ? 's' : ''} · ${money(qty * r.price_cents)}`}<ArrowIcon /></>}
                  </button>
                </div>
                {left > 0 && !ready && <p className="muted hint">Complete the fields marked * to continue</p>}
              </div>
              <p className="muted hint">{r.sold} of {r.cap} tickets sold · tickets are emailed as a PDF</p>
              {err && <p className="err">{err}</p>}
              {done && done.emailed && <p className="notice ok">✓ Your tickets were sent to {done.email} as a PDF. Check your spam folder if you can’t see it.</p>}
              {done && !done.emailed && (
                  <>
                    <p className="notice warn">Your tickets are booked, but we couldn’t email them just now. Open them below and choose “Email my tickets again”.</p>
                    <TicketStack tickets={done.tickets} info={info} onOpen={() => setOpen({ email: done.email, tickets: done.tickets })} />
                  </>
              )}
              <button className="btn g" style={{ width: '100%', marginTop: 10 }} onClick={() => setOpen({ email, tickets: null })}>View My Tickets</button>
            </div>
          </details>
          {showDetails && <RaffleInfoModal r={r} onClose={() => setShowDetails(false)} />}
          {open && <TicketsModal info={info} initialEmail={open.email} initialTickets={open.tickets}
                                 onSendCode={(em) => api.sendCode(r.id, em)} onLookup={(em, code) => api.myTickets(r.id, em, code).then((x) => x.tickets)} onResend={(em) => api.resend(em, r.id)} onClose={() => setOpen(null)} />}
          {r.last_winners.length > 0 && (
              <details className="acc">
                <summary className="acc-head">
                  <span className="acc-title">Last draw</span>
                  <span className="acc-right"><span className="acc-date">{fmtShort(r.last_date)}</span><Chevron /></span>
                </summary>
                <div className="acc-body">
                  <table><tbody>{r.last_winners.map((w) => <tr key={w.prize}><td>{w.prize}</td><td>#{w.number}</td><td>{w.name}</td></tr>)}</tbody></table>
                </div>
              </details>
          )}
        </div>
      </div>
  )
}

function Public() {
  // useQuery = "get this data from the server and keep it up to date for me"
  const { data: list, isError, failureCount, refetch } = useQuery({
    queryKey: ['raffles'],      // the name of this data in the cache
    queryFn: api.raffles,       // the function that fetches it
    retry: 20,                  // if it fails (e.g. the free server is asleep) try up to 20 more times...
    retryDelay: 4000,           // ...waiting 4 seconds between tries
    refetchInterval: 30_000,    // quietly refresh every 30 seconds so "tickets left" stays current
  })

  if (!list) return (
      <main>
        <p className="muted">
          {isError ? 'We couldn’t reach the server. Please try again in a minute.'
              : failureCount > 0 ? 'Waking up the server… this can take up to a minute.'
                  : 'Loading…'}
        </p>
        {isError && <button className="btn" onClick={() => refetch()}>Try again</button>}
      </main>
  )

  return (
      <main>
        <nav><div className="logo"><img style={{ height: '60px' }} src='https://fga.syntacks.au/fga-logo.png' alt="FGA" /></div></nav>
        <h1>Win big in every <span className="grad">Raffle</span></h1>
        <p className="muted">Every ticket is a chance to win. More tickets, better odds.</p>
        {/* <div className="card"><b>Next draw in</b><div style={{ height: 8 }} /><Countdown /></div> */}
        {list.length === 0 && <p className="muted">No raffles are running right now. Please check back soon!</p>}
        <div className="raffles">{list.map((r) => <RaffleCard key={r.id} r={r} />)}</div>
      </main>
  )
}

/* ---------- admin ---------- */
const norm = (r) => ({ ...r, price: String(r.price_cents / 100) })   // keep the price as text while typing

function Admin() {
  const [token, setToken] = useState(() => sessionStorage.getItem('tok') || '')
  const [pw, setPw] = useState(''), [list, setList] = useState(null), [msg, setMsg] = useState('')
  const [note, setNote] = useState({}), [sales, setSales] = useState({})
  const [show, setShow] = useState(null), [busy, setBusy] = useState(false)

  const load = useCallback(() => api.adminRaffles(token).then((l) => setList(l.map(norm))).catch(() => { setToken(''); sessionStorage.removeItem('tok') }), [token])
  useEffect(() => { if (token) load() }, [token, load])

  const patch = (id, p) => setList((l) => l.map((r) => r.id === id ? { ...r, ...p } : r))
  const say = (id, t) => setNote((n) => ({ ...n, [id]: t }))
  const setPrize = (r, i, k, v) => patch(r.id, { prizes: r.prizes.map((p, j) => j === i ? { ...p, [k]: v } : p) })

  async function login() {
    try { const r = await api.login(pw); sessionStorage.setItem('tok', r.token); setToken(r.token); setMsg('') }
    catch (e) { setMsg(e.message) }
  }
  async function addRaffle() {
    try { const r = await api.addRaffle(token); setList((l) => [...l, norm(r)]) } catch (e) { setMsg(e.message) }
  }
  async function save(r) {
    try {
      const fresh = await api.saveRaffle(token, r.id, {
        title: r.title, subtitle: r.subtitle, price_cents: Math.round(parseFloat(r.price) * 100) || 0,
        cap: r.cap, tone: r.tone, active: r.active, draw_at: r.draw_at || null, terms: r.terms || '', prizes: r.prizes.filter((p) => p.name.trim()),
      })
      patch(r.id, norm(fresh)); say(r.id, 'Saved ✓'); return true
    } catch (e) { say(r.id, e.message); return false }
  }
  async function remove(r) {
    if (!confirm(`Delete "${r.title}"?`)) return
    try { await api.deleteRaffle(token, r.id); setList((l) => l.filter((x) => x.id !== r.id)) } catch (e) { say(r.id, e.message) }
  }
  async function toggleSales(r) {
    if (sales[r.id]) return setSales((s) => ({ ...s, [r.id]: null }))
    try { const t = await api.tickets(token, r.id); setSales((s) => ({ ...s, [r.id]: t })) } catch (e) { say(r.id, e.message) }
  }
  async function draw(r) {
    if (busy || !confirm(`Run the draw for "${r.title}"? This closes the current round and starts a new one.`)) return
    setBusy(true)
    if (!(await save(r))) { setBusy(false); return }
    try {
      const res = await api.draw(token, r.id)  // winners are chosen on the server; the UI just plays them back
      for (const w of [...res.results].reverse()) {
        for (let k = 0; k < 22; k++) { setShow({ title: r.title, prize: w.prize, n: res.all_numbers[Math.random() * res.all_numbers.length | 0] }); await sleep(60 + k * 9) }
        setShow({ title: r.title, prize: w.prize, n: w.number, name: w.name, lock: true }); confetti(); await sleep(2000)
      }
    } catch (e) { say(r.id, e.message) }
    setShow(null); setBusy(false); setSales((s) => ({ ...s, [r.id]: null }))
    const fresh = (await api.adminRaffles(token).catch(() => [])).find((x) => x.id === r.id)   // refresh only this raffle
    if (fresh) patch(r.id, norm(fresh))
  }

  if (!token) return (
      <main><nav><div className="logo">🔒 Admin</div><a className="l" href="#">Back to site</a></nav>
        <div className="card"><Field label="Admin password" required><input type="password" autoComplete="current-password" value={pw} onChange={(e) => setPw(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && login()} /></Field>
          <button className="btn" style={{ marginTop: 16 }} onClick={login}>Enter</button>{msg && <p className="err">{msg}</p>}</div></main>
  )
  if (!list) return <main><p className="muted">Loading…</p></main>

  return (
      <main>
        <nav><div className="logo">⚙️ Admin</div><a className="l" href="#" style={{ marginLeft: 16 }}>Back to site</a></nav>
        {show && <div className="stage"><div>{show.title} · {show.prize}</div><div className={'n ' + (show.lock ? 'lock' : '')}>#{show.n}</div><div>{show.name || 'Drawing…'}</div></div>}
        <button className="btn" onClick={addRaffle}>+ Add raffle</button> <span className="err">{msg}</span>

        {list.map((r) => (
            <div className="card admin-raffle" key={r.id}>
              <div className="row"><b>{r.title || 'Untitled'} {!r.active && <span className="muted">(hidden)</span>}</b>
                <span className="muted" style={{ textAlign: 'right' }}>{r.sold}/{r.cap} sold · {money(r.sold * r.price_cents)}</span></div>
              <div className="form-stack">
                <div className="form-grid">
                  <Field label="Title" required><input value={r.title} onChange={(e) => patch(r.id, { title: e.target.value })} /></Field>
                  <Field label="Subtitle"><input value={r.subtitle} onChange={(e) => patch(r.id, { subtitle: e.target.value })} /></Field>
                </div>
                <div className="form-grid">
                  <Field label="Ticket price ($)" required><input type="number" min="1" step="0.5" value={r.price} onChange={(e) => patch(r.id, { price: e.target.value })} /></Field>
                  <Field label="Tickets per draw" required><input type="number" min="1" value={r.cap} onChange={(e) => patch(r.id, { cap: +e.target.value || 1 })} /></Field>
                  <Field label="Ticket colour"><select value={r.tone} onChange={(e) => patch(r.id, { tone: e.target.value })}>{TONES.map((t) => <option key={t} value={t}>{t}</option>)}</select></Field>
                </div>
                <div className="form-grid">
                  <Field label="Draw date and time" hint="Leave empty to show “To be announced”."><input type="datetime-local" value={r.draw_at || ''} onChange={(e) => patch(r.id, { draw_at: e.target.value })} /></Field>
                </div>
                <Field label="Terms and conditions" hint="Shown in the (i) popup on the website. One term per line.">
                  <textarea rows={5} placeholder="e.g. Winners are notified by email." value={r.terms || ''} onChange={(e) => patch(r.id, { terms: e.target.value })} />
                </Field>
              </div>
              <label className="chk"><input type="checkbox" checked={r.active} onChange={(e) => patch(r.id, { active: e.target.checked })} /> Visible on website</label>
              <b className="sect">Prizes (top = 1st)</b>
              {r.prizes.map((p, i) => (
                  <div className="prize-row" key={i}>
                    <Field label="Prize name"><input value={p.name} onChange={(e) => setPrize(r, i, 'name', e.target.value)} /></Field>
                    <Field label="What they win"><input value={p.value} onChange={(e) => setPrize(r, i, 'value', e.target.value)} /></Field>
                    <button className="btn g iconbtn" aria-label="Remove prize" onClick={() => patch(r.id, { prizes: r.prizes.filter((_, j) => j !== i) })}>✕</button>
                  </div>
              ))}
              <button className="btn g" onClick={() => patch(r.id, { prizes: [...r.prizes, { name: `${['1st', '2nd', '3rd'][r.prizes.length] || r.prizes.length + 1 + 'th'} Prize`, value: '' }] })}>+ Add prize</button>
              <div className="row actions">
                <button className="btn" onClick={() => save(r)}>Save</button>
                <button className="btn" disabled={busy || !r.sold} onClick={() => draw(r)}>🎰 Run draw</button>
                <button className="btn g" onClick={() => toggleSales(r)}>{sales[r.id] ? 'Hide sales' : 'View sales'}</button>
                <button className="btn g" onClick={() => remove(r)}>Delete</button>
              </div>
              {note[r.id] && <p className={note[r.id].includes('✓') ? 'muted' : 'err'}>{note[r.id]}</p>}
              {sales[r.id] && (
                  <div className="tw"><table><thead><tr><th>#</th><th>Name</th><th>Email</th></tr></thead>
                    <tbody>{sales[r.id].map((t) => <tr key={t.number}><td>{t.number}</td><td>{t.name}</td><td>{t.email}</td></tr>)}</tbody></table></div>
              )}
            </div>
        ))}
      </main>
  )
}

export default function App() {
  const [hash, setHash] = useState(location.hash)
  useEffect(() => { const f = () => setHash(location.hash); addEventListener('hashchange', f); return () => removeEventListener('hashchange', f) }, [])
  return hash === '#admin' ? <Admin /> : <Public />
}