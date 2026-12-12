/**
 * Centralized Route Imports
 * Eliminates duplicate lazy imports across all route files
 * Reduces duplication by ~60%
 */

import { lazy } from "react";

// Dashboard Pages
export const SuperAdminDashboard = lazy(
  () => import("@/pages/dashboard-management/SuperAdminDashboard")
);
export const GlobalExpertDashboard = lazy(
  () => import("@/pages/dashboard-management/GlobalExpertDashboard")
);
export const OrgAdminDashboard = lazy(
  () => import("@/pages/dashboard-management/OrgAdminDashboard")
);
export const FrameworkHealthAndCompliance = lazy(
  () => import("@/pages/dashboard-management/FrameworkHealthAndCompliance")
);
export const DeploymentCompliance = lazy(
  () => import("@/pages/dashboard-management/DeploymentCompliance")
);
export const CommonDashboard = lazy(
  () => import("@/pages/dashboard-management/CommonDashboard")
);
export const ExtraControls = lazy(
  () => import("@/pages/dashboard-management/ExtraControls")
);
export const CriticalGaps = lazy(
  () => import("@/pages/dashboard-management/CriticalGaps")
);
export const OverallProtection = lazy(
  () => import("@/pages/dashboard-management/OverallProtection")
);
export const EvidenceCollectorMonitoring = lazy(
  () =>
    import("@/pages/evidence-collector-management/EvidenceCollectorMonitoring")
);
export const EvidenceCollectorSetup = lazy(
  () => import("@/pages/evidence-collector-management/EvidenceCollectorSetup")
);
export const Evidences = lazy(
  () => import("@/pages/evidence-collector-management/Evidences")
);
export const EvidenceDetails = lazy(
  () => import("@/pages/evidence-collector-management/EvidenceDetails")
);

// Profile Pages
export const Profiles = lazy(
  () => import("@/pages/profile-management/Profiles")
);
export const UserDetails = lazy(
  () => import("@/pages/profile-management/UserDetails")
);

// Organizations Pages
export const Organizations = lazy(
  () => import("@/pages/organizations-management/Organizations")
);
export const OrganizationDetails = lazy(
  () => import("@/pages/organizations-management/OrganizationDetails")
);

// Framework Pages
export const Framework = lazy(
  () => import("@/pages/framework-management/Framework")
);
export const FrameworkDetail = lazy(
  () => import("@/pages/framework-management/FrameworkDetail")
);
export const FrameworkCategory = lazy(
  () => import("@/pages/framework-management/FrameworkCategory")
);

// Framework Category Access Management Pages
export const Category = lazy(
  () => import("@/pages/framework-category-management/Category")
);
export const FrameworkAccessManage = lazy(
  () => import("@/pages/framework-access-management/FrameworkAccess")
);
export const FrameworkAssignment = lazy(
  () => import("@/pages/framework-assignment-management/FrameworkAssignment")
);

// Deployment Framework Pages
export const DeploymentFramework = lazy(
  () => import("@/pages/deployment-framework-management/DeploymentFramework")
);
export const RequestedDeploymentFramework = lazy(
  () =>
    import("@/pages/deployment-framework-management/RequestedDeploymentFramework")
);
export const DeploymentFrameworkDetail = lazy(
  () =>
    import("@/pages/deployment-framework-management/DeploymentFrameworkDetail")
);
export const DeploymentPackageAnalysis = lazy(
  () =>
    import("@/pages/deployment-framework-management/DeploymentPackageAnalysis")
);
export const AssignedFrameworks = lazy(
  () => import("@/pages/framework-assignment-management/AssignedFrameworks")
);
export const AssignedFrameworkDetails = lazy(
  () =>
    import("@/pages/framework-assignment-management/AssignedFrameworkDetails")
);

// Auth Pages
export const Login = lazy(() => import("@/pages/auth-management/Login"));
export const ForgotPassword = lazy(
  () => import("@/pages/auth-management/ForgotPassword")
);
export const ResetPassword = lazy(
  () => import("@/pages/auth-management/ResetPassword")
);
export const ForceChangePassword = lazy(
  () => import("@/pages/auth-management/ForceChangePassword")
);
