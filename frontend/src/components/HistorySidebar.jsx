import React, { useEffect, useState } from 'react'
import { History, RefreshCw, FileImage, FileAudio, FileVideo } from 'lucide-react'
import { fetchHistory, formatMs } from '../utils/api'

function TypeIcon({ type }) {
  const cls = "opacity-60"
  if (type === 'image') return <FileImage size={12} className={cls} />
  if (type === 'audio') return <FileAudio size={12} className={cls} />
  if (type === 'video') return <FileVideo size={12} className={cls} />
  return null
}

export default function HistorySidebar({ onSelect }) {
  const [items, setItems]   = useState([])
  const [loading, setLoading] = useState(false)

  const load = async () => {
    setLoading(true)
    try {
      const data = await fetchHistory(15)
      setItems(data.items || [])
    } catch {
      // silently fail
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  return (
    <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-card)] overflow-hidden">
      <div className="flex items-center justify-between px-4 py-3 border-b border-[var(--border)] bg-[var(--bg-card2)]">
        <div className="flex items-center gap-2 text-sm font-medium">
          <History size={14} style={{ color: 'var(--accent)' }} />
          Recent Analyses
        </div>
        <button
          onClick={load}
          className={`p-1.5 rounded-lg hover:bg-[var(--bg-secondary)] text-[var(--text-muted)] transition-colors ${loading ? 'animate-spin' : ''}`}
        >
          <RefreshCw size={12} />
        </button>
      </div>

      <div className="divide-y divide-[var(--border)]" style={{ maxHeight: 420, overflowY: 'auto' }}>
        {items.length === 0 && !loading && (
          <div className="px-4 py-8 text-center text-xs text-[var(--text-dim)] mono">
            no analyses yet
          </div>
        )}
        {items.map(item => {
          const verdictColor = {
            Real:       'var(--real)',
            Fake:       'var(--fake)',
            Suspicious: 'var(--suspicious)',
          }[item.verdict] || 'var(--text-muted)'

          return (
            <button
              key={item.id}
              onClick={() => onSelect(item)}
              className="w-full flex items-center gap-3 px-4 py-3 hover:bg-[var(--bg-card2)] transition-colors text-left"
            >
              <TypeIcon type={item.file_type} />
              <div className="flex-1 min-w-0">
                <p className="text-xs text-[var(--text-primary)] truncate">{item.filename}</p>
                <p className="mono text-[10px] text-[var(--text-dim)] mt-0.5">
                  {formatMs(item.processing_ms)}
                </p>
              </div>
              <span className="text-xs mono font-bold flex-shrink-0" style={{ color: verdictColor }}>
                {item.verdict}
              </span>
            </button>
          )
        })}
      </div>
    </div>
  )
}
