import { Link, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api, getClinicId } from "@/lib/apiClient";
import { qk } from "@/lib/queryKeys";
import { PageHeader } from "@/components/ui/PageHeader";
import { Card } from "@/components/ui/Card";
import { QueryState } from "@/components/QueryState";
import { formatClinicDate } from "@/lib/dates";
import { useAuth } from "@/features/auth/AuthContext";
import { Button } from "@/components/ui/Button";

export function PatientDetailPage() {
  const { patientId } = useParams();
  const clinicId = getClinicId();
  const { currentClinic } = useAuth();
  const query = useQuery({
    queryKey: qk.patient(clinicId, patientId),
    queryFn: () => api.get(`/api/patients/${patientId}/`),
    enabled: Boolean(clinicId && patientId),
  });

  return (
    <div>
      <PageHeader
        title="Patient chart"
        actions={
          <Button asChild variant="secondary">
            <Link to="/app/patients">Back to list</Link>
          </Button>
        }
      />
      <QueryState query={query}>
        {(p) => (
          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <h2 className="text-lg font-semibold text-slate-900">
                {p.full_name || `${p.first_name} ${p.last_name}`}
              </h2>
              <dl className="mt-4 space-y-2 text-sm">
                <Row label="Phone" value={p.phone} />
                <Row label="Email" value={p.email} />
                <Row label="DOB" value={formatClinicDate(p.date_of_birth, currentClinic?.timezone)} />
                <Row label="Sex" value={p.sex} />
                <Row label="MRN" value={p.mrn || p.medical_record_number} />
                <Row label="Blood group" value={p.blood_group} />
              </dl>
            </Card>
            <Card>
              <h3 className="font-semibold text-slate-900">Quick actions</h3>
              <div className="mt-3 flex flex-wrap gap-2">
                <Button asChild variant="secondary" size="sm">
                  <Link to={`/app/appointments?patient=${p.id}`}>Book appointment</Link>
                </Button>
                <Button asChild variant="secondary" size="sm">
                  <Link to={`/app/encounters?patient=${p.id}`}>Open encounters</Link>
                </Button>
                <Button asChild variant="secondary" size="sm">
                  <Link to={`/app/billing?patient=${p.id}`}>Billing</Link>
                </Button>
              </div>
              {p.allergies?.length ? (
                <div className="mt-4">
                  <p className="text-sm font-medium text-red-700">Allergies</p>
                  <ul className="mt-1 list-disc pl-5 text-sm text-slate-700">
                    {p.allergies.map((a, i) => (
                      <li key={i}>{typeof a === "string" ? a : a.name || JSON.stringify(a)}</li>
                    ))}
                  </ul>
                </div>
              ) : (
                <p className="mt-4 text-sm text-slate-500">No allergies on file.</p>
              )}
            </Card>
          </div>
        )}
      </QueryState>
    </div>
  );
}

function Row({ label, value }) {
  return (
    <div className="flex justify-between gap-4 border-b border-slate-100 py-1">
      <dt className="text-slate-500">{label}</dt>
      <dd className="font-medium text-slate-800">{value || "—"}</dd>
    </div>
  );
}
