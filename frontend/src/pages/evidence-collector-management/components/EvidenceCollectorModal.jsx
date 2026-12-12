import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Dialog, DialogContent, DialogFooter } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import SelectDropdown from "@/components/custom/SelectDropdown";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { startEvidenceCollector } from "@/services/evidenceCollectorService";
import { ModalHeader } from "@/components/custom/modal";
import Icon from "@/components/custom/icon/Icon";
import {
  validateDateTimeOrder,
  validateRequiredValue,
} from "@/utils/formValidation";

const getCurrentLocalDateTime = () => {
  const now = new Date();
  now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
  return now.toISOString().slice(0, 16);
};

const formatFrameworkOptionLabel = (fw) => {
  const nameWithFrameworkVersion = fw.frameworkVersion
    ? `${fw.frameworkName} (${fw.frameworkVersion})`
    : fw.frameworkName;
  return fw.packageVersion
    ? `${nameWithFrameworkVersion} - v${fw.packageVersion}`
    : nameWithFrameworkVersion;
};

export default function EvidenceCollectorModal({
  isOpen,
  onClose,
  onStatusChange,
  frameworks = [],
  initialConfig = null,
  isRunning = false,
}) {
  const activeFrameworks = frameworks.filter((fw) => fw?.isActive);
  const [selectedFrameworkId, setSelectedFrameworkId] = useState("");
  const [schedulerType, setSchedulerType] = useState("interval");
  const [minutes, setMinutes] = useState(10);
  const [hour, setHour] = useState(0);
  const [minute, setMinute] = useState(0);
  const [startDate, setStartDate] = useState(getCurrentLocalDateTime());
  const [endDate, setEndDate] = useState("");
  const [isStarting, setIsStarting] = useState(false);

  useEffect(() => {
    if (!isOpen) return;
    const configuredId = initialConfig?.framework_id;
    const hasConfigured =
      configuredId &&
      activeFrameworks.some((fw) => fw.frameworkId === configuredId);
    if (hasConfigured) {
      setSelectedFrameworkId(configuredId);
    } else if (activeFrameworks.length === 1) {
      setSelectedFrameworkId(activeFrameworks[0].frameworkId);
    } else if (
      !activeFrameworks.some((fw) => fw.frameworkId === selectedFrameworkId)
    ) {
      setSelectedFrameworkId("");
    }
  }, [isOpen, initialConfig, activeFrameworks, selectedFrameworkId]);

  const selectedFramework = activeFrameworks.find(
    (fw) => fw.frameworkId === selectedFrameworkId
  );
  const frameworkOptions = activeFrameworks.map((fw) => ({
    value: fw.frameworkId,
    label: formatFrameworkOptionLabel(fw),
  }));
  const selectedFrameworkLabel = selectedFramework
    ? formatFrameworkOptionLabel(selectedFramework)
    : "Select an assigned LIVE framework";

  const handleStart = async (e) => {
    e.preventDefault();
    if (isRunning) return;
    const validationError =
      validateRequiredValue(selectedFrameworkId, "Framework / LIVE Package") ||
      validateRequiredValue(startDate, "Start date") ||
      validateRequiredValue(endDate, "End date") ||
      validateDateTimeOrder(startDate, endDate);
    if (validationError) {
      toast.error(validationError);
      return;
    }

    setIsStarting(true);
    try {
      const payload = {
        framework_id: selectedFrameworkId,
        scheduler_type: schedulerType,
        minutes: Number(minutes),
        hour: Number(hour),
        minute: Number(minute),
      };
      if (startDate) payload.start_date = new Date(startDate).toISOString();
      if (endDate) payload.end_date = new Date(endDate).toISOString();

      const res = await startEvidenceCollector(payload);
      toast.success(res.message || "Evidence Collector started successfully");
      if (onStatusChange) onStatusChange();
      onClose();
    } catch (error) {
      toast.error(error.message || "Failed to start Evidence Collector");
    } finally {
      setIsStarting(false);
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="p-0 overflow-hidden sm:max-w-lg">
        <ModalHeader
          icon="clock"
          title="Configure Evidence Collector"
          description="Configure how often VORA should automatically run evidence retrieval."
        />

        <form onSubmit={handleStart} className="flex flex-col">
          <div className="flex flex-col gap-4 p-2">
            <div className="space-y-1.5">
              <Label htmlFor="frameworkSelect">
                Framework / LIVE Package <span className="text-red-500">*</span>
              </Label>
              {activeFrameworks.length > 0 ? (
                <SelectDropdown
                  value={selectedFrameworkLabel}
                  options={frameworkOptions}
                  onChange={setSelectedFrameworkId}
                  matchTriggerWidth={true}
                  className="w-full justify-between font-normal text-sm h-10 px-3 border-input"
                />
              ) : (
                <div className="rounded border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs text-amber-700 dark:text-amber-300">
                  No active assigned LIVE deployment framework is available to
                  monitor.
                </div>
              )}
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="schedulerType">
                Schedule Type <span className="text-red-500">*</span>
              </Label>
              <SelectDropdown
                value={
                  schedulerType === "interval"
                    ? "Interval (Minutes)"
                    : "Daily (Time)"
                }
                options={[
                  { value: "interval", label: "Interval (Minutes)" },
                  { value: "daily", label: "Daily (Time)" },
                ]}
                onChange={setSchedulerType}
                matchTriggerWidth={true}
                className="w-full justify-between font-normal text-sm h-10 px-3 border-input"
              />
            </div>

            {schedulerType === "interval" && (
              <div className="space-y-1.5">
                <Label htmlFor="minutes">
                  Minutes <span className="text-red-500">*</span>
                </Label>
                <Input
                  id="minutes"
                  type="number"
                  leftIcon="clock"
                  min="1"
                  value={minutes}
                  onChange={(e) => setMinutes(e.target.value)}
                  required
                />
              </div>
            )}

            {schedulerType === "daily" && (
              <div className="grid grid-cols-2 gap-4">
                <div className="space-y-1.5">
                  <Label htmlFor="hour">
                    Hour (0-23) <span className="text-red-500">*</span>
                  </Label>
                  <Input
                    id="hour"
                    type="number"
                    leftIcon="clock"
                    min="0"
                    max="23"
                    value={hour}
                    onChange={(e) => setHour(e.target.value)}
                    required
                  />
                </div>
                <div className="space-y-1.5">
                  <Label htmlFor="minute">
                    Minute (0-59) <span className="text-red-500">*</span>
                  </Label>
                  <Input
                    id="minute"
                    type="number"
                    leftIcon="clock"
                    min="0"
                    max="59"
                    value={minute}
                    onChange={(e) => setMinute(e.target.value)}
                    required
                  />
                </div>
              </div>
            )}

            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-1.5">
                <Label htmlFor="startDate">
                  Start Date <span className="text-red-500">*</span>
                </Label>
                <Input
                  id="startDate"
                  type="datetime-local"
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                  required
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="endDate">
                  End Date <span className="text-red-500">*</span>
                </Label>
                <Input
                  id="endDate"
                  type="datetime-local"
                  value={endDate}
                  onChange={(e) => setEndDate(e.target.value)}
                  required
                />
              </div>
            </div>
          </div>

          <DialogFooter className="pt-4 border-t border-border p-2 flex items-center justify-end">
            <div className="flex gap-2">
              <Button
                type="button"
                variant="outline"
                onClick={onClose}
                disabled={isStarting}
              >
                Cancel
              </Button>
              <Button
                type="submit"
                disabled={
                  isStarting || activeFrameworks.length === 0 || isRunning
                }
              >
                {isStarting ? (
                  <>
                    <Icon
                      name="loader"
                      size="16px"
                      className="animate-spin mr-2"
                    />
                    Starting...
                  </>
                ) : (
                  <>
                    <Icon name="check" size="16px" className="mr-2" />
                    Start Monitoring
                  </>
                )}
              </Button>
            </div>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
