import { useState, useEffect } from "react";
import { useModalState } from "@/hooks/useModalState";
import { submitReviewerFeedback } from "@/services/dashboardService";
import { toast } from "sonner";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { ModalFooter, ModalHeader } from "@/components/custom/modal";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import SelectDropdown from "@/components/custom/SelectDropdown";
import {
  COMPLIANCE_STATUS_OPTIONS,
  FEEDBACK_PRIORITY_OPTIONS,
  getPriorityTextColor,
  getStatusTextColor,
  LOW,
  STATUS_NOT_ASSESSED,
} from "@/utils/commonUtils";
import {
  validateRequiredValue,
  validateReviewerRemark,
} from "@/utils/formValidation";

function ReviewerFeedbackModal({ isOpen, onClose, row, onSuccess }) {
  const [formData, setFormData] = useState({
    remark: "",
    priority: LOW,
    compliance_status: STATUS_NOT_ASSESSED,
  });
  const { loading, setLoading } = useModalState();

  useEffect(() => {
    if (isOpen && row?.reviewerFeedback) {
      setFormData({
        remark: row.reviewerFeedback.remark || "",
        priority: row.reviewerFeedback.priority || LOW,
        compliance_status: row.status || STATUS_NOT_ASSESSED,
      });
    } else if (isOpen) {
      setFormData({
        remark: "",
        priority: LOW,
        compliance_status: row?.status || STATUS_NOT_ASSESSED,
      });
    }
  }, [isOpen, row]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (validateRequiredValue(formData.remark, "Remark")) {
      return toast.error("Please enter a remark.");
    }
    const textValidationError = validateReviewerRemark(formData.remark);
    if (textValidationError) return toast.error(textValidationError);

    if (loading) return;
    try {
      setLoading(true);
      await submitReviewerFeedback(
        row.analysisId,
        row.sectionId,
        row.controlId,
        row.dpId,
        formData,
        row.resultId
      );
      toast.success("Feedback submitted successfully");
      if (onSuccess) onSuccess(formData);
      onClose();
    } catch (err) {
      console.error(err);
      toast.error(err?.message || "Failed to submit feedback");
    } finally {
      setLoading(false);
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent>
        <ModalHeader
          icon="message-square"
          title="Reviewer Feedback"
          description="Submit feedback for this deployment point"
        />

        <form onSubmit={handleSubmit}>
          <div className="flex flex-col gap-4 p-3">
            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-1.5">
                <Label htmlFor="priority">Priority</Label>
                <SelectDropdown
                  value={formData.priority}
                  disabled={loading}
                  onChange={(val) =>
                    setFormData({ ...formData, priority: val })
                  }
                  options={FEEDBACK_PRIORITY_OPTIONS}
                  matchTriggerWidth
                  align="start"
                  className="w-full font-normal"
                  valueColorClass={getPriorityTextColor(formData.priority)}
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="compliance_status">Compliance Status</Label>
                <SelectDropdown
                  value={formData.compliance_status}
                  disabled={loading}
                  onChange={(val) =>
                    setFormData({ ...formData, compliance_status: val })
                  }
                  options={COMPLIANCE_STATUS_OPTIONS}
                  matchTriggerWidth
                  align="start"
                  className="w-full font-normal"
                  valueColorClass={getStatusTextColor(
                    formData.compliance_status
                  )}
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="remark">
                Remark <span className="required">*</span>
              </Label>
              <Textarea
                id="remark"
                className="w-full text-sm min-h-25"
                placeholder="Enter review remark..."
                value={formData.remark}
                onChange={(e) =>
                  setFormData({ ...formData, remark: e.target.value })
                }
                disabled={loading}
                required
              />
            </div>
          </div>

          <ModalFooter
            onCancel={onClose}
            isSaving={loading}
            isActionDisabled={Boolean(
              validateRequiredValue(formData.remark, "Remark") ||
              validateReviewerRemark(formData.remark)
            )}
            savingLabel="Submitting..."
            actionLabel="Submit Feedback"
          />
        </form>
      </DialogContent>
    </Dialog>
  );
}

export default ReviewerFeedbackModal;
