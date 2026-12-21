import { useCallback, useEffect, useState } from 'react'
import Eyebrow from '../components/Eyebrow'
import {
  api, type Client, type Consent, type Contract, type ContractStatus, type Renewal,
} from '../services/api'

const hero: React.CSSProperties = { backgroundColor: 'var(--primary)', padding: '56px 48px' }
const wrap: React.CSSProperties = { maxWidth: 'var(--max-width-dashboard)', margin: '0 auto' }
const body: React.CSSProperties = { ...wrap, padding: '44px 48px', display: 'flex', flexDirection: 'column', gap: 32 }
const card: React.CSSProperties = {
  backgroundColor: 'var(--white)', borderRadius: 'var(--radius-md)', boxShadow: 'var(--shadow-card)',
  border: '1px solid var(--primary-10)', padding: 24,
}
const text: React.CSSProperties = { fontFamily: 'var(--fb)', fontSize: 13, color: 'var(--dark)' }
const muted: React.CSSProperties = { ...text, fontSize: 12, color: 'var(--mid)' }
const label: React.CSSProperties = {
  fontFamily: 'var(--fb)', fontSize: 10, fontWeight: 600, letterSpacing: '2px',
  textTransform: 'uppercase', color: 'var(--mid)', display: 'block', marginBottom: 6,
}
const input: React.CSSProperties = {
  ...text, color: '#1c1c2e', backgroundColor: '#fff', colorScheme: 'light', width: '100%',
  border: '1px solid var(--primary-10)', borderRadius: 'var(--radius-sm)', padding: '7px 10px',
}
const button: React.CSSProperties = {
  fontFamily: 'var(--fb)', fontSize: 9, fontWeight: 700, letterSpacing: '2px', textTransform: 'uppercase',
  backgroundColor: 'var(--gold)', color: '#fff', border: 'none', borderRadius: 'var(--radius-sm)',
  padding: '10px 20px', cursor: 'pointer',
}
const quietButton: React.CSSProperties = {
  ...button, backgroundColor: 'transparent', color: 'var(--mid)', border: '1px solid var(--primary-10)',
}
const warning: React.CSSProperties = {
  ...text, background: 'var(--status-orange-bg)', borderLeft: '3px solid var(--status-orange)',
  borderRadius: 'var(--radius-sm)', padding: '10px 14px',
}

const CONSENT_LABELS: Record<Consent, string> = {
  granted: 'Consents to automated messages',
  denied:  'Refuses automated messages',
  unknown: 'Not stated / unclear',
}

interface Form {
  consent: Consent
  effective_date: string
  renewal_date: string
  term_months: string
  notice_days: string
  auto_renews: '' | 'yes' | 'no'
  confirmed_by: string
}

/** Confirmed values when reviewed before, otherwise the extractor's suggestion. */
function formFrom(c: Contract): Form {
  const v = c.status === 'confirmed' ? c : c.suggested
  return {
    consent:        v.consent ?? 'unknown',
    effective_date: v.effective_date ?? '',
    renewal_date:   v.renewal_date ?? '',
    term_months:    v.term_months?.toString() ?? '',
    notice_days:    v.notice_days?.toString() ?? '',
    auto_renews:    v.auto_renews == null ? '' : v.auto_renews ? 'yes' : 'no',
    confirmed_by:   c.confirmed_by ?? '',
  }
}

