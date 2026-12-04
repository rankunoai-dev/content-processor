import { screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Project } from '../api/projects';
import type { TopicalMapData, TopicalState } from '../api/topical';
import { renderApp } from './utils';

const project: Project = {
  project_id: 'p1',
  name: 'GEP',
  owner_name: 'Gaurav',
  confidential: false,
  client_name: 'GEP',
  created_at: '2026-11-01T09:00:00Z',
  updated_at: '2026-11-01T09:00:00Z',
  url_count: 3,
  sites: [
    { site_id: 's1', name: 'GEP', role: 'client', main: true, domains: ['gep.com'], note: '', tags: [], url_count: 3, last_run: null, namespace: 'n-s1' },
  ],
  last_run: null,
};

const themes = [{ theme_id: 't1', name: 'Spend analysis', description: 'Seeing what is bought', fit: 'High' as const, suite: 'Source-to-Pay' }];
const state: TopicalState = {
  themes: { themes, approved: false, source: 'suggested by Claude' },
  uploads: [],
  sources: [
    { key: 'semrush', name: 'Semrush', state: 'ready', detail: '9,000 units can be used now', keywords: 0, gives: '' },
    { key: 'gsc', name: 'Search Console', state: 'missing', detail: 'pull it', keywords: 0, gives: 'real positions' },
  ],
  added_urls: 0,
  status: { state: 'done', step: 'done', message: '', started_at: null, finished_at: '2026-12-03T10:00:00Z', eta_seconds: null },
};
const map: TopicalMapData = {
  map_id: 'map-20261203-100000-000',
  built_at: '2026-12-03T10:00:00Z',
  themes: { themes, approved: false },
  sources: [],
  stats: {},
  coverage: [
    {
      suite: 'Source-to-Pay', theme_id: 't1', theme: 'Spend analysis', subtheme: 'Spend cubes', client_main: 0, client_articles: 0,
      rivals: { Ivalua: [2, 1] }, demand: 400, status: 'Missing', why: 'w', proof: { Ivalua: 'https://ivalua.com/cube' },
    },
  ],
  pages: [
    {
      page_id: 'p1', theme_id: 't1', theme: 'Spend analysis', name: 'Spend analysis software', page_type: 'Product page',
      fit: 'High', action: 'Improve', url: 'https://gep.com/spend', demand: 3000, difficulty: null, client_position: 12,
      competitor: 'Coupa', competitor_position: 2, extra_visits: 120, priority: 90, phase: 'Do first', why: 'x', notes: [],
    },
  ],
};

afterEach(() => vi.unstubAllGlobals());

describe('Topical map', () => {
  it('shows the sources, the themes to approve and the plan', async () => {
    const found: Record<string, unknown> = {
      '/api/projects/p1': project,
      '/api/projects/p1/runs': [],
      '/api/queue': { running: [], waiting: [], ready: [], seconds_per_url: 5, email_sends: false, ready_hours: 4 },
      '/api/projects/p1/topical/state': state,
      '/api/projects/p1/topical/map': map,
    };
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL) => {
        const path = new URL(String(input), 'http://127.0.0.1').pathname;
        return new Response(JSON.stringify(found[path] ?? { detail: 'missing' }), {
          status: path in found ? 200 : 404,
          headers: { 'Content-Type': 'application/json' },
        });
      }),
    );
    renderApp('/projects/p1?tab=themes');
    const page = await screen.findByText('Spend analysis software', {}, { timeout: 20_000 });
    expect(page.closest('a')).toHaveAttribute('href', 'https://gep.com/spend');
    expect(screen.getByText('Coupa 2')).toBeInTheDocument();
    expect(screen.getByText('Suggested, not approved yet')).toBeInTheDocument();
    expect(screen.getByText('Ivalua 3')).toHaveAttribute('href', 'https://ivalua.com/cube');
    expect(screen.getByText('real positions')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Build the topical map/ })).toBeDisabled();
  }, 30_000);
});
