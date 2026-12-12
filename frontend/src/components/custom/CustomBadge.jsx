/* eslint-disable react/prop-types */

import {
  getRoleLabel,
  ROLE_SUPERADMIN,
  ROLE_GLOBAL_EXPERT,
  ROLE_ORG_EXPERT,
  ROLE_ORG_ADMIN,
  ROLE_ORG_AUDITOR,
  ROLE_ORG_IT_ADMIN,
  ROLE_ORG_FRAMEWORK_SPECIALIST,
  LABELS,
  STATUS_ACTIVE,
  STATUS_INACTIVE,
  STATUS_PENDING,
  STATUS_SENT,
  STATUS_SUCCESS,
  STATUS_ERROR,
  STATUS_IN_REVIEW,
  STATUS_APPROVED,
  STATUS_RETURNED,
  STATUS_REJECTED,
  STATUS_UPLOADED,
  STATUS_FAILED,
  STATUS_PROCESSING,
  STATUS_EXTRACTED,
  STATUS_ASSIGNED,
  STATUS_REVOKED,
  STATUS_FINALIZED,
  STATUS_REQUESTED,
  STATUS_COMPLETED,
  STATUS_CONNECTED,
  STATUS_STARTED,
  STATUS_RUNNING,
  STATUS_DONE,
  STATUS_LOCKED,
  STATUS_IMPLEMENTED,
  STATUS_PARTIAL,
  STATUS_NOT_IMPLEMENTED,
  STATUS_NOT_FINALIZED,
  STATUS_COMPLIANT,
  STATUS_NOT_COMPLIANT,
  STATUS_NOT_ASSESSED,
  CRITICAL,
  HIGH,
  MEDIUM,
  LOW,
  STATUS_NOT_EVALUATED,
  STATUS_ON_TRACK,
  STATUS_NEEDS_ATTENTION,
  STATUS_AT_RISK,
  STATUS_REVIEW_DUE,
  STATUS_DEPRECATED,
  STATUS_ONLINE,
  STATUS_OFFLINE,
  STATUS_DEGRADED,
  STATUS_PASSING,
  STATUS_FAILING,
  STATUS_WARNING,
  STATUS_LIVE,
  STATUS_SUPERSEDED,
  STATUS_DEPLOYED,
  STATUS_EXPIRED,
  STATUS_SCHEDULED,
  STATUS_ARCHIVED,
  STATUS_PRE_RELEASE,
  FRAMEWORK_TYPE_INDUSTRY,
  FRAMEWORK_TYPE_CUSTOM,
} from "@/utils/commonUtils";
import { capitalizeFirstLetter } from "@/utils/stringUtils";

const ROLE_COLOR = {
  [ROLE_SUPERADMIN]: "red",
  [ROLE_GLOBAL_EXPERT]: "blue",
  [ROLE_ORG_EXPERT]: "blue",
  [ROLE_ORG_ADMIN]: "green",
  [ROLE_ORG_AUDITOR]: "purple",
  [ROLE_ORG_IT_ADMIN]: "cyan",
  [ROLE_ORG_FRAMEWORK_SPECIALIST]: "teal",
};

const STATUS_COLOR = {
  [STATUS_PENDING]: "amber",
  [STATUS_SENT]: "green",
  [STATUS_SUCCESS]: "green",
  [STATUS_ERROR]: "red",
  [STATUS_FAILED]: "red",
  [STATUS_IN_REVIEW]: "purple",
  [STATUS_APPROVED]: "green",
  [STATUS_RETURNED]: "red",
  [STATUS_REJECTED]: "red",
  [STATUS_UPLOADED]: "purple",
  [STATUS_FAILED]: "red",
  [STATUS_PROCESSING]: "blue",
  [STATUS_EXTRACTED]: "green",
  [STATUS_ASSIGNED]: "green",
  [STATUS_REVOKED]: "red",
  [STATUS_FINALIZED]: "green",
  [STATUS_REQUESTED]: "amber",
  [STATUS_COMPLETED]: "green",
  [STATUS_CONNECTED]: "green",
  [STATUS_STARTED]: "blue",
  [STATUS_RUNNING]: "blue",
  [STATUS_DONE]: "green",
  [STATUS_LOCKED]: "gray",
  [STATUS_IMPLEMENTED]: "green",
  [STATUS_PARTIAL]: "amber",
  [STATUS_NOT_IMPLEMENTED]: "red",
  [STATUS_ACTIVE]: "green",
  [STATUS_INACTIVE]: "red",
  [STATUS_PASSING]: "primary",
  [STATUS_FAILING]: "destructive",
  [STATUS_WARNING]: "yellow",
  [STATUS_NOT_EVALUATED]: "gray",
  [STATUS_ON_TRACK]: "emerald",
  [STATUS_NEEDS_ATTENTION]: "yellow",
  [STATUS_AT_RISK]: "red",
  [STATUS_REVIEW_DUE]: "yellow",
  [STATUS_DEPRECATED]: "red",
  [STATUS_ONLINE]: "emerald",
  [STATUS_OFFLINE]: "red",
  [STATUS_DEGRADED]: "yellow",
  [STATUS_NOT_FINALIZED]: "yellow",
  [STATUS_COMPLIANT]: "emerald",
  [STATUS_NOT_COMPLIANT]: "destructive",
  [STATUS_NOT_ASSESSED]: "gray",
  [STATUS_PARTIAL]: "amber",
  [STATUS_LIVE]: "emerald",
  [STATUS_SUPERSEDED]: "blue",
  [STATUS_DEPLOYED]: "primary",
  [STATUS_ARCHIVED]: "destructive",
  [STATUS_PRE_RELEASE]: "amber",
  [STATUS_EXPIRED]: "destructive",
  [STATUS_SCHEDULED]: "blue",
  [FRAMEWORK_TYPE_INDUSTRY]: "primary",
  [FRAMEWORK_TYPE_CUSTOM]: "secondary",
};

