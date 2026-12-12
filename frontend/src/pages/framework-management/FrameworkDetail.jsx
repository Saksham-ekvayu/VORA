/* eslint-disable react/prop-types */

import { lazy, useState, useCallback } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useParams, useNavigate } from "react-router-dom";
import { queryKeys } from "@/lib/queryKeys";
import { ROUTES } from "@/routes/constants/route.constant";

import { toast } from "sonner";
import Icon from "@/components/custom/icon/Icon";
import { ControlModal, DeleteFrameworkModal } from "@/components/custom/modal";

const ApproveFrameworkModal = lazy(
  () => import("./components/ApproveFrameworkModal")
);
const RejectFrameworkModal = lazy(
  () => import("./components/RejectFrameworkModal")
);
const UpdateFrameworkModal = lazy(
  () => import("./components/UpdateFrameworkModal")
);
const UpdateSectionModal = lazy(
  () => import("@/components/custom/modal/UpdateSectionModal")
);
import {
  downloadFrameworkFile,
  getFrameworkById,
  extractFramework,
  approveFramework,
  rejectFramework,
  deleteFrameworkControl,
  updateFrameworkControl,
  updateFrameworkControlWeightage,
  addFrameworkControl,
  updateFrameworkSection,
  deleteFramework,
  downloadFrameworkReportPdf,
  mergeFramework,
  getFrameworkDetailWS,
} from "@/services/frameworkService";

import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/context/authContext/useAuth";
import {
  getApprovalStatusClass,
  getApprovalStatusLabel,
  isGlobalExpert as isGlobalExpertRole,
  isSuperAdmin as isSuperAdminRole,
  STATUS_APPROVED,
  STATUS_COMPLETED,
  STATUS_EXTRACTED,
  STATUS_FAILED,
  STATUS_MERGED,
  STATUS_PENDING,
  STATUS_PROCESSING,
  STATUS_REJECTED,
  STATUS_UPLOADED,
} from "@/utils/commonUtils";
import { useExpertCategoryAccess } from "@/hooks/useExpertCategoryAccess";
import LazyBoundary from "@/components/custom/LazyBoundary";
import { useHeaderTitle } from "@/hooks/useHeaderTitle";

const ControlsPanel = lazy(() => import("@/components/custom/ControlsPanel"));
import StatCard from "../../components/custom/StatCard";

import { useWebSocket } from "@/hooks/useWebSocket";
import LoadingSpinner from "@/components/custom/Loader/LoadingSpinner";
import UserAvatar from "@/components/custom/UserAvatar";
import FileTypeCard from "@/components/custom/FileTypeCard";
import SearchInput from "@/components/custom/SearchInput";
import CardWrapper from "../../components/custom/CardWrapper";
import CustomBadge from "@/components/custom/CustomBadge";
import PageTitle from "@/components/custom/PageTitle";
import UserMiniCard from "@/components/custom/UserMiniCard";

function ViewOnlyAccessBanner({ categoryAccess, framework }) {
  let badgeLabel = "No Category Access Or No Active Category";
  let message = `You do not have approved access to the ${framework?.frameworkName || "framework"} category (${framework?.frameworkCode?.toUpperCase()}). You can only view details and download reports in read-only mode.`;

  if (categoryAccess?.status === "revoked") {
    badgeLabel = "Access Revoked";
    message = `Your access to the ${framework?.frameworkName || "framework"} category (${framework?.frameworkCode?.toUpperCase()}) has been revoked. All management actions (updating framework, extracting documents, merging, and editing controls) are disabled.`;
  } else if (categoryAccess?.status === "rejected") {
    badgeLabel = "Access Rejected";
    message = `Your access request for the ${framework?.frameworkName || "framework"} category (${framework?.frameworkCode?.toUpperCase()}) was rejected. You have read-only access to view and download reports.`;
  } else if (categoryAccess?.status === "pending") {
    badgeLabel = "Access Pending";
    message = `Your access request for the ${framework?.frameworkName || "framework"} category (${framework?.frameworkCode?.toUpperCase()}) is currently pending approval. Actions will be available once approved.`;
  }

  return (
    <div className="flex items-start justify-between gap-3 p-3.5 rounded border border-destructive/30 bg-destructive/10 text-destructive dark:border-red-500/30 dark:bg-red-950/20">
      <div className="flex items-start gap-3">
        <div className="p-1.5 flex items-center justify-center rounded bg-destructive/15 text-destructive shrink-0">
          <Icon name="lock" size="18px" />
        </div>
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <span className="text-[11px] px-2 py-0.5 rounded font-semibold uppercase tracking-wider bg-destructive/20 text-destructive dark:bg-red-900/40 dark:text-red-300 border border-destructive/20">
              {badgeLabel}
            </span>
          </div>
          <p className="text-xs text-destructive/80 dark:text-red-300/80">
            {message}
          </p>
        </div>
      </div>
    </div>
  );
}

