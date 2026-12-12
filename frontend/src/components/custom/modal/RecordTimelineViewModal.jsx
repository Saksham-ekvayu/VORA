/* eslint-disable react/prop-types */
import Icon from "@/components/custom/icon/Icon";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { ModalHeader } from "@/components/custom/modal";
import { cn } from "@/lib/utils";
import {
  LABELS,
  STATUS_ACTIVE,
  STATUS_APPROVED,
  STATUS_ASSIGNED,
  STATUS_INACTIVE,
  STATUS_PENDING,
  STATUS_REJECTED,
  STATUS_REVOKED,
} from "@/utils/commonUtils";

const SUBSCRIPTION_STATUS_CLASSES = {
  active:
    "bg-emerald-100 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-400",
  expired: "bg-rose-100 text-rose-700 dark:bg-rose-950/50 dark:text-rose-400",
  revoked: "bg-rose-100 text-rose-700 dark:bg-rose-950/50 dark:text-rose-400",
  scheduled:
    "bg-amber-100 text-amber-700 dark:bg-amber-950/50 dark:text-amber-400",
  incomplete:
    "bg-amber-100 text-amber-700 dark:bg-amber-950/50 dark:text-amber-400",
};

/**
 * RecordTimelineViewModal - Reusable modal to view entity details and lifecycle history timeline.
 *
 * @param {boolean} isOpen - Dialog state
 * @param {Function} onClose - Close handler
 * @param {string} title - Modal title
 * @param {string} icon - Header icon name
 * @param {string} recordId - Unique identifier of the record
 * @param {string} status - Current status of the record
 * @param {Object} statusConfigs - Custom color/icon configurations for status values
 * @param {Array} infoItems - Array of { label, value, icon } displayed in the header bar
 * @param {Object} leftEntity - Configuration of the left metadata card (e.g. Expert or Organization)
 *    { title, icon, name, email, role }
 * @param {Object} rightEntity - Configuration of the right metadata card (e.g. Framework or Category)
 *    { title, icon, name, code, version, isActive }
 * @param {string} description - Brief paragraph description displayed below cards
 * @param {Array} timelineEvents - Array of events displayed in the timeline:
 *    { title, date, actor, email, reason, icon, color, bgColor }
 * @param {Array} timestamps - Array of timestamps displayed at the bottom:
 *    { label, date }
 */
