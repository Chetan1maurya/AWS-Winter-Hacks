import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Eye,
  FileText,
  Loader2,
  Sparkles,
  UploadCloud,
} from 'lucide-react';
import { useToast } from '../components/useToast';
import { getProcessingJobStatus, normalizeApiError } from '../services/api';

const STAGES = [
  {
    key: 'uploaded',
    label: 'Uploading',
    defaultMessage: 'Securing your kitchen recording for processing.',
    Icon: UploadCloud,
  },
  {
    key: 'transcribing',
    label: 'Transcribing',
    defaultMessage: 'Listening closely to every spoken instruction and tip.',
    Icon: FileText,
  },
  {
    key: 'analyzing',
    label: 'Understanding Visuals',
    defaultMessage: 'Noticing textures, spices, and subtle cooking cues.',
    Icon: Eye,
  },
  {
    key: 'generating',
    label: 'Generating Recipe',
    defaultMessage: 'Structuring ingredients, steps, timestamps, and warnings.',
    Icon: Sparkles,
  },
  {
    key: 'review',
    label: 'Completed',
    defaultMessage: 'Your family recipe is ready to review and publish.',
    Icon: CheckCircle2,
  },
];

function normalizeStageKey(rawStage) {
  if (!rawStage) return 'uploaded';
  const normalized = String(rawStage).toLowerCase().replace(/[\s-]+/g, '_');
  if (normalized === 'failed' || normalized === 'error') return 'failed';
  if (normalized === 'approved' || normalized === 'completed') return 'review';
  if (normalized === 'uploading') return 'uploaded';
  if (normalized === 'understanding_visuals') return 'analyzing';
  if (normalized === 'generating_recipe') return 'generating';
  if (STAGES.some((s) => s.key === normalized)) return normalized;
  return 'uploaded';
}

