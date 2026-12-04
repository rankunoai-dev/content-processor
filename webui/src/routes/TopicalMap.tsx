/**
 * The topical map at the top of the Themes tab: its sources, keyword exports, the theme
 * list to approve, the build, and the planned pages in priority order.
 */
import { DownloadOutlined, PlusOutlined, RocketOutlined, UploadOutlined } from '@ant-design/icons';
import { Alert, App as AntApp, Button, Card, Input, Modal, Segmented, Select, Space, Table, Tag, Typography, Upload } from 'antd';
import { useState } from 'react';
import type { Project } from '../api/projects';
import {
  topicalWorkbookUrl,
  useTopicalAction,
  useTopicalKeywords,
  useTopicalMap,
  useTopicalState,
  type TopicalCoverage,
  type TopicalMapData,
  type TopicalPage,
  type TopicalSource,
  type TopicalTheme,
} from '../api/topical';
import { DataTable } from '../components/DataTable';
import { Countdown } from '../components/Eta';
import { QueryState } from '../components/QueryState';
import { TOPICAL } from '../vocabulary';

const ACTION_COLOR: Record<string, string> = { Build: 'green', Improve: 'blue', Defend: 'default', Fix: 'red' };
const STATE_COLOR: Record<string, string> = { used: 'green', ready: 'green', missing: 'orange', refused: 'red' };
const FITS = ['High', 'Medium', 'Low'].map((value) => ({ value, label: value }));

function Sources({ rows }: { rows: TopicalSource[] }) {
  return (
    <Table<TopicalSource>
      rowKey="key"
      size="small"
      pagination={false}
      dataSource={rows}
      columns={[
        { title: TOPICAL.source, dataIndex: 'name' },
        { title: TOPICAL.state, dataIndex: 'state', render: (s: string) => <Tag color={STATE_COLOR[s]}>{TOPICAL.states[s]}</Tag> },
        { title: TOPICAL.details, dataIndex: 'detail' },
        { title: TOPICAL.gives, dataIndex: 'gives' },
      ]}
    />
  );
}

function ThemeEditor({ themes, approved, locked, saving, onSave }: {
  themes: TopicalTheme[];
  approved: boolean;
  locked: boolean;
  saving: boolean;
  onSave: (themes: TopicalTheme[]) => void;
}) {
  const [rows, setRows] = useState(themes);
  const set = (id: string, change: Partial<TopicalTheme>) =>
    setRows((old) => old.map((t) => (t.theme_id === id ? { ...t, ...change } : t)));
  const add = () => {
    const next = Math.max(0, ...rows.map((t) => Number(t.theme_id.slice(1)))) + 1;
    setRows([...rows, { theme_id: `t${next}`, name: '', description: '', fit: 'Medium', suite: '' }]);
  };
  return (
    <Card
      size="small"
      title={TOPICAL.themesTitle}
      extra={<Tag color={approved ? 'green' : 'orange'}>{approved ? TOPICAL.approved : TOPICAL.notApproved}</Tag>}
    >
      <Space direction="vertical" style={{ width: '100%' }}>
        <Typography.Text type="secondary">{TOPICAL.themesHelp}</Typography.Text>
        <Table<TopicalTheme>
          rowKey="theme_id"
          size="small"
          pagination={false}
          dataSource={rows}
          columns={[
            {
              title: TOPICAL.theme,
              width: 280,
              render: (_v, t) => (
                <Input aria-label={TOPICAL.theme} value={t.name} disabled={locked} onChange={(e) => set(t.theme_id, { name: e.target.value })} />
              ),
            },
            {
              title: TOPICAL.suite,
              width: 200,
              render: (_v, t) => (
                <Input aria-label={TOPICAL.suite} value={t.suite} disabled={locked} onChange={(e) => set(t.theme_id, { suite: e.target.value })} />
              ),
            },
            {
              title: TOPICAL.belongs,
              render: (_v, t) => (
                <Input.TextArea
                  aria-label={TOPICAL.belongs}
                  autoSize
                  value={t.description}
                  disabled={locked}
                  onChange={(e) => set(t.theme_id, { description: e.target.value })}
                />
              ),
            },
            {
              title: TOPICAL.fit,
              width: 120,
              render: (_v, t) => <Select value={t.fit} disabled={locked} options={FITS} onChange={(fit) => set(t.theme_id, { fit })} />,
            },
            {
              title: '',
              width: 90,
              render: (_v, t) => (
                <Button type="link" danger disabled={locked || rows.length === 1} onClick={() => setRows(rows.filter((r) => r.theme_id !== t.theme_id))}>
                  {TOPICAL.remove}
                </Button>
              ),
            },
          ]}
        />
        <Space>
          <Button icon={<PlusOutlined />} disabled={locked} onClick={add}>
            {TOPICAL.addTheme}
          </Button>
          <Button type="primary" disabled={locked || rows.some((t) => t.name.trim().length < 2)} loading={saving} onClick={() => onSave(rows)}>
            {TOPICAL.approve}
          </Button>
        </Space>
      </Space>
    </Card>
  );
}

