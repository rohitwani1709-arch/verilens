import React, { useState } from 'react'
import { Globe, Search, Shield, AlertTriangle, CheckCircle, XCircle, Lock, Unlock, ChevronDown, ChevronUp, ExternalLink } from 'lucide-react'
import axios from 'axios'

const API_BASE = 'http://localhost:8000'

function ScoreBar({ label, score, color }) {
  const pct = Math.round((score ?? 0) * 100)
  return (
    <div>
      <div className="flex items-center justify-between mb-1">
        <span className="text-xs text-[var(--text-muted)]">{label}</span>
        <span className="mono text-xs" style={{ color }}>{pct}%</span>
      </div>
      <div className="h-1.5 rounded-full bg-[var(--bg-secondary)] overflow-hidden">
        <div className="h-full rounded-full transition-all duration-1000" style={{ width: `${pct}%`, background: color }} />
      </div>
    </div>
  )
}

function DetailRow({ label, value, flag }) {
  return (
    <div className="flex items-center justify-between py-1.5 border-b border-[var(--border)] last:border-0">
      <span className="text-xs text-[var(--text-muted)] mono">{label}</span>
      <span className={`text-xs mono font-medium ${flag === true ? 'text-[var(--fake)]' : flag === false ? 'text-[var(--real)]' : 'text-[var(--text-primary)]'}`}>
        {String(value ?? '—')}
      </span>
    </div>
  )
}

function Collapsible({ title, icon: Icon, color, children }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="rounded-xl border border-[var(--border)] overflow-hidden">
      <button onClick={() => setOpen(!open)}
        className="w-full flex items-center gap-3 px-4 py-3 bg-[var(--bg-card2)] hover:bg-[var(--bg-secondary)] transition-colors text-left">
        <Icon size={14} style={{ color }} />
        <span className="text-sm font-medium flex-1">{title}</span>
        {open ? <ChevronUp size={14} className="text-[var(--text-muted)]" /> : <ChevronDown size={14} className="text-[var(--text-muted)]" />}
      </button>
      {open && <div className="px-4 py-3 bg-[var(--bg-card)]">{children}</div>}
    </div>
  )
}

