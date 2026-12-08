import { useEffect, useRef, useState, type ReactNode } from "react";
import { NavLink, useLocation } from "react-router-dom";
import {
  Activity,
  Bookmark,
  Brain,
  Briefcase,
  Command,
  Compass,
  FlaskConical,
  LogIn,
  LogOut,
  Menu,
  MessageSquare,
  PanelLeftClose,
  PanelLeftOpen,
  SlidersHorizontal,
  User as UserIcon,
  X,
} from "lucide-react";
import { useAuth } from "../hooks/useAuth";
import { CommandPalette } from "../components/CommandPalette";

const NAV_GROUPS = [
  {
    title: "WORKSPACE",
    items: [
      { label: "Discover", to: "/", icon: Compass },
      { label: "Career Assistant", to: "/assistant", icon: MessageSquare },
      { label: "Saved Jobs", to: "/saved", icon: Bookmark },
      { label: "Applications", to: "/applications", icon: Briefcase },
    ],
  },
  {
    title: "PERSONAL",
    items: [
      { label: "My Profile", to: "/profile", icon: UserIcon },
      { label: "Preferences", to: "/preferences", icon: Brain },
    ],
  },
  {
    title: "DEVELOPER",
    items: [
      { label: "Search Playground", to: "/playground", icon: SlidersHorizontal },
      { label: "Evaluation", to: "/evaluation", icon: FlaskConical },
      { label: "System Status", to: "/status", icon: Activity },
    ],
  },
];

