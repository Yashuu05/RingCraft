import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import type { CSSProperties, KeyboardEvent as ReactKeyboardEvent, ReactNode } from 'react';
import BrandLogo from '../BrandLogo';
import { apiRequest, CLOUD_API_BASE_URL, LOCAL_API_BASE_URL } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
import { useTheme } from '../../context/ThemeContext';
import { Badge, Tabs, useToast } from '../../design-system';
import {
  BellIcon,
  ChevronDownIcon,
  ChevronRightIcon,
  CloseIcon,
  GlobeIcon,
  HomeIcon,
  LayersIcon,
  LogOutIcon,
  MoonIcon,
  PackageFileIcon,
  SearchIcon,
  SidebarToggleIcon,
  SlidersIcon,
  SunIcon,
} from '../Icons';

export type ShellScope = 'all' | 'local' | 'cloud';

export interface BreadcrumbItem {
  label: string;
  href?: string;
}

interface CloudWorkflowSummary {
  workflow_id: string;
  name: string;
  category: string;
}

interface LocalProfileSummary {
  id: string;
  display_name: string;
}

interface SearchResource {
  id: string;
  title: string;
  category: string;
  href: string;
}

const RECENT_SEARCH_KEY = 'ringcraft-recent-searches';

const NAV_ITEMS = [
  { path: '/workspace', label: 'Workspace', icon: HomeIcon, scope: 'all' as const },
  { path: '/agents', label: 'Agent Console', icon: LayersIcon, scope: 'local' as const },
  { path: '/workflows', label: 'Workflows', icon: LayersIcon, scope: 'all' as const },
  { path: '/packages', label: 'Packages (.ringflow)', icon: PackageFileIcon, scope: 'local' as const },
  { path: '/gallery', label: 'Cloud Gallery', icon: GlobeIcon, scope: 'cloud' as const },
  { path: '/settings', label: 'Preferences', icon: SlidersIcon, scope: 'all' as const },
];

