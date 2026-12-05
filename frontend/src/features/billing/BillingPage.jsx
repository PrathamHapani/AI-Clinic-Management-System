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
import { formatInr } from "@/lib/money";
import { RequireRole } from "@/features/auth/RequireRole";
import { ROLES } from "@/lib/permissions";

export function BillingPage() {
  return (
    <RequireRole roles={[ROLES.BILLING, ROLES.ADMIN, ROLES.OWNER, ROLES.RECEPTION]}>
      <Inner />
    </RequireRole>
  );
}

function Inner() {
  const clinicId = getClinicId();
  const [patient, setPatient] = useState("");
  const [payment, setPayment] = useState({ invoice: "", amount: "", method: "CASH" });
  const [error, setError] = useState("");
  const qc = useQueryClient();

  const query = useQuery({
    queryKey: qk.invoices(clinicId, {}),
    queryFn: () => api.get("/api/invoices/"),
    enabled: Boolean(clinicId),
  });

  const create = useMutation({
    mutationFn: () => api.post("/api/invoices/", { patient }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["invoices", clinicId] }),
    onError: (e) => setError(e.message),
  });

  const issue = useMutation({
    mutationFn: (id) => api.post(`/api/invoices/${id}/issue/`, {}),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["invoices", clinicId] }),
    onError: (e) => setError(e.message),
  });

  const pay = useMutation({
    mutationFn: () =>
      api.post("/api/payments/", {
        invoice: payment.invoice,
        amount: payment.amount,
        method: payment.method,
        idempotency_key: crypto.randomUUID(),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["invoices", clinicId] });
      setPayment({ invoice: "", amount: "", method: "CASH" });
    },
    onError: (e) => setError(e.message),
  });

  return (
    <div>
      <PageHeader title="Billing" description="Invoices and payments (INR)" />
      {error ? <Alert tone="error" className="mb-4">{error}</Alert> : null}
      <div className="mb-6 grid gap-4 lg:grid-cols-2">
        <Card>
          <h2 className="font-semibold">New invoice</h2>
          <Label className="mt-3">Patient ID</Label>
          <Input value={patient} onChange={(e) => setPatient(e.target.value)} />
          <Button className="mt-3" onClick={() => create.mutate()} disabled={create.isPending}>
            Create draft invoice
          </Button>
        </Card>
        <Card>
          <h2 className="font-semibold">Record payment</h2>
          <div className="mt-3 grid gap-2">
            <div>
              <Label>Invoice ID</Label>
              <Input value={payment.invoice} onChange={(e) => setPayment({ ...payment, invoice: e.target.value })} />
            </div>
            <div>
              <Label>Amount</Label>
              <Input value={payment.amount} onChange={(e) => setPayment({ ...payment, amount: e.target.value })} />
            </div>
            <div>
              <Label>Method</Label>
              <Input value={payment.method} onChange={(e) => setPayment({ ...payment, method: e.target.value })} />
            </div>
            <Button variant="accent" onClick={() => pay.mutate()} disabled={pay.isPending}>
              Take payment
            </Button>
          </div>
        </Card>
      </div>
      <QueryState query={query} emptyTitle="No invoices">
        {(data) => {
          const rows = data.results || data;
          return (
            <Table>
              <THead>
                <tr>
                  <Th>Patient</Th>
                  <Th>Status</Th>
                  <Th>Total</Th>
                  <Th>Balance</Th>
                  <Th></Th>
                </tr>
              </THead>
              <tbody>
                {rows.map((inv) => (
                  <tr key={inv.id}>
                    <Td>{inv.patient_name || inv.patient}</Td>
                    <Td>
                      <Badge>{inv.status}</Badge>
                    </Td>
                    <Td>{formatInr(inv.total || inv.grand_total)}</Td>
                    <Td>{formatInr(inv.balance_due ?? inv.balance)}</Td>
                    <Td>
                      {inv.status === "DRAFT" ? (
                        <Button size="sm" onClick={() => issue.mutate(inv.id)}>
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
