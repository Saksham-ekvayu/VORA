/* eslint-disable react/prop-types */

import { lazy, useState } from "react";

import { toast } from "sonner";
import LazyBoundary from "@/components/custom/LazyBoundary";
import { ConfirmDeleteModal } from "@/components/custom/modal";

const CategoryModal = lazy(() => import("./components/CategoryModal"));
import TableRowActionDropdown from "@/components/custom/TableRowActionDropdown";
import { useTableData } from "@/components/data-table/hooks/useTableData";
import DataTable from "@/components/data-table/DataTable";
import CustomBadge from "@/components/custom/CustomBadge";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import {
  createActiveStatusFilterAction,
  LABELS,
  STATUS_ACTIVE,
  STATUS_INACTIVE,
} from "@/utils/commonUtils";
import FrameworkMiniCard from "@/components/custom/FrameworkMiniCard";
import UserMiniCard from "@/components/custom/UserMiniCard";
import PageTitle from "@/components/custom/PageTitle";
import {
  createFrameworkCategory,
  deleteFrameworkCategory,
  getAdminFrameworkCategory,
  toggleFrameworkCategoryStatus,
  updateFrameworkCategory,
} from "@/services/frameworkCategoryService";

function Category() {
  const [modalState, setModalState] = useState({
    isOpen: false,
    mode: "create",
    category: null,
  });

  const [deleteModalState, setDeleteModalState] = useState({
    isOpen: false,
    category: null,
  });

  // Use custom hook for table data management
  const { tableProps, onFilterChange, refetch } = useTableData(
    getAdminFrameworkCategory,
    {
      defaultLimit: 10,
      defaultSortBy: "createdAt",
      defaultSortOrder: "desc",
      emptyMessage: "No framework categories found",
    }
  );

  /* ---------------- HANDLERS ---------------- */
  const handleStatusFilter = (status) => {
    onFilterChange("isActive", status);
  };

  /* ---------------- CRUD ---------------- */
  const handleSaveCategory = async (data) => {
    try {
      if (modalState.mode === "create") {
        const response = await createFrameworkCategory(data);
        toast.success(response.message || "Category created successfully");
      } else {
        const categoryId = modalState.category?._id || modalState.category?.id;
        const response = await updateFrameworkCategory(categoryId, data);
        toast.success(response.message || "Category updated successfully");
      }
      setModalState({ isOpen: false, mode: "create", category: null });
      refetch();
    } catch (e) {
      console.error("Save category error:", e);
      throw e;
    }
  };

  const handleEditCategory = (category) => {
    setModalState({ isOpen: true, mode: "edit", category: category });
  };

  const handleToggleStatus = async (row) => {
    try {
      const categoryId = row?._id || row?.id;

      if (!categoryId) {
        toast.error("Category ID not found. Cannot toggle status.");
        return;
      }

      const response = await toggleFrameworkCategoryStatus(categoryId);
      toast.success(response.message || "Category status updated successfully");
      refetch();
    } catch (e) {
      toast.error(e.message || "Failed to update category status");
      console.error("Toggle category status error:", e);
    }
  };

  const handleDeleteInitiate = (category) => {
    setDeleteModalState({ isOpen: true, category: category });
  };

  const handleDeleteCategory = async () => {
    try {
      const categoryId =
        deleteModalState.category?._id || deleteModalState.category?.id;

      if (!categoryId) {
        toast.error("Category ID not found. Cannot delete category.");
        console.error("Category object:", deleteModalState.category);
        return;
      }

      const response = await deleteFrameworkCategory(categoryId);
      toast.success(response.message || "Category deleted successfully");
      setDeleteModalState({ isOpen: false, category: null });
      refetch();
    } catch (e) {
      toast.error(e.message || "Failed to delete category");
      console.error("Delete category error:", e);
    }
  };

  const renderRowActions = (row) => {
    const actions = [
      {
        id: `edit-${row._id || row.id}`,
        label: "Edit Category",
        icon: "edit",
        onClick: () => handleEditCategory(row),
      },
      {
        id: `toggle-${row._id || row.id}`,
        label: row.isActive ? "Deactivate" : "Activate",
        icon: "power",
        onClick: () => handleToggleStatus(row),
      },
      {
        id: `delete-${row._id || row.id}`,
        label: "Delete Category",
        icon: "delete",
        variant: "destructive",
        onClick: () => handleDeleteInitiate(row),
      },
    ];

    return <TableRowActionDropdown actions={actions} />;
  };

  const columns = [
    {
      key: "code",
      label: "Code",
      sortable: true,
      render: (value, row) => (
        <FrameworkMiniCard
          name={row.frameworkCategoryName}
          description={row.code}
        />
      ),
    },
    {
      key: "description",
      label: "Description",
      sortable: false,
      render: (value) => (
        <span className="block w-96 max-w-full text-xs line-clamp-2 whitespace-normal wrap-break-word">
          {value || "No description provided"}
        </span>
      ),
    },
    {
      key: "isActive",
      label: "Status",
      sortable: true,
      render: (value) => (
        <CustomBadge size="sm" isActive={value} className="w-fit" />
      ),
    },
    {
      key: "createdBy",
      label: "Created By",
      sortable: false,
      render: (value) => (
        <UserMiniCard
          name={value.name}
          email={value.email}
          avatar={value.avatar}
        />
      ),
    },
    {
      key: "createdAt",
      label: "Created At",
      sortable: true,
      render: (value) => formatDateWithMonthNameAndTime(value, true),
    },
  ];

  const getHeaderActions = () => {
    const urlParams = new URLSearchParams(globalThis.location.search);
    const statusFilter = urlParams.get("isActive") || "";

    return [
      createActiveStatusFilterAction(statusFilter, handleStatusFilter),
      {
        type: "button",
        label: "Add Category",
        icon: "plus",
        onClick: () =>
          setModalState({ isOpen: true, mode: "create", category: null }),
      },
    ].filter(Boolean);
  };

  /* ---------------- UI ---------------- */
  return (
    <div className="my-2">
      <PageTitle title="Framework Categories" />
      <DataTable
        entityName="Framework Categories"
        columns={columns}
        {...tableProps}
        headerActions={getHeaderActions()}
        renderRowActions={renderRowActions}
        searchPlaceholder="Search categories by name or code..."
      />

      {modalState.isOpen && (
        <LazyBoundary fallback={null}>
          <CategoryModal
            mode={modalState.mode}
            category={modalState.category}
            onSave={handleSaveCategory}
            onClose={() =>
              setModalState({ isOpen: false, mode: "create", category: null })
            }
          />
        </LazyBoundary>
      )}

      {deleteModalState.isOpen && deleteModalState.category && (
        <ConfirmDeleteModal
          open={deleteModalState.isOpen}
          onCancel={() =>
            setDeleteModalState({ isOpen: false, category: null })
          }
          onConfirm={handleDeleteCategory}
          title="Delete Framework Category"
          description="Confirm deletion of framework category. This action cannot be undone."
          bodyText="Are you sure you want to delete this framework category? This action cannot be undone."
          entityIcon="analytics"
          entityName={deleteModalState.category.frameworkCategoryName}
          entitySubtitle={`Code: ${deleteModalState.category.code}`}
          badges={[
            {
              text: deleteModalState.category.isActive
                ? LABELS[STATUS_ACTIVE]
                : LABELS[STATUS_INACTIVE],
              className: deleteModalState.category.isActive
                ? "bg-green-100 text-green-800 dark:bg-green-900/30 dark:text-green-400"
                : "bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400",
            },
          ]}
        >
          {deleteModalState.category.description && (
            <p className="text-xs text-muted-foreground mt-1 leading-relaxed">
              {deleteModalState.category.description}
            </p>
          )}
        </ConfirmDeleteModal>
      )}
    </div>
  );
}

export default Category;
