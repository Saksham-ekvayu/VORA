/* eslint-disable react/prop-types */

import { lazy, useState, useCallback } from "react";
import { useQuery } from "@tanstack/react-query";
import { useParams, useNavigate, useSearchParams } from "react-router-dom";
import { queryKeys } from "@/lib/queryKeys";
import { ROUTES } from "@/routes/constants/route.constant";
import { toast } from "sonner";
import { showErrorToast } from "@/utils/errorHandler";
import Icon from "@/components/custom/icon/Icon";
import CustomBadge from "@/components/custom/CustomBadge";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import { Button } from "@/components/ui/button";
import { useHeaderTitle } from "@/hooks/useHeaderTitle";
import { useAuth } from "@/context/authContext/useAuth";
import {
  LABELS,
  ROLE_ORG_ADMIN,
  ROLE_ORG_AUDITOR,
  ROLE_ORG_EXPERT,
  ROLE_ORG_FRAMEWORK_SPECIALIST,
  STATUS_ACTIVE,
  STATUS_ASSIGNED,
  STATUS_INACTIVE,
  STATUS_REVOKED,
} from "@/utils/commonUtils";

import LoadingSpinner from "@/components/custom/Loader/LoadingSpinner";
import LazyBoundary from "@/components/custom/LazyBoundary";
import UserAvatar from "@/components/custom/UserAvatar";
import SearchInput from "@/components/custom/SearchInput";

const ControlsPanel = lazy(() => import("@/components/custom/ControlsPanel"));
import SelectDropdown from "@/components/custom/SelectDropdown";
import { ControlModal } from "@/components/custom/modal";

const AssignmentHistoryModal = lazy(
  () => import("./components/AssignmentHistoryModal")
);
const FinalizeFrameworkVersionModal = lazy(
  () => import("./components/FinalizeFrameworkVersionModal")
);
import {
  addAssignmentFrameworkControl,
  deleteAssignmentFrameworkControl,
  getAssignedFrameworksById,
  updateAssignmentFrameworkControl,
  updateAssignmentFrameworkControlApplicability,
  updateAssignmentFrameworkControlWeightage,
  finalizeAssignmentFramework,
  approveAssignmentFinalization,
  downloadAssignedFrameworkReport,
} from "@/services/frameworkAssignmentService";
import CardWrapper from "@/components/custom/CardWrapper";
import PageTitle from "@/components/custom/PageTitle";
const AssignmentMembershipModal = lazy(
  () => import("./components/AssignmentMembershipModal")
);
import { getSubscriptionInfo } from "@/hooks/useSubscriptionStatus";

const FRAMEWORK_ID_NOT_FOUND = "Framework ID not found";
const CANNOT_MODIFY_FINALIZED =
  "Cannot modify controls on a finalized version.";

const OverviewActions = ({
  setShowHistoryModal,
  navigate,
  canManageAuditor,
  isOrgAdmin,
  onManageMembers,
  canFinalize,
  canApproveFinalization,
  onFinalize,
  onApproveFinalization,
  finalizeLabel,
  onDownloadReport,
  isDownloadingReport,
}) => (
  <div className="flex flex-wrap items-center justify-end gap-2">
    {canManageAuditor && (
      <Button
        size="sm"
        variant="outline"
        onClick={onManageMembers}
        title="Assign or reassign the primary Auditor and Expert"
      >
        <Icon name="users" size="14px" />
        Assign Roles
      </Button>
    )}

    {isOrgAdmin && (
      <Button
        size="sm"
        variant="outline"
        onClick={() => setShowHistoryModal(true)}
        title="View assignment history"
      >
        <Icon name="history" size="14px" />
        History
      </Button>
    )}

    {canFinalize && (
      <Button
        size="sm"
        className="flex items-center gap-1"
        onClick={onFinalize}
        title={finalizeLabel}
      >
        <Icon name="lock" size="14px" /> {finalizeLabel}
      </Button>
    )}

    {canApproveFinalization && (
      <Button
        size="sm"
        onClick={onApproveFinalization}
        title="Approve framework finalization"
      >
        <Icon name="check-circle" size="14px" /> Approve Framework
      </Button>
    )}

    <Button
      size="sm"
      variant="outline"
      onClick={onDownloadReport}
      disabled={isDownloadingReport}
      title="Download assigned framework report"
    >
      <Icon
        name={isDownloadingReport ? "loader" : "download"}
        size="14px"
        className={isDownloadingReport ? "animate-spin" : ""}
      />
      {isDownloadingReport ? " Generating..." : " Report"}
    </Button>

    <Button size="sm" onClick={() => void navigate(-1)} title="Go back">
      <Icon name="chevron-left" size="14px" /> Back
    </Button>
  </div>
);

