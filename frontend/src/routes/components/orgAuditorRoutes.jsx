/* eslint-disable react-refresh/only-export-components */
import { createProtectedRoutes } from "../utils/routeFactory";
import {
  AssignedFrameworkDetails,
  AssignedFrameworks,
  DeploymentPackageAnalysis,
  FrameworkHealthAndCompliance,
  DeploymentCompliance,
  DeploymentFrameworkDetail,
  ExtraControls,
  CriticalGaps,
  OverallProtection,
  Profiles,
  CommonDashboard,
  RequestedDeploymentFramework,
} from "../utils/routeImports";
import { ROUTE_PATHS } from "../constants/route.constant";

const orgAuditorRoutes = createProtectedRoutes([
  {
    key: "dashboard",
    path: ROUTE_PATHS.DASHBOARD,
    component: CommonDashboard,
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
  {
    key: "requested-deployment-frameworks",
    path: ROUTE_PATHS.REQUESTED_DEPLOYMENT_FRAMEWORKS,
    component: RequestedDeploymentFramework,
  },
  {
    key: "deployment-framework-detail",
    path: ROUTE_PATHS.REQUESTED_DEPLOYMENT_FRAMEWORK_DETAILS,
    component: DeploymentFrameworkDetail,
  },
  {
    key: "comparison-and-gap-analysis",
    path: ROUTE_PATHS.REQUESTED_DEPLOYMENT_PACKAGE_ANALYSIS,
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
]);

export default orgAuditorRoutes;
