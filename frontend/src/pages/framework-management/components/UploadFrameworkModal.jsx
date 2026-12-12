/* eslint-disable react/prop-types */

import { useState } from "react";
import { useModalState } from "@/hooks/useModalState";
import Icon from "@/components/custom/icon/Icon";
import { ModalFooter, ModalHeader } from "@/components/custom/modal";
import { useExpertCategoryAccess } from "@/hooks/useExpertCategoryAccess";
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import FileTypeCard from "@/components/custom/FileTypeCard";
import { uploadFramework } from "@/services/frameworkService";
import {
  generateFrameworkVersionPrefix,
  validateFrameworkVersion,
  validateFrameworkFile,
  validateRequiredValue,
} from "@/utils/formValidation";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { useErrorHandler } from "@/hooks/useErrorHandler";
import SelectDropdown from "@/components/custom/SelectDropdown";
import { FRAMEWORK_TYPE_OPTIONS } from "@/utils/commonUtils";

import CategoryAccessCheck from "./custom/CategoryAccessCheck";

// Generate year options: current year down to 1950
const CURRENT_YEAR = new Date().getFullYear();
const YEAR_OPTIONS = Array.from(
  { length: CURRENT_YEAR - 1950 + 1 },
  (_, i) => CURRENT_YEAR - i
).map((year) => ({ label: String(year), value: String(year) }));

/**
 * Upload Framework Modal Component
 * Allows experts to upload frameworks for categories they have approved access to.
 * Supports uploading a group of documents (multi-file).
 */
