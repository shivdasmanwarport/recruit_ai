import { useState, type FormEvent } from "react";
import { api } from "../api";
import type { SearchResult, ShortlistEntry } from "../types";
import { displayName, errorMessage, initials } from "../utils";

export interface SearchState {
  query: string;
  topK: number;
  results: SearchResult[] | null;
}

interface Props {
  value: SearchState;
  onChange: (next: SearchState) => void;
  roleName: string | null;
  shortlistedIds: Set<string>;
  onOpen: (id: string) => void;
  onShortlist: (entries: ShortlistEntry[]) => Promise<void>;
}

export function SearchPage({
  value,
  onChange,
  roleName,
  shortlistedIds,
  onOpen,
  onShortlist,
}: Props) {
  const [query, setQuery] = useState(value.query);
  const [topK, setTopK] = useState(value.topK);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const pending = (value.results ?? []).filter(
    (r) => !shortlistedIds.has(r.candidate_id),
  );

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const q = query.trim();
    if (!q) return;

    const k = Math.min(20, Math.max(1, topK || 5));
    setLoading(true);
    setError(null);

    try {
      const res = await api.search(q, k);
      onChange({ query: q, topK: k, results: res.candidates });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  const shortlistEntries = async (entries: ShortlistEntry[]) => {
    setError(null);
    try {
      await onShortlist(entries);
    } catch (err) {
      setError(errorMessage(err));
    }
  };

  return (
    <section>
      <div className="hero">
        <h1>Find the right people, faster.</h1>
        <p>Describe the role in plain language. Results are ranked by relevance.</p>
      </div>

      <form className="search-form" onSubmit={submit}>
        <input
          className="grow"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="e.g. Python backend engineer with data experience"
          aria-label="Search query"
        />
        <label className="count">
          <span>Results</span>
          <input
            type="number"
            min={1}
            max={20}
            value={topK}
            onChange={(e) => setTopK(Number(e.target.value))}
            aria-label="Number of results"
          />
        </label>
        <button type="submit" className="primary" disabled={loading || !query.trim()}>
          {loading ? "Searching…" : "Search"}
        </button>
      </form>

      {error && <p className="error">{error}</p>}

      {value.results && (
        <>
          <div className="toolbar">
            <span className="muted">
              {value.results.length} result{value.results.length === 1 ? "" : "s"} for “{value.query}”
              {roleName ? ` · shortlisting for ${roleName}` : " · create a role to shortlist"}
            </span>
            <button
              disabled={!roleName || pending.length === 0}
              onClick={() =>
                shortlistEntries(
                  pending.map((r) => ({
                    candidate_id: r.candidate_id,
                    file_name: r.file_name,
                  })),
                )
              }
            >
              Shortlist all ({pending.length})
            </button>
          </div>

          {value.results.length === 0 && <p className="muted">No matching resumes.</p>}

          <ul className="results">
            {value.results.map((r, i) => {
              const saved = shortlistedIds.has(r.candidate_id);
              return (
                <li key={r.candidate_id} className="card result">
                  <div className="card-head">
                    <span className="avatar small">{initials(displayName(r.file_name))}</span>
                    <div className="grow-text">
                      <strong>{displayName(r.file_name)}</strong>
                      <div className="muted">
                        #{i + 1} · {r.file_name}
                      </div>
                    </div>
                    <span className="score" title="Reranker score">
                      {r.reranker_score.toFixed(2)}
                    </span>
                  </div>
                  <p className="snippet">{r.resume_text}</p>
                  <div className="actions">
                    <button className="primary" onClick={() => onOpen(r.candidate_id)}>
                      Open
                    </button>
                    <button
                      disabled={saved || !roleName}
                      onClick={() =>
                        shortlistEntries([
                          { candidate_id: r.candidate_id, file_name: r.file_name },
                        ])
                      }
                    >
                      {saved ? "Shortlisted" : "Shortlist"}
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>
        </>
      )}
    </section>
  );
}
