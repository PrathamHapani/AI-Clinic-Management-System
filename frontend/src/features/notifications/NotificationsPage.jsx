import { PageHeader } from "@/components/ui/PageHeader";
import { Card } from "@/components/ui/Card";
import { Alert } from "@/components/ui/Alert";

export function NotificationsPage() {
  return (
    <div>
      <PageHeader
        title="Notifications"
        description="Outbound SMS/email/WhatsApp are queued by the backend"
      />
      <Alert tone="info" className="mb-4">
        There is no staff inbox API yet. Appointment reminders and portal messages are
        enqueued server-side (Celery eager + fake provider in local/dev).
      </Alert>
      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <h2 className="font-semibold text-slate-900">Delivery model</h2>
          <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-slate-600">
            <li>Deduped with <code>dedupe_key</code></li>
            <li>Respects opt-out and quiet hours</li>
            <li>Production needs Redis + Celery worker/beat</li>
            <li>India: DLT SMS templates and WhatsApp Business opt-in</li>
          </ul>
        </Card>
        <Card>
          <h2 className="font-semibold text-slate-900">Known gaps</h2>
          <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-slate-600">
            <li>OTP delivery may not reach real devices in demo mode</li>
            <li>No per-user notification list endpoint in Phase 18</li>
          </ul>
        </Card>
      </div>
    </div>
  );
}
