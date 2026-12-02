import { useState, type FormEvent } from "react";
import type { Role } from "../types";
import { errorMessage } from "../utils";

interface Props {
  roles: Role[];
  activeId: number | null;
  onSelect: (id: number) => void;
  onCreate: (name: string) => Promise<void>;
}

export function RoleSwitcher({ roles, activeId, onSelect, onCreate }: Props) {
  const [adding, setAdding] = useState(roles.length === 0);
  const [name, setName] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = name.trim();
    if (!trimmed || saving) return;

    setSaving(true);
    setError(null);

    try {
      await onCreate(trimmed);
      setName("");
      setAdding(false);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="roles">
      {roles.length > 0 && (
        <label className="role-select">
          <span>Role</span>
          <select
            value={activeId ?? ""}
            onChange={(e) => onSelect(Number(e.target.value))}
            aria-label="Active role"
          >
            {roles.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name} ({r.shortlist_count})
              </option>
            ))}
          </select>
        </label>
      )}

      {adding ? (
        <form className="role-form" onSubmit={submit}>
          <input
            autoFocus
            value={name}
            maxLength={80}
            onChange={(e) => setName(e.target.value)}
            placeholder="New role, e.g. Senior GenAI Engineer"
            aria-label="New role name"
          />
          <button type="submit" className="primary" disabled={saving || !name.trim()}>
            Add
          </button>
          {roles.length > 0 && (
            <button
              type="button"
              className="ghost"
              onClick={() => {
                setAdding(false);
                setError(null);
              }}
            >
              Cancel
            </button>
          )}
          {error && <span className="error inline">{error}</span>}
        </form>
      ) : (
        <button className="ghost role-add" onClick={() => setAdding(true)}>
          + New role
        </button>
      )}
    </div>
  );
}
