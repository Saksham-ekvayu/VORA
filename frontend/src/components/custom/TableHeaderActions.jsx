/* eslint-disable react/prop-types */
import { Button } from "../ui/button";
import Icon from "./icon/Icon";
import { cn } from "@/lib/utils";
import SelectDropdown from "./SelectDropdown";

/**
 * Reusable TableHeaderActions component to render custom buttons or dropdowns
 * in tables or card grids.
 *
 * @param {object} props
 * @param {Array} props.actions - Array of action config objects
 */
export default function TableHeaderActions({ actions = [] }) {
  if (!actions) return null;

  return actions
    .flat()
    .filter(Boolean)
    .map((action) => {
      if (action.type === "dropdown") {
        return (
          <SelectDropdown
            key={`header-dropdown-${action.label}`}
            value={action.label}
            options={action.options.map((opt) => ({
              value: opt.label, // use label as value just for matching
              label: opt.label,
              separatorBefore: opt.separatorBefore, // pass through so SelectDropdown renders separator + item
              colorClass:
                "capitalize cursor-pointer dark:focus:bg-gray-700 dark:focus:text-white",
            }))}
            onChange={(selectedLabel) => {
              const matchedOption = action.options.find(
                (opt) => opt.label === selectedLabel
              );
              matchedOption?.onClick?.();
            }}
            matchTriggerWidth={true}
            className={cn(
              "justify-between border-border dark:border-gray-600 dark:hover:border-gray-500 dark:bg-gray-800 text-muted-foreground dark:hover:bg-gray-700 font-medium h-8",
              action.triggerClassName || "w-32"
            )}
          />
        );
      }

      if (action.type === "button") {
        return (
          <Button
            key={`header-btn-${action.label}`}
            size={action.size || "sm"}
            variant={action.variant || "default"}
            onClick={action.onClick}
            disabled={action.disabled}
            className={cn(
              "flex items-center gap-2 font-bold transition-all h-8",
              action.className
            )}
          >
            {action.icon && <Icon name={action.icon} size="18px" />}
            {action.label}
          </Button>
        );
      }

      return null;
    });
}
