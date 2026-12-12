import { ROLE_ORG_ADMIN } from "./commonUtils";
import { ROUTE_PATHS } from "@/routes/constants/route.constant";

// User-friendly page titles (used for <h1> page title only)
export const PAGE_TITLES = {
  dashboard: "Dashboard",
  "compliance-dashboard": "Compliance Dashboard",
  "deployment-compliance": "Deployment Compliance",
  "extra-controls": "Extra Controls",
  "critical-gaps": "Critical Gaps",
  "overall-protection": "Overall Protection",
  "my-profile": "My Profile",
  "assigned-frameworks": "Framework Assignments",
  documents: "Document Management",
  report: "Deployment Framework Report",
  setup: "Framework Workflow Setup",
  evidences: "Evidences",
  notifications: "All Notifications",
};

// Format a raw URL segment into a readable label (for breadcrumbs)
const formatSegment = (segment) =>
  segment
    .replaceAll("-", " ")
    .replaceAll("_", " ")
    .split(" ")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");

export function generateBreadcrumbs(pathname, role) {
  if (pathname === ROUTE_PATHS.ROOT || pathname === ROUTE_PATHS.DASHBOARD) {
    return [{ label: "Dashboard", path: ROUTE_PATHS.DASHBOARD, active: true }];
  }

  const isOrgAdmin = role === ROLE_ORG_ADMIN;

  if (pathname === ROUTE_PATHS.COMPLIANCE_DASHBOARD) {
    if (isOrgAdmin) {
      return [
        { label: "Dashboard", path: ROUTE_PATHS.DASHBOARD, active: false },
        {
          label: "Compliance Dashboard",
          path: ROUTE_PATHS.COMPLIANCE_DASHBOARD,
          active: true,
        },
      ];
    }
    return [
      {
        label: "Compliance Dashboard",
        path: ROUTE_PATHS.COMPLIANCE_DASHBOARD,
        active: true,
      },
    ];
  }

  const isComplianceRoute = pathname.startsWith(
    `${ROUTE_PATHS.COMPLIANCE_DASHBOARD}/`
  );
  const segments = pathname.split("/").filter(Boolean);
  const breadcrumbs = [];

  if (isComplianceRoute) {
    if (isOrgAdmin) {
      breadcrumbs.push({
        label: "Dashboard",
        path: ROUTE_PATHS.DASHBOARD,
        active: false,
      });
    }
    breadcrumbs.push({
      label: "Compliance Dashboard",
      path: ROUTE_PATHS.COMPLIANCE_DASHBOARD,
      active: false,
    });
  } else {
    breadcrumbs.push({
      label: "Dashboard",
      path: ROUTE_PATHS.DASHBOARD,
      active: false,
    });
  }

  let currentPath = "";

  segments.forEach((segment, index) => {
    // Always accumulate the path
    currentPath += `/${segment}`;

    // Skip root breadcrumb entries - they are already the root item
    if (segment === "dashboard" || segment === "compliance-dashboard") return;

    // Priority: 1. Global dynamic labels (set by detail pages) 2. Static mapping 3. Default formatting
    const dynamicLabel = globalThis.__VORA_BREADCRUMB_LABELS__?.[segment];
    const label =
      dynamicLabel || PAGE_TITLES[segment] || formatSegment(segment);

    breadcrumbs.push({
      label: label,
      path: currentPath,
      active: index === segments.length - 1,
    });
  });

  return breadcrumbs;
}
