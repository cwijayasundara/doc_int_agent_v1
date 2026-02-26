import { useMutation } from '@tanstack/react-query';
import { hybridSearch, chat } from '../api/search';
import type { SearchOptions } from '../types';

export function useHybridSearch() {
  return useMutation({
    mutationFn: ({
      query,
      options,
    }: {
      query: string;
      options?: SearchOptions;
    }) => hybridSearch(query, options),
  });
}

export function useChat() {
  return useMutation({
    mutationFn: ({
      query,
      conversationId,
      options,
    }: {
      query: string;
      conversationId?: string;
      options?: SearchOptions;
    }) => chat(query, conversationId, options),
  });
}
