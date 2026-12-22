/**
 * The project's "Analyst cards" tab: the card library, a form to check and run a
 * card, the project's card runs, and a viewer with live progress, the citation
 * check and the deliverable (or context pack). Answers written in Claude Desktop and
 * saved through the connector are listed with the runs ("Written in Claude Desktop"),
 * with their versions.
 */
import {
  CopyOutlined,
  DownloadOutlined,
  ExportOutlined,
  FileSearchOutlined,
  FilePdfOutlined,
  FileExcelOutlined,
  FileWordOutlined,
  PlayCircleOutlined,
  AimOutlined,
} from '@ant-design/icons';
import {
  Alert,
  App as AntApp,
  Button,
  Card,
  Descriptions,
  Drawer,
  Empty,
  Form,
  Input,
  Radio,
  Select,
  Space,
    Tag,
  Timeline,
  Tooltip,
  Typography,
} from 'antd';
import { DataTable } from '../components/DataTable';
import { useMemo, useState } from 'react';
import {
  CARD_ACTIVE,
  useCard,
  useCardRun,
  useCardRuns,
  useCards,
  usePreflight,
  useStartCard,
  type Backend,
  type CardInputs,
  type CardParameter,
  type CardRun,
  type CardSummary,
  type Preflight,
  type RunEvent,
} from '../api/analyst';
import type { Project, Site } from '../api/projects';
import { useStartLiteScan } from '../api/lite';
import { exportsApi } from '../api/exports';
import { QueryState } from '../components/QueryState';
import { ANALYST, EXPORTS } from '../vocabulary';
import { ActionEta, Countdown, EtaLine } from '../components/Eta';

const MODULE_ORDER = ['content', 'theming', 'research', 'monitoring', 'gap', 'playground'];

const STATUS_COLOR: Record<string, string> = {
  queued: 'default',
  running: 'processing',
  finished: 'success',
  failed: 'error',
  refused: 'warning',
};

/** The website a person recognises: its shortest domain (how the engine names it). */
function websiteKey(domains: string[]): string | null {
  if (domains.length === 0) return null;
  return [...domains].sort((a, b) => a.length - b.length)[0] ?? null;
}

function websiteOptions(project: Project) {
  return project.sites
    .map((s) => ({ key: websiteKey(s.domains), site: s }))
    .filter((o): o is { key: string; site: (typeof project.sites)[number] } => o.key !== null)
    .map(({ key, site }) => ({ value: key, label: `${site.name} (${key})` }));
}

/** Inputs as the server wants them: empty fields left out, so project defaults apply. */
function cleanInputs(values: CardInputs): CardInputs {
  const out: CardInputs = {};
  for (const [name, value] of Object.entries(values)) {
    if (value === null || value === undefined) continue;
    if (Array.isArray(value) ? value.length === 0 : value.trim() === '') continue;
    out[name] = Array.isArray(value) ? value : value.trim();
  }
  return out;
}

function placeholderFor(p: CardParameter): string {
  if (p.default === 'client') return ANALYST.defaultClient;
  if (p.default === 'competitors') return ANALYST.defaultCompetitors;
  if (p.default) return p.default;
  return p.required ? '' : ANALYST.optional;
}

function ParameterField({ param, project }: { param: CardParameter; project: Project }) {
  const options = useMemo(() => websiteOptions(project), [project]);
  const help =
    param.kind === 'website' ? ANALYST.inputHelp.website : param.kind === 'url' ? ANALYST.inputHelp.url : param.description;
  const required = param.required && param.default === null;
  return (
    <Form.Item
      name={param.name}
      label={param.label}
      tooltip={help}
      rules={required ? [{ required: true, message: `${param.label} is required` }] : []}
    >
      {param.kind === 'website' ? (
        <Select
          aria-label={param.label}
          mode={param.many ? 'multiple' : undefined}
          allowClear
          placeholder={placeholderFor(param)}
          options={options}
        />
      ) : param.kind === 'choice' ? (
        <Select aria-label={param.label} allowClear options={param.choices.map((c) => ({ value: c, label: c }))} />
      ) : (
        <Input aria-label={param.label} placeholder={placeholderFor(param)} maxLength={param.kind === 'url' ? 2000 : 300} />
      )}
    </Form.Item>
  );
}

