import { useQuery } from "@tanstack/react-query";
import { api, getClinicId } from "@/lib/apiClient";
import { qk } from "@/lib/queryKeys";
import { PageHeader } from "@/components/ui/PageHeader";
import { Card } from "@/components/ui/Card";
import { QueryState } from "@/components/QueryState";
import { formatInr } from "@/lib/money";
import { useAuth } from "@/features/auth/AuthContext";

export function DashboardPage() {
  const { currentClinic, roles } = useAuth();
  const clinicId = getClinicId();
  const query = useQuery({
    queryKey: qk.reports(clinicId, "dashboard", {}),
    queryFn: () => api.get("/api/dashboard/"),
    enabled: Boolean(clinicId),
  });

  return (
    <div>
      <PageHeader
        title="Dashboard"
        description={`${currentClinic?.name || "Clinic"} · ${roles.join(", ") || "staff"}`}
      />
      <QueryState query={query} emptyTitle="No dashboard metrics">
        {(data) => {
          const cards = data?.cards || data || {};
          const entries = Object.entries(cards).filter(
            ([, v]) => typeof v === "number" || typeof v === "string" || (v && typeof v === "object"),
          );
          if (!entries.length && data?.today_appointments !== undefined) {
            return (
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <Metric title="Today's appointments" value={data.today_appointments} />
                <Metric title="Waiting" value={data.waiting_count} />
                <Metric title="Open invoices" value={data.open_invoices} />
                <Metric title="Revenue today" value={formatInr(data.revenue_today)} />
              </div>
            );
          }
          return (
            <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
              {entries.slice(0, 8).map(([key, value]) => (
                <Metric
                  key={key}
                  title={key.replaceAll("_", " ")}
                  value={
                    typeof value === "object"
                      ? value.count ?? value.total ?? JSON.stringify(value)
                      : String(key).includes("revenue") || String(key).includes("amount")
                        ? formatInr(value)
                        : value
                  }
                />
              ))}
            </div>
          );
        }}
      </QueryState>
    </div>
  );
}

function Metric({ title, value }) {
  return (
    <Card>
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{title}</p>
      <p className="mt-2 text-2xl font-semibold text-slate-900">{value ?? "—"}</p>
    </Card>
  );
}
