import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { PushNotificationBell } from '../components/PushNotifications';

function renderBell() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <PushNotificationBell />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('browser push notifications', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    localStorage.clear();
  });

  it('requests permission on click and fires a notification for ready human-in-the-loop runs', async () => {
    const created: Array<{ title: string; body?: string }> = [];
    class FakeNotification {
      static permission: NotificationPermission = 'default';
      static requestPermission = vi.fn(async () => {
        FakeNotification.permission = 'granted';
        return 'granted' as NotificationPermission;
      });
      onclick: (() => void) | null = null;
      constructor(title: string, opts?: NotificationOptions) {
        created.push({ title, body: opts?.body });
      }
      close() { }
    }
    vi.stubGlobal('Notification', FakeNotification);
    vi.stubGlobal(
      'fetch',
      vi.fn(async () =>
        new Response(
          JSON.stringify({
            running: [],
            ready: [
              {
                project_name: 'John Hancock',
                site_name: 'John Hancock',
                run: {
                  run_id: 'jh-1',
                  project_id: 'john-hancock',
                  site_id: 'john-hancock',
                  status: 'ready',
                  message: 'Waiting for approval',
                },
              },
            ],
            waiting: [],
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      ),
    );

    renderBell();
    const user = userEvent.setup();
    await user.click(screen.getByRole('button', { name: 'Browser notifications' }));

    expect(FakeNotification.requestPermission).toHaveBeenCalledTimes(1);
    await waitFor(() => {
      expect(created.some((n) => n.title.includes('Ready for review: John Hancock'))).toBe(true);
    });
  });
});
