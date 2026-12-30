import { useEffect, useMemo, useRef, useState } from 'react';
import type { CSSProperties, KeyboardEvent as ReactKeyboardEvent } from 'react';
import { useTheme } from '../context/ThemeContext';
import { navDropdowns, searchEntries } from '../data/content';
import BrandLogo from './BrandLogo';
import { ChevronDownIcon, CloseIcon, MoonIcon, SearchIcon, SunIcon } from './Icons';

type DropdownKey = 'product' | 'features' | null;

interface HeaderProps {
  onNavigate?: (to: string) => void;
}

export default function Header({ onNavigate }: HeaderProps) {
  const { theme, toggleTheme } = useTheme();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const [openMenu, setOpenMenu] = useState<DropdownKey>(null);
  const [notchOffset, setNotchOffset] = useState<number>(36);
  const [searchOpen, setSearchOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [activeIdx, setActiveIdx] = useState(0);

  const headerRef = useRef<HTMLElement>(null);
  const searchInputRef = useRef<HTMLInputElement>(null);
  const searchBtnRef = useRef<HTMLButtonElement>(null);
  const productBtnRef = useRef<HTMLButtonElement>(null);
  const featuresBtnRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setOpenMenu(null);
        setSearchOpen(false);
        setMobileOpen(false);
      }
    };
    const onPointerDown = (e: PointerEvent) => {
      if (headerRef.current && !headerRef.current.contains(e.target as Node)) {
        setOpenMenu(null);
        setSearchOpen(false);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    document.addEventListener('pointerdown', onPointerDown);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      document.removeEventListener('pointerdown', onPointerDown);
    };
  }, []);

  useEffect(() => {
    if (searchOpen) {
      const id = requestAnimationFrame(() => searchInputRef.current?.focus());
      return () => cancelAnimationFrame(id);
    }
  }, [searchOpen]);

  const toggleDropdown = (key: 'product' | 'features') => {
    if (openMenu === key) {
      setOpenMenu(null);
      return;
    }
    const triggerEl = key === 'product' ? productBtnRef.current : featuresBtnRef.current;
    if (triggerEl) {
      setNotchOffset(Math.max(24, Math.round(triggerEl.offsetWidth / 2)));
    }
    setSearchOpen(false);
    setOpenMenu(key);
  };

  const filteredResults = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return searchEntries.slice(0, 5);
    return searchEntries.filter(
      (item) =>
        item.title.toLowerCase().includes(q) || item.category.toLowerCase().includes(q),
    );
  }, [query]);

  useEffect(() => {
    setActiveIdx(0);
  }, [query, searchOpen]);

  const closeAll = () => {
    setOpenMenu(null);
    setSearchOpen(false);
    setMobileOpen(false);
  };

  const handleSearchKeyDown = (e: ReactKeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Escape') {
      e.preventDefault();
      setSearchOpen(false);
      searchBtnRef.current?.focus();
      return;
    }
    if (e.key === 'ArrowDown' && filteredResults.length > 0) {
      e.preventDefault();
      setActiveIdx((i) => (i + 1) % filteredResults.length);
      return;
    }
    if (e.key === 'ArrowUp' && filteredResults.length > 0) {
      e.preventDefault();
      setActiveIdx((i) => (i - 1 + filteredResults.length) % filteredResults.length);
      return;
    }
    if (e.key === 'Enter' && filteredResults[activeIdx]) {
      e.preventDefault();
      const target = filteredResults[activeIdx];
      closeAll();
      const el = document.querySelector(target.href);
      if (el) {
        el.scrollIntoView({ behavior: 'smooth' });
      } else {
        window.location.hash = target.href;
      }
    }
  };

  return (
    <header ref={headerRef} className={`site-header${scrolled ? ' is-scrolled' : ''}`}>
      <div className="container header-row">
        <a className="brand" href="#top" aria-label="RingCraft, back to top" onClick={closeAll}>
          <BrandLogo variant="lockup" />
        </a>

        <nav id="primary-nav" className={`nav${mobileOpen ? ' is-open' : ''}`} aria-label="Primary">
          <div className="nav-item has-dropdown">
            <button
              ref={productBtnRef}
              type="button"
              className={`nav-trigger${openMenu === 'product' ? ' is-open' : ''}`}
              aria-expanded={openMenu === 'product'}
              aria-controls="menu-product"
              onClick={() => toggleDropdown('product')}
            >
              Product
              <ChevronDownIcon className="nav-chevron" />
            </button>
            <div
              id="menu-product"
              className={`notch-menu${openMenu === 'product' ? ' is-open' : ''}`}
              style={{ '--notch-x': `${notchOffset}px` } as CSSProperties}
              role="region"
              aria-label="Product menu"
            >
              {navDropdowns.product.items.map((item) => (
                <a key={item.href + item.label} href={item.href} className="notch-link" onClick={closeAll}>
                  <span className="notch-link-title">{item.label}</span>
                  <span className="notch-link-desc">{item.description}</span>
                </a>
              ))}
            </div>
          </div>

          <div className="nav-item has-dropdown">
            <button
              ref={featuresBtnRef}
              type="button"
              className={`nav-trigger${openMenu === 'features' ? ' is-open' : ''}`}
              aria-expanded={openMenu === 'features'}
              aria-controls="menu-features"
              onClick={() => toggleDropdown('features')}
            >
              Features
              <ChevronDownIcon className="nav-chevron" />
            </button>
            <div
              id="menu-features"
              className={`notch-menu${openMenu === 'features' ? ' is-open' : ''}`}
              style={{ '--notch-x': `${notchOffset}px` } as CSSProperties}
              role="region"
              aria-label="Features menu"
            >
              {navDropdowns.features.items.map((item) => (
                <a key={item.href + item.label} href={item.href} className="notch-link" onClick={closeAll}>
                  <span className="notch-link-title">{item.label}</span>
                  <span className="notch-link-desc">{item.description}</span>
                </a>
              ))}
            </div>
          </div>

          <a href="#how-it-works" onClick={closeAll}>
            How it works
          </a>
          <a href="#problem" onClick={closeAll}>
            About
          </a>

          <div className={`header-search${searchOpen ? ' is-open' : ''}`}>
            <button
              ref={searchBtnRef}
              type="button"
              className="search-toggle"
              aria-expanded={searchOpen}
              aria-controls="header-search-panel"
              aria-label={searchOpen ? 'Close search' : 'Search sections'}
              onClick={() => {
                setOpenMenu(null);
                setSearchOpen((v) => !v);
              }}
            >
              {searchOpen ? <CloseIcon /> : <SearchIcon />}
            </button>

            <div id="header-search-panel" className="search-expand">
              <label htmlFor="ringcraft-search-input" className="sr-only">
                Search RingCraft sections
              </label>
              <input
                ref={searchInputRef}
                id="ringcraft-search-input"
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={handleSearchKeyDown}
                placeholder="Jump to feature, safety, or step…"
                tabIndex={searchOpen ? 0 : -1}
              />
              {searchOpen && (
                <ul className="search-results" role="listbox" aria-label="Matching sections">
                  {filteredResults.length > 0 ? (
                    filteredResults.map((item, idx) => (
                      <li key={item.title} role="option" aria-selected={idx === activeIdx}>
                        <a
                          href={item.href}
                          className={idx === activeIdx ? 'is-highlighted' : undefined}
                          onClick={closeAll}
                        >
                          <span>{item.title}</span>
                          <span className="search-cat">{item.category}</span>
                        </a>
                      </li>
                    ))
                  ) : (
                    <li className="search-empty">No matching sections found.</li>
                  )}
                </ul>
              )}
            </div>
          </div>

          <button
            type="button"
            className="search-toggle"
            aria-label={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
            onClick={(e) => toggleTheme(e.currentTarget)}
          >
            {theme === 'dark' ? <SunIcon /> : <MoonIcon />}
          </button>

          <div className="nav-auth">
            <a
              href="/login"
              className="nav-login"
              onClick={(e) => {
                if (onNavigate) {
                  e.preventDefault();
                  closeAll();
                  onNavigate('/login');
                }
              }}
            >
              Login
            </a>
            <a
              className="btn btn-primary nav-cta"
              href="/signup"
              onClick={(e) => {
                if (onNavigate) {
                  e.preventDefault();
                  closeAll();
                  onNavigate('/signup');
                }
              }}
            >
              Get Started
            </a>
          </div>
        </nav>

        <button
          type="button"
          className={`nav-toggle${mobileOpen ? ' is-open' : ''}`}
          aria-expanded={mobileOpen}
          aria-controls="primary-nav"
          onClick={() => setMobileOpen((v) => !v)}
        >
          <span className="nav-toggle-bar" />
          <span className="nav-toggle-bar" />
          <span className="sr-only">{mobileOpen ? 'Close menu' : 'Open menu'}</span>
        </button>
      </div>
    </header>
  );
}
