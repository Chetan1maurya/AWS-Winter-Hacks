import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { ChevronLeft, ChevronRight, Compass, PlusCircle, Search } from 'lucide-react';
import RecipeCard from '../components/RecipeCard';
import { ErrorCard, LoadingCard } from '../components/StateMessage';
import { listPublicRecipes, normalizeApiError } from '../services/api';

const LANGUAGE_FILTERS = ['All', 'Hindi', 'English', 'Automatic'];
const PAGE_SIZE = 9;

export default function ExplorePage() {
  const [recipes, setRecipes] = useState([]);
  const [total, setTotal] = useState(0);
  const [offset, setOffset] = useState(0);
  const [search, setSearch] = useState('');
  const [languageFilter, setLanguageFilter] = useState('All');
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  const fetchPublic = useCallback(async () => {
    setIsLoading(true);
    setError('');
    try {
      const data = await listPublicRecipes({
        search,
        language: languageFilter === 'All' ? 'all' : languageFilter,
        limit: PAGE_SIZE,
        offset,
      });
      setRecipes(Array.isArray(data?.recipes) ? data.recipes : []);
      setTotal(typeof data?.total === 'number' ? data.total : 0);
    } catch (err) {
      setError(normalizeApiError(err));
    } finally {
      setIsLoading(false);
    }
  }, [search, languageFilter, offset]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      fetchPublic();
    }, 250);
    return () => window.clearTimeout(timer);
  }, [fetchPublic]);

  const handleSearchChange = (value) => {
    setSearch(value);
    setOffset(0);
  };

  const handleLanguageChange = (lang) => {
    setLanguageFilter(lang);
    setOffset(0);
  };

  const currentPage = Math.floor(offset / PAGE_SIZE) + 1;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="mx-auto max-w-[1360px] px-3 py-10 sm:px-5 lg:py-14">
      <div className="flex flex-col items-center justify-between gap-6 text-center md:flex-row md:items-end md:text-left">
        <div>
          <span className="text-xs font-semibold tracking-widest text-[#6B7F66] uppercase">
            Community Archive
          </span>
          <h1 className="font-editorial mt-2 text-4xl font-bold text-[#2C1B12] sm:text-5xl">
            Explore Public Recipes
          </h1>
          <p className="mt-2 max-w-xl text-sm leading-relaxed text-[#5E4335]">
            Discover approved family recipes shared publicly by home cooks—watch their
            kitchen recordings, follow timestamped steps, and leave a review.
          </p>
        </div>

        <Link
          to="/upload"
          className="inline-flex items-center gap-2 self-start rounded-full bg-[#C85328] px-5 py-2.5 text-sm font-semibold text-[#FAF5EC] shadow-sm transition-colors hover:bg-[#AD421B] md:self-auto"
        >
          <PlusCircle className="h-4 w-4" />
          Share a Recipe
        </Link>
      </div>

      {/* Search & Language Filters */}
      <div className="mt-8 flex flex-col gap-4 rounded-3xl border border-[#E6D9C5] bg-[#FFFDF9] p-4 shadow-warm sm:flex-row sm:items-center sm:justify-between sm:p-5">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-4 h-4 w-4 -translate-y-1/2 text-[#8C6F5F]" />
          <input
            type="search"
            value={search}
            onChange={(e) => handleSearchChange(e.target.value)}
            placeholder="Search public recipes by dish or cook’s name…"
            aria-label="Search public recipes"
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
                onClick={() => handleLanguageChange(lang)}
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
        {isLoading ? (
          <LoadingCard
            title="Discovering public family recipes…"
            message="Fetching approved recipes from the Andaaz Se archive."
          />
        ) : error ? (
          <ErrorCard
            title="Could not load public recipes"
            message={error}
            onRetry={fetchPublic}
          />
        ) : recipes.length === 0 ? (
          <div className="flex flex-col items-center justify-center rounded-3xl border border-[#E6D9C5] bg-[#FFFDF9] px-6 py-16 text-center shadow-warm">
            <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#EBF0E8] text-[#4F614B]">
              <Compass className="h-6 w-6" />
            </span>
            <h2 className="font-editorial mt-5 text-2xl font-bold text-[#2C1B12]">
              No public recipes found
            </h2>
            <p className="mt-2 max-w-md text-sm text-[#5E4335]">
              {search || languageFilter !== 'All'
                ? 'Try clearing your search or language filter.'
                : 'No recipes have been published publicly yet. Be the first to share one!'}
            </p>
          </div>
        ) : (
          <>
            <div className="grid gap-7 sm:grid-cols-2 lg:grid-cols-3">
              {recipes.map((recipe) => (
                <RecipeCard key={recipe.recipe_id} recipe={recipe} showVisibility />
              ))}
            </div>

            {total > PAGE_SIZE && (
              <div className="mt-10 flex items-center justify-between rounded-2xl border border-[#E6D9C5] bg-[#FFFDF9] px-5 py-3.5 text-xs font-semibold text-[#5E4335]">
                <span>
                  Page {currentPage} of {totalPages} • {total} public recipes
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={offset === 0}
                    onClick={() => setOffset((prev) => Math.max(0, prev - PAGE_SIZE))}
                    className="inline-flex items-center gap-1 rounded-full border border-[#E6D9C5] px-3.5 py-1.5 text-[#2C1B12] hover:bg-[#F3EAD8] disabled:opacity-40"
                  >
                    <ChevronLeft className="h-3.5 w-3.5" />
                    Previous
                  </button>
                  <button
                    type="button"
                    disabled={offset + PAGE_SIZE >= total}
                    onClick={() => setOffset((prev) => prev + PAGE_SIZE)}
                    className="inline-flex items-center gap-1 rounded-full border border-[#E6D9C5] px-3.5 py-1.5 text-[#2C1B12] hover:bg-[#F3EAD8] disabled:opacity-40"
                  >
                    Next
                    <ChevronRight className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
