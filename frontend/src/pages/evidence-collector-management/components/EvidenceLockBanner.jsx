/* eslint-disable react/prop-types */
import Icon from "@/components/custom/icon/Icon";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";

export default function EvidenceLockBanner({
  title,
  message,
  endsAt = null,
  className = "",
}) {
  return (
    <div
      className={`flex flex-col sm:flex-row sm:items-center justify-between gap-2 px-4 py-3 rounded border bg-red-500/10 border-red-500/30 dark:text-red-300 text-xs ${className}`}
    >
      <div className="flex items-center gap-2">
        <Icon
          name="warning"
          size="16px"
          className="text-red-600 dark:text-red-400 shrink-0"
        />
        <div>
          <span className="font-bold text-red-700 dark:text-red-400 block">
            {title}
          </span>
          <span className="text-[11px] text-muted-foreground">{message}</span>
        </div>
      </div>
      {endsAt && (
        <div className="shrink-0 text-right text-[11px] text-muted-foreground">
          <span>Expired on: </span>
          <span className="font-semibold text-foreground">
            {formatDateWithMonthNameAndTime(endsAt)}
          </span>
        </div>
      )}
    </div>
  );
}
