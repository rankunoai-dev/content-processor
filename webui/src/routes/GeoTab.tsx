/**
 * The project's "AI answers (GEO)" tab: the setup form (brand, competitors, platforms,
 * content rules, off-site, output), the prompt-tracker upload, and what the report shows:
 * the client's state on every prompt and platform, and the sources the engines cite.
 */
import { DeleteOutlined, DownloadOutlined, PlusOutlined, ReloadOutlined, SaveOutlined, UploadOutlined } from '@ant-design/icons';
import {
  Alert,
  App as AntApp,
  Button,
  Card,
  Checkbox,
  Collapse,
  Form,
  Input,
  InputNumber,
  Radio,
  Select,
  Space,
  Statistic,
  Switch,
    Tag,
  Typography,
  Upload,
} from 'antd';
import { DataTable } from '../components/DataTable';
import { useEffect } from 'react';
import {
  GEO_PLATFORMS,
  geoApi,
  useGeoSetup,
  useGeoSummary,
  useImportTracker,
  useRebuildGeo,
  useSaveGeoSetup,
  type CompetitorKind,
  type GeoPlatformRow,
  type GeoSetup,
  type GeoSuggestion,
} from '../api/geo';
import type { Project } from '../api/projects';
import { QueryState } from '../components/QueryState';
import { DATA_NAMES, GEO } from '../vocabulary';
import { GeoPlan } from './GeoPlan';

const tags = { mode: 'tags' as const, tokenSeparators: [','], open: false, allowClear: true };
const lines = (v: string[] | undefined) => (v ?? []).join('\n');
const fromLines = (v: string) =>
  v
    .split('\n')
    .map((s) => s.trim())
    .filter(Boolean);

type FormValues = Omit<GeoSetup, 'approved_claims' | 'never_claims'> & { approved_claims: string; never_claims: string };

function toForm(setup: GeoSetup): FormValues {
  return { ...setup, approved_claims: lines(setup.approved_claims), never_claims: lines(setup.never_claims) };
}

function fromForm(values: FormValues, base: GeoSetup): GeoSetup {
  return {
    ...base,
    ...values,
    project_id: base.project_id,
    approved_claims: fromLines(values.approved_claims ?? ''),
    never_claims: fromLines(values.never_claims ?? ''),
    competitors: (values.competitors ?? []).map((c) => ({
      name: c.name,
      domains: c.domains ?? [],
      aliases: c.aliases ?? [],
      kind: c.kind ?? 'competitor',
      read: c.read ?? 'track',
    })),
  };
}

