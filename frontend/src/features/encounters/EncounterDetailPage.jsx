import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, getClinicId } from "@/lib/apiClient";
import { qk } from "@/lib/queryKeys";
import { PageHeader } from "@/components/ui/PageHeader";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { Label } from "@/components/ui/Label";
import { Alert } from "@/components/ui/Alert";
import { QueryState } from "@/components/QueryState";

export function EncounterDetailPage() {
  const { encounterId } = useParams();
  const clinicId = getClinicId();
  const [note, setNote] = useState("");
  const [vitals, setVitals] = useState({ bp_systolic: "", bp_diastolic: "", pulse: "", temperature_c: "" });
  const [error, setError] = useState("");
  const qc = useQueryClient();

  const query = useQuery({
    queryKey: qk.encounter(clinicId, encounterId),
    queryFn: () => api.get(`/api/encounters/${encounterId}/`),
    enabled: Boolean(clinicId && encounterId),
  });

  const save = useMutation({
    mutationFn: (body) => api.patch(`/api/encounters/${encounterId}/`, body),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.encounter(clinicId, encounterId) }),
    onError: (e) => setError(e.message),
  });

  const addVitals = useMutation({
    mutationFn: () => api.post(`/api/encounters/${encounterId}/vitals/`, vitals),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.encounter(clinicId, encounterId) }),
    onError: (e) => setError(e.message),
  });

  const sign = useMutation({
    mutationFn: () => api.post(`/api/encounters/${encounterId}/sign/`, {}),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.encounter(clinicId, encounterId) }),
    onError: (e) => setError(e.message),
  });

  return (
    <div>
      <PageHeader
        title="Encounter"
        actions={
          <Button asChild variant="secondary">
            <Link to="/app/encounters">Back</Link>
          </Button>
        }
      />
      {error ? <Alert tone="error" className="mb-4">{error}</Alert> : null}
      <QueryState query={query}>
        {(e) => (
          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <p className="text-sm text-slate-500">Status: {e.status}</p>
              <p className="mt-2 text-sm">Patient: {e.patient_name || e.patient}</p>
              <p className="mt-1 text-sm">Chief complaint: {e.chief_complaint || "—"}</p>
              <div className="mt-4">
                <Label>Clinical note</Label>
                <textarea
                  className="min-h-32 w-full rounded-lg border border-slate-200 p-3 text-sm"
                  defaultValue={e.notes || e.soap_note || ""}
                  onChange={(ev) => setNote(ev.target.value)}
                />
                <div className="mt-3 flex gap-2">
                  <Button
                    variant="secondary"
                    onClick={() => save.mutate({ notes: note || e.notes })}
                    disabled={e.status === "SIGNED"}
                  >
                    Save note
                  </Button>
                  <Button onClick={() => sign.mutate()} disabled={e.status === "SIGNED" || sign.isPending}>
                    Sign encounter
                  </Button>
                </div>
              </div>
            </Card>
            <Card>
              <h3 className="font-semibold">Add vitals</h3>
              <div className="mt-3 grid grid-cols-2 gap-3">
                {Object.keys(vitals).map((k) => (
                  <div key={k}>
                    <Label>{k}</Label>
                    <Input value={vitals[k]} onChange={(ev) => setVitals({ ...vitals, [k]: ev.target.value })} />
                  </div>
                ))}
              </div>
              <Button className="mt-3" variant="accent" onClick={() => addVitals.mutate()} disabled={e.status === "SIGNED"}>
                Record vitals
              </Button>
              {e.vitals?.length ? (
                <ul className="mt-4 space-y-1 text-sm text-slate-600">
                  {e.vitals.map((v, i) => (
                    <li key={i}>
                      BP {v.bp_systolic}/{v.bp_diastolic} · Pulse {v.pulse} · Temp {v.temperature_c}
                    </li>
                  ))}
                </ul>
              ) : null}
            </Card>
          </div>
        )}
      </QueryState>
    </div>
  );
}
