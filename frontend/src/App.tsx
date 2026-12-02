import { useEffect, useState } from "react";
import { api } from "./api";
import { CandidatePage } from "./components/CandidatePage";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { RoleSwitcher } from "./components/RoleSwitcher";
import { SearchPage, type SearchState } from "./components/SearchPage";
import { ShortlistPage } from "./components/ShortlistPage";
import type { Role, ShortlistEntry } from "./types";
import { loadActiveRole, saveActiveRole } from "./utils";

type Tab = "search" | "shortlist";

export default function App() {
  const [tab, setTab] = useState<Tab>("search");
  const [openId, setOpenId] = useState<string | null>(null);
  const [roles, setRoles] = useState<Role[]>([]);
  const [rolesLoaded, setRolesLoaded] = useState(false);
  const [roleId, setRoleId] = useState<number | null>(loadActiveRole);
  const [shortlist, setShortlist] = useState<ShortlistEntry[]>([]);
  const [search, setSearch] = useState<SearchState>({
    query: "",
    topK: 5,
    results: null,
  });
  const [online, setOnline] = useState<boolean | null>(null);

  const activeRole = roles.find((r) => r.id === roleId) ?? null;

  const refreshRoles = async () => {
    const list = await api.roles();
    setRoles(list);
    // Fall back to the first role if the remembered one no longer exists.
    setRoleId((cur) =>
      list.some((r) => r.id === cur) ? cur : (list[0]?.id ?? null),
    );
  };

  useEffect(() => {
    api
      .health()
      .then(() => setOnline(true))
      .catch(() => setOnline(false));

    refreshRoles()
      .catch(() => undefined)
      .finally(() => setRolesLoaded(true));
  }, []);

  useEffect(() => {
    saveActiveRole(roleId);
  }, [roleId]);

  useEffect(() => {
    if (roleId === null) {
      setShortlist([]);
      return;
    }

    let cancelled = false;

    api
      .roleShortlist(roleId)
      .then((list) => {
        if (!cancelled) setShortlist(list);
      })
      .catch(() => {
        if (!cancelled) setShortlist([]);
      });

    return () => {
      cancelled = true;
    };
  }, [roleId]);

  const shortlistedIds = new Set(shortlist.map((e) => e.candidate_id));

  const addToShortlist = async (entries: ShortlistEntry[]) => {
    if (roleId === null) {
      throw new Error("Create a role before shortlisting.");
    }

    await api.shortlist(roleId, entries);

    const [list] = await Promise.all([
      api.roleShortlist(roleId),
      refreshRoles(),
    ]);
    setShortlist(list);
  };

  const createRole = async (name: string) => {
    const role = await api.createRole(name);
    await refreshRoles();
    setRoleId(role.id);
  };

  const selectTab = (next: Tab) => {
    setTab(next);
    setOpenId(null);
  };

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [openId, tab]);

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          Recruit<span>.</span>AI
        </div>
        <nav>
          <button
            className={tab === "search" ? "active" : ""}
            onClick={() => selectTab("search")}
          >
            Search
          </button>
          <button
            className={tab === "shortlist" ? "active" : ""}
            onClick={() => selectTab("shortlist")}
          >
            Shortlist
            {shortlist.length > 0 && <em>{shortlist.length}</em>}
          </button>
        </nav>
        <span className={`status ${online ? "up" : "down"}`}>
          {online === null ? "Connecting" : online ? "Online" : "Offline"}
        </span>
      </header>

      {rolesLoaded && (
        <div className="rolebar">
          <RoleSwitcher
            roles={roles}
            activeId={roleId}
            onSelect={setRoleId}
            onCreate={createRole}
          />
        </div>
      )}

      <main>
        <ErrorBoundary key={`${tab}:${openId ?? ""}`}>
          {openId ? (
            <CandidatePage
              key={openId}
              candidateId={openId}
              roleName={activeRole?.name ?? null}
              isShortlisted={shortlistedIds.has(openId)}
              onBack={() => setOpenId(null)}
              onShortlist={addToShortlist}
            />
          ) : tab === "search" ? (
            <SearchPage
              value={search}
              onChange={setSearch}
              roleName={activeRole?.name ?? null}
              shortlistedIds={shortlistedIds}
              onOpen={setOpenId}
              onShortlist={addToShortlist}
            />
          ) : (
            <ShortlistPage
              entries={shortlist}
              roleName={activeRole?.name ?? null}
              onOpen={setOpenId}
            />
          )}
        </ErrorBoundary>
      </main>
    </div>
  );
}