function PageKeywords({ projectId, mapId, page }: { projectId: string; mapId: string; page: TopicalPage }) {
  const found = useTopicalKeywords(projectId, mapId, page.page_id);
  return (
    <Space direction="vertical" style={{ width: '100%' }}>
      <Typography.Text>{page.why}.</Typography.Text>
      {page.notes.map((n) => (
        <Typography.Text key={n} type="secondary">
          {n}
        </Typography.Text>
      ))}
      <QueryState query={found} rows={2}>
        {(d) => (
          <Typography.Text>
            {TOPICAL.searches(d.total)}{' '}
            {d.keywords
              .slice(0, 40)
              .map((k) => (k.volume === null ? k.keyword : `${k.keyword} (${k.volume.toLocaleString()})`))
              .join(' · ')}
          </Typography.Text>
        )}
      </QueryState>
    </Space>
  );
}

const GAPS: Record<string, string> = { Missing: 'red', 'Articles only': 'orange', 'Competitors stronger': 'orange' };

function Coverage({ rows }: { rows: TopicalCoverage[] }) {
  const order = (r: TopicalCoverage) => (r.status in GAPS ? Object.keys(GAPS).indexOf(r.status) : 9);
  return (
    <Card size="small" title={TOPICAL.coverageTitle(rows.filter((r) => r.status in GAPS).length)}>
      <Typography.Paragraph type="secondary">{TOPICAL.coverageHelp}</Typography.Paragraph>
      <DataTable<TopicalCoverage>
        name={TOPICAL.coverage}
        rowKey={(r) => `${r.theme_id} ${r.subtheme}`}
        size="small"
        scroll={{ x: 900 }}
        dataSource={[...rows].sort((a, b) => order(a) - order(b) || b.demand - a.demand)}
        pagination={{ pageSize: 10, hideOnSinglePage: true }}
        expandable={{ expandedRowRender: (r) => r.why }}
        columns={[
          { title: TOPICAL.coverage, dataIndex: 'status', render: (s: string) => <Tag color={GAPS[s] ?? 'green'}>{s}</Tag> },
          { title: TOPICAL.subtheme, dataIndex: 'subtheme' },
          { title: TOPICAL.theme, dataIndex: 'theme' },
          { title: TOPICAL.suite, dataIndex: 'suite' },
          { title: TOPICAL.clientUrls, align: 'right', render: (_v, r) => r.client_main + r.client_articles },
          {
            title: TOPICAL.rivalUrls,
            render: (_v, r) =>
              Object.entries(r.rivals).map(([name, [main, articles]]) => (
                <a key={name} href={r.proof[name]} target="_blank" rel="noreferrer noopener" style={{ marginRight: 12 }}>
                  {name} {main + articles}
                </a>
              )),
          },
          { title: TOPICAL.demand, dataIndex: 'demand', align: 'right', render: (v: number) => v.toLocaleString() },
        ]}
      />
    </Card>
  );
}

function Plan({ projectId, map }: { projectId: string; map: TopicalMapData }) {
  const [phase, setPhase] = useState('Do first');
  const [theme, setTheme] = useState<string | undefined>();
  const shown = map.pages.filter((p) => (phase === 'All' || p.phase === phase) && (!theme || p.theme_id === theme));
  const count = (name: string) => map.pages.filter((p) => name === 'All' || p.phase === name).length;
  return (
    <Space direction="vertical" style={{ width: '100%' }}>
      <Space wrap>
        <Segmented
          aria-label={TOPICAL.when}
          value={phase}
          onChange={(v) => setPhase(String(v))}
          options={['Do first', 'Next', 'Later', 'All'].map((value) => ({ value, label: `${value} (${count(value)})` }))}
        />
        <Select
          allowClear
          aria-label={TOPICAL.theme}
          placeholder={TOPICAL.allThemes}
          style={{ minWidth: 260 }}
          value={theme}
          onChange={setTheme}
          options={map.themes.themes.map((t) => ({ value: t.theme_id, label: t.name }))}
        />
      </Space>
      <DataTable<TopicalPage>
        name={TOPICAL.page}
        rowKey="page_id"
        size="small"
        scroll={{ x: 1000 }}
        dataSource={shown}
        pagination={{ pageSize: 25, hideOnSinglePage: true }}
        expandable={{ expandedRowRender: (p) => <PageKeywords projectId={projectId} mapId={map.map_id} page={p} /> }}
        columns={[
          { title: TOPICAL.what, dataIndex: 'action', render: (a: string) => <Tag color={ACTION_COLOR[a]}>{a}</Tag> },
          {
            title: TOPICAL.page,
            dataIndex: 'name',
            render: (name: string, p) =>
              p.url ? (
                <a href={p.url} target="_blank" rel="noreferrer noopener">
                  {name}
                </a>
              ) : (
                name
              ),
          },
          { title: TOPICAL.theme, dataIndex: 'theme' },
          { title: TOPICAL.demand, dataIndex: 'demand', align: 'right', render: (v: number) => v.toLocaleString() },
          { title: TOPICAL.difficulty, dataIndex: 'difficulty', align: 'right', render: (v: number | null) => v ?? '' },
          { title: TOPICAL.position, dataIndex: 'client_position', align: 'right', render: (v: number | null) => v ?? '' },
          {
            title: TOPICAL.competitor,
            render: (_v, p) => (p.competitor ? `${p.competitor} ${p.competitor_position ?? ''}` : ''),
          },
          { title: TOPICAL.extra, dataIndex: 'extra_visits', align: 'right', render: (v: number) => Math.round(v).toLocaleString() },
        ]}
      />
    </Space>
  );
}

