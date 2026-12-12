export const ROLE_SUPERADMIN = "superadmin";
export const ROLE_GLOBAL_EXPERT = "global-expert";
export const ROLE_ORG_EXPERT = "org-expert";
export const ROLE_ORG_ADMIN = "org-admin";
export const ROLE_ORG_AUDITOR = "org-auditor";
export const ROLE_ORG_IT_ADMIN = "org-it-admin";
export const ROLE_ORG_FRAMEWORK_SPECIALIST = "org-framework-specialist";
export const ROLE_ALL = "all";

export const ALL_PREDEFINED_ROLES = [
  ROLE_SUPERADMIN,
  ROLE_GLOBAL_EXPERT,
  ROLE_ORG_ADMIN,
  ROLE_ORG_AUDITOR,
  ROLE_ORG_EXPERT,
  ROLE_ORG_IT_ADMIN,
  ROLE_ORG_FRAMEWORK_SPECIALIST,
];

export const STATUS_PENDING = "pending";
export const STATUS_SENT = "sent";
export const STATUS_SUCCESS = "success";
export const STATUS_ERROR = "error";
export const STATUS_APPROVED = "approved";
export const STATUS_REJECTED = "rejected";
export const STATUS_UPLOADED = "uploaded";
export const STATUS_FAILED = "failed";
export const STATUS_PROCESSING = "processing";
export const STATUS_EXTRACTED = "extracted";
export const STATUS_ASSIGNED = "assigned";
export const STATUS_REVOKED = "revoked";
export const STATUS_FINALIZED = "finalized";
export const STATUS_REQUESTED = "requested";
export const STATUS_COMPLETED = "completed";
export const STATUS_CONNECTED = "connected";
export const STATUS_STARTED = "started";
export const STATUS_RUNNING = "running";
export const STATUS_DONE = "done";
export const STATUS_LOCKED = "locked";
export const STATUS_MERGED = "merged";
export const STATUS_LIVE = "live";
export const STATUS_SKIPPED = "skipped";
export const STATUS_RETURNED = "returned";
export const STATUS_SUPERSEDED = "superseded";
export const STATUS_IN_REVIEW = "in-review";
export const STATUS_DEPLOYED = "deployed";
export const STATUS_ARCHIVED = "archived";
export const STATUS_NOT_FINALIZED = "not-finalized";
export const STATUS_ACTIVE = "active";
export const STATUS_INACTIVE = "inactive";
export const STATUS_IMPLEMENTED = "implemented";
export const STATUS_PARTIAL = "partially-implemented";
export const STATUS_NOT_IMPLEMENTED = "not-implemented";
export const STATUS_NOT_ASSESSED = "not-assessed";
export const STATUS_COMPLIANT = "compliant";
export const STATUS_NOT_COMPLIANT = "not-compliant";
export const STATUS_REQUIRES_ATTENTION = "requires-attention";
export const STATUS_PRE_RELEASE = "pre-release";
export const STATUS_EXPIRED = "expired";
export const STATUS_SCHEDULED = "scheduled";
export const STATUS_ON_TRACK = "on-track";
export const STATUS_NEEDS_ATTENTION = "needs-attention";
export const STATUS_AT_RISK = "at-risk";
export const STATUS_REVIEW_DUE = "review-due";
export const STATUS_DEPRECATED = "deprecated";
export const STATUS_ONLINE = "online";
export const STATUS_OFFLINE = "offline";
export const STATUS_DEGRADED = "degraded";
export const STATUS_NOT_EVALUATED = "not-evaluated";
export const STATUS_PASSING = "passing";
export const STATUS_FAILING = "failing";
export const STATUS_WARNING = "warning";
export const STATUS_IN_PROGRESS = "in_progress";
export const STATUS_BLOCKED = "blocked";
export const STATUS_CANCELLED = "cancelled";

export const INBOX_ITEM_TYPE_TASK = "task";
export const INBOX_ITEM_TYPE_REQUEST = "request";
export const INBOX_ITEM_TYPE_ACTIVITY = "activity";

export const INBOX_DIRECTION_INCOMING = "incoming";
export const INBOX_DIRECTION_OUTGOING = "outgoing";

export const FRAMEWORK_SCOPE_OFFICIAL = "official";
export const FRAMEWORK_SCOPE_ASSIGNMENT = "assignment";

export const HIGH = "high";
export const MEDIUM = "medium";
export const LOW = "low";
export const CRITICAL = "critical";

export const COLOR_DEFAULT = "default";
export const COLOR_AMBER = "amber";
export const COLOR_BLUE = "blue";
export const COLOR_GREEN = "green";
export const COLOR_EMERALD = "emerald";
export const COLOR_RED = "red";
export const COLOR_DESTRUCTIVE = "destructive";
export const COLOR_VIOLET = "violet";
export const COLOR_INDIGO = "indigo";
export const COLOR_GRAY = "gray";

export const FRAMEWORK_TYPE_INDUSTRY = "industry";
export const FRAMEWORK_TYPE_CUSTOM = "custom";

export const ROLE_BADGE_CLASSES = {
  [ROLE_SUPERADMIN]: "bg-red-100 text-red-800",
  [ROLE_GLOBAL_EXPERT]: "bg-blue-100 text-blue-800",
  [ROLE_ORG_EXPERT]: "bg-indigo-100 text-indigo-800",
  [ROLE_ORG_ADMIN]: "bg-amber-100 text-amber-800",
  [ROLE_ORG_AUDITOR]: "bg-violet-100 text-violet-800",
  [ROLE_ORG_IT_ADMIN]: "bg-cyan-100 text-cyan-800",
  [ROLE_ORG_FRAMEWORK_SPECIALIST]: "bg-teal-100 text-teal-800",
};

