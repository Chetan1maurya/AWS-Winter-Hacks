import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BookMarked,
  Eye,
  Mic,
  Sparkles,
  UploadCloud,
  Video,
} from 'lucide-react';
import RecipeCard from '../components/RecipeCard';
import { DEMO_RECIPES } from '../data/demoRecipes';

const HOW_IT_WORKS_STEPS = [
  {
    step: '01',
    title: 'Record the kitchen moment',
    description:
      'Film Nani tempering mustard seeds or record a voice note while your parent cooks by intuition—in Hindi, English, or a natural mix of both.',
    Icon: Video,
  },
  {
    step: '02',
    title: 'Listen & watch the craft',
    description:
      'Andaaz Se transcribes spoken wisdom, reads visual cues like simmering oil or dough texture, and links every step to exact video timestamps.',
    Icon: Eye,
  },
  {
    step: '03',
    title: 'Preserve & pass it on',
    description:
      'Review, refine, and save a structured heirloom recipe complete with traditional tips and missing-measurement notes for the next generation.',
    Icon: BookMarked,
  },
];

export default function HomePage() {
  return (
    <div className="pb-20">
      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-[#E6D9C5]/80 bg-[#FAF5EC]">
        <div className="mx-auto grid max-w-6xl items-center gap-12 px-4 py-14 sm:px-6 sm:py-20 lg:grid-cols-12 lg:gap-10 lg:px-8 lg:py-24">
          <div className="lg:col-span-6">
            <span className="inline-flex items-center gap-2 rounded-full border border-[#E6D9C5] bg-[#FFFDF9] px-4 py-1.5 text-xs font-semibold tracking-wider text-[#5E4335] uppercase shadow-xs">
              <Sparkles className="h-3.5 w-3.5 text-[#C85328]" />
              Andaaz Se • Heirloom Recipe Preservation
            </span>

            <h1 className="font-editorial mt-6 text-5xl font-bold leading-[1.05] tracking-tight text-[#2C1B12] sm:text-6xl lg:text-[4.25rem]">
              Every recipe has a story.
            </h1>

            <p className="mt-6 max-w-xl text-base leading-relaxed text-[#5E4335] sm:text-lg">
              Family recipes rarely live in measuring cups—they live in a pinch of
              turmeric, the sound of cumin crackling in ghee, and the quiet intuition of
              the cooks we love. Upload a home cooking video or audio note, and
              Andaaz Se turns it into a structured recipe you can keep forever.
            </p>

            <div className="mt-9 flex flex-col gap-3.5 sm:flex-row sm:items-center">
              <Link
                to="/upload"
                className="inline-flex items-center justify-center gap-2.5 rounded-full bg-[#C85328] px-7 py-4 text-sm font-semibold text-[#FAF5EC] shadow-warm transition-all hover:-translate-y-0.5 hover:bg-[#AD421B] hover:shadow-warm-lg"
              >
                <UploadCloud className="h-4 w-4" />
                Upload Your First Recipe
              </Link>
              <Link
                to="/library"
                className="inline-flex items-center justify-center gap-2 rounded-full border border-[#E6D9C5] bg-[#FFFDF9] px-7 py-4 text-sm font-semibold text-[#2C1B12] transition-colors hover:bg-[#F3EAD8]"
              >
                Explore Family Library
                <ArrowRight className="h-4 w-4 text-[#C85328]" />
              </Link>
            </div>

            <div className="mt-10 flex flex-wrap items-center gap-x-8 gap-y-3 border-t border-[#E6D9C5] pt-6 text-xs font-medium text-[#8C6F5F]">
              <span className="inline-flex items-center gap-2">
                <Mic className="h-4 w-4 text-[#6B7F66]" />
                Hindi, English &amp; Bilingual Audio
              </span>
              <span className="inline-flex items-center gap-2">
                <Eye className="h-4 w-4 text-[#C85328]" />
                Visual Cues &amp; Video Timestamps
              </span>
            </div>
          </div>

          <div className="lg:col-span-6">
            <div className="relative mx-auto max-w-lg lg:max-w-none">
              <div className="overflow-hidden rounded-[2rem] border border-[#E6D9C5] bg-[#FFFDF9] p-2.5 shadow-warm-lg">
                <img
                  src="/images/hero-kitchen.jpg"
                  alt="Heirloom brass spice box, cast iron tawa, and fresh curry leaves on a sunlit wooden kitchen table"
                  className="aspect-[4/3] w-full rounded-[1.5rem] object-cover"
                />
              </div>

              <div className="mt-4 rounded-2xl border border-[#E6D9C5] bg-[#FFFDF9]/95 p-4 shadow-warm sm:absolute sm:-bottom-6 sm:left-6 sm:mt-0 sm:max-w-xs sm:backdrop-blur-sm">
                <p className="text-[11px] font-semibold tracking-wider text-[#6B7F66] uppercase">
                  Visual Cue • 03:48
                </p>
                <p className="font-editorial mt-1 text-lg font-semibold leading-snug text-[#2C1B12]">
                  “Wait until the ghee separates along the edge of the handi.”
                </p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Featured Family Recipes */}
      <section className="mx-auto max-w-6xl px-4 pt-20 sm:px-6 lg:px-8">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
          <div>
            <span className="text-xs font-semibold tracking-widest text-[#6B7F66] uppercase">
              Sample Heirloom Archive
            </span>
            <h2 className="font-editorial mt-2 text-3xl font-bold text-[#2C1B12] sm:text-4xl">
              Featured Family Recipes
            </h2>
            <p className="mt-2 max-w-xl text-sm leading-relaxed text-[#5E4335]">
              Explore how Andaaz Se captures ingredients, visual cues, and kitchen
              wisdom from real family cooking sessions.
            </p>
          </div>
          <Link
            to="/library"
            className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#C85328] transition-colors hover:text-[#AD421B]"
          >
            View all in My Recipes
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>

        <div className="mt-10 grid gap-7 sm:grid-cols-2 lg:grid-cols-3">
          {DEMO_RECIPES.map((recipe) => (
            <RecipeCard key={recipe.id} recipe={recipe} />
          ))}
        </div>
      </section>

      {/* How It Works */}
      <section className="mx-auto max-w-6xl px-4 pt-24 sm:px-6 lg:px-8">
        <div className="rounded-[2.25rem] border border-[#E6D9C5] bg-[#FFFDF9] p-8 shadow-warm sm:p-12 lg:p-14">
          <div className="max-w-2xl">
            <span className="text-xs font-semibold tracking-widest text-[#C85328] uppercase">
              How Andaaz Se Works
            </span>
            <h2 className="font-editorial mt-2 text-3xl font-bold text-[#2C1B12] sm:text-4xl">
              From a candid phone video to a timeless family keepsake
            </h2>
          </div>

          <div className="mt-10 grid gap-8 md:grid-cols-3">
            {HOW_IT_WORKS_STEPS.map(({ step, title, description, Icon }) => (
              <div
                key={step}
                className="flex flex-col rounded-2xl border border-[#E6D9C5]/80 bg-[#FAF5EC]/70 p-6"
              >
                <div className="flex items-center justify-between">
                  <span className="flex h-11 w-11 items-center justify-center rounded-2xl bg-[#FBECE5] text-[#C85328]">
                    <Icon className="h-5 w-5" />
                  </span>
                  <span className="font-editorial text-2xl font-bold text-[#8C6F5F]/60">
                    {step}
                  </span>
                </div>
                <h3 className="font-editorial mt-5 text-2xl font-bold text-[#2C1B12]">
                  {title}
                </h3>
                <p className="mt-2.5 text-sm leading-relaxed text-[#5E4335]">
                  {description}
                </p>
              </div>
            ))}
          </div>

          <div className="mt-10 flex flex-col items-start justify-between gap-4 border-t border-[#E6D9C5] pt-8 sm:flex-row sm:items-center">
            <p className="text-sm text-[#5E4335]">
              Have a cooking clip saved on your phone? Start preserving it in minutes.
            </p>
            <Link
              to="/upload"
              className="inline-flex items-center gap-2 rounded-full bg-[#C85328] px-6 py-3 text-sm font-semibold text-[#FAF5EC] transition-colors hover:bg-[#AD421B]"
            >
              Upload Your First Recipe
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
