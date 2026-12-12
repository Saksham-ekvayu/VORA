/* eslint-disable react/prop-types */

import { lazy, useState } from "react";

import { toast } from "sonner";
import DataTable from "@/components/data-table/DataTable";
import LazyBoundary from "@/components/custom/LazyBoundary";

const OrganizationManageModal = lazy(
  () => import("./components/OrganizationManageModal")
);
import { ConfirmDeleteModal } from "@/components/custom/modal";
import PhoneDisplay from "@/components/custom/PhoneDisplay";
import {
  getAllOrganizations,
  createOrganization,
  updateOrganization,
  toggleOrganizationStatus,
  deleteOrganization,
} from "@/services/organizationService";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import {
  createActiveStatusFilterAction,
  isSuperAdmin,
  LABELS,
  STATUS_ACTIVE,
  STATUS_INACTIVE,
} from "@/utils/commonUtils";
import CustomBadge from "@/components/custom/CustomBadge";
import UserMiniCard from "@/components/custom/UserMiniCard";
import TableRowActionDropdown from "@/components/custom/TableRowActionDropdown";
import { useAuth } from "@/context/authContext/useAuth";
import { useTableData } from "@/components/data-table/hooks/useTableData";
import { useNavigate } from "react-router-dom";
import { ROUTES } from "@/routes/constants/route.constant";
import PageTitle from "@/components/custom/PageTitle";

