import { apiRequest, buildQueryString } from "./apiService";

const ASSIGNMENT_BASE = "/assignment-frameworks";

/**
 * Get frameworks assigned to the organization by admin
 */
export function getAssignmentFrameworks({
  page = 1,
  limit = 10,
  search = "",
  sortBy = "createdAt",
  sortOrder = "desc",
  assignmentStatus = "",
  finalizationStatus = "",
} = {}) {
  const qs = buildQueryString({
    page,
    limit,
    search,
    sortBy,
    sortOrder,
    assignmentStatus,
    finalizationStatus,
  });
  return apiRequest(`${ASSIGNMENT_BASE}/assignments${qs}`, true);
}

/**
 * Get framework by ID
 */
export function getAssignedFrameworksById(id) {
  return apiRequest(`${ASSIGNMENT_BASE}/assignments/${id}`, true);
}

export function getDeploymentAssignmentOptions() {
  return apiRequest(`${ASSIGNMENT_BASE}/assignments/deployment-options`, true);
}

export function updateAssignmentAuditor(id, auditorId, reason) {
  return apiRequest(
    `${ASSIGNMENT_BASE}/assignments/${id}/auditor`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ auditorId, reason }),
    },
    true
  );
}

export function updateAssignmentExpert(id, expertId, reason) {
  return apiRequest(
    `${ASSIGNMENT_BASE}/assignments/${id}/expert`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ expertId, reason }),
    },
    true
  );
}

export function updateAssignmentItAdmin(id, itAdminId, reason) {
  return apiRequest(
    `${ASSIGNMENT_BASE}/assignments/${id}/it-admin`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ itAdminId, reason }),
    },
    true
  );
}

export function updateAssignmentOrgFrameworkSpecialist(
  id,
  orgFrameworkSpecialistId,
  reason
) {
  return apiRequest(
    `${ASSIGNMENT_BASE}/assignments/${id}/org-framework-specialist`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ orgFrameworkSpecialistId, reason }),
    },
    true
  );
}

export async function downloadAssignedFrameworkReport(
  id,
  fileVersion,
  fileName
) {
  const query = fileVersion
    ? `?${new URLSearchParams({ fileVersion }).toString()}`
    : "";
  const blob = await apiRequest(
    `${ASSIGNMENT_BASE}/assignments/${id}/report${query}`,
    { method: "GET", responseType: "blob" },
    true
  );

  const url = globalThis.URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download =
    fileName || `assigned_framework_${fileVersion || "current"}_report.pdf`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  globalThis.URL.revokeObjectURL(url);
}

/**
 * Update deployment framework control
 */
export function updateAssignmentFrameworkControl(
  id,
  fileVersion,
  controlId,
  data
) {
  const targetControlId = data !== undefined ? controlId : fileVersion;
  const payload = data !== undefined ? data : controlId;
  return apiRequest(
    `${ASSIGNMENT_BASE}/${id}/controls/${targetControlId}`,
    {
      method: "PUT",
      body: JSON.stringify(payload),
    },
    true
  );
}

/**
 * Delete deployment framework control
 */
export function deleteAssignmentFrameworkControl(id, fileVersion, controlId) {
  const targetControlId = controlId !== undefined ? controlId : fileVersion;
  return apiRequest(
    `${ASSIGNMENT_BASE}/${id}/controls/${targetControlId}`,
    {
      method: "DELETE",
    },
    true
  );
}

/**
 * Add deployment framework control
 */
export function addAssignmentFrameworkControl(id, fileVersion, data) {
  const payload = data !== undefined ? data : fileVersion;
  return apiRequest(
    `${ASSIGNMENT_BASE}/${id}/controls`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
    true
  );
}

/**
 * Update control applicability for one or multiple controls
 */
export function updateAssignmentFrameworkControlApplicability(
  id,
  fileVersion,
  controlIds,
  isApplicable
) {
  const targetControlIds =
    isApplicable !== undefined ? controlIds : fileVersion;
  const targetIsApplicable =
    isApplicable !== undefined ? isApplicable : controlIds;
  return apiRequest(
    `${ASSIGNMENT_BASE}/${id}/controls/applicability`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        controlIds: targetControlIds,
        is_applicable: targetIsApplicable,
      }),
    },
    true
  );
}

/**
 * Update control weightage in a file version
 */
export function updateAssignmentFrameworkControlWeightage(
  id,
  fileVersion,
  controlId,
  weightage
) {
  const targetControlId = weightage !== undefined ? controlId : fileVersion;
  const targetWeightage = weightage !== undefined ? weightage : controlId;
  return apiRequest(
    `${ASSIGNMENT_BASE}/${id}/controls/${targetControlId}/weightage`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ weightage: targetWeightage }),
    },
    true
  );
}

export function finalizeAssignmentFramework(id) {
  return apiRequest(
    `${ASSIGNMENT_BASE}/assignments/${id}/finalize`,
    {
      method: "PATCH",
    },
    true
  );
}

export function approveAssignmentFinalization(id) {
  return apiRequest(
    `${ASSIGNMENT_BASE}/assignments/${id}/approve-finalization`,
    { method: "PATCH" },
    true
  );
}

export default {
  getAssignmentFrameworks,
  getAssignedFrameworksById,
  getDeploymentAssignmentOptions,
  updateAssignmentAuditor,
  downloadAssignedFrameworkReport,
  updateAssignmentFrameworkControl,
  deleteAssignmentFrameworkControl,
  addAssignmentFrameworkControl,
  updateAssignmentFrameworkControlApplicability,
  updateAssignmentFrameworkControlWeightage,
  finalizeAssignmentFramework,
  approveAssignmentFinalization,
};