function siteOfKey(project: Project, key: string): Site | undefined {
  const bare = key.replace(/^www\./, '').toLowerCase();
  return project.sites.find((s) =>
    s.domains.some((d) => (d.split('/')[0] ?? '').replace(/^www\./, '').toLowerCase() === bare),
  );
}

function FocusScanButton({ project, site, token }: { project: Project; site: Site; token: string | null }) {
  const { message } = AntApp.useApp();
  const start = useStartLiteScan(project.project_id, site.site_id, token);
  return (
    <Button
      size="small"
      icon={<AimOutlined />}
      disabled={token === null}
      loading={start.isPending}
      onClick={() =>
        start.mutate(true, {
          onSuccess: (s) => void message.success(ANALYST.focusQueued(site.name, s.sampled)),
          onError: (e) => void message.error(e.message),
        })
      }
    >
      {ANALYST.focusScan}
    </Button>
  );
}

function NotScraped({ project, token, keys }: { project: Project; token: string | null; keys: string[] }) {
  return (
    <Alert
      type="info"
      showIcon
      message={ANALYST.notScraped}
      description={
        <Space direction="vertical">
          <Typography.Text type="secondary">{ANALYST.notScrapedHelp}</Typography.Text>
          {keys.map((key) => {
            const site = siteOfKey(project, key);
            return (
              <Space key={key}>
                <Tag color="gold">{ANALYST.notScraped}</Tag>
                <Typography.Text>{site?.name ?? key}</Typography.Text>
                {site ? <FocusScanButton project={project} site={site} token={token} /> : null}
              </Space>
            );
          })}
        </Space>
      }
    />
  );
}

function PreflightResult({ check, project, token }: { check: Preflight; project: Project; token: string | null }) {
  return (
    <Space direction="vertical" style={{ width: '100%' }}>
      {check.not_scraped && check.not_scraped.length > 0 ? (
        <NotScraped project={project} token={token} keys={check.not_scraped} />
      ) : null}
      {check.runnable ? (
        <Alert type="success" showIcon message={ANALYST.ready} />
      ) : (
        <Alert
          type="error"
          showIcon
          message={ANALYST.notReady}
          description={
            <ul style={{ margin: 0, paddingLeft: 18 }}>
              {check.problems.map((p) => (
                <li key={p}>{p}</li>
              ))}
            </ul>
          }
        />
      )}
      {check.warnings.length > 0 ? (
        <Alert
          type="warning"
          showIcon
          message={ANALYST.warnings}
          description={
            <ul style={{ margin: 0, paddingLeft: 18 }}>
              {check.warnings.map((w) => (
                <li key={w}>{w}</li>
              ))}
            </ul>
          }
        />
      ) : null}
    </Space>
  );
}

