import { Alert } from "@/components/ui/Alert";
import { hasAnyRole } from "@/lib/permissions";
import { useAuth } from "./AuthContext";

export function RequireRole({ roles, children, fallback = null }) {
  const { roles: userRoles } = useAuth();
  if (!hasAnyRole(userRoles, roles)) {
    if (fallback) return fallback;
    return (
      <div className="p-2">
        <Alert tone="warning">You do not have permission to view this page.</Alert>
      </div>
    );
  }
  return children;
}
