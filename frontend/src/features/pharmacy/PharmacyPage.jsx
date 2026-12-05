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
import { Badge } from "@/components/ui/Badge";
import { Table, THead, Th, Td } from "@/components/ui/Table";
import { QueryState } from "@/components/QueryState";
import { RequireRole } from "@/features/auth/RequireRole";
import { ROLES } from "@/lib/permissions";

export function PharmacyPage() {
  return (
    <RequireRole roles={[ROLES.PHARMACY, ROLES.ADMIN, ROLES.OWNER]}>
      <Inner />
    </RequireRole>
  );
}

function Inner() {
  const clinicId = getClinicId();
  const [form, setForm] = useState({ prescription: "", item_id: "", quantity: "1" });
  const [error, setError] = useState("");
  const qc = useQueryClient();

  const queue = useQuery({
    queryKey: qk.pharmacyQueue(clinicId, {}),
    queryFn: () => api.get("/api/prescriptions/", { params: { status: "ISSUED" } }),
    enabled: Boolean(clinicId),
  });

  const dispense = useMutation({
    mutationFn: () =>
      api.post("/api/pharmacy/dispense/", {
        prescription: form.prescription,
        lines: [{ inventory_item: form.item_id, quantity: Number(form.quantity) }],
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["pharmacyQueue", clinicId] });
      setError("");
    },
    onError: (e) => setError(e.message),
  });

  return (
    <div>
      <PageHeader title="Pharmacy" description="Dispense issued prescriptions" />
      {error ? <Alert tone="error" className="mb-4">{error}</Alert> : null}
      <Card className="mb-6 grid gap-3 sm:grid-cols-3">
        <div>
          <Label>Prescription ID</Label>
          <Input value={form.prescription} onChange={(e) => setForm({ ...form, prescription: e.target.value })} />
        </div>
        <div>
          <Label>Inventory item ID</Label>
          <Input value={form.item_id} onChange={(e) => setForm({ ...form, item_id: e.target.value })} />
        </div>
        <div>
          <Label>Quantity</Label>
          <Input value={form.quantity} onChange={(e) => setForm({ ...form, quantity: e.target.value })} />
        </div>
        <Button onClick={() => dispense.mutate()} disabled={dispense.isPending}>
          Dispense
        </Button>
      </Card>
      <QueryState query={queue} emptyTitle="No issued prescriptions in queue">
        {(data) => {
          const rows = data.results || data;
          return (
            <Table>
              <THead>
                <tr>
                  <Th>ID</Th>
                  <Th>Patient</Th>
                  <Th>Status</Th>
                </tr>
              </THead>
              <tbody>
                {rows.map((rx) => (
                  <tr key={rx.id}>
                    <Td className="font-mono text-xs">{rx.id}</Td>
                    <Td>{rx.patient_name || rx.patient}</Td>
                    <Td>
                      <Badge tone="info">{rx.status}</Badge>
                    </Td>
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
