import { AlertTriangle, Loader2, RefreshCw } from 'lucide-react';

export function LoadingCard({ title = 'Loading…', message = 'Fetching from your family archive.' }) {
  return (
    <div className="flex flex-col items-center justify-center rounded-3xl border border-[#E6D9C5] bg-[#FFFDF9] px-6 py-16 text-center shadow-warm">
      <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#FBECE5] text-[#C85328]">
        <Loader2 className="h-6 w-6 animate-spin" />
      </div>
      <h2 className="font-editorial mt-5 text-2xl font-bold text-[#2C1B12]">{title}</h2>
      <p className="mt-2 max-w-md text-sm text-[#5E4335]">{message}</p>
    </div>
  );
}

export function ErrorCard({
  title = 'Something went wrong',
  message,
  onRetry,
  action,
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-3xl border border-[#C85328]/35 bg-[#FFFDF9] px-6 py-14 text-center shadow-warm">
      <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#FBECE5] text-[#C85328]">
        <AlertTriangle className="h-6 w-6" />
      </div>
      <h2 className="font-editorial mt-5 text-2xl font-bold text-[#2C1B12]">{title}</h2>
      {message && <p className="mt-2 max-w-lg text-sm leading-relaxed text-[#5E4335]">{message}</p>}
      <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="inline-flex items-center gap-2 rounded-full bg-[#C85328] px-5 py-2.5 text-sm font-semibold text-[#FAF5EC] transition-colors hover:bg-[#AD421B]"
          >
            <RefreshCw className="h-4 w-4" />
            Try Again
          </button>
        )}
        {action}
      </div>
    </div>
  );
}
