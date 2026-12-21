import { fireEvent, screen, waitFor } from '@testing-library/react';
import userEvent, { PointerEventsCheckLevel } from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { AuditProfile, AuditRun, RepoProject } from '../api/contentAudit';
import { renderApp } from './utils';

const profiles: AuditProfile[] = [
  {
    profile_id: 'default',
    name: 'Default rulebook',
    kind: 'default',
    description: 'The RankUno content rulebook.',
    client_layer: null,
    source_file: null,
    rules_added: 0,
    overrides: 0,
    disables: 0,
    active_rules: 68,
    scope: 'all',
    project_id: null,
    house: true,
  },
];

const repo: RepoProject[] = [
  {
    project_id: 'jh',
    name: 'John Hancock',
    client_name: 'John Hancock',
    pages: 670,
    sites: [
      {
        site_id: 'jh-site',
        name: 'John Hancock',
        role: 'client',
        domains: ['johnhancock.com'],
        run_id: 'r1',
        scraped_at: '2026-11-30T10:00:00Z',
        pages: 670,
      },
    ],
  },
];

const audit: AuditRun = {
  audit_id: 'aud-1',
  created_at: '2026-12-01T10:00:00Z',
  finished_at: '2026-12-01T10:05:00Z',
  started_by: 'Gaurav',
  label: 'John Hancock',
  request: {
    profile_id: 'default',
    target: { project_id: 'jh', site_ids: [], urls: [] },
    primary_keyword: null,
    secondary_keywords: [],
    page_type: 'other',
    check_links: false,
    label: 'John Hancock',
  },
  profile_name: 'Default rulebook',
  status: 'finished',
  message: '1 page(s) audited; 1 address(es) need scraping.',
  pages_total: 1,
  pages_done: 1,
  guides: ['Default rulebook'],
  missing: [{ url: 'https://www.johnhancock.com/term', reason: 'not scraped in this project yet', project_id: 'jh', site_id: 'jh-site' }],
  truncated: 0,
  pages: [
    {
      url: 'https://www.johnhancock.com/a',
      project_id: 'jh',
      site_id: 'jh-site',
      website: 'johnhancock.com',
      role: 'client',
      title: 'Page A',
      words: 400,
      passed: 3,
      failed: 2,
      blockers: 0,
      major: 2,
      minor: 0,
      recommendations: 1,
      findings: [{ rule_id: 'META-006', passed: false, severity: 'major', module: 'M3', message: 'No meta description.' }],
      recs: [{ change_required: 'Write a meta description.', rule_ids: ['META-006'] }],
      error: null,
    },
  ],
  top_rules: [{ rule_id: 'META-006', module: 'M3', severity: 'major', failed_pages: 1, message: 'No meta description.' }],
  side_by_side: [
    {
      project_id: 'jh',
      site_id: 'jh-site',
      website: 'johnhancock.com',
      role: 'client',
      pages: 1,
      errors: 0,
      failed: 2,
      blockers: 0,
      major: 2,
      minor: 0,
      recommendations: 1,
      pass_rate: { 'META-006': 0 },
    },
  ],
};

function serve() {
  const calls: { path: string; body: unknown }[] = [];
  vi.stubGlobal(
    'fetch',
    vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const path = new URL(String(input), 'http://127.0.0.1').pathname;
      calls.push({ path, body: init?.body ? JSON.parse(String(init.body)) : null });
      const routes: Record<string, unknown> = {
        '/api/content-audit/profiles': profiles,
        '/api/content-audit/catalog': { projects: repo },
        '/api/content-audit/audits': [{ ...audit, pages: [] }],
        '/api/content-audit/audits/aud-1': audit,
        '/api/content-audit/check': {
          found: 1,
          limit: 500,
          websites: ['johnhancock.com'],
          missing: audit.missing,
        },
      };
      const body = path in routes ? routes[path] : { detail: 'Not here.' };
      return new Response(JSON.stringify(body), {
        status: path in routes ? 200 : 404,
        headers: { 'Content-Type': 'application/json' },
      });
    }),
  );
  return calls;
}

afterEach(() => vi.unstubAllGlobals());