export const LABELS = {
  [ROLE_SUPERADMIN]: "Super Admin",
  [ROLE_GLOBAL_EXPERT]: "Global Expert",
  [ROLE_ORG_EXPERT]: "Org Expert",
  [ROLE_ORG_ADMIN]: "Org Admin",
  [ROLE_ORG_AUDITOR]: "Org Auditor",
  [ROLE_ORG_IT_ADMIN]: "Org IT Admin",
  [ROLE_ORG_FRAMEWORK_SPECIALIST]: "Org Framework Specialist",
  [STATUS_PENDING]: "Pending",
  [STATUS_SENT]: "Sent",
  [STATUS_SUCCESS]: "Success",
  [STATUS_ERROR]: "Failed",
  [STATUS_APPROVED]: "Approved",
  [STATUS_REJECTED]: "Rejected",
  [STATUS_UPLOADED]: "Uploaded",
  [STATUS_FAILED]: "Failed",
  [STATUS_PROCESSING]: "Processing",
  [STATUS_EXTRACTED]: "Extracted",
  [STATUS_ASSIGNED]: "Assigned",
  [STATUS_REVOKED]: "Revoked",
  [STATUS_FINALIZED]: "Finalized",
  [STATUS_REQUESTED]: "Requested",
  [STATUS_COMPLETED]: "Completed",
  [STATUS_CONNECTED]: "Connected",
  [STATUS_STARTED]: "Started",
  [STATUS_RUNNING]: "Running",
  [STATUS_DONE]: "Done",
  [STATUS_LOCKED]: "Locked",
  [STATUS_MERGED]: "Merged",
  [STATUS_LIVE]: "Live",
  [STATUS_SKIPPED]: "Skipped",
  [STATUS_RETURNED]: "Returned",
  [STATUS_SUPERSEDED]: "Superseded",
  [STATUS_IN_REVIEW]: "In Review",
  [STATUS_DEPLOYED]: "Deployed",
  [STATUS_ARCHIVED]: "Archived",
  [STATUS_IMPLEMENTED]: "Implemented",
  [STATUS_PARTIAL]: "Partially Implemented",
  [STATUS_NOT_IMPLEMENTED]: "Not Implemented",
  [STATUS_NOT_ASSESSED]: "Not Assessed",
  [STATUS_NOT_FINALIZED]: "Not Finalized",
  [STATUS_ACTIVE]: "Active",
  [STATUS_INACTIVE]: "Inactive",
  [STATUS_COMPLIANT]: "Compliant",
  [STATUS_NOT_COMPLIANT]: "Not-Compliant",
  [STATUS_EXPIRED]: "Expired",
  [STATUS_SCHEDULED]: "Scheduled",
  [STATUS_REQUIRES_ATTENTION]: "Requires Attention",
  [STATUS_IN_PROGRESS]: "In Progress",
  [STATUS_BLOCKED]: "Blocked",
  [STATUS_CANCELLED]: "Cancelled",
  [INBOX_ITEM_TYPE_TASK]: "Task",
  [INBOX_ITEM_TYPE_REQUEST]: "Request",
  [INBOX_ITEM_TYPE_ACTIVITY]: "Activity",
  [INBOX_DIRECTION_INCOMING]: "Awaiting Me",
  [INBOX_DIRECTION_OUTGOING]: "Sent by Me",
  [LOW]: "Low",
  [MEDIUM]: "Medium",
  [HIGH]: "High",
  [CRITICAL]: "Critical",
  [FRAMEWORK_TYPE_INDUSTRY]: "Industry",
  [FRAMEWORK_TYPE_CUSTOM]: "Custom",
};

