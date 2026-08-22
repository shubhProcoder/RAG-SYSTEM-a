import { useEffect, useRef, useState } from 'react';
import { useChat } from '../../hooks/useChat';
import type { ChatMode } from '../../lib/types/api';
import { MessageBubble } from './MessageBubble';

interface ModeOption {
  key: ChatMode;
  label: string;
  tooltip: string;
}

const MODES: ModeOption[] = [
  { key: 'User',     label: 'Standard',  tooltip: 'Fast source-grounded answers' },
  { key: 'Research', label: 'Research',  tooltip: 'Multi-query HyDE synthesis' },
  { key: 'Debug',    label: 'Inspector', tooltip: 'Full fusion retriever diagnostic' },
];

const STARTER_PROMPTS = [
  { icon: '◉', label: 'Research', text: 'Summarize the key findings from my documents.' },
  { icon: '◇', label: 'Risk', text: 'What are the main risks and proposed solutions?' },
  { icon: '○', label: 'Data', text: 'Extract the most important data points and statistics.' },
];

export function ChatPanel() {
  const { messages, isLoading, error, sendMessage, clearHistory } = useChat();
  const [input, setInput] = useState('');
  const [mode, setMode] = useState<ChatMode>('User');
  const endRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isLoading]);

  const dispatch = (text?: string) => {
    const q = (text ?? input).trim();
    if (!q || isLoading) return;
    sendMessage(q, mode);
    setInput('');
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      dispatch();
    }
  };

  const handleInput = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    setInput(e.target.value);
    e.target.style.height = 'auto';
    e.target.style.height = `${Math.min(e.target.scrollHeight, 120)}px`;
  };

  return (
    <section className="canvas-panel">
      {/* Topbar */}
      <div className="canvas-topbar">
        <div className="canvas-topbar__label">
          <span className="canvas-topbar__label-dot" />
          Research Canvas
        </div>

        <div className="canvas-topbar__actions">
          {/* Mode Selector */}
          <div className="mode-control" role="group" aria-label="Retrieval mode">
            {MODES.map(m => (
              <button
                key={m.key}
                className={`mode-btn ${mode === m.key ? 'mode-btn--active' : ''}`}
                onClick={() => setMode(m.key)}
                title={m.tooltip}
              >
                {m.label}
              </button>
            ))}
          </div>

          {messages.length > 0 && (
            <button className="btn-ghost" onClick={clearHistory} title="Clear conversation">
              Clear
            </button>
          )}
        </div>
      </div>

      {/* Message Stream */}
      <div className="canvas-body">
        {messages.length === 0 ? (
          /* Welcome / Empty State */
          <div className="welcome-state">
            {/* AI Energy Node — luminous focal point */}
            <div className="energy-node">
              <div className="energy-node__core">✦</div>
            </div>
            <h1 className="welcome-state__heading">How can I help you today?</h1>
            <p className="welcome-state__sub">
              Ask questions across your indexed sources. Every response is synthesized with exact citations and verified evidence.
            </p>
            <div className="starter-list">
              {STARTER_PROMPTS.map((p, i) => (
                <button
                  key={i}
                  className="starter-chip"
                  onClick={() => dispatch(p.text)}
                >
                  <div className="starter-chip__icon">{p.icon}</div>
                  <div className="starter-chip__content">
                    <span className="starter-chip__label">{p.label}</span>
                    <span className="starter-chip__text">{p.text}</span>
                  </div>
                  <div className="starter-chip__arrow">→</div>
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((msg, i) => (
            <MessageBubble key={i} message={msg} />
          ))
        )}

        {/* Thinking indicator */}
        {isLoading && (
          <div className="thinking-row">
            <div className="thinking-card">
              <div className="ai-pulse-orb" />
              <span className="thinking-label">Synthesizing evidence from sources…</span>
            </div>
          </div>
        )}

        {/* Error */}
        {error && (
          <div className="error-banner" style={{ marginTop: 4 }}>
            <span>⚠</span>
            <span>{error}</span>
          </div>
        )}

        <div ref={endRef} />
      </div>

      {/* ── Neural Prism Input ──────────────────────────── */}
      <div className="prompt-float">
        <div className="prism-input-shell">
          <div className="prism-input-box">
            <textarea
              ref={textareaRef}
              className="prism-textarea"
              value={input}
              onChange={handleInput}
              onKeyDown={handleKeyDown}
              placeholder="Ask anything about your sources…"
              disabled={isLoading}
              rows={1}
              aria-label="Ask a question"
            />
            <div className="prism-actions">
              <div className="prism-hint">
                <span className="prism-kbd">Enter ↵</span> to send
                &nbsp;·&nbsp;
                <span className="prism-kbd">⇧ Enter</span> for newline
              </div>
              <button
                className="prism-send-btn"
                onClick={() => dispatch()}
                disabled={isLoading || !input.trim()}
                aria-label="Send message"
              >
                {isLoading ? <div className="spinner" /> : (
                  <>
                    Ask
                    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round">
                      <line x1="22" y1="2" x2="11" y2="13"/>
                      <polygon points="22 2 15 22 11 13 2 9 22 2"/>
                    </svg>
                  </>
                )}
              </button>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