export default function Organizations() {
  const { user } = useAuth();
  const navigate = useNavigate();

  const [organizationModalState, setOrganizationModalState] = useState({
    isOpen: false,
    mode: "create",
    organization: null,
  });

  const [deleteModalState, setDeleteModalState] = useState({
    isOpen: false,
    organization: null,
  });

  // Use custom hook for table data management
  const { tableProps, onFilterChange, refetch } = useTableData(
    getAllOrganizations,
    {
      defaultLimit: 10,
      defaultSortBy: "createdAt",
      defaultSortOrder: "desc",
      emptyMessage: "No organizations found",
    }
  );

  /* ---------------- HANDLERS ---------------- */
  const handleStatusFilter = (status) => {
    onFilterChange("isActive", status);
  };

  /* ---------------- CRUD ---------------- */
  const handleSaveOrganization = async (data) => {
    try {
      if (organizationModalState.mode === "create") {
        const response = await createOrganization(data);
        if (!response?.success) {
          throw new Error(response?.message || "Failed to create organization");
        }
        toast.success(response.message || "Organization created successfully");
      } else {
        const organizationId =
          organizationModalState.organization?.id ||
          organizationModalState.organization?._id;
        const response = await updateOrganization(organizationId, data);
        if (!response?.success) {
          throw new Error(response?.message || "Failed to update organization");
        }
        toast.success(response.message || "Organization updated successfully");
      }
      setOrganizationModalState({
        isOpen: false,
        mode: "create",
        organization: null,
      });
      refetch();
    } catch (e) {
      console.error("Save organization error:", e);
      throw e;
    }
  };

  const handleDeleteOrganization = async () => {
    try {
      const organizationId =
        deleteModalState.organization?.id || deleteModalState.organization?._id;

      if (!organizationId) {
        toast.error("Organization ID not found. Cannot delete organization.");
        return;
      }

      const response = await deleteOrganization(organizationId);
      if (!response?.success) {
        throw new Error(response?.message || "Failed to delete organization");
      }
      toast.success("Organization deleted successfully");
      setDeleteModalState({ isOpen: false, organization: null });
      refetch();
    } catch (e) {
      console.error("Delete organization error:", e);
      throw e;
    }
  };

  const handleToggleStatus = async (row) => {
    try {
      const organizationId = row?.id || row?._id;

      if (!organizationId) {
        toast.error("Organization ID not found. Cannot toggle status.");
        return;
      }

      const response = await toggleOrganizationStatus(organizationId);
      toast.success(
        response.message || "Organization status updated successfully"
      );
      refetch();
    } catch (e) {
      toast.error(e.message || "Failed to toggle organization status");
      console.error("Toggle status error:", e);
      throw e;
    }
  };

  /* ---------------- TABLE CONFIG ---------------- */
  const columns = [
    {
      key: "name",
      label: "Organization",
      sortable: true,
      render: (value, row) => (
        <UserMiniCard
          name={value}
          email={row.email}
          avatar={row.avatar}
          link={`/organizations/${row.id}`}
        />
      ),
    },
    {
      key: "phone",
      label: "Phone",
      sortable: false,
      render: (value) => <PhoneDisplay value={value} />,
    },
    {
      key: "isActive",
      label: "Status",
      sortable: false,
      render: (v) => <CustomBadge isActive={v} />,
    },
    {
      key: "createdBy",
      label: "Created By",
      sortable: false,
      render: (value, row) => {
        return (
          <div className="max-w-60">
            <UserMiniCard
              name={row.createdBy.user.name}
              email={row.createdBy.user.email}
              avatar={row.createdBy.user.avatar}
            />
          </div>
        );
      },
    },
    {
      key: "createdAt",
      label: "Created On",
      sortable: true,
      render: (value) => formatDateWithMonthNameAndTime(value, true),
    },
    {
      key: "updatedAt",
      label: "Updated On",
      sortable: true,
      render: (value) => formatDateWithMonthNameAndTime(value, true),
    },
  ];

  const renderRowActions = (row) => {
    const actions = [
      {
        id: `view-${row.id || row._id}`,
        label: "View",
        icon: "eye",
        onClick: () => {
          void navigate(ROUTES.organizations.details(row.id));
        },
      },
      {
        id: `edit-${row.id || row._id}`,
        label: "Update",
        icon: "edit",
        disabled: !row.isActive,
        onClick: () => {
          setOrganizationModalState({
            isOpen: true,
            mode: "update",
            organization: row,
          });
        },
      },
      {
        id: `toggle-${row.id || row._id}`,
        label: row.isActive ? "Deactivate" : "Activate",
        icon: "power",
        onClick: () => handleToggleStatus(row),
      },
      {
        id: `delete-${row.id || row._id}`,
        label: "Delete",
        icon: "delete",
        variant: "destructive",
        onClick: () => setDeleteModalState({ isOpen: true, organization: row }),
      },
    ];

    return <TableRowActionDropdown actions={actions} />;
  };

  const getHeaderActions = () => {
    const urlParams = new URLSearchParams(globalThis.location.search);
    const statusFilter = urlParams.get("isActive") || "";

    return [
      createActiveStatusFilterAction(statusFilter, handleStatusFilter),
      isSuperAdmin(user?.role) && {
        type: "button",
        label: "Create Organization",
        icon: "plus",
        onClick: () =>
          setOrganizationModalState({
            isOpen: true,
            mode: "create",
            organization: null,
          }),
      },
    ].filter(Boolean);
  };

  return (
    <div className="my-2">
      <PageTitle title="Organizations" />
      {/* Data Table */}
      <DataTable
        entityName="Organizations"
        columns={columns}
        {...tableProps}
        renderRowActions={renderRowActions}
        headerActions={getHeaderActions()}
        searchPlaceholder="Search organizations by name, email, phone..."
      />

      {/* Organization Create/Edit Modal */}
      {organizationModalState.isOpen && (
        <LazyBoundary fallback={null}>
          <OrganizationManageModal
            open={organizationModalState.isOpen}
            onOpenChange={(open) => {
              if (!open) {
                setOrganizationModalState({
                  isOpen: false,
                  mode: "create",
                  organization: null,
                });
              }
            }}
            mode={organizationModalState.mode}
            organization={organizationModalState.organization}
            onSave={handleSaveOrganization}
          />
        </LazyBoundary>
      )}

      {/* Delete Organization Modal */}
      {deleteModalState.isOpen && deleteModalState.organization && (
        <ConfirmDeleteModal
          open={deleteModalState.isOpen}
          onCancel={() =>
            setDeleteModalState({ isOpen: false, organization: null })
          }
          onConfirm={handleDeleteOrganization}
          title="Delete Organization"
          description="Are you sure you want to delete this organization organization? This action cannot be undone."
          bodyText="Deleting this organization will permanently remove all associated tenant data:"
          warningText="All users, framework assignments, and deployment frameworks will be permanently deleted. This action cannot be undone."
          warningVariant="destructive"
          entityIcon="building"
          entityName={deleteModalState.organization.name}
          entitySubtitle={deleteModalState.organization.email}
          badges={[
            {
              text: deleteModalState.organization.tenantId,
              className: "bg-blue-100 text-blue-800",
            },
            {
              text: deleteModalState.organization.isActive
                ? LABELS[STATUS_ACTIVE]
                : LABELS[STATUS_INACTIVE],
              className: deleteModalState.organization.isActive
                ? "bg-green-100 text-green-800"
                : "bg-red-100 text-red-800",
            },
          ]}
        />
      )}
    </div>
  );
}
