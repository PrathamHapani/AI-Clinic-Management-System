import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, getClinicId } from "@/lib/apiClient";
import { qk } from "@/lib/queryKeys";
import { PageHeader } from "@/components/ui/PageHeader";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { Label } from "@/components/ui/Label";
import { Alert } from "@/components/ui/Alert";
import { Table, THead, Th, Td } from "@/components/ui/Table";
import { QueryState } from "@/components/QueryState";
import { formatClinicDateTime } from "@/lib/dates";
import { useAuth } from "@/features/auth/AuthContext";

const statusTone = {
  SCHEDULED: "info",
  CHECKED_IN: "warning",
  IN_PROGRESS: "info",
  COMPLETED: "success",
  CANCELLED: "danger",
  NO_SHOW: "danger",
};

export function AppointmentsPage() {
  const clinicId = getClinicId();
  const { currentClinic } = useAuth();
  const [tab, setTab] = useState("today");
  const [showBook, setShowBook] = useState(false);
  const [error, setError] = useState("");
  const [form, setForm] = useState({
    patient_id: "",
    doctor_id: "",
    starts_at: "",
    reason: "",
  });
  const qc = useQueryClient();

  const todayQuery = useQuery({
    queryKey: qk.appointments(clinicId, { view: "today" }),
    queryFn: () => api.get("/api/appointments/today/"),
    enabled: Boolean(clinicId) && tab === "today",
  });

  const listQuery = useQuery({
    queryKey: qk.appointments(clinicId, { view: "list" }),
    queryFn: () => api.get("/api/appointments/"),
    enabled: Boolean(clinicId) && tab === "all",
  });

  const action = useMutation({
    mutationFn: ({ id, path, body }) => api.post(`/api/appointments/${id}/${path}/`, body || {}),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["appointments", clinicId] });
      setError("");
    },
    onError: (e) => setError(e.message),
  });

  const book = useMutation({
    mutationFn: () =>
      api.post("/api/appointments/", {
        patient: form.patient_id,
        doctor: form.doctor_id,
        starts_at: form.starts_at,
        reason: form.reason,
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["appointments", clinicId] });
      setShowBook(false);
      setForm({ patient_id: "", doctor_id: "", starts_at: "", reason: "" });
    },
    onError: (e) => setError(e.message),
  });

  const activeQuery = tab === "today" ? todayQuery : listQuery;

  return (
    <div>
      <PageHeader
        title="Appointments"
        description="Today's queue and scheduling"
        actions={
          <Button onClick={() => setShowBook((v) => !v)}>{showBook ? "Close" : "Book"}</Button>
        }
      />

      <div className="mb-4 flex gap-2">
        <Button variant={tab === "today" ? "primary" : "secondary"} size="sm" onClick={() => setTab("today")}>
          Today
        </Button>
        <Button variant={tab === "all" ? "primary" : "secondary"} size="sm" onClick={() => setTab("all")}>
          All
        </Button>
      </div>

      {error ? <Alert tone="error" className="mb-4">{error}</Alert> : null}

      {showBook ? (
        <Card className="mb-6 grid gap-3 sm:grid-cols-2">
          <div>
            <Label>Patient ID</Label>
            <Input value={form.patient_id} onChange={(e) => setForm({ ...form, patient_id: e.target.value })} />
          </div>
          <div>
            <Label>Doctor ID</Label>
            <Input value={form.doctor_id} onChange={(e) => setForm({ ...form, doctor_id: e.target.value })} />
          </div>
          <div>
            <Label>Starts at (ISO)</Label>
            <Input type="datetime-local" value={form.starts_at} onChange={(e) => setForm({ ...form, starts_at: e.target.value })} />
          </div>
          <div>
            <Label>Reason</Label>
            <Input value={form.reason} onChange={(e) => setForm({ ...form, reason: e.target.value })} />
          </div>
          <div className="sm:col-span-2">
            <Button onClick={() => book.mutate()} disabled={book.isPending}>
              Create appointment
            </Button>
          </div>
        </Card>
      ) : null}

      <QueryState query={activeQuery} emptyTitle="No appointments">
        {(data) => {
          const rows = Array.isArray(data) ? data : data.results || data.appointments || [];
          return (
            <Table>
              <THead>
                <tr>
                  <Th>When</Th>
                  <Th>Patient</Th>
                  <Th>Doctor</Th>
                  <Th>Status</Th>
                  <Th>Actions</Th>
                </tr>
              </THead>
              <tbody>
                {rows.map((a) => (
                  <tr key={a.id}>
                    <Td>{formatClinicDateTime(a.starts_at || a.scheduled_at, currentClinic?.timezone)}</Td>
                    <Td>{a.patient_name || a.patient?.full_name || a.patient}</Td>
                    <Td>{a.doctor_name || a.doctor?.full_name || a.doctor}</Td>
                    <Td>
                      <Badge tone={statusTone[a.status] || "default"}>{a.status}</Badge>
                    </Td>
                    <Td>
                      <div className="flex flex-wrap gap-1">
                        {a.status === "SCHEDULED" ? (
                          <Button size="sm" variant="secondary" onClick={() => action.mutate({ id: a.id, path: "check-in" })}>
                            Check in
                          </Button>
                        ) : null}
                        {a.status === "CHECKED_IN" ? (
                          <Button size="sm" variant="secondary" onClick={() => action.mutate({ id: a.id, path: "start" })}>
                            Start
                          </Button>
                        ) : null}
                        {a.status === "IN_PROGRESS" ? (
                          <Button size="sm" variant="accent" onClick={() => action.mutate({ id: a.id, path: "complete" })}>
                            Complete
                          </Button>
                        ) : null}
                        {["SCHEDULED", "CHECKED_IN"].includes(a.status) ? (
                          <Button size="sm" variant="ghost" onClick={() => action.mutate({ id: a.id, path: "cancel", body: { reason: "Cancelled from UI" } })}>
                            Cancel
                          </Button>
                        ) : null}
                      </div>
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
