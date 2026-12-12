/* eslint-disable react/prop-types */

import {
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from "@/components/ui/dialog";
import Icon from "../icon/Icon";
import SearchInput from "../SearchInput";

/**
 * Reusable Modal Header Component
 * Eliminates duplication across 40+ modal files
 */
export default function ModalHeader({
  icon,
  title,
  description,
  className = "",
  globalSearch,
  setGlobalSearch,
  isGlobalSearch = false,
  placeholder = "Search...",
}) {
  return (
    <DialogHeader
      className={`flex flex-row items-center justify-between bg-linear-to-br from-primary to-primary/80 text-white py-2 ${className}`}
    >
      <div className="flex items-center justify-between gap-3 w-full">
        <div className="flex items-center gap-3 w-full">
          {icon && (
            <div className="w-10 h-10 shrink-0 rounded bg-white/30 flex items-center justify-center border border-white/20">
              <Icon name={icon} size="24px" className="text-white" />
            </div>
          )}

          <div className="w-full">
            <DialogTitle className="text-xl font-bold text-white drop-shadow-sm">
              {title}
            </DialogTitle>
            {description && (
              <DialogDescription className="text-white text-xs max-w-[90%] ">
                {description}
              </DialogDescription>
            )}
          </div>
        </div>
        {isGlobalSearch && (
          <div className="shrink-0 pr-10">
            <SearchInput
              value={globalSearch}
              onChange={setGlobalSearch}
              onClear={() => setGlobalSearch("")}
              placeholder={placeholder}
              className="w-70 h-8 text-xs bg-background"
            />
          </div>
        )}
      </div>
    </DialogHeader>
  );
}
