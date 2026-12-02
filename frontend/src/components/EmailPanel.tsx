import { useMemo, useState } from "react";
import { api } from "../api";
import type { EmailType, InterviewInvite, SentEmail } from "../types";
import {
  allTimeZones,
  browserTimeZone,
  errorMessage,
  formatInterview,
} from "../utils";

interface Props {
  candidateId: string;
  candidateEmail: string;
  roleName: string | null;
}

interface Draft {
  recipient: string;
  subject: string;
  body: string;
  interview: InterviewInvite | null;
}

const TYPES: { value: EmailType; label: string; hint: string; example: string }[] = [
  {
    value: "interview",
    label: "Interview",
    hint: "Invite the candidate to an interview.",
    example: "e.g. Technical round with the AI platform team",
  },
  {
    value: "clarification",
    label: "Clarification",
    hint: "Ask the candidate to clarify something.",
    example: "e.g. Ask whether the Razorpay role was full time and about the gap in 2020",
  },
  {
    value: "follow_up",
    label: "Follow-up",
    hint: "Follow up on an earlier conversation or application.",
    example: "e.g. Ask if he has had time to think about the offer",
  },
  {
    value: "rejection",
    label: "Rejection",
    hint: "Politely decline the candidate.",
    example: "e.g. We chose a candidate with more platform experience",
  },
  {
    value: "other",
    label: "Other",
    hint: "Any other message.",
    example: "e.g. Ask him to send his portfolio and two references",
  },
];

const PLACEHOLDER = /\[[^\]\n]+\]/;

const pad = (n: number) => String(n).padStart(2, "0");

