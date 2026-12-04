/**
 * The project's "Monitoring" tab: run a check, read its alerts, what changed on each
 * website and how themes moved, and set how the project is watched.
 */
import { RadarChartOutlined } from '@ant-design/icons';
import {
  Alert as AntAlert,
  App as AntApp,
  Button,
  Card,
  Empty,
  Form,
  Input,
  InputNumber,
  List,
  Select,
  Space,
  Switch,
    Tag,
  Tooltip,
  Typography,
} from 'antd';
import { DownloadBar } from '../components/DataDownload';
import { DataTable } from '../components/DataTable';
import { useEffect } from 'react';
import {
  splitAddresses,
  splitLines,
  useMonitorCheck,
  useRunCheck,
  useSetWatch,
  useWatchSettings,
  type MonitorCheck,
  type PageChange,
  type RankSignal,
  type SiteDiff,
  type ThemeDrift,
  type WatchBody,
  type WatchSettings,
} from '../api/monitoring';
import type { Project } from '../api/projects';
import { DownloadMenu } from '../components/DownloadMenu';
import { RecrawlCard } from './RecrawlCard';
import { QueryState } from '../components/QueryState';
import { DATA_COLUMNS, DATA_NAMES, MONITORING, RECRAWL, THEMES } from '../vocabulary';
import { ActionEta } from '../components/Eta';

const RESCRAPE_DAYS = [0, 1, 3, 7, 14, 30];

function counts(map: Record<string, number>): string {
  return Object.entries(map)
    .map(([k, v]) => `${k} ${v}`)
    .join(', ');
}

/** What got worse for search engines on a page, in plain words (mirrors the server's list). */
function seoRegressions(c: PageChange): string[] {
  const out: string[] = [];
  if (c.noindex === 'added') out.push('now noindex');
  if (c.canonical_moved) out.push(`canonical now points to ${c.head_changes.canonical?.after ?? 'another page'}`);
  if (c.schema_broken) out.push('structured data no longer readable');
  if (c.schema_removed?.length) out.push(`structured data removed: ${c.schema_removed.join(', ')}`);
  const alt = c.images_missing_alt;
  if (alt && alt[1] - alt[0] >= 3) out.push(`images without alt text ${alt[0]} → ${alt[1]}`);
  return out;
}

