import type { ShortlistEntry } from "../types";
import { displayName, initials } from "../utils";

interface Props {
  entries: ShortlistEntry[];
  roleName: string | null;
  onOpen: (id: string) => void;
}

export function ShortlistPage({ entries, roleName, onOpen }: Props) {
  if (!roleName) {
    return (
      <div className="empty">
        <h2>Create a role first</h2>
        <p>Each role has its own shortlist. Add a role above to get started.</p>
      </div>
    );
  }

  if (entries.length === 0) {
    return (
      <div className="empty">
        <h2>No one shortlisted for {roleName}</h2>
        <p>Search for candidates and shortlist the ones you want to review.</p>
      </div>
    );
  }

  return (
    <section>
      <div className="page-head">
        <h1>{roleName}</h1>
        <p>
          {entries.length} candidate{entries.length === 1 ? "" : "s"} shortlisted for this role.
        </p>
      </div>

      <ul className="list">
        {entries.map((e) => (
          <li key={e.candidate_id}>
            <button className="row" onClick={() => onOpen(e.candidate_id)}>
              <span className="avatar small">{initials(displayName(e.file_name))}</span>
              <span className="row-text">
                <strong>{displayName(e.file_name)}</strong>
                <span className="muted">{e.file_name}</span>
              </span>
              <span className="row-action">Open profile →</span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
