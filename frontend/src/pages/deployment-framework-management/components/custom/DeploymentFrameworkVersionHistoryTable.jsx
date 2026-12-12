/* eslint-disable react/prop-types */

import { useState } from "react";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import { useNavigate, useParams } from "react-router-dom";
import useDeploymentFrameworkRoutes from "@/hooks/useDeploymentFrameworkRoutes";
import { downloadDeploymentFrameworkReport } from "@/services/deploymentFrameworkService";
import { toast } from "sonner";
import { useAuth } from "@/context/authContext/useAuth";
import {
  isOrgAuditor,
  STATUS_APPROVED,
  STATUS_COMPLETED,
  STATUS_LIVE,
  STATUS_REJECTED,
  STATUS_REQUESTED,
  STATUS_SUPERSEDED,
  statusVariantMap,
  typeVariantMap,
} from "@/utils/commonUtils";
import UserMiniCard from "@/components/custom/UserMiniCard";
import CustomBadge from "@/components/custom/CustomBadge";
import DataTable from "@/components/data-table/DataTable";
import TableRowActionDropdown from "@/components/custom/TableRowActionDropdown";

export default function DeploymentFrameworkVersionHistoryTable({
  framework,
  setPackageToDelete,
  currentPackage,
}) {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const deploymentFrameworkRoutes = useDeploymentFrameworkRoutes();
  const [downloadingVersion, setDownloadingVersion] = useState(null);
  const showInternalAuditorActions = isOrgAuditor(user?.role);
  const targetFrameworkId = framework?.id || id;

  const handleDownloadReport = async (row) => {
    try {
      setDownloadingVersion(row.packageVersion);
      await downloadDeploymentFrameworkReport(
        framework.id || id,
        row.packageVersion,
        `${framework?.frameworkVersion?.replace(/[^a-zA-Z0-9]/g, "_")}_report.pdf`
      );
    } catch (error) {
      toast.error(error?.message || "Failed to download report");
    } finally {
      setDownloadingVersion(null);
    }
  };

  const columns = [
    {
      key: "packageVersion",
      label: "Version",
      render: (value, row) => (
        <button
          type="button"
          className="text-primary font-semibold cursor-pointer hover:underline text-[12px] bg-transparent border-0 p-0 text-left inline-flex items-center gap-1 focus:outline-hidden"
          onClick={() => {
            void navigate(
              deploymentFrameworkRoutes.packageAnalysis(targetFrameworkId, {
                "package-version": row.packageVersion,
              })
            );
          }}
        >
          <span>v{value}</span>
          {currentPackage?.packageVersion === value && (
            <span className="text-muted-foreground font-normal">(current)</span>
          )}
        </button>
      ),
    },
    {
      key: "type",
      label: "Type",
      render: (value) => (
        <CustomBadge
          label={value?.replace("-", " ")}
          color={typeVariantMap[value] || "gray"}
          size="sm"
        />
      ),
    },
    {
      key: "trigger",
      label: "Triggered By",
      render: (value) => (
        <span
          className="text-muted-foreground line-clamp-1 max-w-45"
          title={value}
        >
          {value}
        </span>
      ),
    },
    {
      key: "uploadedBy",
      label: "Created By",
      render: (value) =>
        value?.name ? (
          <UserMiniCard
            name={value.name}
            email={value.email}
            avatar={value.avatar}
            size="sm"
            className="max-w-44"
          />
        ) : (
          <span className="text-muted-foreground text-xs">N/A</span>
        ),
    },
    {
      key: "documents",
      label: "Docs",
      render: (value) => (
        <span className="text-muted-foreground">
          {value?.length || 0} file{(value?.length || 0) === 1 ? "" : "s"}
        </span>
      ),
    },
    {
      key: "status",
      label: "Status",
      render: (value) => (
        <CustomBadge
          label={value}
          color={statusVariantMap[value] || "gray"}
          size="sm"
        />
      ),
    },
    {
      key: "expertReview.assignedExpert",
      label: "Reviewed By",
      render: (_, row) =>
        row.expertReview?.assignedExpert &&
        [STATUS_APPROVED, STATUS_REJECTED].includes(
          row.expertReview?.status?.toLowerCase()
        ) ? (
          <UserMiniCard
            name={row.expertReview.assignedExpert.name}
            email={row.expertReview.assignedExpert.email}
            avatar={row.expertReview.assignedExpert.avatar}
            size="sm"
            className="max-w-44"
          />
        ) : (
          <span className="text-muted-foreground text-xs">N/A</span>
        ),
    },
    {
      key: "expertReview.status",
      label: "Review Status",
      render: (_, row) =>
        row.expertReview?.assignedExpert &&
        [STATUS_APPROVED, STATUS_REJECTED].includes(
          row.expertReview?.status?.toLowerCase()
        ) ? (
          <CustomBadge status={row.expertReview.status} size="sm" />
        ) : (
          <span className="text-muted-foreground text-xs">N/A</span>
        ),
    },
    {
      key: "expertReview.reviewedAt",
      label: "Reviewed On",
      render: (_, row) =>
        row.expertReview?.assignedExpert &&
        [STATUS_APPROVED, STATUS_REJECTED].includes(
          row.expertReview?.status?.toLowerCase()
        ) &&
        row.expertReview.reviewedAt ? (
          <span className="">
            {formatDateWithMonthNameAndTime(row.expertReview.reviewedAt, true)}
          </span>
        ) : (
          <span className="text-muted-foreground text-xs">N/A</span>
        ),
    },
    {
      key: "createdAt",
      label: "Created On",
      render: (value) => (
        <span className="">{formatDateWithMonthNameAndTime(value, true)}</span>
      ),
    },
  ];

  const renderRowActions = (row) => {
    const isComparisonCompleted =
      row?.comparison?.status?.toLowerCase() === STATUS_COMPLETED;
    const isGapAnalysisCompleted =
      row?.gapAnalysis?.status?.toLowerCase() === STATUS_COMPLETED;
    const isReportReady = isComparisonCompleted && isGapAnalysisCompleted;

    const actions = [
      {
        id: `view-analysis-${row.packageVersion}`,
        label: "View Analysis",
        icon: "eye",
        onClick: () => {
          void navigate(
            deploymentFrameworkRoutes.packageAnalysis(targetFrameworkId, {
              "package-version": row.packageVersion,
            })
          );
        },
      },
      {
        id: `download-report-${row.packageVersion}`,
        label:
          downloadingVersion === row.packageVersion
            ? "Generating Report..."
            : "Download Report",
        icon: downloadingVersion === row.packageVersion ? "loader" : "download",
        disabled: downloadingVersion !== null || !isReportReady,
        onClick: () => handleDownloadReport(row),
      },
    ];

    if (
      showInternalAuditorActions &&
      row.status !== STATUS_LIVE &&
      row.status !== STATUS_SUPERSEDED &&
      ![STATUS_REQUESTED, STATUS_APPROVED, STATUS_REJECTED].includes(
        row.expertReview?.status
      )
    ) {
      actions.push({
        id: `delete-package-${row.packageVersion}`,
        label: "Delete Package",
        icon: "delete",
        className: "text-destructive focus:text-destructive",
        onClick: () => {
          setPackageToDelete(row);
        },
      });
    }

    return <TableRowActionDropdown actions={actions} />;
  };

  return (
    <DataTable
      columns={columns}
      data={framework?.packages || []}
      renderRowActions={renderRowActions}
      hideToolbar={true}
      rowKey={(row) => row.packageVersion}
      emptyMessage="No version history available"
    />
  );
}
