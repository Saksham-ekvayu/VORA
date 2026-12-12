/* eslint-disable react-refresh/only-export-components */
import { Navigate } from "react-router-dom";
import { createProtectedRoutes } from "../utils/routeFactory";
import {
  EvidenceCollectorMonitoring,
  EvidenceCollectorSetup,
  EvidenceDetails,
  Evidences,
  FrameworkHealthAndCompliance,
  DeploymentCompliance,
  ExtraControls,
  CriticalGaps,
  OverallProtection,
  AssignedFrameworks,
  AssignedFrameworkDetails,
  DeploymentFramework,
  DeploymentFrameworkDetail,
  DeploymentPackageAnalysis,
} from "../utils/routeImports";
import { ROUTE_PATHS } from "../constants/route.constant";

const SpecialistDashboardRedirect = () => (
  <Navigate to={ROUTE_PATHS.COMPLIANCE_DASHBOARD} replace />
);

const orgFrameworkSpecialistRoutes = createProtectedRoutes([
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
  { key: "evidences", path: ROUTE_PATHS.EVIDENCES, component: Evidences },
  {
    key: "evidence-details",
    path: ROUTE_PATHS.EVIDENCE_DETAILS,
    component: EvidenceDetails,
  },
  {
    key: "compliance-dashboard",
    path: ROUTE_PATHS.COMPLIANCE_DASHBOARD,
    component: FrameworkHealthAndCompliance,
  },
  {
    key: "dashboard-redirect",
    path: ROUTE_PATHS.DASHBOARD,
    component: SpecialistDashboardRedirect,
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
]);

export default orgFrameworkSpecialistRoutes;
