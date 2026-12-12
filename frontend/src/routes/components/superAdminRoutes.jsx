/* eslint-disable react-refresh/only-export-components */
import { createProtectedRoutes } from "../utils/routeFactory";
import {
  SuperAdminDashboard,
  Profiles,
  Category,
  FrameworkAccessManage,
  FrameworkAssignment,
  Organizations,
  OrganizationDetails,
  UserDetails,
  FrameworkDetail,
  Framework,
} from "../utils/routeImports";
import { ROUTE_PATHS } from "../constants/route.constant";

const superAdminRoutes = createProtectedRoutes([
  {
    key: "dashboard",
    path: ROUTE_PATHS.DASHBOARD,
    component: SuperAdminDashboard,
  },
  { key: "profiles", path: ROUTE_PATHS.PROFILES, component: Profiles },
  { key: "profile", path: ROUTE_PATHS.PROFILE_DETAILS, component: UserDetails },
  {
    key: "organizations",
    path: ROUTE_PATHS.ORGANIZATIONS,
    component: Organizations,
  },
  {
    key: "organization-details",
    path: ROUTE_PATHS.ORGANIZATION_DETAILS,
    component: OrganizationDetails,
  },
  {
    key: "framework-category",
    path: ROUTE_PATHS.FRAMEWORK_CATEGORIES,
    component: Category,
  },
  {
    key: "framework-category-access",
    path: ROUTE_PATHS.FRAMEWORK_CATEGORY_ACCESS,
    component: FrameworkAccessManage,
  },
  {
    key: "framework-assignment",
    path: ROUTE_PATHS.FRAMEWORK_ASSIGNMENTS,
    component: FrameworkAssignment,
  },
  { key: "frameworks", path: ROUTE_PATHS.FRAMEWORKS, component: Framework },
  {
    key: "framework-detail",
    path: ROUTE_PATHS.FRAMEWORK_DETAILS,
    component: FrameworkDetail,
  },
]);

export default superAdminRoutes;
