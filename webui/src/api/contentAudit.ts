/**
 * Content Auditor: audit pages against the RankUno content rulebook or a brand guide.
 * Pages come from stored scrapes (a project's pages, or a list of addresses); addresses
 * without a stored copy are listed and can be sent to scraping.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { moduleRequest } from './research';

export interface RepoSite {
  site_id: string;
  name: string;
  role: 'client' | 'competitor';
  domains: string[];
  run_id: string | null;
  scraped_at: string | null;
  pages: number;
}

export interface RepoProject {
  project_id: string;
  name: string;
  client_name: string;
  pages: number;
  sites: RepoSite[];
}

export interface AuditProfile {
  profile_id: string;
  name: string;
  kind: 'default' | 'bundled' | 'imported';
  description: string;
  client_layer: string | null;
  source_file: string | null;
  rules_added: number;
  overrides: number;
  disables: number;
  active_rules: number;
  /** all: for any project (one may be the house default); project: one project's own. */
  scope: 'all' | 'project';
  project_id: string | null;
  /** The guideline every audit starts from. */
  house: boolean;
}

export interface GuideCandidate {
  index: number;
  text: string;
  status: string;
  check_status?: string | null;
  check_note?: string;
  accepted: boolean;
  blocked: boolean;
  severity: string;
  modules: string[];
  where?: string | null;
  note?: string;
}

export interface GuideImport {
  import_id: string;
  profile_name: string;
  filename: string;
  status: 'draft' | 'confirmed';
  profile_id: string | null;
  scope: 'all' | 'project';
  project_id: string | null;
  stats: Record<string, unknown>;
  candidates: GuideCandidate[];
}

export interface AuditTarget {
  project_id: string | null;
  site_ids: string[];
  urls: string[];
}

export interface AuditRequest {
  profile_id: string;
  target: AuditTarget;
  primary_keyword: string | null;
  secondary_keywords: string[];
  page_type: 'product' | 'blog' | 'landing' | 'other';
  check_links: boolean;
  label: string;
}

export interface MissingUrl {
  url: string;
  reason: string;
  project_id: string | null;
  site_id: string | null;
}

export interface Finding {
  rule_id: string;
  passed: boolean;
  severity: string;
  module: string;
  message: string;
  evidence?: string | null;
}

export interface Recommendation {
  id?: string;
  change_required: string;
  format?: string;
  rationale?: string;
  anchor?: string | null;
  rule_ids: string[];
  needs_client_input?: boolean;
}

export interface AuditPage {
  url: string;
  project_id: string;
  site_id: string;
  website: string;
  role: string;
  title: string | null;
  words: number;
  passed: number;
  failed: number;
  blockers: number;
  major: number;
  minor: number;
  recommendations: number;
  findings: Finding[];
  recs: Recommendation[];
  error: string | null;
}

export interface SideBySide {
  project_id: string;
  site_id: string;
  website: string;
  role: string;
  pages: number;
  errors: number;
  failed: number;
  blockers: number;
  major: number;
  minor: number;
  recommendations: number;
  pass_rate: Record<string, number>;
}

export interface AuditRun {
  audit_id: string;
  created_at: string;
  finished_at: string | null;
  started_by: string;
  label: string;
  request: AuditRequest;
  profile_name: string;
  status: 'queued' | 'running' | 'finished' | 'failed';
  message: string;
  pages_total: number;
  pages_done: number;
  missing: MissingUrl[];
  /** The guidelines applied: the chosen one, then each project's own. */
  guides: string[];
  truncated: number;
  pages: AuditPage[];
  top_rules: { rule_id: string; module: string; severity: string; failed_pages: number; message: string }[];
  side_by_side?: SideBySide[];
}

export interface CheckResult {
  found: number;
  limit: number;
  websites: string[];
  missing: MissingUrl[];
}

export type AuditFormat = 'xlsx' | 'csv' | 'docx' | 'pdf' | 'json';

