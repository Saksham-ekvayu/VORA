import { apiRequest, buildQueryString } from "./apiService";

const ACCESS_BASE = "/framework-category-service/framework-category-access";
const ASSIGNMENT_BASE = "/assignment-frameworks";

/**
 * Get admin framework access (all statuses)
 */
export function getAdminFrameworkAccess({
  page = 1,
  limit = 10,
  search = "",
  status = "",
  sortBy = "createdAt",
  sortOrder = "desc",
  frameworkCode = "",
} = {}) {
  const qs = buildQueryString({
    page,
    limit,
    search,
    status,
    sortBy,
    sortOrder,
    frameworkCode,
  });
  return apiRequest(`${ACCESS_BASE}${qs}`, true);
}

/**
 * Revoke framework access
 */
export function revokeFrameworkAccess(expertId, frameworkId) {
  return apiRequest(
    `${ACCESS_BASE}/revoke/${expertId}/${frameworkId}`,
    {
      method: "PUT",
    },
    true
  );
}

/**
 * Delete framework access record
 */
export function deleteFrameworkAccess(accessId) {
  return apiRequest(
    `${ACCESS_BASE}/${accessId}`,
    {
      method: "DELETE",
    },
    true
  );
}

/**
 * Approve framework access request
 */
export function approveFrameworkAccessRequest(requestId) {
  return apiRequest(
    `${ACCESS_BASE}/approve/${requestId}`,
    {
      method: "PUT",
    },
    true
  );
}

/**
 * Reject framework access request
 */
export function rejectFrameworkAccessRequest(requestId) {
  return apiRequest(
    `${ACCESS_BASE}/reject/${requestId}`,
    {
      method: "PUT",
    },
    true
  );
}

/**
 * Request framework access
 */
export function requestFrameworkAccess(frameworkId) {
  return apiRequest(
    `${ACCESS_BASE}/${frameworkId}/request`,
    {
      method: "POST",
    },
    true
  );
}

/**
 * Assign framework access directly (supports multiple frameworks)
 */
export function assignFrameworkAccess(expertId, frameworkCategoryIds) {
  return apiRequest(
    `${ACCESS_BASE}/assign`,
    {
      method: "POST",
      body: JSON.stringify({
        expertId,
        frameworkCategoryIds: Array.isArray(frameworkCategoryIds)
          ? frameworkCategoryIds
          : [frameworkCategoryIds],
      }),
    },
    true
  );
}

/**
 * Get framework assignments list
 */
export function getFrameworkAssignments({
  page = 1,
  limit = 10,
  search = "",
  sortBy = "createdAt",
  sortOrder = "desc",
  assignmentStatus = "",
  subscriptionStatus = "",
  tenantId = "",
} = {}) {
  const qs = buildQueryString({
    page,
    limit,
    search,
    sortBy,
    sortOrder,
    assignmentStatus,
    subscriptionStatus,
    tenantId,
  });
  return apiRequest(`${ASSIGNMENT_BASE}/assignments${qs}`, true);
}

/**
 * Get approved frameworks from category-service local replica
 */
export function getApprovedFrameworksForAssignment({
  page = 1,
  limit = 10,
  search = "",
  approvalStatus = "",
  sortBy = "",
  sortOrder = "",
} = {}) {
  const qs = buildQueryString({
    page,
    limit,
    search,
    approvalStatus,
    sortBy,
    sortOrder,
  });
  return apiRequest(`/framework/all-frameworks${qs}`, true);
}

/**
 * Assign frameworks to organization
 */
export function assignFrameworksToOrganizations(
  organizationId,
  tenantId,
  frameworkIds,
  subscriptionPeriod
) {
  return apiRequest(
    `${ASSIGNMENT_BASE}/assign-framework-to-organization`,
    {
      method: "POST",
      body: JSON.stringify({
        organizationId,
        tenantId,
        frameworkIds: Array.isArray(frameworkIds)
          ? frameworkIds
          : [frameworkIds],
        subscriptionStartsAt: subscriptionPeriod?.startsAt,
        subscriptionEndsAt: subscriptionPeriod?.endsAt,
      }),
    },
    true
  );
}

/**
 * Renew framework subscription
 */
export function renewFrameworkSubscription(
  assignmentId,
  { startsAt, endsAt, reason }
) {
  return apiRequest(
    `${ASSIGNMENT_BASE}/assignments/${assignmentId}/renew-subscription`,
    {
      method: "PATCH",
      body: JSON.stringify({
        subscriptionStartsAt: startsAt,
        subscriptionEndsAt: endsAt,
        reason,
      }),
    },
    true
  );
}

/**
 * Revoke framework assignment
 */
export function revokeFrameworkAssignment(organizationId, frameworkId) {
  return apiRequest(
    `${ASSIGNMENT_BASE}/assignments/${frameworkId}/${organizationId}/revoke`,
    {
      method: "PATCH",
    },
    true
  );
}

/**
 * Delete framework assignment
 */
export function deleteFrameworkAssignment(assignmentId) {
  return apiRequest(
    `${ASSIGNMENT_BASE}/assignments/${assignmentId}`,
    {
      method: "DELETE",
    },
    true
  );
}

/**
 * Get framework access list by user (expert) ID.
 * Returns a curried function so useTableData can call it with pagination params.
 */
export function getFrameworkAccessByUserId(userId) {
  return function ({
    page = 1,
    limit = 10,
    sortBy = "createdAt",
    sortOrder = "desc",
    status = "",
    search = "",
  } = {}) {
    const qs = buildQueryString({
      page,
      limit,
      sortBy,
      sortOrder,
      status,
      search,
    });
    return apiRequest(`${ACCESS_BASE}/user/${userId}${qs}`, true);
  };
}
