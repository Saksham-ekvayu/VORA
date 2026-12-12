import { toast } from "sonner";

/**
 * Extracts a human-readable message from various error shapes (API errors, Error instances, strings).
 *
 * @param {unknown} error
 * @param {string} [fallbackMessage="An unexpected error occurred"]
 * @returns {string}
 */
export function getErrorMessage(
  error,
  fallbackMessage = "An unexpected error occurred"
) {
  if (!error) return fallbackMessage;

  if (typeof error === "string") return error;

  if (error.response?.data?.message) {
    return error.response.data.message;
  }

  if (error.data?.message) {
    return error.data.message;
  }

  if (error.message && typeof error.message === "string") {
    return error.message;
  }

  return fallbackMessage;
}

/**
 * Displays an error toast.
 *
 * @param {unknown} error
 * @param {string} [fallbackMessage]
 * @param {import("sonner").ExternalToast} [options]
 * @returns {string|number}
 */
export function showErrorToast(error, fallbackMessage, options = {}) {
  const message = getErrorMessage(error, fallbackMessage);
  return toast.error(message, options);
}

/**
 * Displays a success toast.
 *
 * @param {string} message
 * @param {import("sonner").ExternalToast} [options]
 * @returns {string|number}
 */
export function showSuccessToast(message, options = {}) {
  return toast.success(message, options);
}

/**
 * Displays a warning toast.
 *
 * @param {string} message
 * @param {import("sonner").ExternalToast} [options]
 * @returns {string|number}
 */
export function showWarningToast(message, options = {}) {
  return toast.warning(message, options);
}

/**
 * Displays an info toast.
 *
 * @param {string} message
 * @param {import("sonner").ExternalToast} [options]
 * @returns {string|number}
 */
export function showInfoToast(message, options = {}) {
  return toast.info(message, options);
}

export const appToast = {
  error: showErrorToast,
  success: showSuccessToast,
  warning: showWarningToast,
  info: showInfoToast,
  dismiss: toast.dismiss,
};
