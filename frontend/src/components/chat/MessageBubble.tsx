import { useState } from 'react';
import type { ExtendedChatMessage } from '../../hooks/useChat';

interface Props {
  message: ExtendedChatMessage;
}

export function MessageBubble({ message }: Props) {
  const [sourcesOpen, setSourcesOpen] = useState(false);
  const [copied, setCopied] = useState(false);
  const isUser = message.role === 'user';
  const d = message.responseDetails;

  const handleCopy = async () => {
    await navigator.clipboard.writeText(message.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  if (isUser) {
    return (
      <div className="msg-row msg-row--user">
        <div className="user-bubble">{message.content}</div>
      </div>
    );
  }

  return (
    <div className="msg-row msg-row--ai">
      <div className="ai-card">
        {/* Card Header */}
        <div className="ai-card__header">
          <div className="ai-card__brand">
            <div className="ai-card__sparkle">✧</div>
            <span className="ai-card__brand-name">Research Assistant</span>
          </div>

          {d && (
            d.grounded ? (
              <span className="grounding-badge grounding-badge--verified" title={d.grounding_status}>
                ✓ Verified
              </span>
            ) : (
              <span className="grounding-badge grounding-badge--unverified" title={d.grounding_status}>
                ⚠ Unverified
              </span>
            )
          )}
        </div>

        {/* Card Body */}
        <div className="ai-card__body">
          {message.content}
        </div>

        {/* Citations */}
        {d?.sources && d.sources.length > 0 && (
          <div className="citations-section">
            <button
              className="citations-toggle"
              onClick={() => setSourcesOpen(v => !v)}
            >
              <svg
                className={`citations-toggle__chevron ${sourcesOpen ? 'citations-toggle__chevron--open' : ''}`}
                width="11" height="11" viewBox="0 0 24 24" fill="none"
                stroke="currentColor" strokeWidth="2.5" strokeLinecap="round"
              >
                <polyline points="9 18 15 12 9 6" />
              </svg>
              {d.sources.length} Cited Source{d.sources.length !== 1 ? 's' : ''}
            </button>

            {sourcesOpen && (
              <div className="citations-grid">
                {d.sources.map((src, i) => {
                  const page = (src.page !== undefined && src.page !== null && src.page !== '')
                    ? `pg. ${src.page}`
                    : 'pg. ?';
                  return (
                    <div key={src.chunk_id || i} className="citation-card">
                      <div className="citation-card__top">
                        <span className="citation-card__source" title={src.source}>
                          {src.source}
                        </span>
                        <span className="citation-card__page-tag">{page}</span>
                      </div>
                      <div className="citation-card__excerpt" title={src.content}>
                        "{src.content}"
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        )}

        {/* Card Footer */}
        <div className="ai-card__footer">
          <span className="ai-meta">
            {d?.latency ? `⚡ ${d.latency.total.toFixed(2)}s` : ''}
          </span>
          <button className="copy-btn" onClick={handleCopy}>
            {copied ? (
              '✓ Copied'
            ) : (
              <>
                <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <rect x="9" y="9" width="13" height="13" rx="2" ry="2"/>
                  <path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>
                </svg>
                Copy
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
