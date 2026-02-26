import apiClient from './client';
import type { SearchResult, ChatResponse, SearchOptions } from '../types';

export async function hybridSearch(
  query: string,
  options?: SearchOptions
): Promise<SearchResult[]> {
  const { data } = await apiClient.post('/search/hybrid', {
    query,
    ...options,
  });
  return data;
}

export async function chat(
  query: string,
  conversationId?: string,
  options?: SearchOptions
): Promise<ChatResponse> {
  const { data } = await apiClient.post('/search/chat', {
    query,
    conversation_id: conversationId,
    ...options,
  });
  return data;
}
