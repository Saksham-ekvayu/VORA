import { lazy, useState } from "react";

import { toast } from "sonner";
import { useNavigate } from "react-router-dom";
import { ROUTES } from "@/routes/constants/route.constant";
import { DeleteDeploymentFrameworkModal } from "@/components/custom/modal";
import {
  downloadDeploymentFrameworkFile,
  getAllDeploymentFrameworks,
  deleteDeploymentFramework,
} from "@/services/deploymentFrameworkService";
import { useTableData } from "@/components/data-table/hooks/useTableData";
import { useAuth } from "@/context/authContext/useAuth";
import {
  isOrgAuditor,
  isOrgAdmin,
  isGlobalExpert,
  getReviewStatusFilterLabel,
  getAiExtractionStatusFilterLabel,
  STATUS_PENDING,
  STATUS_APPROVED,
  STATUS_REJECTED,
  STATUS_REQUESTED,
  STATUS_UPLOADED,
  STATUS_FAILED,
  STATUS_PROCESSING,
  STATUS_EXTRACTED,
  isOrgExpert,
} from "@/utils/commonUtils";
import DataTable from "@/components/data-table/DataTable";
import LazyBoundary from "@/components/custom/LazyBoundary";
import PageTitle from "@/components/custom/PageTitle";

const UploadDeploymentFrameworkModal = lazy(
  () => import("./components/UploadDeploymentFrameworkModal")
);
import {
  createDeploymentFrameworkColumns,
  renderDeploymentFrameworkRowActions,
} from "./components/deploymentFrameworkTableConfig";

