/* eslint-disable react/prop-types */

import { ConfirmModal, WarningBox } from "@/components/custom/modal";

import { ROLE_ORG_FRAMEWORK_SPECIALIST } from "@/utils/commonUtils";

import { useAuth } from "@/context/authContext/useAuth";

export default function FinalizeFrameworkVersionModal({
  framework,
  mode = "direct",
  onConfirm,
  onCancel,
}) {
  const { user } = useAuth();
  const _isFS = user?.role === ROLE_ORG_FRAMEWORK_SPECIALIST;

  if (!framework) return null;

  const isExpertApproval = mode === "expert_approval";
  const isAuditorApproval = mode === "auditor_approval";
  const isFSSubmit = mode === "fs_submit";
  const requiresExpertApproval = mode === "submit_for_expert";
  const content = getModalContent(mode);

  return (
    <ConfirmModal
      onCancel={onCancel}
      onConfirm={onConfirm}
      icon="lock"
      title={content.title}
      description={content.description}
      actionLabel={content.actionLabel}
      savingLabel={
        isExpertApproval || isAuditorApproval
          ? "Approving..."
          : isFSSubmit
            ? "Submitting..."
            : "Submitting..."
      }
      actionIcon="lock"
      actionVariant="default"
    >
      <div className="bg-muted rounded p-3 border-l-4 border-emerald-500 space-y-1">
        <h4 className="text-sm font-semibold text-foreground leading-snug truncate">
          {framework.frameworkName}
        </h4>
        <div className="flex items-center gap-3">
          <div className="shrink-0 px-2 py-1 rounded bg-emerald-500/15 text-emerald-600 dark:text-emerald-400 text-xs font-bold font-mono">
            Framework Version: {framework.frameworkVersion}
          </div>
        </div>
      </div>

      <WarningBox variant="warning">
        {isFSSubmit
          ? `This framework will be sent to ${framework.primaryExpert?.name || "the assigned Expert"} for first-level review. The FS cannot make further changes while it is pending. The Expert can update controls before approving; if an Auditor is also assigned, the Auditor will then perform final approval.`
          : isExpertApproval
            ? framework.primaryAuditor?.id
              ? `Approving as Expert will send this framework to ${framework.primaryAuditor?.name || "the assigned Auditor"} for final approval. The Expert cannot make changes while it is pending.`
              : "Approving as Expert will finalize and lock this framework assignment. This action cannot be undone."
            : isAuditorApproval
              ? "Approving as Auditor will finalize and lock this framework assignment. This action cannot be undone."
              : requiresExpertApproval
                ? `This framework will be sent to ${framework.primaryExpert?.name || "the assigned Expert"} for final approval. The Auditor cannot make further changes while it is pending. The Expert can update controls before approving; approval permanently locks the assignment.`
                : "After approval, all control customizations will be permanently locked. You will no longer be able to add, edit, delete, or change applicability or weightage for this assignment."}
      </WarningBox>
    </ConfirmModal>
  );
}

function getModalContent(mode) {
  switch (mode) {
    case "expert_approval":
      return {
        title: "Approve Framework (Expert Review)",
        description:
          "Approve the Framework Specialist's submitted framework. This will send it to the Auditor for final approval (if assigned) or finalize it.",
        actionLabel: "Approve & Continue",
      };
    case "auditor_approval":
      return {
        title: "Final Approve Framework (Auditor Review)",
        description:
          "Provide final approval for the Expert-reviewed framework. This will permanently lock the assignment.",
        actionLabel: "Final Approve & Finalize",
      };
    case "fs_submit":
      return {
        title: "Submit for Expert Review",
        description:
          "Submit the completed framework to the assigned Expert for first-level review.",
        actionLabel: "Submit for Review",
      };
    case "submit_for_expert":
      return {
        title: "Submit for Expert Approval",
        description:
          "Submit this framework to its assigned Expert for final approval.",
        actionLabel: "Submit for Approval",
      };
    default:
      return {
        title: "Approve and Finalize Framework",
        description:
          "Approve and finalize this framework assignment. This action cannot be undone.",
        actionLabel: "Approve & Finalize",
      };
  }
}
