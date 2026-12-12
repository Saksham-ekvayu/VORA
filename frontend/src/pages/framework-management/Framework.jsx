/* eslint-disable react/prop-types */

import { lazy, useState } from "react";

import { toast } from "sonner";
import { useNavigate } from "react-router-dom";
import { ROUTES } from "@/routes/constants/route.constant";
import DataTable from "@/components/data-table/DataTable";
import LazyBoundary from "@/components/custom/LazyBoundary";
import { DeleteFrameworkModal } from "@/components/custom/modal";

const UploadFrameworkModal = lazy(
  () => import("./components/UploadFrameworkModal")
);
const UpdateFrameworkModal = lazy(
  () => import("./components/UpdateFrameworkModal")
);
import UserMiniCard from "@/components/custom/UserMiniCard";
import FileTypeCard from "@/components/custom/FileTypeCard";
import TableRowActionDropdown from "@/components/custom/TableRowActionDropdown";
import {
  downloadFrameworkFile,
  getAllFrameworks,
  deleteFramework,
  extractFramework,
} from "@/services/frameworkService";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import { useAuth } from "@/context/authContext/useAuth";
import {
  isGlobalExpert,
  isSuperAdmin,
  getAiStatusFilterLabel,
  getApprovalFilterLabel,
  STATUS_UPLOADED,
  STATUS_FAILED,
  STATUS_PENDING,
  STATUS_PROCESSING,
  STATUS_EXTRACTED,
  STATUS_APPROVED,
  STATUS_REJECTED,
  LABELS,
  getFrameworkTypeFilterLabel,
  FRAMEWORK_TYPE_INDUSTRY,
  FRAMEWORK_TYPE_CUSTOM,
} from "@/utils/commonUtils";
import { useExpertCategoryAccess } from "@/hooks/useExpertCategoryAccess";
import { useTableData } from "@/components/data-table/hooks/useTableData";

import FrameworkMiniCard from "@/components/custom/FrameworkMiniCard";
import PageTitle from "@/components/custom/PageTitle";
import CustomBadge from "@/components/custom/CustomBadge";

// ========== HELPER FUNCTIONS ==========
// Extract expert actions to reduce cognitive complexity of renderRowActions
const getFrameworkDocuments = (row) =>
  (row.documents || (row.fileInfo ? [row.fileInfo] : [])).filter(Boolean);

const isExtractionPending = (row, docs) =>
  docs.length > 0 &&
  (row.aiExtraction?.status === STATUS_PENDING ||
    docs.some((d) => !d.extractionStatus || d.extractionStatus === "pending"));

const createExtractAction = (row, hasAccess, handleExtractFramework) => ({
  id: `extract-${row.id}`,
  label: hasAccess ? "Extract Controls" : "No Access to Extract",
  icon: "robot",
  onClick: hasAccess ? () => handleExtractFramework(row) : undefined,
  disabled: !hasAccess,
});

const createUpdateAction = (row, hasAccess, handleUpdateFramework) => ({
  id: `update-${row.id}`,
  label: hasAccess ? "Update Framework" : "No Access to Update",
  icon: "edit",
  onClick: hasAccess ? () => handleUpdateFramework(row) : undefined,
  disabled: !hasAccess,
});

const createDeleteAction = (row, hasAccess, handleDeleteFramework) => ({
  id: `delete-${row.id}`,
  label: hasAccess ? "Delete Framework" : "No Access to Delete",
  icon: "delete",
  variant: "destructive",
  onClick: hasAccess ? () => handleDeleteFramework(row) : undefined,
  disabled: !hasAccess,
});

const buildExpertActions = (
  row,
  hasAccess,
  canDeleteApproved,
  handleUpdateFramework,
  handleDeleteFramework,
  handleExtractFramework
) => {
  const actions = [];
  const docs = getFrameworkDocuments(row);

  if (isExtractionPending(row, docs)) {
    actions.push(createExtractAction(row, hasAccess, handleExtractFramework));
  }
  if (row.approval?.status !== STATUS_APPROVED) {
    actions.push(createUpdateAction(row, hasAccess, handleUpdateFramework));
  }
  if (row.approval?.status !== STATUS_APPROVED || canDeleteApproved) {
    actions.push(createDeleteAction(row, hasAccess, handleDeleteFramework));
  }
  return actions;
};

