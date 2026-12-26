import { useQueryClient } from "@tanstack/react-query";
import { Activity, FolderGit2, GitPullRequest, LayoutDashboard, LogOut, Menu, Moon, Settings, Sun, X,ShieldCheck } from "lucide-react";
import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { api } from "@/api/client";
import { useMe } from "@/api/hooks";
import { useTheme } from "@/lib/theme";
import { cn } from "@/lib/utils";
import { Button } from "./ui/button";

const NAV = [
  { to: "/", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/analysis", label: "Analysis", icon: Activity },
  { to: "/pull-requests", label: "Pull requests", icon: GitPullRequest },
  { to: "/repositories", label: "Repositories", icon: FolderGit2 },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function Logo() {
  return (
    <div className="flex items-center gap-2 font-semibold tracking-tight">
      <img src="/favicon.svg" alt="" className="size-6" />
      PR Sentinel
    </div>
  );
}

function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const { theme, toggle } = useTheme();
  const { data: me } = useMe();
  const client = useQueryClient();
  const navigate = useNavigate();

  async function signOut() {
    try {
      await api("/auth/logout", { method: "POST" });
    } finally {
      client.clear();
      navigate("/login");
    }
  }

  return (
    <div className="flex h-full flex-col">
      <div className="px-4 py-4"><Logo /></div>
      <nav aria-label="Main" className="flex-1 space-y-0.5 px-2">
        {NAV.map(({ to, label, icon: Icon, end }) => (
          <NavLink key={to} to={to} end={end} onClick={onNavigate}
            className={({ isActive }) => cn(
              "flex items-center gap-2.5 rounded-md px-2.5 py-1.5 text-sm text-muted hover:bg-subtle hover:text-fg",
              isActive && "bg-subtle font-medium text-fg")}>
            <Icon className="size-4" aria-hidden />{label}
          </NavLink>
        ))}
        {me?.is_admin && <NavLink to="/admin" onClick={onNavigate} className={({isActive}) => cn("flex items-center gap-2.5 rounded-md px-2.5 py-1.5 text-sm text-muted hover:bg-subtle hover:text-fg", isActive && "bg-subtle font-medium text-fg")}><ShieldCheck className="size-4" aria-hidden />Admin analytics</NavLink>}
      </nav>
      <div className="border-t border-line p-3">
        <div className="flex items-center gap-2">
          {me?.avatar_url
            ? <img src={me.avatar_url} alt="" className="size-7 rounded-full" />
            : <div className="size-7 rounded-full bg-subtle" aria-hidden />}
          <div className="min-w-0 flex-1 truncate text-sm">{me?.login}</div>
          <Button variant="ghost" size="icon" onClick={toggle} aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}>
            {theme === "dark" ? <Sun className="size-4" /> : <Moon className="size-4" />}
          </Button>
          <Button variant="ghost" size="icon" onClick={signOut} aria-label="Sign out"><LogOut className="size-4" /></Button>
        </div>
      </div>
    </div>
  );
}

export function AppShell() {
  const [open, setOpen] = useState(false);
  return (
    <div className="min-h-screen md:grid md:grid-cols-[14rem_1fr]">
      <aside className="sticky top-0 hidden h-screen border-r border-line bg-panel md:block"><Sidebar /></aside>

      <header className="flex items-center justify-between border-b border-line bg-panel px-4 py-3 md:hidden">
        <Logo />
        <Button variant="ghost" size="icon" aria-label="Open menu" onClick={() => setOpen(true)}><Menu className="size-5" /></Button>
      </header>
      {open && (
        <div className="fixed inset-0 z-40 md:hidden" role="dialog" aria-modal="true" aria-label="Menu">
          <button className="absolute inset-0 bg-black/40" aria-label="Close menu" onClick={() => setOpen(false)} />
          <div className="absolute inset-y-0 left-0 w-64 bg-panel shadow-xl">
            <Button variant="ghost" size="icon" className="absolute right-2 top-3" aria-label="Close menu" onClick={() => setOpen(false)}>
              <X className="size-4" />
            </Button>
            <Sidebar onNavigate={() => setOpen(false)} />
          </div>
        </div>
      )}

      <main className="min-w-0 px-4 py-6 md:px-8 md:py-8">
        <div className="mx-auto max-w-6xl"><Outlet /></div>
      </main>
    </div>
  );
}
