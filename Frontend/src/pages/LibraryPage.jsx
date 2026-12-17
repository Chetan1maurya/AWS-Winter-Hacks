import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { BookOpen, PlusCircle, Search, Sparkles } from 'lucide-react';
import RecipeCard from '../components/RecipeCard';
import { ErrorCard, LoadingCard } from '../components/StateMessage';
import { DEMO_RECIPES } from '../data/demoRecipes';
import { listLibraryRecipes, normalizeApiError } from '../services/api';

const LANGUAGE_FILTERS = ['All', 'Hindi', 'English', 'Automatic'];

export default function LibraryPage() {
  const [recipes, setRecipes] = useState([]);
  const [search, setSearch] = useState('');
  const [languageFilter, setLanguageFilter] = useState('All');
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');
  const [demoMode, setDemoMode] = useState(false);

  const fetchRecipes = useCallback(async () => {
    setIsLoading(true);
    setError('');
    try {
      const data = await listLibraryRecipes({
        search,
        language: languageFilter === 'All' ? 'all' : languageFilter,
      });
      const list = Array.isArray(data) ? data : data?.recipes || [];
      setRecipes(list);
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setIsLoading(false);
    }
  }, [search, languageFilter]);

  useEffect(() => {
    if (demoMode) {
      return undefined;
    }

    const timer = window.setTimeout(() => {
      fetchRecipes();
    }, 250);

    return () => window.clearTimeout(timer);
  }, [demoMode, fetchRecipes]);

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
    <div className="mx-auto max-w-6xl px-4 py-12 sm:px-6 lg:px-8 lg:py-16">
      <div className="flex flex-col justify-between gap-6 md:flex-row md:items-end">
        <div>
          <span className="text-xs font-semibold tracking-widest text-[#6B7F66] uppercase">
            Family Cookbook
          </span>
          <h1 className="font-editorial mt-2 text-4xl font-bold text-[#2C1B12] sm:text-5xl">
            My Recipes
          </h1>
          <p className="mt-2 max-w-xl text-sm leading-relaxed text-[#5E4335]">
            Search preserved family dishes, filter by spoken language, and revisit
            every kitchen memory.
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
            Turn off Demo Mode to view recipes saved on your FastAPI backend.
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

      {/* Search & Language Filters */}
      <div className="mt-8 flex flex-col gap-4 rounded-3xl border border-[#E6D9C5] bg-[#FFFDF9] p-4 shadow-warm sm:flex-row sm:items-center sm:justify-between sm:p-5">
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

      {/* Results */}
      <div className="mt-10">
        {!demoMode && isLoading ? (
          <LoadingCard
            title="Opening your family cookbook…"
            message="Fetching saved recipes from the Andaaz Se server."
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
              {search || languageFilter !== 'All'
                ? 'Try clearing your search or language filter, or upload a new cooking recording.'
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
        ) : (
          <div className="grid gap-7 sm:grid-cols-2 lg:grid-cols-3">
            {displayedRecipes.map((recipe) => (
              <RecipeCard key={recipe.id || recipe.recipe_id} recipe={recipe} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
