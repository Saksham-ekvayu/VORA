/* eslint-disable react/prop-types */

import { useCallback, useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { userProfile } from "@/services/userService";
import { useAuth } from "@/context/authContext/useAuth";
import { ProfileContext } from "@/context/profileContext/useProfile";
import { queryKeys } from "@/lib/queryKeys";

export function ProfileProvider({ children }) {
  const { isAuthenticated, user } = useAuth();
  const isEnabled = Boolean(isAuthenticated);

  const {
    data: profile = null,
    isPending,
    isFetching,
    error: queryError,
    refetch,
  } = useQuery({
    queryKey: queryKeys.profile.current(),
    enabled: isEnabled,
    queryFn: async () => {
      const response = await userProfile();
      if (!response?.success && response?.message) {
        throw new Error(response.message);
      }
      return response?.data ?? null;
    },
  });

  const loading = isEnabled && (isPending || isFetching);
  const error = queryError
    ? queryError.message || "Failed to fetch profile"
    : null;

  const fetchProfile = useCallback(async () => {
    if (!isEnabled) return null;
    const result = await refetch();
    return result.data ?? null;
  }, [isEnabled, refetch]);

  const value = useMemo(
    () => ({
      profile: isEnabled ? profile : null,
      loading,
      error,
      fetchProfile,
      userId: user?.id,
    }),
    [isEnabled, profile, loading, error, fetchProfile, user?.id]
  );

  return (
    <ProfileContext.Provider value={value}>{children}</ProfileContext.Provider>
  );
}
