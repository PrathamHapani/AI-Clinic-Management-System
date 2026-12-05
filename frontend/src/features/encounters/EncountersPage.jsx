import { useState } from "react";
import { Link } from "react-router-dom";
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
import { formatClinicDateTime } from "@/lib/dates";
import { useAuth } from "@/features/auth/AuthContext";
import { ROLES } from "@/lib/permissions";
import { RequireRole } from "@/features/auth/RequireRole";

export function EncountersPage() {
  return (
    <RequireRole roles={[ROLES.DOCTOR, ROLES.NURSE, ROLES.ADMIN, ROLES.OWNER]}>
      <EncountersInner />
    </RequireRole>
  );
}

function EncountersInner() {
  const clinicId = getClinicId();
  const { currentClinic } = useAuth();
  const [form, setForm] = useState({ patient: "", appointment: "", chief_complaint: "" });
  const [error, setError] = useState("");
  const qc = useQueryClient();

  const query = useQuery({
    queryKey: qk.encounters(clinicId, {}),
    queryFn: () => api.get("/api/encounters/"),
    enabled: Boolean(clinicId),
  });

  const create = useMutation({
    mutationFn: () => api.post("/api/encounters/", form),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["encounters", clinicId] });
      setForm({ patient: "", appointment: "", chief_complaint: "" });
    },
    onError: (e) => setError(e.message),
  });

  return (
    <div>
      <PageHeader title="Encounters" description="Clinical visits and notes" />
      {error ? <Alert tone="error" className="mb-4">{error}</Alert> : null}
      <Card className="mb-6 grid gap-3 sm:grid-cols-3">
        <div>
          <Label>Patient ID</Label>
          <Input value={form.patient} onChange={(e) => setForm({ ...form, patient: e.target.value })} />
        </div>
        <div>
          <Label>Appointment ID (optional)</Label>
          <Input value={form.appointment} onChange={(e) => setForm({ ...form, appointment: e.target.value })} />
        </div>
        <div>
          <Label>Chief complaint</Label>
          <Input value={form.chief_complaint} onChange={(e) => setForm({ ...form, chief_complaint: e.target.value })} />
        </div>
        <div>
          <Button onClick={() => create.mutate()} disabled={create.isPending}>
            Start encounter
          </Button>
        </div>
      </Card>
      <QueryState query={query} emptyTitle="No encounters">
        {(data) => {
          const rows = data.results || data;
          return (
            <Table>
              <THead>
                <tr>
                  <Th>When</Th>
                  <Th>Patient</Th>
                  <Th>Status</Th>
                  <Th></Th>
                </tr>
              </THead>
              <tbody>
                {rows.map((e) => (
                  <tr key={e.id}>
                    <Td>{formatClinicDateTime(e.started_at || e.created_at, currentClinic?.timezone)}</Td>
                    <Td>{e.patient_name || e.patient}</Td>
                    <Td>
                      <Badge tone={e.status === "SIGNED" ? "success" : "info"}>{e.status}</Badge>
                    </Td>
                    <Td>
                      <Link className="text-primary-600 hover:underline" to={`/app/encounters/${e.id}`}>
                        Open
                      </Link>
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
