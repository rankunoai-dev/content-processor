/**
 * Research tab: the Search Console import and the page report (per-page search
 * performance, competing pages, pages stuck at 4-20, internal link suggestions,
 * Search Console CTR, unlinked and unranked pages).
 */
import { CloudDownloadOutlined, DownloadOutlined, UploadOutlined } from '@ant-design/icons';
import { Alert, App as AntApp, Button, Card, Input, Select, Space, Tabs, Tag, Typography, Upload } from 'antd';
import { DataTable } from '../components/DataTable';
import { useMemo, useState } from 'react';
import type { Project } from '../api/projects';
import {
  researchApi,
  useGsc,
  useGscStatus,
  useImportGsc,
  usePageReport,
  usePullGsc,
  type Cannibalisation,
  type ConsolidationPair,
  type CtrOpportunity,
  type PageAlignment,
  type LinkSuggestion,
  type PageReport,
  type PageRow,
} from '../api/research';
import { QueryState } from '../components/QueryState';
import { DATA_NAMES, RESEARCH } from '../vocabulary';
import { ActionEta } from '../components/Eta';

const C = RESEARCH.pageColumns;

function Url({ url }: { url: string }) {
  return (
    <a href={url} target="_blank" rel="noreferrer noopener" style={{ overflowWrap: 'anywhere' }}>
      {url}
    </a>
  );
}

function pct(v: number | null): string {
  return v === null ? '-' : `${(v * 100).toFixed(1)}%`;
}

export function GscCard({ project, token }: { project: Project; token: string | null }) {
  const options = useMemo(
    () =>
      project.sites
        .filter((s) => s.role === 'client' && s.domains.length > 0)
        .map((s) => ({ value: s.domains[0] as string, label: `${s.name} (${s.domains[0] as string})` })),
    [project],
  );
  const [website, setWebsite] = useState<string | undefined>(options[0]?.value);
  const [siteUrl, setSiteUrl] = useState('');
  const saved = useGsc(project.project_id);
  const gscStatus = useGscStatus();
  const pull = usePullGsc(project.project_id);
  const run = useImportGsc(project.project_id);
  const { message } = AntApp.useApp();
  const apiEnabled = gscStatus.data?.enabled ?? false;
  return (
    <Card size="small" title={RESEARCH.gscTitle}>
      <Space direction="vertical" style={{ width: '100%' }}>
        <Typography.Text type="secondary">{RESEARCH.gscHelp}</Typography.Text>
        {gscStatus.data && !apiEnabled && gscStatus.data.refusal ? (
          <Alert type="info" showIcon message={gscStatus.data.refusal} />
        ) : null}
        {saved.data ? (
          <Typography.Text>
            {RESEARCH.gscSaved(saved.data.website, saved.data.period, saved.data.clicks, saved.data.impressions)}
          </Typography.Text>
        ) : null}
        <Space wrap>
          <Select
            aria-label={RESEARCH.website}
            style={{ minWidth: 260 }}
            value={website}
            onChange={setWebsite}
            options={options}
            disabled={token === null}
          />
          <Input
            aria-label={RESEARCH.gscSiteUrlPlaceholder}
            placeholder={RESEARCH.gscSiteUrlPlaceholder}
            style={{ minWidth: 260 }}
            value={siteUrl}
            onChange={(e) => setSiteUrl(e.target.value)}
            disabled={!apiEnabled || token === null || pull.isPending}
          />
          <Button
            type="primary"
            icon={<CloudDownloadOutlined />}
            loading={pull.isPending}
            disabled={!apiEnabled || token === null || website === undefined}
            onClick={() => {
              if (website !== undefined) {
                pull.mutate(
                  { website, siteUrl: siteUrl.trim() || undefined, token },
                  {
                    onSuccess: (s) => void message.success(RESEARCH.gscPulled(s.queries, s.pages)),
                    onError: (e) => void message.error(e.message),
                  },
                );
              }
            }}
          >
            {pull.isPending ? RESEARCH.gscPulling : RESEARCH.gscPull}
          </Button>
          {apiEnabled ? <ActionEta kind="gsc_pull" pending={pull.isPending} /> : null}
          <Upload
            accept=".zip,.csv,application/zip,text/csv"
            showUploadList={false}
            disabled={token === null || website === undefined}
            beforeUpload={(file) => {
              if (website !== undefined) {
                run.mutate(
                  { website, file, token },
                  {
                    onSuccess: (s) => void message.success(RESEARCH.gscImported(s.queries, s.pages)),
                    onError: (e) => void message.error(e.message),
                  },
                );
              }
              return false;
            }}
          >
            <Button icon={<UploadOutlined />} loading={run.isPending} disabled={token === null || website === undefined}>
              {RESEARCH.gscChoose}
            </Button>
          </Upload>
          {run.isPending ? <ActionEta kind="gsc_import" pending /> : null}
        </Space>
      </Space>
    </Card>
  );
}

