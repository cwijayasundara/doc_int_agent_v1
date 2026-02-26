import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  getEvolutionMetrics,
  getSkills,
  getPromptVersions,
  startEvolution,
  getEvolutionStatus,
} from '../api/evolution';

export function useEvolutionMetrics() {
  return useQuery({
    queryKey: ['evolutionMetrics'],
    queryFn: getEvolutionMetrics,
  });
}

export function useEvolutionStatus() {
  return useQuery({
    queryKey: ['evolutionStatus'],
    queryFn: getEvolutionStatus,
    refetchInterval: (query) => {
      const data = query.state.data;
      return data?.running ? 5000 : false;
    },
  });
}

export function useSkills() {
  return useQuery({
    queryKey: ['skills'],
    queryFn: getSkills,
  });
}

export function usePromptVersions() {
  return useQuery({
    queryKey: ['promptVersions'],
    queryFn: getPromptVersions,
  });
}

export function useStartEvolution() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      queries,
      maxCycles,
    }: {
      queries: string[];
      maxCycles?: number;
    }) => startEvolution(queries, maxCycles),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['evolutionStatus'] });
      queryClient.invalidateQueries({ queryKey: ['evolutionMetrics'] });
    },
  });
}
