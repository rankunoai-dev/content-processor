/**
 * The single source of every user-facing label, colour, explanation and
 * "what to do" line. Engine names (NEEDS_REVIEW, UNVISITED_STATE, ...) are
 * keys here and never appear as primary text anywhere else.
 */

import type { Badge, Block, Finding, GapOut, PageRow } from './api/types';

// ---------------------------------------------------------------------------
// App-wide wording
// ---------------------------------------------------------------------------

export const APP = {
  name: 'Content Capture Results',
  shortName: 'Capture Results',
  nav: {
    runs: 'All runs',
    overview: 'Overview',
    pages: 'Pages',
    duplicates: 'Duplicate content',
    contradictions: 'Contradictions',
    review: 'Needs your review',
    downloads: 'Downloads',
  },
  runPicker: 'Run',
  runPickerPlaceholder: 'Choose a run',
  settings: 'Display settings',
  theme: 'Theme',
  themeLight: 'Light',
  toLight: 'Switch to light theme',
  toDark: 'Switch to dark theme',
  themeDark: 'Dark',
  techNames: 'Show technical names',
  techNamesHelp: 'Adds the engine names next to the plain ones, for engineers.',
  density: 'Table density',
  densityComfortable: 'Comfortable',
  densityCompact: 'Compact',
  columns: 'Columns',
  retry: 'Try again',
  backToRuns: 'Back to all runs',
  backHome: 'Back to the home screen',
  notFoundTitle: 'Page not found',
  notFoundText: 'This address does not match any screen.',
  crashTitle: 'This screen ran into a problem',
  crashText: 'Something unexpected happened while showing this screen. Reloading usually fixes it.',
  reload: 'Reload',
  loadErrorTitle: "We couldn't load this",
  copied: 'Copied',
  copyFailed: 'Copying is not allowed in this browser',
  openOriginal: 'Open the original page in a new tab',
  copyUrl: 'Copy address',
  savedReport: 'From the saved report',
  computedReport: 'Worked out just now from the captured pages',
  staleReport:
    'The saved report is older than the captured pages, so some numbers may be out of date. Re-run the report command to refresh it.',
} as const;

// ---------------------------------------------------------------------------
// Capture status (URL badge)
// ---------------------------------------------------------------------------

export interface BadgeInfo {
  label: string;
  /** antd Tag colour preset */
  tag: string;
  /** chart colour */
  color: string;
  meaning: string;
}

export const BADGE_ORDER: Badge[] = [
  'VERIFIED_WITHIN_SCOPE',
  'PARTIAL',
  'NEEDS_REVIEW',
  'BLOCKED',
  'FAILED',
  'EXCLUDED',
  'RUNNING',
];

export const BADGES: Record<Badge, BadgeInfo> = {
  VERIFIED_WITHIN_SCOPE: {
    label: 'Fully captured',
    tag: 'success',
    color: '#389e0d',
    meaning:
      'Everything we were allowed to open on this page was captured and checked against the live page.',
  },
  PARTIAL: {
    label: 'Partly captured',
    tag: 'gold',
    color: '#d48806',
    meaning: 'We got some of the page; part of it could not be opened or read. See Issues.',
  },
  NEEDS_REVIEW: {
    label: 'Needs a check',
    tag: 'blue',
    color: '#1677ff',
    meaning: 'We captured the page but something looks unusual; a person should confirm it.',
  },
  BLOCKED: {
    label: 'Site blocked us',
    tag: 'error',
    color: '#cf1322',
    meaning: 'The website refused automated access (bot protection or login).',
  },
  FAILED: {
    label: "Couldn't load",
    tag: 'volcano',
    color: '#d4380d',
    meaning: 'The page did not load after retries (timeout, server error, rate limit).',
  },
  EXCLUDED: {
    label: 'Skipped by rule',
    tag: 'default',
    color: '#8c8c8c',
    meaning:
      'Not captured on purpose: out of scope, robots.txt, or a file type we do not process.',
  },
  RUNNING: {
    label: 'In progress',
    tag: 'processing',
    color: '#13c2c2',
    meaning: 'Still being captured. This view refreshes on its own.',
  },
};

export function badgeInfo(badge: string): BadgeInfo {
  return (
    BADGES[badge as Badge] ?? {
      label: humanize(badge),
      tag: 'default',
      color: '#8c8c8c',
      meaning: 'A status this version of the app does not know yet.',
    }
  );
}

// ---------------------------------------------------------------------------
// Issue types (GapType plus findings derived by the API)
// ---------------------------------------------------------------------------

export interface IssueInfo {
  title: string;
  why: string;
  todo: string;
  /** antd Alert type for the issue card */
  level: 'error' | 'warning' | 'info';
}

export const ISSUES: Record<string, IssueInfo> = {
  ACCESS_BLOCKED: {
    title: 'Blocked by the website',
    why: 'The site stopped us from reading this page or part of it.',
    todo: 'Retry later, or ask the site owner for an allow-listed way in.',
    level: 'error',
  },
  ACQUISITION_FAILED: {
    title: "Page didn't load",
    why: 'The page did not arrive after several tries.',
    todo: 'Retry the run; check the address in a browser.',
    level: 'error',
  },
  UNSUPPORTED_FORMAT: {
    title: "File type we can't read yet",
    why: 'The file was collected, but its text could not be read.',
    todo: 'The file is listed, but its words are missing. Check it by eye if it matters.',
    level: 'warning',
  },
  BUDGET_STOPPED: {
    title: "Stopped at the run's limit",
    why: 'The run reached its time, request or data limit before finishing this page.',
    todo: 'Re-run with a higher limit if this page matters.',
    level: 'warning',
  },
  VISIBLE_TEXT_NOT_EXTRACTED: {
    title: "Text on the page wasn't captured",
    why: 'The page shows lines of text that are not in the captured content.',
    todo: 'Open the page and look for the quoted lines; they are missing from the content.',
    level: 'warning',
  },
  DISCOVERY_OPEN: {
    title: "Some page sections weren't opened",
    why: 'Not every tab, menu or button on the page was tried.',
    todo: 'Content behind those clicks may be missing. The notes about tabs, menus and buttons on this page say which ones and why.',
    level: 'warning',
  },
  FIDELITY_DISAGREEMENT: {
    title: 'Live page differs from its source',
    why: 'What the browser showed did not match the page code, or numbers changed on the way.',
    todo: 'Compare the text with the live page by eye.',
    level: 'warning',
  },
  LOW_CONFIDENCE: {
    title: 'Captured, but not confirmed',
    why: 'We have the text, but could not confirm it is exactly right.',
    todo: 'Spot-check the text against the live page.',
    level: 'info',
  },
  UNCONFIRMED_TEXT: {
    title: "Some text couldn't be double-checked",
    why: 'Part of the text was captured but could not be matched against what the live page shows.',
    todo: 'Spot-check the parts marked "Not confirmed" in the Content tab.',
    level: 'info',
  },
  UNVISITED_STATE: {
    title: "A tab, menu or button wasn't opened",
    why: 'Content that only appears after a click or hover may be missing.',
    todo: 'Check the listed items on the live page if their content matters.',
    level: 'warning',
  },
  LIMIT_HIT: {
    title: 'Too large, cut off',
    why: 'The page was bigger than the run allows.',
    todo: 'Only the first part was captured. Re-run with a higher limit if needed.',
    level: 'warning',
  },
  POLICY_EXCLUDED: {
    title: 'Skipped by rule',
    why: 'A rule of this run says not to collect this.',
    todo: 'Nothing to do, unless the rule should change.',
    level: 'info',
  },
  SHADOW_BLOCK_SUSPECTED: {
    title: 'May be showing us a different page',
    why: 'The page looks much thinner than similar pages on the site, which can be a bot-detection page.',
    todo: 'Open the page in a browser and compare.',
    level: 'warning',
  },
  DEGRADED_VARIANT: {
    title: 'Looks like a placeholder or reduced page',
    why: 'The content may be a template or a stripped-down version, not the real page.',
    todo: 'Open the page in a browser and confirm what real visitors see.',
    level: 'warning',
  },
  VOLATILE: {
    title: 'Changes every visit',
    why: 'Counters, dates or prices kept moving while we read the page.',
    todo: 'Compare with care; small differences between runs are expected.',
    level: 'info',
  },
  SOFT_REDIRECT_SUSPECTED: {
    title: 'Possibly redirected elsewhere',
    why: 'The page may be a different page than the one requested (for example the home page).',
    todo: 'Check that the address still shows the intended content.',
    level: 'warning',
  },
  SOFT_404_SUSPECTED: {
    title: 'Looks like a "page not found"',
    why: 'The page loaded, but its content reads like an error page.',
    todo: 'Check whether the page still exists; update links if not.',
    level: 'warning',
  },
};

/** Most decisive first: used to pick the headline issue of a page. */
export const ISSUE_ORDER: string[] = [
  'ACCESS_BLOCKED',
  'ACQUISITION_FAILED',
  'POLICY_EXCLUDED',
  'SOFT_404_SUSPECTED',
  'SHADOW_BLOCK_SUSPECTED',
  'DEGRADED_VARIANT',
  'SOFT_REDIRECT_SUSPECTED',
  'UNSUPPORTED_FORMAT',
  'BUDGET_STOPPED',
  'LIMIT_HIT',
  'FIDELITY_DISAGREEMENT',
  'VISIBLE_TEXT_NOT_EXTRACTED',
  'UNVISITED_STATE',
  'DISCOVERY_OPEN',
  'LOW_CONFIDENCE',
  'UNCONFIRMED_TEXT',
  'VOLATILE',
];

export function issueInfo(key: string): IssueInfo {
  return (
    ISSUES[key] ?? {
      title: humanize(key),
      why: 'An issue type this version of the app does not know yet.',
      todo: 'See the technical details.',
      level: 'info',
    }
  );
}

export function headlineIssue(keys: string[]): string | undefined {
  const ranked = [...keys].sort((a, b) => rank(a) - rank(b));
  return ranked[0];
}

function rank(key: string): number {
  const i = ISSUE_ORDER.indexOf(key);
  return i === -1 ? ISSUE_ORDER.length : i;
}

// ---------------------------------------------------------------------------
// Gap reasons: machine text -> sentence
// ---------------------------------------------------------------------------

const CONTROL_KINDS: Record<string, { one: string; many: string }> = {
  disclosure: { one: 'expandable section', many: 'expandable sections' },
  accordion: { one: 'expandable section', many: 'expandable sections' },
  tab: { one: 'tab', many: 'tabs' },
  find_reveal: { one: 'hidden search result', many: 'hidden search results' },
  menu: { one: 'menu', many: 'menus' },
  scroll_surface: { one: 'scrolling area', many: 'scrolling areas' },
  carousel: { one: 'slider', many: 'sliders' },
  hover: { one: 'hover pop-up', many: 'hover pop-ups' },
  keyboard: { one: 'keyboard-only control', many: 'keyboard-only controls' },
  dialog: { one: 'pop-up window', many: 'pop-up windows' },
  consent: { one: 'cookie notice', many: 'cookie notices' },
  load_more: { one: 'button', many: '"Load more" buttons' },
  pagination: { one: 'next-page link', many: 'next-page links' },
  frame: { one: 'embedded frame', many: 'embedded frames' },
  shadow_root: { one: 'embedded component', many: 'embedded components' },
  variant: { one: 'product option', many: 'product options' },
  facet: { one: 'listing filter', many: 'listing filters' },
};

const ACTIONS: Record<string, string> = {
  scroll: 'scrolling',
  expand_disclosure: 'opening expandable sections',
  select_tab: 'clicking tabs',
  hover_info: 'hovering',
  open_informational_dialog: 'opening pop-up windows',
  keyboard_traverse: 'keyboard navigation',
  paginate_get: 'following next-page links',
  select_variant: 'choosing product options',
  apply_facet: 'applying listing filters',
};

const CLICK_CAUSES: Record<string, string> = {
  intercepted: 'something on the page (such as an overlay) was in the way',
  not_visible: 'it was not visible when we tried',
  outside_viewport: 'it was outside the visible area',
  disabled: 'it was disabled',
  detached: 'it disappeared while we tried',
  timeout: 'the page did not respond in time',
  error: 'the browser reported an error',
};

/** One cause of an unvisited control, as a clause after "because" (singular or plural). */
function causeClause(cause: string, many = false): string {
  const it = many ? 'they' : 'it';
  const was = many ? 'were' : 'was';
  if (cause === 'never_visible') {
    return `${it} never appeared on screen (often a copy meant for mobile screens)`;
  }
  if (cause === 'dialog_left_open') return `${it} opened but would not close again`;
  if (cause === 'restore_failed') return 'the page could not be put back as it was afterwards';
  if (cause === 'click_failed') return `clicking ${many ? 'them' : 'it'} did not work`;
  if (cause.startsWith('click_failed:')) {
    const why = cause.slice('click_failed:'.length);
    const detail = CLICK_CAUSES[why] ?? humanize(why).toLowerCase();
    return `clicking ${many ? 'them' : 'it'} did not work: ${detail.replace(/^it (was|disappeared)/, (_m, verb: string) => `${it} ${verb === 'was' ? was : verb}`)}`;
  }
  if (cause.startsWith('unsafe_side_effect')) {
    const method = cause.split(':')[1]?.split(' ')[0];
    return `opening ${many ? 'them' : 'it'} would send data to the site${method ? ` (a ${method} request)` : ''}, and this run only reads`;
  }
  if (cause.startsWith('policy_disallows:')) {
    const action = cause.slice('policy_disallows:'.length);
    return `${it} ${many ? 'need' : 'needs'} ${ACTIONS[action] ?? humanize(action).toLowerCase()}, which is turned off for this run`;
  }
  if (cause.endsWith('budget_exhausted')) {
    return 'the page reached its limit of clicks, scrolls or time first';
  }
  return humanize(cause).toLowerCase();
}

function causes(cause: string, many = false): string {
  return cause
    .split(';')
    .filter(Boolean)
    .map((c) => causeClause(c, many))
    .join(', and ');
}

export interface ReasonText {
  /** One plain sentence for this single gap. */
  sentence: string;
  /** Gaps with the same group key are shown together. */
  group: string;
  /** Sentence for a group of `n` such gaps (labels listed separately). */
  groupSentence: (n: number) => string;
  /** The control's visible label, when the reason names one. */
  label?: string;
}

const URL_IN_REASON = /(https?:\/\/[^\s:]+(?::\d+)?[^\s:]*)/;

function hostOf(url: string): string {
  try {
    return new URL(url).hostname;
  } catch {
    return url;
  }
}

function single(sentence: string, group: string): ReasonText {
  return { sentence, group, groupSentence: (n) => (n > 1 ? `${sentence} (${n} times)` : sentence) };
}

const VENDORS: Record<string, string> = {
  cloudflare: 'Cloudflare',
  akamai: 'Akamai',
  datadome: 'DataDome',
  perimeterx: 'HUMAN (PerimeterX)',
  imperva: 'Imperva',
  kasada: 'Kasada',
  generic: '',
  unknown: '',
};

const BLOCK_KINDS: Record<string, (vendor: string) => string> = {
  js_challenge: (v) => `The site's bot protection${v} asked for a browser check we could not pass.`,
  interactive_captcha: (v) => `The site's bot protection${v} showed a CAPTCHA puzzle.`,
  fingerprint: (v) => `The site's bot protection${v} recognised us as an automated tool and refused the page.`,
  ip_reputation: (v) => `The site's bot protection${v} refused requests from our network address.`,
  rate: () => 'The site asked us to slow down (too many requests).',
  auth_wall: () => 'The page requires signing in.',
  paywall: () => 'The page is behind a paywall.',
  geo_gate: () => 'The page is not available in the region we visited from.',
  legal: () => 'The page is unavailable for legal reasons.',
  pay_per_crawl: () => 'The site charges automated visitors per page (pay-per-crawl), so we did not continue.',
  ai_optout: () => 'The site asks AI tools not to use its content, so we did not collect it.',
  shadow_block_suspected: () => 'The page we received looks like a bot-detection page rather than the real one.',
  soft_404: () => 'The page loaded, but its content reads like a "page not found" message.',
  wrong_payload: () => 'The site sent something other than the page we asked for.',
  transport: () => 'The connection to the site failed.',
};

