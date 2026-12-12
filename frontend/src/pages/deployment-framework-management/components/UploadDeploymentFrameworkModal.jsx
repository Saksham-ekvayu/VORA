/* eslint-disable react/prop-types */

import { useEffect, useState } from "react";
import { toast } from "sonner";
import Icon from "@/components/custom/icon/Icon";
import { getDeploymentAssignmentOptions } from "@/services/frameworkAssignmentService";
import SelectDropdown from "@/components/custom/SelectDropdown";
import FrameworkMiniCard from "@/components/custom/FrameworkMiniCard";
import FileTypeCard from "@/components/custom/FileTypeCard";
import { uploadDeploymentFramework } from "@/services/deploymentFrameworkService";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { ModalFooter, ModalHeader } from "@/components/custom/modal";

import { useModalState } from "@/hooks/useModalState";
import {
  validateDeploymentFrameworkFile,
  validateRequiredValue,
} from "@/utils/formValidation";
import { useNavigate } from "react-router-dom";
import { ROUTES } from "@/routes/constants/route.constant";
import { STATUS_ASSIGNED } from "@/utils/commonUtils";

// Helper function to generate framework label
const generateFrameworkLabel = (framework) => {
  if (framework.frameworkVersion) {
    const name = framework.frameworkName || framework.frameworkCode;
    return `${name} (${framework.frameworkCode}) - ${framework.frameworkVersion}`;
  }

  if (framework.frameworkName) {
    return `${framework.frameworkName} (${framework.frameworkCode})`;
  }

  return framework.frameworkCode;
};

// Helper function to transform assigned frameworks
const transformAssignedFrameworks = (assignedFrameworks) => {
  return assignedFrameworks
    .filter((f) => f.status === STATUS_ASSIGNED && f.finalization.isFinalized)
    .map((f) => ({
      assignedFrameworkId: f.id || f._id,
      frameworkId: f.frameworkId,
      label: generateFrameworkLabel(f),
      frameworkCode: f.frameworkCode,
      frameworkName: f.frameworkName,
      frameworkVersion: f.frameworkVersion,
      frameworkCategoryId: f.frameworkCategoryId,
    }));
};

// Helper function to render content based on loading/empty state
const renderContent = (
  loadingFrameworks,
  assignedFrameworksList,
  navigate,
  emptyMessage
) => {
  if (loadingFrameworks) {
    return (
      <div className="flex items-center justify-center py-12">
        <div className="flex items-center gap-3">
          <Icon
            name="loader"
            size="24px"
            className="animate-spin text-primary"
          />
          <span className="text-muted-foreground text-sm font-medium">
            Loading assigned frameworks...
          </span>
        </div>
      </div>
    );
  }

  if (assignedFrameworksList.length === 0) {
    return (
      <div className="text-center py-10 px-4">
        <div className="w-14 h-14 rounded-full bg-amber-500/10 dark:bg-amber-500/20 text-amber-600 dark:text-amber-400 flex items-center justify-center mx-auto mb-4 border border-amber-500/20">
          <Icon name="shield-alert" size="28px" />
        </div>
        <h3 className="text-base font-semibold text-foreground mb-1.5">
          No Framework Assigned
        </h3>
        <p className="text-sm text-muted-foreground max-w-md mx-auto leading-relaxed mb-5">
          {emptyMessage ||
            "No active finalized framework is currently assigned to you for deployment upload."}
        </p>
        <div className="flex items-center justify-center gap-3">
          <Button
            size="sm"
            variant="outline"
            className="text-xs font-medium"
            onClick={() => void navigate(ROUTES.assignedFrameworks.list)}
          >
            <Icon
              name="layout-list"
              size="14px"
              className="mr-1.5 opacity-70"
            />
            View Framework Assignments
          </Button>
        </div>
      </div>
    );
  }

  return null; // Form will be rendered separately
};

