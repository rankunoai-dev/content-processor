import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ActionEta, Countdown, EtaLine } from '../components/Eta';

function wrap(node: React.ReactNode) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={client}>{node}</QueryClientProvider>);
}

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe('ETAs on screen', () => {
  it('counts down, then says it is taking longer than usual', () => {
    vi.useFakeTimers();
    wrap(<Countdown seconds={125} since={Date.now()} />);
    expect(screen.getByRole('status').textContent).toContain('about 2 minutes left');
    act(() => {
      vi.advanceTimersByTime(100_000);
    });
    expect(screen.getByRole('status').textContent).toContain('about 25 seconds left');
    act(() => {
      vi.advanceTimersByTime(30_000);
    });
    expect(screen.getByRole('status').textContent).toContain('Taking longer than usual');
  });

  it('shows a fixed ETA line', () => {
    wrap(<EtaLine label="about 3 minutes" />);
    expect(screen.getByText(/ETA: about 3 minutes/)).toBeTruthy();
  });

  it('asks the app how long a slow job usually takes and counts down once started', async () => {
    const fetch = vi.fn(async (url: string) => {
      expect(url).toContain('/api/eta?kind=theme_map&units=3');
      return new Response(
        JSON.stringify({ kind: 'theme_map', units: 3, unit: 'websites', seconds: 60, label: 'about 1 minute', basis: 'measured', samples: 4 }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      );
    });
    vi.stubGlobal('fetch', fetch);
    const view = wrap(<ActionEta kind="theme_map" units={3} pending={false} />);
    expect(await screen.findByText(/Usually about 1 minute/)).toBeTruthy();
    view.rerender(
      <QueryClientProvider client={new QueryClient()}>
        <ActionEta kind="theme_map" units={3} pending />
      </QueryClientProvider>,
    );
    expect((await screen.findByRole('status')).textContent).toContain('left');
  });
});