function SiteDetail({ site }: { site: SiteDiff }) {
  return (
    <Space direction="vertical" style={{ width: '100%', minWidth: 0, overflowWrap: 'anywhere' }}>
      {site.note ? <Typography.Text type="secondary">{site.note}</Typography.Text> : null}
      {site.meaning_note ? <Typography.Text type="secondary">{site.meaning_note}</Typography.Text> : null}
      {site.changed_pages.length > 0 ? (
        <List
          size="small"
          header={<Typography.Text strong>{MONITORING.changedPages}</Typography.Text>}
          dataSource={site.changed_pages}
          renderItem={(c) => (
            <List.Item>
              <Space direction="vertical" size={2} style={{ width: '100%' }}>
                <Space wrap>
                  <a href={c.url} target="_blank" rel="noreferrer noopener">
                    {c.title ?? c.url}
                  </a>
                  {c.is_pillar ? <Tag color="purple">{MONITORING.pillar}</Tag> : null}
                  {c.theme ? <Tag>{c.theme}</Tag> : null}
                  <Typography.Text type="secondary">
                    {MONITORING.columns.drift} {Math.round(c.drift * 100)}% · +{c.sections_added} −{c.sections_removed}
                  </Typography.Text>
                  {c.meaning != null ? (
                    <Tooltip title={MONITORING.meaningHelp}>
                      <Tag color={c.meaning < MONITORING.topicDrift ? 'orange' : undefined}>
                        {c.meaning < MONITORING.topicDrift ? MONITORING.topicMoved : MONITORING.topicKept}{' '}
                        {c.meaning.toFixed(2)}
                      </Tag>
                    </Tooltip>
                  ) : null}
                </Space>
                {c.words_before || c.words_after ? (
                  <Typography.Text type={c.words_after - c.words_before >= 500 ? 'warning' : 'secondary'}>
                    {RECRAWL.words(c.words_before, c.words_after)}
                  </Typography.Text>
                ) : null}
                {c.headings_added.length > 0 ? (
                  <Typography.Text type="secondary">
                    {RECRAWL.headingsAdded}: {c.headings_added.slice(0, 5).join(' · ')}
                  </Typography.Text>
                ) : null}
                {c.headings_removed.length > 0 ? (
                  <Typography.Text type="secondary">
                    {RECRAWL.headingsRemoved}: {c.headings_removed.slice(0, 5).join(' · ')}
                  </Typography.Text>
                ) : null}
                {c.new_terms.length > 0 ? (
                  <Space wrap size={4}>
                    <Typography.Text type="secondary">{RECRAWL.newTerms}:</Typography.Text>
                    {c.new_terms.slice(0, 10).map((t) => (
                      <Tag key={t} color="green">
                        {t}
                      </Tag>
                    ))}
                    {c.dropped_terms.slice(0, 6).map((t) => (
                      <Tag key={`-${t}`} style={{ textDecoration: 'line-through' }}>
                        {t}
                      </Tag>
                    ))}
                  </Space>
                ) : null}
                {Object.keys(c.blocks_added).length + Object.keys(c.blocks_removed).length > 0 ? (
                  <Typography.Text type="warning">{RECRAWL.blocks(c.blocks_added, c.blocks_removed)}</Typography.Text>
                ) : null}
                {seoRegressions(c).length > 0 ? (
                  <Typography.Text type="danger">
                    {MONITORING.seoWorse}: {seoRegressions(c).join(' · ')}
                  </Typography.Text>
                ) : null}
                {c.schema_added?.length ? (
                  <Typography.Text type="secondary">
                    {MONITORING.schemaAdded}: {c.schema_added.join(', ')}
                  </Typography.Text>
                ) : null}
                {c.ctas_added?.length ? (
                  <Typography.Text type="secondary">
                    {MONITORING.ctasAdded}: {c.ctas_added.slice(0, 4).map((t) => `“${t}”`).join(' · ')}
                  </Typography.Text>
                ) : null}
                {Object.entries(c.head_changes).map(([field, v]) => (
                  <Typography.Text key={field} type="secondary">
                    {field}: “{v.before}” → “{v.after}”
                  </Typography.Text>
                ))}
                {c.prices.map((p) => (
                  <Typography.Text key={`${p.context}${p.after}`} type="danger">
                    {MONITORING.priceChange(p.before, p.after)} ({p.context})
                  </Typography.Text>
                ))}
                {c.added_text.slice(0, 2).map((t) => (
                  <Typography.Paragraph
                    key={t}
                    type="success"
                    ellipsis={{ rows: 2, tooltip: t }}
                    style={{ marginBottom: 0, maxWidth: '100%' }}
                  >
                    + {t}
                  </Typography.Paragraph>
                ))}
              </Space>
            </List.Item>
          )}
        />
      ) : null}
      {site.new_pages.length > 0 ? (
        <Typography.Paragraph style={{ marginBottom: 0 }}>
          <Typography.Text strong>{MONITORING.newPages}: </Typography.Text>
          {site.new_pages.slice(0, 15).map((p) => (
            <Tag key={p.url}>
              <a href={p.url} target="_blank" rel="noreferrer noopener">
                {p.title ?? p.url}
              </a>
            </Tag>
          ))}
          {site.new_pages.length > 15 ? `+${site.new_pages.length - 15}` : null}
        </Typography.Paragraph>
      ) : null}
      {site.removed_pages.length > 0 ? (
        <Typography.Paragraph style={{ marginBottom: 0 }}>
          <Typography.Text strong>{MONITORING.removedPages}: </Typography.Text>
          {site.removed_pages.map((p) => p.title ?? p.url).join(' · ')}
        </Typography.Paragraph>
      ) : null}
      {site.template_changes.length > 0 ? (
        <Typography.Paragraph type="secondary" style={{ marginBottom: 0 }}>
          {MONITORING.templateTitle}:{' '}
          {site.template_changes
            .slice(0, 8)
            .map((t) => `“${t.line}” (+${t.added_on} / −${t.removed_on})`)
            .join(' · ')}
        </Typography.Paragraph>
      ) : null}
    </Space>
  );
}

