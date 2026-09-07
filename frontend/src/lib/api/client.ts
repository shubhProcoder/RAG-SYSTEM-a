import { IdentityProvider } from "../utils/identity";
import type {
  DocumentListResponse,
  UploadResponse,
  DeleteResponse,
  ChatRequest,
  ChatResponse,
  HealthResponse
} from "../types/api";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "";

const jsonHeaders = () => ({
  "Content-Type": "application/json",
  "X-User-ID": IdentityProvider.getUserId(),
});

/**
 * Wraps fetch to catch network-level failures (e.g., DNS, offline, CORS)
 */
async function safeFetch(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  try {
    return await fetch(input, init);
  } catch (error) {
    throw new Error("Unable to reach the RAG backend.");
  }
}

/**
 * Helper to handle fetch errors consistently and sanitize messages.
 * Prevents raw Python/Pinecone errors from bleeding into the UI.
 */
async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    let errorMessage = `HTTP Error ${response.status}`;
    
    if (response.status === 401) errorMessage = "Identity is missing. Please configure your user identity.";
    else if (response.status === 404) errorMessage = "The requested resource was not found.";
    else if (response.status === 409) errorMessage = "This document has already been indexed.";
    else if (response.status === 422) errorMessage = "Please check your request and try again.";
    else if (response.status >= 500) {
      try {
        const errorBody = await response.json();
        if (errorBody.detail && typeof errorBody.detail === "string") {
          errorMessage = errorBody.detail;
        } else {
          errorMessage = "Server error (HTTP 500). Please check server logs.";
        }
      } catch {
        errorMessage = "Server error (HTTP 500). Please check server logs.";
      }
    }
    else if (response.status === 400) {
      try {
        const errorBody = await response.json();
        if (errorBody.detail && typeof errorBody.detail === "string") {
          errorMessage = errorBody.detail;
        } else {
          errorMessage = "Bad request.";
        }
      } catch {
        errorMessage = "Bad request.";
      }
    }

    throw new Error(errorMessage);
  }
  return response.json();
}

export const health = async (): Promise<HealthResponse> => {
  const r = await safeFetch(`${API_BASE_URL}/health`);
  return handleResponse<HealthResponse>(r);
};

export const listDocuments = async (): Promise<DocumentListResponse> => {
  const r = await safeFetch(`${API_BASE_URL}/api/documents`, {
    headers: jsonHeaders(),
  });
  return handleResponse<DocumentListResponse>(r);
};

export const uploadDocument = async (file: File): Promise<UploadResponse> => {
  const form = new FormData();
  form.append("file", file);
  const r = await safeFetch(`${API_BASE_URL}/api/documents/upload`, {
    method: "POST",
    headers: { "X-User-ID": IdentityProvider.getUserId() }, // FormData skips Content-Type header
    body: form,
  });
  return handleResponse<UploadResponse>(r);
};

export const deleteDocument = async (documentId: string): Promise<DeleteResponse> => {
  const r = await safeFetch(`${API_BASE_URL}/api/documents/${documentId}`, {
    method: "DELETE",
    headers: jsonHeaders(),
  });
  return handleResponse<DeleteResponse>(r);
};

export const chat = async (payload: ChatRequest): Promise<ChatResponse> => {
  const r = await safeFetch(`${API_BASE_URL}/api/chat`, {
    method: "POST",
    headers: jsonHeaders(),
    body: JSON.stringify(payload),
  });
  return handleResponse<ChatResponse>(r);
};