const SEVERITY_COLOR = {
  [CRITICAL]: "destructive",
  [HIGH]: "amber",
  [MEDIUM]: "blue",
  [LOW]: "emerald",
  info: "gray",
};

const COLOR_VARIANTS = {
  primary: {
    bg: "bg-primary/10",
    text: "text-primary",
    border: "border-primary/20",
    dot: "bg-primary",
  },
  destructive: {
    bg: "bg-destructive/10",
    text: "text-destructive",
    border: "border-destructive/20",
    dot: "bg-destructive",
  },
  secondary: {
    bg: "bg-secondary/10",
    text: "text-secondary",
    border: "border-secondary/20",
    dot: "bg-secondary",
  },
  red: {
    bg: "bg-red-50 dark:bg-red-500/10",
    text: "text-red-800 dark:text-red-300",
    border: "border-red-200 dark:border-red-500/20",
    dot: "bg-red-500",
  },
  blue: {
    bg: "bg-blue-50 dark:bg-blue-500/10",
    text: "text-blue-800 dark:text-blue-300",
    border: "border-blue-200 dark:border-blue-500/20",
    dot: "bg-blue-500",
  },
  green: {
    bg: "bg-green-50 dark:bg-green-500/10",
    text: "text-green-800 dark:text-green-300",
    border: "border-green-200 dark:border-green-500/20",
    dot: "bg-green-500",
  },
  cyan: {
    bg: "bg-cyan-50 dark:bg-cyan-500/10",
    text: "text-cyan-800 dark:text-cyan-300",
    border: "border-cyan-200 dark:border-cyan-500/20",
    dot: "bg-cyan-500",
  },
  teal: {
    bg: "bg-teal-50 dark:bg-teal-500/10",
    text: "text-teal-800 dark:text-teal-300",
    border: "border-teal-200 dark:border-teal-500/20",
    dot: "bg-teal-500",
  },
  emerald: {
    bg: "bg-emerald-50 dark:bg-emerald-500/10",
    text: "text-emerald-800 dark:text-emerald-300",
    border: "border-emerald-200 dark:border-emerald-500/20",
    dot: "bg-emerald-500",
  },
  yellow: {
    bg: "bg-yellow-50 dark:bg-yellow-500/10",
    text: "text-yellow-700 dark:text-yellow-300",
    border: "border-yellow-200 dark:border-yellow-500/20",
    dot: "bg-yellow-500",
  },
  amber: {
    bg: "bg-amber-50 dark:bg-amber-500/10",
    text: "text-amber-800 dark:text-amber-300",
    border: "border-amber-200 dark:border-amber-500/20",
    dot: "bg-amber-500",
  },
  purple: {
    bg: "bg-purple-50 dark:bg-purple-500/10",
    text: "text-purple-800 dark:text-purple-300",
    border: "border-purple-200 dark:border-purple-500/20",
    dot: "bg-purple-500",
  },
  gray: {
    bg: "bg-gray-50 dark:bg-gray-500/10",
    text: "text-gray-700 dark:text-gray-300",
    border: "border-gray-200 dark:border-gray-500/20",
    dot: "bg-gray-500",
  },
};

const SIZE_VARIANTS = {
  xs: {
    container: "px-1.5 py-0.5 text-[10px] min-w-14 gap-1",
    dot: "w-1.5 h-1.5",
  },
  sm: {
    container: "px-2 py-1 text-[11px] min-w-16 gap-1",
    dot: "w-1.5 h-1.5",
  },
  md: {
    container: "px-3 py-1.5 text-xs min-w-20 gap-2",
    dot: "w-2 h-2",
  },
  lg: {
    container: "px-3.5 py-2 text-sm min-w-24 gap-2.5",
    dot: "w-2.5 h-2.5",
  },
  xl: {
    container: "px-4 py-2.5 text-base min-w-28 gap-3",
    dot: "w-3 h-3",
  },
};

const CustomBadge = ({
  label,
  color = "gray",
  size = "md",
  className = "",
  role,
  isActive,
  status,
  severity,
  animateDot = false,
  showDot = true,
}) => {
  let displayLabel = label;
  let displayColor = color;

  if (role) {
    displayLabel = label || getRoleLabel(role);
    displayColor = ROLE_COLOR[role?.toLowerCase()] || "gray";
  } else if (isActive !== undefined) {
    displayLabel =
      label || (isActive ? LABELS[STATUS_ACTIVE] : LABELS[STATUS_INACTIVE]);
    displayColor = isActive ? "green" : "red";
  } else if (status) {
    displayLabel = label || LABELS[status] || capitalizeFirstLetter(status);
    displayColor = STATUS_COLOR[status?.toLowerCase()] || "gray";
  } else if (severity) {
    displayLabel = label || LABELS[severity] || capitalizeFirstLetter(severity);
    displayColor = SEVERITY_COLOR[severity?.toLowerCase()] || "gray";
  }

  const c = COLOR_VARIANTS[displayColor] || COLOR_VARIANTS.gray;
  const s = SIZE_VARIANTS[size] || SIZE_VARIANTS.md;

  return (
    <span
      className={`inline-flex items-center rounded font-semibold capitalize border whitespace-nowrap
      ${c.bg} ${c.text} ${c.border} ${s.container} ${className}`}
    >
      {showDot && (
        <span
          className={`rounded shrink-0 ${c.dot} ${s.dot} ${
            animateDot ? "animate-ping" : ""
          }`}
        />
      )}
      <span className="truncate">{displayLabel || "N/A"}</span>
    </span>
  );
};

export default CustomBadge;
