import { Card, Space, Statistic, Typography } from 'antd';
import { DownloadBar } from '../components/DataDownload';
import { DataTable } from '../components/DataTable';
import { type LinkAudit, type LinkAuditRow, useLinkAudit } from '../api/links';
import { QueryState } from '../components/QueryState';
import { LINKS } from '../vocabulary';

const LIST_LIMIT = 50;

/** The client website's internal link audit (Research tab), from its scrape. */
export function LinkAuditCard({ projectId }: { projectId: string }) {
  const audit = useLinkAudit(projectId, true);
  return (
    <Card size="small" title={LINKS.title}>
      <Space direction="vertical" style={{ width: '100%' }}>
        <Typography.Text type="secondary">{LINKS.help}</Typography.Text>
        <QueryState query={audit} rows={4} etaKind="link_audit">
          {(a) => <AuditBody audit={a} />}
        </QueryState>
        <Typography.Text type="secondary">{LINKS.scope}</Typography.Text>
      </Space>
    </Card>
  );
}

function AuditBody({ audit }: { audit: LinkAudit }) {
  return (
    <Space direction="vertical" style={{ width: '100%' }} size={12}>
      <Space wrap size={32}>
        <Statistic title={LINKS.pages} value={audit.pages_inventoried} />
        <Statistic title={LINKS.bodyLinks} value={audit.body_links} />
        <Statistic title={LINKS.orphans} value={audit.orphans.length} />
        <Statistic title={LINKS.nearOrphans} value={audit.near_orphans.length} />
        <Statistic title={LINKS.noOutgoing} value={audit.no_outgoing.length} />
      </Space>
      <UrlList title={LINKS.orphans} urls={audit.orphans} />
      <UrlList title={LINKS.nearOrphans} urls={audit.near_orphans} />
      <Typography.Text strong>{LINKS.top}</Typography.Text>
      <DataTable<LinkAuditRow>
        name={LINKS.top}
        allRows={async () => audit.top_by_pagerank}
        size="small"
        rowKey="url"
        pagination={false}
        dataSource={audit.top_by_pagerank.slice(0, 10)}
        columns={[
          { title: LINKS.page, dataIndex: 'url', render: (u: string) => <a href={u} target="_blank" rel="noreferrer">{u}</a> },
          { title: LINKS.inLinks, dataIndex: 'body_links_in', width: 110 },
          { title: LINKS.menuLinks, dataIndex: 'chrome_links_in', width: 170 },
          { title: LINKS.outLinks, dataIndex: 'body_links_out', width: 110 },
        ]}
      />
    </Space>
  );
}

function UrlList({ title, urls }: { title: string; urls: string[] }) {
  const shown = urls.slice(0, LIST_LIMIT);
  const rest = urls.length - shown.length;
  return (
    <div>
      <Typography.Text strong>
        {title} ({urls.length})
      </Typography.Text>
      <DownloadBar name={title} rows={urls.map((url) => ({ url }))} columns={[{ title: LINKS.page, dataIndex: 'url' }]} />
      <ul style={{ margin: '4px 0 0 16px', fontSize: 13 }}>
        {shown.map((u) => (
          <li key={u}>
            <a href={u} target="_blank" rel="noreferrer">
              {u}
            </a>
          </li>
        ))}
      </ul>
      {rest > 0 ? <Typography.Text type="secondary">{LINKS.more.replace('{n}', String(rest))}</Typography.Text> : null}
    </div>
  );
}
