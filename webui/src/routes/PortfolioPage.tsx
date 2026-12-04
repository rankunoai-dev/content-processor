import { Alert, Card, Space, Statistic, Tag, Typography } from 'antd';
import { DataTable } from '../components/DataTable';
import { Link } from 'react-router-dom';
import { type PortfolioProject, usePortfolio } from '../api/portfolio';
import { QueryState } from '../components/QueryState';
import { DATA_NAMES, PORTFOLIO, formatDate } from '../vocabulary';

/** Portfolio (directors): every project's urgent gaps, high alerts and last scrape. */
export function PortfolioPage() {
  const portfolio = usePortfolio();
  return (
    <div style={{ padding: 16, maxWidth: 1200, margin: '0 auto' }}>
      <Space direction="vertical" size={12} style={{ width: '100%' }}>
        <Typography.Title level={3} style={{ margin: 0 }}>
          {PORTFOLIO.title}
        </Typography.Title>
        <Alert type="info" showIcon message={PORTFOLIO.help} />
        <QueryState query={portfolio} rows={6}>
          {(p) => (
            <Space direction="vertical" size={12} style={{ width: '100%' }}>
              <Space wrap size={32}>
                <Statistic title={PORTFOLIO.urgentGaps} value={p.urgent_gaps} />
                <Statistic title={PORTFOLIO.highAlerts} value={p.high_alerts} />
                <Statistic title={PORTFOLIO.projects} value={p.projects.length} />
              </Space>
              <Card size="small">
                <DataTable<PortfolioProject>
                  name={DATA_NAMES.portfolio}
                  size="small"
                  rowKey="project_id"
                  pagination={false}
                  dataSource={p.projects}
                  locale={{ emptyText: PORTFOLIO.empty }}
                  columns={[
                    {
                      title: PORTFOLIO.projects,
                      dataIndex: 'name',
                      render: (_: string, r: PortfolioProject) => (
                        <Space>
                          <Link to={`/projects/${r.project_id}`}>{r.name}</Link>
                          {r.confidential ? <Tag color="gold">{PORTFOLIO.confidential}</Tag> : null}
                        </Space>
                      ),
                    },
                    { title: PORTFOLIO.client, dataIndex: 'client_name' },
                    {
                      title: PORTFOLIO.urgent,
                      key: 'urgent',
                      render: (_: unknown, r: PortfolioProject) => r.gaps?.urgent ?? PORTFOLIO.none,
                    },
                    {
                      title: PORTFOLIO.open,
                      key: 'open',
                      render: (_: unknown, r: PortfolioProject) => r.gaps?.open ?? PORTFOLIO.none,
                    },
                    {
                      title: PORTFOLIO.alerts,
                      key: 'alerts',
                      render: (_: unknown, r: PortfolioProject) =>
                        r.alerts ? `${r.alerts.high} / ${r.alerts.medium} / ${r.alerts.low}` : PORTFOLIO.none,
                    },
                    {
                      title: PORTFOLIO.lastScrape,
                      key: 'scrape',
                      render: (_: unknown, r: PortfolioProject) =>
                        r.last_scrape_at
                          ? `${r.last_scrape_status ?? ''} ${formatDate(r.last_scrape_at)}`
                          : PORTFOLIO.noScrape,
                    },
                    {
                      title: PORTFOLIO.topGap,
                      key: 'top',
                      render: (_: unknown, r: PortfolioProject) => r.top_gaps[0]?.title ?? PORTFOLIO.none,
                    },
                  ]}
                />
              </Card>
            </Space>
          )}
        </QueryState>
      </Space>
    </div>
  );
}