function SetupForm({ project, token, setup }: { project: Project; token: string | null; setup: GeoSetup }) {
  const { message } = AntApp.useApp();
  const [form] = Form.useForm<FormValues>();
  const save = useSaveGeoSetup(project.project_id);
  useEffect(() => form.setFieldsValue(toForm(setup)), [form, setup]);
  const submit = (values: FormValues) =>
    save.mutate(
      { setup: fromForm(values, setup), token },
      { onSuccess: () => void message.success(GEO.saved), onError: (e) => void message.error(e.message) },
    );
  const section = (key: string, label: string, children: React.ReactNode) => ({ key, label, children });
  return (
    <Form form={form} layout="vertical" onFinish={submit} initialValues={toForm(setup)} disabled={token === null}>
      {!setup.saved ? <Alert type="info" showIcon message={GEO.draft} style={{ marginBottom: 12 }} /> : null}
      <Collapse
        defaultActiveKey={['brand', 'competitors', 'platforms']}
        items={[
          section(
            'brand',
            GEO.sections.brand,
            <>
              <Form.Item name="brand_names" label={GEO.f.brand} rules={[{ required: true, message: GEO.f.brandNeeded }]} extra={GEO.f.brandHelp}>
                <Select {...tags} aria-label={GEO.f.brand} />
              </Form.Item>
              <Form.Item name="product_names" label={GEO.f.products} extra={GEO.f.productsHelp}>
                <Select {...tags} aria-label={GEO.f.products} />
              </Form.Item>
              <Form.Item name="owned_domains" label={GEO.f.owned} rules={[{ required: true, message: GEO.f.ownedNeeded }]}>
                <Select {...tags} aria-label={GEO.f.owned} />
              </Form.Item>
              <Space wrap>
                <Form.Item name="market" label={GEO.f.market}>
                  <Input style={{ width: 200 }} />
                </Form.Item>
                <Form.Item name="languages" label={GEO.f.languages}>
                  <Select {...tags} style={{ width: 260 }} aria-label={GEO.f.languages} />
                </Form.Item>
                <Form.Item name="country" label={GEO.f.country} rules={[{ pattern: /^([A-Za-z]{2})?$/, message: GEO.f.countryBad }]}>
                  <Input style={{ width: 90 }} maxLength={2} />
                </Form.Item>
                <Form.Item name="compliance" label={GEO.f.compliance}>
                  <Select style={{ width: 280 }} options={Object.entries(GEO.compliance).map(([value, label]) => ({ value, label }))} />
                </Form.Item>
              </Space>
            </>,
          ),
          section(
            'competitors',
            GEO.sections.competitors,
            <Form.List name="competitors">
              {(fields, { add, remove }) => (
                <Space direction="vertical" style={{ width: '100%' }}>
                  {fields.map((f) => (
                    <Space key={f.key} wrap align="start">
                      <Form.Item name={[f.name, 'name']} rules={[{ required: true, message: GEO.f.nameNeeded }]}>
                        <Input placeholder={GEO.f.compName} style={{ width: 160 }} />
                      </Form.Item>
                      <Form.Item name={[f.name, 'domains']}>
                        <Select {...tags} placeholder={GEO.f.compDomains} style={{ width: 220 }} />
                      </Form.Item>
                      <Form.Item name={[f.name, 'aliases']}>
                        <Select {...tags} placeholder={GEO.f.compAliases} style={{ width: 220 }} />
                      </Form.Item>
                      <Form.Item name={[f.name, 'kind']} initialValue="competitor">
                        <Select style={{ width: 150 }} options={Object.entries(GEO.kinds).map(([value, label]) => ({ value, label }))} />
                      </Form.Item>
                      <Form.Item name={[f.name, 'read']} initialValue="track">
                        <Select style={{ width: 170 }} options={Object.entries(GEO.read).map(([value, label]) => ({ value, label }))} />
                      </Form.Item>
                      <Button icon={<DeleteOutlined />} aria-label={GEO.remove} onClick={() => remove(f.name)} />
                    </Space>
                  ))}
                  <Button icon={<PlusOutlined />} onClick={() => add({ name: '', domains: [], aliases: [], kind: 'competitor', read: 'track' })}>
                    {GEO.addCompetitor}
                  </Button>
                </Space>
              )}
            </Form.List>,
          ),
          section(
            'platforms',
            GEO.sections.platforms,
            <>
              <Form.Item name="prompt_source" label={GEO.f.source}>
                <Radio.Group options={Object.entries(GEO.source).map(([value, label]) => ({ value, label }))} />
              </Form.Item>
              <Form.Item name="platforms" label={GEO.f.platforms} rules={[{ required: true, message: GEO.f.platformsNeeded }]} extra={GEO.f.platformsHelp}>
                <Checkbox.Group options={GEO_PLATFORMS.map((p) => ({ value: p, label: p }))} />
              </Form.Item>
            </>,
          ),
          section(
            'content',
            GEO.sections.content,
            <>
              <Form.Item name="focus_topics" label={GEO.f.topics}>
                <Select {...tags} aria-label={GEO.f.topics} />
              </Form.Item>
              <Form.Item name="stages" label={GEO.f.stages}>
                <Checkbox.Group options={Object.entries(GEO.stages).map(([value, label]) => ({ value, label }))} />
              </Form.Item>
              <Form.Item name="content_types" label={GEO.f.types}>
                <Checkbox.Group options={Object.entries(GEO.types).map(([value, label]) => ({ value, label }))} />
              </Form.Item>
              <Form.Item name="protected_paths" label={GEO.f.protected} extra={GEO.f.protectedHelp}>
                <Select {...tags} aria-label={GEO.f.protected} />
              </Form.Item>
              <Form.Item name="new_page_folders" label={GEO.f.folders}>
                <Select {...tags} aria-label={GEO.f.folders} />
              </Form.Item>
              <Form.Item name="guidelines" label={GEO.f.guidelines}>
                <Input.TextArea rows={3} maxLength={20000} />
              </Form.Item>
              <Form.Item name="approved_claims" label={GEO.f.approved} extra={GEO.f.oneLine}>
                <Input.TextArea rows={3} />
              </Form.Item>
              <Form.Item name="never_claims" label={GEO.f.never} extra={GEO.f.oneLine}>
                <Input.TextArea rows={2} />
              </Form.Item>
              <Space wrap>
                <Form.Item name="reviewer_name" label={GEO.f.reviewer}>
                  <Input style={{ width: 220 }} />
                </Form.Item>
                <Form.Item name="reviewer_email" label={GEO.f.reviewerEmail} rules={[{ type: 'email', message: GEO.f.emailBad }]}>
                  <Input style={{ width: 260 }} />
                </Form.Item>
              </Space>
            </>,
          ),
          section(
            'offsite',
            GEO.sections.offsite,
            <>
              <Form.Item name="offsite" label={GEO.f.offsite} valuePropName="checked">
                <Switch />
              </Form.Item>
              <Form.Item name="outlets_never" label={GEO.f.outletsNever}>
                <Select {...tags} aria-label={GEO.f.outletsNever} />
              </Form.Item>
            </>,
          ),
          section(
            'output',
            GEO.sections.output,
            <>
              <Form.Item name="output" label={GEO.f.output}>
                <Radio.Group options={Object.entries(GEO.output).map(([value, label]) => ({ value, label }))} />
              </Form.Item>
              <Form.Item name="writer" label={GEO.f.writer} extra={GEO.f.writerHelp}>
                <Radio.Group options={Object.entries(GEO.writer).map(([value, label]) => ({ value, label }))} />
              </Form.Item>
              <Space wrap>
                <Form.Item name="max_cost_usd" label={GEO.f.maxCost}>
                  <InputNumber min={0} max={500} step={1} prefix="$" />
                </Form.Item>
                <Form.Item name="holdout_share" label={GEO.f.holdout} extra={GEO.f.holdoutHelp}>
                  <InputNumber min={0} max={0.5} step={0.05} />
                </Form.Item>
                <Form.Item name="draft_languages" label={GEO.f.draftLanguages}>
                  <Select {...tags} style={{ width: 240 }} aria-label={GEO.f.draftLanguages} />
                </Form.Item>
              </Space>
            </>,
          ),
        ]}
      />
      <Space style={{ marginTop: 12 }}>
        <Button type="primary" htmlType="submit" icon={<SaveOutlined />} loading={save.isPending}>
          {GEO.save}
        </Button>
        {token === null ? <Typography.Text type="secondary">{GEO.needsUnlock}</Typography.Text> : null}
      </Space>
    </Form>
  );
}

