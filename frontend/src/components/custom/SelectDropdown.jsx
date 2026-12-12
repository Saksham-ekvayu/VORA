import { Button } from "@/components/ui/button";
import Icon from "@/components/custom/icon/Icon";
import SearchInput from "@/components/custom/SearchInput";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import React from "react";

export default function SelectDropdown({
  value,
  options = [],
  onChange,
  disabled = false,
  placeholder = "Select...",
  className = "",
  showAllOption = false,
  allOptionLabel = "All",
  allOptionValue = "All",
  align = "end",
  matchTriggerWidth = false,
  valueColorClass = "",
  customTrigger = null,
  contentClassName = "",
  searchInputProps = null,
  emptyMessage = "",
  preserveValueCase = false,
}) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild disabled={disabled}>
        {customTrigger ?? (
          <Button
            variant="outline"
            className={`flex items-center justify-between text-muted-foreground ${className}`}
          >
            <span
              className={`truncate ${preserveValueCase ? "" : "capitalize"} ${valueColorClass}`}
            >
              {value === allOptionValue ? allOptionLabel : value || placeholder}
            </span>
            <Icon name="chevron-down" size="14px" className="opacity-50 ml-2" />
          </Button>
        )}
      </DropdownMenuTrigger>
      <DropdownMenuContent
        align={align}
        style={
          matchTriggerWidth
            ? {
                width: "var(--radix-dropdown-menu-trigger-width)",
                minWidth: "auto",
              }
            : undefined
        }
        className={` ${matchTriggerWidth ? "" : "w-fit"} ${contentClassName}`}
      >
        {searchInputProps && (
          <div className="p-2">
            <SearchInput
              {...searchInputProps}
              onKeyDown={(event) => event.stopPropagation()}
            />
            <DropdownMenuSeparator className="-mx-2 mb-0 mt-2" />
          </div>
        )}
        {showAllOption && (
          <>
            <DropdownMenuItem
              onClick={() => onChange(allOptionValue)}
              className="text-xs"
            >
              {allOptionLabel}
            </DropdownMenuItem>
            <DropdownMenuSeparator />
          </>
        )}
        {emptyMessage && options.length === 0 && (
          <div className="px-3 py-2 text-xs text-muted-foreground">
            {emptyMessage}
          </div>
        )}
        {options.map((opt) => {
          const isSelected =
            String(opt.value) === String(value) || opt.label === value;

          return (
            <React.Fragment key={opt.key ?? opt.value}>
              {opt.separatorBefore && <DropdownMenuSeparator />}
              {opt.isSeparator ? (
                <DropdownMenuSeparator />
              ) : (
                <DropdownMenuItem
                  onClick={() => onChange(opt.value)}
                  className={`text-xs flex items-center justify-between gap-2 cursor-pointer ${
                    isSelected
                      ? "bg-primary/10 text-primary font-semibold"
                      : opt.colorClass || ""
                  }`}
                >
                  <div className="flex-1 min-w-0">
                    {opt.customContent ?? (
                      <span className="truncate block">{opt.label}</span>
                    )}
                  </div>
                  {isSelected && (
                    <Icon
                      name="check"
                      size="14px"
                      className="text-primary shrink-0"
                    />
                  )}
                </DropdownMenuItem>
              )}
            </React.Fragment>
          );
        })}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
