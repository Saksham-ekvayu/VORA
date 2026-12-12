/* eslint-disable react-refresh/only-export-components */
import { createProtectedRoutes } from "../utils/routeFactory";
import {
  DeploymentPackageAnalysis,
  DeploymentFramework,
  DeploymentFrameworkDetail,
  GlobalExpertDashboard,
  Framework,
  FrameworkCategory,
  FrameworkDetail,
} from "../utils/routeImports";
import { ROUTE_PATHS } from "../constants/route.constant";

const globalExpertRoutes = createProtectedRoutes([
  {
    key: "expert-dashboard",
    path: ROUTE_PATHS.DASHBOARD,
    component: GlobalExpertDashboard,
  },
  { key: "frameworks", path: ROUTE_PATHS.FRAMEWORKS, component: Framework },
  {
    key: "framework-detail",
    path: ROUTE_PATHS.FRAMEWORK_DETAILS,
    component: FrameworkDetail,
  },
  {
    key: "framework-category",
    path: ROUTE_PATHS.FRAMEWORK_CATEGORIES,
    component: FrameworkCategory,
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

export default globalExpertRoutes;
