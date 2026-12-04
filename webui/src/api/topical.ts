/** Topical map (RFC 0010): every search grouped into themes and pages, and what to do first. */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { fileBase64, moduleRequest, orNull } from './research';

export interface TopicalTheme {
  theme_id: string;
  name: string;
  description: string;
  fit: 'High' | 'Medium' | 'Low';
  suite: string;
}

export interface TopicalCoverage {
  suite: string;
  theme_id: string;
  theme: string;
  subtheme: string;
  client_main: number;
  client_articles: number;
  rivals: Record<string, [number, number]>;
  demand: number;
  status: string;
  why: string;
  proof: Record<string, string>;
}

export interface TopicalSource {
  key: string;
  name: string;
  state: 'used' | 'ready' | 'missing' | 'refused';
  detail: string;
  keywords: number;
  gives: string;
}

export interface TopicalUpload {
  upload_id: string;
  file_name: string;
  kind: string;
  website: string;
  keywords: number;
}

export interface TopicalStatus {
  state: 'idle' | 'running' | 'done' | 'failed';
  step: string;
  message: string;
  started_at: string | null;
  finished_at: string | null;
  eta_seconds: number | null;
}

export interface TopicalState {
  themes: { themes: TopicalTheme[]; approved: boolean; source: string } | null;
  uploads: TopicalUpload[];
  sources: TopicalSource[];
  added_urls: number;
  status: TopicalStatus;
}

export interface TopicalPage {
  page_id: string;
  theme_id: string;
  theme: string;
  name: string;
  page_type: string;
  fit: string;
  action: 'Build' | 'Improve' | 'Defend' | 'Fix';
  url: string;
  demand: number;
  difficulty: number | null;
  client_position: number | null;
  competitor: string;
  competitor_position: number | null;
  extra_visits: number;
  priority: number;
  phase: string;
  why: string;
  notes: string[];
}

export interface TopicalMapData {
  map_id: string;
  built_at: string;
  themes: { themes: TopicalTheme[]; approved: boolean };
  pages: TopicalPage[];
  coverage: TopicalCoverage[];
  sources: TopicalSource[];
  stats: Record<string, number>;
}

export interface TopicalKeyword {
  keyword: string;
  volume: number | null;
  difficulty: number | null;
  review: string;
}

const path = (projectId: string) => `/api/projects/${encodeURIComponent(projectId)}/topical`;
const post = <T,>(url: string, body: unknown, token: string | null) =>
  moduleRequest<T>(url, { method: 'POST', body: JSON.stringify(body) }, token);

export const topicalWorkbookUrl = (projectId: string) => `${path(projectId)}/workbook`;

export function useTopicalState(projectId: string) {
  return useQuery({
    queryKey: ['topical', projectId, 'state'],
    queryFn: ({ signal }) => moduleRequest<TopicalState>(`${path(projectId)}/state`, { signal }),
    refetchInterval: (q) => (q.state.data?.status.state === 'running' ? 2500 : false),
  });
}

export function useTopicalMap(projectId: string, finishedAt: string | null | undefined) {
  return useQuery({
    queryKey: ['topical', projectId, 'map', finishedAt ?? ''],
    queryFn: ({ signal }) =>
      orNull(moduleRequest<TopicalMapData>(`${path(projectId)}/map`, { signal }), 'No topical map'),
  });
}

export function useTopicalKeywords(projectId: string, mapId: string, pageId: string) {
  return useQuery({
    queryKey: ['topical', projectId, 'keywords', mapId, pageId],
    queryFn: ({ signal }) =>
      moduleRequest<{ total: number; keywords: TopicalKeyword[] }>(
        `${path(projectId)}/keywords?page_id=${encodeURIComponent(pageId)}`,
        { signal },
      ),
  });
}

/** Every change to the topical map refreshes its state afterwards. */
export function useTopicalAction(projectId: string, token: string | null) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (
      action:
        | { kind: 'build' }
        | { kind: 'upload'; file: File }
        | { kind: 'remove'; uploadId: string }
        | { kind: 'urls'; urls: string[] }
        | { kind: 'themes'; themes: TopicalTheme[] },
    ): Promise<unknown> => {
      switch (action.kind) {
        case 'build':
          return post(`${path(projectId)}/build`, {}, token);
        case 'upload':
          return post(
            `${path(projectId)}/upload`,
            { file_name: action.file.name, content_base64: await fileBase64(action.file) },
            token,
          );
        case 'remove':
          return post(`${path(projectId)}/remove`, { upload_id: action.uploadId }, token);
        case 'urls':
          return post(`${path(projectId)}/urls`, { urls: action.urls }, token);
        case 'themes':
          return post(`${path(projectId)}/themes`, { themes: action.themes }, token);
      }
    },
    onSuccess: () => void client.invalidateQueries({ queryKey: ['topical', projectId, 'state'] }),
  });
}
