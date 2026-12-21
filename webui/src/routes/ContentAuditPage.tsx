/**
 * Content Auditor: (1) the rules (a profile, or a brand guide uploaded and reviewed),
 * (2) the pages (a scraped project, with an optional list of its addresses, or a list
 * looked up in every project), (3) the audits: side by side per website, every page's
 * failed checks and recommendations, addresses still to scrape, and downloads.
 */
import { CloudUploadOutlined, DownloadOutlined, PlayCircleOutlined, SearchOutlined, SettingOutlined } from '@ant-design/icons';
import {
  Alert,
  App as AntApp,
  Button,
  Card,
  Checkbox,
  Col,
  Collapse,
  Drawer,
  Divider,
  Dropdown,
  Empty,
  Form,
  Input,
  List,
  Progress,
  Radio,
  Row,
  Select,
  Space,
  Statistic,
  Switch,
  Tag,
  Typography,
  Upload,
} from 'antd';
import { DownloadBar } from '../components/DataDownload';
import { DataTable } from '../components/DataTable';
import { useMemo, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import {
  contentAuditApi,
  contentAuditKeys,
  useAudit,
  useAuditCatalog,
  useAuditProfiles,
  useAudits,
  useStartAudit,
  type AuditFormat,
  type AuditPage,
  type AuditRun,
  type CheckResult,
  type GuideImport,
  type SideBySide,
} from '../api/contentAudit';
import { fileToBase64, useProjectToken } from '../api/projects';
import { PageHeading } from '../components/bits';
import { DATA_COLUMNS, DATA_NAMES, CONTENT_AUDIT as T } from '../vocabulary';

const FORMATS: AuditFormat[] = ['xlsx', 'csv', 'docx', 'pdf', 'json'];
const SEVERITY_COLOR: Record<string, string> = { blocker: 'red', major: 'orange', minor: 'gold' };

function urlsFrom(text: string): string[] {
  return text
    .split(/[\s,]+/)
    .map((u) => u.trim())
    .filter(Boolean);
}

function GuideReview({
  draft,
  onDone,
}: {
  draft: GuideImport;
  onDone: (profileId: string, scope: 'all' | 'project') => void;
}) {
  const { message } = AntApp.useApp();
  const client = useQueryClient();
  const [kept, setKept] = useState<number[]>(draft.candidates.filter((c) => c.accepted).map((c) => c.index));
  const [house, setHouse] = useState(true);
  const [busy, setBusy] = useState(false);
  return (
    <Space direction="vertical" style={{ width: '100%' }}>
      <Typography.Text>{T.guideRead(draft.filename, draft.candidates.length)}</Typography.Text>
      <DataTable
        name={DATA_NAMES.suggestedRules}
        rowKey="index"
        size="small"
        pagination={{ pageSize: 8, hideOnSinglePage: true }}
        dataSource={draft.candidates}
        rowSelection={{
          selectedRowKeys: kept,
          onChange: (keys) => setKept(keys.map(Number)),
          getCheckboxProps: (c) => ({ disabled: c.blocked }),
        }}
        columns={[
          { title: T.rule, dataIndex: 'text' },
          {
            title: T.howChecked,
            dataIndex: 'check_status',
            width: 160,
            render: (s: string | null, c) => (
              <Tag color={s === 'wired' ? 'green' : s === 'needs_values' ? 'gold' : 'default'}>
                {c.status === 'new' ? T.checkKinds[s ?? 'judgement'] ?? s : T.statusKinds[c.status] ?? c.status}
              </Tag>
            ),
          },
        ]}
      />
      {draft.scope === 'all' ? (
        <Checkbox checked={house} onChange={(e) => setHouse(e.target.checked)}>
          {T.makeHouse}
        </Checkbox>
      ) : null}
      <Button
        type="primary"
        loading={busy}
        disabled={kept.length === 0}
        onClick={() => {
          setBusy(true);
          contentAuditApi
            .confirmGuide(draft.import_id, kept, draft.scope === 'all' && house)
            .then((p) => {
              void message.success(T.profileSaved(p.name, p.active_rules));
              void client.invalidateQueries({ queryKey: contentAuditKeys.profiles });
              onDone(p.profile_id, p.scope);
            })
            .catch((e: Error) => void message.error(e.message))
            .finally(() => setBusy(false));
        }}
      >
        {T.saveProfile(kept.length)}
      </Button>
    </Space>
  );
}

function GuidelinesPanel({ profileId, setProfileId }: { profileId: string | null; setProfileId: (id: string) => void }) {
  const { message } = AntApp.useApp();
  const client = useQueryClient();
  const profiles = useAuditProfiles();
  const repo = useAuditCatalog();
  const [scope, setScope] = useState<'all' | 'project'>('all');
  const [guideProject, setGuideProject] = useState<string | null>(null);
  const [name, setName] = useState('');
  const [draft, setDraft] = useState<GuideImport | null>(null);
  const [reading, setReading] = useState(false);
  const general = (profiles.data ?? []).filter((p) => p.scope === 'all');
  const perProject = (profiles.data ?? []).filter((p) => p.scope === 'project');
  const house = general.find((p) => p.house);
  const current = profileId ?? house?.profile_id ?? 'default';
  const chosen = general.find((p) => p.profile_id === current);
  const projectName = (id: string | null) => repo.data?.find((p) => p.project_id === id)?.name ?? id ?? '';
  const canUpload = name.trim().length >= 2 && (scope === 'all' || guideProject !== null);
  return (
    <Space direction="vertical" size={12} style={{ width: '100%' }}>
      <Typography.Text strong>{T.rulesForAudit}</Typography.Text>
      <Space direction="vertical" style={{ width: '100%' }}>
        <Typography.Text type="secondary">{T.step1Help}</Typography.Text>
        <Select
          style={{ width: '100%' }}
          value={current}
          loading={profiles.isPending}
          aria-label={T.profile}
          onChange={setProfileId}
          options={general.map((p) => ({
            value: p.profile_id,
            label: `${p.name} · ${T.rules(p.active_rules)}${p.house ? ` · ${T.houseTag}` : ''}`,
          }))}
        />
        {chosen ? (
          <Space wrap>
            <Typography.Text type="secondary">{chosen.description}</Typography.Text>
            {!chosen.house ? (
              <Button
                size="small"
                onClick={() =>
                  contentAuditApi
                    .setHouse(chosen.profile_id)
                    .then(() => client.invalidateQueries({ queryKey: contentAuditKeys.profiles }))
                    .catch((e: Error) => void message.error(e.message))
                }
              >
                {T.useForAll}
              </Button>
            ) : null}
          </Space>
        ) : null}
        {house && house.profile_id !== 'default' ? (
          <Space wrap>
            <Typography.Text type="secondary">{T.houseNow(house.name)}</Typography.Text>
            <Button
              size="small"
              onClick={() =>
                contentAuditApi
                  .setHouse('default')
                  .then(() => {
                    setProfileId('default');
                    void message.success(T.resetDone);
                    return client.invalidateQueries({ queryKey: contentAuditKeys.profiles });
                  })
                  .catch((e: Error) => void message.error(e.message))
              }
            >
              {T.resetHouse}
            </Button>
          </Space>
        ) : null}
        {perProject.length ? (
          <Typography.Text type="secondary">
            {T.projectGuides(perProject.map((p) => `${p.name} (${projectName(p.project_id)})`).join(', '))}
          </Typography.Text>
        ) : null}
      </Space>
      <Divider />
      <Space direction="vertical" style={{ width: '100%' }}>
        <Typography.Text strong>{T.uploadGuide}</Typography.Text>
        <Radio.Group value={scope} onChange={(e) => setScope(e.target.value)}>
          <Radio.Button value="all">{T.forAll}</Radio.Button>
          <Radio.Button value="project">{T.forProject}</Radio.Button>
        </Radio.Group>
        <Typography.Text type="secondary">{scope === 'all' ? T.forAllHelp : T.forProjectHelp}</Typography.Text>
        {scope === 'project' ? (
          <Select
            showSearch
            optionFilterProp="label"
            style={{ width: '100%' }}
            placeholder={T.guideProject}
            aria-label={T.guideProject}
            value={guideProject}
            onChange={setGuideProject}
            options={(repo.data ?? []).map((p) => ({ value: p.project_id, label: `${p.name} (${p.client_name})` }))}
          />
        ) : null}
        <Input placeholder={T.guideName} value={name} onChange={(e) => setName(e.target.value)} aria-label={T.guideName} />
        <Upload
          accept=".pdf,.docx,.txt,.md"
          maxCount={1}
          showUploadList={false}
          disabled={!canUpload}
          beforeUpload={(file) => {
            setReading(true);
            fileToBase64(file)
              .then((b64) =>
                contentAuditApi.readGuide(name.trim(), file.name, b64, scope, scope === 'project' ? guideProject : null),
              )
              .then(setDraft)
              .catch((e: Error) => void message.error(e.message))
              .finally(() => setReading(false));
            return false;
          }}
        >
          <Button icon={<CloudUploadOutlined />} loading={reading} disabled={!canUpload}>
            {T.chooseGuide}
          </Button>
        </Upload>
        {draft && draft.status === 'draft' ? (
          <GuideReview
            draft={draft}
            onDone={(id, saved) => {
              setDraft(null);
              setName('');
              if (saved === 'all') setProfileId(id);
            }}
          />
        ) : null}
      </Space>
    </Space>
  );
}

function MissingList({ missing }: { missing: { url: string; reason: string }[] }) {
  if (missing.length === 0) return null;
  return (
    <Alert
      type="warning"
      showIcon
      message={T.missingTitle(missing.length)}
      description={
        <>
        <DownloadBar
          name={DATA_NAMES.missingPages}
          rows={missing}
          columns={[
            { title: DATA_COLUMNS.address, dataIndex: 'url' },
            { title: DATA_COLUMNS.reason, dataIndex: 'reason' },
          ]}
        />
        <List
          size="small"
          dataSource={missing.slice(0, 50)}
          renderItem={(m) => (
            <List.Item>
              <Typography.Text code>{m.url}</Typography.Text> <Typography.Text type="secondary">{m.reason}</Typography.Text>
            </List.Item>
          )}
        />
        </>
      }
    />
  );
}

function NewAuditCard({
  profileId,
  onChangeRules,
  onStarted,
}: {
  profileId: string | null;
  onChangeRules: () => void;
  onStarted: (run: AuditRun) => void;
}) {
  const { message } = AntApp.useApp();
  const repo = useAuditCatalog();
  const profiles = useAuditProfiles();
  const start = useStartAudit();
  const [mode, setMode] = useState<'project' | 'urls'>('project');
  const [projectId, setProjectId] = useState<string | null>(null);
  const [siteIds, setSiteIds] = useState<string[]>([]);
  const [urlText, setUrlText] = useState('');
  const [primary, setPrimary] = useState('');
  const [secondary, setSecondary] = useState('');
  const [pageType, setPageType] = useState<'product' | 'blog' | 'landing' | 'other'>('other');
  const [links, setLinks] = useState(false);
  const [checked, setChecked] = useState<CheckResult | null>(null);
  const project = repo.data?.find((p) => p.project_id === projectId);
  const effective = profileId ?? profiles.data?.find((p) => p.house)?.profile_id ?? 'default';
  const rules = profiles.data?.find((p) => p.profile_id === effective);
  // the server applies each page's own project guideline; in list mode the projects are not known yet
  const ownGuide =
    mode === 'project' ? profiles.data?.find((p) => p.scope === 'project' && p.project_id === projectId) : undefined;
  const projectGuides = (profiles.data ?? []).some((p) => p.scope === 'project');
  const target = {
    project_id: mode === 'project' ? projectId : null,
    site_ids: mode === 'project' ? siteIds : [],
    urls: urlsFrom(urlText),
  };
  const ready = mode === 'project' ? projectId !== null : target.urls.length > 0;
  const addresses = (
    <Input.TextArea
      rows={4}
      placeholder={mode === 'project' ? T.urlsOptional : T.urlsRequired}
      aria-label={T.urls}
      value={urlText}
      onChange={(e) => { setUrlText(e.target.value); setChecked(null); }}
    />
  );
  return (
    <Card title={T.newAudit}>
      <Form layout="horizontal" labelCol={{ flex: '110px' }} labelAlign="left" colon={false} style={{ maxWidth: 900 }}>
        <Form.Item label={T.pagesLabel}>
          <Radio.Group value={mode} onChange={(e) => { setMode(e.target.value); setUrlText(''); setChecked(null); }}>
            <Radio.Button value="project">{T.fromProject}</Radio.Button>
            <Radio.Button value="urls">{T.fromList}</Radio.Button>
          </Radio.Group>
        </Form.Item>
        {mode === 'project' ? (
          <>
            <Form.Item label={T.projectLabel}>
              <Select
                showSearch
                optionFilterProp="label"
                placeholder={T.chooseProject}
                aria-label={T.chooseProject}
                loading={repo.isPending}
                value={projectId}
                onChange={(v) => { setProjectId(v); setSiteIds([]); setChecked(null); }}
                options={(repo.data ?? []).map((p) => ({
                  value: p.project_id,
                  label: `${p.name} (${p.client_name}) · ${T.pagesReady(p.pages)}`,
                  disabled: p.pages === 0,
                }))}
              />
            </Form.Item>
            {project ? (
              <Form.Item label={T.websitesLabel} extra={T.sitesHelp}>
                <Checkbox.Group
                  value={siteIds}
                  onChange={(v) => setSiteIds(v as string[])}
                  options={project.sites.map((s) => ({
                    value: s.site_id,
                    label: `${s.name} (${s.role === 'client' ? T.client : T.competitor}, ${T.pagesReady(s.pages)})`,
                    disabled: s.pages === 0,
                  }))}
                />
              </Form.Item>
            ) : null}
          </>
        ) : (
          <Form.Item label={T.urls}>{addresses}</Form.Item>
        )}
        <Form.Item label={T.rulesLabel}>
          <Space wrap>
            <Typography.Text>
              {rules ? `${rules.name} · ${T.rules(rules.active_rules)}` : T.loadingRules}
              {ownGuide ? ` + ${ownGuide.name}` : ''}
              {mode === 'urls' && projectGuides ? ` ${T.listGuides}` : ''}
            </Typography.Text>
            <Button size="small" type="link" onClick={onChangeRules}>
              {T.change}
            </Button>
          </Space>
        </Form.Item>
        <Collapse
          ghost
          defaultActiveKey={urlText ? ['more'] : []}
          size="small"
          style={{ marginBottom: 16 }}
          items={[
            {
              key: 'more',
              label: T.moreOptions,
              children: (
                <Space direction="vertical" style={{ width: '100%' }}>
                  {mode === 'project' ? addresses : null}
                  <Row gutter={8}>
                    <Col xs={24} md={8}>
                      <Input placeholder={T.primary} aria-label={T.primary} value={primary} onChange={(e) => setPrimary(e.target.value)} />
                    </Col>
                    <Col xs={24} md={10}>
                      <Input placeholder={T.secondary} aria-label={T.secondary} value={secondary} onChange={(e) => setSecondary(e.target.value)} />
                    </Col>
                    <Col xs={24} md={6}>
                      <Select
                        style={{ width: '100%' }}
                        value={pageType}
                        onChange={setPageType}
                        aria-label={T.pageType}
                        options={Object.entries(T.pageTypes).map(([value, label]) => ({ value, label }))}
                      />
                    </Col>
                  </Row>
                  <Space>
                    <Switch checked={links} onChange={setLinks} aria-label={T.checkLinks} />
                    <Typography.Text>{T.checkLinks}</Typography.Text>
                  </Space>
                </Space>
              ),
            },
          ]}
        />
        <Space wrap>
          <Button
            type="primary"
            icon={<PlayCircleOutlined />}
            disabled={!ready}
            loading={start.isPending}
            onClick={() =>
              start.mutate(
                {
                  profile_id: effective,
                  target,
                  primary_keyword: primary.trim() || null,
                  secondary_keywords: secondary.split(',').map((s) => s.trim()).filter(Boolean),
                  page_type: pageType,
                  check_links: links,
                  label: project ? project.name : T.listLabel,
                },
                {
                  onSuccess: (run) => onStarted(run),
                  onError: (e) => void message.error(e.message),
                },
              )
            }
          >
            {T.start}
          </Button>
          <Button
            icon={<SearchOutlined />}
            disabled={!ready}
            onClick={() =>
              contentAuditApi.check(target).then(setChecked).catch((e: Error) => void message.error(e.message))
            }
          >
            {T.checkAddresses}
          </Button>
          {mode === 'project' && target.urls.length ? (
            <Typography.Text type="warning">{T.onlyAddresses(target.urls.length)}</Typography.Text>
          ) : null}
        </Space>
        {checked ? (
          <Space direction="vertical" style={{ width: '100%', marginTop: 16 }}>
            <Typography.Text>{T.checked(checked.found, checked.websites, checked.limit)}</Typography.Text>
            <MissingList missing={checked.missing} />
          </Space>
        ) : null}
      </Form>
    </Card>
  );
}

function SideBySideTable({ sites }: { sites: SideBySide[] }) {
  const rules = useMemo(() => Array.from(new Set(sites.flatMap((s) => Object.keys(s.pass_rate)))).sort(), [sites]);
  const rows = [
    { key: 'pages', label: T.metric.pages, value: (s: SideBySide) => s.pages },
    { key: 'failed', label: T.metric.failed, value: (s: SideBySide) => s.failed },
    { key: 'blockers', label: T.metric.blockers, value: (s: SideBySide) => s.blockers },
    { key: 'major', label: T.metric.major, value: (s: SideBySide) => s.major },
    { key: 'minor', label: T.metric.minor, value: (s: SideBySide) => s.minor },
    { key: 'recs', label: T.metric.recs, value: (s: SideBySide) => s.recommendations },
    ...rules.map((r) => ({
      key: r,
      label: T.passRate(r),
      value: (s: SideBySide) => (s.pass_rate[r] === undefined ? '—' : `${Math.round(s.pass_rate[r] * 100)}%`),
    })),
  ];
  return (
    <DataTable
      name={T.sideBySide}
      size="small"
      rowKey="key"
      pagination={false}
      scroll={{ x: true }}
      dataSource={rows}
      columns={[
        { title: '', dataIndex: 'label', fixed: 'left' },
        ...sites.map((s) => ({
          title: (
            <span>
              {s.website} <Tag color={s.role === 'client' ? 'blue' : 'purple'}>{s.role === 'client' ? T.client : T.competitor}</Tag>
            </span>
          ),
          key: `${s.project_id}/${s.site_id}`,
          render: (_: unknown, row: (typeof rows)[number]) => row.value(s),
        })),
      ]}
    />
  );
}

function PageDetail({ page }: { page: AuditPage }) {
  if (page.error) return <Typography.Text type="danger">{page.error}</Typography.Text>;
  const failed = page.findings.filter((f) => !f.passed);
  return (
    <Space direction="vertical" style={{ width: '100%' }}>
      <Typography.Text strong>{T.failedChecks(failed.length)}</Typography.Text>
      <List
        size="small"
        dataSource={failed}
        renderItem={(f) => (
          <List.Item>
            <Space direction="vertical" size={0}>
              <span>
                <Tag color={SEVERITY_COLOR[f.severity]}>{f.severity}</Tag>
                <Typography.Text code>{f.rule_id}</Typography.Text> {f.message}
              </span>
              {f.evidence ? <Typography.Text type="secondary">“{f.evidence.slice(0, 200)}”</Typography.Text> : null}
            </Space>
          </List.Item>
        )}
      />
      <Typography.Text strong>{T.recsTitle(page.recs.length)}</Typography.Text>
      <List
        size="small"
        dataSource={page.recs}
        renderItem={(r) => (
          <List.Item>
            <Space direction="vertical" size={0}>
              <span>
                {r.needs_client_input ? <Tag color="magenta">{T.needsClient}</Tag> : null}
                {r.change_required}
              </span>
              {r.rationale ? <Typography.Text type="secondary">{r.rationale}</Typography.Text> : null}
            </Space>
          </List.Item>
        )}
      />
    </Space>
  );
}

function AuditView({ auditId }: { auditId: string }) {
  const { message } = AntApp.useApp();
  const audit = useAudit(auditId);
  const run = audit.data;
  const projectId = run?.request.target.project_id ?? run?.missing.find((m) => m.project_id)?.project_id ?? '';
  const token = useProjectToken(projectId);
  const [scraping, setScraping] = useState(false);
  if (!run) return null;
  const busy = run.status === 'queued' || run.status === 'running';
  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Space wrap>
        <Tag color={run.status === 'finished' ? 'green' : run.status === 'failed' ? 'red' : 'blue'}>{T.status[run.status]}</Tag>
        <Typography.Text>{run.message}</Typography.Text>
        {run.guides?.length ? <Typography.Text type="secondary">{T.guidesApplied(run.guides)}</Typography.Text> : null}
        {run.status === 'finished' ? (
          <Dropdown
            menu={{
              items: FORMATS.map((f) => ({
                key: f,
                label: (
                  <a href={contentAuditApi.downloadUrl(run.audit_id, f)} download>
                    {T.formats[f]}
                  </a>
                ),
              })),
            }}
          >
            <Button icon={<DownloadOutlined />}>{T.download}</Button>
          </Dropdown>
        ) : null}
      </Space>
      {busy ? <Progress percent={run.pages_total ? Math.round((run.pages_done / run.pages_total) * 100) : 0} /> : null}
      {run.truncated ? <Alert type="info" showIcon message={T.truncated(run.truncated)} /> : null}
      {run.missing.length ? (
        <Space direction="vertical" style={{ width: '100%' }}>
          <MissingList missing={run.missing} />
          <Button
            loading={scraping}
            onClick={() => {
              setScraping(true);
              contentAuditApi
                .scrapeMissing(run.audit_id, token)
                .then((r) => void message.success(T.scrapeQueued(r.queued.reduce((n, q) => n + q.urls, 0), r.unplaced.length)))
                .catch((e: Error) => void message.error(e.message))
                .finally(() => setScraping(false));
            }}
          >
            {T.scrapeMissing}
          </Button>
          {projectId && !token ? <Typography.Text type="secondary">{T.unlockToScrape}</Typography.Text> : null}
        </Space>
      ) : null}
      {run.status === 'finished' && run.pages.length ? (
        <>
          <Row gutter={16}>
            <Col xs={12} md={6}><Statistic title={T.metric.pages} value={run.pages.filter((p) => !p.error).length} /></Col>
            <Col xs={12} md={6}><Statistic title={T.metric.failed} value={run.pages.reduce((n, p) => n + p.failed, 0)} /></Col>
            <Col xs={12} md={6}><Statistic title={T.metric.major} value={run.pages.reduce((n, p) => n + p.major, 0)} /></Col>
            <Col xs={12} md={6}><Statistic title={T.metric.recs} value={run.pages.reduce((n, p) => n + p.recommendations, 0)} /></Col>
          </Row>
          <Typography.Title level={5}>{T.sideBySide}</Typography.Title>
          <SideBySideTable sites={run.side_by_side ?? []} />
          <Typography.Title level={5}>{T.topRules}</Typography.Title>
          <DataTable
            name={T.topRules}
            size="small"
            rowKey="rule_id"
            pagination={{ pageSize: 10, hideOnSinglePage: true }}
            dataSource={run.top_rules}
            columns={[
              { title: T.rule, dataIndex: 'rule_id', width: 110 },
              { title: T.severity, dataIndex: 'severity', width: 100, render: (s: string) => <Tag color={SEVERITY_COLOR[s]}>{s}</Tag> },
              { title: T.pagesFailing, dataIndex: 'failed_pages', width: 120 },
              { title: T.example, dataIndex: 'message' },
            ]}
          />
          <Typography.Title level={5}>{T.pagesTitle}</Typography.Title>
          <DataTable
            name={T.pagesTitle}
            size="small"
            rowKey="url"
            dataSource={run.pages}
            pagination={{ pageSize: 20, hideOnSinglePage: true }}
            scroll={{ x: true }}
            expandable={{ expandedRowRender: (p) => <PageDetail page={p} /> }}
            columns={[
              { title: T.page, dataIndex: 'url', download: (p) => p.title || p.url, address: (p) => p.url, render: (u: string, p) => <span>{p.title || u}<br /><Typography.Text type="secondary">{u}</Typography.Text></span> },
              { title: T.website, dataIndex: 'website', width: 140 },
              { title: T.metric.failed, dataIndex: 'failed', width: 90, sorter: (a, b) => a.failed - b.failed },
              { title: T.metric.major, dataIndex: 'major', width: 80 },
              { title: T.metric.recs, dataIndex: 'recommendations', width: 120 },
            ]}
          />
        </>
      ) : null}
    </Space>
  );
}

