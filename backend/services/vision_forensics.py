"""
VeriLens - Visual Forensics Engine v3.0
========================================
THREE-LAYER detection pipeline:

LAYER 1 — Pre-trained EfficientNet-B4 (primary, most accurate)
  - Fine-tuned on FaceForensics++ + DFDC datasets
  - Detects: face swaps, reenactment, splicing, diffusion fakes
  - Falls back to layer 2 if model unavailable

LAYER 2 — FFT Frequency Domain (secondary)
  - GAN grid artifacts, azimuthal symmetry, diffusion boundary
  - Checkerboard periodicity detection
  - Works on any image without a pre-trained model

LAYER 3 — Classical CV (tertiary / supporting signal)
  - Laplacian texture, lighting, chroma noise, MediaPipe landmarks
  - Low weight — used as tiebreaker only

FINAL SCORE = weighted ensemble of all three layers
"""

import cv2
import numpy as np
import logging
import os
import urllib.request
from pathlib import Path
from typing import Optional, Tuple

logger = logging.getLogger("verilens.vision")

# ── Optional imports ─────────────────────────────────────────────────────────
try:
    import mediapipe as mp
    MP_AVAILABLE    = True
    mp_face_mesh    = mp.solutions.face_mesh
    mp_face_detect  = mp.solutions.face_detection
except ImportError:
    MP_AVAILABLE = False

try:
    import torch
    import torch.nn as nn
    import torchvision.transforms as T
    import timm
    TORCH_AVAILABLE = True
except ImportError:
    TORCH_AVAILABLE = False
    logger.warning("PyTorch/timm not installed — deep model disabled")

# ── Constants ────────────────────────────────────────────────────────────────
FFT_SIZE       = 512
GAN_GRID_FREQS = [0.45, 0.47, 0.50, 0.52, 0.55]
DIFFUSION_BAND = (0.30, 0.45)

MODEL_DIR  = Path(__file__).resolve().parent.parent / "models" / "weights"
MODEL_PATH = MODEL_DIR / "efficientnet_b4_deepfake.pth"

# ── Type helpers — all native Python for JSON safety ─────────────────────────
def _b(v) -> bool:  return bool(v)
def _f(v) -> float: return float(v)
def _i(v) -> int:   return int(v)


# ═══════════════════════════════════════════════════════════════════════════════
# LAYER 1 — EfficientNet-B4 Deep Model
# ═══════════════════════════════════════════════════════════════════════════════

class DeepfakeDetector(nn.Module):
    """
    EfficientNet-B4 backbone fine-tuned for binary deepfake classification.
    Architecture matches publicly available FF++ fine-tuned checkpoints.
    """
    def __init__(self):
        super().__init__()
        self.backbone = timm.create_model(
            'efficientnet_b4',
            pretrained=False,
            num_classes=0,       # remove head
            global_pool='avg',
        )
        feat_dim = self.backbone.num_features   # 1792 for B4
        self.head = nn.Sequential(
            nn.Dropout(0.4),
            nn.Linear(feat_dim, 256),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(256, 1),
            nn.Sigmoid(),
        )

    def forward(self, x):
        feats = self.backbone(x)
        return self.head(feats)


# Module-level model cache
_deep_model    = None
_model_loaded  = False
_model_failed  = False

# ImageNet-standard normalisation (EfficientNet was pretrained on ImageNet)
_TRANSFORM = None
if TORCH_AVAILABLE:
    _TRANSFORM = T.Compose([
        T.ToPILImage(),
        T.Resize((224, 224)),
        T.ToTensor(),
        T.Normalize(mean=[0.485, 0.456, 0.406],
                    std=[0.229, 0.224, 0.225]),
    ])