export default function ProcessingPage() {
  const { jobId } = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const { addToast } = useToast();

  const routeState = location.state || {};
  const [jobData, setJobData] = useState(null);
  const [pollError, setPollError] = useState('');
  const [isPolling, setIsPolling] = useState(true);
  const timerRef = useRef(null);
  const hasNotifiedCompleteRef = useRef(false);

  const pollStatus = useCallback(async () => {
    if (!jobId) return;
    try {
      const data = await getProcessingJobStatus(jobId);
      setJobData(data);
      setPollError('');

      const stage = normalizeStageKey(data?.status || data?.stage);
      if (stage === 'failed') {
        setIsPolling(false);
        setPollError(
          data?.error_message || data?.message || 'Recipe processing failed on the server.'
        );
        return;
      }

      if (stage === 'review') {
        setIsPolling(false);
        if (!hasNotifiedCompleteRef.current) {
          hasNotifiedCompleteRef.current = true;
          addToast({
            variant: 'success',
            title: 'Recipe ready!',
            message: 'We have structured your family recording.',
          });
        }
        const targetId = data?.recipe_id || jobId;
        window.setTimeout(() => {
          navigate(`/recipes/${encodeURIComponent(targetId)}`, { replace: true });
        }, 900);
      }
    } catch (error) {
      setIsPolling(false);
      setPollError(normalizeApiError(error));
    }
  }, [jobId, addToast, navigate]);

  useEffect(() => {
    if (!isPolling) return undefined;

    const initialTimer = window.setTimeout(pollStatus, 0);
    timerRef.current = window.setInterval(pollStatus, 2500);

    return () => {
      window.clearTimeout(initialTimer);
      if (timerRef.current) window.clearInterval(timerRef.current);
    };
  }, [isPolling, pollStatus]);

  const currentStageKey = normalizeStageKey(jobData?.status || jobData?.stage);
  const activeStageIndex = useMemo(() => {
    const idx = STAGES.findIndex((s) => s.key === currentStageKey);
    return idx === -1 ? 0 : idx;
  }, [currentStageKey]);

  const progressPercent =
    typeof jobData?.progress === 'number'
      ? Math.max(0, Math.min(100, jobData.progress))
      : currentStageKey === 'review'
        ? 100
        : Math.round(((activeStageIndex + 0.5) / STAGES.length) * 100);

  const mediaUrl = routeState.videoPreviewUrl || jobData?.video_url || '';
  const isAudio = Boolean(routeState.isAudio);
  const recipeTitle = jobData?.recipe_name || routeState.recipeName || 'Your Family Recipe';
  const cookName = jobData?.cook_name || routeState.cookName || '';
  const humanMessage =
    jobData?.message ||
    STAGES[activeStageIndex]?.defaultMessage ||
    'Connecting to Andaaz Se backend…';

  const handleRetryPolling = () => {
    setPollError('');
    setIsPolling(true);
  };

  return (
    <div className="mx-auto max-w-[1200px] px-3 py-10 sm:px-5 lg:py-14">
      <div className="flex flex-col items-center justify-between gap-4 text-center sm:flex-row sm:text-left">
        <div>
          <span className="text-xs font-semibold tracking-widest text-[#6B7F66] uppercase">
            Processing Recording • Recipe {jobId}
          </span>
          <h1 className="font-editorial mt-2 text-3xl font-bold text-[#2C1B12] sm:text-4xl">
            {recipeTitle}
          </h1>
          {cookName && (
            <p className="mt-1 text-sm text-[#5E4335]">Prepared by {cookName}</p>
          )}
        </div>

        <Link
          to="/upload"
          className="inline-flex items-center gap-2 rounded-full border border-[#E6D9C5] bg-[#FFFDF9] px-4 py-2 text-xs font-semibold text-[#5E4335] transition-colors hover:bg-[#F3EAD8]"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Upload Another
        </Link>
      </div>

      <div className="mt-8 grid gap-8 lg:grid-cols-12">
        <div className="lg:col-span-6">
          <div className="overflow-hidden rounded-3xl border border-[#E6D9C5] bg-[#FFFDF9] p-3 shadow-warm">
            {mediaUrl ? (
              isAudio ? (
                <div className="flex flex-col items-center justify-center rounded-2xl bg-[#FAF5EC] px-6 py-16 text-center">
                  <p className="font-editorial text-2xl font-bold text-[#2C1B12]">
                    Audio Recording Loaded
                  </p>
                  <p className="mt-1 text-xs text-[#8C6F5F]">
                    Listen while Andaaz Se transcribes the instructions
                  </p>
                  <audio controls src={mediaUrl} className="mt-6 w-full" />
                </div>
              ) : (
                <video
                  src={mediaUrl}
                  controls
                  playsInline
                  className="aspect-video w-full rounded-2xl bg-[#2C1B12] object-contain"
                />
              )
            ) : (
              <div className="flex aspect-video flex-col items-center justify-center rounded-2xl bg-[#FAF5EC] p-6 text-center">
                <p className="font-editorial text-xl font-bold text-[#2C1B12]">
                  Recording in Queue
                </p>
                <p className="mt-1 max-w-xs text-xs text-[#8C6F5F]">
                  Video preview will appear once the server provides a playback URL.
                </p>
              </div>
            )}
          </div>
        </div>

        <div className="lg:col-span-6">
          <div className="rounded-3xl border border-[#E6D9C5] bg-[#FFFDF9] p-6 shadow-warm sm:p-8">
            <div className="flex items-center justify-between text-xs font-semibold text-[#2C1B12]">
              <span>Overall Progress</span>
              <span>{pollError ? 'Paused' : `${progressPercent}%`}</span>
            </div>
            <div className="mt-2.5 h-2.5 w-full overflow-hidden rounded-full bg-[#E6D9C5]">
              <div
                className={`h-full rounded-full transition-all duration-500 ${
                  pollError ? 'bg-[#C85328]/50' : 'bg-[#C85328]'
                }`}
                style={{ width: `${progressPercent}%` }}
              />
            </div>

            <p className="mt-4 rounded-2xl bg-[#FAF5EC] px-4 py-3 text-sm text-[#5E4335]">
              {humanMessage}
            </p>

            <ol className="mt-6 space-y-3.5">
              {STAGES.map((stage, idx) => {
                const Icon = stage.Icon;
                const isDone =
                  currentStageKey === 'review' || (!pollError && idx < activeStageIndex);
                const isActive =
                  !pollError && currentStageKey !== 'review' && idx === activeStageIndex;

                return (
                  <li
                    key={stage.key}
                    className={`flex items-center gap-3.5 rounded-2xl border px-4 py-3 transition-colors ${
                      isActive
                        ? 'border-[#C85328]/45 bg-[#FBECE5]/55'
                        : isDone
                          ? 'border-[#6B7F66]/35 bg-[#EBF0E8]/55'
                          : 'border-[#E6D9C5]/70 bg-[#FAF5EC]/40 opacity-70'
                    }`}
                  >
                    <span
                      className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${
                        isDone
                          ? 'bg-[#6B7F66] text-[#FAF5EC]'
                          : isActive
                            ? 'bg-[#C85328] text-[#FAF5EC]'
                            : 'bg-[#F3EAD8] text-[#8C6F5F]'
                      }`}
                    >
                      {isActive ? (
                        <Loader2 className="h-4 w-4 animate-spin" />
                      ) : (
                        <Icon className="h-4 w-4" />
                      )}
                    </span>
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-semibold text-[#2C1B12]">
                        {stage.label}
                      </p>
                    </div>
                    {isDone && (
                      <span className="text-xs font-semibold text-[#4F614B]">Done</span>
                    )}
                    {isActive && (
                      <span className="text-xs font-semibold text-[#C85328]">
                        In progress
                      </span>
                    )}
                  </li>
                );
              })}
            </ol>

            {pollError && (
              <div
                role="alert"
                className="mt-6 rounded-2xl border border-[#C85328]/40 bg-[#FBECE5]/80 p-4"
              >
                <div className="flex items-start gap-3">
                  <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-[#C85328]" />
                  <div>
                    <p className="text-sm font-semibold text-[#2C1B12]">
                      Unable to verify processing status
                    </p>
                    <p className="mt-1 text-xs leading-relaxed text-[#5E4335]">
                      {pollError}
                    </p>
                  </div>
                </div>
                <div className="mt-4 flex flex-wrap gap-3">
                  <button
                    type="button"
                    onClick={handleRetryPolling}
                    className="rounded-full bg-[#C85328] px-4 py-2 text-xs font-semibold text-[#FAF5EC] transition-colors hover:bg-[#AD421B]"
                  >
                    Retry Status Check
                  </button>
                  <Link
                    to="/upload"
                    className="rounded-full border border-[#E6D9C5] bg-[#FFFDF9] px-4 py-2 text-xs font-semibold text-[#2C1B12] hover:bg-[#F3EAD8]"
                  >
                    Back to Upload
                  </Link>
                </div>
              </div>
            )}

            {currentStageKey === 'review' && (
              <div className="mt-6 flex justify-end">
                <Link
                  to={`/recipes/${encodeURIComponent(jobData?.recipe_id || jobId)}`}
                  className="inline-flex items-center gap-2 rounded-full bg-[#6B7F66] px-6 py-3 text-sm font-semibold text-[#FAF5EC] transition-colors hover:bg-[#4F614B]"
                >
                  Open Structured Recipe
                  <ArrowRight className="h-4 w-4" />
                </Link>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
