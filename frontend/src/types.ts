// Mirrors the FastAPI response shapes in src/recruit_ai/app/api/routes.

export interface SearchResult {
  candidate_id: string;
  file_name: string;
  rrf_score: number;
  reranker_score: number;
  resume_text: string;
}

export interface SearchResponse {
  query: string;
  count: number;
  candidates: SearchResult[];
}

export interface ShortlistEntry {
  candidate_id: string;
  file_name: string;
}

export interface ShortlistResponse {
  role_id: number;
  shortlisted: string[];
  already_shortlisted: string[];
  count: number;
}

export interface Role {
  id: number;
  name: string;
  shortlist_count: number;
}

export interface InterviewInvite {
  start: string;
  timezone: string;
  duration_minutes: number;
}

export type EmailType =
  | "interview"
  | "clarification"
  | "follow_up"
  | "rejection"
  | "other";

export interface EmailDraft {
  recipient: string;
  subject: string;
  body: string;
  email_configured: boolean;
  calendar_configured: boolean;
}

export interface SentEmail {
  status: string;
  recipient: string;
  event?: {
    meet_link: string | null;
    calendar_link: string | null;
  } | null;
}

export interface Profile {
  name: string;
  email: string;
  phone: string;
  location: string;
  current_role: string;
  years_of_experience: number;
  github_username: string;
  linkedin_url: string;
  skills: string[];
  education: unknown[];
  experience: unknown[];
  projects: unknown[];
  certifications: unknown[];
}

export interface CandidateWorkspace {
  candidate_id: string;
  file_name: string;
  status: string;
  profile: Profile;
}

export interface EmailMessage {
  recipient: string;
  subject: string;
  body: string;
  interview?: InterviewInvite | null;
}

export interface AnswerResponse {
  candidate_id: string;
  question: string;
  answer: string;
  email_draft?: EmailMessage | null;
}

export interface HistoryResponse {
  candidate_id: string;
  channel: string;
  messages: { role: "user" | "assistant"; content: string }[];
}
