import { useCallback, useState } from 'react';
import { AlertCircle, CheckCircle2, Info, X } from 'lucide-react';
import { ToastContext } from './useToast';

const VARIANT_STYLES = {
  success: {
    container: 'border-[#6B7F66]/40 bg-[#FFFDF9] text-[#2C1B12]',
    iconWrap: 'bg-[#EBF0E8] text-[#4F614B]',
    Icon: CheckCircle2,
  },
  error: {
    container: 'border-[#C85328]/45 bg-[#FFFDF9] text-[#2C1B12]',
    iconWrap: 'bg-[#FBECE5] text-[#C85328]',
    Icon: AlertCircle,
  },
  warning: {
    container: 'border-[#C85328]/35 bg-[#FFFDF9] text-[#2C1B12]',
    iconWrap: 'bg-[#FBECE5] text-[#AD421B]',
    Icon: AlertCircle,
  },
  info: {
    container: 'border-[#E6D9C5] bg-[#FFFDF9] text-[#2C1B12]',
    iconWrap: 'bg-[#F3EAD8] text-[#5E4335]',
    Icon: Info,
  },
};

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const dismissToast = useCallback((id) => {
    setToasts((prev) => prev.filter((item) => item.id !== id));
  }, []);

  const addToast = useCallback(
    ({ title, message, variant = 'info', duration = 4500 }) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      setToasts((prev) => [...prev, { id, title, message, variant }]);

      if (duration > 0) {
        window.setTimeout(() => {
          dismissToast(id);
        }, duration);
      }
      return id;
    },
    [dismissToast]
  );

  return (
    <ToastContext.Provider value={{ addToast, dismissToast }}>
      {children}
      <div
        aria-live="polite"
        aria-label="Notifications"
        className="pointer-events-none fixed right-4 bottom-4 left-4 z-50 flex flex-col items-end gap-2.5 sm:left-auto sm:w-96"
      >
        {toasts.map((toast) => {
          const style = VARIANT_STYLES[toast.variant] || VARIANT_STYLES.info;
          const IconComponent = style.Icon;
          return (
            <div
              key={toast.id}
              role="status"
              className={`animate-toast-in pointer-events-auto flex w-full items-start gap-3 rounded-2xl border p-4 shadow-warm-lg ${style.container}`}
            >
              <span
                className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-full ${style.iconWrap}`}
              >
                <IconComponent className="h-4 w-4" />
              </span>
              <div className="min-w-0 flex-1">
                {toast.title && (
                  <p className="text-sm font-semibold text-[#2C1B12]">{toast.title}</p>
                )}
                {toast.message && (
                  <p className="mt-0.5 text-xs leading-relaxed text-[#5E4335]">
                    {toast.message}
                  </p>
                )}
              </div>
              <button
                type="button"
                onClick={() => dismissToast(toast.id)}
                aria-label="Dismiss notification"
                className="rounded-lg p-1 text-[#8C6F5F] transition-colors hover:bg-[#F3EAD8] hover:text-[#2C1B12]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}