function Results({ project, token, setup }: { project: Project; token: string | null; setup: GeoSetup }) {
  const { message } = AntApp.useApp();
  const summary = useGeoSummary(project.project_id);
  const importer = useImportTracker(project.project_id);
  const rebuild = useRebuildGeo(project.project_id);
  const save = useSaveGeoSetup(project.project_id);
  const addSource = (s: GeoSuggestion, kind: CompetitorKind) =>
    save.mutate(
      {
        setup: {
          ...setup,
          competitors: [...setup.competitors, { name: s.domain, domains: [s.domain], aliases: [], kind, read: 'track' }],
        },
        token,
      },
      { onSuccess: () => void message.success(GEO.added(s.domain)), onError: (e) => void message.error(e.message) },
    );
  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Typography.Paragraph type="secondary" style={{ marginBottom: 0 }}>
        {GEO.uploadHelp}
      </Typography.Paragraph>
      <Space wrap>
        <Upload
          accept=".xlsx,.csv"
          showUploadList={false}
          disabled={token === null}
          beforeUpload={(file) => {
            importer.mutate(
              { file, token },
              { onSuccess: (r) => void message.success(GEO.imported(r.rows)), onError: (e) => void message.error(e.message) },
            );
            return false;
          }}
        >
          <Button type="primary" icon={<UploadOutlined />} loading={importer.isPending} disabled={token === null}>
            {GEO.upload}
          </Button>
        </Upload>
        {summary.data ? (
          <>
            <Button href={geoApi.workbookUrl(project.project_id)} icon={<DownloadOutlined />}>
              {GEO.download}
            </Button>
            <Button icon={<ReloadOutlined />} loading={rebuild.isPending} disabled={token === null} onClick={() => rebuild.mutate(token)}>
              {GEO.rebuild}
            </Button>
          </>
        ) : null}
      </Space>
      <QueryState query={summary} rows={4}>
        {(s) =>
          s === null ? (
            <Typography.Text type="secondary">{GEO.none}</Typography.Text>
          ) : (
            <Space direction="vertical" size={16} style={{ width: '100%' }}>
              <Typography.Text type="secondary">{GEO.latest(s.file_name, new Date(s.created_at).toLocaleString(), s.prompts, s.rows)}</Typography.Text>
              {s.warnings.map((w) => (
                <Alert key={w} type="warning" showIcon message={w} />
              ))}
              <Space wrap size={32}>
                <Statistic title={GEO.citationRate} value={s.rates.citation_rate} suffix="%" />
                <Statistic title={GEO.mentionRate} value={s.rates.mention_rate} suffix="%" />
                <Statistic title={GEO.shareOfVoice} value={s.rates.share_of_voice} suffix="%" />
                {Object.entries(s.states).map(([k, v]) => (
                  <Statistic key={k} title={k} value={v} />
                ))}
              </Space>
              <DataTable<GeoPlatformRow>
                name={DATA_NAMES.platforms}
                rowKey="platform"
                size="small"
                pagination={false}
                dataSource={s.platforms}
                columns={[
                  { title: GEO.platform, dataIndex: 'platform' },
                  { title: GEO.rows, dataIndex: 'rows' },
                  { title: GEO.citationRate, dataIndex: 'citation_rate', render: (v: number) => `${v}%` },
                  { title: GEO.mentionRate, dataIndex: 'mention_rate', render: (v: number) => `${v}%` },
                  { title: GEO.shareOfVoice, dataIndex: 'share_of_voice', render: (v: number) => `${v}%` },
                  { title: GEO.neither, render: (_, r) => r.states.neither ?? 0 },
                ]}
              />
              <Card size="small" title={GEO.suggestions}>
                <Typography.Paragraph type="secondary">{GEO.suggestionsHelp}</Typography.Paragraph>
                <DataTable<GeoSuggestion>
                  name={GEO.suggestions}
                  rowKey="domain"
                  size="small"
                  pagination={{ pageSize: 10, hideOnSinglePage: true }}
                  dataSource={s.suggestions}
                  columns={[
                    { title: GEO.domain, dataIndex: 'domain' },
                    { title: GEO.guess, dataIndex: 'kind_words' },
                    { title: GEO.citations, dataIndex: 'citations' },
                    { title: GEO.rows, dataIndex: 'rows' },
                    {
                      title: '',
                      render: (_, r) =>
                        r.in_setup ? (
                          <Tag>{GEO.inSetup}</Tag>
                        ) : (
                          <Space>
                            <Button size="small" disabled={token === null} onClick={() => addSource(r, 'competitor')}>
                              {GEO.asCompetitor}
                            </Button>
                            <Button size="small" disabled={token === null} onClick={() => addSource(r, r.kind === 'aggregator' || r.kind === 'publisher' || r.kind === 'regulator' ? r.kind : 'aggregator')}>
                              {GEO.asOther}
                            </Button>
                          </Space>
                        ),
                    },
                  ]}
                />
              </Card>
            </Space>
          )
        }
      </QueryState>
    </Space>
  );
}

export function GeoTab({ project, token }: { project: Project; token: string | null }) {
  const setup = useGeoSetup(project.project_id);
  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Typography.Paragraph style={{ marginBottom: 0 }}>{GEO.intro}</Typography.Paragraph>
      <QueryState query={setup} rows={6}>
        {(s) => (
          <>
            <Card title={GEO.trackerTitle}>
              <Results project={project} token={token} setup={s} />
            </Card>
            <Card title={GEO.planTitle}>
              <GeoPlan project={project} token={token} />
            </Card>
            <Card title={GEO.setupTitle}>
              <SetupForm project={project} token={token} setup={s} />
            </Card>
          </>
        )}
      </QueryState>
    </Space>
  );
}
