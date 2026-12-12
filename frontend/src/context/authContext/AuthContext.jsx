/* eslint-disable react/prop-types */

import {
  createContext,
  useState,
  useEffect,
  useRef,
  useMemo,
  useCallback,
} from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { resetUnauthorizedFlag } from "@/services/apiService";
import { logoutApi } from "@/services/authService";
import { authStorage } from "@/services/storageService";
import { ROUTES } from "@/routes/constants/route.constant";
import { queryClient } from "@/lib/queryClient";

const AuthContext = createContext();

export const AuthProvider = ({ children }) => {
  const navigate = useNavigate();
  const [pendingEmail, setPendingEmail] = useState("");

  // Refs to prevent multiple logout calls and track state
  const isLoggingOut = useRef(false);
  const hasShownSessionExpiredToast = useRef(false);
  const sessionCheckInterval = useRef(null);

  // Initialize state from configured storage (session/local)
  const [isAuthenticated, setIsAuthenticated] = useState(() => {
    return authStorage.getJson("isAuthenticated") || false;
  });

  const [token, setToken] = useState(() => authStorage.get("token") || null);

  const [user, setUser] = useState(() => authStorage.getJson("user"));

  // Store pending email for OTP verification
  const setEmailForVerification = useCallback((email) => {
    setPendingEmail(email);
    authStorage.set("pendingEmail", email);
  }, []);

  // Get pending email from storage
  const getEmailForVerification = useCallback(() => {
    return pendingEmail || authStorage.get("pendingEmail") || "";
  }, [pendingEmail]);

  // Clear pending email after verification
  const clearPendingEmail = useCallback(() => {
    setPendingEmail("");
    authStorage.remove("pendingEmail");
  }, []);

  // Refs to track activity
  const lastActivityTime = useRef(Date.now());
  const sessionStartTime = useRef(
    Number.parseInt(authStorage.get("sessionStartTime"), 10) || Date.now()
  );

  // -------------------------
  // Update user in state + storage
  // -------------------------
  const updateUser = useCallback((updatedFields) => {
    setUser((prev) => {
      const updated = { ...prev, ...updatedFields };
      authStorage.setJson("user", updated);
      return updated;
    });
  }, []);

  // -------------------------
  // Login
  // -------------------------
  const login = useCallback((userData, authToken, tenantId = null) => {
    // Clear any prior cached server state before starting a new session
    queryClient.clear();

    // Reset logout flags
    isLoggingOut.current = false;
    hasShownSessionExpiredToast.current = false;

    // Reset apiService unauthorized flag
    resetUnauthorizedFlag();

    setIsAuthenticated(true);
    setToken(authToken);
    setUser(userData);

    // Save full info in storage
    authStorage.setJson("isAuthenticated", true);
    authStorage.set("token", authToken);
    authStorage.setJson("user", userData);
    authStorage.set("sessionStartTime", Date.now().toString());
    if (tenantId) {
      authStorage.set("tenantId", tenantId);
    } else {
      authStorage.remove("tenantId");
    }

    sessionStartTime.current = Date.now();
    lastActivityTime.current = Date.now();
  }, []);

  // -------------------------
  // Logout with duplicate prevention
  // -------------------------
  const logout = useCallback(
    async (
      message = null,
      showToast = true,
      toastOpts = null,
      skipApi = false
    ) => {
      // Prevent multiple simultaneous logout calls
      if (isLoggingOut.current) {
        return;
      }

      isLoggingOut.current = true;

      try {
        // Only call logout API if we have a token and skipApi is false
        if (token && !skipApi) {
          await logoutApi();
        }
      } catch {
        // Don't show error for logout API failure, just proceed with local logout
      } finally {
        // Clear session check interval
        if (sessionCheckInterval.current) {
          clearInterval(sessionCheckInterval.current);
          sessionCheckInterval.current = null;
        }

        // Always clear local state regardless of API success/failure
        setIsAuthenticated(false);
        setToken(null);
        setUser(null);
        setPendingEmail("");

        authStorage.remove("isAuthenticated");
        authStorage.remove("token");
        authStorage.remove("user");
        authStorage.remove("sessionStartTime");
        authStorage.remove("pendingEmail");
        authStorage.remove("tenantId");
        queryClient.clear();

        // Show toast only if requested and not already shown
        if (message && showToast && !hasShownSessionExpiredToast.current) {
          hasShownSessionExpiredToast.current = true;

          // Dismiss ALL existing toasts first
          toast.dismiss();

          // Small delay to ensure all toasts are dismissed
          setTimeout(() => {
            const finalToastOpts = toastOpts || { type: "error", props: {} };

            const defaultProps = {
              duration: 4000,
              id: "session-expired",
            };

            const mergedProps = { ...defaultProps, ...finalToastOpts.props };

            if (finalToastOpts.type === "success") {
              toast.success(message, mergedProps);
            } else {
              toast.error(message, mergedProps);
            }
          }, 100);

          // Reset flag after 5 seconds
          setTimeout(() => {
            hasShownSessionExpiredToast.current = false;
          }, 5000);
        }

        void navigate(ROUTES.auth.login);

        // Reset logout flag after navigation
        setTimeout(() => {
          isLoggingOut.current = false;
        }, 1000);
      }
    },
    [navigate, token]
  );

  // -------------------------
  // Handle global unauthorized API responses
  // -------------------------
  useEffect(() => {
    const handleUnauthorizedResponse = (event) => {
      if (event.detail?.status === 401 && !isLoggingOut.current) {
        void logout(
          event.detail.message ||
            "Your session has expired. Please log in again."
        );
      }
    };

    globalThis.addEventListener(
      "unauthorized-response",
      handleUnauthorizedResponse
    );

    return () => {
      globalThis.removeEventListener(
        "unauthorized-response",
        handleUnauthorizedResponse
      );
    };
  }, [logout]);

  // -------------------------
  // Memoize context value
  // -------------------------
  const contextValue = useMemo(
    () => ({
      isAuthenticated,
      token,
      user,
      login,
      logout,
      updateUser,
      setEmailForVerification,
      getEmailForVerification,
      clearPendingEmail,
    }),
    [
      isAuthenticated,
      token,
      user,
      login,
      logout,
      updateUser,
      setEmailForVerification,
      getEmailForVerification,
      clearPendingEmail,
    ]
  );

  return (
    <AuthContext.Provider value={contextValue}>{children}</AuthContext.Provider>
  );
};

export { AuthContext };