function Review({ contract, onSaved }: { contract: Contract; onSaved: (c: Contract) => void }) {
  const [form, setForm] = useState<Form>(() => formFrom(contract))
  const [error, setError] = useState<string | null>(null)
  const set = <K extends keyof Form>(key: K, value: Form[K]) => setForm(f => ({ ...f, [key]: value }))
  const evidence = contract.suggested.evidence ?? {}

  const run = async (action: () => Promise<Contract>) => {
    setError(null)
    try { onSaved(await action()) } catch (e) { setError(e instanceof Error ? e.message : String(e)) }
  }
  const confirm = () => run(() => api.contracts.confirm(contract.id, {
    consent:        form.consent,
    effective_date: form.effective_date || null,
    renewal_date:   form.renewal_date || null,
    term_months:    form.term_months ? Number(form.term_months) : null,
    notice_days:    form.notice_days ? Number(form.notice_days) : null,
    auto_renews:    form.auto_renews === '' ? null : form.auto_renews === 'yes',
    confirmed_by:   form.confirmed_by,
  }))

  const field = (id: keyof Form, name: string, control: React.ReactNode) => (
    <div>
      <label style={label} htmlFor={`f-${id}`}>{name}</label>
      {control}
      {evidence[id] && <div style={{ ...muted, fontStyle: 'italic', marginTop: 4 }}>Read from: “{evidence[id]}”</div>}
    </div>
  )
  const textInput = (id: 'effective_date' | 'renewal_date' | 'term_months' | 'notice_days', type: string) => (
    <input id={`f-${id}`} style={input} type={type} min={type === 'number' ? 0 : undefined}
      value={form[id]} onChange={e => set(id, e.target.value)} />
  )

  return (
    <section style={card} aria-label="Contract review">
      <Eyebrow>Review against the scan</Eyebrow>
      <h2 style={{ fontFamily: 'var(--fd)', fontSize: 21, fontWeight: 300, color: 'var(--dark)', margin: '6px 0 4px' }}>
        {contract.client_name} · {contract.filename}
      </h2>
      <p style={{ ...muted, marginBottom: 16 }}>
        Status: <strong>{contract.status}</strong>
        {contract.confirmed_by && ` · checked by ${contract.confirmed_by}`}
        {contract.ocr_used && ' · read by OCR'}
      </p>

      {contract.warnings.length > 0 && (
        <div role="alert" style={{ ...warning, marginBottom: 16 }}>
          <strong>Check every value against the scan.</strong> {contract.warnings.join(' ')}
        </div>
      )}

      <div style={{ display: 'flex', gap: 24, flexWrap: 'wrap' }}>
        <iframe title="Scanned contract" src={api.contracts.fileUrl(contract.id)}
          style={{ flex: '1 1 460px', minHeight: 620, border: '1px solid var(--primary-10)', borderRadius: 'var(--radius-sm)' }} />

        <div style={{ flex: '1 1 340px', display: 'flex', flexDirection: 'column', gap: 14 }}>
          {field('consent', 'Consent to automated messages', (
            <select id="f-consent" style={input} value={form.consent} onChange={e => set('consent', e.target.value as Consent)}>
              {(Object.keys(CONSENT_LABELS) as Consent[]).map(k => <option key={k} value={k}>{CONSENT_LABELS[k]}</option>)}
            </select>
          ))}
          {field('effective_date', 'Effective date', textInput('effective_date', 'date'))}
          {field('renewal_date', 'Renewal date (if stated)', textInput('renewal_date', 'date'))}
          {field('term_months', 'Term in months', textInput('term_months', 'number'))}
          {field('notice_days', 'Notice period in days', textInput('notice_days', 'number'))}
          {field('auto_renews', 'Renews automatically', (
            <select id="f-auto_renews" style={input} value={form.auto_renews} onChange={e => set('auto_renews', e.target.value as Form['auto_renews'])}>
              <option value="">Not stated</option>
              <option value="yes">Yes</option>
              <option value="no">No</option>
            </select>
          ))}
          {field('confirmed_by', 'Your name', (
            <input id="f-confirmed_by" style={input} value={form.confirmed_by} onChange={e => set('confirmed_by', e.target.value)} />
          ))}

          {error && <div role="alert" style={{ ...text, color: 'var(--status-red)' }}>{error}</div>}
          <div style={{ display: 'flex', gap: 8 }}>
            <button style={{ ...button, opacity: form.confirmed_by.trim() ? 1 : 0.5 }}
              disabled={!form.confirmed_by.trim()} onClick={confirm}>
              Confirm values
            </button>
            <button style={quietButton} onClick={() => run(() => api.contracts.reject(contract.id))}>
              Reject
            </button>
          </div>
          <details>
            <summary style={{ ...muted, cursor: 'pointer' }}>Text read from the document</summary>
            <pre style={{ ...muted, whiteSpace: 'pre-wrap', marginTop: 8 }}>{contract.markdown}</pre>
          </details>
        </div>
      </div>
    </section>
  )
}

