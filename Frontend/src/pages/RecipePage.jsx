import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  BookmarkCheck,
  Check,
  Clock,
  Edit3,
  Eye,
  Globe,
  Plus,
  Quote,
  Save,
  Sparkles,
  Trash2,
  User,
  X,
} from 'lucide-react';
import { ErrorCard, LoadingCard } from '../components/StateMessage';
import { useToast } from '../components/useToast';
import { DEMO_RECIPES } from '../data/demoRecipes';
import {
  getRecipeById,
  normalizeApiError,
  saveRecipeToLibrary,
  updateRecipe,
} from '../services/api';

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

  const instructions = Array.isArray(raw?.instructions)
    ? raw.instructions.map((step, idx) =>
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
      )
    : [];

  return {
    ...raw,
    recipe_name: raw?.recipe_name || 'Untitled Family Recipe',
    cook_name: raw?.cook_name || 'Family Cook',
    language: raw?.language || 'Automatic',
    ingredients,
    instructions,
    traditional_tips: Array.isArray(raw?.traditional_tips) ? raw.traditional_tips : [],
    missing_info_warnings: Array.isArray(raw?.missing_info_warnings)
      ? raw.missing_info_warnings
      : [],
  };
}

export default function RecipePage() {
  const { recipeId } = useParams();
  const { addToast } = useToast();

  const [recipe, setRecipe] = useState(null);
  const [draft, setDraft] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');
  const [isEditing, setIsEditing] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [isSaved, setIsSaved] = useState(false);

  const loadRecipe = useCallback(async () => {
    const demoMatch = DEMO_RECIPES.find((item) => item.id === recipeId);
    if (demoMatch) {
      const normalized = normalizeRecipe(demoMatch);
      setRecipe(normalized);
      setDraft(normalized);
      setError('');
      setIsLoading(false);
      return;
    }

    setIsLoading(true);
    setError('');
    try {
      const data = await getRecipeById(recipeId);
      const normalized = normalizeRecipe(data);
      setRecipe(normalized);
      setDraft(normalized);
      setIsSaved(Boolean(data?.is_saved));
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setIsLoading(false);
    }
  }, [recipeId]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      loadRecipe();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadRecipe]);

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
      const updated = await updateRecipe(recipeId, draft);
      const normalized = normalizeRecipe(updated || draft);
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

  const handleSaveToLibrary = async () => {
    if (recipe?.isDemo) {
      addToast({
        variant: 'info',
        title: 'Demo Mode active',
        message: 'Sample recipes are already available in Demo Mode. Upload a recording to save your own to the backend.',
      });
      return;
    }

    setIsSaving(true);
    try {
      await saveRecipeToLibrary(recipeId, recipe);
      setIsSaved(true);
      addToast({
        variant: 'success',
        title: 'Saved to My Recipes',
        message: `${recipe.recipe_name} is now preserved in your family library.`,
      });
    } catch (err) {
      addToast({
        variant: 'error',
        title: 'Save failed',
        message: normalizeApiError(err),
      });
    } finally {
      setIsSaving(false);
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
          onRetry={loadRecipe}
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

  return (
    <article className="mx-auto max-w-5xl px-4 py-10 sm:px-6 lg:px-8 lg:py-14">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <Link
          to="/library"
          className="inline-flex items-center gap-2 text-sm font-semibold text-[#5E4335] transition-colors hover:text-[#C85328]"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to My Recipes
        </Link>

        <div className="flex flex-wrap items-center gap-3">
          {!isEditing ? (
            <>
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
              <button
                type="button"
                disabled={isSaving}
                onClick={handleSaveToLibrary}
                className={`inline-flex items-center gap-2 rounded-full px-6 py-2.5 text-sm font-semibold transition-all disabled:opacity-60 ${
                  isSaved
                    ? 'bg-[#6B7F66] text-[#FAF5EC]'
                    : 'bg-[#C85328] text-[#FAF5EC] shadow-warm hover:bg-[#AD421B]'
                }`}
              >
                {isSaved ? (
                  <>
                    <BookmarkCheck className="h-4 w-4" />
                    Saved to Library
                  </>
                ) : (
                  <>
                    <Save className="h-4 w-4" />
                    Save Recipe
                  </>
                )}
              </button>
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
          <div className="p-7 sm:p-10 lg:col-span-7">
            <div className="flex flex-wrap items-center gap-2.5">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#EBF0E8] px-3.5 py-1 text-xs font-semibold text-[#4F614B]">
                <Globe className="h-3.5 w-3.5" />
                {activeData.language}
              </span>
              {activeData.region && (
                <span className="rounded-full bg-[#F3EAD8] px-3.5 py-1 text-xs font-medium text-[#5E4335]">
                  {activeData.region}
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

      {/* Main Content Grid: Ingredients + Instructions */}
      <div className="mt-10 grid gap-8 lg:grid-cols-12">
        {/* Ingredients Column */}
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

        {/* Cooking Instructions Column */}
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
                        <span className="inline-flex items-center gap-1.5 rounded-full border border-[#E6D9C5] bg-[#FFFDF9] px-3 py-1 text-xs font-semibold text-[#5E4335]">
                          <Clock className="h-3 w-3 text-[#C85328]" />
                          {step.timestamp}
                        </span>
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

                  {/* Visual Cue Callout */}
                  {(step.visual_cue || isEditing) && (
                    <div className="mt-4 flex items-start gap-2.5 rounded-xl border border-[#6B7F66]/30 bg-[#EBF0E8]/70 px-4 py-3">
                      <Eye className="mt-0.5 h-4 w-4 shrink-0 text-[#4F614B]" />
                      <div className="min-w-0 flex-1">
                        <span className="text-[11px] font-bold tracking-wider text-[#4F614B] uppercase">
                          Visual Cue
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

          {/* Traditional Tips */}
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
        </section>
      </div>
    </article>
  );
}
