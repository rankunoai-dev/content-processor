/**
 * What a screen shows, as plain tables for a download.
 *
 * A table's cells are React elements (tags, links, progress bars), so each cell is read
 * back as the text a person sees. Columns of numbers become numbers, percentages become
 * numbers with "(%)" in the heading, and a link whose address is not in its text gets a
 * column of its own.
 */
import { Button, Descriptions, List, Space, Tag } from 'antd';
import { Children, isValidElement, type ReactNode } from 'react';

export type Cell = string | number | boolean | null;

export interface Sheet {
  name: string;
  columns: string[];
  rows: Cell[][];
}

export interface Found {
  text: string;
  link: string | null;
}

type Props = Record<string, unknown> & { children?: ReactNode };
type Reader = (props: never) => string | Found;

const BREAK = '\u0000';
const BLOCKS = new Set(['br', 'div', 'li', 'p', 'pre']);
const readers = new Map<unknown, Reader>();

/** Says how a component that cannot be read from its children is written in a download. */
export function readAs<P>(component: (props: P) => ReactNode, reader: (props: P) => string | Found): void {
  readers.set(component, reader as Reader);
}

function optionLabel(props: Props): string | null {
  if (!Array.isArray(props.options) || props.value === undefined) return null;
  const option = (props.options as { value?: unknown; label?: ReactNode }[]).find((o) => o.value === props.value);
  return option ? readCell(option.label).text : '';
}

function walk(node: ReactNode, found: Found): void {
  if (node === null || node === undefined || typeof node === 'boolean') return;
  if (typeof node === 'string' || typeof node === 'number') {
    found.text += String(node);
    return;
  }
  if (Array.isArray(node)) {
    for (const child of node as ReactNode[]) walk(child, found);
    return;
  }
  if (!isValidElement<Props>(node)) return;
  const { type, props } = node;
  const own = readers.get(type);
  if (own) {
    const read = own(props as never);
    found.text += BREAK + (typeof read === 'string' ? read : read.text) + BREAK;
    if (typeof read !== 'string') found.link ??= read.link;
    return;
  }
  const label = optionLabel(props);
  if (label !== null) {
    found.text += label;
    return;
  }
  if (typeof props.checked === 'boolean') {
    found.text += props.checked ? 'Yes' : 'No';
    return;
  }
  if (typeof props.percent === 'number') {
    const format = props.format as ((v: number) => ReactNode) | undefined;
    found.text += format ? readCell(format(props.percent)).text : `${Math.round(props.percent)}%`;
    return;
  }
  // A button that does something is not data; one that only opens its own text is.
  if (type === Button && props.type !== 'link') return;
  if (type === 'a' && typeof props.href === 'string' && /^https?:/i.test(props.href)) found.link ??= props.href;
  if (props.role === 'img' && typeof props['aria-label'] === 'string') {
    found.text += props['aria-label'];
    return;
  }
  if (type === List && Array.isArray(props.dataSource) && typeof props.renderItem === 'function') {
    const item = props.renderItem as (row: unknown, index: number) => ReactNode;
    (props.dataSource as unknown[]).forEach((row, i) => {
      found.text += BREAK;
      walk(item(row, i), found);
    });
    found.text += BREAK;
    return;
  }
  if (type === Descriptions.Item) {
    found.text += `${BREAK}${readCell(props.label as ReactNode).text}: `;
    walk(props.children, found);
    found.text += BREAK;
    return;
  }
  // Tags and stacked parts sit apart on screen, so their texts must not run together.
  const apart = type === Tag || (typeof type === 'string' && BLOCKS.has(type));
  if (apart) found.text += BREAK;
  if (props.children !== undefined) {
    if (type === Space) {
      for (const child of Children.toArray(props.children)) {
        found.text += BREAK;
        walk(child, found);
      }
    } else {
      walk(props.children, found);
    }
  } else if (typeof type === 'function') {
    // A small component of our own: read what it returns. One that needs hooks cannot be
    // called here and is declared with `readAs` instead.
    try {
      walk((type as (p: Props) => ReactNode)(props), found);
    } catch {
      /* nothing to read */
    }
  }
  if (apart) found.text += BREAK;
}

