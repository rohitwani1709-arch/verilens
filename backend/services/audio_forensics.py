"""
VeriLens - Audio Forensics Engine
Detects voice clones and synthetic speech using Librosa spectral analysis.

Checks:
  1. Mel-spectrogram flatness — TTS systems produce unnaturally flat mel energy
  2. Spectral flux variance — synthetic voices have low transient diversity
  3. MFCC delta statistics — measures natural speech co-articulation
  4. Pitch consistency — TTS has extremely stable F0; real speech wobbles
  5. Harmonic-to-Noise Ratio — voice clones lack natural vocal noise floor
  6. Zero-crossing rate distribution — robotic speech has narrower ZCR spread
"""

import numpy as np
import librosa
import logging
import warnings

warnings.filterwarnings("ignore", category=UserWarning)
logger = logging.getLogger("verilens.audio")


# ---------------------------------------------------------------------------
# Sub-analyses
# ---------------------------------------------------------------------------

def _analyze_mel_flatness(y: np.ndarray, sr: int) -> dict:
    """
    Spectral flatness of the mel spectrogram.
    TTS: high flatness (close to 1.0) → unnaturally uniform energy distribution.
    """
    mel = librosa.feature.melspectrogram(y=y, sr=sr, n_mels=128, fmax=8000)
    mel_db = librosa.power_to_db(mel + 1e-10)

    # Flatness per frame
    flatness = librosa.feature.spectral_flatness(y=y)
    mean_flat = float(flatness.mean())
    std_flat  = float(flatness.std())

    # Very high mean flatness = synthetic
    suspicious = mean_flat > 0.15
    score = min(mean_flat * 4.0, 1.0)

    return {
        "mean_flatness": round(mean_flat, 5),
        "std_flatness":  round(std_flat, 5),
        "suspicious":    suspicious,
        "score":         round(score, 4),
    }


def _analyze_spectral_flux(y: np.ndarray, sr: int) -> dict:
    """Low spectral flux variance → synthetic; real speech has rich transients."""
    stft = np.abs(librosa.stft(y))
    flux = np.sqrt(np.sum(np.diff(stft, axis=1) ** 2, axis=0))
    flux_var = float(flux.var())
    flux_mean = float(flux.mean())

    # Coefficient of variation
    cv = flux_var / (flux_mean + 1e-6)
    suspicious = cv < 0.5
    score = max(0.0, 1.0 - cv * 1.5)

    return {
        "flux_variance": round(flux_var, 4),
        "flux_cv":       round(cv, 4),
        "suspicious":    suspicious,
        "score":         round(float(score), 4),
    }


def _analyze_mfcc_deltas(y: np.ndarray, sr: int) -> dict:
    """
    MFCC delta (velocity) and delta-delta (acceleration) statistics.
    Natural co-articulation → high variance in deltas.
    TTS: suspiciously smooth delta sequences.
    """
    mfcc = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13)
    delta  = librosa.feature.delta(mfcc)
    delta2 = librosa.feature.delta(mfcc, order=2)

    d_std  = float(delta.std())
    d2_std = float(delta2.std())

    suspicious = d_std < 3.0 or d2_std < 1.5
    score_d  = max(0.0, 1.0 - d_std / 10.0)
    score_d2 = max(0.0, 1.0 - d2_std / 5.0)
    score = (score_d + score_d2) / 2.0

    return {
        "delta_std":  round(d_std, 4),
        "delta2_std": round(d2_std, 4),
        "suspicious": suspicious,
        "score":      round(float(score), 4),
    }


def _analyze_pitch_stability(y: np.ndarray, sr: int) -> dict:
    """
    Estimate fundamental frequency (F0) and measure its coefficient of variation.
    TTS is robotically stable; human speech has natural jitter.
    """
    f0, voiced_flag, _ = librosa.pyin(
        y, fmin=librosa.note_to_hz("C2"), fmax=librosa.note_to_hz("C7"),
        sr=sr, frame_length=2048,
    )

    voiced_f0 = f0[voiced_flag & ~np.isnan(f0)]

    if len(voiced_f0) < 10:
        return {
            "voiced_frames": int(len(voiced_f0)),
            "f0_cv": None,
            "suspicious": False,
            "score": 0.0,
            "note": "Insufficient voiced frames",
        }

    f0_cv = voiced_f0.std() / (voiced_f0.mean() + 1e-6)
    suspicious = f0_cv < 0.04  # abnormally stable pitch

    score = max(0.0, 1.0 - f0_cv * 15.0)

    return {
        "voiced_frames": int(len(voiced_f0)),
        "f0_mean_hz":    round(float(voiced_f0.mean()), 2),
        "f0_cv":         round(float(f0_cv), 5),
        "suspicious":    suspicious,
        "score":         round(float(score), 4),
    }


