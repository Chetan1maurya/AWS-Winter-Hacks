import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  BookmarkCheck,
  Check,
  ChevronDown,
  ChevronUp,
  Clock,
  Edit3,
  Eye,
  FileText,
  Globe,
  Lock,
  MessageSquare,
  Play,
  Plus,
  Quote,
  Save,
  Sparkles,
  Star,
  Trash2,
  User,
  X,
} from 'lucide-react';
import { ErrorCard, LoadingCard } from '../components/StateMessage';
import { useToast } from '../components/useToast';
import { DEMO_RECIPES } from '../data/demoRecipes';
import {
  approveRecipe,
  createRecipeReview,
  deleteRecipe,
  deleteRecipeReview,
  getAuthToken,
  getRecipeById,
  listRecipeReviews,
  normalizeApiError,
  updateRecipe,
  updateRecipeReview,
  updateRecipeVisibility,
} from '../services/api';

function parseTimestampToSeconds(ts) {
  if (!ts || typeof ts !== 'string') return 0;
  const parts = ts.trim().split(':').map(Number);
  if (parts.some(Number.isNaN)) return 0;
  if (parts.length === 2) return parts[0] * 60 + parts[1];
  if (parts.length === 3) return parts[0] * 3600 + parts[1] * 60 + parts[2];
  return 0;
}

function getCurrentUserIdFromToken() {
  const token = getAuthToken();
  if (!token) return null;
  try {
    const payloadSegment = token.split('.')[1];
    if (!payloadSegment) return null;
    const jsonStr = window.atob(payloadSegment.replace(/-/g, '+').replace(/_/g, '/'));
    const parsed = JSON.parse(jsonStr);
    return parsed?.sub || null;
  } catch {
    return null;
  }
}

function normalizeRecipe(raw) {
  const ingredients = Array.isArray(raw?.ingredients)
    ? raw.ingredients.map((item) =>
        typeof item === 'string'
          ? { name: item, quantity: '', notes: '' }
          : {
              name: item?.name || '',
              quantity: item?.quantity || '',
              notes: item?.notes || '',
            }
      )
    : [];

  const rawSteps = Array.isArray(raw?.steps)
    ? raw.steps
    : Array.isArray(raw?.instructions)
      ? raw.instructions
      : [];

  const instructions = rawSteps.map((step, idx) =>
    typeof step === 'string'
      ? {
          step_number: idx + 1,
          title: `Step ${idx + 1}`,
          description: step,
          timestamp: '',
          visual_cue: '',
        }
      : {
          step_number: step?.step_number || idx + 1,
          title: step?.title || `Step ${idx + 1}`,
          description: step?.description || step?.instruction || '',
          timestamp: step?.timestamp || '',
          visual_cue: step?.visual_cue || '',
        }
  );

  const missingWarnings = Array.isArray(raw?.missing_information)
    ? raw.missing_information
    : Array.isArray(raw?.missing_info_warnings)
      ? raw.missing_info_warnings
      : [];

  return {
    ...raw,
    recipe_name: raw?.recipe_name || 'Untitled Family Recipe',
    cook_name: raw?.cook_name || 'Family Cook',
    language: raw?.language || 'Automatic',
    visibility: raw?.visibility || 'private',
    status: raw?.status || 'review',
    ingredients,
    instructions,
    traditional_tips: Array.isArray(raw?.traditional_tips) ? raw.traditional_tips : [],
    visual_cues: Array.isArray(raw?.visual_cues) ? raw.visual_cues : [],
    missing_info_warnings: missingWarnings,
    average_rating: Number(raw?.average_rating || 0),
    review_count: Number(raw?.review_count || 0),
  };
}