function DeploymentFramework() {
  const { user } = useAuth();
  const navigate = useNavigate();

  const [isDownloading, setIsDownloading] = useState(false);
  const [uploadModalOpen, setUploadModalOpen] = useState(false);
  const [frameworkToDelete, setFrameworkToDelete] = useState(null);

  // Use custom hook for table data management
  const { tableProps, onFilterChange, refetch } = useTableData(
    getAllDeploymentFrameworks,
    {
      defaultLimit: 10,
      defaultSortBy: "createdAt",
      defaultSortOrder: "desc",
      emptyMessage: "No deployment frameworks found",
    }
  );

  /* ---------------- HANDLERS ---------------- */
  const handleAiExtractionStatusFilter = (aiExtractionStatus) => {
    onFilterChange("aiExtractionStatus", aiExtractionStatus);
  };

  const handleRequestReviewStatusFilter = (requestReviewStatus) => {
    onFilterChange("requestReviewStatus", requestReviewStatus);
  };

  const handleUploadSuccess = async () => {
    await refetch();
  };

  const handleDeleteFramework = (framework) => {
    setFrameworkToDelete(framework);
  };

  const handleDeleteConfirm = async () => {
    if (!frameworkToDelete) return;
    try {
      const result = await deleteDeploymentFramework(frameworkToDelete.id);
      toast.success(result.message || "Framework deleted successfully");
      refetch();
      setFrameworkToDelete(null);
    } catch (error) {
      console.error("Delete framework error:", error);
      toast.error(error.message || "Failed to delete framework");
    }
  };

  const handleDeleteCancel = () => {
    setFrameworkToDelete(null);
  };

  const handleDownloadFramework = async (row) => {
    if (!row.fileInfo?.versionFileId) {
      toast.error("File information not available");
      return;
    }
    setIsDownloading(true);

    try {
      await downloadDeploymentFrameworkFile(
        row.id, // frameworkId
        row.fileInfo.versionFileId,
        row.fileInfo.originalFileName
      );
    } catch (err) {
      toast.error(err.message);
      throw err;
    } finally {
      setIsDownloading(false);
    }
  };

  const columns = createDeploymentFrameworkColumns({
    detailsPath: ROUTES.deploymentFrameworks.details,
    showStatusDot: false,
  });
  const canDelete = isOrgAuditor(user.role) || isOrgAdmin(user.role);
  const renderRowActions = (row) =>
    renderDeploymentFrameworkRowActions({
      row,
      navigate,
      onDownload: handleDownloadFramework,
      isDownloading,
      detailsPath: ROUTES.deploymentFrameworks.details,
      onDelete: canDelete ? handleDeleteFramework : null,
    });

  const getHeaderActions = () => {
    const urlParams = new URLSearchParams(globalThis.location.search);
    const aiExtractionStatusFilter = urlParams.get("aiExtractionStatus") || "";
    const requestReviewStatusFilter =
      urlParams.get("requestReviewStatus") || "";

    return [
      isOrgExpert(user.role) && {
        type: "dropdown",
        label: getReviewStatusFilterLabel(requestReviewStatusFilter),
        triggerClassName: "w-fit",
        options: [
          {
            label: "All Status",
            onClick: () => handleRequestReviewStatusFilter(""),
          },
          ...[STATUS_REQUESTED, STATUS_APPROVED, STATUS_REJECTED]
            .filter((s) => !(isGlobalExpert(user.role) && s === STATUS_PENDING))
            .map((s, idx) => ({
              label: s,
              onClick: () => handleRequestReviewStatusFilter(s),
              separatorBefore: idx === 0,
            })),
        ],
      },
      {
        type: "dropdown",
        label: getReviewStatusFilterLabel(requestReviewStatusFilter),
        triggerClassName: "w-fit",
        options: [
          {
            label: "All Status",
            onClick: () => handleRequestReviewStatusFilter(""),
          },
          ...[
            STATUS_PENDING,
            STATUS_REQUESTED,
            STATUS_APPROVED,
            STATUS_REJECTED,
          ]
            .filter((s) => !(isGlobalExpert(user.role) && s === STATUS_PENDING))
            .map((s, idx) => ({
              label: s,
              onClick: () => handleRequestReviewStatusFilter(s),
              separatorBefore: idx === 0,
            })),
        ],
      },
      isOrgAuditor(user.role) && {
        type: "dropdown",
        label: getAiExtractionStatusFilterLabel(aiExtractionStatusFilter),
        triggerClassName: "w-fit",
        options: [
          {
            label: "All Extraction",
            onClick: () => handleAiExtractionStatusFilter(""),
          },
          ...[
            STATUS_PENDING,
            STATUS_UPLOADED,
            STATUS_FAILED,
            STATUS_PROCESSING,
            STATUS_EXTRACTED,
          ].map((s) => ({
            label: s,
            onClick: () => handleAiExtractionStatusFilter(s),
          })),
        ],
      },
      isOrgAuditor(user.role) && {
        type: "button",
        label: "Add Deployment Framework",
        icon: "plus",
        className: "bg-primary text-primary-foreground hover:bg-primary/90",
        onClick: () => setUploadModalOpen(true),
      },
    ].filter(Boolean);
  };

  /* ---------------- UI ---------------- */
  return (
    <div className="my-2">
      <PageTitle title="Deployment Frameworks" />
      <DataTable
        entityName="Deployment Frameworks"
        columns={columns}
        {...tableProps}
        renderRowActions={renderRowActions}
        headerActions={getHeaderActions()}
        searchPlaceholder="Search framework name, code, or uploader..."
      />

      {uploadModalOpen && (
        <LazyBoundary fallback={null}>
          <UploadDeploymentFrameworkModal
            isOpen={uploadModalOpen}
            onClose={() => setUploadModalOpen(false)}
            onSuccess={handleUploadSuccess}
          />
        </LazyBoundary>
      )}

      {frameworkToDelete && (
        <DeleteDeploymentFrameworkModal
          open={!!frameworkToDelete}
          onCancel={handleDeleteCancel}
          onConfirm={handleDeleteConfirm}
          framework={frameworkToDelete}
        />
      )}
    </div>
  );
}

export default DeploymentFramework;
