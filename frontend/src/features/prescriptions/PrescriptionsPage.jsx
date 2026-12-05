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

export function PrescriptionsPage() {
  return (
    <RequireRole roles={[ROLES.DOCTOR, ROLES.PHARMACY, ROLES.ADMIN, ROLES.OWNER]}>
      <Inner />
    </RequireRole>
  );
}

function Inner() {
  const clinicId = getClinicId();
  const [form, setForm] = useState({
    patient: "",
    encounter: "",
    drug_name: "",
    dose: "",
    frequency: "",
    duration_days: "",
  });
  const [error, setError] = useState("");
  const qc = useQueryClient();

  const query = useQuery({
    queryKey: qk.prescriptions(clinicId, {}),
    queryFn: () => api.get("/api/prescriptions/"),
    enabled: Boolean(clinicId),
  });

  const create = useMutation({
    mutationFn: () =>
      api.post("/api/prescriptions/", {
        patient: form.patient,
        encounter: form.encounter || undefined,
        items: [
          {
            drug_name: form.drug_name,
            dose: form.dose,
            frequency: form.frequency,
            duration_days: Number(form.duration_days) || 1,
          },
        ],
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["prescriptions", clinicId] });
      setError("");
    },
    onError: (e) => setError(e.message),
  });

  const issue = useMutation({
    mutationFn: (id) =>
      api.post(`/api/prescriptions/${id}/issue/`, { acknowledge_allergy_warnings: true }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["prescriptions", clinicId] }),
    onError: (e) => setError(e.message),
  });

  return (
    <div>
      <PageHeader title="Prescriptions" description="Draft, issue, and review Rx" />
      {error ? <Alert tone="error" className="mb-4">{error}</Alert> : null}
      <Card className="mb-6 grid gap-3 sm:grid-cols-3">
        {["patient", "encounter", "drug_name", "dose", "frequency", "duration_days"].map((k) => (
          <div key={k}>
            <Label>{k}</Label>
            <Input value={form[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value })} />
          </div>
        ))}
        <div className="sm:col-span-3">
          <Button onClick={() => create.mutate()} disabled={create.isPending}>
            Create draft
          </Button>
        </div>
      </Card>
      <QueryState query={query} emptyTitle="No prescriptions">
        {(data) => {
          const rows = data.results || data;
          return (
            <Table>
              <THead>
                <tr>
                  <Th>Patient</Th>
                  <Th>Status</Th>
                  <Th>Items</Th>
                  <Th></Th>
                </tr>
              </THead>
              <tbody>
                {rows.map((rx) => (
                  <tr key={rx.id}>
                    <Td>{rx.patient_name || rx.patient}</Td>
                    <Td>
                      <Badge>{rx.status}</Badge>
                    </Td>
                    <Td>{rx.items?.length ?? "—"}</Td>
                    <Td>
                      {rx.status === "DRAFT" ? (
                        <Button size="sm" onClick={() => issue.mutate(rx.id)}>
                          Issue
                        </Button>
                      ) : null}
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