function Framework() {
  const { user } = useAuth();
  const { hasAccessToCategory } = useExpertCategoryAccess();
  const navigate = useNavigate();

  const [uploadModalOpen, setUploadModalOpen] = useState(false);
  const [updateModalOpen, setUpdateModalOpen] = useState(false);
  const [frameworkToDelete, setFrameworkToDelete] = useState(null);
  const [frameworkToUpdate, setFrameworkToUpdate] = useState(null);

  // Use custom hook for table data management
  const { tableProps, onFilterChange, refetch } = useTableData(
    getAllFrameworks,
    {
      defaultLimit: 10,
      defaultSortBy: "createdAt",
      defaultSortOrder: "desc",
      emptyMessage: "No frameworks found",
    }
  );

  /* ---------------- HANDLERS ---------------- */
  const handleStatusFilter = (status) => {
    onFilterChange("aiStatus", status);
  };

  const handleApprovalFilter = (approval) => {
    onFilterChange("approvalStatus", approval);
  };

  const handleFrameworkTypeFilter = (frameworkType) => {
    onFilterChange("frameworkType", frameworkType);
  };

  const handleUploadSuccess = async () => {
    await new Promise((resolve) => {
      setTimeout(resolve, 100);
    });
    await refetch();
  };

  const handleUpdateFramework = (framework) => {
    setFrameworkToUpdate(framework);
    setUpdateModalOpen(true);
  };

  const handleUpdateSuccess = () => {
    refetch();
  };

  const handleDeleteFramework = (framework) => {
    setFrameworkToDelete(framework);
  };

  const handleDeleteConfirm = async () => {
    if (!frameworkToDelete) return;
    try {
      const result = await deleteFramework(frameworkToDelete.id);
      toast.success(result.message || "Framework deleted successfully");
      refetch();
      setFrameworkToDelete(null);
    } catch (error) {
      console.error("Delete error:", error);
      throw error;
    }
  };

  const handleDeleteCancel = () => {
    setFrameworkToDelete(null);
  };

  const handleDownloadFramework = async (row, targetFileId = null) => {
    const docs = getFrameworkDocuments(row);
    const doc = targetFileId
      ? docs.find((d) => d.fileId === targetFileId)
      : docs[0];
    if (!doc?.fileId) return;

    try {
      await downloadFrameworkFile(
        row.id, // frameworkId
        doc.fileId, // fileId
        doc.originalFileName
      );
    } catch (err) {
      toast.error(err.message);
      throw err;
    }
  };

  const handleExtractFramework = async (row) => {
    const docs = getFrameworkDocuments(row);
    const doc = docs.find((d) => d.extractionStatus === "pending") || docs[0];
    if (!doc?.fileId) return;

    try {
      const result = await extractFramework(row.id, doc.fileId);
      toast.success(result.message);
    } catch (error) {
      toast.error(error.message || "Failed to extract framework");
    } finally {
      refetch();
    }
  };

  /* ---------------- TABLE CONFIG ---------------- */
  const columns = [
    {
      key: "frameworkName",
      label: "Framework Name",
      sortable: false,
      render: (value, row) => (
        <FrameworkMiniCard
          name={row.frameworkName}
          description={row.frameworkVersion}
          link={`/frameworks/${row.id}`}
        />
      ),
    },
    {
      key: "frameworkType",
      label: "Framework Type",
      align: "center",
      render: (val) => <CustomBadge status={val} size="sm" />,
    },
    {
      key: "documents",
      label: "Documents",
      sortable: false,
      render: (value, row) => {
        const docs = getFrameworkDocuments(row);
        if (docs.length === 0) {
          return (
            <span className="text-xs text-muted-foreground">No documents</span>
          );
        }
        const firstDoc = docs[0];
        return (
          <div className="max-w-60">
            <FileTypeCard
              fileType={firstDoc.fileType}
              fileSize={firstDoc.fileSize}
              fileName={firstDoc.originalFileName}
              fileId={firstDoc.fileId}
              onDownload={() => handleDownloadFramework(row, firstDoc.fileId)}
              serviceType="framework"
              frameworkId={row.id}
              size="sm"
              extraCount={docs.length - 1}
            />
          </div>
        );
      },
    },
    {
      key: "aiExtraction",
      label: "AI Extraction",
      sortable: false,
      render: (value, row) => {
        const docs = getFrameworkDocuments(row);

        let status = STATUS_PENDING;

        if (docs.length > 0) {
          if (docs.every((doc) => doc.extractionStatus === STATUS_EXTRACTED)) {
            status = STATUS_EXTRACTED;
          } else if (
            docs.some((doc) => doc.extractionStatus === STATUS_FAILED)
          ) {
            status = STATUS_FAILED;
          } else if (
            docs.some((doc) => doc.extractionStatus === STATUS_PROCESSING)
          ) {
            status = STATUS_PROCESSING;
          }
        }

        return <CustomBadge status={status} size="sm" />;
      },
    },
    {
      key: "approval.status",
      label: "Approval",
      sortable: false,
      render: (value, row) => (
        <CustomBadge status={row.approval?.status} size="sm" />
      ),
    },
    {
      key: "uploadedBy",
      label: "Created By",
      sortable: false,
      render: (value) => {
        return (
          <UserMiniCard
            name={value.name}
            email={value.email}
            avatar={value.avatar}
          />
        );
      },
    },
    {
      key: "createdAt",
      label: "Created On",
      sortable: true,
      render: (value) => formatDateWithMonthNameAndTime(value, true),
    },
  ];

  const renderRowActions = (row) => {
    const hasAccess = isGlobalExpert(user.role)
      ? hasAccessToCategory(row.frameworkCategoryId)
      : true;
    const canDeleteApproved = isSuperAdmin(user.role);

    const actions = [
      {
        id: `view-${row.id}`,
        label: "View Details",
        icon: "eye",
        onClick: () => void navigate(ROUTES.frameworks.details(row.id)),
      },
      ...(isGlobalExpert(user.role) || isSuperAdmin(user.role)
        ? buildExpertActions(
            row,
            hasAccess,
            canDeleteApproved,
            handleUpdateFramework,
            handleDeleteFramework,
            handleExtractFramework
          )
        : []),
    ];

    return <TableRowActionDropdown actions={actions} />;
  };

  const getHeaderActions = () => {
    const urlParams = new URLSearchParams(globalThis.location.search);
    const statusFilter = urlParams.get("aiStatus") || "";
    const approvalFilter = urlParams.get("approvalStatus") || "";
    const frameworkType = urlParams.get("frameworkType") || "";

    return [
      {
        type: "dropdown",
        label: getAiStatusFilterLabel(statusFilter),
        triggerClassName: "w-fit",
        options: [
          { label: "All Status", onClick: () => handleStatusFilter("") },
          {
            label: LABELS[STATUS_UPLOADED],
            onClick: () => handleStatusFilter(STATUS_UPLOADED),
            separatorBefore: true,
          },
          {
            label: LABELS[STATUS_FAILED],
            onClick: () => handleStatusFilter(STATUS_FAILED),
          },
          {
            label: LABELS[STATUS_PENDING],
            onClick: () => handleStatusFilter(STATUS_PENDING),
          },
          {
            label: LABELS[STATUS_PROCESSING],
            onClick: () => handleStatusFilter(STATUS_PROCESSING),
          },
          {
            label: LABELS[STATUS_EXTRACTED],
            onClick: () => handleStatusFilter(STATUS_EXTRACTED),
          },
        ],
      },
      {
        type: "dropdown",
        label: getApprovalFilterLabel(approvalFilter),
        triggerClassName: "w-fit",
        options: [
          { label: "All Status", onClick: () => handleApprovalFilter("") },
          {
            label: LABELS[STATUS_PENDING],
            onClick: () => handleApprovalFilter(STATUS_PENDING),
            separatorBefore: true,
          },
          {
            label: LABELS[STATUS_APPROVED],
            onClick: () => handleApprovalFilter(STATUS_APPROVED),
          },
          {
            label: LABELS[STATUS_REJECTED],
            onClick: () => handleApprovalFilter(STATUS_REJECTED),
          },
        ],
      },
      {
        type: "dropdown",
        label: getFrameworkTypeFilterLabel(frameworkType),
        triggerClassName: "w-fit",
        options: [
          {
            label: "All Type",
            onClick: () => handleFrameworkTypeFilter(""),
          },
          {
            label: LABELS[FRAMEWORK_TYPE_INDUSTRY],
            onClick: () => handleFrameworkTypeFilter(FRAMEWORK_TYPE_INDUSTRY),
            separatorBefore: true,
          },
          {
            label: LABELS[FRAMEWORK_TYPE_CUSTOM],
            onClick: () => handleFrameworkTypeFilter(FRAMEWORK_TYPE_CUSTOM),
          },
        ],
      },
      isGlobalExpert(user.role) && {
        type: "button",
        label: "Add Framework",
        icon: "plus",
        onClick: () => setUploadModalOpen(true),
      },
    ];
  };

  /* ---------------- UI ---------------- */
  return (
    <div className="my-2">
      <PageTitle title="Frameworks" />
      {/* Data Table */}
      <DataTable
        entityName="Frameworks"
        columns={columns}
        {...tableProps}
        renderRowActions={renderRowActions}
        headerActions={getHeaderActions()}
        searchPlaceholder="Search framework name, code, or uploader..."
      />

      {/* Upload Framework Modal */}
      {uploadModalOpen && (
        <LazyBoundary fallback={null}>
          <UploadFrameworkModal
            isOpen={uploadModalOpen}
            onClose={() => setUploadModalOpen(false)}
            onSuccess={handleUploadSuccess}
          />
        </LazyBoundary>
      )}

      {/* Update Framework Modal */}
      {updateModalOpen && frameworkToUpdate && (
        <LazyBoundary fallback={null}>
          <UpdateFrameworkModal
            isOpen={updateModalOpen}
            onClose={() => {
              setUpdateModalOpen(false);
              setFrameworkToUpdate(null);
            }}
            onSuccess={handleUpdateSuccess}
            framework={frameworkToUpdate}
          />
        </LazyBoundary>
      )}

      {/* Delete Framework Modal */}
      {frameworkToDelete && (
        <DeleteFrameworkModal
          open={!!frameworkToDelete}
          onCancel={handleDeleteCancel}
          onConfirm={handleDeleteConfirm}
          framework={frameworkToDelete}
        />
      )}
    </div>
  );
}

export default Framework;
