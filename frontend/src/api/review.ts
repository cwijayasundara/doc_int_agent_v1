import apiClient from './client';
import type { Document, ParsingResult } from '../types';

export async function getPendingReviews(): Promise<Document[]> {
  const { data } = await apiClient.get('/documents/pending-review');
  return data;
}

export async function getParsingResult(id: string): Promise<ParsingResult> {
  const { data } = await apiClient.get(`/documents/${id}/parsing`);
  return data;
}

export async function submitCorrection(
  id: string,
  content: string,
  notes?: string
): Promise<ParsingResult> {
  const { data } = await apiClient.put(`/documents/${id}/parsing/correct`, {
    corrected_content: content,
    correction_notes: notes,
  });
  return data;
}

export async function approveDocument(id: string): Promise<Document> {
  const { data } = await apiClient.post(`/documents/${id}/approve`);
  return data;
}

export async function rejectDocument(
  id: string,
  reason: string
): Promise<Document> {
  const { data } = await apiClient.post(`/documents/${id}/reject`, { reason });
  return data;
}

export async function getConfidenceThreshold(): Promise<number> {
  const { data } = await apiClient.get(
    '/documents/settings/confidence-threshold'
  );
  return data.threshold;
}

export async function updateConfidenceThreshold(
  threshold: number
): Promise<void> {
  await apiClient.put('/documents/settings/confidence-threshold', {
    threshold,
  });
}
