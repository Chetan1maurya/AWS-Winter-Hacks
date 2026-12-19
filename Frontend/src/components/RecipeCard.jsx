import { Link } from 'react-router-dom';
import { ArrowUpRight, Clock, Globe, Lock, Star, User } from 'lucide-react';

export default function RecipeCard({ recipe, showVisibility = false }) {
  const id = recipe.id || recipe.recipe_id;
  const title = recipe.recipe_name || 'Untitled Family Recipe';
  const cook = recipe.cook_name || 'Family Cook';
  const language = recipe.language || 'Automatic';
  const visibility = recipe.visibility || 'private';
  const imageUrl = recipe.image_url || '/images/hero-kitchen.jpg';
  const story =
    recipe.story ||
    recipe.description ||
    'Preserved from a home kitchen recording with visual cues and step-by-step timestamps.';
  const hasRating = Number(recipe.review_count) > 0;

  return (
    <Link
      to={`/recipes/${encodeURIComponent(id)}`}
      className="group flex flex-col overflow-hidden rounded-3xl border border-[#E6D9C5] bg-[#FFFDF9] shadow-warm transition-all duration-300 hover:-translate-y-1 hover:shadow-warm-lg"
    >
      <div className="relative aspect-[4/3] w-full overflow-hidden bg-[#F3EAD8]">
        <img
          src={imageUrl}
          alt={title}
          loading="lazy"
          className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
        />
        <div className="absolute inset-0 bg-gradient-to-t from-[#2C1B12]/45 via-transparent to-transparent" />

        <div className="absolute top-3.5 left-3.5 flex flex-wrap gap-2">
          <span className="inline-flex items-center gap-1 rounded-full bg-[#FAF5EC]/95 px-3 py-1 text-xs font-semibold text-[#2C1B12] backdrop-blur-xs">
            <Globe className="h-3 w-3 text-[#6B7F66]" />
            {language}
          </span>
          {showVisibility && (
            <span
              className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-semibold backdrop-blur-xs ${
                visibility === 'public'
                  ? 'bg-[#EBF0E8]/95 text-[#4F614B]'
                  : 'bg-[#2C1B12]/80 text-[#FAF5EC]'
              }`}
            >
              {visibility === 'private' && <Lock className="h-3 w-3" />}
              {visibility === 'public' ? 'Public' : 'Private'}
            </span>
          )}
          {recipe.isDemo && (
            <span className="rounded-full bg-[#2C1B12]/80 px-2.5 py-1 text-[11px] font-medium text-[#FAF5EC] backdrop-blur-xs">
              Demo Sample
            </span>
          )}
        </div>
      </div>

      <div className="flex flex-1 flex-col p-6">
        <div className="flex items-start justify-between gap-3">
          <h3 className="font-editorial text-2xl font-bold leading-snug text-[#2C1B12] transition-colors group-hover:text-[#C85328]">
            {title}
          </h3>
          <span className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-[#F3EAD8] text-[#5E4335] transition-colors group-hover:bg-[#C85328] group-hover:text-[#FAF5EC]">
            <ArrowUpRight className="h-4 w-4" />
          </span>
        </div>

        <p className="mt-2.5 line-clamp-2 text-sm leading-relaxed text-[#5E4335]">
          {story}
        </p>

        <div className="mt-auto flex flex-wrap items-center justify-between gap-2 border-t border-[#E6D9C5]/70 pt-4 text-xs font-medium text-[#8C6F5F]">
          <span className="inline-flex items-center gap-1.5 text-[#5E4335]">
            <User className="h-3.5 w-3.5 text-[#C85328]" />
            {cook}
          </span>
          {hasRating ? (
            <span className="inline-flex items-center gap-1 font-semibold text-[#2C1B12]">
              <Star className="h-3.5 w-3.5 fill-[#C85328] text-[#C85328]" />
              {Number(recipe.average_rating).toFixed(1)}
              <span className="font-normal text-[#8C6F5F]">({recipe.review_count})</span>
            </span>
          ) : (
            recipe.prep_time && (
              <span className="inline-flex items-center gap-1.5">
                <Clock className="h-3.5 w-3.5 text-[#6B7F66]" />
                {recipe.prep_time}
              </span>
            )
          )}
        </div>
      </div>
    </Link>
  );
}
