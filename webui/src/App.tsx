import { QueryClientProvider, type QueryClient } from '@tanstack/react-query';
import { App as AntApp, ConfigProvider, theme as antTheme } from 'antd';
import { lazy, useEffect, useState, type ReactNode } from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { createQueryClient } from './api/queries';
import { AppLayout } from './components/AppLayout';
import { AuthGate } from './components/AuthGate';
import { AccountsPage } from './routes/AccountsPage';
import { ConnectionsPage } from './routes/ConnectionsPage';
import { PortfolioPage } from './routes/PortfolioPage';
import { DownloadWatcher } from './components/DownloadWatcher';
import ContentAuditPage from './routes/ContentAuditPage';
import { ErrorBoundary } from './components/ErrorBoundary';
import { usePreferences } from './state/preferences';

const HomePage = lazy(() => import('./routes/HomePage'));
const RunsPage = lazy(() => import('./routes/RunsPage'));
const OverviewPage = lazy(() => import('./routes/OverviewPage'));
const PagesPage = lazy(() => import('./routes/PagesPage'));
const PageDetailPage = lazy(() => import('./routes/PageDetailPage'));
const DuplicatesPage = lazy(() => import('./routes/DuplicatesPage'));
const ContradictionsPage = lazy(() => import('./routes/ContradictionsPage'));
const ReviewPage = lazy(() => import('./routes/ReviewPage'));
const DownloadsPage = lazy(() => import('./routes/DownloadsPage'));
const NotFoundPage = lazy(() => import('./routes/NotFoundPage'));
const ProjectsPage = lazy(() => import('./routes/ProjectsPage'));
const ProjectPage = lazy(() => import('./routes/ProjectPage'));
const QueuePage = lazy(() => import('./routes/QueuePage'));

export function ThemeProvider({ children }: { children: ReactNode }) {
  const mode = usePreferences((s) => s.theme);
  const density = usePreferences((s) => s.density);
  useEffect(() => {
    document.documentElement.dataset.theme = mode;
  }, [mode]);
  return (
    <ConfigProvider
      componentSize={density === 'small' ? 'small' : 'middle'}
      theme={{
        algorithm: mode === 'dark' ? antTheme.darkAlgorithm : antTheme.defaultAlgorithm,
        token: {
          colorPrimary: '#1f5eff',
          borderRadius: 8,
          fontFamily:
            "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif",
        },
        components: {
          Layout: { headerHeight: 56, headerPadding: '0 24px' },
          Card: { headerFontSize: 15 },
        },
      }}
    >
      <AntApp>{children}</AntApp>
    </ConfigProvider>
  );
}

export function AppRoutes() {
  return (
    <AuthGate>
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<HomePage />} />
        <Route path="runs" element={<RunsPage />} />
        <Route path="modules/:moduleKey" element={<ProjectsPage />} />
        <Route path="projects" element={<ProjectsPage />} />
        <Route path="projects/:projectId" element={<ProjectPage />} />
        <Route path="queue" element={<QueuePage />} />
        <Route path="accounts" element={<AccountsPage />} />
        <Route path="connections" element={<ConnectionsPage />} />
        <Route path="portfolio" element={<PortfolioPage />} />
        <Route path="content-audit" element={<ContentAuditPage />} />
        <Route path="runs/:runId" element={<OverviewPage />} />
        <Route path="runs/:runId/pages" element={<PagesPage />} />
        <Route path="runs/:runId/pages/:pageKey" element={<PageDetailPage />} />
        <Route path="runs/:runId/duplicates" element={<DuplicatesPage />} />
        <Route path="runs/:runId/contradictions" element={<ContradictionsPage />} />
        <Route path="runs/:runId/review" element={<ReviewPage />} />
        <Route path="runs/:runId/downloads" element={<DownloadsPage />} />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
    </AuthGate>
  );
}

export default function App({ client }: { client?: QueryClient }) {
  const [queryClient] = useState(() => client ?? createQueryClient());
  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider>
        <ErrorBoundary>
          <DownloadWatcher />
          <BrowserRouter>
            <AppRoutes />
          </BrowserRouter>
        </ErrorBoundary>
      </ThemeProvider>
    </QueryClientProvider>
  );
}
