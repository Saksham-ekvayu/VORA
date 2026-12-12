import { apiRequest } from "./apiService.js";
import { AUTH_ENDPOINTS } from "../routes/constants/route.constant.js";

/**
 * Logout (optional - backend may not have this endpoint)
 */
export function logoutApi() {
  return apiRequest(
    AUTH_ENDPOINTS.LOGOUT,
    {
      method: "POST",
    },
    true
  ); // requireAuth = true
}

/**
 * Login
 */
export function loginApi(email, password) {
  return apiRequest(AUTH_ENDPOINTS.LOGIN, {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function formatMfaErrorMessage(error, fallbackMessage) {
  if (error?.status === 429) {
    if (error.retryAfter) {
      return `Too many attempts. Please wait ${error.retryAfter} seconds and try again.`;
    }
    return error?.message || "Too many attempts. Please wait and try again.";
  }
  if (error?.status === 401) {
    return (
      error?.message ||
      "Your two-factor authentication session has expired. Please log in again."
    );
  }
  return error?.message || fallbackMessage;
}

export function verifyLoginMfaApi({ challengeToken, code, recoveryCode }) {
  return apiRequest(AUTH_ENDPOINTS.MFA_LOGIN_VERIFY, {
    method: "POST",
    body: JSON.stringify({
      challengeToken,
      ...(code ? { code } : {}),
      ...(recoveryCode ? { recoveryCode } : {}),
    }),
  });
}

export function getMfaStatusApi() {
  return apiRequest(AUTH_ENDPOINTS.MFA_STATUS, { method: "GET" }, true);
}

export function setupMfaApi() {
  return apiRequest(AUTH_ENDPOINTS.MFA_SETUP, { method: "POST" }, true);
}

export function verifyMfaSetupApi(code) {
  return apiRequest(
    AUTH_ENDPOINTS.MFA_VERIFY_SETUP,
    {
      method: "POST",
      body: JSON.stringify({ code }),
    },
    true
  );
}

export function disableMfaApi({ password, code, recoveryCode }) {
  return apiRequest(
    AUTH_ENDPOINTS.MFA_DISABLE,
    {
      method: "POST",
      body: JSON.stringify({
        password,
        ...(code ? { code } : {}),
        ...(recoveryCode ? { recoveryCode } : {}),
      }),
    },
    true
  );
}

export function regenerateMfaRecoveryCodesApi(code) {
  return apiRequest(
    AUTH_ENDPOINTS.MFA_RECOVERY_REGENERATE,
    {
      method: "POST",
      body: JSON.stringify({ code }),
    },
    true
  );
}

/**
 * Verify OTP
 */
export function verifyOTP(email, otp) {
  return apiRequest(AUTH_ENDPOINTS.VERIFY_OTP, {
    method: "POST",
    body: JSON.stringify({ email, otp }),
  });
}

/**
 * Forgot Password
 */
export function forgotPassword(email) {
  return apiRequest(AUTH_ENDPOINTS.FORGOT_PASSWORD, {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

/**
 * Reset Password
 */
export function resetPassword({ email, otp, password }) {
  return apiRequest(AUTH_ENDPOINTS.RESET_PASSWORD, {
    method: "POST",
    body: JSON.stringify({ email, otp, password }),
  });
}

/**
 * Resend OTP
 */
export function resendOTP(email) {
  return apiRequest(AUTH_ENDPOINTS.RESEND_OTP, {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

/**
 * Change Password
 */
export function changePassword(currentPassword, newPassword) {
  return apiRequest(
    AUTH_ENDPOINTS.CHANGE_PASSWORD,
    {
      method: "POST",
      body: JSON.stringify({ currentPassword, newPassword }),
    },
    true
  ); // requireAuth = true
}

/**
 * Verify Email (send OTP)
 */
export function verifyEmail(email) {
  return apiRequest(AUTH_ENDPOINTS.VERIFY_EMAIL, {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

export default {
  logoutApi,
  loginApi,
  verifyOTP,
  forgotPassword,
  resetPassword,
  resendOTP,
  verifyEmail,
  changePassword,
};
