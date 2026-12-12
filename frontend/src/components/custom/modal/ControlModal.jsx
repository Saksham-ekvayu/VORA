/* eslint-disable react/prop-types */
import { useState, useEffect } from "react";
import { useModalState } from "@/hooks/useModalState";
import ModalHeader from "./ModalHeader";
import ModalFooter from "./ModalFooter";
import ConfirmModal from "./ConfirmModal";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import SelectDropdown from "@/components/custom/SelectDropdown";
import { useErrorHandler } from "@/hooks/useErrorHandler";
import Icon from "@/components/custom/icon/Icon";
import DeploymentPointsEditor from "@/pages/framework-management/components/custom/DeploymentPointsEditor";
import {
  validateRequiredValue,
  validateControlForm,
} from "@/utils/formValidation";

/**
 * DeleteControlModal
 * Sub-component for rendering control deletion confirmation dialog.
 */
function DeleteControlModal({ control, onConfirm, onCancel, open }) {
  if (!control) return null;

  return (
    <ConfirmModal
      onCancel={onCancel}
      onConfirm={onConfirm}
      icon="warning"
      title="Delete Control"
      description="Confirm deletion of control. This action cannot be undone."
      actionLabel="Delete Control"
      savingLabel="Deleting..."
      actionIcon="delete"
      open={open}
    >
      <p className="text-muted-foreground text-xs leading-relaxed">
        Are you sure you want to delete this control? This action cannot be
        undone.
      </p>

      <div className="bg-muted rounded p-3 border-l-4 border-destructive">
        <div className="flex items-center gap-3 mb-2">
          <div className="shrink-0 px-2 py-1 rounded bg-destructive/15 text-destructive text-xs font-bold font-mono">
            {control.id}
          </div>
          <h4 className="text-sm font-semibold text-foreground leading-snug">
            {control.name}
          </h4>
        </div>
        {control.description && (
          <div className="mt-2 pt-2 border-t border-border">
            <p className="text-xs text-muted-foreground leading-relaxed text-justify line-clamp-3">
              {control.description}
            </p>
          </div>
        )}
        {control.deployment_points?.length > 0 && (
          <p className="mt-2 text-xs text-muted-foreground">
            <span className="font-medium">
              {control.deployment_points.length}
            </span>{" "}
            deployment point{control.deployment_points.length === 1 ? "" : "s"}{" "}
            will also be removed.
          </p>
        )}
      </div>
    </ConfirmModal>
  );
}

/**
 * AddEditControlModal
 * Sub-component for rendering the Add or Edit control forms.
 */
