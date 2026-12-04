import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Button, Progress, Select, Space, Tag } from 'antd';
import { describe, expect, it, vi } from 'vitest';
import { PageLink, StatusTag } from '../components/bits';
import { nestedSheet, readCell, sheetOf } from '../components/sheets';
import { mockApi, pagesResponse, renderApp, row } from './utils';

describe('reading cells as the text a person sees', () => {
  it('keeps tags apart, skips action buttons and reads controls', () => {
    expect(readCell([<Tag key="a">SEO</Tag>, <Tag key="b">Paid</Tag>]).text).toBe('SEO; Paid');
    expect(readCell(<Space><span>12 pages</span><Button>Open</Button></Space>).text).toBe('12 pages');
    expect(readCell(<Progress percent={41.6} format={(p) => `${Math.round(p ?? 0)}%`} />).text).toBe('42%');
    expect(readCell(<Select value="a" options={[{ value: 'a', label: 'Approved' }]} />).text).toBe('Approved');
    expect(readCell(<StatusTag badge="PARTIAL" />).text).not.toBe('');
  });

  it('makes numbers of numbers and gives a linked title its address', () => {
    const sheet = sheetOf(
      'Pages',
      [
        { title: 'Page', render: (_: never, r: { t: string }) => <PageLink run="r" pageKey="k" title={r.t} url="https://a.com/x" /> },
        { title: 'Searches', render: () => (5400).toLocaleString('en-US') },
        { title: 'Click rate', render: (_: never, r: { t: string }) => (r.t === 'One' ? '4.5%' : '-') },
        { title: '', render: () => <Button>View</Button> },
      ],
      [{ t: 'One' }, { t: 'Two' }],
    );
    expect(sheet.columns).toEqual(['Page', 'Page (address)', 'Searches', 'Click rate (%)']);
    expect(sheet.rows).toEqual([
      ['One', 'https://a.com/x', 5400, 4.5],
      ['Two', 'https://a.com/x', 5400, null],
    ]);
  });

  it('puts the tables inside opened rows in one sheet', () => {
    const sites = [{ n: 'GEP', k: [{ word: 'p2p' }] }, { n: 'Coupa', k: [{ word: 'p2p' }, { word: 'spend' }] }];
    const sheet = nestedSheet('Keywords', sites, { title: 'Website', of: (s) => s.n }, [{ title: 'Keyword', dataIndex: 'word' }], (s) => s.k);
    expect(sheet.rows).toEqual([['GEP', 'p2p'], ['Coupa', 'p2p'], ['Coupa', 'spend']]);
  });
});

it('downloads every page of the table, not only the visible one', async () => {
  const second = { ...row, page_key: 'two', title: 'Second page', url: 'https://example.com/two' };
  mockApi({
    '/api/runs': () => ({ exports_dir: '', runs: [] }),
    '/api/runs/r1/pages': (url) => ({
      ...pagesResponse,
      total: 2,
      items: url.searchParams.get('size') === '200' ? [row, second] : [row],
    }),
  });
  URL.createObjectURL = vi.fn(() => 'blob:x');
  URL.revokeObjectURL = vi.fn();
  renderApp('/runs/r1/pages');
  await userEvent.click(await screen.findByRole('button', { name: 'Download: Pages' }, { timeout: 10_000 }));
  await userEvent.click(await screen.findByText('Excel (.xlsx)'));
  const sent = await waitFor(() => {
    const call = vi.mocked(fetch).mock.calls.find(([u]) => String(u) === '/api/exports/view.xlsx');
    expect(call).toBeDefined();
    return JSON.parse(String(call?.[1]?.body)) as { tables: { rows: unknown[][] }[] };
  });
  expect(sent.tables[0]?.rows.map((r) => r[0])).toEqual(['Pricing plans', 'Second page']);

  await userEvent.click(screen.getByRole('button', { name: 'Download everything on this screen' }));
  await userEvent.click((await screen.findAllByText('PDF (.pdf)')).at(-1) as HTMLElement);
  await waitFor(() => expect(vi.mocked(fetch).mock.calls.some(([u]) => String(u) === '/api/exports/view.pdf')).toBe(true));
}, 30_000);
