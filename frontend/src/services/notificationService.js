import { apiRequest } from "./apiService";
import { createWebSocketClient } from "./wsService";

const NOTIFICATION_BASE = "/notifications";

export function getNotificationWebSocket() {
  return createWebSocketClient(`${NOTIFICATION_BASE}/ws`, {
    authenticateWithMessage: true,
  });
}

export function getNotifications(params = {}) {
  const query = new URLSearchParams();
  if (typeof params === "number") {
    query.set("limit", String(params));
  } else {
    if (params.limit) query.set("limit", String(params.limit));
    if (params.page) query.set("page", String(params.page));
    if (params.filter) query.set("filter", String(params.filter));
    if (params.search) query.set("search", String(params.search));
    if (params.timeRange) query.set("timeRange", String(params.timeRange));
  }
  const queryString = query.toString();
  const url = queryString
    ? `${NOTIFICATION_BASE}?${queryString}`
    : NOTIFICATION_BASE;
  return apiRequest(url, true);
}

export function getNotificationSummaryCounts() {
  return apiRequest(`${NOTIFICATION_BASE}/summary-counts`, true);
}

export function getUnreadNotificationCount() {
  return apiRequest(`${NOTIFICATION_BASE}/unread-count`, true);
}

export function markNotificationRead(notificationId) {
  return apiRequest(
    `${NOTIFICATION_BASE}/${notificationId}/read`,
    { method: "PATCH" },
    true
  );
}

export function markAllNotificationsRead() {
  return apiRequest(`${NOTIFICATION_BASE}/read-all`, { method: "PATCH" }, true);
}

export function deleteNotification(notificationId) {
  return apiRequest(
    `${NOTIFICATION_BASE}/${notificationId}`,
    { method: "DELETE" },
    true
  );
}
