import { useCallback } from "react";
import {
  getErrorMessage,
  showErrorToast,
  showSuccessToast,
  showWarningToast,
  showInfoToast,
} from "@/utils/errorHandler";

/**
 * Custom hook for consistent error handling and toast notifications across components.
 * Eliminates duplication and guarantees deduplicated error popups.
 */
export function useErrorHandler() {
  const handleError = useCallback(
    (error, defaultMessage = "An error occurred", options = {}) => {
      return showErrorToast(error, defaultMessage, options);
    },
    []
  );

  const handleSuccess = useCallback(
    (message = "Operation successful", options = {}) => {
      return showSuccessToast(message, options);
    },
    []
  );

  const handleWarning = useCallback((message, options = {}) => {
    return showWarningToast(message, options);
  }, []);

  const handleInfo = useCallback((message, options = {}) => {
    return showInfoToast(message, options);
  }, []);

  const handleValidationError = useCallback((errors) => {
    if (errors && typeof errors === "object") {
      const values = Object.values(errors);
      if (values.length > 0 && values[0]) {
        showErrorToast(values[0]);
        return false;
      }
    }
    return true;
  }, []);

  return {
    handleError,
    handleSuccess,
    handleWarning,
    handleInfo,
    handleValidationError,
    getErrorMessage,
  };
}
