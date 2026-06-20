import { useEffect, useState, useCallback } from "react";
import { api, CATEGORY_LABELS, FLAT_CATEGORIES, SUBFOLDERS } from "./api";

// --- tiny inline icons (no extra dependency) -------------------------------
const Icon = ({ d, fill = "none" }) => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill={fill}
    stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    {d}
  </svg>
);
const StarIcon = (p) => <Icon {...p} d={<polygon points="12 2 15 9 22 9 16 14 18 21 12 17 6 21 8 14 2 9 9 9" />} />;
const ClockIcon = () => <Icon d={<><circle cx="12" cy="12" r="9" /><polyline points="12 7 12 12 15 14" /></>} />;
const ArchiveIcon = () => <Icon d={<><rect x="3" y="4" width="18" height="4" /><path d="M5 8v11h14V8" /><line x1="10" y1="12" x2="14" y2="12" /></>} />;
const TrashIcon = () => <Icon d={<><polyline points="3 6 21 6" /><path d="M19 6l-1 14H6L5 6" /><path d="M10 11v6M14 11v6" /></>} />;
const Chevron = ({ open }) => (
  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
    <polyline points={open ? "6 9 12 15 18 9" : "9 6 15 12 9 18"} />
  </svg>
);

export default function App() {
  const [counts, setCounts] = useState({});
  const [emails, setEmails] = useState([]);     // all mail in the active category
  const [activeCat, setActiveCat] = useState(null);   // null = All
  const [activeFolder, setActiveFolder] = useState(null);
  const [expanded, setExpanded] = useState(null);
  const [selected, setSelected] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const refresh = useCallback(async (category = activeCat) => {
    setError("");
    try {
      const [c, e] = await Promise.all([api.categories(), api.emails(category)]);
      setCounts(c);
      setEmails(e);
    } catch {
      setError("Could not reach the backend. Is it running on :8000?");
    }
  }, [activeCat]);

  useEffect(() => { refresh(); }, []); // eslint-disable-line

  function pickCategory(cat) {
    setSelected(null);
    setActiveCat(cat);
    if (cat === null || FLAT_CATEGORIES.has(cat)) {
      setExpanded(null);
      setActiveFolder(null);
    } else {
      setExpanded((prev) => (prev === cat ? null : cat));
      setActiveFolder("inbox");
    }
    refresh(cat);
  }

  function pickFolder(folder) {
    setSelected(null);
    setActiveFolder(folder);
  }

  // Run an action, then refresh. keepSel re-selects the same email afterwards.
  async function act(fn, keepSelId = null) {
    setLoading(true);
    setError("");
    try {
      await fn();
      await refresh();
      setSelected(null);
      if (keepSelId) {
        const fresh = await api.emails(activeCat);
        setEmails(fresh);
        setSelected(fresh.find((x) => x._id === keepSelId) || null);
      }
    } catch {
      setError("Action failed. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  // Which emails to show in the list.
  const isFlat = activeCat === null || FLAT_CATEGORIES.has(activeCat);
  const visible = isFlat
    ? emails
    : emails.filter((e) =>
        activeFolder === "starred" ? e.starred : (e.folder || "inbox") === activeFolder
      );

  const folderCount = (folder) =>
    emails.filter((e) =>
      folder === "starred" ? e.starred : (e.folder || "inbox") === folder
    ).length;

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">Categories</div>

        <button className={!activeCat ? "cat active" : "cat"} onClick={() => pickCategory(null)}>
          <span className="cat-label">All</span>
          <span className="count">{sum(counts)}</span>
        </button>

        {Object.keys(CATEGORY_LABELS).map((c) => {
          const flat = FLAT_CATEGORIES.has(c);
          const isOpen = expanded === c && !flat;
          const active = activeCat === c;
          return (
            <div key={c}>
              <button className={active ? "cat active" : "cat"} onClick={() => pickCategory(c)}>
                {!flat && <span className="chev"><Chevron open={isOpen} /></span>}
                {flat && <span className="chev" />}
                <span className="cat-label">{CATEGORY_LABELS[c]}</span>
                <span className="count">{counts[c] || 0}</span>
              </button>
              {isOpen && (
                <div className="subfolders">
                  {SUBFOLDERS.map((f) => (
                    <button
                      key={f.id}
                      className={activeFolder === f.id ? "sub active" : "sub"}
                      onClick={() => pickFolder(f.id)}
                    >
                      <span>{f.label}</span>
                      <span className="count">{folderCount(f.id)}</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </aside>

      <main className="main">
        <header className="topbar">
          <h1>Nigerian Mining Cadastre Office — Email Agent</h1>
          <TestEmailForm onDone={() => refresh()} />
        </header>

        {error && <div className="error">{error}</div>}

        <div className="content">
          <EmailList emails={visible} selected={selected} onSelect={setSelected} />
          <ReviewPanel
            email={selected}
            loading={loading}
            onApprove={(id) => act(() => api.approve(id))}
            onSaveEdit={(id, draft) => act(() => api.edit(id, draft))}
            onArchive={(id) => act(() => api.move(id, "archive"))}
            onDelete={(id) => act(() => api.move(id, "trash"))}
            onSnooze={(id) => act(() => api.move(id, "snoozed"))}
            onStar={(id) => act(() => api.star(id), id)}
          />
        </div>
      </main>
    </div>
  );
}

function EmailList({ emails, selected, onSelect }) {
  if (!emails.length) return <div className="list empty">Nothing here.</div>;
  return (
    <div className="list">
      {emails.map((e) => (
        <button
          key={e._id}
          className={"row" + (selected?._id === e._id ? " selected" : "")}
          onClick={() => onSelect(e)}
        >
          <div className="row-top">
            <span className="sender">{e.sender}</span>
            <span className={"status " + (e.status || "")}>{e.status}</span>
          </div>
          <div className="subject">{e.subject}</div>
          <div className="tag">{CATEGORY_LABELS[e.category] || e.category}</div>
        </button>
      ))}
    </div>
  );
}

function ReviewPanel({ email, loading, onApprove, onSaveEdit, onArchive, onDelete, onSnooze, onStar }) {
  const [draft, setDraft] = useState("");
  useEffect(() => { setDraft(email?.draft || ""); }, [email]);

  if (!email) return <div className="panel empty">Select an email to review.</div>;

  const pending = email.status === "pending_review";

  return (
    <div className="panel">
      <div className="toolbar">
        <button className={"iconbtn" + (email.starred ? " on" : "")} title="Star"
          disabled={loading} onClick={() => onStar(email._id)}>
          <StarIcon fill={email.starred ? "currentColor" : "none"} />
        </button>
        <button className="iconbtn" title="Snooze" disabled={loading} onClick={() => onSnooze(email._id)}>
          <ClockIcon />
        </button>
        <button className="iconbtn" title="Archive" disabled={loading} onClick={() => onArchive(email._id)}>
          <ArchiveIcon />
        </button>
        <button className="iconbtn" title="Delete" disabled={loading} onClick={() => onDelete(email._id)}>
          <TrashIcon />
        </button>
      </div>

      <h2>{email.subject}</h2>
      <p className="meta">
        From {email.sender} · {CATEGORY_LABELS[email.category] || email.category}
      </p>

      <label className="label">Original message</label>
      <div className="original">{email.body}</div>

      <label className="label">Drafted reply (edit before sending)</label>
      <textarea
        className="draft"
        value={draft}
        onChange={(e) => setDraft(e.target.value)}
        disabled={!pending}
        rows={10}
      />

      {pending ? (
        <div className="actions">
          <button className="btn primary" disabled={loading} onClick={() => onApprove(email._id)}>
            Approve &amp; send
          </button>
          <button className="btn" disabled={loading} onClick={() => onSaveEdit(email._id, draft)}>
            Save edit
          </button>
        </div>
      ) : (
        <p className="meta">This email is {email.status}.</p>
      )}
    </div>
  );
}

function TestEmailForm({ onDone }) {
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ sender: "", name: "", subject: "", body: "" });
  const [busy, setBusy] = useState(false);

  async function submit() {
    setBusy(true);
    try {
      await api.process(form);
      setForm({ sender: "", name: "", subject: "", body: "" });
      setOpen(false);
      onDone();
    } catch {
      alert("Could not process the email.");
    } finally {
      setBusy(false);
    }
  }

  if (!open)
    return (
      <button className="btn primary" onClick={() => setOpen(true)}>+ Test an email</button>
    );

  return (
    <div className="testform">
      <input placeholder="Sender email" value={form.sender}
        onChange={(e) => setForm({ ...form, sender: e.target.value })} />
      <input placeholder="Name (optional)" value={form.name}
        onChange={(e) => setForm({ ...form, name: e.target.value })} />
      <input placeholder="Subject" value={form.subject}
        onChange={(e) => setForm({ ...form, subject: e.target.value })} />
      <textarea placeholder="Email body" rows={3} value={form.body}
        onChange={(e) => setForm({ ...form, body: e.target.value })} />
      <div className="actions">
        <button className="btn primary" disabled={busy} onClick={submit}>
          {busy ? "Processing…" : "Run agent"}
        </button>
        <button className="btn" onClick={() => setOpen(false)}>Cancel</button>
      </div>
    </div>
  );
}

function sum(obj) {
  return Object.values(obj).reduce((a, b) => a + b, 0);
}