function SignalsCard({ check }: { check: MonitorCheck }) {
  const s = check.signals;
  if (!s) return null;
  const notes = [s.research_note, s.backlinks_note].filter(Boolean);
  return (
    <Card
      size="small"
      title={
        <Space wrap>
          {MONITORING.signals}
          {s.dummy ? <Tag color="gold">{MONITORING.dummy}</Tag> : null}
        </Space>
      }
    >
      <Space direction="vertical" size={8} style={{ width: '100%', minWidth: 0 }}>
        <Typography.Text type="secondary">{MONITORING.signalsIntro}</Typography.Text>
        {notes.map((n) => (
          <Typography.Text key={n} type="secondary">
            · {n}
          </Typography.Text>
        ))}
        {s.rankings.length === 0 ? (
          <Typography.Text type="secondary">{MONITORING.noRankMoves}</Typography.Text>
        ) : (
          <DataTable<RankSignal>
            name={DATA_NAMES.rankings}
            scroll={{ x: true }}
            rowKey={(r) => `${r.website}|${r.keyword}`}
            size="small"
            pagination={{ pageSize: 15, hideOnSinglePage: true }}
            dataSource={s.rankings}
            columns={[
              {
                title: MONITORING.rankColumns.website,
                render: (_v, r) => (r.role === 'client' ? <strong>{r.name}</strong> : r.name),
              },
              { title: MONITORING.rankColumns.keyword, dataIndex: 'keyword' },
              {
                title: MONITORING.rankColumns.move,
                render: (_v, r) => (
                  <Space wrap size={4}>
                    <span>
                      {MONITORING.place(r.before)} → {MONITORING.place(r.after)}
                    </span>
                    {r.uncertain ? <Tag>{MONITORING.uncertain}</Tag> : null}
                    {r.role === 'competitor' ? (
                      <Typography.Text type="secondary">{MONITORING.clientAt(r.client_position)}</Typography.Text>
                    ) : null}
                  </Space>
                ),
              },
              { title: MONITORING.rankColumns.volume, render: (_v, r) => r.volume.toLocaleString() },
              {
                title: (
                  <Tooltip title={MONITORING.causeHelp}>
                    <span>{MONITORING.rankColumns.cause}</span>
                  </Tooltip>
                ),
                dataIndex: 'page_change',
              },
            ]}
          />
        )}
        {s.links.map((l) => (
          <Typography.Text key={l.website} type={l.role === 'client' && l.lost.length ? 'warning' : undefined}>
            {MONITORING.linkRow(l)}
            {l.note ? ` (${l.note})` : ''}
          </Typography.Text>
        ))}
        {check.notes?.length ? (
          <Typography.Paragraph type="secondary" style={{ marginBottom: 0 }}>
            {MONITORING.checkNotes}: {check.notes.join(' · ')}
          </Typography.Paragraph>
        ) : null}
      </Space>
    </Card>
  );
}

function CheckView({ check }: { check: MonitorCheck }) {
  const moved = check.theme_drift.filter(
    (t) =>
      t.status !== 'existing' ||
      Object.keys(t.new_pages).length > 0 ||
      Object.keys(t.removed_pages).length > 0 ||
      t.ownership_before !== t.ownership_after,
  );
  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Card size="small" title={MONITORING.alerts}>
        {check.alerts.length === 0 ? (
          <Typography.Text type="secondary">{MONITORING.noAlerts}</Typography.Text>
        ) : (
          <>
          <DownloadBar
            name={MONITORING.alerts}
            rows={check.alerts}
            columns={[
              { title: DATA_COLUMNS.severity, download: (a) => MONITORING.severity[a.severity] },
              { title: DATA_COLUMNS.title, dataIndex: 'title' },
              { title: DATA_COLUMNS.detail, dataIndex: 'detail' },
            ]}
          />
          <List
            size="small"
            dataSource={check.alerts}
            renderItem={(a) => (
              <List.Item>
                <Space direction="vertical" size={2}>
                  <Space wrap>
                    <Tag color={MONITORING.severityColor[a.severity]}>{MONITORING.severity[a.severity]}</Tag>
                    <Typography.Text strong>{a.title}</Typography.Text>
                  </Space>
                  <Typography.Text type="secondary">{a.detail}</Typography.Text>
                </Space>
              </List.Item>
            )}
          />
          </>
        )}
      </Card>
      <SignalsCard check={check} />
      <DataTable<SiteDiff>
        name={DATA_NAMES.checkedWebsites}
        scroll={{ x: true }}
        rowKey="website"
        size="small"
        pagination={false}
        dataSource={check.websites}
        expandable={{ expandedRowRender: (s) => <SiteDetail site={s} /> }}
        columns={[
          {
            title: MONITORING.columns.website,
            dataIndex: 'name',
            render: (name: string, s) => (s.role === 'client' ? <strong>{name}</strong> : name),
          },
          { title: MONITORING.columns.new, render: (_v, s) => s.new_pages.length },
          { title: MONITORING.columns.removed, render: (_v, s) => s.removed_pages.length },
          { title: MONITORING.columns.changed, render: (_v, s) => s.changed_pages.length },
          { title: MONITORING.columns.template, render: (_v, s) => s.template_changes.length },
          { title: MONITORING.columns.drift, render: (_v, s) => `${Math.round(s.drift * 100)}%` },
          { title: MONITORING.note, dataIndex: 'note' },
        ]}
      />
      <Card size="small" title={MONITORING.drift}>
        {moved.length === 0 ? (
          <Typography.Text type="secondary">{MONITORING.noDrift}</Typography.Text>
        ) : (
          <DataTable<ThemeDrift>
            name={MONITORING.drift}
            scroll={{ x: true }}
            rowKey="theme_id"
            size="small"
            pagination={{ pageSize: 15, hideOnSinglePage: true }}
            dataSource={moved}
            columns={[
              { title: MONITORING.driftColumns.theme, dataIndex: 'label' },
              { title: MONITORING.driftColumns.status, render: (_v, t) => MONITORING.driftStatus[t.status] },
              {
                title: MONITORING.driftColumns.ownership,
                render: (_v, t) =>
                  t.ownership_before && t.ownership_before !== t.ownership_after
                    ? `${THEMES.ownership[t.ownership_before] ?? t.ownership_before} → ${THEMES.ownership[t.ownership_after ?? ''] ?? '-'}`
                    : (THEMES.ownership[t.ownership_after ?? ''] ?? '-'),
              },
              { title: MONITORING.driftColumns.newPages, render: (_v, t) => counts(t.new_pages) },
              { title: MONITORING.driftColumns.removed, render: (_v, t) => counts(t.removed_pages) },
            ]}
          />
        )}
      </Card>
    </Space>
  );
}

