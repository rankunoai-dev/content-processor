/**
 * Internal link audit: orphan pages, near-orphans, pages with no outgoing body links and
 * the pages with the most internal authority, read from the client website's scrape.
 * Needs no search data.
 */
import { useQuery } from '@tanstack/react-query';
import { moduleRequest } from './research';

export interface LinkAuditRow {
  url: string;
  title: string | null;
  indexable: boolean;
  body_links_in: number;
  chrome_links_in: number;
  body_links_out: number;
  pagerank: number;
}

export interface LinkAudit {
  website: string;
  built_at: string;
  pages_inventoried: number;
  body_links: number;
  orphans: string[];
  near_orphans: string[];
  no_outgoing: string[];
  top_by_pagerank: LinkAuditRow[];
  scope: string;
}

export function useLinkAudit(projectId: string, enabled: boolean) {
  return useQuery({
    queryKey: ['links', projectId],
    queryFn: () => moduleRequest<LinkAudit>(`/api/projects/${encodeURIComponent(projectId)}/links`),
    enabled,
    retry: false,
  });
}
