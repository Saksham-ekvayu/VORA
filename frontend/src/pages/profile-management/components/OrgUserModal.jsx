/* eslint-disable react/prop-types */

import { useEffect, useState, useMemo } from "react";
import { ModalFooter, ModalHeader } from "@/components/custom/modal";
import PhoneInputField from "@/components/custom/PhoneInputField";
import { Input } from "@/components/ui/input";
import { Dialog, DialogContent } from "@/components/ui/dialog";

import SelectDropdown from "@/components/custom/SelectDropdown";
import { useAuth } from "@/context/authContext/useAuth";
import { cn } from "@/lib/utils";
import { Label } from "@/components/ui/label";
import { useModalState } from "@/hooks/useModalState";
import { useErrorHandler } from "@/hooks/useErrorHandler";
import { validateOrgUserForm } from "@/utils/formValidation";
import { getAllOrganizations } from "@/services/organizationService";
import {
  isSuperAdmin,
  ROLE_ORG_ADMIN,
  ROLE_ORG_AUDITOR,
  ROLE_ORG_EXPERT,
  ROLE_ORG_IT_ADMIN,
  ROLE_ORG_FRAMEWORK_SPECIALIST,
  LABELS,
} from "@/utils/commonUtils";

/**
 * OrgUserModal Component - Unified modal for organization user creation and updates.
 * Handles both Create and Update/Edit modes seamlessly across Super Admin and Org Admin contexts.
 *
 * @param {boolean} open - Dialog open state
 * @param {Function} onOpenChange - Dialog open state change handler
 * @param {string} mode - 'create' | 'update' | 'edit'
 * @param {Object} user - User/Organization data
 * @param {Object} organization - Alias for user/organization data (for backwards compatibility)
 * @param {Function} onSave - Save handler for create/update
 */
