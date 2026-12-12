import { lazy, useState, useEffect, useRef } from "react";
import { useQuery } from "@tanstack/react-query";
import { queryKeys } from "@/lib/queryKeys";

import { toast } from "sonner";
import { useAuth } from "@/context/authContext/useAuth";
import {
  canManageEvidenceCollector,
  LABELS,
  STATUS_RUNNING,
} from "@/utils/commonUtils";
import { useNavigate } from "react-router-dom";
import { ROUTES } from "@/routes/constants/route.constant";
import Icon from "@/components/custom/icon/Icon";
import CustomBadge from "@/components/custom/CustomBadge";
import { useHeaderTitle } from "@/hooks/useHeaderTitle";
import { Button } from "@/components/ui/button";
import { ScrollArea } from "@/components/ui/scroll-area";
import { cn } from "@/lib/utils";
import LazyBoundary from "@/components/custom/LazyBoundary";
import EvidenceLockBanner from "./components/EvidenceLockBanner";

const SystemSchedulerModal = lazy(
  () => import("./components/EvidenceCollectorModal")
);
import {
  getEvidenceCollectorAccessStatus,
  stopEvidenceCollector,
  getEvidenceCollectorStatusWS,
  getEvidenceCollectorLiveLogsWS,
} from "@/services/evidenceCollectorService";
import { useWebSocket } from "@/hooks/useWebSocket";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import CardWrapper from "../../components/custom/CardWrapper";
import PageTitle from "@/components/custom/PageTitle";

function getLockTitle(reason) {
  if (reason === "expired") return "Subscription Expired — Operations Locked";
  if (reason === "revoked")
    return "Framework Assignment Revoked — Operations Locked";
  if (reason === "no_assigned_framework")
    return "No Assigned Framework — Operations Disabled";
  return "Evidence Collector Locked";
}

function getLogLineColor(log) {
  const lower = String(log || "").toLowerCase();
  if (lower.includes("error") || lower.includes("failed")) {
    return "text-red-500 font-medium";
  }
  if (lower.includes("success")) return "text-emerald-500 font-medium";
  if (String(log).includes("LIVE package found"))
    return "text-blue-500 font-medium";
  if (String(log).includes("Source paths:")) return "text-amber-600";
  return "text-foreground/85";
}

function getSchedulerFrameworkLabel(schedulerStatus) {
  const name =
    schedulerStatus?.framework_name || schedulerStatus?.config?.framework_name;
  if (!name) return "";
  const fwVersion =
    schedulerStatus?.framework_version ||
    schedulerStatus?.config?.framework_version;
  const pkgVersion =
    schedulerStatus?.package_version ||
    schedulerStatus?.config?.package_version;
  const baseName = fwVersion ? `${name} (${fwVersion})` : name;
  return pkgVersion ? `${baseName} - v${pkgVersion}` : baseName;
}