export const CSS_CLASSES = {
  // ─── Base color variants ───────────────────────────────
  // Each variant bundles bg + text + border together.
  // Just pick a color and use .bg / .text / .border on it.

  RED: {
    bg: "bg-red-100 dark:bg-red-900/30",
    text: "text-red-800 dark:text-red-400",
    border: "border-red-200 dark:border-red-500/20",
  },
  RED_SOFT: {
    bg: "bg-red-50 dark:bg-red-500/10",
    text: "text-red-700 dark:text-red-300",
    border: "border-red-200 dark:border-red-500/20",
  },
  RED_STRONG: {
    bg: "bg-red-50 hover:bg-red-100 dark:bg-red-950/30",
    text: "text-red-600 dark:text-red-400 font-medium",
    border: "border-red-300",
  },

  GREEN: {
    bg: "bg-green-100 dark:bg-green-900/30",
    text: "text-green-800 dark:text-green-400",
    border: "border-green-200 dark:border-green-500/20",
  },
  GREEN_SOFT: {
    bg: "bg-green-50 dark:bg-green-500/10",
    text: "text-green-700 dark:text-green-300",
    border: "border-green-200 dark:border-green-500/20",
  },
  GREEN_STRONG: {
    bg: "bg-green-50",
    text: "text-green-600 dark:text-green-400 font-medium",
    border: "border-green-200 dark:border-green-500/20",
  },

  EMERALD: {
    bg: "bg-emerald-100 dark:bg-emerald-900/30",
    text: "text-emerald-800 dark:text-emerald-400",
    border: "border-emerald-200 dark:border-emerald-500/20",
  },
  EMERALD_STRONG: {
    bg: "bg-emerald-50 dark:bg-emerald-500/10",
    text: "text-emerald-600 dark:text-emerald-400 font-medium",
    border: "border-emerald-200 dark:border-emerald-500/20",
  },

  BLUE: {
    bg: "bg-blue-100 dark:bg-blue-900/30",
    text: "text-blue-800 dark:text-blue-400",
    border: "border-blue-200 dark:border-blue-500/20",
  },
  BLUE_SOFT: {
    bg: "bg-blue-50 dark:bg-blue-500/10",
    text: "text-blue-700 dark:text-blue-300",
    border: "border-blue-200 dark:border-blue-500/20",
  },
  BLUE_STRONG: {
    bg: "bg-blue-50",
    text: "text-blue-500 dark:text-blue-400 font-medium",
    border: "border-blue-200 dark:border-blue-500/20",
  },
  BLUE_SPIN: {
    bg: "bg-blue-50 dark:bg-blue-500/10",
    text: "text-blue-800 dark:text-blue-300 animate-spin",
    border: "border-blue-200 dark:border-blue-500/20",
  },

  YELLOW: {
    bg: "bg-yellow-100 dark:bg-yellow-900/30",
    text: "text-yellow-800 dark:text-yellow-400",
    border: "border-yellow-200 dark:border-yellow-500/20",
  },
  YELLOW_SOFT: {
    bg: "bg-yellow-50 dark:bg-yellow-500/10",
    text: "text-yellow-700 dark:text-yellow-300",
    border: "border-yellow-200 dark:border-yellow-500/20",
  },
  YELLOW_STRONG: {
    bg: "bg-yellow-50",
    text: "text-yellow-600 dark:text-yellow-400 font-medium",
    border: "border-yellow-300",
  },

  AMBER: {
    bg: "bg-amber-100 dark:bg-amber-900/30",
    text: "text-amber-800 dark:text-amber-400",
    border: "border-amber-200 dark:border-amber-500/20",
  },
  AMBER_SOFT: {
    bg: "bg-amber-50 dark:bg-amber-500/10",
    text: "text-amber-700 dark:text-amber-300",
    border: "border-amber-200 dark:border-amber-500/20",
  },
  AMBER_STRONG: {
    bg: "bg-amber-50 dark:bg-amber-500/10",
    text: "text-amber-500 dark:text-amber-400 font-medium",
    border: "border-amber-200 dark:border-amber-500/20",
  },

  PURPLE: {
    bg: "bg-purple-50 dark:bg-purple-500/10",
    text: "text-purple-800 dark:text-purple-300",
    border: "border-purple-200 dark:border-purple-500/20",
  },
  PURPLE_STRONG: {
    bg: "bg-purple-50 dark:bg-purple-500/10",
    text: "text-purple-600 dark:text-purple-400 font-medium",
    border: "border-purple-200 dark:border-purple-500/20",
  },
  VIOLET_PULSE: {
    bg: "bg-violet-50 dark:bg-violet-500/10",
    text: "text-violet-600 dark:text-violet-400 animate-pulse",
    border: "border-violet-200 dark:border-violet-500/20",
  },

  GRAY: {
    bg: "bg-gray-100 dark:bg-gray-900/30",
    text: "text-gray-800 dark:text-gray-400",
    border: "border-gray-200 dark:border-gray-500/20",
  },
  GRAY_SOFT: {
    bg: "bg-gray-50 dark:bg-gray-500/10",
    text: "text-gray-700 dark:text-gray-300",
    border: "border-gray-200 dark:border-gray-500/20",
  },
  GRAY_MUTED: {
    bg: "bg-gray-50 dark:bg-gray-500/10",
    text: "text-gray-600 dark:text-gray-400",
    border: "border-gray-200 dark:border-gray-500/20",
  },
  GRAY_STRONG: {
    bg: "bg-gray-50 dark:bg-gray-500/10",
    text: "text-gray-500 font-medium",
    border: "border-gray-200 dark:border-gray-500/20",
  },

  PRIMARY: {
    bg: "bg-primary/10",
    text: "text-primary",
    border: "border-primary/30",
  },
  PRIMARY_SOFT: {
    bg: "bg-primary/5 dark:bg-primary/10",
    text: "text-primary",
    border: "border-primary/20",
  },
  PRIMARY_BTN: {
    bg: "bg-primary/5 hover:bg-primary/10",
    text: "text-primary",
    border: "border-primary/30",
  },

  DESTRUCTIVE: {
    bg: "bg-destructive/10",
    text: "text-destructive",
    border: "border-red-300",
  },
  DESTRUCTIVE_STRONG: {
    bg: "bg-red-50 hover:bg-red-100 dark:bg-red-950/30",
    text: "text-destructive font-medium",
    border: "border-red-300",
  },

  MUTED: {
    bg: "bg-muted",
    text: "text-muted-foreground",
    border: "border-border",
  },
  MUTED_DISABLED: {
    bg: "bg-muted/30 cursor-not-allowed",
    text: "text-muted-foreground",
    border: "border-border",
  },
};

// ─── Convenience accessor ─────────────────────────────────────────
export function getClass(color, part) {
  return CSS_CLASSES[color][part];
}

export const isSuperAdmin = (role) => role === ROLE_SUPERADMIN;
export const isGlobalExpert = (role) => role === ROLE_GLOBAL_EXPERT;
export const isOrgExpert = (role) => role === ROLE_ORG_EXPERT;
export const isOrgAdmin = (role) => role === ROLE_ORG_ADMIN;
export const isOrgAuditor = (role) => role === ROLE_ORG_AUDITOR;
export const isOrgITAdmin = (role) => role === ROLE_ORG_IT_ADMIN;
export const isOrgFrameworkSpecialist = (role) =>
  role === ROLE_ORG_FRAMEWORK_SPECIALIST;
export const canManageEvidenceCollector = (role) =>
  isOrgITAdmin(role) || isOrgFrameworkSpecialist(role);

export const getRoleBadgeClass = (role) => {
  return ROLE_BADGE_CLASSES[role];
};

export const getRoleFilterLabel = (role) => {
  if (role === ROLE_SUPERADMIN) return LABELS[ROLE_SUPERADMIN];
  if (role === ROLE_GLOBAL_EXPERT) return LABELS[ROLE_GLOBAL_EXPERT];
  if (role === ROLE_ORG_EXPERT) return LABELS[ROLE_ORG_EXPERT];
  if (role === ROLE_ORG_ADMIN) return LABELS[ROLE_ORG_ADMIN];
  if (role === ROLE_ORG_AUDITOR) return LABELS[ROLE_ORG_AUDITOR];
  if (role === ROLE_ORG_IT_ADMIN) return LABELS[ROLE_ORG_IT_ADMIN];
  if (role === ROLE_ORG_FRAMEWORK_SPECIALIST)
    return LABELS[ROLE_ORG_FRAMEWORK_SPECIALIST];
  return "All Roles";
};

