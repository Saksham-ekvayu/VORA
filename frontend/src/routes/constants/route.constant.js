/**
 * Centralized frontend route constants.
 *
 * ROUTE_PATHS: React Router route declarations.
 * ROUTES: Navigation destinations and dynamic route builders.
 *
 * API endpoints must remain in service-specific constants.
 */

import { isOrgExpert } from "../../utils/commonUtils.js";

export const encodeParam = (value) => encodeURIComponent(String(value));

export const withQuery = (pathname, query = {}) => {
  const params = new URLSearchParams();

  Object.entries(query).forEach(([key, value]) => {
    if (value === undefined || value === null || value === "") return;

    if (Array.isArray(value)) {
      value.forEach((item) => params.append(key, String(item)));
    } else {
      params.set(key, String(value));
    }
  });

  const search = params.toString();
  return search ? `${pathname}?${search}` : pathname;
};

export const ROUTE_PATHS = Object.freeze({
  ROOT: "/",
  INBOX: "/my-workspace/inbox",
  FRAMEWORK_TRACKING: "/my-workspace/framework-tracking",
  FRAMEWORK_TRACKING_DETAILS: "/my-workspace/framework-tracking/:id",
  DASHBOARD: "/dashboard",

  // Authentication
  AUTH_LOGIN: "/auth/login",
  AUTH_FORGOT_PASSWORD: "/auth/forgot-password",
  AUTH_RESET_PASSWORD: "/auth/reset-password",
  AUTH_CHANGE_PASSWORD: "/auth/change-password",

  // Common
  MY_PROFILE: "/my-profile",
  MY_PROFILE_SETTINGS: "/my-profile/settings",
  MY_PROFILE_MFA: "/my-profile/settings/mfa",
  NOTIFICATIONS: "/my-workspace/notifications",
  ICON_GALLERY: "/icons",

  // Profiles
  PROFILES: "/profiles",
  PROFILE_DETAILS: "/profiles/:id",

  // Organizations
  ORGANIZATIONS: "/organizations",
  ORGANIZATION_DETAILS: "/organizations/:id",

  // Framework management
  FRAMEWORKS: "/frameworks",
  FRAMEWORK_DETAILS: "/frameworks/:id",
  FRAMEWORK_CATEGORIES: "/framework-categories",
  FRAMEWORK_CATEGORY_ACCESS: "/framework-category-access",
  FRAMEWORK_ASSIGNMENTS: "/framework-assignments",

  // Deployment frameworks
  DEPLOYMENT_FRAMEWORKS: "/deployment-frameworks",
  DEPLOYMENT_FRAMEWORK_DETAILS: "/deployment-frameworks/:id",
  DEPLOYMENT_PACKAGE_ANALYSIS:
    "/deployment-frameworks/:id/deployment-package-analysis",

  // Assigned frameworks
  ASSIGNED_FRAMEWORKS: "/assigned-frameworks",
  ASSIGNED_FRAMEWORK_DETAILS: "/assigned-frameworks/:id",

  // Requested deployment frameworks
  REQUESTED_DEPLOYMENT_FRAMEWORKS: "/requested-deployment-frameworks",
  REQUESTED_DEPLOYMENT_FRAMEWORK_DETAILS:
    "/requested-deployment-frameworks/:id",
  REQUESTED_DEPLOYMENT_PACKAGE_ANALYSIS:
    "/requested-deployment-frameworks/:id/deployment-package-analysis",

  // Compliance dashboard
  COMPLIANCE_DASHBOARD: "/compliance-dashboard",
  DEPLOYMENT_COMPLIANCE: "/compliance-dashboard/deployment-compliance",
  EXTRA_CONTROLS: "/compliance-dashboard/extra-controls",
  CRITICAL_GAPS: "/compliance-dashboard/critical-gaps",
  OVERALL_PROTECTION: "/compliance-dashboard/overall-protection",

  // Evidence collector
  EVIDENCE_COLLECTOR_MONITORING: "/evidence-collector-monitoring",
  EVIDENCE_COLLECTOR_SETUP: "/evidence-collector-setup",
  EVIDENCES: "/evidence-collector/evidences",
  EVIDENCE_DETAILS: "/evidence-collector/evidences/:id",
});

