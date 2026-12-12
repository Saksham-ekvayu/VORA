import { apiRequest, buildQueryString } from "./apiService";

const BASE_PATH = "/admin/organizations";

/**
 * Get all organizations
 */
export function getAllOrganizations({
  page = 1,
  limit = 10,
  search = "",
  sortBy = "",
  sortOrder = "",
  isActive = "",
} = {}) {
  const qs = buildQueryString({
    page,
    limit,
    search,
    sortBy,
    sortOrder,
    isActive,
  });
  return apiRequest(`${BASE_PATH}${qs}`, true);
}

/**
 * Get organization by ID
 */
export function getOrganizationById(organizationId, paramsObj = {}) {
  return apiRequest(
    `${BASE_PATH}/${organizationId}${buildQueryString(paramsObj)}`,
    true
  );
}

/**
 * Create organization
 */
export function createOrganization(organizationData) {
  return apiRequest(
    BASE_PATH,
    {
      method: "POST",
      body: JSON.stringify(organizationData),
    },
    true
  );
}

/**
 * Update organization
 */
export function updateOrganization(organizationId, organizationData) {
  return apiRequest(
    `${BASE_PATH}/${organizationId}`,
    {
      method: "PATCH",
      body: JSON.stringify(organizationData),
    },
    true
  );
}

/**
 * Toggle organization status
 */
export function toggleOrganizationStatus(organizationId) {
  return apiRequest(
    `${BASE_PATH}/${organizationId}/toggle-status`,
    {
      method: "PATCH",
    },
    true
  );
}

/**
 * Delete organization
 */
export function deleteOrganization(organizationId) {
  return apiRequest(
    `${BASE_PATH}/${organizationId}`,
    {
      method: "DELETE",
    },
    true
  );
}

export default {
  getAllOrganizations,
  getOrganizationById,
  createOrganization,
  updateOrganization,
  toggleOrganizationStatus,
  deleteOrganization,
};
