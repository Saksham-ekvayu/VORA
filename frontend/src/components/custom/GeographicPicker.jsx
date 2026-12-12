/* eslint-disable react/prop-types */

import { useEffect, useMemo, useState } from "react";
import Icon from "@/components/custom/icon/Icon";

import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import {
  Command,
  CommandEmpty,
  CommandGroup,
  CommandInput,
  CommandItem,
  CommandList,
} from "@/components/ui/command";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";

const DEFAULT_GEO_ICONS = {
  country: "globe",
  state: "map-pin",
  city: "building-2",
};

let geoModuleCache = null;
let geoModulePromise = null;

function loadGeoModule() {
  if (geoModuleCache) {
    return Promise.resolve(geoModuleCache);
  }
  if (!geoModulePromise) {
    geoModulePromise = import("country-state-city").then((mod) => {
      geoModuleCache = mod;
      return mod;
    });
  }
  return geoModulePromise;
}

export function GeographicPicker({
  type = "country",
  countryCode,
  stateCode,
  value,
  onSelect,
  placeholder = "Select...",
  disabled = false,
  leftIcon,
}) {
  const [open, setOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [geoModule, setGeoModule] = useState(() => geoModuleCache);

  useEffect(() => {
    if (!open || geoModule) return undefined;
    let active = true;
    void loadGeoModule().then((mod) => {
      if (active) setGeoModule(mod);
    });
    return () => {
      active = false;
    };
  }, [open, geoModule]);

  const data = useMemo(() => {
    if (!geoModule) return [];
    const { Country, State, City } = geoModule;
    try {
      if (type === "country") {
        return Country.getAllCountries().map((c) => ({
          label: c.name,
          value: c.name,
          code: c.isoCode,
        }));
      }
      if (type === "state" && countryCode) {
        return State.getStatesOfCountry(countryCode).map((s) => ({
          label: s.name,
          value: s.name,
          code: s.isoCode,
        }));
      }
      if (type === "city" && countryCode && stateCode) {
        return City.getCitiesOfState(countryCode, stateCode).map((c) => ({
          label: c.name,
          value: c.name,
        }));
      }
      return [];
    } catch (e) {
      console.error("Error fetching geographic data:", e);
      return [];
    }
  }, [geoModule, type, countryCode, stateCode]);

  const filteredData = useMemo(() => {
    if (!searchQuery) return data.slice(0, 100); // Initial limit for performance
    return data
      .filter((item) =>
        item.label.toLowerCase().includes(searchQuery.toLowerCase())
      )
      .slice(0, 50); // Limit results for search performance
  }, [data, searchQuery]);

  const selectedItem = data.find((item) => item.value === value);

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button
          variant="outline"
          role="combobox"
          aria-expanded={open}
          className="w-full justify-between font-normal text-muted-foreground truncate"
          disabled={disabled}
        >
          <span className="flex items-center gap-2 min-w-0 truncate">
            {(leftIcon ?? DEFAULT_GEO_ICONS[type]) && (
              <Icon
                name={leftIcon ?? DEFAULT_GEO_ICONS[type]}
                size="15px"
                className="shrink-0 text-muted-foreground"
              />
            )}
            <span className="truncate">
              {value ? selectedItem?.label || value : placeholder}
            </span>
          </span>
          <Icon
            name="chevrons-up-down"
            size="16px"
            className="ml-2 shrink-0 opacity-50"
          />
        </Button>
      </PopoverTrigger>
      <PopoverContent
        className="w-(--radix-popover-trigger-width) p-0"
        align="start"
        onWheel={(e) => e.stopPropagation()}
      >
        <Command shouldFilter={false}>
          <CommandInput
            placeholder={`Search ${type}...`}
            value={searchQuery}
            onValueChange={setSearchQuery}
          />
          <CommandList>
            <CommandEmpty>No {type} found.</CommandEmpty>
            <CommandGroup>
              {filteredData.map((item) => (
                <CommandItem
                  key={`${item.value}-${item.code || ""}`}
                  value={item.value}
                  onSelect={() => {
                    onSelect(item);
                    setOpen(false);
                    setSearchQuery("");
                  }}
                >
                  <Icon
                    name="check"
                    size="16px"
                    className={cn(
                      "mr-2 shrink-0",
                      value === item.value ? "opacity-100" : "opacity-0"
                    )}
                  />
                  {item.label}
                </CommandItem>
              ))}
            </CommandGroup>
          </CommandList>
        </Command>
      </PopoverContent>
    </Popover>
  );
}
