import React, { useState } from 'react'
import {
  ShieldCheck, ShieldX, ShieldAlert, Eye, Mic, GitBranch,
  Clock, Database, ChevronDown, ChevronUp, AlertTriangle,
  CheckCircle, Info, Zap, Activity, Radio
} from 'lucide-react'
import { verdictClass, verdictBgClass, formatBytes, formatMs } from '../utils/api'

// ── Score bar ────────────────────────────────────────────────────────────────
function ScoreBar({ label, score, color }) {
  const pct = Math.round((score ?? 0) * 100)
  return (
    <div>
      <div className="flex items-center justify-between mb-1.5">
        <span className="text-xs text-[var(--text-muted)]">{label}</span>
        <span className="mono text-xs" style={{ color }}>{pct}%</span>
      </div>
      <div className="h-1.5 rounded-full bg-[var(--bg-secondary)] overflow-hidden">
        <div className="h-full rounded-full transition-all duration-1000 ease-out"
          style={{ width: `${pct}%`, background: color }} />
      </div>
    </div>
  )
}

// ── Detail row ───────────────────────────────────────────────────────────────
function DetailRow({ label, value, flag }) {
  return (
    <div className="flex items-center justify-between py-1.5 border-b border-[var(--border)] last:border-0">
      <span className="text-xs text-[var(--text-muted)] mono">{label}</span>
      <span className={`text-xs mono font-medium ${
        flag === true  ? 'text-[var(--fake)]' :
        flag === false ? 'text-[var(--real)]' :
        'text-[var(--text-primary)]'
      }`}>
        {String(value ?? '—')}
      </span>
    </div>
  )
}

// ── Collapsible section ──────────────────────────────────────────────────────
function CollapsibleSection({ title, icon: Icon, score, color, badge, children }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="rounded-xl border border-[var(--border)] overflow-hidden">
      <button onClick={() => setOpen(!open)}
        className="w-full flex items-center gap-3 px-4 py-3 bg-[var(--bg-card2)] hover:bg-[var(--bg-secondary)] transition-colors text-left">
        <Icon size={14} style={{ color }} />
        <span className="text-sm font-medium flex-1">{title}</span>
        {badge && (
          <span className="text-xs px-2 py-0.5 rounded-full border mono"
            style={{ color: 'var(--fake)', borderColor: 'rgba(255,51,85,0.3)', background: 'rgba(255,51,85,0.08)' }}>
            {badge}
          </span>
        )}
        {score != null && (
          <span className="mono text-xs px-2 py-0.5 rounded border"
            style={{ color, borderColor: color + '40' }}>
            {Math.round(score * 100)}%
          </span>
        )}
        {open
          ? <ChevronUp size={14} className="text-[var(--text-muted)]" />
          : <ChevronDown size={14} className="text-[var(--text-muted)]" />}
      </button>
      {open && <div className="px-4 py-3 bg-[var(--bg-card)] space-y-0">{children}</div>}
    </div>
  )
}

// ── FFT flag pill ────────────────────────────────────────────────────────────
function FFTFlag({ label }) {
  return (
    <span className="inline-flex items-center gap-1.5 text-xs mono px-2.5 py-1 rounded-lg border"
      style={{ color: 'var(--fake)', borderColor: 'rgba(255,51,85,0.25)', background: 'rgba(255,51,85,0.06)' }}>
      <Radio size={10} /> {label}
    </span>
  )
}

// ── Verdict icon ─────────────────────────────────────────────────────────────
function VerdictIcon({ verdict, size = 44 }) {
  if (verdict === 'Real')       return <ShieldCheck size={size} style={{ color: 'var(--real)' }} />
  if (verdict === 'Fake')       return <ShieldX     size={size} style={{ color: 'var(--fake)' }} />
  if (verdict === 'Suspicious') return <ShieldAlert size={size} style={{ color: 'var(--suspicious)' }} />
  return null
}