function readRecentSearches(): string[] {
  try {
    const raw = sessionStorage.getItem(RECENT_SEARCH_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.filter((x) => typeof x === 'string').slice(0, 4) : [];
  } catch {
    return [];
  }
}

interface AppShellProps {
  currentPath: string;
  breadcrumbs: BreadcrumbItem[];
  onNavigate: (to: string) => void;
  children: ReactNode;
}

export default function AppShell({
  currentPath,
  breadcrumbs,
  onNavigate,
  children,
}: AppShellProps) {
  const {
    firebaseUser,
    profile,
    capabilities,
    localApiToken,
    logout,
  } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const { notify } = useToast();

  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [scope, setScope] = useState<ShellScope>('all');

  // Global expandable search over actual supported resources
  const [searchOpen, setSearchOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [activeIdx, setActiveIdx] = useState(0);
  const [recentSearches, setRecentSearches] = useState<string[]>(readRecentSearches);
  const [searchLoading, setSearchLoading] = useState(false);
  const [searchError, setSearchError] = useState<string | null>(null);
  const [remoteResources, setRemoteResources] = useState<SearchResource[]>([]);
  const searchWrapRef = useRef<HTMLDivElement>(null);
  const searchInputRef = useRef<HTMLInputElement>(null);
  const searchBtnRef = useRef<HTMLButtonElement>(null);

  // Origin-aware notch menus (status alerts + user profile)
  const [activeNotch, setActiveNotch] = useState<'status' | 'profile' | null>(null);
  const [notchPos, setNotchPos] = useState<{ top: number; left: number; originX: number }>({
    top: 64,
    left: 16,
    originX: 120,
  });
  const statusBtnRef = useRef<HTMLButtonElement>(null);
  const profileBtnRef = useRef<HTMLButtonElement>(null);
  const notchPanelRef = useRef<HTMLDivElement>(null);

  // Query real backend resources when search is open (debounced, cancellable)
  useEffect(() => {
    if (!searchOpen) return;

    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      setSearchLoading(true);
      setSearchError(null);
      const collected: SearchResource[] = [];

      try {
        if (firebaseUser && capabilities?.capabilities?.cloud_workflow_library === 'available') {
          const token = await firebaseUser.getIdToken();
          const [mine, pub] = await Promise.allSettled([
            apiRequest<CloudWorkflowSummary[]>('/cloud/workflows?limit=25', {
              bearerToken: token,
              baseUrl: CLOUD_API_BASE_URL,
              signal: controller.signal,
            }),
            apiRequest<CloudWorkflowSummary[]>('/cloud/discover?limit=25', {
              bearerToken: token,
              baseUrl: CLOUD_API_BASE_URL,
              signal: controller.signal,
            }),
          ]);
          if (mine.status === 'fulfilled') {
            for (const wf of mine.value) {
              collected.push({
                id: `mine-${wf.workflow_id}`,
                title: wf.name,
                category: `My Cloud · ${wf.category}`,
                href: '/gallery',
              });
            }
          }
          if (pub.status === 'fulfilled') {
            for (const wf of pub.value) {
              collected.push({
                id: `pub-${wf.workflow_id}`,
                title: wf.name,
                category: `Discover · ${wf.category}`,
                href: '/gallery',
              });
            }
          }
        }

        if (localApiToken && capabilities?.app_mode !== 'CLOUD') {
          const profiles = await apiRequest<LocalProfileSummary[]>('/profiles?limit=20', {
            localToken: localApiToken,
            baseUrl: LOCAL_API_BASE_URL,
            signal: controller.signal,
          }).catch(() => []);
          for (const p of profiles) {
            collected.push({
              id: `prof-${p.id}`,
              title: p.display_name,
              category: 'Local Profile',
              href: '/workflows',
            });
          }
        }

        if (!controller.signal.aborted) {
          setRemoteResources(collected);
        }
      } catch (err) {
        if (!controller.signal.aborted) {
          setSearchError(err instanceof Error ? err.message : 'Backend search failed.');
        }
      } finally {
        if (!controller.signal.aborted) setSearchLoading(false);
      }
    }, 180);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [searchOpen, query, firebaseUser, capabilities, localApiToken]);

  const positionNotch = useCallback((kind: 'status' | 'profile') => {
    const trig = kind === 'status' ? statusBtnRef.current : profileBtnRef.current;
    if (!trig) return;
    const rect = trig.getBoundingClientRect();
    const panelWidth = Math.min(window.innerWidth - 24, 296);
    let left = rect.right - panelWidth;
    if (left < 12) left = 12;
    const originX = Math.max(20, Math.min(panelWidth - 20, rect.left + rect.width / 2 - left));
    setNotchPos({
      top: Math.round(rect.bottom + 8),
      left: Math.round(left),
      originX: Math.round(originX),
    });
  }, []);

  useLayoutEffect(() => {
    if (activeNotch) positionNotch(activeNotch);
  }, [activeNotch, positionNotch]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        setSearchOpen(false);
        setActiveNotch(null);
        setMobileOpen(false);
      }
    };
    const onPointer = (e: PointerEvent) => {
      const target = e.target as Node;
      if (searchWrapRef.current && !searchWrapRef.current.contains(target)) {
        setSearchOpen(false);
      }
      if (
        notchPanelRef.current &&
        !notchPanelRef.current.contains(target) &&
        !statusBtnRef.current?.contains(target) &&
        !profileBtnRef.current?.contains(target)
      ) {
        setActiveNotch(null);
      }
    };
    const onResize = () => {
      if (activeNotch) positionNotch(activeNotch);
    };
    window.addEventListener('keydown', onKey);
    window.addEventListener('resize', onResize);
    document.addEventListener('pointerdown', onPointer);
    return () => {
      window.removeEventListener('keydown', onKey);
      window.removeEventListener('resize', onResize);
      document.removeEventListener('pointerdown', onPointer);
    };
  }, [activeNotch, positionNotch]);

  useEffect(() => {
    if (searchOpen) {
      const id = requestAnimationFrame(() => searchInputRef.current?.focus());
      return () => cancelAnimationFrame(id);
    }
  }, [searchOpen]);

  const searchableResources = useMemo<SearchResource[]>(() => {
    const base: SearchResource[] = NAV_ITEMS.map((item) => ({
      id: `route-${item.path}`,
      title: item.label,
      category: 'Section',
      href: item.path,
    }));
    return [...base, ...remoteResources];
  }, [remoteResources]);

  const searchResults = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return searchableResources.slice(0, 6);
    return searchableResources.filter(
      (r) =>
        r.title.toLowerCase().includes(q) || r.category.toLowerCase().includes(q),
    );
  }, [query, searchableResources]);

  useEffect(() => {
    setActiveIdx(0);
  }, [query, searchOpen]);

  const filteredNavItems = useMemo(
    () =>
      NAV_ITEMS.filter((item) => scope === 'all' || item.scope === 'all' || item.scope === scope),
    [scope],
  );

  const statusNotices = useMemo(() => {
    const list: string[] = [];
    const emailVerified = Boolean(firebaseUser?.emailVerified || profile?.email_verified);
    if (!emailVerified) {
      list.push('Email verification is pending for your Firebase account.');
    }
    if (capabilities?.app_mode === 'LOCAL' && !localApiToken) {
      list.push('Local API token is not set in session memory for local runs.');
    }
    if (capabilities?.capabilities?.rings_integration === 'blocked') {
      list.push('Official Rings runtime is blocked; using internal .ringflow format.');
    }
    return list;
  }, [firebaseUser, profile, capabilities, localApiToken]);

  const displayName = profile?.display_name || firebaseUser?.displayName || 'User';
  const email = profile?.email || firebaseUser?.email || '';
  const initials =
    displayName
      .split(/\s+/)
      .slice(0, 2)
      .map((part) => part[0]?.toUpperCase() || '')
      .join('') || 'U';

  const saveRecentSearch = (term: string) => {
    const cleaned = term.trim();
    if (!cleaned) return;
    const next = [cleaned, ...recentSearches.filter((x) => x !== cleaned)].slice(0, 4);
    setRecentSearches(next);
    try {
      sessionStorage.setItem(RECENT_SEARCH_KEY, JSON.stringify(next));
    } catch {
      // Ignore storage errors
    }
  };

  const handleNav = (to: string, searchTerm?: string) => {
    if (searchTerm) saveRecentSearch(searchTerm);
    setMobileOpen(false);
    setSearchOpen(false);
    setActiveNotch(null);
    onNavigate(to);
  };

  const handleSearchKeyDown = (e: ReactKeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Escape') {
      e.preventDefault();
      setSearchOpen(false);
      searchBtnRef.current?.focus();
      return;
    }
    if (e.key === 'ArrowDown' && searchResults.length > 0) {
      e.preventDefault();
      setActiveIdx((i) => (i + 1) % searchResults.length);
      return;
    }
    if (e.key === 'ArrowUp' && searchResults.length > 0) {
      e.preventDefault();
      setActiveIdx((i) => (i - 1 + searchResults.length) % searchResults.length);
      return;
    }
    if (e.key === 'Enter' && searchResults[activeIdx]) {
      e.preventDefault();
      handleNav(searchResults[activeIdx].href, query || searchResults[activeIdx].title);
    }
  };

  const handleSignOut = async () => {
    setActiveNotch(null);
    await logout();
    notify({ title: 'Signed out', tone: 'info' });
    onNavigate('/');
  };

  return (
    <div className={`app-shell${collapsed ? ' is-collapsed' : ''}`}>
      <div
        className={`app-mobile-backdrop${mobileOpen ? ' is-open' : ''}`}
        onClick={() => setMobileOpen(false)}
        aria-hidden="true"
      />

      <aside
        id="app-sidebar"
        className={`app-sidebar${mobileOpen ? ' is-mobile-open' : ''}`}
        aria-label="Workspace navigation"
      >
        <div>
          <div className="app-sidebar-top">
            <a
              href="/workspace"
              className="app-brand"
              onClick={(e) => {
                e.preventDefault();
                handleNav('/workspace');
              }}
            >
              <BrandLogo
                variant="lockup"
                markSize={34}
                wordWidth={106}
                wordHeight={23}
                hideWordmark={collapsed}
              />
            </a>
            <button
              type="button"
              className="app-collapse-btn"
              aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
              aria-expanded={!collapsed}
              onClick={() => setCollapsed((v) => !v)}
            >
              <SidebarToggleIcon />
            </button>
          </div>

          <nav className="app-nav" aria-label="Primary sections">
            {filteredNavItems.map((item) => {
              const Icon = item.icon;
              const isActive = currentPath === item.path;
              return (
                <a
                  key={item.path}
                  href={item.path}
                  title={collapsed ? item.label : undefined}
                  aria-current={isActive ? 'page' : undefined}
                  className={`app-nav-link${isActive ? ' is-active' : ''}`}
                  onClick={(e) => {
                    e.preventDefault();
                    handleNav(item.path);
                  }}
                >
                  <Icon />
                  <span className="app-nav-label">{item.label}</span>
                </a>
              );
            })}
          </nav>
        </div>

        <div className="app-sidebar-foot">
          <Badge tone="cobalt" dot>
            {collapsed
              ? capabilities?.app_mode?.[0] ?? 'C'
              : `${capabilities?.app_mode ?? 'CLOUD'} mode`}
          </Badge>
        </div>
      </aside>

      <div className="app-main-col">
        <header className="app-topbar">
          <div className="app-topbar-left">
            <button
              type="button"
              className="app-mobile-btn"
              aria-label={mobileOpen ? 'Close navigation menu' : 'Open navigation menu'}
              aria-expanded={mobileOpen}
              aria-controls="app-sidebar"
              onClick={() => setMobileOpen((v) => !v)}
            >
              <span className="nav-toggle-bar" />
              <span className="nav-toggle-bar" />
            </button>

            <nav className="app-breadcrumbs" aria-label="Breadcrumb">
              {breadcrumbs.map((crumb, idx) => {
                const isLast = idx === breadcrumbs.length - 1;
                return (
                  <span
                    key={crumb.label}
                    style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem' }}
                  >
                    {idx > 0 && <ChevronRightIcon />}
                    {isLast || !crumb.href ? (
                      <span className={isLast ? 'is-current' : undefined}>{crumb.label}</span>
                    ) : (
                      <a
                        href={crumb.href}
                        onClick={(e) => {
                          e.preventDefault();
                          handleNav(crumb.href!);
                        }}
                      >
                        {crumb.label}
                      </a>
                    )}
                  </span>
                );
              })}
            </nav>
          </div>

          <div className="app-topbar-right">
            <div className="app-scope-tabs">
              <Tabs
                ariaLabel="Filter navigation scope"
                value={scope}
                onChange={setScope}
                items={[
                  { id: 'all', label: 'All' },
                  { id: 'local', label: 'Local' },
                  { id: 'cloud', label: 'Cloud' },
                ]}
              />
            </div>

            <div
              ref={searchWrapRef}
              className={`app-search${searchOpen ? ' is-open' : ''}`}
            >
              <button
                ref={searchBtnRef}
                type="button"
                className="app-icon-btn"
                aria-expanded={searchOpen}
                aria-controls="shell-search-panel"
                aria-label={searchOpen ? 'Close search' : 'Search supported resources'}
                onClick={() => {
                  setActiveNotch(null);
                  setSearchOpen((v) => !v);
                }}
              >
                {searchOpen ? <CloseIcon /> : <SearchIcon />}
              </button>

              <div id="shell-search-panel" className="search-expand">
                <label htmlFor="shell-search-input" className="sr-only">
                  Search supported RingCraft resources
                </label>
                <input
                  ref={searchInputRef}
                  id="shell-search-input"
                  type="search"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  onKeyDown={handleSearchKeyDown}
                  placeholder="Search sections, workflows, profiles…"
                  tabIndex={searchOpen ? 0 : -1}
                />
                {searchOpen && (
                  <ul className="search-results" role="listbox" aria-label="Matching resources">
                    {!query.trim() && recentSearches.length > 0 && (
                      <>
                        <li className="app-search-label" aria-hidden="true">
                          Recent searches
                        </li>
                        {recentSearches.map((term) => (
                          <li key={`recent-${term}`}>
                            <button type="button" onClick={() => setQuery(term)}>
                              <span>{term}</span>
                              <span className="search-cat">Recent</span>
                            </button>
                          </li>
                        ))}
                      </>
                    )}

                    <li className="app-search-label" aria-hidden="true">
                      {query.trim() ? 'Results' : 'Supported resources'}
                    </li>

                    {searchLoading && (
                      <li className="app-search-status">Querying backend resources…</li>
                    )}
                    {searchError && (
                      <li className="app-search-status">{searchError}</li>
                    )}
                    {!searchLoading && searchResults.length > 0 ? (
                      searchResults.map((res, idx) => (
                        <li key={res.id} role="option" aria-selected={idx === activeIdx}>
                          <a
                            href={res.href}
                            className={idx === activeIdx ? 'is-highlighted' : undefined}
                            onClick={(e) => {
                              e.preventDefault();
                              handleNav(res.href, query || res.title);
                            }}
                          >
                            <span>{res.title}</span>
                            <span className="search-cat">{res.category}</span>
                          </a>
                        </li>
                      ))
                    ) : (
                      !searchLoading && (
                        <li className="search-empty">No matching resources found.</li>
                      )
                    )}
                  </ul>
                )}
              </div>
            </div>

            <button
              type="button"
              className="app-icon-btn"
              aria-label={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
              onClick={(e) => toggleTheme(e.currentTarget)}
            >
              {theme === 'dark' ? <SunIcon /> : <MoonIcon />}
            </button>

            <div className="app-popover-wrap">
              <button
                ref={statusBtnRef}
                type="button"
                className="app-icon-btn"
                aria-label="Session and capability status"
                aria-expanded={activeNotch === 'status'}
                aria-haspopup="dialog"
                onClick={() => {
                  setSearchOpen(false);
                  setActiveNotch((prev) => (prev === 'status' ? null : 'status'));
                }}
              >
                <BellIcon />
                {statusNotices.length > 0 && (
                  <span className="app-dot-badge" aria-hidden="true" />
                )}
              </button>
            </div>

            <div className="app-popover-wrap">
              <button
                ref={profileBtnRef}
                type="button"
                className="app-avatar-btn"
                aria-expanded={activeNotch === 'profile'}
                aria-haspopup="menu"
                onClick={() => {
                  setSearchOpen(false);
                  setActiveNotch((prev) => (prev === 'profile' ? null : 'profile'));
                }}
              >
                <span className="app-avatar-circle" aria-hidden="true">
                  {initials}
                </span>
                <span className="app-avatar-name">{displayName}</span>
                <ChevronDownIcon />
              </button>
            </div>
          </div>
        </header>

        {activeNotch && (
          <div
            ref={notchPanelRef}
            className="app-notch-panel"
            role={activeNotch === 'profile' ? 'menu' : 'dialog'}
            aria-label={activeNotch === 'profile' ? 'User profile menu' : 'Session status'}
            style={
              {
                top: `${notchPos.top}px`,
                left: `${notchPos.left}px`,
                '--menu-origin-x': `${notchPos.originX}px`,
              } as CSSProperties
            }
          >
            {activeNotch === 'status' ? (
              <div>
                <div className="app-notch-head">
                  <strong>Environment Status</strong>
                  <span>
                    Mode: {capabilities?.app_mode ?? 'CLOUD'} · API v
                    {capabilities?.api_version ?? '1'}
                  </span>
                </div>
                {statusNotices.length > 0 ? (
                  <ul className="app-status-list">
                    {statusNotices.map((msg) => (
                      <li key={msg} className="app-status-item">
                        {msg}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="ds-text--muted">All active session checks look good.</p>
                )}
              </div>
            ) : (
              <div>
                <div className="app-notch-head">
                  <strong>{displayName}</strong>
                  <span>{email || 'Authenticated user'}</span>
                </div>
                <button
                  type="button"
                  role="menuitem"
                  className="ds-dropdown-item"
                  onClick={() => handleNav('/settings')}
                >
                  <span>Preferences & Session</span>
                  <SlidersIcon />
                </button>
                <button
                  type="button"
                  role="menuitem"
                  className="ds-dropdown-item"
                  onClick={handleSignOut}
                >
                  <span>Sign out</span>
                  <LogOutIcon />
                </button>
              </div>
            )}
          </div>
        )}

        <main id="main" className="app-content">
          {children}
        </main>
      </div>
    </div>
  );
}