function DocumentTableRow({
  doc,
  frameworkId,
  isGlobalExpert,
  hasAccess,
  isApprovalApproved,
  isExtracting,
  isDownloading,
  isMergeProcessing,
  onExtract,
  onDownload,
}) {
  const isExtracted =
    doc.extractionStatus === STATUS_EXTRACTED ||
    doc.extractionStatus === STATUS_COMPLETED;
  const isFailed = doc.extractionStatus === STATUS_FAILED;

  return (
    <tr className="hover:bg-muted/30">
      <td className="px-4 py-2 max-w-110">
        <FileTypeCard
          fileType={doc.fileType}
          fileSize={doc.fileSize}
          fileName={doc.originalFileName}
          fileId={doc.fileId}
          onDownload={onDownload}
          serviceType="framework"
          frameworkId={frameworkId}
        />
      </td>
      <td className="px-4 py-2 font-medium text-foreground text-center capitalize">
        <CustomBadge
          status={doc.extractionStatus || STATUS_PENDING}
          size="sm"
        />
      </td>
      <td className="px-4 py-2">
        {doc.uploadedBy ? (
          <UserMiniCard
            name={doc.uploadedBy.name}
            email={doc.uploadedBy.email}
            avatar={doc.uploadedBy.avatar}
          />
        ) : (
          <span className="text-xs text-muted-foreground">N/A</span>
        )}
      </td>
      <td className="px-4 py-2 text-muted-foreground text-nowrap">
        {formatDateWithMonthNameAndTime(doc.uploadedAt)}
      </td>
      <td className="px-4 py-2 text-right">
        <div className="flex items-center justify-end gap-2">
          {isGlobalExpert &&
            hasAccess &&
            !isApprovalApproved &&
            !isExtracted && (
              <Button
                variant="outline"
                size="xs"
                className="bg-primary/5 hover:bg-primary/10 text-primary border-primary/20"
                onClick={onExtract}
                disabled={!hasAccess || isExtracting || isMergeProcessing}
                title={isFailed ? "Retry Extraction" : "Extract Controls"}
              >
                {isExtracting ? (
                  <>
                    <Icon name="loader" size="14px" className="animate-spin" />
                    <span>Extracting...</span>
                  </>
                ) : (
                  <>
                    <Icon name="robot" size="14px" />
                    <span>{isFailed ? "Retry" : "Extract"}</span>
                  </>
                )}
              </Button>
            )}

          <Button
            variant="outline"
            size="xs"
            onClick={onDownload}
            disabled={isDownloading}
            title="Download document"
          >
            {isDownloading ? (
              <Icon name="loader" size="14px" className="animate-spin" />
            ) : (
              <Icon name="download" size="14px" />
            )}
          </Button>
        </div>
      </td>
    </tr>
  );
}

function FrameworkDocumentsTable({
  documents,
  frameworkId,
  isGlobalExpert,
  hasAccess,
  isApprovalApproved,
  extractingFileIds,
  downloadingFileId,
  isMergeProcessing,
  onExtractAll,
  onExtractDoc,
  onDownloadDoc,
}) {
  const pendingExtractCount = documents.filter(
    (d) =>
      d.extractionStatus !== STATUS_EXTRACTED &&
      d.extractionStatus !== STATUS_COMPLETED &&
      d.extractionStatus !== STATUS_PROCESSING &&
      d.extractionStatus !== STATUS_UPLOADED &&
      !extractingFileIds.has(d.fileId)
  ).length;

  return (
    <CardWrapper
      left="Framework Documents"
      right={
        <div className="flex items-center gap-2">
          <span className="px-2.5 py-0.5 rounded text-xs font-bold bg-primary/15 text-primary">
            {documents.length} document{documents.length !== 1 ? "s" : ""}
          </span>
          {isGlobalExpert &&
            hasAccess &&
            !isApprovalApproved &&
            pendingExtractCount > 1 && (
              <Button
                size="xs"
                variant="outline"
                className="text-xs flex items-center gap-1.5 bg-primary/5 hover:bg-primary/10 text-primary border-primary/20"
                onClick={onExtractAll}
                disabled={!hasAccess || isMergeProcessing}
                title="Extract all pending documents"
              >
                <Icon name="robot" size="14px" />
                <span>Extract All</span>
              </Button>
            )}
        </div>
      }
    >
      <div className="rounded border border-border overflow-x-auto bg-card">
        <table className="w-full text-sm text-left">
          <thead className="text-xs text-muted-foreground uppercase bg-muted/50 border-b border-border">
            <tr>
              <th className="px-4 py-3 font-medium">Document Details</th>
              <th className="px-4 py-3 font-medium text-center">
                Extraction Status
              </th>
              <th className="px-4 py-3 font-medium">Uploaded By</th>
              <th className="px-4 py-3 font-medium">Uploaded At</th>
              <th className="px-4 py-3 font-medium text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {documents.map((doc, idx) => (
              <DocumentTableRow
                key={
                  doc.fileId ||
                  doc.id ||
                  `doc-${idx}-${doc.originalFileName || doc.fileName || ""}`
                }
                doc={doc}
                frameworkId={frameworkId}
                isGlobalExpert={isGlobalExpert}
                hasAccess={hasAccess}
                isApprovalApproved={isApprovalApproved}
                isExtracting={
                  doc.extractionStatus === STATUS_PROCESSING ||
                  doc.extractionStatus === STATUS_UPLOADED ||
                  extractingFileIds.has(doc.fileId)
                }
                isDownloading={downloadingFileId === doc.fileId}
                isMergeProcessing={isMergeProcessing}
                onExtract={() => onExtractDoc(doc.fileId)}
                onDownload={() =>
                  onDownloadDoc(doc.fileId, doc.originalFileName)
                }
              />
            ))}
          </tbody>
        </table>
      </div>
    </CardWrapper>
  );
}