/** The text a person sees in a cell, and the web address it links to. */
export function readCell(node: ReactNode): Found {
  const found: Found = { text: '', link: null };
  walk(node, found);
  const parts = found.text.split(BREAK).map((p) => p.replace(/\s+/g, ' ').trim());
  return { text: parts.filter(Boolean).join('; '), link: found.link };
}

const BLANK = /^[-–—]?$/;
const NUMBER = /^[-−]?(0|[1-9]\d{0,2}(,\d{2,3})+|[1-9]\d{0,14})(\.\d+)?$/;
const ENGLISH_NUMBERS = (1.5).toLocaleString() === '1.5';

function toNumber(text: string): number {
  return Number(text.replace(/,/g, '').replace('−', '-'));
}

/** Text cells of one column as numbers when every one of them is a number or a percentage. */
export function typedColumn(title: string, cells: Cell[]): { title: string; cells: Cell[] } {
  const texts = cells.filter((c): c is string => typeof c === 'string' && !BLANK.test(c));
  const others = cells.some((c) => typeof c === 'boolean');
  if (texts.length === 0 || others || !ENGLISH_NUMBERS) return { title, cells };
  const convert = (strip: string) =>
    cells.map((c) => (typeof c !== 'string' ? c : BLANK.test(c) ? null : toNumber(strip ? c.replace(strip, '') : c)));
  if (texts.every((t) => NUMBER.test(t))) return { title, cells: convert('') };
  const allText = cells.every((c) => typeof c !== 'number');
  if (allText && texts.every((t) => t.endsWith('%') && NUMBER.test(t.slice(0, -1)))) {
    return { title: title.includes('%') ? title : `${title} (%)`, cells: convert('%') };
  }
  return { title, cells };
}

export interface SheetColumn<T> {
  title?: unknown;
  dataIndex?: unknown;
  key?: unknown;
  render?: (value: never, row: T, index: number) => unknown;
  /** What the download holds when the screen shows less (a shortened list, a control). */
  download?: (row: T) => Cell | undefined;
  /** The web address the cell is about, when the screen shows only a title. */
  address?: (row: T) => string | null;
  children?: SheetColumn<T>[];
}

function rawValue(row: unknown, index: unknown): unknown {
  const path = Array.isArray(index) ? (index as unknown[]) : index === undefined ? [] : [index];
  if (path.length === 0) return undefined;
  let value = row;
  for (const key of path) value = (value as Record<string, unknown> | null | undefined)?.[String(key)];
  return value;
}

function cellOf<T>(column: SheetColumn<T>, row: T, index: number): { value: Cell; link: string | null } {
  if (column.download) return { value: column.download(row) ?? null, link: column.address?.(row) ?? null };
  const raw = rawValue(row, column.dataIndex);
  let shown: unknown = raw;
  if (column.render) {
    shown = column.render(raw as never, row, index);
    if (shown !== null && typeof shown === 'object' && !isValidElement(shown) && 'children' in shown) {
      shown = (shown as { children?: unknown }).children;
    }
  }
  if (typeof shown === 'number') return { value: shown, link: null };
  const { text, link } = readCell(shown as ReactNode);
  // "Title; https://..." is a title and its address.
  const own = link !== null && text !== link ? text.split('; ').filter((part) => part !== link).join('; ') : text;
  return { value: own === '' ? null : own, link };
}

function leaves<T>(columns: readonly SheetColumn<T>[]): SheetColumn<T>[] {
  return columns.flatMap((c) => (c.children ? leaves(c.children) : [c]));
}

/** A table as the screen shows it: headings and the text of every given row. */
export function sheetOf<T>(name: string, columns: readonly SheetColumn<T>[], rows: readonly T[]): Sheet {
  const made: { title: string; cells: Cell[] }[] = [];
  const all = leaves(columns);
  const titles = all.map((c) => (typeof c.title === 'function' ? '' : readCell(c.title as ReactNode).text));
  const untitled = titles.every((t) => t === '');
  all.forEach((column, n) => {
    const title = titles[n] || (untitled || column.dataIndex !== undefined ? name : '');
    if (title === '') return; // buttons
    const cells = rows.map((row, i) => cellOf(column, row, i));
    made.push(typedColumn(title, cells.map((c) => c.value)));
    if (cells.some((c) => c.link !== null && !String(c.value ?? '').includes(c.link))) {
      made.push({ title: `${title} (address)`, cells: cells.map((c) => c.link) });
    }
  });
  return { name, columns: made.map((m) => m.title), rows: rows.map((_, i) => made.map((m) => m.cells[i] ?? null)) };
}

