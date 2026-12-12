/* eslint-disable react/prop-types */
import { Routes, Route, Navigate, useNavigate } from "react-router-dom";
import { lazy, Suspense, useEffect } from "react";
import Layout from "../layout/Layout";
import ProtectedRoute from "../routes/components/ProtectedRoute";
import { useAuth } from "../context/authContext/useAuth";
import LoadingSpinner from "@/components/custom/Loader/LoadingSpinner";
import AuthLayout from "../layout/AuthLayout";
import { ForceChangePassword } from "./utils/routeImports";

const MyProfile = lazy(() => import("../pages/profile-management/MyProfile"));
const Inbox = lazy(() => import("../pages/workspace-management/Inbox"));
const FrameworkTracking = lazy(
  () => import("../pages/workspace-management/FrameworkTracking")
);
const FrameworkTrackingDetail = lazy(
  () => import("../pages/workspace-management/FrameworkTrackingDetail")
);
const ProfileSettings = lazy(
  () => import("../pages/profile-management/ProfileSettings")
);
const MfaSettings = lazy(
  () => import("../pages/profile-management/MfaSettings")
);
const Notifications = lazy(
  () => import("../pages/notification-management/Notifications")
);
const CheckIcons = lazy(() => import("../components/custom/icon/IconGallery"));

// Import role-based routes
import superAdminRoutes from "./components/superAdminRoutes";
import globalExpertRoutes from "./components/globalExpertRoutes";
import orgAdminRoutes from "./components/orgAdminRoutes";
import authRoutes from "./components/authRoutes";
import orgAuditorRoutes from "./components/orgAuditorRoutes";
import orgExpertRoutes from "./components/orgExpertRoutes";
import orgITAdminRoutes from "./components/orgITAdminRoutes";
import orgFrameworkSpecialistRoutes from "./components/orgFrameworkSpecialistRoutes";
import {
  ROLE_SUPERADMIN,
  ROLE_GLOBAL_EXPERT,
  ROLE_ORG_ADMIN,
  ROLE_ORG_AUDITOR,
  ROLE_ORG_EXPERT,
  ROLE_ORG_IT_ADMIN,
  ROLE_ORG_FRAMEWORK_SPECIALIST,
} from "../utils/commonUtils";
import { ROUTE_PATHS, ROUTES } from "./constants/route.constant";

/**
 * Redirect component for catch-all routes
 * Navigates to Inbox for authenticated users, login for others
 */
const CatchAllRedirect = ({ isAuthenticated, user }) => {
  const navigate = useNavigate();

  useEffect(() => {
    let redirectPath = ROUTES.auth.login;
    if (isAuthenticated && user) {
      redirectPath = user.needsPasswordChange
        ? ROUTES.auth.changePassword
        : ROUTE_PATHS.INBOX;
    }
    void navigate(redirectPath, { replace: true });
  }, [navigate, isAuthenticated, user]);

  return null;
};

/**
 * Get role-based routes configuration
 * @param {string} role - User role
 * @param {boolean} isAuthenticated - Authentication status
 * @returns {Array} Route elements for the user role
 */
const getRoleBasedRoutes = (role, isAuthenticated) => {
  if (!isAuthenticated || !role) {
    return authRoutes;
  }

  const roleRoutesMap = {
    [ROLE_SUPERADMIN]: superAdminRoutes,
    [ROLE_GLOBAL_EXPERT]: globalExpertRoutes,
    [ROLE_ORG_ADMIN]: orgAdminRoutes,
    [ROLE_ORG_AUDITOR]: orgAuditorRoutes,
    [ROLE_ORG_EXPERT]: orgExpertRoutes,
    [ROLE_ORG_IT_ADMIN]: orgITAdminRoutes,
    [ROLE_ORG_FRAMEWORK_SPECIALIST]: orgFrameworkSpecialistRoutes,
  };

  return roleRoutesMap[role.toLowerCase()] || orgAdminRoutes;
};

/**
 * Main application routes component
 * Handles authentication, role-based routing, and shared routes
 */