export const getStatusFilterLabel = (status) => {
  if (status === "true") return LABELS[STATUS_ACTIVE];
  if (status === "false") return LABELS[STATUS_INACTIVE];
  return "Activity Status";
};

export const createActiveStatusFilterAction = (
  statusFilter,
  onSelectStatus
) => ({
  type: "dropdown",
  label: getStatusFilterLabel(statusFilter),
  triggerClassName: "w-fit",
  options: [
    { label: "All Status", onClick: () => onSelectStatus("") },
    {
      label: LABELS[STATUS_ACTIVE],
      onClick: () => onSelectStatus("true"),
      separatorBefore: true,
    },
    {
      label: LABELS[STATUS_INACTIVE],
      onClick: () => onSelectStatus("false"),
    },
  ],
});

export const getRoleLabel = (role) => {
  if (role === ROLE_GLOBAL_EXPERT) return LABELS[ROLE_GLOBAL_EXPERT];
  if (role === ROLE_ORG_EXPERT) return LABELS[ROLE_ORG_EXPERT];
  if (role === ROLE_ORG_ADMIN) return LABELS[ROLE_ORG_ADMIN];
  if (role === ROLE_SUPERADMIN) return LABELS[ROLE_SUPERADMIN];
  if (role === ROLE_ORG_AUDITOR) return LABELS[ROLE_ORG_AUDITOR];
  if (role === ROLE_ORG_IT_ADMIN) return LABELS[ROLE_ORG_IT_ADMIN];
  if (role === ROLE_ORG_FRAMEWORK_SPECIALIST)
    return LABELS[ROLE_ORG_FRAMEWORK_SPECIALIST];
  return LABELS[ROLE_ORG_ADMIN];
};

export const getAssignmentStatusFilterLabel = (status) => {
  if (status === STATUS_ASSIGNED) return LABELS[STATUS_ASSIGNED];
  if (status === STATUS_REVOKED) return LABELS[STATUS_REVOKED];
  return "Assignment Status";
};

export const getSubscriptionStatusFilterLabel = (status) => {
  if (!status) return "Subscription Status";
  return LABELS[status] || status;
};

export const getFinalizationStatusFilterLabel = (finalizationStatus) => {
  if (finalizationStatus === STATUS_FINALIZED) return LABELS[STATUS_FINALIZED];
  if (finalizationStatus === STATUS_PENDING)
    return LABELS[STATUS_NOT_FINALIZED];
  return "Finalization Status";
};

export const getAccessStatusFilterLabel = (status) => {
  if (status === STATUS_PENDING) return LABELS[STATUS_PENDING];
  if (status === STATUS_APPROVED) return LABELS[STATUS_APPROVED];
  if (status === STATUS_REJECTED) return LABELS[STATUS_REJECTED];
  if (status === STATUS_REVOKED) return LABELS[STATUS_REVOKED];
  return "Access Status";
};

export const getAiStatusFilterLabel = (status) => {
  if (status === STATUS_UPLOADED) return LABELS[STATUS_UPLOADED];
  if (status === STATUS_FAILED) return LABELS[STATUS_FAILED];
  if (status === STATUS_PENDING) return LABELS[STATUS_PENDING];
  if (status === STATUS_PROCESSING) return LABELS[STATUS_PROCESSING];
  if (status === STATUS_EXTRACTED) return LABELS[STATUS_EXTRACTED];
  return "Ai Extraction";
};

export const getApprovalFilterLabel = (status) => {
  if (status === STATUS_APPROVED) return LABELS[STATUS_APPROVED];
  if (status === STATUS_REJECTED) return LABELS[STATUS_REJECTED];
  if (status === STATUS_PENDING) return LABELS[STATUS_PENDING];
  return "Approval";
};

export const getSeverityFilterLabel = (severity) => {
  if (severity === HIGH) return HIGH;
  if (severity === MEDIUM) return MEDIUM;
  if (severity === LOW) return LOW;
  return "All Severities";
};

export const getReviewStatusFilterLabel = (status) => {
  if (status === STATUS_PENDING) return LABELS[STATUS_PENDING];
  if (status === STATUS_REQUESTED) return LABELS[STATUS_REQUESTED];
  if (status === STATUS_APPROVED) return LABELS[STATUS_APPROVED];
  if (status === STATUS_REJECTED) return LABELS[STATUS_REJECTED];
  return "Review Status";
};

export const getAiExtractionStatusFilterLabel = (status) => {
  if (status === STATUS_PENDING) return LABELS[STATUS_PENDING];
  if (status === STATUS_UPLOADED) return LABELS[STATUS_UPLOADED];
  if (status === STATUS_FAILED) return LABELS[STATUS_FAILED];
  if (status === STATUS_PROCESSING) return LABELS[STATUS_PROCESSING];
  if (status === STATUS_EXTRACTED) return LABELS[STATUS_EXTRACTED];
  return "AI Extraction";
};

export const getApprovalStatusLabel = (status) => {
  if (status === STATUS_APPROVED) return LABELS[STATUS_APPROVED];
  if (status === STATUS_REJECTED) return LABELS[STATUS_REJECTED];
  return LABELS[STATUS_PENDING];
};

export const getReviewIcon = (role, hasComment, isReadOnly = false) => {
  if (isOrgAuditor(role) || isReadOnly) return "eye";
  return hasComment ? "edit" : "plus";
};

