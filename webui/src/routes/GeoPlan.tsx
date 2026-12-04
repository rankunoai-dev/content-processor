/**
 * The GEO plan (RFC 0008 steps 2-7) inside the "AI answers (GEO)" tab: build the full
 * report, the prioritised actions with their briefs, drafts (context pack or Claude)
 * with compliance flags, technical warnings, the media-mention upload and the capture.
 */
import { CloudSyncOutlined, EditOutlined, FileTextOutlined, ThunderboltOutlined, UploadOutlined } from '@ant-design/icons';
import { Alert, App as AntApp, Button, Card, Drawer, Space, Tag, Typography, Upload } from 'antd';
import { DataTable } from '../components/DataTable';
import { useState } from 'react';
import {
  geoPlanApi,
  useGeoActions,
  useGeoBuild,
  useGeoCapture,
  useGeoDrafts,
  useMediaUpload,
  useStartCapture,
  useStartDrafts,
  useStartGeoBuild,
  type GeoAction,
  type GeoDraft,
} from '../api/geo';
import type { Project } from '../api/projects';
import { Countdown } from '../components/Eta';
import { QueryState } from '../components/QueryState';
import { DATA_NAMES, GEO } from '../vocabulary';

const TYPE_COLOR: Record<string, string> = {
  fix: 'red',
  ranking: 'orange',
  update: 'blue',
  create: 'green',
  offsite: 'purple',
  defend: 'default',
};

function BriefDrawer({ projectId, actionId, onClose }: { projectId: string; actionId: string | null; onClose: () => void }) {
  const [text, setText] = useState<string>('');
  const [loaded, setLoaded] = useState<string | null>(null);
  if (actionId && loaded !== actionId) {
    setLoaded(actionId);
    setText('');
    void geoPlanApi.brief(projectId, actionId).then((b) => setText(b.markdown), (e: Error) => setText(e.message));
  }
  return (
    <Drawer open={actionId !== null} onClose={onClose} width={820} title={actionId ? GEO.plan.briefTitle(actionId) : ''}>
      <Typography.Paragraph type="secondary">{GEO.plan.briefHelp}</Typography.Paragraph>
      <pre style={{ whiteSpace: 'pre-wrap', fontSize: 13 }}>{text || GEO.plan.loading}</pre>
    </Drawer>
  );
}

function Drafts({ projectId }: { projectId: string }) {
  const drafts = useGeoDrafts(projectId);
  const rows = (drafts.data?.drafts ?? []).filter((d) => d.run);
  if (rows.length === 0) return null;
  return (
    <Card size="small" title={GEO.plan.drafts}>
      <DataTable<GeoDraft>
        name={GEO.plan.drafts}
        rowKey="action"
        size="small"
        pagination={false}
        dataSource={rows}
        columns={[
          { title: GEO.plan.action, dataIndex: 'action', width: 80 },
          { title: GEO.plan.status, dataIndex: 'status', render: (s: string, d) => `${s}${d.backend ? ` (${d.backend})` : ''}` },
          {
            title: GEO.plan.compliance,
            download: (d) => d.flags.map((f) => `${f.severity}: ${f.rule}`).join('; ') || null,
            render: (_, d) =>
              d.flags.length === 0 ? (
                <Typography.Text type="secondary">{d.status === 'finished' ? GEO.plan.noFlags : ''}</Typography.Text>
              ) : (
                <Space direction="vertical" size={2}>
                  {d.flags.slice(0, 6).map((f, i) => (
                    <Typography.Text key={i} type={f.severity === 'must fix' ? 'danger' : 'secondary'}>
                      {f.severity}: {f.rule}
                    </Typography.Text>
                  ))}
                </Space>
              ),
          },
          { title: GEO.plan.run, dataIndex: 'run', render: (r: string) => <Typography.Text code>{r}</Typography.Text> },
        ]}
      />
      <Typography.Text type="secondary">{GEO.plan.draftsHelp}</Typography.Text>
    </Card>
  );
}

