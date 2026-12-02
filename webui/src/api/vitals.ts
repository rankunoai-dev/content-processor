/**
 * Core Web Vitals (PageSpeed Insights): is it switched on, the latest run, and measure now.
 *
 *   GET  /api/vitals/status
 *   GET  /api/projects/{id}/vitals
 *   POST /api/projects/{id}/vitals/run   (editor, unlock token)
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { moduleRequest, orNull } from './research';

export type Rating = 'good' | 'needs_improvement' | 'poor';
export type Strategy = 'mobile' | 'desktop';

export interface VitalsStatus {
  enabled: boolean;
  api_key_set: boolean;
  max_urls: number;
  refusal: string | null;
}

export interface FieldData {
  lcp_ms: number | null;
  inp_ms: number | null;
  cls: number | null;
  scope: 'page' | 'origin';
}

export interface LabData {
  performance_score: number | null;
  lcp_ms: number | null;
  cls: number | null;
  tbt_ms: number | null;
  total_bytes: number | null;
  image_savings_bytes: number | null;
  viewport_ok: boolean | null;
}

export interface PageVitals {
  url: string;
  strategy: Strategy;
  field: FieldData | null;
  lab: LabData | null;
  ratings: Partial<Record<'lcp_ms' | 'inp_ms' | 'cls', Rating>>;
  rated_from: Partial<Record<'lcp_ms' | 'inp_ms' | 'cls', 'field' | 'lab'>>;
  error: string | null;
}

export interface VitalsRun {
  run_id: string;
  website: string;
  strategy: Strategy;
  built_at: string;
  source: 'pagespeed' | 'standin';
  requested: number;
  pages: PageVitals[];
  notes: string[];
}

const enc = encodeURIComponent;

export const vitalsApi = {
  status: (signal?: AbortSignal) => moduleRequest<VitalsStatus>('/api/vitals/status', { signal }),
  latest: (projectId: string, signal?: AbortSignal) =>
    orNull(moduleRequest<VitalsRun>(`/api/projects/${enc(projectId)}/vitals`, { signal }), 'No Core Web Vitals'),
  run: (projectId: string, strategy: Strategy, token: string | null) =>
    moduleRequest<VitalsRun>(
      `/api/projects/${enc(projectId)}/vitals/run`,
      { method: 'POST', body: JSON.stringify({ strategy }) },
      token,
    ),
};

export function useVitalsStatus() {
  return useQuery({ queryKey: ['vitals', 'status'] as const, queryFn: ({ signal }) => vitalsApi.status(signal) });
}

export function useVitals(projectId: string) {
  return useQuery({
    queryKey: ['vitals', projectId] as const,
    queryFn: ({ signal }) => vitalsApi.latest(projectId, signal),
  });
}

export function useMeasureVitals(projectId: string, token: string | null) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (strategy: Strategy) => vitalsApi.run(projectId, strategy, token),
    onSuccess: (run) => client.setQueryData(['vitals', projectId], run),
  });
}