/** Turn a gap's machine reason into a plain sentence. Unknown patterns fall back to the issue title. */
export function describeReason(gapType: string, reason: string): ReasonText {
  const r = reason.trim();

  // unvisited_<kind>:<cause>:<label>   (cause may hold "METHOD url" or "a;b")
  const unvisited = /^unvisited_([a-z_]+):(.*)$/.exec(r);
  if (unvisited) {
    const kindKey = unvisited[1] ?? '';
    let rest = unvisited[2] ?? '';
    const kind = CONTROL_KINDS[kindKey] ?? { one: humanize(kindKey).toLowerCase(), many: humanize(kindKey).toLowerCase() };
    let cause: string;
    let label = '';
    const unsafe = /^unsafe_side_effect:(\w+) /.exec(rest);
    if (unsafe) {
      const afterMethod = rest.slice(unsafe[0].length);
      const url = URL_IN_REASON.exec(afterMethod);
      const tail = url ? afterMethod.slice((url.index ?? 0) + url[0].length) : afterMethod;
      cause = `unsafe_side_effect:${unsafe[1] ?? ''}`;
      label = tail.startsWith(':') ? tail.slice(1) : tail;
      rest = '';
    } else {
      const twoPart = /^(policy_disallows|click_failed):([a-z_]+)(?::(.*))?$/.exec(rest);
      if (twoPart && (twoPart[1] === 'policy_disallows' || CLICK_CAUSES[twoPart[2] ?? ''])) {
        cause = `${twoPart[1]}:${twoPart[2]}`;
        label = twoPart[3] ?? '';
      } else {
        const idx = rest.indexOf(':');
        cause = idx === -1 ? rest : rest.slice(0, idx);
        label = idx === -1 ? '' : rest.slice(idx + 1);
      }
    }
    label = label.trim();
    const because = causes(cause);
    const named = label ? `The "${label}" ${kind.one}` : `A ${kind.one}`;
    const stuckOpen = cause === 'dialog_left_open';
    const sentence = kindKey === 'scroll_surface'
      ? `We stopped scrolling ${label === 'page' ? 'the page' : label ? `"${label}"` : 'an area'} before reaching the end, because ${because}.`
      : stuckOpen
        ? `${named} opened but would not close again, so its content was not kept.`
        : `${named} wasn't opened because ${because}.`;
    return {
      sentence,
      group: `unvisited:${kindKey}:${cause}`,
      groupSentence: (n) =>
        n === 1 || kindKey === 'scroll_surface'
          ? sentence
          : stuckOpen
            ? `${n} ${kind.many} opened but would not close again, so their content was not kept.`
            : `${n} ${kind.many} weren't opened because ${causes(cause, true)}.`,
      label: label || undefined,
    };
  }

  // discovery_open:unvisited_controls=N[:remaining_controls=M] | :not_rendered | :not_explored | :explore_error
  if (r.startsWith('discovery_open')) {
    const n = /unvisited_controls=(\d+)/.exec(r)?.[1];
    if (n) {
      return single(
        `${n} clickable ${Number(n) === 1 ? 'part' : 'parts'} of the page (tabs, menus, buttons) ${Number(n) === 1 ? 'was' : 'were'} not opened, so some hidden content may be missing.`,
        'discovery:unvisited',
      );
    }
    if (r.includes('not_rendered')) {
      return single(
        "The page wasn't opened in a real browser, so we couldn't look for tabs, menus or buttons.",
        'discovery:not_rendered',
      );
    }
    if (r.includes('explore_error')) {
      return single('Trying the page\'s tabs, menus and buttons failed part-way.', 'discovery:error');
    }
    if (r.includes('not_explored')) {
      return single("We didn't try the page's tabs, menus or buttons.", 'discovery:not_explored');
    }
    return single('Not every part of the page could be explored.', 'discovery:other');
  }

  if (/ocr_engine_missing|image_extracted;ocr|r8:ocr_unavailable|visual_text_unextracted/.test(r)) {
    return single(
      'Reading words inside images needs a text-recognition (OCR) tool that is not installed, so any text in the image was not captured.',
      'ocr_missing',
    );
  }
  if (r.startsWith('ocr_error') || r.startsWith('ocr_execution_error') || r.startsWith('region_ocr_error')) {
    return single('Reading the text in the image failed.', 'ocr_error');
  }
  if (r.startsWith('ocr_confidence')) {
    return single('Text was read from the image, but the reading is unsure.', 'ocr_confidence');
  }
  if (r.startsWith('ocr_lang')) {
    return single('The image text is in a language the text-recognition tool is not set up for.', 'ocr_lang');
  }
  if (r.startsWith('placeholder_content_suspected') || r.startsWith('placeholder_suspected')) {
    return single(
      'The page shows placeholder text (such as "Lorem ipsum"), so it may be a template rather than real content.',
      'placeholder',
    );
  }
  if (r.startsWith('product_unavailable')) {
    return single('The page says the product is unavailable.', 'product_unavailable');
  }
  if (r.startsWith('mime_not_allowed')) {
    const mime = r.split(':')[1] ?? '';
    return single(
      mime === 'application/x-empty'
        ? 'The address returned an empty response (usually a tracking pixel), so there was nothing to collect.'
        : `This file type (${mime || 'unknown'}) is not one this run collects.`,
      `mime:${mime}`,
    );
  }
  if (r.startsWith('robots_disallow')) {
    return single(
      "The site's robots.txt asks automated tools not to visit this address, and this run respects it.",
      'robots',
    );
  }
  if (r.startsWith('age_or_audience_gate')) {
    return single(
      'An age or audience check (for example "Are you a financial professional?") covers the main content.',
      'gate:audience',
    );
  }
  if (r.startsWith('lead_gen_form_wall')) {
    return single('A sign-up form has to be filled in before the main content is shown.', 'gate:form');
  }
  if (r.startsWith('login_wall')) {
    return single('The main content is behind a login.', 'gate:login');
  }
  if (r.startsWith('soft_paywall')) {
    return single('A subscription or article-limit overlay covers the content.', 'gate:paywall');
  }
  if (r.startsWith('geo_pincode_modal')) {
    return single('The page asks for a location or postcode before showing its content.', 'gate:geo');
  }
  if (r.startsWith('soft_404')) {
    return single('The page loaded, but its content reads like a "page not found" message.', 'soft404');
  }
  if (r.startsWith('truncated_body') || r.startsWith('limit_hit')) {
    return single('The page was larger than the size limit, so only the first part was captured.', 'truncated');
  }
  if (r.startsWith('rate_limited')) {
    return single('The site asked us to slow down (too many requests), and the page was not loaded.', 'rate');
  }
  if (r.startsWith('frame_not_acquired:') || r.startsWith('frame_failed:') || r.startsWith('frame_blocked:')) {
    const url = r.slice(r.indexOf(':') + 1);
    return single(`An embedded frame from ${hostOf(url)} could not be loaded.`, `frame:${hostOf(url)}`);
  }
  if (r.startsWith('critical_tokens_changed')) {
    const lost = /lost=([^;]*)/.exec(r)?.[1];
    const added = /added=([^;]*)/.exec(r)?.[1];
    const parts = [lost ? `missing: ${lost}` : '', added ? `extra: ${added}` : ''].filter(Boolean).join('; ');
    return single(
      `Numbers or symbols differ between the page and our copy${parts ? ` (${parts})` : ''}.`,
      'critical_tokens',
    );
  }
  if (r.startsWith('obfuscated_font_suspected')) {
    return single('The page uses a scrambled font, so the text we read may not match what people see.', 'font');
  }
  if (r.startsWith('budget_exhausted') || r.endsWith('_budget_exhausted')) {
    return single('The run reached its limit (time, requests or data) before this page was finished.', 'budget');
  }
  if (r.startsWith('poison:')) {
    return single('Processing this page failed repeatedly, so it was stopped.', 'poison');
  }
  if (r.startsWith('evidence_missing')) {
    return single('Some of the saved proof for this page is missing, so it could not be re-checked.', 'evidence');
  }
  if (r.startsWith('settle_window_exhausted')) {
    return single('The page kept changing while we read it.', 'settle');
  }
  if (r.startsWith('render_failed') || r.startsWith('render:')) {
    return single('Opening the page in a real browser failed.', 'render_failed');
  }
  if (r.startsWith('transport:')) {
    return single('The connection to the site failed.', 'transport');
  }
  if (r.startsWith('extraction_timeout') || r.startsWith('extraction_failed') || r.startsWith('pdf_open_error') || r.startsWith('corrupt_image_payload')) {
    return single('The file could not be opened or read.', 'file_unreadable');
  }
  if (r === 'scheduled_not_started') {
    return single('The page was planned but the run ended before it started.', 'not_started');
  }
  if (r === 'excluded_at_plan') {
    return single('The page was left out when the run was planned.', 'excluded_plan');
  }

  // Block classifier reasons: <kind>:<vendor>:fetched_at=...:host_tier=...
  const block = /^([a-z_]+):([a-z0-9_-]+)/.exec(r);
  const blockKind = block?.[1] ?? r.split(':')[0] ?? '';
  const describe = BLOCK_KINDS[blockKind];
  if (describe) {
    const vendorKey = block?.[2] ?? '';
    const vendor = VENDORS[vendorKey] ?? (vendorKey ? humanize(vendorKey) : '');
    return single(describe(vendor ? ` (${vendor})` : ''), `block:${blockKind}`);
  }

  const info = issueInfo(gapType);
  return single(`${info.why}`, `other:${gapType}`);
}

export interface ReasonGroup {
  key: string;
  gapType: string;
  sentence: string;
  labels: string[];
  gaps: GapOut[];
  retryable: boolean;
}

/** Group a page's gaps by issue type and cause, most decisive issue first. */
export function groupGaps(gaps: GapOut[]): ReasonGroup[] {
  const groups = new Map<string, { gapType: string; text: ReasonText; labels: string[]; gaps: GapOut[] }>();
  for (const gap of gaps) {
    const text = describeReason(gap.gap_type, gap.reason);
    const key = `${gap.gap_type}|${text.group}`;
    const existing = groups.get(key);
    if (existing) {
      existing.gaps.push(gap);
      if (text.label && !existing.labels.includes(text.label)) existing.labels.push(text.label);
    } else {
      groups.set(key, { gapType: gap.gap_type, text, labels: text.label ? [text.label] : [], gaps: [gap] });
    }
  }
  return [...groups.entries()]
    .map(([key, g]) => ({
      key,
      gapType: g.gapType,
      sentence: g.gaps.length === 1 ? g.text.sentence : g.text.groupSentence(g.gaps.length),
      labels: g.labels,
      gaps: g.gaps,
      retryable: g.gaps.some((x) => x.retry_eligible),
    }))
    .sort((a, b) => rank(a.gapType) - rank(b.gapType) || b.gaps.length - a.gaps.length);
}

export function describeFinding(f: Finding): string {
  if (f.key === 'UNCONFIRMED_TEXT') {
    return f.total > 0
      ? `${f.unconfirmed} of ${f.total} pieces of text could not be double-checked against what the live page shows. They are usually parts that only appear after a click, such as tabs or pop-ups.`
      : 'Some text could not be double-checked against what the live page shows.';
  }
  return issueInfo(f.key).why;
}

// ---------------------------------------------------------------------------
// Warnings on a record
// ---------------------------------------------------------------------------

export function describeWarning(w: string): string {
  if (w === 'frames_from_source_dom_only') {
    return 'Embedded frames were read from the page code only, not from the live page.';
  }
  if (w.startsWith('render_not_run')) return 'The page was not opened in a real browser.';
  if (w.startsWith('status_lowered_by_gaps')) return 'The status was lowered because of the issues found.';
  if (w.startsWith('r6:')) return 'Text inside screenshots was not checked (no text-recognition tool).';
  if (w.startsWith('r8:')) return 'Images inside PDFs were not read (no text-recognition tool).';
  return humanize(w);
}

// ---------------------------------------------------------------------------
// Where content was found
// ---------------------------------------------------------------------------

export const LAYERS: Record<string, string> = {
  rendered_visible: 'Visible on the page',
  collapsed_published: 'Behind a click (FAQ, accordion, tab)',
  hidden: 'Hidden on the page',
  accessibility_only: 'For screen readers only',
  metadata: 'Page metadata (title, description)',
  source_only: 'In the page code, not shown',
  third_party_chrome: 'Third-party widget',
  ugc: 'User comments and reviews',
  icon_artifact: 'Icon text',
  paywalled_in_source: 'Behind a paywall',
  uncertain: 'Unclear',
  hidden_revision: 'Earlier version (tracked change)',
  design_evidence: 'Design reference',
};

/** Layers shown by default; the rest appear with "Include hidden text". */
export const VISIBLE_LAYERS = new Set(['rendered_visible', 'collapsed_published']);

export const REGIONS: Record<string, string> = {
  main_content: 'Main content',
  header: 'Header',
  hero: 'Top banner',
  nav_menu: 'Navigation menu',
  hamburger_menu: 'Mobile menu',
  mega_menu: 'Mega menu',
  breadcrumb: 'Breadcrumb',
  sidebar: 'Sidebar',
  footer: 'Footer',
  modal: 'Pop-up',
  popover: 'Pop-over',
  tooltip: 'Tooltip',
  accordion_panel: 'FAQ or accordion',
  tab_panel: 'Tab',
  carousel: 'Slider',
  card: 'Card',
  snippet: 'Snippet',
  palette: 'Colour palette',
  search: 'Search',
  form: 'Form',
  table: 'Table',
  cookie_banner: 'Cookie notice',
  chat_widget: 'Chat widget',
  ad_slot: 'Ad',
  document_metadata: 'Document properties',
  page_metadata: 'Page metadata',
  pdf_page: 'PDF page',
  pdf_table: 'PDF table',
  pdf_form: 'PDF form',
  pdf_annotation: 'PDF comment',
  image_text: 'Text in an image',
  unknown: 'Other',
};

export type AreaGroup = 'main' | 'navigation' | 'footer' | 'overlays' | 'metadata';

export const AREA_GROUPS: Record<AreaGroup, { label: string; help: string }> = {
  main: { label: 'Main content', help: 'The body of the page: text, tables, FAQs, tabs and cards.' },
  navigation: { label: 'Header and menus', help: 'Site header, navigation and mobile menus, breadcrumbs, search.' },
  footer: { label: 'Footer', help: 'Links and legal text at the bottom of every page.' },
  overlays: { label: 'Pop-ups and widgets', help: 'Pop-ups, tooltips, cookie notices, chat widgets and ads.' },
  metadata: { label: 'Page metadata', help: 'Title, description and document properties.' },
};

export const AREA_GROUP_ORDER: AreaGroup[] = ['main', 'navigation', 'footer', 'overlays', 'metadata'];
export const DEFAULT_AREA_GROUPS: AreaGroup[] = ['main'];

const REGION_GROUP: Record<string, AreaGroup> = {
  header: 'navigation',
  nav_menu: 'navigation',
  hamburger_menu: 'navigation',
  mega_menu: 'navigation',
  breadcrumb: 'navigation',
  search: 'navigation',
  footer: 'footer',
  modal: 'overlays',
  popover: 'overlays',
  tooltip: 'overlays',
  cookie_banner: 'overlays',
  chat_widget: 'overlays',
  ad_slot: 'overlays',
  page_metadata: 'metadata',
  document_metadata: 'metadata',
};

const ROLE_GROUP: Record<string, AreaGroup> = {
  nav: 'navigation',
  chrome: 'navigation',
  footer: 'footer',
};

/** Which filter group a block belongs to: its page area, else its role. */
export function areaGroup(block: Pick<Block, 'region' | 'role' | 'layer'>): AreaGroup {
  if (block.layer === 'metadata') return 'metadata';
  if (block.region) return REGION_GROUP[block.region] ?? 'main';
  return ROLE_GROUP[block.role] ?? 'main';
}

export function regionLabel(region: string | null): string {
  return region ? (REGIONS[region] ?? humanize(region)) : 'Not identified';
}

export const FORMATS: Record<string, string> = {
  html: 'Web page',
  pdf: 'PDF',
  image: 'Image',
  office_doc: 'Word document',
  spreadsheet: 'Spreadsheet',
  presentation: 'Slides',
  text: 'Text file',
  json: 'Text file',
  xml: 'Text file',
  audio: 'Audio',
  video: 'Video',
  other: 'Other',
};

export function formatLabel(format: string | null | undefined): string {
  if (!format) return 'Unknown';
  return FORMATS[format] ?? humanize(format);
}

export const TIERS: Record<string, string> = {
  T0_AUTHORIZED: 'Authorised access',
  T1_POLITE_HTTP: 'Standard request',
  T2_IMPERSONATED_HTTP: 'Browser-like request',
  T3_FIDELITY_BROWSER: 'Real browser',
  T4_PROXIED: 'Proxy (paid)',
  T5_MANAGED_UNBLOCKER: 'Proxy (paid)',
  T6_POLICY_GATED: 'Special approval (paid)',
};

export function tierLabel(tier: string | null | undefined): string {
  if (!tier) return 'Not recorded';
  return TIERS[tier] ?? humanize(tier);
}

export const CHANGES: Record<string, { label: string; tag: string }> = {
  new: { label: 'First capture', tag: 'cyan' },
  changed: { label: 'Changed since last run', tag: 'orange' },
  unchanged: { label: 'Unchanged (reused)', tag: 'default' },
  unknown: { label: 'Unknown', tag: 'default' },
};

export function changeLabel(change: string | null | undefined): string {
  if (!change) return 'Not compared';
  return CHANGES[change]?.label ?? humanize(change);
}

export const DATE_SOURCES: Record<string, string> = {
  'http:last-modified': "the website's server (Last-Modified header)",
  jsonld: "the page's structured data",
  meta: "the page's meta tags",
  pdf: "the PDF's properties",
  office: "the document's properties",
  exif: "the image's properties",
};

export function dateSourceLabel(source: string | null | undefined): string {
  if (!source) return '';
  return DATE_SOURCES[source] ?? DATE_SOURCES[source.split(':')[0] ?? ''] ?? humanize(source);
}

export const LINK_KINDS: Record<string, string> = {
  embeds: 'Embedded file',
  frames: 'Embedded frame',
  links_to: 'Linked download',
};

export const STOP_REASONS: Record<string, string> = {
  drained: 'Finished normally',
  budget_exhausted: "Stopped at the run's limit",
  cancelled: 'Cancelled',
};

// ---------------------------------------------------------------------------
// Pages table
// ---------------------------------------------------------------------------

export const PAGES = {
  title: 'Pages',
  subtitle: 'Every address in this run, with what we captured and what is missing.',
  allStatuses: 'All',
  site: 'Website',
  sitePlaceholder: 'All websites',
  type: 'Content type',
  typePlaceholder: 'All types',
  issue: 'Issue',
  issuePlaceholder: 'Any issue',
  onlyIssues: 'Only pages with issues',
  search: 'Search addresses and page text',
  clearFilters: 'Clear filters',
  columns: 'Columns',
  noIssues: 'None',
  issuesTotal: (n: number) => `${n} issues in total`,
  range: (from: number, to: number, total: number) => `${from}–${to} of ${total.toLocaleString()} ${total === 1 ? 'page' : 'pages'}`,
  emptyFiltered: 'No pages match these filters. Try clearing a filter or searching for something shorter.',
  emptyRun: 'This run has no pages yet.',
  col: {
    page: 'Page',
    status: 'Capture status',
    words: 'Words',
    issues: 'Issues',
    type: 'Content type',
    modified: 'Site last updated',
    captured: 'Captured on',
    change: 'Change',
  },
  colHelp: {
    words: 'Words of visible text we captured (menus and footer included).',
    issues: 'Things that may be missing or need a check on this page.',
    modified: 'When the website says the page was last updated.',
  },
  total: (n: number) => `${n.toLocaleString()} ${n === 1 ? 'page' : 'pages'}`,
} as const;

// ---------------------------------------------------------------------------
// Page detail
// ---------------------------------------------------------------------------