function CardDrawer({
  project,
  token,
  cardId,
  onClose,
  onStarted,
}: {
  project: Project;
  token: string | null;
  cardId: string | null;
  onClose: () => void;
  onStarted: (run: CardRun) => void;
}) {
  const card = useCard(cardId);
  const [form] = Form.useForm<CardInputs>();
  const [backend, setBackend] = useState<Backend>('pack');
  const preflight = usePreflight(project.project_id);
  const start = useStartCard(project.project_id);
  const { message } = AntApp.useApp();

  const check = () =>
    preflight.mutate(
      { card: cardId ?? '', inputs: cleanInputs(form.getFieldsValue()), backend },
      { onError: (e) => void message.error(e.message) },
    );
  const run = async () => {
    const values = await form.validateFields();
    start.mutate(
      { card: cardId ?? '', inputs: cleanInputs(values), backend, token },
      {
        onSuccess: (record) => {
          if (record.status === 'refused') void message.warning(record.message);
          else void message.success(ANALYST.started);
          onStarted(record);
        },
        onError: (e) => void message.error(e.message),
      },
    );
  };

  return (
    <Drawer
      open={cardId !== null}
      onClose={() => {
        preflight.reset();
        form.resetFields();
        onClose();
      }}
      width={640}
      destroyOnClose
      title={card.data?.title ?? ''}
    >
      <QueryState query={card} rows={6}>
        {(c) => (
          <Space direction="vertical" size={16} style={{ width: '100%' }}>
            <Typography.Paragraph style={{ marginBottom: 0 }}>{c.summary}</Typography.Paragraph>
            <Typography.Text>
              <Typography.Text strong>{ANALYST.deliverable}: </Typography.Text>
              {c.deliverable}
            </Typography.Text>
            <Form form={form} layout="vertical" onValuesChange={() => preflight.reset()}>
              <Typography.Title level={5}>{ANALYST.inputs}</Typography.Title>
              {c.parameters
                .filter((p) => p.kind !== 'project')
                .map((p) => (
                  <ParameterField key={p.name} param={p} project={project} />
                ))}
              <Form.Item label={ANALYST.backend} extra={ANALYST.backendHelp[backend]}>
                <Radio.Group
                  value={backend}
                  onChange={(e) => {
                    setBackend(e.target.value as Backend);
                    preflight.reset();
                  }}
                >
                  <Space direction="vertical">
                    <Radio value="pack">{ANALYST.backends.pack}</Radio>
                    <Radio value="claude">{ANALYST.backends.claude}</Radio>
                  </Space>
                </Radio.Group>
              </Form.Item>
            </Form>
            {preflight.data ? <PreflightResult check={preflight.data} project={project} token={token} /> : null}
            <Space wrap>
              <Button icon={<FileSearchOutlined />} onClick={check} loading={preflight.isPending}>
                {preflight.isPending ? ANALYST.checking : ANALYST.check}
              </Button>
              <Tooltip title={token === null ? ANALYST.needsUnlock : undefined}>
                <Button
                  type="primary"
                  icon={<PlayCircleOutlined />}
                  disabled={token === null || preflight.data?.runnable === false}
                  loading={start.isPending}
                  onClick={() => void run()}
                >
                  {ANALYST.run}
                </Button>
              </Tooltip>
              {cardId ? <ActionEta kind={`card:${cardId}:${backend}`} pending={start.isPending} /> : null}
            </Space>
            {token === null ? <Typography.Text type="secondary">{ANALYST.needsUnlock}</Typography.Text> : null}
          </Space>
        )}
      </QueryState>
    </Drawer>
  );
}

function eventText(e: RunEvent): string | null {
  const flag = Boolean(e.error);
  switch (e.type) {
    case 'saved':
      return ANALYST.events.saved(Number(e.version ?? 1), String(e.status ?? ''));
    case 'prefetch':
      return ANALYST.events.prefetch(String(e.tool ?? ''), flag);
    case 'tool':
      return ANALYST.events.tool(String(e.name ?? ''), flag);
    case 'cost':
      return ANALYST.events.cost(Number(e.usd ?? 0));
    case 'end': {
      // The run's notes are shown with its status; repeat them here only when it did not finish.
      const status = String(e.status);
      const note = status === 'failed' || status === 'refused' ? String(e.message ?? '') : '';
      return ANALYST.events.end(ANALYST.status[status] ?? status, note);
    }
    case 'error':
      return ANALYST.events.error(String(e.message ?? ''));
    default:
      return null;
  }
}

/** A new chat on claude.ai, in the browser's signed-in Claude account. */
const CLAUDE_NEW_CHAT = 'https://claude.ai/new';

function fileStem(record: CardRun): string {
  if (record.backend === 'claude_desktop' && record.title) {
    const slug = record.title.replace(/[^A-Za-z0-9]+/g, '_').replace(/^_+|_+$/g, '').slice(0, 60) || 'deliverable';
    return `${slug}-${record.run_id}-v${record.version}`;
  }
  return `${record.card_id}-${record.run_id}`;
}

/** What the runs list calls a run: the card's title, or the deliverable's own title. */
function runName(record: CardRun, titles: Record<string, string>): string {
  if (record.backend === 'claude_desktop') return record.title ?? record.author ?? record.card_id;
  return titles[record.card_id] ?? record.card_id;
}