export const statusVariantMap = {
  [STATUS_PENDING]: COLOR_AMBER,
  [STATUS_RETURNED]: COLOR_DESTRUCTIVE,
  [STATUS_LIVE]: COLOR_GREEN,
  [STATUS_SUPERSEDED]: COLOR_BLUE,
  [STATUS_REVOKED]: COLOR_DESTRUCTIVE,
  [STATUS_ARCHIVED]: COLOR_DESTRUCTIVE,
};

export const typeVariantMap = {
  [STATUS_PRE_RELEASE]: COLOR_AMBER,
  [STATUS_IN_REVIEW]: COLOR_AMBER,
  [STATUS_DEPLOYED]: COLOR_BLUE,
  [STATUS_ARCHIVED]: COLOR_DESTRUCTIVE,
};

// ─── Status class helpers (using new flat CSS_CLASSES) ─────────────

export const getAssignedFrameworkApprovalStatusClass = (status) => {
  if (status === STATUS_ASSIGNED)
    return `${CSS_CLASSES.PRIMARY.bg} ${CSS_CLASSES.PRIMARY.border} ${CSS_CLASSES.PRIMARY.text}`;
  if (status === STATUS_REVOKED)
    return `${CSS_CLASSES.RED_SOFT.bg} ${CSS_CLASSES.RED.border} ${CSS_CLASSES.RED_SOFT.text}`;
  return `${CSS_CLASSES.YELLOW_SOFT.bg} ${CSS_CLASSES.YELLOW.border} ${CSS_CLASSES.YELLOW_SOFT.text}`;
};

export const getApprovalStatusClass = (status) => {
  if (status === STATUS_APPROVED)
    return `${CSS_CLASSES.PRIMARY.bg} ${CSS_CLASSES.PRIMARY.text}`;
  if (status === STATUS_REJECTED)
    return `${CSS_CLASSES.RED_SOFT.bg} ${CSS_CLASSES.RED_SOFT.text}`;
  return `${CSS_CLASSES.YELLOW_SOFT.bg} ${CSS_CLASSES.YELLOW_SOFT.text}`;
};

export const aiExtractionConfig = {
  [STATUS_PENDING]: {
    label: LABELS[STATUS_PENDING],
    icon: "hourglass",
    textClass: CSS_CLASSES.AMBER_STRONG.text,
    buttonText: "Extract",
    buttonIcon: "robot",
    buttonDisabled: false,
    buttonClass: `${CSS_CLASSES.PRIMARY.text} ${CSS_CLASSES.PRIMARY.border} ${CSS_CLASSES.PRIMARY_BTN.bg}`,
  },

  [STATUS_UPLOADED]: {
    label: LABELS[STATUS_UPLOADED],
    icon: "upload",
    textClass: CSS_CLASSES.BLUE_STRONG.text,
    buttonText: "Extract",
    buttonIcon: "robot",
    buttonDisabled: true,
    buttonClass: `${CSS_CLASSES.MUTED_DISABLED.text} ${CSS_CLASSES.MUTED_DISABLED.border} ${CSS_CLASSES.MUTED_DISABLED.bg}`,
  },

  [STATUS_PROCESSING]: {
    label: LABELS[STATUS_PROCESSING],
    icon: "loader",
    textClass: CSS_CLASSES.VIOLET_PULSE.text,
    buttonText: "Extract",
    buttonIcon: "robot",
    buttonDisabled: true,
    buttonClass: `${CSS_CLASSES.MUTED_DISABLED.text} ${CSS_CLASSES.MUTED_DISABLED.border} ${CSS_CLASSES.MUTED_DISABLED.bg}`,
  },

  [STATUS_EXTRACTED]: {
    label: LABELS[STATUS_EXTRACTED],
    icon: "verified",
    textClass: CSS_CLASSES.GREEN_STRONG.text,
    buttonText: "Extract",
    buttonIcon: "robot",
    buttonDisabled: true,
    buttonClass: `${CSS_CLASSES.MUTED_DISABLED.text} ${CSS_CLASSES.MUTED_DISABLED.border} ${CSS_CLASSES.MUTED_DISABLED.bg}`,
  },

  [STATUS_FAILED]: {
    label: LABELS[STATUS_FAILED],
    icon: "alert-circle",
    textClass: CSS_CLASSES.RED_STRONG.text,
    buttonText: "Retry",
    buttonIcon: "refresh",
    buttonDisabled: false,
    buttonClass: `${CSS_CLASSES.RED_STRONG.text} ${CSS_CLASSES.RED_STRONG.border} ${CSS_CLASSES.RED_STRONG.bg}`,
  },
};

