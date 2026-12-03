/**
 * Downloads of what a screen shows, in Excel, CSV or PDF: `DownloadBar` above one list or
 * table, and `ScreenDownload` in the page header for everything on the screen at once.
 */
import { DownloadOutlined } from '@ant-design/icons';
import { App as AntApp, Button, Dropdown } from 'antd';
import { useEffect, useRef, useState } from 'react';
import { DOWNLOADING, VIEW_DOWNLOAD } from '../vocabulary';
import { fileNameOf } from './downloadLinks';
import { offerSheet, screenSheets, screenTitle, sheetOf, type Sheet, type SheetColumn, type SheetSource } from './sheets';

type ViewFormat = keyof typeof VIEW_DOWNLOAD.formats;

async function saveSheets(title: string, tables: Sheet[], format: ViewFormat): Promise<string> {
  const response = await fetch(`/api/exports/view.${format}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'content-processor' },
    body: JSON.stringify({ title, tables }),
  });
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as { detail?: unknown } | null;
    throw new Error(typeof body?.detail === 'string' ? body.detail : DOWNLOADING.failedStatus(response.status));
  }
  const name = fileNameOf(response.headers.get('content-disposition'), `download.${format}`);
  const link = document.createElement('a');
  link.href = URL.createObjectURL(await response.blob());
  link.download = name;
  link.dataset.downloadWatcher = 'skip';
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
  return name;
}

function FormatButton({ label, sheets, title, header }: { label: string; sheets: () => Promise<Sheet[]>; title: () => string; header?: boolean }) {
  const { message } = AntApp.useApp();
  const [busy, setBusy] = useState(false);
  const save = async (format: ViewFormat) => {
    setBusy(true);
    try {
      const tables = await sheets();
      if (tables.length === 0) {
        void message.info(VIEW_DOWNLOAD.nothing);
        return;
      }
      void message.success(DOWNLOADING.saved(await saveSheets(title(), tables, format)));
    } catch (error) {
      void message.error(error instanceof Error ? error.message : String(error));
    } finally {
      setBusy(false);
    }
  };
  const button = (
    <Button type={header ? 'default' : 'text'} size={header ? undefined : 'small'} icon={<DownloadOutlined />} loading={busy} aria-label={label} title={label}>
      {header ? VIEW_DOWNLOAD.screenButton : VIEW_DOWNLOAD.button}
    </Button>
  );
  return (
    <Dropdown
      trigger={['click']}
      menu={{
        items: (Object.keys(VIEW_DOWNLOAD.formats) as ViewFormat[]).map((f) => ({ key: f, label: VIEW_DOWNLOAD.formats[f] })),
        onClick: ({ key, domEvent }) => {
          domEvent.stopPropagation();
          void save(key as ViewFormat);
        },
      }}
    >
      {button}
    </Dropdown>
  );
}

/** The "Download" button of one table; also offers the table to the header's button. */
export function SheetButton({ name, source, quiet }: { name: string; source: SheetSource; quiet?: boolean }) {
  const element = useRef<HTMLDivElement>(null);
  const latest = useRef(source);
  useEffect(() => {
    latest.current = source;
  });
  useEffect(() => offerSheet({ element: () => element.current, source: () => latest.current() }), []);
  return (
    <div ref={element} className="data-download" hidden={quiet}>
      <FormatButton
        label={VIEW_DOWNLOAD.one(name)}
        sheets={async () => latest.current()}
        title={() => `${screenTitle('')} ${name}`.trim()}
      />
    </div>
  );
}

/**
 * The same for data that is not in a table (a list, cards): its columns say what to save.
 * `quiet` shows no button of its own: the header's download still includes it.
 */
export function DownloadBar<T>({
  name,
  rows,
  columns,
  quiet,
}: {
  name: string;
  rows: readonly T[];
  columns: SheetColumn<T>[];
  quiet?: boolean;
}) {
  return rows.length > 0 ? <SheetButton name={name} quiet={quiet} source={() => [sheetOf(name, columns, rows)]} /> : null;
}

/** In the page header: everything the screen shows, in one file. */
export function ScreenDownload() {
  return (
    <FormatButton
      header
      label={VIEW_DOWNLOAD.screen}
      sheets={() => screenSheets(VIEW_DOWNLOAD)}
      title={() => screenTitle(VIEW_DOWNLOAD.figures)}
    />
  );
}