def _analyze_hnr(y: np.ndarray, sr: int) -> dict:
    """
    Harmonic-to-Noise Ratio approximation.
    Cloned voices often have unnaturally high HNR (missing breath noise).
    """
    harmonic, percussive = librosa.effects.hpss(y)
    harmonic_energy   = float(np.mean(harmonic ** 2))
    percussive_energy = float(np.mean(percussive ** 2))
    noise_energy      = float(np.mean((y - harmonic) ** 2))

    hnr = harmonic_energy / (noise_energy + 1e-10)
    hnr_db = 10 * np.log10(hnr + 1e-10)

    suspicious = hnr_db > 25.0  # too clean
    score = min(max(0.0, (hnr_db - 15.0) / 20.0), 1.0)

    return {
        "hnr_db":    round(float(hnr_db), 3),
        "suspicious": suspicious,
        "score":      round(float(score), 4),
    }


def _analyze_zcr(y: np.ndarray, sr: int) -> dict:
    """Zero-crossing rate distribution — robotic voices have narrow ZCR spread."""
    zcr = librosa.feature.zero_crossing_rate(y, frame_length=2048, hop_length=512)
    zcr_std = float(zcr.std())
    zcr_mean = float(zcr.mean())

    suspicious = zcr_std < 0.02
    score = max(0.0, 1.0 - zcr_std * 30.0)

    return {
        "zcr_mean": round(zcr_mean, 5),
        "zcr_std":  round(zcr_std, 5),
        "suspicious": suspicious,
        "score":      round(float(score), 4),
    }


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def analyze_audio(file_path: str) -> dict:
    """
    Main entry point for audio forensics.

    Returns
    -------
    dict with keys:
      score      float 0–1  (higher = more likely synthetic)
      confidence float 0–1
      details    dict
    """
    try:
        y, sr = librosa.load(file_path, sr=16000, mono=True, duration=60.0)

        if len(y) < sr * 0.5:   # less than 0.5 s
            return _error_result("Audio too short for reliable analysis")

        flatness = _analyze_mel_flatness(y, sr)
        flux     = _analyze_spectral_flux(y, sr)
        mfcc     = _analyze_mfcc_deltas(y, sr)
        pitch    = _analyze_pitch_stability(y, sr)
        hnr      = _analyze_hnr(y, sr)
        zcr      = _analyze_zcr(y, sr)

        weights = {
            "flatness": 0.20,
            "flux":     0.15,
            "mfcc":     0.20,
            "pitch":    0.25,
            "hnr":      0.10,
            "zcr":      0.10,
        }

        raw_score = (
            flatness["score"] * weights["flatness"] +
            flux["score"]     * weights["flux"]     +
            mfcc["score"]     * weights["mfcc"]     +
            pitch["score"]    * weights["pitch"]    +
            hnr["score"]      * weights["hnr"]      +
            zcr["score"]      * weights["zcr"]
        )

        confidence = _audio_confidence(raw_score)

        return {
            "score":      round(float(raw_score), 4),
            "confidence": round(float(confidence), 4),
            "details": {
                "mel_flatness":      flatness,
                "spectral_flux":     flux,
                "mfcc_deltas":       mfcc,
                "pitch_stability":   pitch,
                "harmonic_noise":    hnr,
                "zero_crossing_rate": zcr,
            },
        }

    except Exception as exc:
        logger.exception("Audio analysis failed: %s", exc)
        return _error_result(str(exc))


def _audio_confidence(score: float) -> float:
    return 1.0 / (1.0 + np.exp(-10.0 * (score - 0.45)))


def _error_result(msg: str) -> dict:
    return {
        "score": 0.0,
        "confidence": 0.0,
        "error": msg,
        "details": {},
    }
