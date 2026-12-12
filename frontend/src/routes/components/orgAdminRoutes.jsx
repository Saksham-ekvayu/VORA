/* eslint-disable react-refresh/only-export-components */
import { createProtectedRoutes } from "../utils/routeFactory";
import {
  AssignedFrameworkDetails,
  AssignedFrameworks,
  DeploymentPackageAnalysis,
  OrgAdminDashboard,
  DeploymentFramework,
  DeploymentFrameworkDetail,
  EvidenceCollectorSetup,
  EvidenceCollectorMonitoring,
  Evidences,
  EvidenceDetails,
  Profiles,
  UserDetails,
  FrameworkHealthAndCompliance,
  DeploymentCompliance,
  ExtraControls,
  CriticalGaps,
  OverallProtection,
} from "../utils/routeImports";
import { ROUTE_PATHS } from "../constants/route.constant";

const orgAdminRoutes = createProtectedRoutes([
  {
    key: "dashboard",
    path: ROUTE_PATHS.DASHBOARD,
    component: OrgAdminDashboard,
  },
  {
    key: "compliance-dashboard",
    path: ROUTE_PATHS.COMPLIANCE_DASHBOARD,
    component: FrameworkHealthAndCompliance,
  },
  {
    key: "compliance-report",
    path: ROUTE_PATHS.DEPLOYMENT_COMPLIANCE,
    component: DeploymentCompliance,
  },
  {
    key: "extra-controls",
    path: ROUTE_PATHS.EXTRA_CONTROLS,
    component: ExtraControls,
  },
  {
    key: "critical-gaps",
    path: ROUTE_PATHS.CRITICAL_GAPS,
    component: CriticalGaps,
  },
  {
    key: "overall-protection",
    path: ROUTE_PATHS.OVERALL_PROTECTION,
    component: OverallProtection,
  },
  { key: "profiles", path: ROUTE_PATHS.PROFILES, component: Profiles },
  { key: "profile", path: ROUTE_PATHS.PROFILE_DETAILS, component: UserDetails },
  {
    key: "deployment-frameworks",
    path: ROUTE_PATHS.DEPLOYMENT_FRAMEWORKS,
    component: DeploymentFramework,
  },
  {
    key: "deployment-framework-detail",
    path: ROUTE_PATHS.DEPLOYMENT_FRAMEWORK_DETAILS,
    component: DeploymentFrameworkDetail,
  },
  {
    key: "comparison-and-gap-analysis",
    path: ROUTE_PATHS.DEPLOYMENT_PACKAGE_ANALYSIS,
    component: DeploymentPackageAnalysis,
  },
  {
    key: "assigned-frameworks",
    path: ROUTE_PATHS.ASSIGNED_FRAMEWORKS,
    component: AssignedFrameworks,
  },
  {
    key: "assigned-frameworks-detail",
    path: ROUTE_PATHS.ASSIGNED_FRAMEWORK_DETAILS,
    component: AssignedFrameworkDetails,
  },
  {
    key: "evidence-collector-monitoring",
    path: ROUTE_PATHS.EVIDENCE_COLLECTOR_MONITORING,
    component: EvidenceCollectorMonitoring,
  },
  {
    key: "evidence-collector-setup",
    path: ROUTE_PATHS.EVIDENCE_COLLECTOR_SETUP,
    component: EvidenceCollectorSetup,
  },
  {
    key: "evidences",
    path: ROUTE_PATHS.EVIDENCES,
    component: Evidences,
  },
  {
    key: "evidence-details",
    path: ROUTE_PATHS.EVIDENCE_DETAILS,
    component: EvidenceDetails,
  },
]);

export default orgAdminRoutes;