export default function UploadFrameworkModal({ isOpen, onClose, onSuccess }) {
  const { loading: saving, setLoading: setSaving } = useModalState();
  const { handleError, handleSuccess } = useErrorHandler();
  const { accessibleCategories, loading: loadingCategories } =
    useExpertCategoryAccess();

  // Transform accessible categories to dropdown format
  const approvedCategories = accessibleCategories.map((cat) => ({
    value: cat.id || cat._id,
    label: `${cat.frameworkCategoryName} (${cat.code?.toUpperCase()})`,
    code: cat.code,
    name: cat.frameworkCategoryName,
  }));

  // Form state
  const [formData, setFormData] = useState({
    frameworkCategoryId: "",
    frameworkName: "",
    frameworkCode: "",
    frameworkVersion: "",
    frameworkType: "",
    files: [],
  });

  const [errors, setErrors] = useState({});
  const [open, setOpen] = useState(false);

  // Handle form input changes
  const handleChange = (field, value) => {
    setFormData((prev) => ({ ...prev, [field]: value }));

    if (errors[field]) {
      setErrors((prev) => ({ ...prev, [field]: "" }));
    }

    if (field === "frameworkCategoryId") {
      const selectedCategory = approvedCategories.find(
        (cat) => cat.value === value
      );
      if (selectedCategory) {
        setFormData((prev) => ({
          ...prev,
          frameworkCode: selectedCategory.code,
          frameworkName: selectedCategory.name,
          frameworkVersion: "",
          [field]: value,
        }));
      }
    }
  };

  // Handle year selection — combine prefix + year as the stored version value
  const handleVersionYearChange = (year) => {
    const prefix = generateFrameworkVersionPrefix(formData.frameworkCode);
    const version = prefix ? `${prefix}${year}` : year;
    setFormData((prev) => ({ ...prev, frameworkVersion: version }));
    if (errors.frameworkVersion) {
      setErrors((prev) => ({ ...prev, frameworkVersion: "" }));
    }
  };

  // Derive the selected year from stored frameworkVersion (strip prefix)
  const getSelectedYear = () => {
    if (!formData.frameworkVersion) return "";
    const prefix = generateFrameworkVersionPrefix(formData.frameworkCode);
    return formData.frameworkVersion.replace(prefix, "");
  };

  // Handle files selection (supports multiple documents)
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

    // Reset input value so re-selecting the same file after removal works
    e.target.value = "";
  };

  // Handle single file removal from the list
  const handleFileRemove = (indexToRemove) => {
    setFormData((prev) => {
      const newFiles = [...prev.files];
      newFiles.splice(indexToRemove, 1);
      return { ...prev, files: newFiles };
    });
    const fileInput = document.getElementById("framework-file");
    if (fileInput) {
      fileInput.value = "";
    }
  };

  // Get selected category label
  const getSelectedCategoryLabel = () => {
    if (!formData.frameworkCategoryId) return "Select a category";
    const selected = approvedCategories.find(
      (cat) => cat.value === formData.frameworkCategoryId
    );
    return selected ? selected.label : "Select a category";
  };

  // Validate form
  const validateForm = () => {
    const newErrors = {};

    newErrors.frameworkCategoryId = validateRequiredValue(
      formData.frameworkCategoryId,
      "Framework category"
    );
    newErrors.frameworkName = validateRequiredValue(
      formData.frameworkName,
      "Framework name"
    );
    newErrors.frameworkType = validateRequiredValue(
      formData.frameworkType,
      "Framework type"
    );

    // Validate framework version with year requirement
    const versionValidation = validateFrameworkVersion(
      formData.frameworkVersion,
      formData.frameworkCode
    );
    if (!versionValidation.isValid) {
      newErrors.frameworkVersion = versionValidation.message;
    }

    newErrors.files = validateRequiredValue(
      formData.files[0],
      "At least one framework document"
    );

    Object.keys(newErrors).forEach((field) => {
      if (!newErrors[field]) delete newErrors[field];
    });

    // Show errors in toast instead of inline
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

      // Prepare form data for upload
      const uploadFormData = new FormData();

      // Append each document with key "files" (as expected by backend list[UploadFile])
      formData.files.forEach((file) => {
        uploadFormData.append("files", file);
      });

      const metadata = {
        frameworkCode: formData.frameworkCode,
        frameworkCategoryId: formData.frameworkCategoryId,
        frameworkName: formData.frameworkName,
        frameworkVersion: formData.frameworkVersion,
        frameworkType: formData.frameworkType,
      };
      uploadFormData.append("metadata", JSON.stringify(metadata));

      // Upload framework using the service
      const result = await uploadFramework(uploadFormData);

      handleSuccess(result.message);
      onSuccess?.(result.data);
      handleClose();
    } catch (error) {
      console.error("Error uploading framework:", error);
      handleError(error, "Failed to upload framework");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={handleClose}>
      <DialogContent className="lg:max-w-150">
        <ModalHeader
          icon="upload"
          title="Upload Framework"
          description="Upload framework documents for approved categories"
        />

        <div className="p-3 overflow-y-auto max-h-[calc(90vh-160px)]">
          <CategoryAccessCheck
            loading={loadingCategories}
            approvedCategories={approvedCategories}
          />
          {!loadingCategories && approvedCategories.length > 0 && (
            <form onSubmit={handleSubmit} className="flex flex-col gap-4">
              {/* Framework Category */}
              <div className="space-y-1.5">
                <Label htmlFor="framework-category">
                  Framework Category <span className="required">*</span>
                </Label>
                <Popover open={open} onOpenChange={setOpen} modal={true}>
                  <PopoverTrigger asChild>
                    <Button
                      variant="outline"
                      role="combobox"
                      aria-expanded={open}
                      className={cn(
                        "w-full justify-between font-normal bg-background hover:bg-background",
                        errors.frameworkCategoryId
                          ? "border-red-500 dark:border-red-500"
                          : "border-border dark:border-gray-600",
                        "dark:hover:border-gray-500"
                      )}
                    >
                      <span className="truncate">
                        {getSelectedCategoryLabel()}
                      </span>
                      <Icon
                        name="chevron-down"
                        size="16px"
                        className="opacity-50 shrink-0"
                      />
                    </Button>
                  </PopoverTrigger>
                  <PopoverContent
                    className="w-[--radix-popover-trigger-width] p-0 border-border dark:border-gray-600 dark:bg-gray-800 z-10001"
                    align="start"
                  >
                    <Command>
                      <CommandInput placeholder="Search category..." />
                      <CommandList className="max-h-62.5 overflow-y-auto">
                        <CommandEmpty>No category found.</CommandEmpty>
                        <CommandGroup>
                          {approvedCategories.map((category) => (
                            <CommandItem
                              key={category.value}
                              value={category.label}
                              onSelect={() => {
                                handleChange(
                                  "frameworkCategoryId",
                                  category.value
                                );
                                setOpen(false);
                              }}
                              className={cn(
                                "cursor-pointer dark:focus:bg-gray-700 dark:focus:text-white",
                                formData.frameworkCategoryId ===
                                  category.value &&
                                  "bg-primary/10 text-primary font-medium"
                              )}
                            >
                              <Icon
                                name="check"
                                size="16px"
                                className={cn(
                                  "mr-2",
                                  formData.frameworkCategoryId ===
                                    category.value
                                    ? "opacity-100"
                                    : "opacity-0"
                                )}
                              />
                              {category.label}
                            </CommandItem>
                          ))}
                        </CommandGroup>
                      </CommandList>
                    </Command>
                  </PopoverContent>
                </Popover>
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
                    disabled={!formData.frameworkCategoryId}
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

              {/* Documents Upload (Group of Documents) */}
              <div className="space-y-1.5">
                <div className="flex items-center justify-between">
                  <Label htmlFor="framework-file">
                    Framework Documents <span className="required">*</span>
                  </Label>
                  {formData.files.length > 0 && (
                    <span className="text-xs text-muted-foreground">
                      {formData.files.length} document
                      {formData.files.length > 1 ? "s" : ""} selected
                    </span>
                  )}
                </div>
                <div className="relative">
                  <input
                    type="file"
                    accept=".pdf,.doc,.docx"
                    multiple
                    onChange={handleFileChange}
                    className="hidden"
                    id="framework-file"
                  />

                  {formData.files.length === 0 ? (
                    <Label
                      htmlFor="framework-file"
                      className={cn(
                        "flex items-center justify-center w-full px-4 py-4 border-2 border-dashed rounded cursor-pointer transition-colors hover:bg-accent/50",
                        errors.files ? "border-red-500" : "border-border"
                      )}
                    >
                      <div className="text-center">
                        <Icon
                          name="upload"
                          size="32px"
                          className="text-muted-foreground mb-2 mx-auto"
                        />
                        <p className="text-sm font-medium text-foreground">
                          Click to upload framework documents
                        </p>
                        <p className="text-xs text-muted-foreground mt-1">
                          Supports: PDF, DOC, DOCX (Upload one or multiple
                          documents)
                        </p>
                        <p className="text-xs text-muted-foreground">
                          Maximum file size: 50MB per file
                        </p>
                      </div>
                    </Label>
                  ) : (
                    <div className="space-y-2">
                      <Label
                        htmlFor="framework-file"
                        className="flex items-center justify-center w-full px-4 py-2 border-2 border-dashed rounded cursor-pointer transition-colors hover:bg-accent/50 border-border"
                      >
                        <div className="flex items-center gap-2">
                          <Icon name="plus" size="18px" />
                          <span className="text-sm font-medium text-foreground">
                            Add more documents
                          </span>
                        </div>
                      </Label>
                      <div className="max-h-48 overflow-y-auto space-y-1.5">
                        {formData.files.map((file, index) => (
                          <div
                            key={`${file.name}-${index}`}
                            className="flex items-center justify-between w-full px-3 py-2 border-2 rounded border-green-200 bg-green-50 dark:bg-green-900/20"
                          >
                            <FileTypeCard
                              fileName={file.name}
                              fileSize={file.size}
                              size="sm"
                            />
                            <div className="flex items-center gap-2">
                              <Button
                                type="button"
                                size="icon"
                                variant="ghost"
                                onClick={() => handleFileRemove(index)}
                                className="flex items-center justify-center w-8 h-8 text-red-600 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded hover:bg-red-100 dark:hover:bg-red-900/30 transition-colors"
                                title="Remove document"
                              >
                                <Icon name="close" size="18px" />
                              </Button>
                            </div>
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

        {!loadingCategories && approvedCategories.length > 0 && (
          <ModalFooter
            onCancel={handleClose}
            onSubmit={handleSubmit}
            isSaving={saving}
            savingLabel="Uploading..."
            actionLabel="Upload Framework"
            actionIcon="upload"
            actionType="button"
          />
        )}
      </DialogContent>
    </Dialog>
  );
}
