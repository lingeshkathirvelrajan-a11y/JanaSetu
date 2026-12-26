import React from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { AuthProvider } from './features/auth/AuthContext';
import { LanguageProvider } from './contexts/LanguageContext';
import { NotificationProvider } from './features/notifications/NotificationContext';
import { ProtectedRoute } from './features/auth/ProtectedRoute';
import { PublicLayout } from './layouts/PublicLayout';
import { LandingPage } from './pages/LandingPage';
import { TransparencyPage } from './pages/TransparencyPage';
import { PublicMapPage } from './pages/public/PublicMapPage';
import { PublicIssuesPage } from './pages/public/PublicIssuesPage';
import { PublicIssueDetailPage } from './pages/public/PublicIssueDetailPage';
import { PublicProjectsPage } from './pages/public/PublicProjectsPage';
import { LoginPage } from './pages/LoginPage';
import { RegisterPage } from './pages/RegisterPage';
import { CitizenDashboardPage } from './pages/CitizenDashboardPage';
import { ReportIssuePage } from './pages/citizen/ReportIssuePage';
import { IssueDetailPage } from './pages/citizen/IssueDetailPage';
import { GovDashboardPage } from './pages/GovDashboardPage';
import { GovQueuePage } from './pages/gov/GovQueuePage';
import { GovDisputesPage } from './pages/gov/GovDisputesPage';
import { GovIssueDetailPage } from './pages/gov/GovIssueDetailPage';
import { GovAnalyticsPage } from './pages/gov/GovAnalyticsPage';
import { GovIntelligencePage } from './pages/gov/GovIntelligencePage';
import { GovAIDashboardPage } from './pages/gov/GovAIDashboardPage';
import { AdminDashboardPage } from './pages/AdminDashboardPage';
import { NotificationsPage } from './pages/NotificationsPage';
import { NotFoundPage } from './pages/NotFoundPage';

const App: React.FC = () => {
  return (
    <AuthProvider>
      <LanguageProvider>
        <NotificationProvider>
          <BrowserRouter>
        <PublicLayout>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/transparency" element={<TransparencyPage />} />
            <Route path="/transparency/map" element={<PublicMapPage />} />
            <Route path="/transparency/issues" element={<PublicIssuesPage />} />
            <Route path="/transparency/issues/:id" element={<PublicIssueDetailPage />} />
            <Route path="/transparency/projects" element={<PublicProjectsPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />

            <Route
              path="/citizen"
              element={
                <ProtectedRoute allowedRoles={['citizen', 'platform_admin']}>
                  <CitizenDashboardPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/citizen/report"
              element={
                <ProtectedRoute allowedRoles={['citizen']}>
                  <ReportIssuePage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/citizen/issues/:id"
              element={
                <ProtectedRoute allowedRoles={['citizen']}>
                  <IssueDetailPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/gov"
              element={
                <ProtectedRoute
                  allowedRoles={[
                    'dept_operator',
                    'dept_supervisor',
                    'district_admin',
                    'state_admin',
                    'central_admin',
                    'platform_admin',
                  ]}
                >
                  <GovDashboardPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/gov/queue"
              element={
                <ProtectedRoute
                  allowedRoles={[
                    'dept_operator',
                    'dept_supervisor',
                    'district_admin',
                    'state_admin',
                    'central_admin',
                    'platform_admin',
                  ]}
                >
                  <GovQueuePage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/gov/disputes"
              element={
                <ProtectedRoute
                  allowedRoles={[
                    'dept_operator',
                    'dept_supervisor',
                    'district_admin',
                    'state_admin',
                    'central_admin',
                    'platform_admin',
                  ]}
                >
                  <GovDisputesPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/gov/analytics"
              element={
                <ProtectedRoute
                  allowedRoles={[
                    'dept_supervisor',
                    'district_admin',
                    'state_admin',
                    'central_admin',
                    'platform_admin',
                  ]}
                >
                  <GovAnalyticsPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/gov/intelligence"
              element={
                <ProtectedRoute
                  allowedRoles={[
                    'dept_supervisor',
                    'district_admin',
                    'state_admin',
                    'central_admin',
                    'platform_admin',
                  ]}
                >
                  <GovIntelligencePage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/gov/ai"
              element={
                <ProtectedRoute
                  allowedRoles={[
                    'dept_operator',
                    'dept_supervisor',
                    'district_admin',
                    'state_admin',
                    'central_admin',
                    'platform_admin',
                  ]}
                >
                  <GovAIDashboardPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/gov/issues/:id"
              element={
                <ProtectedRoute
                  allowedRoles={[
                    'dept_operator',
                    'dept_supervisor',
                    'district_admin',
                    'state_admin',
                    'central_admin',
                    'platform_admin',
                  ]}
                >
                  <GovIssueDetailPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/admin"
              element={
                <ProtectedRoute
                  allowedRoles={['district_admin', 'state_admin', 'central_admin', 'platform_admin']}
                >
                  <AdminDashboardPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/notifications"
              element={
                <ProtectedRoute
                  allowedRoles={[
                    'citizen',
                    'dept_operator',
                    'dept_supervisor',
                    'district_admin',
                    'state_admin',
                    'central_admin',
                    'platform_admin',
                  ]}
                >
                  <NotificationsPage />
                </ProtectedRoute>
              }
            />

            <Route path="*" element={<NotFoundPage />} />
          </Routes>
        </PublicLayout>
          </BrowserRouter>
        </NotificationProvider>
      </LanguageProvider>
    </AuthProvider>
  );
};

export default App;