export const DETAIL = {
  tabs: {
    content: 'Content',
    issues: 'Issues',
    facts: 'Page facts',
    technical: 'Technical',
  },
  show: 'Show',
  includeHidden: 'Include hidden text',
  includeHiddenHelp: 'Text that is in the page but not shown to visitors (screen-reader text, metadata, hidden panels).',
  onlyUnconfirmed: 'Only text not confirmed',
  searchPage: 'Search within this page',
  copyVisible: 'Copy shown text',
  verified: 'Matched on the live page',
  notVerified: 'Not confirmed on the live page',
  notVerifiedShort: 'Not confirmed',
  repeated: (n: number) => `${n} repeated ${n === 1 ? 'piece' : 'pieces'} of text (the same menu or link twice, for example) are left out.`,
  shownCount: (shown: number, total: number) => `Showing ${shown.toLocaleString()} of ${total.toLocaleString()} pieces of text`,
  noBlocks: 'We have no text for this page.',
  noBlocksFiltered: 'No text matches these settings. Turn on more page areas above, or include hidden text.',
  noIssues: 'Nothing is missing from this page. Everything we were allowed to open was captured and checked.',
  canRetry: 'Can retry',
  canRetryHelp: 'Running the capture again may fix this.',
  technicalDetails: 'Technical details',
  whatToDo: 'What to do',
  items: 'Items',
  showFewer: 'Show fewer',
  showAll: (n: number) => `Show all ${n}`,
  stats: { words: 'Words', pieces: 'Pieces of text', issues: 'Issues' },
  untitled: '(no heading)',
  copySuccess: 'Shown text copied',
  facts: {
    requested: 'Address we asked for',
    final: 'Address we ended up on',
    sameAddress: 'Same as the address we asked for',
    aliases: 'Other addresses for this page',
    captured: 'Captured on',
    modified: 'Site last updated',
    modifiedSource: (s: string) => `according to ${s}`,
    published: 'First published',
    change: 'Change since last run',
    changeWhy: 'Why',
    previousRun: 'Compared with run',
    reused: 'Text reused from run',
    access: 'How we accessed it',
    fileType: 'File type',
    links: 'Files and frames found on this page',
    linksNone: 'None found.',
    inRun: 'Open in this run',
    warnings: 'Notes',
    notRecorded: 'Not recorded',
  },
  tech: {
    hint: 'Engine details for engineers. Turn off "Show technical names" in display settings to hide this tab.',
    statusVector: 'Status vector',
    inventory: 'Inventory counts',
    discovery: 'Discovery',
    warnings: 'Warnings',
    raw: 'Full record (JSON)',
    showRaw: 'Load the full record',
  },
} as const;

/** One plain sentence summarising the outcome of a page. */
export function outcomeSentence(row: PageRow, blockCount: number): string {
  const words = `${row.words.toLocaleString()} ${row.words === 1 ? 'word' : 'words'}`;
  const issues = `${row.issues} ${row.issues === 1 ? 'issue' : 'issues'}`;
  switch (row.badge) {
    case 'VERIFIED_WITHIN_SCOPE':
      return `We captured ${words} from this page and checked all of it against the live page.`;
    case 'PARTIAL':
      return blockCount > 0
        ? `We captured ${words}, but ${issues} mean part of the page may be missing.`
        : `We reached this address but could not read its content (${issues}).`;
    case 'NEEDS_REVIEW':
      return `We captured ${words}. ${issues.charAt(0).toUpperCase() + issues.slice(1)} ${row.issues === 1 ? 'needs' : 'need'} a person to confirm the result.`;
    case 'BLOCKED':
      return 'The website refused our visit, so nothing (or only part) of this page was captured.';
    case 'FAILED':
      return 'The page did not load, even after retries.';
    case 'EXCLUDED':
      return 'This address was skipped on purpose by the rules of this run.';
    case 'RUNNING':
      return 'This page is still being captured. This view refreshes on its own.';
    default:
      return `We captured ${words}.`;
  }
}

// ---------------------------------------------------------------------------
// Run overview and runs list
// ---------------------------------------------------------------------------

export const RUNS = {
  title: 'All runs',
  subtitle: 'Each run is one capture of a set of web pages. Open one to see what was captured.',
  empty:
    'No runs found. Produce one with the dry-run command (it writes a <name>.records.jsonl file), then start this server with --exports pointing at that folder.',
  emptyFolder: (dir: string) => `Looked in: ${dir}`,
  pages: (n: number) => `${n.toLocaleString()} ${n === 1 ? 'page' : 'pages'}`,
  pagesNoun: (n: number) => (n === 1 ? 'page' : 'pages'),
  fully: (pct: number) => `${pct}% fully captured`,
  issues: (n: number) => `${n.toLocaleString()} ${n === 1 ? 'issue' : 'issues'}`,
  open: 'Open run',
  noReports: 'No report files yet',
  running: 'Capture in progress',
  unreadable: (n: number) => `${n} ${n === 1 ? 'line' : 'lines'} of the file could not be read`,
} as const;

export const OVERVIEW = {
  title: 'Run overview',
  totalPages: 'Pages',
  totalPagesHelp: 'Addresses in this run',
  donutTitle: 'Capture status',
  topReasons: "Top reasons pages aren't fully captured",
  topReasonsEmpty: 'Every page was fully captured. Nothing to fix.',
  pagesAffected: (n: number) => `${n.toLocaleString()} ${n === 1 ? 'page' : 'pages'}`,
  retryable: (n: number) => `${n} can be retried`,
  contentFound: 'Content found',
  contentFoundHelp: 'Pages by the kind of file they are.',
  sites: 'Websites',
  access: 'How we accessed the pages',
  changes: 'Changes since last run',
  words: 'Words captured',
  capturedOn: 'Captured',
  duration: 'Run took',
  outcome: 'Run ended',
  seePages: 'See pages',
  pctOfPages: (pct: number) => `${pct}% of pages`,
} as const;

// ---------------------------------------------------------------------------
// Duplicates, contradictions, review, downloads
// ---------------------------------------------------------------------------

export const DUPLICATES = {
  title: 'Duplicate content',
  subtitle:
    'Groups of pages that share most of their main text (menus and footers are ignored). Large groups are often templates or copies.',
  groups: 'Groups of similar pages',
  pairs: 'Page pairs',
  groupTitle: (n: number) => `${n} pages share most of their text`,
  representative: 'Fullest copy',
  representativeHelp: 'The page in this group with the most text; a good one to keep.',
  overlap: 'Text shared with the group',
  overlapHelp: "How much of this page's text also appears on the other pages of the group.",
  sharedBlocks: 'Shared passages',
  similarity: 'Similarity',
  similarityHelp: 'How much of the two pages’ text is the same (100% = identical).',
  aInB: 'Of page A found in B',
  bInA: 'Of page B found in A',
  sharedText: 'Shared text',
  exact: 'Identical text',
  empty: (threshold: number) =>
    `No pages share more than ${threshold}% of their main text. Nothing looks duplicated.`,
  settings: (metric: string, threshold: number) =>
    `Pages are grouped when at least ${threshold}% of their text ${metric === 'containment' ? 'is contained in another page' : 'is the same'}.`,
  viewPair: 'Compare',
  pairTitle: 'Compare two pages',
  pageA: 'Page A',
  pageB: 'Page B',
} as const;

export const CONTRADICTIONS = {
  title: 'Contradictions',
  subtitle:
    'Statements on different pages that look like they disagree, for example two different prices or dates for what seems to be the same thing.',
  empty: 'No statements were found that contradict each other.',
  emptyFiltered: 'No contradictions match this filter.',
  filterLabel: 'How likely',
  all: 'All',
  statementA: 'Statement A',
  statementB: 'Statement B',
  why: 'Why it was flagged',
  context: 'Context compared',
  confidence: 'Confidence in the captured text',
  decision: 'Reviewer decision',
  undecided: 'Not reviewed yet',
  judgeOff: 'Checked with simple rules (numbers, dates, “not”); no language model was used.',
  judgeOn: 'Also checked by a language model.',
  score: 'Contradiction likelihood',
} as const;

export const BUCKETS: Record<string, { label: string; tag: string; help: string; order: number }> = {
  context_matched: {
    label: 'Likely a real conflict',
    tag: 'red',
    help: 'Both statements are about the same thing in the same context, but say different things.',
    order: 0,
  },
  context_unknown: {
    label: 'Worth a look',
    tag: 'gold',
    help: 'We could not tell whether both statements are about the same thing.',
    order: 1,
  },
  context_differs: {
    label: 'Probably fine',
    tag: 'default',
    help: 'The statements look like they are about different things (another product, date or audience).',
    order: 2,
  },
};

export const CONFIDENCE: Record<string, { label: string; tag: string }> = {
  high: { label: 'High', tag: 'green' },
  medium: { label: 'Medium', tag: 'gold' },
  low: { label: 'Low', tag: 'red' },
};

/** What a reviewer decided for a page in the review queue (engine values). */
export const REVIEW_ACTIONS: Record<string, string> = {
  resolved: 'Resolved',
  accept_as_is: 'Accept as it is',
  retry_later: 'Try again later',
  obtain_manually: 'Get the content by hand',
  approve_higher_tier: 'Approve stronger access',
  exclude: 'Leave out of the results',
};

export const SAVING = {
  reviewerLabel: 'Saving decisions as',
  reviewerPlaceholder: 'Your name',
  needName: 'Enter your name at the top of the page to save decisions.',
  saved: 'Decision saved.',
  cleared: 'Decision cleared.',
  by: (who: string, when: string) => `Saved by ${who}, ${when}`,
  carried: 'Saved decisions go into the next report for this run.',
} as const;

export const DECISIONS: Record<string, string> = {
  confirmed: 'Confirmed conflict',
  not_a_contradiction: 'Not a contradiction',
  context_differs: 'Different context',
};

const CONTEXT_FIELDS: Record<string, string> = {
  entity: 'Subject',
  product_or_variant: 'Product',
  geography: 'Region',
  audience: 'Audience',
  conditions: 'Conditions',
  codes: 'Codes (tickers, plan codes)',
  period: 'Time period',
};

export function describeContextField(name: string, value: string): { field: string; text: string; tag: string } {
  const field = CONTEXT_FIELDS[name] ?? humanize(name);
  if (value === 'match') return { field, text: 'Same', tag: 'green' };
  if (value === 'unknown') return { field, text: 'Unclear', tag: 'default' };
  const differs = /^differs\((.*)\)$/.exec(value);
  if (differs) {
    const [a, b] = (differs[1] ?? '').split('|');
    return { field, text: `Different: ${a ?? ''} vs ${b ?? ''}`, tag: 'orange' };
  }
  return { field, text: value, tag: 'default' };
}

export function describeFlag(flag: string): string {
  const numeric = /^numeric:([^:]+):(.*)!=(.*)$/.exec(flag);
  if (numeric) return `Different amounts: ${numeric[2]} vs ${numeric[3]}`;
  if (flag === 'negation_flip') return 'One statement says "not", the other does not';
  const date = /^date_conflict:(from|to):(.*)!=(.*)$/.exec(flag);
  if (date) return `Different ${date[1] === 'from' ? 'start' : 'end'} dates: ${date[2]} vs ${date[3]}`;
  return humanize(flag);
}

export const REVIEW = {
  title: 'Needs your review',
  subtitle: 'Pages where a person should decide what to do. The most serious are listed first.',
  empty: 'Nothing needs your review. Every page was captured and checked.',
  mainIssue: 'Main issue',
  whatToDo: 'What to do',
  otherIssues: (n: number) => `+${n} more`,
  decision: 'Your decision',
  noDecision: 'None yet',
  chooseAction: 'Choose what to do',
  note: 'Note',
  addNote: 'Add a note',
  editNote: 'Edit note',
  saveNote: 'Save note',
  engineSuggestion: 'Engine suggestion',
  count: (n: number) => `${n.toLocaleString()} ${n === 1 ? 'page' : 'pages'} to review`,
} as const;

export const DOWNLOADS = {
  title: 'Downloads',
  subtitle: 'Spreadsheets and files made from this run, for sharing or further analysis.',
  empty:
    'No report files were written for this run yet. Create them with: python -m src.modules.content_processor.cli report --records <run>.records.jsonl --out <run>_reports',
  download: 'Download',
  size: 'Size',
  updated: 'Updated',
  other: 'Other file from the run',
} as const;

// Report files are named `<run>_<report>` (older runs: just `<report>`).
const FILE_DESCRIPTIONS: { match: RegExp; title: string; text: string }[] = [
  { match: /(?:^|_)project_report\.xlsx$/, title: 'Project report', text: 'One workbook for the whole run: every page with its content, whether it was fully extracted, the share confirmed and the confidence; and, for every page, the other pages that carry the same text and how much.' },
  { match: /(?:^|_)r1_url_content\./, title: 'Page content', text: 'One row per page: its status, word count, issues and all of its captured text.' },
  { match: /(?:^|_)review_queue\./, title: 'Review list', text: 'Pages that need a decision, with empty columns for your action and notes.' },
  { match: /(?:^|_)r2_overlap\./, title: 'Duplicate content (workbook)', text: 'Both duplicate-content sheets: groups of similar pages and page pairs.' },
  { match: /(?:^|_)r2a_overlap_groups\./, title: 'Duplicate content: groups', text: 'Each group of similar pages, one row per page, with how much text it shares.' },
  { match: /(?:^|_)r2b_overlap_pairs\./, title: 'Duplicate content: pairs', text: 'Every pair of similar pages with similarity scores and shared passages.' },
  { match: /(?:^|_)r4_contradictions\./, title: 'Contradictions', text: 'Statements that may disagree, side by side, with a column for your decision.' },
  { match: /(?:^|_)explorer\.html$/, title: 'Offline page viewer', text: 'The older single-file viewer for this run; opens in a browser without this server.' },
  { match: /(?:^|_)manifest\.json$/, title: 'Report summary', text: 'Counts and settings used to make these reports (for engineers).' },
];

const FILE_KINDS: Record<string, string> = {
  xlsx: 'Excel',
  csv: 'CSV',
  jsonl: 'JSON lines',
  json: 'JSON',
  html: 'Web page',
};

export function describeFile(name: string): { title: string; text: string; kind: string } {
  const ext = name.split('.').pop()?.toLowerCase() ?? '';
  const found = FILE_DESCRIPTIONS.find((d) => d.match.test(name));
  return {
    title: found?.title ?? name,
    text: found?.text ?? DOWNLOADS.other,
    kind: FILE_KINDS[ext] ?? ext.toUpperCase(),
  };
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

/** Fallback for engine names without an entry: `SOME_NAME` -> "Some name". */
export function humanize(value: string): string {
  const text = value.replace(/[_:]+/g, ' ').replace(/\s+/g, ' ').trim().toLowerCase();
  return text ? text.charAt(0).toUpperCase() + text.slice(1) : value;
}

export function formatBytes(n: number): string {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
}

export function formatDate(iso: string | null | undefined, withTime = false): string {
  if (!iso) return '';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  // one spelling everywhere ("2 Nov 2026"), whatever language the browser is set to
  return d.toLocaleString('en-GB', withTime
    ? { year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }
    : { year: 'numeric', month: 'short', day: 'numeric' });
}

export function formatDuration(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined) return '';
  if (seconds < 60) return `${Math.round(seconds)} s`;
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes} min`;
  return `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
}

