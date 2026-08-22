import { useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import { IdentityProvider } from '../../lib/utils/identity';
import * as apiClient from '../../lib/api/client';

export function AppLayout({ children }: { children: ReactNode }) {
  const [isApiConnected, setIsApiConnected] = useState<boolean | null>(null);
  const [showModal, setShowModal] = useState(false);
  const [userId, setUserId] = useState(IdentityProvider.getUserId());
  const [draftId, setDraftId] = useState('');

  useEffect(() => {
    apiClient.health()
      .then(() => setIsApiConnected(true))
      .catch(() => setIsApiConnected(false));
  }, []);

  const openModal = () => {
    setDraftId(userId);
    setShowModal(true);
  };

  const applyIdentity = () => {
    const trimmed = draftId.trim();
    if (!trimmed) return;
    IdentityProvider.setUserId(trimmed);
    setUserId(trimmed);
    setShowModal(false);
    window.location.reload();
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter') applyIdentity();
    if (e.key === 'Escape') setShowModal(false);
  };

  return (
    <>
      {/* ── Atmosphere Layers ─────────────────────────────── */}
      <div className="atmosphere">
        <div className="atmosphere__horizon" />
        <div className="atmosphere__bloom" />
        <div className="atmosphere__vignette" />
        <div className="atmosphere__noise" />
      </div>

      {/* ── Navigation ────────────────────────────────────── */}
      <nav className="app-nav">
        <div className="nav-brand">
          <div className="nav-brand__mark">✧</div>
          <div>
            <div className="nav-brand__name">RAG Studio</div>
            <div className="nav-brand__sub">Knowledge Workspace</div>
          </div>
        </div>

        <div className="nav-right">
          {/* Connection Status */}
          {isApiConnected === true && (
            <span className="status-beacon status-beacon--online">
              <span className="beacon-dot beacon-dot--pulse" />
              Online
            </span>
          )}
          {isApiConnected === false && (
            <button className="status-beacon status-beacon--offline" onClick={() => window.location.reload()}>
              <span className="beacon-dot" />
              <span>Offline — RAG backend unavailable</span>
            </button>
          )}
          {isApiConnected === null && (
            <span className="status-beacon">
              <div className="spinner" style={{ width: 8, height: 8 }} />
              Connecting
            </span>
          )}

          {/* Identity */}
          <button className="identity-btn" onClick={openModal} title="Switch workspace identity">
            <div className="identity-avatar">
              {userId.charAt(0).toUpperCase()}
            </div>
            {userId}
          </button>
        </div>
      </nav>

      {/* ── Main Body ─────────────────────────────────────── */}
      <main className="app-body">
        {children}
      </main>

      {/* ── Identity Modal ────────────────────────────────── */}
      {showModal && (
        <div className="modal-veil" onClick={() => setShowModal(false)}>
          <div className="modal-panel" onClick={e => e.stopPropagation()}>
            <h3 className="modal-panel__title">Switch Workspace Identity</h3>
            <p className="modal-panel__desc">
              Each identity has an isolated document vault and chat context.
              Use this to test multi-tenant isolation.
            </p>
            <input
              className="modal-input"
              type="text"
              value={draftId}
              onChange={e => setDraftId(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="e.g. tenant-a, dev-user-001"
              autoFocus
            />
            <div className="modal-actions">
              <button className="btn-subtle" onClick={() => setShowModal(false)}>Cancel</button>
              <button className="btn-prism" onClick={applyIdentity}>Apply Identity</button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
