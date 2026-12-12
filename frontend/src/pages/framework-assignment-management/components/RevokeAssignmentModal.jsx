/* eslint-disable react/prop-types */

import Icon from "@/components/custom/icon/Icon";
import { ConfirmModal } from "@/components/custom/modal";

const MODAL_CONFIGS = {
  revoke: {
    icon: "close-circle",
    title: "Revoke Framework Assignment",
    description:
      "Revoke framework assignment for organization. This action cannot be undone.",
    actionLabel: "Revoke Assignment",
    savingLabel: "Revoking...",
    actionIcon: "close-circle",
    actionVariant: "default",
    borderColor: "border-red-500",
    badgeBg:
      "bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400",
    badgeText: "Assigned",
    confirmText:
      "Are you sure you want to revoke this framework assignment? The organization will lose access to this framework.",
  },
  delete: {
    icon: "delete",
    title: "Delete Framework Assignment",
    description:
      "Permanently delete revoked framework assignment. This action cannot be undone.",
    actionLabel: "Delete Assignment",
    savingLabel: "Deleting...",
    actionIcon: "delete",
    actionVariant: "destructive",
    borderColor: "border-red-600",
    badgeBg: "bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400",
    badgeText: "Revoked",
    confirmText:
      "Are you sure you want to permanently delete this framework assignment record? This action cannot be undone.",
  },
};

export default function RevokeAssignmentModal({
  type = "revoke",
  assignment,
  onConfirm,
  onCancel,
}) {
  const config = MODAL_CONFIGS[type] || MODAL_CONFIGS.revoke;

  return (
    <ConfirmModal
      onCancel={onCancel}
      onConfirm={onConfirm}
      icon={config.icon}
      title={config.title}
      description={config.description}
      actionLabel={config.actionLabel}
      savingLabel={config.savingLabel}
      actionIcon={config.actionIcon}
      actionVariant={config.actionVariant}
    >
      <p className="text-muted-foreground text-xs leading-relaxed">
        {config.confirmText}
      </p>

      <div className={`bg-muted rounded p-3 border-l-4 ${config.borderColor}`}>
        <div className="space-y-3">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded bg-blue-100 dark:bg-blue-900/30 flex items-center justify-center">
              <Icon
                name="users"
                size="20px"
                className="text-blue-600 dark:text-blue-400"
              />
            </div>
            <div className="flex-1">
              <h4 className="text-base font-semibold text-foreground m-0">
                {assignment?.organization?.name}
              </h4>
              <p className="text-sm text-muted-foreground m-0">
                {assignment?.organization?.email}
              </p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded bg-purple-100 dark:bg-purple-900/30 flex items-center justify-center">
              <Icon
                name="security"
                size="20px"
                className="text-purple-600 dark:text-purple-400"
              />
            </div>
            <div className="flex-1">
              <h4 className="text-base font-semibold text-foreground m-0">
                {assignment?.frameworkName}
              </h4>
              <p className="text-sm text-muted-foreground m-0 font-mono">
                {assignment?.frameworkCode} v{assignment?.frameworkVersion}
              </p>
            </div>
          </div>
          <div className="flex gap-2 mt-1">
            <span
              className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-medium ${config.badgeBg}`}
            >
              {config.badgeText}
            </span>
          </div>
        </div>
      </div>
    </ConfirmModal>
  );
}