/** App module 1: the Content Scraper (projects, URL list, scraping, reports). */
/** A rough duration: 'under a minute', '25 min', '3 h 20 min'. */
export function roughDuration(seconds: number): string {
  if (seconds < 60) return 'under a minute';
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes} min`;
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return m ? `${h} h ${m} min` : `${h} h`;
}

/** The project's "Project reports" tab: duplication and contradictions across the client's websites. */
export const PROJECT_REPORTS = {
  tab: 'Project reports',
  title: 'Duplication and contradictions across the client’s websites',
  intro:
    'One report for the whole project, from the latest finished scrape of each of the client’s websites (the main website and its brands). Nothing is scraped again, and no AI model is used.',
  websites: 'Websites this report reads',
  noScrape: 'No finished scrape yet',
  pages: (n: number) => `${n.toLocaleString()} page${n === 1 ? '' : 's'}`,
  scrapeOf: (when: string) => `Scrape of ${when}`,
  mainSite: 'Main website',
  brand: 'Brand',
  competitor: 'Competitor',
  competitorNote: 'Read only when you tick “Include competitors”: each on its own sheets, never mixed into the client’s contradictions.',
  includeCompetitors: 'Include competitors (separate workbook)',
  build: 'Build project report',
  building: 'Building the report…',
  buildingNote: (since: string) =>
    `Building since ${since}. Large websites take a few minutes; you can leave this page and come back.`,
  failed: 'The last build failed',
  needScrape: 'Scrape at least one of the client’s websites first.',
  built: 'Building the project report…',
  latest: 'Latest report',
  older: 'Earlier reports',
  builtOn: (when: string) => `Built ${when}`,
  downloadAll: 'Download all (zip)',
  none: 'No project report yet. Build one when the client’s websites have been scraped.',
  counts: {
    contradictions: 'Topics stated differently',
    high: 'of them High severity',
    condition: 'Differ by condition',
    timeBound: 'Time-bound figures',
    duplicates: 'Duplicate page pairs',
    across: 'across websites',
    semantic: 'Same content, different words',
    semanticHubs: (n: number) => `${n} topic hub${n === 1 ? '' : 's'}`,
    semanticSkipped: 'Not built: ',
  },
  files: {
    contradictions_by_topic_xlsx: 'Contradictions by topic (Excel): Topic, Version A and B, where each appears, severity, recommended action, approved answer',
    contradictions_by_topic_csv: 'Contradictions by topic (CSV, main sheet only)',
    contradictions_by_topic_jsonl: 'Contradictions by topic, every version and place (JSONL, for tools)',
    project_report_xlsx:
      'Project report (Excel): every page with its whole content, and matching content between pages with the shared text (the same report each scrape writes, for all the client’s websites)',
    duplication_xlsx: 'Duplication (Excel): near-duplicate pages (80%+) and groups, with the website of each page',
    semantic_similarity_xlsx:
      'Semantic similarity (Excel): pages that say the same thing in different words, tiered Identical / Copy / High / Moderate on their own content, with recurring series, repeated blocks, topic hubs and flags',
    semantic_similarity_json: 'Semantic similarity, the same sheets as data (JSON, for tools and other download formats)',
    statement_contradictions_xlsx:
      'Statement contradictions (Excel): statements on two or more pages that say different things about the same subject, with outdated pages still live, superseded and conditional statements set aside, and every breaking point',
    statement_contradictions_json: 'Statement contradictions, the same sheets as data (JSON)',
    competitors_xlsx: 'Competitors (Excel): each competitor’s own contradictions and duplicate pages',
    manifest_json: 'What was used and the counts (JSON)',
  } as Record<string, string>,
  about: 'Report',
  file: 'File',
  size: 'Size',
  download: 'Download',
  whatsIn:
    'Contradictions: the same topic stated with different values (times, amounts, percentages, ages, phone numbers, emails). Versions that differ by state, audience, product code or brand, and figures from news and press pages, are on their own sheets.',
};

/** Which project-report file this is, by the end of its name. */
export function projectReportKind(name: string): string {
  for (const [key, text] of Object.entries(PROJECT_REPORTS.files)) {
    const ending = key.replace(/_(xlsx|csv|jsonl|json)$/, '.$1');
    if (name === ending || name.endsWith(`_${ending}`)) return text;
  }
  return name;
}

export const QUEUE = {
  nav: 'Scrape queue',
  title: 'Scrape queue',
  subtitle:
    'One scrape runs at a time for everyone; the others wait here in the order they were started. Projects and addresses are not limited.',
  running: 'Scraping now',
  waiting: 'Waiting in line',
  ready: 'Their turn came: waiting to be started',
  nothingRunning: 'Nothing is being scraped right now.',
  nobodyWaiting: 'Nobody is waiting.',
  project: 'Project',
  website: 'Website',
  startedBy: 'Started by',
  position: 'Place',
  addresses: 'Addresses',
  wait: 'Starts in about',
  whenTurn: 'When its turn comes',
  auto: 'Starts by itself',
  notify: (to: string) => `Emails ${to}, then waits`,
  doneMail: (to: string) => `Emails ${to} when done`,
  progress: (done: number, total: number) => `${done.toLocaleString()} of ${total.toLocaleString()} pages`,
  turnSince: 'Turn came',
  estimate: (spu: number) =>
    `Waits are estimated from recent scrapes: about ${spu.toFixed(0)} seconds per address.`,
  open: 'Open',
  // the start dialog
  dialogTitle: (what: string) => `Start scraping: ${what}`,
  freeNow: 'Nothing else is being scraped: it starts right away.',
  ahead: (n: number, wait: string) =>
    `${n} ${n === 1 ? 'scrape is' : 'scrapes are'} ahead in the queue (about ${wait}). One scrape runs at a time for everyone.`,
  onTurn: 'When its turn comes',
  onTurnAuto: 'Start automatically',
  onTurnAutoHelp: 'It starts by itself as soon as the scrape before it ends.',
  onTurnNotify: 'Email me, and I start it',
  onTurnNotifyHelp: (hours: number) =>
    `You get an email when it is your turn; the queue goes on meanwhile. When you press Start it runs next. Not started within ${hours} hours, it is cancelled.`,
  email: 'Your email',
  emailPlaceholder: 'name@company.com',
  emailRequired: 'Give an email address to be told by email.',
  emailWhenDone: 'Also email me when it finishes',
  emailNotSent:
    'Email is not set up on this server yet: messages are saved on the server for the administrator instead of being sent.',
  queueIt: 'Add to the queue',
  startNow: 'Start now',
  // a run of this website
  inLine: (position: number, wait: string) =>
    position === 1 ? `Next in line (in about ${wait}).` : `Number ${position} in line (in about ${wait}).`,
  yourTurn: 'Its turn has come.',
  yourTurnText: 'Press Start to scrape it now: it runs before the scrapes waiting in line.',
  startReady: 'Start',
};

export const LITE = {
  title: 'Lite scan (big competitor websites)',
  help:
    'Instead of scraping every page, read the website’s sitemap and scrape a sample: pages that rank in the search data, core pages (pricing, products, the home page) and a few pages from every section. Up to 150 pages, plain downloads only, free. The rest of the sitemap is counted in the theme map as "inferred", and every gap says what it is based on.',
  start: 'Run a lite scan',
  needsUnlock: 'Unlock the project to run a lite scan.',
  queued: (sampled: number, inventory: number) =>
    `Lite scan queued: ${sampled.toLocaleString()} pages of about ${inventory.toLocaleString()}.`,
  tag: 'Lite scan',
  latest: (when: string, basis: string) => `Latest: ${when}, ${basis}.`,
  sitemapNote: (note: string) => `Sitemap: ${note}.`,
  focus: 'Focused scan (key pages only)',
  focusHelp:
    'Scrapes only the pages that matter now: the home page, the pages that rank in the search data and the pages most linked from other websites (up to 20). A minute or two once its turn in the queue comes.',
  focusQueued: (n: number) => `Focused scan queued: ${n.toLocaleString()} key pages.`,
  section: 'Section',
  pages: 'Pages in sitemap',
  sampled: 'Sampled',
};

export const REVIEW_TAB = {
  tab: 'Review',
  intro:
    "Check the engine's verdict on each page of a scrape. Approve it when it is right; reject it with a reason and what should happen next. Every decision is kept with who made it and when, and the next scrape and the reports follow it.",
  noScrape: 'No finished scrape to review yet.',
  website: 'Website',
  scrape: 'Scrape',
  yourName: 'Your name',
  nameFirst: 'Type your name first: it is saved with each decision.',
  roleNeeded: 'Reviewing needs the reviewer, editor or admin role.',
  unlockNeeded: 'Unlock the project to record decisions.',
  show: { attention: 'Needs attention', undecided: 'Not decided', decided: 'Decided', all: 'All pages' } as Record<string, string>,
  files: 'Include files and images',
  summary: (open: number, approved: number) => `${open} not decided · ${approved} approved`,
  nothing: 'Nothing to show with these filters.',
  page: 'Page',
  verdict: "Engine's verdict",
  issues: 'Issues',
  decision: 'Decision',
  undecided: 'Not decided',
  approved: 'Approved',
  rejected: 'Rejected',
  cleared: 'decision removed',
  approve: 'Approve',
  reject: 'Reject',
  clear: 'Undo',
  saved: 'Decision saved.',
  history: 'History',
  byWhen: (who: string, when: string) => `${who}, ${when}`,
  rejectTitle: 'Reject the verdict',
  reason: 'Why',
  reasonNeeded: 'Say why the verdict is wrong.',
  reasonPlaceholder: 'For example: the rate table at the bottom is missing',
  nextStep: 'What should happen next',
  nextStepNeeded: 'Choose what happens next.',
  nextSteps: {
    scrape_again: 'Scrape again',
    obtain_manually: 'Get it by hand',
    exclude: 'Exclude from reports',
  } as Record<string, string>,
  nextStepHelp: {
    scrape_again: 'the next scrape of this website captures the page again in full',
    obtain_manually: 'someone collects the content by hand',
    exclude: 'the page is left out of the project reports',
  } as Record<string, string>,
};

export const AUTH = {
  signInTitle: 'Sign in',
  signInHelp: 'Use the user name and password an admin gave you.',
  username: 'User name',
  password: 'Password',
  signIn: 'Sign in',
  required: 'Required',
  current: 'Current password',
  newPassword: 'New password',
  again: 'New password again',
  mismatch: 'The two passwords differ.',
  passwordRule: (n: number) => `At least ${n} characters.`,
  savePassword: 'Save the new password',
  passwordSaved: 'Password changed. Your other devices were signed out.',
  firstPasswordTitle: (name: string) => `Welcome, ${name}`,
  firstPasswordHelp:
    'An admin set a temporary password for you. Choose your own to continue; nobody else will know it.',
  userMenu: 'Your account',
  signedInAs: (user: string, role: string) => `Signed in as ${user} (${role})`,
  changePassword: 'Change password',
  signOut: 'Sign out',
  accountsNav: 'Accounts',
  adminsOnly: 'Only admins can manage accounts.',
  accountsIntro:
    'Everyone who can sign in. Viewers read and download; reviewers also approve or reject verdicts and findings; editors also change projects, scrape and run analyses; admins also manage accounts and delete projects. A new or reset password is temporary: the person chooses their own at their next sign-in, and changing a role or disabling an account signs them out everywhere.',
  roles: { viewer: 'Viewer', reviewer: 'Reviewer', editor: 'Editor', admin: 'Admin' } as Record<string, string>,
  roleHelp: 'Viewer: read and download. Reviewer: also review. Editor: also change projects. Admin: also accounts.',
  addTitle: 'Add an account',
  addHelp: 'Give the person their user name and this temporary password; they choose their own when they first sign in.',
  add: 'Add',
  added: (u: string) => `${u} can now sign in.`,
  name: 'Name',
  role: 'Role',
  status: 'Status',
  usernameRule: '2-40 characters: letters, digits, dots, dashes or underscores.',
  tempPassword: 'Temporary password',
  reset: 'Reset password',
  resetTitle: (name: string) => `New temporary password for ${name}`,
  resetHelp: 'They are signed out everywhere and choose their own password at their next sign-in.',
  resetDone: 'Password reset.',
  disabled: 'Disabled',
  waitingFirstSignIn: 'Waiting for first sign-in',
  active: 'Active',
  lastSignIn: 'Last sign-in',
  never: 'Never',
  enabled: 'Can sign in',
  noRole: (role: string) => `Your role (${role}) cannot change projects.`,
};

export const PROJECTS = {
  nav: 'Projects',
  module: 'Content Scraper',
  title: 'Projects',
  subtitle:
    'Each project holds a list of web addresses to scrape and the reports of every scrape. Anyone can look; only the person with the project password can change it.',
  newProject: 'New project',
  empty: 'No projects yet. Create one to start scraping.',
  open: 'Open',
  owner: 'Owner',
  client: 'Client',
  created: 'Created',
  urls: (n: number) => `${n.toLocaleString()} ${n === 1 ? 'address' : 'addresses'}`,
  noRunYet: 'Not scraped yet',
  form: {
    title: 'Create a project',
    name: 'Project name',
    namePlaceholder: 'For example: Flynn’s print security blog',
    owner: 'Your name',
    client: 'Client name',
    password: 'Project password',
    passwordHelp: 'At least 8 characters. Only people who know it can change this project.',
    confirm: 'Repeat the password',
    mismatch: 'The two passwords are not the same.',
    create: 'Create project',
    required: 'Please fill this in.',
    tooShort: 'Use at least 8 characters.',
    confidential: 'Confidential project',
    confidentialHelp:
      'Confidential: page text from this project is never sent to Claude or shown to Claude Desktop; only counts and names.',
  },
  lock: {
    locked: 'View only',
    unlocked: 'You can make changes',
    unlock: 'Unlock to make changes',
    lockAgain: 'Lock',
    title: 'Unlock this project',
    text: 'Enter the project password. Changes stay allowed in this browser tab for 8 hours.',
    password: 'Password',
    submit: 'Unlock',
    needed: 'Unlock the project to change it.',
  },
  tabs: { urls: 'Web addresses', scrape: 'Scraping', reports: 'Reports', settings: 'Project' },
  addTitle: 'Add web addresses',
  pasteLabel: 'Paste addresses, one per line',
  pastePlaceholder: 'https://www.example.com/page-one\nhttps://www.example.com/page-two',
  addButton: 'Add to the list',
  importButton: 'Import from your device',
  importHelp: 'A .txt, .csv or .xlsx file. Web addresses are found in any column.',
  importResult: (r: { added: number; already_present: number; duplicates_in_input: number; rejected: number }) =>
    `${r.added.toLocaleString()} added · ${r.already_present.toLocaleString()} already in the list · ${r.duplicates_in_input.toLocaleString()} repeated · ${r.rejected.toLocaleString()} not usable`,
  rejectedTitle: 'Not added',
  listTitle: (n: number) => `The list (${n.toLocaleString()})`,
  search: 'Search the list',
  remove: 'Remove',
  removeSelected: (n: number) => `Remove ${n.toLocaleString()} selected`,
  removeAll: 'Remove all',
  removeAllConfirm: 'Remove every address from this project? The reports of earlier scrapes are kept.',
  added: 'Added',
  start: 'Start scraping',
  startHelp: (n: number) =>
    `Scrapes all ${n.toLocaleString()} addresses in batches of 25. Pages scraped before and unchanged since are reused, so a repeat scrape is quicker. Free access only.`,
  noUrls: 'Add web addresses first.',
  cancel: 'Cancel',
  cancelConfirm: 'Stop this scrape? Everything captured so far is kept, and you can continue it later.',
  resume: 'Continue',
  resumeHelp:
    'Continue from where it stopped. Pages already captured are not requested again; pages that ended blocked or failed get one more try.',
  progress: (done: number, total: number) => `${done.toLocaleString()} of ${total.toLocaleString()} pages done`,
  batches: (done: number, total: number) => `Batch ${Math.min(done + 1, total)} of ${total}`,
  history: 'Earlier scrapes',
  status: {
    queued: 'Waiting',
    ready: 'Your turn',
    running: 'Scraping',
    finished: 'Finished',
    failed: 'Failed',
    cancelled: 'Cancelled',
    interrupted: 'Interrupted',
  } as Record<string, string>,
  startedBy: 'Started by',
  started: 'Started',
  finished: 'Finished',
  pages: 'Pages',
  results: 'Results',
  reportsFor: 'Reports of',
  downloadAll: 'Download all (zip)',
  noReports: 'No reports yet: they appear here when a scrape finishes.',
  file: 'File',
  size: 'Size',
  download: 'Download',
  deleteTitle: 'Delete this project',
  deleteText:
    'Deletes the project, its address list and the reports of every scrape. This cannot be undone. Enter the password to confirm.',
  deleteButton: 'Delete project',
  deleted: 'Project deleted',
  saved: 'Saved',
  backToProjects: 'All projects',
  sites: {
    title: 'Websites',
    client: 'Client',
    competitor: 'Competitor',
    count: (n: number) => `${n} ${n === 1 ? 'website' : 'websites'}`,
    clientWebsite: "Client's website",
    clientWebsitePlaceholder: 'For example: flynns.com',
    competitors: 'Competitors',
    competitorsHelp:
      "Who does the client compete with? Name its main competitors: every module compares the client with them. Each competitor gets its own address list, scrapes, reports and knowledge, stored separately. The engine also suggests competitors from the search data later.",
    noCompetitorsTitle: 'No competitors yet',
    noCompetitorsText:
      "Every module compares the client with its competitors. Add the ones you know now, or create the project without them: once search data is added, the Research tab suggests competitors (from Semrush and the search results) for you to add.",
    addCompetitorNow: 'Add a competitor',
    createWithout: 'Create without competitors',
    addCompetitor: 'Add a competitor',
    competitorName: 'Competitor name',
    competitorWebsite: 'Website',
    remove: 'Remove website',
    removeConfirm:
      'Remove this website with its address list, scrapes and reports? This cannot be undone.',
    addTitle: 'Add a website',
    addWebsite: 'Add a website',
    noDomain: 'Website address not set yet: it is learned from the first addresses added.',
    mainWebsite: "Client's main website",
    clientBrand: "Client's website",
    brands: "The client's other websites or brands",
    brandsHelp:
      "Optional. Other websites of the same client (brands, regions, product sites). They are the client's side: never compared with one another as competitors, in this project or any other.",
    addBrand: 'Add a website of the client',
    brandName: 'Brand or website name',
    brandWebsite: 'Brand website',
    note: 'Note',
    notePlaceholder: 'What is this website? For example: B2B brand for hospitals, US only',
    notePlaceholderShort: 'Note (optional)',
    tags: 'Tags',
    tagsPlaceholder: 'Type a tag and press Enter: brand, US, B2B...',
    kind: 'This website is',
    kindCompetitor: 'A competitor',
    kindClient: 'Another website or brand of the client',
    kindClientHelp: "Never treated as a competitor of the client's other websites.",
    sameDomainHelp:
      'One domain with several websites? Give each its own subdomain or section, for example brand.client.com or client.com/brand.',
    edit: 'Edit website',
    editTitle: 'Edit website',
    save: 'Save',
    noNote: 'No note yet. A short note says what this website is.',
    mainLocked: "The client's main website is always the client's.",
  },
  anySite: {
    button: 'Add a list for all websites',
    title: 'One list for all websites',
    text: 'Paste or import addresses of several websites at once. Each address goes to the website of its domain.',
    result: (r: { site_name: string; added: number }) => `${r.site_name}: ${r.added.toLocaleString()} added`,
    unknown: (domain: string, n: number) =>
      `${domain}: ${n.toLocaleString()} ${n === 1 ? 'address' : 'addresses'} not added. This website is not in the project; add it as a website first.`,
  },
  startAll: 'Scrape all websites',
  startAllHelp: 'Starts a scrape for every website that has addresses. Each website is scraped and stored on its own.',
  knowledge: {
    building: 'Preparing for search',
    ready: 'Searchable',
    failed: 'Not searchable',
  } as Record<string, string>,
  ask: {
    tab: 'Search all websites',
    placeholder: 'For example: secure print release',
    websites: 'Search in',
    sideBySide: 'Best passage of each website, side by side',
    empty: 'Nothing found for these words in the chosen websites.',
    notReady: 'Scrape the websites first: they become searchable when a scrape finishes.',
    skipped: (site: string, reason: string) => `${site} was not searched: ${reason}`,
    from: 'From',
    scopeLabel: 'Which websites',
    everyCompetitor: 'Client and all its competitors, from every project',
    thisProject: "Only this project's websites",
    everyCompetitorHelp:
      "The client's other websites and brands are included as the client's side, never as competitors. Every project that names the client's website, or lists it as a competitor, adds its websites here. Each website is searched once, in its most recent scrape.",
    considered: (names: string[]) => `Websites considered: ${names.join(', ')}`,
    otherProject: (name: string) => `from project ${name}`,
    around: (count: number, complete: boolean) =>
      `Text around this passage (${count} ${count === 1 ? 'part' : 'parts'}${complete ? ', whole section' : ''})`,
    noClientDomain: "Add the client's website address to search its competitors across projects.",
  },
  about: 'What it is',
  /** What each report file is, matched on the end of its name; the first match wins. */
  reportKinds: [
    ['_project_report.xlsx', 'Start here: every page with its content, how completely it was captured, and which pages share text'],
    ['_r1_url_content.xlsx', 'The full content of every page, one row per page (Excel)'],
    ['_r1_url_content.csv', 'The full content of every page (CSV)'],
    ['_review_queue.xlsx', 'Pages that need a person to check them, most serious first (Excel)'],
    ['_review_queue.csv', 'Pages that need a person to check them (CSV)'],
    ['_r2_overlap.xlsx', 'Duplicate and near-duplicate content across pages (Excel)'],
    ['_r2a_overlap_groups.csv', 'Groups of pages that share text (CSV)'],
    ['_r2b_overlap_pairs.csv', 'Pairs of pages that share text (CSV)'],
    ['_r4_contradictions.xlsx', 'Statements that may contradict each other across pages (Excel)'],
    ['_r4_contradictions.csv', 'Possible contradictions (CSV)'],
    ['_explorer.html', 'Browse every page and its content offline, in a web browser'],
    ['.jsonl', 'The same data for other tools (JSON lines)'],
    ['_manifest.json', 'Technical summary of the run'],
  ] as [string, string][],
  /** The live view of a scrape: its batches, the pages of a batch and the batch log. */
  progressView: {
    title: 'Batches and pages',
    help: 'A scrape works through its addresses in batches. Click a batch to see its pages, the stage each one reached and how much of its content was captured.',
    earlier: 'Batches and pages of earlier scrapes',
    batch: 'Batch',
    state: 'State',
    pagesDone: 'Pages done',
    results: 'Results',
    attempt: 'Try',
    attemptOf: (n: number) => `try ${n}`,
    started: 'Started',
    states: {
      waiting: 'Waiting',
      running: 'Scraping',
      done: 'Done',
      retrying: 'Trying again',
    } as Record<string, string>,
    inProgress: (p: { pages: number; fetched: number; rendered: number }) =>
      `${p.fetched} of ${p.pages} downloaded · ${p.rendered} rendered`,
    pagesOf: (n: number) => `Pages of batch ${n}`,
    pickBatch: 'Click a batch to see its pages.',
    url: 'Page',
    stage: 'Stage',
    stages: {
      queued: 'Waiting',
      downloaded: 'Downloaded',
      rendered: 'Rendered in a browser',
      done: 'Done',
    } as Record<string, string>,
    result: 'Result',
    notYet: 'Not finished yet',
    earlierTry: (n: number) => `Result of try ${n}; being done again`,
    completeness: 'Content captured',
    completenessHelp:
      'Of the main-content blocks found on the page, the share whose text was verified as captured. Menus, footers and other page furniture are not counted. A dash means no main content was found, for example an image file or a blocked page.',
    noCompleteness: '—',
    reason: 'Why',
    gaps: 'Open issues',
    /** The first clause of the engine's reason, in plain words; anything else is shown as written. */
    reasons: {
      rendered: 'Rendered in a browser',
      fetched: 'Downloaded',
      'unchanged:http_304_not_modified': 'Unchanged since the last scrape',
      image_extracted: 'Image file',
      document_extracted: 'Document file',
      'robots_disallow:parsed': 'The website asks robots not to read it',
      lead_gen_form_wall: 'Behind a form',
      login_wall: 'Behind a login',
      paywall: 'Behind a paywall',
      interactive_captcha: 'A human check (CAPTCHA) stood in the way',
      transport_error: 'The website did not answer',
      http_404: 'Page not found (404)',
      http_403: 'Access refused (403)',
      http_429: 'The website asked us to slow down (429)',
      http_5xx: 'The website had an error',
    } as Record<string, string>,
    liveLog: 'Live log',
    logTitle: (batch: number, attempt: number) => `Log of batch ${batch}, try ${attempt}`,
    logHelp: 'What the scraper reports while it works on this batch, newest at the bottom.',
    pause: 'Pause',
    follow: 'Follow',
    levels: { all: 'Everything', problems: 'Problems only' },
    logEmpty: 'Nothing reported yet.',
    logMissing: 'This batch has no log yet.',
    logNoBatch: 'The log opens once a batch is running.',
    /** The engine's log messages in plain words; others are shown with their underscores removed. */
    logMessages: {
      run_execution_started: 'The batch started',
      run_execution_finished: 'The batch finished',
      explore_click_failed: 'A control on the page could not be clicked',
      image_open_error: 'An image could not be opened',
      capture_not_reused: 'A saved copy could not be reused; the page is requested again',
      capture_save_failed: 'A copy could not be saved; the scrape goes on',
      fetch_failed: 'A download failed',
      render_failed: 'A browser render failed',
      robots_disallow: 'Skipped: the website asks robots not to read it',
      host_backoff: 'Waiting before asking this website again',
      budget_stopped: 'Stopped by the budget',
    } as Record<string, string>,
  },
  confidential: {
    title: 'Confidentiality',
    label: 'Confidential project',
    help: 'Confidential: page text from this project is never sent to Claude or shown to Claude Desktop; only counts and names.',
    on: 'Confidential',
    off: 'Not confidential',
    onHelp:
      'Claude cards that send text to Claude are refused for this project (the context pack still works for a person), and Claude Desktop sees only counts, names, themes, rankings and findings. Downloads in the app are not affected.',
    offHelp: 'Page text from this project may go to Claude when Claude is switched on, and Claude Desktop can read its pages.',
    tag: 'Confidential',
  },
};

/** A log message as a sentence a person can read. */
export function describeLogMessage(message: string): string {
  const known = PROJECTS.progressView.logMessages[message];
  if (known) return known;
  const words = message.replace(/[_.]+/g, ' ').trim();
  return words ? words.charAt(0).toUpperCase() + words.slice(1) : message;
}

/** The first clause of a page's reason in plain words. */
export function describeStageReason(reason: string): string {
  if (!reason) return '';
  const known = PROJECTS.progressView.reasons[reason];
  if (known) return known;
  const head = reason.split(':')[0] ?? reason;
  return PROJECTS.progressView.reasons[head] ?? reason.replace(/_/g, ' ');
}

export function reportKind(name: string): { rank: number; text: string } {
  const index = PROJECTS.reportKinds.findIndex(([end]) => name.endsWith(end));
  const kind = PROJECTS.reportKinds[index];
  return kind ? { rank: index, text: kind[1] } : { rank: 99, text: '' };
}


/** Senior Analyst Action Cards: the project's "Analyst cards" tab. */
export const ANALYST = {
  tab: 'Analyst cards',
  intro:
    'Ready-made analyses a senior SEO analyst would run on this project. Choose a card: it fills in the websites from the project, gathers the data, and (with Claude) writes the deliverable. Every statement must cite the pages it comes from, and the engine checks each citation and quote.',
  modules: {
    content: 'Content',
    theming: 'Themes and topics',
    research: 'Keyword research',
    monitoring: 'Monitoring',
    gap: 'Gap analysis',
    geo: 'AI answers (GEO)',
    playground: 'Across modules',
  } as Record<string, string>,
  needs: (modules: string[]) =>
    `Needs the ${modules.map((m) => (m === 'research' ? 'Research (Semrush)' : m)).join(', ')} module, which is not built yet.`,
  deliverable: 'Produces',
  open: 'Use this card',
  inputs: 'Inputs',
  inputHelp: {
    website: 'A website of this project (or one it competes with in another project).',
    url: 'A full page address on one of the project’s websites.',
  },
  defaultClient: 'The client’s website',
  defaultCompetitors: 'All competitor websites of the project',
  optional: 'optional',
  backend: 'How to run it',
  backends: {
    pack: 'Context pack (free; nothing is sent anywhere)',
    claude: 'Claude writes the deliverable (paid; must be switched on)',
    claude_desktop: 'Written in Claude Desktop',
  } as Record<string, string>,
  backendHelp: {
    pack: 'Writes the full brief with the data gathered for it, as a file you can give to Claude yourself where your data policy allows.',
    claude:
      'Sends the brief and the data to Claude, which may look up more on the project’s websites. Spending is capped per run, day and month. Refused until Claude is switched on and a monthly cap is set.',
  } as Record<string, string>,
  check: 'Check',
  checking: 'Checking…',
  ready: 'Ready to run.',
  notReady: 'This card cannot run yet:',
  warnings: 'Worth knowing:',
  notScraped: 'Not scraped',
  notScrapedHelp:
    'These competitors run on their search, backlink and GA4 data only, and their key pages are read live. Every statement about them is marked "not scraped". A focused scan adds their key pages to the project.',
  focusScan: 'Start a focused scan',
  focusQueued: (name: string, n: number) => `Focused scan of ${name} queued: ${n.toLocaleString()} key pages.`,
  run: 'Run',
  started: 'The card is running. It appears in the list below.',
  needsUnlock: 'Unlock the project with its password to run cards.',
  runsTitle: 'Card runs',
  noRuns: 'No card has been run for this project yet.',
  desktopHow: 'Written in Claude Desktop',
  versionTag: (n: number) => `${n} versions`,
  columns: {
    card: 'Card',
    how: 'How',
    status: 'Status',
    started: 'Started',
    cost: 'Cost',
    check: 'Citations',
  },
  status: {
    queued: 'Waiting',
    running: 'Running',
    finished: 'Finished',
    failed: 'Failed',
    refused: 'Not started',
  } as Record<string, string>,
  verified: 'Checked',
  needsReview: 'Needs review',
  noCheck: '-',
  view: 'Open',
  viewer: {
    title: (card: string) => `Card run: ${card}`,
    desktopTitle: (title: string) => `Written in Claude Desktop: ${title}`,
    author: 'Written by',
    saved: 'Saved',
    version: 'Version',
    versionOption: (n: number, when: string, passed: boolean, latest: boolean) =>
      `Version ${n} · ${when} · ${passed ? 'checked' : 'needs review'}${latest ? ' (latest)' : ''}`,
    desktopHelp:
      'Saved from a Claude Desktop chat through the app’s connector. The app checked every citation and quote against the data it had shown; nothing was sent anywhere to save it. Saving the same title again adds a version.',
    progress: 'Progress',
    result: 'Result',
    pack: 'Context pack',
    deliverable: 'Deliverable',
    download: 'Download (.md)',
    copy: 'Copy',
    copied: 'Copied.',
    openClaude: 'Open in Claude.ai',
    openClaudeHelp:
      'Copies this context pack and opens a new chat on claude.ai in your browser (the Claude account signed in there; no API key, no cost here). Paste with Ctrl+V and send. The answer stays in claude.ai: this app does not check its citations or save it. Only use it for clients whose data may go to Claude.',
    openedClaude: 'Context pack copied. In the new claude.ai tab, press Ctrl+V and send. The answer there is not checked or saved by this app.',
    openClaudeCopyFailed: 'The new chat opened, but copying was refused by the browser: use Copy, then paste in claude.ai.',
    waiting: 'The result appears here when the run ends.',
    noText: 'This run has no text to show.',
    check: (v: { resolved: number; references: number; quotes_checked: number; quotes_failed: string[]; uncited_lines: string[] }) =>
      `${v.resolved} of ${v.references} citations point at data from this run; ${v.quotes_checked - v.quotes_failed.length} of ${v.quotes_checked} quotes match their page word for word; ${v.uncited_lines.length} statement(s) without a citation.`,
    cost: (usd: number, cap: number | null) =>
      cap === null ? `$${usd.toFixed(4)}` : `$${usd.toFixed(4)} of a $${cap.toFixed(2)} cap`,
    usage: (turns: number, calls: number) => `${turns} Claude turn(s), ${calls} data look-up(s)`,
  },
  events: {
    saved: (version: number, status: string) => `Saved version ${version} (check: ${status})`,
    prefetch: (tool: string, error: boolean) => `Gathered data: ${tool.replace(/_/g, ' ')}${error ? ' (failed)' : ''}`,
    tool: (name: string, error: boolean) => `Claude looked up: ${name.replace(/_/g, ' ')}${error ? ' (failed)' : ''}`,
    cost: (usd: number) => `Cost so far: $${usd.toFixed(4)}`,
    end: (status: string, message: string) => `Ended: ${status}${message ? ` (${message})` : ''}`,
    error: (message: string) => `Error: ${message}`,
  },
};

/** Theming module: the project's "Themes" tab. */
export const THEMES = {
  tab: 'Themes',
  intro:
    'The project’s content grouped into themes and topics across the client and its competitors, with the pillar page of each theme on each website and who owns each theme. Built from the scrapes on this computer; nothing is sent anywhere and it costs nothing.',
  empty: 'No theme map has been built for this project yet.',
  build: 'Build the theme map',
  rebuild: 'Build again',
  building: 'Building…',
  built: (when: string) => `Built ${when}`,
  needsUnlock: 'Unlock the project with its password to build the theme map.',
  workbook: 'Download workbook',
  websites: 'Websites',
  skipped: 'Left out:',
  stats: (s: Record<string, number>) =>
    `${s.themes ?? 0} themes · ${s.topics ?? 0} topics · ${s.pages ?? 0} pages (${s.unclustered ?? 0} not in any theme)`,
  filter: 'Show',
  all: 'All themes',
  ownership: {
    client_gap: 'Client gap',
    competitor_led: 'Competitor leads',
    contested: 'Contested',
    client_owned: 'Client owns',
    client_only: 'Only the client',
  } as Record<string, string>,
  ownershipColor: {
    client_gap: 'red',
    competitor_led: 'orange',
    contested: 'gold',
    client_owned: 'green',
    client_only: 'blue',
  } as Record<string, string>,
  columns: { theme: 'Theme', owner: 'Ownership', pages: 'Pages' },
  terms: 'Defining terms',
  topics: 'Topics',
  pillars: 'Pillar page on each website',
  noPillar: 'no pillar (fewer than two pages)',
  funnel: 'Funnel stages',
  offerings: 'Matches catalog offerings',
  why: 'Why',
  funnelTitle: 'Funnel stages per website',
  stages: {
    learn: 'Learn',
    compare: 'Compare',
    decide: 'Decide',
    onboard: 'Onboard',
    support: 'Support',
    unknown: 'Unclear',
  } as Record<string, string>,
  pageCount: (n: number) => `${n} page${n === 1 ? '' : 's'}`,
};

/** Monitoring module: the project's "Monitoring" tab. */
export const RECRAWL = {
  title: 'Recrawl plan',
  help: "Which pages a scheduled re-scrape checks and which it carries forward. Core pages (pillar pages, header-menu pages, comparison pages, addresses naming pricing, plans, solutions or products, the home page and pages one level from it, and pages you pin) are checked on every pass; other pages once their last check is older than the setting below, or as soon as the website's sitemap shows a newer change. A page carried forward gets no request at all; checked pages still get a conditional request, so an unchanged page is never extracted again.",
  empty: 'No plan yet. Preview one to see what the next pass would check (it reads the websites\' sitemaps only).',
  preview: 'Preview the plan',
  previewHelp: 'Reads each website\'s sitemap; nothing is scraped.',
  now: 'Recrawl now',
  nowHelp: 'Makes the plan and queues a scrape per website with what is due.',
  previewed: 'Plan ready.',
  queued: (n: number) => `${n} ${n === 1 ? 'scrape' : 'scrapes'} queued.`,
  made: (when: string, trigger: string) =>
    `Plan of ${when} (${trigger === 'preview' ? 'preview' : trigger === 'scheduled' ? 'scheduled pass' : 'started by hand'})`,
  columns: {
    website: 'Website',
    core: 'Core pages',
    check: 'To check',
    skip: 'Carried forward',
    sitemap: 'Sitemap',
    scrape: 'Scrape',
    page: 'Page',
    tier: 'Tier',
    action: 'Action',
    why: 'Why',
  },
  tier: { core: 'Core', other: 'Other' } as Record<string, string>,
  action: { check: 'Check', skip: 'Carry forward' } as Record<string, string>,
  sitemapSummary: (files: number, dates: number) =>
    files === 0 ? '' : `${files} ${files === 1 ? 'file' : 'files'}, ${dates.toLocaleString()} dated pages`,
  queuedRun: 'Queued',
  smart: 'Smart recrawl',
  smartHelp: 'On: scheduled passes follow the plan. Off: every page is requested on every pass.',
  otherEvery: 'Check other pages every',
  sitemaps: 'Use sitemap dates',
  sitemapsHelp: "Read each website's sitemap to skip pages it shows unchanged and to check pages it shows changed sooner.",
  words: (before: number, after: number) =>
    `${before.toLocaleString()} → ${after.toLocaleString()} words (${after - before >= 0 ? '+' : ''}${(after - before).toLocaleString()})`,
  headingsAdded: 'New headings',
  headingsRemoved: 'Headings gone',
  newTerms: 'New terms',
  droppedTerms: 'Dropped terms',
  blocks: (added: Record<string, number>, removed: Record<string, number>) =>
    [
      ...Object.entries(added).map(([k, n]) => `+${n} ${k}`),
      ...Object.entries(removed).map(([k, n]) => `−${n} ${k}`),
    ].join(', '),
};

export const MONITORING = {
  downloadHistory: 'Download history',
  tab: 'Monitoring',
  intro:
    'What changed on the client’s and competitors’ websites between scrapes: new and removed pages, rewrites, price changes, and how each theme moved. A check reads the scrapes already made; nothing is fetched and it costs nothing.',
  empty: 'No check has been run for this project yet.',
  run: 'Run a check',
  running: 'Checking…',
  ranAt: (when: string, auto: boolean) => `Last check ${when}${auto ? ' (automatic, after a new scrape)' : ''}`,
  needsUnlock: 'Unlock the project with its password to run a check or change how it is watched.',
  workbook: 'Download workbook',
  stats: (s: Record<string, number>) =>
    `${s.new_pages ?? 0} new · ${s.removed_pages ?? 0} removed · ${s.changed_pages ?? 0} changed pages · ${s.price_changes ?? 0} price changes` +
    (s.ranking_drops ? ` · ${s.ranking_drops} ranking drops` : '') +
    (s.seo_regressions ? ` · ${s.seo_regressions} SEO regressions` : ''),
  alerts: 'Alerts',
  noAlerts: 'Nothing that needs attention.',
  severity: { high: 'High', medium: 'Medium', low: 'Low', info: 'Info' } as Record<string, string>,
  severityColor: { high: 'red', medium: 'orange', low: 'blue', info: 'default' } as Record<string, string>,
  pages: 'Pages',
  websites: 'Websites',
  columns: {
    website: 'Website',
    compared: 'Compared',
    new: 'New',
    removed: 'Removed',
    changed: 'Changed',
    template: 'Template changes',
    drift: 'Drift',
  },
  note: 'Note',
  changedPages: 'Changed pages',
  newPages: 'New pages',
  removedPages: 'Removed pages',
  templateTitle: 'Lines added or removed on many pages at once (template, navigation, related links)',
  priceChange: (before: string, after: string) => `${before} → ${after}`,
  pillar: 'pillar',
  topicDrift: 0.85,
  topicKept: 'Same topic',
  topicMoved: 'Topic changed',
  meaningHelp:
    'How close the new version is in meaning to the old one (1 = the same topic, reworded or extended). Below 0.85 the page now covers a different topic.',
  drift: 'Theme drift',
  noDrift: 'No theme moved.',
  driftColumns: { theme: 'Theme', status: 'Status', ownership: 'Ownership', newPages: 'New pages', removed: 'Removed pages' },
  driftStatus: { new: 'New theme', gone: 'Gone', existing: '' } as Record<string, string>,
  watch: 'How this project is watched',
  autoCheck: 'Check automatically after each new scrape',
  autoCheckHelp: 'Runs on this computer only; nothing is sent anywhere.',
  rescrape: 'Scrape every website again',
  rescrapeHelp:
    'This contacts the client’s and competitors’ websites on a schedule (free tiers only, polite as always). Off unless you choose an interval. Needs the app to be running.',
  rescrapeOff: 'Never (off)',
  everyDays: (n: number) => `Every ${n} day${n === 1 ? '' : 's'}`,
  pushThreshold: 'Alert when a competitor adds this many pages in a client theme',
  save: 'Save',
  saved: 'Saved.',
  seoWorse: 'Worse for search engines',
  schemaAdded: 'Structured data added',
  ctasAdded: 'New calls to action',
  signals: 'Rankings and links',
  signalsIntro:
    'Compares the search data (Research) and backlink data (Backlinks) this check read with what the previous check read. Nothing is pulled here: pull or import in those modules first.',
  dummy: 'Dummy data (stand-in)',
  rankColumns: {
    website: 'Website',
    keyword: 'Keyword',
    move: 'Position',
    volume: 'Searches/mo',
    cause: 'Page change seen in the same weeks',
  },
  place: (n: number | null) => (n == null ? 'out' : `#${n}`),
  uncertain: 'list cut: may rank lower',
  clientAt: (n: number | null) => (n == null ? 'client not ranking' : `client #${n}`),
  causeHelp:
    'What a scrape saw change on the page that ranked, in the same weeks. A lead to check, not proof of the cause.',
  noRankMoves: 'No keyword moved enough to report.',
  linkRow: (l: { name: string; dr_before: number | null; dr_after: number | null; lost: string[]; lost_strong: string[] }) =>
    `${l.name}: DR ${l.dr_before ?? '-'} → ${l.dr_after ?? '-'}` +
    (l.lost.length ? ` · ${l.lost.length} referring domain(s) lost` : '') +
    (l.lost_strong.length ? ` (strongest: ${l.lost_strong.slice(0, 3).join(', ')})` : ''),
  checkNotes: 'Notes on this check',
  coreUrls: 'Pinned core pages',
  coreUrlsHelp:
    'One address per line. Pinned pages are checked on every scheduled pass and come first among core pages. Only pages of this project’s websites are accepted.',
  rankMinVolume: 'Ranking alerts: leave out keywords with fewer monthly searches than',
  rankMinVolumeHelp: 'Buyer searches (commercial or transactional) are always kept.',
  digest: 'Email a digest of new alerts',
  digestLevels: { off: 'Off', high: 'High alerts', medium: 'High and medium alerts' } as Record<string, string>,
  digestTo: 'Send the digest to',
  digestToHelp: (current: string[]) =>
    (current.length ? `Now: ${current.join(', ')}. ` : '') +
    'Type addresses to replace the list (up to 10); leave empty to keep it. Confidential projects get counts and a link only. Without an email server set up, messages are saved in the outbox folder.',
  lastDigest: (when: string, note: string) => `Last digest ${when}: ${note}`,
};

