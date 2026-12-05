import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  Bell,
  Calendar,
  ClipboardList,
  FileText,
  FlaskConical,
  LayoutDashboard,
  LogOut,
  Package,
  Pill,
  Receipt,
  Sparkles,
  Users,
  UserCog,
} from "lucide-react";
import { useAuth } from "@/features/auth/AuthContext";
import { canAccessNav } from "@/lib/permissions";
import { cn } from "@/lib/cn";
import { Button } from "@/components/ui/Button";

const navItems = [
  { to: "/app", label: "Dashboard", icon: LayoutDashboard, key: "dashboard", end: true },
  { to: "/app/patients", label: "Patients", icon: Users, key: "patients" },
  { to: "/app/appointments", label: "Appointments", icon: Calendar, key: "appointments" },
  { to: "/app/encounters", label: "Encounters", icon: ClipboardList, key: "encounters" },
  { to: "/app/prescriptions", label: "Prescriptions", icon: FileText, key: "prescriptions" },
  { to: "/app/lab", label: "Laboratory", icon: FlaskConical, key: "lab" },
  { to: "/app/billing", label: "Billing", icon: Receipt, key: "billing" },
  { to: "/app/pharmacy", label: "Pharmacy", icon: Pill, key: "pharmacy" },
  { to: "/app/inventory", label: "Inventory", icon: Package, key: "inventory" },
  { to: "/app/staff", label: "Staff", icon: UserCog, key: "staff" },
  { to: "/app/reports", label: "Reports", icon: Activity, key: "reports" },
  { to: "/app/notifications", label: "Notifications", icon: Bell, key: "notifications" },
  { to: "/app/ai", label: "AI Assistant", icon: Sparkles, key: "ai" },
];

export function StaffLayout() {
  const { user, roles, clinics, currentClinic, switchClinic, logout } = useAuth();
  const navigate = useNavigate();

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[260px_1fr]">
      <aside className="border-b border-slate-200 bg-white lg:border-b-0 lg:border-r">
        <div className="flex items-center gap-2 px-5 py-4">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary-600 text-sm font-bold text-white">
            AC
          </div>
          <div>
            <p className="text-sm font-semibold text-slate-900">AI Clinic</p>
            <p className="text-xs text-slate-500">{currentClinic?.name || "Select clinic"}</p>
          </div>
        </div>
        <nav className="space-y-1 px-3 pb-4" aria-label="Staff navigation">
          {navItems
            .filter((item) => canAccessNav(roles, item.key))
            .map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  cn(
                    "flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50",
                    isActive && "bg-primary-50 text-primary-700",
                  )
                }
              >
                <item.icon className="h-4 w-4" aria-hidden />
                {item.label}
              </NavLink>
            ))}
        </nav>
      </aside>

      <div className="flex min-h-screen flex-col">
        <header className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white/90 px-4 py-3 backdrop-blur">
          <div className="flex items-center gap-2">
            <label className="sr-only" htmlFor="clinic-switcher">
              Clinic
            </label>
            <select
              id="clinic-switcher"
              className="h-9 rounded-lg border border-slate-200 bg-white px-2 text-sm"
              value={currentClinic?.id || ""}
              onChange={(e) => switchClinic(e.target.value)}
            >
              {clinics.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
            <span className="hidden text-xs text-slate-500 sm:inline">
              Roles: {roles.join(", ") || "—"}
            </span>
          </div>
          <div className="flex items-center gap-2">
            <span className="text-sm text-slate-600">{user?.full_name || user?.email}</span>
            <Button
              variant="ghost"
              size="sm"
              onClick={async () => {
                await logout();
                navigate("/login");
              }}
            >
              <LogOut className="h-4 w-4" />
              Sign out
            </Button>
          </div>
        </header>
        <main className="flex-1 px-4 py-6 sm:px-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
