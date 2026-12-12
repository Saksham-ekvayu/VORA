import { useEffect, useRef } from "react";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { getCurrentLocalDateTime } from "@/utils/subscriptionPeriod";

/* eslint-disable react/prop-types */
export default function SubscriptionPeriodFields({ start, end, onChange }) {
  const endInputRef = useRef(null);
  const currentStart = start || getCurrentLocalDateTime();

  useEffect(() => {
    const timer = setTimeout(() => {
      endInputRef.current?.focus();
    }, 0);
    return () => clearTimeout(timer);
  }, []);

  useEffect(() => {
    const interval = setInterval(() => {
      onChange?.("start", getCurrentLocalDateTime());
    }, 15_000);
    return () => clearInterval(interval);
  }, [onChange]);

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 p-3 border border-border rounded">
      <Label className="text-sm flex flex-col items-start">
        <span className="font-medium">
          Subscription starts <span className="text-destructive">*</span>
        </span>
        <Input
          type="datetime-local"
          value={currentStart}
          onChange={(event) => onChange("start", event.target.value)}
          className="w-full rounded border border-input bg-background px-3 py-2"
          required
          readOnly
          tabIndex={-1}
        />
      </Label>
      <Label className="text-sm flex flex-col items-start">
        <span className="font-medium">
          Subscription ends <span className="text-destructive">*</span>{" "}
        </span>
        <Input
          ref={endInputRef}
          type="datetime-local"
          value={end}
          min={currentStart}
          onChange={(event) => onChange("end", event.target.value)}
          className="w-full rounded border border-input bg-background px-3 py-2"
          required
        />
      </Label>
    </div>
  );
}