export default function URLAnalyzer() {
  const [url,     setUrl]     = useState('')
  const [loading, setLoading] = useState(false)
  const [result,  setResult]  = useState(null)
  const [error,   setError]   = useState(null)

  const handleAnalyze = async () => {
    if (!url.trim()) return
    setLoading(true)
    setError(null)
    setResult(null)
    try {
      const resp = await axios.post(`${API_BASE}/analyze-url`, { url: url.trim() }, { timeout: 30000 })
      setResult(resp.data)
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'URL analysis failed')
    } finally {
      setLoading(false)
    }
  }

  const verdictColor = { Real: 'var(--real)', Fake: 'var(--fake)', Suspicious: 'var(--suspicious)' }
  const verdictBg    = { Real: 'verdict-bg-real', Fake: 'verdict-bg-fake', Suspicious: 'verdict-bg-suspicious' }
  const verdictClass = { Real: 'verdict-real',    Fake: 'verdict-fake',    Suspicious: 'verdict-suspicious' }

  const v = result?.verdict
  const details = result?.url_details || result?.visual_details || {}
  const domain  = details?.domain  || {}
  const ssl     = details?.ssl     || {}
  const content = details?.content || {}

  return (
    <div className="space-y-5">

      {/* URL input */}
      <div className="space-y-3">
        <div className="flex gap-3">
          <div className="flex-1 flex items-center gap-3 px-4 py-3 rounded-xl border border-[var(--border)] bg-[var(--bg-card)] focus-within:border-[var(--accent)] transition-colors">
            <Globe size={16} style={{ color: 'var(--accent)' }} className="flex-shrink-0" />
            <input
              type="text"
              value={url}
              onChange={e => setUrl(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && handleAnalyze()}
              placeholder="https://example.com/article"
              className="flex-1 bg-transparent text-[var(--text-primary)] text-sm outline-none placeholder:text-[var(--text-dim)] mono"
              disabled={loading}
            />
            {url && (
              <button onClick={() => { setUrl(''); setResult(null); setError(null) }}
                className="text-[var(--text-dim)] hover:text-[var(--text-muted)]">
                <XCircle size={14} />
              </button>
            )}
          </div>
          <button
            onClick={handleAnalyze}
            disabled={!url.trim() || loading}
            className="px-5 py-3 rounded-xl font-semibold text-sm transition-all duration-300
              bg-gradient-to-r from-[rgba(0,212,255,0.15)] to-[rgba(0,212,255,0.05)]
              border border-[rgba(0,212,255,0.3)] text-[var(--accent)]
              hover:from-[rgba(0,212,255,0.25)] hover:border-[rgba(0,212,255,0.5)]
              disabled:opacity-40 disabled:cursor-not-allowed flex items-center gap-2"
          >
            {loading ? (
              <><div className="w-4 h-4 border-2 border-[var(--accent)] border-t-transparent rounded-full animate-spin" /> Scanning</>
            ) : (
              <><Search size={16} /> Analyze</>
            )}
          </button>
        </div>

        {/* Example URLs */}
        <div className="flex flex-wrap gap-2">
          <span className="text-xs text-[var(--text-dim)]">Try:</span>
          {['https://github.com', 'http://free-iphone-winner.tk', 'https://bbc.com/news'].map(ex => (
            <button key={ex} onClick={() => setUrl(ex)}
              className="text-xs mono text-[var(--accent)] hover:underline truncate max-w-[200px]">
              {ex}
            </button>
          ))}
        </div>
      </div>

      {/* Loading */}
      {loading && (
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-card)] p-6">
          <div className="flex items-center gap-4">
            <div className="w-10 h-10 rounded-full border-2 border-[var(--accent)] border-t-transparent animate-spin" />
            <div>
              <p className="text-sm font-medium text-[var(--text-primary)]">Analyzing URL…</p>
              <div className="space-y-1 mt-2">
                {['Checking domain reputation & TLD risk', 'Validating SSL certificate', 'Fetching page content', 'Scoring credibility signals'].map((step, i) => (
                  <p key={i} className="mono text-xs text-[var(--text-dim)] flex items-center gap-2">
                    <span className="text-[var(--accent)] blink">▶</span> {step}
                  </p>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Error */}
      {error && (
        <div className="flex items-start gap-3 p-4 rounded-xl border border-[rgba(255,51,85,0.3)] bg-[rgba(255,51,85,0.06)]">
          <AlertTriangle size={16} style={{ color: 'var(--fake)' }} className="mt-0.5" />
          <p className="text-sm text-[var(--text-muted)]">{error}</p>
        </div>
      )}

      {/* Result */}
      {result && !loading && (
        <div className="space-y-4 fade-in-up">

          {/* Verdict card */}
          <div className={`rounded-2xl border p-5 relative overflow-hidden ${verdictBg[v] || ''}`}>
            <div className="flex items-start gap-4">
              <div className="w-12 h-12 rounded-xl flex items-center justify-center flex-shrink-0"
                style={{ background: `rgba(${v === 'Real' ? '0,255,136' : v === 'Fake' ? '255,51,85' : '255,170,0'},0.1)` }}>
                {v === 'Real'       && <CheckCircle size={24} style={{ color: 'var(--real)' }} />}
                {v === 'Fake'       && <XCircle     size={24} style={{ color: 'var(--fake)' }} />}
                {v === 'Suspicious' && <AlertTriangle size={24} style={{ color: 'var(--suspicious)' }} />}
              </div>
              <div className="flex-1">
                <div className="flex items-center gap-3 mb-1 flex-wrap">
                  <h3 className={`text-2xl font-bold ${verdictClass[v] || ''}`}>{v}</h3>
                  <span className="mono text-xs text-[var(--text-muted)]">
                    {Math.round((result.confidence ?? 0) * 100)}% confidence
                  </span>
                  {result.cached && (
                    <span className="text-xs mono px-2 py-0.5 rounded-full border border-[var(--border)] text-[var(--text-muted)]">cached</span>
                  )}
                </div>
                <p className="text-sm text-[var(--text-muted)] leading-relaxed mb-3">{result.explanation}</p>
                <a href={result.filename} target="_blank" rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 text-xs mono text-[var(--accent)] hover:underline">
                  <ExternalLink size={11} /> {result.filename?.slice(0, 60)}{result.filename?.length > 60 ? '…' : ''}
                </a>
              </div>
            </div>
          </div>

          {/* Score bars */}
          <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-card)] p-5 space-y-4">
            <h4 className="text-sm font-semibold">Risk Scores</h4>
            <ScoreBar label="Domain Reputation" score={domain.score}  color={verdictColor[v]} />
            <ScoreBar label="SSL Certificate"   score={ssl.score}     color={verdictColor[v]} />
            <ScoreBar label="Content Credibility" score={content.score} color={verdictColor[v]} />
          </div>

          {/* Domain details */}
          {domain.domain && (
            <Collapsible title="Domain Analysis" icon={Globe} color="var(--accent)">
              <DetailRow label="Domain"          value={domain.domain} />
              <DetailRow label="TLD"             value={domain.tld} flag={['tk','ml','ga','cf','xyz','top'].includes(domain.tld?.replace('.',''))} />
              <DetailRow label="URL Length"      value={`${domain.url_length} chars`} flag={domain.url_length > 200} />
              <DetailRow label="Subdomain Depth" value={domain.subdomain_depth} flag={domain.subdomain_depth >= 3} />
              {domain.flags?.length > 0 && (
                <div className="mt-2 pt-2 border-t border-[var(--border)]">
                  {domain.flags.map((f, i) => (
                    <p key={i} className="text-xs text-[var(--fake)] mono py-0.5">⚠ {f}</p>
                  ))}
                </div>
              )}
            </Collapsible>
          )}

          {/* SSL details */}
          <Collapsible title="SSL Certificate" icon={ssl.valid ? Lock : Unlock} color={ssl.valid ? 'var(--real)' : 'var(--fake)'}>
            <DetailRow label="Valid"      value={String(ssl.valid ?? 'unknown')} flag={!ssl.valid} />
            {ssl.days_left != null && <DetailRow label="Days Left" value={ssl.days_left} flag={ssl.days_left < 30} />}
            {ssl.error     && <DetailRow label="Error"     value={ssl.error} />}
          </Collapsible>

          {/* Content details */}
          {content.title !== undefined && (
            <Collapsible title="Content Analysis" icon={Search} color="var(--accent)">
              {content.title && <DetailRow label="Page Title"           value={content.title} />}
              <DetailRow label="Sensational Patterns" value={content.sensational_hits} flag={content.sensational_hits > 0} />
              <DetailRow label="Credibility Signals"  value={content.credibility_signals} flag={content.credibility_signals === 0} />
              <DetailRow label="Script Count"         value={content.script_count} flag={content.script_count > 25} />
              {content.flags?.length > 0 && (
                <div className="mt-2 pt-2 border-t border-[var(--border)]">
                  {content.flags.map((f, i) => (
                    <p key={i} className="text-xs text-[var(--fake)] mono py-0.5">⚠ {f}</p>
                  ))}
                </div>
              )}
            </Collapsible>
          )}

        </div>
      )}

      {/* What we check */}
      {!result && !loading && !error && (
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-card)] p-5">
          <h4 className="text-sm font-semibold mb-3 flex items-center gap-2">
            <Shield size={14} style={{ color: 'var(--accent)' }} /> What URL Analysis Checks
          </h4>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {[
              ['🌐', 'Domain Reputation',    'TLD risk, homoglyph spoofing, hyphen abuse, IP-as-hostname'],
              ['🔒', 'SSL Certificate',      'Validity, expiry date, verification errors'],
              ['📄', 'Page Content',         'Sensationalist language, missing author/date metadata'],
              ['📊', 'Structural Signals',   'Script density, ad indicators, canonical tags'],
            ].map(([icon, title, desc]) => (
              <div key={title} className="flex gap-3 p-3 rounded-xl bg-[var(--bg-card2)]">
                <span className="text-lg">{icon}</span>
                <div>
                  <p className="text-xs font-semibold text-[var(--text-primary)]">{title}</p>
                  <p className="text-xs text-[var(--text-dim)] mt-0.5">{desc}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
