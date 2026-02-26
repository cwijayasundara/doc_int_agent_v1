import apiClient from './client';
import type { EvolutionMetrics, Skill, PromptVersion } from '../types';

export async function startEvolution(
  queries: string[],
  maxCycles?: number
): Promise<{ status: string; message: string }> {
  const { data } = await apiClient.post('/evolution/start', {
    queries,
    max_cycles: maxCycles,
  });
  return data;
}

export async function getEvolutionStatus(): Promise<{
  running: boolean;
  current_cycle: number;
  total_cycles: number;
}> {
  const { data } = await apiClient.get('/evolution/status');
  return data;
}

export async function getEvolutionMetrics(): Promise<EvolutionMetrics[]> {
  const { data } = await apiClient.get('/evolution/metrics');
  return data;
}

export async function getSkills(): Promise<Skill[]> {
  const { data } = await apiClient.get('/evolution/skills');
  return data;
}

export async function getSkill(id: string): Promise<Skill> {
  const { data } = await apiClient.get(`/evolution/skills/${id}`);
  return data;
}

export async function getPromptVersions(): Promise<PromptVersion[]> {
  const { data } = await apiClient.get('/evolution/prompts');
  return data;
}
