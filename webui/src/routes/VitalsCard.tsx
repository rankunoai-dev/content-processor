/**
 * Core Web Vitals card (Research tab): measure the client website's most linked pages
 * through PageSpeed Insights, with an ETA while it runs, and show the latest run.
 */
import { DashboardOutlined } from '@ant-design/icons';
import { Alert, App as AntApp, Button, Card, Segmented, Space, Tag, Tooltip, Typography } from 'antd';
import { DataTable } from '../components/DataTable';
import { useState } from 'react';
import { useMeasureVitals, useVitals, useVitalsStatus, type PageVitals, type Rating, type Strategy } from '../api/vitals';
import { ActionEta } from '../components/Eta';
import { QueryState } from '../components/QueryState';
import { VITALS } from '../vocabulary';

const COLOURS: Record<Rating, string> = { good: 'green', needs_improvement: 'orange', poor: 'red' };
type Metric = 'lcp_ms' | 'inp_ms' | 'cls';

function value(page: PageVitals, metric: Metric): number | null {
  const field = page.field?.[metric] ?? null;
  if (field !== null) return field;
  if (metric === 'inp_ms') return null;
  return page.lab?.[metric] ?? null;
}

function shown(metric: Metric, v: number | null): string {
  if (v === null) return VITALS.none;
  if (metric === 'cls') return v.toFixed(2);
  return metric === 'lcp_ms' ? `${(v / 1000).toFixed(1)} s` : `${Math.round(v)} ms`;
}

function MetricCell({ page, metric }: { page: PageVitals; metric: Metric }) {
  const rating = page.ratings[metric];
  const text = shown(metric, value(page, metric));
  if (!rating) return <Typography.Text type="secondary">{text}</Typography.Text>;
  const whole = page.field?.scope === 'origin';
  const from = page.rated_from[metric] === 'lab' ? VITALS.fromLab : whole ? VITALS.fromWebsite : VITALS.fromField;
  return (
    <Tooltip title={`${VITALS.ratings[rating]} · ${from}`}>
      <Tag color={COLOURS[rating]}>
        {text}
        {whole && page.rated_from[metric] !== 'lab' ? ` ${VITALS.websiteMark}` : ''}
      </Tag>
    </Tooltip>
  );
}

export function VitalsCard({ projectId, token }: { projectId: string; token: string | null }) {
  const { message } = AntApp.useApp();
  const status = useVitalsStatus();
  const latest = useVitals(projectId);
  const measure = useMeasureVitals(projectId, token);
  const [strategy, setStrategy] = useState<Strategy>('mobile');
  const on = status.data?.enabled ?? false;
  const pages = status.data?.max_urls ?? 25;
  return (
    <Card size="small" title={VITALS.title}>
      <Space direction="vertical" style={{ width: '100%' }}>
        <Typography.Text type="secondary">{VITALS.help}</Typography.Text>
        {status.data && !on ? <Alert type="info" showIcon message={status.data.refusal ?? VITALS.off} /> : null}
        <Space wrap>
          <Segmented<Strategy>
            value={strategy}
            onChange={setStrategy}
            options={[
              { label: VITALS.mobile, value: 'mobile' },
              { label: VITALS.desktop, value: 'desktop' },
            ]}
            disabled={measure.isPending}
          />
          <Button
            type="primary"
            icon={<DashboardOutlined />}
            disabled={!on || token === null}
            loading={measure.isPending}
            onClick={() =>
              measure.mutate(strategy, {
                onSuccess: (run) => void message.success(VITALS.done(run.pages.filter((p) => !p.error).length, run.requested)),
                onError: (e) => void message.error(e.message),
              })
            }
          >
            {measure.isPending ? VITALS.measuring : VITALS.measure}
          </Button>
          {on ? <ActionEta kind="vitals" units={pages} pending={measure.isPending} /> : null}
        </Space>
        {on && token === null ? <Typography.Text type="secondary">{VITALS.needsUnlock}</Typography.Text> : null}
        <QueryState query={latest} rows={3}>
          {(run) =>
            run === null ? (
              <Typography.Text type="secondary">{VITALS.empty}</Typography.Text>
            ) : (
              <Space direction="vertical" style={{ width: '100%' }}>
                <Typography.Text type="secondary">
                  {VITALS.latest(new Date(run.built_at).toLocaleString(), run.strategy, run.pages.length)}
                  {run.source === 'standin' ? <Tag style={{ marginLeft: 8 }}>{VITALS.standin}</Tag> : null}
                </Typography.Text>
                <DataTable<PageVitals>
                  name={VITALS.title}
                  rowKey="url"
                  size="small"
                  scroll={{ x: true }}
                  pagination={{ pageSize: 10, hideOnSinglePage: true }}
                  dataSource={run.pages}
                  columns={[
                    {
                      title: VITALS.page,
                      render: (_v, p) => (
                        <a href={p.url} target="_blank" rel="noreferrer noopener" style={{ overflowWrap: 'anywhere' }}>
                          {p.url}
                        </a>
                      ),
                    },
                    { title: 'LCP', render: (_v, p) => (p.error ? null : <MetricCell page={p} metric="lcp_ms" />) },
                    { title: 'INP', render: (_v, p) => (p.error ? null : <MetricCell page={p} metric="inp_ms" />) },
                    { title: 'CLS', render: (_v, p) => (p.error ? null : <MetricCell page={p} metric="cls" />) },
                    {
                      title: VITALS.score,
                      render: (_v, p) =>
                        p.error ? <Typography.Text type="danger">{p.error}</Typography.Text> : (p.lab?.performance_score ?? VITALS.none),
                    },
                  ]}
                />
              </Space>
            )
          }
        </QueryState>
      </Space>
    </Card>
  );
}