function howLabel(record: CardRun): string {
  if (record.backend === 'pack') return ANALYST.viewer.pack;
  if (record.backend === 'claude_desktop') return ANALYST.desktopHow;
  return 'Claude';
}

function download(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: 'text/markdown;charset=utf-8' }));
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
}

function RunDrawer({
  project,
  runId,
  titles,
  onClose,
}: {
  project: Project;
  runId: string | null;
  titles: Record<string, string>;
  onClose: () => void;
}) {
  const [version, setVersion] = useState<number | null>(null);
  const run = useCardRun(project.project_id, runId, version);
  const { message } = AntApp.useApp();
  const heading = (record: CardRun) =>
    record.backend === 'claude_desktop'
      ? ANALYST.viewer.desktopTitle(runName(record, titles))
      : ANALYST.viewer.title(runName(record, titles));
  return (
    <Drawer
      open={runId !== null}
      onClose={() => {
        setVersion(null);
        onClose();
      }}
      width={820}
      title={run.data ? heading(run.data.record) : ''}
    >
      <QueryState query={run} rows={8}>
        {({ record, text, events }) => {
          const isPack = record.backend === 'pack';
          const isDesktop = record.backend === 'claude_desktop';
          const lines = events.map((e) => eventText(e)).filter((t): t is string => t !== null);
          const active = CARD_ACTIVE.has(record.status);
          const eta = events.find((e) => e.type === 'eta');
          const shown = version ?? record.version;
          // Downloads follow the version on screen (the latest when none is picked).
          const resultUrl = (format: 'md' | 'xlsx' | 'docx' | 'pdf') =>
            exportsApi.cardResultUrl(project.project_id, record.run_id, format, version ?? undefined);
          return (
            <Space direction="vertical" size={16} style={{ width: '100%' }}>
              {isDesktop ? <Alert type="info" showIcon message={ANALYST.viewer.desktopHelp} /> : null}
              {active && eta ? (
                <Countdown seconds={Number(eta.seconds ?? 0)} since={eta.at} />
              ) : !active && eta ? (
                <EtaLine label={String(eta.label ?? '')} />
              ) : null}
              <Descriptions size="small" column={1} bordered>
                <Descriptions.Item label={ANALYST.columns.status}>
                  <Tag color={STATUS_COLOR[record.status]}>{ANALYST.status[record.status]}</Tag>
                  {record.message ? <Typography.Text type="secondary">{record.message}</Typography.Text> : null}
                </Descriptions.Item>
                <Descriptions.Item label={ANALYST.columns.how}>{ANALYST.backends[record.backend]}</Descriptions.Item>
                {isDesktop ? (
                  <>
                    <Descriptions.Item label={ANALYST.viewer.author}>{record.author ?? '-'}</Descriptions.Item>
                    <Descriptions.Item label={ANALYST.viewer.saved}>
                      {record.finished_at ? new Date(record.finished_at).toLocaleString() : '-'}
                    </Descriptions.Item>
                    <Descriptions.Item label={ANALYST.viewer.version}>
                      {record.versions.length > 1 ? (
                        <Select
                          aria-label={ANALYST.viewer.version}
                          size="small"
                          style={{ minWidth: 320 }}
                          value={shown}
                          onChange={(v: number) => setVersion(v === record.version ? null : v)}
                          options={[...record.versions]
                            .sort((a, b) => b.version - a.version)
                            .map((v) => ({
                              value: v.version,
                              label: ANALYST.viewer.versionOption(
                                v.version,
                                new Date(v.saved_at).toLocaleString(),
                                v.passed,
                                v.version === record.version,
                              ),
                            }))}
                        />
                      ) : (
                        `${record.version}`
                      )}
                    </Descriptions.Item>
                  </>
                ) : null}
                {!isPack && !isDesktop ? (
                  <>
                    <Descriptions.Item label={ANALYST.columns.cost}>
                      {ANALYST.viewer.cost(record.cost_usd, record.cap_usd)}
                    </Descriptions.Item>
                    <Descriptions.Item label="Claude">
                      {record.model ?? '-'} · {ANALYST.viewer.usage(record.turns, record.tool_calls)}
                    </Descriptions.Item>
                  </>
                ) : null}
              </Descriptions>
              {record.verification ? (
                <Alert
                  type={record.verification.passed ? 'success' : 'warning'}
                  showIcon
                  message={record.verification.passed ? ANALYST.verified : ANALYST.needsReview}
                  description={ANALYST.viewer.check(record.verification)}
                />
              ) : null}
              <Card size="small" title={ANALYST.viewer.progress}>
                {lines.length > 0 ? (
                  <Timeline
                    pending={active ? ANALYST.status.running : false}
                    items={lines.map((t, i) => ({ key: i, children: t }))}
                  />
                ) : (
                  <Typography.Text type="secondary">{ANALYST.viewer.waiting}</Typography.Text>
                )}
              </Card>
              <Card
                size="small"
                title={isPack ? ANALYST.viewer.pack : ANALYST.viewer.deliverable}
                extra={
                  text ? (
                    <Space wrap>
                      {isPack ? (
                        <Tooltip title={ANALYST.viewer.openClaudeHelp}>
                          <Button
                            size="small"
                            type="primary"
                            icon={<ExportOutlined />}
                            onClick={() => {
                              // Copy first, while this page has focus; then open the new chat.
                              const copying = navigator.clipboard.writeText(text);
                              window.open(CLAUDE_NEW_CHAT, '_blank', 'noopener,noreferrer');
                              void copying.then(
                                () => message.success(ANALYST.viewer.openedClaude, 8),
                                () => message.error(ANALYST.viewer.openClaudeCopyFailed, 8),
                              );
                            }}
                          >
                            {ANALYST.viewer.openClaude}
                          </Button>
                        </Tooltip>
                      ) : null}
                      <Button
                        size="small"
                        icon={<CopyOutlined />}
                        onClick={() =>
                          void navigator.clipboard
                            .writeText(text)
                            .then(() => message.success(ANALYST.viewer.copied))
                        }
                      >
                        {ANALYST.viewer.copy}
                      </Button>
                      {/* A context pack downloads as shown; a result downloads as the client
                          copy (numbered sources, no codes or internal check), like Word and PDF. */}
                      <Button
                        size="small"
                        icon={<DownloadOutlined />}
                        {...(isPack
                          ? { onClick: () => download(`${fileStem(record)}.md`, text) }
                          : { href: resultUrl('md') })}
                      >
                        {ANALYST.viewer.download}
                      </Button>
                      <Button
                        size="small"
                        icon={<FileExcelOutlined />}
                        href={resultUrl('xlsx')}
                      >
                        {EXPORTS.excel}
                      </Button>
                      <Button
                        size="small"
                        icon={<FileWordOutlined />}
                        href={resultUrl('docx')}
                      >
                        {EXPORTS.word}
                      </Button>
                      <Button
                        size="small"
                        icon={<FilePdfOutlined />}
                        href={resultUrl('pdf')}
                      >
                        {EXPORTS.pdf}
                      </Button>
                    </Space>
                  ) : null
                }
              >
                {text ? (
                  <pre className="analyst-text" aria-label={ANALYST.viewer.result}>
                    {text}
                  </pre>
                ) : (
                  <Typography.Text type="secondary">
                    {active ? ANALYST.viewer.waiting : ANALYST.viewer.noText}
                  </Typography.Text>
                )}
              </Card>
            </Space>
          );
        }}
      </QueryState>
    </Drawer>
  );
}

