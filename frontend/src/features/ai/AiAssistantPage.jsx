import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { api } from "@/lib/apiClient";
import { PageHeader } from "@/components/ui/PageHeader";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { Label } from "@/components/ui/Label";
import { Alert } from "@/components/ui/Alert";
import { RequireRole } from "@/features/auth/RequireRole";
import { ROLES } from "@/lib/permissions";
import { useAuth } from "@/features/auth/AuthContext";

export function AiAssistantPage() {
  return (
    <RequireRole roles={[ROLES.DOCTOR, ROLES.ADMIN, ROLES.OWNER]}>
      <Inner />
    </RequireRole>
  );
}

function Inner() {
  const { currentClinic } = useAuth();
  const [encounter, setEncounter] = useState("");
  const [draft, setDraft] = useState(null);
  const [error, setError] = useState("");

  const generate = useMutation({
    mutationFn: () => api.post("/api/ai/notes/draft/", { encounter }),
    onSuccess: (data) => {
      setDraft(data);
      setError("");
    },
    onError: (e) => setError(e.message),
  });

  const decide = useMutation({
    mutationFn: ({ id, action }) => api.post(`/api/ai/outputs/${id}/${action}/`, {}),
    onSuccess: () => setDraft(null),
    onError: (e) => setError(e.message),
  });

  if (!currentClinic?.ai_enabled) {
    return (
      <div>
        <PageHeader title="AI Assistant" />
        <Alert tone="warning">
          AI is disabled for this clinic (<code>ai_enabled=false</code>). Enable it on the
          clinic record after legal/vendor review.
        </Alert>
      </div>
    );
  }

  return (
    <div>
      <PageHeader
        title="AI Assistant"
        description="Drafts only — clinician must approve before clinical use"
      />
      {error ? <Alert tone="error" className="mb-4">{error}</Alert> : null}
      <Card className="max-w-2xl">
        <Alert tone="info" className="mb-4">
          Outputs are de-identified before the provider call. Fake provider is default in
          development.
        </Alert>
        <Label>Encounter ID</Label>
        <Input value={encounter} onChange={(e) => setEncounter(e.target.value)} />
        <Button className="mt-3" onClick={() => generate.mutate()} disabled={generate.isPending}>
          Generate note draft
        </Button>
        {draft ? (
          <div className="mt-6 rounded-lg border border-slate-200 bg-slate-50 p-4">
            <p className="text-xs uppercase tracking-wide text-slate-500">Draft output</p>
            <pre className="mt-2 whitespace-pre-wrap text-sm text-slate-800">
              {draft.content || draft.draft || JSON.stringify(draft, null, 2)}
            </pre>
            <div className="mt-3 flex gap-2">
              <Button
                onClick={() => decide.mutate({ id: draft.id || draft.output_id, action: "approve" })}
              >
                Approve
              </Button>
              <Button
                variant="danger"
                onClick={() => decide.mutate({ id: draft.id || draft.output_id, action: "reject" })}
              >
                Reject
              </Button>
            </div>
          </div>
        ) : null}
      </Card>
    </div>
  );
}
