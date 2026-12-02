import type {
  AnswerResponse,
  CandidateWorkspace,
  EmailDraft,
  EmailMessage,
  EmailType,
  HistoryResponse,
  InterviewInvite,
  Role,
  SearchResponse,
  SentEmail,
  ShortlistEntry,
  ShortlistResponse,
} from "./types";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json" },
  });

  if (!response.ok) {
    const body = await response.json().catch(() => null);
    let message = `Request failed (${response.status})`;

    if (typeof body?.detail === "string") {
      message = body.detail;
    } else if (Array.isArray(body?.detail)) {
      message = body.detail.map((d: { msg: string }) => d.msg).join("; ");
    }

    throw new Error(message);
  }

  return response.json() as Promise<T>;
}

const post = <T>(path: string, body: unknown) =>
  request<T>(path, { method: "POST", body: JSON.stringify(body) });

const enc = encodeURIComponent;

export const api = {
  health: () => request<{ status: string }>("/health"),

  search: (query: string, topK: number) =>
    post<SearchResponse>("/search", { query, top_k: topK }),

  shortlist: (roleId: number, candidates: ShortlistEntry[]) =>
    post<ShortlistResponse>("/shortlist", { role_id: roleId, candidates }),

  roleShortlist: (roleId: number) =>
    request<{ role_id: number; candidates: ShortlistEntry[] }>(
      `/shortlist?role_id=${roleId}`,
    ).then((r) => r.candidates),

  roles: () => request<{ roles: Role[] }>("/roles").then((r) => r.roles),

  createRole: (name: string) => post<Role>("/roles", { name }),

  emailDraft: (
    id: string,
    options: {
      instructions: string;
      roleName: string | null;
      emailType: EmailType;
      interview?: InterviewInvite | null;
    },
  ) =>
    post<EmailDraft>(`/candidates/${enc(id)}/email/draft`, {
      instructions: options.instructions,
      role_name: options.roleName,
      email_type: options.emailType,
      interview: options.interview ?? null,
    }),

  sendEmail: (id: string, email: EmailMessage) =>
    post<SentEmail>(`/candidates/${enc(id)}/email/send`, {
      ...email,
      interview: email.interview ?? null,
    }),

  candidate: (id: string) =>
    request<CandidateWorkspace>(`/candidates/${enc(id)}`),

  chat: (id: string, question: string, roleName: string | null) =>
    post<AnswerResponse>(`/candidates/${enc(id)}/chat`, {
      question,
      role_name: roleName,
    }),

  history: (id: string, channel: "chat" | "research") =>
    request<HistoryResponse>(`/candidates/${enc(id)}/history?channel=${channel}`),

  research: (id: string, question: string) =>
    post<AnswerResponse>(`/candidates/${enc(id)}/research`, { question }),
};
