import { Navigate, useLocation } from 'react-router-dom';
import { LoadingCard } from './StateMessage';
import { useAuth } from './useAuth';

export default function ProtectedRoute({ children, allowDemoRecipe = false }) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (allowDemoRecipe && location.pathname.startsWith('/recipes/demo-')) {
    return children;
  }

  if (loading) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-16">
        <LoadingCard
          title="Checking your session…"
          message="Verifying your Google Sign-In status."
        />
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }

  return children;
}
