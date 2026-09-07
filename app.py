import os
import shutil
import fitz  # PyMuPDF
import streamlit as st
from backend.config import (
    validate_config,
    UPLOAD_FOLDER,
    GROQ_API_KEY,
    GROQ_MODEL,
    MAX_FILE_SIZE_MB
)
from backend.llm import setup_global_llm
from backend.embedding import setup_global_embedding
from backend.ingestion import (
    index_pdf,
    delete_file_from_index,
    get_index_stats,
    get_indexed_files
)
from backend.retrieval import retrieve_and_rerank
from backend.generation import generate_response
from ui_theme import inject_custom_css  # ← Enterprise CSS theme

# ── INITIALIZE CONFIGURATION & GLOBAL SETTINGS ─────────────────────────────
validate_config()

llm_configured = False
llm_error_message = None

try:
    setup_global_llm()
    llm_configured = True
except Exception as e:
    llm_error_message = str(e)

setup_global_embedding()

# ── STREAMLIT PAGE LAYOUT & STYLE ──────────────────────────────────────────
st.set_page_config(
    page_title="Cognitive RAG — Intelligent Doc Search",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ── ENTERPRISE THEME — inject once after page config ─────────────────────────
inject_custom_css()

# ── SESSION STATE INITIALIZATION ──────────────────────────────────────────
if "messages" not in st.session_state:
    st.session_state.messages = []
if "debug_info" not in st.session_state:
    st.session_state.debug_info = None
# Multi-user awareness state (mock — extend with real auth/DB in production)
if "active_users" not in st.session_state:
    st.session_state.active_users = [
        {"name": "Alex K.",   "status": "active",  "query": "GDPR compliance docs"},
        {"name": "Priya M.",  "status": "active",  "query": "Q3 financial review"},
        {"name": "Jordan T.", "status": "idle",    "query": "Patent search"},
    ]

# Helper functions for UI
def get_pdf_page_count(filepath):
    try:
        doc = fitz.open(filepath)
        n = doc.page_count
        doc.close()
        return n
    except Exception:
        return 0

# ── SIDEBAR LAYER ──────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("<div class='app-title' style='font-size: 1.9rem;'>Cognitive RAG</div>", unsafe_allow_html=True)
    st.markdown("<div class='app-subtitle' style='font-size: 0.85rem;'>Production-Grade Intellect Engine</div>", unsafe_allow_html=True)

    # ── ACTIVE USERS section ─────────────────────────────────────────────────
    st.markdown("""
    <div class='section-divider'><span>Active Users</span></div>
    """, unsafe_allow_html=True)

    for u in st.session_state.active_users:
        dot_color = "#4ECDC4" if u["status"] == "active" else "#556080"
        dot_anim  = "animation: pulse 2s infinite;" if u["status"] == "active" else ""
        st.markdown(f"""
        <div class='sidebar-stat-card' style='padding: 0.65rem 0.9rem;'>
            <div style='display:flex; align-items:center; gap:0.5rem;'>
                <div style='width:8px; height:8px; background:{dot_color};
                            border-radius:50%; flex-shrink:0;
                            box-shadow: 0 0 6px {dot_color}80; {dot_anim}'></div>
                <span style='font-size:0.85rem; font-weight:600;
                             color:#C5D1F0;'>{u['name']}</span>
            </div>
            <div style='font-size:0.72rem; color:#556080; margin-top:0.25rem;
                        padding-left:1.1rem; white-space:nowrap;
                        overflow:hidden; text-overflow:ellipsis;'>
                🔍 {u['query']}
            </div>
        </div>
        """, unsafe_allow_html=True)

    # ── CHAT HISTORY section ─────────────────────────────────────────────────
    st.markdown("""
    <div class='section-divider'><span>Chat History</span></div>
    """, unsafe_allow_html=True)

    user_messages = [m for m in st.session_state.messages if m["role"] == "user"]
    if user_messages:
        # Show last 6 questions, most recent first
        for past_msg in reversed(user_messages[-6:]):
            preview = past_msg["content"][:52] + ("…" if len(past_msg["content"]) > 52 else "")
            st.markdown(f"<div class='history-item'>💬 {preview}</div>",
                        unsafe_allow_html=True)
    else:
        st.markdown("<div style='font-size:0.78rem; color:#374060; "
                    "padding: 0.5rem 0;'>No chat history yet.</div>",
                    unsafe_allow_html=True)

    st.markdown("---")
    
    # 1. API Status and Warning
    st.subheader("System Status")
    if llm_configured:
        st.success(f"🟢 LLM Connected\n({GROQ_MODEL})")
    else:
        st.error(f"🔴 LLM Offline\n{llm_error_message or 'API Key Missing'}")
        st.info("💡 Edit the `.env` file to add your `GROQ_API_KEY`.")
        
    st.markdown("---")
    
    # 2. Operating Mode
    st.subheader("Operating Mode")
    selected_mode = st.radio(
        "Select Pipeline Mode",
        ["User", "Debug", "Research"],
        index=0,
        help="User: Structured Evidence | Debug: Full Diagnostics | Research: Multi-document Diversity"
    )
    st.markdown("---")
    
    # 3. Document Upload panel
    uploaded_files = st.file_uploader(
        "Upload PDFs or images",
        type=["pdf", "png", "jpg", "jpeg"],
        accept_multiple_files=True,
        help="You can upload PDFs (text or scanned) and image files for OCR"
    )

    
    if uploaded_files:
        for uploaded_file in uploaded_files:
            size_mb = round(uploaded_file.size / (1024 * 1024), 2)
            if size_mb > MAX_FILE_SIZE_MB:
                st.error(f"File size ({size_mb} MB) for '{uploaded_file.name}' exceeds maximum limit of {MAX_FILE_SIZE_MB} MB.")
            else:
                dest_path = os.path.join(UPLOAD_FOLDER, uploaded_file.name)
                if not os.path.exists(dest_path):
                    with open(dest_path, "wb") as f:
                        f.write(uploaded_file.getbuffer())
                    
                    with st.spinner(f"Indexing {uploaded_file.name}..."):
                        try:
                            pages = index_pdf(uploaded_file.name, user_id="tenant_default")
                            st.success(f"Indexed {uploaded_file.name} ({pages} pages)")
                        except Exception as e:
                            st.error(f"Failed to index '{uploaded_file.name}': {str(e)}")
                
    st.markdown("---")
    
    # 3. Document list and Management
    st.subheader("Ingested Documents")
    total_nodes, indexed_files = get_index_stats(user_id="tenant_default")
    
    if indexed_files:
        st.caption(f"Total Chunks: {total_nodes}")
        for doc_info in indexed_files:
            fn = doc_info["file_name"]
            doc_id = doc_info["document_id"]
            
            col_name, col_del = st.columns([4, 1])
            filepath = os.path.join(UPLOAD_FOLDER, fn)
            page_cnt = get_pdf_page_count(filepath)
            
            col_name.write(f"📄 {fn}\n({page_cnt} pgs)")
            if col_del.button("🗑️", key=f"del_{doc_id}"):
                delete_file_from_index(user_id="tenant_default", document_id=doc_id)
                if os.path.exists(filepath):
                    os.remove(filepath)
                st.rerun()
    else:
        st.info("No documents currently indexed.")

    st.markdown("---")
    
    # 4. Storage & Utility controls
    if st.button("🧹 Clear Conversation History", use_container_width=True):
        st.session_state.messages = []
        st.session_state.debug_info = None
        st.success("Conversation history cleared.")
        st.rerun()

# ── MAIN LAYOUT LAYER ──────────────────────────────────────────────────────
st.markdown("<div class='app-title'>Cognitive Document RAG</div>", unsafe_allow_html=True)
st.markdown("<div class='app-subtitle'>Secure Offline Ingestion · Neural Search · Grounded Reasoning</div>", unsafe_allow_html=True)

# Main container divided into chat space and debug panel
col_chat, col_debug = st.columns([3, 2])

with col_chat:
    st.header("Chat Interface")
    
    # Render historical conversation bubble elements
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.write(msg["content"])
            # Display citations or evidence for assistant messages
            if msg["role"] == "assistant":
                if msg.get("evidence") is not None:
                    # User mode: NotebookLM-style evidence
                    conf = msg.get("confidence", "LOW")
                    st.markdown(f"<div class='confidence-badge conf-{conf}'>Confidence: {conf}</div>", unsafe_allow_html=True)
                    with st.expander("📋 Evidence Used", expanded=False):
                        if msg["evidence"]:
                            for ev in msg["evidence"]:
                                st.markdown(f"""
                                <div class='evidence-card'>
                                    <div class='evidence-claim'>Claim: {ev.get('claim', '')}</div>
                                    <div class='evidence-meta'>📄 {ev.get('document', '')} (Page {ev.get('page', '?')}) | Supports: {ev.get('supports', '')}</div>
                                    <blockquote class='evidence-excerpt'>"{ev.get('excerpt', '')}"</blockquote>
                                </div>
                                """, unsafe_allow_html=True)
                        else:
                            st.markdown("<div class='evidence-missing'>⚠️ No supporting evidence found</div>", unsafe_allow_html=True)
                elif msg.get("sources"):
                    # Other modes: Flat source tags
                    st.markdown("**Cited Sources:**")
                    source_tags = ""
                    for s in msg["sources"]:
                        source_tags += f"<span class='source-tag'>[{s['source']}, Page {s['page']} (score: {s['score']})]</span>"
                    st.markdown(source_tags, unsafe_allow_html=True)

    # Input box for user queries
    if user_query := st.chat_input("Ask a question about your indexed documents...", disabled=not llm_configured):
        # 1. Display user query bubble
        with st.chat_message("user"):
            st.write(user_query)
            
        st.session_state.messages.append({"role": "user", "content": user_query})
        
        # 2. Perform retrieval and response generation
        with st.chat_message("assistant"):
            with st.spinner("Searching documents & generating grounded response..."):
                # Retrieve from hybrid pipeline
                retrieval_output = retrieve_and_rerank(user_id="tenant_default", query=user_query, mode=selected_mode)
                context_str = retrieval_output["context_str"]
                nodes = retrieval_output["nodes"]
                
                # Format chat history for LLM
                formatted_history = []
                # Pass last 6 turns (12 items) to fit context window comfortably
                for turn in st.session_state.messages[:-1]:
                    formatted_history.append({"role": turn["role"], "content": turn["content"]})
                
                # Generate grounded response
                import time
                gen_start = time.perf_counter()
                gen_output = generate_response(
                    query=user_query,
                    context_str=context_str,
                    sources=nodes,
                    chat_history=formatted_history,
                    mode=selected_mode
                )
                gen_latency = round(time.perf_counter() - gen_start, 4)
                
                answer = gen_output["answer"]
                grounded = gen_output["grounded"]
                grounding_status = gen_output.get("grounding_status", "UNKNOWN")
                
                # Display response
                st.write(answer)
                
                if selected_mode == "User" and not gen_output.get("error"):
                    conf = gen_output.get("confidence", "LOW")
                    st.markdown(f"<div class='confidence-badge conf-{conf}'>Confidence: {conf}</div>", unsafe_allow_html=True)
                    with st.expander("📋 Evidence Used", expanded=False):
                        evidence = gen_output.get("evidence", [])
                        if evidence:
                            for ev in evidence:
                                st.markdown(f"""
                                <div class='evidence-card'>
                                    <div class='evidence-claim'>Claim: {ev.get('claim', '')}</div>
                                    <div class='evidence-meta'>📄 {ev.get('document', '')} (Page {ev.get('page', '?')}) | Supports: {ev.get('supports', '')}</div>
                                    <blockquote class='evidence-excerpt'>"{ev.get('excerpt', '')}"</blockquote>
                                </div>
                                """, unsafe_allow_html=True)
                        else:
                            st.markdown("<div class='evidence-missing'>⚠️ No supporting evidence found</div>", unsafe_allow_html=True)
                else:
                    if grounding_status == "LOW_CONFIDENCE":
                        st.warning("⚠️ Note: The assistant's confidence in this answer is lower than usual. Please verify against the cited sources.")
                    elif grounding_status == "FAIL":
                        st.error("🚨 Warning: This answer could not be verified against the retrieved context (Grounding Failed).")
                    
                    # Display citation tags
                    if nodes and not gen_output.get("error"):
                        st.markdown("**Cited Sources:**")
                        source_tags = ""
                        for s in nodes:
                            source_tags += f"<span class='source-tag'>[{s['source']}, Page {s['page']} (score: {s['score']})]</span>"
                        st.markdown(source_tags, unsafe_allow_html=True)
            
            # Save assistant message to session state
            assistant_msg = {
                "role": "assistant",
                "content": answer,
                "sources": nodes if not gen_output.get("error") else [],
                "evidence": gen_output.get("evidence") if selected_mode == "User" else None,
                "confidence": gen_output.get("confidence") if selected_mode == "User" else None
            }
            st.session_state.messages.append(assistant_msg)
            
            # Update debugger data
            if selected_mode == "Debug":
                st.session_state.debug_info = {
                    "query": user_query,
                    "rewrites": retrieval_output["query_rewrites"],
                    "latency": retrieval_output["latency"],
                    "gen_latency": gen_latency,
                    "timings": retrieval_output.get("timings", {}),
                    "grounded": grounded,
                    "grounding_status": grounding_status,
                    "grounding_time": gen_output.get("grounding_time", 0.0),
                    "nodes": nodes,
                    "error": gen_output["error"]
                }
            else:
                st.session_state.debug_info = None
            st.rerun()

with col_debug:
    st.header("Retrieval Debugger")
    
    if selected_mode != "Debug":
        st.info("💡 Switch to **Debug Mode** in the sidebar to view retrieval latency, query rewrites, neural similarity scores, and grounding logs.")
    else:
        debug_data = st.session_state.debug_info
        
        if debug_data:
            st.markdown(f"**Query**: *\"{debug_data['query']}\"*")
            
            # Latency & Grounding metrics
            metric_col1, metric_col2, metric_col3 = st.columns(3)
            metric_col1.metric("Retrieval Latency", f"{debug_data['latency']} s")
            metric_col2.metric("Generation Latency", f"{debug_data.get('gen_latency', 0.0)} s")
            
            status_color = "red"
            if debug_data.get('grounding_status') == "GROUNDED":
                status_color = "green"
            elif debug_data.get('grounding_status') == "LOW_CONFIDENCE":
                status_color = "orange"
                
            metric_col3.markdown(f"**Grounding**<br><span style='color:{status_color}; font-weight:bold;'>{debug_data.get('grounding_status', 'UNKNOWN')}</span>", unsafe_allow_html=True)
            
            if debug_data.get("timings") or debug_data.get("gen_latency"):
                with st.expander("⏱️ Detailed Latency Breakdown"):
                    timings = debug_data.get("timings", {})
                    rewrite_time = timings.get("rewrite_query", 0.0)
                    fusion_time = timings.get("retrieve_fusion", 0.0)
                    retrieval_time = timings.get("retrieve_vector", 0.0) if not fusion_time else fusion_time
                    rerank_time = timings.get("rerank", 0.0) or timings.get("rerank_light", 0.0)
                    compression_time = timings.get("context_compression", 0.0)
                    grounding_time = debug_data.get("grounding_time", 0.0)
                    generation_time = round(debug_data.get("gen_latency", 0.0) - grounding_time, 4)

                    st.text(f"Rewrite Time      = {rewrite_time}s")
                    st.text(f"Retrieval Time    = {retrieval_time}s")
                    st.text(f"Fusion Time       = {fusion_time}s")
                    st.text(f"Rerank Time       = {rerank_time}s")
                    st.text(f"Compression Time  = {compression_time}s")
                    st.text(f"Grounding Time    = {grounding_time}s")
                    st.text(f"Generation Time   = {generation_time}s")
            
            # Query Rewrites
            st.subheader("🔄 LLM Query Rewrites & Expansion")
            if debug_data["rewrites"]:
                for idx, rw in enumerate(debug_data["rewrites"], 1):
                    st.markdown(f"<div class='debug-metric-box'>Rewrite {idx}: {rw}</div>", unsafe_allow_html=True)
            else:
                st.caption("No rewrites generated (empty index).")
                
            # Merged & Reranked Context
            st.subheader("📚 Fused & Neural Reranked Context")
            if debug_data["nodes"]:
                for idx, node in enumerate(debug_data["nodes"], 1):
                    with st.expander(f"Chunk {idx} — {node['source']} [Page {node['page']}] (Score: {node['score']})"):
                        st.caption(f"Similarity Score: {node['score']}")
                        st.text_area(
                            label="Chunk Content Preview",
                            value=node["content"],
                            height=150,
                            key=f"debug_preview_{idx}",
                            disabled=True
                        )
            else:
                st.caption("No context retrieved (index empty or no matches).")
        else:
            st.info("💡 Ask a question in the chat interface to populate the Retrieval Debugger panel with real-time similarity scores, query expansions, and grounding logs.")
