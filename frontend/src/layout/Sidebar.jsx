/* eslint-disable react/prop-types */

import { useState, useMemo, useCallback, useEffect } from "react";
import { useLocation, Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/authContext/useAuth";
import { useProfile } from "../context/profileContext/useProfile";
import Icon from "../components/custom/icon/Icon";
import {
  APP_LOGO_URL,
  APP_NAME,
  APP_TAGLINE,
  COMPANY_NAME,
} from "@/config/appConfig";
import UserAvatar from "../components/custom/UserAvatar";

import {
  ROLE_SUPERADMIN,
  ROLE_GLOBAL_EXPERT,
  ROLE_ORG_ADMIN,
  ROLE_ORG_EXPERT,
  ROLE_ORG_AUDITOR,
  ROLE_ORG_IT_ADMIN,
  ROLE_ORG_FRAMEWORK_SPECIALIST,
  ROLE_ALL,
} from "@/utils/commonUtils";
import { ROUTE_PATHS } from "@/routes/constants/route.constant";

const ALL_NAV_ITEMS = [
  {
    id: "my-workspace",
    title: "My Workspace",
    description: "Inbox, notifications & tracking",
    icon: "mail",
    roles: [ROLE_ALL],
    children: [
      {
        id: "workspace-inbox",
        title: "Inbox",
        description: "Tasks, requests & updates",
        icon: "mail",
        path: ROUTE_PATHS.INBOX,
        roles: [ROLE_ALL],
      },
      {
        id: "workspace-notifications",
        title: "Notifications",
        description: "System & activity alerts",
        icon: "bell",
        path: ROUTE_PATHS.NOTIFICATIONS,
        roles: [ROLE_ALL],
      },
      {
        id: "workspace-framework-tracking",
        title: "Framework Tracking",
        description: "End-to-end lifecycle timeline",
        icon: "activity",
        path: ROUTE_PATHS.FRAMEWORK_TRACKING,
        roles: [ROLE_ALL],
      },
    ],
  },
  {
    id: "dashboard",
    title: "Dashboard",
    description: "Overview & analytics",
    icon: "dashboard",
    path: ROUTE_PATHS.DASHBOARD,
    roles: [
      ROLE_SUPERADMIN,
      ROLE_GLOBAL_EXPERT,
      ROLE_ORG_ADMIN,
      ROLE_ORG_AUDITOR,
      ROLE_ORG_EXPERT,
    ],
  },
  {
    id: "compliance-dashboard",
    title: "Compliance Dashboard",
    description: "Framework Health & Compliance Overview",
    icon: "dashboard",
    path: ROUTE_PATHS.COMPLIANCE_DASHBOARD,
    roles: [
      ROLE_ORG_ADMIN,
      ROLE_ORG_AUDITOR,
      ROLE_ORG_EXPERT,
      ROLE_ORG_FRAMEWORK_SPECIALIST,
      ROLE_ORG_IT_ADMIN,
    ],
  },
  {
    id: "organization-profiles",
    title: "Profile Management",
    description: "Manage users & roles",
    icon: "users",
    path: ROUTE_PATHS.PROFILES,
    roles: [ROLE_ORG_ADMIN, ROLE_SUPERADMIN],
  },
  {
    id: "organizations",
    title: "Organizations",
    description: "Manage organizations",
    icon: "building",
    roles: [ROLE_SUPERADMIN],
    path: ROUTE_PATHS.ORGANIZATIONS,
  },
  {
    id: "frameworks-management",
    title: "Framework Management",
    description: "Manage Frameworks & Categories",
    icon: "security",
    roles: [ROLE_SUPERADMIN],
    children: [
      {
        id: "framework",
        title: "Frameworks",
        description: "Explore frameworks",
        icon: "security",
        path: ROUTE_PATHS.FRAMEWORKS,
        roles: [ROLE_SUPERADMIN],
      },
      {
        id: "framework-categories",
        title: "Framework Categories",
        description: "Manage framework category",
        icon: "category",
        path: ROUTE_PATHS.FRAMEWORK_CATEGORIES,
        roles: [ROLE_SUPERADMIN],
      },
      {
        id: "expert-framework-access",
        title: "Expert Framework Access",
        description: "Manage expert framework access",
        icon: "vpn-key",
        path: ROUTE_PATHS.FRAMEWORK_CATEGORY_ACCESS,
        roles: [ROLE_SUPERADMIN],
      },
      {
        id: "organization-framework-assignments",
        title: "Framework Assignments",
        description: "Manage framework assignments",
        icon: "assignment",
        path: ROUTE_PATHS.FRAMEWORK_ASSIGNMENTS,
        roles: [ROLE_SUPERADMIN],
      },
    ],
  },
  {
    id: "framework",
    title: "Frameworks",
    description: "Explore frameworks",
    icon: "security",
    path: ROUTE_PATHS.FRAMEWORKS,
    roles: [ROLE_GLOBAL_EXPERT],
  },
  {
    id: "framework-categories",
    title: "Framework Categories",
    description: "Manage framework category",
    icon: "category",
    path: ROUTE_PATHS.FRAMEWORK_CATEGORIES,
    roles: [ROLE_GLOBAL_EXPERT],
  },
  {
    id: "assigned-frameworks",
    title: "Framework Assignments",
    description: "Frameworks assigned by superadmin",
    icon: "assignment",
    path: ROUTE_PATHS.ASSIGNED_FRAMEWORKS,
    roles: [
      ROLE_ORG_ADMIN,
      ROLE_ORG_AUDITOR,
      ROLE_ORG_EXPERT,
      ROLE_ORG_FRAMEWORK_SPECIALIST,
    ],
  },
  {
    id: "deployment-frameworks",
    title: "Deployment Frameworks",
    description: "Manage deployment frameworks",
    icon: "security",
    path: ROUTE_PATHS.DEPLOYMENT_FRAMEWORKS,
    roles: [ROLE_ORG_ADMIN, ROLE_ORG_FRAMEWORK_SPECIALIST],
  },
  {
    id: "requested-deployment-frameworks",
    title: "Requested Frameworks",
    description: "Manage requested frameworks",
    icon: "security",
    path: ROUTE_PATHS.REQUESTED_DEPLOYMENT_FRAMEWORKS,
    roles: [ROLE_ORG_EXPERT, ROLE_ORG_AUDITOR],
  },
  {
    id: "evidence-collector",
    title: "Evidence Collector",
    description: "Manage evidence collection",
    icon: "server",
    roles: [ROLE_ORG_ADMIN, ROLE_ORG_IT_ADMIN],
    children: [
      {
        id: "evidence-collector-monitoring",
        title: "Monitoring",
        description: "View evidence collection monitoring points",
        icon: "activity",
        path: ROUTE_PATHS.EVIDENCE_COLLECTOR_MONITORING,
        roles: [ROLE_ORG_IT_ADMIN],
      },
      {
        id: "evidence-collector-setup",
        title: "Setup",
        description: "Configure evidence collection points and emails",
        icon: "settings",
        path: ROUTE_PATHS.EVIDENCE_COLLECTOR_SETUP,
        roles: [ROLE_ORG_ADMIN, ROLE_ORG_IT_ADMIN],
      },
      {
        id: "evidence-collector-evidences",
        title: "Evidences",
        description: "View collected deployment evidences",
        icon: "file-text",
        path: ROUTE_PATHS.EVIDENCES,
        roles: [
          ROLE_ORG_ADMIN,
          ROLE_ORG_IT_ADMIN,
          ROLE_ORG_FRAMEWORK_SPECIALIST,
        ],
      },
    ],
  },
  {
    id: "profile",
    title: "My Profile",
    description: "View & edit your profile",
    icon: "user",
    roles: [ROLE_ALL],
    children: [
      {
        id: "my-profile-details",
        title: "Profile",
        description: "View and edit your profile",
        icon: "user",
        path: ROUTE_PATHS.MY_PROFILE,
        roles: [ROLE_ALL],
      },
      {
        id: "my-profile-settings",
        title: "Settings",
        description: "Password and multi-factor authentication",
        icon: "settings",
        path: ROUTE_PATHS.MY_PROFILE_SETTINGS,
        roles: [ROLE_ALL],
      },
    ],
  },
];

function Sidebar({ isCollapsed }) {
  const [activeMenu, setActiveMenu] = useState(null);
  const { user: authUser } = useAuth();
  const { profile } = useProfile();
  const navigate = useNavigate();
  const location = useLocation();
  const role = authUser?.role || ROLE_GLOBAL_EXPERT;

  const organization = profile?.organization ?? null;

  const menuItems = useMemo(() => {
    // List of standard roles. Any role not in this list is treated as a custom role
    const PREDEFINED_ROLES = [
      ROLE_SUPERADMIN,
      ROLE_GLOBAL_EXPERT,
      ROLE_ORG_ADMIN,
      ROLE_ORG_EXPERT,
      ROLE_ORG_AUDITOR,
      ROLE_ORG_IT_ADMIN,
    ];
    const isCustomRole = !PREDEFINED_ROLES.includes(role);

    // Helper to check if current role can see an item
    const hasAccess = (itemRoles) => {
      if (!itemRoles) return false;
      if (itemRoles.includes("all")) return true; // Visible to everyone
      if (itemRoles.includes(role)) return true; // Exact role match
      if (isCustomRole && itemRoles.includes("other")) return true; // Visible to any custom role
      return false;
    };

    return ALL_NAV_ITEMS.map((item) => {
      // Check if user's role is allowed for the parent
      if (!hasAccess(item.roles)) return null;

      // Filter children by role
      if (item.children) {
        const filteredChildren = item.children.filter((child) =>
          hasAccess(child.roles)
        );
        // Only return parent if there are children available for this role
        if (filteredChildren.length > 0) {
          return { ...item, children: filteredChildren };
        }
        return null;
      }

      return item;
    }).filter(Boolean);
  }, [role]);

  // Auto-expand parent menu if child is active
  // Function to check if a path is active (including child routes)
  const isActive = useCallback(
    (path) => {
      if (!path) return false;

      // Special case for compliance dashboard
      if (path === ROUTE_PATHS.COMPLIANCE_DASHBOARD) {
        if (
          role === ROLE_ORG_AUDITOR &&
          location.pathname === ROUTE_PATHS.ROOT
        ) {
          return true;
        }
        return (
          location.pathname === ROUTE_PATHS.COMPLIANCE_DASHBOARD ||
          location.pathname.startsWith(`${ROUTE_PATHS.COMPLIANCE_DASHBOARD}/`)
        );
      }

      // Special case for dashboard
      if (path === ROUTE_PATHS.DASHBOARD) {
        return (
          location.pathname === ROUTE_PATHS.ROOT ||
          location.pathname === ROUTE_PATHS.DASHBOARD
        );
      }

      // The profile page and its settings page are sibling submenu items.
      // Prefix matching would incorrectly mark Profile active on /my-profile/settings.
      if (path === ROUTE_PATHS.MY_PROFILE) {
        return location.pathname === ROUTE_PATHS.MY_PROFILE;
      }

      // Check for exact match or child route match (with trailing slash)
      // This prevents false positives like "/evidence-collector-monitoring" matching "/evidence-collector-setup"
      return (
        location.pathname === path || location.pathname.startsWith(`${path}/`)
      );
    },
    [location.pathname, role]
  );

  // Auto-expand parent menu if a child item is active on route change
  useEffect(() => {
    const activeParent = menuItems.find((item) =>
      item.children?.some((child) => isActive(child.path))
    );
    setActiveMenu(activeParent ? activeParent.id : null);
  }, [location.pathname, menuItems, isActive]);

  // Check if parent or any of its children are active
  const isParentActive = (item) => {
    if (item.path) {
      // For items with direct path, check if current path starts with it
      return isActive(item.path);
    }
    if (item.children) {
      // For parent items, check if any child is active
      return item.children.some((child) => isActive(child.path));
    }
    return false;
  };

  /* ================= RENDER ================= */
  if (isCollapsed) {
    return null;
  }

  return (
    <aside className="h-screen sticky top-0 w-[18%] shrink-0 bg-background flex flex-col border-r border-border select-none z-30 transition-all duration-300">
      {/* ================= HEADER ================= */}
      <div className="relative flex items-center justify-between overflow-hidden bg-linear-to-br from-primary to-primary-2 px-3.5 py-3.5">
        <span className="pointer-events-none absolute -top-1/2 -right-1/2 h-[200%] w-[200%] bg-[radial-gradient(circle,rgba(255,255,255,0.1)_0%,transparent_70%)] animate-rotatePattern" />

        <div className="relative z-10 flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded overflow-hidden shrink-0">
            <img
              src={APP_LOGO_URL}
              alt="VORA Logo"
              className="h-full w-full object-contain rounded"
              loading="lazy"
              decoding="async"
            />
          </div>
          <div>
            <h1 className="text-lg font-extrabold tracking-wide text-white leading-tight">
              {APP_NAME}
            </h1>
            <p className="text-xs text-white/90 leading-tight">{APP_TAGLINE}</p>
            <p className="text-[11px] text-white/70 tracking-wide leading-tight">
              Powered by{" "}
              <span className="font-semibold text-white/90">
                {COMPANY_NAME}
              </span>
            </p>
          </div>
        </div>
      </div>

      {/* ================= MENU ================= */}
      <div className="flex-1 overflow-y-auto p-1 sidebar-scroll select-none">
        <div className="flex flex-col gap-1">
          {menuItems.map((item) => (
            <div key={item.id} className="">
              {/* Parent */}
              <button
                type="button"
                onClick={() => {
                  if (item.children) {
                    setActiveMenu(activeMenu === item.id ? null : item.id);
                  } else if (item.path) {
                    void navigate(item.path);
                  }
                }}
                aria-expanded={
                  item.children ? activeMenu === item.id : undefined
                }
                className={`group relative flex w-full cursor-pointer items-center gap-2.5 rounded px-3 py-2 transition-all text-left ${isParentActive(item) ? "border border-primary bg-linear-to-br from-primary/15 to-primary-2/15 shadow-sm" : "border border-transparent bg-muted hover:translate-x-0.5 hover:border-border hover:bg-background"}`}
              >
                {/* Left accent */}
                <span
                  className={`absolute left-0 top-1/2 -translate-y-1/2 w-1 rounded-r ${isParentActive(item) ? "h-2/3 bg-linear-to-b from-primary to-primary-2" : "h-0 bg-primary group-hover:h-1/2 transition-all"}`}
                />

                {/* Icon */}
                <div
                  className={`flex h-8 w-8 shrink-0 items-center justify-center rounded border transition ${isParentActive(item) ? "border-primary bg-primary/20 text-primary scale-105" : "border-border bg-muted text-muted-foreground group-hover:text-primary"}`}
                >
                  <Icon name={item.icon} size="18px" />
                </div>

                {/* Text */}
                <div className="flex flex-1 flex-col min-w-0">
                  <span
                    title={item.title}
                    className={`text-sm font-semibold leading-tight truncate ${isParentActive(item) ? "text-primary" : "text-foreground"}`}
                  >
                    {item.title}
                  </span>
                  {item.description && (
                    <span
                      title={item.description}
                      className="text-xs text-muted-foreground leading-tight truncate"
                    >
                      {item.description}
                    </span>
                  )}
                </div>

                {/* Arrow */}
                {item.children && (
                  <div
                    className={`flex shrink-0 items-center justify-center text-muted-foreground transition-transform duration-200 group-hover:text-primary ${activeMenu === item.id ? "rotate-180 text-primary" : ""}`}
                  >
                    <Icon name="chevron-down" size="16px" />
                  </div>
                )}
              </button>

              {/* Submenu */}
              {item.children && activeMenu === item.id && (
                <div className="ml-3.5 mt-0.5 flex flex-col gap-0.5 border-l-2 border-primary/40 pl-1.5">
                  {item.children.map((sub) => (
                    <Link
                      key={sub.id}
                      to={sub.path}
                      className={`group relative flex items-center gap-2.5 rounded px-2.5 py-1.5 transition ${isActive(sub.path) ? "border border-primary bg-linear-to-br from-primary/15 to-primary-2/15 shadow-sm text-primary" : "border border-transparent bg-muted hover:translate-x-0.5 hover:border-border hover:bg-background"}`}
                    >
                      <span
                        className={`absolute left-0 top-1/2 -translate-y-1/2 w-1 rounded-r ${isActive(sub.path) ? "h-2/3 bg-linear-to-b from-primary to-primary-2" : "h-0 bg-primary group-hover:h-1/2 transition-all"}`}
                      />
                      <div
                        className={`flex h-7 w-7 shrink-0 items-center justify-center rounded border transition ${isActive(sub.path) ? "border-primary bg-primary/20 text-primary scale-105" : "border-border bg-muted text-muted-foreground group-hover:text-primary"}`}
                      >
                        <Icon name={sub.icon} size="16px" />
                      </div>
                      <div className="flex flex-1 flex-col min-w-0">
                        <span
                          title={sub.title}
                          className="text-sm font-medium leading-tight truncate"
                        >
                          {sub.title}
                        </span>
                        {sub.description && (
                          <span
                            title={sub.description}
                            className="text-xs text-muted-foreground leading-tight truncate"
                          >
                            {sub.description}
                          </span>
                        )}
                      </div>
                    </Link>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* ================= ORGANIZATION BADGE ================= */}
      {organization && (
        <div className="h-14 shrink-0 px-2.5 border-t border-border flex items-center">
          <div
            className="relative flex items-center gap-2.5 rounded px-2.5 py-1.5 overflow-hidden w-full"
            style={{
              background:
                "linear-gradient(135deg, hsl(var(--primary)/0.08), hsl(var(--primary-2, var(--primary))/0.04))",
              border: "1px solid hsl(var(--primary)/0.25)",
              boxShadow: "0 2px 8px hsl(var(--primary)/0.08)",
            }}
          >
            {/* Decorative shimmer */}
            <span className="pointer-events-none absolute -top-1/2 -right-1/4 h-[200%] w-1/2 rotate-12 bg-[radial-gradient(circle,rgba(255,255,255,0.06)_0%,transparent_70%)]" />

            {/* Organization Avatar */}
            <UserAvatar
              user={{ name: organization.name, avatar: organization.avatar }}
              size="md"
              editable={false}
            />

            {/* Organization Info */}
            <div className="relative z-10 flex flex-col min-w-0">
              <span className="text-xs font-semibold text-foreground truncate leading-tight">
                {organization.name}
              </span>
              {organization.email && (
                <span className="text-[10px] text-muted-foreground truncate leading-tight">
                  {organization.email}
                </span>
              )}
            </div>
          </div>
        </div>
      )}
    </aside>
  );
}

export default Sidebar;
