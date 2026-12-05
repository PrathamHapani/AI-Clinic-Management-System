import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { api, getClinicId } from "@/lib/apiClient";
import { qk } from "@/lib/queryKeys";
import { PageHeader } from "@/components/ui/PageHeader";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Label } from "@/components/ui/Label";
import { Card } from "@/components/ui/Card";
import { Alert } from "@/components/ui/Alert";
import { Table, THead, Th, Td } from "@/components/ui/Table";
import { QueryState } from "@/components/QueryState";
import { formatClinicDate } from "@/lib/dates";
import { useAuth } from "@/features/auth/AuthContext";

const schema = z.object({
  first_name: z.string().min(1),
  last_name: z.string().min(1),
  phone: z.string().min(8),
  date_of_birth: z.string().optional(),
  sex: z.string().optional(),
});

export function PatientsPage() {
  const clinicId = getClinicId();
  const { currentClinic } = useAuth();
  const [search, setSearch] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [error, setError] = useState("");
  const qc = useQueryClient();

  const params = { search: search || undefined };
  const query = useQuery({
    queryKey: qk.patients(clinicId, params),
    queryFn: () => api.get("/api/patients/", { params }),
    enabled: Boolean(clinicId),
  });

  const form = useForm({
    resolver: zodResolver(schema),
    defaultValues: {
      first_name: "",
      last_name: "",
      phone: "",
      date_of_birth: "",
      sex: "",
    },
  });

  const createMutation = useMutation({
    mutationFn: (body) => api.post("/api/patients/", body),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["patients", clinicId] });
      setShowForm(false);
      form.reset();
      setError("");
    },
    onError: (e) => setError(e.message),
  });

  return (
    <div>
      <PageHeader
        title="Patients"
        description="Clinic-scoped patient registry"
        actions={
          <Button onClick={() => setShowForm((v) => !v)}>
            {showForm ? "Close" : "Register patient"}
          </Button>
        }
      />

      <div className="mb-4">
        <Label htmlFor="patient-search" className="sr-only">
          Search patients
        </Label>
        <Input
          id="patient-search"
          placeholder="Search by name or phone"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />
      </div>

      {showForm ? (
        <Card className="mb-6">
          <h2 className="mb-4 text-base font-semibold">New patient</h2>
          {error ? <Alert tone="error" className="mb-3">{error}</Alert> : null}
          <form
            className="grid gap-3 sm:grid-cols-2"
            onSubmit={form.handleSubmit((values) => createMutation.mutate(values))}
          >
            <div>
              <Label htmlFor="first_name">First name</Label>
              <Input id="first_name" {...form.register("first_name")} />
            </div>
            <div>
              <Label htmlFor="last_name">Last name</Label>
              <Input id="last_name" {...form.register("last_name")} />
            </div>
            <div>
              <Label htmlFor="phone">Phone</Label>
              <Input id="phone" {...form.register("phone")} />
            </div>
            <div>
              <Label htmlFor="date_of_birth">Date of birth</Label>
              <Input id="date_of_birth" type="date" {...form.register("date_of_birth")} />
            </div>
            <div>
              <Label htmlFor="sex">Sex</Label>
              <Input id="sex" placeholder="female / male / other" {...form.register("sex")} />
            </div>
            <div className="flex items-end">
              <Button type="submit" disabled={createMutation.isPending}>
                Save patient
              </Button>
            </div>
          </form>
        </Card>
      ) : null}

      <QueryState query={query} emptyTitle="No patients found">
        {(data) => {
          const rows = data.results || data;
          return (
            <Table>
              <THead>
                <tr>
                  <Th>Name</Th>
                  <Th>Phone</Th>
                  <Th>DOB</Th>
                  <Th>MRN</Th>
                </tr>
              </THead>
              <tbody>
                {rows.map((p) => (
                  <tr key={p.id} className="hover:bg-slate-50">
                    <Td>
                      <Link className="font-medium text-primary-600 hover:underline" to={`/app/patients/${p.id}`}>
                        {p.full_name || `${p.first_name} ${p.last_name}`}
                      </Link>
                    </Td>
                    <Td>{p.phone || "—"}</Td>
                    <Td>{formatClinicDate(p.date_of_birth, currentClinic?.timezone)}</Td>
                    <Td>{p.mrn || p.medical_record_number || "—"}</Td>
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
