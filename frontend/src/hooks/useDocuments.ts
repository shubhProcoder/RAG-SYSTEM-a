import { useState, useEffect, useCallback } from 'react';
import * as apiClient from '../lib/api/client';
import type { DocumentResponse } from '../lib/types/api';

export type UploadStage = 'idle' | 'uploading' | 'indexing' | 'success';

export function useDocuments() {
  const [documents, setDocuments] = useState<DocumentResponse[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [uploadStage, setUploadStage] = useState<UploadStage>('idle');
  const [uploadSuccessMessage, setUploadSuccessMessage] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const fetchDocuments = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await apiClient.listDocuments();
      setDocuments(data.documents);
    } catch (err: any) {
      setError(err.message || "Failed to fetch documents");
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchDocuments();
  }, [fetchDocuments]);

  const uploadDocument = async (file: File) => {
    // Client-side validation
    if (!file) {
      setError("No file selected.");
      return;
    }

    if (file.type !== "application/pdf" && !file.name.toLowerCase().endsWith(".pdf")) {
      setError("Invalid file type. Only PDF documents are supported.");
      return;
    }

    if (file.size === 0) {
      setError("File is empty (0 bytes).");
      return;
    }

    setError(null);
    setUploadSuccessMessage(null);
    setUploadStage('uploading');

    // Transition from Uploading to Indexing after a moment
    const indexingTimer = setTimeout(() => {
      setUploadStage('indexing');
    }, 700);

    try {
      const response = await apiClient.uploadDocument(file);
      clearTimeout(indexingTimer);
      setUploadStage('success');
      const successMsg = response.pages_indexed > 0 
        ? `Indexed successfully (${response.pages_indexed} pages)`
        : 'Indexed successfully';
      setUploadSuccessMessage(successMsg);

      await fetchDocuments(); // Refresh document list

      // Reset success state after 3 seconds
      setTimeout(() => {
        setUploadStage('idle');
        setUploadSuccessMessage(null);
      }, 3000);
    } catch (err: any) {
      clearTimeout(indexingTimer);
      setUploadStage('idle');
      setError(err.message || "Failed to upload document");
      throw err;
    }
  };

  const deleteDocument = async (documentId: string) => {
    setError(null);
    setDeletingId(documentId);
    try {
      await apiClient.deleteDocument(documentId);
      setDocuments((prev) => prev.filter((d) => d.document_id !== documentId));
    } catch (err: any) {
      setError(err.message || "Failed to delete document");
      throw err;
    } finally {
      setDeletingId(null);
    }
  };

  return {
    documents,
    isLoading,
    isUploading: uploadStage === 'uploading' || uploadStage === 'indexing',
    uploadStage,
    uploadSuccessMessage,
    deletingId,
    error,
    upload: uploadDocument,
    uploadDocument,
    deleteDocument,
    refresh: fetchDocuments,
    fetchDocuments
  };
}
