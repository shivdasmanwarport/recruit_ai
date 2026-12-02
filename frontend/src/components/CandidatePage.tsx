import { useEffect, useState, type ReactNode } from "react";
import { api } from "../api";
import type { CandidateWorkspace, Profile, ShortlistEntry } from "../types";
import { displayName, errorMessage, formatItem, initials, toEntry } from "../utils";
import { EmailPanel } from "./EmailPanel";
import { QAPanel } from "./QAPanel";

interface Props {
  candidateId: string;
  roleName: string | null;
  isShortlisted: boolean;
  onBack: () => void;
  onShortlist: (entries: ShortlistEntry[]) => Promise<void>;
}

type AssistantTab = "chat" | "research" | "email";

export function CandidatePage({
  candidateId,
  roleName,
  isShortlisted,
  onBack,
  onShortlist,
}: Props) {
  const [data, setData] = useState<CandidateWorkspace | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [tab, setTab] = useState<AssistantTab>("chat");

  useEffect(() => {
    let cancelled = false;
    setLoadError(null);

    api
      .candidate(candidateId)
      .then((res) => {
        if (!cancelled) setData(res);
      })
      .catch((err) => {
        if (!cancelled) setLoadError(errorMessage(err));
      });

    return () => {
      cancelled = true;
    };
  }, [candidateId, attempt]);

  const shortlist = async () => {
    if (!data) return;
    setSaveError(null);
    try {
      await onShortlist([
        { candidate_id: data.candidate_id, file_name: data.file_name },
      ]);
    } catch (err) {
      setSaveError(errorMessage(err));
    }
  };

  return (
    <section className="candidate">
      <div className="toolbar">
        <button className="ghost" onClick={onBack}>
          ← Back
        </button>
        <button
          className={isShortlisted ? "" : "primary"}
          disabled={!data || isShortlisted || !roleName}
          title={roleName ? undefined : "Create a role first"}
          onClick={shortlist}
        >
          {isShortlisted
            ? `Shortlisted for ${roleName}`
            : roleName
              ? `Shortlist for ${roleName}`
              : "Create a role to shortlist"}
        </button>
      </div>

      {saveError && <p className="error">{saveError}</p>}

      {loadError && (
        <div className="notice">
          <h3>Could not open this profile</h3>
          <p>{loadError}</p>
          <button onClick={() => setAttempt((n) => n + 1)}>Try again</button>
        </div>
      )}

      {!data && !loadError && <ProfileSkeleton />}

      {data && (
        <div className="candidate-layout">
          <ProfileView data={data} />

          <aside className="side-panel">
            <div className="tabs" role="tablist">
              <button
                role="tab"
                aria-selected={tab === "chat"}
                className={tab === "chat" ? "active" : ""}
                onClick={() => setTab("chat")}
              >
                Chat
              </button>
              <button
                role="tab"
                aria-selected={tab === "research"}
                className={tab === "research" ? "active" : ""}
                onClick={() => setTab("research")}
              >
                Research
              </button>
              <button
                role="tab"
                aria-selected={tab === "email"}
                className={tab === "email" ? "active" : ""}
                onClick={() => setTab("email")}
              >
                Email
              </button>
            </div>

            {/* Both stay mounted so each keeps its scroll and unsent input. */}
            <div hidden={tab !== "chat"}>
              <QAPanel
                hint="Answers use only the candidate profile."
                placeholder="Ask about this candidate"
                ask={(q) =>
                  api.chat(candidateId, q, roleName).then((r) => ({
                    text: r.answer,
                    email: r.email_draft,
                  }))
                }
                loadHistory={() =>
                  api.history(candidateId, "chat").then((r) => r.messages)
                }
                onSendEmail={(email) => api.sendEmail(candidateId, email)}
              />
            </div>
            <div hidden={tab !== "research"}>
              <QAPanel
                hint="Looks up public GitHub, LeetCode and LinkedIn data."
                placeholder="e.g. Compare his LinkedIn with the resume"
                ask={(q) =>
                  api.research(candidateId, q).then((r) => ({ text: r.answer }))
                }
                loadHistory={() =>
                  api.history(candidateId, "research").then((r) => r.messages)
                }
              />
            </div>
            <div hidden={tab !== "email"}>
              <EmailPanel
                candidateId={candidateId}
                candidateEmail={data.profile.email ?? ""}
                roleName={roleName}
              />
            </div>
          </aside>
        </div>
      )}
    </section>
  );
}

