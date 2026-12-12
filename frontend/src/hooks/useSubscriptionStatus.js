import { useMemo } from "react";
import { STATUS_REVOKED } from "@/utils/commonUtils";

export const SUBSCRIPTION_STATUS = {
  ACTIVE: "active",
  EXPIRED: "expired",
  SCHEDULED: "scheduled",
  REVOKED: "revoked",
  INCOMPLETE: "incomplete",
};

/**
 * Calculates effective subscription status and details for an assigned framework.
 *
 * @param {object|null} assignedFramework
 * @returns {{
 *   status: "active"|"expired"|"scheduled"|"revoked"|"incomplete",
 *   isExpired: boolean,
 *   isActive: boolean,
 *   isScheduled: boolean,
 *   isRevoked: boolean,
 *   isIncomplete: boolean,
 *   startsAt: string|null,
 *   endsAt: string|null,
 *   daysRemaining: number|null,
 *   statusMessage: string
 * }}
 */
export function getSubscriptionInfo(assignedFramework) {
  if (!assignedFramework) {
    return {
      status: SUBSCRIPTION_STATUS.ACTIVE,
      isExpired: false,
      isActive: true,
      isScheduled: false,
      isRevoked: false,
      isIncomplete: false,
      startsAt: null,
      endsAt: null,
      daysRemaining: null,
      statusMessage: "",
    };
  }

  if (
    assignedFramework.status === STATUS_REVOKED ||
    assignedFramework.subscriptionStatus === STATUS_REVOKED
  ) {
    return {
      status: SUBSCRIPTION_STATUS.REVOKED,
      isExpired: false,
      isActive: false,
      isScheduled: false,
      isRevoked: true,
      isIncomplete: false,
      startsAt: assignedFramework.subscriptionStartsAt || null,
      endsAt: assignedFramework.subscriptionEndsAt || null,
      daysRemaining: 0,
      statusMessage: "Framework assignment has been revoked.",
    };
  }

  // If backend provided an explicit effective status, use it as priority
  if (assignedFramework.effectiveSubscriptionStatus) {
    const effStatus =
      assignedFramework.effectiveSubscriptionStatus.toLowerCase();
    const isExpired = effStatus === SUBSCRIPTION_STATUS.EXPIRED;
    const isScheduled = effStatus === SUBSCRIPTION_STATUS.SCHEDULED;
    const isActive = effStatus === SUBSCRIPTION_STATUS.ACTIVE;

    return {
      status: effStatus,
      isExpired,
      isActive,
      isScheduled,
      isRevoked: false,
      isIncomplete: effStatus === SUBSCRIPTION_STATUS.INCOMPLETE,
      startsAt: assignedFramework.subscriptionStartsAt || null,
      endsAt: assignedFramework.subscriptionEndsAt || null,
      daysRemaining: isExpired ? 0 : null,
      statusMessage: isExpired
        ? "Subscription has expired. Operational actions are locked."
        : "",
    };
  }

  const startsAt = assignedFramework.subscriptionStartsAt;
  const endsAt = assignedFramework.subscriptionEndsAt;

  if (!startsAt && !endsAt) {
    return {
      status: SUBSCRIPTION_STATUS.ACTIVE,
      isExpired: false,
      isActive: true,
      isScheduled: false,
      isRevoked: false,
      isIncomplete: false,
      startsAt: null,
      endsAt: null,
      daysRemaining: null,
      statusMessage: "",
    };
  }

  if (!startsAt || !endsAt) {
    return {
      status: SUBSCRIPTION_STATUS.INCOMPLETE,
      isExpired: false,
      isActive: false,
      isScheduled: false,
      isRevoked: false,
      isIncomplete: true,
      startsAt: startsAt || null,
      endsAt: endsAt || null,
      daysRemaining: null,
      statusMessage: "Framework subscription has an incomplete date range.",
    };
  }

  const now = new Date();
  const startDate = new Date(startsAt);
  const endDate = new Date(endsAt);

  if (now < startDate) {
    return {
      status: SUBSCRIPTION_STATUS.SCHEDULED,
      isExpired: false,
      isActive: false,
      isScheduled: true,
      isRevoked: false,
      isIncomplete: false,
      startsAt,
      endsAt,
      daysRemaining: null,
      statusMessage: "Subscription has not started yet.",
    };
  }

  if (now >= endDate) {
    return {
      status: SUBSCRIPTION_STATUS.EXPIRED,
      isExpired: true,
      isActive: false,
      isScheduled: false,
      isRevoked: false,
      isIncomplete: false,
      startsAt,
      endsAt,
      daysRemaining: 0,
      statusMessage:
        "Subscription has expired. All framework modifications and deployment actions are suspended.",
    };
  }

  const diffMs = endDate.getTime() - now.getTime();
  const daysRemaining = Math.max(0, Math.ceil(diffMs / (1000 * 60 * 60 * 24)));

  return {
    status: SUBSCRIPTION_STATUS.ACTIVE,
    isExpired: false,
    isActive: true,
    isScheduled: false,
    isRevoked: false,
    isIncomplete: false,
    startsAt,
    endsAt,
    daysRemaining,
    statusMessage: "",
  };
}

/**
 * React hook to get memoized subscription state for an assigned framework.
 *
 * @param {object|null} assignedFramework
 */
export function useSubscriptionStatus(assignedFramework) {
  return useMemo(
    () => getSubscriptionInfo(assignedFramework),
    [assignedFramework]
  );
}