// Centralized visual mapping for statuses (icons + color classes)
export const STATUS_VISUALS = {
  [STATUS_PENDING]: {
    icon: "hourglass",
    bgColor: CSS_CLASSES.YELLOW_SOFT.bg,
    borderColor: CSS_CLASSES.YELLOW_SOFT.border,
    iconColor: CSS_CLASSES.YELLOW_SOFT.text,
    labelColor: CSS_CLASSES.YELLOW_SOFT.text,
    label: LABELS[STATUS_PENDING],
  },
  [STATUS_REQUESTED]: {
    icon: "send",
    bgColor: CSS_CLASSES.AMBER_SOFT.bg,
    borderColor: CSS_CLASSES.AMBER_SOFT.border,
    iconColor: CSS_CLASSES.AMBER_SOFT.text,
    labelColor: CSS_CLASSES.AMBER_SOFT.text,
    label: LABELS[STATUS_REQUESTED],
  },
  [STATUS_APPROVED]: {
    icon: "verified",
    bgColor: CSS_CLASSES.GREEN_SOFT.bg,
    borderColor: CSS_CLASSES.GREEN_SOFT.border,
    iconColor: CSS_CLASSES.GREEN_SOFT.text,
    labelColor: CSS_CLASSES.GREEN_SOFT.text,
    label: LABELS[STATUS_APPROVED],
  },
  [STATUS_COMPLETED]: {
    icon: "verified",
    bgColor: CSS_CLASSES.GREEN_SOFT.bg,
    borderColor: CSS_CLASSES.GREEN_SOFT.border,
    iconColor: CSS_CLASSES.GREEN_SOFT.text,
    labelColor: CSS_CLASSES.GREEN_SOFT.text,
    label: LABELS[STATUS_COMPLETED],
  },
  [STATUS_EXTRACTED]: {
    icon: "verified",
    bgColor: CSS_CLASSES.GREEN_SOFT.bg,
    borderColor: CSS_CLASSES.GREEN_SOFT.border,
    iconColor: CSS_CLASSES.GREEN_SOFT.text,
    labelColor: CSS_CLASSES.GREEN_SOFT.text,
    label: LABELS[STATUS_EXTRACTED],
  },
  [STATUS_PROCESSING]: {
    icon: "loader",
    bgColor: CSS_CLASSES.BLUE_SOFT.bg,
    borderColor: CSS_CLASSES.BLUE_SOFT.border,
    iconColor: CSS_CLASSES.BLUE_SPIN.text,
    labelColor: CSS_CLASSES.BLUE_SOFT.text,
    label: LABELS[STATUS_PROCESSING],
  },
  [STATUS_UPLOADED]: {
    icon: "upload",
    bgColor: CSS_CLASSES.PURPLE.bg,
    borderColor: CSS_CLASSES.PURPLE.border,
    iconColor: CSS_CLASSES.PURPLE.text,
    labelColor: CSS_CLASSES.PURPLE.text,
    label: LABELS[STATUS_UPLOADED],
  },
  [STATUS_FAILED]: {
    icon: "error",
    bgColor: CSS_CLASSES.RED_SOFT.bg,
    borderColor: CSS_CLASSES.RED_SOFT.border,
    iconColor: CSS_CLASSES.RED_SOFT.text,
    labelColor: CSS_CLASSES.RED_SOFT.text,
    label: LABELS[STATUS_FAILED],
  },
  [STATUS_REJECTED]: {
    icon: "close-circle",
    bgColor: CSS_CLASSES.RED_SOFT.bg,
    borderColor: CSS_CLASSES.RED_SOFT.border,
    iconColor: CSS_CLASSES.RED_SOFT.text,
    labelColor: CSS_CLASSES.RED_SOFT.text,
    label: LABELS[STATUS_REJECTED],
  },
  [STATUS_SKIPPED]: {
    icon: "warning",
    bgColor: CSS_CLASSES.YELLOW_SOFT.bg,
    borderColor: CSS_CLASSES.YELLOW_SOFT.border,
    iconColor: CSS_CLASSES.YELLOW_SOFT.text,
    labelColor: CSS_CLASSES.YELLOW_SOFT.text,
    label: LABELS[STATUS_SKIPPED],
  },
  [STATUS_LIVE]: {
    icon: "verified",
    bgColor: CSS_CLASSES.GREEN_SOFT.bg,
    borderColor: CSS_CLASSES.GREEN_SOFT.border,
    iconColor: CSS_CLASSES.GREEN_SOFT.text,
    labelColor: CSS_CLASSES.GREEN_SOFT.text,
    label: LABELS[STATUS_LIVE],
  },
  [STATUS_RETURNED]: {
    icon: "refresh",
    bgColor: CSS_CLASSES.RED_SOFT.bg,
    borderColor: CSS_CLASSES.RED_SOFT.border,
    iconColor: CSS_CLASSES.RED_SOFT.text,
    labelColor: CSS_CLASSES.RED_SOFT.text,
    label: LABELS[STATUS_RETURNED],
  },
  [STATUS_SUPERSEDED]: {
    icon: "arrow-up",
    bgColor: CSS_CLASSES.BLUE_SOFT.bg,
    borderColor: CSS_CLASSES.BLUE_SOFT.border,
    iconColor: CSS_CLASSES.BLUE_SOFT.text,
    labelColor: CSS_CLASSES.BLUE_SOFT.text,
    label: LABELS[STATUS_SUPERSEDED],
  },
  [STATUS_IN_REVIEW]: {
    icon: "hourglass",
    bgColor: CSS_CLASSES.AMBER_SOFT.bg,
    borderColor: CSS_CLASSES.AMBER_SOFT.border,
    iconColor: CSS_CLASSES.AMBER_SOFT.text,
    labelColor: CSS_CLASSES.AMBER_SOFT.text,
    label: LABELS[STATUS_IN_REVIEW],
  },
  [STATUS_DEPLOYED]: {
    icon: "verified",
    bgColor: CSS_CLASSES.PRIMARY_SOFT.bg,
    borderColor: CSS_CLASSES.PRIMARY_SOFT.border,
    iconColor: CSS_CLASSES.PRIMARY_SOFT.text,
    labelColor: CSS_CLASSES.PRIMARY_SOFT.text,
    label: LABELS[STATUS_DEPLOYED],
  },
  [STATUS_REVOKED]: {
    icon: "close-circle",
    bgColor: CSS_CLASSES.RED_SOFT.bg,
    borderColor: CSS_CLASSES.RED_SOFT.border,
    iconColor: CSS_CLASSES.RED_SOFT.text,
    labelColor: CSS_CLASSES.RED_SOFT.text,
    label: LABELS[STATUS_REVOKED],
  },
  [STATUS_ARCHIVED]: {
    icon: "archive",
    bgColor: CSS_CLASSES.GRAY_SOFT.bg,
    borderColor: CSS_CLASSES.GRAY_SOFT.border,
    iconColor: CSS_CLASSES.GRAY_SOFT.text,
    labelColor: CSS_CLASSES.GRAY_SOFT.text,
    label: LABELS[STATUS_ARCHIVED],
  },
  [STATUS_NOT_ASSESSED]: {
    icon: "minus-circle",
    bgColor: CSS_CLASSES.GRAY_SOFT.bg,
    borderColor: CSS_CLASSES.GRAY_SOFT.border,
    iconColor: CSS_CLASSES.GRAY_MUTED.text,
    labelColor: CSS_CLASSES.GRAY_MUTED.text,
    label: LABELS[STATUS_NOT_ASSESSED],
  },
  default: {
    icon: "warning",
    bgColor: CSS_CLASSES.YELLOW_SOFT.bg,
    borderColor: CSS_CLASSES.YELLOW_SOFT.border,
    iconColor: CSS_CLASSES.YELLOW_SOFT.text,
    labelColor: CSS_CLASSES.YELLOW_SOFT.text,
    label: "Unknown",
  },
};

