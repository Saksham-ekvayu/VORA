import { apiRequest, buildQueryString } from "./apiService";

const CATEGORY_BASE = "/framework-categories";
const ACCESS_BASE = "/framework-category-service/framework-category-access";

/**
 * Get admin framework category
 */
export function getAdminFrameworkCategory({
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
  return apiRequest(`${CATEGORY_BASE}${qs}`, true);
}

/**
 * Create framework category
 */
export function createFrameworkCategory(categoryData) {
  return apiRequest(
    `${CATEGORY_BASE}`,
    {
      method: "POST",
      body: JSON.stringify(categoryData),
    },
    true
  );
}

/**
 * Update framework category
 */
export function updateFrameworkCategory(categoryId, categoryData) {
  return apiRequest(
    `${CATEGORY_BASE}/${categoryId}`,
    {
      method: "PUT",
      body: JSON.stringify(categoryData),
    },
    true
  );
}

/**
 * Toggle framework category status
 */
export function toggleFrameworkCategoryStatus(categoryId) {
  return apiRequest(
    `${CATEGORY_BASE}/${categoryId}/toggle-status`,
    {
      method: "PATCH",
    },
    true
  );
}

/**
 * Delete framework category
 */
export function deleteFrameworkCategory(categoryId) {
  return apiRequest(
    `${CATEGORY_BASE}/${categoryId}`,
    {
      method: "DELETE",
    },
    true
  );
}

/**
 * Get available frameworks category access
 */
export function getFrameworkCategoryAccess({
  page = 1,
  limit = 10,
  search = "",
  sortBy = "",
  sortOrder = "",
} = {}) {
  const qs = buildQueryString({ page, limit, search, sortBy, sortOrder });
  return apiRequest(`${ACCESS_BASE}/my-access${qs}`, true);
}
