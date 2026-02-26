import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  getPendingReviews,
  getParsingResult,
  submitCorrection,
  approveDocument,
  rejectDocument,
} from '../api/review';

export function usePendingReviews() {
  return useQuery({
    queryKey: ['pendingReviews'],
    queryFn: getPendingReviews,
  });
}

export function useParsingResult(id: string | undefined) {
  return useQuery({
    queryKey: ['parsingResult', id],
    queryFn: () => getParsingResult(id!),
    enabled: !!id,
  });
}

export function useSubmitCorrection() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      id,
      content,
      notes,
    }: {
      id: string;
      content: string;
      notes?: string;
    }) => submitCorrection(id, content, notes),
    onSuccess: (_data, variables) => {
      queryClient.invalidateQueries({
        queryKey: ['parsingResult', variables.id],
      });
    },
  });
}

export function useApproveDocument() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => approveDocument(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['pendingReviews'] });
      queryClient.invalidateQueries({ queryKey: ['documents'] });
    },
  });
}

export function useRejectDocument() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, reason }: { id: string; reason: string }) =>
      rejectDocument(id, reason),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['pendingReviews'] });
      queryClient.invalidateQueries({ queryKey: ['documents'] });
    },
  });
}
