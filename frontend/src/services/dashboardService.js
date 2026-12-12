/**
 * Dashboard Service
 * Handles dashboard analytics API calls
 */

import { apiRequest } from "./apiService";

const ADMIN_BASE = "/dashboard/superadmin";
const EXPERT_BASE = "/dashboard/global-expert";
const ORG_ADMIN_BASE = "/dashboard/org-admin";
const ORG_AUDITOR_BASE = "/dashboard/org-auditor";
const ORG_EXPERT_BASE = "/dashboard/org-expert";

/**
 * Build a query string from an optional date range object.
 * @param {{ startDate?: string, endDate?: string }} [dateRange]
 */
function buildDateQuery(dateRange) {
  if (!dateRange) return "";
  const params = new URLSearchParams();
  if (dateRange.startDate) params.set("startDate", dateRange.startDate);
  if (dateRange.endDate) params.set("endDate", dateRange.endDate);
  const qs = params.toString();
  return qs ? `?${qs}` : "";
}

/**
 * Build a query string from an optional framework ID.
 * @param {string} [frameworkId]
 */
function buildFrameworkQuery(frameworkId) {
  if (!frameworkId || frameworkId === "all") return "";
  const params = new URLSearchParams();
  params.set("frameworkId", frameworkId);
  const qs = params.toString();
  return qs ? `?${qs}` : "";
}

/**
 * Get admin dashboard analytics
 * @param {{ startDate?: string, endDate?: string }} [dateRange]
 */
export function getAdminDashboardAnalytics(dateRange) {
  return apiRequest(
    `${ADMIN_BASE}/analytics${buildDateQuery(dateRange)}`,
    true
  );
}

/**
 * Get Internal Auditor Dashboard Analytics
 * @param {{ startDate?: string, endDate?: string }} [dateRange]
 * @returns {Promise} Dashboard analytics data
 */
export async function getInternalAuditorDashboardAnalytics(dateRange) {
  return apiRequest(
    `${ORG_AUDITOR_BASE}/analytics${buildDateQuery(dateRange)}`,
    true
  );
}

const SIMPLE_COMPLIANCE_QUERY_KEYS = [
  "startDate",
  "endDate",
  "search",
  "resultId",
  "page",
  "limit",
  "sortBy",
  "sortOrder",
];

const FILTER_COMPLIANCE_QUERY_KEYS = [
  "statusFilter",
  "frameworkFilter",
  "feedbackPriorityFilter",
  "confidenceFilter",
];

function buildComplianceReportQuery(params) {
  if (!params) return "";
  const qs = new URLSearchParams();
  for (const key of SIMPLE_COMPLIANCE_QUERY_KEYS) {
    if (params[key]) qs.set(key, params[key]);
  }
  for (const key of FILTER_COMPLIANCE_QUERY_KEYS) {
    if (params[key] && params[key] !== "All") qs.set(key, params[key]);
  }

  const qStr = qs.toString();
  return qStr ? `?${qStr}` : "";
}

/**
 * Download Deployment Compliance Report PDF
 * @param {{ search?: string, statusFilter?: string, frameworkFilter?: string }} [params]
 * @returns {Promise<Blob>} Dashboard compliance report PDF blob
 */
export async function downloadDeploymentCompliance(params) {
  return apiRequest(
    `${ORG_AUDITOR_BASE}/compliance/report/download${buildComplianceReportQuery(params)}`,
    { responseType: "blob" },
    true
  );
}
/**
 * Get Deployment Compliance Report All
 * @param {{ startDate?: string, endDate?: string, search?: string, statusFilter?: string, frameworkFilter?: string }} [params]
 * @returns {Promise} All Dashboard compliance report data
 */
export async function getDeploymentComplianceAll(params) {
  return apiRequest(
    `${ORG_AUDITOR_BASE}/compliance/all${buildComplianceReportQuery(params)}`,
    true
  );
}

export async function getComplianceRunHistory(params) {
  return apiRequest(
    `${ORG_AUDITOR_BASE}/compliance/history${buildDateQuery(params)}`,
    true
  );
}

export async function getComplianceRunComparison(params) {
  const query = new URLSearchParams({
    firstResultId: params.firstResultId,
    secondResultId: params.secondResultId,
  });
  return apiRequest(
    `${ORG_AUDITOR_BASE}/compliance/compare?${query.toString()}`,
    true
  );
}

/**
 * Get Internal Auditor Overall Protection (Table + Stats)
 * @param {Object} [params] - Query parameters
 * @returns {Promise} Overall protection data
 */
export async function getInternalAuditorOverallProtection(params) {
  const query = new URLSearchParams(params).toString();
  const endpoint = query
    ? `${ORG_AUDITOR_BASE}/overall-protection?${query}`
    : `${ORG_AUDITOR_BASE}/overall-protection`;

  return apiRequest(endpoint, true);
}