const PersonSummary = ({ user, date, emptyLabel = "System / Unknown" }) => (
  <div className="min-w-0">
    {user ? (
      <div className="flex items-center gap-3">
        <UserAvatar user={user} size="lg" className="shrink-0" />
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold text-foreground">
            {user.name}
          </p>
          <p className="truncate text-xs text-muted-foreground">{user.email}</p>
          {date && (
            <p className="mt-1 text-[11px] font-medium text-muted-foreground">
              {formatDateWithMonthNameAndTime(date)}
            </p>
          )}
        </div>
      </div>
    ) : (
      <p className="text-xs italic text-muted-foreground">{emptyLabel}</p>
    )}
  </div>
);

const showToast = (silent, type, message, id) => {
  if (silent) return null;
  if (type === "loading") return toast.loading(message);
  if (type === "success") {
    return toast.success(message, { id });
  }
  return toast.error(message, { id });
};

const updateControlApplicabilityWithToasts = async ({
  frameworkId,
  currentFileVersion,
  controlIds,
  isApplicable,
  silent,
  onRefresh,
}) => {
  if (!frameworkId) {
    showToast(silent, "error", FRAMEWORK_ID_NOT_FOUND);
    return;
  }

  const ids = Array.isArray(controlIds) ? controlIds : [controlIds];
  const loadingMsg = isApplicable
    ? "Marking control(s) as applicable..."
    : "Marking control(s) as not applicable...";
  const toastId = showToast(silent, "loading", loadingMsg);

  try {
    const response = await updateAssignmentFrameworkControlApplicability(
      frameworkId,
      currentFileVersion,
      ids,
      isApplicable
    );
    if (response?.success) {
      showToast(
        silent,
        "success",
        response.message || "Control applicability updated",
        toastId
      );
      await onRefresh();
    } else {
      showToast(
        silent,
        "error",
        response?.message || "Failed to update control applicability",
        toastId
      );
      await onRefresh();
      throw new Error(
        response?.message || "Failed to update control applicability"
      );
    }
  } catch (error) {
    showToast(
      silent,
      "error",
      error.message || "Failed to update control applicability",
      toastId
    );
    await onRefresh();
    throw error;
  }
};