export default function UploadDeploymentFrameworkModal({
  isOpen,
  onClose,
  onSuccess,
}) {
  const navigate = useNavigate();
  const { loading: saving, setLoading: setSaving } = useModalState();
  const [assignedFrameworks, setAssignedFrameworks] = useState([]);
  const [emptyMessage, setEmptyMessage] = useState("");
  const [loadingFrameworks, setLoadingFrameworks] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");

  useEffect(() => {
    if (!isOpen) return undefined;
    let active = true;
    setLoadingFrameworks(true);
    setEmptyMessage("");
    getDeploymentAssignmentOptions()
      .then((response) => {
        if (active) {
          setAssignedFrameworks(response.data || []);
          if (response.message) {
            setEmptyMessage(response.message);
          }
        }
      })
      .catch((error) => {
        if (active) {
          setAssignedFrameworks([]);
          toast.error(error.message || "Failed to load finalized assignments");
        }
      })
      .finally(() => {
        if (active) setLoadingFrameworks(false);
      });
    return () => {
      active = false;
    };
  }, [isOpen]);

  // Transform assigned frameworks to dropdown format
  const assignedFrameworksList =
    transformAssignedFrameworks(assignedFrameworks);

  const filteredFrameworksList = assignedFrameworksList.filter((fw) => {
    if (!searchQuery.trim()) return true;
    const query = searchQuery.toLowerCase();
    const name = (fw.frameworkName || "").toLowerCase();
    const code = (fw.frameworkCode || "").toLowerCase();
    const version = (fw.frameworkVersion || "").toLowerCase();
    return (
      name.includes(query) || code.includes(query) || version.includes(query)
    );
  });

  const [formData, setFormData] = useState({
    assignedFrameworkId: "",
    frameworkId: "",
    frameworkName: "",
    frameworkCode: "",
    frameworkVersion: "",
    frameworkCategoryId: "",
    files: [],
  });

  const [errors, setErrors] = useState({});

  const handleChange = (field, value) => {
    if (errors[field]) {
      setErrors((prev) => ({ ...prev, [field]: "" }));
    }

    if (field === "assignedFrameworkId") {
      const selected = assignedFrameworksList.find(
        (f) => f.assignedFrameworkId === value
      );
      setFormData((prev) => ({
        ...prev,
        assignedFrameworkId: value,
        frameworkId: selected?.frameworkId || "",
        frameworkCode: selected?.frameworkCode || "",
        frameworkName: selected?.frameworkName || "",
        frameworkVersion: selected?.frameworkVersion || "",
        frameworkCategoryId: selected?.frameworkCategoryId || "",
      }));
      return;
    }

    setFormData((prev) => ({ ...prev, [field]: value }));
  };

  const getSelectedLabel = () => {
    if (!formData.assignedFrameworkId) return "Select an assigned framework";
    const selected = assignedFrameworksList.find(
      (f) => f.assignedFrameworkId === formData.assignedFrameworkId
    );
    return selected ? selected.label : "Select an assigned framework";
  };

  const handleFileChange = (e) => {
    const selectedFiles = Array.from(e.target.files);
    if (!selectedFiles.length) return;

    const validFiles = [];

    selectedFiles.forEach((file) => {
      if (validateDeploymentFrameworkFile(file, toast)) {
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
  };

  const handleFileRemove = (indexToRemove) => {
    setFormData((prev) => {
      const newFiles = [...prev.files];
      newFiles.splice(indexToRemove, 1);
      return { ...prev, files: newFiles };
    });
    const fileInput = document.getElementById("deployment-framework-file");
    if (fileInput) fileInput.value = "";
  };

  const validateForm = () => {
    const newErrors = {};

    newErrors.assignedFrameworkId = validateRequiredValue(
      formData.assignedFrameworkId,
      "Please select an assigned framework"
    );
    newErrors.files = validateRequiredValue(
      formData.files[0],
      "At least one framework file"
    );

    Object.keys(newErrors).forEach((field) => {
      if (!newErrors[field]) delete newErrors[field];
    });

    if (Object.keys(newErrors).length > 0) {
      toast.error(Object.values(newErrors)[0]);
    }

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  const handleClose = () => {
    setFormData({
      assignedFrameworkId: "",
      frameworkId: "",
      frameworkName: "",
      frameworkCode: "",
      frameworkVersion: "",
      frameworkCategoryId: "",
      files: [],
    });
    setSearchQuery("");
    setErrors({});
    onClose();
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!validateForm()) return;

    try {
      setSaving(true);

      const uploadFormData = new FormData();
      formData.files.forEach((file) => {
        uploadFormData.append("files", file);
      });

      const metadata = {
        frameworkName: formData.frameworkName,
        frameworkCode: formData.frameworkCode,
        frameworkId: formData.frameworkId,
        assignedFrameworkId: formData.assignedFrameworkId,
        frameworkVersion: formData.frameworkVersion,
        frameworkCategoryId: formData.frameworkCategoryId,
      };
      uploadFormData.append("metadata", JSON.stringify(metadata));

      const result = await uploadDeploymentFramework(uploadFormData);

      toast.success(result.message || "Framework uploaded successfully!");
      onSuccess?.(result.data);
      handleClose();
    } catch (error) {
      console.error("Error uploading framework:", error);
      toast.error(error.message || "Failed to upload framework");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={handleClose}>
      <DialogContent className="lg:max-w-150">
        <ModalHeader
          icon="upload"
          title="Upload Deployment Framework"
          description="Upload a deployment framework for an assigned official framework"
        />

        <div className="p-3 overflow-y-auto max-h-[calc(90vh-160px)]">
          {renderContent(
            loadingFrameworks,
            assignedFrameworksList,
            navigate,
            emptyMessage
          )}
          {!loadingFrameworks && assignedFrameworksList.length > 0 && (
            <form onSubmit={handleSubmit} className="flex flex-col gap-4">
              {/* Assigned Framework Dropdown */}
              <div className="space-y-1.5">
                <Label>
                  Assigned Framework <span className="required">*</span>
                </Label>
                <SelectDropdown
                  value={getSelectedLabel()}
                  preserveValueCase={true}
                  searchInputProps={{
                    value: searchQuery,
                    onChange: (val) =>
                      setSearchQuery(
                        typeof val === "string"
                          ? val
                          : (val?.target?.value ?? "")
                      ),
                    placeholder: "Search assigned framework...",
                  }}
                  emptyMessage={
                    searchQuery ? "No frameworks match your search" : ""
                  }
                  options={[
                    { value: "", label: "Select an assigned framework" },
                    { value: "separator", isSeparator: true },
                    ...filteredFrameworksList.map((fw) => ({
                      value: fw.assignedFrameworkId,
                      label: fw.label,
                      customContent: (
                        <div className="py-1">
                          <FrameworkMiniCard
                            name={fw.frameworkName || fw.frameworkCode}
                            description={
                              fw.frameworkVersion
                                ? `${fw.frameworkCode} • ${fw.frameworkVersion}`
                                : fw.frameworkCode
                            }
                          />
                        </div>
                      ),
                      colorClass:
                        formData.assignedFrameworkId === fw.assignedFrameworkId
                          ? "bg-primary/10 text-primary font-medium"
                          : "dark:focus:bg-gray-700 dark:focus:text-white",
                    })),
                  ]}
                  onChange={(val) => handleChange("assignedFrameworkId", val)}
                  matchTriggerWidth={true}
                  align="start"
                  className={cn(
                    "w-full justify-between font-normal bg-background hover:bg-background h-9 px-3",
                    errors.assignedFrameworkId
                      ? "border-red-500 dark:border-red-500"
                      : "border-border dark:border-gray-600",
                    "dark:hover:border-gray-500"
                  )}
                  placeholder="Select an assigned framework"
                />
              </div>

              {/* File Upload */}
              <div className="space-y-1.5">
                <Label htmlFor="deployment-framework-file">
                  Framework Files <span className="required">*</span>
                </Label>
                <div className="relative">
                  <Input
                    type="file"
                    accept=".pdf,.doc,.docx"
                    multiple
                    onChange={handleFileChange}
                    className="hidden"
                    id="deployment-framework-file"
                  />

                  {formData.files.length === 0 ? (
                    <Label
                      htmlFor="deployment-framework-file"
                      className={cn(
                        "flex items-center justify-center w-full px-4 py-2 border-2 border-dashed rounded cursor-pointer transition-colors hover:bg-accent/50",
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
                          Click to upload framework files
                        </p>
                        <p className="text-xs text-muted-foreground mt-1">
                          Supports: PDF, DOC, DOCX
                        </p>
                        <p className="text-xs text-muted-foreground">
                          Maximum file size: 50MB per file
                        </p>
                      </div>
                    </Label>
                  ) : (
                    <div className="space-y-2">
                      <Label
                        htmlFor="deployment-framework-file"
                        className="flex items-center justify-center w-full px-4 py-2 border-2 border-dashed rounded cursor-pointer transition-colors hover:bg-accent/50 border-border"
                      >
                        <div className="flex items-center gap-2">
                          <Icon name="plus" size="18px" />
                          <span className="text-sm font-medium text-foreground">
                            Add more files
                          </span>
                        </div>
                      </Label>
                      <div className="max-h-40 overflow-y-auto space-y-1">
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
                                title="Remove file"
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

        {!loadingFrameworks && assignedFrameworksList.length > 0 && (
          <ModalFooter
            onCancel={handleClose}
            onSubmit={handleSubmit}
            isSaving={saving}
            actionLabel="Upload Framework"
            savingLabel="Uploading..."
            actionIcon="upload"
            actionType="button"
          />
        )}
      </DialogContent>
    </Dialog>
  );
}
