import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, setClinicId, setUnauthorizedHandler, getClinicId } from "@/lib/apiClient";
import { qk } from "@/lib/queryKeys";

const AuthContext = createContext(null);

async function fetchMe() {
  return api.get("/api/me/");
}

export function AuthProvider({ children }) {
  const queryClient = useQueryClient();
  const [bootstrapped, setBootstrapped] = useState(false);

  const meQuery = useQuery({
    queryKey: qk.me,
    queryFn: fetchMe,
    retry: false,
    staleTime: 30_000,
  });

  useEffect(() => {
    setUnauthorizedHandler(() => {
      queryClient.setQueryData(qk.me, null);
      setClinicId(null);
    });
    return () => setUnauthorizedHandler(null);
  }, [queryClient]);

  useEffect(() => {
    if (!meQuery.isLoading) setBootstrapped(true);
  }, [meQuery.isLoading]);

  useEffect(() => {
    const clinics = meQuery.data?.clinics || [];
    if (!clinics.length) return;
    const current = getClinicId();
    const valid = clinics.some((c) => String(c.id) === String(current));
    if (!valid) {
      setClinicId(String(clinics[0].id));
      queryClient.invalidateQueries({ queryKey: qk.me });
    }
  }, [meQuery.data, queryClient]);

  const login = useCallback(
    async ({ login, password }) => {
      await api.get("/api/auth/csrf/", { skipClinic: true });
      const result = await api.post(
        "/api/auth/login/",
        { login, password },
        { skipClinic: true },
      );
      if (result?.detail === "2fa_required") {
        return { requires2fa: true };
      }
      await queryClient.invalidateQueries({ queryKey: qk.me });
      return { requires2fa: false };
    },
    [queryClient],
  );

  const verify2fa = useCallback(
    async ({ code, recovery_code }) => {
      await api.post("/api/auth/2fa/verify/", { code, recovery_code }, { skipClinic: true });
      await queryClient.invalidateQueries({ queryKey: qk.me });
    },
    [queryClient],
  );

  const logout = useCallback(async () => {
    try {
      await api.post("/api/auth/logout/", {});
    } finally {
      setClinicId(null);
      queryClient.clear();
    }
  }, [queryClient]);

  const switchClinic = useCallback(
    async (id) => {
      setClinicId(String(id));
      await queryClient.invalidateQueries();
    },
    [queryClient],
  );

  const value = useMemo(() => {
    const data = meQuery.data;
    const user = data?.user || null;
    const clinics = data?.clinics || [];
    const currentClinic = data?.current_clinic || null;
    const roles = data?.current_roles || [];
    return {
      bootstrapped,
      loading: meQuery.isLoading,
      error: meQuery.error,
      user,
      clinics,
      currentClinic,
      roles,
      isAuthenticated: Boolean(user),
      login,
      verify2fa,
      logout,
      switchClinic,
      refreshMe: () => queryClient.invalidateQueries({ queryKey: qk.me }),
    };
  }, [bootstrapped, meQuery, login, verify2fa, logout, switchClinic, queryClient]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