export function TopicalMap({ project, token }: { project: Project; token: string | null }) {
  const id = project.project_id;
  const state = useTopicalState(id);
  const map = useTopicalMap(id, state.data?.status.finished_at);
  const act = useTopicalAction(id, token);
  const { message } = AntApp.useApp();
  const [urls, setUrls] = useState<string | null>(null);
  const locked = token === null;
  const run = (action: Parameters<typeof act.mutate>[0], done: string) =>
    act.mutate(action, { onSuccess: () => void message.success(done), onError: (e) => void message.error(e.message) });
  return (
    <Card title={TOPICAL.title}>
      <QueryState query={state} rows={4}>
        {(s) => {
          const running = s.status.state === 'running';
          return (
            <Space direction="vertical" size={16} style={{ width: '100%' }}>
              <Typography.Text type="secondary">{TOPICAL.intro}</Typography.Text>
              <Space wrap>
                <Button type="primary" icon={<RocketOutlined />} disabled={locked || running} loading={running} onClick={() => run({ kind: 'build' }, TOPICAL.started)}>
                  {TOPICAL.build}
                </Button>
                <Upload
                  showUploadList={false}
                  accept=".csv,.tsv,.txt,.xlsx"
                  beforeUpload={(file) => {
                    run({ kind: 'upload', file }, TOPICAL.uploaded);
                    return false;
                  }}
                >
                  <Button icon={<UploadOutlined />} disabled={locked}>
                    {TOPICAL.upload}
                  </Button>
                </Upload>
                <Button disabled={locked} onClick={() => setUrls('')}>
                  {TOPICAL.urls(s.added_urls)}
                </Button>
                {map.data ? (
                  <Button href={topicalWorkbookUrl(id)} icon={<DownloadOutlined />}>
                    {TOPICAL.workbook}
                  </Button>
                ) : null}
                {running ? <Typography.Text>{s.status.step}</Typography.Text> : null}
                {running && s.status.eta_seconds !== null ? <Countdown seconds={s.status.eta_seconds} since={s.status.started_at} /> : null}
              </Space>
              {locked ? <Typography.Text type="secondary">{TOPICAL.needsUnlock}</Typography.Text> : null}
              {s.status.state === 'failed' ? <Alert type="error" showIcon message={TOPICAL.failed(s.status.message)} /> : null}
              <Sources rows={s.sources} />
              {s.uploads.length > 0 ? (
                <Space wrap>
                  {s.uploads.map((u) => (
                    <Tag key={u.upload_id} closable={!locked} onClose={(e) => { e.preventDefault(); run({ kind: 'remove', uploadId: u.upload_id }, TOPICAL.removed); }}>
                      {u.kind}: {u.file_name} ({u.keywords.toLocaleString()})
                    </Tag>
                  ))}
                </Space>
              ) : null}
              {s.themes ? (
                <ThemeEditor
                  key={`${s.themes.approved}-${s.themes.themes.length}`}
                  themes={s.themes.themes}
                  approved={s.themes.approved}
                  locked={locked}
                  saving={act.isPending}
                  onSave={(themes) => run({ kind: 'themes', themes }, TOPICAL.themesSaved)}
                />
              ) : null}
              <QueryState query={map} rows={6}>
                {(m) => (m === null ? <Typography.Text>{TOPICAL.none}</Typography.Text> : (
                  <>
                    {m.coverage.length > 0 ? <Coverage rows={m.coverage} /> : null}
                    <Plan projectId={id} map={m} />
                  </>
                ))}
              </QueryState>
            </Space>
          );
        }}
      </QueryState>
      <Modal
        open={urls !== null}
        title={TOPICAL.urlsTitle}
        okText={TOPICAL.saveUrls}
        onCancel={() => setUrls(null)}
        onOk={() => {
          run({ kind: 'urls', urls: (urls ?? '').split(/\s+/).filter(Boolean) }, TOPICAL.urlsSaved);
          setUrls(null);
        }}
      >
        <Typography.Paragraph type="secondary">{TOPICAL.urlsHelp}</Typography.Paragraph>
        <Input.TextArea aria-label={TOPICAL.urlsTitle} rows={10} value={urls ?? ''} onChange={(e) => setUrls(e.target.value)} />
      </Modal>
    </Card>
  );
}