// datetime-local wants the local time as YYYY-MM-DDTHH:MM.
function localInput(date: Date): string {
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

function defaultStart(): string {
  const d = new Date();
  d.setDate(d.getDate() + 3);
  d.setHours(11, 0, 0, 0);
  return localInput(d);
}

export function EmailPanel({ candidateId, candidateEmail, roleName }: Props) {
  const [type, setType] = useState<EmailType>("interview");
  const [instructions, setInstructions] = useState("");
  const [useMeet, setUseMeet] = useState(true);
  const [start, setStart] = useState(defaultStart);
  const [duration, setDuration] = useState(45);
  const [timezone, setTimezone] = useState(browserTimeZone);

  const [draft, setDraft] = useState<Draft | null>(null);
  const [emailConfigured, setEmailConfigured] = useState(true);
  const [calendarConfigured, setCalendarConfigured] = useState(true);
  const [drafting, setDrafting] = useState(false);
  const [sending, setSending] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [sent, setSent] = useState<SentEmail | null>(null);
  const [error, setError] = useState<string | null>(null);

  const zones = useMemo(allTimeZones, []);
  const current = TYPES.find((t) => t.value === type)!;
  const meetSelected = type === "interview" && useMeet;

  const update = (patch: Partial<Draft>) => {
    setDraft((d) => (d ? { ...d, ...patch } : d));
    setConfirming(false);
  };

  const invite = (): InterviewInvite => ({
    start,
    timezone: timezone.trim(),
    duration_minutes: duration,
  });

  const generate = async () => {
    setDrafting(true);
    setError(null);
    setSent(null);

    try {
      const res = await api.emailDraft(candidateId, {
        instructions,
        roleName,
        emailType: type,
        interview: meetSelected ? invite() : null,
      });

      setDraft({
        recipient: res.recipient || candidateEmail,
        subject: res.subject,
        body: res.body,
        interview: meetSelected ? invite() : null,
      });
      setEmailConfigured(res.email_configured);
      setCalendarConfigured(res.calendar_configured);
      setConfirming(false);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setDrafting(false);
    }
  };

  const send = async () => {
    if (!draft) return;

    setSending(true);
    setError(null);

    try {
      setSent(await api.sendEmail(candidateId, draft));
      setDraft(null);
      setInstructions("");
      setConfirming(false);
    } catch (err) {
      setError(errorMessage(err));
      setConfirming(false);
    } finally {
      setSending(false);
    }
  };

  if (sent) {
    return (
      <div className="email">
        <div className="email-done">
          <h3>{sent.event ? "Email and calendar invite sent" : "Email sent"}</h3>
          <p>Your message was delivered to {sent.recipient}.</p>
          {sent.event && (
            <p>
              A Google Calendar invitation was sent too, so the interview now
              appears on their calendar.
            </p>
          )}
          {sent.event?.meet_link && (
            <p>
              <a href={sent.event.meet_link} target="_blank" rel="noopener noreferrer">
                {sent.event.meet_link}
              </a>
            </p>
          )}
          <button onClick={() => setSent(null)}>Write another</button>
        </div>
      </div>
    );
  }

  if (!draft) {
    return (
      <div className="email">
        <div className="type-picker" role="radiogroup" aria-label="Email type">
          {TYPES.map((t) => (
            <button
              key={t.value}
              role="radio"
              aria-checked={type === t.value}
              className={type === t.value ? "active" : ""}
              onClick={() => setType(t.value)}
            >
              {t.label}
            </button>
          ))}
        </div>

        <p className="qa-hint">
          {current.hint}
          {roleName ? ` It will mention the ${roleName} role.` : ""}
        </p>

        {type === "interview" && (
          <div className="schedule">
            <label className="check">
              <input
                type="checkbox"
                checked={useMeet}
                onChange={(e) => setUseMeet(e.target.checked)}
              />
              <span>
                Video call on Google Meet, with a Google Calendar invite
              </span>
            </label>

            {useMeet && (
              <div className="schedule-fields">
                <label className="field">
                  <span>Date and time</span>
                  <input
                    type="datetime-local"
                    value={start}
                    min={localInput(new Date())}
                    onChange={(e) => setStart(e.target.value)}
                  />
                </label>

                <label className="field">
                  <span>Length</span>
                  <select
                    value={duration}
                    onChange={(e) => setDuration(Number(e.target.value))}
                  >
                    {[30, 45, 60, 90].map((m) => (
                      <option key={m} value={m}>
                        {m} minutes
                      </option>
                    ))}
                  </select>
                </label>

                <label className="field wide">
                  <span>Time zone</span>
                  <input
                    list="timezones"
                    value={timezone}
                    onChange={(e) => setTimezone(e.target.value)}
                    placeholder="e.g. Asia/Kolkata"
                  />
                  <datalist id="timezones">
                    {zones.map((z) => (
                      <option key={z} value={z} />
                    ))}
                  </datalist>
                </label>
              </div>
            )}
          </div>
        )}

        <label className="field">
          <span>{type === "interview" ? "Notes for the email" : "What should it say?"}</span>
          <textarea
            rows={5}
            maxLength={2000}
            value={instructions}
            onChange={(e) => setInstructions(e.target.value)}
            placeholder={current.example}
          />
        </label>

        {error && <p className="error">{error}</p>}

        <div className="email-actions">
          <button
            className="primary"
            disabled={drafting || (meetSelected && (!start || !timezone.trim()))}
            onClick={generate}
          >
            {drafting ? "Drafting…" : "Draft with AI"}
          </button>
          <button
            className="ghost"
            disabled={drafting}
            onClick={() =>
              setDraft({
                recipient: candidateEmail,
                subject: "",
                body: meetSelected
                  ? "Hi,\n\n\n\nJoin the video call: {{MEET_LINK}}\n"
                  : "",
                interview: meetSelected ? invite() : null,
              })
            }
          >
            Write it myself
          </button>
        </div>
      </div>
    );
  }

  const hasPlaceholder = PLACEHOLDER.test(draft.body) || PLACEHOLDER.test(draft.subject);
  const ready = draft.recipient.trim() && draft.subject.trim() && draft.body.trim();
  const calendarBlocked = Boolean(draft.interview) && !calendarConfigured;

  return (
    <div className="email">
      {!emailConfigured && (
        <p className="email-warning">
          Email delivery is not set up on the server, so sending will fail until
          the SMTP settings are added.
        </p>
      )}

      {draft.interview && (
        <div className="invite-card">
          <strong>Google Meet and calendar invite</strong>
          <p>{formatInterview(draft.interview)}</p>
          <p className="muted">
            When you send, a Meet link is created, added to the message in place
            of {"{{MEET_LINK}}"}, and Google sends the candidate a calendar
            invitation.
          </p>
          {calendarBlocked && (
            <p className="email-warning">
              Google Calendar is not connected on the server, so sending will
              fail. Connect it, or send without the invite.
            </p>
          )}
          <button className="ghost" onClick={() => update({ interview: null })}>
            Send without the calendar invite
          </button>
        </div>
      )}

      <label className="field">
        <span>To</span>
        <input
          type="email"
          value={draft.recipient}
          onChange={(e) => update({ recipient: e.target.value })}
        />
      </label>

      <label className="field">
        <span>Subject</span>
        <input
          maxLength={200}
          value={draft.subject}
          onChange={(e) => update({ subject: e.target.value })}
        />
      </label>

      <label className="field">
        <span>Message</span>
        <textarea
          rows={11}
          maxLength={10000}
          value={draft.body}
          onChange={(e) => update({ body: e.target.value })}
        />
      </label>

      {hasPlaceholder && (
        <p className="email-warning">
          Replace the [bracketed placeholders] with real details before sending.
        </p>
      )}

      {error && <p className="error">{error}</p>}

      <div className="email-actions">
        {confirming ? (
          <>
            <button className="primary" disabled={sending} onClick={send}>
              {sending
                ? "Sending…"
                : draft.interview
                  ? `Confirm: send email and invite to ${draft.recipient}`
                  : `Confirm and send to ${draft.recipient}`}
            </button>
            <button className="ghost" disabled={sending} onClick={() => setConfirming(false)}>
              Cancel
            </button>
          </>
        ) : (
          <>
            <button className="primary" disabled={!ready} onClick={() => setConfirming(true)}>
              {draft.interview ? "Send email and invite" : "Send email"}
            </button>
            <button className="ghost" onClick={() => setDraft(null)}>
              Start over
            </button>
          </>
        )}
      </div>
    </div>
  );
}
