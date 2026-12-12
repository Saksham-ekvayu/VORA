import { queryClient } from "./queryClient.js";
import { queryKeys } from "./queryKeys.js";

const MUTATION_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

const DOMAIN_INVALIDATION_RULES = [
  {
    prefixes: ["/users", "/profile"],
    keys: [
      queryKeys.users.all,
      queryKeys.table.all,
      queryKeys.profile.all,
      queryKeys.dashboards.all,
      queryKeys.inbox.all,
    ],
  },
  {
    prefixes: ["/organizations"],
    keys: [
      queryKeys.organizations.all,
      queryKeys.table.all,
      queryKeys.profile.all,
      queryKeys.dashboards.all,
    ],
  },
  {
    prefixes: ["/framework-categories", "/framework-access"],
    keys: [
      queryKeys.frameworkCategories.all,
      queryKeys.table.all,
      queryKeys.inbox.all,
      queryKeys.frameworkTracking.all,
      queryKeys.dashboards.all,
    ],
  },
  {
    prefixes: ["/frameworks"],
    keys: [
      queryKeys.frameworks.all,
      queryKeys.table.all,
      queryKeys.inbox.all,
      queryKeys.frameworkTracking.all,
      queryKeys.dashboards.all,
    ],
  },
  {
    prefixes: ["/assignment-frameworks", "/framework-assignments"],
    keys: [
      queryKeys.assignedFrameworks.all,
      queryKeys.table.all,
      queryKeys.inbox.all,
      queryKeys.frameworkTracking.all,
      queryKeys.dashboards.all,
    ],
  },
  {
    prefixes: ["/deployment-frameworks"],
    keys: [
      queryKeys.deploymentFrameworks.all,
      queryKeys.deploymentDocuments.all,
      queryKeys.table.all,
      queryKeys.inbox.all,
      queryKeys.frameworkTracking.all,
      queryKeys.dashboards.all,
    ],
  },
  {
    prefixes: ["/deployment-documents"],
    keys: [queryKeys.deploymentDocuments.all, queryKeys.table.all],
  },
  {
    prefixes: ["/evidence-collector"],
    keys: [
      queryKeys.evidenceCollector.all,
      queryKeys.table.all,
      queryKeys.dashboards.all,
    ],
  },
  {
    prefixes: ["/auth/mfa"],
    keys: [queryKeys.auth.all],
  },
  {
    prefixes: ["/notifications"],
    keys: [queryKeys.notifications.all],
  },
  {
    prefixes: ["/inbox"],
    keys: [queryKeys.inbox.all],
  },
  {
    prefixes: ["/dashboard", "/compliance-agent"],
    keys: [queryKeys.dashboards.all, queryKeys.table.all],
  },
];

export function resolveInvalidationKeys(method, normalizedPath) {
  const upperMethod = String(method || "GET").toUpperCase();
  if (!MUTATION_METHODS.has(upperMethod) || !normalizedPath) {
    return [];
  }

  const matched = DOMAIN_INVALIDATION_RULES.find((rule) =>
    rule.prefixes.some((prefix) => normalizedPath.startsWith(prefix))
  );

  if (matched) {
    return matched.keys;
  }

  return [queryKeys.table.all, queryKeys.dashboards.all];
}

export function invalidateQueriesForMutation(method, normalizedPath) {
  const keys = resolveInvalidationKeys(method, normalizedPath);
  if (keys.length === 0) {
    return;
  }

  for (const queryKey of keys) {
    void queryClient.invalidateQueries({ queryKey });
  }
}
