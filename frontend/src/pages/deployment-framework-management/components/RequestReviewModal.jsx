/* eslint-disable react/prop-types */

import { useState, useEffect } from "react";
import { toast } from "sonner";
import Icon from "@/components/custom/icon/Icon";
import UserAvatar from "@/components/custom/UserAvatar";
import { requestExpertReview } from "@/services/deploymentFrameworkService";
import { getAssignedFrameworksById } from "@/services/frameworkAssignmentService";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { useModalState } from "@/hooks/useModalState";
import { ModalFooter, ModalHeader } from "@/components/custom/modal";

export default function RequestReviewModal({
  frameworkId,
  frameworkName,
  assignedFrameworkId,
  packageVersion,
  onSuccess,
  onClose,
  isOpen,
}) {
  const { loading: requesting, setLoading: setRequesting } = useModalState();
  const [loadingAssignment, setLoadingAssignment] = useState(false);
  const [assignedExpert, setAssignedExpert] = useState(null);

  useEffect(() => {
    if (!isOpen || !assignedFrameworkId) {
      setAssignedExpert(null);
      return;
    }
    let active = true;
    setLoadingAssignment(true);
    getAssignedFrameworksById(assignedFrameworkId)
      .then((res) => {
        if (!active) return;
        if (res?.success && res.data) {
          const expert = res.data.primaryExpert || null;
          setAssignedExpert(expert);
        }
      })
      .catch((err) => {
        if (active) {
          console.error(
            "Failed to fetch assigned framework for expert resolution:",
            err
          );
        }
      })
      .finally(() => {
        if (active) setLoadingAssignment(false);
      });

    return () => {
      active = false;
    };
  }, [isOpen, assignedFrameworkId]);

  const handleSubmitForReview = async () => {
    setRequesting(true);
    try {
      const response = await requestExpertReview(frameworkId, {
        packageVersion,
      });
      toast.success(
        response.message || "Submitted for expert review successfully"
      );
      onSuccess?.();
      onClose();
    } catch (err) {
      toast.error(err.message || "Failed to submit for review");
    } finally {
      setRequesting(false);
    }
  };

  const renderExpertStatusContent = () => {
    if (loadingAssignment) {
      return (
        <div className="flex items-center gap-2 text-xs text-muted-foreground py-2">
          <div className="w-4 h-4 border-2 border-primary border-t-transparent rounded-full animate-spin" />
          <span>Checking assigned expert...</span>
        </div>
      );
    }

    if (assignedExpert) {
      return (
        <div className="flex items-center gap-3 p-2 rounded bg-primary/5 border border-primary/20">
          <UserAvatar user={assignedExpert} />
          <div className="flex flex-col">
            <span className="text-sm font-semibold text-foreground">
              {assignedExpert.name}
            </span>
            <span className="text-xs text-muted-foreground">
              {assignedExpert.email}
            </span>
          </div>
          <span className="ml-auto text-[10px] bg-primary/10 text-primary px-2 py-0.5 rounded font-bold uppercase">
            Pre-assigned
          </span>
        </div>
      );
    }

    return (
      <div className="flex items-start gap-2 p-2.5 rounded bg-destructive/10 border border-destructive/20 text-destructive text-xs">
        <Icon name="warning" size="16px" className="shrink-0 mt-0.5" />
        <div>
          <p className="font-semibold">No Org Expert Assigned</p>
          <p className="text-[11px] opacity-90 mt-0.5">
            Your Organization Administrator has not assigned an Org Expert to
            this framework yet. Please ask your administrator to assign an Org
            Expert before submitting.
          </p>
        </div>
      </div>
    );
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-md">
        <ModalHeader
          icon="verified"
          title="Submit Package for Review"
          description={`Submit deployment package v${packageVersion} for Org Expert review.`}
        />

        <div className="space-y-4 p-2">
          {/* Framework and Package Info */}
          <div className="rounded border border-border p-3 bg-muted/20 space-y-1.5">
            <div className="flex items-center justify-between text-xs">
              <span className="text-muted-foreground">Framework:</span>
              <span className="font-semibold text-foreground">
                {frameworkName}
              </span>
            </div>
            <div className="flex items-center justify-between text-xs">
              <span className="text-muted-foreground">Package Version:</span>
              <span className="font-semibold text-primary">
                v{packageVersion}
              </span>
            </div>
          </div>

          {/* Assigned Expert Display */}
          <div className="rounded border border-border p-2 space-y-2">
            <span className="text-[11px] font-semibold text-muted-foreground uppercase tracking-wider block">
              Assigned Org Expert (Reviewer)
            </span>
            {renderExpertStatusContent()}
          </div>

          <p className="text-xs text-muted-foreground leading-relaxed">
            Submitting this package locks the package version for review and
            dispatches real-time notifications to the Organization Administrator
            and the assigned Org Expert.
          </p>
        </div>

        <ModalFooter
          onCancel={onClose}
          onSubmit={handleSubmitForReview}
          isSaving={requesting}
          isActionDisabled={loadingAssignment || !assignedExpert}
          actionLabel="Submit for Review"
          savingLabel="Submitting..."
          actionIcon="verified"
          actionType="button"
        />
      </DialogContent>
    </Dialog>
  );
}
