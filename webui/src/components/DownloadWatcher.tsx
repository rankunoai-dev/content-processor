/**
 * Every download in the app shows its progress. A report, workbook or zip is built on
 * the server when it is asked for, and a plain link shows nothing until the file starts
 * arriving, so a big project's zip looked like a dead click.
 *
 * Mounted once: it catches clicks on the app's own download links (`/api/...` with a
 * `download` attribute or a file-like address), fetches the file itself and shows a
 * notice with the ETA while the server prepares it ("about 40 seconds left"), then a
 * progress bar while the bytes arrive, then saves it under the server's file name. A
 * click with Ctrl, Cmd, Shift or the middle button keeps the browser's own behaviour.
 */
import { App as AntApp, Progress, Space, Typography } from 'antd';
import { useEffect, useRef } from 'react';
import { moduleRequest } from '../api/research';
import type { Estimate } from '../api/eta';
import { DOWNLOADING, ETA } from '../vocabulary';
import { fileNameOf, isAppDownload } from './downloadLinks';
import { Countdown } from './Eta';

/** Larger files are left to the browser's own download instead of being held in the page. */
const HAND_OVER_BYTES = 250 * 1_048_576;

function Notice({ estimate, received, total }: { estimate: Estimate | null; received: number; total: number | null }) {
  if (received === 0) {
    return (
      <Space direction="vertical" size={2}>
        <Typography.Text>{DOWNLOADING.preparing}</Typography.Text>
        {estimate ? (
          <Countdown
            seconds={estimate.seconds}
            basis={estimate.samples > 0 ? ETA.measured(estimate.samples) : ETA.starting}
          />
        ) : null}
      </Space>
    );
  }
  const mb = (n: number) => (n / 1_048_576).toFixed(1);
  return (
    <Space direction="vertical" size={2} style={{ width: '100%' }}>
      <Typography.Text>{total ? DOWNLOADING.receiving(mb(received), mb(total)) : DOWNLOADING.receivingUnknown(mb(received))}</Typography.Text>
      <Progress percent={total ? Math.min(100, Math.round((100 * received) / total)) : 99} status="active" showInfo={!!total} size="small" />
    </Space>
  );
}

export function DownloadWatcher() {
  const { notification } = AntApp.useApp();
  const counter = useRef(0);

  useEffect(() => {
    async function fetchFile(anchor: HTMLAnchorElement) {
      const url = new URL(anchor.href, window.location.origin);
      const key = `download-${(counter.current += 1)}`;
      const fallback = anchor.getAttribute('download') || decodeURIComponent(url.pathname.split('/').pop() || 'download');
      let estimate: Estimate | null = null;
      const show = (received: number, total: number | null) =>
        notification.open({
          key,
          message: DOWNLOADING.title(fallback),
          description: <Notice estimate={estimate} received={received} total={total} />,
          duration: 0,
          placement: 'bottomRight',
        });
      show(0, null);
      try {
        estimate = await moduleRequest<Estimate>(`/api/eta/download?${new URLSearchParams({ path: url.pathname }).toString()}`);
        show(0, null);
      } catch {
        /* an estimate is a convenience: the download goes on without it */
      }
      try {
        const response = await fetch(url.toString(), { credentials: 'same-origin' });
        if (!response.ok) {
          let detail = DOWNLOADING.failedStatus(response.status);
          try {
            const body = (await response.json()) as { detail?: unknown };
            if (typeof body.detail === 'string') detail = body.detail;
          } catch {
            /* not JSON */
          }
          throw new Error(detail);
        }
        const total = Number(response.headers.get('content-length')) || null;
        if (total !== null && total > HAND_OVER_BYTES) {
          // Too big to hold in the page: the browser's own download takes over (and shows its own progress).
          void response.body?.cancel();
          const native = document.createElement('a');
          native.href = url.toString();
          native.download = fallback;
          native.dataset.downloadWatcher = 'skip';
          document.body.appendChild(native);
          native.click();
          native.remove();
          notification.info({ key, message: DOWNLOADING.handedOver(fallback), duration: 6, placement: 'bottomRight' });
          return;
        }
        const chunks: BlobPart[] = [];
        let received = 0;
        const reader = response.body?.getReader();
        if (reader) {
          let last = 0;
          for (;;) {
            const { done, value } = await reader.read();
            if (done) break;
            chunks.push(value);
            received += value.length;
            const now = Date.now();
            if (now - last > 250) {
              show(received, total);
              last = now;
            }
          }
        } else {
          chunks.push(await response.blob());
        }
        const blob = new Blob(chunks, { type: response.headers.get('content-type') ?? 'application/octet-stream' });
        const name = fileNameOf(response.headers.get('content-disposition'), fallback);
        const link = document.createElement('a');
        link.href = URL.createObjectURL(blob);
        link.download = name;
        link.dataset.downloadWatcher = 'skip';
        document.body.appendChild(link);
        link.click();
        link.remove();
        window.setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
        notification.success({ key, message: DOWNLOADING.saved(name), duration: 4, placement: 'bottomRight' });
      } catch (error) {
        notification.error({
          key,
          message: DOWNLOADING.failed(fallback),
          description: error instanceof Error ? error.message : String(error),
          duration: 8,
          placement: 'bottomRight',
        });
      }
    }

    function onClick(event: MouseEvent) {
      if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      const anchor = (event.target as Element | null)?.closest?.('a');
      if (!(anchor instanceof HTMLAnchorElement) || anchor.dataset.downloadWatcher === 'skip') return;
      if (!isAppDownload(anchor)) return;
      event.preventDefault();
      void fetchFile(anchor);
    }

    document.addEventListener('click', onClick);
    return () => document.removeEventListener('click', onClick);
  }, [notification]);

  return null;
}
