import { Fragment, useEffect, useRef, useState, type FormEvent } from "react";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import type { EmailMessage, SentEmail } from "../types";
import { errorMessage, formatInterview } from "../utils";

// Lets wide tables scroll inside the narrow chat bubble.
const markdownComponents: Components = {
  table: ({ node: _node, ...props }) => (
    <div className="table-wrap">
      <table {...props} />
    </div>
  ),
};

interface Message {
  role: "user" | "assistant";
  text: string;
  error?: boolean;
  email?: EmailMessage;
  emailState?: "pending" | "sending" | "sent" | "dismissed";
  emailError?: string;
  sentEmail?: SentEmail;
}

interface Props {
  hint: string;
  placeholder: string;
  ask: (question: string) => Promise<{ text: string; email?: EmailMessage | null }>;
  loadHistory: () => Promise<{ role: "user" | "assistant"; content: string }[]>;
  onSendEmail?: (email: EmailMessage) => Promise<SentEmail | void>;
}

export function QAPanel({ hint, placeholder, ask, loadHistory, onSendEmail }: Props) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [restoring, setRestoring] = useState(true);
  const threadRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let cancelled = false;

    loadHistory()
      .then((rows) => {
        // Keep anything the user typed while history was still loading.
        if (!cancelled) {
          setMessages((current) => [
            ...rows.map((r) => ({ role: r.role, text: r.content })),
            ...current,
          ]);
        }
      })
      .catch(() => undefined)
      .finally(() => {
        if (!cancelled) setRestoring(false);
      });

    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const el = threadRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages, loading]);

  const patch = (index: number, change: Partial<Message>) =>
    setMessages((m) => m.map((x, i) => (i === index ? { ...x, ...change } : x)));

  const sendEmail = async (index: number, email: EmailMessage) => {
    if (!onSendEmail) return;

    patch(index, { emailState: "sending", emailError: undefined });

    try {
      const result = await onSendEmail(email);
      patch(index, { emailState: "sent", sentEmail: result ?? undefined });
    } catch (err) {
      patch(index, { emailState: "pending", emailError: errorMessage(err) });
    }
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const q = question.trim();
    if (!q || loading) return;

    setQuestion("");
    setMessages((m) => [...m, { role: "user", text: q }]);
    setLoading(true);

    try {
      const res = await ask(q);
      setMessages((m) => [
        ...m,
        {
          role: "assistant",
          text: res.text,
          email: res.email ?? undefined,
          emailState: res.email ? "pending" : undefined,
        },
      ]);
    } catch (err) {
      setMessages((m) => [
        ...m,
        { role: "assistant", text: errorMessage(err), error: true },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="qa">
      <p className="qa-hint">{hint}</p>

      <div className="thread" ref={threadRef}>
        {messages.length === 0 && !restoring && (
          <p className="thread-empty">No messages yet. Ask a question below.</p>
        )}

        {messages.map((m, i) => (
          <Fragment key={i}>
            <div
              className={`bubble ${m.role}${m.error ? " error" : ""}${
                m.role === "assistant" && !m.error ? " markdown" : ""
              }`}
            >
              {m.role === "assistant" && !m.error ? (
                <ReactMarkdown
                  remarkPlugins={[remarkGfm]}
                  components={markdownComponents}
                >
                  {m.text}
                </ReactMarkdown>
              ) : (
                m.text
              )}
            </div>

            {m.email && m.emailState !== "dismissed" && (
              <div className="email-card">
                <div className="email-card-head">
                  {m.emailState === "sent"
                    ? m.email.interview
                      ? "Email and calendar invite sent"
                      : "Email sent"
                    : m.email.interview
                      ? "Draft email with Google Meet invite"
                      : "Draft email"}
                </div>
                <dl>
                  <dt>To</dt>
                  <dd>{m.email.recipient}</dd>
                  <dt>Subject</dt>
                  <dd>{m.email.subject}</dd>
                  {m.email.interview && (
                    <>
                      <dt>When</dt>
                      <dd>{formatInterview(m.email.interview)}</dd>
                    </>
                  )}
                </dl>
                <pre className="email-card-body">{m.email.body}</pre>

                {m.email.interview && m.emailState !== "sent" && (
                  <p className="muted card-note">
                    On send, a Meet link replaces {"{{MEET_LINK}}"} and Google emails
                    the candidate a calendar invitation.
                  </p>
                )}

                {m.emailState === "sent" && m.sentEmail?.event?.meet_link && (
                  <p className="card-note">
                    <a
                      href={m.sentEmail.event.meet_link}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      {m.sentEmail.event.meet_link}
                    </a>
                  </p>
                )}

                {m.emailError && <p className="error">{m.emailError}</p>}

                {m.emailState !== "sent" && onSendEmail && (
                  <div className="email-actions">
                    <button
                      className="primary"
                      disabled={m.emailState === "sending"}
                      onClick={() => sendEmail(i, m.email!)}
                    >
                      {m.emailState === "sending"
                        ? "Sending…"
                        : m.email.interview
                          ? "Send email and invite"
                          : "Send email"}
                    </button>
                    <button
                      className="ghost"
                      disabled={m.emailState === "sending"}
                      onClick={() => patch(i, { emailState: "dismissed" })}
                    >
                      Dismiss
                    </button>
                  </div>
                )}
              </div>
            )}
          </Fragment>
        ))}

        {loading && (
          <div className="bubble assistant typing" aria-label="Thinking">
            <span />
            <span />
            <span />
          </div>
        )}
      </div>

      <form className="qa-form" onSubmit={submit}>
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder={placeholder}
        />
        <button
          type="submit"
          className="primary"
          disabled={loading || !question.trim()}
        >
          Send
        </button>
      </form>
    </div>
  );
}