function AppRoutes() {
  const { isAuthenticated, user } = useAuth();

  // Determine element for /auth/change-password
  let forceChangePasswordElement = (
    <Navigate to={ROUTE_PATHS.AUTH_LOGIN} replace />
  );
  if (isAuthenticated) {
    if (user?.needsPasswordChange) {
      forceChangePasswordElement = (
        <AuthLayout>
          <Suspense
            fallback={<LoadingSpinner className="min-h-[calc(100vh-100px)]" />}
          >
            <ForceChangePassword />
          </Suspense>
        </AuthLayout>
      );
    } else {
      forceChangePasswordElement = <Navigate to={ROUTE_PATHS.INBOX} replace />;
    }
  }

  // Determine element for root /
  let rootRedirectElement = <Navigate to={ROUTE_PATHS.AUTH_LOGIN} replace />;
  if (isAuthenticated) {
    const rootTargetPath = user?.needsPasswordChange
      ? ROUTE_PATHS.AUTH_CHANGE_PASSWORD
      : ROUTE_PATHS.INBOX;
    rootRedirectElement = <Navigate to={rootTargetPath} replace />;
  }

  return (
    <Routes>
      {/* ================= DYNAMIC ROUTES ================= */}
      {/* Role-based routes - shown based on authentication and user role */}
      {getRoleBasedRoutes(user?.role, isAuthenticated)}

      {/* ================= SHARED ROUTES ================= */}
      {isAuthenticated && (
        <Route
          path={ROUTE_PATHS.INBOX}
          element={
            <ProtectedRoute>
              <Layout>
                <Suspense
                  fallback={
                    <LoadingSpinner className="min-h-[calc(100vh-100px)]" />
                  }
                >
                  <Inbox />
                </Suspense>
              </Layout>
            </ProtectedRoute>
          }
        />
      )}

      {isAuthenticated && (
        <Route
          path={ROUTE_PATHS.FRAMEWORK_TRACKING}
          element={
            <ProtectedRoute>
              <Layout>
                <Suspense
                  fallback={
                    <LoadingSpinner className="min-h-[calc(100vh-100px)]" />
                  }
                >
                  <FrameworkTracking />
                </Suspense>
              </Layout>
            </ProtectedRoute>
          }
        />
      )}

      {isAuthenticated && (
        <Route
          path={ROUTE_PATHS.FRAMEWORK_TRACKING_DETAILS}
          element={
            <ProtectedRoute>
              <Layout>
                <Suspense
                  fallback={
                    <LoadingSpinner className="min-h-[calc(100vh-100px)]" />
                  }
                >
                  <FrameworkTrackingDetail />
                </Suspense>
              </Layout>
            </ProtectedRoute>
          }
        />
      )}

      {/* My Profile - Only for authenticated users */}
      {isAuthenticated && (
        <Route
          path={ROUTE_PATHS.MY_PROFILE}
          element={
            <ProtectedRoute>
              <Layout>
                <Suspense
                  fallback={
                    <LoadingSpinner className="min-h-[calc(100vh-100px)]" />
                  }
                >
                  <MyProfile />
                </Suspense>
              </Layout>
            </ProtectedRoute>
          }
        />
      )}

      {isAuthenticated && (
        <Route
          path={ROUTE_PATHS.MY_PROFILE_SETTINGS}
          element={
            <ProtectedRoute>
              <Layout>
                <Suspense
                  fallback={
                    <LoadingSpinner className="min-h-[calc(100vh-100px)]" />
                  }
                >
                  <ProfileSettings />
                </Suspense>
              </Layout>
            </ProtectedRoute>
          }
        />
      )}

      {isAuthenticated && (
        <Route
          path={ROUTE_PATHS.MY_PROFILE_MFA}
          element={
            <ProtectedRoute>
              <Layout>
                <Suspense
                  fallback={
                    <LoadingSpinner className="min-h-[calc(100vh-100px)]" />
                  }
                >
                  <MfaSettings />
                </Suspense>
              </Layout>
            </ProtectedRoute>
          }
        />
      )}

      {/* Notifications - Only for authenticated users, accessible from notification popover */}
      {isAuthenticated && (
        <Route
          path={ROUTE_PATHS.NOTIFICATIONS}
          element={
            <ProtectedRoute>
              <Layout>
                <Suspense
                  fallback={
                    <LoadingSpinner className="min-h-[calc(100vh-100px)]" />
                  }
                >
                  <Notifications />
                </Suspense>
              </Layout>
            </ProtectedRoute>
          }
        />
      )}

      {/* Icon Gallery / Check Icons - Dedicated page to inspect all icons */}
      <Route
        path={ROUTE_PATHS.ICON_GALLERY}
        element={
          <Suspense fallback={<LoadingSpinner className="min-h-screen" />}>
            <CheckIcons />
          </Suspense>
        }
      />

      {/* Force Change Password - for authenticated users with temporary password */}
      <Route
        path={ROUTE_PATHS.AUTH_CHANGE_PASSWORD}
        element={forceChangePasswordElement}
      />

      {/* ================= REDIRECTS ================= */}
      {/* Root redirect - dashboard for authenticated, login for non-authenticated */}
      <Route path={ROUTE_PATHS.ROOT} element={rootRedirectElement} />

      {/* Catch all - redirect to dashboard or login based on auth status */}
      <Route
        path="*"
        element={
          <CatchAllRedirect isAuthenticated={isAuthenticated} user={user} />
        }
      />
    </Routes>
  );
}

export default AppRoutes;
