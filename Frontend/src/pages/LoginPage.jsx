import { useState } from 'react';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import { AlertCircle, Flame, ShieldCheck } from 'lucide-react';
import { useAuth } from '../components/useAuth';
import { useToast } from '../components/useToast';

function GoogleMark() {
  return (
    <svg className="h-5 w-5" viewBox="0 0 24 24" aria-hidden="true">
      <path
        fill="#4285F4"
        d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"
      />
      <path
        fill="#34A853"
        d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"
      />
      <path
        fill="#FBBC05"
        d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"
      />
      <path
        fill="#EA4335"
        d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"
      />
    </svg>
  );
}

export default function LoginPage() {
  const { user, loading, isConfigured, signInWithGoogle } = useAuth();
  const { addToast } = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [authError, setAuthError] = useState('');

  const redirectTo = location.state?.from || '/library';

  if (!loading && user) {
    return <Navigate to={redirectTo} replace />;
  }

  const handleGoogleLogin = async () => {
    setAuthError('');
    setIsSubmitting(true);
    try {
      await signInWithGoogle();
      addToast({
        variant: 'success',
        title: 'Welcome to Andaaz Se',
        message: 'Signed in with Google.',
      });
      navigate(redirectTo, { replace: true });
    } catch (err) {
      const msg = err?.message || 'Google Sign-In failed. Please try again.';
      setAuthError(msg);
      addToast({
        variant: 'error',
        title: 'Sign-in failed',
        message: msg,
      });
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="mx-auto flex max-w-md flex-col items-center px-4 py-16 sm:py-24">
      <div className="w-full rounded-[2rem] border border-[#E6D9C5] bg-[#FFFDF9] p-8 text-center shadow-warm sm:p-10">
        <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-[#C85328] text-[#FAF5EC] shadow-sm">
          <Flame className="h-6 w-6" />
        </span>

        <h1 className="font-editorial mt-5 text-4xl font-bold text-[#2C1B12]">
          Sign in to Andaaz Se
        </h1>
        <p className="mt-2.5 text-sm leading-relaxed text-[#5E4335]">
          Preserve private family recipes, share public dishes, and review creations
          from other home cooks using your Google account.
        </p>

        {!isConfigured && (
          <div
            role="alert"
            className="mt-6 flex items-start gap-2.5 rounded-2xl border border-[#C85328]/35 bg-[#FBECE5]/75 p-4 text-left text-xs text-[#2C1B12]"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#C85328]" />
            <span>
              Firebase configuration is missing. Add your{' '}
              <code>VITE_FIREBASE_*</code> variables to <code>Frontend/.env</code> to
              enable Google Sign-In.
            </span>
          </div>
        )}

        {authError && (
          <div
            role="alert"
            className="mt-6 flex items-start gap-2.5 rounded-2xl border border-[#C85328]/35 bg-[#FBECE5]/75 p-4 text-left text-xs text-[#2C1B12]"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[#C85328]" />
            <span>{authError}</span>
          </div>
        )}

        <button
          type="button"
          disabled={isSubmitting || loading || !isConfigured}
          onClick={handleGoogleLogin}
          className="mt-8 inline-flex w-full items-center justify-center gap-3 rounded-full border border-[#E6D9C5] bg-[#FAF5EC] px-6 py-3.5 text-sm font-semibold text-[#2C1B12] shadow-xs transition-all hover:border-[#C85328]/50 hover:bg-[#F3EAD8] disabled:cursor-not-allowed disabled:opacity-55"
        >
          <GoogleMark />
          {isSubmitting ? 'Signing in with Google…' : 'Continue with Google'}
        </button>

        <p className="mt-6 inline-flex items-center justify-center gap-1.5 text-xs text-[#8C6F5F]">
          <ShieldCheck className="h-3.5 w-3.5 text-[#6B7F66]" />
          Google Sign-In only • Your recipes stay private by default
        </p>
      </div>
    </div>
  );
}