const statusBanner = (framework, canApproveFinalization, userRole) => {
  const status = framework.status;

  const subInfo = getSubscriptionInfo(framework);
  if (subInfo.isExpired) {
    return (
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 px-4 py-3 rounded border bg-red-500/10 border-red-500/30 dark:text-red-300 text-xs">
        <div className="flex items-center gap-2">
          <Icon
            name="warning"
            size="16px"
            className="text-red-600 dark:text-red-400 shrink-0"
          />
          <div>
            <span className="font-bold text-red-700 dark:text-red-400 block">
              Subscription Expired — Operations Locked
            </span>
            <span className="text-[11px] text-muted-foreground">
              The subscription term for this framework has ended. Control
              customization, applicability changes, and finalization actions are
              disabled. Please contact your Administrator to renew.
            </span>
          </div>
        </div>
        {subInfo.endsAt && (
          <div className="shrink-0 text-right text-[11px] text-muted-foreground">
            <span>Expired on: </span>
            <span className="font-semibold text-foreground">
              {formatDateWithMonthNameAndTime(subInfo.endsAt)}
            </span>
          </div>
        )}
      </div>
    );
  }

  if (status === STATUS_REVOKED) {
    return (
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 px-4 py-2 rounded border bg-red-500/10 border-red-500/15 dark:text-red-300 text-xs">
        <div className="flex items-center gap-2">
          <Icon
            name="close-circle"
            size="14px"
            className="dark:text-red-400 shrink-0"
          />
          <span className="font-semibold">
            This framework assignment has been revoked.
          </span>
        </div>
        {(() => {
          if (
            !framework.assignmentHistory ||
            framework.assignmentHistory.length === 0
          )
            return null;
          const sortedHistory = [...framework.assignmentHistory].sort(
            (a, b) => new Date(b.date) - new Date(a.date)
          );
          if (sortedHistory[0].action === STATUS_REVOKED) {
            const revokedBy = sortedHistory[0].by;
            const revokedAt = sortedHistory[0].date;
            return (
              <div className="flex items-center gap-1 dark:text-red-400/80">
                <span>Revoked by</span>
                <span className="font-semibold dark:text-red-200">
                  {revokedBy.name}
                </span>
                <span>on</span>
                <span className="font-semibold text-red-900">
                  {formatDateWithMonthNameAndTime(revokedAt)}
                </span>
              </div>
            );
          }
          return null;
        })()}
      </div>
    );
  } else if (
    framework.finalization?.approvalStatus === "pending_expert_approval"
  ) {
    return (
      <div className="flex flex-col gap-1 rounded border border-blue-500/20 bg-blue-500/5 px-4 py-3 text-xs text-blue-800 dark:text-blue-300">
        <div className="flex items-center gap-2 font-semibold">
          <Icon name="hourglass" size="14px" /> Pending Expert Approval
        </div>
        <span>
          {canApproveFinalization
            ? "Review the submitted framework. You can update controls, applicability, weightage, and custom controls before approval."
            : `The Auditor/Framework Specialist submitted this framework for final approval by ${framework.primaryExpert?.name || "the assigned Expert"}. The submitter cannot make changes while approval is pending.`}
        </span>
      </div>
    );
  } else if (
    framework.finalization?.approvalStatus === "pending_auditor_approval"
  ) {
    return (
      <div className="flex flex-col gap-1 rounded border border-purple-500/20 bg-purple-500/5 px-4 py-3 text-xs text-purple-800 dark:text-purple-300">
        <div className="flex items-center gap-2 font-semibold">
          <Icon name="hourglass" size="14px" /> Pending Auditor Final Approval
        </div>
        <span>
          {canApproveFinalization
            ? "Review the Expert-approved framework. You can update controls, applicability, weightage, and custom controls before final approval."
            : `The Expert approved this framework. Awaiting final approval by ${framework.primaryAuditor?.name || "the assigned Auditor"}. The Expert cannot make changes while approval is pending.`}
        </span>
      </div>
    );
  } else if (framework.finalization?.isFinalized ?? false) {
    return (
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 px-4 py-2 rounded border bg-emerald-500/5 border-emerald-500/15 dark:text-emerald-300 text-xs">
        <div className="flex items-center gap-2">
          <Icon
            name="lock"
            size="14px"
            className="dark:text-emerald-400 shrink-0"
          />
          <span className="font-semibold">
            This framework version is finalized and locked.
          </span>
        </div>
        {framework.finalization?.finalizedBy && (
          <div className="flex items-center gap-1 dark:text-emerald-400/80">
            <span>Finalized by</span>
            <span className="font-semibold dark:text-emerald-200">
              {framework.finalization.finalizedBy.name}
            </span>
            <span>on</span>
            <span className="font-semibold dark:text-emerald-200">
              {formatDateWithMonthNameAndTime(
                framework.finalization.finalizedAt
              )}
            </span>
          </div>
        )}
      </div>
    );
  } else if (userRole === ROLE_ORG_EXPERT) {
    const auditorName =
      framework.primaryAuditor?.name || "the assigned Auditor";
    return (
      <div className="flex items-center gap-2 px-4 py-2.5 rounded border bg-blue-500/5 border-blue-500/20 text-blue-800 dark:text-blue-300 text-xs">
        <Icon
          name="info"
          size="15px"
          className="text-blue-600 dark:text-blue-400 shrink-0"
        />
        <div className="flex flex-col sm:flex-row sm:items-center gap-1">
          <span className="font-semibold">Auditor Submission Pending:</span>
          <span className="text-muted-foreground">
            {auditorName} has not submitted this framework for approval yet.
            Once the Auditor submits it, you will be able to review and approve.
          </span>
        </div>
      </div>
    );
  } else if (userRole === ROLE_ORG_FRAMEWORK_SPECIALIST) {
    const hasExpert = Boolean(framework.primaryExpert?.id);
    const hasAuditor = Boolean(framework.primaryAuditor?.id);
    if (!hasExpert && !hasAuditor) {
      return (
        <div className="flex items-center gap-2 px-4 py-2.5 rounded border bg-red-500/5 border-red-500/20 text-red-800 dark:text-red-300 text-xs">
          <Icon
            name="alert-circle"
            size="15px"
            className="text-red-600 dark:text-red-400 shrink-0"
          />
          <span className="font-semibold">
            Cannot Submit: No Approver Assigned
          </span>
        </div>
      );
    }
    const submitterLabel = hasExpert
      ? `Expert (${framework.primaryExpert?.name})`
      : `Auditor (${framework.primaryAuditor?.name})`;
    return (
      <div className="flex items-center gap-2 px-4 py-2.5 rounded border bg-amber-500/5 border-amber-500/20 text-amber-800 dark:text-amber-300 text-xs">
        <Icon
          name="hourglass"
          size="15px"
          className="text-amber-600 dark:text-amber-400 shrink-0"
        />
        <div className="flex flex-col sm:flex-row sm:items-center gap-1">
          <span className="font-semibold">Submission Pending:</span>
          <span className="text-muted-foreground">
            Configure controls, applicability, weightage, and custom controls,
            then click “Submit for Approval” to send to {submitterLabel}.
          </span>
        </div>
      </div>
    );
  } else if (userRole === ROLE_ORG_AUDITOR) {
    const hasExpert = Boolean(
      framework.primaryExpert?.id || framework.primaryExpert?.name
    );
    return (
      <div className="flex items-center gap-2 px-4 py-2.5 rounded border bg-amber-500/5 dark:border-amber-500/15 dark:text-amber-300 text-xs">
        <Icon
          name="hourglass"
          size="15px"
          className="text-amber-600 dark:text-amber-400 shrink-0"
        />
        <div className="flex flex-col sm:flex-row sm:items-center gap-1">
          <span className="font-semibold">Submission Pending:</span>
          <span className="dark:text-amber-400/90 text-muted-foreground">
            {hasExpert
              ? `Customize controls, weightages, and applicability, then click “Submit for Approval” to send to ${framework.primaryExpert?.name || "the Expert"}.`
              : "Customize controls, weightages, and applicability, then click “Finalize Framework” to complete."}
          </span>
        </div>
      </div>
    );
  } else {
    const hasAuditor = Boolean(
      framework?.primaryAuditor?.id || framework?.assignedAuditor?.id
    );
    const hasExpert = Boolean(framework?.primaryExpert?.id);
    const needsRoleAssignment =
      userRole === ROLE_ORG_ADMIN && (!hasAuditor || !hasExpert);

    return (
      <div className="flex items-center gap-2 px-4 py-2 rounded border bg-amber-500/5 dark:border-amber-500/10 dark:text-amber-300 text-xs">
        <Icon
          name="hourglass"
          size="14px"
          className="dark:text-amber-400 shrink-0"
        />
        <div className="flex flex-col sm:flex-row sm:items-center gap-1 flex-wrap">
          <span className="font-semibold">Finalization Pending:</span>
          <span className="dark:text-amber-400/80">
            Controls, weightages, and applicability can still be customized for
            this version.
            {needsRoleAssignment &&
              " To continue and complete the process, please assign a Primary Auditor and Primary Expert to this framework."}
          </span>
        </div>
      </div>
    );
  }
};

