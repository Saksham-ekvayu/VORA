/* eslint-disable react/prop-types */

import { useState, useEffect } from "react";
import { useModalState } from "@/hooks/useModalState";
import Icon from "@/components/custom/icon/Icon";
import { ModalFooter, ModalHeader } from "@/components/custom/modal";
import { useExpertCategoryAccess } from "@/hooks/useExpertCategoryAccess";
import FileTypeCard from "@/components/custom/FileTypeCard";
import { updateFramework } from "@/services/frameworkService";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { useErrorHandler } from "@/hooks/useErrorHandler";
import SelectDropdown from "@/components/custom/SelectDropdown";
import { FRAMEWORK_TYPE_OPTIONS } from "@/utils/commonUtils";
import {
  generateFrameworkVersionPrefix,
  validateFrameworkFile,
  validateFrameworkVersion,
  validateRequiredValue,
} from "@/utils/formValidation";
import CategoryAccessCheck from "./custom/CategoryAccessCheck";

// Generate year options: current year down to 1950
const CURRENT_YEAR = new Date().getFullYear();
const YEAR_OPTIONS = Array.from(
  { length: CURRENT_YEAR - 1950 + 1 },
  (_, i) => CURRENT_YEAR - i
).map((year) => ({ label: String(year), value: String(year) }));

/**
 * Update Framework Modal Component
 * Allows experts to update existing frameworks: manage documents (add/remove) and framework details.
 */