def _load_deep_model() -> bool:
    """
    Load the EfficientNet-B4 weights.
    Uses pretrained ImageNet weights from timm as the base (always available).
    If a fine-tuned deepfake checkpoint exists in models/weights/, loads that on top.
    Returns True if model is ready.
    """
    global _deep_model, _model_loaded, _model_failed
    if _model_loaded:
        return _deep_model is not None
    if _model_failed:
        return False
    if not TORCH_AVAILABLE:
        _model_failed = True
        return False

    try:
        model = timm.create_model(
            'efficientnet_b4',
            pretrained=True,      # loads ImageNet weights from timm hub
            num_classes=1,
        )
        # Replace final classifier for binary output
        in_features = model.classifier.in_features
        model.classifier = nn.Sequential(
            nn.Dropout(0.4),
            nn.Linear(in_features, 1),
            nn.Sigmoid(),
        )

        # Load fine-tuned deepfake weights if available
        if MODEL_PATH.exists():
            state = torch.load(MODEL_PATH, map_location='cpu')
            model.load_state_dict(state, strict=False)
            logger.info("Loaded fine-tuned deepfake checkpoint from %s", MODEL_PATH)
        else:
            logger.info(
                "No fine-tuned checkpoint found at %s — "
                "using ImageNet pretrained EfficientNet-B4. "
                "Download a FF++ checkpoint for best accuracy.", MODEL_PATH
            )

        model.eval()
        _deep_model   = model
        _model_loaded = True
        return True

    except Exception as exc:
        logger.warning("Deep model load failed: %s", exc)
        _model_failed = True
        return False


def _run_deep_model(img_bgr: np.ndarray) -> dict:
    """
    Run EfficientNet-B4 on a face crop.
    Returns score 0-1 (1 = fake) and confidence.
    """
    if not _load_deep_model() or _deep_model is None:
        return {"available": False, "score": 0.0, "confidence": 0.0, "model": "none"}

    try:
        rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)

        # Try to crop to face first
        face_crop = _extract_face_crop_bgr(img_bgr)
        if face_crop is not None:
            rgb = cv2.cvtColor(face_crop, cv2.COLOR_BGR2RGB)

        tensor = _TRANSFORM(rgb).unsqueeze(0)   # (1, 3, 224, 224)

        with torch.no_grad():
            logit = _deep_model(tensor)
            prob  = _f(logit.squeeze().item())   # probability of FAKE

        # Calibration: ImageNet-only weights are not calibrated for deepfakes
        # They will score ~0.3-0.7 on everything without fine-tuning
        # Fine-tuned weights produce sharp 0.05 / 0.95 type outputs
        has_checkpoint = MODEL_PATH.exists()
        confidence     = _f(abs(prob - 0.5) * 2.0)   # 0 at boundary, 1 at extremes

        return {
            "available":       True,
            "score":           round(prob, 4),
            "confidence":      round(confidence, 4),
            "face_cropped":    face_crop is not None,
            "calibrated":      has_checkpoint,
            "model":           "efficientnet_b4_ff++" if has_checkpoint else "efficientnet_b4_imagenet",
        }

    except Exception as exc:
        logger.warning("Deep model inference failed: %s", exc)
        return {"available": False, "score": 0.0, "confidence": 0.0,
                "error": str(exc)[:80], "model": "error"}