/** The form's fields: the body, with the two lists typed as text. */
type WatchForm = Omit<WatchBody, 'core_urls' | 'digest_to'> & { core_urls_text?: string; digest_to_text?: string };

function toForm(w: WatchSettings): WatchForm {
  return {
    auto_check: w.auto_check,
    rescrape_every_days: w.rescrape_every_days,
    push_threshold: w.push_threshold,
    smart_recrawl: w.smart_recrawl,
    other_every_days: w.other_every_days,
    use_sitemaps: w.use_sitemaps,
    rank_min_volume: w.rank_min_volume ?? 50,
    digest_level: w.digest_level ?? 'off',
    core_urls_text: w.core_urls.join('\n'),
    digest_to_text: '',
  };
}

function toBody(values: WatchForm, current: WatchSettings | undefined): WatchBody {
  const { core_urls_text, digest_to_text, ...rest } = values;
  const body: WatchBody = { ...rest };
  const pinned = splitLines(core_urls_text);
  // sent only when changed, so saving other settings never re-checks the pinned pages
  if (pinned.join('\n') !== (current?.core_urls ?? []).join('\n')) body.core_urls = pinned;
  const addresses = splitAddresses(digest_to_text);
  if (addresses.length > 0) body.digest_to = addresses;
  return body;
}

