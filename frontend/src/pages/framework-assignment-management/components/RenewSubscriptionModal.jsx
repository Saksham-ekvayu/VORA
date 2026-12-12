/* eslint-disable react/prop-types */

import { useState, useEffect } from "react";
import { toast } from "sonner";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { ModalHeader, ModalFooter } from "@/components/custom/modal";
import SubscriptionPeriodFields from "@/components/custom/modal/SubscriptionPeriodFields";
import { getCurrentLocalDateTime } from "@/utils/subscriptionPeriod";
import { renewFrameworkSubscription } from "@/services/adminService";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import { Textarea } from "@/components/ui/textarea";

export default function RenewSubscriptionModal({
  isOpen,
  assignment,
  onClose,
  onSuccess,
}) {
  const [period, setPeriod] = useState(() => ({
    start: getCurrentLocalDateTime(),
    end: "",
  }));
  const [reason, setReason] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    if (isOpen) {
      setPeriod({
        start: getCurrentLocalDateTime(),
        end: "",
      });
      setReason("");
    }
  }, [isOpen]);

  if (!assignment) return null;

  const endsAt = period.end ? new Date(period.end).toISOString() : "";
  const periodValid = Boolean(endsAt && new Date(endsAt) > new Date());

  const handleSubmit = async (e) => {
    e?.preventDefault();
    const now = new Date();
    if (!endsAt || new Date(endsAt) <= now) {
      toast.error("Subscription end time must be after current time.");
      return;
    }

    try {
      setIsSubmitting(true);
      const res = await renewFrameworkSubscription(assignment.id, {
        startsAt: now.toISOString(),
        endsAt,
        reason: reason.trim() || undefined,
      });

      if (res?.success !== false) {
        toast.success(res?.message || "Subscription renewed successfully");
        onSuccess?.();
        onClose?.();
      } else {
        toast.error(res?.message || "Failed to renew subscription");
      }
    } catch (err) {
      toast.error(err?.message || "Failed to renew subscription");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={(open) => !open && onClose?.()}>
      <DialogContent className="max-w-md p-0 overflow-hidden">
        <ModalHeader
          title="Renew Framework Subscription"
          description={`Extend or renew subscription term for ${assignment.frameworkName}`}
          icon="refresh"
          onClose={onClose}
        />

        <form onSubmit={handleSubmit} className="p-4 space-y-4">
          <div className="bg-muted/40 p-3 rounded border text-xs space-y-1">
            <div className="flex justify-between">
              <span className="text-muted-foreground">Framework:</span>
              <span className="font-semibold text-foreground">
                {assignment.frameworkName} ({assignment.frameworkVersion})
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-muted-foreground">Organization:</span>
              <span className="font-semibold text-foreground">
                {assignment.organization?.name || "N/A"}
              </span>
            </div>
            {assignment.subscriptionEndsAt && (
              <div className="flex justify-between">
                <span className="text-muted-foreground">Current Term End:</span>
                <span className="font-medium text-foreground">
                  {formatDateWithMonthNameAndTime(
                    assignment.subscriptionEndsAt
                  )}
                </span>
              </div>
            )}
          </div>

          <SubscriptionPeriodFields
            start={period.start}
            end={period.end}
            onChange={(key, value) =>
              setPeriod((prev) => ({ ...prev, [key]: value }))
            }
          />

          <div className="space-y-1">
            <label
              htmlFor="renew-subscription-reason"
              className="text-xs font-medium text-foreground block"
            >
              Reason / Renewal Notes (optional)
            </label>
            <Textarea
              id="renew-subscription-reason"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="e.g. Annual renewal agreement signed."
              rows={2}
              className="w-full rounded border border-input bg-background p-2 text-xs"
            />
          </div>

          <ModalFooter
            actionLabel="Renew Subscription"
            savingLabel="Renewing..."
            actionIcon="check"
            isSaving={isSubmitting}
            isDisabled={!periodValid || isSubmitting}
            onCancel={onClose}
          />
        </form>
      </DialogContent>
    </Dialog>
  );
}
