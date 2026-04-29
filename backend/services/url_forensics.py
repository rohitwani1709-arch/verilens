"""
VeriLens - URL Forensics Engine

Analyzes a URL for manipulation/misinformation signals:
  1. Domain reputation  — age, TLD risk, homoglyph spoofing
  2. SSL/TLS check      — certificate validity
  3. Page content fetch — title, meta, visible text snapshot
  4. Headline analysis  — sensationalism scoring
  5. Structural signals — ad density hints, missing author/date
  6. Known pattern DB   — regex patterns for clickbait / disinfo sites
"""

import re
import logging
import hashlib
import socket
import ssl
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urlparse

import httpx

logger = logging.getLogger("verilens.url")

# ---------------------------------------------------------------------------
# Risk TLDs (commonly used in phishing / low-credibility sites)
# ---------------------------------------------------------------------------
HIGH_RISK_TLDS = {
    ".tk", ".ml", ".ga", ".cf", ".gq", ".xyz", ".top", ".click",
    ".link", ".work", ".date", ".loan", ".win", ".bid", ".stream",
}

CREDIBLE_TLDS = {
    ".gov", ".edu", ".ac.uk", ".ac.in", ".mil",
}

# ---------------------------------------------------------------------------
# Sensationalist headline word patterns
# ---------------------------------------------------------------------------
SENSATIONAL_PATTERNS = [
    r"\b(shocking|bombshell|explosive|mind.blowing|unbelievable)\b",
    r"\b(they don.t want you to know|what (the )?media won.t tell)\b",
    r"\b(secret(s)? (revealed|exposed|leaked))\b",
    r"\b(100\s*%\s*(proven|confirmed|guaranteed))\b",
    r"\b(wake up|sheeple|sheep|deep state|plandemic|scamdemic)\b",
    r"\b(miracle cure|doctors hate|big pharma|suppressed truth)\b",
    r"\bCLICK (HERE|NOW)\b",
    r"(!{2,}|\?{2,})",   # multiple !! or ??
]

CREDIBILITY_SIGNALS = [
    r"<meta[^>]+author",
    r"<time[^>]+datetime",
    r'"datePublished"',
    r'"author"\s*:\s*"',
    r'rel="canonical"',
]


# ---------------------------------------------------------------------------
# Sub-analyses
# ---------------------------------------------------------------------------

def _analyze_domain(parsed_url) -> dict:
    domain   = parsed_url.netloc.lower().replace("www.", "")
    tld      = "." + domain.split(".")[-1] if "." in domain else ""
    hostname = parsed_url.hostname or ""

    score = 0.0
    flags = []

    # TLD risk
    if tld in HIGH_RISK_TLDS:
        score += 0.4
        flags.append(f"high-risk TLD ({tld})")
    elif tld in CREDIBLE_TLDS:
        score -= 0.1

    # IP address as hostname (no real domain)
    ip_pattern = r"^\d{1,3}(\.\d{1,3}){3}$"
    if re.match(ip_pattern, hostname):
        score += 0.5
        flags.append("IP address used instead of domain name")

    # Homoglyph / typosquatting check (simple: many hyphens or digits)
    hyphen_count = domain.count("-")
    digit_count  = sum(c.isdigit() for c in domain.split(".")[0])
    if hyphen_count >= 2:
        score += 0.2
        flags.append(f"domain has {hyphen_count} hyphens (possible typosquat)")
    if digit_count >= 3:
        score += 0.15
        flags.append("many digits in domain name")

    # Subdomain depth
    subdomain_depth = len(domain.split(".")) - 2
    if subdomain_depth >= 3:
        score += 0.2
        flags.append(f"deep subdomain nesting ({subdomain_depth} levels)")

    # URL length
    full_url_len = len(parsed_url.geturl())
    if full_url_len > 200:
        score += 0.15
        flags.append(f"very long URL ({full_url_len} chars)")

    return {
        "domain":         domain,
        "tld":            tld,
        "subdomain_depth": subdomain_depth,
        "url_length":     full_url_len,
        "flags":          flags,
        "score":          round(min(score, 1.0), 4),
    }