function Capture({ project, token }: { project: Project; token: string | null }) {
  const { message } = AntApp.useApp();
  const capture = useGeoCapture(project.project_id);
  const start = useStartCapture(project.project_id);
  const c = capture.data;
  if (!c) return null;
  const running = c.status.state === 'running';
  return (
    <Card size="small" title={GEO.plan.capture}>
      <Space direction="vertical" style={{ width: '100%' }}>
        <Typography.Text type="secondary">{GEO.plan.captureHelp}</Typography.Text>
        <Typography.Text>
          {GEO.plan.captureSize(c.estimate.prompts, c.estimate.platforms.length, c.estimate.runs, c.estimate.answers, c.estimate.worst_case_usd)}
        </Typography.Text>
        {c.estimate.refused ? <Alert type="info" showIcon message={GEO.plan.captureOff(c.estimate.refused)} /> : null}
        <Space wrap>
          <Button
            icon={<CloudSyncOutlined />}
            disabled={token === null || Boolean(c.estimate.refused) || running}
            loading={start.isPending}
            onClick={() =>
              start.mutate(token, { onSuccess: () => void message.success(GEO.plan.captureStarted), onError: (e) => void message.error(e.message) })
            }
          >
            {GEO.plan.captureStart}
          </Button>
          {running && c.status.eta_seconds != null && c.status.started_at ? (
            <Countdown seconds={c.status.eta_seconds} since={c.status.started_at} />
          ) : null}
          {c.status.state !== 'idle' ? (
            <Typography.Text type="secondary">
              {GEO.plan.captureState(c.status.state, c.status.done, c.status.total, c.status.spent_usd)} {c.status.message}
            </Typography.Text>
          ) : null}
        </Space>
      </Space>
    </Card>
  );
}

