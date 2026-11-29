import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import './ticket.css'

const pad = (n) => String(n).padStart(6, '0')
const money = (c) => '$' + (c / 100).toFixed(2).replace(/\.00$/, '')
const ORD = ['1st', '2nd', '3rd']

/** info = { title, tone, price (cents), prizes: [{name, value}] } comes from the raffle card. */
export function Ticket({ number, name = '', info, tilt, delay }) {
  const no = pad(number)
  return (
    <div className={'ticket-wrap' + (delay != null ? ' t-in' : '')} style={{ '--tilt': tilt != null ? tilt + 'deg' : undefined, animationDelay: delay != null ? delay + 'ms' : undefined }}>
      <article className={'ticket ' + (info.tone || 'pink')}>
        <aside className="t-stub">
          <span className="t-label">Keep this stub</span>
          <div className="t-stubno"><small>No.</small><b>{no}</b></div>
          <div className="t-fields"><span>{name}</span><span>&nbsp;</span></div>
          <span className="t-stubprice">{money(info.price)}</span>
        </aside>
        <section className="t-main">
          <div className="t-head"><span className="t-star">★</span><h2>FGA Raffle</h2><span className="t-star">★</span></div>
          <p className="t-sub">{info.title}</p>
          <div className="t-body">
            <ol className="t-prizes">{info.prizes.slice(0, 3).map((p, i) => <li key={i}><b>{ORD[i]}</b> {p.value || p.name}</li>)}</ol>
            <div className="t-seal"><b>{money(info.price)}</b><small>per ticket</small></div>
          </div>
          <div className="t-foot">
            <div className="t-no">No. <b>{no}</b></div>
            <div className="t-barcode" aria-hidden="true" />
            <p className="t-fine">Need not be present to win. Winners notified by email. Void where prohibited.</p>
          </div>
        </section>
      </article>
    </div>
  )
}

/** Stack of the latest 3 tickets ([{number, name}]). Click to open the full list. */
export function TicketStack({ tickets, info, onOpen }) {
  const top = tickets.slice(-3)
  const tilts = [-2.5, 2, -1]
  return (
    <button className="stack" onClick={onOpen} aria-label={`View all ${tickets.length} tickets`}>
      <div className="stack-cards">
        {top.map((t, j) => (
          <div className="stack-item" key={t.number} style={{ '--i': top.length - 1 - j, '--r': tilts[j % 3] + 'deg' }}>
            <Ticket number={t.number} name={t.name} info={info} />
          </div>
        ))}
      </div>
      <span className="stack-cta">🎟️ {tickets.length} ticket{tickets.length > 1 ? 's' : ''} · tap to view all</span>
    </button>
  )
}

/**
 * Popup. With initialTickets it opens straight on the list (used right after a purchase whose email failed).
 * Otherwise: 1) ask for the email, 2) email a 6-digit code (onSendCode), 3) check it and list the tickets (onLookup).
 * onResend(email) emails the PDF again.
 */
