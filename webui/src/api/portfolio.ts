/**
 * Portfolio: every project's urgent gaps, latest alerts and last scrape in one read-only
 * view (for directors). Reads only what each project already holds.
 */
import { useQuery } from '@tanstack/react-query';
import { moduleRequest } from './research';

export interface PortfolioGapCounts {
  open: number;
  urgent: number;
  accepted: number;
  done: number;
}

export interface PortfolioTopGap {
  title: string;
  priority: number;
  action: string;
}

export interface PortfolioAlertCounts {
  high: number;
  medium: number;
  low: number;
}

export interface PortfolioTopAlert {
  title: string;
  severity: string;
  website: string;
}

export interface PortfolioProject {
  project_id: string;
  name: string;
  client_name: string;
  confidential: boolean;
  url_count: number;
  last_scrape_status: string | null;
  last_scrape_at: string | null;
  gaps_built_at: string | null;
  gaps: PortfolioGapCounts | null;
  top_gaps: PortfolioTopGap[];
  alerts_checked_at: string | null;
  alerts: PortfolioAlertCounts | null;
  top_alerts: PortfolioTopAlert[];
}

export interface Portfolio {
  built_at: string;
  projects: PortfolioProject[];
  urgent_gaps: number;
  high_alerts: number;
}

export function usePortfolio() {
  return useQuery({
    queryKey: ['portfolio'],
    queryFn: () => moduleRequest<Portfolio>('/api/portfolio'),
    retry: false,
  });
}