/** The tables inside opened rows as one sheet, its first column naming the row each is from. */
export function nestedSheet<T, N extends object>(
  name: string,
  parents: readonly T[],
  by: { title: string; of: (parent: T) => string },
  columns: readonly SheetColumn<N>[],
  children: (parent: T) => readonly N[],
): Sheet {
  const owner = new Map<N, string>();
  const rows = parents.flatMap((p) =>
    children(p).map((child) => {
      const row = { ...child };
      owner.set(row, by.of(p));
      return row;
    }),
  );
  const first: SheetColumn<N> = { title: by.title, download: (row) => owner.get(row) ?? '' };
  return sheetOf(name, [first, ...columns], rows);
}

/** Every row of a list the server sends a page at a time. */
export async function everyPage<T>(page: (offset: number) => Promise<{ total: number; items: T[] }>): Promise<T[]> {
  const rows: T[] = [];
  for (;;) {
    const { total, items } = await page(rows.length);
    rows.push(...items);
    if (items.length === 0 || rows.length >= total) return rows;
  }
}

// -- the tables on the screen now ------------------------------------------------------

export type SheetSource = () => Sheet[] | Promise<Sheet[]>;

interface Entry {
  element: () => HTMLElement | null;
  source: SheetSource;
}

const entries = new Set<Entry>();

/** Offers a table to "Download this screen" while it is on the screen. */
export function offerSheet(entry: Entry): () => void {
  entries.add(entry);
  return () => entries.delete(entry);
}

const HIDDEN = '[aria-hidden="true"], .ant-collapse-content-hidden, .ant-table-expanded-row[style*="none"]';

/** Counters and labelled facts (not in a table) as one "Key figures" sheet. */
function figures(root: ParentNode, name: string, columns: [string, string]): Sheet | null {
  const rows: Cell[][] = [];
  const text = (e: Element | null) => (e?.textContent ?? '').replace(/\s+/g, ' ').trim();
  // The value stands right after its label in both kinds.
  root.querySelectorAll('.ant-statistic-title, .ant-descriptions-item-label').forEach((label) => {
    if (label.closest(HIDDEN) || label.closest('.ant-table') || !text(label)) return;
    rows.push([text(label), text(label.nextElementSibling)]);
  });
  return rows.length > 0 ? { name, columns, rows } : null;
}

/** Every table on the screen, top to bottom, and the figures around them. */
export async function screenSheets(labels: { figures: string; figure: string; value: string }): Promise<Sheet[]> {
  const shown = [...entries]
    .map((e) => ({ source: e.source, at: e.element() }))
    .filter((e): e is { source: SheetSource; at: HTMLElement } => e.at !== null && e.at.isConnected && !e.at.closest(HIDDEN))
    // An opened row's own table is already in its parent's download.
    .filter((e) => !e.at.closest('.ant-table-expanded-row')?.closest('[data-nested]'))
    .sort((a, b) => (a.at.compareDocumentPosition(b.at) & Node.DOCUMENT_POSITION_FOLLOWING ? -1 : 1));
  const root = document.querySelector('.app-content');
  const facts = root ? figures(root, labels.figures, [labels.figure, labels.value]) : null;
  const sheets: Sheet[] = facts ? [facts] : [];
  for (const { source } of shown) {
    sheets.push(...(await source()).filter((s) => s.rows.length > 0 && s.columns.length > 0));
  }
  return sheets;
}

/** What the screen is called, for the file: its heading and the open tab. */
export function screenTitle(fallback: string): string {
  const text = (s: string) => document.querySelector(`.app-content ${s}`)?.textContent?.trim() ?? '';
  return [text('.page-title'), text('.ant-tabs-tab-active')].filter(Boolean).join(', ') || fallback;
}