export default function UpdateFrameworkModal({
  isOpen,
  onClose,
  onSuccess,
  framework,
}) {
  const { loading: saving, setLoading: setSaving } = useModalState();
  const { handleError, handleSuccess } = useErrorHandler();
  const { accessibleCategories, loading: loadingCategories } =
    useExpertCategoryAccess();

  // Form state
  const [formData, setFormData] = useState({
    frameworkCategoryId: "",
    frameworkName: "",
    frameworkCode: "",
    frameworkVersion: "",
    frameworkType: "",
    files: [], // New files to add
  });

  const [deleteFileIds, setDeleteFileIds] = useState([]);
  const [errors, setErrors] = useState({});

  // Initialize form data when framework prop changes
  useEffect(() => {
    if (framework && isOpen) {
      const matchingCategory = accessibleCategories.find(
        (cat) =>
          cat.code === framework.frameworkCode ||
          cat.id === framework.frameworkCategoryId ||
          cat._id === framework.frameworkCategoryId
      );

      const code =
        framework.frameworkCode ||
        matchingCategory?.code ||
        framework.frameworkCategory?.code ||
        "";

      setFormData({
        frameworkCategoryId:
          matchingCategory?.id ||
          matchingCategory?._id ||
          framework.frameworkCategory?.id ||
          framework.frameworkCategoryId ||
          "",
        frameworkName:
          framework.frameworkName ||
          matchingCategory?.frameworkCategoryName ||
          "",
        frameworkCode: code,
        frameworkVersion: framework.frameworkVersion || "",
        frameworkType: framework.frameworkType || "industry",
        files: [],
      });
      setDeleteFileIds([]);
    }
  }, [framework, isOpen, accessibleCategories]);

  // Transform accessible categories to dropdown format
  const approvedCategories = accessibleCategories.map((cat) => ({
    value: cat.id || cat._id,
    label: `${cat.frameworkCategoryName} (${cat.code?.toUpperCase()})`,
    code: cat.code,
    name: cat.frameworkCategoryName,
  }));

  const getSelectedCategoryLabel = () => {
    if (formData.frameworkCategoryId && approvedCategories.length > 0) {
      const selectedCategory = approvedCategories.find(
        (cat) => cat.value === formData.frameworkCategoryId
      );
      if (selectedCategory) return selectedCategory.label;
    }
    if (formData.frameworkName && formData.frameworkCode) {
      return `${formData.frameworkName} (${formData.frameworkCode.toUpperCase()})`;
    }
    return formData.frameworkName || "Framework category";
  };

  const handleChange = (field, value) => {
    setFormData((prev) => ({ ...prev, [field]: value }));
    if (errors[field]) {
      setErrors((prev) => ({ ...prev, [field]: "" }));
    }
  };

  const handleVersionYearChange = (year) => {
    const prefix = generateFrameworkVersionPrefix(formData.frameworkCode);
    const version = prefix ? `${prefix}${year}` : year;
    setFormData((prev) => ({ ...prev, frameworkVersion: version }));
    if (errors.frameworkVersion) {
      setErrors((prev) => ({ ...prev, frameworkVersion: "" }));
    }
  };

  const getSelectedYear = () => {
    if (!formData.frameworkVersion) return "";
    const prefix = generateFrameworkVersionPrefix(formData.frameworkCode);
    return prefix
      ? formData.frameworkVersion.replace(prefix, "")
      : formData.frameworkVersion;
  };

  // Handle new files selection
  const handleFileChange = (e) => {
    const selectedFiles = Array.from(e.target.files);
    if (!selectedFiles.length) return;

    const validFiles = [];
    selectedFiles.forEach((file) => {
      const isDuplicate = formData.files.some(
        (f) => f.name === file.name && f.size === file.size
      );
      if (isDuplicate) {
        handleError(
          new Error("Document already added"),
          `${file.name} is already added`
        );
        return;
      }
      if (validateFrameworkFile(file, handleError)) {
        validFiles.push(file);
      }
    });

    if (validFiles.length > 0) {
      setFormData((prev) => ({
        ...prev,
        files: [...prev.files, ...validFiles],
      }));
      if (errors.files) {
        setErrors((prev) => ({ ...prev, files: "" }));
      }
    }
    e.target.value = "";
  };

  // Handle removing a newly selected file
  const handleNewFileRemove = (indexToRemove) => {
    setFormData((prev) => {
      const newFiles = [...prev.files];
      newFiles.splice(indexToRemove, 1);
      return { ...prev, files: newFiles };
    });
  };

  // Toggle marking an existing document for deletion
  const toggleDeleteExistingDocument = (fileId) => {
    setDeleteFileIds((prev) =>
      prev.includes(fileId)
        ? prev.filter((id) => id !== fileId)
        : [...prev, fileId]
    );
  };

  // Validate form
  const validateForm = () => {
    const newErrors = {};

    newErrors.frameworkCategoryId = validateRequiredValue(
      formData.frameworkCategoryId,
      "Framework category"
    );
    newErrors.frameworkType = validateRequiredValue(
      formData.frameworkType,
      "Framework type"
    );

    const versionValidation = validateFrameworkVersion(
      formData.frameworkVersion,
      formData.frameworkCode
    );
    if (!versionValidation.isValid) {
      newErrors.frameworkVersion = versionValidation.message;
    }

    // Ensure at least one document remains (existing non-deleted + new)
    const existingDocs = framework?.documents || [];
    const remainingCount =
      existingDocs.length - deleteFileIds.length + formData.files.length;
    if (
      validateRequiredValue(
        remainingCount > 0 ? remainingCount : "",
        "Framework document"
      )
    ) {
      newErrors.files = "A framework must contain at least one document";
    }

    Object.keys(newErrors).forEach((field) => {
      if (!newErrors[field]) delete newErrors[field];
    });

    if (Object.keys(newErrors).length > 0) {
      const firstError = Object.values(newErrors)[0];
      handleError(new Error(firstError), firstError);
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  // Handle modal close
  const handleClose = () => {
    setFormData({
      frameworkCategoryId: "",
      frameworkName: "",
      frameworkCode: "",
      frameworkVersion: "",
      frameworkType: "",
      files: [],
    });
    setDeleteFileIds([]);
    setErrors({});
    onClose();
  };

  // Handle form submission
  const handleSubmit = async (e) => {
    e.preventDefault();

    if (!validateForm()) {
      return;
    }

    try {
      setSaving(true);

      const updateFormData = new FormData();

      // Append new files under key "files"
      formData.files.forEach((file) => {
        updateFormData.append("files", file);
      });

      const metadata = {
        frameworkCode: formData.frameworkCode,
        frameworkCategoryId: formData.frameworkCategoryId,
        frameworkName: formData.frameworkName,
        frameworkVersion: formData.frameworkVersion,
        frameworkType: formData.frameworkType,
        deleteFileIds: deleteFileIds,
      };

      updateFormData.append("metadata", JSON.stringify(metadata));

      const result = await updateFramework(framework.id, updateFormData);

      handleSuccess(result.message);
      onSuccess?.(result.data);
      handleClose();
    } catch (error) {
      console.error("Error updating framework:", error);
      handleError(error, "Failed to update framework");
    } finally {
      setSaving(false);
    }
  };

  const existingDocuments = framework?.documents || [];

  return (
    <Dialog open={isOpen} onOpenChange={handleClose}>
      <DialogContent className="lg:max-w-160">
        <ModalHeader
          icon="edit"
          title="Update Framework"
          description="Manage framework documents and update framework details"
        />

        <div className="p-3 overflow-y-auto max-h-[calc(90vh-160px)]">
          <CategoryAccessCheck
            loading={loadingCategories}
            approvedCategories={approvedCategories}
          />
          {!loadingCategories && (
            <form onSubmit={handleSubmit} className="flex flex-col gap-4">
              {/* Framework Category */}
              <div className="space-y-1.5">
                <Label htmlFor="framework-category">
                  Framework Category <span className="required">*</span>
                </Label>
                <Input
                  id="framework-category"
                  type="text"
                  leftIcon="folder"
                  value={getSelectedCategoryLabel()}
                  disabled
                  placeholder="Framework category (auto-selected)"
                />
              </div>

              <div className="flex items-center justify-between gap-2">
                {/* Framework Type */}
                <div className="space-y-1.5 flex-1">
                  <Label>
                    Framework Type <span className="required">*</span>
                  </Label>
                  <SelectDropdown
                    value={formData.frameworkType}
                    placeholder="Select framework type"
                    options={FRAMEWORK_TYPE_OPTIONS}
                    onChange={(val) => handleChange("frameworkType", val)}
                    matchTriggerWidth
                    align="start"
                    className={cn(
                      "w-full font-normal",
                      errors.frameworkType && "border-red-500"
                    )}
                  />
                  {errors.frameworkType && (
                    <p className="text-xs text-red-500">
                      {errors.frameworkType}
                    </p>
                  )}
                </div>

                {/* Framework Version */}
                <div className="space-y-1.5 flex-1">
                  <Label>
                    Framework Version <span className="required">*</span>
                  </Label>
                  <SelectDropdown
                    value={getSelectedYear()}
                    placeholder="Select year"
                    options={YEAR_OPTIONS}
                    onChange={handleVersionYearChange}
                    matchTriggerWidth
                    align="start"
                    contentClassName="max-h-50 overflow-y-auto"
                    className={cn(
                      "w-full font-normal",
                      errors.frameworkVersion && "border-red-500"
                    )}
                  />
                  {errors.frameworkVersion && (
                    <p className="text-xs text-red-500">
                      {errors.frameworkVersion}
                    </p>
                  )}
                </div>
              </div>

              {/* Existing Documents Section */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <Label>Current Documents ({existingDocuments.length})</Label>
                  <span className="text-xs text-muted-foreground">
                    Version: {formData.frameworkVersion}
                  </span>
                </div>

                {existingDocuments.length > 0 ? (
                  <div className="max-h-40 overflow-y-auto space-y-1.5">
                    {existingDocuments.map((doc) => {
                      const isDeleted = deleteFileIds.includes(doc.fileId);
                      return (
                        <div
                          key={doc.fileId}
                          className={cn(
                            "flex items-center justify-between w-full px-3 py-2 border rounded transition-colors",
                            isDeleted
                              ? "border-red-300 bg-red-50/50 dark:bg-red-950/20 opacity-60 line-through"
                              : "border-border bg-card"
                          )}
                        >
                          <FileTypeCard
                            fileName={doc.originalFileName}
                            fileSize={doc.fileSize}
                            fileType={doc.fileType}
                            size="sm"
                          />
                          <Button
                            type="button"
                            size="sm"
                            variant="ghost"
                            onClick={() =>
                              toggleDeleteExistingDocument(doc.fileId)
                            }
                            className={cn(
                              "text-xs h-7 px-2",
                              isDeleted
                                ? "text-primary hover:text-primary"
                                : "text-red-500 hover:text-red-600"
                            )}
                          >
                            {isDeleted ? "Undo" : "Remove"}
                          </Button>
                        </div>
                      );
                    })}
                  </div>
                ) : (
                  <p className="text-xs text-muted-foreground">
                    No documents currently associated with this framework.
                  </p>
                )}
              </div>

              {/* Add New Documents Section */}
              <div className="space-y-1.5">
                <Label htmlFor="update-framework-file">
                  Add Documents to Group
                </Label>
                <div className="relative">
                  <input
                    type="file"
                    accept=".pdf,.doc,.docx"
                    multiple
                    onChange={handleFileChange}
                    className="hidden"
                    id="update-framework-file"
                  />

                  {formData.files.length === 0 ? (
                    <Label
                      htmlFor="update-framework-file"
                      className="flex items-center justify-center w-full px-3 py-3 border-2 border-dashed rounded cursor-pointer transition-colors hover:bg-accent/50 border-border"
                    >
                      <div className="text-center">
                        <Icon
                          name="upload"
                          size="24px"
                          className="text-muted-foreground mb-1 mx-auto"
                        />
                        <p className="text-xs font-medium text-foreground">
                          Click to select new documents
                        </p>
                        <p className="text-[11px] text-muted-foreground mt-0.5">
                          PDF, DOC, DOCX (Max 50MB per file)
                        </p>
                      </div>
                    </Label>
                  ) : (
                    <div className="space-y-2">
                      <Label
                        htmlFor="update-framework-file"
                        className="flex items-center justify-center w-full px-3 py-1.5 border-2 border-dashed rounded cursor-pointer transition-colors hover:bg-accent/50 border-border"
                      >
                        <div className="flex items-center gap-1.5">
                          <Icon name="plus" size="16px" />
                          <span className="text-xs font-medium text-foreground">
                            Add more documents
                          </span>
                        </div>
                      </Label>
                      <div className="max-h-36 overflow-y-auto space-y-1.5">
                        {formData.files.map((file, index) => (
                          <div
                            key={`${file.name}-${index}`}
                            className="flex items-center justify-between w-full px-3 py-2 border rounded border-green-200 bg-green-50 dark:bg-green-900/20"
                          >
                            <FileTypeCard
                              fileName={file.name}
                              fileSize={file.size}
                              size="sm"
                            />
                            <Button
                              type="button"
                              size="icon"
                              variant="ghost"
                              onClick={() => handleNewFileRemove(index)}
                              className="w-6 h-6 text-red-600 hover:text-red-700"
                              title="Remove new document"
                            >
                              <Icon name="close" size="14px" />
                            </Button>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            </form>
          )}
        </div>

        {!loadingCategories && (
          <ModalFooter
            onCancel={handleClose}
            onSubmit={handleSubmit}
            isSaving={saving}
            savingLabel="Updating..."
            actionLabel="Update Framework"
            actionIcon="upload"
            actionType="button"
          />
        )}
      </DialogContent>
    </Dialog>
  );
}
