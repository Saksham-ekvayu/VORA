import { useNavigate } from "react-router-dom";
import { useAuth } from "@/context/authContext/useAuth";
import { toast } from "sonner";
import { ROUTES } from "@/routes/constants/route.constant";
import {
  downloadDeploymentDocument,
  getAllDeploymentDocuments,
} from "@/services/deploymentDocumentService";
import { useTableData } from "@/components/data-table/hooks/useTableData";
import DataTable from "@/components/data-table/DataTable";
import FileTypeCard from "@/components/custom/FileTypeCard";
import FrameworkMiniCard from "@/components/custom/FrameworkMiniCard";
import TableRowActionDropdown from "@/components/custom/TableRowActionDropdown";
import PageTitle from "@/components/custom/PageTitle";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import { isOrgAdmin } from "@/utils/commonUtils";

function Evidences() {
  const { user } = useAuth();
  const canOpenDeploymentFramework = isOrgAdmin(user?.role);
  const navigate = useNavigate();

  const { tableProps } = useTableData(getAllDeploymentDocuments, {
    defaultLimit: 10,
    defaultSortBy: "createdAt",
    defaultSortOrder: "desc",
    emptyMessage: "No evidences found",
  });

  const handleDownload = async (row) => {
    if (!row?.id) {
      toast.error("File information not available");
      return;
    }
    try {
      await downloadDeploymentDocument(row.id, row.document?.originalFileName);
    } catch (err) {
      toast.error(err.message || "Failed to download file");
    }
  };

  const columns = [
    {
      key: "frameworkName",
      label: "Deployment Framework",
      sortable: true,
      render: (_value, row) => {
        const frameworkMeta = [
          row.frameworkVersion || row.frameworkCode,
          row.packageVersion ? `v${row.packageVersion}` : null,
        ]
          .filter(Boolean)
          .join(" • ");

        return (
          <FrameworkMiniCard
            name={row.frameworkName}
            description={frameworkMeta}
            link={
              canOpenDeploymentFramework && row.deploymentFrameworkId
                ? ROUTES.deploymentFrameworks.details(row.deploymentFrameworkId)
                : undefined
            }
          />
        );
      },
    },
    {
      key: "documentName",
      label: "Evidence File",
      sortable: false,
      render: (_value, row) => {
        const doc = row.document || {};
        return (
          <div className="max-w-65">
            <FileTypeCard
              fileName={doc.originalFileName || "Untitled Evidence"}
              fileType={doc.fileType}
              fileSize={doc.fileSize}
              fileId={doc.fileId}
              onDownload={() => handleDownload(row)}
              serviceType="deployment-document"
              frameworkId={row.id}
              size="sm"
            />
          </div>
        );
      },
    },
    {
      key: "fileSource",
      label: "Source Path",
      sortable: false,
      render: (_value, row) => (
        <span
          className="block max-w-60 truncate text-xs text-muted-foreground"
          title={row.document?.fileSource}
        >
          {row.document?.fileSource || "—"}
        </span>
      ),
    },
    {
      key: "createdAt",
      label: "Collected At",
      sortable: true,
      render: (value) => {
        return formatDateWithMonthNameAndTime(value, true);
      },
    },
  ];

  const renderRowActions = (row) => {
    const actions = [
      {
        label: "View Details",
        icon: "eye",
        onClick: () =>
          navigate(ROUTES.evidenceCollector.evidenceDetails(row.id)),
      },
      row.document?.fileId &&
        row.deploymentFrameworkId && {
          label: "Download",
          icon: "download",
          onClick: () => handleDownload(row),
        },
    ].filter(Boolean);
    return <TableRowActionDropdown actions={actions} />;
  };

  return (
    <div className="my-2">
      <PageTitle title="Evidences" />
      <DataTable
        entityName="Evidences"
        columns={columns}
        {...tableProps}
        renderRowActions={renderRowActions}
        searchPlaceholder="Search file name, source path, framework, or package version..."
      />
    </div>
  );
}

export default Evidences;
