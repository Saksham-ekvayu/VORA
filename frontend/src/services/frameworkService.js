import { apiRequest, buildQueryString } from "./apiService";
import { createWebSocketClient } from "./wsService";

const FRAMEWORK_BASE = "/framework";
const EXTRACTION_BASE = "/extract";

/**
 * Get framework by ID
 */
export function getFrameworkById(id, params = {}) {
  return apiRequest(`${FRAMEWORK_BASE}/${id}${buildQueryString(params)}`, true);
}

export function getFrameworkDetailWS(id) {
  return createWebSocketClient(`${FRAMEWORK_BASE}/${id}/ws`);
}

/**
 * Get all frameworks
 */
export function getAllFrameworks({
  page = 1,
  limit = 10,
  search = "",
  aiStatus = "",
  approvalStatus = "",
  frameworkType = "",
  sortBy = "",
  sortOrder = "",
} = {}) {
  const qs = buildQueryString({
    page,
    limit,
    search,
    aiStatus,
    approvalStatus,
    frameworkType,
    sortBy,
    sortOrder,
  });
  return apiRequest(`${FRAMEWORK_BASE}/all-frameworks${qs}`, true);
}

/**
 * Get available frameworks category
 */
export function getFrameworkCategory({
  page = 1,
  limit = 10,
  search = "",
  sortBy = "",
  sortOrder = "",
  isActive = "",
  accessStatus = "",
} = {}) {
  const qs = buildQueryString({
    page,
    limit,
    search,
    sortBy,
    sortOrder,
    isActive,
    accessStatus,
  });
  return apiRequest(`${FRAMEWORK_BASE}/categories/available${qs}`, true);
}

/**
 * Get existing frameworks to check used categories
 */
export function getExistingFrameworks({
  page = 1,
  limit = 100, // Get more records to check all used categories
  search = "",
  sortBy = "",
  sortOrder = "",
} = {}) {
  const qs = buildQueryString({ page, limit, search, sortBy, sortOrder });
  return apiRequest(`${FRAMEWORK_BASE}/all-frameworks${qs}`, true);
}

/**
 * Upload framework file
 */
export function uploadFramework(formData) {
  return apiRequest(
    `${FRAMEWORK_BASE}/upload`, // Correct API gateway route
    {
      method: "POST",
      body: formData, // FormData object
    },
    true
  );
}

/**
 * Extract framework file by ai
 */
export function extractFramework(frameworkId, fileId) {
  return apiRequest(
    `${EXTRACTION_BASE}/framework/${frameworkId}/files/${fileId}/ai-extract`,
    {
      method: "POST",
    },
    true
  );
}

/**
 * Merge framework file by ai
 */
export function mergeFramework(frameworkId, _mergeExtractionId) {
  return apiRequest(
    `${EXTRACTION_BASE}/framework/${frameworkId}/merge`,
    {
      method: "POST",
    },
    true
  );
}

/**
 * Download framework file
 */
export async function downloadFrameworkFile(frameworkId, fileId, fileName) {
  const blob = await apiRequest(
    `${FRAMEWORK_BASE}/${frameworkId}/files/${fileId}/download`,
    {
      method: "GET",
      responseType: "blob", // 🔥 important
    },
    true
  );

  const url = globalThis.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = fileName || "framework";
  document.body.appendChild(a);
  a.click();
  a.remove();
  globalThis.URL.revokeObjectURL(url);
}

/**
 * Download framework report PDF from backend
 */
export async function downloadFrameworkReportPdf(frameworkId, fileName) {
  const blob = await apiRequest(
    `${FRAMEWORK_BASE}/${frameworkId}/download-report`,
    {
      method: "GET",
      responseType: "blob",
    },
    true
  );

  const url = globalThis.URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = fileName || "framework_report.pdf";
  document.body.appendChild(a);
  a.click();
  a.remove();
  globalThis.URL.revokeObjectURL(url);
}

/**
 * Update framework file
 */
export function updateFramework(frameworkId, formData) {
  return apiRequest(
    `${FRAMEWORK_BASE}/${frameworkId}`, // Correct API gateway route
    {
      method: "PUT",
      body: formData, // FormData object
    },
    true
  );
}

/**
 * Delete framework
 */