function PagesTable({ name, rows }: { name: string; rows: PageRow[] }) {
  return (
    <DataTable<PageRow>
      name={name}
      rowKey="url"
      size="small"
      scroll={{ x: 1100 }}
      pagination={{ pageSize: 15, hideOnSinglePage: true }}
      dataSource={rows}
      columns={[
        {
          title: C.page,
          render: (_v, r) => (
            <Space direction="vertical" size={0}>
              <Url url={r.url} />
              {r.top_keyword ? <Typography.Text type="secondary">{r.top_keyword}</Typography.Text> : null}
            </Space>
          ),
        },
        { title: C.keywords, dataIndex: 'keywords', sorter: (a, b) => a.keywords - b.keywords },
        {
          title: C.volume,
          dataIndex: 'volume',
          sorter: (a, b) => a.volume - b.volume,
          render: (v: number) => v.toLocaleString(),
        },
        { title: C.visits, dataIndex: 'visits', sorter: (a, b) => a.visits - b.visits },
        { title: C.position, render: (_v, r) => r.average_position ?? '-' },
        {
          title: C.links,
          dataIndex: 'inbound_body_links',
          sorter: (a, b) => a.inbound_body_links - b.inbound_body_links,
        },
        { title: C.pagerank, dataIndex: 'pagerank', sorter: (a, b) => a.pagerank - b.pagerank },
        { title: C.words, render: (_v, r) => r.word_count ?? '-' },
        {
          title: C.gsc,
          render: (_v, r) =>
            r.gsc_impressions === null ? '-' : `${r.gsc_clicks ?? 0} / ${r.gsc_impressions.toLocaleString()}`,
        },
        {
          title: C.ga4,
          render: (_v, r) =>
            r.ga_sessions === null || r.ga_sessions === undefined
              ? '-'
              : `${r.ga_sessions.toLocaleString()} / ${(r.ga_conversions ?? 0).toLocaleString()}`,
        },
        {
          title: C.flags,
          render: (_v, r) => (
            <Space size={[4, 4]} wrap>
              {r.flags.map((f) => (
                <Tag key={f} color={f === 'not in the scrape' ? 'default' : 'orange'}>
                  {f}
                </Tag>
              ))}
            </Space>
          ),
        },
      ]}
    />
  );
}