export default function EvidenceCollectorMonitoring() {
  const { user } = useAuth();
  const canManage = canManageEvidenceCollector(user?.role);
  useHeaderTitle("monitoring", "Evidence Collector");
  const navigate = useNavigate();

  const [isSchedulerModalOpen, setIsSchedulerModalOpen] = useState(false);
  const [schedulerStatus, setSchedulerStatus] = useState(null);
  const [isFetchingSchedulerStatus, setIsFetchingSchedulerStatus] =
    useState(false);

  const [logs, setLogs] = useState([]);
  const [isDownloadingLogs, setIsDownloadingLogs] = useState(false);
  const [isStopping, setIsStopping] = useState(false);
  const scrollRef = useRef(null);

  const { data: accessStatus = null } = useQuery({
    queryKey: queryKeys.evidenceCollector.monitoring(),
    queryFn: async () => {
      try {
        const res = await getEvidenceCollectorAccessStatus();
        return res?.data || null;
      } catch {
        return null;
      }
    },
  });

  const isOperationsLocked = Boolean(
    accessStatus && !accessStatus.hasActiveFramework
  );
  const lockTitle = getLockTitle(accessStatus?.reason);

  // Fetch Status via WebSocket
  const { isConnected: isStatusConnected } = useWebSocket(
    getEvidenceCollectorStatusWS,
    {
      onMessage: (data) => {
        setSchedulerStatus(data);
        setIsFetchingSchedulerStatus(false);
      },
    }
  );

  useEffect(() => {
    // If connection drops, mark as not running
    if (!isStatusConnected && schedulerStatus?.running) {
      setSchedulerStatus({ running: false });
    }
    // Handle initial state
    if (isStatusConnected) {
      setIsFetchingSchedulerStatus(false);
    }
  }, [isStatusConnected, schedulerStatus?.running]);

  const handleDownloadLogs = async () => {
    if (logs.length === 0 || isDownloadingLogs) return;

    setIsDownloadingLogs(true);
    await new Promise((resolve) => {
      requestAnimationFrame(resolve);
    });

    try {
      const logContent = logs
        .map((log, index) => `[${String(index + 1).padStart(3, "0")}] ${log}`)
        .join("\n");
      const blob = new Blob([logContent], { type: "text/plain;charset=utf-8" });
      const downloadUrl = URL.createObjectURL(blob);
      const link = document.createElement("a");
      const timestamp = new Date().toISOString().replace(/[.:]/g, "-");

      link.href = downloadUrl;
      link.download = `system-scheduler-logs-${timestamp}.txt`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(downloadUrl);
    } finally {
      setIsDownloadingLogs(false);
    }
  };

  const handleStop = async () => {
    setIsStopping(true);
    try {
      const res = await stopEvidenceCollector();
      toast.success(res.message || "Evidence Collector stopped successfully");
    } catch (error) {
      toast.error(error.message || "Failed to stop Evidence Collector");
    } finally {
      setIsStopping(false);
    }
  };

  // Fetch Live Logs via WebSocket
  useWebSocket(getEvidenceCollectorLiveLogsWS, {
    enabled: Boolean(schedulerStatus?.running),
    onMessage: (data) => {
      if (data?.status && Array.isArray(data.logs)) {
        setLogs(data.logs);
      }
    },
  });

  // Auto-scroll to bottom of logs
  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollIntoView({ behavior: "smooth" });
    }
  }, [logs]);

  let schedulerStatusColor = "gray";
  if (isFetchingSchedulerStatus) {
    schedulerStatusColor = "yellow";
  } else if (schedulerStatus?.running) {
    schedulerStatusColor = "emerald";
  }

  let schedulerStatusLabel = "Stopped";
  if (isFetchingSchedulerStatus) {
    schedulerStatusLabel = "Checking...";
  } else if (schedulerStatus?.running) {
    schedulerStatusLabel = LABELS[STATUS_RUNNING];
  }

  let collectorConfigTitle;
  if (isOperationsLocked) {
    collectorConfigTitle = accessStatus?.message;
  } else if (schedulerStatus?.running) {
    collectorConfigTitle =
      "Stop the running Evidence Collector before starting a new schedule.";
  }

  return (
    <div className="space-y-4 my-2">
      <PageTitle title="Evidence Collector Monitoring" />
      <CardWrapper
        left={
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded bg-primary/10 flex items-center justify-center">
              <Icon name="activity" size="22px" className="text-primary" />
            </div>
            <div className="flex flex-col">
              <h2 className="text-sm font-semibold text-foreground">
                Evidence Collector
              </h2>
              <p className="text-xs text-muted-foreground">
                Live monitoring and logs for the Evidence Collector.
              </p>
            </div>
          </div>
        }
        right={
          <div className="flex items-center gap-2 flex-wrap">
            <CustomBadge
              label={schedulerStatusLabel}
              color={schedulerStatusColor}
              size="md"
              animateDot={
                schedulerStatus?.running && !isFetchingSchedulerStatus
              }
              className="h-8"
            />

            {/* Download Logs — only when logs exist */}
            {logs.length > 0 && (
              <Button
                variant="outline"
                size="sm"
                onClick={handleDownloadLogs}
                disabled={isDownloadingLogs}
                className="text-xs font-medium h-8 border-border bg-accent hover:border-primary hover:bg-primary/10 gap-1.5"
                title="Download all logs as a text file"
              >
                <Icon
                  name="download"
                  size="14px"
                  className={cn(
                    "shrink-0",
                    isDownloadingLogs && "animate-spin"
                  )}
                />
                {isDownloadingLogs ? "Preparing..." : "Download Logs"}
              </Button>
            )}

            {canManage && (
              <Button
                variant="outline"
                size="sm"
                disabled={
                  isOperationsLocked || Boolean(schedulerStatus?.running)
                }
                title={collectorConfigTitle}
                onClick={() => {
                  if (!isOperationsLocked && !schedulerStatus?.running) {
                    setIsSchedulerModalOpen(true);
                  }
                }}
                className="text-xs font-medium h-8 border-border bg-accent hover:border-primary hover:bg-primary/10"
              >
                <Icon name="clock" size="14px" className="mr-1" />
                Collector Config
              </Button>
            )}

            {canManage && schedulerStatus?.running && (
              <Button
                variant="default"
                size="sm"
                onClick={handleStop}
                disabled={isStopping}
                className="text-xs font-medium h-8 bg-red-600 hover:bg-red-700 text-white"
              >
                <Icon
                  name="close"
                  size="14px"
                  className={cn("mr-1.5", isStopping && "animate-spin")}
                />
                {isStopping ? "Stopping..." : "Stop Server"}
              </Button>
            )}

            <Button
              variant="outline"
              size="sm"
              disabled={isOperationsLocked}
              title={isOperationsLocked ? accessStatus?.message : undefined}
              onClick={() => void navigate(ROUTES.evidenceCollector.setup)}
              className="text-xs font-medium h-8 border-border bg-accent hover:border-primary hover:bg-primary/10"
            >
              <Icon name="settings" size="14px" className="mr-1" />
              Monitoring Setup
            </Button>
          </div>
        }
      >
        {isOperationsLocked && (
          <EvidenceLockBanner
            title={lockTitle}
            message={accessStatus?.message}
            endsAt={accessStatus?.subscriptionEndsAt}
            className="mb-3"
          />
        )}
        {schedulerStatus?.running && schedulerStatus?.config && (
          <div className="mb-2 px-3 py-1.5 rounded border border-border bg-muted/30 text-xs text-muted-foreground flex flex-wrap items-center gap-x-4 gap-y-1 font-medium">
            {getSchedulerFrameworkLabel(schedulerStatus) && (
              <span>
                Framework: {getSchedulerFrameworkLabel(schedulerStatus)}
              </span>
            )}
            {schedulerStatus.config.scheduler_type === "interval" ? (
              <span>Interval: {schedulerStatus.config.minutes} min</span>
            ) : (
              <span>
                Daily at: {String(schedulerStatus.config.hour).padStart(2, "0")}
                :{String(schedulerStatus.config.minute).padStart(2, "0")}
              </span>
            )}
            {schedulerStatus.config.start_date && (
              <span>
                Start:{" "}
                {formatDateWithMonthNameAndTime(
                  schedulerStatus.config.start_date
                )}
              </span>
            )}
            {schedulerStatus.config.end_date && (
              <span>
                End:{" "}
                {formatDateWithMonthNameAndTime(
                  schedulerStatus.config.end_date
                )}
              </span>
            )}
          </div>
        )}
        {/* Logs area — directly inside CardWrapper, no inner card */}
        <ScrollArea
          className={cn(
            "w-full bg-muted/20 transition-all duration-300 rounded",
            logs.length === 0 ? "h-32" : "h-[63vh] min-h-50"
          )}
        >
          {logs.length === 0 ? (
            <div className="h-32 flex items-center justify-center text-muted-foreground italic font-mono text-base">
              No logs available.
            </div>
          ) : (
            <div className="p-4 font-mono text-[13px] flex flex-col gap-1.5">
              {logs.map((log, idx) => {
                const textColor = getLogLineColor(log);

                return (
                  <div
                    key={`evidence-log-${idx}-${typeof log === "string" ? log.slice(0, 30) : ""}`}
                    className={cn(
                      "py-0.5 border-b border-border/40 wrap-break-word leading-relaxed",
                      textColor
                    )}
                  >
                    <span className="text-muted-foreground/60 mr-3 select-none">
                      [{String(idx + 1).padStart(3, "0")}]
                    </span>
                    {log}
                  </div>
                );
              })}
              <div ref={scrollRef} />
            </div>
          )}
        </ScrollArea>
      </CardWrapper>

      {canManage && isSchedulerModalOpen && (
        <LazyBoundary fallback={null}>
          <SystemSchedulerModal
            isOpen={isSchedulerModalOpen}
            onClose={() => setIsSchedulerModalOpen(false)}
            initialConfig={schedulerStatus?.config}
            frameworks={accessStatus?.frameworks || []}
            isRunning={Boolean(schedulerStatus?.running)}
          />
        </LazyBoundary>
      )}
    </div>
  );
}