/** Research module: the project's "Research" tab. */
export const EXPORTS = {
  tab: 'Downloads',
  button: 'Download',
  formats: { xlsx: 'Excel (.xlsx)', csv: 'CSV', docx: 'Word (.docx)', pdf: 'PDF (.pdf)', json: 'JSON (.json)' } as Record<string, string>,
  intro:
    "Every report of this project, one per module, built from each module's latest results. Excel has every row and the full text; CSV is for other tools (a zip when a report has several tables); Word and PDF are for reading and sharing (long tables show their first rows). Nothing is scraped or paid for to make them.",
  all: 'Download everything (zip)',
  ready: (n: number, total: number) => `${n} of ${total} reports ready.`,
  notYet: 'Not yet',
  rows: (n: number) => `${n.toLocaleString()} ${n === 1 ? 'row' : 'rows'}`,
  modules: {
    content: 'Content Scraper',
    themes: 'Themes',
    monitoring: 'Monitoring',
    research: 'Research',
    gaps: 'Gaps',
    analyst: 'Analyst cards',
  } as Record<string, string>,
  scrapeFiles:
    "Each scrape's own files (page-by-page reports, matching content) download from the Reports tab, and the cross-website reports from Project reports.",
  excel: 'Excel with every URL',
  word: 'Word',
  pdf: 'PDF',
};

