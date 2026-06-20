// All calls to the backend live here, so components stay simple.
const BASE = "http://localhost:8000";

async function request(path, options) {
  try {
    const res = await fetch(BASE + path, options);
    if (!res.ok) throw new Error(`Request failed: ${res.status}`);
    return await res.json();
  } catch (err) {
    console.error("API error:", err);
    throw err;
  }
}

function post(path, body) {
  return request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
}

export const api = {
  categories: () => request("/categories"),
  emails: (category) =>
    request("/emails" + (category ? `?category=${category}` : "")),
  process: (email) => post("/emails/process", email),
  approve: (id) => post(`/emails/${id}/approve`),
  edit: (id, draft) => post(`/emails/${id}/edit`, { draft }), // Save edit -> Drafts
  move: (id, folder) => post(`/emails/${id}/move`, { folder }), // archive / trash / snooze
  star: (id) => post(`/emails/${id}/star`),
  restore: (id) => post(`/emails/${id}/restore`),
};

// Pretty labels for the category codes.
export const CATEGORY_LABELS = {
  vip: "VIP / important people",
  legal_or_law_suit: "Legal threats / court cases",
  contract: "Contract drafting / review",
  new_application: "New application",
  renewal: "Renewal",
  transfer_assignment: "Transfer / assignment",
  relinquishment: "Relinquishment",
  application_status: "Application status",
  fee_payment: "Fee payment",
  compliance_report: "Compliance report",
  dispute_complaint: "Dispute / complaint",
  general_enquiry: "General enquiry",
  job_application: "Job application",
  spam: "Spam / junk mail",
  other: "Other",
};

// Categories with NO sub-folders (flat in the sidebar).
export const FLAT_CATEGORIES = new Set(["spam", "other"]);

// Sub-folders shown under an expanded category.
export const SUBFOLDERS = [
  { id: "inbox", label: "Inbox" },
  { id: "starred", label: "Starred" },
  { id: "snoozed", label: "Snoozed" },
  { id: "sent", label: "Sent" },
  { id: "drafts", label: "Drafts" },
  { id: "trash", label: "Trash" },
  { id: "archive", label: "Archive" },
];
