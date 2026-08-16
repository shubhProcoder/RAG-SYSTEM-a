export interface DocumentResponse {
  document_id: string;
  file_name: string;
}

export interface DocumentListResponse {
  documents: DocumentResponse[];
}

export interface UploadResponse {
  message: string;
  document_id: string;
  file_name: string;
  pages_indexed: number;
}

export interface DeleteResponse {
  message: string;
  document_id: string;
}

export type ChatMode = "User" | "Research" | "Debug";

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

export interface ChatRequest {
  query: string;
  mode?: ChatMode;
  chat_history?: ChatMessage[];
}

export interface EvidenceItem {
  chunk_id: string;
  source: string;
  page: number | string;
  score: number;
  content: string;
}

export interface SourceItem {
  chunk_id: string;
  source: string;
  page: number | string;
  score: number;
  content: string;
}

export interface LatencyBreakdown {
  retrieval: number;
  generation: number;
  total: number;
}

export interface ChatResponse {
  answer: string;
  grounded: boolean;
  grounding_status: string;
  evidence: EvidenceItem[];
  confidence: string | null;
  sources: SourceItem[];
  query_rewrites: string[];
  latency: LatencyBreakdown;
  error: string | null;
}

export interface HealthResponse {
  status: string;
}

export interface ErrorResponse {
  detail: string;
}