// ── Main ResultCard ──────────────────────────────────────────────────────────
export default function ResultCard({ result }) {
  const {
    verdict, confidence, explanation, filename, file_type, file_size_bytes,
    visual_score, audio_score, visual_details, audio_details,
    cross_modal_conflict, low_quality_flag, processing_ms, cached,
  } = result

  const confPct     = Math.round((confidence ?? 0) * 100)
  const verdictColor = {
    Real:       'var(--real)',
    Fake:       'var(--fake)',
    Suspicious: 'var(--suspicious)',
  }[verdict] || 'var(--text-muted)'

  // FFT data shortcuts
  const fft         = visual_details?.fft_analysis || {}
  const fftFlags    = result.fft_flags || []
  const deepModel   = result.deep_model || visual_details?.deep_model || {}
  const hasFFT      = Object.keys(fft).length > 0
  const fftScore    = fft.fft_score ?? fft.score ?? null

  return (
    <div className="w-full space-y-4 fade-in-up">

      {/* ── Verdict card ── */}
      <div className={`rounded-2xl border p-6 relative overflow-hidden noise ${verdictBgClass(verdict)}`}>
        <div className="absolute inset-0 opacity-5 pointer-events-none"
          style={{ background: `radial-gradient(ellipse at 50% -20%, ${verdictColor}, transparent 70%)` }} />

        <div className="relative flex items-start gap-5">
          <div className="flex-shrink-0 mt-1">
            <VerdictIcon verdict={verdict} size={44} />
          </div>

          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-3 mb-1 flex-wrap">
              <h2 className={`text-3xl font-bold tracking-tight ${verdictClass(verdict)}`}>
                {verdict}
              </h2>
              {cached && (
                <span className="flex items-center gap-1 text-xs mono px-2 py-0.5 rounded-full border border-[var(--border)] text-[var(--text-muted)]">
                  <Database size={10} /> cached
                </span>
              )}
            </div>
            <p className="text-[var(--text-muted)] text-sm leading-relaxed mb-3 max-w-prose">{explanation}</p>

            {/* FFT flags inline */}
            {fftFlags.length > 0 && (
              <div className="flex flex-wrap gap-2 mb-3">
                {fftFlags.map(f => <FFTFlag key={f} label={f} />)}
              </div>
            )}

            <div className="flex flex-wrap gap-3 text-xs mono text-[var(--text-muted)]">
              <span className="flex items-center gap-1"><Clock size={10} /> {formatMs(processing_ms)}</span>
              <span>·</span>
              <span>{filename}</span>
              <span>·</span>
              <span>{formatBytes(file_size_bytes)}</span>
              <span>·</span>
              <span className="uppercase">{file_type}</span>
              {deepModel.used && (
                <>
                  <span>·</span>
                  <span className="flex items-center gap-1" style={{ color: deepModel.calibrated ? 'var(--real)' : 'var(--suspicious)' }}>
                    🧠 {deepModel.model_name || 'EfficientNet-B4'}
                    {!deepModel.calibrated && ' (imagenet only)'}
                  </span>
                </>
              )}
            </div>
          </div>

          {/* Confidence ring */}
          <div className="flex-shrink-0 flex flex-col items-center">
            <div className="relative w-20 h-20">
              <svg className="w-full h-full -rotate-90" viewBox="0 0 80 80">
                <circle cx="40" cy="40" r="34" fill="none" stroke="var(--border)" strokeWidth="6" />
                <circle cx="40" cy="40" r="34" fill="none"
                  stroke={verdictColor} strokeWidth="6" strokeLinecap="round"
                  strokeDasharray={`${confPct * 2.136} 213.6`}
                  style={{ transition: 'stroke-dasharray 1.2s ease' }} />
              </svg>
              <div className="absolute inset-0 flex flex-col items-center justify-center">
                <span className="mono text-lg font-bold" style={{ color: verdictColor }}>{confPct}%</span>
              </div>
            </div>
            <span className="text-xs text-[var(--text-muted)] mt-1">confidence</span>
          </div>
        </div>
      </div>

      {/* ── Flags row ── */}
      {(cross_modal_conflict || low_quality_flag) && (
        <div className="flex flex-wrap gap-3">
          {cross_modal_conflict && (
            <div className="flex items-center gap-2 px-3 py-2 rounded-xl border border-[rgba(255,170,0,0.3)] bg-[rgba(255,170,0,0.06)] text-sm">
              <GitBranch size={14} style={{ color: 'var(--suspicious)' }} />
              <span className="text-[var(--suspicious)]">Cross-modal conflict detected</span>
            </div>
          )}
          {low_quality_flag && (
            <div className="flex items-center gap-2 px-3 py-2 rounded-xl border border-[rgba(255,170,0,0.3)] bg-[rgba(255,170,0,0.06)] text-sm">
              <AlertTriangle size={14} style={{ color: 'var(--suspicious)' }} />
              <span className="text-[var(--suspicious)]">Low quality / underexposed media</span>
            </div>
          )}
        </div>
      )}

      {/* ── Score bars ── */}
      <div className="rounded-2xl border border-[var(--border)] bg-[var(--bg-card)] p-5 space-y-4">
        <h3 className="text-sm font-semibold flex items-center gap-2">
          <Zap size={14} style={{ color: 'var(--accent)' }} /> Anomaly Scores
        </h3>
        {deepModel.used && deepModel.raw_score != null && (
          <ScoreBar
            label={`↳ EfficientNet-B4 ${deepModel.calibrated ? '(FF++ calibrated)' : '(ImageNet only — install checkpoint for accuracy)'}`}
            score={deepModel.raw_score}
            color={deepModel.calibrated ? verdictColor : 'var(--suspicious)'}
          />
        )}
        {visual_score != null && <ScoreBar label="Visual Forensics (total)"     score={visual_score} color={verdictColor} />}
        {fftScore     != null && <ScoreBar label="↳ FFT Frequency Analysis"     score={fftScore}     color={fftFlags.length > 0 ? 'var(--fake)' : verdictColor} />}
        {audio_score  != null && <ScoreBar label="Audio Forensics"              score={audio_score}  color={verdictColor} />}
        {visual_score != null && audio_score != null && (
          <ScoreBar label="Combined Score" score={visual_score * 0.55 + audio_score * 0.45} color={verdictColor} />
        )}
      </div>

      {/* ── FFT Analysis (NEW) ── */}
      {hasFFT && (
        <CollapsibleSection
          title="FFT Frequency Domain Analysis"
          icon={Activity}
          score={fftScore}
          color="var(--accent)"
          badge={fftFlags.length > 0 ? `${fftFlags.length} artifact${fftFlags.length > 1 ? 's' : ''} detected` : null}
        >
          {/* GAN Grid */}
          <div className="mb-3 pb-3 border-b border-[var(--border)]">
            <p className="text-xs font-semibold text-[var(--text-primary)] mb-1 flex items-center gap-2">
              <span className={fft.gan_grid?.suspicious ? 'text-[var(--fake)]' : 'text-[var(--real)]'}>●</span>
              GAN Upsampling Grid Artifact
            </p>
            <p className="text-xs text-[var(--text-dim)] mb-2">
              Periodic spikes near Nyquist frequency caused by GAN stride-2 upsampling convolutions.
            </p>
            <DetailRow label="Max spike ratio"  value={fft.gan_grid?.spike_ratio_max}  flag={fft.gan_grid?.suspicious} />
            <DetailRow label="Mean spike ratio" value={fft.gan_grid?.spike_ratio_mean} />
            <DetailRow label="Suspicious"       value={String(fft.gan_grid?.suspicious)} flag={fft.gan_grid?.suspicious} />
          </div>

          {/* Azimuthal Symmetry */}
          <div className="mb-3 pb-3 border-b border-[var(--border)]">
            <p className="text-xs font-semibold text-[var(--text-primary)] mb-1 flex items-center gap-2">
              <span className={fft.azimuthal_symmetry?.suspicious ? 'text-[var(--fake)]' : 'text-[var(--real)]'}>●</span>
              Azimuthal Spectral Symmetry
            </p>
            <p className="text-xs text-[var(--text-dim)] mb-2">
              Real faces have directional texture variance. GAN faces are unnaturally radially uniform.
            </p>
            <DetailRow label="Azimuthal CV"  value={fft.azimuthal_symmetry?.azimuthal_cv}  flag={fft.azimuthal_symmetry?.suspicious} />
            <DetailRow label="Azimuthal std" value={fft.azimuthal_symmetry?.azimuthal_std} />
            <DetailRow label="Suspicious"    value={String(fft.azimuthal_symmetry?.suspicious)} flag={fft.azimuthal_symmetry?.suspicious} />
          </div>

          {/* Diffusion Boundary */}
          <div className="mb-3 pb-3 border-b border-[var(--border)]">
            <p className="text-xs font-semibold text-[var(--text-primary)] mb-1 flex items-center gap-2">
              <span className={fft.diffusion_boundary?.suspicious ? 'text-[var(--fake)]' : 'text-[var(--real)]'}>●</span>
              Diffusion Model Denoising Boundary
            </p>
            <p className="text-xs text-[var(--text-dim)] mb-2">
              Stable Diffusion / Sora / DALL-E leave an energy plateau in the 0.30–0.45 normalised frequency band.
            </p>
            <DetailRow label="Band ratio"     value={fft.diffusion_boundary?.band_ratio}     flag={fft.diffusion_boundary?.suspicious} />
            <DetailRow label="Plateau factor" value={fft.diffusion_boundary?.plateau_factor} />
            <DetailRow label="Band power"     value={fft.diffusion_boundary?.band_power} />
            <DetailRow label="Suspicious"     value={String(fft.diffusion_boundary?.suspicious)} flag={fft.diffusion_boundary?.suspicious} />
          </div>

          {/* Spectral Peaks */}
          <div>
            <p className="text-xs font-semibold text-[var(--text-primary)] mb-1 flex items-center gap-2">
              <span className={fft.spectral_peaks?.suspicious ? 'text-[var(--fake)]' : 'text-[var(--real)]'}>●</span>
              Checkerboard Periodicity Peaks
            </p>
            <p className="text-xs text-[var(--text-dim)] mb-2">
              Stride-2 convolutions create 4 symmetric peaks at (±N/2, 0) and (0, ±N/2) in frequency space.
            </p>
            <DetailRow label="Peak count" value={fft.spectral_peaks?.peak_count} flag={fft.spectral_peaks?.suspicious} />
            <DetailRow label="Suspicious" value={String(fft.spectral_peaks?.suspicious)} flag={fft.spectral_peaks?.suspicious} />
          </div>

          {/* Face source note */}
          <div className="mt-3 pt-3 border-t border-[var(--border)]">
            <p className="text-xs text-[var(--text-dim)] mono">
              FFT applied to: <span className="text-[var(--text-muted)]">{fft.face_source || 'full image'}</span>
              {' '}— face crop isolates GAN artifacts from background noise
            </p>
          </div>
        </CollapsibleSection>
      )}

      {/* ── Visual details (classical) ── */}
      {visual_details && (
        <CollapsibleSection title="Classical Visual Analysis" icon={Eye} score={visual_score} color="var(--accent)">
          {visual_details.texture_analysis && (
            <>
              <DetailRow label="Laplacian variance" value={visual_details.texture_analysis.laplacian_variance} flag={visual_details.texture_analysis.smooth_artifact} />
              <DetailRow label="Smooth artifact"    value={String(visual_details.texture_analysis.smooth_artifact)} flag={visual_details.texture_analysis.smooth_artifact} />
            </>
          )}
          {visual_details.lighting_analysis && (
            <>
              <DetailRow label="Horizontal light diff" value={visual_details.lighting_analysis.horizontal_diff} flag={visual_details.lighting_analysis.suspicious} />
              <DetailRow label="Vertical light diff"   value={visual_details.lighting_analysis.vertical_diff}   flag={visual_details.lighting_analysis.suspicious} />
            </>
          )}
          {visual_details.facial_landmarks?.face_detected && (
            <>
              <DetailRow label="EAR asymmetry"   value={visual_details.facial_landmarks.ear_asymmetry}  flag={visual_details.facial_landmarks.ear_asymmetry > 0.08} />
              <DetailRow label="Iris size diff"  value={visual_details.facial_landmarks.iris_size_diff} flag={visual_details.facial_landmarks.iris_size_diff > 0.15} />
            </>
          )}
          {visual_details.color_noise && (
            <DetailRow label="Chroma noise std" value={visual_details.color_noise.chroma_noise_std} flag={visual_details.color_noise.suspicious} />
          )}
        </CollapsibleSection>
      )}

      {/* ── Audio details ── */}
      {audio_details && (
        <CollapsibleSection title="Audio Forensic Analysis" icon={Mic} score={audio_score} color="var(--accent)">
          {audio_details.mel_flatness    && <DetailRow label="Spectral flatness" value={audio_details.mel_flatness.mean_flatness}      flag={audio_details.mel_flatness.suspicious} />}
          {audio_details.pitch_stability && <DetailRow label="Pitch CV"          value={audio_details.pitch_stability.f0_cv}           flag={audio_details.pitch_stability.suspicious} />}
          {audio_details.pitch_stability && <DetailRow label="F0 mean (Hz)"      value={audio_details.pitch_stability.f0_mean_hz} />}
          {audio_details.mfcc_deltas     && <DetailRow label="MFCC delta std"    value={audio_details.mfcc_deltas.delta_std}           flag={audio_details.mfcc_deltas.suspicious} />}
          {audio_details.harmonic_noise  && <DetailRow label="HNR (dB)"          value={audio_details.harmonic_noise.hnr_db}           flag={audio_details.harmonic_noise.suspicious} />}
          {audio_details.spectral_flux   && <DetailRow label="Spectral flux CV"  value={audio_details.spectral_flux.flux_cv}           flag={audio_details.spectral_flux.suspicious} />}
          {audio_details.zero_crossing_rate && <DetailRow label="ZCR std"        value={audio_details.zero_crossing_rate.zcr_std}      flag={audio_details.zero_crossing_rate.suspicious} />}
        </CollapsibleSection>
      )}

      {/* ── Privacy notice ── */}
      <div className="flex items-start gap-2 p-4 rounded-xl border border-[var(--border)] bg-[var(--bg-card)]">
        <Info size={14} className="text-[var(--text-dim)] mt-0.5 flex-shrink-0" />
        <p className="text-xs text-[var(--text-dim)] mono leading-relaxed">
          Your file was processed in memory and deleted immediately after analysis.
          Only this result is stored. Hash: <span className="text-[var(--text-muted)]">{result.file_hash?.slice(0, 16)}…</span>
        </p>
      </div>
    </div>
  )
}