export default function ContractsPage() {
  const [status,    setStatus]    = useState<ContractStatus | null>(null)
  const [clients,   setClients]   = useState<Client[]>([])
  const [contracts, setContracts] = useState<Contract[]>([])
  const [renewals,  setRenewals]  = useState<Renewal[]>([])
  const [selected,  setSelected]  = useState<Contract | null>(null)
  const [clientId,  setClientId]  = useState('')
  const [file,      setFile]      = useState<File | null>(null)
  const [busy,      setBusy]      = useState(false)
  const [error,     setError]     = useState<string | null>(null)

  const fail = (e: unknown) => setError(e instanceof Error ? e.message : String(e))
  const refresh = useCallback(() => {
    api.contracts.list().then(setContracts).catch(fail)
    api.contracts.renewals(90).then(setRenewals).catch(fail)
  }, [])

  useEffect(() => {
    api.contracts.status().then(setStatus).catch(fail)
    api.clients.list().then(c => { setClients(c); setClientId(id => id || (c[0]?.id ?? '')) }).catch(fail)
    refresh()
  }, [refresh])

  const open = (id: string) => api.contracts.get(id).then(setSelected).catch(fail)

  const upload = async () => {
    if (!file || !clientId) return
    setBusy(true); setError(null); setSelected(null)
    try {
      setSelected(await api.contracts.upload(clientId, file))
      refresh()
    } catch (e) { fail(e) } finally { setBusy(false) }
  }

  return (
    <div>
      <div style={hero}>
        <div style={wrap}>
          <Eyebrow light>Deal Pipeline</Eyebrow>
          <h1 style={{ fontFamily: 'var(--fd)', fontSize: 34, fontWeight: 300, color: '#fff', margin: '0 0 6px', lineHeight: 1.2 }}>
            Client <em style={{ fontStyle: 'italic', color: 'var(--gold-light)' }}>Contracts</em>
          </h1>
          <p style={{ ...text, color: 'rgba(255,255,255,0.55)' }}>
            Scanned PDF → local OCR → suggested consent and renewal terms → a person confirms
          </p>
        </div>
      </div>

      <div style={{ backgroundColor: 'var(--light)' }}>
        <div style={body}>
          <div style={warning}>
            <strong>Synthetic contracts only.</strong> This demo has no sign-in: anyone who can reach it can
            read uploaded files.
          </div>

          <section style={card}>
            <Eyebrow>Add a contract</Eyebrow>
            {status && !status.available && <p role="alert" style={{ ...warning, marginTop: 12 }}>{status.reason}</p>}
            <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap', alignItems: 'flex-end', marginTop: 12 }}>
              <div style={{ minWidth: 260 }}>
                <label style={label} htmlFor="contract-client">Client</label>
                <select id="contract-client" style={input} value={clientId} onChange={e => setClientId(e.target.value)}>
                  {clients.map(c => <option key={c.id} value={c.id}>{c.name}</option>)}
                </select>
              </div>
              <div>
                <label style={label} htmlFor="contract-file">Scanned PDF (max {status?.max_mb ?? 10} MB)</label>
                <input id="contract-file" type="file" accept="application/pdf,.pdf" style={text}
                  onChange={e => setFile(e.target.files?.[0] ?? null)} />
              </div>
              <button style={{ ...button, opacity: !file || busy || !status?.available ? 0.5 : 1 }}
                disabled={!file || busy || !status?.available} onClick={upload}>
                {busy ? 'Reading…' : 'Upload and read'}
              </button>
            </div>
            {error && <p role="alert" style={{ ...text, color: 'var(--status-red)', marginTop: 12 }}>{error}</p>}
          </section>

          {selected && (
            <Review key={`${selected.id}-${selected.status}`} contract={selected}
              onSaved={c => { setSelected(c); refresh() }} />
          )}

          <section style={card}>
            <Eyebrow>Renewals and notice deadlines in the next 90 days</Eyebrow>
            {renewals.length === 0 && <p style={{ ...muted, marginTop: 12 }}>No confirmed contract renews in this window.</p>}
            {renewals.map(r => (
              <div key={r.contract_id} style={{ ...text, display: 'flex', gap: 16, flexWrap: 'wrap', padding: '10px 0', borderBottom: '1px solid var(--primary-10)' }}>
                <strong style={{ minWidth: 220 }}>{r.client_name}</strong>
                <span>Renews {r.renewal_date} ({r.days_to_renewal} days)</span>
                {r.notice_deadline && (
                  <span style={{ color: r.notice_passed ? 'var(--status-red)' : 'var(--dark)' }}>
                    {r.notice_passed ? 'Notice deadline passed: ' : 'Give notice by '}{r.notice_deadline}
                  </span>
                )}
              </div>
            ))}
          </section>

          <section style={card}>
            <Eyebrow>Contracts on file</Eyebrow>
            {contracts.length === 0 && <p style={{ ...muted, marginTop: 12 }}>None yet.</p>}
            {contracts.map(c => (
              <div key={c.id} style={{ ...text, display: 'flex', gap: 16, flexWrap: 'wrap', alignItems: 'center', padding: '10px 0', borderBottom: '1px solid var(--primary-10)' }}>
                <strong style={{ minWidth: 220 }}>{c.client_name}</strong>
                <span style={{ flex: 1 }}>{c.filename}</span>
                <span style={muted}>{c.status}{c.status === 'confirmed' && c.consent ? ` · ${CONSENT_LABELS[c.consent]}` : ''}</span>
                <button style={quietButton} onClick={() => open(c.id)}>Review</button>
              </div>
            ))}
          </section>
        </div>
      </div>
    </div>
  )
}
