import { useRef, useState } from 'react';
import { useDocuments } from '../../hooks/useDocuments';

export function DocumentPanel() {
  const {
    documents,
    isLoading,
    isUploading,
    uploadStage,
    uploadSuccessMessage,
    deletingId,
    error,
    upload,
    deleteDocument,
  } = useDocuments();

  const fileInputRef = useRef<HTMLInputElement>(null);
  const [dragActive, setDragActive] = useState(false);

  const handleDrag = (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(e.type === 'dragenter' || e.type === 'dragover');
  };

  const handleDrop = async (e: React.DragEvent) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files?.[0]) {
      try { await upload(e.dataTransfer.files[0]); } catch { /* handled in hook */ }
    }
  };

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files?.[0]) {
      try { await upload(e.target.files[0]); } catch { /* handled in hook */ }
    }
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const handleDelete = async (id: string, name: string) => {
    if (!window.confirm(`Delete "${name}"?`)) return;
    try { await deleteDocument(id); } catch { /* handled in hook */ }
  };

  const isIdle = !uploadStage || uploadStage === 'idle';
  const isProcessing = uploadStage === 'uploading' || uploadStage === 'indexing';
  const isSuccess = uploadStage === 'success';

  return (
    <aside className="vault-panel">
      {/* Header */}
      <div className="vault-header">
        <div className="vault-title-row">
          <div className="vault-icon">📚</div>
          <span className="vault-title">Sources Vault</span>
        </div>
        <span className="vault-count">
          {documents.length} {documents.length === 1 ? 'doc' : 'docs'}
        </span>
      </div>

      {/* Body */}
      <div className="vault-content">
        {/* Error */}
        {error && (
          <div className="error-banner">
            <span>⚠</span>
            <span>{error}</span>
          </div>
        )}

        {/* Upload States */}
        {isProcessing && (
          <div className="upload-state-card upload-state-card--processing">
            <div className="ai-pulse-orb" />
            <span>
              {uploadStage === 'uploading' ? 'Uploading document...' : 'Generating embeddings & indexing...'}
            </span>
          </div>
        )}

        {isSuccess && (
          <div className="upload-state-card upload-state-card--success">
            <span>✓</span>
            <span>{uploadSuccessMessage || 'Indexed successfully'}</span>
          </div>
        )}

        {/* Dropzone — shown when idle */}
        {isIdle && (
          <div
            className={`dropzone ${dragActive ? 'dropzone--active' : ''}`}
            onDragEnter={handleDrag}
            onDragLeave={handleDrag}
            onDragOver={handleDrag}
            onDrop={handleDrop}
            onClick={() => !isUploading && fileInputRef.current?.click()}
          >
            <div className="dropzone__icon">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>
                <polyline points="17 8 12 3 7 8"/>
                <line x1="12" y1="3" x2="12" y2="15"/>
              </svg>
            </div>
            <div className="dropzone__title">Upload PDF Source</div>
            <div className="dropzone__hint">Click to browse or drag & drop</div>
            <input
              ref={fileInputRef}
              type="file"
              accept="application/pdf"
              onChange={handleFileChange}
              disabled={isUploading}
            />
          </div>
        )}

        {/* Document List */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
          <div className="doc-section-label">Indexed Knowledge</div>

          {isLoading ? (
            <div className="vault-empty loading">
              <div style={{ display: 'flex', justifyContent: 'center', marginBottom: 8 }}>
                <div className="ai-pulse-orb" />
              </div>
              <div className="vault-empty__title">Loading sources...</div>
            </div>
          ) : documents.length === 0 ? (
            <div className="vault-empty">
              <div className="vault-empty__icon">📄</div>
              <div className="vault-empty__title">No sources indexed</div>
              <div className="vault-empty__desc">
                Upload a PDF to ground your assistant in verified knowledge.
              </div>
            </div>
          ) : (
            documents.map(doc => {
              const isDeleting = deletingId === doc.document_id;
              return (
                <div
                  key={doc.document_id}
                  className="doc-card"
                  style={isDeleting ? { opacity: 0.45, pointerEvents: 'none' } : {}}
                >
                  <div className="doc-card__file-icon">PDF</div>
                  <div className="doc-card__body">
                    <div className="doc-card__name" title={doc.file_name}>
                      {doc.file_name}
                    </div>
                    <div className="doc-card__meta">
                      {isDeleting ? 'Removing...' : doc.document_id.slice(0, 12) + '…'}
                    </div>
                  </div>
                  <button
                    className="doc-card__delete"
                    title="Remove source"
                    disabled={isDeleting || isUploading}
                    onClick={() => handleDelete(doc.document_id, doc.file_name)}
                  >
                    {isDeleting ? (
                      <div className="spinner" />
                    ) : (
                      <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <polyline points="3 6 5 6 21 6"/>
                        <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>
                      </svg>
                    )}
                  </button>
                </div>
              );
            })
          )}
        </div>
      </div>
    </aside>
  );
}
