import React, { useState, useCallback, useEffect } from 'react'
import { Scan, Shield, AlertCircle, CheckCircle2, Globe, Upload } from 'lucide-react'
import DropZone from './components/DropZone'
import AnalysisLoader from './components/AnalysisLoader'
import ResultCard from './components/ResultCard'
import HistorySidebar from './components/HistorySidebar'
import URLAnalyzer from './components/URLAnalyzer'
import { analyzeFile, checkHealth } from './utils/api'

const STATE = { IDLE: 'idle', LOADING: 'loading', RESULT: 'result', ERROR: 'error' }

export default function App() {
  const [tab,            setTab]           = useState('file')   // 'file' | 'url'
  const [appState,       setAppState]      = useState(STATE.IDLE)
  const [selectedFile,   setSelectedFile]  = useState(null)
  const [uploadProgress, setUploadProgress]= useState(0)
  const [result,         setResult]        = useState(null)
  const [error,          setError]         = useState(null)
  const [apiOnline,      setApiOnline]     = useState(null)

  useEffect(() => {
    checkHealth()
      .then(() => setApiOnline(true))
      .catch(() => setApiOnline(false))
  }, [])

  const handleFileSelected = useCallback((file) => {
    setSelectedFile(file)
    setResult(null)
    setError(null)
    if (appState === STATE.RESULT) setAppState(STATE.IDLE)
  }, [appState])

  const handleAnalyze = async () => {
    if (!selectedFile) return
    setAppState(STATE.LOADING)
    setUploadProgress(0)
    setError(null)
    setResult(null)
    try {
      const data = await analyzeFile(selectedFile, setUploadProgress)
      setResult(data)
      setAppState(STATE.RESULT)
    } catch (err) {
      setError(err.response?.data?.detail || err.message || 'Analysis failed.')
      setAppState(STATE.ERROR)
    }
  }

  const handleReset = () => {
    setAppState(STATE.IDLE)
    setSelectedFile(null)
    setResult(null)
    setError(null)
    setUploadProgress(0)
  }

  const isLoading = appState === STATE.LOADING

  return (
    <div className="min-h-screen grid-bg flex flex-col">

      {/* ── Header ── */}
      <header className="border-b border-[var(--border)] bg-[rgba(5,8,16,0.85)] backdrop-blur-xl sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center gap-4">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-[rgba(0,212,255,0.2)] to-[rgba(0,212,255,0.05)] border border-[rgba(0,212,255,0.3)] flex items-center justify-center">
              <Scan size={16} style={{ color: 'var(--accent)' }} />
            </div>
            <span className="font-bold tracking-tight">VeriLens</span>
            <span className="text-[var(--text-dim)] text-xs mono ml-1">v1.0</span>
          </div>

          <span className="hidden md:block text-[var(--text-dim)] text-xs mono ml-4">
            deepfake • voice clone • image manipulation • url credibility
          </span>

          <div className="ml-auto flex items-center gap-1.5 text-xs mono">
            {apiOnline === null ? (
              <span className="text-[var(--text-dim)]">checking…</span>
            ) : apiOnline ? (
              <><div className="w-1.5 h-1.5 rounded-full bg-[var(--real)]" style={{ boxShadow: '0 0 4px var(--real)' }} />
                <span className="text-[var(--real)]">api online</span></>
            ) : (
              <><div className="w-1.5 h-1.5 rounded-full bg-[var(--fake)]" />
                <span className="text-[var(--fake)]">api offline</span></>
            )}
          </div>
        </div>
      </header>

      {/* ── Main ── */}
      <main className="flex-1 max-w-7xl mx-auto w-full px-6 py-10">
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">

          {/* Left column */}
          <div className="lg:col-span-2 space-y-6">

            <div>
              <h1 className="text-4xl font-bold tracking-tight mb-2">
                <span className="text-[var(--text-primary)]">Detect Media</span>{' '}
                <span style={{ color: 'var(--accent)' }}>Manipulation</span>
              </h1>
              <p className="text-[var(--text-muted)] max-w-xl">
                Upload a file or paste a URL. VeriLens runs forensic pipelines to classify content as Real, Fake, or Suspicious.
              </p>
            </div>

            {/* Feature badges */}
            <div className="flex flex-wrap gap-2">
              {[['🔒','Zero Retention'],['⚡','SHA-256 Cache'],['🔗','Cross-Modal'],['🌐','URL Analysis'],['🧠','MediaPipe + Librosa']].map(([icon, label]) => (
                <span key={label} className="flex items-center gap-1.5 text-xs mono px-3 py-1.5 rounded-full border border-[var(--border)] text-[var(--text-muted)] bg-[var(--bg-card)]">
                  {icon} {label}
                </span>
              ))}
            </div>

            {/* ── Tab switcher ── */}
            <div className="flex rounded-xl border border-[var(--border)] bg-[var(--bg-card)] p-1 w-fit">
              {[
                { id: 'file', icon: Upload, label: 'File Analysis' },
                { id: 'url',  icon: Globe,  label: 'URL Analysis'  },
              ].map(({ id, icon: Icon, label }) => (
                <button
                  key={id}
                  onClick={() => { setTab(id); handleReset() }}
                  className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all duration-200 ${
                    tab === id
                      ? 'bg-[rgba(0,212,255,0.1)] text-[var(--accent)] border border-[rgba(0,212,255,0.2)]'
                      : 'text-[var(--text-muted)] hover:text-[var(--text-primary)]'
                  }`}
                >
                  <Icon size={15} /> {label}
                </button>
              ))}
            </div>

            {/* ── FILE TAB ── */}
            {tab === 'file' && (
              <div className="space-y-4">
                {apiOnline === false && (
                  <div className="flex items-center gap-3 p-4 rounded-xl border border-[rgba(255,51,85,0.3)] bg-[rgba(255,51,85,0.06)]">
                    <AlertCircle size={16} style={{ color: 'var(--fake)' }} />
                    <p className="text-sm text-[var(--text-muted)] mono">
                      Backend offline — run: <code className="text-[var(--accent)]">uvicorn main:app --reload --port 8000</code>
                    </p>
                  </div>
                )}

                {appState !== STATE.LOADING && (
                  <DropZone onFileSelected={handleFileSelected} disabled={isLoading} />
                )}

                {appState === STATE.IDLE && selectedFile && (
                  <button onClick={handleAnalyze} disabled={!apiOnline}
                    className="w-full py-4 rounded-xl font-semibold text-sm tracking-wide transition-all duration-300
                      bg-gradient-to-r from-[rgba(0,212,255,0.15)] to-[rgba(0,212,255,0.05)]
                      border border-[rgba(0,212,255,0.3)] text-[var(--accent)]
                      hover:from-[rgba(0,212,255,0.25)] hover:border-[rgba(0,212,255,0.5)]
                      hover:shadow-[0_0_20px_rgba(0,212,255,0.15)] disabled:opacity-40 disabled:cursor-not-allowed">
                    <div className="flex items-center justify-center gap-2">
                      <Shield size={18} /> Run Forensic Analysis
                    </div>
                  </button>
                )}

                {appState === STATE.LOADING && (
                  <AnalysisLoader uploadProgress={uploadProgress} fileType={selectedFile?.type?.split('/')[0] || 'image'} />
                )}

                {appState === STATE.ERROR && (
                  <div className="space-y-4 fade-in-up">
                    <div className="flex items-start gap-3 p-5 rounded-2xl border border-[rgba(255,51,85,0.3)] bg-[rgba(255,51,85,0.06)]">
                      <AlertCircle size={20} style={{ color: 'var(--fake)' }} className="flex-shrink-0 mt-0.5" />
                      <div>
                        <p className="font-medium text-[var(--fake)] mb-1">Analysis Failed</p>
                        <p className="text-sm text-[var(--text-muted)]">{error}</p>
                      </div>
                    </div>
                    <button onClick={handleReset}
                      className="px-5 py-2.5 rounded-xl border border-[var(--border)] text-sm text-[var(--text-muted)] hover:border-[var(--border-glow)] transition-colors">
                      Try Again
                    </button>
                  </div>
                )}

                {appState === STATE.RESULT && result && (
                  <div className="space-y-4">
                    <ResultCard result={result} />
                    <button onClick={handleReset}
                      className="px-5 py-2.5 rounded-xl border border-[var(--border)] text-sm text-[var(--text-muted)] hover:border-[var(--border-glow)] transition-colors">
                      Analyze Another File
                    </button>
                  </div>
                )}
              </div>
            )}

            {/* ── URL TAB ── */}
            {tab === 'url' && <URLAnalyzer />}
          </div>

          {/* Right column */}
          <div className="space-y-6">
            <HistorySidebar onSelect={(item) => {
              setResult(item)
              setAppState(STATE.RESULT)
              setTab('file')
              setSelectedFile(null)
            }} />

            <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-card)] p-5">
              <h3 className="text-sm font-semibold mb-3 flex items-center gap-2">
                <Shield size={14} style={{ color: 'var(--accent)' }} /> Privacy Guarantees
              </h3>
              <ul className="space-y-2">
                {['Files processed in-memory only','Immediate deletion post-inference','Only results stored in SQLite','SHA-256 hash for cache lookup','No third-party data sharing'].map(item => (
                  <li key={item} className="flex items-center gap-2 text-xs text-[var(--text-muted)]">
                    <CheckCircle2 size={11} style={{ color: 'var(--real)' }} /> {item}
                  </li>
                ))}
              </ul>
            </div>

            <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-card)] p-5">
              <h3 className="text-sm font-semibold mb-3 flex items-center gap-2">
                <Globe size={14} style={{ color: 'var(--accent)' }} /> URL Analysis Checks
              </h3>
              <ul className="space-y-2">
                {['Domain TLD & reputation scoring','SSL certificate validation','Sensationalist language detection','Author/date metadata presence','Script density analysis','Homoglyph & typosquat detection'].map(item => (
                  <li key={item} className="flex items-center gap-2 text-xs text-[var(--text-muted)]">
                    <CheckCircle2 size={11} style={{ color: 'var(--accent)' }} /> {item}
                  </li>
                ))}
              </ul>
            </div>
          </div>

        </div>
      </main>

      <footer className="border-t border-[var(--border)] px-6 py-4">
        <div className="max-w-7xl mx-auto flex items-center justify-between text-xs mono text-[var(--text-dim)]">
          <span>VeriLens © 2025 — AI-powered media forensics</span>
          <span style={{ color: 'var(--accent)' }}>zero-retention • open source</span>
        </div>
      </footer>
    </div>
  )
}