const profileRoutes = Object.freeze({
  list: ROUTE_PATHS.PROFILES,
  byRole: (role) => withQuery(ROUTE_PATHS.PROFILES, { role }),
  details: (id) => `/profiles/${encodeParam(id)}`,
  myProfile: ROUTE_PATHS.MY_PROFILE,
  settings: ROUTE_PATHS.MY_PROFILE_SETTINGS,
  mfa: ROUTE_PATHS.MY_PROFILE_MFA,
});

const organizationRoutes = Object.freeze({
  list: ROUTE_PATHS.ORGANIZATIONS,
  details: (id) => `/organizations/${encodeParam(id)}`,
});

const frameworkRoutes = Object.freeze({
  list: ROUTE_PATHS.FRAMEWORKS,
  approved: () =>
    withQuery(ROUTE_PATHS.FRAMEWORKS, {
      approvalStatus: "approved",
    }),
  byApprovalStatus: (status) =>
    withQuery(ROUTE_PATHS.FRAMEWORKS, {
      approvalStatus: status,
    }),
  details: (id) => `/frameworks/${encodeParam(id)}`,
  categories: ROUTE_PATHS.FRAMEWORK_CATEGORIES,
  categoriesByAccessStatus: (status) =>
    withQuery(ROUTE_PATHS.FRAMEWORK_CATEGORIES, {
      accessStatus: status,
    }),
  categoryAccess: ROUTE_PATHS.FRAMEWORK_CATEGORY_ACCESS,
  assignments: ROUTE_PATHS.FRAMEWORK_ASSIGNMENTS,
});

const deploymentFrameworkRoutes = Object.freeze({
  list: ROUTE_PATHS.DEPLOYMENT_FRAMEWORKS,
  details: (id) => `/deployment-frameworks/${encodeParam(id)}`,
  analysis: (id, query = {}) =>
    withQuery(
      `/deployment-frameworks/${encodeParam(id)}/deployment-package-analysis`,
      query
    ),
  packageAnalysis: (id, query = {}) =>
    withQuery(
      `/deployment-frameworks/${encodeParam(id)}/deployment-package-analysis`,
      query
    ),
});

const requestedDeploymentFrameworkRoutes = Object.freeze({
  list: ROUTE_PATHS.REQUESTED_DEPLOYMENT_FRAMEWORKS,
  details: (id) => `/requested-deployment-frameworks/${encodeParam(id)}`,
  analysis: (id, query = {}) =>
    withQuery(
      `/requested-deployment-frameworks/${encodeParam(id)}/deployment-package-analysis`,
      query
    ),
  packageAnalysis: (id, query = {}) =>
    withQuery(
      `/requested-deployment-frameworks/${encodeParam(id)}/deployment-package-analysis`,
      query
    ),
  byReviewStatus: (status) =>
    withQuery(ROUTE_PATHS.REQUESTED_DEPLOYMENT_FRAMEWORKS, {
      requestReviewStatus: status,
    }),
});

const assignedFrameworkRoutes = Object.freeze({
  list: ROUTE_PATHS.ASSIGNED_FRAMEWORKS,
  details: (id) => `/assigned-frameworks/${encodeParam(id)}`,
});

export const getDeploymentFrameworkRoutesByRole = (role) =>
  isOrgExpert(role)
    ? requestedDeploymentFrameworkRoutes
    : deploymentFrameworkRoutes;

const complianceRoutes = Object.freeze({
  dashboard: ROUTE_PATHS.COMPLIANCE_DASHBOARD,
  deployment: ROUTE_PATHS.DEPLOYMENT_COMPLIANCE,
  extraControls: ROUTE_PATHS.EXTRA_CONTROLS,
  criticalGaps: ROUTE_PATHS.CRITICAL_GAPS,
  overallProtection: ROUTE_PATHS.OVERALL_PROTECTION,
});

