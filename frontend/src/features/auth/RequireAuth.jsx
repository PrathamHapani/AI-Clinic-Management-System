import { Navigate, useLocation } from "react-router-dom";
import { Spinner } from "@/components/ui/Spinner";
import { useAuth } from "./AuthContext";

export function RequireAuth({ children }) {
  const { bootstrapped, isAuthenticated, clinics } = useAuth();
  const location = useLocation();

  if (!bootstrapped) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <Spinner className="h-8 w-8" />
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  if (!clinics.length && location.pathname !== "/no-clinic") {
    return <Navigate to="/no-clinic" replace />;
  }

  return children;
}
