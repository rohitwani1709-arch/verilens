"""
VeriLens - Cross-Modal Correlation & Verdict Engine

Implements the constraint:
  "If visual confidence is high but lighting is too poor to process,
   or if audio contradicts visuals, default to 'Suspicious'
   with an explanation — rather than falsely flagging as Fake."
"""

from typing import Optional


# ---------------------------------------------------------------------------
# Thresholds
# ---------------------------------------------------------------------------
FAKE_THRESHOLD       = 0.65   # combined score → Fake
SUSPICIOUS_THRESHOLD = 0.40   # combined score → Suspicious
CONFLICT_DELTA       = 0.35   # |visual_score - audio_score| → conflict


def compute_verdict(
    visual_result: Optional[dict],
    audio_result:  Optional[dict],
    file_type: str,
) -> dict:
    """
    Combine per-modality results into a final verdict.

    Parameters
    ----------
    visual_result : dict | None  — output from vision_forensics.analyze_visual()
    audio_result  : dict | None  — output from audio_forensics.analyze_audio()
    file_type     : "image" | "audio" | "video"

    Returns
    -------
    dict with keys: verdict, confidence, combined_score, explanation,
                    cross_modal_conflict, low_quality_flag,
                    visual_score, audio_score
    """
    visual_score = visual_result.get("score", 0.0) if visual_result else None
    audio_score  = audio_result.get("score",  0.0) if audio_result  else None
    visual_conf  = visual_result.get("confidence", 0.0) if visual_result else 0.0
    audio_conf   = audio_result.get("confidence",  0.0) if audio_result  else 0.0
    low_quality  = (visual_result or {}).get("low_quality", False)

    explanations = []
    cross_modal_conflict = False

    # -----------------------------------------------------------------------
    # 1. Determine combined score based on available modalities
    # -----------------------------------------------------------------------
    if visual_score is not None and audio_score is not None:
        # Both modalities — weighted average
        combined = visual_score * 0.55 + audio_score * 0.45
        combined_conf = visual_conf * 0.55 + audio_conf * 0.45

        # Check for cross-modal conflict
        if abs(visual_score - audio_score) > CONFLICT_DELTA:
            cross_modal_conflict = True
            high_mod  = "visual" if visual_score > audio_score else "audio"
            low_mod   = "audio"  if visual_score > audio_score else "visual"
            explanations.append(
                f"Cross-modal conflict detected: {high_mod} analysis indicates "
                f"manipulation ({_score_label(max(visual_score, audio_score))}) "
                f"while {low_mod} analysis shows minimal artifacts "
                f"({_score_label(min(visual_score, audio_score))}). "
                "Defaulting to Suspicious to avoid false classification."
            )

    elif visual_score is not None:
        combined = visual_score
        combined_conf = visual_conf
        if file_type == "video":
            explanations.append("Audio track could not be processed — verdict based on visual analysis only.")

    elif audio_score is not None:
        combined = audio_score
        combined_conf = audio_conf

    else:
        return {
            "verdict":             "Suspicious",
            "confidence":          0.0,
            "combined_score":      0.0,
            "explanation":         "No modality could be analyzed. File may be corrupted or unsupported.",
            "cross_modal_conflict": False,
            "low_quality_flag":    True,
            "visual_score":        None,
            "audio_score":         None,
        }

    # -----------------------------------------------------------------------
    # 2. Low-quality visual override
    # -----------------------------------------------------------------------
    if low_quality and visual_conf > 0.6:
        cross_modal_conflict = True
        explanations.append(
            "Visual confidence is high but image quality is too poor "
            "(underexposed / heavily compressed) to confirm manipulation. "
            "Defaulting to Suspicious."
        )

    # -----------------------------------------------------------------------
    # 3. Assign verdict
    # -----------------------------------------------------------------------
    if cross_modal_conflict:
        verdict = "Suspicious"
        combined_conf = min(combined_conf, 0.70)
    elif combined >= FAKE_THRESHOLD:
        verdict = "Fake"
        explanations.append(_fake_explanation(visual_result, audio_result))
    elif combined >= SUSPICIOUS_THRESHOLD:
        verdict = "Suspicious"
        explanations.append(_suspicious_explanation(visual_result, audio_result))
    else:
        verdict = "Real"
        explanations.append("No significant manipulation artifacts detected across analyzed modalities.")

    return {
        "verdict":              verdict,
        "confidence":           round(float(combined_conf), 4),
        "combined_score":       round(float(combined), 4),
        "explanation":          " ".join(explanations).strip(),
        "cross_modal_conflict": cross_modal_conflict,
        "low_quality_flag":     low_quality,
        "visual_score":         round(float(visual_score), 4) if visual_score is not None else None,
        "audio_score":          round(float(audio_score),  4) if audio_score  is not None else None,
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _score_label(score: float) -> str:
    if score >= FAKE_THRESHOLD:
        return f"high anomaly ({score:.2f})"
    if score >= SUSPICIOUS_THRESHOLD:
        return f"moderate anomaly ({score:.2f})"
    return f"low anomaly ({score:.2f})"


def _fake_explanation(vis: Optional[dict], aud: Optional[dict]) -> str:
    flags = []
    if vis:
        d = vis.get("details", {})
        if d.get("texture_analysis", {}).get("smooth_artifact"):
            flags.append("unnatural skin texture smoothing")
        if d.get("facial_landmarks", {}).get("ear_asymmetry", 0) > 0.08:
            flags.append("eye aspect ratio asymmetry")
        if d.get("lighting_analysis", {}).get("suspicious"):
            flags.append("lighting direction inconsistency")
    if aud:
        d = aud.get("details", {})
        if d.get("pitch_stability", {}).get("suspicious"):
            flags.append("robotic pitch stability")
        if d.get("mel_flatness", {}).get("suspicious"):
            flags.append("synthetic spectral flatness")
        if d.get("mfcc_deltas", {}).get("suspicious"):
            flags.append("unnatural speech co-articulation")

    if flags:
        return f"Multiple manipulation indicators found: {', '.join(flags)}."
    return "High anomaly score detected across forensic features."


def _suspicious_explanation(vis: Optional[dict], aud: Optional[dict]) -> str:
    flags = []
    if vis and vis.get("score", 0) >= 0.35:
        flags.append("moderate visual anomalies")
    if aud and aud.get("score", 0) >= 0.35:
        flags.append("moderate audio artifacts")
    if flags:
        return f"Partial manipulation signals detected ({', '.join(flags)}). Manual review recommended."
    return "Borderline anomaly scores detected. Cannot rule out manipulation."
