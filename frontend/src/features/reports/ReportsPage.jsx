import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api, getClinicId } from "@/lib/apiClient";
import { qk } from "@/lib/queryKeys";
import { PageHeader } from "@/components/ui/PageHeader";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { Label } from "@/components/ui/Label";
import { QueryState } from "@/components/QueryState";
import { RequireRole } from "@/features/auth/RequireRole";
import { ROLES } from "@/lib/permissions";
import { formatInr } from "@/lib/money";

const kinds = ["appointments", "revenue", "patients", "inventory", "laboratory"];

export function ReportsPage() {
  return (
    <RequireRole roles={[ROLES.ADMIN, ROLES.OWNER, ROLES.BILLING]}>
      <Inner />
    </RequireRole>
  );
}

function Inner() {
  const clinicId = getClinicId();
  const [kind, setKind] = useState("appointments");
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const params = { from: from || undefined, to: to || undefined };

  const query = useQuery({
    queryKey: qk.reports(clinicId, kind, params),
    queryFn: () => api.get(`/api/reports/${kind}/`, { params }),
    enabled: Boolean(clinicId),
  });

  return (
    <div>
      <PageHeader title="Reports" description="Clinic analytics (timezone-aware on server)" />
      <div className="mb-4 flex flex-wrap gap-2">
        {kinds.map((k) => (
          <Button key={k} size="sm" variant={kind === k ? "primary" : "secondary"} onClick={() => setKind(k)}>
            {k}
          </Button>
        ))}
      </div>
      <Card className="mb-6 grid gap-3 sm:grid-cols-3">
        <div>
          <Label>From</Label>
          <Input type="date" value={from} onChange={(e) => setFrom(e.target.value)} />
        </div>
        <div>
          <Label>To</Label>
          <Input type="date" value={to} onChange={(e) => setTo(e.target.value)} />
        </div>
        <div className="flex items-end">
          <Button
            variant="secondary"
            onClick={() => {
              window.open(
                `/api/reports/${kind}/?format=csv${from ? `&from=${from}` : ""}${to ? `&to=${to}` : ""}`,
                "_blank",
              );
            }}
          >
            Export CSV
          </Button>
        </div>
      </Card>
      <QueryState query={query} emptyTitle="No report data">
        {(data) => {
          const series =
            data.series ||
            data.by_day ||
            data.points ||
            (Array.isArray(data) ? data : null) ||
            [];
          const chartData = Array.isArray(series)
            ? series.map((p) => ({
                name: p.label || p.date || p.day || p.name,
                value: Number(p.value ?? p.count ?? p.total ?? p.amount ?? 0),
              }))
            : Object.entries(data)
                .filter(([, v]) => typeof v === "number")
                .map(([name, value]) => ({ name, value }));

          return (
            <div className="grid gap-4 lg:grid-cols-3">
              <Card className="lg:col-span-2 h-80">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="name" hide={chartData.length > 14} />
                    <YAxis />
                    <Tooltip />
                    <Bar dataKey="value" fill="#2563EB" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </Card>
              <Card>
                <h3 className="font-semibold">Summary</h3>
                <dl className="mt-3 space-y-2 text-sm">
                  {Object.entries(data)
                    .filter(([, v]) => typeof v === "number" || typeof v === "string")
                    .slice(0, 10)
                    .map(([k, v]) => (
                      <div key={k} className="flex justify-between gap-2">
                        <dt className="text-slate-500">{k}</dt>
                        <dd className="font-medium">
                          {String(k).includes("revenue") || String(k).includes("amount")
                            ? formatInr(v)
                            : v}
                        </dd>
                      </div>
                    ))}
                </dl>
              </Card>
            </div>
          );
        }}
      </QueryState>
    </div>
  );
}
