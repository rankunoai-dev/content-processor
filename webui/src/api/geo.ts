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
  country: string;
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

export interface GeoBuildStatus {
  state: 'idle' | 'running' | 'done' | 'failed';
  import_id: string;
  started_at: string | null;
  finished_at: string | null;
  step: string;
  message: string;
  eta_seconds: number | null;
}

export interface GeoAction {
  action_id: string;
  type: 'fix' | 'ranking' | 'update' | 'create' | 'offsite' | 'defend';
  title: string;
  target_url: string;
  topic: string;
  prompts: string[];
  platforms: string[];
  rows: number;
  causes: string[];
  details: string[];
  competitor_urls: string[];
  priority: number;
  factors: Record<string, number>;
}

export interface GeoActions {
  import_id: string;
  built_at: string;
  seconds: number;
  actions: GeoAction[];
  types: Record<string, number>;
  briefs: { action_id: string; file: string; words: number; draft_run: string }[];
  notes: string[];
  blocked_crawlers: { domain: string; bot: string; used_by: string; effect: string }[];
  broken_addresses: { url: string; status: number | null; citations: number }[];
  held_back: number;
}

export interface GeoDraft {
  action: string;
  brief: string;
  run: string;
  status: string;
  backend?: string;
  must_fix?: number;
  flags: { severity: string; rule: string; excerpt: string }[];
}

export interface GeoCapture {
  estimate: { prompts: number; platforms: string[]; runs: number; answers: number; worst_case_usd: number; refused: string };
  status: { state: string; done: number; total: number; spent_usd: number; message: string; started_at: string | null; eta_seconds: number | null };
}

const post = <T,>(url: string, body: unknown, token: string | null) =>
  moduleRequest<T>(url, { method: 'POST', body: JSON.stringify(body) }, token);

export const geoPlanApi = {
  build: (projectId: string, signal?: AbortSignal) => moduleRequest<GeoBuildStatus>(`${path(projectId)}/build`, { signal }),
  startBuild: (projectId: string, token: string | null) => post<GeoBuildStatus>(`${path(projectId)}/build`, {}, token),
  actions: (projectId: string, signal?: AbortSignal) =>
    orNull(moduleRequest<GeoActions>(`${path(projectId)}/actions`, { signal }), 'Build the full report first'),
  brief: (projectId: string, actionId: string) =>
    moduleRequest<{ action: string; markdown: string }>(`${path(projectId)}/briefs/${encodeURIComponent(actionId)}`),
  drafts: (projectId: string, signal?: AbortSignal) => moduleRequest<{ drafts: GeoDraft[] }>(`${path(projectId)}/drafts`, { signal }),
  startDrafts: (projectId: string, actionIds: string[], backend: 'pack' | 'claude', token: string | null) =>
    post<{ started: { action: string; run: string; status: string }[] }>(`${path(projectId)}/drafts`, { action_ids: actionIds, backend }, token),
  media: async (projectId: string, file: File, token: string | null) =>
    post<{ outlets: number; mentioning: number }>(
      `${path(projectId)}/media`,
      { file_name: file.name, content_base64: await fileBase64(file) },
      token,
    ),
  capture: (projectId: string, signal?: AbortSignal) => moduleRequest<GeoCapture>(`${path(projectId)}/capture`, { signal }),
  startCapture: (projectId: string, token: string | null) => post<GeoCapture['status']>(`${path(projectId)}/capture`, {}, token),
};

export const geoPlanKeys = {
  build: (projectId: string) => ['geo', projectId, 'build'] as const,
  actions: (projectId: string) => ['geo', projectId, 'actions'] as const,
  drafts: (projectId: string) => ['geo', projectId, 'drafts'] as const,
  capture: (projectId: string) => ['geo', projectId, 'capture'] as const,
};

export function useGeoBuild(projectId: string) {
  return useQuery({
    queryKey: geoPlanKeys.build(projectId),
    queryFn: ({ signal }) => geoPlanApi.build(projectId, signal),
    refetchInterval: (q) => (q.state.data?.state === 'running' ? 2000 : false),
  });
}

export function useGeoActions(projectId: string, builtAt: string | null | undefined) {
  return useQuery({
    queryKey: [...geoPlanKeys.actions(projectId), builtAt ?? ''],
    queryFn: ({ signal }) => geoPlanApi.actions(projectId, signal),
  });
}

export function useGeoDrafts(projectId: string) {
  return useQuery({
    queryKey: geoPlanKeys.drafts(projectId),
    queryFn: ({ signal }) => geoPlanApi.drafts(projectId, signal),
    refetchInterval: (q) => (q.state.data?.drafts.some((d) => d.status === 'queued' || d.status === 'running') ? 3000 : false),
  });
}

export function useGeoCapture(projectId: string) {
  return useQuery({
    queryKey: geoPlanKeys.capture(projectId),
    queryFn: ({ signal }) => geoPlanApi.capture(projectId, signal),
    refetchInterval: (q) => (q.state.data?.status.state === 'running' ? 3000 : false),
  });
}

export function useStartGeoBuild(projectId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (token: string | null) => geoPlanApi.startBuild(projectId, token),
    onSuccess: (status) => client.setQueryData(geoPlanKeys.build(projectId), status),
  });
}

export function useStartDrafts(projectId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: ({ ids, backend, token }: { ids: string[]; backend: 'pack' | 'claude'; token: string | null }) =>
      geoPlanApi.startDrafts(projectId, ids, backend, token),
    onSettled: () => client.invalidateQueries({ queryKey: geoPlanKeys.drafts(projectId) }),
  });
}

export function useMediaUpload(projectId: string) {
  return useMutation({
    mutationFn: ({ file, token }: { file: File; token: string | null }) => geoPlanApi.media(projectId, file, token),
  });
}

export function useStartCapture(projectId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (token: string | null) => geoPlanApi.startCapture(projectId, token),
    onSettled: () => client.invalidateQueries({ queryKey: geoPlanKeys.capture(projectId) }),
  });
}
