import React, { useCallback, useState } from 'react'
import { useDropzone } from 'react-dropzone'
import { Upload, FileImage, FileAudio, FileVideo, X, Shield } from 'lucide-react'

const ACCEPT = {
  'image/*':  ['.jpg', '.jpeg', '.png', '.webp', '.bmp'],
  'audio/*':  ['.mp3', '.wav', '.ogg', '.flac', '.aac', '.m4a'],
  'video/*':  ['.mp4', '.mov', '.avi', '.webm', '.mkv'],
}
const MAX_SIZE = 500 * 1024 * 1024 // 500 MB

function FileTypeIcon({ type, size = 24 }) {
  const cls = "opacity-70"
  if (type?.startsWith('image')) return <FileImage size={size} className={cls} />
  if (type?.startsWith('audio')) return <FileAudio size={size} className={cls} />
  if (type?.startsWith('video')) return <FileVideo size={size} className={cls} />
  return <Upload size={size} className={cls} />
}

function formatBytes(b) {
  if (b < 1024) return `${b} B`
  if (b < 1024 ** 2) return `${(b / 1024).toFixed(1)} KB`
  return `${(b / 1024 ** 2).toFixed(1)} MB`
}

export default function DropZone({ onFileSelected, disabled }) {
  const [rejected, setRejected] = useState([])
  const [preview, setPreview] = useState(null)

  const onDrop = useCallback((accepted, rejectedFiles) => {
    setRejected(rejectedFiles)
    if (accepted.length === 0) return
    const file = accepted[0]
    setPreview({
      name: file.name,
      size: file.size,
      type: file.type,
      url: file.type.startsWith('image') ? URL.createObjectURL(file) : null,
    })
    onFileSelected(file)
  }, [onFileSelected])

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: ACCEPT,
    maxSize: MAX_SIZE,
    maxFiles: 1,
    disabled,
  })

  const clearPreview = (e) => {
    e.stopPropagation()
    setPreview(null)
    setRejected([])
    onFileSelected(null)
  }

  return (
    <div className="w-full">
      <div
        {...getRootProps()}
        className={`
          relative rounded-2xl border-2 border-dashed transition-all duration-300 cursor-pointer overflow-hidden
          ${isDragActive
            ? 'border-[var(--accent)] bg-[var(--accent-glow)] scale-[1.01]'
            : preview
              ? 'border-[var(--border-glow)] bg-[var(--bg-card)]'
              : 'border-[var(--border)] bg-[var(--bg-card)] hover:border-[var(--border-glow)] hover:bg-[var(--bg-card2)]'
          }
          ${disabled ? 'opacity-50 cursor-not-allowed' : ''}
        `}
        style={{ minHeight: 200 }}
      >
        <input {...getInputProps()} />

        {/* Drag glow overlay */}
        {isDragActive && (
          <div className="absolute inset-0 pointer-events-none">
            <div className="absolute inset-0 bg-gradient-to-br from-[rgba(0,212,255,0.05)] to-transparent" />
            <div className="scan-line absolute inset-x-0 h-px bg-gradient-to-r from-transparent via-[var(--accent)] to-transparent" />
          </div>
        )}

        {preview ? (
          <div className="p-6 flex items-center gap-5">
            {/* Image thumbnail or file icon */}
            <div className="w-20 h-20 rounded-xl overflow-hidden bg-[var(--bg-secondary)] flex items-center justify-center flex-shrink-0 border border-[var(--border)]">
              {preview.url ? (
                <img src={preview.url} alt="preview" className="w-full h-full object-cover" />
              ) : (
                <FileTypeIcon type={preview.type} size={32} />
              )}
            </div>

            {/* File info */}
            <div className="flex-1 min-w-0">
              <p className="text-[var(--text-primary)] font-medium truncate text-sm">{preview.name}</p>
              <p className="mono text-[var(--text-muted)] text-xs mt-1">{formatBytes(preview.size)}</p>
              <div className="mt-2 flex items-center gap-2">
                <span className="text-xs px-2 py-0.5 rounded-full border border-[var(--border)] text-[var(--text-muted)] mono uppercase tracking-wider">
                  {preview.type?.split('/')[0] || 'file'}
                </span>
                <span className="text-xs text-[var(--accent)] flex items-center gap-1">
                  <Shield size={10} /> Ready for analysis
                </span>
              </div>
            </div>

            {/* Remove button */}
            {!disabled && (
              <button
                onClick={clearPreview}
                className="p-2 rounded-lg hover:bg-[rgba(255,51,85,0.1)] hover:text-[var(--fake)] text-[var(--text-muted)] transition-colors"
              >
                <X size={16} />
              </button>
            )}
          </div>
        ) : (
          <div className="flex flex-col items-center justify-center py-14 px-6 text-center">
            <div className={`
              w-16 h-16 rounded-2xl flex items-center justify-center mb-5
              bg-gradient-to-br from-[rgba(0,212,255,0.1)] to-[rgba(0,212,255,0.03)]
              border border-[rgba(0,212,255,0.15)]
              ${isDragActive ? 'pulse-ring' : ''}
            `}>
              <Upload size={28} style={{ color: 'var(--accent)' }} />
            </div>

            <p className="text-[var(--text-primary)] font-medium mb-1">
              {isDragActive ? 'Release to analyze' : 'Drop your media file here'}
            </p>
            <p className="text-[var(--text-muted)] text-sm mb-4">
              or <span style={{ color: 'var(--accent)' }}>click to browse</span>
            </p>

            <div className="flex flex-wrap justify-center gap-2 text-xs mono">
              {['JPG/PNG/WEBP', 'MP3/WAV/FLAC', 'MP4/MOV/AVI'].map(t => (
                <span key={t} className="px-2 py-1 rounded border border-[var(--border)] text-[var(--text-dim)]">
                  {t}
                </span>
              ))}
            </div>
            <p className="text-[var(--text-dim)] text-xs mt-3 mono">max 500 MB</p>
          </div>
        )}
      </div>

      {/* Rejection errors */}
      {rejected.length > 0 && (
        <div className="mt-3 p-3 rounded-xl bg-[rgba(255,51,85,0.08)] border border-[rgba(255,51,85,0.2)]">
          {rejected.map(({ file, errors }) => (
            <div key={file.name} className="text-sm">
              <span className="text-[var(--fake)] mono">{file.name}</span>
              <span className="text-[var(--text-muted)] ml-2">
                {errors.map(e => e.message).join(', ')}
              </span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