/**
 * Get Deployment Compliance Charts Data
 * @param {{ startDate?: string, endDate?: string }} [dateRange]
 * @returns {Promise} charts data
 */
export async function getDeploymentComplianceChartsData(params) {
  let query = buildDateQuery(params);
  if (params?.frameworkFilter && params.frameworkFilter !== "All") {
    query += query
      ? `&frameworkFilter=${encodeURIComponent(params.frameworkFilter)}`
      : `?frameworkFilter=${encodeURIComponent(params.frameworkFilter)}`;
  }
  if (params?.resultId) {
    query += query
      ? `&resultId=${encodeURIComponent(params.resultId)}`
      : `?resultId=${encodeURIComponent(params.resultId)}`;
  }
  return apiRequest(
    `${ORG_AUDITOR_BASE}/deployment-compliance-charts${query}`,
    true
  );
}

/**
 * Get Internal Auditor Critical Gaps
 * @param {Object} [params] - Query parameters
 * @returns {Promise} Critical gaps data
 */
export async function getInternalAuditorCriticalGaps(params = {}) {
  const { page, limit, search, severityFilter, sortBy, sortOrder } = params;

  const queryParams = new URLSearchParams();
  if (page) queryParams.append("page", page);
  if (limit) queryParams.append("limit", limit);
  if (search) queryParams.append("search", search);
  if (severityFilter) queryParams.append("severityFilter", severityFilter);
  if (sortBy) queryParams.append("sortBy", sortBy);
  if (sortOrder) queryParams.append("sortOrder", sortOrder);

  const query = queryParams.toString();
  const endpoint = query
    ? `${ORG_AUDITOR_BASE}/critical-gaps?${query}`
    : `${ORG_AUDITOR_BASE}/critical-gaps`;

  return apiRequest(endpoint, true);
}

/**
 * Get Internal Auditor Extra Controls
 * @param {Object} [params] - Query parameters
 * @returns {Promise} Extra controls data
 */
export async function getInternalAuditorExtraControls(params) {
  const query = new URLSearchParams(params).toString();
  const endpoint = query
    ? `${ORG_AUDITOR_BASE}/extra-controls?${query}`
    : `${ORG_AUDITOR_BASE}/extra-controls`;

  return apiRequest(endpoint, true);
}

/**
 * Get Organization Admin Dashboard Analytics
 * @param {Object} [params] - Query parameters (startDate, endDate, frameworkId, etc)
 * @returns {Promise} Dashboard analytics data
 */
export async function getOrganizationAdminDashboardAnalytics(params) {
  const dateQuery = buildDateQuery(params);
  const frameworkQuery = buildFrameworkQuery(params?.frameworkId);

  let queryString = dateQuery;
  if (frameworkQuery) {
    queryString += queryString
      ? frameworkQuery.replace("?", "&")
      : frameworkQuery;
  }

  return apiRequest(`${ORG_ADMIN_BASE}/analytics${queryString}`, true);
}

/**
 * Get Internal Expert Dashboard Analytics
 * @param {{ startDate?: string, endDate?: string }} [dateRange]
 * @returns {Promise} Dashboard analytics data
 */
export async function getInternalExpertDashboardAnalytics(dateRange) {
  return apiRequest(
    `${ORG_EXPERT_BASE}/analytics${buildDateQuery(dateRange)}`,
    true
  );
}

/**
 * Trigger Compliance Agent Evaluate All
 * @returns {Promise} Success message
 */
export async function triggerComplianceAgentEvaluateAll() {
  return apiRequest("/compliance-agent/evaluate-all", { method: "POST" }, true);
}

/**
 * Trigger Compliance Agent Evaluate By Id
 * @returns {Promise} Success message
 */
export async function triggerComplianceAgentEvaluateById(dd_id) {
  return apiRequest(
    `/compliance-agent/evaluate/${dd_id}`,
    { method: "POST" },
    true
  );
}

/**
 * Get expert dashboard analytics from framework-service
 * @param {{ startDate?: string, endDate?: string }} [dateRange]
 */
export function getExpertDashboardAnalytics(dateRange) {
  const params = new URLSearchParams();
  if (dateRange?.startDate) params.set("startDate", dateRange.startDate);
  if (dateRange?.endDate) params.set("endDate", dateRange.endDate);
  const queryString = params.toString() ? `?${params.toString()}` : "";

  return apiRequest(`${EXPERT_BASE}/analytics${queryString}`, true);
}

/**
 * Submit Reviewer Feedback for a Deployment Point
 */
export async function submitReviewerFeedback(
  analysisId,
  sectionId,
  controlId,
  dpId,
  payload,
  resultId
) {
  const query = resultId ? `?resultId=${encodeURIComponent(resultId)}` : "";
  return apiRequest(
    `${ORG_AUDITOR_BASE}/compliance/${analysisId}/sections/${sectionId}/controls/${controlId}/dps/${dpId}/feedback${query}`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    true
  );
}
