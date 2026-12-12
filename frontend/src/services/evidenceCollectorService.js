import { apiRequest, buildQueryString } from "./apiService";
import { createWebSocketClient } from "./wsService";

/**
 * Check whether the tenant has an active assigned framework & non-expired subscription
 * @returns {Promise}
 */
export async function getEvidenceCollectorAccessStatus() {
  return apiRequest("/evidence-collector/access-status", true);
}

/**
 * Start the Evidence Collector
 * @param {Object} payload
 * @returns {Promise}
 */
export async function startEvidenceCollector(payload) {
  return apiRequest(
    "/evidence-collector/start",
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    true
  );
}

/**
 * Stop the Evidence Collector
 * @returns {Promise}
 */
export async function stopEvidenceCollector() {
  return apiRequest("/evidence-collector/stop", true);
}

/**
 * Get the current Evidence Collector status via WebSocket
 * @returns {Object} wsClient
 */
export function getEvidenceCollectorStatusWS() {
  return createWebSocketClient("/evidence-collector/status");
}

export function getEvidenceCollectorLiveLogsWS() {
  return createWebSocketClient("/evidence-collector/live-logs");
}

/**
 * Send agent email (single)
 * @param {Object} payload - { reciever_email, reciever_name, sender_id }
 * @returns {Promise}
 */
export async function sendAgentEmail(payload) {
  return apiRequest(
    "/evidence-collector/send-agent-email",
    { method: "POST", body: JSON.stringify(payload) },
    true
  );
}

/**
 * Send agent email via bulk CSV upload
 * @param {FormData} formData - CSV file + sender_id
 * @returns {Promise}
 */
export async function sendAgentEmailBulkCsv(formData) {
  return apiRequest(
    "/evidence-collector/send-agent-email/bulk-csv",
    { method: "POST", body: formData },
    true
  );
}

/**
 * Get list of invitations / agents that have been emailed
 * @returns {Promise}
 */
export async function getEvidenceCollectorInvitations({
  page = 1,
  limit = 10,
  search = "",
  sortBy = "",
  sortOrder = "",
  send_status = "",
} = {}) {
  const qs = buildQueryString({
    page,
    limit,
    search,
    sortBy,
    sortOrder,
    send_status,
  });
  return apiRequest(`/evidence-collector/endpoint-invitations${qs}`, true);
}
