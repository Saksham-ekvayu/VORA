export const queryKeys = Object.freeze({
  auth: {
    all: ["auth"],
    mfaStatus: () => ["auth", "mfa-status"],
  },
  profile: {
    all: ["profile"],
    current: () => ["profile", "current"],
  },
  inbox: {
    all: ["inbox"],
    summary: () => ["inbox", "summary"],
    items: (params = {}) => ["inbox", "items", params],
    tasks: (params = {}) => ["inbox", "tasks", params],
    requests: (params = {}) => ["inbox", "requests", params],
    activity: (params = {}) => ["inbox", "activity", params],
    taskDetail: (taskId) => ["inbox", "task", taskId],
  },
  notifications: {
    all: ["notifications"],
    counts: () => ["notifications", "counts"],
    list: (params = {}) => ["notifications", "list", params],
  },
  frameworkTracking: {
    all: ["framework-tracking"],
    list: (params = {}) => ["framework-tracking", "list", params],
    detail: (trackingId) => ["framework-tracking", "detail", trackingId],
  },
  frameworks: {
    all: ["frameworks"],
    list: (params = {}) => ["frameworks", "list", params],
    detail: (id) => ["frameworks", "detail", id],
  },
  assignedFrameworks: {
    all: ["assigned-frameworks"],
    list: (params = {}) => ["assigned-frameworks", "list", params],
    detail: (id) => ["assigned-frameworks", "detail", id],
  },
  frameworkCategories: {
    all: ["framework-categories"],
    list: (params = {}) => ["framework-categories", "list", params],
    access: (params = {}) => ["framework-categories", "access", params],
  },
  deploymentFrameworks: {
    all: ["deployment-frameworks"],
    list: (params = {}) => ["deployment-frameworks", "list", params],
    detail: (id) => ["deployment-frameworks", "detail", id],
    analysis: (id, params = {}) => [
      "deployment-frameworks",
      "analysis",
      id,
      params,
    ],
  },
  deploymentDocuments: {
    all: ["deployment-documents"],
    list: (params = {}) => ["deployment-documents", "list", params],
    detail: (id) => ["deployment-documents", "detail", id],
  },
  evidenceCollector: {
    all: ["evidence-collector"],
    devices: (params = {}) => ["evidence-collector", "devices", params],
    monitoring: (params = {}) => ["evidence-collector", "monitoring", params],
  },
  dashboards: {
    all: ["dashboards"],
    summary: (scope, params = {}) => ["dashboards", scope, params],
  },
  organizations: {
    all: ["organizations"],
    list: (params = {}) => ["organizations", "list", params],
    detail: (id) => ["organizations", "detail", id],
  },
  users: {
    all: ["users"],
    list: (params = {}) => ["users", "list", params],
    detail: (id) => ["users", "detail", id],
  },
  table: {
    all: ["table"],
    list: (tableKey, params = {}) => ["table", tableKey, params],
  },
});
