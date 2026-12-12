import { useState } from "react";

import { toast } from "sonner";
import { useNavigate } from "react-router-dom";
import { ROUTES } from "@/routes/constants/route.constant";
import {
  downloadDeploymentFrameworkFile,
  getAllDeploymentFrameworks,
} from "@/services/deploymentFrameworkService";
import { useTableData } from "@/components/data-table/hooks/useTableData";
import { useAuth } from "@/context/authContext/useAuth";
import {
  isGlobalExpert,
  getReviewStatusFilterLabel,
  STATUS_PENDING,
  STATUS_APPROVED,
  STATUS_REJECTED,
  STATUS_REQUESTED,
  isOrgExpert,
} from "@/utils/commonUtils";
import DataTable from "@/components/data-table/DataTable";
import PageTitle from "@/components/custom/PageTitle";
import {
  createDeploymentFrameworkColumns,
  renderDeploymentFrameworkRowActions,
} from "./components/deploymentFrameworkTableConfig";

function RequestedDeploymentFramework() {
  const { user } = useAuth();
  const navigate = useNavigate();

  const [isDownloading, setIsDownloading] = useState(false);

  // Use custom hook for table data management
  const { tableProps, onFilterChange } = useTableData(
    getAllDeploymentFrameworks,
    {
      defaultLimit: 10,
      defaultSortBy: "createdAt",
      defaultSortOrder: "desc",
      emptyMessage: "No deployment frameworks found",
    }
  );

  /* ---------------- HANDLERS ---------------- */

  const handleRequestReviewStatusFilter = (requestReviewStatus) => {
    onFilterChange("requestReviewStatus", requestReviewStatus);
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
    detailsPath: ROUTES.requestedDeploymentFrameworks.details,
    showStatusDot: true,
  });
  const renderRowActions = (row) =>
    renderDeploymentFrameworkRowActions({
      row,
      navigate,
      onDownload: handleDownloadFramework,
      isDownloading,
      detailsPath: ROUTES.requestedDeploymentFrameworks.details,
    });

  const getHeaderActions = () => {
    const urlParams = new URLSearchParams(globalThis.location.search);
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
    ].filter(Boolean);
  };

  /* ---------------- UI ---------------- */
  return (
    <div className="my-2">
      <PageTitle title="Requested Deployment Frameworks" />
      <DataTable
        entityName="Deployment Frameworks"
        columns={columns}
        {...tableProps}
        renderRowActions={renderRowActions}
        headerActions={getHeaderActions()}
        searchPlaceholder="Search framework name, code, or uploader..."
      />
    </div>
  );
}

export default RequestedDeploymentFramework;
