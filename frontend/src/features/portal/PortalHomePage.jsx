import { Link } from "react-router-dom";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";

export function PortalHomePage() {
  return (
    <Card className="max-w-xl">
      <p className="text-sm font-semibold text-accent-700">AI Clinic</p>
      <h1 className="mt-2 text-2xl font-semibold text-slate-900">Patient portal</h1>
      <p className="mt-2 text-sm text-slate-600">
        View your prescriptions, verified lab reports, and invoices after phone/email
        verification. Staff accounts use the main app login instead.
      </p>
      <div className="mt-6 flex flex-wrap gap-2">
        <Button asChild>
          <Link to="/portal/register">Register</Link>
        </Button>
        <Button asChild variant="secondary">
          <Link to="/portal/login">Verify & continue</Link>
        </Button>
      </div>
    </Card>
  );
}
