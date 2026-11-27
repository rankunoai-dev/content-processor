import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Portfolio } from '../api/portfolio';
import { PortfolioPage } from '../routes/PortfolioPage';
import { mockApi } from './utils';

const PORTFOLIO: Portfolio = {
  built_at: '2026-11-26T09:00:00Z',
  urgent_gaps: 2,
  high_alerts: 1,
  projects: [
    {
      project_id: 'busy',
      name: 'Busy client',
      client_name: 'Busy Co',
      confidential: false,
      url_count: 300,
      last_scrape_status: 'finished',
      last_scrape_at: '2026-11-25T09:00:00Z',
      gaps_built_at: '2026-11-25T10:00:00Z',
      gaps: { open: 3, urgent: 2, accepted: 0, done: 1 },
      top_gaps: [{ title: 'Missing pricing page', priority: 90, action: 'Write it' }],
      alerts_checked_at: '2026-11-25T11:00:00Z',
      alerts: { high: 1, medium: 0, low: 1 },
      top_alerts: [{ title: 'Competitor cut prices', severity: 'high', website: 'rival.com' }],
    },
    {
      project_id: 'quiet',
      name: 'Quiet client',
      client_name: 'Quiet Co',
      confidential: true,
      url_count: 0,
      last_scrape_status: null,
      last_scrape_at: null,
      gaps_built_at: null,
      gaps: null,
      top_gaps: [],
      alerts_checked_at: null,
      alerts: null,
      top_alerts: [],
    },
  ],
};

function renderPage() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <PortfolioPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('Portfolio page', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('shows every project with its urgent gaps, alerts and most urgent gap', async () => {
    const calls = mockApi({ '/api/portfolio': () => PORTFOLIO });
    renderPage();
    expect(await screen.findByText('Busy client')).toBeTruthy();
    expect(screen.getByText('Quiet client')).toBeTruthy();
    expect(screen.getByText('Missing pricing page')).toBeTruthy();
    expect(screen.getByText('Confidential')).toBeTruthy();
    expect(screen.getByText('1 / 0 / 1')).toBeTruthy();
    expect(calls.some((u) => u.pathname === '/api/portfolio')).toBe(true);
  });
});
