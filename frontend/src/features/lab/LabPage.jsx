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

export function LabPage() {
  return (
    <RequireRole roles={[ROLES.LAB, ROLES.DOCTOR, ROLES.ADMIN, ROLES.OWNER]}>
      <Inner />
    </RequireRole>
  );
}

function Inner() {
  const clinicId = getClinicId();
  const [form, setForm] = useState({ patient: "", test_ids: "" });
  const [error, setError] = useState("");
  const qc = useQueryClient();

  const query = useQuery({
    queryKey: qk.labOrders(clinicId, {}),
    queryFn: () => api.get("/api/lab/orders/"),
    enabled: Boolean(clinicId),
  });

  const create = useMutation({
    mutationFn: () =>
      api.post("/api/lab/orders/", {
        patient: form.patient,
        tests: form.test_ids.split(",").map((s) => s.trim()).filter(Boolean),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["labOrders", clinicId] }),
    onError: (e) => setError(e.message),
  });

  const act = useMutation({
    mutationFn: ({ id, path }) => api.post(`/api/lab/orders/${id}/${path}/`, {}),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["labOrders", clinicId] }),
    onError: (e) => setError(e.message),
  });

  return (
    <div>
      <PageHeader title="Laboratory" description="Orders, collection, and verification" />
      {error ? <Alert tone="error" className="mb-4">{error}</Alert> : null}
      <Card className="mb-6 grid gap-3 sm:grid-cols-2">
        <div>
          <Label>Patient ID</Label>
          <Input value={form.patient} onChange={(e) => setForm({ ...form, patient: e.target.value })} />
        </div>
        <div>
          <Label>Test IDs (comma-separated)</Label>
          <Input value={form.test_ids} onChange={(e) => setForm({ ...form, test_ids: e.target.value })} />
        </div>
        <Button onClick={() => create.mutate()} disabled={create.isPending}>
          Create order
        </Button>
      </Card>
      <QueryState query={query} emptyTitle="No lab orders">
        {(data) => {
          const rows = data.results || data;
          return (
            <Table>
              <THead>
                <tr>
                  <Th>Patient</Th>
                  <Th>Status</Th>
                  <Th>Actions</Th>
                </tr>
              </THead>
              <tbody>
                {rows.map((o) => (
                  <tr key={o.id}>
                    <Td>{o.patient_name || o.patient}</Td>
                    <Td>
                      <Badge>{o.status}</Badge>
                    </Td>
                    <Td className="space-x-1">
                      <Button size="sm" variant="secondary" onClick={() => act.mutate({ id: o.id, path: "collect-sample" })}>
                        Collect
                      </Button>
                      <Button size="sm" variant="accent" onClick={() => act.mutate({ id: o.id, path: "verify" })}>
                        Verify
                      </Button>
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