export default function RecipePage() {
  const { recipeId } = useParams();
  const navigate = useNavigate();
  const { addToast } = useToast();
  const videoRef = useRef(null);

  const [recipe, setRecipe] = useState(null);
  const [draft, setDraft] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');
  const [isEditing, setIsEditing] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [showTranscript, setShowTranscript] = useState(false);

  // Reviews state
  const [reviewsData, setReviewsData] = useState({
    reviews: [],
    average_rating: 0,
    review_count: 0,
  });
  const [reviewRating, setReviewRating] = useState(5);
  const [reviewComment, setReviewComment] = useState('');
  const [editingReviewId, setEditingReviewId] = useState(null);
  const [isSubmittingReview, setIsSubmittingReview] = useState(false);
  const [reloadCount, setReloadCount] = useState(0);

  const currentUserId = getCurrentUserIdFromToken();

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      const demoMatch = DEMO_RECIPES.find((item) => item.id === recipeId);
      if (demoMatch) {
        const normalized = normalizeRecipe(demoMatch);
        if (!cancelled) {
          setRecipe(normalized);
          setDraft(normalized);
          setError('');
          setIsLoading(false);
        }
        return;
      }

      setIsLoading(true);
      setError('');
      try {
        const data = await getRecipeById(recipeId);
        const normalized = normalizeRecipe(data);
        if (!cancelled) {
          setRecipe(normalized);
          setDraft(normalized);
        }

        if (
          normalized.visibility === 'public' &&
          normalized.status === 'approved'
        ) {
          try {
            const rev = await listRecipeReviews(recipeId);
            if (!cancelled) {
              setReviewsData({
                reviews: rev.reviews || [],
                average_rating: rev.average_rating ?? normalized.average_rating,
                review_count: rev.review_count ?? normalized.review_count,
              });
            }
          } catch {
            // Non-fatal if reviews fail to load
          }
        }
      } catch (err) {
        if (!cancelled) {
          setError(normalizeApiError(err));
        }
      } finally {
        if (!cancelled) {
          setIsLoading(false);
        }
      }
    };

    const timer = window.setTimeout(load, 0);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [recipeId, reloadCount]);

  const handleJumpToTimestamp = (timestamp) => {
    if (!videoRef.current || !timestamp) return;
    const seconds = parseTimestampToSeconds(timestamp);
    videoRef.current.currentTime = seconds;
    videoRef.current.play?.().catch(() => {});
    videoRef.current.scrollIntoView({ behavior: 'smooth', block: 'center' });
  };

  const handleSaveEdits = async () => {
    if (!draft) return;
    if (!draft.recipe_name.trim() || !draft.cook_name.trim()) {
      addToast({
        variant: 'warning',
        title: 'Missing details',
        message: "Recipe name and cook's name cannot be empty.",
      });
      return;
    }

    if (recipe?.isDemo) {
      setRecipe(draft);
      setIsEditing(false);
      addToast({
        variant: 'info',
        title: 'Demo preview updated',
        message: 'Changes are shown in your current Demo Mode preview.',
      });
      return;
    }

    setIsSaving(true);
    try {
      const updated = await updateRecipe(recipeId, {
        recipe_name: draft.recipe_name,
        cook_name: draft.cook_name,
        ingredients: draft.ingredients,
        steps: draft.instructions,
        traditional_tips: draft.traditional_tips,
      });
      const normalized = normalizeRecipe({
        ...recipe,
        ...updated,
        is_owner: recipe.is_owner,
        playback_url: recipe.playback_url,
      });
      setRecipe(normalized);
      setDraft(normalized);
      setIsEditing(false);
      addToast({
        variant: 'success',
        title: 'Recipe updated',
        message: 'Your edits have been saved.',
      });
    } catch (err) {
      addToast({
        variant: 'error',
        title: 'Could not update recipe',
        message: normalizeApiError(err),
      });
    } finally {
      setIsSaving(false);
    }
  };

  const handleApproveRecipe = async () => {
    if (recipe?.isDemo) return;
    setIsSaving(true);
    try {
      const updated = await approveRecipe(recipeId);
      const normalized = normalizeRecipe({
        ...recipe,
        ...updated,
        is_owner: recipe.is_owner,
        playback_url: recipe.playback_url,
      });
      setRecipe(normalized);
      addToast({
        variant: 'success',
        title: 'Recipe approved',
        message:
          normalized.visibility === 'public'
            ? 'Your recipe is now approved and live in Explore.'
            : 'Your recipe is approved in your private library.',
      });
    } catch (err) {
      addToast({
        variant: 'error',
        title: 'Approval failed',
        message: normalizeApiError(err),
      });
    } finally {
      setIsSaving(false);
    }
  };

  const handleToggleVisibility = async () => {
    if (!recipe || recipe.isDemo) return;
    const nextVis = recipe.visibility === 'public' ? 'private' : 'public';
    setIsSaving(true);
    try {
      const updated = await updateRecipeVisibility(recipeId, nextVis);
      setRecipe((prev) => ({ ...prev, visibility: updated.visibility }));
      addToast({
        variant: 'success',
        title: `Recipe is now ${nextVis}`,
        message:
          nextVis === 'public'
            ? 'Authenticated users can discover and review this recipe once approved.'
            : 'This recipe is now private to you.',
      });
    } catch (err) {
      addToast({
        variant: 'error',
        title: 'Could not change visibility',
        message: normalizeApiError(err),
      });
    } finally {
      setIsSaving(false);
    }
  };

  const handleDeleteRecipe = async () => {
    if (!recipe || recipe.isDemo) return;
    if (!window.confirm(`Delete "${recipe.recipe_name}" permanently?`)) return;
    setIsSaving(true);
    try {
      await deleteRecipe(recipeId);
      addToast({
        variant: 'success',
        title: 'Recipe deleted',
        message: 'The recipe and its recording have been removed.',
      });
      navigate('/library', { replace: true });
    } catch (err) {
      addToast({
        variant: 'error',
        title: 'Delete failed',
        message: normalizeApiError(err),
      });
      setIsSaving(false);
    }
  };

  const handleSubmitReview = async (e) => {
    e.preventDefault();
    if (!reviewComment.trim()) {
      addToast({ variant: 'warning', title: 'Comment required', message: 'Please write a short review.' });
      return;
    }
    setIsSubmittingReview(true);
    try {
      if (editingReviewId) {
        await updateRecipeReview(recipeId, editingReviewId, {
          rating: reviewRating,
          comment: reviewComment.trim(),
        });
        addToast({ variant: 'success', title: 'Review updated' });
      } else {
        await createRecipeReview(recipeId, {
          rating: reviewRating,
          comment: reviewComment.trim(),
        });
        addToast({ variant: 'success', title: 'Review submitted' });
      }
      setReviewComment('');
      setReviewRating(5);
      setEditingReviewId(null);
      const rev = await listRecipeReviews(recipeId);
      setReviewsData({
        reviews: rev.reviews || [],
        average_rating: rev.average_rating ?? 0,
        review_count: rev.review_count ?? 0,
      });
    } catch (err) {
      addToast({
        variant: 'error',
        title: 'Could not submit review',
        message: normalizeApiError(err),
      });
    } finally {
      setIsSubmittingReview(false);
    }
  };

  const handleDeleteOwnReview = async (reviewId) => {
    try {
      await deleteRecipeReview(recipeId, reviewId);
      const rev = await listRecipeReviews(recipeId);
      setReviewsData({
        reviews: rev.reviews || [],
        average_rating: rev.average_rating ?? 0,
        review_count: rev.review_count ?? 0,
      });
      addToast({ variant: 'success', title: 'Review deleted' });
    } catch (err) {
      addToast({
        variant: 'error',
        title: 'Could not delete review',
        message: normalizeApiError(err),
      });
    }
  };

  if (isLoading) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-14 sm:px-6 lg:px-8">
        <LoadingCard
          title="Opening family recipe…"
          message="Gathering ingredients, visual cues, and kitchen notes."
        />
      </div>
    );
  }

  if (error || !recipe) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-14 sm:px-6 lg:px-8">
        <ErrorCard
          title="Could not load recipe"
          message={error || 'This recipe could not be found.'}
          onRetry={() => setReloadCount((c) => c + 1)}
          action={
            <Link
              to="/library"
              className="rounded-full border border-[#E6D9C5] bg-[#FFFDF9] px-5 py-2.5 text-sm font-semibold text-[#2C1B12] hover:bg-[#F3EAD8]"
            >
              Back to My Recipes
            </Link>
          }
        />
      </div>
    );
  }

  const activeData = isEditing ? draft : recipe;
  const isOwner = Boolean(recipe.is_owner || recipe.isDemo);
  const isEligibleForReviews =
    !recipe.isDemo && recipe.visibility === 'public' && recipe.status === 'approved';
  const myExistingReview = reviewsData.reviews.find((r) => r.user_id === currentUserId);

  return (
    <article className="mx-auto max-w-[1200px] px-3 py-8 sm:px-5 lg:py-12">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <Link
          to={isOwner ? '/library' : '/explore'}
          className="inline-flex items-center gap-2 text-sm font-semibold text-[#5E4335] transition-colors hover:text-[#C85328]"
        >
          <ArrowLeft className="h-4 w-4" />
          {isOwner ? 'Back to My Recipes' : 'Back to Explore'}
        </Link>

        {isOwner && (
          <div className="flex flex-wrap items-center gap-2.5">
            {!isEditing ? (
              <>
                {!recipe.isDemo && (
                  <button
                    type="button"
                    disabled={isSaving}
                    onClick={handleToggleVisibility}
                    className="inline-flex items-center gap-1.5 rounded-full border border-[#E6D9C5] bg-[#FFFDF9] px-4 py-2 text-xs font-semibold text-[#5E4335] hover:bg-[#F3EAD8]"
                  >
                    {recipe.visibility === 'public' ? (
                      <>
                        <Lock className="h-3.5 w-3.5 text-[#C85328]" />
                        Make Private
                      </>
                    ) : (
                      <>
                        <Globe className="h-3.5 w-3.5 text-[#6B7F66]" />
                        Make Public
                      </>
                    )}
                  </button>
                )}

                <button
                  type="button"
                  onClick={() => {
                    setDraft(recipe);
                    setIsEditing(true);
                  }}
                  className="inline-flex items-center gap-2 rounded-full border border-[#E6D9C5] bg-[#FFFDF9] px-5 py-2.5 text-sm font-semibold text-[#2C1B12] transition-colors hover:bg-[#F3EAD8]"
                >
                  <Edit3 className="h-4 w-4 text-[#C85328]" />
                  Edit Recipe
                </button>

                {!recipe.isDemo && recipe.status === 'review' && (
                  <button
                    type="button"
                    disabled={isSaving}
                    onClick={handleApproveRecipe}
                    className="inline-flex items-center gap-2 rounded-full bg-[#C85328] px-6 py-2.5 text-sm font-semibold text-[#FAF5EC] shadow-warm hover:bg-[#AD421B] disabled:opacity-60"
                  >
                    <Save className="h-4 w-4" />
                    Approve &amp; Publish
                  </button>
                )}

                {!recipe.isDemo && recipe.status === 'approved' && (
                  <span className="inline-flex items-center gap-1.5 rounded-full bg-[#6B7F66] px-4 py-2.5 text-xs font-semibold text-[#FAF5EC]">
                    <BookmarkCheck className="h-4 w-4" />
                    Approved
                  </span>
                )}

                {!recipe.isDemo && (
                  <button
                    type="button"
                    disabled={isSaving}
                    aria-label="Delete recipe"
                    onClick={handleDeleteRecipe}
                    className="rounded-full border border-[#E6D9C5] bg-[#FFFDF9] p-2.5 text-[#8C6F5F] transition-colors hover:border-[#C85328]/40 hover:bg-[#FBECE5] hover:text-[#C85328]"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                )}
              </>
            ) : (
              <>
                <button
                  type="button"
                  disabled={isSaving}
                  onClick={() => {
                    setDraft(recipe);
                    setIsEditing(false);
                  }}
                  className="inline-flex items-center gap-2 rounded-full border border-[#E6D9C5] bg-[#FFFDF9] px-5 py-2.5 text-sm font-semibold text-[#5E4335] hover:bg-[#F3EAD8]"
                >
                  <X className="h-4 w-4" />
                  Cancel
                </button>
                <button
                  type="button"
                  disabled={isSaving}
                  onClick={handleSaveEdits}
                  className="inline-flex items-center gap-2 rounded-full bg-[#6B7F66] px-6 py-2.5 text-sm font-semibold text-[#FAF5EC] hover:bg-[#4F614B] disabled:opacity-60"
                >
                  <Check className="h-4 w-4" />
                  {isSaving ? 'Saving…' : 'Save Changes'}
                </button>
              </>
            )}
          </div>
        )}
      </div>

      {/* Clearly Labeled Demo Mode Banner */}
      {recipe.isDemo && (
        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#6B7F66]/40 bg-[#EBF0E8]/75 px-5 py-3.5 text-sm text-[#2C1B12]">
          <div className="flex items-center gap-2.5">
            <Sparkles className="h-4 w-4 shrink-0 text-[#4F614B]" />
            <span>
              <strong>Demo Mode:</strong> You are viewing a sample heirloom recipe to
              preview Andaaz Se’s structured format.
            </span>
          </div>
          <Link
            to="/upload"
            className="text-xs font-semibold text-[#C85328] underline underline-offset-2 hover:text-[#AD421B]"
          >
            Upload your own recording
          </Link>
        </div>
      )}

      {/* Recipe Header Card */}
      <header className="mt-6 overflow-hidden rounded-[2rem] border border-[#E6D9C5] bg-[#FFFDF9] shadow-warm">
        <div className="grid lg:grid-cols-12">
          <div className="p-6 text-center sm:p-10 lg:col-span-7 lg:text-left">
            <div className="flex flex-wrap items-center justify-center gap-2.5 lg:justify-start">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#EBF0E8] px-3.5 py-1 text-xs font-semibold text-[#4F614B]">
                <Globe className="h-3.5 w-3.5" />
                {activeData.language}
              </span>
              {!recipe.isDemo && (
                <span className="inline-flex items-center gap-1 rounded-full bg-[#F3EAD8] px-3.5 py-1 text-xs font-semibold text-[#5E4335]">
                  {activeData.visibility === 'public' ? (
                    <Globe className="h-3 w-3 text-[#6B7F66]" />
                  ) : (
                    <Lock className="h-3 w-3 text-[#C85328]" />
                  )}
                  {activeData.visibility === 'public' ? 'Public' : 'Private'}
                </span>
              )}
              {activeData.prep_time && (
                <span className="inline-flex items-center gap-1 rounded-full bg-[#FAF5EC] px-3.5 py-1 text-xs font-medium text-[#8C6F5F]">
                  <Clock className="h-3.5 w-3.5" />
                  {activeData.prep_time}
                </span>
              )}
            </div>

            {isEditing ? (
              <div className="mt-5 space-y-4">
                <div>
                  <label className="text-xs font-semibold tracking-wider text-[#8C6F5F] uppercase">
                    Recipe Name
                  </label>
                  <input
                    type="text"
                    value={draft.recipe_name}
                    onChange={(e) =>
                      setDraft((prev) => ({ ...prev, recipe_name: e.target.value }))
                    }
                    className="font-editorial mt-1 w-full rounded-2xl border border-[#E6D9C5] bg-[#FAF5EC] px-4 py-2.5 text-3xl font-bold text-[#2C1B12] focus:border-[#C85328] focus:outline-none"
                  />
                </div>
                <div>
                  <label className="text-xs font-semibold tracking-wider text-[#8C6F5F] uppercase">
                    Cook’s Name
                  </label>
                  <input
                    type="text"
                    value={draft.cook_name}
                    onChange={(e) =>
                      setDraft((prev) => ({ ...prev, cook_name: e.target.value }))
                    }
                    className="mt-1 w-full rounded-2xl border border-[#E6D9C5] bg-[#FAF5EC] px-4 py-2.5 text-sm font-medium text-[#2C1B12] focus:border-[#C85328] focus:outline-none"
                  />
                </div>
              </div>
            ) : (
              <>
                <h1 className="font-editorial mt-5 text-4xl font-bold leading-tight text-[#2C1B12] sm:text-5xl">
                  {activeData.recipe_name}
                </h1>
                <p className="mt-3 inline-flex items-center gap-2 text-sm font-semibold text-[#C85328]">
                  <User className="h-4 w-4" />
                  Recipe by {activeData.cook_name}
                </p>
              </>
            )}

            {activeData.story && (
              <p className="mt-5 text-base leading-relaxed text-[#5E4335]">
                {activeData.story}
              </p>
            )}
          </div>

          {activeData.image_url && (
            <div className="lg:col-span-5">
              <img
                src={activeData.image_url}
                alt={activeData.recipe_name}
                className="h-64 w-full object-cover lg:h-full"
              />
            </div>
          )}
        </div>
      </header>

      {/* Authorized S3 Video Player */}
      {recipe.playback_url && (
        <section className="mt-8 overflow-hidden rounded-3xl border border-[#E6D9C5] bg-[#FFFDF9] p-3 shadow-warm">
          <video
            ref={videoRef}
            src={recipe.playback_url}
            controls
            playsInline
            className="aspect-video w-full rounded-2xl bg-[#2C1B12] object-contain"
          />
          <p className="px-2 pt-2.5 text-xs text-[#8C6F5F]">
            Tip: Click any timestamp badge on the cooking steps below to jump directly to
            that moment in the recording.
          </p>
        </section>
      )}

      {/* AI-Generated Transcript */}
      {recipe.transcript_text && (
        <section className="mt-6 rounded-3xl border border-[#E6D9C5] bg-[#FFFDF9] shadow-warm">
          <button
            type="button"
            onClick={() => setShowTranscript((prev) => !prev)}
            className="flex w-full items-center justify-between px-6 py-4 text-left"
          >
            <span className="inline-flex items-center gap-2.5 text-sm font-semibold text-[#2C1B12]">
              <FileText className="h-4 w-4 text-[#6B7F66]" />
              AI-Generated Kitchen Transcript
            </span>
            {showTranscript ? (
              <ChevronUp className="h-4 w-4 text-[#8C6F5F]" />
            ) : (
              <ChevronDown className="h-4 w-4 text-[#8C6F5F]" />
            )}
          </button>
          {showTranscript && (
            <div className="border-t border-[#E6D9C5]/70 px-6 py-4 text-sm leading-relaxed whitespace-pre-wrap text-[#5E4335]">
              {recipe.transcript_text}
            </div>
          )}
        </section>
      )}

      {/* Missing Information Warnings */}
      {activeData.missing_info_warnings.length > 0 && (
        <section
          aria-label="Missing information warnings"
          className="mt-8 rounded-3xl border border-[#C85328]/35 bg-[#FBECE5]/75 p-6"
        >
          <div className="flex items-start gap-3">
            <span className="mt-0.5 flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#C85328] text-[#FAF5EC]">
              <AlertTriangle className="h-4 w-4" />
            </span>
            <div>
              <h2 className="font-editorial text-xl font-bold text-[#2C1B12]">
                Notes on Missing Measurements
              </h2>
              <ul className="mt-2 space-y-1.5 text-sm leading-relaxed text-[#5E4335]">
                {activeData.missing_info_warnings.map((warning, idx) => (
                  <li key={idx}>• {warning}</li>
                ))}
              </ul>
            </div>
          </div>
        </section>
      )}

      {/* Ingredients & Instructions */}
      <div className="mt-10 grid gap-8 lg:grid-cols-12">
        <section className="lg:col-span-4">
          <div className="rounded-3xl border border-[#E6D9C5] bg-[#FFFDF9] p-6 shadow-warm">
            <div className="flex items-center justify-between">
              <h2 className="font-editorial text-2xl font-bold text-[#2C1B12]">
                Ingredients
              </h2>
              <span className="rounded-full bg-[#F3EAD8] px-3 py-1 text-xs font-semibold text-[#5E4335]">
                {activeData.ingredients.length} items
              </span>
            </div>

            <ul className="mt-5 divide-y divide-[#E6D9C5]/70">
              {activeData.ingredients.map((item, idx) => (
                <li key={idx} className="py-3.5 first:pt-0 last:pb-0">
                  {isEditing ? (
                    <div className="space-y-2">
                      <div className="flex gap-2">
                        <input
                          type="text"
                          placeholder="Quantity"
                          value={item.quantity}
                          onChange={(e) => {
                            const next = [...draft.ingredients];
                            next[idx] = { ...next[idx], quantity: e.target.value };
                            setDraft((prev) => ({ ...prev, ingredients: next }));
                          }}
                          className="w-1/3 rounded-xl border border-[#E6D9C5] bg-[#FAF5EC] px-2.5 py-1.5 text-xs text-[#2C1B12]"
                        />
                        <input
                          type="text"
                          placeholder="Ingredient"
                          value={item.name}
                          onChange={(e) => {
                            const next = [...draft.ingredients];
                            next[idx] = { ...next[idx], name: e.target.value };
                            setDraft((prev) => ({ ...prev, ingredients: next }));
                          }}
                          className="flex-1 rounded-xl border border-[#E6D9C5] bg-[#FAF5EC] px-2.5 py-1.5 text-xs font-semibold text-[#2C1B12]"
                        />
                        <button
                          type="button"
                          aria-label="Remove ingredient"
                          onClick={() => {
                            const next = draft.ingredients.filter((_, i) => i !== idx);
                            setDraft((prev) => ({ ...prev, ingredients: next }));
                          }}
                          className="rounded-lg p-1.5 text-[#8C6F5F] hover:bg-[#FBECE5] hover:text-[#C85328]"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                      <input
                        type="text"
                        placeholder="Preparation note (optional)"
                        value={item.notes}
                        onChange={(e) => {
                          const next = [...draft.ingredients];
                          next[idx] = { ...next[idx], notes: e.target.value };
                          setDraft((prev) => ({ ...prev, ingredients: next }));
                        }}
                        className="w-full rounded-xl border border-[#E6D9C5] bg-[#FAF5EC] px-2.5 py-1.5 text-xs text-[#5E4335]"
                      />
                    </div>
                  ) : (
                    <div>
                      <div className="flex items-baseline justify-between gap-2">
                        <span className="text-sm font-semibold text-[#2C1B12]">
                          {item.name}
                        </span>
                        {item.quantity && (
                          <span className="shrink-0 text-xs font-semibold text-[#C85328]">
                            {item.quantity}
                          </span>
                        )}
                      </div>
                      {item.notes && (
                        <p className="mt-1 text-xs text-[#8C6F5F]">{item.notes}</p>
                      )}
                    </div>
                  )}
                </li>
              ))}
            </ul>

            {isEditing && (
              <button
                type="button"
                onClick={() =>
                  setDraft((prev) => ({
                    ...prev,
                    ingredients: [
                      ...prev.ingredients,
                      { name: '', quantity: '', notes: '' },
                    ],
                  }))
                }
                className="mt-4 inline-flex w-full items-center justify-center gap-1.5 rounded-xl border border-dashed border-[#C85328]/50 py-2 text-xs font-semibold text-[#C85328] hover:bg-[#FBECE5]/50"
              >
                <Plus className="h-3.5 w-3.5" />
                Add Ingredient
              </button>
            )}
          </div>
        </section>

        <section className="space-y-6 lg:col-span-8">
          <div className="rounded-3xl border border-[#E6D9C5] bg-[#FFFDF9] p-6 shadow-warm sm:p-8">
            <h2 className="font-editorial text-2xl font-bold text-[#2C1B12] sm:text-3xl">
              Cooking Instructions
            </h2>

            <ol className="mt-6 space-y-6">
              {activeData.instructions.map((step, idx) => (
                <li
                  key={idx}
                  className="rounded-2xl border border-[#E6D9C5]/80 bg-[#FAF5EC]/55 p-5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-3">
                      <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#C85328] text-xs font-bold text-[#FAF5EC]">
                        {step.step_number || idx + 1}
                      </span>
                      {isEditing ? (
                        <input
                          type="text"
                          value={step.title}
                          onChange={(e) => {
                            const next = [...draft.instructions];
                            next[idx] = { ...next[idx], title: e.target.value };
                            setDraft((prev) => ({ ...prev, instructions: next }));
                          }}
                          className="font-editorial rounded-xl border border-[#E6D9C5] bg-[#FFFDF9] px-3 py-1 text-xl font-bold text-[#2C1B12]"
                        />
                      ) : (
                        <h3 className="font-editorial text-xl font-bold text-[#2C1B12]">
                          {step.title}
                        </h3>
                      )}
                    </div>

                    {isEditing ? (
                      <input
                        type="text"
                        placeholder="00:00"
                        value={step.timestamp}
                        onChange={(e) => {
                          const next = [...draft.instructions];
                          next[idx] = { ...next[idx], timestamp: e.target.value };
                          setDraft((prev) => ({ ...prev, instructions: next }));
                        }}
                        className="w-24 rounded-full border border-[#E6D9C5] bg-[#FFFDF9] px-3 py-1 text-center text-xs font-semibold text-[#5E4335]"
                      />
                    ) : (
                      step.timestamp && (
                        <button
                          type="button"
                          onClick={() => handleJumpToTimestamp(step.timestamp)}
                          title="Jump to this moment in video"
                          className="inline-flex items-center gap-1.5 rounded-full border border-[#E6D9C5] bg-[#FFFDF9] px-3 py-1 text-xs font-semibold text-[#5E4335] transition-colors hover:border-[#C85328] hover:text-[#C85328]"
                        >
                          <Play className="h-3 w-3 text-[#C85328]" />
                          {step.timestamp}
                        </button>
                      )
                    )}
                  </div>

                  {isEditing ? (
                    <textarea
                      rows={3}
                      value={step.description}
                      onChange={(e) => {
                        const next = [...draft.instructions];
                        next[idx] = { ...next[idx], description: e.target.value };
                        setDraft((prev) => ({ ...prev, instructions: next }));
                      }}
                      className="mt-3 w-full rounded-xl border border-[#E6D9C5] bg-[#FFFDF9] p-3 text-sm leading-relaxed text-[#2C1B12]"
                    />
                  ) : (
                    <p className="mt-3 text-sm leading-relaxed text-[#5E4335] sm:text-[15px]">
                      {step.description}
                    </p>
                  )}

                  {(step.visual_cue || isEditing) && (
                    <div className="mt-4 flex items-start gap-2.5 rounded-xl border border-[#6B7F66]/30 bg-[#EBF0E8]/70 px-4 py-3">
                      <Eye className="mt-0.5 h-4 w-4 shrink-0 text-[#4F614B]" />
                      <div className="min-w-0 flex-1">
                        <span className="text-[11px] font-bold tracking-wider text-[#4F614B] uppercase">
                          Visual Cue &amp; Gesture
                        </span>
                        {isEditing ? (
                          <input
                            type="text"
                            placeholder="What should the cook look for?"
                            value={step.visual_cue}
                            onChange={(e) => {
                              const next = [...draft.instructions];
                              next[idx] = { ...next[idx], visual_cue: e.target.value };
                              setDraft((prev) => ({ ...prev, instructions: next }));
                            }}
                            className="mt-1 w-full rounded-lg border border-[#6B7F66]/30 bg-[#FFFDF9] px-2.5 py-1 text-xs text-[#2C1B12]"
                          />
                        ) : (
                          <p className="mt-0.5 text-xs leading-relaxed text-[#2C1B12]">
                            {step.visual_cue}
                          </p>
                        )}
                      </div>
                    </div>
                  )}
                </li>
              ))}
            </ol>
          </div>

          {(activeData.traditional_tips.length > 0 || isEditing) && (
            <div className="rounded-3xl border border-[#E6D9C5] bg-[#FFFDF9] p-6 shadow-warm sm:p-8">
              <div className="flex items-center gap-2.5">
                <Quote className="h-5 w-5 text-[#C85328]" />
                <h2 className="font-editorial text-2xl font-bold text-[#2C1B12]">
                  Traditional Kitchen Tips
                </h2>
              </div>

              <div className="mt-4 space-y-3">
                {activeData.traditional_tips.map((tip, idx) =>
                  isEditing ? (
                    <div key={idx} className="flex gap-2">
                      <input
                        type="text"
                        value={tip}
                        onChange={(e) => {
                          const next = [...draft.traditional_tips];
                          next[idx] = e.target.value;
                          setDraft((prev) => ({ ...prev, traditional_tips: next }));
                        }}
                        className="flex-1 rounded-xl border border-[#E6D9C5] bg-[#FAF5EC] px-3 py-2 text-sm text-[#2C1B12]"
                      />
                      <button
                        type="button"
                        aria-label="Remove tip"
                        onClick={() => {
                          const next = draft.traditional_tips.filter((_, i) => i !== idx);
                          setDraft((prev) => ({ ...prev, traditional_tips: next }));
                        }}
                        className="rounded-lg p-2 text-[#8C6F5F] hover:bg-[#FBECE5] hover:text-[#C85328]"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  ) : (
                    <blockquote
                      key={idx}
                      className="rounded-2xl border-l-4 border-[#C85328] bg-[#FAF5EC] px-5 py-3.5 text-sm leading-relaxed text-[#5E4335] italic"
                    >
                      {tip}
                    </blockquote>
                  )
                )}

                {isEditing && (
                  <button
                    type="button"
                    onClick={() =>
                      setDraft((prev) => ({
                        ...prev,
                        traditional_tips: [...prev.traditional_tips, ''],
                      }))
                    }
                    className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#C85328] hover:text-[#AD421B]"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    Add Traditional Tip
                  </button>
                )}
              </div>
            </div>
          )}

          {/* Ratings & Reviews (Public Approved Recipes Only) */}
          {isEligibleForReviews && (
            <div className="rounded-3xl border border-[#E6D9C5] bg-[#FFFDF9] p-6 shadow-warm sm:p-8">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <MessageSquare className="h-5 w-5 text-[#C85328]" />
                  <h2 className="font-editorial text-2xl font-bold text-[#2C1B12]">
                    Community Reviews
                  </h2>
                </div>
                <div className="inline-flex items-center gap-2 rounded-full bg-[#FAF5EC] px-4 py-1.5 text-xs font-semibold text-[#2C1B12]">
                  <Star className="h-4 w-4 fill-[#C85328] text-[#C85328]" />
                  {reviewsData.review_count > 0
                    ? `${Number(reviewsData.average_rating).toFixed(1)} (${reviewsData.review_count})`
                    : 'No reviews yet'}
                </div>
              </div>

              {!isOwner && (!myExistingReview || editingReviewId) && (
                <form
                  onSubmit={handleSubmitReview}
                  className="mt-6 space-y-4 rounded-2xl border border-[#E6D9C5] bg-[#FAF5EC]/60 p-5"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-semibold text-[#2C1B12]">
                      {editingReviewId ? 'Edit Your Review' : 'Leave a Rating & Review'}
                    </span>
                    <div className="flex items-center gap-1">
                      {[1, 2, 3, 4, 5].map((star) => (
                        <button
                          key={star}
                          type="button"
                          onClick={() => setReviewRating(star)}
                          aria-label={`Rate ${star} stars`}
                          className="p-0.5"
                        >
                          <Star
                            className={`h-5 w-5 ${
                              star <= reviewRating
                                ? 'fill-[#C85328] text-[#C85328]'
                                : 'text-[#8C6F5F]/40'
                            }`}
                          />
                        </button>
                      ))}
                    </div>
                  </div>

                  <textarea
                    rows={3}
                    value={reviewComment}
                    onChange={(e) => setReviewComment(e.target.value)}
                    placeholder="Share how this dish turned out in your kitchen…"
                    className="w-full rounded-xl border border-[#E6D9C5] bg-[#FFFDF9] p-3 text-sm text-[#2C1B12] placeholder-[#8C6F5F] focus:border-[#C85328] focus:outline-none"
                  />

                  <div className="flex justify-end gap-2">
                    {editingReviewId && (
                      <button
                        type="button"
                        onClick={() => {
                          setEditingReviewId(null);
                          setReviewComment('');
                          setReviewRating(5);
                        }}
                        className="rounded-full border border-[#E6D9C5] px-4 py-2 text-xs font-semibold text-[#5E4335]"
                      >
                        Cancel
                      </button>
                    )}
                    <button
                      type="submit"
                      disabled={isSubmittingReview}
                      className="rounded-full bg-[#C85328] px-5 py-2 text-xs font-semibold text-[#FAF5EC] hover:bg-[#AD421B] disabled:opacity-60"
                    >
                      {isSubmittingReview
                        ? 'Submitting…'
                        : editingReviewId
                          ? 'Update Review'
                          : 'Submit Review'}
                    </button>
                  </div>
                </form>
              )}

              <div className="mt-6 space-y-4">
                {reviewsData.reviews.map((rev) => {
                  const isOwnReview = currentUserId && rev.user_id === currentUserId;
                  return (
                    <div
                      key={rev.id}
                      className="rounded-2xl border border-[#E6D9C5]/80 bg-[#FAF5EC]/45 p-4"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="text-xs font-semibold text-[#2C1B12]">
                            {rev.user_id}
                          </span>
                          <span className="inline-flex items-center gap-0.5 text-xs font-semibold text-[#C85328]">
                            <Star className="h-3.5 w-3.5 fill-[#C85328]" />
                            {rev.rating}
                          </span>
                        </div>

                        {isOwnReview && (
                          <div className="flex items-center gap-2">
                            <button
                              type="button"
                              onClick={() => {
                                setEditingReviewId(rev.id);
                                setReviewRating(rev.rating);
                                setReviewComment(rev.comment);
                              }}
                              className="text-xs font-semibold text-[#5E4335] hover:text-[#C85328]"
                            >
                              Edit
                            </button>
                            <button
                              type="button"
                              onClick={() => handleDeleteOwnReview(rev.id)}
                              className="text-xs font-semibold text-[#8C6F5F] hover:text-[#C85328]"
                            >
                              Delete
                            </button>
                          </div>
                        )}
                      </div>
                      <p className="mt-2 text-sm leading-relaxed text-[#5E4335]">
                        {rev.comment}
                      </p>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </section>
      </div>
    </article>
  );
}
