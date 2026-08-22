"""
╔═══════════════════════════════════════════════════════════════════════╗
║        Cognitive RAG — Enterprise CSS Theme Injection Module         ║
║   Dark Mode · Royal Blue Accent · Glassmorphism · Micro-animations   ║
╚═══════════════════════════════════════════════════════════════════════╝

Usage:
    Run directly to preview: streamlit run ui_theme.py
    Or import to another file: 
        from ui_theme import inject_custom_css
        inject_custom_css()   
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

p, li, [data-testid="stMarkdownContainer"] p {
    line-height: 1.6 !important;
}

/* ════════════════════════════════════════════════════════════════════════════
   2. HIDE STREAMLIT CHROME
   ════════════════════════════════════════════════════════════════════════════ */
#MainMenu                           { visibility: hidden !important; }
footer                              { visibility: hidden !important; height: 0 !important; }
[data-testid="stHeader"]            { background: transparent !important; }
[data-testid="stToolbar"]           { display: none !important; }
[data-testid="stAppViewContainer"] > section:first-child { padding-top: 1rem !important; }

/* ════════════════════════════════════════════════════════════════════════════
   3. MAIN APP BACKGROUND
   ════════════════════════════════════════════════════════════════════════════ */
[data-testid="stAppViewContainer"], [data-testid="stMain"] { background: #0F1117; }

/* ════════════════════════════════════════════════════════════════════════════
   4. SIDEBAR STYLING
   ════════════════════════════════════════════════════════════════════════════ */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #1A1D2E 0%, #141620 100%) !important;
    border-right: 1px solid rgba(77, 126, 255, 0.15) !important;
}
[data-testid="stSidebar"] [data-testid="stSidebarContent"] { padding: 1.5rem 1rem !important; }
[data-testid="stSidebar"] hr { border-color: rgba(255, 255, 255, 0.08) !important; margin: 1.2rem 0 !important; }

/* ════════════════════════════════════════════════════════════════════════════
   5. CHAT MESSAGES
   ════════════════════════════════════════════════════════════════════════════ */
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
    box-shadow: 0 0 0 1px rgba(77, 126, 255, 0.35), 0 4px 20px rgba(77, 126, 255, 0.12) !important;
}
[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-assistant"]) {
    background: transparent !important;
    border: none !important;
    border-left: 3px solid #4D7EFF !important;
    border-radius: 0 12px 12px 0 !important;
    padding: 0.8rem 1.2rem 0.8rem 1.4rem !important;
    margin-bottom: 1rem !important;
    transition: border-color 0.2s ease !important;
}
[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-assistant"]):hover { border-left-color: #7BA4FF !important; }
[data-testid="chatAvatarIcon-user"] {
    background: linear-gradient(135deg, #4D7EFF, #7BA4FF) !important;
    box-shadow: 0 0 12px rgba(77, 126, 255, 0.4) !important;
}
[data-testid="chatAvatarIcon-assistant"] {
    background: linear-gradient(135deg, #1E2A4A, #2D3F6E) !important;
    border: 1px solid rgba(77, 126, 255, 0.4) !important;
}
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
   6. EXPANDERS & COMPONENTS
   ════════════════════════════════════════════════════════════════════════════ */
[data-testid="stExpander"] {
    background: rgba(26, 29, 46, 0.6) !important;
    border: 1px solid rgba(77, 126, 255, 0.1) !important;
    border-radius: 10px !important;
    margin-bottom: 0.6rem !important;
    overflow: hidden !important;
    transition: box-shadow 0.25s ease, border-color 0.25s ease, transform 0.15s ease !important;
}
[data-testid="stExpander"]:hover {
    box-shadow: 0 4px 24px rgba(0, 0, 0, 0.4), 0 0 0 1px rgba(77, 126, 255, 0.25) !important;
    border-color: rgba(77, 126, 255, 0.3) !important;
    transform: translateY(-1px) !important;
}
[data-testid="stExpander"] summary {
    background: transparent !important; padding: 0.9rem 1.1rem !important; font-weight: 500 !important;
    color: #C5D1F0 !important; border-bottom: 1px solid transparent !important;
}
[data-testid="stExpander"][open] summary { color: #4D7EFF !important; border-bottom-color: rgba(77, 126, 255, 0.12) !important; }
[data-testid="stExpander"] > div[data-testid="stExpanderDetails"] { padding: 0.8rem 1.1rem 1.1rem !important; background: transparent !important; }
[data-testid="stExpander"] summary svg { color: #4D7EFF !important; }

::-webkit-scrollbar               { width: 5px; height: 5px; }
::-webkit-scrollbar-track         { background: #0F1117; }
::-webkit-scrollbar-thumb         { background: rgba(77, 126, 255, 0.35); border-radius: 10px; }
::-webkit-scrollbar-thumb:hover   { background: rgba(77, 126, 255, 0.6); }

/* Custom Component Classes */
.app-title { background: linear-gradient(135deg, #4D7EFF 0%, #7BA4FF 50%, #A0CFFF 100%); -webkit-background-clip: text; -webkit-text-fill-color: transparent; font-size: 2.8rem; font-family: 'Space Grotesk', sans-serif; font-weight: 700; letter-spacing: -1px; margin-bottom: 0.15rem; }
.app-subtitle { color: #556080; font-size: 0.95rem; font-weight: 400; margin-bottom: 2rem; }
.sidebar-stat-card { background: rgba(77, 126, 255, 0.06); border: 1px solid rgba(77, 126, 255, 0.15); border-radius: 10px; padding: 0.85rem 1rem; margin-bottom: 0.7rem; }
.sidebar-stat-card:hover { border-color: rgba(77, 126, 255, 0.35); }
.sidebar-stat-label { font-size: 0.72rem; font-weight: 600; text-transform: uppercase; color: #556080; margin-bottom: 0.3rem; }
.sidebar-stat-value { font-family: 'Space Grotesk', monospace; font-size: 1.1rem; font-weight: 700; color: #C5D1F0; }
.user-dot { display: inline-block; width: 8px; height: 8px; background: #4ECDC4; border-radius: 50%; margin-right: 6px; box-shadow: 0 0 6px rgba(78, 205, 196, 0.6); animation: pulse 2s infinite; }
@keyframes pulse { 0%, 100% { opacity: 1; transform: scale(1); } 50% { opacity: 0.6; transform: scale(0.85); } }
.history-item { background: rgba(255, 255, 255, 0.03); border: 1px solid rgba(255, 255, 255, 0.06); border-radius: 8px; padding: 0.5rem 0.75rem; margin-bottom: 0.4rem; font-size: 0.82rem; color: #7A8AAB; cursor: pointer; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.history-item:hover { background: rgba(77, 126, 255, 0.08); color: #A0B8FF; border-color: rgba(77, 126, 255, 0.2); }
.source-tag { background: rgba(77, 126, 255, 0.12); color: #7BA4FF; border: 1px solid rgba(77, 126, 255, 0.25); padding: 0.18rem 0.55rem; border-radius: 6px; font-size: 0.78rem; margin-right: 0.4rem; display: inline-block; font-family: 'Space Grotesk', monospace; }
.evidence-card { background: rgba(26, 29, 46, 0.7); border: 1px solid rgba(255, 255, 255, 0.06); border-radius: 10px; padding: 1rem 1.1rem; margin-bottom: 0.8rem; }
.evidence-card:hover { border-color: rgba(77, 126, 255, 0.2); }
.evidence-claim { font-weight: 600; color: #D4DEF5; margin-bottom: 0.4rem; font-size: 0.9rem; }
.evidence-meta { font-size: 0.78rem; color: #556080; margin-bottom: 0.6rem; }
.evidence-excerpt { font-family: 'Space Grotesk', monospace; font-size: 0.83rem; background: rgba(0, 0, 0, 0.25); padding: 0.75rem 1rem; border-left: 3px solid #4ECDC4; color: #A0B0D0; border-radius: 0 6px 6px 0; }
.confidence-badge { display: inline-block; padding: 0.22rem 0.65rem; border-radius: 20px; font-size: 0.73rem; font-weight: 600; letter-spacing: 0.04em; margin-bottom: 0.9rem; }
.conf-HIGH { background: rgba(78, 205, 196, 0.15); color: #4ECDC4; border: 1px solid rgba(78, 205, 196, 0.35); }
.section-divider { display: flex; align-items: center; gap: 0.75rem; margin: 1.2rem 0 1rem; }
.section-divider span { font-size: 0.72rem; font-weight: 600; text-transform: uppercase; color: #374060; }
.section-divider::before, .section-divider::after { content: ''; flex: 1; height: 1px; background: rgba(255, 255, 255, 0.06); }
</style>
"""


