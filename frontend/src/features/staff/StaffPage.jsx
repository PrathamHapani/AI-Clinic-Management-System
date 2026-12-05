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

export function StaffPage() {
  return (
    <RequireRole roles={[ROLES.ADMIN, ROLES.OWNER]}>
      <Inner />
    </RequireRole>
  );
}

function Inner() {
  const clinicId = getClinicId();
  const [invite, setInvite] = useState({ email: "", role: "RECEPTION", full_name: "" });
  const [error, setError] = useState("");
  const qc = useQueryClient();

  const query = useQuery({
    queryKey: qk.staff(clinicId),
    queryFn: () => api.get("/api/staff/"),
    enabled: Boolean(clinicId),
  });

  const create = useMutation({
    mutationFn: () => api.post("/api/staff/", invite),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.staff(clinicId) });
      setInvite({ email: "", role: "RECEPTION", full_name: "" });
    },
    onError: (e) => setError(e.message),
  });

  const deactivate = useMutation({
    mutationFn: (userId) => api.post(`/api/staff/${userId}/deactivate/`, {}),
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.staff(clinicId) }),
    onError: (e) => setError(e.message),
  });

  return (
    <div>
      <PageHeader title="Staff" description="Invite members and manage roles" />
      {error ? <Alert tone="error" className="mb-4">{error}</Alert> : null}
      <Card className="mb-6 grid gap-3 sm:grid-cols-3">
        <div>
          <Label>Full name</Label>
          <Input value={invite.full_name} onChange={(e) => setInvite({ ...invite, full_name: e.target.value })} />
        </div>
        <div>
          <Label>Email</Label>
          <Input value={invite.email} onChange={(e) => setInvite({ ...invite, email: e.target.value })} />
        </div>
        <div>
          <Label>Role</Label>
          <Input value={invite.role} onChange={(e) => setInvite({ ...invite, role: e.target.value })} />
        </div>
        <Button onClick={() => create.mutate()}>Invite</Button>
      </Card>
      <QueryState query={query} emptyTitle="No staff members">
        {(data) => {
          const rows = data.results || data;
          return (
            <Table>
              <THead>
                <tr>
                  <Th>Name</Th>
                  <Th>Email</Th>
                  <Th>Roles</Th>
                  <Th></Th>
                </tr>
              </THead>
              <tbody>
                {rows.map((s) => (
                  <tr key={s.id || s.user_id}>
                    <Td>{s.full_name || s.user?.full_name || "—"}</Td>
                    <Td>{s.email || s.user?.email}</Td>
                    <Td>{(s.roles || s.role || []).toString()}</Td>
                    <Td>
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => deactivate.mutate(s.user_id || s.id)}
                      >
                        Deactivate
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