function FrameworkOverviewCard({
  framework,
  documentsCount,
  isGlobalExpert,
  isSuperAdmin,
  hasAccess,
  isApprovalPending,
  isMergeCompleted,
  totalControls,
  downloading,
  isBusy,
  onDownloadReport,
  onApprove,
  onUpdate,
  onDelete,
  onBack,
}) {
  const downloadReportTitle =
    totalControls > 0
      ? "Download framework report"
      : "Merged controls must be available before downloading the report";

  return (
    <CardWrapper
      left={
        <div className="flex items-center gap-3">
          <div className="flex items-center justify-center h-10 w-10 rounded bg-primary/12 text-primary">
            <Icon name="security" size="24px" />
          </div>
          <div>
            <h2 className="text-lg font-bold">{framework.frameworkName}</h2>
            <div className="flex items-center gap-2">
              <p className="text-sm text-muted-foreground">
                Framework Version:{" "}
                <span className="font-medium text-primary">
                  {framework.frameworkVersion}
                </span>
              </p>
              <CustomBadge size="xs" status={framework.frameworkType} />
            </div>
          </div>
        </div>
      }
      right={
        <div className="flex items-center gap-3">
          <Button
            size="sm"
            onClick={onDownloadReport}
            disabled={downloading || totalControls === 0}
            title={downloadReportTitle}
          >
            <Icon
              name={downloading ? "loader" : "download"}
              size="12px"
              className={downloading ? "animate-spin" : ""}
            />
            {downloading ? " Generating..." : " Report"}
          </Button>
          {isGlobalExpert && hasAccess && (
            <>
              {isApprovalPending && isMergeCompleted && totalControls > 0 && (
                <Button
                  onClick={onApprove}
                  size="sm"
                  disabled={!hasAccess}
                  className="flex items-center gap-2"
                >
                  <Icon name="verified" size="16px" />
                  Finalize
                </Button>
              )}
              {isApprovalPending && (
                <Button
                  size="sm"
                  onClick={onUpdate}
                  disabled={!hasAccess || isBusy}
                >
                  <Icon name="edit" size="16px" />
                  Update
                </Button>
              )}
              {framework.approval?.status !== STATUS_APPROVED && (
                <Button
                  variant="destructive"
                  size="sm"
                  onClick={onDelete}
                  disabled={!hasAccess || isBusy}
                >
                  <Icon name="delete" size="16px" />
                  Delete
                </Button>
              )}
            </>
          )}
          {isSuperAdmin && framework.approval?.status === STATUS_APPROVED && (
            <Button
              variant="destructive"
              size="sm"
              onClick={onDelete}
              disabled={isBusy}
            >
              <Icon name="delete" size="16px" />
              Delete
            </Button>
          )}
          <Button
            onClick={onBack}
            size="sm"
            className="flex items-center gap-2"
          >
            <Icon name="chevron-left" size="20px" /> Back
          </Button>
        </div>
      }
      className="relative overflow-hidden before:absolute before:inset-x-0 before:top-0 before:h-1 before:bg-linear-to-r before:from-primary before:to-secondary"
    >
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
        <StatCard icon="file-stack" title="Documents">
          <span className="px-3 py-1 rounded text-xs font-bold bg-primary/10 text-primary">
            {documentsCount} File{documentsCount !== 1 ? "s" : ""}
          </span>
        </StatCard>
        <StatCard icon="clipboard-check" title="Finalize Status">
          <span
            className={`px-3 py-1 rounded text-xs font-bold ${getApprovalStatusClass(framework.approval?.status)}`}
          >
            {getApprovalStatusLabel(framework.approval?.status)}
          </span>
        </StatCard>
        <StatCard icon="calendar" title="Created On">
          <span className="text-sm font-medium text-muted-foreground whitespace-nowrap">
            {formatDateWithMonthNameAndTime(framework.createdAt)}
          </span>
        </StatCard>
        <StatCard icon="upload" title="Uploaded By">
          <div className="flex items-center gap-1">
            <UserAvatar user={framework.uploadedBy} />
            <div className="flex flex-col">
              <span className="text-sm text-muted-foreground whitespace-nowrap font-medium">
                {framework.uploadedBy?.name}
              </span>
              <span className="text-[12px] text-muted-foreground">
                {framework.uploadedBy?.email}
              </span>
            </div>
          </div>
        </StatCard>
      </div>
    </CardWrapper>
  );
}

