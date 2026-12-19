import { useState } from 'react';
import { Link, NavLink } from 'react-router-dom';
import { BookOpen, Compass, Flame, Home, Menu, PlusCircle, X } from 'lucide-react';

function BrandMark() {
  return (
    <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#C85328] text-[#FAF5EC] shadow-sm">
      <Flame className="h-5 w-5 stroke-[2]" />
    </span>
  );
}

export default function Navbar() {
  const [mobileOpen, setMobileOpen] = useState(false);

  const navLinkClass = ({ isActive }) =>
    `inline-flex items-center gap-2 rounded-full px-4 py-2 text-sm font-medium transition-all ${
      isActive
        ? 'bg-[#F3EAD8] text-[#2C1B12] shadow-xs'
        : 'text-[#5E4335] hover:bg-[#F3EAD8]/60 hover:text-[#2C1B12]'
    }`;

  return (
    <header className="sticky top-0 z-40 border-b border-[#E6D9C5]/80 bg-[#FAF5EC]/90 backdrop-blur-md">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3.5 sm:px-6 lg:px-8">
        <Link
          to="/"
          onClick={() => setMobileOpen(false)}
          className="group flex items-center gap-3"
        >
          <BrandMark />
          <div className="flex flex-col">
            <span className="font-editorial text-2xl font-bold leading-none tracking-tight text-[#2C1B12]">
              Andaaz Se
            </span>
            <span className="mt-0.5 text-[11px] font-medium tracking-widest text-[#8C6F5F] uppercase">
              Family Kitchen Archive
            </span>
          </div>
        </Link>

        {/* Desktop Navigation */}
        <nav aria-label="Main navigation" className="hidden items-center gap-1.5 md:flex">
          <NavLink to="/" end className={navLinkClass}>
            <Home className="h-4 w-4" />
            Home
          </NavLink>
          <NavLink to="/explore" className={navLinkClass}>
            <Compass className="h-4 w-4" />
            Explore
          </NavLink>
          <NavLink to="/library" className={navLinkClass}>
            <BookOpen className="h-4 w-4" />
            My Recipes
          </NavLink>
          <NavLink
            to="/upload"
            className={({ isActive }) =>
              `ml-2 inline-flex items-center gap-2 rounded-full px-5 py-2.5 text-sm font-semibold transition-all ${
                isActive
                  ? 'bg-[#AD421B] text-[#FAF5EC] shadow-warm'
                  : 'bg-[#C85328] text-[#FAF5EC] shadow-sm hover:bg-[#AD421B]'
              }`
            }
          >
            <PlusCircle className="h-4 w-4" />
            Create Recipe
          </NavLink>
        </nav>

        {/* Mobile Menu Button */}
        <button
          type="button"
          onClick={() => setMobileOpen((prev) => !prev)}
          aria-expanded={mobileOpen}
          aria-label="Toggle navigation menu"
          className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-[#E6D9C5] bg-[#FFFDF9] text-[#2C1B12] transition-colors hover:bg-[#F3EAD8] md:hidden"
        >
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>

      {/* Mobile Dropdown */}
      {mobileOpen && (
        <nav
          aria-label="Mobile navigation"
          className="border-t border-[#E6D9C5] bg-[#FAF5EC] px-4 py-4 md:hidden"
        >
          <div className="flex flex-col gap-2">
            <NavLink
              to="/"
              end
              onClick={() => setMobileOpen(false)}
              className={navLinkClass}
            >
              <Home className="h-4 w-4" />
              Home
            </NavLink>
            <NavLink
              to="/explore"
              onClick={() => setMobileOpen(false)}
              className={navLinkClass}
            >
              <Compass className="h-4 w-4" />
              Explore
            </NavLink>
            <NavLink
              to="/library"
              onClick={() => setMobileOpen(false)}
              className={navLinkClass}
            >
              <BookOpen className="h-4 w-4" />
              My Recipes
            </NavLink>
            <NavLink
              to="/upload"
              onClick={() => setMobileOpen(false)}
              className="mt-1 inline-flex items-center justify-center gap-2 rounded-full bg-[#C85328] px-5 py-3 text-sm font-semibold text-[#FAF5EC] shadow-sm hover:bg-[#AD421B]"
            >
              <PlusCircle className="h-4 w-4" />
              Create Recipe
            </NavLink>
          </div>
        </nav>
      )}
    </header>
  );
}
