"""
╔═══════════════════════════════════════════════════════════════════════╗
║        Cognitive RAG — Enterprise CSS Theme Injection Module         ║
║   Dark Mode · Royal Blue Accent · Glassmorphism · Micro-animations   ║
╚═══════════════════════════════════════════════════════════════════════╝

Usage:
    from ui_theme import inject_custom_css
    inject_custom_css()   # call once, after st.set_page_config()
"""

import streamlit as st


def inject_custom_css() -> None:
    """Inject the full enterprise CSS theme into the Streamlit app."""
    st.markdown(ENTERPRISE_CSS, unsafe_allow_html=True)


# ─── Master CSS String ────────────────────────────────────────────────────────
ENTERPRISE_CSS = """
<style>
/* ════════════════════════════════════════════════════════════════════════════
   0. GOOGLE FONTS — Outfit (body) + Space Grotesk (headings)
   ════════════════════════════════════════════════════════════════════════════ */
@import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&family=Space+Grotesk:wght@400;500;600;700&display=swap');

/* ════════════════════════════════════════════════════════════════════════════
   1. GLOBAL RESET & BASE TYPOGRAPHY
   ════════════════════════════════════════════════════════════════════════════ */
html, body, [class*="css"] {
    font-family: 'Outfit', -apple-system, BlinkMacSystemFont, 'Segoe UI',
                 Roboto, sans-serif !important;
    -webkit-font-smoothing: antialiased;
    text-rendering: optimizeLegibility;
}

h1, h2, h3, h4, h5, h6 {
    font-family: 'Space Grotesk', sans-serif !important;
    font-weight: 600 !important;
    letter-spacing: -0.4px !important;
}

/* Increased line-height for long RAG outputs — per requirement */
p, li, [data-testid="stMarkdownContainer"] p {
    line-height: 1.6 !important;
}

/* ════════════════════════════════════════════════════════════════════════════
   2. HIDE STREAMLIT CHROME (hamburger menu + footer)
   ════════════════════════════════════════════════════════════════════════════ */
/* Main menu / hamburger */
#MainMenu                           { visibility: hidden !important; }
/* "Made with Streamlit" footer */
footer                              { visibility: hidden !important; height: 0 !important; }
/* Header toolbar (deploy button etc.) */
[data-testid="stHeader"]            { background: transparent !important; }
[data-testid="stToolbar"]           { display: none !important; }
/* Remove top padding gap left by hidden header */
[data-testid="stAppViewContainer"] > section:first-child {
    padding-top: 1rem !important;
}

/* ════════════════════════════════════════════════════════════════════════════
   3. MAIN APP BACKGROUND
   ════════════════════════════════════════════════════════════════════════════ */
[data-testid="stAppViewContainer"] {
    background: #0F1117;
}

[data-testid="stMain"] {
    background: #0F1117;
}

/* ════════════════════════════════════════════════════════════════════════════
   4. SIDEBAR STYLING
   ════════════════════════════════════════════════════════════════════════════ */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #1A1D2E 0%, #141620 100%) !important;
    border-right: 1px solid rgba(77, 126, 255, 0.15) !important;
}

[data-testid="stSidebar"] [data-testid="stSidebarContent"] {
    padding: 1.5rem 1rem !important;
}

/* Sidebar section divider override */
[data-testid="stSidebar"] hr {
    border-color: rgba(255, 255, 255, 0.08) !important;
    margin: 1.2rem 0 !important;
}

/* ════════════════════════════════════════════════════════════════════════════
   5. CHAT MESSAGES  ← core requirement
   ════════════════════════════════════════════════════════════════════════════ */

/* --- 5a. USER message bubble ------------------------------------------------ */
[data-testid="stChatMessage"][data-testid*="user"],
[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {
    background: rgba(77, 126, 255, 0.08) !important;
    border: 1px solid rgba(77, 126, 255, 0.18) !important;
    border-radius: 16px !important;
    padding: 1rem 1.2rem !important;
    margin-bottom: 0.8rem !important;
    backdrop-filter: blur(6px) !important;
    transition: box-shadow 0.2s ease !important;
}

[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]):hover {
    box-shadow: 0 0 0 1px rgba(77, 126, 255, 0.35),
                0 4px 20px rgba(77, 126, 255, 0.12) !important;
}

/* --- 5b. ASSISTANT / AI message bubble ------------------------------------- */
[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-assistant"]) {
    background: transparent !important;
    border: none !important;
    border-left: 3px solid #4D7EFF !important;
    border-radius: 0 12px 12px 0 !important;
    padding: 0.8rem 1.2rem 0.8rem 1.4rem !important;
    margin-bottom: 1rem !important;
    transition: border-color 0.2s ease !important;
}

[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-assistant"]):hover {
    border-left-color: #7BA4FF !important;
}

/* Avatar icons — subtle glow on the primary color */
[data-testid="chatAvatarIcon-user"] {
    background: linear-gradient(135deg, #4D7EFF, #7BA4FF) !important;
    box-shadow: 0 0 12px rgba(77, 126, 255, 0.4) !important;
}

[data-testid="chatAvatarIcon-assistant"] {
    background: linear-gradient(135deg, #1E2A4A, #2D3F6E) !important;
    border: 1px solid rgba(77, 126, 255, 0.4) !important;
}

/* Chat input box */
[data-testid="stChatInput"] textarea {
    background: #1A1D2E !important;
    border: 1px solid rgba(77, 126, 255, 0.25) !important;
    border-radius: 12px !important;
    color: #E2E8F0 !important;
    transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
}

[data-testid="stChatInput"] textarea:focus {
    border-color: #4D7EFF !important;
    box-shadow: 0 0 0 2px rgba(77, 126, 255, 0.2) !important;
    outline: none !important;
}

/* ════════════════════════════════════════════════════════════════════════════
   6. EXPANDERS — borderless dropdown cards with hover shadow (for RAG citations)
   ════════════════════════════════════════════════════════════════════════════ */
[data-testid="stExpander"] {
    background: rgba(26, 29, 46, 0.6) !important;
    border: 1px solid rgba(77, 126, 255, 0.1) !important;
    border-radius: 10px !important;
    margin-bottom: 0.6rem !important;
    overflow: hidden !important;
    transition: box-shadow 0.25s ease, border-color 0.25s ease,
                transform 0.15s ease !important;
}

[data-testid="stExpander"]:hover {
    box-shadow: 0 4px 24px rgba(0, 0, 0, 0.4),
                0 0 0 1px rgba(77, 126, 255, 0.25) !important;
    border-color: rgba(77, 126, 255, 0.3) !important;
    transform: translateY(-1px) !important;
}

/* Expander header */
[data-testid="stExpander"] summary {
    background: transparent !important;
    padding: 0.9rem 1.1rem !important;
    font-weight: 500 !important;
    color: #C5D1F0 !important;
    cursor: pointer !important;
    border-bottom: 1px solid transparent !important;
    transition: color 0.2s ease !important;
}

[data-testid="stExpander"][open] summary {
    color: #4D7EFF !important;
    border-bottom-color: rgba(77, 126, 255, 0.12) !important;
}

/* Expander body */
[data-testid="stExpander"] > div[data-testid="stExpanderDetails"] {
    padding: 0.8rem 1.1rem 1.1rem !important;
    background: transparent !important;
}

/* Expander chevron icon */
[data-testid="stExpander"] summary svg {
    color: #4D7EFF !important;
    transition: transform 0.25s ease !important;
}

/* ════════════════════════════════════════════════════════════════════════════
   7. METRIC CARDS (st.metric)
   ════════════════════════════════════════════════════════════════════════════ */
[data-testid="stMetric"] {
    background: rgba(26, 29, 46, 0.8) !important;
    border: 1px solid rgba(77, 126, 255, 0.12) !important;
    border-radius: 10px !important;
    padding: 0.9rem 1.1rem !important;
    transition: box-shadow 0.2s ease !important;
}

[data-testid="stMetric"]:hover {
    box-shadow: 0 4px 16px rgba(77, 126, 255, 0.15) !important;
}

[data-testid="stMetricLabel"] {
    font-size: 0.78rem !important;
    font-weight: 500 !important;
    text-transform: uppercase !important;
    letter-spacing: 0.06em !important;
    color: #7A8AAB !important;
}

[data-testid="stMetricValue"] {
    font-family: 'Space Grotesk', monospace !important;
    font-size: 1.4rem !important;
    font-weight: 700 !important;
    color: #E2E8F0 !important;
}

/* ════════════════════════════════════════════════════════════════════════════
   8. BUTTONS
   ════════════════════════════════════════════════════════════════════════════ */
[data-testid="stButton"] > button {
    background: rgba(77, 126, 255, 0.12) !important;
    border: 1px solid rgba(77, 126, 255, 0.3) !important;
    border-radius: 8px !important;
    color: #A0B8FF !important;
    font-weight: 500 !important;
    transition: background 0.2s ease, box-shadow 0.2s ease,
                transform 0.12s ease !important;
}

[data-testid="stButton"] > button:hover {
    background: rgba(77, 126, 255, 0.22) !important;
    box-shadow: 0 0 16px rgba(77, 126, 255, 0.25) !important;
    transform: translateY(-1px) !important;
}

[data-testid="stButton"] > button:active {
    transform: translateY(0) !important;
}

/* ════════════════════════════════════════════════════════════════════════════
   9. SCROLLBAR — thin, branded
   ════════════════════════════════════════════════════════════════════════════ */
::-webkit-scrollbar               { width: 5px; height: 5px; }
::-webkit-scrollbar-track         { background: #0F1117; }
::-webkit-scrollbar-thumb         { background: rgba(77, 126, 255, 0.35);
                                     border-radius: 10px; }
::-webkit-scrollbar-thumb:hover   { background: rgba(77, 126, 255, 0.6); }

/* ════════════════════════════════════════════════════════════════════════════
   10. ALERTS & STATUS BANNERS
   ════════════════════════════════════════════════════════════════════════════ */
[data-testid="stAlert"] {
    border-radius: 10px !important;
    border-width: 1px !important;
}

/* ════════════════════════════════════════════════════════════════════════════
   11. CUSTOM COMPONENT CLASSES (used in app.py via st.markdown)
   ════════════════════════════════════════════════════════════════════════════ */

/* Gradient title */
.app-title {
    background: linear-gradient(135deg, #4D7EFF 0%, #7BA4FF 50%, #A0CFFF 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    font-size: 2.8rem;
    font-family: 'Space Grotesk', sans-serif;
    font-weight: 700;
    letter-spacing: -1px;
    margin-bottom: 0.15rem;
}

.app-subtitle {
    color: #556080;
    font-size: 0.95rem;
    font-weight: 400;
    margin-bottom: 2rem;
    letter-spacing: 0.02em;
}

/* Sidebar stat cards */
.sidebar-stat-card {
    background: rgba(77, 126, 255, 0.06);
    border: 1px solid rgba(77, 126, 255, 0.15);
    border-radius: 10px;
    padding: 0.85rem 1rem;
    margin-bottom: 0.7rem;
    transition: border-color 0.2s ease;
}

.sidebar-stat-card:hover {
    border-color: rgba(77, 126, 255, 0.35);
}

.sidebar-stat-label {
    font-size: 0.72rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #556080;
    margin-bottom: 0.3rem;
}

.sidebar-stat-value {
    font-family: 'Space Grotesk', monospace;
    font-size: 1.1rem;
    font-weight: 700;
    color: #C5D1F0;
}

/* User presence indicator */
.user-dot {
    display: inline-block;
    width: 8px;
    height: 8px;
    background: #4ECDC4;
    border-radius: 50%;
    margin-right: 6px;
    box-shadow: 0 0 6px rgba(78, 205, 196, 0.6);
    animation: pulse 2s infinite;
}

@keyframes pulse {
    0%, 100% { opacity: 1; transform: scale(1); }
    50%       { opacity: 0.6; transform: scale(0.85); }
}

/* Chat history item in sidebar */
.history-item {
    background: rgba(255, 255, 255, 0.03);
    border: 1px solid rgba(255, 255, 255, 0.06);
    border-radius: 8px;
    padding: 0.5rem 0.75rem;
    margin-bottom: 0.4rem;
    font-size: 0.82rem;
    color: #7A8AAB;
    cursor: pointer;
    transition: background 0.15s ease, color 0.15s ease;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.history-item:hover {
    background: rgba(77, 126, 255, 0.08);
    color: #A0B8FF;
    border-color: rgba(77, 126, 255, 0.2);
}

/* Source citation tags */
.source-tag {
    background: rgba(77, 126, 255, 0.12);
    color: #7BA4FF;
    border: 1px solid rgba(77, 126, 255, 0.25);
    padding: 0.18rem 0.55rem;
    border-radius: 6px;
    font-size: 0.78rem;
    margin-right: 0.4rem;
    margin-bottom: 0.3rem;
    display: inline-block;
    font-family: 'Space Grotesk', monospace;
    transition: background 0.15s ease;
}

.source-tag:hover {
    background: rgba(77, 126, 255, 0.22);
}

/* Evidence cards for RAG citations */
.evidence-card {
    background: rgba(26, 29, 46, 0.7);
    border: 1px solid rgba(255, 255, 255, 0.06);
    border-radius: 10px;
    padding: 1rem 1.1rem;
    margin-bottom: 0.8rem;
    transition: border-color 0.2s ease;
}

.evidence-card:hover {
    border-color: rgba(77, 126, 255, 0.2);
}

.evidence-claim {
    font-weight: 600;
    color: #D4DEF5;
    margin-bottom: 0.4rem;
    font-size: 0.9rem;
}

.evidence-meta {
    font-size: 0.78rem;
    color: #556080;
    margin-bottom: 0.6rem;
    letter-spacing: 0.01em;
}

.evidence-excerpt {
    font-family: 'Space Grotesk', monospace;
    font-size: 0.83rem;
    background: rgba(0, 0, 0, 0.25);
    padding: 0.75rem 1rem;
    border-left: 3px solid #4ECDC4;
    color: #A0B0D0;
    margin: 0;
    border-radius: 0 6px 6px 0;
    line-height: 1.55;
}

.evidence-missing {
    background: rgba(255, 107, 107, 0.07);
    border: 1px dashed rgba(255, 107, 107, 0.35);
    color: #E07070;
    padding: 1rem;
    border-radius: 8px;
    text-align: center;
    font-size: 0.88rem;
}

/* Confidence badge variants */
.confidence-badge {
    display: inline-block;
    padding: 0.22rem 0.65rem;
    border-radius: 20px;
    font-size: 0.73rem;
    font-weight: 600;
    letter-spacing: 0.04em;
    text-transform: uppercase;
    margin-bottom: 0.9rem;
}

.conf-HIGH   { background: rgba(78, 205, 196, 0.15); color: #4ECDC4;
               border: 1px solid rgba(78, 205, 196, 0.35); }
.conf-MEDIUM { background: rgba(255, 210, 63, 0.15); color: #FFD23F;
               border: 1px solid rgba(255, 210, 63, 0.35); }
.conf-LOW    { background: rgba(255, 107, 107, 0.12); color: #FF7070;
               border: 1px solid rgba(255, 107, 107, 0.3); }

/* Debug metric box */
.debug-metric-box {
    background: rgba(0, 0, 0, 0.25);
    border-left: 4px solid #4D7EFF;
    padding: 0.75rem 1rem;
    border-radius: 0 8px 8px 0;
    margin-bottom: 0.7rem;
    font-family: 'Space Grotesk', monospace;
    font-size: 0.85rem;
    color: #A0B0D0;
}

/* Section divider with label */
.section-divider {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    margin: 1.2rem 0 1rem;
}

.section-divider span {
    font-size: 0.72rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: #374060;
    white-space: nowrap;
}

.section-divider::before,
.section-divider::after {
    content: '';
    flex: 1;
    height: 1px;
    background: rgba(255, 255, 255, 0.06);
}
</style>
"""