function Library({ cards, onOpen }: { cards: CardSummary[]; onOpen: (id: string) => void }) {
  return (
    <Space direction="vertical" size={20} style={{ width: '100%' }}>
      {MODULE_ORDER.filter((m) => cards.some((c) => c.module === m)).map((module) => (
        <section key={module}>
          <Typography.Title level={5}>{ANALYST.modules[module] ?? module}</Typography.Title>
          <div className="analyst-grid">
            {cards
              .filter((c) => c.module === module)
              .map((c) => (
                <Card
                  key={c.id}
                  size="small"
                  title={c.title}
                  className={c.available ? undefined : 'analyst-card-unavailable'}
                  actions={[
                    <Tooltip key="use" title={c.available ? undefined : ANALYST.needs(c.needs_modules)}>
                      <Button type="link" disabled={!c.available} onClick={() => onOpen(c.id)}>
                        {ANALYST.open}
                      </Button>
                    </Tooltip>,
                  ]}
                >
                  <Space direction="vertical" size={6}>
                    <Tag color="blue" bordered={false}>
                      {c.deliverable}
                    </Tag>
                    <Typography.Text type="secondary">{c.summary}</Typography.Text>
                    {!c.available ? <Typography.Text type="warning">{ANALYST.needs(c.needs_modules)}</Typography.Text> : null}
                  </Space>
                </Card>
              ))}
          </div>
        </section>
      ))}
    </Space>
  );
}

