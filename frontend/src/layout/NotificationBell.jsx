/* eslint-disable react/prop-types */

import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { showErrorToast } from "@/utils/errorHandler";
import Icon from "@/components/custom/icon/Icon";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { getNotifications } from "@/services/notificationService";
import { useNotification } from "@/context/notificationContext/useNotification";
import { formatDateWithMonthNameAndTime } from "@/utils/dateFormatter";

function NotificationBell({ onViewAll }) {
  const navigate = useNavigate();
  const { unreadCount, markAsRead, markAllAsRead, syncVersion } =
    useNotification();

  const [isOpen, setIsOpen] = useState(false);
  const [notifications, setNotifications] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [isMarkingAllRead, setIsMarkingAllRead] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");

  // Load notifications
  const loadNotifications = useCallback(async () => {
    setIsLoading(true);
    try {
      const listResponse = await getNotifications();
      setNotifications(listResponse?.data ?? []);
      setErrorMessage("");
    } catch (error) {
      setErrorMessage(error.message || "Could not load notifications.");
      showErrorToast(error, "Could not load notifications.");
    } finally {
      setIsLoading(false);
    }
  }, []);

  // Load notifications when popover opens OR when syncVersion updates while open
  useEffect(() => {
    if (isOpen) {
      void loadNotifications();
    }
  }, [isOpen, syncVersion, loadNotifications]);

  // Mark individual notification as read
  const handleNotificationClick = async (notification) => {
    if (!notification.readAt) {
      try {
        await markAsRead(notification.id);
        setNotifications((current) =>
          current.map((item) =>
            item.id === notification.id
              ? { ...item, readAt: new Date().toISOString() }
              : item
          )
        );
      } catch (error) {
        showErrorToast(error, "Could not mark notification as read.");
        return;
      }
    }

    setIsOpen(false);

    if (
      notification.targetPath?.startsWith("/") &&
      !notification.targetPath.startsWith("//")
    ) {
      void navigate(notification.targetPath);
    }
  };

  // Mark all notifications as read
  const handleMarkAllRead = async () => {
    if (unreadCount === 0 || isMarkingAllRead) return;

    setIsMarkingAllRead(true);
    try {
      await markAllAsRead();
      const readAt = new Date().toISOString();
      setNotifications((current) =>
        current.map((notification) =>
          notification.readAt ? notification : { ...notification, readAt }
        )
      );
    } catch (error) {
      showErrorToast(error, "Could not mark all notifications as read.");
    } finally {
      setIsMarkingAllRead(false);
    }
  };

  // Loading skeleton
  const renderLoadingSkeleton = () => (
    <div
      className="max-h-[min(65vh,500px)] space-y-2 overflow-y-auto p-2"
      aria-label="Loading notifications"
    >
      {[0, 1, 2].map((item) => (
        <div
          key={`notification-bell-skeleton-${item}`}
          className="flex gap-3 rounded border border-border/60 p-3"
        >
          <div className="flex-1 space-y-2">
            <Skeleton className="h-4 w-3/4 rounded" />
            <Skeleton className="h-3 w-full rounded" />
            <Skeleton className="h-3 w-2/3 rounded" />
          </div>
        </div>
      ))}

      <span className="sr-only">Loading notifications...</span>
    </div>
  );

  // Notification content
  let notificationContent;

  if (isLoading) {
    notificationContent = renderLoadingSkeleton();
  } else if (errorMessage && notifications.length === 0) {
    notificationContent = (
      <div className="p-6 text-center text-sm text-destructive">
        {errorMessage}
      </div>
    );
  } else if (notifications.length === 0) {
    notificationContent = (
      <div className="flex flex-col items-center justify-center px-6 py-10 text-center">
        <div className="mb-3 flex h-12 w-12 items-center justify-center rounded bg-primary/10">
          <Icon name="bell" size="24px" className="text-primary" />
        </div>

        <p className="text-sm font-semibold text-foreground">
          You're all caught up!
        </p>

        <p className="mt-1 text-xs text-muted-foreground">
          You don't have any new notifications.
        </p>
      </div>
    );
  } else {
    notificationContent = (
      <div className="max-h-[min(65vh,500px)] space-y-2 overflow-y-auto p-2">
        {notifications.map((notification) => {
          const isUnread = !notification.readAt;

          return (
            <button
              key={notification.id}
              type="button"
              onClick={() => handleNotificationClick(notification)}
              aria-label={`${notification.title}, ${isUnread ? "unread" : "read"}`}
              className={`group relative flex w-full cursor-pointer gap-3 rounded border border-l-4 p-3 text-left transition-colors duration-200 ${
                isUnread
                  ? "border-primary/20 border-l-primary bg-primary/10 hover:bg-primary/15 dark:border-primary/30 dark:bg-primary/15"
                  : "border-border border-l-muted-foreground/40 bg-background hover:bg-muted/50"
              }`}
            >
              {/* Notification Details */}
              <div className="min-w-0 flex-1 pr-3">
                <p
                  className={`text-[13px] leading-5 ${
                    isUnread
                      ? "font-semibold text-foreground"
                      : "font-medium text-muted-foreground"
                  }`}
                >
                  {notification.title}
                </p>

                <p className="mt-1 text-xs leading-5 text-muted-foreground">
                  {notification.message}
                </p>

                <div className="mt-2 flex items-center gap-2 text-[11px] text-muted-foreground">
                  <Icon name="calendar-days" size="13px" />

                  <span>
                    {formatDateWithMonthNameAndTime(notification.createdAt)}
                  </span>
                </div>
              </div>

              {/* Unread Indicator */}
              {isUnread && (
                <span
                  className="absolute right-3 top-3 h-2.5 w-2.5 rounded bg-primary"
                  aria-label="Unread"
                />
              )}
            </button>
          );
        })}
      </div>
    );
  }

  return (
    <Popover open={isOpen} onOpenChange={setIsOpen}>
      {/* Notification Bell */}
      <PopoverTrigger asChild>
        <Button
          variant="outline"
          size="icon"
          aria-label={
            unreadCount > 0
              ? `Notifications, ${unreadCount} unread`
              : "Notifications"
          }
          className="relative h-10 w-10 cursor-pointer text-muted-foreground"
        >
          <Icon name="bell" size="22px" />

          {unreadCount > 0 && (
            <span className="absolute -right-1 -top-1 flex h-4.25 min-w-4.25 items-center justify-center rounded bg-destructive px-1 text-[9px] font-semibold leading-none text-white">
              {unreadCount > 99 ? "99+" : unreadCount}
            </span>
          )}
        </Button>
      </PopoverTrigger>

      {/* Notification Popover */}
      <PopoverContent
        align="end"
        sideOffset={10}
        collisionPadding={12}
        className="w-[min(560px,calc(100vw-2rem))] overflow-hidden rounded border border-border bg-background p-0 shadow-xl"
      >
        {/* Header */}
        <div className="flex items-center justify-between gap-3 border-b border-border px-4 py-2">
          <div className="flex items-center gap-2.5">
            <h2 className="text-lg font-semibold text-foreground">
              Notifications
            </h2>

            {unreadCount > 0 && (
              <span className="flex h-6 min-w-6 items-center justify-center rounded bg-destructive px-1.5 text-xs font-semibold text-white">
                {unreadCount > 99 ? "99+" : unreadCount}
              </span>
            )}
          </div>

          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={handleMarkAllRead}
            disabled={unreadCount === 0 || isMarkingAllRead}
            className="h-7.5 shrink-0 gap-1.5 rounded px-2.5 py-1 text-xs font-medium border-primary/40 text-primary hover:bg-primary/10 hover:text-primary"
          >
            <Icon name="check-check" size="15px" />

            {isMarkingAllRead ? "Marking..." : "Mark all as read"}
          </Button>
        </div>

        {/* Notification List */}
        {notificationContent}

        {/* Footer */}
        {notifications.length > 0 && !isLoading && onViewAll && (
          <div className="border-t border-border px-4 py-2">
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setIsOpen(false);
                onViewAll();
              }}
              className="flex items-center gap-2 rounded text-sm font-semibold text-primary transition-colors hover:text-primary hover:bg-primary/10"
            >
              View All Notifications
            </Button>
          </div>
        )}
      </PopoverContent>
    </Popover>
  );
}

export default NotificationBell;
