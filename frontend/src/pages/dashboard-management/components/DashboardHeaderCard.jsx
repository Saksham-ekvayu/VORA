import CardWrapper from "@/components/custom/CardWrapper";
import LiveClock from "@/components/custom/LiveClock";
import { getRoleLabel } from "@/utils/commonUtils";
import DateFilter from "./DateFilter";

/**
 * Shared dashboard header card combining the greeting/title slot with LiveClock and DateFilter.
 */
export default function DashboardHeaderCard({
  user,
  left,
  datePreset,
  startDate,
  endDate,
  onDateChange,
  children,
}) {
  const defaultLeft = (
    <>
      Welcome, {user?.name}
      <span className="text-sm ml-1">
        ({user?.role && getRoleLabel(user.role)})
      </span>{" "}
      👋
    </>
  );

  return (
    <CardWrapper
      left={left ?? defaultLeft}
      right={
        <div className="flex items-center gap-4">
          <LiveClock />
          <DateFilter
            value={datePreset}
            startDate={startDate}
            endDate={endDate}
            onChange={onDateChange}
          />
        </div>
      }
    >
      {children}
    </CardWrapper>
  );
}