function ApprovalStatusBanners({
  approval,
  isApprovalRejected,
  isApprovalApproved,
}) {
  if (isApprovalRejected && approval?.by) {
    return (
      <div className="rounded border border-destructive/30 bg-destructive/5 p-3.5 shadow-xs transition-all">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded bg-destructive/15 text-destructive">
              <Icon name="close-circle" size="22px" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h4 className="text-sm font-semibold text-foreground">
                  Framework Rejected
                </h4>
                <CustomBadge size="xs" status="rejected" />
                {approval.date && (
                  <span className="text-xs text-muted-foreground flex items-center gap-1 font-normal">
                    • <Icon name="clock" size="11px" />
                    {formatDateWithMonthNameAndTime(approval.date)}
                  </span>
                )}
              </div>
              <p className="text-xs text-muted-foreground mt-0.5 line-clamp-2">
                {approval.remark || "No rejection remark provided."}
              </p>
            </div>
          </div>

          <div className="border-t sm:border-t-0 sm:border-l border-border pt-2 sm:pt-0 sm:pl-4 shrink-0">
            <UserMiniCard
              name={approval.by.name}
              email={approval.by.email}
              avatar={approval.by.avatar}
            />
          </div>
        </div>
      </div>
    );
  }

  if (isApprovalApproved && approval?.by) {
    return (
      <div className="rounded border border-primary/30 bg-primary/5 p-3.5 shadow-xs transition-all">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded bg-primary/15 text-primary">
              <Icon name="verified" size="22px" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h4 className="text-sm font-semibold text-foreground">
                  Framework Finalised & Approved
                </h4>
                <CustomBadge size="xs" status="approved" />
                {approval.date && (
                  <span className="text-xs text-muted-foreground flex items-center gap-1 font-normal">
                    • <Icon name="clock" size="11px" />
                    {formatDateWithMonthNameAndTime(approval.date)}
                  </span>
                )}
              </div>
              <p className="text-xs text-muted-foreground mt-0.5">
                This framework is active, approved and ready for organization
                assignment.
              </p>
            </div>
          </div>

          <div className="border-t sm:border-t-0 sm:border-l border-border pt-2 sm:pt-0 sm:pl-4 shrink-0">
            <UserMiniCard
              name={approval.by.name}
              email={approval.by.email}
              avatar={approval.by.avatar}
            />
          </div>
        </div>
      </div>
    );
  }

  return null;
}

function FrameworkDetailModals({
  showApproveModal,
  showRejectModal,
  updateModalOpen,
  controlToEdit,
  sectionToEdit,
  controlToDelete,
  frameworkToDelete,
  framework,
  onApproveConfirm,
  onApproveCancel,
  onRejectConfirm,
  onRejectCancel,
  onUpdateCancel,
  onUpdateSuccess,
  onEditControlSave,
  onEditControlCancel,
  onEditSectionSave,
  onEditSectionCancel,
  onDeleteControlConfirm,
  onDeleteControlCancel,
  onDeleteFrameworkCancel,
  onDeleteFrameworkConfirm,
}) {
  return (
    <>
      {showApproveModal && framework && (
        <LazyBoundary fallback={null}>
          <ApproveFrameworkModal
            framework={framework}
            onConfirm={onApproveConfirm}
            onCancel={onApproveCancel}
          />
        </LazyBoundary>
      )}
      {showRejectModal && framework && (
        <LazyBoundary fallback={null}>
          <RejectFrameworkModal
            framework={framework}
            onConfirm={onRejectConfirm}
            onCancel={onRejectCancel}
          />
        </LazyBoundary>
      )}
      {updateModalOpen && (
        <LazyBoundary fallback={null}>
          <UpdateFrameworkModal
            isOpen={updateModalOpen}
            onClose={onUpdateCancel}
            onSuccess={onUpdateSuccess}
            framework={framework}
          />
        </LazyBoundary>
      )}
      {controlToEdit && (
        <ControlModal
          type="edit"
          control={controlToEdit}
          onSave={onEditControlSave}
          onCancel={onEditControlCancel}
        />
      )}
      {sectionToEdit && (
        <LazyBoundary fallback={null}>
          <UpdateSectionModal
            section={sectionToEdit}
            onSave={onEditSectionSave}
            onCancel={onEditSectionCancel}
          />
        </LazyBoundary>
      )}
      {controlToDelete && (
        <ControlModal
          type="delete"
          control={controlToDelete}
          onConfirm={onDeleteControlConfirm}
          onCancel={onDeleteControlCancel}
        />
      )}
      {frameworkToDelete && (
        <DeleteFrameworkModal
          open={!!frameworkToDelete}
          onCancel={onDeleteFrameworkCancel}
          onConfirm={onDeleteFrameworkConfirm}
          framework={frameworkToDelete}
        />
      )}
    </>
  );
}

