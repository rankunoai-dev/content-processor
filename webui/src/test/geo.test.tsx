import { screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { GeoSetup, GeoSummary } from '../api/geo';
import type { Project } from '../api/projects';
import { renderApp } from './utils';

const project: Project = {
  project_id: 'p1',
  name: 'Life cover',
  owner_name: 'Gaurav',
  confidential: false,
  client_name: 'Example',
  created_at: '2026-11-01T09:00:00Z',
  updated_at: '2026-11-01T09:00:00Z',
  url_count: 3,
  sites: [
    { site_id: 's1', name: 'Example', role: 'client', main: true, domains: ['example.com'], note: '', tags: [], url_count: 3, last_run: null, namespace: 'n-s1' },
  ],
  last_run: null,
};

const setup: GeoSetup = {
  project_id: 'p1',
  brand_names: ['Example'],
  product_names: [],
  owned_domains: ['example.com'],
  market: '',
  languages: [],
  compliance: 'none',
  competitors: [],
  prompt_source: 'upload',
  platforms: ['ChatGPT Search', 'Google AI Overview'],
  focus_topics: [],
  stages: [],
  protected_paths: [],
  new_page_folders: [],
  content_types: ['faq_answers'],
  guidelines: '',
  approved_claims: [],
  never_claims: [],
  reviewer_name: '',
  reviewer_email: '',
  offsite: true,
  outlets_never: [],
  output: 'briefs',
  writer: 'context_pack',
  max_cost_usd: 10,
  draft_languages: [],
  holdout_share: 0.2,
  saved: false,
  updated_at: null,
  updated_by: '',
};

const summary: GeoSummary = {
  import_id: 'geo-20261201-100000-000',
  file_name: 'tracker.xlsx',
  created_at: '2026-12-01T10:00:00Z',
  layout: 'prompt tracker (Hong Kong layout)',
  prompts: 104,
  rows: 416,
  states: { 'Cited and mentioned': 69, 'Cited, not mentioned': 24, 'Mentioned, not cited': 65, 'Neither cited nor mentioned': 258 },
  rates: { citation_rate: 17.8, mention_rate: 26, share_of_voice: 31.5 },
  platforms: [{ platform: 'ChatGPT Search', rows: 104, citation_rate: 9, mention_rate: 14, share_of_voice: 20, states: { neither: 86 } }],
  suggestions: [{ domain: 'aia.com.hk', kind: 'other', kind_words: 'not labelled', citations: 237, rows: 120, in_setup: false }],
  warnings: [],
  setup_saved: false,
};

function serve(withReport: boolean) {
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL) => {
      const path = new URL(String(input), 'http://127.0.0.1').pathname;
      const found: Record<string, unknown> = {
        '/api/projects/p1': project,
        '/api/projects/p1/runs': [],
        '/api/queue': { running: [], waiting: [], ready: [], seconds_per_url: 5, email_sends: false, ready_hours: 4 },
        '/api/projects/p1/geo/setup': setup,
      };
      if (withReport) found['/api/projects/p1/geo'] = summary;
      const body = path in found ? found[path] : { detail: 'No prompt-tracker report has been added yet.' };
      return new Response(JSON.stringify(body), {
        status: path in found ? 200 : 404,
        headers: { 'Content-Type': 'application/json' },
      });
    }),
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('GEO tab', () => {
  it('shows the prefilled setup and asks for a tracker report', async () => {
    serve(false);
    renderApp('/projects/p1?tab=geo');
    expect(await screen.findByText('Prompt-tracker report', {}, { timeout: 20_000 })).toBeInTheDocument();
    expect(await screen.findByText('No tracker report yet.', {}, { timeout: 20_000 })).toBeInTheDocument();
    expect(screen.getByText(/prefilled from the project/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Upload a tracker report/ })).toBeDisabled();
  });

  it("shows the latest report's figures and the suggested sources", async () => {
    serve(true);
    renderApp('/projects/p1?tab=geo');
    expect(await screen.findByText(/tracker.xlsx, uploaded/, {}, { timeout: 20_000 })).toBeInTheDocument();
    expect(screen.getByText('aia.com.hk')).toBeInTheDocument();
    expect(screen.getByText('Neither cited nor mentioned')).toBeInTheDocument();
  });
});