export function deleteFramework(frameworkId) {
  return apiRequest(
    `${FRAMEWORK_BASE}/${frameworkId}`, // Correct API gateway route
    {
      method: "DELETE",
    },
    true
  );
}

/**
 * Delete a specific file version
 */
export function deleteFrameworkVersion(frameworkId, versionFileId) {
  const formData = new FormData();
  formData.append(
    "metadata",
    JSON.stringify({ deleteFileIds: [versionFileId] })
  );
  return apiRequest(
    `${FRAMEWORK_BASE}/${frameworkId}`,
    {
      method: "PUT",
      body: formData,
    },
    true
  );
}

export const deleteFrameworkDocument = deleteFrameworkVersion;

/**
 * Approve framework
 */
export function approveFramework(frameworkId) {
  return apiRequest(
    `${FRAMEWORK_BASE}/${frameworkId}/approve`,
    {
      method: "POST",
    },
    true
  );
}

/**
 * Reject framework
 */
export function rejectFramework(frameworkId, rejectionReason) {
  return apiRequest(
    `${FRAMEWORK_BASE}/${frameworkId}/reject`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ rejectionReason }),
    },
    true
  );
}

/**
 * Add a new control to a framework
 * POST /:id/controls
 */
export function addFrameworkControl(frameworkId, ...args) {
  const controlData = args.length === 1 ? args[0] : args[1];
  return apiRequest(
    `${FRAMEWORK_BASE}/${frameworkId}/controls`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(controlData),
    },
    true
  );
}

/**
 * Update a control in a framework
 * PATCH /:id/controls/:controlId
 */
export function updateFrameworkControl(frameworkId, ...args) {
  const [controlId, controlData] =
    args.length === 2 ? args : [args[1], args[2]];
  return apiRequest(
    `${FRAMEWORK_BASE}/${frameworkId}/controls/${controlId}`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(controlData),
    },
    true
  );
}

/**
 * Update a control's weightage in a framework
 * PATCH /:id/controls/:controlId/weightage
 */
export function updateFrameworkControlWeightage(frameworkId, ...args) {
  const [controlId, weightage] = args.length === 2 ? args : [args[1], args[2]];
  return apiRequest(
    `${FRAMEWORK_BASE}/${frameworkId}/controls/${controlId}/weightage`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ weightage }),
    },
    true
  );
}

/**
 * Delete a control from a framework
 * DELETE /:id/controls/:controlId
 */
export function deleteFrameworkControl(frameworkId, ...args) {
  const controlId = args.length === 1 ? args[0] : args[1];
  return apiRequest(
    `${FRAMEWORK_BASE}/${frameworkId}/controls/${controlId}`,
    { method: "DELETE" },
    true
  );
}

// ========================================
// DEPLOYMENT USER APIS (Approved Frameworks Only)
// ========================================

/**
 * Get all approved frameworks for organization users
 */
export function getApprovedFrameworks({
  page = 1,
  limit = 10,
  search = "",
  sortBy = "",
  sortOrder = "",
} = {}) {
  const qs = buildQueryString({ page, limit, search, sortBy, sortOrder });
  return apiRequest(`${FRAMEWORK_BASE}/approved-frameworks${qs}`, true);
}

/**
 * Get approved framework by ID for organization users
 */
export function getApprovedFrameworkById(id) {
  return apiRequest(`${FRAMEWORK_BASE}/approved-frameworks/${id}`, true);
}

/**
 * Update a section in a framework
 * PATCH /:id/sections/:sectionId
 */
export function updateFrameworkSection(frameworkId, ...args) {
  const [sectionId, sectionData] =
    args.length === 2 ? args : [args[1], args[2]];
  return apiRequest(
    `${FRAMEWORK_BASE}/${frameworkId}/sections/${sectionId}`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(sectionData),
    },
    true
  );
}

export default {
  uploadFramework,
  updateFramework,
  downloadFrameworkFile,
  downloadFrameworkReportPdf,
  deleteFramework,
  deleteFrameworkVersion,
  deleteFrameworkDocument,
  approveFramework,
  rejectFramework,
  addFrameworkControl,
  deleteFrameworkControl,
  updateFrameworkControl,
  updateFrameworkControlWeightage,
  updateFrameworkSection,
  getApprovedFrameworks,
  getApprovedFrameworkById,
  getFrameworkDetailWS,
};
