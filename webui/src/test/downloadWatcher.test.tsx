import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ThemeProvider } from '../App';
import { DownloadWatcher } from '../components/DownloadWatcher';
import { fileNameOf, isAppDownload } from '../components/downloadLinks';
import { VitalsCard } from '../routes/VitalsCard';
import { mockApi } from './utils';

afterEach(() => {
  vi.unstubAllGlobals();
});

function anchor(href: string, attrs: Record<string, string> = {}) {
  const a = document.createElement('a');
  a.href = href;
  for (const [k, v] of Object.entries(attrs)) a.setAttribute(k, v);
  return a;
}

describe('download links', () => {
  it('knows which links are the app’s downloads', () => {
    const origin = window.location.origin;
    expect(isAppDownload(anchor(`${origin}/api/projects/p1/exports/all.zip`), origin)).toBe(true);
    expect(isAppDownload(anchor(`${origin}/api/projects/p1/analytics/workbook`), origin)).toBe(true);
    expect(isAppDownload(anchor(`${origin}/api/runs/r1/files/x`, { download: '' }), origin)).toBe(true);
    expect(isAppDownload(anchor(`${origin}/api/projects/p1/research`), origin)).toBe(false);
    expect(isAppDownload(anchor('https://example.com/report.pdf'), origin)).toBe(false);
    expect(isAppDownload(anchor(`${origin}/api/x/report.pdf`, { target: '_blank' }), origin)).toBe(false);
  });

  it('takes the server’s file name', () => {
    expect(fileNameOf("attachment; filename*=UTF-8''Gaps%20report.xlsx", 'x')).toBe('Gaps report.xlsx');
    expect(fileNameOf('attachment; filename="themes.csv"', 'x')).toBe('themes.csv');
    expect(fileNameOf(null, 'fallback.zip')).toBe('fallback.zip');
  });

  it('shows the ETA while the server prepares the file, then saves it', async () => {
    let release: () => void = () => undefined;
    const gate = new Promise<void>((resolve) => {
      release = resolve;
    });
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes('/api/eta/download')) {
        return new Response(
          JSON.stringify({ kind: 'download:projects:exports:all.zip', units: 1, unit: 'downloads', seconds: 90, label: 'about 2 minutes', basis: 'measured', samples: 3 }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      await gate;
      return new Response('zipbytes', { status: 200, headers: { 'Content-Disposition': 'attachment; filename="Project.zip"', 'Content-Length': '8' } });
    });
    vi.stubGlobal('fetch', fetchMock);
    const created = vi.fn(() => 'blob:x');
    vi.stubGlobal('URL', Object.assign(URL, { createObjectURL: created, revokeObjectURL: vi.fn() }));
    const client = new QueryClient();
    render(
      <QueryClientProvider client={client}>
        <ThemeProvider>
          <DownloadWatcher />
          <a href="/api/projects/p1/exports/all.zip">Everything</a>
        </ThemeProvider>
      </QueryClientProvider>,
    );
    fireEvent.click(screen.getByText('Everything'));
    expect(await screen.findByText(/preparing the file/)).toBeTruthy();
    expect((await screen.findByRole('status')).textContent).toContain('left');
    release();
    expect(await screen.findByText(/Saved Project.zip/)).toBeTruthy();
    expect(created).toHaveBeenCalled();
  });
});

describe('Core Web Vitals card', () => {
  it('says how to switch it on and shows the latest run with ratings', async () => {
    mockApi({
      '/api/vitals/status': () => ({ enabled: false, api_key_set: false, max_urls: 25, refusal: 'no PageSpeed Insights key is set (PAGESPEED_API_KEY)' }),
      '/api/projects/p1/vitals': () => ({
        run_id: 'r1',
        website: 'example.com',
        strategy: 'mobile',
        built_at: '2026-12-01T09:00:00Z',
        source: 'standin',
        requested: 1,
        notes: [],
        pages: [
          {
            url: 'https://www.example.com/',
            strategy: 'mobile',
            field: { lcp_ms: 3100, inp_ms: 180, cls: 0.02, scope: 'page' },
            lab: { performance_score: 71, lcp_ms: 3500, cls: 0.03, tbt_ms: 200, total_bytes: 1, image_savings_bytes: null, viewport_ok: true },
            ratings: { lcp_ms: 'needs_improvement', inp_ms: 'good', cls: 'good' },
            rated_from: { lcp_ms: 'field', inp_ms: 'field', cls: 'field' },
            error: null,
          },
        ],
      }),
    });
    const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={client}>
        <ThemeProvider>
          <VitalsCard projectId="p1" token={null} />
        </ThemeProvider>
      </QueryClientProvider>,
    );
    expect(await screen.findByText(/no PageSpeed Insights key/)).toBeTruthy();
    expect(await screen.findByText('3.1 s')).toBeTruthy();
    expect(screen.getByText('180 ms')).toBeTruthy();
    expect(screen.getByText('Stand-in data')).toBeTruthy();
    expect(screen.getByRole('button', { name: /Measure now/ })).toHaveProperty('disabled', true);
  });
});
