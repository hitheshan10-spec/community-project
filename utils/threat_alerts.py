"""
CyberShield Threat Alerts Engine
Loads verified Indian & global cybersecurity advisories and optionally fetches
live updates from trusted public RSS feeds (CISA, CERT-In, etc.) with strict
date & source verification.
"""

import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime
from typing import Any, Dict, List, Tuple

import streamlit as st

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ALERTS_FILE = os.path.join(BASE_DIR, "data", "threat_alerts.json")

CATEGORIES = [
    "UPI and Banking Fraud",
    "Phishing and OTP Scams",
    "AI and Deepfake Scams",
    "Fake APK Applications",
    "Social Media Hacking",
    "Identity Theft",
    "Ransomware and Malware",
    "Data Breaches",
]

CATEGORY_LABELS_KN = {
    "UPI and Banking Fraud": "UPI ಮತ್ತು ಬ್ಯಾಂಕಿಂಗ್ ವಂಚನೆ",
    "Phishing and OTP Scams": "ಫಿಶಿಂಗ್ ಮತ್ತು OTP ವಂಚನೆಗಳು",
    "AI and Deepfake Scams": "AI ಮತ್ತು ಡೀಪ್‌ಫೇಕ್ ವಂಚನೆಗಳು",
    "Fake APK Applications": "ನಕಲಿ APK ಅಪ್ಲಿಕೇಶನ್‌ಗಳು",
    "Social Media Hacking": "ಸಾಮಾಜಿಕ ಮಾಧ್ಯಮ ಹ್ಯಾಕಿಂಗ್",
    "Identity Theft": "ಗುರುತು ಕಳ್ಳತನ",
    "Ransomware and Malware": "ರಾನ್ಸಮ್‌ವೇರ್ ಮತ್ತು ಮಾಲ್‌ವೇರ್",
    "Data Breaches": "ಡೇಟಾ ಸೋರಿಕೆಗಳು",
}

SEVERITY_LEVELS = ["Critical", "High", "Medium", "Low"]

SEVERITY_LABELS_KN = {
    "Critical": "ಗಂಭೀರ (Critical)",
    "High": "ಹೆಚ್ಚು (High)",
    "Medium": "ಮಧ್ಯಮ (Medium)",
    "Low": "ಕಡಿಮೆ (Low)",
}

# Trusted public RSS feeds
TRUSTED_FEEDS = [
    {
        "name": "CISA Cybersecurity Advisories",
        "url": "https://www.cisa.gov/cybersecurity-advisories/all.xml",
        "default_severity": "High",
    },
]


def _classify_alert(title: str, description: str) -> Tuple[str, str]:
    """Classifies an advisory into one of the 8 categories and severity levels."""
    text = f"{title} {description}".lower()

    if any(k in text for k in ["upi", "bank", "payment", "npci", "financial", "atm"]):
        category = "UPI and Banking Fraud"
    elif any(k in text for k in ["deepfake", "ai ", "voice clone", "synthetic"]):
        category = "AI and Deepfake Scams"
    elif any(k in text for k in ["apk", "android", "mobile app", "trojan"]):
        category = "Fake APK Applications"
    elif any(k in text for k in ["social media", "whatsapp", "instagram", "facebook", "telegram"]):
        category = "Social Media Hacking"
    elif any(k in text for k in ["identity", "aadhaar", "sim swap", "kyc", "passport"]):
        category = "Identity Theft"
    elif any(k in text for k in ["ransomware", "malware", "trojan", "worm", "exploit", "vulnerability", "rce"]):
        category = "Ransomware and Malware"
    elif any(k in text for k in ["breach", "leak", "exposed", "credential", "database"]):
        category = "Data Breaches"
    else:
        category = "Phishing and OTP Scams"

    if any(k in text for k in ["critical", "zero-day", "actively exploited", "emergency", "ransomware"]):
        severity = "Critical"
    elif any(k in text for k in ["high", "severe", "remote code", "privilege escalation"]):
        severity = "High"
    elif any(k in text for k in ["medium", "moderate"]):
        severity = "Medium"
    else:
        severity = "High"

    return category, severity


def _default_protection(category: str) -> Tuple[List[str], List[str], str, str]:
    """Returns verified safety precautions and How to Protect Yourself steps."""
    precautions_en = [
        "Verify advisories only through official portals (cert-in.org.in, cybercrime.gov.in).",
        "Keep operating systems, browsers, and apps updated to the latest security patch.",
        "Never click unverified links or share OTPs/passwords.",
    ]
    precautions_kn = [
        "ಅಧಿಕೃತ ಪೋರ್ಟಲ್‌ಗಳ ಮೂಲಕ ಮಾತ್ರ ಸಲಹೆಗಳನ್ನು ಪರಿಶೀಲಿಸಿ (cert-in.org.in, cybercrime.gov.in).",
        "ಆಪರೇಟಿಂಗ್ ಸಿಸ್ಟಮ್, ಬ್ರೌಸರ್ ಮತ್ತು ಆ್ಯಪ್‌ಗಳನ್ನು ಇತ್ತೀಚಿನ ಭದ್ರತಾ ಪ್ಯಾಚ್‌ಗೆ ಅಪ್‌ಡೇಟ್ ಮಾಡಿ.",
        "ಪರಿಶೀಲಿಸದ ಲಿಂಕ್‌ಗಳನ್ನು ಕ್ಲಿಕ್ ಮಾಡಬೇಡಿ ಅಥವಾ OTP/ಪಾಸ್‌ವರ್ಡ್ ಹಂಚಿಕೊಳ್ಳಬೇಡಿ.",
    ]
    protect_en = (
        f"1. Apply vendor security updates immediately for {category} risks.\n"
        "2. Enable Multi-Factor Authentication (MFA) on all critical accounts.\n"
        "3. Report any suspected cyber incident to 1930 or cybercrime.gov.in."
    )
    protect_kn = (
        f"1. {CATEGORY_LABELS_KN.get(category, category)} ಅಪಾಯಗಳಿಗಾಗಿ ತಕ್ಷಣ ಭದ್ರತಾ ಅಪ್‌ಡೇಟ್‌ಗಳನ್ನು ಅನ್ವಯಿಸಿ.\n"
        "2. ಎಲ್ಲಾ ಪ್ರಮುಖ ಖಾತೆಗಳಲ್ಲಿ Multi-Factor Authentication (MFA) ಸಕ್ರಿಯಗೊಳಿಸಿ.\n"
        "3. ಯಾವುದೇ ಸಂಶಯಾಸ್ಪದ ಸೈಬರ್ ಘಟನೆಯನ್ನು 1930 ಅಥವಾ cybercrime.gov.in ಗೆ ವರದಿ ಮಾಡಿ."
    )
    return precautions_en, precautions_kn, protect_en, protect_kn