const BASE = '/api/content-audit';
const post = <T>(path: string, body: unknown, token?: string | null) =>
  moduleRequest<T>(`${BASE}${path}`, { method: 'POST', body: JSON.stringify(body) }, token);

export const contentAuditApi = {
  catalog: (signal?: AbortSignal) =>
    moduleRequest<{ projects: RepoProject[] }>(`${BASE}/catalog`, { signal }).then((r) => r.projects),
  profiles: (signal?: AbortSignal) => moduleRequest<AuditProfile[]>(`${BASE}/profiles`, { signal }),
  readGuide: (
    profileName: string,
    fileName: string,
    contentBase64: string,
    scope: 'all' | 'project',
    projectId: string | null,
  ) =>
    post<GuideImport>('/guides', {
      profile_name: profileName,
      file_name: fileName,
      content_base64: contentBase64,
      scope,
      project_id: projectId,
    }),
  confirmGuide: (importId: string, accepted: number[], makeHouse: boolean) =>
    post<AuditProfile>(`/guides/${encodeURIComponent(importId)}/confirm`, { accepted, make_house: makeHouse }),
  setHouse: (profileId: string) => post<AuditProfile[]>(`/profiles/${encodeURIComponent(profileId)}/house`, {}),
  deleteProfile: (profileId: string) => post<{ deleted: string }>(`/profiles/${encodeURIComponent(profileId)}/delete`, {}),
  check: (target: AuditTarget) => post<CheckResult>('/check', target),
  start: (request: AuditRequest) => post<AuditRun>('/audits', request),
  audits: (signal?: AbortSignal) => moduleRequest<AuditRun[]>(`${BASE}/audits`, { signal }),
  audit: (auditId: string, signal?: AbortSignal) =>
    moduleRequest<AuditRun>(`${BASE}/audits/${encodeURIComponent(auditId)}`, { signal }),
  downloadUrl: (auditId: string, format: AuditFormat) =>
    `${BASE}/audits/${encodeURIComponent(auditId)}/download.${format}`,
  scrapeMissing: (auditId: string, token: string | null) =>
    post<{ queued: { project_id: string; site_id: string; run_id: string | null; urls: number; note?: string }[]; unplaced: string[] }>(
      `/audits/${encodeURIComponent(auditId)}/scrape-missing`,
      {},
      token,
    ),
};

export const contentAuditKeys = {
  catalog: ['content-audit', 'catalog'] as const,
  profiles: ['content-audit', 'profiles'] as const,
  audits: ['content-audit', 'audits'] as const,
  audit: (id: string) => ['content-audit', 'audit', id] as const,
};

export function useAuditCatalog() {
  return useQuery({ queryKey: contentAuditKeys.catalog, queryFn: ({ signal }) => contentAuditApi.catalog(signal) });
}

export function useAuditProfiles() {
  return useQuery({ queryKey: contentAuditKeys.profiles, queryFn: ({ signal }) => contentAuditApi.profiles(signal) });
}

export function useAudits() {
  return useQuery({
    queryKey: contentAuditKeys.audits,
    queryFn: ({ signal }) => contentAuditApi.audits(signal),
    refetchInterval: (q) => (q.state.data?.some((a) => a.status === 'queued' || a.status === 'running') ? 3000 : false),
  });
}

export function useAudit(auditId: string | null) {
  return useQuery({
    queryKey: contentAuditKeys.audit(auditId ?? ''),
    queryFn: ({ signal }) => contentAuditApi.audit(auditId ?? '', signal),
    enabled: auditId !== null,
    refetchInterval: (q) => (q.state.data && ['queued', 'running'].includes(q.state.data.status) ? 2000 : false),
  });
}

export function useStartAudit() {
  const client = useQueryClient();
  return useMutation({
    mutationFn: (request: AuditRequest) => contentAuditApi.start(request),
    onSettled: () => client.invalidateQueries({ queryKey: contentAuditKeys.audits }),
  });
}