export const getStatusVisual = (status) => {
  const key = String(status || "").toLowerCase();
  return STATUS_VISUALS[key] || STATUS_VISUALS.default;
};

export const getRequestActionLabel = (requestStatus, hasRequested) => {
  if (requestStatus === STATUS_REVOKED || requestStatus === STATUS_REJECTED)
    return "Re-request Access";
  if (hasRequested) return "Access Requested";
  return "Request Access";
};

export const getRequestActionIcon = (requestStatus, hasRequested) => {
  if (requestStatus === STATUS_REVOKED || requestStatus === STATUS_REJECTED)
    return "refresh";
  if (hasRequested) return "check";
  return "plus";
};

// ---------------------------------------------------------------------------
// Similarity / Semantic Score helpers
// ---------------------------------------------------------------------------

export const getScoreColor = (score) => {
  if (score >= 80) return "#0d9488"; // teal  — High
  if (score >= 60) return "#f59e0b"; // amber — Medium
  return "#ef4444"; // red   — Low
};

export const getScoreLabel = (score) => {
  if (score >= 80) return LABELS[HIGH];
  if (score >= 60) return LABELS[MEDIUM];
  return LABELS[LOW];
};

export const getScoreMatchClass = (score) => {
  if (score >= 80) return HIGH;
  if (score >= 60) return MEDIUM;
  return LOW;
};

// Returns { color, bgColor } for inline styles
export const getScoreStyle = (score) => {
  const color = getScoreColor(score);
  return { color, backgroundColor: `${color}15` };
};

// ---------------------------------------------------------------------------
// Gap Analysis implementation-status helpers
// ---------------------------------------------------------------------------

export const getGapStatusStyle = (status) => {
  let color = "#6b7280"; // default gray
  switch (status?.toLowerCase()) {
    case STATUS_IMPLEMENTED:
      color = "#16a34a"; // green
      break;
    case STATUS_PARTIAL:
      color = "#d97706"; // amber
      break;
    case STATUS_NOT_IMPLEMENTED:
      color = "#dc2626"; // red
      break;
    case STATUS_NOT_ASSESSED:
      color = "#6b7280"; // gray
      break;
  }
  return { color, backgroundColor: `${color}1a` };
};

export const getFrameworkHealthConfig = (readiness = 0) => {
  if (readiness >= 80) {
    return { tagClass: "bg-primary", barColor: "bg-primary" };
  }
  if (readiness >= 50) {
    return { tagClass: "bg-yellow-500", barColor: "bg-yellow-500" };
  }
  return { tagClass: "bg-destructive", barColor: "bg-destructive" };
};

export function getStatusTextColor(status) {
  const s = String(status || "").toLowerCase();
  if (s === STATUS_COMPLIANT) return CSS_CLASSES.EMERALD_STRONG.text;
  if (s === STATUS_NOT_COMPLIANT) return CSS_CLASSES.DESTRUCTIVE_STRONG.text;
  if (s === STATUS_NOT_ASSESSED) return CSS_CLASSES.GRAY_STRONG.text;
  if (s === STATUS_REQUIRES_ATTENTION || s === "requires attention")
    return CSS_CLASSES.AMBER_STRONG.text;
  return "";
}

export function getPriorityTextColor(priority) {
  const p = String(priority || "").toLowerCase();
  if (p === LOW) return CSS_CLASSES.EMERALD_STRONG.text;
  if (p === MEDIUM) return CSS_CLASSES.BLUE_STRONG.text;
  if (p === HIGH) return CSS_CLASSES.AMBER_STRONG.text;
  if (p === CRITICAL) return CSS_CLASSES.DESTRUCTIVE_STRONG.text;
  return "";
}

export function getConfidenceTextColor(confidence) {
  const c = String(confidence || "").toLowerCase();
  if (c === HIGH.toLowerCase()) return CSS_CLASSES.EMERALD_STRONG.text;
  if (c === MEDIUM.toLowerCase()) return CSS_CLASSES.AMBER_STRONG.text;
  if (c === LOW.toLowerCase()) return CSS_CLASSES.RED_STRONG.text;
  return "";
}

export const COMPLIANCE_STATUS_OPTIONS = [
  {
    label: LABELS[STATUS_COMPLIANT],
    value: STATUS_COMPLIANT,
    colorClass: getStatusTextColor(STATUS_COMPLIANT),
  },
  {
    label: LABELS[STATUS_NOT_COMPLIANT],
    value: STATUS_NOT_COMPLIANT,
    colorClass: getStatusTextColor(STATUS_NOT_COMPLIANT),
  },
  {
    label: LABELS[STATUS_NOT_ASSESSED],
    value: STATUS_NOT_ASSESSED,
    colorClass: getStatusTextColor(STATUS_NOT_ASSESSED),
  },
  {
    label: LABELS[STATUS_REQUIRES_ATTENTION],
    value: STATUS_REQUIRES_ATTENTION,
    colorClass: getStatusTextColor(STATUS_REQUIRES_ATTENTION),
  },
];

export const FEEDBACK_PRIORITY_OPTIONS = [
  {
    label: LABELS[LOW],
    value: LOW,
    colorClass: getPriorityTextColor(LOW),
  },
  {
    label: LABELS[MEDIUM],
    value: MEDIUM,
    colorClass: getPriorityTextColor(MEDIUM),
  },
  {
    label: LABELS[HIGH],
    value: HIGH,
    colorClass: getPriorityTextColor(HIGH),
  },
  {
    label: LABELS[CRITICAL],
    value: CRITICAL,
    colorClass: getPriorityTextColor(CRITICAL),
  },
];

