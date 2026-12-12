import { apiRequest, buildQueryString } from "./apiService";

const INBOX_BASE = "/inbox";

export function getInboxSummary() {
  return apiRequest(`${INBOX_BASE}/summary`, true);
}

export function getInboxItems({
  tab = "all",
  status = "",
  priority = "",
  direction = "",
  q = "",
  page = 1,
  limit = 20,
} = {}) {
  const qs = buildQueryString({
    tab,
    page,
    limit,
    status: status === "all" ? "" : status,
    priority: priority === "all" ? "" : priority,
    direction: direction === "all" ? "" : direction,
    q,
  });
  return apiRequest(`${INBOX_BASE}/items${qs}`, true);
}

export function getInboxTaskById(taskId) {
  return apiRequest(`${INBOX_BASE}/tasks/${taskId}`, true);
}

export function startInboxTask(taskId) {
  return apiRequest(
    `${INBOX_BASE}/tasks/${taskId}/start`,
    { method: "POST" },
    true
  );
}

export function dismissInboxTask(taskId) {
  return apiRequest(
    `${INBOX_BASE}/tasks/${taskId}/dismiss`,
    { method: "POST" },
    true
  );
}