function getAssignmentTimelineDetails(framework) {
  let assignedAt = null;
  let revokedAt = null;
  let assignedBy = null;
  let revokedBy = null;

  if (framework?.assignmentHistory && framework.assignmentHistory.length > 0) {
    const sortedHistory = [...framework.assignmentHistory].sort(
      (a, b) => new Date(b.date) - new Date(a.date)
    );
    const latestRevocation = sortedHistory.find(
      (e) => e.action === STATUS_REVOKED
    );
    if (latestRevocation) {
      revokedAt = new Date(latestRevocation.date);
      revokedBy = latestRevocation.by;
    }

    const latestAssignment = sortedHistory.find(
      (e) => e.action === STATUS_ASSIGNED
    );
    if (latestAssignment) {
      assignedAt = new Date(latestAssignment.date);
      assignedBy = latestAssignment.by;
    }
  } else if (framework) {
    assignedAt = framework.assignment?.assignedAt
      ? new Date(framework.assignment.assignedAt)
      : null;
    revokedAt = framework.revocation?.revokedAt
      ? new Date(framework.revocation.revokedAt)
      : null;
    assignedBy = framework.assignment?.assignedBy;
    revokedBy = framework.revocation?.revokedBy;
  }

  const isRevokedLatest =
    revokedAt !== null && (assignedAt === null || revokedAt > assignedAt);

  return { assignedAt, revokedAt, assignedBy, revokedBy, isRevokedLatest };
}

function AssignmentOverviewCard({
  framework,
  canFinalize,
  canApproveFinalization,
  finalizeLabel,
  canManageAuditor,
  isOrgAdmin,
  onManageMembers,
  onFinalize,
  onApproveFinalization,
  onDownloadReport,
  isDownloadingReport,
  setShowHistoryModal,
  navigate,
}) {
  const { assignedAt, revokedAt, assignedBy, revokedBy, isRevokedLatest } =
    getAssignmentTimelineDetails(framework);

  return (
    <CardWrapper
      left={
        <div className="flex min-w-0 items-center gap-2">
          <h1 className="truncate text-lg font-bold text-foreground sm:text-xl">
            {framework.frameworkName}
          </h1>
          <CustomBadge status={framework.status} size="xs" />
        </div>
      }
      right={
        <OverviewActions
          setShowHistoryModal={setShowHistoryModal}
          navigate={navigate}
          canManageAuditor={canManageAuditor}
          isOrgAdmin={isOrgAdmin}
          onManageMembers={onManageMembers}
          canFinalize={canFinalize}
          canApproveFinalization={canApproveFinalization}
          onFinalize={onFinalize}
          onApproveFinalization={onApproveFinalization}
          finalizeLabel={finalizeLabel}
          onDownloadReport={onDownloadReport}
          isDownloadingReport={isDownloadingReport}
        />
      }
    >
      <div className="grid grid-cols-1 md:grid-cols-3 divide-y divide-border md:divide-x md:divide-y-0">
        <div className="px-4 py-4">
          <p className="mb-3 text-[10px] font-bold uppercase tracking-wider text-muted-foreground">
            Version
          </p>
          <div className="flex flex-wrap gap-x-6 gap-y-2">
            <div>
              <p className="text-[11px] text-muted-foreground">Framework</p>
              <p className="text-sm font-semibold text-foreground">
                {framework.frameworkVersion}
              </p>
            </div>
          </div>
        </div>

        {framework.organization && (
          <div className="px-4 py-4">
            <div className="mb-3 flex items-center gap-2">
              <p className="text-[10px] font-bold uppercase tracking-wider text-muted-foreground">
                Organization
              </p>
              {framework.organization.isActive !== null && (
                <span
                  className={`rounded px-2 py-0.5 text-[9px] font-extrabold uppercase ${framework.organization.isActive
                      ? "bg-emerald-500/15 dark:text-emerald-400"
                      : "bg-red-500/15 dark:text-red-400"
                    }`}
                >
                  {framework.organization.isActive
                    ? LABELS[STATUS_ACTIVE]
                    : LABELS[STATUS_INACTIVE]}
                </span>
              )}
            </div>
            <PersonSummary user={framework.organization} />
          </div>
        )}

        <div className="px-4 py-4">
          <p
            className={`mb-3 text-[10px] font-bold uppercase tracking-wider ${isRevokedLatest ? "dark:text-red-400" : "text-muted-foreground"
              }`}
          >
            {isRevokedLatest ? "Revoked by" : "Assigned by"}
          </p>
          <PersonSummary
            user={isRevokedLatest ? revokedBy : assignedBy}
            date={isRevokedLatest ? revokedAt : assignedAt}
          />
        </div>
      </div>
    </CardWrapper>
  );
}