export const GAP_SETTINGS = {
  title: 'How keyword gaps are counted',
  help: "A keyword counts when a competitor ranks in its top results for it and enough people search it. Complete deficit: the client does not rank in the top 100 (only said when the client's search data is complete). Probable gap: the client's data was cut at the pull's keyword limit, so it may rank lower. Page far behind: the client ranks 21-100. Page two: the client ranks 11-20. Used from the next build.",
  minVolume: 'Minimum searches a month',
  minVolumeHelp: '0 keeps every keyword.',
  competitorTop: 'A competitor ranks in the',
  top: (n: number) => `top ${n}`,
  save: 'Save',
  saved: 'Saved. Build the analysis again to apply it.',
  applied: (min: number, top: number) =>
    `Counted: keywords with ${min.toLocaleString()}+ searches a month where a competitor ranks in the top ${top}.`,
};

export const COMPETITORS = {
  title: 'Suggested competitors',
  help: 'Websites the search data shows competing with the client: from Semrush (a pull, or an Organic Competitors export) and from the top 10 results of the keywords you pull. They are kept as context for the gap analysis and Claude. Nothing is scraped or paid for until you add one to the project.',
  empty:
    "No suggestions yet. Pull from Semrush, or import a Semrush Organic Competitors export (Organic Research, Competitors tab, Export) of the client's website.",
  importExport: 'Import a competitors export',
  imported: (n: number) => `${n} suggested ${n === 1 ? 'competitor' : 'competitors'}.`,
  showDismissed: 'Show dismissed',
  add: 'Add as competitor',
  added: (d: string) => `${d} is now a competitor in this project. Add its addresses and scrape it on the project page.`,
  dismiss: 'Dismiss',
  restore: 'Suggest again',
  inProject: 'In the project',
  columns: {
    website: 'Website',
    foundBy: 'Found by',
    relevance: 'Relevance',
    common: 'Keywords in common',
    traffic: 'Their visits / month',
    top10: 'Top 10 for',
    action: '',
  },
  sources: {
    semrush_competitors: 'Semrush',
    competitors_export: 'Semrush export',
    search_results: 'Search results',
  } as Record<string, string>,
  keywordsCount: (n: number) => `${n} ${n === 1 ? 'keyword' : 'keywords'}`,
  client: (d: string) => `Client: ${d}`,
};

export const RESEARCH = {
  tab: 'Research',
  intro:
    'Search data for the client and its competitors: which keywords each website ranks for, how many people search them, and how that adds up per theme. Importing a Semrush export is free; pulling from Semrush spends units and stays off until it is switched on with a monthly cap.',
  empty: 'No search data has been added to this project yet.',
  needsUnlock: 'Unlock the project with its password to import or pull search data.',
  importTitle: 'Import a Semrush export (free)',
  importHelp:
    'In Semrush, open Organic Research → Positions for one website and export it as CSV. Choose the website it belongs to, then the file.',
  website: 'Website',
  chooseFile: 'Choose the CSV file',
  imported: (n: number) => `Imported ${n} keyword${n === 1 ? '' : 's'}.`,
  pullTitle: 'Pull from Semrush (spends units)',
  pullOff: (keySet: boolean) =>
    keySet
      ? 'Semrush pulls are switched off. Set CP_SEMRUSH_ENABLED=true and a monthly unit cap (CP_SEMRUSH_MONTHLY_UNITS) in .env.'
      : 'Semrush pulls are switched off: no API key is set. Imports work without one.',
  budget: (used: number, cap: number) => `Units used this month: ${used} of ${cap}`,
  estimate: (units: number, websites: number, cap: number) =>
    `At most ${units} units for ${websites} website${websites === 1 ? '' : 's'} (limit per pull: ${cap}).`,
  overCap: 'This pull would go over the limit per pull; lower the keyword limit or raise CP_SEMRUSH_PULL_UNITS.',
  keywords: 'Keywords to look up too (optional, one per line)',
  pull: 'Pull from Semrush',
  pulling: 'Pulling…',
  pulled: (units: number) => `Pulled. ${units} units spent.`,
  shared:
    'The pull cap is smaller: the budget will be shared fairly between the websites, so each gets fewer keywords (the result says how many).',
  pacing: (ms: number, days: number) =>
    `Calls are paced (one every ${ms} ms).` +
    (days ? ` Websites pulled in the last ${days} days are reused, not paid for again.` : ''),
  refresh: (days: number) => `Pull every website again, even those pulled in the last ${days} days`,
  workbook: 'Download workbook',
  addedAt: (when: string, units: number) => `Last added ${when}${units ? ` · ${units} units spent` : ''}`,
  source: { semrush_api: 'Semrush pull', csv_import: 'Imported export' } as Record<string, string>,
  columns: {
    website: 'Website',
    source: 'Source',
    keywords: 'Keywords',
    top10: 'In top 10',
    traffic: 'Organic traffic',
    note: 'Note',
    keyword: 'Keyword',
    position: 'Position',
    previous: 'Before',
    volume: 'Searches / month',
    url: 'Ranking page',
    theme: 'Theme',
    demand: 'Searches / month',
    ranked: 'Ranked (top 10)',
    change: 'Change',
  },
  demandTitle: 'Search demand per theme',
  noDemand: 'No keywords could be placed in a theme yet.',
  moversTitle: 'Biggest movers since last time',
  noMovers: 'Nothing moved much since the previous research.',
  firstTime: 'Add research again later to see what moved.',
  serpTitle: 'Who ranks for the keywords you looked up',
  notRanked: 'not ranked',
  intent: {
    commercial: 'Commercial',
    transactional: 'Transactional',
    informational: 'Informational',
    navigational: 'Navigational',
  } as Record<string, string>,
  intentColor: {
    commercial: 'blue',
    transactional: 'green',
    informational: 'default',
    navigational: 'purple',
  } as Record<string, string>,
  intentColumn: 'Intent',
  buyerColumn: 'Buyer searches',
  buyerHelp: 'Searches of commercial and transactional keywords (by rules on their words)',
  gscTitle: 'Google Search Console',
  gscHelp:
    "Pull queries, pages and query-page pairs directly from the Google Search Console API (when enabled), or upload a Performance → Search results export (.zip or .csv).",
  gscSiteUrlPlaceholder: 'Property URL (optional, e.g. sc-domain:example.com)',
  gscPull: 'Pull from Search Console',
  gscPulling: 'Pulling from Search Console…',
  gscPulled: (queries: number, pages: number) =>
    `Pulled ${queries} queries and ${pages} pages from Search Console.`,
  gscChoose: 'Choose the zip or CSV',
  gscImported: (queries: number, pages: number) =>
    `Imported ${queries} queries and ${pages} pages from Search Console.`,
  gscSaved: (website: string, period: string, clicks: number, impressions: number) =>
    `Search Console for ${website}${period ? ` (${period})` : ''}: ${clicks.toLocaleString()} clicks, ${impressions.toLocaleString()} impressions.`,
  pagesTitle: 'Page report',
  pagesHelp:
    "The client's pages side by side: what each ranks for, links from other pages' text, on-page problems, and pages that compete for the same keyword. Built from the research, the scrape and Search Console; nothing is fetched.",
  pagesEmpty: 'Add search data or a Search Console export to see the page report.',
  pagesWorkbook: 'Download the page report',
  pagesSummary: (pages: number, ranking: number) => `${pages.toLocaleString()} pages · ${ranking.toLocaleString()} rank`,
  pagesTabs: {
    pages: 'Pages',
    cannibalisation: 'Competing pages',
    stuck: 'Stuck at 4-20',
    links: 'Link suggestions',
    ctr: 'Search Console CTR',
    lists: 'Unlinked and unranked',
  },
  pageColumns: {
    page: 'Page',
    keywords: 'Keywords',
    volume: 'Searches / month',
    visits: 'Est. visits',
    position: 'Avg. position',
    best: 'Best',
    links: 'Links from text',
    pagerank: 'PageRank',
    words: 'Words',
    flags: 'Problems',
    gsc: 'GSC clicks / impressions',
    ga4: 'GA4 sessions / conversions',
    keyword: 'Keyword',
    pages: 'Pages',
    found: 'Found by',
    from: 'Link from',
    to: 'Link to',
    anchor: 'Anchor text',
    why: 'Why',
    ctr: 'CTR',
    usual: 'Usual at this position',
    extra: 'Clicks to gain',
  },
  foundBy: {
    semrush_rows: 'Search data',
    url_swap: 'Page changed',
    search_console: 'Search Console',
  } as Record<string, string>,
  planTab: 'Cannibalisation plan',
  alignmentTab: 'Page alignment',
  planHelp: (source: string, pages: number, needWork: number) =>
    `Searches from ${source}. ${pages} page${pages === 1 ? '' : 's'} scored; ${needWork} need${needWork === 1 ? 's' : ''} work (under 90% of their search weight belongs on them).`,
  planSource: { search_console: 'Search Console', search_data: 'the search data', none: 'nowhere' } as Record<string, string>,
  pattern: {
    hand_off_to_child: 'Hand off to child page',
    point_up_to_parent: 'Point up to parent',
    separate_by_intent: 'Separate by intent',
    answer_then_link: 'Answer, then link',
    differentiate_siblings: 'Differentiate siblings',
    localise: 'Localise',
    merge_and_redirect: 'Merge and redirect',
    remove_from_index: 'Remove from index',
  } as Record<string, string>,
  alignmentStatus: {
    strong: 'Strong',
    within_tolerance: 'Within tolerance',
    needs_work: 'Needs work',
    too_little_data: 'Too little data',
  } as Record<string, string>,
  alignmentColor: { strong: 'green', within_tolerance: 'blue', needs_work: 'red', too_little_data: 'default' } as Record<string, string>,
  planColumns: {
    group: '#',
    pattern: 'Pattern',
    ranks: 'Page that ranks',
    owner: 'Page that should rank',
    fix: 'Fix',
    searches: 'Searches',
    share: 'Belongs on it',
    status: 'Status',
    changes: 'Link changes',
  },
  unlinkedTitle: 'No links from other pages\' text',
  unrankedTitle: 'Rank for no keyword',
  noneHere: 'Nothing here.',
};

/** Gap Analysis module: the project's "Gaps" tab. */
export const GAPS = {
  basis: (basis: string) => `Competitor coverage: ${basis}. Pages not sampled are judged by their address only, so treat this as probable.`,
  tab: 'Gaps',
  intro:
    'What the client is missing compared with its competitors, ranked by priority: themes and pillar pages it lacks, funnel stages, keywords competitors win, page-two keywords, competitor momentum and offerings. It reads the themes, research and monitoring already in the app; nothing is fetched and it costs nothing.',
  empty: 'No gap analysis has been built for this project yet.',
  build: 'Build the gap analysis',
  rebuild: 'Build again',
  building: 'Building…',
  needsUnlock: 'Unlock the project with its password to build the analysis or record decisions.',
  workbook: 'Download workbook',
  builtAt: (when: string, n: number, high: number) => `Built ${when} · ${n} finding${n === 1 ? '' : 's'} · ${high} high`,
  missing: 'Built without some inputs',
  resolved: 'No longer a gap since last time',
  kind: 'Kind',
  status: 'Status',
  allKinds: 'All kinds',
  hideDismissed: 'Hide dismissed',
  kinds: {
    theme_gap: 'Missing theme',
    theme_behind: 'Behind in theme',
    pillar_gap: 'Missing pillar page',
    funnel_gap: 'Missing funnel stage',
    keyword_gap: 'Complete deficit',
    keyword_unverified: 'Probable keyword gap',
    keyword_behind: 'Page far behind',
    striking_distance: 'Page two',
    competitor_momentum: 'Competitor momentum',
    offering_gap: 'Missing offering',
    unwatched_competitor: 'Competitor not in project',
    cannibalisation: 'Pages competing',
    stuck_page: 'Stuck with on-page problems',
    link_opportunity: 'Internal link',
    ctr_opportunity: 'Low CTR (Search Console)',
    unlinked_pages: 'Pages without links',
    zero_traffic: 'Pages that rank for nothing',
    link_intersect: 'Link intersect',
    authority_gap: 'Authority gap (links)',
    leaky_page: 'Traffic that does not convert',
    traffic_decay: 'Visits or conversions falling',
    cta_no_conversions: 'Call to action nobody completes',
    ranking_drop: 'Ranking drop',
    seo_regression: 'Worse for search engines',
  } as Record<string, string>,
  severity: { high: 'High', medium: 'Medium', low: 'Low' } as Record<string, string>,
  severityColor: { high: 'red', medium: 'orange', low: 'blue' } as Record<string, string>,
  statuses: { open: 'Open', accepted: 'Accepted', done: 'Done', dismissed: 'Dismissed' } as Record<string, string>,
  priority: 'Priority',
  demand: (n: number) => `${n.toLocaleString()} searches / month`,
  action: 'Next step',
  evidence: 'Evidence',
  competitors: 'Competitors',
  saved: 'Saved.',
  none: 'No findings match.',
};