export const CONFIDENCE_OPTIONS = [
  {
    label: LABELS[HIGH],
    value: HIGH,
    colorClass: getConfidenceTextColor(HIGH),
  },
  {
    label: LABELS[MEDIUM],
    value: MEDIUM,
    colorClass: getConfidenceTextColor(MEDIUM),
  },
  {
    label: LABELS[LOW],
    value: LOW,
    colorClass: getConfidenceTextColor(LOW),
  },
];

export const getSendStatusFilterLabel = (status) => {
  if (status === STATUS_SENT) return LABELS[STATUS_SENT];
  if (status === STATUS_FAILED) return LABELS[STATUS_FAILED];
  return "Status";
};

export const FRAMEWORK_TYPE_OPTIONS = [
  { value: FRAMEWORK_TYPE_INDUSTRY, label: LABELS[FRAMEWORK_TYPE_INDUSTRY] },
  { value: FRAMEWORK_TYPE_CUSTOM, label: LABELS[FRAMEWORK_TYPE_CUSTOM] },
];

export const getFrameworkTypeFilterLabel = (type) => {
  if (type === FRAMEWORK_TYPE_INDUSTRY) return LABELS[FRAMEWORK_TYPE_INDUSTRY];
  if (type === FRAMEWORK_TYPE_CUSTOM) return LABELS[FRAMEWORK_TYPE_CUSTOM];
  return "Framework Type";
};

export const MFA_SETUP_STEPS = [
  {
    number: "01",
    label: "Setup",
    icon: "qr-code-scanner",
    title: "Connect Your App",
    description:
      "Scan the QR code using Google Authenticator or Microsoft Authenticator.",
  },
  {
    number: "02",
    label: "Verify",
    icon: "key-square",
    title: "Verify Your Code",
    description:
      "Enter the six-digit verification code displayed in your authenticator app.",
  },
  {
    number: "03",
    label: "Recovery Codes",
    icon: "file-lock",
    title: "Save Recovery Codes",
    description:
      "Save your backup recovery codes securely for future account recovery.",
  },
];

// ─── Workspace Inbox & Framework Tracking ─────────────────────────────────────

export const INBOX_TABS = [
  { key: "all", label: "All" },
  { key: "action-required", label: "Action Required" },
  { key: "requests", label: "Requests" },
  { key: "activity", label: "Activity" },
];

export const FRAMEWORK_TRACKING_DETAIL_TABS = [
  { key: "timeline", label: "Chronological Timeline" },
  { key: "versions", label: "Package Versions & Reviews" },
  { key: "history", label: "Assignments & Subscription" },
];

export const OFFICIAL_LIFECYCLE_STAGES = [
  { key: "uploaded", label: "Framework Uploaded" },
  { key: "extraction", label: "AI Extraction & Review" },
  { key: "finalized", label: "Finalized in Catalog" },
];

export const ASSIGNMENT_LIFECYCLE_STAGES = [
  { key: "governance", label: "Official Governance" },
  { key: "assigned", label: "Org Assigned" },
  { key: "assessment", label: "Assessment" },
  { key: "preparation", label: "Package Prep" },
  { key: "in_review", label: "Expert Review" },
  { key: "approved", label: "Approved" },
  { key: "live", label: "LIVE Deployed" },
];

export const INBOX_STATUS_BADGE_COLORS = {
  [STATUS_PENDING]: COLOR_AMBER,
  [STATUS_IN_PROGRESS]: COLOR_BLUE,
  [STATUS_COMPLETED]: COLOR_EMERALD,
  [STATUS_BLOCKED]: COLOR_RED,
  [STATUS_CANCELLED]: COLOR_GRAY,
};

export const INBOX_PRIORITY_BADGE_COLORS = {
  [HIGH]: COLOR_RED,
  [MEDIUM]: COLOR_AMBER,
  [LOW]: COLOR_GRAY,
};

export const TRACKING_STAGE_BADGE_COLORS = {
  [STATUS_LIVE]: COLOR_EMERALD,
  [STATUS_IN_REVIEW]: COLOR_BLUE,
  [STATUS_IN_PROGRESS]: COLOR_AMBER,
  [STATUS_EXPIRED]: COLOR_RED,
  [STATUS_REVOKED]: COLOR_RED,
};

export const TRACKING_SUBSCRIPTION_BADGE_COLORS = {
  [STATUS_ACTIVE]: COLOR_EMERALD,
  [STATUS_EXPIRED]: COLOR_RED,
  [STATUS_REVOKED]: COLOR_GRAY,
};

export const getInboxStatusFilterLabel = (status) => {
  if (!status || status === "all") return "All Status";
  return LABELS[status] || "All Status";
};

export const getInboxPriorityFilterLabel = (priority) => {
  if (!priority || priority === "all") return "All Priority";
  return LABELS[priority] || "All Priority";
};

export const getInboxDirectionFilterLabel = (direction) => {
  if (!direction || direction === "all") return "All Directions";
  return LABELS[direction] || "All Directions";
};

export const getTrackingStageFilterLabel = (stage, isOfficial = false) => {
  if (isOfficial) {
    if (stage === STATUS_LIVE) return "Finalized in Catalog";
    if (stage === STATUS_IN_PROGRESS) return "AI Extraction / Review";
    if (!stage || stage === "all") return "All Stages";
    return LABELS[stage] || "All Stages";
  }
  if (stage === STATUS_LIVE) return "LIVE Deployed";
  if (stage === STATUS_IN_PROGRESS) return "Package Prep";
  if (!stage || stage === "all") return "All Stages";
  return LABELS[stage] || "All Stages";
};
