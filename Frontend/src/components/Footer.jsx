import { Link } from 'react-router-dom';
import { Flame } from 'lucide-react';

export default function Footer() {
  return (
    <footer className="border-t border-[#E6D9C5] bg-[#F3EAD8]/55">
      <div className="mx-auto flex max-w-[1360px] flex-col items-center gap-8 px-3 py-10 text-center sm:px-5 md:flex-row md:items-center md:justify-between md:text-left">
        <div className="max-w-md">
          <div className="flex items-center justify-center gap-2.5 md:justify-start">
            <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#C85328] text-[#FAF5EC]">
              <Flame className="h-4 w-4" />
            </span>
            <span className="font-editorial text-xl font-bold text-[#2C1B12]">
              Andaaz Se
            </span>
          </div>
          <p className="mt-2.5 text-sm leading-relaxed text-[#5E4335]">
            Preserving the unspoken intuition, hand measurements, and kitchen stories of
            the cooks who raised us.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-6 text-sm font-medium text-[#5E4335]">
          <Link to="/" className="transition-colors hover:text-[#C85328]">
            Home
          </Link>
          <Link to="/library" className="transition-colors hover:text-[#C85328]">
            My Recipes
          </Link>
          <Link to="/upload" className="transition-colors hover:text-[#C85328]">
            Create Recipe
          </Link>
        </div>
      </div>
    </footer>
  );
}