function WatchCard({ project, token }: { project: Project; token: string | null }) {
  const watch = useWatchSettings(project.project_id);
  const save = useSetWatch(project.project_id);
  const [form] = Form.useForm<WatchForm>();
  const { message } = AntApp.useApp();
  useEffect(() => {
    if (watch.data) form.setFieldsValue(toForm(watch.data));
  }, [watch.data, form]);
  return (
    <Card size="small" title={MONITORING.watch}>
      <QueryState query={watch} rows={3}>
        {() => (
          <Form
            form={form}
            layout="vertical"
            disabled={token === null}
            onFinish={(values) =>
              save.mutate(
                { body: toBody(values, watch.data), token },
                { onSuccess: () => void message.success(MONITORING.saved), onError: (e) => void message.error(e.message) },
              )
            }
          >
            <Form.Item name="auto_check" label={MONITORING.autoCheck} extra={MONITORING.autoCheckHelp} valuePropName="checked">
              <Switch aria-label={MONITORING.autoCheck} />
            </Form.Item>
            <Form.Item name="rescrape_every_days" label={MONITORING.rescrape} extra={MONITORING.rescrapeHelp}>
              <Select
                aria-label={MONITORING.rescrape}
                style={{ maxWidth: 260 }}
                options={RESCRAPE_DAYS.map((d) => ({ value: d, label: d === 0 ? MONITORING.rescrapeOff : MONITORING.everyDays(d) }))}
              />
            </Form.Item>
            <Form.Item name="smart_recrawl" label={RECRAWL.smart} extra={RECRAWL.smartHelp} valuePropName="checked">
              <Switch aria-label={RECRAWL.smart} />
            </Form.Item>
            <Form.Item name="other_every_days" label={RECRAWL.otherEvery}>
              <Select
                aria-label={RECRAWL.otherEvery}
                style={{ maxWidth: 260 }}
                options={[7, 14, 30, 60, 90].map((d) => ({ value: d, label: MONITORING.everyDays(d) }))}
              />
            </Form.Item>
            <Form.Item name="use_sitemaps" label={RECRAWL.sitemaps} extra={RECRAWL.sitemapsHelp} valuePropName="checked">
              <Switch aria-label={RECRAWL.sitemaps} />
            </Form.Item>
            <Form.Item name="push_threshold" label={MONITORING.pushThreshold}>
              <InputNumber aria-label={MONITORING.pushThreshold} min={1} max={100} />
            </Form.Item>
            <Form.Item name="core_urls_text" label={MONITORING.coreUrls} extra={MONITORING.coreUrlsHelp}>
              <Input.TextArea aria-label={MONITORING.coreUrls} autoSize={{ minRows: 2, maxRows: 8 }} />
            </Form.Item>
            <Form.Item name="rank_min_volume" label={MONITORING.rankMinVolume} extra={MONITORING.rankMinVolumeHelp}>
              <InputNumber aria-label={MONITORING.rankMinVolume} min={0} max={1000000} />
            </Form.Item>
            <Form.Item name="digest_level" label={MONITORING.digest}>
              <Select
                aria-label={MONITORING.digest}
                style={{ maxWidth: 260 }}
                options={Object.entries(MONITORING.digestLevels).map(([value, label]) => ({ value, label }))}
              />
            </Form.Item>
            <Form.Item
              name="digest_to_text"
              label={MONITORING.digestTo}
              extra={MONITORING.digestToHelp(watch.data?.digest_to ?? [])}
            >
              <Input.TextArea aria-label={MONITORING.digestTo} autoSize={{ minRows: 1, maxRows: 4 }} />
            </Form.Item>
            {watch.data?.last_digest_at ? (
              <Typography.Paragraph type="secondary">
                {MONITORING.lastDigest(
                  new Date(watch.data.last_digest_at).toLocaleString(),
                  watch.data.last_digest_note ?? '',
                )}
              </Typography.Paragraph>
            ) : null}
            <Button htmlType="submit" loading={save.isPending}>
              {MONITORING.save}
            </Button>
          </Form>
        )}
      </QueryState>
    </Card>
  );
}

export function MonitoringTab({ project, token }: { project: Project; token: string | null }) {
  const check = useMonitorCheck(project.project_id);
  const run = useRunCheck(project.project_id);
  const { message } = AntApp.useApp();
  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <AntAlert type="info" showIcon message={MONITORING.intro} />
      <QueryState query={check} rows={6}>
        {(c) => (
          <Space direction="vertical" size={16} style={{ width: '100%' }}>
            <Space wrap>
              <Tooltip title={token === null ? MONITORING.needsUnlock : undefined}>
                <Button
                  type={c === null ? 'primary' : 'default'}
                  icon={<RadarChartOutlined />}
                  disabled={token === null}
                  loading={run.isPending}
                  onClick={() => run.mutate(token, { onError: (e) => void message.error(e.message) })}
                >
                  {run.isPending ? MONITORING.running : MONITORING.run}
                </Button>
              </Tooltip>
              <ActionEta kind="monitoring_check" units={project.sites.length} pending={run.isPending} />
              {c !== null ? (
                <DownloadMenu projectId={project.project_id} reportKey="monitoring" />
              ) : null}
              {c !== null ? (
                <DownloadMenu
                  projectId={project.project_id}
                  reportKey="monitoring_history"
                  label={MONITORING.downloadHistory}
                />
              ) : null}
              {c !== null ? (
                <Typography.Text type="secondary">
                  {MONITORING.ranAt(new Date(c.created_at).toLocaleString(), c.trigger === 'auto')} ·{' '}
                  {MONITORING.stats(c.stats)}
                </Typography.Text>
              ) : null}
            </Space>
            {token === null ? <Typography.Text type="secondary">{MONITORING.needsUnlock}</Typography.Text> : null}
            {c === null ? <Empty description={MONITORING.empty} /> : <CheckView check={c} />}
          </Space>
        )}
      </QueryState>
      <RecrawlCard project={project} token={token} />
      <WatchCard project={project} token={token} />
    </Space>
  );
}