function ReportTabs({ report }: { report: PageReport }) {
  const byUrl = useMemo(() => new Map(report.pages.map((p) => [p.url, p])), [report]);
  const stuck = report.stuck.map((u) => byUrl.get(u)).filter((p): p is PageRow => p !== undefined);
  const ranking = report.pages.filter((p) => p.keywords > 0);
  const tab = (label: string, n: number) => `${label} (${n})`;
  const plan = report.plan ?? null;
  const P = RESEARCH.planColumns;
  return (
    <Tabs
      items={[
        ...(plan && plan.source !== 'none'
          ? [
              {
                key: 'plan',
                label: tab(RESEARCH.planTab, plan.pairs.length),
                children: (
                  <Space direction="vertical" style={{ width: '100%' }}>
                    <Typography.Text type="secondary">
                      {RESEARCH.planHelp(
                        RESEARCH.planSource[plan.source] ?? plan.source,
                        plan.scored_pages,
                        plan.alignment.filter((a) => a.status === 'needs_work').length,
                      )}
                    </Typography.Text>
                    <DataTable<ConsolidationPair>
                      name={DATA_NAMES.consolidation}
                      rowKey="group"
                      size="small"
                      pagination={{ pageSize: 10, hideOnSinglePage: true }}
                      dataSource={plan.pairs}
                      expandable={{
                        expandedRowRender: (p) => (
                          <Space direction="vertical" size={2}>
                            {p.searches.map((s) => (
                              <Typography.Text key={`${s.query}${s.page}`}>
                                {s.query} <Tag>{s.funnel.toUpperCase()}</Tag>
                                <Typography.Text type="secondary">{Math.round(s.weight).toLocaleString()}</Typography.Text>
                              </Typography.Text>
                            ))}
                            {plan.links
                              .filter((x) => x.group === p.group)
                              .map((x) => (
                                <Typography.Text key={`${x.kind}${x.source}${x.destination}`} type="secondary">
                                  {`${x.kind.replace('_', ' ')}: ${x.source} → ${x.new_destination ?? x.destination}`}
                                  {x.suggested_anchor ? ` (“${x.suggested_anchor}”)` : ''}
                                </Typography.Text>
                              ))}
                          </Space>
                        ),
                      }}
                      columns={[
                        { title: P.group, dataIndex: 'group', width: 50 },
                        {
                          title: P.pattern,
                          render: (_v, p) => (
                            <Space direction="vertical" size={0}>
                              <Tag color={p.priority === 'High' ? 'red' : p.priority === 'Medium' ? 'orange' : 'blue'}>
                                {RESEARCH.pattern[p.pattern] ?? p.pattern}
                              </Tag>
                            </Space>
                          ),
                        },
                        { title: P.ranks, render: (_v, p) => <Url url={p.page} /> },
                        { title: P.owner, render: (_v, p) => <Url url={p.owner} /> },
                        { title: P.fix, dataIndex: 'fix' },
                      ]}
                    />
                  </Space>
                ),
              },
              {
                key: 'alignment',
                label: tab(RESEARCH.alignmentTab, plan.alignment.length),
                children: (
                  <DataTable<PageAlignment>
                    name={DATA_NAMES.alignment}
                    rowKey="url"
                    size="small"
                    pagination={{ pageSize: 15, hideOnSinglePage: true }}
                    dataSource={plan.alignment}
                    columns={[
                      { title: C.page, render: (_v, a) => <Url url={a.url} /> },
                      { title: P.share, render: (_v, a) => pct(a.share), sorter: (x, y) => x.share - y.share },
                      {
                        title: P.status,
                        render: (_v, a) => (
                          <Tag color={RESEARCH.alignmentColor[a.status]}>{RESEARCH.alignmentStatus[a.status] ?? a.status}</Tag>
                        ),
                      },
                      { title: C.volume, render: (_v, a) => Math.round(a.weight).toLocaleString() },
                    ]}
                  />
                ),
              },
            ]
          : []),
        {
          key: 'pages',
          label: tab(RESEARCH.pagesTabs.pages, ranking.length),
          children: <PagesTable name={RESEARCH.pagesTabs.pages} rows={ranking.length > 0 ? ranking : report.pages} />,
        },
        {
          key: 'cannibalisation',
          label: tab(RESEARCH.pagesTabs.cannibalisation, report.cannibalisation.length),
          children: (
            <DataTable<Cannibalisation>
              name={RESEARCH.pagesTabs.cannibalisation}
              rowKey={(c) => `${c.source}:${c.keyword}`}
              size="small"
              pagination={{ pageSize: 15, hideOnSinglePage: true }}
              dataSource={report.cannibalisation}
              columns={[
                { title: C.keyword, dataIndex: 'keyword' },
                { title: C.volume, render: (_v, c) => c.volume.toLocaleString() },
                {
                  title: C.pages,
                  render: (_v, c) => (
                    <Space direction="vertical" size={0}>
                      {c.pages.map((p) => (
                        <Url key={p} url={p} />
                      ))}
                    </Space>
                  ),
                },
                { title: C.found, render: (_v, c) => <Tag>{RESEARCH.foundBy[c.source] ?? c.source}</Tag> },
                { title: C.why, dataIndex: 'note' },
              ]}
            />
          ),
        },
        {
          key: 'stuck',
          label: tab(RESEARCH.pagesTabs.stuck, stuck.length),
          children: <PagesTable name={RESEARCH.pagesTabs.stuck} rows={stuck} />,
        },
        {
          key: 'links',
          label: tab(RESEARCH.pagesTabs.links, report.link_suggestions.length),
          children: (
            <DataTable<LinkSuggestion>
              name={RESEARCH.pagesTabs.links}
              rowKey={(s) => `${s.source_url}>${s.target_url}`}
              size="small"
              pagination={{ pageSize: 15, hideOnSinglePage: true }}
              dataSource={report.link_suggestions}
              columns={[
                { title: C.from, render: (_v, s) => <Url url={s.source_url} /> },
                { title: C.to, render: (_v, s) => <Url url={s.target_url} /> },
                { title: C.anchor, render: (_v, s) => <Typography.Text code>{s.anchor}</Typography.Text> },
                { title: C.why, dataIndex: 'reason' },
              ]}
            />
          ),
        },
        {
          key: 'ctr',
          label: tab(RESEARCH.pagesTabs.ctr, report.ctr_opportunities.length),
          children: (
            <DataTable<CtrOpportunity>
              name={RESEARCH.pagesTabs.ctr}
              rowKey={(o) => `${o.kind}:${o.label}`}
              size="small"
              pagination={{ pageSize: 15, hideOnSinglePage: true }}
              dataSource={report.ctr_opportunities}
              locale={{ emptyText: report.gsc_period === null ? RESEARCH.gscHelp : RESEARCH.noneHere }}
              columns={[
                {
                  title: C.page,
                  render: (_v, o) => (o.kind === 'page' ? <Url url={o.label} /> : <strong>{o.label}</strong>),
                },
                { title: C.position, dataIndex: 'position' },
                { title: C.ctr, render: (_v, o) => pct(o.ctr) },
                { title: C.usual, render: (_v, o) => pct(o.expected_ctr) },
                {
                  title: C.extra,
                  dataIndex: 'extra_clicks',
                  sorter: (a, b) => a.extra_clicks - b.extra_clicks,
                  render: (v: number) => v.toLocaleString(),
                },
              ]}
            />
          ),
        },
        {
          key: 'lists',
          label: tab(RESEARCH.pagesTabs.lists, report.orphans.length + report.zero_traffic.length),
          children: (
            <Space direction="vertical" style={{ width: '100%' }}>
              <Typography.Text strong>{`${RESEARCH.unlinkedTitle} (${report.orphans.length})`}</Typography.Text>
              <UrlList name={RESEARCH.unlinkedTitle} urls={report.orphans} />
              <Typography.Text strong>{`${RESEARCH.unrankedTitle} (${report.zero_traffic.length})`}</Typography.Text>
              <UrlList name={RESEARCH.unrankedTitle} urls={report.zero_traffic} />
            </Space>
          ),
        },
      ]}
    />
  );
}