/** The home screen: every module as a tile; each module lists the shared projects. */
export const MODULES_TEXT = {
  nav: 'Home',
  navModules: 'Modules',
  title: 'Modules',
  subtitle:
    'Pick a module to work in. Projects are shared: a project (the client’s websites and its competitors) is created once and used in every module, so themes, monitoring, search data and gaps all build on the same scrapes.',
  open: 'Open',
  projectsReady: (ready: number, total: number) =>
    total === 0 ? 'No projects yet' : `${ready} of ${total} project${total === 1 ? '' : 's'} with results`,
  breadcrumbHome: 'Home',
  moduleSubtitle: (description: string) =>
    `${description} Projects are shared with every module; open one to work on it here.`,
  emptyModule: 'No projects yet. Create one: it will be usable in this module and every other.',
  unknown: 'There is no such module.',
  allProjects: 'All projects',
  modules: {
    scraper: {
      title: 'Content Scraper',
      description:
        'Scrape the client’s and competitors’ websites: verified page text, matching content, SEO inventory and downloadable reports.',
      done: (n: number, when: string) => `${n} finished scrape${n === 1 ? '' : 's'}${when ? ` · last ${when}` : ''}`,
      none: 'No scrape yet',
    },
    search: {
      title: 'Knowledge search',
      description: 'Search every website of a project by meaning and exact words, and ask questions answered with quotes.',
      done: (n: number) => `${n} searchable scrape${n === 1 ? '' : 's'}`,
      none: 'Nothing searchable yet (scrape first)',
    },
    themes: {
      title: 'Themes',
      description: 'Group pages into themes and topics, find each website’s pillar pages, who owns each theme and the funnel stages covered.',
      done: (n: number, when: string) => `${n} theme${n === 1 ? '' : 's'} · built ${when}`,
      none: 'Theme map not built yet',
    },
    monitoring: {
      title: 'Monitoring',
      description: 'What changed between scrapes: new and removed pages, rewrites, price changes, theme drift and ranked alerts.',
      done: (alerts: number, high: number, when: string) =>
        `${alerts} alert${alerts === 1 ? '' : 's'}${high ? ` (${high} high)` : ''} · checked ${when}`,
      none: 'No check yet',
    },
    research: {
      title: 'Research',
      description: 'Search data per website: keywords, positions, searches per month and demand per theme, from a Semrush export or a capped pull.',
      done: (n: number, when: string) => `${n.toLocaleString()} keyword${n === 1 ? '' : 's'} · added ${when}`,
      none: 'No search data yet',
    },
    gaps: {
      title: 'Gaps',
      description: 'What the client is missing against its competitors, ranked by priority, with evidence, a next step and the team’s decisions.',
      done: (n: number, open: number, high: number, when: string) =>
        `${n} finding${n === 1 ? '' : 's'}, ${open} open${high ? `, ${high} high` : ''} · built ${when}`,
      none: 'Not built yet',
    },
    analyst: {
      title: 'Analyst cards',
      description: 'Ready-made senior-analyst analyses over all modules, every statement cited; free context packs, or Claude when allowed.',
      done: 'Ready to run cards',
      none: 'Scrape first to run cards',
    },
  },
};

export const BACKLINKS = {
  title: 'Backlinks (Ahrefs)',
  intro:
    "Who links to the client and its competitors: each website's Domain Rating, its referring domains and its most linked pages. The link intersect lists websites that link to competitors but not to the client: the likeliest to link to it too. Importing an Ahrefs export is free; pulling from Ahrefs spends units and stays off until it is switched on with a monthly cap.",
  importHelp:
    'In Ahrefs Site Explorer, open one website and export Backlink profile → Referring domains, or Pages → Best by links. Choose the website and which export it is, then the file (CSV, UTF-8 or UTF-16).',
  website: 'Website',
  kind: 'Which export',
  kinds: { refdomains: 'Referring domains', pages: 'Best by links (top pages)' } as Record<string, string>,
  chooseFile: 'Choose the export',
  imported: (n: number, kind: string) =>
    kind === 'pages' ? `Imported ${n} page${n === 1 ? '' : 's'}.` : `Imported ${n} referring domain${n === 1 ? '' : 's'}.`,
  pullOff: (keySet: boolean) =>
    keySet
      ? 'Ahrefs pulls are switched off. Set CP_AHREFS_ENABLED=true and a monthly unit cap (CP_AHREFS_MONTHLY_UNITS) in .env.'
      : 'Ahrefs pulls are switched off: no API key is set. Imports work without one.',
  budget: (used: number, cap: number) => `Ahrefs units used this month: ${used.toLocaleString()} of ${cap.toLocaleString()}`,
  estimate: (units: number, websites: number, cap: number) =>
    `At most ${units.toLocaleString()} units for ${websites} website${websites === 1 ? '' : 's'} (limit per pull: ${cap.toLocaleString()}).`,
  shared: 'The limit per pull is smaller: each website gets a fair share, so its lists are shorter (the result says so).',
  pull: 'Pull from Ahrefs',
  pulling: 'Pulling…',
  pulled: (units: number) => `Pulled. ${units.toLocaleString()} units spent.`,
  empty: 'No backlink data has been added to this project yet.',
  addedAt: (when: string, units: number) => `Added ${when}${units ? `, ${units.toLocaleString()} units spent` : ', free (export)'}.`,
  workbook: 'Download the workbook',
  source: { ahrefs_api: 'Ahrefs API', csv_import: 'Export' } as Record<string, string>,
  columns: {
    website: 'Website',
    source: 'Source',
    dr: 'Domain Rating',
    refdomains: 'Referring domains',
    listed: 'Listed here',
    lost: 'Lost since last',
    pages: 'Top pages',
    domain: 'Linking website',
    competitors: 'Links to',
    links: 'Links',
    page: 'Page',
  },
  intersectTitle: (n: number, need: number) =>
    `Link intersect: ${n} website${n === 1 ? '' : 's'} linking to ${need > 1 ? `${need} or more competitors` : 'the competitor'} but not to the client`,
  noIntersect: 'No link intersect yet: it needs the referring domains of the client and of at least one competitor.',
  authorityTitle: 'Authority gap',
  gap: (g: { competitor: string; metric: string; client: number; competitor_value: number }) =>
    g.metric === 'domain_rating'
      ? `${g.competitor}: Domain Rating ${g.competitor_value} against the client's ${g.client}`
      : `${g.competitor}: ${g.competitor_value.toLocaleString()} referring domains against the client's ${g.client.toLocaleString()}`,
  topPagesTitle: "The client's most linked pages",
  unknown: '-',
};

/** Analytics module (GA4): what happens after the click. */
export const ANALYTICS = {
  title: 'Analytics (GA4)',
  help:
    "What visitors do after they land: sessions, engagement, conversions (key events), revenue and visits from AI assistants, per page. In GA4 open Reports, Engagement, Landing page, add Session default channel group as a secondary dimension, then Share, Download CSV, and choose the file here (free). Or set the GA4 property id and pull from the GA4 Data API (needs a service account set up by an operator).",
  choose: 'Choose the GA4 CSV',
  property: 'GA4 property id (numbers)',
  saveProperty: 'Save property',
  pull: 'Pull from GA4',
  pullOff: (why: string) => `GA4 pulls are off: ${why}`,
  saved: (n: number) => `Kept ${n} GA4 period${n === 1 ? '' : 's'}.`,
  empty: 'No GA4 data has been added to this project yet.',
  workbook: 'Download the analytics workbook',
  totals: (period: string, sessions: number, organic: number, rate: number, events: number, ai: number) =>
    `${period ? `${period}: ` : ''}${Math.round(sessions).toLocaleString()} sessions, ${Math.round(organic).toLocaleString()} from search, ${(rate * 100).toFixed(0)}% engaged, ${Math.round(events).toLocaleString()} conversions, ${Math.round(ai).toLocaleString()} from AI assistants`,
  tabs: {
    themes: 'By theme',
    funnel: 'By buying stage',
    leaky: 'Traffic that does not convert',
    decays: 'Falling',
    ctas: 'Calls to action nobody completes',
    ai: 'AI assistants',
    edits: 'After edits',
  },
  columns: {
    theme: 'Theme',
    stage: 'Buying stage',
    page: 'Page',
    sessions: 'Sessions',
    organic: 'From search',
    conversions: 'Conversions',
    rate: 'Conversion rate',
    searches: 'Searches / month',
    engagement: 'Engaged',
    why: 'Why',
    metric: 'What',
    change: 'Change',
    offers: 'Offers',
    sources: 'Assistants',
    what: 'What changed',
  },
  metric: { organic_sessions: 'Visits from search', sessions: 'Visits', key_events: 'Conversions' } as Record<string, string>,
  forms: (n: number) => `${n} form${n === 1 ? '' : 's'}`,
};

/** Connections: saved platform accounts, chosen per project (see api/connections.ts). */
export const CONNECTIONS = {
  title: 'Connections',
  intro:
    'Platform accounts are saved once and chosen per project. The key itself stays in the server’s environment (.env or the host’s variables); this list shows only its name and whether it is set.',
  adminOnly: 'Only an administrator can add or remove connections.',
  empty: 'No connections yet. Add one for each platform account the clients use.',
  add: 'Add connection',
  platform: 'Platform',
  label: 'Name',
  labelHelp: 'For example “Agency Semrush login”',
  secretEnv: 'Key variable',
  secretEnvHelp: 'The name of the environment variable holding the key, e.g. SEMRUSH_AGENCY',
  propertyRef: 'Property or site',
  propertyHelp: 'GA4 property id or Search Console site, when the platform needs one',
  keySet: 'Key set',
  keyMissing: 'Key not set',
  usedBy: 'Used by',
  notUsed: 'Not used',
  monthlyCap: 'Monthly unit cap',
  monthlyCapHelp: 'Semrush or Ahrefs units this account may use per month, counting only the projects that use it. 0 means only the server cap applies.',
  noCap: 'Server cap only',
  pasteKey: 'Or paste the key',
  pasteKeyHelp: 'Stored encrypted with the server’s vault key (CP_VAULT_KEY). Never shown again. Leave the variable name empty when pasting.',
  storage: 'Where the key is kept',
  storageVault: 'Encrypted in the app',
  storageEnv: 'Server environment',
  remove: 'Remove',
  removeBlocked: 'Choose another connection in the projects that use this one first',
  saved: 'Connection saved',
  removed: 'Connection removed',
  chooseTitle: 'Accounts for this project',
  chooseHelp:
    'Each platform uses the connection chosen here. “Installation key” uses the key set for the whole server.',
  installationKey: 'Installation key',
  chooseSaved: 'Accounts saved',
  unlockFirst: 'Unlock the project to choose its accounts.',
  platforms: {
    semrush: 'Semrush',
    ahrefs: 'Ahrefs',
    gsc: 'Google Search Console',
    ga4: 'Google Analytics 4',
  } as Record<string, string>,
};
/** Time estimates shown next to slow buttons and on running jobs. */
export const ETA = {
  eta: (label: string) => `ETA: ${label}`,
  left: (label: string) => `${label} left`,
  usually: (label: string) => `Usually ${label}`,
  longer: 'Taking longer than usual; still working',
  fewSeconds: 'a few seconds',
  seconds: (n: number) => `about ${n} seconds`,
  minutes: (n: number) => (n === 1 ? 'about 1 minute' : `about ${n} minutes`),
  hours: (n: number) => (n === 1 ? 'about 1 hour' : `about ${n} hours`),
  measured: (n: number) => `Measured: the middle of the last ${n} times on this app`,
  starting: 'A starting estimate: this job has not been timed on this app yet',
  queueTotal: (label: string) => `Whole queue: ${label}`,
  timeLeft: 'Time left',
  reportsUsually: (label: string) => `A new build usually takes ${label}`,
};

/** The progress notice of every download (the server builds the file when asked). */
export const VIEW_DOWNLOAD = {
  button: 'Download table',
  screenButton: 'Download screen',
  screen: 'Download everything on this screen',
  one: (name: string) => `Download: ${name}`,
  formats: { xlsx: 'Excel (.xlsx)', csv: 'CSV', pdf: 'PDF (.pdf)' },
  details: 'Details',
  nothing: 'There is no data on this screen to download yet.',
  figures: 'Key figures',
  figure: 'Figure',
  value: 'Value',
};

/** Names of tables and lists that have no heading of their own (file and sheet names). */
export const DATA_NAMES = {
  suggestedRules: 'Suggested rules',
  missingPages: 'Addresses not scraped yet',
  pairs: 'Pages that share text',
  platforms: 'Results by AI platform',
  actions: 'Actions',
  backlinkWebsites: 'Backlinks by website',
  linkOpportunities: 'Link opportunities',
  sections: 'Website sections',
  rankings: 'Ranking moves',
  checkedWebsites: 'Changes by website',
  alignment: 'Page alignment',
  consolidation: 'Pages to merge',
  runPages: 'Pages',
  portfolio: 'Projects',
  batch: (n: number) => `Pages of batch ${n}`,
  batches: 'Batches',
  addresses: 'Website addresses',
  scrapes: 'Scrapes',
  recrawlPages: (site: string) => `Recrawl plan, ${site}`,
  recrawl: 'Recrawl plan',
  recrawlAll: 'Pages in the recrawl plan',
  keywords: (site: string) => `Keywords, ${site}`,
  allKeywords: 'Keywords',
  websites: 'Search data by website',
  reviewPages: 'Pages to review',
  competitorStatus: { added: 'In the project', dismissed: 'Dismissed', suggested: 'Suggested' } as Record<string, string>,
  funnel: 'Buying stages by website',
  themes: 'Themes',
  search: 'Search results',
  findings: 'Gaps',
};

/** Headings of downloads whose data is not in a table on the screen. */
export const DATA_COLUMNS = {
  address: 'Web address',
  addresses: 'Addresses',
  date: 'Date',
  detail: 'Detail',
  file: 'File type',
  fullyCaptured: 'Fully captured (%)',
  group: 'Group',
  heading: 'Heading',
  issues: 'Issues',
  kind: 'Kind',
  lastScrape: 'Last scrape',
  name: 'Name',
  note: 'Note',
  pageA: 'Page A',
  pageB: 'Page B',
  part: 'Part of the page',
  project: 'Project',
  reason: 'Reason',
  searches: 'Searches a month',
  severity: 'Severity',
  status: 'Status',
  text: 'Text',
  theme: 'Theme',
  title: 'Title',
  todo: 'What to do',
  website: 'Website',
  websites: 'Websites',
};

export const DOWNLOADING = {
  title: (name: string) => `Downloading ${name}`,
  preparing: 'The server is preparing the file…',
  receiving: (got: string, total: string) => `Receiving ${got} of ${total} MB`,
  receivingUnknown: (got: string) => `Receiving: ${got} MB so far`,
  saved: (name: string) => `Saved ${name}`,
  handedOver: (name: string) => `${name} is large: your browser is downloading it and shows its progress.`,
  failed: (name: string) => `Could not download ${name}`,
  failedStatus: (status: number) => `The server answered with an error (${status}).`,
};


/** Internal link audit card (Research tab): from the scrape alone. */
export const LINKS = {
  title: 'Internal links',
  help: 'How the client website’s pages link to each other, from the scrape alone. No search data is needed.',
  scope: 'Only links between scraped pages are counted. A page no scraped page links to is listed as an orphan.',
  pages: 'Pages',
  bodyLinks: 'Links in the text',
  orphans: 'Orphan pages',
  nearOrphans: 'Pages with one link in',
  noOutgoing: 'Pages linking to nothing',
  top: 'Most linked pages (PageRank)',
  page: 'Page',
  inLinks: 'Links in',
  menuLinks: 'Menu/footer links in',
  outLinks: 'Links out',
  more: 'and {n} more',
  empty: 'No internal links yet: scrape the client website first.',
};

/** Core Web Vitals card (Research tab): PageSpeed Insights on the most linked pages. */
export const VITALS = {
  title: 'Core Web Vitals',
  help: 'How fast and stable the client website’s most linked pages are, from Google PageSpeed Insights: real visitors over 28 days when Google has them, else one simulated load.',
  off: 'Core Web Vitals is switched off: an operator sets PAGESPEED_API_KEY and CP_PSI_ENABLED=true.',
  mobile: 'Mobile',
  desktop: 'Desktop',
  measure: 'Measure now',
  measuring: 'Measuring…',
  needsUnlock: 'Unlock the project (as an editor) to measure.',
  done: (ok: number, asked: number) => `Measured ${ok} of ${asked} pages`,
  empty: 'Not measured yet.',
  latest: (when: string, strategy: string, pages: number) => `Latest run: ${when}, ${strategy}, ${pages} pages`,
  standin: 'Stand-in data',
  page: 'Page',
  score: 'Score (lab)',
  none: '–',
  fromField: 'from real visitors',
  fromWebsite: 'from real visitors of the whole website: this page has too few of its own',
  websiteMark: '(whole website)',
  fromLab: 'from one simulated load',
  ratings: { good: 'Good', needs_improvement: 'Needs improvement', poor: 'Poor' } as Record<'good' | 'needs_improvement' | 'poor', string>,
};

/** Portfolio: one read-only view across every project (directors). */
export const PORTFOLIO = {
  nav: 'Portfolio',
  title: 'Portfolio',
  help: 'Every client project in one place: urgent gaps, high alerts and the last scrape. Open a project for the detail.',
  urgentGaps: 'Urgent gaps',
  highAlerts: 'High alerts',
  projects: 'Projects',
  client: 'Client',
  open: 'Open gaps',
  urgent: 'Urgent',
  alerts: 'Alerts (high / medium / low)',
  lastScrape: 'Last scrape',
  noScrape: 'Not scraped',
  topGap: 'Most urgent gap',
  none: '-',
  confidential: 'Confidential',
  empty: 'No projects yet.',
};

/** Browser push notifications for human-in-the-loop reviews and approvals. */
export const PUSH_NOTIFICATIONS = {
  ariaLabel: 'Browser notifications',
  on: 'Browser alerts on (click to pause)',
  off: 'Enable browser alerts for human-in-the-loop approvals',
  blocked: 'Browser notifications are blocked in your browser settings',
  unsupported: 'Browser notifications are not supported here',
  enabledTitle: 'Browser alerts enabled',
  enabledBody: 'You will be notified whenever a scrape or approval needs a human reviewer.',
  readyTitle: (project: string) => `Ready for review: ${project}`,
  readyBody: (site: string) => `${site} reached its turn and is waiting for human approval to start.`,
  attentionTitle: (project: string) => `Human input needed: ${project}`,
  attentionBody: (site: string) => `${site} paused for review (approval, CAPTCHA, or block check).`,
};

