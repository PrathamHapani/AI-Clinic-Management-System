import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, getClinicId } from "@/lib/apiClient";
import { qk } from "@/lib/queryKeys";
import { PageHeader } from "@/components/ui/PageHeader";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { Label } from "@/components/ui/Label";
import { Alert } from "@/components/ui/Alert";
import { Table, THead, Th, Td } from "@/components/ui/Table";
import { QueryState } from "@/components/QueryState";
import { RequireRole } from "@/features/auth/RequireRole";
import { ROLES } from "@/lib/permissions";

export function InventoryPage() {
  return (
    <RequireRole roles={[ROLES.PHARMACY, ROLES.ADMIN, ROLES.OWNER]}>
      <Inner />
    </RequireRole>
  );
}

function Inner() {
  const clinicId = getClinicId();
  const [form, setForm] = useState({ name: "", sku: "", reorder_level: "10" });
  const [error, setError] = useState("");
  const [tab, setTab] = useState("items");
  const qc = useQueryClient();

  const items = useQuery({
    queryKey: qk.inventory(clinicId, { tab: "items" }),
    queryFn: () => api.get("/api/inventory/items/"),
    enabled: Boolean(clinicId) && tab === "items",
  });
  const low = useQuery({
    queryKey: qk.inventory(clinicId, { tab: "low" }),
    queryFn: () => api.get("/api/inventory/low-stock/"),
    enabled: Boolean(clinicId) && tab === "low",
  });
  const expiring = useQuery({
    queryKey: qk.inventory(clinicId, { tab: "expiring" }),
    queryFn: () => api.get("/api/inventory/expiring/"),
    enabled: Boolean(clinicId) && tab === "expiring",
  });

  const create = useMutation({
    mutationFn: () =>
      api.post("/api/inventory/items/", {
        name: form.name,
        sku: form.sku,
        reorder_level: Number(form.reorder_level),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["inventory", clinicId] });
      setForm({ name: "", sku: "", reorder_level: "10" });
    },
    onError: (e) => setError(e.message),
  });

  const active = tab === "items" ? items : tab === "low" ? low : expiring;

  return (
    <div>
      <PageHeader title="Inventory" description="Stock, low stock, and expiry watches" />
      {error ? <Alert tone="error" className="mb-4">{error}</Alert> : null}
      <div className="mb-4 flex gap-2">
        {["items", "low", "expiring"].map((t) => (
          <Button key={t} size="sm" variant={tab === t ? "primary" : "secondary"} onClick={() => setTab(t)}>
            {t}
          </Button>
        ))}
      </div>
      {tab === "items" ? (
        <Card className="mb-6 grid gap-3 sm:grid-cols-3">
          <div>
            <Label>Name</Label>
            <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </div>
          <div>
            <Label>SKU</Label>
            <Input value={form.sku} onChange={(e) => setForm({ ...form, sku: e.target.value })} />
          </div>
          <div>
            <Label>Reorder level</Label>
            <Input value={form.reorder_level} onChange={(e) => setForm({ ...form, reorder_level: e.target.value })} />
          </div>
          <Button onClick={() => create.mutate()}>Add item</Button>
        </Card>
      ) : null}
      <QueryState query={active} emptyTitle="No inventory rows">
        {(data) => {
          const rows = data.results || data;
          return (
            <Table>
              <THead>
                <tr>
                  <Th>Name / SKU</Th>
                  <Th>Qty</Th>
                  <Th>Reorder</Th>
                  <Th>Expiry</Th>
                </tr>
              </THead>
              <tbody>
                {rows.map((item) => (
                  <tr key={item.id || item.sku}>
                    <Td>
                      {item.name || item.item_name}{" "}
                      <span className="text-xs text-slate-400">{item.sku}</span>
                    </Td>
                    <Td>{item.quantity ?? item.on_hand ?? "—"}</Td>
                    <Td>{item.reorder_level ?? "—"}</Td>
                    <Td>{item.expiry_date || item.earliest_expiry || "—"}</Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          );
        }}
      </QueryState>
    </div>
  );
}