function AddEditControlModal({
  type,
  control,
  sections = [],
  onSave,
  onCancel,
  open,
}) {
  const { handleError } = useErrorHandler();
  const { loading: saving, setLoading: setSaving } = useModalState();

  const [sectionId, setSectionId] = useState("");
  const [newSection, setNewSection] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [points, setPoints] = useState([]);

  const getTextValidationError = () =>
    validateControlForm({
      type,
      sectionId,
      newSection,
      name,
      description,
      points,
    });

  // Sync state with type/props changes
  useEffect(() => {
    if (type === "add") {
      setSectionId(
        sections.length > 0 ? (sections[0]?.id ?? "other") : "other"
      );
      setNewSection("");
      setName("");
      setDescription("");
      setPoints([{ id: "DP-001", name: "" }]);
    } else if (type === "edit" && control) {
      setName(control.name ?? "");
      setDescription(control.description ?? "");
      const existing = control.deployment_points ?? [];
      setPoints(existing.length > 0 ? existing : [{ id: "", name: "" }]);
    }
  }, [type, control, sections]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    const hasNamedPoint = points.some(
      (point) => !validateRequiredValue(point.name, "Deployment point")
    );
    const validationError =
      (type === "add" &&
        (validateRequiredValue(
          sectionId === "other" ? newSection : sectionId,
          sectionId === "other" ? "Section name" : "Section"
        ) ||
          validateRequiredValue(name, "Control name") ||
          validateRequiredValue(description, "Control description"))) ||
      validateRequiredValue(
        hasNamedPoint ? "present" : "",
        "At least one deployment point"
      );
    if (validationError) {
      handleError(new Error(validationError), validationError);
      return;
    }
    const textValidationError = getTextValidationError();
    if (textValidationError) {
      handleError(new Error(textValidationError), textValidationError);
      return;
    }

    setSaving(true);
    try {
      const filteredPoints = points.filter(
        (point) => !validateRequiredValue(point.name, "Deployment point")
      );

      if (type === "add") {
        const mappedPoints = filteredPoints.map((p) => ({
          name: p.name.trim(),
        }));
        const payload = {
          name: name.trim(),
          description: description.trim(),
          deployment_points: mappedPoints,
        };

        if (sectionId === "other") {
          payload.newSection = newSection.trim();
        } else {
          payload.sectionId = sectionId;
        }

        await onSave(payload);
      } else if (type === "edit") {
        await onSave({
          ...control,
          name: name.trim(),
          description: description.trim(),
          deployment_points: filteredPoints,
        });
      }
      onCancel();
    } catch (error) {
      handleError(
        error,
        type === "add" ? "Error adding control" : "Error saving control"
      );
    } finally {
      setSaving(false);
    }
  };

  const hasNamedPoint = points.some(
    (point) => !validateRequiredValue(point.name, "Deployment point")
  );
  const isFormValid =
    (type !== "add" ||
      (!validateRequiredValue(
        sectionId === "other" ? newSection : sectionId,
        sectionId === "other" ? "Section name" : "Section"
      ) &&
        !validateRequiredValue(name, "Control name") &&
        !validateRequiredValue(description, "Control description"))) &&
    !validateRequiredValue(
      hasNamedPoint ? "present" : "",
      "At least one deployment point"
    );

  const isDisabled =
    saving || !isFormValid || Boolean(getTextValidationError());

  const renderSectionSelectorValue = () => {
    if (sectionId === "other") {
      return (
        <span className="flex items-center gap-2">
          <Icon name="plus" size="13px" className="text-muted-foreground" />
          Other (Create new section...)
        </span>
      );
    }
    if (sectionId) {
      const s = sections.find((sec) => sec.id === sectionId);
      if (s) {
        return (
          <span className="flex items-center gap-2">
            <span className="font-mono text-xs text-muted-foreground mr-1">
              [{s.id}]
            </span>
            {s.name}
          </span>
        );
      }
    }
    return <span className="text-muted-foreground">Select a section...</span>;
  };

  return (
    <Dialog
      open={open}
      onOpenChange={(isOpen) => {
        if (!isOpen) onCancel();
      }}
    >
      <DialogContent className="lg:max-w-175 max-h-[90vh] flex flex-col">
        <ModalHeader
          icon={type === "add" ? "plus" : "edit"}
          title={type === "add" ? "Add Control" : "Update Control"}
          description={
            type === "add"
              ? "Add a new control to an existing or new section"
              : name
          }
        />

        <form
          onSubmit={handleSubmit}
          className="flex flex-col flex-1 overflow-hidden"
        >
          <div className="flex-1 overflow-y-auto px-4 py-2 space-y-3">
            {/* Section selector (Add only) */}
            {type === "add" && (
              <div className="space-y-2">
                <Label className="text-sm font-medium">
                  Section <span className="text-destructive ml-0.5">*</span>
                </Label>

                <SelectDropdown
                  value={renderSectionSelectorValue()}
                  options={[
                    ...sections.map((s) => ({
                      value: s.id,
                      label: (
                        <div className="flex items-center">
                          <span className="font-mono text-xs text-muted-foreground mr-2">
                            {s.id}
                          </span>
                          {s.name}
                        </div>
                      ),
                      colorClass:
                        sectionId === s.id ? "bg-primary/10 text-primary" : "",
                    })),
                    ...(sections.length > 0
                      ? [{ value: "separator", isSeparator: true }]
                      : []),
                    {
                      value: "other",
                      label: (
                        <div className="flex items-center">
                          <Icon name="plus" size="13px" className="mr-2" />
                          Other (Create new section...)
                        </div>
                      ),
                      colorClass:
                        sectionId === "other"
                          ? "bg-primary/10 text-primary font-medium"
                          : "font-medium",
                    },
                  ]} // pass directly without filtering now that SelectDropdown supports isSeparator
                  onChange={setSectionId}
                  matchTriggerWidth={true}
                  className="w-full justify-between font-normal text-left h-9 px-3"
                  placeholder="Select a section..."
                />

                {sectionId === "other" && (
                  <div className="pt-1 animate-in fade-in slide-in-from-top-1 duration-200">
                    <Input
                      id="add-new-section"
                      leftIcon="folder"
                      value={newSection}
                      onChange={(e) => setNewSection(e.target.value)}
                      placeholder="Enter new section name (e.g. Access Control)..."
                    />
                  </div>
                )}
              </div>
            )}

            {/* Control Name */}
            <div className="space-y-1">
              <Label htmlFor="control-name" className="text-sm font-medium">
                Control Name{" "}
                {type === "add" && (
                  <span className="text-destructive ml-0.5">*</span>
                )}
              </Label>
              <Input
                id="control-name"
                leftIcon="shield"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Enter control name..."
              />
            </div>

            {/* Description */}
            <div className="space-y-1">
              <Label
                htmlFor="control-description"
                className="text-sm font-medium"
              >
                Description{" "}
                {type === "add" && (
                  <span className="text-destructive ml-0.5">*</span>
                )}
              </Label>
              <Textarea
                id="control-description"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                rows={type === "add" ? 3 : 5}
                className={
                  type === "add" ? "min-h-20 resize-none" : "field-sizing-fixed"
                }
                placeholder="Enter control description..."
              />
            </div>

            {/* Deployment Points */}
            <DeploymentPointsEditor
              points={points}
              onChange={setPoints}
              required={type === "add"}
            />
          </div>

          <ModalFooter
            onCancel={onCancel}
            isSaving={saving}
            isActionDisabled={isDisabled}
            actionLabel={type === "add" ? "Add Control" : "Save Changes"}
            className="shrink-0"
          />
        </form>
      </DialogContent>
    </Dialog>
  );
}

/**
 * ControlModal
 * Shell routing component to dispatch between subcomponents.
 */
export default function ControlModal({
  type,
  control,
  sections = [],
  onSave,
  onConfirm,
  onCancel,
  open = true,
}) {
  if (type === "delete") {
    return (
      <DeleteControlModal
        control={control}
        onConfirm={onConfirm}
        onCancel={onCancel}
        open={open}
      />
    );
  }

  return (
    <AddEditControlModal
      type={type}
      control={control}
      sections={sections}
      onSave={onSave}
      onCancel={onCancel}
      open={open}
    />
  );
}