export function TicketsModal({ info, initialEmail = '', initialTickets = null, onSendCode, onLookup, onResend, onClose }) {
  const [email, setEmail] = useState(initialEmail)
  const [found, setFound] = useState(initialEmail)       // the email the listed tickets belong to
  const [list, setList] = useState(initialTickets)       // null until the code has been checked
  const [sent, setSent] = useState(false), [code, setCode] = useState('')
  const [busy, setBusy] = useState(false), [msg, setMsg] = useState(''), [bad, setBad] = useState(false)
  const [wait, setWait] = useState(0), [cwait, setCwait] = useState(0)   // cooldowns: resend PDF, send a new code

  useEffect(() => {
    const key = (e) => e.key === 'Escape' && onClose()
    addEventListener('keydown', key)
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => { removeEventListener('keydown', key); document.body.style.overflow = prev }
  }, [onClose])

  useEffect(() => { if (wait > 0) { const t = setTimeout(() => setWait(wait - 1), 1000); return () => clearTimeout(t) } }, [wait])
  useEffect(() => { if (cwait > 0) { const t = setTimeout(() => setCwait(cwait - 1), 1000); return () => clearTimeout(t) } }, [cwait])

  const start = () => { setBusy(true); setMsg(''); setBad(false) }
  const fail = (e) => { setBad(true); setMsg(e.message) }

  async function sendCode() {
    start()
    try {
      await onSendCode(email.trim())
      setSent(true); setCode(''); setCwait(30)
      setMsg(`If ${email.trim()} has tickets for this raffle, we’ve emailed it a 6-digit code. It expires in 10 minutes.`)
    } catch (e) { fail(e) }
    setBusy(false)
  }

  async function verify() {
    start()
    try {
      const t = await onLookup(email.trim(), code.trim())
      if (t.length) { setList(t); setFound(email.trim()); setMsg('') }
      else { setBad(true); setMsg('No tickets found for that email address on this raffle.') }
    } catch (e) { fail(e) }
    setBusy(false)
  }

  async function send() {
    start()
    try { await onResend(found); setMsg(`Tickets sent to ${found} as a PDF. Check your spam folder if you don’t see them.`); setWait(60) }
    catch (e) { fail(e) }
    setBusy(false)
  }

  const reset = () => { setList(null); setSent(false); setCode(''); setMsg(''); setBad(false); setWait(0); setCwait(0) }
  const title = list ? ` · your tickets (${list.length})` : ' · view my tickets'

  return createPortal(
    <div className="modal-bg" onClick={onClose}>
      <div className="modal" role="dialog" aria-modal="true" aria-label="Your tickets" onClick={(e) => e.stopPropagation()}>
        <div className="modal-head"><b>{info.title}{title}</b><button className="btn g" onClick={onClose} aria-label="Close">✕</button></div>

        {list !== null ? (
          <>
            <div className="modal-list">
              {list.map((t, i) => <Ticket key={t.number} number={t.number} name={t.name} info={info} tilt={i % 2 ? .5 : -.5} delay={Math.min(i, 8) * 60} />)}
            </div>
            <div className="modal-foot">
              <button className="btn" disabled={busy || wait > 0} onClick={send}>
                {busy ? 'Sending…' : wait > 0 ? `Send again in ${wait}s` : '✉️ Email my tickets again'}
              </button>
              <button className="btn g" onClick={reset}>Use a different email</button>
              <span className={bad ? 'err' : 'muted'} style={{ flexBasis: '100%' }}>{msg || `PDF will be sent to ${found}`}</span>
            </div>
          </>
        ) : !sent ? (
          <div className="modal-form">
            <label htmlFor="mt-email">Enter the email address you used to buy your tickets. We’ll email you a 6-digit code to confirm it’s you.</label>
            <input id="mt-email" type="email" placeholder="you@example.com" autoFocus value={email}
              onChange={(e) => setEmail(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && email.trim() && !busy && sendCode()} />
            <button className="btn" disabled={busy || !email.trim()} onClick={sendCode}>{busy ? 'Sending…' : 'Send me a code'}</button>
            {msg && <span className={bad ? 'err' : 'muted'}>{msg}</span>}
          </div>
        ) : (
          <div className="modal-form">
            <label htmlFor="mt-code">Enter the 6-digit code we emailed to {email.trim()}.</label>
            <input id="mt-code" className="code-input" inputMode="numeric" autoComplete="one-time-code" maxLength={6} placeholder="······" autoFocus value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))} onKeyDown={(e) => e.key === 'Enter' && code.length === 6 && !busy && verify()} />
            <button className="btn" disabled={busy || code.length !== 6} onClick={verify}>{busy ? 'Checking…' : 'View my tickets'}</button>
            <div className="row">
              <button className="btn g" disabled={busy || cwait > 0} onClick={sendCode}>{cwait > 0 ? `Send a new code in ${cwait}s` : 'Send a new code'}</button>
              <button className="btn g" onClick={reset}>Change email</button>
            </div>
            {msg && <span className={bad ? 'err' : 'muted'}>{msg}</span>}
          </div>
        )}
      </div>
    </div>,
    document.body
  )
}