/** Content Auditor: pages audited against the rulebook or a brand guide. */
export const CONTENT_AUDIT = {
  nav: 'Content Auditor',
  title: 'Content Auditor',
  subtitle: 'Audit pages against the RankUno content rulebook or a client brand guide',
  tile: 'Check pages against the content rulebook or a client brand guide: headings, keywords, meta, FAQs, missing sections, statistics and references. Uses pages already scraped in any project.',
  intro:
    'Choose the rules, then the pages. Pages are read from their stored copies (nothing is fetched); addresses that were never scraped are listed and can be sent to scraping. Rule-based checks only: no AI model is used.',
  step1: '1. The rules',
  shortIntro: 'Check scraped pages against the RankUno rulebook or a client brand guide. Rules only: no AI model is used and nothing is fetched.',
  newAudit: 'New audit',
  pagesLabel: 'Pages',
  projectLabel: 'Project',
  websitesLabel: 'Websites',
  rulesLabel: 'Rules',
  loadingRules: 'Loading the rules…',
  change: 'Change',
  moreOptions: 'More options: only some addresses, keywords, page type, reference links',
  manageGuides: 'Manage guidelines',
  guidelinesTitle: 'Guidelines',
  rulesForAudit: 'Rules for the next audit',
  audits: 'Audits',
  openAudit: 'Open',
  onlyAddresses: (n: number) => `Only the ${n.toLocaleString()} address${n === 1 ? '' : 'es'} under More options will be audited, not every page.`,
  step1Help: 'The default rulebook applies to every audit. A profile adds a client layer on top: upload a brand guide to make one.',
  profile: 'Rule profile',
  rules: (n: number) => `${n} rules`,
  uploadGuide: 'Upload a brand guideline (PDF, Word, text or Markdown)',
  forAll: 'For all projects',
  forProject: 'For one project',
  forAllHelp: 'A guideline for every client: choose it for any audit, or make it the default every audit starts from.',
  forProjectHelp: 'One client’s own guideline: applied by itself to every page of that project, on top of the guideline chosen above. A new one replaces the project’s previous one.',
  guideProject: 'The project this guideline is for',
  makeHouse: 'Use it by default for all projects',
  houseTag: 'default for all projects',
  useForAll: 'Make it the default for all projects',
  houseNow: (name: string) => `Default for all projects: ${name}.`,
  resetHouse: 'Reset the default to the RankUno rulebook',
  resetDone: 'Every audit now starts from the RankUno rulebook.',
  projectGuides: (list: string) => `Project guidelines (applied by themselves): ${list}.`,
  ownGuideApplies: (name: string) => `This project’s own guideline “${name}” is applied too.`,
  guidesApplied: (names: string[]) => `Guidelines: ${names.join(' + ')}`,
  guideName: 'Profile name, for example the client',
  chooseGuide: 'Choose the guide',
  guideRead: (file: string, n: number) => `${file}: ${n} rule(s) found. Untick the ones to leave out, then save.`,
  rule: 'Rule',
  howChecked: 'How it is checked',
  checkKinds: { wired: 'Automatic check', needs_values: 'Needs a value', judgement: 'Needs judgement' } as Record<string, string>,
  statusKinds: { duplicate: 'Already covered', override: 'Changes a rule', disable: 'Switches a rule off', CONFLICT_LOCKED: 'Locked rule: kept out' } as Record<string, string>,
  saveProfile: (n: number) => `Save the profile (${n} rule${n === 1 ? '' : 's'})`,
  profileSaved: (name: string, n: number) => `${name} saved: ${n} rules active.`,
  step2: '2. The pages',
  fromProject: 'A scraped project',
  fromList: 'A list of addresses',
  chooseProject: 'Choose a project (scraped clients)',
  pagesReady: (n: number) => `${n.toLocaleString()} page${n === 1 ? '' : 's'} ready`,
  client: 'client',
  competitor: 'competitor',
  sitesHelp: 'Leave the websites unticked to audit all of them, side by side.',
  urls: 'Addresses',
  urlsOptional: 'Optional: only these addresses (one per line). Leave empty to audit every scraped page.',
  urlsRequired: 'The addresses to audit, one per line. They are looked up in every project.',
  primary: 'Primary keyword (optional)',
  secondary: 'Secondary keywords, comma separated (optional)',
  pageType: 'Page type',
  pageTypes: { other: 'Any page', product: 'Product page', blog: 'Blog article', landing: 'Landing page' } as Record<string, string>,
  checkLinks: 'Open each page’s reference links to check them (requests to other websites)',
  checkAddresses: 'Check the addresses',
  start: 'Start the audit',
  listLabel: 'Address list',
  checked: (found: number, sites: string[], limit: number) =>
    `${found.toLocaleString()} page(s) ready to audit${sites.length ? ` on ${sites.join(', ')}` : ''}${found > limit ? `; the first ${limit.toLocaleString()} are audited` : ''}.`,
  missingTitle: (n: number) => `${n} address${n === 1 ? '' : 'es'} not scraped yet: they need scraping before they can be audited`,
  step3: '3. Audits',
  noAudits: 'No audit yet.',
  chooseAudit: 'Open an audit',
  status: { queued: 'Waiting', running: 'Running', finished: 'Finished', failed: 'Stopped' } as Record<string, string>,
  download: 'Download',
  formats: { xlsx: 'Excel (.xlsx)', csv: 'CSV', docx: 'Word (.docx)', pdf: 'PDF (.pdf)', json: 'JSON (.json)' } as Record<string, string>,
  truncated: (n: number) => `${n.toLocaleString()} more page(s) were left out by the page limit.`,
  scrapeMissing: 'Add these addresses to their websites and scrape them',
  scrapeQueued: (n: number, unplaced: number) =>
    `${n} address(es) added and scraping queued.${unplaced ? ` ${unplaced} could not be placed: add their website to a project first.` : ''}`,
  unlockToScrape: 'Unlock the project (on its page) to add addresses and scrape them.',
  metric: { pages: 'Pages audited', failed: 'Failed checks', blockers: 'Blockers', major: 'Major', minor: 'Minor', recs: 'Recommendations' },
  passRate: (rule: string) => `${rule} passed`,
  sideBySide: 'Side by side',
  topRules: 'Rules failing most',
  severity: 'Severity',
  pagesFailing: 'Pages failing',
  example: 'Example',
  pagesTitle: 'Every page',
  page: 'Page',
  website: 'Website',
  failedChecks: (n: number) => `${n} failed check${n === 1 ? '' : 's'}`,
  recsTitle: (n: number) => `${n} recommendation${n === 1 ? '' : 's'}`,
  needsClient: 'Needs the client',
};

/** The project's "AI answers (GEO)" tab: prompt-tracker reports read against the client's site. */
export const GEO = {
  tab: 'AI answers (GEO)',
  intro:
    'Upload a prompt-tracker report (the prompts, which AI platforms answered, what they cited and whether the client was named). The module reads every prompt on every platform with the setup below: is the client cited, is it mentioned, in how many runs, which competitors are, and which sources win the answer. The next steps match each prompt to the client\'s own pages and write the actions.',
  trackerTitle: 'Prompt-tracker report',
  setupTitle: 'Setup',
  planTitle: 'Full report and plan',
  uploadHelp:
    'Excel or CSV. The team\'s tracker layout is recognised by its headers. Nothing is sent to any AI platform: the module reads the report you upload.',
  upload: 'Upload a tracker report',
  download: 'Download the workbook',
  rebuild: 'Read again with the setup',
  none: 'No tracker report yet.',
  imported: (rows: number) => `Tracker report read: ${rows.toLocaleString()} prompt and platform rows.`,
  latest: (file: string, when: string, prompts: number, rows: number) =>
    `${file}, uploaded ${when}: ${prompts.toLocaleString()} prompts, ${rows.toLocaleString()} prompt and platform rows.`,
  citationRate: 'Citation rate',
  mentionRate: 'Mention rate',
  shareOfVoice: 'Share of voice',
  platform: 'Platform',
  rows: 'Rows',
  neither: 'Neither',
  domain: 'Domain',
  guess: 'First guess',
  citations: 'Citations',
  inSetup: 'in the setup',
  asCompetitor: 'Competitor',
  asOther: 'Other source',
  suggestions: 'Suggested competitors and sources',
  suggestionsHelp:
    'The websites the answers cite most often that are not the client\'s. Add the competitors the team did not list, and label aggregators, publishers and regulators, so the next reading counts them right.',
  added: (domain: string) => `${domain} added to the setup.`,
  draft: 'Not saved yet: this setup is prefilled from the project. Check it and save.',
  saved: 'Setup saved.',
  save: 'Save the setup',
  needsUnlock: 'Unlock the project to change the setup or upload a report.',
  addCompetitor: 'Add a competitor or source',
  remove: 'Remove',
  sections: {
    brand: 'A. Brand and market',
    competitors: 'B. Competitors and labelled sources',
    platforms: 'C-D. Prompts and AI platforms',
    content: 'E. Content scope and rules',
    offsite: 'F. Off-site',
    output: 'G. Output',
  },
  f: {
    brand: 'Brand names and aliases, in every language',
    brandHelp: 'Every name that counts as the client being mentioned, for example Manulife, \u5b8f\u5229, Manulife HK.',
    brandNeeded: 'Give at least one brand name.',
    products: 'Product and programme names that count as a mention',
    productsHelp: 'For example Vitality or a named plan.',
    owned: 'Owned domains (every client website and brand)',
    ownedNeeded: 'Give at least one owned domain.',
    market: 'Market',
    languages: 'Answer languages',
    compliance: 'Compliance profile',
    country: 'Country (2 letters)',
    countryBad: 'Two letters, for example HK or US.',
    compName: 'Name',
    compDomains: 'Domains',
    compAliases: 'Other names',
    nameNeeded: 'Give a name.',
    source: 'Where the prompts come from',
    platforms: 'AI platforms to analyse',
    platformsHelp: 'Each ticked platform gets its own figures. Unticked platforms are kept in the data but left out of the figures.',
    platformsNeeded: 'Tick at least one platform.',
    topics: 'Topics to focus on',
    stages: 'Buying stages to favour',
    types: 'Content types allowed',
    protected: 'Pages never to change',
    protectedHelp: 'Address folders such as /legal or /rates.',
    folders: 'Where new pages may go',
    guidelines: 'Brand and tone guidelines',
    approved: 'Approved claims',
    never: 'Claims never to make',
    oneLine: 'One per line.',
    reviewer: 'Compliance reviewer',
    reviewerEmail: 'Reviewer email',
    emailBad: 'This is not an email address.',
    offsite: 'Include off-site actions (outlets, comparison sites, communities)',
    outletsNever: 'Outlets or communities never to approach',
    output: 'What to produce',
    writer: 'Who writes briefs and drafts',
    writerHelp: 'Claude only for projects whose data may go to Claude; otherwise a context pack at $0.',
    maxCost: 'Highest cost for one report',
    holdout: 'Share of prompts held back to measure results',
    holdoutHelp: '0.2 = 20% of prompts get no action, as a comparison.',
    draftLanguages: 'Draft languages',
  },
  compliance: {
    none: 'None',
    us_life_insurance: 'US life insurance (state advertising rules)',
    us_annuities_broker_dealer: 'US annuities or broker-dealer (FINRA)',
    hk_insurance: 'Hong Kong insurance (Insurance Authority)',
    canada_insurance: 'Canada insurance',
    other: 'Other',
  },
  kinds: { competitor: 'Competitor', aggregator: 'Comparison / aggregator', publisher: 'Publisher', regulator: 'Regulator', ignore: 'Ignore' },
  read: { track: 'Track only', live_read: 'Read cited pages live', focused_scan: 'Scrape key pages' },
  source: { upload: 'Upload a tracker report', capture: 'Capture in the app', both: 'Both' },
  stages: { learn: 'Learn', compare: 'Compare', decide: 'Decide', onboard: 'Onboard', support: 'Support' },
  types: {
    faq_answers: 'FAQ answers',
    guides: 'Guides',
    comparisons: 'Comparisons',
    product_updates: 'Product page updates',
    calculators: 'Calculators',
    news: 'News',
    other: 'Other',
  },
  output: { diagnosis: 'Diagnosis only', briefs: 'Plus briefs', drafts: 'Plus briefs and drafts' },
  writer: { context_pack: 'Context pack ($0)', claude: 'Claude Opus 5.5' },
  plan: {
    help:
      'Builds the full report from the latest tracker report: every prompt matched to the client\'s own pages and rankings, the cause of every gap, a plan in priority order, the pages that win each answer read and compared, a brief per top action, the off-site sources, technical checks (AI crawlers, failing addresses, Copilot readiness) and a measurement plan. Free: it reads what the app holds, the cited pages and the client\'s robots.txt.',
    build: 'Build the full report',
    none: 'Not built yet: upload a tracker report, then build the full report.',
    state: (state: string, step: string, msg: string) =>
      state === 'running' ? `Building: ${step}` : state === 'done' ? `Built: ${msg}` : state === 'failed' ? `The build failed: ${msg}` : '',
    built: (when: string, actions: number, briefs: number, held: number, seconds: number) =>
      `Built ${when} in ${Math.round(seconds)} s: ${actions} actions, ${briefs} briefs; ${held} prompt x platform rows held back to measure results.`,
    blocked: (bot: string, domain: string, effect: string) => `${bot} is blocked on ${domain}: ${effect}.`,
    broken: (url: string, status: number | null, n: number) =>
      `The engines cite a failing client address ${n} time(s): ${url} (${status ?? 'no answer'}).`,
    action: 'Action',
    priority: 'Priority',
    type: 'Type',
    what: 'What to do',
    platforms: 'Platforms',
    brief: 'Brief',
    types: {
      fix: 'Fix',
      ranking: 'Ranking',
      update: 'Rewrite',
      create: 'Create',
      offsite: 'Off-site',
      defend: 'Defend',
    } as Record<string, string>,
    promptsOf: (prompts: string[]) => `Prompts: ${prompts.slice(0, 8).join(' | ')}${prompts.length > 8 ? ` (+${prompts.length - 8})` : ''}`,
    factors: (text: string) => `Priority factors: ${text}`,
    briefTitle: (id: string) => `Brief ${id}`,
    briefHelp:
      'The brief is the context pack ($0): give it to a writer or to Claude. It quotes the winning pages only to compare them; never copy them.',
    loading: 'Loading...',
    draftPack: (n: number) => `Draft as context packs (${n})`,
    draftClaude: (n: number) => `Draft with Claude (${n})`,
    draftsStarted: (n: number) => `${n} draft(s) started; follow them in the Analyst cards tab too.`,
    drafts: 'Drafts',
    draftsHelp:
      'Drafts run as the "AI Answer Content Draft (GEO)" analyst card: every statement must cite the client\'s own pages. Claude drafts are checked for compliance (superlatives, competitor comparisons, claims never to make, figures without a source) before review.',
    status: 'Status',
    compliance: 'Compliance check',
    noFlags: 'nothing flagged',
    run: 'Run',
    media: 'Add a media-mention report',
    mediaDone: (outlets: number, mentioning: number) =>
      `${outlets} outlets read (${mentioning} mention the client); the off-site sheet uses them on the next build.`,
    capture: 'Capture answers in the app (backup)',
    captureHelp:
      'Asks the tracker\'s prompts on the ticked platforms through Bright Data, several runs each, and reads the answers like an uploaded report. Paid: off until a token, each platform\'s dataset and a monthly cap are set; ChatGPT is captured as users see it (a decision of 1 December 2026).',
    captureSize: (prompts: number, platforms: number, runs: number, answers: number, usd: number) =>
      `${prompts} prompts x ${platforms} platforms x ${runs} runs = ${answers} answers, at most ${usd.toFixed(2)} USD.`,
    captureOff: (why: string) => `Capture cannot start: ${why}.`,
    captureStart: 'Start the capture',
    captureStarted: 'Capture started.',
    captureState: (state: string, done: number, total: number, usd: number) => `${state}: ${done} of ${total} answers, ${usd.toFixed(2)} USD.`,
  },
};

/** The topical map at the top of the Themes tab (RFC 0010). */
export const TOPICAL = {
  title: 'Topical map: searches, pages and priorities',
  intro:
    'Groups the searches people make into themes and pages, finds the client page for each, shows where competitors are ahead, and puts the work in order. It uses whatever the project has: keyword exports, Search Console, Semrush and the scraped pages.',
  build: 'Build the topical map',
  started: 'The build has started.',
  failed: (why: string) => `The last build failed: ${why}`,
  none: 'No topical map has been built yet.',
  needsUnlock: 'Unlock the project to build the map, upload exports or approve themes.',
  upload: 'Add a keyword export',
  uploaded: 'Export added: build the map to use it.',
  removed: 'Export removed.',
  workbook: 'Download the topical map',
  urls: (n: number) => (n > 0 ? `Client addresses (${n.toLocaleString()} added)` : 'Add client addresses'),
  urlsTitle: 'Client addresses',
  urlsHelp:
    'Only needed when the website has no sitemap or was scraped in part. Paste one address per line; this replaces the earlier list.',
  saveUrls: 'Save the addresses',
  urlsSaved: 'Addresses saved.',
  source: 'Source',
  state: 'State',
  details: 'Details',
  gives: 'What it adds',
  states: { used: 'Used', ready: 'Ready', missing: 'Missing', refused: 'Not available' } as Record<string, string>,
  themesTitle: 'Themes',
  themesHelp: 'Rename, remove or add themes, then approve them. The next build sorts every search into this list.',
  approved: 'Approved',
  notApproved: 'Suggested, not approved yet',
  theme: 'Theme',
  belongs: 'What belongs here',
  fit: 'Business fit',
  remove: 'Remove',
  addTheme: 'Add a theme',
  approve: 'Approve the themes',
  themesSaved: 'Themes approved: build the map again to use them.',
  when: 'When',
  allThemes: 'All themes',
  what: 'What to do',
  page: 'Page',
  demand: 'Monthly searches',
  difficulty: 'Difficulty',
  position: 'Client position',
  competitor: 'Closest competitor',
  extra: 'Extra visits in reach',
  searches: (n: number) => `${n} searches:`,
  suite: 'Product line',
  subtheme: 'Sub-theme',
  coverageTitle: (gaps: number) => `Coverage against competitors (${gaps} gaps)`,
  coverageHelp:
    'Client pages are complete. A competitor page is counted only when it ranks in Google, so it certainly exists; competitors may have more.',
  coverage: 'Coverage',
  clientUrls: 'Client pages',
  rivalUrls: 'Competitor pages known',
};