const evidenceCollectorRoutes = Object.freeze({
  monitoring: ROUTE_PATHS.EVIDENCE_COLLECTOR_MONITORING,
  setup: ROUTE_PATHS.EVIDENCE_COLLECTOR_SETUP,
  evidences: ROUTE_PATHS.EVIDENCES,
  evidenceDetails: (id) => `/evidence-collector/evidences/${encodeParam(id)}`,
});

export const ROUTES = Object.freeze({
  root: ROUTE_PATHS.ROOT,
  inbox: ROUTE_PATHS.INBOX,
  inboxActivity: `${ROUTE_PATHS.INBOX}?tab=activity`,
  frameworkTracking: ROUTE_PATHS.FRAMEWORK_TRACKING,
  frameworkTrackingDetails: (id) =>
    `/my-workspace/framework-tracking/${encodeParam(id)}`,
  dashboard: ROUTE_PATHS.DASHBOARD,

  auth: Object.freeze({
    login: ROUTE_PATHS.AUTH_LOGIN,
    forgotPassword: ROUTE_PATHS.AUTH_FORGOT_PASSWORD,
    resetPassword: ROUTE_PATHS.AUTH_RESET_PASSWORD,
    changePassword: ROUTE_PATHS.AUTH_CHANGE_PASSWORD,
  }),

  profile: profileRoutes,
  profiles: profileRoutes,

  notifications: ROUTE_PATHS.NOTIFICATIONS,
  iconGallery: ROUTE_PATHS.ICON_GALLERY,

  organizations: organizationRoutes,
  organization: organizationRoutes,

  frameworks: frameworkRoutes,
  framework: frameworkRoutes,

  deploymentFrameworks: Object.freeze({
    ...deploymentFrameworkRoutes,
    byRole: (role) => getDeploymentFrameworkRoutesByRole(role),
    analysisByRole: (role, id, query = {}) =>
      getDeploymentFrameworkRoutesByRole(role).packageAnalysis(id, query),
    detailsByRole: (role, id) =>
      getDeploymentFrameworkRoutesByRole(role).details(id),
    listByRole: (role) => getDeploymentFrameworkRoutesByRole(role).list,
  }),
  assignedFrameworks: assignedFrameworkRoutes,
  requestedDeploymentFrameworks: requestedDeploymentFrameworkRoutes,

  compliance: complianceRoutes,
  evidenceCollector: evidenceCollectorRoutes,
});

export const AUTH_ENDPOINTS = Object.freeze({
  LOGIN: ROUTE_PATHS.AUTH_LOGIN,
  LOGOUT: "/auth/logout",
  MFA_LOGIN_VERIFY: "/auth/mfa/login-verify",
  MFA_STATUS: "/auth/mfa/status",
  MFA_SETUP: "/auth/mfa/setup",
  MFA_VERIFY_SETUP: "/auth/mfa/verify-setup",
  MFA_DISABLE: "/auth/mfa/disable",
  MFA_RECOVERY_REGENERATE: "/auth/mfa/recovery-codes/regenerate",
  VERIFY_OTP: "/auth/verify-otp",
  FORGOT_PASSWORD: ROUTE_PATHS.AUTH_FORGOT_PASSWORD,
  RESET_PASSWORD: ROUTE_PATHS.AUTH_RESET_PASSWORD,
  RESEND_OTP: "/auth/resend-otp",
  CHANGE_PASSWORD: ROUTE_PATHS.AUTH_CHANGE_PASSWORD,
  VERIFY_EMAIL: "/auth/verify-email",
});

export const PUBLIC_AUTH_ENDPOINTS = Object.freeze([
  AUTH_ENDPOINTS.LOGIN,
  AUTH_ENDPOINTS.MFA_LOGIN_VERIFY,
  AUTH_ENDPOINTS.VERIFY_OTP,
  AUTH_ENDPOINTS.RESEND_OTP,
  AUTH_ENDPOINTS.FORGOT_PASSWORD,
  AUTH_ENDPOINTS.RESET_PASSWORD,
  AUTH_ENDPOINTS.VERIFY_EMAIL,
]);
