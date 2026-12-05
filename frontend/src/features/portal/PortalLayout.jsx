import { Link, Outlet, useNavigate } from "react-router-dom";
import { Button } from "@/components/ui/Button";
import { api } from "@/lib/apiClient";

export function PortalLayout() {
  const navigate = useNavigate();
  return (
    <div className="min-h-screen bg-gradient-to-b from-accent-50 to-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-4 py-3">
          <Link to="/portal" className="text-sm font-semibold text-accent-700">
            Patient Portal
          </Link>
          <div className="flex gap-2">
            <Button asChild size="sm" variant="secondary">
              <Link to="/portal/login">Sign in</Link>
            </Button>
            <Button
              size="sm"
              variant="ghost"
              onClick={async () => {
                try {
                  await api.post("/api/auth/logout/", {});
                } finally {
                  navigate("/portal");
                }
              }}
            >
              Sign out
            </Button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-5xl px-4 py-8">
        <Outlet />
      </main>
    </div>
  );
}