export default function RecordTimelineViewModal({
  isOpen = true,
  onClose,
  title,
  icon = "eye",
  recordId,
  status,
  statusConfigs = {},
  infoItems = [],
  leftEntity = {},
  rightEntity = {},
  description,
  timelineEvents = [],
  timestamps = [],
  subscriptionInfo,
}) {
  const defaultStatusConfigs = {
    approved: {
      bg: "bg-emerald-50 dark:bg-emerald-950/30",
      text: "text-emerald-700 dark:text-emerald-400",
      border: "border-emerald-200 dark:border-emerald-800",
      icon: "verified",
      label: LABELS[STATUS_APPROVED],
    },
    assigned: {
      bg: "bg-emerald-50 dark:bg-emerald-950/30",
      text: "text-emerald-700 dark:text-emerald-400",
      border: "border-emerald-200 dark:border-emerald-800",
      icon: "verified",
      label: LABELS[STATUS_ASSIGNED],
    },
    rejected: {
      bg: "bg-rose-50 dark:bg-rose-950/30",
      text: "text-rose-700 dark:text-rose-400",
      border: "border-rose-200 dark:border-rose-800",
      icon: "close-circle",
      label: LABELS[STATUS_REJECTED],
    },
    revoked: {
      bg: "bg-orange-50 dark:bg-orange-950/30",
      text: "text-orange-700 dark:text-orange-400",
      border: "border-orange-200 dark:border-orange-800",
      icon: "alert-circle",
      label: LABELS[STATUS_REVOKED],
    },
    pending: {
      bg: "bg-amber-50 dark:bg-amber-950/30",
      text: "text-amber-700 dark:text-amber-400",
      border: "border-amber-200 dark:border-amber-800",
      icon: "clock",
      label: LABELS[STATUS_PENDING],
    },
  };

  const currentStatusConfig =
    statusConfigs[status] ||
    defaultStatusConfigs[status] ||
    defaultStatusConfigs.pending;
  const subscriptionStatus = subscriptionInfo?.status || "active";
  const subscriptionStatusClass =
    SUBSCRIPTION_STATUS_CLASSES[subscriptionStatus] ||
    SUBSCRIPTION_STATUS_CLASSES.active;

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="lg:max-w-3xl p-0 gap-0 overflow-hidden">
        <ModalHeader
          icon={icon}
          title={title}
          description="View detailed record information"
        />

        {/* Quick Info Bar */}
        <div className="relative bg-primary/90 px-5 py-2 flex flex-wrap items-center gap-3 text-xs text-white/90">
          {recordId && (
            <div className="flex items-center gap-1.5 bg-white/5 px-2 py-1 rounded">
              <span className="text-white/70 text-[10px] font-medium">ID:</span>
              <span className="font-mono font-medium text-white/90">
                {recordId.slice(-8)}
              </span>
            </div>
          )}

          {infoItems.map((item) => (
            <div
              key={item.label}
              className="flex items-center gap-1.5 bg-white/5 px-2 py-1 rounded"
            >
              {item.icon && (
                <Icon name={item.icon} size="12px" className="text-white/60" />
              )}
              <span className="text-white/70 text-[10px] font-medium">
                {item.label}:
              </span>
              <span className="font-medium text-white/90">{item.value}</span>
            </div>
          ))}

          <div
            className={cn(
              "px-3 py-1 rounded border backdrop-blur-sm ml-auto",
              currentStatusConfig.bg,
              currentStatusConfig.border,
              currentStatusConfig.text
            )}
          >
            <div className="flex items-center gap-1.5">
              <Icon name={currentStatusConfig.icon} size="12px" />
              <span className="text-xs font-medium">
                {currentStatusConfig.label}
              </span>
            </div>
          </div>
        </div>

        {/* Scrollable Content */}
        <div className="p-4 space-y-4 overflow-y-auto sidebar-scroll max-h-[60vh]">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {/* Left Card */}
            {leftEntity.name && (
              <div className="bg-card rounded border p-3">
                <div className="flex items-start gap-2">
                  <div className="p-1.5 rounded bg-primary/10 text-primary shrink-0 flex items-center justify-center">
                    <Icon name={leftEntity.icon || "user"} size="16px" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-[10px] font-medium text-muted-foreground">
                      {leftEntity.title}
                    </p>
                    <h4 className="font-semibold text-foreground text-sm truncate">
                      {leftEntity.name}
                    </h4>
                    {leftEntity.email && (
                      <p className="text-xs text-muted-foreground truncate">
                        {leftEntity.email}
                      </p>
                    )}
                  </div>
                </div>
              </div>
            )}

            {/* Right Card */}
            {rightEntity.name && (
              <div className="bg-card rounded border p-3">
                <div className="flex items-start gap-2">
                  <div className="p-1.5 rounded bg-secondary/10 text-secondary shrink-0 flex items-center justify-center">
                    <Icon name={rightEntity.icon || "security"} size="16px" />
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className="text-[10px] font-medium text-muted-foreground">
                      {rightEntity.title}
                    </p>
                    <h4 className="font-semibold text-foreground text-sm truncate">
                      {rightEntity.name}
                    </h4>
                    <div className="flex items-center gap-2 mt-1 flex-wrap">
                      {rightEntity.code && (
                        <span className="text-[10px] font-mono bg-muted px-1.5 py-0.5 rounded">
                          {rightEntity.code}
                        </span>
                      )}
                      {rightEntity.version && (
                        <span className="text-[10px] bg-muted px-1.5 py-0.5 rounded text-muted-foreground">
                          version: {rightEntity.version}
                        </span>
                      )}
                      {rightEntity.isActive !== undefined && (
                        <span
                          className={cn(
                            "text-[10px] px-1.5 py-0.5 rounded font-medium",
                            rightEntity.isActive
                              ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-400"
                              : "bg-rose-100 text-rose-700 dark:bg-rose-950/50 dark:text-rose-400"
                          )}
                        >
                          {rightEntity.isActive
                            ? LABELS[STATUS_ACTIVE]
                            : LABELS[STATUS_INACTIVE]}
                        </span>
                      )}
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>

          {subscriptionInfo && (
            <div className="bg-card rounded border overflow-hidden">
              <div className="px-3 py-2 border-b bg-muted/30 flex items-center justify-between gap-3">
                <div className="flex items-center gap-1.5">
                  <Icon name="clock" size="14px" className="text-primary" />
                  <h3 className="text-sm font-semibold text-foreground">
                    Subscription
                  </h3>
                </div>
                <span
                  className={cn(
                    "rounded px-2.5 py-1 text-xs font-medium capitalize",
                    subscriptionStatusClass
                  )}
                >
                  {subscriptionStatus}
                </span>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 p-3">
                <div>
                  <p className="text-[10px] font-medium text-muted-foreground">
                    Starts
                  </p>
                  <p className="text-sm font-medium">
                    {formatDateWithMonthNameAndTime(subscriptionInfo.startsAt)}
                  </p>
                </div>
                <div>
                  <p className="text-[10px] font-medium text-muted-foreground">
                    Ends (exclusive)
                  </p>
                  <p className="text-sm font-medium">
                    {formatDateWithMonthNameAndTime(subscriptionInfo.endsAt)}
                  </p>
                </div>
                {!subscriptionInfo.startsAt && !subscriptionInfo.endsAt && (
                  <p className="sm:col-span-2 text-xs text-muted-foreground">
                    Legacy assignment; no subscription dates are set.
                  </p>
                )}
              </div>
              {subscriptionInfo.history &&
                subscriptionInfo.history.length > 0 && (
                  <div className="border-t px-3 py-2.5 bg-muted/15 space-y-2">
                    <p className="text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
                      Subscription Renewal History (
                      {subscriptionInfo.history.length})
                    </p>
                    <div className="space-y-1.5">
                      {[...subscriptionInfo.history]
                        .map((term, originalIdx) => ({
                          term,
                          termNumber: originalIdx + 1,
                        }))
                        .reverse()
                        .map(({ term, termNumber }) => (
                          <div
                            key={`${term.startsAt || "s"}-${term.endsAt || "e"}-${termNumber}`}
                            className="flex flex-col sm:flex-row sm:items-center justify-between gap-1.5 text-xs p-2 rounded bg-background border text-muted-foreground"
                          >
                            <div className="flex items-center gap-1.5">
                              <Icon
                                name="history"
                                size="12px"
                                className="text-primary/70 shrink-0"
                              />
                              <span className="font-medium text-foreground">
                                Term #{termNumber}:
                              </span>
                              <span>
                                {term.startsAt
                                  ? formatDateWithMonthNameAndTime(
                                      term.startsAt
                                    )
                                  : "N/A"}{" "}
                                →{" "}
                                {term.endsAt
                                  ? formatDateWithMonthNameAndTime(term.endsAt)
                                  : "N/A"}
                              </span>
                            </div>
                            {term.reason ? (
                              <span
                                className="text-[11px] text-muted-foreground bg-muted/40 px-2 py-0.5 rounded border border-border/50 truncate max-w-xs"
                                title={term.reason}
                              >
                                Note: {term.reason}
                              </span>
                            ) : null}
                          </div>
                        ))}
                    </div>
                  </div>
                )}
            </div>
          )}

          {/* Description */}
          {description && (
            <div className="bg-card rounded border p-3">
              <p className="text-xs text-muted-foreground leading-relaxed">
                {description}
              </p>
            </div>
          )}

          {/* Timeline events */}
          {timelineEvents.length > 0 && (
            <div className="bg-card rounded border overflow-hidden">
              <div className="px-3 py-2 border-b bg-muted/30">
                <div className="flex items-center gap-1.5">
                  <Icon name="activity" size="14px" className="text-primary" />
                  <h3 className="text-sm font-semibold text-foreground">
                    Timeline
                  </h3>
                </div>
              </div>
              <div className="p-3">
                <div className="relative">
                  <div className="absolute left-4 top-2 bottom-2 w-0.5 bg-border/60" />
                  <div className="space-y-3">
                    {timelineEvents.map((event, idx) => (
                      <div
                        key={event.id || `${event.title}-${idx}`}
                        className="relative flex gap-3"
                      >
                        <div
                          className={cn(
                            "relative z-10 w-7 h-7 rounded flex items-center justify-center shrink-0 border border-background",
                            event.bgColor || "bg-muted"
                          )}
                        >
                          <Icon
                            name={event.icon || "circle"}
                            size="12px"
                            className={event.color || "text-muted-foreground"}
                          />
                        </div>
                        <div className="flex-1 pb-2">
                          <div className="flex flex-wrap items-center gap-2 mb-0.5">
                            <span className="text-xs font-medium text-foreground">
                              {event.title}
                            </span>
                            {event.date && (
                              <span className="text-[10px] text-muted-foreground">
                                {formatDateWithMonthNameAndTime(event.date)}
                              </span>
                            )}
                          </div>
                          <div className="bg-muted/30 rounded p-2 border">
                            {event.actor && (
                              <div className="flex items-center gap-1.5 text-xs">
                                <Icon
                                  name="user"
                                  size="10px"
                                  className="text-muted-foreground"
                                />
                                <span className="font-medium text-foreground text-xs">
                                  {event.actor}
                                </span>
                                {event.email && (
                                  <span className="text-[10px] text-muted-foreground truncate max-w-37.5">
                                    {event.email}
                                  </span>
                                )}
                              </div>
                            )}
                            {event.reason && (
                              <div className="mt-1.5 text-[10px] text-muted-foreground bg-background/50 p-1.5 rounded border">
                                <span className="font-medium text-foreground">
                                  Reason:{" "}
                                </span>
                                {event.reason}
                              </div>
                            )}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Timestamps */}
          {timestamps.length > 0 && (
            <div className="bg-card rounded border p-3">
              <div className="flex items-center gap-1.5 mb-2 border-b pb-1.5 text-muted-foreground">
                <Icon name="clock" size="12px" />
                <h3 className="text-sm font-semibold text-foreground">
                  Record Dates
                </h3>
              </div>
              <dl className="space-y-1.5">
                {timestamps.map(
                  (ts) =>
                    ts.date && (
                      <div
                        key={ts.label}
                        className="flex justify-between text-xs"
                      >
                        <dt className="text-muted-foreground">{ts.label}</dt>
                        <dd className="text-foreground">
                          {formatDateWithMonthNameAndTime(ts.date)}
                        </dd>
                      </div>
                    )
                )}
              </dl>
            </div>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
}