describe('content auditor', () => {
  it('lists the profiles and scraped clients, checks addresses and shows what needs scraping', async () => {
    const calls = serve();
    renderApp('/content-audit');
    expect(await screen.findByText('New audit', {}, { timeout: 15_000 })).toBeInTheDocument();
    expect(await screen.findByText('Default rulebook · 68 rules', {}, { timeout: 15_000 })).toBeInTheDocument();
    // guideline management is not on the main screen any more
    expect(screen.queryByText('Upload a brand guideline (PDF, Word, text or Markdown)')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('radio', { name: 'A list of addresses' }));
    fireEvent.change(screen.getByLabelText('Addresses'), {
      target: { value: 'https://www.johnhancock.com/a\nhttps://www.johnhancock.com/term' },
    });
    fireEvent.click(screen.getByRole('button', { name: /Check the addresses/ }));
    expect(await screen.findByText(/1 address not scraped yet/, {}, { timeout: 15_000 })).toBeInTheDocument();
    const check = calls.find((c) => c.path === '/api/content-audit/check');
    expect(check?.body).toEqual({
      project_id: null,
      site_ids: [],
      urls: ['https://www.johnhancock.com/a', 'https://www.johnhancock.com/term'],
    });
  });

  it('never narrows a project audit with addresses the analyst cannot see', async () => {
    serve();
    renderApp('/content-audit');
    expect(await screen.findByText('New audit', {}, { timeout: 15_000 })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('radio', { name: 'A list of addresses' }));
    fireEvent.change(screen.getByLabelText('Addresses'), { target: { value: 'https://www.johnhancock.com/a' } });
    fireEvent.click(screen.getByRole('radio', { name: 'A scraped project' }));
    // switching mode clears the list, so it cannot narrow the project audit unseen
    fireEvent.click(screen.getByText(/More options/));
    expect(await screen.findByLabelText('Addresses', {}, { timeout: 15_000 })).toHaveValue('');
    expect(screen.queryByText(/will be audited, not every page/)).not.toBeInTheDocument();
    // addresses typed in project mode are announced next to Start
    fireEvent.change(screen.getByLabelText('Addresses'), {
      target: { value: 'https://www.johnhancock.com/a\nhttps://www.johnhancock.com/b' },
    });
    expect(screen.getByText('Only the 2 addresses under More options will be audited, not every page.')).toBeInTheDocument();
  });

  it('opens an audit with its websites side by side, failing rules and pages', async () => {
    serve();
    renderApp('/content-audit');
    const user = userEvent.setup({ pointerEventsCheck: PointerEventsCheckLevel.Never });
    const open = await screen.findByRole('button', { name: 'Open' }, { timeout: 15_000 });
    await user.click(open);
    expect(await screen.findByText('Side by side', {}, { timeout: 15_000 })).toBeInTheDocument();
    expect(screen.getByText('META-006 passed')).toBeInTheDocument();
    expect(screen.getByText('Page A')).toBeInTheDocument();
    expect(screen.getByText('https://www.johnhancock.com/term')).toBeInTheDocument();
    await waitFor(() => expect(screen.getByRole('button', { name: /scrape them/ })).toBeInTheDocument());
  });

  it('shows the default guideline for all projects and resets it to the rulebook', async () => {
    const posts: string[] = [];
    const withHouse: AuditProfile[] = [
      { ...profiles[0]!, house: false },
      {
        ...profiles[0]!,
        profile_id: 'rankuno-fundamental',
        name: 'RankUno Fundamental',
        kind: 'imported',
        client_layer: 'rankuno-fundamental',
        active_rules: 90,
        house: true,
      },
      { ...profiles[0]!, profile_id: 'jh-own', name: 'JH own', kind: 'imported', scope: 'project', project_id: 'jh', house: false },
    ];
    vi.stubGlobal(
      'fetch',
      vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
        const path = new URL(String(input), 'http://127.0.0.1').pathname;
        if (init?.method === 'POST') posts.push(path);
        const routes: Record<string, unknown> = {
          '/api/content-audit/profiles': withHouse,
          '/api/content-audit/profiles/default/house': withHouse,
          '/api/content-audit/catalog': { projects: repo },
          '/api/content-audit/audits': [],
        };
        const body = path in routes ? routes[path] : { detail: 'Not here.' };
        return new Response(JSON.stringify(body), {
          status: path in routes ? 200 : 404,
          headers: { 'Content-Type': 'application/json' },
        });
      }),
    );
    renderApp('/content-audit');
    expect(await screen.findByText('RankUno Fundamental · 90 rules', {}, { timeout: 15_000 })).toBeInTheDocument();
    // a project's own guideline is named once that project is chosen; in list mode a note says
    // each address's project guideline applies, as the server does
    const user = userEvent.setup({ pointerEventsCheck: PointerEventsCheckLevel.Never });
    await user.click(screen.getByRole('combobox', { name: /Choose a project/ }));
    await user.click(await screen.findByTitle(/John Hancock \(John Hancock\)/, {}, { timeout: 15_000 }));
    expect(await screen.findByText(/90 rules \+ JH own/, {}, { timeout: 15_000 })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('radio', { name: 'A list of addresses' }));
    expect(screen.queryByText(/\+ JH own/)).not.toBeInTheDocument();
    expect(screen.getByText(/own guideline of each address’s project/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Manage guidelines/ }));
    expect(
      await screen.findByText('RankUno Fundamental · 90 rules · default for all projects', {}, { timeout: 15_000 }),
    ).toBeInTheDocument();
    expect(screen.getByText(/Project guidelines \(applied by themselves\): JH own \(John Hancock\)/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Reset the default to the RankUno rulebook' }));
    await waitFor(() => expect(posts).toContain('/api/content-audit/profiles/default/house'));
  });
});
