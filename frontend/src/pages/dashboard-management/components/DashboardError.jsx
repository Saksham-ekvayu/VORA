/* eslint-disable react/prop-types */

import { ErrorFallback } from "@/components/custom/ErrorBoundary";

export default function DashboardError({ error, onRetry }) {
  const message =
    typeof error === "string"
      ? error
      : error?.message ||
        "We couldn't retrieve your dashboard data at this time.";

  return (
    <ErrorFallback
      error={error || message}
      resetError={onRetry}
      title="Unable to Load Data"
      description={message}
      badgeLabel="Request Error"
      variant="page"
    />
  );
}
