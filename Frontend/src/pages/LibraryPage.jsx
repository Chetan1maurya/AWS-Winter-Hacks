import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  BookOpen,
  Edit3,
  Globe,
  Lock,
  PlusCircle,
  Search,
  Sparkles,
  Trash2,
} from 'lucide-react';
import RecipeCard from '../components/RecipeCard';
import { ErrorCard, LoadingCard } from '../components/StateMessage';
import { useToast } from '../components/useToast';
import { DEMO_RECIPES } from '../data/demoRecipes';
import {
  deleteRecipe,
  listLibraryRecipes,
  normalizeApiError,
  updateRecipeVisibility,
} from '../services/api';

const LANGUAGE_FILTERS = ['All', 'Hindi', 'English', 'Automatic'];
const VISIBILITY_FILTERS = ['All', 'Public', 'Private'];

export default function LibraryPage() {
  const { addToast } = useToast();
  const [recipes, setRecipes] = useState([]);
  const [search, setSearch] = useState('');
  const [languageFilter, setLanguageFilter] = useState('All');
  const [visibilityFilter, setVisibilityFilter] = useState('All');
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');
  const [demoMode, setDemoMode] = useState(false);
  const [busyId, setBusyId] = useState(null);

  const fetchRecipes = useCallback(async () => {
    setIsLoading(true);
    setError('');
    try {
      const data = await listLibraryRecipes({
        search,
        language: languageFilter === 'All' ? 'all' : languageFilter,
        visibility: visibilityFilter === 'All' ? 'all' : visibilityFilter.toLowerCase(),
      });
      const list = Array.isArray(data) ? data : data?.recipes || [];
      setRecipes(list);
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setIsLoading(false);
    }
  }, [search, languageFilter, visibilityFilter]);

  useEffect(() => {
    if (demoMode) {
      return undefined;
    }

    const timer = window.setTimeout(() => {
      fetchRecipes();
    }, 250);

    return () => window.clearTimeout(timer);
  }, [demoMode, fetchRecipes]);

  const handleToggleVisibility = async (recipe) => {
    const id = recipe.recipe_id;
    const nextVisibility = recipe.visibility === 'public' ? 'private' : 'public';
    setBusyId(id);
    try {
      const updated = await updateRecipeVisibility(id, nextVisibility);
      setRecipes((prev) =>
        prev.map((item) => (item.recipe_id === id ? { ...item, ...updated } : item))
      );
      addToast({
        variant: 'success',
        title: `Recipe is now ${nextVisibility}`,
        message:
          nextVisibility === 'public'
            ? 'Approved recipes will appear in Explore.'
            : 'Only you can view this recipe now.',
      });
    } catch (err) {
      addToast({
        variant: 'error',
        title: 'Visibility update failed',
        message: normalizeApiError(err),
      });
    } finally {
      setBusyId(null);
    }
  };

  const handleDelete = async (recipe) => {
    const id = recipe.recipe_id;
    if (!window.confirm(`Delete "${recipe.recipe_name}" and its recording permanently?`)) {
      return;
    }
    setBusyId(id);
    try {
      await deleteRecipe(id);
      setRecipes((prev) => prev.filter((item) => item.recipe_id !== id));
      addToast({
        variant: 'success',
        title: 'Recipe deleted',
        message: `${recipe.recipe_name} and its recording have been removed.`,
      });
    } catch (err) {
      addToast({
        variant: 'error',
        title: 'Delete failed',
        message: normalizeApiError(err),
      });
    } finally {
      setBusyId(null);
    }
  };

  const displayedRecipes = useMemo(() => {
    if (!demoMode) return recipes;
    return DEMO_RECIPES.filter((item) => {
      const matchesLang =
        languageFilter === 'All' ||
        item.language.toLowerCase() === languageFilter.toLowerCase();
      const q = search.trim().toLowerCase();
      const matchesSearch =
        !q ||
        item.recipe_name.toLowerCase().includes(q) ||
        item.cook_name.toLowerCase().includes(q) ||
        (item.story && item.story.toLowerCase().includes(q));
      return matchesLang && matchesSearch;
    });
  }, [demoMode, recipes, languageFilter, search]);

  return (
    <div className="mx-auto max-w-[1360px] px-3 py-10 sm:px-5 lg:py-14">
      <div className="flex flex-col items-center justify-between gap-6 text-center md:flex-row md:items-end md:text-left">
        <div>
          <span className="text-xs font-semibold tracking-widest text-[#6B7F66] uppercase">
            Family Cookbook
          </span>
          <h1 className="font-editorial mt-2 text-4xl font-bold text-[#2C1B12] sm:text-5xl">
            My Recipes
          </h1>
          <p className="mt-2 max-w-xl text-sm leading-relaxed text-[#5E4335]">
            Manage your private and public family dishes, track processing status, and
            control visibility at any time.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={() => setDemoMode((prev) => !prev)}
            className={`inline-flex items-center gap-2 rounded-full border px-4 py-2.5 text-xs font-semibold transition-colors ${
              demoMode
                ? 'border-[#6B7F66] bg-[#EBF0E8] text-[#4F614B]'
                : 'border-[#E6D9C5] bg-[#FFFDF9] text-[#5E4335] hover:bg-[#F3EAD8]'
            }`}
          >
            <Sparkles className="h-3.5 w-3.5" />
            {demoMode ? 'Demo Mode: On' : 'Preview Demo Samples'}
          </button>

          <Link
            to="/upload"
            className="inline-flex items-center gap-2 rounded-full bg-[#C85328] px-5 py-2.5 text-sm font-semibold text-[#FAF5EC] shadow-sm transition-colors hover:bg-[#AD421B]"
          >
            <PlusCircle className="h-4 w-4" />
            Create Recipe
          </Link>
        </div>
      </div>

      {demoMode && (
        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-[#6B7F66]/40 bg-[#EBF0E8]/75 px-5 py-3 text-xs text-[#2C1B12]">
          <span>
            <strong>Demo Mode Active:</strong> Showing curated sample family recipes.
            Turn off Demo Mode to manage recipes saved on your FastAPI backend.
          </span>
          <button
            type="button"
            onClick={() => setDemoMode(false)}
            className="font-semibold text-[#4F614B] underline underline-offset-2"
          >
            Switch to Live Library
          </button>
        </div>
      )}

      {/* Search & Filters */}
      <div className="mt-8 space-y-4 rounded-3xl border border-[#E6D9C5] bg-[#FFFDF9] p-4 shadow-warm sm:p-5">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute top-1/2 left-4 h-4 w-4 -translate-y-1/2 text-[#8C6F5F]" />
            <input
              type="search"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search by recipe name or cook’s name…"
              aria-label="Search recipes"
              className="w-full rounded-2xl border border-[#E6D9C5] bg-[#FAF5EC]/60 py-2.5 pr-4 pl-11 text-sm text-[#2C1B12] placeholder-[#8C6F5F] focus:border-[#C85328] focus:bg-[#FFFDF9] focus:outline-none"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {LANGUAGE_FILTERS.map((lang) => {
              const active = languageFilter === lang;
              return (
                <button
                  key={lang}
                  type="button"
                  onClick={() => setLanguageFilter(lang)}
                  className={`rounded-full px-4 py-2 text-xs font-semibold transition-colors ${
                    active
                      ? 'bg-[#2C1B12] text-[#FAF5EC]'
                      : 'bg-[#FAF5EC] text-[#5E4335] hover:bg-[#F3EAD8]'
                  }`}
                >
                  {lang}
                </button>
              );
            })}
          </div>
        </div>

        {!demoMode && (
          <div className="flex flex-wrap items-center gap-2 border-t border-[#E6D9C5]/60 pt-3">
            <span className="mr-1 text-xs font-semibold text-[#8C6F5F]">Visibility:</span>
            {VISIBILITY_FILTERS.map((vis) => {
              const active = visibilityFilter === vis;
              return (
                <button
                  key={vis}
                  type="button"
                  onClick={() => setVisibilityFilter(vis)}
                  className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors ${
                    active
                      ? 'bg-[#C85328] text-[#FAF5EC]'
                      : 'bg-[#FAF5EC] text-[#5E4335] hover:bg-[#F3EAD8]'
                  }`}
                >
                  {vis}
                </button>
              );
            })}
          </div>
        )}
      </div>

      {/* Results */}
      <div className="mt-10">
        {!demoMode && isLoading ? (
          <LoadingCard
            title="Opening your family cookbook…"
            message="Fetching your saved recipes from the Andaaz Se server."
          />
        ) : error && !demoMode ? (
          <ErrorCard
            title="Could not load saved recipes"
            message={error}
            onRetry={fetchRecipes}
            action={
              <button
                type="button"
                onClick={() => setDemoMode(true)}
                className="rounded-full border border-[#6B7F66]/50 bg-[#EBF0E8] px-5 py-2.5 text-sm font-semibold text-[#4F614B] transition-colors hover:bg-[#dde6d8]"
              >
                Open Demo Mode Samples
              </button>
            }
          />
        ) : displayedRecipes.length === 0 ? (
          <div className="flex flex-col items-center justify-center rounded-3xl border border-[#E6D9C5] bg-[#FFFDF9] px-6 py-16 text-center shadow-warm">
            <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#F3EAD8] text-[#C85328]">
              <BookOpen className="h-6 w-6" />
            </span>
            <h2 className="font-editorial mt-5 text-2xl font-bold text-[#2C1B12]">
              No recipes match your view yet
            </h2>
            <p className="mt-2 max-w-md text-sm text-[#5E4335]">
              {search || languageFilter !== 'All' || visibilityFilter !== 'All'
                ? 'Try clearing your search or filters, or upload a new cooking recording.'
                : 'Upload your first family cooking video to start building your heirloom archive.'}
            </p>
            <div className="mt-6 flex flex-wrap justify-center gap-3">
              <Link
                to="/upload"
                className="rounded-full bg-[#C85328] px-6 py-2.5 text-sm font-semibold text-[#FAF5EC] hover:bg-[#AD421B]"
              >
                Upload a Recipe
              </Link>
              {!demoMode && (
                <button
                  type="button"
                  onClick={() => setDemoMode(true)}
                  className="rounded-full border border-[#E6D9C5] bg-[#FAF5EC] px-6 py-2.5 text-sm font-semibold text-[#2C1B12] hover:bg-[#F3EAD8]"
                >
                  Preview Demo Samples
                </button>
              )}
            </div>
          </div>
        ) : demoMode ? (
          <div className="grid gap-7 sm:grid-cols-2 lg:grid-cols-3">
            {displayedRecipes.map((recipe) => (
              <RecipeCard key={recipe.id} recipe={recipe} />
            ))}
          </div>
        ) : (
          <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
            {displayedRecipes.map((recipe) => {
              const id = recipe.recipe_id;
              const isPublic = recipe.visibility === 'public';
              const isBusy = busyId === id;
              return (
                <div
                  key={id}
                  className="flex flex-col justify-between rounded-3xl border border-[#E6D9C5] bg-[#FFFDF9] p-6 shadow-warm"
                >
                  <div>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span
                        className={`inline-flex items-center gap-1 rounded-full px-3 py-1 text-xs font-semibold ${
                          isPublic
                            ? 'bg-[#EBF0E8] text-[#4F614B]'
                            : 'bg-[#F3EAD8] text-[#5E4335]'
                        }`}
                      >
                        {isPublic ? (
                          <Globe className="h-3 w-3" />
                        ) : (
                          <Lock className="h-3 w-3" />
                        )}
                        {isPublic ? 'Public' : 'Private'}
                      </span>

                      <span className="rounded-full bg-[#FAF5EC] px-3 py-1 text-xs font-medium text-[#8C6F5F] capitalize">
                        {recipe.status}
                      </span>
                    </div>

                    <Link to={`/recipes/${encodeURIComponent(id)}`} className="group block">
                      <h3 className="font-editorial mt-4 text-2xl font-bold text-[#2C1B12] transition-colors group-hover:text-[#C85328]">
                        {recipe.recipe_name}
                      </h3>
                    </Link>
                    <p className="mt-1 text-xs font-medium text-[#5E4335]">
                      By {recipe.cook_name} • {recipe.language}
                    </p>
                  </div>

                  <div className="mt-6 flex flex-wrap items-center justify-between gap-2 border-t border-[#E6D9C5]/70 pt-4">
                    <Link
                      to={`/recipes/${encodeURIComponent(id)}`}
                      className="inline-flex items-center gap-1.5 rounded-full bg-[#FAF5EC] px-3.5 py-1.5 text-xs font-semibold text-[#2C1B12] hover:bg-[#F3EAD8]"
                    >
                      <Edit3 className="h-3.5 w-3.5 text-[#C85328]" />
                      Open &amp; Edit
                    </Link>

                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => handleToggleVisibility(recipe)}
                        className="rounded-full border border-[#E6D9C5] px-3 py-1.5 text-xs font-semibold text-[#5E4335] transition-colors hover:bg-[#F3EAD8] disabled:opacity-50"
                      >
                        {isPublic ? 'Make Private' : 'Make Public'}
                      </button>

                      <button
                        type="button"
                        disabled={isBusy}
                        aria-label={`Delete ${recipe.recipe_name}`}
                        onClick={() => handleDelete(recipe)}
                        className="rounded-full p-2 text-[#8C6F5F] transition-colors hover:bg-[#FBECE5] hover:text-[#C85328] disabled:opacity-50"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