const SOURCE_FILTER_OPTIONS = [
  { value: "all", label: "All Controls" },
  { value: "system", label: "System Controls" },
  { value: "org-specific", label: "Org Specific Controls" },
];

const APPLICABILITY_FILTER_OPTIONS = [
  { value: "all", label: "All Applicability" },
  { value: "applicable", label: "Applicable Controls" },
  { value: "not-applicable", label: "Not Applicable Controls" },
];

function AssignedControlsCard({
  framework,
  globalSearch,
  setGlobalSearch,
  sourceFilter,
  setSourceFilter,
  applicabilityFilter,
  setApplicabilityFilter,
  canEditControls,
  isCurrentVersionFinalized,
  onEdit,
  onDelete,
  onAdd,
  onUpdateControlApplicability,
  onUpdateWeightage,
}) {
  const sections =
    framework?.sections || framework?.currentFile?.aiExtraction || [];
  const hasSections = sections.length > 0;
  const totalControls = sections.reduce(
    (acc, sec) => acc + (sec.controls?.length || 0),
    0
  );

  return (
    <CardWrapper
      left="Assigned Framework Controls"
      right={
        hasSections && (
          <div className="flex flex-wrap items-center gap-2">
            <SelectDropdown
              value={
                SOURCE_FILTER_OPTIONS.find((o) => o.value === sourceFilter)
                  ?.label || "All Controls"
              }
              options={SOURCE_FILTER_OPTIONS}
              onChange={(val) => setSourceFilter(val)}
              className="h-8 text-xs min-w-31.25"
            />
            <SelectDropdown
              value={
                APPLICABILITY_FILTER_OPTIONS.find(
                  (o) => o.value === applicabilityFilter
                )?.label || "All Applicability"
              }
              options={APPLICABILITY_FILTER_OPTIONS}
              onChange={(val) => setApplicabilityFilter(val)}
              className="h-8 text-xs min-w-36"
            />
            <SearchInput
              value={globalSearch}
              onChange={setGlobalSearch}
              onClear={() => setGlobalSearch("")}
              placeholder="Search Sections, Controls & DPs..."
              className="w-64 h-8 text-xs"
            />
          </div>
        )
      }
    >
      {hasSections ? (
        <LazyBoundary>
          <ControlsPanel
            sections={sections}
            totalSections={sections.length}
            totalControls={totalControls}
            canModify={
              canEditControls &&
              !isCurrentVersionFinalized &&
              framework?.status === STATUS_ASSIGNED
            }
            onEdit={onEdit}
            onDelete={onDelete}
            onAdd={onAdd}
            onUpdateControlApplicability={onUpdateControlApplicability}
            onUpdateWeightage={onUpdateWeightage}
            showApplicability={true}
            showOrgSpecificBadge={true}
            isDeploymentFramework={true}
            globalSearch={globalSearch}
            sourceFilter={sourceFilter}
            applicabilityFilter={applicabilityFilter}
          />
        </LazyBoundary>
      ) : (
        <div className="p-8 text-center text-sm text-muted-foreground">
          No controls found for this assigned framework.
        </div>
      )}
    </CardWrapper>
  );
}

function AssignedFrameworkDetailModals({
  framework,
  controlToEdit,
  controlToDelete,
  showHistoryModal,
  showFinalizeModal,
  finalizeMode,
  onEditSave,
  onEditCancel,
  onDeleteConfirm,
  onDeleteCancel,
  onCloseHistoryModal,
  onFinalizeConfirm,
  onCloseFinalizeModal,
}) {
  return (
    <>
      {controlToEdit && (
        <ControlModal
          type="edit"
          control={controlToEdit}
          onSave={onEditSave}
          onCancel={onEditCancel}
        />
      )}

      {controlToDelete && (
        <ControlModal
          type="delete"
          control={controlToDelete}
          onConfirm={onDeleteConfirm}
          onCancel={onDeleteCancel}
        />
      )}

      {showHistoryModal && (
        <LazyBoundary fallback={null}>
          <AssignmentHistoryModal
            framework={framework}
            onClose={onCloseHistoryModal}
          />
        </LazyBoundary>
      )}

      {showFinalizeModal && (
        <LazyBoundary fallback={null}>
          <FinalizeFrameworkVersionModal
            framework={framework}
            mode={finalizeMode}
            onConfirm={onFinalizeConfirm}
            onCancel={onCloseFinalizeModal}
          />
        </LazyBoundary>
      )}
    </>
  );
}

