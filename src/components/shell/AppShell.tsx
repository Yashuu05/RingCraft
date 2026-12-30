import {
  useCallback,
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import type { CSSProperties, ReactNode } from 'react';
import mark from '../../assets/ringcraft-mark.png';
import wordmark from '../../assets/ringcraft-wordmark.png';
import { apiRequest, CLOUD_API_BASE_URL } from '../../api/client';
import { useAuth } from '../../context/AuthContext';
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
  PackageFileIcon,
  SearchIcon,
  SidebarToggleIcon,
  SlidersIcon,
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

interface SearchResource {
  id: string;
  title: string;
  category: string;
  href: string;
}

const NAV_ITEMS = [
  { path: '/workspace', label: 'Workspace', icon: HomeIcon, scope: 'all' as const },
  { path: '/agents', label: 'Agent Console', icon: LayersIcon, scope: 'local' as const },
  { path: '/workflows', label: 'Workflows', icon: LayersIcon, scope: 'all' as const },
  { path: '/packages', label: 'Packages (.ringflow)', icon: PackageFileIcon, scope: 'local' as const },
  { path: '/gallery', label: 'Cloud Gallery', icon: GlobeIcon, scope: 'cloud' as const },
  { path: '/settings', label: 'Preferences', icon: SlidersIcon, scope: 'all' as const },
];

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
  const { notify } = useToast();

  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [scope, setScope] = useState<ShellScope>('all');

  // Global expandable search over actual supported resources
  const [searchOpen, setSearchOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [cloudWorkflows, setCloudWorkflows] = useState<CloudWorkflowSummary[]>([]);
  const searchWrapRef = useRef<HTMLDivElement>(null);
  const searchInputRef = useRef<HTMLInputElement>(null);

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

  // Fetch user's real cloud workflows for global search when authenticated & cloud-ready
  useEffect(() => {
    let active = true;
    if (!firebaseUser || capabilities?.capabilities?.cloud_workflow_library !== 'available') {
      setCloudWorkflows([]);
      return;
    }
    firebaseUser
      .getIdToken()
      .then((token) =>
        apiRequest<CloudWorkflowSummary[]>('/cloud/workflows?limit=25', {
          bearerToken: token,
          baseUrl: CLOUD_API_BASE_URL,
        }),
      )
      .then((items) => {
        if (active) setCloudWorkflows(items);
      })
      .catch(() => {
        if (active) setCloudWorkflows([]);
      });
    return () => {
      active = false;
    };
  }, [firebaseUser, capabilities]);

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

  // Real supported resources only
  const searchableResources = useMemo<SearchResource[]>(() => {
    const base: SearchResource[] = NAV_ITEMS.map((item) => ({
      id: `route-${item.path}`,
      title: item.label,
      category: 'Section',
      href: item.path,
    }));
    const workflows: SearchResource[] = cloudWorkflows.map((wf) => ({
      id: `wf-${wf.workflow_id}`,
      title: wf.name,
      category: `Cloud · ${wf.category}`,
      href: '/workflows',
    }));
    return [...base, ...workflows];
  }, [cloudWorkflows]);

  const searchResults = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return searchableResources.slice(0, 6);
    return searchableResources.filter(
      (r) =>
        r.title.toLowerCase().includes(q) || r.category.toLowerCase().includes(q),
    );
  }, [query, searchableResources]);

  const filteredNavItems = useMemo(
    () =>
      NAV_ITEMS.filter((item) => scope === 'all' || item.scope === 'all' || item.scope === scope),
    [scope],
  );

  // Real system & session status notices (never fabricated notifications)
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
  const initials = displayName
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() || '')
    .join('') || 'U';

  const handleNav = (to: string) => {
    setMobileOpen(false);
    setSearchOpen(false);
    setActiveNotch(null);
    onNavigate(to);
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
              <img className="logo-blend brand-mark" src={mark} alt="" width={34} height={34} />
              <img
                className="logo-blend brand-word app-brand-word"
                src={wordmark}
                alt="RingCraft"
                width={106}
                height={23}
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
                  placeholder="Search sections or cloud workflows…"
                  tabIndex={searchOpen ? 0 : -1}
                />
                {searchOpen && (
                  <ul className="search-results" role="listbox" aria-label="Matching resources">
                    {searchResults.length > 0 ? (
                      searchResults.map((res) => (
                        <li key={res.id} role="option" aria-selected={false}>
                          <a
                            href={res.href}
                            onClick={(e) => {
                              e.preventDefault();
                              handleNav(res.href);
                            }}
                          >
                            <span>{res.title}</span>
                            <span className="search-cat">{res.category}</span>
                          </a>
                        </li>
                      ))
                    ) : (
                      <li className="search-empty">No matching resources found.</li>
                    )}
                  </ul>
                )}
              </div>
            </div>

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