const isHttp = (url: string) => /^https?:\/\//i.test(url);

function ProfileView({ data }: { data: CandidateWorkspace }) {
  const p: Profile = data.profile;
  const name = formatItem(p.name) || displayName(data.file_name);

  const meta = [
    formatItem(p.current_role),
    p.years_of_experience ? `${p.years_of_experience} years experience` : "",
  ].filter(Boolean);

  const contacts: { label: string; href?: string }[] = [
    p.email && { label: p.email, href: `mailto:${p.email}` },
    p.phone && { label: p.phone },
    p.location && { label: p.location },
    p.github_username && {
      label: `github.com/${p.github_username}`,
      href: `https://github.com/${encodeURIComponent(p.github_username)}`,
    },
    p.linkedin_url && {
      label: p.linkedin_url.replace(/^https?:\/\/(www\.)?/i, ""),
      href: isHttp(p.linkedin_url) ? p.linkedin_url : undefined,
    },
  ].filter(Boolean) as { label: string; href?: string }[];

  const skills = (p.skills ?? []).map(formatItem).filter(Boolean);

  return (
    <article className="resume">
      <header className="resume-head">
        <div className="avatar">{initials(name)}</div>
        <div>
          <h1>{name}</h1>
          {meta.length > 0 && <p className="resume-role">{meta.join("  ·  ")}</p>}
        </div>
      </header>

      {contacts.length > 0 && (
        <ul className="contacts">
          {contacts.map((c) => (
            <li key={c.label}>
              {c.href ? (
                <a href={c.href} target="_blank" rel="noopener noreferrer">
                  {c.label}
                </a>
              ) : (
                c.label
              )}
            </li>
          ))}
        </ul>
      )}

      {skills.length > 0 && (
        <ResumeSection title="Skills">
          <div className="chips">
            {skills.map((s) => (
              <span key={s} className="chip">
                {s}
              </span>
            ))}
          </div>
        </ResumeSection>
      )}

      <EntrySection title="Experience" items={p.experience} />
      <EntrySection title="Projects" items={p.projects} />
      <EntrySection title="Education" items={p.education} />
      <EntrySection title="Certifications" items={p.certifications} />
    </article>
  );
}

function ResumeSection({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <section className="resume-section">
      <h2>{title}</h2>
      {children}
    </section>
  );
}

function EntrySection({ title, items }: { title: string; items: unknown[] }) {
  if (!items?.length) return null;

  return (
    <ResumeSection title={title}>
      <ul className="entries">
        {items.map((item, i) => {
          const e = toEntry(item);
          return (
            <li key={i} className="entry">
              <div className="entry-head">
                <h3>{e.title}</h3>
                {e.period && <span className="entry-period">{e.period}</span>}
              </div>
              {e.subtitle && <p className="entry-sub">{e.subtitle}</p>}
              {e.details.length > 0 && (
                <ul className="entry-details">
                  {e.details.map((d, j) => (
                    <li key={j}>{d}</li>
                  ))}
                </ul>
              )}
              {e.tags.length > 0 && (
                <div className="chips small">
                  {e.tags.map((t) => (
                    <span key={t} className="chip">
                      {t}
                    </span>
                  ))}
                </div>
              )}
            </li>
          );
        })}
      </ul>
    </ResumeSection>
  );
}

function ProfileSkeleton() {
  return (
    <div className="candidate-layout" aria-busy="true">
      <div className="resume skeleton">
        <div className="sk sk-title" />
        <div className="sk sk-line" />
        <div className="sk sk-line short" />
        <div className="sk sk-block" />
        <div className="sk sk-block" />
        <p className="muted center">
          Reading the resume. The first open extracts the profile and can take a moment.
        </p>
      </div>
      <div className="side-panel skeleton">
        <div className="sk sk-line" />
        <div className="sk sk-block" />
      </div>
    </div>
  );
}