function FrameworkSectionsCard({
  sections,
  totalControls,
  totalSections,
  isGlobalExpert,
  hasAccess,
  isApprovalApproved,
  allDocumentsExtracted,
  isMergeCompleted,
  isMergePending,
  isMergeProcessing,
  isAnyExtracting,
  isBusy,
  globalSearch,
  mergeStatusMessage,
  messageColorClass,
  onMergeAction,
  onSearchChange,
  onSearchClear,
  onEditControl,
  onEditSection,
  onDeleteControl,
  onAddControl,
  onUpdateWeightage,
}) {
  return (
    <CardWrapper
      left="Sections & Controls"
      right={
        <div className="flex items-center gap-2">
          {isGlobalExpert &&
            hasAccess &&
            !isApprovalApproved &&
            allDocumentsExtracted &&
            !isMergeCompleted && (
              <Button
                size="xs"
                onClick={onMergeAction}
                disabled={!hasAccess || isMergeProcessing || isAnyExtracting}
                className={
                  isMergePending
                    ? "bg-amber-600 hover:bg-amber-700 text-white"
                    : ""
                }
              >
                {isMergeProcessing ? (
                  <>
                    <Icon name="loader" size="13px" className="animate-spin" />
                    Merging...
                  </>
                ) : (
                  <>
                    <Icon name="git-merge" size="13px" />
                    Merge Controls
                  </>
                )}
              </Button>
            )}
          {sections.length > 0 && (
            <SearchInput
              value={globalSearch}
              onChange={onSearchChange}
              onClear={onSearchClear}
              placeholder="Search Sections, Controls & DPs..."
              className="w-70 h-8 text-xs"
            />
          )}
        </div>
      }
    >
      {sections.length > 0 ? (
        <LazyBoundary>
          <ControlsPanel
            sections={sections}
            totalControls={totalControls}
            totalSections={totalSections}
            onEdit={onEditControl}
            onEditSection={onEditSection}
            onDelete={onDeleteControl}
            onAdd={onAddControl}
            onUpdateWeightage={onUpdateWeightage}
            canModify={!isApprovalApproved && hasAccess}
            showApplicability={false}
            globalSearch={globalSearch}
          />
        </LazyBoundary>
      ) : (
        <div className="text-center py-8 flex flex-col items-center justify-center gap-2">
          {(isBusy || isMergeProcessing) && (
            <Icon
              name="loader"
              size="24px"
              className="animate-spin text-primary"
            />
          )}
          <p className={`text-sm ${messageColorClass}`}>{mergeStatusMessage}</p>
        </div>
      )}
    </CardWrapper>
  );
}

