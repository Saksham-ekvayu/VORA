/* eslint-disable react/prop-types */

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import Icon from "@/components/custom/icon/Icon";
import useComponentSearch from "@/hooks/useComponentSearch";
import { cn } from "@/lib/utils";

/**
 * GlobalSearchInput — single reusable search input used across the entire app.
 *
 * Two modes:
 *
 * 1. SIMPLE mode (default) — for inline/sidebar searches where the parent
 *    controls the value directly (no debounce, no spinner).
 *    Props: value, onChange, onClear, placeholder, className
 *
 * 2. DEBOUNCED mode — for DataTable / GridCardView where the search fires a
 *    server-side callback after a delay and shows a spinner while loading.
 *    Activated by passing `debounced={true}`.
 *    Props: debounced, searchTerm, onSearch, onClearSearch, loading,
 *           debounceDelay, placeholder, className
 *
 * Common optional props:
 *   placeholder   – input placeholder text   (default "Search…")
 *   className     – extra classes on <Input>
 */
export default function SearchInput({
  // --- simple mode ---
  value,
  onChange,
  onClear,

  // --- debounced mode ---
  debounced = false,
  searchTerm: externalSearchTerm = "",
  onSearch,
  onClearSearch,
  loading = false,
  debounceDelay = 800,
  onKeyDown,

  // --- shared ---
  placeholder = "Search…",
  className = "",
  disabled = false,
}) {
  const {
    displaySearchTerm,
    displayIsSearching,
    handleSearchChange,
    clearSearch,
  } = useComponentSearch({
    externalSearchTerm: debounced ? externalSearchTerm : "",
    onSearch: debounced ? onSearch : undefined,
    onClearSearch: debounced ? onClearSearch : undefined,
    loading,
    debounceDelay,
  });

  const inputValue = debounced ? displaySearchTerm : value;
  const isSearching = debounced ? displayIsSearching : false;
  const hasValue = Boolean(inputValue);

  const handleChange = (e) => {
    const val = e.target.value.trimStart();
    if (debounced) {
      handleSearchChange({ target: { value: val } });
    } else {
      onChange?.(val);
    }
  };

  const handleClear = debounced ? clearSearch : () => onClear?.();

  return (
    <div className={cn("relative flex items-center", className)}>
      <Input
        type="text"
        leftIcon="search"
        capitalizeFirstLetter={false}
        placeholder={placeholder}
        value={inputValue}
        onChange={handleChange}
        onKeyDown={onKeyDown}
        disabled={disabled}
        className="w-full h-full min-h-8 pr-8 text-xs bg-inherit"
      />
      <div className="absolute inset-y-0 right-0 flex items-center gap-1 pr-2">
        {isSearching && (
          <div className="w-3 h-3 border-2 border-border border-t-primary rounded animate-spin" />
        )}
        {hasValue && !isSearching && (
          <Button
            type="button"
            variant="ghost"
            size="icon"
            onClick={handleClear}
            className="h-5 w-5 text-muted-foreground hover:text-foreground hover:bg-accent rounded"
            title="Clear search"
          >
            <Icon name="close" size="12px" />
          </Button>
        )}
      </div>
    </div>
  );
}