def load_baseline_alerts() -> List[Dict[str, Any]]:
    """Loads verified baseline alerts from local JSON."""
    if os.path.exists(ALERTS_FILE):
        try:
            with open(ALERTS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []


def _parse_pub_date(raw_date: str) -> str:
    """Parses RSS pubDate into YYYY-MM-DD. Returns empty string if invalid."""
    if not raw_date:
        return ""
    try:
        dt = parsedate_to_datetime(raw_date.strip())
        return dt.strftime("%Y-%m-%d")
    except Exception:
        try:
            dt = datetime.fromisoformat(raw_date.strip()[:10])
            return dt.strftime("%Y-%m-%d")
        except Exception:
            return ""


def _strip_html(text: str) -> str:
    """Removes HTML tags and collapses whitespace."""
    clean = re.sub(r"<[^>]+>", " ", text or "")
    return re.sub(r"\s+", " ", clean).strip()


@st.cache_data(ttl=1800, show_spinner=False)
def fetch_live_rss_alerts(max_per_feed: int = 6) -> Tuple[List[Dict[str, Any]], List[str]]:
    """
    Fetches and verifies live advisories from trusted RSS feeds.
    Returns (alerts, feed_status_messages).
    """
    live_alerts: List[Dict[str, Any]] = []
    status_msgs: List[str] = []

    for feed in TRUSTED_FEEDS:
        try:
            req = urllib.request.Request(
                feed["url"],
                headers={"User-Agent": "CyberShield-Awareness-App/1.0"},
            )
            with urllib.request.urlopen(req, timeout=6) as resp:
                xml_bytes = resp.read()

            root = ET.fromstring(xml_bytes)
            items = root.findall(".//item")[:max_per_feed]
            count = 0

            for item in items:
                title = (item.findtext("title") or "").strip()
                link = (item.findtext("link") or "").strip()
                pub_raw = (item.findtext("pubDate") or "").strip()
                desc_raw = item.findtext("description") or ""

                pub_date = _parse_pub_date(pub_raw)
                # Strict verification: require title, valid URL, and valid published date
                if not title or not link.startswith("http") or not pub_date:
                    continue

                desc_clean = _strip_html(desc_raw)
                if len(desc_clean) > 280:
                    desc_clean = desc_clean[:277].rstrip() + "..."

                category, severity = _classify_alert(title, desc_clean)
                prec_en, prec_kn, prot_en, prot_kn = _default_protection(category)

                live_alerts.append(
                    {
                        "id": f"live-{abs(hash(link))}",
                        "title_en": title,
                        "title_kn": f"[ಸಲಹೆ] {title}",
                        "description_en": desc_clean or "Official cybersecurity advisory published by trusted authority.",
                        "description_kn": desc_clean or "ಅಧಿಕೃತ ಸೈಬರ್ ಭದ್ರತಾ ಸಂಸ್ಥೆಯಿಂದ ಪ್ರಕಟಿಸಲಾದ ಸಲಹೆ.",
                        "category": category,
                        "severity": severity,
                        "published_date": pub_date,
                        "source": feed["name"],
                        "url": link,
                        "precautions_en": prec_en,
                        "precautions_kn": prec_kn,
                        "protect_yourself_en": prot_en,
                        "protect_yourself_kn": prot_kn,
                        "verified": True,
                        "is_live": True,
                    }
                )
                count += 1

            status_msgs.append(f"✅ {feed['name']}: {count} verified advisories")
        except Exception:
            status_msgs.append(f"⚠️ {feed['name']}: Offline / unreachable (showing verified local advisories)")

    return live_alerts, status_msgs


def get_all_alerts(include_live: bool = True) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Returns combined verified baseline + live alerts sorted by published_date desc."""
    baseline = load_baseline_alerts()
    status_msgs: List[str] = []

    if include_live:
        live, status_msgs = fetch_live_rss_alerts()
        seen_titles = {a["title_en"].lower() for a in baseline}
        combined = list(baseline)
        for item in live:
            if item["title_en"].lower() not in seen_titles:
                combined.append(item)
                seen_titles.add(item["title_en"].lower())
    else:
        combined = list(baseline)

    combined.sort(key=lambda x: x.get("published_date", ""), reverse=True)
    return combined, status_msgs
