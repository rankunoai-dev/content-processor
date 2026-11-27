import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { LinkAudit } from '../api/links';
import { LinkAuditCard } from '../routes/LinkAuditCard';
import { mockApi } from './utils';

const AUDIT: LinkAudit = {
  website: 'example.com',
  built_at: '2026-11-26T09:00:00Z',
  pages_inventoried: 4,
  body_links: 3,
  orphans: ['https://www.example.com/about'],
  near_orphans: ['https://www.example.com/leaf'],
  no_outgoing: ['https://www.example.com/leaf'],
  top_by_pagerank: [
    {
      url: 'https://www.example.com/hub',
      title: 'Hub',
      indexable: true,
      body_links_in: 2,
      chrome_links_in: 0,
      body_links_out: 2,
      pagerank: 0.4,
    },
  ],
  scope: 'Built from the scraped pages only.',
};

function renderCard() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <LinkAuditCard projectId="p1" />
    </QueryClientProvider>,
  );
}

describe('Internal links card', () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it('shows the orphan and near-orphan pages from the scrape, with no search data', async () => {
    const calls = mockApi({ '/api/projects/p1/links': () => AUDIT });
    renderCard();
    expect(await screen.findByText('https://www.example.com/about')).toBeTruthy();
    expect(screen.getByText('https://www.example.com/leaf')).toBeTruthy();
    expect(screen.getByText('https://www.example.com/hub')).toBeTruthy();
    expect(calls.some((u) => u.pathname === '/api/projects/p1/links')).toBe(true);
  });
});
