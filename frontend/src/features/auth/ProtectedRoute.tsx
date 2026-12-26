import React from 'react';
import { Navigate, useLocation, Link } from 'react-router-dom';
import { ShieldAlert } from 'lucide-react';
import { useAuth } from './AuthContext';
import { LoadingState } from '../../components/FeedbackStates';
import { Card, CardContent } from '../../components/Card';
import { Button } from '../../components/Button';
import type { RoleCode } from '../../types/auth';
import { ROLE_LABELS } from '../../utils/constants';

interface ProtectedRouteProps {
  allowedRoles: RoleCode[];
  children: React.ReactNode;
}

/**
 * Frontend route guard for better UX.
 * Security Note: REAL authorization is ALWAYS enforced on the FastAPI backend.
 */
export const ProtectedRoute: React.FC<ProtectedRouteProps> = ({ allowedRoles, children }) => {
  const { isAuthenticated, user, loading, hasAnyRole } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="max-w-3xl mx-auto px-4 py-16">
        <LoadingState label="Verifying session..." />
      </div>
    );
  }

  if (!isAuthenticated || !user) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }

  if (!hasAnyRole(allowedRoles)) {
    return (
      <div className="max-w-xl mx-auto px-4 py-16">
        <Card>
          <CardContent className="text-center py-8">
            <div className="mx-auto w-12 h-12 rounded-full bg-red-50 flex items-center justify-center mb-4">
              <ShieldAlert className="w-6 h-6 text-red-700" aria-hidden="true" />
            </div>
            <h1 className="text-xl font-bold text-navy-900">Access Restricted</h1>
            <p className="text-sm text-navy-600 mt-2">
              Your active role(s) ({user.role_codes.map((r) => ROLE_LABELS[r] || r).join(', ')}) do
              not have permission to view this portal.
            </p>
            <p className="text-xs text-navy-500 mt-3">
              Backend API endpoints also enforce role permissions independently of this screen.
            </p>
            <div className="mt-6 flex items-center justify-center gap-3">
              <Link to="/">
                <Button variant="outline">Back to Home</Button>
              </Link>
              <Link to="/transparency">
                <Button variant="primary">Public Transparency</Button>
              </Link>
            </div>
          </CardContent>
        </Card>
      </div>
    );
  }

  return <>{children}</>;
};