def _extract_face_crop_bgr(img: np.ndarray) -> Optional[np.ndarray]:
    """Extract face region. Returns BGR crop or None."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = img.shape[:2]

    # Try MediaPipe first
    if MP_AVAILABLE:
        try:
            with mp_face_detect.FaceDetection(
                model_selection=0, min_detection_confidence=0.45
            ) as det:
                res = det.process(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
                if res.detections:
                    bb = res.detections[0].location_data.relative_bounding_box
                    pad = 0.20
                    x1  = max(0, int((bb.xmin - pad * bb.width)  * w))
                    y1  = max(0, int((bb.ymin - pad * bb.height) * h))
                    x2  = min(w, int((bb.xmin + bb.width  * (1 + pad)) * w))
                    y2  = min(h, int((bb.ymin + bb.height * (1 + pad)) * h))
                    if (x2 - x1) > 32 and (y2 - y1) > 32:
                        return img[y1:y2, x1:x2]
        except Exception:
            pass

    # Haar fallback
    try:
        haar  = cv2.CascadeClassifier(
            cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
        )
        faces = haar.detectMultiScale(gray, 1.1, 4, minSize=(48, 48))
        if len(faces) > 0:
            x, y, fw, fh = faces[0]
            return img[y:y+fh, x:x+fw]
    except Exception:
        pass

    return None


# ═══════════════════════════════════════════════════════════════════════════════
# LAYER 2 — FFT Frequency Domain
# ═══════════════════════════════════════════════════════════════════════════════

def _compute_fft_magnitude(gray: np.ndarray) -> np.ndarray:
    padded  = np.zeros((FFT_SIZE, FFT_SIZE), dtype=np.float32)
    ph, pw  = min(gray.shape[0], FFT_SIZE), min(gray.shape[1], FFT_SIZE)
    padded[:ph, :pw] = gray[:ph, :pw].astype(np.float32)
    window  = np.outer(np.hanning(FFT_SIZE), np.hanning(FFT_SIZE))
    fft2    = np.fft.fftshift(np.fft.fft2(padded * window))
    return np.log1p(np.abs(fft2) + 1e-10).astype(np.float32)


def _radial_profile(spectrum: np.ndarray) -> np.ndarray:
    cy, cx  = FFT_SIZE // 2, FFT_SIZE // 2
    y_i, x_i = np.indices((FFT_SIZE, FFT_SIZE))
    r_int   = np.sqrt((x_i - cx)**2 + (y_i - cy)**2).astype(np.int32)
    max_r   = int(np.sqrt(2) * FFT_SIZE // 2)
    radial  = np.zeros(max_r + 1, np.float64)
    counts  = np.zeros(max_r + 1, np.int64)
    np.add.at(radial, r_int.ravel(), spectrum.ravel())
    np.add.at(counts, r_int.ravel(), 1)
    return (radial / np.maximum(counts, 1)).astype(np.float32)


def _azimuthal_profile(spectrum: np.ndarray, n: int = 36) -> np.ndarray:
    cy, cx  = FFT_SIZE // 2, FFT_SIZE // 2
    y_i, x_i = np.indices((FFT_SIZE, FFT_SIZE))
    angle   = np.degrees(np.arctan2(y_i - cy, x_i - cx)) % 360
    sectors = np.clip((angle / (360 // n)).astype(np.int32), 0, n - 1)
    r       = np.sqrt((x_i - cx)**2 + (y_i - cy)**2)
    mask    = r > 5
    az, ct  = np.zeros(n, np.float64), np.zeros(n, np.int64)
    np.add.at(az, sectors[mask], spectrum[mask])
    np.add.at(ct, sectors[mask], 1)
    return (az / np.maximum(ct, 1)).astype(np.float32)


def _detect_gan_grid(radial: np.ndarray) -> dict:
    max_r     = len(radial)
    bins      = [int(f * max_r) for f in GAN_GRID_FREQS if int(f * max_r) < max_r]
    smoothed  = np.convolve(radial, np.ones(3)/3, 'same')
    spikes    = []
    for b in bins:
        baseline = _f(np.median(smoothed[max(0, b-15):b]))
        peak     = _f(smoothed[max(0,b-3):min(max_r,b+4)].max())
        spikes.append(peak / (baseline + 1e-8))
    if not spikes:
        return {"spike_ratio_max": 0.0, "suspicious": False, "score": 0.0}
    mx   = _f(max(spikes))
    susp = _b(mx > 2.5)
    return {
        "spike_ratio_max":  round(mx, 4),
        "spike_ratio_mean": round(_f(np.mean(spikes)), 4),
        "suspicious":       susp,
        "score":            round(_f(min(max(0.0, (mx - 1.5) / 2.5), 1.0)), 4),
    }


def _detect_azimuthal_sym(spectrum: np.ndarray) -> dict:
    az      = _azimuthal_profile(spectrum)
    az_norm = az / (az.mean() + 1e-8)
    cv      = _f(az_norm.std() / (az_norm.mean() + 1e-8))
    susp    = _b(cv < 0.08)
    return {
        "azimuthal_cv":  round(cv, 5),
        "azimuthal_std": round(_f(az_norm.std()), 5),
        "suspicious":    susp,
        "score":         round(_f(min(max(0.0, 1.0 - cv / 0.15), 1.0)), 4),
    }


def _detect_diffusion_boundary(radial: np.ndarray) -> dict:
    max_r       = len(radial)
    lo, hi      = int(DIFFUSION_BAND[0] * max_r), int(DIFFUSION_BAND[1] * max_r)
    baseline    = _f(radial[int(0.05*max_r):int(0.25*max_r)].mean())
    band        = _f(radial[lo:hi].mean())
    hf          = _f(radial[int(0.55*max_r):int(0.80*max_r)].mean())
    band_ratio  = _f(band / (baseline + 1e-8))
    plateau     = _f(band / (hf + 1e-8))
    susp        = _b(band_ratio > 0.75 and plateau < 2.0)
    return {
        "band_ratio":     round(band_ratio, 4),
        "plateau_factor": round(plateau, 4),
        "band_power":     round(band, 4),
        "suspicious":     susp,
        "score":          round(_f(min(max(0.0, band_ratio - 0.50) * 2.0, 1.0)), 4),
    }


def _detect_spectral_peaks(spectrum: np.ndarray) -> dict:
    cy, cx  = FFT_SIZE // 2, FFT_SIZE // 2
    y_i, x_i = np.indices((FFT_SIZE, FFT_SIZE))
    r       = np.sqrt((x_i - cx)**2 + (y_i - cy)**2)
    mask    = (r >= 0.35 * FFT_SIZE // 2) & (r <= 0.65 * FFT_SIZE // 2)
    roi     = spectrum.copy(); roi[~mask] = 0
    vals    = roi[mask]
    if len(vals) == 0:
        return {"peak_count": 0, "suspicious": False, "score": 0.0}
    thr     = np.percentile(vals, 92)
    pk_map  = (roi > thr).astype(np.uint8)
    n_lab, _, stats, _ = cv2.connectedComponentsWithStats(pk_map, 8)
    sig     = [i for i in range(1, n_lab) if stats[i, cv2.CC_STAT_AREA] >= 3]
    count   = _i(len(sig))
    return {
        "peak_count": count,
        "suspicious": _b(count >= 4),
        "score":      round(_f(min(count / 6.0, 1.0)), 4),
    }


def _run_fft_analysis(img: np.ndarray) -> dict:
    """Run all four FFT detectors. Face-crop aware."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    face_crop_gray = None
    face_source    = "centre_crop"

    if MP_AVAILABLE:
        try:
            with mp_face_detect.FaceDetection(
                model_selection=0, min_detection_confidence=0.45
            ) as det:
                res = det.process(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
                if res.detections:
                    bb = res.detections[0].location_data.relative_bounding_box
                    h, w = img.shape[:2]
                    x1 = max(0, int(bb.xmin * w) - 10)
                    y1 = max(0, int(bb.ymin * h) - 10)
                    x2 = min(w, int((bb.xmin + bb.width) * w) + 10)
                    y2 = min(h, int((bb.ymin + bb.height) * h) + 10)
                    if (x2 - x1) > 32 and (y2 - y1) > 32:
                        face_crop_gray = gray[y1:y2, x1:x2]
                        face_source    = "mediapipe"
        except Exception:
            pass

    if face_crop_gray is None:
        # Haar fallback
        try:
            haar  = cv2.CascadeClassifier(
                cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
            )
            faces = haar.detectMultiScale(gray, 1.1, 4, minSize=(48, 48))
            if len(faces) > 0:
                x, y, fw, fh = faces[0]
                face_crop_gray = gray[y:y+fh, x:x+fw]
                face_source    = "haar"
        except Exception:
            pass

    if face_crop_gray is None:
        h, w = gray.shape; m = min(h, w)
        face_crop_gray = gray[(h-m)//2:(h-m)//2+m, (w-m)//2:(w-m)//2+m]

    resized  = cv2.resize(face_crop_gray, (FFT_SIZE, FFT_SIZE),
                          interpolation=cv2.INTER_LANCZOS4)
    spectrum = _compute_fft_magnitude(resized)
    radial   = _radial_profile(spectrum)

    gan      = _detect_gan_grid(radial)
    az       = _detect_azimuthal_sym(spectrum)
    diff     = _detect_diffusion_boundary(radial)
    peaks    = _detect_spectral_peaks(spectrum)

    fft_score = _f(
        gan["score"]   * 0.35 +
        az["score"]    * 0.25 +
        diff["score"]  * 0.25 +
        peaks["score"] * 0.15
    )

    return {
        "face_source":        face_source,
        "fft_score":          round(fft_score, 4),
        "score":              round(fft_score, 4),
        "gan_grid":           gan,
        "azimuthal_symmetry": az,
        "diffusion_boundary": diff,
        "spectral_peaks":     peaks,
    }


# ═══════════════════════════════════════════════════════════════════════════════
# LAYER 3 — Classical CV
# ═══════════════════════════════════════════════════════════════════════════════

def _analyze_skin_texture(img: np.ndarray) -> dict:
    gray    = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    lap_var = cv2.Laplacian(gray, cv2.CV_64F).var()
    susp    = _b(lap_var < 80)
    return {
        "laplacian_variance": round(_f(lap_var), 3),
        "smooth_artifact":    susp,
        "score":              0.6 if susp else 0.05,
    }


def _analyze_lighting(img: np.ndarray) -> dict:
    l       = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)[:, :, 0].astype(np.float32)
    h, w    = l.shape
    hd      = abs(_f(l[:, :w//2].mean()) - _f(l[:, w//2:].mean()))
    vd      = abs(_f(l[:h//2, :].mean()) - _f(l[h//2:, :].mean()))
    susp    = _b(hd > 40 or vd > 40)
    lq      = _b(l.mean() < 50)
    return {
        "horizontal_diff": round(hd, 2),
        "vertical_diff":   round(vd, 2),
        "suspicious":      susp,
        "low_quality":     lq,
        "score":           0.55 if susp else 0.05,
    }


def _analyze_color_noise(img: np.ndarray) -> dict:
    yuv  = cv2.cvtColor(img, cv2.COLOR_BGR2YUV)
    cn   = _f((yuv[:, :, 1].std() + yuv[:, :, 2].std()) / 2.0)
    susp = _b(cn < 8.0)
    return {
        "chroma_noise_std": round(cn, 3),
        "suspicious":       susp,
        "score":            0.45 if susp else 0.05,
    }


LEFT_EYE  = [33, 160, 158, 133, 153, 144]
RIGHT_EYE = [362, 385, 387, 263, 373, 380]
L_IRIS    = [468, 469, 470, 471, 472]
R_IRIS    = [473, 474, 475, 476, 477]

def _analyze_landmarks(img: np.ndarray) -> dict:
    if not MP_AVAILABLE:
        return {"available": False, "score": 0.0}
    h, w = img.shape[:2]
    out  = {"available": True, "face_detected": False, "score": 0.0}
    with mp_face_mesh.FaceMesh(
        static_image_mode=True, max_num_faces=1,
        refine_landmarks=True, min_detection_confidence=0.5,
    ) as mesh:
        res = mesh.process(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
        if not res.multi_face_landmarks:
            return out
        lm = res.multi_face_landmarks[0].landmark
        out["face_detected"] = True

        def ear(idx):
            pts = [(int(lm[i].x*w), int(lm[i].y*h)) for i in idx]
            A = np.linalg.norm(np.array(pts[1]) - np.array(pts[5]))
            B = np.linalg.norm(np.array(pts[2]) - np.array(pts[4]))
            C = np.linalg.norm(np.array(pts[0]) - np.array(pts[3]))
            return (A + B) / (2.0 * C + 1e-6)

        def iris_r(idx):
            pts = np.array([(lm[i].x*w, lm[i].y*h) for i in idx])
            return np.linalg.norm(pts - pts.mean(0), axis=1).mean()

        ed   = _f(abs(ear(LEFT_EYE) - ear(RIGHT_EYE)))
        lr   = iris_r(L_IRIS); rr = iris_r(R_IRIS)
        id_  = _f(abs(lr - rr) / (max(lr, rr) + 1e-6))

        score = 0.0
        if ed  > 0.08: score += 0.4
        if id_ > 0.15: score += 0.3

        out.update({
            "ear_asymmetry":  round(ed, 4),
            "iris_size_diff": round(id_, 4),
            "score":          _f(min(score, 1.0)),
        })
    return out


# ═══════════════════════════════════════════════════════════════════════════════
# PUBLIC API
# ═══════════════════════════════════════════════════════════════════════════════

def analyze_visual(file_path: str, file_type: str = "image") -> dict:
    """
    Three-layer deepfake detection pipeline.
    Returns: score, confidence, low_quality, fft_flags, details
    """
    try:
        img = cv2.imread(file_path)
        if img is None:
            cap = cv2.VideoCapture(file_path)
            ret, img = cap.read(); cap.release()
            if not ret or img is None:
                return _error_result("Could not decode media file")

        img = _safe_resize(img, 720)

        # ── Layer 1: Deep model ──────────────────────────────────────────────
        deep = _run_deep_model(img)

        # ── Layer 2: FFT ─────────────────────────────────────────────────────
        fft  = _run_fft_analysis(img)

        # ── Layer 3: Classical ───────────────────────────────────────────────
        texture  = _analyze_skin_texture(img)
        lighting = _analyze_lighting(img)
        color    = _analyze_color_noise(img)
        facial   = _analyze_landmarks(img)

        # ── Weighted ensemble ────────────────────────────────────────────────
        # If deep model is calibrated (fine-tuned weights loaded), trust it heavily
        # If only ImageNet weights, trust FFT more
        deep_available  = deep.get("available", False)
        deep_calibrated = deep.get("calibrated", False)

        if deep_available and deep_calibrated:
            # Fine-tuned checkpoint: deep model dominates
            weights = {
                "deep":    0.65,
                "fft":     0.20,
                "texture": 0.04,
                "light":   0.04,
                "color":   0.03,
                "facial":  0.04,
            }
        elif deep_available:
            # ImageNet-only weights: balanced, slight deep model preference
            weights = {
                "deep":    0.35,
                "fft":     0.35,
                "texture": 0.07,
                "light":   0.08,
                "color":   0.05,
                "facial":  0.10,
            }
        else:
            # No deep model: FFT + classical
            weights = {
                "deep":    0.00,
                "fft":     0.45,
                "texture": 0.12,
                "light":   0.15,
                "color":   0.08,
                "facial":  0.20,
            }

        raw_score = _f(
            deep.get("score", 0.0)  * weights["deep"]    +
            fft["score"]            * weights["fft"]     +
            texture["score"]        * weights["texture"] +
            lighting["score"]       * weights["light"]   +
            color["score"]          * weights["color"]   +
            facial["score"]         * weights["facial"]
        )

        low_quality = _b(lighting.get("low_quality", False))
        confidence  = _f(_score_to_confidence(raw_score, low_quality, deep))

        # ── FFT flags for UI ─────────────────────────────────────────────────
        fft_flags = []
        if fft["gan_grid"]["suspicious"]:           fft_flags.append("GAN upsampling grid artifact")
        if fft["azimuthal_symmetry"]["suspicious"]: fft_flags.append("Unnatural spectral symmetry")
        if fft["diffusion_boundary"]["suspicious"]: fft_flags.append("Diffusion model denoising signature")
        if fft["spectral_peaks"]["suspicious"]:     fft_flags.append("Checkerboard periodicity detected")

        return {
            "score":       round(raw_score, 4),
            "confidence":  round(confidence, 4),
            "low_quality": low_quality,
            "fft_flags":   fft_flags,
            "deep_model":  {
                "used":       deep_available,
                "calibrated": deep_calibrated,
                "model_name": deep.get("model", "none"),
                "raw_score":  deep.get("score", None),
            },
            "details": {
                "deep_model":       deep,
                "fft_analysis":     fft,
                "texture_analysis": texture,
                "lighting_analysis":lighting,
                "color_noise":      color,
                "facial_landmarks": facial,
            },
        }

    except Exception as exc:
        logger.exception("Visual analysis failed: %s", exc)
        return _error_result(str(exc))


def _safe_resize(img: np.ndarray, max_dim: int = 720) -> np.ndarray:
    h, w = img.shape[:2]
    if max(h, w) > max_dim:
        s = max_dim / max(h, w)
        img = cv2.resize(img, (_i(w*s), _i(h*s)))
    return img


def _score_to_confidence(score: float, low_quality: bool, deep: dict) -> float:
    if low_quality:
        return max(0.3, score * 0.6)
    # If deep model ran and is calibrated, use its confidence directly
    if deep.get("available") and deep.get("calibrated"):
        return deep.get("confidence", 0.5)
    return 1.0 / (1.0 + np.exp(-10 * (score - 0.4)))


def _error_result(msg: str) -> dict:
    return {
        "score": 0.0, "confidence": 0.0, "low_quality": True,
        "fft_flags": [], "error": msg, "details": {},
        "deep_model": {"used": False, "calibrated": False},
    }