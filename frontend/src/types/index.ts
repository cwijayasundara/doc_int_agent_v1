export enum DocumentStatus {
  UPLOADED = 'uploaded',
  PARSING = 'parsing',
  PARSED = 'parsed',
  CLASSIFYING = 'classifying',
  CLASSIFIED = 'classified',
  EXTRACTING = 'extracting',
  EXTRACTED = 'extracted',
  CHUNKING = 'chunking',
  CHUNKED = 'chunked',
  EMBEDDING = 'embedding',
  COMPLETED = 'completed',
  PENDING_REVIEW = 'pending_review',
  APPROVED = 'approved',
  REJECTED = 'rejected',
  ERROR = 'error',
}

export enum PEDocumentType {
  CIM = 'cim',
  FINANCIAL_STATEMENT = 'financial_statement',
  PITCH_DECK = 'pitch_deck',
  DUE_DILIGENCE = 'due_diligence',
  TERM_SHEET = 'term_sheet',
  LPA = 'lpa',
  SIDE_LETTER = 'side_letter',
  CAPITAL_CALL = 'capital_call',
  DISTRIBUTION_NOTICE = 'distribution_notice',
  QUARTERLY_REPORT = 'quarterly_report',
  ANNUAL_REPORT = 'annual_report',
  TAX_DOCUMENT = 'tax_document',
  VALUATION_REPORT = 'valuation_report',
  OTHER = 'other',
}

export type ConfidenceLevel = 'high' | 'medium' | 'low';

export function getConfidenceLevel(score: number): ConfidenceLevel {
  if (score >= 0.9) return 'high';
  if (score >= 0.7) return 'medium';
  return 'low';
}

export interface Document {
  id: string;
  filename: string;
  file_type: string;
  file_size: number;
  status: DocumentStatus;
  customer_id?: string;
  doc_type?: PEDocumentType;
  confidence_score?: number;
  page_count?: number;
  error_message?: string;
  created_at: string;
  updated_at: string;
}

export interface TableResult {
  headers: string[];
  rows: string[][];
  confidence: number;
}

export interface PageResult {
  page_number: number;
  content: string;
  tables: TableResult[];
  confidence: number;
}

export interface ParsedResult {
  full_text: string;
  pages: PageResult[];
  tables: TableResult[];
  metadata: Record<string, unknown>;
}

export interface ParsingResult {
  id: string;
  document_id: string;
  provider: string;
  parsed_content: ParsedResult;
  confidence_score: number;
  section_confidences: Record<string, number>;
  processing_time: number;
  corrected_content?: string;
  correction_notes?: string;
  created_at: string;
}

export interface Classification {
  id: string;
  document_id: string;
  doc_type: PEDocumentType;
  confidence: number;
  reasoning: string;
  sub_type?: string;
  created_at: string;
}

export interface ExtractionField {
  field_name: string;
  value: unknown;
  confidence: number;
  source_page?: number;
  source_text?: string;
}

export interface ExtractionResult {
  id: string;
  document_id: string;
  fields: ExtractionField[];
  confidence_score: number;
  created_at: string;
}

export interface Chunk {
  id: string;
  document_id: string;
  content: string;
  chunk_index: number;
  page_numbers: number[];
  category: string;
  metadata: Record<string, unknown>;
}

export interface SearchResult {
  document_id: string;
  document_name: string;
  chunk_content: string;
  relevance_score: number;
  page_numbers: number[];
  metadata: Record<string, unknown>;
}

export interface ChatMessage {
  role: 'user' | 'assistant';
  content: string;
  sources?: SearchResult[];
  timestamp: string;
}

export interface ChatResponse {
  answer: string;
  sources: SearchResult[];
  conversation_id: string;
}

export interface EvolutionMetrics {
  cycle: number;
  avg_score: number;
  skills_learned: number;
  prompts_evolved: number;
  timestamp: string;
}

export interface Skill {
  id: string;
  name: string;
  description: string;
  category: string;
  score: number;
  usage_count: number;
  created_at: string;
}

export interface PromptVersion {
  id: string;
  prompt_name: string;
  version: number;
  content: string;
  score: number;
  parent_version?: number;
  created_at: string;
}

export interface DocumentListParams {
  status?: DocumentStatus;
  customer_id?: string;
  doc_type?: PEDocumentType;
  skip?: number;
  limit?: number;
}

export interface DocumentStats {
  total: number;
  pending_review: number;
  completed: number;
  error: number;
  by_status: Record<string, number>;
  by_type: Record<string, number>;
}

export interface SearchOptions {
  customer_id?: string;
  doc_types?: PEDocumentType[];
  top_k?: number;
}