export function GeoPlan({ project, token }: { project: Project; token: string | null }) {
  const { message } = AntApp.useApp();
  const pid = project.project_id;
  const build = useGeoBuild(pid);
  const startBuild = useStartGeoBuild(pid);
  const actions = useGeoActions(pid, build.data?.finished_at);
  const drafts = useStartDrafts(pid);
  const media = useMediaUpload(pid);
  const [selected, setSelected] = useState<string[]>([]);
  const [brief, setBrief] = useState<string | null>(null);
  const status = build.data;
  const running = status?.state === 'running';
  const draft = (backend: 'pack' | 'claude') =>
    drafts.mutate(
      { ids: selected, backend, token },
      { onSuccess: (r) => void message.success(GEO.plan.draftsStarted(r.started.filter((s) => s.run).length)), onError: (e) => void message.error(e.message) },
    );
  return (
    <Space direction="vertical" size={16} style={{ width: '100%' }}>
      <Typography.Paragraph type="secondary" style={{ marginBottom: 0 }}>
        {GEO.plan.help}
      </Typography.Paragraph>
      <Space wrap>
        <Button
          type="primary"
          icon={<ThunderboltOutlined />}
          disabled={token === null || running}
          loading={startBuild.isPending}
          onClick={() => startBuild.mutate(token, { onError: (e) => void message.error(e.message) })}
        >
          {GEO.plan.build}
        </Button>
        {running && status?.eta_seconds != null && status.started_at ? (
          <Countdown seconds={status.eta_seconds} since={status.started_at} />
        ) : null}
        {status && status.state !== 'idle' ? (
          <Typography.Text type={status.state === 'failed' ? 'danger' : 'secondary'}>
            {GEO.plan.state(status.state, status.step, status.message)}
          </Typography.Text>
        ) : null}
        <Upload
          accept=".xlsx,.csv"
          showUploadList={false}
          disabled={token === null}
          beforeUpload={(file) => {
            media.mutate(
              { file, token },
              { onSuccess: (r) => void message.success(GEO.plan.mediaDone(r.outlets, r.mentioning)), onError: (e) => void message.error(e.message) },
            );
            return false;
          }}
        >
          <Button icon={<UploadOutlined />} loading={media.isPending} disabled={token === null}>
            {GEO.plan.media}
          </Button>
        </Upload>
      </Space>
      <QueryState query={actions} rows={4}>
        {(a) =>
          a === null ? (
            <Typography.Text type="secondary">{GEO.plan.none}</Typography.Text>
          ) : (
            <Space direction="vertical" size={12} style={{ width: '100%' }}>
              <Typography.Text type="secondary">
                {GEO.plan.built(new Date(a.built_at).toLocaleString(), a.actions.length, a.briefs.length, a.held_back, a.seconds)}
              </Typography.Text>
              {a.blocked_crawlers.map((b) => (
                <Alert key={`${b.domain}-${b.bot}`} type="error" showIcon message={GEO.plan.blocked(b.bot, b.domain, b.effect)} />
              ))}
              {a.broken_addresses.map((b) => (
                <Alert key={b.url} type="warning" showIcon message={GEO.plan.broken(b.url, b.status, b.citations)} />
              ))}
              {a.notes.map((n) => (
                <Alert key={n} type="info" showIcon message={n} />
              ))}
              <Space wrap>
                <Button icon={<FileTextOutlined />} disabled={token === null || selected.length === 0} loading={drafts.isPending} onClick={() => draft('pack')}>
                  {GEO.plan.draftPack(selected.length)}
                </Button>
                <Button icon={<EditOutlined />} disabled={token === null || selected.length === 0} loading={drafts.isPending} onClick={() => draft('claude')}>
                  {GEO.plan.draftClaude(selected.length)}
                </Button>
              </Space>
              <DataTable<GeoAction>
                name={DATA_NAMES.actions}
                rowKey="action_id"
                size="small"
                dataSource={a.actions}
                pagination={{ pageSize: 15, hideOnSinglePage: true }}
                rowSelection={{
                  selectedRowKeys: selected,
                  onChange: (keys) => setSelected(keys.map(String)),
                  getCheckboxProps: (r) => ({ disabled: !a.briefs.some((b) => b.action_id === r.action_id) }),
                }}
                expandable={{
                  expandedRowRender: (r) => (
                    <Space direction="vertical" size={4}>
                      {r.causes.map((c) => (
                        <Typography.Text key={c}>{c}</Typography.Text>
                      ))}
                      {r.details.map((d) => (
                        <Typography.Text key={d} type="secondary">
                          {d}
                        </Typography.Text>
                      ))}
                      <Typography.Text type="secondary">{GEO.plan.promptsOf(r.prompts)}</Typography.Text>
                      <Typography.Text type="secondary">
                        {GEO.plan.factors(Object.entries(r.factors).map(([k, v]) => `${k} ${v}`).join(', '))}
                      </Typography.Text>
                    </Space>
                  ),
                }}
                columns={[
                  { title: GEO.plan.action, dataIndex: 'action_id', width: 70 },
                  { title: GEO.plan.priority, dataIndex: 'priority', width: 80 },
                  { title: GEO.plan.type, dataIndex: 'type', width: 90, render: (t: string) => <Tag color={TYPE_COLOR[t]}>{GEO.plan.types[t] ?? t}</Tag> },
                  { title: GEO.plan.what, dataIndex: 'title' },
                  { title: GEO.plan.platforms, render: (_, r) => r.platforms.join(', '), responsive: ['lg'] },
                  {
                    title: '',
                    width: 90,
                    render: (_, r) =>
                      a.briefs.some((b) => b.action_id === r.action_id) ? (
                        <Button size="small" onClick={() => setBrief(r.action_id)}>
                          {GEO.plan.brief}
                        </Button>
                      ) : null,
                  },
                ]}
              />
              <Drafts projectId={pid} />
            </Space>
          )
        }
      </QueryState>
      <Capture project={project} token={token} />
      <BriefDrawer projectId={pid} actionId={brief} onClose={() => setBrief(null)} />
    </Space>
  );
}