# ─── Streamlit UI Blueprint ───────────────────────────────────────────────────
def main():
    """Render the Streamlit Application."""
    
    # 1. Initialize layout (Must be the very first Streamlit command)
    st.set_page_config(page_title="Cognitive RAG", layout="wide")
    
    # 2. Inject Custom Enterprise CSS
    inject_custom_css()

    # 3. Build the Sidebar UI
    with st.sidebar:
        st.markdown('<div class="app-title">Cognitive RAG</div>', unsafe_allow_html=True)
        st.markdown('<div class="app-subtitle"><span class="user-dot"></span> Secure Enterprise Node</div>', unsafe_allow_html=True)
        
        st.markdown('''
            <div class="sidebar-stat-card">
                <div class="sidebar-stat-label">Active Knowledge Base</div>
                <div class="sidebar-stat-value">14,204 Documents</div>
            </div>
        ''', unsafe_allow_html=True)
        
        st.markdown('''
            <div class="sidebar-stat-card">
                <div class="sidebar-stat-label">System Status</div>
                <div class="sidebar-stat-value">Online • 42ms Latency</div>
            </div>
        ''', unsafe_allow_html=True)
        
        # History section
        st.markdown('<div class="section-divider"><span>Recent Queries</span></div>', unsafe_allow_html=True)
        st.markdown('<div class="history-item">Q3 Cloud Infrastructure Growth</div>', unsafe_allow_html=True)
        st.markdown('<div class="history-item">Compliance policy update 2024</div>', unsafe_allow_html=True)
        st.markdown('<div class="history-item">Legal framework for API integration</div>', unsafe_allow_html=True)

    # 4. Build the Chat Interface (The "Cognitive" Zone)
    
    # Mocking a chat history for the layout example
    with st.chat_message("user"):
        st.markdown("What was the enterprise growth in cloud infrastructure during Q3, and what exactly drove it according to our internal reports?")

    with st.chat_message("assistant"):
        # The AI textual response
        st.markdown("Based on the Q3 financial and engineering reports, the enterprise saw a **14% growth** in cloud infrastructure adoption. This was primarily driven by the enterprise sector demands for scalable microservices and the recent migration of legacy on-premise databases.")
        
        # The UI component for RAG Confidence Score
        st.markdown('<span class="confidence-badge conf-HIGH">98% Retrieval Match</span>', unsafe_allow_html=True)
        
        # The UI component for Evidence/Citations
        with st.expander("View Source Evidence & Citations"):
            st.markdown('''
                <div class="evidence-card">
                    <div class="evidence-claim">Source: Q3_Financial_Summary.pdf (Page 12)</div>
                    <div class="evidence-meta">Author: Finance Dept | Date: Oct 2023 | Relevancy Score: 0.94</div>
                    <div class="evidence-excerpt">"Cloud infrastructure adoption grew by 14% quarter-over-quarter, driven by enterprise sector demands for scalable microservices..."</div>
                </div>
            ''', unsafe_allow_html=True)
            
            st.markdown('''
                <div class="evidence-card">
                    <div class="evidence-claim">Source: Engineering_Migration_Log_Q3.md</div>
                    <div class="evidence-meta">Author: DevOps Team | Date: Sept 2023 | Relevancy Score: 0.89</div>
                    <div class="evidence-excerpt">"...successful completion of legacy on-premise database migrations to the new cloud cluster, marking a significant milestone in our Q3 infrastructure expansion."</div>
                </div>
            ''', unsafe_allow_html=True)
            
            # Tags at the bottom of the expander
            st.markdown('''
                <span class="source-tag">#financial-report</span>
                <span class="source-tag">#q3-metrics</span>
                <span class="source-tag">#devops</span>
            ''', unsafe_allow_html=True)

    # 5. The Chat Input Bar
    st.chat_input("Query the Cognitive RAG system...")


# Run the application
if __name__ == "__main__":
    main() 