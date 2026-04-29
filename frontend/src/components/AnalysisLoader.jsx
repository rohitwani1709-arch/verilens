import React, { useState, useEffect } from 'react'
import { Terminal, Cpu } from 'lucide-react'

const STEPS = [
  { id: 'hash',    label: 'Computing SHA-256 fingerprint',      duration: 600  },
  { id: 'cache',   label: 'Checking analysis cache',             duration: 400  },
  { id: 'upload',  label: 'Uploading via secure channel',        duration: null }, // driven by uploadProgress
  { id: 'visual',  label: 'Running MediaPipe facial mesh',       duration: 1800 },
  { id: 'audio',   label: 'Analyzing spectral audio patterns',   duration: 1400 },
  { id: 'cross',   label: 'Cross-modal correlation engine',      duration: 700  },
  { id: 'verdict', label: 'Computing final verdict',             duration: 500  },
]

function TerminalLine({ text, status, index }) {
  const [visible, setVisible] = useState(false)

  useEffect(() => {
    const t = setTimeout(() => setVisible(true), index * 60)
    return () => clearTimeout(t)
  }, [index])

  const statusIcon = {
    running: <span className="text-[var(--accent)] blink">▶</span>,
    done:    <span style={{ color: 'var(--real)' }}>✓</span>,
    pending: <span className="text-[var(--text-dim)]">·</span>,
  }[status]

  return (
    <div
      className={`mono text-sm flex items-center gap-3 py-0.5 transition-all duration-300 ${
        visible ? 'opacity-100 translate-x-0' : 'opacity-0 -translate-x-2'
      }`}
    >
      <span className="w-4 text-center flex-shrink-0">{statusIcon}</span>
      <span className={
        status === 'running' ? 'text-[var(--accent)]' :
        status === 'done'    ? 'text-[var(--text-muted)]' :
                               'text-[var(--text-dim)]'
      }>
        {text}
      </span>
      {status === 'running' && (
        <span className="text-[var(--text-dim)] text-xs blink">_</span>
      )}
    </div>
  )
}

export default function AnalysisLoader({ uploadProgress, fileType }) {
  const [currentStep, setCurrentStep] = useState(0)
  const [stepStatuses, setStepStatuses] = useState(
    STEPS.map(() => 'pending')
  )

  // Filter steps based on file type
  const activeSteps = STEPS.filter(s => {
    if (s.id === 'audio'  && fileType === 'image') return false
    if (s.id === 'visual' && fileType === 'audio') return false
    return true
  })

  useEffect(() => {
    let stepIdx = 0

    const advance = () => {
      if (stepIdx >= activeSteps.length) return

      setStepStatuses(prev => {
        const next = [...prev]
        if (stepIdx > 0) next[stepIdx - 1] = 'done'
        next[stepIdx] = 'running'
        return next
      })
      setCurrentStep(stepIdx)

      const step = activeSteps[stepIdx]
      const dur  = step.duration || 1200
      stepIdx++

      if (stepIdx < activeSteps.length) {
        setTimeout(advance, dur)
      } else {
        setTimeout(() => {
          setStepStatuses(prev => {
            const next = [...prev]
            next[stepIdx - 1] = 'done'
            return next
          })
        }, dur)
      }
    }

    advance()
  }, [])

  const totalSteps   = activeSteps.length
  const doneCount    = stepStatuses.filter(s => s === 'done').length
  const progressPct  = Math.max(uploadProgress, Math.round((doneCount / totalSteps) * 100))

  return (
    <div className="w-full fade-in-up">
      {/* Terminal window */}
      <div className="rounded-2xl overflow-hidden border border-[var(--border)] bg-[var(--bg-card)]">
        {/* Title bar */}
        <div className="flex items-center gap-3 px-4 py-3 bg-[var(--bg-card2)] border-b border-[var(--border)]">
          <div className="flex gap-1.5">
            <div className="w-3 h-3 rounded-full bg-[#ff5f57]" />
            <div className="w-3 h-3 rounded-full bg-[#febc2e]" />
            <div className="w-3 h-3 rounded-full bg-[#28c840]" />
          </div>
          <div className="flex items-center gap-2 text-[var(--text-muted)] text-xs mono">
            <Terminal size={12} />
            verilens — forensic analysis pipeline
          </div>
          <div className="ml-auto flex items-center gap-2">
            <Cpu size={12} style={{ color: 'var(--accent)' }} className="blink" />
            <span className="text-xs mono" style={{ color: 'var(--accent)' }}>PROCESSING</span>
          </div>
        </div>

        {/* Terminal body */}
        <div className="p-5 space-y-0.5 min-h-[200px]">
          <div className="mono text-xs text-[var(--text-dim)] mb-4">
            $ verilens analyze --privacy=zero-retention --engine=full
          </div>
          {activeSteps.map((step, i) => (
            <TerminalLine
              key={step.id}
              text={step.label}
              status={stepStatuses[i]}
              index={i}
            />
          ))}
        </div>

        {/* Progress bar */}
        <div className="px-5 pb-5">
          <div className="flex items-center justify-between mb-2">
            <span className="text-xs mono text-[var(--text-muted)]">pipeline progress</span>
            <span className="text-xs mono" style={{ color: 'var(--accent)' }}>{progressPct}%</span>
          </div>
          <div className="h-1.5 rounded-full bg-[var(--bg-secondary)] overflow-hidden">
            <div
              className="h-full rounded-full shimmer transition-all duration-500"
              style={{ width: `${progressPct}%` }}
            />
          </div>
        </div>
      </div>

      <p className="text-center text-xs text-[var(--text-dim)] mono mt-4">
        🔒 Your file is processed in memory and immediately deleted after analysis
      </p>
    </div>
  )
}