export function AppShell({ children }: { children: ReactNode }) {
  const [collapsed, setCollapsed] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const mobileDrawerRef = useRef<HTMLDialogElement>(null);
  const authDialogRef = useRef<HTMLDialogElement>(null);
  const location = useLocation();
  const { user, login, register, switchToDemo, logout } = useAuth();

  const [authMode, setAuthMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [authError, setAuthError] = useState<string | null>(null);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((prev) => !prev);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  useEffect(() => {
    setMobileOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    const d = mobileDrawerRef.current;
    if (!d) return;
    if (mobileOpen && !d.open) d.showModal();
    else if (!mobileOpen && d.open) d.close();
  }, [mobileOpen]);

  useEffect(() => {
    const d = authDialogRef.current;
    if (!d) return;
    if (authModalOpen && !d.open) d.showModal();
    else if (!authModalOpen && d.open) d.close();
  }, [authModalOpen]);

  const handleAuthSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setAuthError(null);
    try {
      if (authMode === "login") {
        await login(email, password);
      } else {
        await register(email, password, fullName);
      }
      setAuthModalOpen(false);
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : "Authentication failed");
    }
  };

  const renderNavContent = (isCompact: boolean) => (
    <div className="flex h-full flex-col justify-between">
      <div>
        <div className="flex h-12 items-center justify-between border-b border-[#E3E6E8] px-3">
          {!isCompact && (
            <div className="flex items-center gap-2">
              <span className="inline-flex h-6 w-6 items-center justify-center rounded-md bg-[#285C48] text-xs font-semibold text-white">
                CM
              </span>
              <span className="text-sm font-semibold tracking-tight text-[#202124]">
                CareerMatch AI
              </span>
            </div>
          )}
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            aria-label={isCompact ? "Expand sidebar" : "Collapse sidebar"}
            className="hidden rounded-md p-1.5 text-[#687078] hover:bg-[#EAECEF] hover:text-[#202124] lg:inline-flex"
          >
            {isCompact ? (
              <PanelLeftOpen className="h-4 w-4" aria-hidden="true" />
            ) : (
              <PanelLeftClose className="h-4 w-4" aria-hidden="true" />
            )}
          </button>
        </div>

        <nav aria-label="Primary" className="space-y-4 px-2 py-3">
          {NAV_GROUPS.map((group) => (
            <div key={group.title}>
              {!isCompact && (
                <div className="px-2 pb-1 text-[11px] font-semibold tracking-wider text-[#687078]">
                  {group.title}
                </div>
              )}
              <ul className="space-y-0.5">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <li key={item.to}>
                      <NavLink
                        to={item.to}
                        end={item.to === "/"}
                        className={({ isActive }) =>
                          `flex items-center gap-2.5 rounded-md px-2.5 py-1.5 text-[13px] font-medium transition-colors ${
                            isActive
                              ? "bg-white text-[#285C48] shadow-[0_1px_2px_rgba(0,0,0,0.04)] ring-1 ring-[#E3E6E8]"
                              : "text-[#495057] hover:bg-[#EAECEF]/70 hover:text-[#202124]"
                          }`
                        }
                      >
                        <Icon className="h-4 w-4 shrink-0" strokeWidth={1.75} aria-hidden="true" />
                        {!isCompact && <span className="truncate">{item.label}</span>}
                      </NavLink>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </nav>
      </div>

      <div className="border-t border-[#E3E6E8] p-2.5">
        {user ? (
          <div className="flex items-center justify-between gap-2 rounded-md px-2 py-1.5">
            {!isCompact && (
              <div className="min-w-0">
                <p className="truncate text-xs font-medium text-[#202124]">{user.full_name}</p>
                <p className="truncate text-[11px] text-[#687078]">
                  {user.is_demo ? "Demo Candidate" : user.email}
                </p>
              </div>
            )}
            <div className="flex items-center gap-1">
              <button
                type="button"
                onClick={() => setAuthModalOpen(true)}
                aria-label="Switch account or sign in"
                className="rounded p-1.5 text-[#687078] hover:bg-[#EAECEF] hover:text-[#202124]"
              >
                <LogIn className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
              {!user.is_demo && (
                <button
                  type="button"
                  onClick={logout}
                  aria-label="Sign out"
                  className="rounded p-1.5 text-[#687078] hover:bg-[#EAECEF] hover:text-[#202124]"
                >
                  <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              )}
            </div>
          </div>
        ) : (
          <button
            type="button"
            onClick={() => setAuthModalOpen(true)}
            className="flex w-full items-center justify-center gap-2 rounded-md border border-[#E3E6E8] bg-white px-2.5 py-1.5 text-xs font-medium text-[#202124] hover:bg-[#F8F9FA]"
          >
            <LogIn className="h-3.5 w-3.5" aria-hidden="true" />
            {!isCompact && <span>Sign in</span>}
          </button>
        )}
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#F8F9FA] text-[#202124]">
      <a href="#main-content" className="visually-hidden rounded bg-[#285C48] px-3 py-1.5 text-xs font-medium text-white">
        Skip to main content
      </a>

      {/* Desktop Sidebar */}
      <aside
        aria-label="Workspace sidebar"
        className={`hidden shrink-0 border-r border-[#E3E6E8] bg-[#F5F6F7] lg:block ${
          collapsed ? "w-14" : "w-[232px]"
        }`}
      >
        <div className="sticky top-0 h-screen overflow-y-auto">
          {renderNavContent(collapsed)}
        </div>
      </aside>

      {/* Mobile Navigation Drawer (<dialog>) */}
      <dialog
        ref={mobileDrawerRef}
        aria-label="Mobile navigation drawer"
        onClose={() => setMobileOpen(false)}
        className="m-0 h-full max-h-none w-64 border-r border-[#E3E6E8] bg-[#F5F6F7] p-0"
      >
        <div className="flex h-12 items-center justify-between border-b border-[#E3E6E8] px-3">
          <span className="text-sm font-semibold text-[#202124]">CareerMatch AI</span>
          <button
            type="button"
            autoFocus
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation menu"
            className="rounded p-1.5 text-[#687078] hover:bg-[#EAECEF]"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
        <div className="h-[calc(100%-3rem)] overflow-y-auto">{renderNavContent(false)}</div>
      </dialog>

      {/* Main Shell */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-12 items-center justify-between border-b border-[#E3E6E8] bg-white/95 px-4 backdrop-blur-sm">
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
              aria-expanded={mobileOpen}
              className="rounded-md p-1.5 text-[#687078] hover:bg-[#F5F6F7] lg:hidden"
            >
              <Menu className="h-4 w-4" aria-hidden="true" />
            </button>
            <span className="text-xs font-medium text-[#687078]">
              {NAV_GROUPS.flatMap((g) => g.items).find((i) => i.to === location.pathname)?.label ??
                "CareerMatch AI"}
            </span>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setPaletteOpen(true)}
              className="flex items-center gap-2 rounded-md border border-[#E3E6E8] bg-[#F8F9FA] px-2.5 py-1 text-xs text-[#687078] hover:border-[#CFD4D8] hover:text-[#202124]"
            >
              <Command className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="hidden sm:inline">Quick jump</span>
              <kbd className="rounded border border-[#E3E6E8] bg-white px-1 py-0.5 font-mono text-[10px] text-[#687078]">
                Ctrl+K
              </kbd>
            </button>
          </div>
        </header>

        <main id="main-content" tabIndex={-1} className="flex-1">
          {children}
        </main>
      </div>

      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} />

      {/* Account / Demo Switch Modal */}
      <dialog
        ref={authDialogRef}
        {...({ closedby: "any" } as Record<string, string>)}
        aria-labelledby="auth-dialog-title"
        onClose={() => setAuthModalOpen(false)}
        className="m-auto w-[min(420px,92vw)] rounded-lg border border-[#E3E6E8] bg-white p-5 text-[#202124] shadow-lg"
      >
        <div className="mb-4 flex items-center justify-between">
          <h1 id="auth-dialog-title" className="text-base font-semibold text-[#202124]">
            {authMode === "login" ? "Sign in to CareerMatch AI" : "Create Candidate Account"}
          </h1>
          <button
            type="button"
            onClick={() => setAuthModalOpen(false)}
            aria-label="Close sign in dialog"
            className="rounded p-1 text-[#687078] hover:bg-[#F5F6F7]"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <form onSubmit={handleAuthSubmit} className="space-y-3">
          {authMode === "register" && (
            <div>
              <label htmlFor="auth-name" className="mb-1 block text-xs font-medium text-[#202124]">
                Full name
              </label>
              <input
                id="auth-name"
                type="text"
                required
                autoComplete="name"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                className="w-full rounded-md border border-[#E3E6E8] px-3 py-2 text-sm"
              />
            </div>
          )}
          <div>
            <label htmlFor="auth-email" className="mb-1 block text-xs font-medium text-[#202124]">
              Email
            </label>
            <input
              id="auth-email"
              type="email"
              required
              autoComplete="username"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-md border border-[#E3E6E8] px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label htmlFor="auth-password" className="mb-1 block text-xs font-medium text-[#202124]">
              Password
            </label>
            <input
              id="auth-password"
              type="password"
              required
              minLength={8}
              autoComplete={authMode === "login" ? "current-password" : "new-password"}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-md border border-[#E3E6E8] px-3 py-2 text-sm"
            />
          </div>

          {authError && (
            <p role="alert" className="rounded bg-red-50 px-2.5 py-1.5 text-xs text-red-700">
              {authError}
            </p>
          )}

          <button
            type="submit"
            className="w-full rounded-md bg-[#285C48] px-3 py-2 text-sm font-medium text-white hover:bg-[#204A3B]"
          >
            {authMode === "login" ? "Sign in" : "Create account"}
          </button>
        </form>

        <div className="mt-4 flex items-center justify-between border-t border-[#E3E6E8] pt-3 text-xs">
          <button
            type="button"
            onClick={() => {
              setAuthMode((m) => (m === "login" ? "register" : "login"));
              setAuthError(null);
            }}
            className="font-medium text-[#285C48] hover:underline"
          >
            {authMode === "login" ? "Create new account" : "Back to sign in"}
          </button>
          <button
            type="button"
            onClick={async () => {
              await switchToDemo();
              setAuthModalOpen(false);
            }}
            className="text-[#687078] hover:text-[#202124] hover:underline"
          >
            Use Demo Candidate
          </button>
        </div>
      </dialog>
    </div>
  );
}
