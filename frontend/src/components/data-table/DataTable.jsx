/* eslint-disable react/prop-types */
import React from "react";

import Icon from "../custom/icon/Icon";
import { Button } from "../ui/button";
import { Skeleton } from "../ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "../ui/table";
import TableHeaderActions from "../custom/TableHeaderActions";
import SearchInput from "../custom/SearchInput";
import CustomPagination from "../custom/CustomPagination";

/**
 * Reusable DataTable Component
 * Features: sorting, pagination, search/filtering, loading states, empty states
 *
 * @param {Array} columns - Column configuration array [{key, label, sortable, render}]
 * @param {Array} data - Array of data objects
 * @param {Object} pagination - Pagination config {currentPage, totalPages, totalItems, limit, onPageChange}
 * @param {Function} onSearch - Search handler function
 * @param {Function} onSort - Sort handler function (for server-side sorting)
 * @param {Object} sortConfig - Current sort configuration {sortBy, sortOrder}
 * @param {boolean} loading - Loading state
 * @param {string} emptyMessage - Message to show when no data
 * @param {Function} renderRowActions - Function to render row action buttons for each row
 * @param {string} searchPlaceholder - Placeholder text for search input
 * @param {string} entityName - Name of the entity for pagination text (e.g. "Users", "Frameworks")
 * @param {Function} renderHeaderActions - Function to render custom actions in table header
 * @param {string|Function} rowKey - Unique React key for each row. Field name (e.g. "uid") or
 *   function (row, index) => string. Defaults to row.id, then index. Use this when `id` is not
 *   unique per row (e.g. many rows share the same parent id), otherwise React keeps stale rows.
 */
