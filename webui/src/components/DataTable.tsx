/**
 * The app's table: antd's `Table` with a "Download" button (Excel, CSV, PDF).
 *
 * The file has every row, not just the visible page, in the order and with the filters the
 * person chose. A table whose pages come from the server gives `allRows` to fetch the rest.
 */
import { Table, type TableColumnType, type TableProps } from 'antd';
import { useRef, type Key } from 'react';
import { SheetButton } from './DataDownload';
import { VIEW_DOWNLOAD } from '../vocabulary';
import { readCell, sheetOf, type Sheet, type SheetColumn } from './sheets';

export type DataColumn<T> = TableColumnType<T> & Pick<SheetColumn<T>, 'download' | 'address'>;

export interface DataTableProps<T> extends Omit<TableProps<T>, 'columns'> {
  /** What the table holds; names the file and its Excel sheet. */
  name: string;
  columns: DataColumn<T>[];
  allRows?: () => Promise<T[]>;
  /** The tables inside opened rows, saved for every row as one more sheet. */
  nested?: (rows: T[]) => Sheet;
}

interface Choice<T> {
  filters: Record<string, (Key | boolean)[] | null>;
  sort: { column?: TableColumnType<T>; order?: 'ascend' | 'descend' | null }[];
}

/** The rows as the table's own filters and sorting leave them. */
function arrange<T>(rows: readonly T[], columns: DataColumn<T>[], choice: Choice<T> | null): T[] {
  let out = [...rows];
  const first = columns.filter((c) => c.defaultSortOrder).map((column) => ({ column, order: column.defaultSortOrder }));
  const { filters, sort }: Choice<T> = choice ?? { filters: {}, sort: first };
  columns.forEach((c, n) => {
    const wanted = filters[String(c.key ?? (c.dataIndex as Key | undefined) ?? n)];
    const { onFilter } = c;
    if (wanted?.length && onFilter) out = out.filter((row) => wanted.some((v) => onFilter(v, row)));
  });
  for (const { column, order } of sort) {
    const sorter = typeof column?.sorter === 'object' ? column.sorter.compare : column?.sorter;
    if (order && typeof sorter === 'function') {
      out.sort((a, b) => (order === 'descend' ? -1 : 1) * sorter(a, b, order));
    }
  }
  return out;
}

export function DataTable<T extends object>({ name, allRows, nested, columns, onChange, ...table }: DataTableProps<T>) {
  const choice = useRef<Choice<T> | null>(null);
  const rows = table.dataSource ?? [];
  const opened = nested ? undefined : table.expandable?.expandedRowRender;
  const canOpen = table.expandable?.rowExpandable;
  const saved: SheetColumn<T>[] = [...(columns as SheetColumn<T>[])];
  if (opened) {
    saved.push({
      title: VIEW_DOWNLOAD.details,
      download: (row) => (canOpen && !canOpen(row) ? null : readCell(opened(row, 0, 0, true)).text || null),
    });
  }
  return (
    <div className="data-table" data-nested={nested ? '' : undefined}>
      {rows.length > 0 ? (
        <SheetButton
          name={name}
          source={async () => {
            const all = allRows ? await allRows() : arrange(rows, columns, choice.current);
            return [sheetOf(name, saved, all), ...(nested ? [nested(all)] : [])];
          }}
        />
      ) : null}
      <Table<T>
        {...table}
        columns={columns}
        onChange={(pagination, filters, sorter, extra) => {
          choice.current = { filters, sort: Array.isArray(sorter) ? sorter : [sorter] };
          onChange?.(pagination, filters, sorter, extra);
        }}
      />
    </div>
  );
}
