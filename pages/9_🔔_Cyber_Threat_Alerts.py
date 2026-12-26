"""
CyberShield Cyber Threat Alerts Dashboard
Real-time verified cybersecurity advisories from CERT-In, I4C, NPCI, UIDAI, and CISA.
"""

import html
import os
import sys
from datetime import datetime, timedelta
import streamlit as st
import streamlit.components.v1 as components

# Configure page settings
st.set_page_config(
    page_title="Cyber Threat Alerts - CyberShield",
    page_icon="🔔",
    layout="wide",
)

# Include parent directory in sys.path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from utils.progress import render_page_header, render_footer
from utils.translation import t, get_current_language
from utils.threat_alerts import (
    CATEGORIES,
    CATEGORY_LABELS_KN,
    SEVERITY_LEVELS,
    SEVERITY_LABELS_KN,
    fetch_live_rss_alerts,
    get_all_alerts,
)


def _severity_badge(severity: str, lang: str) -> str:
    colors = {
        "Critical": ("#ff3366", "rgba(255, 51, 102, 0.16)", "rgba(255, 51, 102, 0.45)"),
        "High": ("#ff6b6b", "rgba(255, 107, 107, 0.14)", "rgba(255, 107, 107, 0.4)"),
        "Medium": ("#ffb703", "rgba(255, 183, 3, 0.14)", "rgba(255, 183, 3, 0.4)"),
        "Low": ("#00ff9d", "rgba(0, 255, 157, 0.14)", "rgba(0, 255, 157, 0.4)"),
    }
    fg, bg, border = colors.get(severity, ("#00f0ff", "rgba(0,240,255,0.12)", "rgba(0,240,255,0.35)"))
    label = severity if lang == "en" else SEVERITY_LABELS_KN.get(severity, severity)
    return (
        f'<span style="display:inline-block;padding:4px 10px;border-radius:999px;'
        f'font-size:12px;font-weight:700;color:{fg};background:{bg};border:1px solid {border};">'
        f'● {html.escape(label)}</span>'
    )


def _render_push_notification_widget(lang: str, top_alert_title: str):
    """Renders browser Web Notifications API control with user permission."""
    btn_label = "🔔 Enable Browser Alerts" if lang == "en" else "🔔 ಬ್ರೌಸರ್ ಎಚ್ಚರಿಕೆಗಳನ್ನು ಸಕ್ರಿಯಗೊಳಿಸಿ"
    test_label = "Send Test Alert" if lang == "en" else "ಪರೀಕ್ಷಾ ಎಚ್ಚರಿಕೆ ಕಳುಹಿಸಿ"
    status_prefix = "Notification Status:" if lang == "en" else "ಅಧಿಸೂಚನೆ ಸ್ಥಿತಿ:"
    safe_title = html.escape(top_alert_title).replace("'", "\\'")

    components.html(
        f"""
        <div style="display:flex;align-items:center;gap:12px;flex-wrap:wrap;
                    background:rgba(13,23,49,0.75);border:1px solid rgba(0,240,255,0.2);
                    border-radius:12px;padding:12px 16px;font-family:'Plus Jakarta Sans',sans-serif;color:#f8fafc;">
            <button id="enableBtn" onclick="requestNotifPerm()"
                style="background:linear-gradient(135deg,#00f0ff,#0080ff);color:#060913;
                       border:none;border-radius:8px;padding:8px 14px;font-weight:700;cursor:pointer;font-size:13px;">
                {btn_label}
            </button>
            <button id="testBtn" onclick="sendTestNotif()"
                style="background:rgba(255,51,102,0.16);color:#ff3366;border:1px solid rgba(255,51,102,0.45);
                       border-radius:8px;padding:8px 14px;font-weight:700;cursor:pointer;font-size:13px;">
                {test_label}
            </button>
            <span id="permStatus" style="font-size:13px;color:#94a3b8;">{status_prefix} Checking...</span>
        </div>
        <script>
            function updateStatus() {{
                const el = document.getElementById('permStatus');
                if (!('Notification' in window)) {{
                    el.textContent = '{status_prefix} Not supported in this browser';
                    return;
                }}
                const p = Notification.permission;
                el.textContent = '{status_prefix} ' + p.toUpperCase();
                el.style.color = p === 'granted' ? '#00ff9d' : (p === 'denied' ? '#ff3366' : '#ffb703');
            }}
            function requestNotifPerm() {{
                if (!('Notification' in window)) return;
                Notification.requestPermission().then(() => updateStatus());
            }}
            function sendTestNotif() {{
                if (!('Notification' in window)) return;
                if (Notification.permission === 'granted') {{
                    new Notification('CyberShield Threat Alert', {{
                        body: '{safe_title}'
                    }});
                }} else {{
                    requestNotifPerm();
                }}
            }}
            updateStatus();
        </script>
        """,
        height=72,
    )