export default function DataTable({
  title = "",
  subtitle = "",
  iconName = "",
  iconIndicator = 0,
  columns = [],
  data = [],
  pagination = null,
  onSearch,
  onSort,
  sortConfig = { sortBy: null, sortOrder: "asc" },
  loading = false,
  emptyMessage = "No data found",
  renderRowActions,
  searchPlaceholder = "Search...",
  error = null,
  onRefresh,
  searchTerm: externalSearchTerm = "",
  onClearSearch,
  renderHeaderActions,
  headerActions = [],
  entityName = "Records",
  hideSearch = false,
  hideToolbar = false,
  renderExpandedRow,
  rowKey,
  className,
  tableMaxHeight = "calc(100vh - 246px)",
}) {
  const [expandedRows, setExpandedRows] = React.useState(new Set());

  const toggleExpand = (id) => {
    setExpandedRows((prev) => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  };

  // Handle sorting
  const handleSort = (key) => {
    if (!columns.find((col) => col.key === key)?.sortable) return;

    // Use server-side sorting if onSort function is provided
    if (onSort) {
      onSort(key);
    } else {
      // Fallback to client-side sorting (legacy behavior)
      console.warn(
        "Client-side sorting with server-side pagination is not recommended"
      );
    }
  };

  // Resolve a unique, stable key for every row
  const getRowId = (row, index) => {
    if (typeof rowKey === "function") return rowKey(row, index);
    if (typeof rowKey === "string" && row[rowKey] != null) return row[rowKey];
    return row.id ?? index;
  };

  // Ensure data is always an array
  const sortedData = Array.isArray(data) ? data : [];

  const getSerialNumber = (index, pagination) => {
    if (!pagination) return index + 1;
    return (pagination.currentPage - 1) * pagination.limit + index + 1;
  };

  const handlePageChange = (page) => {
    pagination.onPageChange(page);
  };

  // Render sort indicator
  const renderSortIndicator = (column) => {
    if (!column.sortable) return null;

    if (sortConfig.sortBy === column.key) {
      return (
        <span className="opacity-100 text-blue-500">
          <Icon
            name={sortConfig.sortOrder === "asc" ? "arrow-up" : "arrow-down"}
            size="12px"
          />
        </span>
      );
    }
    return (
      <span className="opacity-30 transition-opacity duration-200">
        <Icon name="arrow-up" size="12px" />
      </span>
    );
  };

  const emptyColSpan = columns.length + 1 + (renderRowActions ? 1 : 0);

  const renderTableBody = () => {
    if (loading) {
      return Array.from({
        length: sortedData.length || pagination?.totalItems || 7,
      }).map((_, i) => (
        <TableRow
          key={`skeleton-${i + 1}`}
          className="border-b border-border hover:bg-transparent pointer-events-none"
        >
          <TableCell className="sticky left-0 z-10 w-16 px-4 py-3 sticky-sr-col bg-card">
            <Skeleton className="w-8 h-8 rounded" />
          </TableCell>
          {columns.map((column) => (
            <TableCell key={column.key} className="px-4 py-3">
              <Skeleton className="h-4 w-full rounded" />
            </TableCell>
          ))}
          {renderRowActions && (
            <TableCell className="w-20 px-2 py-3">
              <Skeleton className="h-4 w-10 rounded mx-auto" />
            </TableCell>
          )}
        </TableRow>
      ));
    }

    if (sortedData.length === 0) {
      return [
        <TableRow key="empty-state" className="hover:bg-transparent">
          <TableCell colSpan={emptyColSpan} className="text-center py-12 px-4">
            <div className="flex flex-col items-center gap-4 text-muted-foreground">
              <div
                className={`w-16 h-16 rounded flex items-center justify-center ${error ? "bg-red-500/10 text-red-500" : "bg-muted"}`}
              >
                <Icon
                  name={error ? "warning" : "folder"}
                  size="32px"
                  className={error ? "" : "opacity-50"}
                />
              </div>
              <div className="text-center">
                <p
                  className={`text-base font-medium ${error ? "text-red-500" : "text-muted-foreground"}`}
                >
                  {emptyMessage}
                </p>
                <p
                  className={`text-sm mt-1 ${error ? "text-red-500/80" : "text-muted-foreground/70"}`}
                >
                  {error ? "" : "Try adjusting your search or filters"}
                </p>
              </div>
            </div>
          </TableCell>
        </TableRow>,
      ];
    }

    return sortedData.map((row, index) => {
      const rowId = getRowId(row, index);
      const isExpanded = expandedRows.has(rowId);

      return (
        <React.Fragment key={rowId}>
          <TableRow
            className={`transition-all duration-200 hover:bg-accent/70 group ${isExpanded ? "bg-accent/30" : ""}`}
          >
            {/* SR NO */}
            <TableCell className="sticky left-0 z-10 w-16 bg-card group-hover:bg-[color-mix(in_srgb,var(--accent)_70%,var(--card))] px-4 py-2.5 text-sm text-foreground align-middle transition-colors duration-200">
              <div className="w-8 h-8 rounded bg-muted flex items-center justify-center text-muted-foreground text-xs font-medium group-hover:bg-primary/10 group-hover:text-primary transition-all duration-200">
                {getSerialNumber(index, pagination)}
              </div>
            </TableCell>
            {columns.map((column) => {
              let alignmentClass = "text-left";
              if (column.align === "center") {
                alignmentClass = "text-center";
              } else if (column.align === "right") {
                alignmentClass = "text-right";
              }

              return (
                <TableCell
                  key={column.key}
                  className={`px-4 py-2.5 text-sm text-foreground align-middle ${alignmentClass}`}
                >
                  {column.render
                    ? column.render(row[column.key], row)
                    : row[column.key]}
                </TableCell>
              );
            })}
            {renderRowActions && (
              <TableCell className="px-2 py-2.5 align-middle text-center w-20">
                {renderRowActions(row, isExpanded, () => toggleExpand(rowId))}
              </TableCell>
            )}
          </TableRow>
          {isExpanded && renderExpandedRow && (
            <TableRow className="bg-muted/10 border-b border-border hover:bg-muted/10">
              <TableCell colSpan={emptyColSpan}>
                {renderExpandedRow(row)}
              </TableCell>
            </TableRow>
          )}
        </React.Fragment>
      );
    });
  };

  return (
    <div
      className={`${className} bg-card border border-border rounded overflow-hidden`}
    >
      {/* Table Header with Search */}

      {/* Table Toolbar */}
      {!hideToolbar &&
        (title ||
          subtitle ||
          !hideSearch ||
          renderHeaderActions ||
          headerActions.length > 0 ||
          onRefresh) && (
          <div className="flex flex-col gap-3 border-b border-border bg-linear-to-r from-card to-muted/30 px-2 py-1.5 sm:flex-row sm:items-center sm:justify-between">
            {/* Left Section */}
            <div className="flex min-w-0 flex-1 items-center">
              {title || subtitle || iconName || iconIndicator > 0 ? (
                <div className="flex items-center gap-2">
                  <div className="relative shrink-0">
                    <div className="w-10 h-10 rounded bg-primary/10 flex items-center justify-center">
                      <Icon
                        name={iconName || "table"}
                        size="24px"
                        className="text-primary"
                      />
                    </div>
                    {iconIndicator > 0 && (
                      <span className="absolute -top-1 -left-1 w-4 h-4 rounded bg-primary/20 border border-primary/40 flex items-center justify-center text-[9px] font-bold text-primary shadow-sm">
                        {iconIndicator}
                      </span>
                    )}
                  </div>
                  <div className="min-w-0 flex flex-col">
                    {title && (
                      <h2 className="text-sm font-semibold text-foreground">
                        {title}
                      </h2>
                    )}

                    {subtitle && (
                      <p className="text-xs text-muted-foreground max-w-120">
                        {subtitle}
                      </p>
                    )}
                  </div>
                </div>
              ) : (
                !hideSearch && (
                  <SearchInput
                    debounced
                    searchTerm={externalSearchTerm}
                    onSearch={onSearch}
                    onClearSearch={onClearSearch}
                    loading={loading}
                    debounceDelay={1000}
                    placeholder={searchPlaceholder}
                    className="w-full max-w-xl"
                  />
                )
              )}
            </div>

            {/* Right Section */}
            <div className="flex items-center justify-end gap-2">
              {(title || subtitle) && !hideSearch && (
                <SearchInput
                  debounced
                  searchTerm={externalSearchTerm}
                  onSearch={onSearch}
                  onClearSearch={onClearSearch}
                  loading={loading}
                  debounceDelay={1000}
                  placeholder={searchPlaceholder}
                  className="w-full sm:w-64 lg:w-72"
                />
              )}

              {renderHeaderActions?.()}

              <TableHeaderActions actions={headerActions} />

              {onRefresh && (
                <Button
                  size="lg"
                  className="flex items-center gap-2 transition-all duration-200 disabled:cursor-not-allowed disabled:opacity-50"
                  onClick={onRefresh}
                  disabled={loading}
                >
                  <Icon name="refresh" size="16px" />
                  Refresh
                </Button>
              )}
            </div>
          </div>
        )}

      {/* Table Container with Scrollable Body and Sticky Header */}
      <div
        className="overflow-auto sidebar-scroll"
        style={{ maxHeight: tableMaxHeight }}
      >
        <Table
          className="border-collapse"
          containerClassName="overflow-visible"
        >
          <TableHeader className="sticky top-0 z-20 bg-muted">
            <TableRow className="bg-linear-to-r from-muted to-muted/50 hover:bg-transparent">
              <TableHead className="sticky left-0 w-16 px-4 py-2.5 text-left border-b border-border font-semibold text-xs text-muted-foreground uppercase tracking-wider whitespace-nowrap sticky-sr-header">
                <div className="flex items-center gap-2">
                  <span className="w-6 h-6 rounded bg-primary/10 flex items-center justify-center text-primary text-xs font-bold">
                    #
                  </span>
                </div>
              </TableHead>
              {columns.map((column) => {
                let alignmentClass = "text-left";
                if (column.align === "center") {
                  alignmentClass = "text-center";
                } else if (column.align === "right") {
                  alignmentClass = "text-right";
                }

                let justificationClass = "";
                if (column.align === "center") {
                  justificationClass = "justify-center";
                } else if (column.align === "right") {
                  justificationClass = "justify-end";
                }

                return (
                  <TableHead
                    key={column.key}
                    onClick={() => handleSort(column.key)}
                    className={`px-4 py-2.5 border-b border-border font-semibold text-xs text-muted-foreground uppercase tracking-wider whitespace-nowrap bg-muted ${alignmentClass} ${
                      column.sortable
                        ? "cursor-pointer select-none transition-all duration-200 hover:bg-accent/50 hover:text-primary"
                        : ""
                    }`}
                  >
                    <div
                      className={`flex items-center gap-2 ${justificationClass}`}
                    >
                      <span>{column.label}</span>
                      {renderSortIndicator(column)}
                    </div>
                  </TableHead>
                );
              })}
              {renderRowActions && (
                <TableHead className="w-20 px-2 py-2.5 text-center border-b border-border font-semibold text-xs text-muted-foreground uppercase tracking-wider whitespace-nowrap bg-muted">
                  Actions
                </TableHead>
              )}
            </TableRow>
          </TableHeader>
          <TableBody className="divide-y divide-border">
            {renderTableBody()}
          </TableBody>
        </Table>
      </div>

      {/* Pagination */}
      <CustomPagination
        pagination={pagination}
        onPageChange={handlePageChange}
        loading={loading}
        entityName={entityName}
      />
    </div>
  );
}
