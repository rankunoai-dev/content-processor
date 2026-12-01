/**
 * GEO content module (RFC 0008): the setup form and prompt-tracker reports read against
 * the client's own site.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { fileBase64, moduleRequest, orNull } from './research';

export const GEO_PLATFORMS = [
  'ChatGPT Search',
  'Google AI Overview',
  'Google AI Mode',
  'Copilot',
  'Perplexity',
  'Gemini',
  'Claude',
] as const;

export type CompetitorKind = 'competitor' | 'aggregator' | 'publisher' | 'regulator' | 'ignore';

export interface GeoCompetitor {
  name: string;
  domains: string[];
  aliases: string[];
  kind: CompetitorKind;
  read: 'track' | 'live_read' | 'focused_scan';
}

export interface GeoSetup {
  project_id: string;
  brand_names: string[];
  product_names: string[];
  owned_domains: string[];
  market: string;
  languages: string[];
  compliance: 'none' | 'us_life_insurance' | 'us_annuities_broker_dealer' | 'hk_insurance' | 'canada_insurance' | 'other';
  competitors: GeoCompetitor[];
  prompt_source: 'upload' | 'capture' | 'both';
  platforms: string[];
  focus_topics: string[];
  stages: string[];
  protected_paths: string[];
  new_page_folders: string[];
  content_types: string[];
  guidelines: string;
  approved_claims: string[];
  never_claims: string[];
  reviewer_name: string;
  reviewer_email: string;
  offsite: boolean;
  outlets_never: string[];
  output: 'diagnosis' | 'briefs' | 'drafts';
  writer: 'context_pack' | 'claude';
  max_cost_usd: number;
  draft_languages: string[];
  holdout_share: number;
  saved: boolean;
  updated_at: string | null;
  updated_by: string;
}

export interface GeoSuggestion {
  domain: string;
  kind: string;
  kind_words: string;
  citations: number;
  rows: number;
  in_setup: boolean;
}

export interface GeoPlatformRow {
  platform: string;
  rows: number;
  citation_rate: number;
  mention_rate: number;
  share_of_voice: number;
  states: Record<string, number>;
}

export interface GeoSummary {
  import_id: string;
  file_name: string;
  created_at: string;
  layout: string;
  prompts: number;
  rows: number;
  states: Record<string, number>;
  rates: { citation_rate: number; mention_rate: number; share_of_voice: number };
  platforms: GeoPlatformRow[];
  suggestions: GeoSuggestion[];
  warnings: string[];
  setup_saved: boolean;
}

const enc = encodeURIComponent;
const path = (projectId: string) => `/api/projects/${enc(projectId)}/geo`;

export const geoApi = {
  setup: (projectId: string, signal?: AbortSignal) => moduleRequest<GeoSetup>(`${path(projectId)}/setup`, { signal }),
  saveSetup: (projectId: string, body: GeoSetup, token: string | null) =>
    moduleRequest<GeoSetup>(`${path(projectId)}/setup`, { method: 'POST', body: JSON.stringify(body) }, token),
  summary: (projectId: string, signal?: AbortSignal) =>
    orNull(moduleRequest<GeoSummary>(path(projectId), { signal }), 'No prompt-tracker report'),
  importFile: async (projectId: string, file: File, token: string | null) =>
    moduleRequest<GeoSummary>(
      `${path(projectId)}/import`,
      { method: 'POST', body: JSON.stringify({ file_name: file.name, content_base64: await fileBase64(file) }) },
      token,
    ),
  rebuild: (projectId: string, token: string | null) =>
    moduleRequest<GeoSummary>(`${path(projectId)}/rebuild`, { method: 'POST', body: '{}' }, token),
  workbookUrl: (projectId: string) => `${path(projectId)}/workbook`,
};

export const geoKeys = {
  setup: (projectId: string) => ['geo', projectId, 'setup'] as const,
  summary: (projectId: string) => ['geo', projectId, 'summary'] as const,
};

export function useGeoSetup(projectId: string) {
  return useQuery({ queryKey: geoKeys.setup(projectId), queryFn: ({ signal }) => geoApi.setup(projectId, signal) });
}

export function useGeoSummary(projectId: string) {
  return useQuery({ queryKey: geoKeys.summary(projectId), queryFn: ({ signal }) => geoApi.summary(projectId, signal) });
}

export function useSaveGeoSetup(projectId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ setup, token }: { setup: GeoSetup; token: string | null }) => geoApi.saveSetup(projectId, setup, token),
    onSuccess: async (saved) => {
      client.setQueryData(geoKeys.setup(projectId), saved);
      await client.invalidateQueries({ queryKey: geoKeys.summary(projectId) });
    },
  });
}

export function useImportTracker(projectId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ file, token }: { file: File; token: string | null }) => geoApi.importFile(projectId, file, token),
    onSuccess: (summary) => client.setQueryData(geoKeys.summary(projectId), summary),
  });
}

export function useRebuildGeo(projectId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (token: string | null) => geoApi.rebuild(projectId, token),
    onSuccess: (summary) => client.setQueryData(geoKeys.summary(projectId), summary),
  });
}