def main():
    lang = get_current_language()
    title = t("nav_cyber_threat_alerts", "Cyber Threat Alerts")
    subtitle = (
        "Verified cybercrime advisories & threat intelligence from CERT-In, I4C, NPCI, UIDAI, and CISA."
        if lang == "en"
        else "CERT-In, I4C, NPCI, UIDAI ಮತ್ತು CISA ನಿಂದ ಪರಿಶೀಲಿಸಿದ ಸೈಬರ್ ಅಪರಾಧ ಸಲಹೆಗಳು ಮತ್ತು ಬೆದರಿಕೆ ಮಾಹಿತಿ."
    )
    render_page_header(title, subtitle, badge_text="LIVE THREAT INTEL")

    # Top controls: Refresh + Live toggle
    ctrl_col1, ctrl_col2 = st.columns([3, 1])
    with ctrl_col1:
        include_live = st.toggle(
            "🌐 " + ("Auto-fetch verified live RSS advisories (CISA)" if lang == "en" else "ಲೈವ್ RSS ಸಲಹೆಗಳನ್ನು ಸ್ವಯಂಚಾಲಿತವಾಗಿ ಪಡೆಯಿರಿ"),
            value=True,
            key="threat_live_toggle",
        )
    with ctrl_col2:
        if st.button("🔄 " + ("Refresh Advisories" if lang == "en" else "ನವೀಕರಿಸಿ"), use_container_width=True):
            fetch_live_rss_alerts.clear()
            st.rerun()

    alerts, feed_status = get_all_alerts(include_live=include_live)

    if feed_status:
        with st.expander("📡 " + ("Trusted Source Feed Status" if lang == "en" else "ವಿಶ್ವಾಸಾರ್ಹ ಮೂಲಗಳ ಸ್ಥಿತಿ"), expanded=False):
            for msg in feed_status:
                st.caption(msg)

    # Browser Push Notification Bar
    top_title = alerts[0]["title_en"] if alerts else "New CyberShield Security Advisory"
    _render_push_notification_widget(lang, top_title)

    # Summary Metrics
    total_count = len(alerts)
    critical_high = sum(1 for a in alerts if a.get("severity") in ("Critical", "High"))
    certin_count = sum(1 for a in alerts if "CERT-In" in a.get("source", "") or "I4C" in a.get("source", ""))

    m1, m2, m3 = st.columns(3)
    with m1:
        st.markdown(
            f"""<div class="cyber-card" style="text-align:center;padding:16px;">
                <div style="font-size:26px;font-weight:800;color:#00f0ff;">{total_count}</div>
                <div style="color:#94a3b8;font-size:13px;">{"Verified Advisories" if lang == "en" else "ಪರಿಶೀಲಿಸಿದ ಸಲಹೆಗಳು"}</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with m2:
        st.markdown(
            f"""<div class="cyber-card" style="text-align:center;padding:16px;border-left:3px solid #ff3366;">
                <div style="font-size:26px;font-weight:800;color:#ff3366;">{critical_high}</div>
                <div style="color:#94a3b8;font-size:13px;">{"Critical / High Risk" if lang == "en" else "ಗಂಭೀರ / ಹೆಚ್ಚಿನ ಅಪಾಯ"}</div>
            </div>""",
            unsafe_allow_html=True,
        )
    with m3:
        st.markdown(
            f"""<div class="cyber-card" style="text-align:center;padding:16px;border-left:3px solid #00ff9d;">
                <div style="font-size:26px;font-weight:800;color:#00ff9d;">{certin_count}</div>
                <div style="color:#94a3b8;font-size:13px;">{"Indian Govt (CERT-In / I4C)" if lang == "en" else "ಭಾರತ ಸರ್ಕಾರದ ಸಲಹೆಗಳು"}</div>
            </div>""",
            unsafe_allow_html=True,
        )

    # Search, Category, Severity & Date Filters
    f1, f2, f3, f4 = st.columns([2, 1.5, 1, 1.2])
    with f1:
        search_q = st.text_input(
            "🔍 " + ("Search threats..." if lang == "en" else "ಬೆದರಿಕೆಗಳನ್ನು ಹುಡುಕಿ..."),
            "",
            key="threat_search",
        )
    with f2:
        all_cat_label = "All Categories" if lang == "en" else "ಎಲ್ಲಾ ವರ್ಗಗಳು"
        cat_display = [all_cat_label] + [c if lang == "en" else CATEGORY_LABELS_KN[c] for c in CATEGORIES]
        selected_cat_disp = st.selectbox(
            "📁 " + ("Category" if lang == "en" else "ವರ್ಗ"),
            options=cat_display,
            key="threat_cat_filter",
        )
    with f3:
        all_sev_label = "All Severities" if lang == "en" else "ಎಲ್ಲಾ ತೀವ್ರತೆಗಳು"
        sev_options = [all_sev_label] + SEVERITY_LEVELS
        selected_sev = st.selectbox(
            "⚠️ " + ("Severity" if lang == "en" else "ತೀವ್ರತೆ"),
            options=sev_options,
            key="threat_sev_filter",
        )
    with f4:
        date_options = (
            ["All Dates", "Last 7 Days", "Last 30 Days", "Last 90 Days"]
            if lang == "en"
            else ["ಎಲ್ಲಾ ದಿನಾಂಕಗಳು", "ಕಳೆದ 7 ದಿನಗಳು", "ಕಳೆದ 30 ದಿನಗಳು", "ಕಳೆದ 90 ದಿನಗಳು"]
        )
        selected_date_range = st.selectbox(
            "📅 " + ("Date Range" if lang == "en" else "ದಿನಾಂಕ"),
            options=date_options,
            key="threat_date_filter",
        )

    # Apply Filters
    today = datetime.now().date()
    filtered = []
    for alert in alerts:
        t_text = alert.get("title_en" if lang == "en" else "title_kn", "")
        d_text = alert.get("description_en" if lang == "en" else "description_kn", "")
        if search_q.strip() and search_q.strip().lower() not in f"{t_text} {d_text} {alert.get('source', '')}".lower():
            continue

        if selected_cat_disp != all_cat_label:
            expected_cat = selected_cat_disp if lang == "en" else next(
                (k for k, v in CATEGORY_LABELS_KN.items() if v == selected_cat_disp), selected_cat_disp
            )
            if alert.get("category") != expected_cat:
                continue

        if selected_sev != all_sev_label and alert.get("severity") != selected_sev:
            continue

        if selected_date_range not in ("All Dates", "ಎಲ್ಲಾ ದಿನಾಂಕಗಳು"):
            try:
                pub_dt = datetime.strptime(alert.get("published_date", ""), "%Y-%m-%d").date()
                days_map = {
                    "Last 7 Days": 7, "ಕಳೆದ 7 ದಿನಗಳು": 7,
                    "Last 30 Days": 30, "ಕಳೆದ 30 ದಿನಗಳು": 30,
                    "Last 90 Days": 90, "ಕಳೆದ 90 ದಿನಗಳು": 90,
                }
                if (today - pub_dt).days > days_map.get(selected_date_range, 3650):
                    continue
            except Exception:
                pass

        filtered.append(alert)

    st.markdown(
        f"<p style='color:#94a3b8;font-size:14px;'>"
        f"{'Showing' if lang == 'en' else 'ತೋರಿಸಲಾಗುತ್ತಿದೆ'}: <b>{len(filtered)}</b> "
        f"{'verified alerts' if lang == 'en' else 'ಪರಿಶೀಲಿಸಿದ ಎಚ್ಚರಿಕೆಗಳು'}</p>",
        unsafe_allow_html=True,
    )

    if not filtered:
        st.info("No matching threat alerts found for your filters." if lang == "en" else "ನಿಮ್ಮ ಫಿಲ್ಟರ್‌ಗಳಿಗೆ ಯಾವುದೇ ಎಚ್ಚರಿಕೆಗಳು ಕಂಡುಬಂದಿಲ್ಲ.")

    # Render Alert Cards
    for alert in filtered:
        a_title = html.escape(alert.get("title_en" if lang == "en" else "title_kn", ""))
        a_desc = html.escape(alert.get("description_en" if lang == "en" else "description_kn", ""))
        a_cat = alert.get("category", "")
        a_cat_disp = html.escape(a_cat if lang == "en" else CATEGORY_LABELS_KN.get(a_cat, a_cat))
        a_sev = alert.get("severity", "Medium")
        a_date = html.escape(alert.get("published_date", ""))
        a_source = html.escape(alert.get("source", ""))
        a_url = html.escape(alert.get("url", "#"))
        border_color = "#ff3366" if a_sev in ("Critical", "High") else "#00f0ff"

        st.markdown(
            f"""
            <div class="cyber-card" style="border-left: 4px solid {border_color}; margin-bottom: 10px;">
                <div style="display:flex;justify-content:space-between;align-items:flex-start;flex-wrap:wrap;gap:8px;margin-bottom:10px;">
                    <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;">
                        {_severity_badge(a_sev, lang)}
                        <span class="badge-pill badge-cyan">{a_cat_disp}</span>
                    </div>
                    <span style="color:#94a3b8;font-size:12px;font-family:'JetBrains Mono',monospace;">📅 {a_date} • 🏛️ {a_source}</span>
                </div>
                <h3 style="margin:0 0 8px 0;font-size:1.2rem;color:#ffffff;">{a_title}</h3>
                <p style="color:#cbd5e1;font-size:14px;line-height:1.6;margin:0 0 12px 0;">{a_desc}</p>
                <a href="{a_url}" target="_blank" rel="noopener noreferrer"
                   style="color:#00f0ff;font-size:13px;font-weight:600;text-decoration:none;">
                   🔗 {"Read Original Source Advisory ↗" if lang == "en" else "ಮೂಲ ಸಲಹೆಯನ್ನು ಓದಿ ↗"}
                </a>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Read More + Safety Precautions + How to Protect Yourself
        read_more_label = "📖 Read More & How to Protect Yourself" if lang == "en" else "📖 ಇನ್ನಷ್ಟು ಓದಿ ಮತ್ತು ನಿಮ್ಮನ್ನು ರಕ್ಷಿಸಿಕೊಳ್ಳಿ"
        with st.expander(read_more_label):
            precautions = alert.get("precautions_en" if lang == "en" else "precautions_kn", [])
            protect_text = alert.get("protect_yourself_en" if lang == "en" else "protect_yourself_kn", "")

            st.markdown(f"**🛡️ {'Safety Precautions' if lang == 'en' else 'ಸುರಕ್ಷತಾ ಮುನ್ನೆಚ್ಚರಿಕೆಗಳು'}:**")
            for p in precautions:
                st.markdown(f"- {p}")

            st.markdown(f"**✅ {'How to Protect Yourself' if lang == 'en' else 'ನಿಮ್ಮನ್ನು ರಕ್ಷಿಸಿಕೊಳ್ಳುವುದು ಹೇಗೆ'}:**")
            st.info(protect_text)

    render_footer()


if __name__ == "__main__":
    main()
