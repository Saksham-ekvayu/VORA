import CustomBadge from "@/components/custom/CustomBadge";
import FrameworkMiniCard from "@/components/custom/FrameworkMiniCard";
import UserMiniCard from "@/components/custom/UserMiniCard";
import TableRowActionDropdown from "@/components/custom/TableRowActionDropdown";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";

export function createDeploymentFrameworkColumns({
  detailsPath,
  showStatusDot,
}) {
  return [
    {
      key: "frameworkName",
      label: "Framework Name",
      sortable: false,
      render: (_, row) => (
        <FrameworkMiniCard
          name={row.frameworkName}
          description={row.frameworkVersion}
          link={detailsPath(row.id)}
        />
      ),
    },
    {
      key: "package",
      label: "Package Info",
      sortable: false,
      render: (_, row) => {
        const documentCount = row.document?.count ?? 0;
        return (
          <div className="flex flex-col">
            <span className="text-sm font-medium">
              v{row.currentPackageVersion || "1.0.0"}
            </span>
            <span className="text-xs text-muted-foreground">
              {documentCount} document{documentCount === 1 ? "" : "s"}
            </span>
          </div>
        );
      },
    },
    {
      key: "aiExtraction",
      label: "AI Extraction",
      sortable: false,
      align: showStatusDot ? undefined : "center",
      render: (value) => (
        <CustomBadge
          status={value?.status}
          {...(showStatusDot ? {} : { showDot: false })}
          size="sm"
        />
      ),
    },
    {
      key: "requestReview",
      label: "Review Status",
      sortable: false,
      align: showStatusDot ? undefined : "center",
      render: (value) => (
        <CustomBadge
          status={value?.status}
          {...(showStatusDot ? {} : { showDot: false })}
          size="sm"
        />
      ),
    },
    {
      key: "packageStatus",
      label: "Package Status",
      sortable: false,
      align: showStatusDot ? undefined : "center",
      render: (_, row) => (
        <CustomBadge
          status={row.package?.status}
          {...(showStatusDot ? {} : { showDot: false })}
          size="sm"
          className={showStatusDot ? undefined : "text-center"}
        />
      ),
    },
    {
      key: "uploadedBy",
      label: "Created By",
      sortable: false,
      render: (value) => (
        <UserMiniCard
          name={value?.name}
          email={value?.email}
          avatar={value?.avatar}
        />
      ),
    },
    {
      key: "createdAt",
      label: "Created On",
      sortable: true,
      render: (value) => formatDateWithMonthNameAndTime(value, true),
    },
  ];
}

export function renderDeploymentFrameworkRowActions({
  row,
  navigate,
  onDownload,
  isDownloading,
  detailsPath,
  onDelete,
}) {
  const actions = [
    {
      id: `view-${row.id}`,
      label: "View Details",
      icon: "eye",
      onClick: () => void navigate(detailsPath(row.id)),
    },
    {
      id: `download-${row.id}`,
      label: "Download Framework",
      icon: "download",
      onClick: () => onDownload(row),
      disabled: isDownloading,
    },
    onDelete && {
      id: `delete-${row.id}`,
      label: "Delete Framework",
      icon: "delete",
      variant: "destructive",
      onClick: () => onDelete(row),
    },
  ].filter(Boolean);

  return <TableRowActionDropdown actions={actions} />;
}