export default function OrgUserModal({
  open,
  onOpenChange,
  mode = "create",
  user = null,
  organization = null,
  onSave,
}) {
  const { user: authUser } = useAuth();
  const { handleError, handleValidationError } = useErrorHandler();
  const isEdit = mode === "edit" || mode === "update";
  const modalState = useModalState(mode);

  const targetUser = user || organization;

  const roleOptions = useMemo(() => {
    if (isSuperAdmin(authUser?.role)) {
      return [
        { value: ROLE_ORG_ADMIN, label: LABELS[ROLE_ORG_ADMIN] },
        { value: ROLE_ORG_AUDITOR, label: LABELS[ROLE_ORG_AUDITOR] },
        { value: ROLE_ORG_EXPERT, label: LABELS[ROLE_ORG_EXPERT] },
        { value: ROLE_ORG_IT_ADMIN, label: LABELS[ROLE_ORG_IT_ADMIN] },
        {
          value: ROLE_ORG_FRAMEWORK_SPECIALIST,
          label: LABELS[ROLE_ORG_FRAMEWORK_SPECIALIST],
        },
      ];
    }
    // Org Admin can manage tenant-level operational roles.
    return [
      { value: ROLE_ORG_AUDITOR, label: LABELS[ROLE_ORG_AUDITOR] },
      { value: ROLE_ORG_EXPERT, label: LABELS[ROLE_ORG_EXPERT] },
      { value: ROLE_ORG_IT_ADMIN, label: LABELS[ROLE_ORG_IT_ADMIN] },
      {
        value: ROLE_ORG_FRAMEWORK_SPECIALIST,
        label: LABELS[ROLE_ORG_FRAMEWORK_SPECIALIST],
      },
    ];
  }, [authUser]);

  const [formData, setFormData] = useState({
    tenantId: "",
    name: "",
    email: "",
    phone: "",
    secondaryPhone: "",
    role: isSuperAdmin(authUser?.role) ? ROLE_ORG_ADMIN : ROLE_ORG_AUDITOR,
    designation: "",
  });
  const [organizations, setOrganizations] = useState([]);
  const [organizationsLoading, setOrganizationsLoading] = useState(false);

  const tenantScopedRoles = useMemo(
    () => new Set(roleOptions.map((option) => option.value)),
    [roleOptions]
  );
  const needsOrganizationSelection =
    isSuperAdmin(authUser?.role) &&
    !isEdit &&
    tenantScopedRoles.has(formData.role) &&
    !targetUser?.tenantId &&
    !targetUser?.organizationId &&
    !targetUser?.id &&
    !authUser?.tenantId;

  useEffect(() => {
    if (!open || !needsOrganizationSelection) return;

    let active = true;
    setOrganizationsLoading(true);
    getAllOrganizations({ page: 1, limit: 100, isActive: "true" })
      .then((response) => {
        if (active) setOrganizations(response?.data || []);
      })
      .catch((error) => {
        if (active) handleError(error, "Could not load organizations");
      })
      .finally(() => {
        if (active) setOrganizationsLoading(false);
      });

    return () => {
      active = false;
    };
  }, [open, needsOrganizationSelection, handleError]);

  useEffect(() => {
    if (targetUser && isEdit) {
      let phone = targetUser.phone || "";
      if (phone && !phone.startsWith("+")) phone = `+${phone}`;

      let secondaryPhone = targetUser.secondaryPhone || "";
      if (secondaryPhone && !secondaryPhone.startsWith("+"))
        secondaryPhone = `+${secondaryPhone}`;

      setFormData({
        tenantId:
          targetUser.tenantId ||
          targetUser.organizationId ||
          targetUser.id ||
          "",
        name: targetUser.name || "",
        email: targetUser.email || "",
        phone,
        secondaryPhone,
        role:
          targetUser.role ||
          (isSuperAdmin(authUser?.role) ? ROLE_ORG_ADMIN : ROLE_ORG_AUDITOR),
        designation: targetUser.designation || "",
      });
    } else if (!isEdit) {
      const tenantId =
        targetUser?.tenantId || targetUser?.id || authUser?.tenantId || "";
      setFormData({
        tenantId,
        name: "",
        email: "",
        phone: "",
        secondaryPhone: "",
        role: isSuperAdmin(authUser?.role) ? ROLE_ORG_ADMIN : ROLE_ORG_AUDITOR,
        designation: "",
      });
    }
  }, [targetUser, mode, isEdit, authUser]);

  const handleChange = (field, value) => {
    setFormData((prev) => ({ ...prev, [field]: value }));
    modalState.setErrors((prev) => ({ ...prev, [field]: null }));
  };

  const validateForm = () => {
    const newErrors = validateOrgUserForm(formData, {
      isSuperAdminUser: isSuperAdmin(authUser?.role),
      isEdit,
    });

    if (!handleValidationError(newErrors)) {
      modalState.setErrors(newErrors);
      return false;
    }

    modalState.setErrors(newErrors);
    return true;
  };

  const handleSubmit = async (e) => {
    e.preventDefault();

    if (!validateForm()) return;

    modalState.setLoading(true);
    try {
      const payload = {
        name: formData.name.trim(),
        email: formData.email.trim(),
        phone: formData.phone ? formData.phone.replace(/^\+/, "") : null,
        secondaryPhone: formData.secondaryPhone
          ? formData.secondaryPhone.replace(/^\+/, "")
          : null,
        role: formData.role,
        designation: formData.designation ? formData.designation.trim() : null,
      };

      if (formData.tenantId) {
        payload.tenantId = formData.tenantId;
      }

      await onSave(payload);
      onOpenChange(false);
    } catch (error) {
      handleError(error, "Error saving organization user");
    } finally {
      modalState.setLoading(false);
    }
  };

  const getTitle = () => {
    return isEdit ? "Update Organization User" : "Create Organization User";
  };

  const getIcon = () => {
    return isEdit ? "edit" : "plus";
  };

  const getRoleDisplay = () => {
    return LABELS[formData.role] || "Select a role";
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-137.5">
        <ModalHeader
          icon={getIcon()}
          title={getTitle()}
          description={
            isEdit
              ? "Update the organization user information in the form below"
              : "Fill in the form below to create a new organization user"
          }
        />
        <form onSubmit={handleSubmit}>
          <div className="p-2 overflow-y-auto max-h-[75vh] px-4">
            <div className="grid grid-cols-1 gap-4 py-2">
              {/* Name Field */}
              <div className="space-y-1.5">
                <Label htmlFor="org-user-name">
                  Full Name <span className="required">*</span>
                </Label>
                <Input
                  id="org-user-name"
                  type="text"
                  leftIcon="user"
                  className={
                    modalState.errors.name &&
                    "border-red-500 focus-visible:ring-red-500/20"
                  }
                  value={formData.name}
                  onChange={(e) => handleChange("name", e.target.value)}
                  placeholder="Enter full name"
                  required
                />
              </div>

              {/* Email Field */}
              <div className="space-y-1.5">
                <Label htmlFor="org-user-email">
                  Email <span className="required">*</span>
                </Label>
                <Input
                  id="org-user-email"
                  type="email"
                  leftIcon="mail"
                  className={cn(
                    modalState.errors.email &&
                      "border-red-500 focus-visible:ring-red-500/20",
                    isEdit && "bg-muted/50 opacity-60 cursor-not-allowed"
                  )}
                  value={formData.email}
                  onChange={(e) => handleChange("email", e.target.value)}
                  placeholder="Enter email"
                  disabled={isEdit}
                />
              </div>

              {/* Phone Field */}
              <div className="space-y-1.5">
                <Label htmlFor="org-user-phone">Phone Number</Label>
                <PhoneInputField
                  id="org-user-phone"
                  value={formData.phone}
                  onChange={(val) => handleChange("phone", val)}
                />
                {modalState.errors.phone && (
                  <p className="text-xs text-red-500 font-medium">
                    {modalState.errors.phone}
                  </p>
                )}
              </div>

              {/* Secondary Phone Field */}
              <div className="space-y-1.5">
                <Label htmlFor="org-user-secondary-phone">
                  Secondary Phone Number (Optional)
                </Label>
                <PhoneInputField
                  id="org-user-secondary-phone"
                  value={formData.secondaryPhone}
                  onChange={(val) => handleChange("secondaryPhone", val)}
                />
                {modalState.errors.secondaryPhone && (
                  <p className="text-xs text-red-500 font-medium">
                    {modalState.errors.secondaryPhone}
                  </p>
                )}
              </div>

              {/* Role Dropdown */}
              <div className="space-y-1.5 flex flex-col">
                <Label htmlFor="org-user-role">
                  Role <span className="required">*</span>
                </Label>
                <SelectDropdown
                  value={getRoleDisplay()}
                  options={roleOptions}
                  onChange={(val) => handleChange("role", val)}
                  matchTriggerWidth={true}
                  align="start"
                  className={cn(
                    "w-full justify-between font-normal bg-background border-input text-foreground hover:bg-accent hover:text-accent-foreground h-9 px-3",
                    modalState.errors.role &&
                      "border-red-500 focus:ring-red-500/20"
                  )}
                  placeholder="Select a role"
                />
                {modalState.errors.role && (
                  <span className="text-xs text-red-500">
                    {modalState.errors.role}
                  </span>
                )}
              </div>

              {needsOrganizationSelection && (
                <div className="space-y-1.5 flex flex-col">
                  <Label htmlFor="org-user-tenant">
                    Organization <span className="required">*</span>
                  </Label>
                  <SelectDropdown
                    value={
                      organizations.find(
                        (item) =>
                          String(item.tenantId) === String(formData.tenantId)
                      )?.name || ""
                    }
                    options={organizations.map((item) => ({
                      value: item.tenantId,
                      label: item.name,
                    }))}
                    onChange={(value) => handleChange("tenantId", value)}
                    disabled={organizationsLoading}
                    matchTriggerWidth
                    align="start"
                    className={cn(
                      "w-full justify-between font-normal bg-background border-input text-foreground hover:bg-accent hover:text-accent-foreground h-9 px-3",
                      modalState.errors.tenantId &&
                        "border-red-500 focus:ring-red-500/20"
                    )}
                    placeholder={
                      organizationsLoading
                        ? "Loading organizations..."
                        : "Select an organization"
                    }
                    emptyMessage="No active organizations found"
                  />
                  {modalState.errors.tenantId && (
                    <span className="text-xs text-red-500">
                      {modalState.errors.tenantId}
                    </span>
                  )}
                </div>
              )}

              {/* Designation Field */}
              <div className="space-y-1.5">
                <Label htmlFor="org-user-designation">
                  Designation / Custom Role (Optional)
                </Label>
                <Input
                  id="org-user-designation"
                  type="text"
                  leftIcon="tag"
                  className={
                    modalState.errors.designation &&
                    "border-red-500 focus-visible:ring-red-500/20"
                  }
                  value={formData.designation}
                  onChange={(e) => handleChange("designation", e.target.value)}
                  placeholder="E.g., Senior Auditor, Compliance Lead"
                />
                {modalState.errors.designation && (
                  <span className="text-xs text-red-500">
                    {modalState.errors.designation}
                  </span>
                )}
              </div>
            </div>
          </div>

          <ModalFooter
            onCancel={() => onOpenChange(false)}
            isSaving={modalState.loading}
            actionLabel={isEdit ? "Save Changes" : "Create User"}
          />
        </form>
      </DialogContent>
    </Dialog>
  );
}