def _check_ssl(hostname: str, port: int = 443) -> dict:
    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((hostname, port), timeout=5) as sock:
            with ctx.wrap_socket(sock, server_hostname=hostname) as ssock:
                cert = ssock.getpeercert()
                expiry_str = cert.get("notAfter", "")
                expiry = datetime.strptime(expiry_str, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
                days_left = (expiry - datetime.now(timezone.utc)).days
                return {
                    "valid":     True,
                    "days_left": days_left,
                    "expiring_soon": days_left < 30,
                    "score": 0.3 if days_left < 30 else 0.0,
                }
    except ssl.SSLCertVerificationError:
        return {"valid": False, "error": "Certificate verification failed", "score": 0.5}
    except Exception as exc:
        return {"valid": None, "error": str(exc)[:80], "score": 0.1}


def _analyze_content(html: str, url: str) -> dict:
    score  = 0.0
    flags  = []

    # Title extraction
    title_match = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
    title = re.sub(r"<[^>]+>", "", title_match.group(1)).strip() if title_match else ""

    # Sensationalism scoring
    sensational_hits = []
    text_to_check = (title + " " + html[:5000]).lower()
    for pattern in SENSATIONAL_PATTERNS:
        matches = re.findall(pattern, text_to_check, re.IGNORECASE)
        if matches:
            sensational_hits.append(pattern[:40])
            score += 0.12

    # Credibility signals
    credibility_hits = sum(
        1 for p in CREDIBILITY_SIGNALS
        if re.search(p, html[:8000], re.IGNORECASE)
    )
    credibility_score = credibility_hits / len(CREDIBILITY_SIGNALS)
    score -= credibility_score * 0.2   # reward credibility signals

    # Excessive caps in title
    if title:
        caps_ratio = sum(1 for c in title if c.isupper()) / (len(title) + 1)
        if caps_ratio > 0.5:
            score += 0.15
            flags.append("title is mostly uppercase (clickbait signal)")

    # Ad/tracking density (simple script tag count)
    script_count = len(re.findall(r"<script", html, re.IGNORECASE))
    if script_count > 25:
        score += 0.1
        flags.append(f"high script density ({script_count} scripts)")

    if sensational_hits:
        flags.append(f"sensational language patterns detected")

    if credibility_hits == 0:
        flags.append("no author, date, or structured metadata found")
        score += 0.15

    return {
        "title":            title[:120],
        "sensational_hits": len(sensational_hits),
        "credibility_signals": credibility_hits,
        "script_count":     script_count,
        "flags":            flags,
        "score":            round(min(max(score, 0.0), 1.0), 4),
    }


async def _fetch_page(url: str) -> Optional[str]:
    headers = {
        "User-Agent": "Mozilla/5.0 (compatible; VeriLens/1.0; +https://verilens.ai)",
        "Accept": "text/html,application/xhtml+xml,*/*;q=0.8",
    }
    try:
        async with httpx.AsyncClient(
            timeout=10,
            follow_redirects=True,
            verify=False,          # we do SSL check separately
            headers=headers,
        ) as client:
            resp = await client.get(url)
            return resp.text
    except Exception as exc:
        logger.warning("Page fetch failed for %s: %s", url, exc)
        return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

async def analyze_url(url: str) -> dict:
    """
    Analyze a URL for manipulation / misinformation signals.

    Returns dict with: score, confidence, verdict, explanation, details
    """
    try:
        # Normalize
        if not url.startswith(("http://", "https://")):
            url = "https://" + url

        parsed = urlparse(url)
        hostname = parsed.hostname or ""

        if not hostname:
            return _error_result("Invalid URL — could not parse hostname")

        # --- Run analyses ---
        domain_result = _analyze_domain(parsed)

        ssl_result = _check_ssl(hostname) if parsed.scheme == "https" else {
            "valid": False, "error": "HTTP only (no SSL)", "score": 0.3
        }

        html = await _fetch_page(url)
        content_result = _analyze_content(html, url) if html else {
            "title": "", "flags": ["page could not be fetched"],
            "score": 0.2, "sensational_hits": 0,
            "credibility_signals": 0, "script_count": 0,
        }

        # Weighted combination
        weights = {"domain": 0.40, "ssl": 0.20, "content": 0.40}
        raw_score = (
            domain_result["score"]  * weights["domain"]  +
            ssl_result["score"]     * weights["ssl"]      +
            content_result["score"] * weights["content"]
        )

        raw_score = round(min(max(raw_score, 0.0), 1.0), 4)

        # Verdict
        if raw_score >= 0.55:
            verdict = "Fake"
        elif raw_score >= 0.30:
            verdict = "Suspicious"
        else:
            verdict = "Real"

        # Confidence
        confidence = round(1.0 / (1.0 + __import__("math").exp(-10 * (raw_score - 0.4))), 4)

        # Explanation
        all_flags = (
            domain_result.get("flags", []) +
            content_result.get("flags", []) +
            ([ssl_result.get("error", "")] if not ssl_result.get("valid") else [])
        )
        explanation = (
            f"URL analysis score: {raw_score:.2f}. "
            + (f"Issues found: {'; '.join(all_flags[:4])}." if all_flags else "No major risk signals detected.")
        )

        return {
            "score":       raw_score,
            "confidence":  confidence,
            "verdict":     verdict,
            "explanation": explanation,
            "url":         url,
            "details": {
                "domain":  domain_result,
                "ssl":     ssl_result,
                "content": content_result,
            },
        }

    except Exception as exc:
        logger.exception("URL analysis failed: %s", exc)
        return _error_result(str(exc))


def _error_result(msg: str) -> dict:
    return {
        "score": 0.0, "confidence": 0.0,
        "verdict": "Suspicious", "explanation": msg,
        "url": "", "details": {},
    }