export function AnalystTab({ project, token }: { project: Project; token: string | null }) {
  const cards = useCards();
  const runs = useCardRuns(project.project_id);
  const [cardId, setCardId] = useState<string | null>(null);
  const [runId, setRunId] = useState<string | null>(null);
  const titles = useMemo(
    () => Object.fromEntries((cards.data ?? []).map((c) => [c.id, c.title])),
    [cards.data],
  );

  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Alert type="info" showIcon message={ANALYST.intro} />
      <QueryState query={cards} rows={6}>
        {(list) => <Library cards={list} onOpen={setCardId} />}
      </QueryState>
      <Card title={ANALYST.runsTitle} size="small">
        <QueryState query={runs} rows={3}>
          {(list) =>
            list.length === 0 ? (
              <Empty description={ANALYST.noRuns} />
            ) : (
              <DataTable<CardRun>
                name={ANALYST.runsTitle}
                rowKey="run_id"
                size="small"
                dataSource={list}
                pagination={{ pageSize: 10, hideOnSinglePage: true }}
                columns={[
                  {
                    title: ANALYST.columns.card,
                    dataIndex: 'card_id',
                    render: (_id: string, r) => (
                      <Space size={6}>
                        <span>{runName(r, titles)}</span>
                        {r.backend === 'claude_desktop' && r.versions.length > 1 ? (
                          <Tag bordered={false}>{ANALYST.versionTag(r.versions.length)}</Tag>
                        ) : null}
                      </Space>
                    ),
                  },
                  { title: ANALYST.columns.how, dataIndex: 'backend', render: (_b: Backend, r) => howLabel(r) },
                  {
                    title: ANALYST.columns.status,
                    dataIndex: 'status',
                    render: (s: string) => <Tag color={STATUS_COLOR[s]}>{ANALYST.status[s]}</Tag>,
                  },
                  {
                    title: ANALYST.columns.started,
                    dataIndex: 'created_at',
                    render: (d: string) => new Date(d).toLocaleString(),
                  },
                  {
                    title: ANALYST.columns.cost,
                    dataIndex: 'cost_usd',
                    render: (usd: number, r) => (r.backend === 'claude' ? `$${usd.toFixed(4)}` : '$0'),
                  },
                  {
                    title: ANALYST.columns.check,
                    dataIndex: 'verification',
                    render: (_v, r) =>
                      r.verification ? (
                        <Tag color={r.verification.passed ? 'success' : 'warning'}>
                          {r.verification.passed ? ANALYST.verified : ANALYST.needsReview}
                        </Tag>
                      ) : (
                        ANALYST.noCheck
                      ),
                  },
                  {
                    title: '',
                    key: 'open',
                    render: (_v, r) => (
                      <Button size="small" onClick={() => setRunId(r.run_id)}>
                        {ANALYST.view}
                      </Button>
                    ),
                  },
                ]}
              />
            )
          }
        </QueryState>
      </Card>
      <CardDrawer
        project={project}
        token={token}
        cardId={cardId}
        onClose={() => setCardId(null)}
        onStarted={(run) => {
          setCardId(null);
          setRunId(run.run_id);
        }}
      />
      <RunDrawer project={project} runId={runId} titles={titles} onClose={() => setRunId(null)} />
    </Space>
  );
}