function FrameworkDetail() {
  const { user } = useAuth();
  const {
    hasAccessToCategory,
    getCategoryAccess,
    loading: loadingCategoryAccess,
  } = useExpertCategoryAccess();
  const { id } = useParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [globalSearch, setGlobalSearch] = useState("");

  const [extractingFileIds, setExtractingFileIds] = useState(new Set());
  const [isMerging, setIsMerging] = useState(false);
  const [showApproveModal, setShowApproveModal] = useState(false);
  const [showRejectModal, setShowRejectModal] = useState(false);
  const [updateModalOpen, setUpdateModalOpen] = useState(false);
  const [controlToEdit, setControlToEdit] = useState(null);
  const [sectionToEdit, setSectionToEdit] = useState(null);
  const [controlToDelete, setControlToDelete] = useState(null);
  const [frameworkToDelete, setFrameworkToDelete] = useState(null);
  const [downloading, setDownloading] = useState(false);
  const [downloadingFileId, setDownloadingFileId] = useState(null);

  // Reusable hook to handle the dynamic breadcrumb/header title
  useHeaderTitle(id, "Framework Details");

  const detailQueryKey = queryKeys.frameworks.detail(id);
  const {
    data: framework = null,
    isPending: loading,
    refetch: refetchFramework,
  } = useQuery({
    queryKey: detailQueryKey,
    enabled: Boolean(id),
    queryFn: async () => {
      try {
        const response = await getFrameworkById(id);
        return response?.success ? response.data : null;
      } catch (error) {
        toast.error(error.message);
        void navigate(ROUTES.frameworks.list);
        throw error;
      }
    },
  });

  const setFramework = useCallback(
    (updater) => {
      queryClient.setQueryData(detailQueryKey, (prev) =>
        typeof updater === "function" ? updater(prev ?? null) : updater
      );
    },
    [queryClient, detailQueryKey]
  );

  const fetchFrameworkDetails = useCallback(async () => {
    if (!id) return null;
    const result = await refetchFramework();
    return result.data ?? null;
  }, [id, refetchFramework]);

  // Use WebSocket for real-time updates when an action or extraction is pending/processing
  const shouldListen =
    isMerging ||
    extractingFileIds.size > 0 ||
    [STATUS_UPLOADED, STATUS_PROCESSING].includes(framework?.mergeStatus) ||
    framework?.documents?.some((doc) =>
      [STATUS_UPLOADED, STATUS_PROCESSING].includes(doc.extractionStatus)
    );

  const getWsClient = useCallback(() => getFrameworkDetailWS(id), [id]);

  useWebSocket(getWsClient, {
    enabled: shouldListen,
    onMessage: (data) => {
      setFramework(data);
    },
  });

  const handleDownload = async (fileId, fileName) => {
    try {
      setDownloadingFileId(fileId);
      await downloadFrameworkFile(framework.id, fileId, fileName);
    } catch (error) {
      toast.error(error.message);
    } finally {
      setDownloadingFileId(null);
    }
  };

  const handleAiExtraction = async (fileId) => {
    try {
      setExtractingFileIds((prev) => new Set(prev).add(fileId));
      await extractFramework(framework.id, fileId);
      await fetchFrameworkDetails(true);
    } catch (error) {
      toast.error(error.message);
    } finally {
      setExtractingFileIds((prev) => {
        const next = new Set(prev);
        next.delete(fileId);
        return next;
      });
    }
  };

  const handleExtractAll = async () => {
    const unextractedDocs = (framework?.documents || []).filter(
      (d) =>
        d.extractionStatus !== STATUS_EXTRACTED &&
        d.extractionStatus !== STATUS_COMPLETED &&
        d.extractionStatus !== STATUS_PROCESSING &&
        d.extractionStatus !== STATUS_UPLOADED &&
        !extractingFileIds.has(d.fileId)
    );
    if (!unextractedDocs.length) return;

    await Promise.allSettled(
      unextractedDocs.map((doc) => handleAiExtraction(doc.fileId))
    );
  };

  const handleMergeAction = async () => {
    try {
      setIsMerging(true);
      await mergeFramework(framework.id);
      await fetchFrameworkDetails(true);
    } catch (error) {
      toast.error(error.message);
    } finally {
      setIsMerging(false);
    }
  };

  const handleApprove = () => {
    setShowApproveModal(true);
  };

  const handleApproveConfirm = async () => {
    const response = await approveFramework(framework.id);
    if (response.success) {
      toast.success(response.message);
      await fetchFrameworkDetails(true);
      setShowApproveModal(false);
    }
  };

  const handleApproveCancel = () => {
    setShowApproveModal(false);
  };

  const handleRejectConfirm = async (rejectionReason) => {
    const response = await rejectFramework(framework.id, rejectionReason);
    if (response.success) {
      toast.success(response.message);
      await fetchFrameworkDetails(true);
      setShowRejectModal(false);
    }
  };

  const handleRejectCancel = () => {
    setShowRejectModal(false);
  };

  const handleUpdate = () => {
    setUpdateModalOpen(true);
  };

  const handleUpdateSuccess = async () => {
    await fetchFrameworkDetails();
    setUpdateModalOpen(false);
  };

  const handleUpdateCancel = () => {
    setUpdateModalOpen(false);
  };

  const handleDeleteFramework = () => {
    setFrameworkToDelete({
      ...framework,
      uploadedBy: framework.uploadedBy,
    });
  };

  const handleDeleteFrameworkConfirm = async () => {
    if (!frameworkToDelete) return;
    const result = await deleteFramework(frameworkToDelete.id);
    toast.success(result.message);
    setFrameworkToDelete(null);
    void navigate(ROUTES.frameworks.list);
  };

  const handleDeleteFrameworkCancel = () => {
    setFrameworkToDelete(null);
  };

  const handleEditControl = (control) => {
    setControlToEdit(control);
  };

  const handleEditControlSave = async (updatedControl) => {
    try {
      const response = await updateFrameworkControl(
        framework.id,
        updatedControl.id,
        {
          name: updatedControl.name,
          description: updatedControl.description,
          deployment_points: updatedControl.deployment_points,
        }
      );

      if (response.success) {
        toast.success(response.message);
        await fetchFrameworkDetails(true);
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

  const handleEditSection = (section) => {
    setSectionToEdit(section);
  };

  const handleEditSectionSave = async (updatedSection) => {
    try {
      const response = await updateFrameworkSection(
        framework.id,
        updatedSection.id,
        {
          name: updatedSection.name,
        }
      );

      if (response.success) {
        toast.success(response.message);
        await fetchFrameworkDetails(true);
        setSectionToEdit(null);
      }
    } catch (error) {
      console.error("Update section error:", error);
      throw error;
    }
  };

  const handleEditSectionCancel = () => {
    setSectionToEdit(null);
  };

  const handleDeleteControl = (control) => {
    setControlToDelete(control);
  };

  const handleDeleteControlConfirm = async () => {
    if (!controlToDelete) return;
    const response = await deleteFrameworkControl(
      framework.id,
      controlToDelete.id
    );

    if (response.success) {
      toast.success(response.message);
      await fetchFrameworkDetails(true);
      setControlToDelete(null);
    }
  };

  const handleAddControl = async (newControl) => {
    try {
      const response = await addFrameworkControl(framework.id, newControl);

      if (response.success) {
        toast.success(response.message);
        await fetchFrameworkDetails(true);
        return response;
      }
    } catch (error) {
      console.error("Add control error:", error);
      throw error;
    }
  };

  const handleUpdateWeightage = async (control, weightage) => {
    const toastId = toast.loading("Updating control weightage...");
    try {
      const response = await updateFrameworkControlWeightage(
        framework.id,
        control.id,
        weightage
      );

      if (response.success) {
        toast.success(response.message, { id: toastId });
        await fetchFrameworkDetails(true);
      } else {
        toast.error(response.message, { id: toastId });
      }
    } catch (error) {
      toast.error(error.message, { id: toastId });
    }
  };

  const handleDeleteControlCancel = () => {
    setControlToDelete(null);
  };

  const handleDownloadReport = async () => {
    try {
      setDownloading(true);
      const reportName = `${(framework?.frameworkName || "framework").replace(/[^a-zA-Z0-9]/g, "_")}_report.pdf`;
      await downloadFrameworkReportPdf(framework.id, reportName);
    } catch (error) {
      toast.error(error.message || "Failed to download report");
    } finally {
      setDownloading(false);
    }
  };

  if (loading) {
    return <LoadingSpinner className={"min-h-[calc(100vh-100px)]"} />;
  }

  if (!framework) return null;

  // Check if expert has access to this framework's category
  const hasAccess = isGlobalExpertRole(user?.role)
    ? hasAccessToCategory(
        framework?.frameworkCategoryId,
        framework?.frameworkCode
      )
    : true; // Admin has access to all

  const categoryAccess = isGlobalExpertRole(user?.role)
    ? getCategoryAccess(
        framework?.frameworkCategoryId,
        framework?.frameworkCode
      )
    : { status: "approved" };

  const documents = framework.documents || [];
  const sections = framework.sections || [];
  const totalSections = sections.length;
  const totalControls = sections.reduce(
    (acc, sec) => acc + (sec.controls?.length || 0),
    0
  );

  const allDocumentsExtracted =
    documents.length > 0 &&
    documents.every(
      (d) =>
        d.extractionStatus === STATUS_EXTRACTED ||
        d.extractionStatus === STATUS_COMPLETED
    );

  const anyDocumentProcessing = documents.some((d) =>
    [STATUS_UPLOADED, STATUS_PROCESSING].includes(d.extractionStatus)
  );

  const isMergeProcessing =
    framework.mergeStatus === STATUS_PROCESSING || isMerging;
  const isMergeCompleted =
    framework.mergeStatus === STATUS_EXTRACTED ||
    framework.mergeStatus === STATUS_COMPLETED ||
    framework.mergeStatus === STATUS_MERGED ||
    (framework.sections && framework.sections.length > 0);
  const isMergePending = allDocumentsExtracted && !isMergeCompleted;
  const isMergeFailed = framework.mergeStatus === STATUS_FAILED;

  const isGlobalExpert = isGlobalExpertRole(user.role);
  const isSuperAdmin = isSuperAdminRole(user.role);
  const isApprovalPending = framework.approval?.status === STATUS_PENDING;
  const isApprovalApproved = framework.approval?.status === STATUS_APPROVED;
  const isApprovalRejected = framework.approval?.status === STATUS_REJECTED;

  const isAnyExtracting = extractingFileIds.size > 0 || anyDocumentProcessing;
  const isBusy = isMergeProcessing || isAnyExtracting;

  let mergeStatusMessage =
    "AI Extraction is pending for framework documents. Please extract all documents first.";
  let messageColorClass = "text-muted-foreground";

  if (anyDocumentProcessing) {
    mergeStatusMessage =
      "Document AI extraction is currently in progress. Please wait...";
    messageColorClass = "text-blue-600";
  } else if (isMergeProcessing) {
    mergeStatusMessage = "Merging extracted controls... Please wait.";
    messageColorClass = "text-blue-600";
  } else if (isMergeFailed) {
    mergeStatusMessage =
      "Merging controls failed. Please click 'Merge Controls' to retry.";
    messageColorClass = "text-destructive font-medium";
  } else if (isMergePending) {
    mergeStatusMessage =
      "All documents are extracted! Click 'Merge Controls' to consolidate controls into sections.";
    messageColorClass = "text-amber-600 font-medium";
  } else if (isMergeCompleted && totalControls === 0) {
    mergeStatusMessage =
      "Controls merged successfully, but no controls were found. You can add them manually.";
    messageColorClass = "text-amber-600 font-medium";
  }

  return (
    <div className="my-2">
      <PageTitle title="Framework Details" />
      <div className="space-y-3">
        {/* ===== VIEW ONLY / NO CATEGORY ACCESS BANNER ===== */}
        {!loadingCategoryAccess && !hasAccess && isGlobalExpert && (
          <ViewOnlyAccessBanner
            categoryAccess={categoryAccess}
            framework={framework}
          />
        )}

        {/* ===== FRAMEWORK OVERVIEW CARD ===== */}
        <FrameworkOverviewCard
          framework={framework}
          documentsCount={documents.length}
          isGlobalExpert={isGlobalExpert}
          isSuperAdmin={isSuperAdmin}
          hasAccess={hasAccess}
          isApprovalPending={isApprovalPending}
          isApprovalApproved={isApprovalApproved}
          isMergeCompleted={isMergeCompleted}
          totalControls={totalControls}
          downloading={downloading}
          isBusy={isBusy}
          onDownloadReport={() => {
            void handleDownloadReport();
          }}
          onApprove={handleApprove}
          onUpdate={handleUpdate}
          onDelete={handleDeleteFramework}
          onBack={() => void navigate(-1)}
        />

        {/* ===== APPROVAL / REJECTION BANNERS ===== */}
        <ApprovalStatusBanners
          approval={framework.approval}
          isApprovalRejected={isApprovalRejected}
          isApprovalApproved={isApprovalApproved}
        />

        {/* ===== SECTIONS & CONTROLS ===== */}
        <FrameworkSectionsCard
          sections={sections}
          totalControls={totalControls}
          totalSections={totalSections}
          isGlobalExpert={isGlobalExpert}
          hasAccess={hasAccess}
          isApprovalApproved={isApprovalApproved}
          allDocumentsExtracted={allDocumentsExtracted}
          isMergeCompleted={isMergeCompleted}
          isMergePending={isMergePending}
          isMergeProcessing={isMergeProcessing}
          isAnyExtracting={isAnyExtracting}
          isBusy={isBusy}
          globalSearch={globalSearch}
          mergeStatusMessage={mergeStatusMessage}
          messageColorClass={messageColorClass}
          onMergeAction={() => {
            void handleMergeAction();
          }}
          onSearchChange={setGlobalSearch}
          onSearchClear={() => setGlobalSearch("")}
          onEditControl={handleEditControl}
          onEditSection={handleEditSection}
          onDeleteControl={handleDeleteControl}
          onAddControl={handleAddControl}
          onUpdateWeightage={handleUpdateWeightage}
        />

        {/* ===== FRAMEWORK DOCUMENTS TABLE ===== */}
        {documents.length > 0 && (
          <FrameworkDocumentsTable
            documents={documents}
            frameworkId={framework.id}
            isGlobalExpert={isGlobalExpert}
            hasAccess={hasAccess}
            isApprovalApproved={isApprovalApproved}
            extractingFileIds={extractingFileIds}
            downloadingFileId={downloadingFileId}
            isMergeProcessing={isMergeProcessing}
            onExtractAll={handleExtractAll}
            onExtractDoc={handleAiExtraction}
            onDownloadDoc={handleDownload}
          />
        )}
      </div>

      {/* ===== MODALS ===== */}
      <FrameworkDetailModals
        showApproveModal={showApproveModal}
        showRejectModal={showRejectModal}
        updateModalOpen={updateModalOpen}
        controlToEdit={controlToEdit}
        sectionToEdit={sectionToEdit}
        controlToDelete={controlToDelete}
        frameworkToDelete={frameworkToDelete}
        framework={framework}
        onApproveConfirm={handleApproveConfirm}
        onApproveCancel={handleApproveCancel}
        onRejectConfirm={handleRejectConfirm}
        onRejectCancel={handleRejectCancel}
        onUpdateCancel={handleUpdateCancel}
        onUpdateSuccess={handleUpdateSuccess}
        onEditControlSave={handleEditControlSave}
        onEditControlCancel={handleEditControlCancel}
        onEditSectionSave={handleEditSectionSave}
        onEditSectionCancel={handleEditSectionCancel}
        onDeleteControlConfirm={handleDeleteControlConfirm}
        onDeleteControlCancel={handleDeleteControlCancel}
        onDeleteFrameworkCancel={handleDeleteFrameworkCancel}
        onDeleteFrameworkConfirm={handleDeleteFrameworkConfirm}
      />
    </div>
  );
}

export default FrameworkDetail;