function AssignedFrameworkDetails() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const { user } = useAuth();
  const isOrgAdmin = user?.role === ROLE_ORG_ADMIN;
  const isOrgAuditor = user?.role === ROLE_ORG_AUDITOR;
  const isOrgExpert = user?.role === ROLE_ORG_EXPERT;
  const isOrgFrameworkSpecialist = user?.role === ROLE_ORG_FRAMEWORK_SPECIALIST;
  const [controlToEdit, setControlToEdit] = useState(null);
  const [controlToDelete, setControlToDelete] = useState(null);

  const globalSearch = searchParams.get("search") || "";
  const sourceFilter = searchParams.get("source") || "all";
  const applicabilityFilter = searchParams.get("applicability") || "all";

  const handleSetGlobalSearch = useCallback(
    (value) => {
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          if (value) {
            next.set("search", value);
          } else {
            next.delete("search");
          }
          return next;
        },
        { replace: true }
      );
    },
    [setSearchParams]
  );

  const handleSetSourceFilter = useCallback(
    (value) => {
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          if (value && value !== "all") {
            next.set("source", value);
          } else {
            next.delete("source");
          }
          return next;
        },
        { replace: true }
      );
    },
    [setSearchParams]
  );

  const handleSetApplicabilityFilter = useCallback(
    (value) => {
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          if (value && value !== "all") {
            next.set("applicability", value);
          } else {
            next.delete("applicability");
          }
          return next;
        },
        { replace: true }
      );
    },
    [setSearchParams]
  );

  const [showHistoryModal, setShowHistoryModal] = useState(false);
  const [showMembershipModal, setShowMembershipModal] = useState(false);
  const [showFinalizeModal, setShowFinalizeModal] = useState(false);
  const [finalizeMode, setFinalizeMode] = useState("direct");
  const [isDownloadingReport, setIsDownloadingReport] = useState(false);

  // Reusable hook to handle the dynamic breadcrumb/header title
  useHeaderTitle(id, "Framework Assignment Details");

  const detailQueryKey = queryKeys.assignedFrameworks.detail(id);
  const {
    data: framework = null,
    isPending: loading,
    refetch: refetchFramework,
  } = useQuery({
    queryKey: detailQueryKey,
    enabled: Boolean(id),
    queryFn: async () => {
      try {
        const response = await getAssignedFrameworksById(id);
        return response?.success ? response.data : null;
      } catch (error) {
        showErrorToast(error, "Failed to fetch framework details");
        void navigate(ROUTES.assignedFrameworks.list);
        throw error;
      }
    },
  });

  const fetchFrameworkDetails = useCallback(async () => {
    if (!id) return null;
    const result = await refetchFramework();
    return result.data ?? null;
  }, [id, refetchFramework]);

  const subInfo = getSubscriptionInfo(framework);
  const isSubscriptionExpired = subInfo.isExpired;

  const isCurrentVersionFinalized =
    framework?.finalization?.isFinalized ?? false;
  const isAwaitingExpertApproval =
    framework?.finalization?.approvalStatus === "pending_expert_approval";
  const isAwaitingAuditorApproval =
    framework?.finalization?.approvalStatus === "pending_auditor_approval";
  const canManageAuditor =
    user?.role === ROLE_ORG_ADMIN &&
    framework?.status !== STATUS_REVOKED &&
    !isSubscriptionExpired;

  const canFinalize =
    isOrgAuditor &&
    String(framework?.assignedAuditor?.id || "") === String(user?.id || "") &&
    !isCurrentVersionFinalized &&
    !isAwaitingExpertApproval &&
    !isAwaitingAuditorApproval &&
    framework?.status === STATUS_ASSIGNED &&
    !isSubscriptionExpired;

  const canApproveFinalization =
    (isOrgExpert &&
      String(framework?.primaryExpert?.id || "") === String(user?.id || "") &&
      isAwaitingExpertApproval &&
      framework?.status === STATUS_ASSIGNED &&
      !isSubscriptionExpired) ||
    (isOrgAuditor &&
      String(framework?.primaryAuditor?.id || "") === String(user?.id || "") &&
      isAwaitingAuditorApproval &&
      framework?.status === STATUS_ASSIGNED &&
      !isSubscriptionExpired);

  const finalizeLabel = framework?.primaryExpert?.id
    ? "Submit for Approval"
    : "Approve & Finalize";

  const canEditControls =
    !isSubscriptionExpired &&
    ((isAwaitingExpertApproval &&
      isOrgExpert &&
      String(framework?.primaryExpert?.id || "") === String(user?.id || "")) ||
      (isAwaitingAuditorApproval &&
        isOrgAuditor &&
        String(framework?.primaryAuditor?.id || "") ===
        String(user?.id || "")) ||
      (!isAwaitingExpertApproval &&
        !isAwaitingAuditorApproval &&
        ((isOrgFrameworkSpecialist &&
          String(framework?.primarySpecialist?.id || "") ===
          String(user?.id || "")) ||
          (isOrgAuditor &&
            String(framework?.assignedAuditor?.id || "") ===
            String(user?.id || "")))));

  const handleFinalize = () => {
    const mode = isOrgFrameworkSpecialist
      ? "fs_submit"
      : framework?.primaryExpert?.id
        ? "submit_for_expert"
        : "direct";
    setFinalizeMode(mode);
    setShowFinalizeModal(true);
  };

  const handleApproveFinalization = () => {
    setFinalizeMode(
      isAwaitingExpertApproval ? "expert_approval" : "auditor_approval"
    );
    setShowFinalizeModal(true);
  };

  const handleFinalizeConfirm = async () => {
    const isExpertApproval = finalizeMode === "expert_approval";
    const isAuditorApproval = finalizeMode === "auditor_approval";
    const isFSSubmit = finalizeMode === "fs_submit";
    const isSubmitForExpert = finalizeMode === "submit_for_expert";
    const toastId = toast.loading(
      isExpertApproval || isAuditorApproval
        ? "Approving framework..."
        : "Submitting..."
    );
    try {
      let response;
      if (isFSSubmit || isSubmitForExpert) {
        response = await finalizeAssignmentFramework(framework.id);
      } else if (isExpertApproval || isAuditorApproval) {
        response = await approveAssignmentFinalization(framework.id);
      } else {
        response = await finalizeAssignmentFramework(framework.id);
      }
      if (response.success) {
        toast.success(
          response.message || "Framework version finalized successfully.",
          { id: toastId }
        );
        await fetchFrameworkDetails();
        setShowFinalizeModal(false);
      } else {
        toast.error(
          response.message || "Failed to finalize framework version.",
          { id: toastId }
        );
      }
    } catch (error) {
      toast.error(error.message || "Failed to finalize framework version.", {
        id: toastId,
      });
    }
  };

  const handleDownloadReport = async () => {
    if (!framework?.id) return;

    setIsDownloadingReport(true);
    try {
      await downloadAssignedFrameworkReport(
        framework.id,
        framework.currentFileVersion,
        `${framework?.frameworkVersion.replace(/[^a-zA-Z0-9]/g, "_")}_report.pdf`
      );
    } catch (error) {
      toast.error(
        error.message || "Failed to download assigned framework report"
      );
    } finally {
      setIsDownloadingReport(false);
    }
  };

  const handleEditControl = (control) => {
    setControlToEdit(control);
  };

  const handleEditControlSave = async (updatedControl) => {
    if (!framework?.id) {
      throw new Error(FRAMEWORK_ID_NOT_FOUND);
    }

    if (isCurrentVersionFinalized) {
      toast.error(CANNOT_MODIFY_FINALIZED);
      return;
    }

    try {
      const response = await updateAssignmentFrameworkControl(
        framework.id,
        framework.currentFileVersion,
        updatedControl.id,
        {
          name: updatedControl.name,
          description: updatedControl.description,
          deployment_points: updatedControl.deployment_points,
        }
      );

      if (response.success) {
        toast.success(response.message || "Control updated successfully");
        void fetchFrameworkDetails();
        setControlToEdit(null);
      }
    } catch (error) {
      console.error("Update control error:", error);
      throw error;
    }
  };

  const handleEditControlCancel = () => {
    setControlToEdit(null);
  };

  const handleDeleteControl = (control) => {
    setControlToDelete(control);
  };

  const handleDeleteControlConfirm = async () => {
    if (!controlToDelete) return;

    if (isCurrentVersionFinalized) {
      toast.error(CANNOT_MODIFY_FINALIZED);
      return;
    }

    try {
      if (!framework?.id) {
        toast.error(FRAMEWORK_ID_NOT_FOUND);
        return;
      }

      const response = await deleteAssignmentFrameworkControl(
        framework.id,
        framework.currentFileVersion,
        controlToDelete.id
      );

      if (response.success) {
        toast.success(response.message || "Control deleted successfully");
        void fetchFrameworkDetails();
        setControlToDelete(null);
      } else {
        toast.error(response.message || "Failed to delete control");
      }
    } catch (error) {
      toast.error(error.message || "Failed to delete control");
    }
  };

  const handleAddControl = async (newControl) => {
    if (!framework?.id) {
      throw new Error(FRAMEWORK_ID_NOT_FOUND);
    }

    if (isCurrentVersionFinalized) {
      toast.error(CANNOT_MODIFY_FINALIZED);
      throw new Error(CANNOT_MODIFY_FINALIZED);
    }

    try {
      const response = await addAssignmentFrameworkControl(
        framework.id,
        framework.currentFileVersion,
        newControl
      );

      if (response.success) {
        toast.success(response.message || "Control added successfully");
        await fetchFrameworkDetails();
        return response;
      }
    } catch (error) {
      console.error("Add control error:", error);
      throw error;
    }
  };

  const handleUpdateControlApplicability = async (
    controlIds,
    isApplicable,
    silent = false
  ) => {
    if (isCurrentVersionFinalized) {
      toast.error(CANNOT_MODIFY_FINALIZED);
      return;
    }

    await updateControlApplicabilityWithToasts({
      frameworkId: framework?.id,
      currentFileVersion: framework?.currentFileVersion,
      controlIds,
      isApplicable,
      silent,
      onRefresh: () => fetchFrameworkDetails(true),
    });
  };

  const handleUpdateControlWeightage = async (control, value) => {
    if (!framework?.id) {
      toast.error(FRAMEWORK_ID_NOT_FOUND);
      return;
    }

    if (isCurrentVersionFinalized) {
      toast.error(CANNOT_MODIFY_FINALIZED);
      return;
    }

    const toastId = toast.loading(
      `Updating weightage for control ${control.id}...`
    );

    try {
      const response = await updateAssignmentFrameworkControlWeightage(
        framework.id,
        framework.currentFileVersion,
        control.id,
        { organization_weightage: value }
      );

      if (response?.success) {
        toast.success(
          response.message || "Control weightage updated successfully",
          { id: toastId }
        );
        await fetchFrameworkDetails(true);
      } else {
        toast.error(response?.message || "Failed to update control weightage", {
          id: toastId,
        });
        await fetchFrameworkDetails(true);
        throw new Error(
          response?.message || "Failed to update control weightage"
        );
      }
    } catch (error) {
      toast.error(error.message || "Failed to update control weightage", {
        id: toastId,
      });
      await fetchFrameworkDetails(true);
      throw error;
    }
  };

  const handleDeleteControlCancel = () => {
    setControlToDelete(null);
  };

  if (loading) {
    return <LoadingSpinner className={"min-h-[calc(100vh-100px)]"} />;
  }

  if (!framework) return null;

  return (
    <div className="my-2">
      <PageTitle title="Framework Assignment Details" />
      <div className="space-y-3">
        {/* ===== ASSIGNMENT OVERVIEW ===== */}
        <AssignmentOverviewCard
          framework={framework}
          canFinalize={canFinalize}
          canApproveFinalization={canApproveFinalization}
          finalizeLabel={finalizeLabel}
          canManageAuditor={canManageAuditor}
          isOrgAdmin={isOrgAdmin}
          onManageMembers={() => setShowMembershipModal(true)}
          onFinalize={handleFinalize}
          onApproveFinalization={handleApproveFinalization}
          onDownloadReport={handleDownloadReport}
          isDownloadingReport={isDownloadingReport}
          setShowHistoryModal={setShowHistoryModal}
          navigate={navigate}
        />

        {/* ===== STATUS BANNER ===== */}
        {statusBanner(framework, canApproveFinalization, user?.role)}

        {/* ===== FILE VERSION ===== */}
        <AssignedControlsCard
          framework={framework}
          globalSearch={globalSearch}
          setGlobalSearch={handleSetGlobalSearch}
          sourceFilter={sourceFilter}
          setSourceFilter={handleSetSourceFilter}
          applicabilityFilter={applicabilityFilter}
          setApplicabilityFilter={handleSetApplicabilityFilter}
          canEditControls={canEditControls}
          isCurrentVersionFinalized={isCurrentVersionFinalized}
          onEdit={handleEditControl}
          onDelete={handleDeleteControl}
          onAdd={handleAddControl}
          onUpdateControlApplicability={handleUpdateControlApplicability}
          onUpdateWeightage={handleUpdateControlWeightage}
        />
      </div>

      {/* ===== MODALS ===== */}
      <AssignedFrameworkDetailModals
        framework={framework}
        controlToEdit={controlToEdit}
        controlToDelete={controlToDelete}
        showHistoryModal={showHistoryModal}
        showFinalizeModal={showFinalizeModal}
        finalizeMode={finalizeMode}
        onEditSave={handleEditControlSave}
        onEditCancel={handleEditControlCancel}
        onDeleteConfirm={handleDeleteControlConfirm}
        onDeleteCancel={handleDeleteControlCancel}
        onCloseHistoryModal={() => setShowHistoryModal(false)}
        onFinalizeConfirm={handleFinalizeConfirm}
        onCloseFinalizeModal={() => setShowFinalizeModal(false)}
      />
      {showMembershipModal && (
        <LazyBoundary fallback={null}>
          <AssignmentMembershipModal
            assignment={framework}
            onClose={() => setShowMembershipModal(false)}
            onSuccess={() => fetchFrameworkDetails(true)}
          />
        </LazyBoundary>
      )}
    </div>
  );
}

export default AssignedFrameworkDetails;