function UrlList({ name, urls }: { name: string; urls: string[] }) {
  if (urls.length === 0) return <Typography.Text type="secondary">{RESEARCH.noneHere}</Typography.Text>;
  return (
    <DataTable<{ url: string }>
      name={name}
      rowKey="url"
      size="small"
      showHeader={false}
      pagination={{ pageSize: 10, hideOnSinglePage: true }}
      dataSource={urls.map((url) => ({ url }))}
      columns={[{ render: (_v, r) => <Url url={r.url} /> }]}
    />
  );
}

export function PageReportCard({ projectId }: { projectId: string }) {
  const report = usePageReport(projectId, true);
  return (
    <Card size="small" title={RESEARCH.pagesTitle}>
      <Space direction="vertical" style={{ width: '100%' }}>
        <Typography.Text type="secondary">{RESEARCH.pagesHelp}</Typography.Text>
        <QueryState query={report} rows={4}>
          {(r) =>
            r === null ? (
              <Typography.Text type="secondary">{RESEARCH.pagesEmpty}</Typography.Text>
            ) : (
              <Space direction="vertical" style={{ width: '100%' }}>
                <Space wrap>
                  <Button icon={<DownloadOutlined />} href={researchApi.pagesWorkbookUrl(projectId)}>
                    {RESEARCH.pagesWorkbook}
                  </Button>
                  <Typography.Text type="secondary">
                    {RESEARCH.pagesSummary(r.pages.length, r.pages.filter((p) => p.keywords > 0).length)}
                  </Typography.Text>
                </Space>
                {r.notes.length > 0 ? <Alert type="info" showIcon message={r.notes.join(' ')} /> : null}
                <ReportTabs report={r} />
              </Space>
            )
          }
        </QueryState>
      </Space>
    </Card>
  );
}
