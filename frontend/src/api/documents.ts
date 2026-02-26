import apiClient from './client';
import type { Document, DocumentListParams, DocumentStats } from '../types';

export async function uploadDocument(
  file: File,
  customerId?: string
): Promise<Document> {
  const formData = new FormData();
  formData.append('file', file);
  if (customerId) {
    formData.append('customer_id', customerId);
  }
  const { data } = await apiClient.post('/documents/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return data;
}

export async function getDocuments(
  params?: DocumentListParams
): Promise<Document[]> {
  const { data } = await apiClient.get('/documents', { params });
  return data;
}

export async function getDocument(id: string): Promise<Document> {
  const { data } = await apiClient.get(`/documents/${id}`);
  return data;
}

export async function getDocumentFile(id: string): Promise<string> {
  const { data } = await apiClient.get(`/documents/${id}/file`, {
    responseType: 'blob',
  });
  return URL.createObjectURL(data);
}

export async function deleteDocument(id: string): Promise<void> {
  await apiClient.delete(`/documents/${id}`);
}

export async function getDocumentStats(): Promise<DocumentStats> {
  const { data } = await apiClient.get('/documents/stats');
  return data;
}