export default function ContentAuditPage() {
  const audits = useAudits();
  const [profileId, setProfileId] = useState<string | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [guides, setGuides] = useState(false);
  const list = audits.data ?? [];
  const opened = list.find((a) => a.audit_id === open);
  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <PageHeading
        title={T.title}
        subtitle={T.shortIntro}
        extra={
          <Button icon={<SettingOutlined />} onClick={() => setGuides(true)}>
            {T.manageGuides}
          </Button>
        }
      />
      <NewAuditCard profileId={profileId} onChangeRules={() => setGuides(true)} onStarted={(run) => setOpen(run.audit_id)} />
      <Card title={T.audits}>
        {list.length === 0 ? (
          <Empty description={T.noAudits} />
        ) : (
          <List
            size="small"
            dataSource={list}
            pagination={list.length > 10 ? { pageSize: 10, size: 'small' } : false}
            renderItem={(a) => (
              <List.Item
                actions={[
                  <Button key="open" size="small" type={a.audit_id === open ? 'primary' : 'default'} onClick={() => setOpen(a.audit_id)}>
                    {T.openAudit}
                  </Button>,
                ]}
              >
                <Space wrap>
                  <Typography.Text strong>{a.label || a.profile_name}</Typography.Text>
                  <Typography.Text type="secondary">
                    {new Date(a.created_at).toLocaleString()} · {a.profile_name}
                  </Typography.Text>
                  <Tag color={a.status === 'finished' ? 'green' : a.status === 'failed' ? 'red' : 'blue'}>{T.status[a.status]}</Tag>
                </Space>
              </List.Item>
            )}
          />
        )}
      </Card>
      {open ? (
        <Card title={opened ? opened.label || opened.profile_name : T.audits}>
          <AuditView auditId={open} />
        </Card>
      ) : null}
      <Drawer title={T.guidelinesTitle} open={guides} onClose={() => setGuides(false)} width={560} destroyOnClose={false}>
        <GuidelinesPanel profileId={profileId} setProfileId={setProfileId} />
      </Drawer>
    </Space>
  );
}
