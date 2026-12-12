import { apiRequest, buildQueryString } from "./apiService";

const DEPLOYMENT_DOCUMENT_BASE = "/deployment-documents";

/**
 * Get all tenant-scoped deployment documents (evidences)
 */
export function getAllDeploymentDocuments({
  page = 1,
  limit = 10,
  search = "",
  sortBy = "createdAt",
  sortOrder = "desc",
} = {}) {
  const qs = buildQueryString({ page, limit, search, sortBy, sortOrder });
  return apiRequest(`${DEPLOYMENT_DOCUMENT_BASE}${qs}`, true);
}

/**
 * Get deployment document (evidence) by ID
 */
export function getDeploymentDocumentById(id) {
  return apiRequest(`${DEPLOYMENT_DOCUMENT_BASE}/${id}`, true);
}

/**
 * Download deployment document (evidence) file by document ID
 */
export async function downloadDeploymentDocument(id, fileName) {
  const blob = await apiRequest(
    `${DEPLOYMENT_DOCUMENT_BASE}/${id}/download`,
    {
      method: "GET",
      responseType: "blob",
    },
    true
  );

  const url = globalThis.URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = fileName || "evidence";
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  globalThis.URL.revokeObjectURL(url);
}
