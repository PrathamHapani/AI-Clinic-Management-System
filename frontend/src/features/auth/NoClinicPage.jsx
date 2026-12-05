import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { useAuth } from "./AuthContext";

export function NoClinicPage() {
  const { logout, user } = useAuth();
  return (
    <div className="flex min-h-screen items-center justify-center px-4">
      <Card className="max-w-md text-center">
        <h1 className="text-xl font-semibold text-slate-900">No clinic membership</h1>
        <p className="mt-2 text-sm text-slate-500">
          {user?.email || "Your account"} is signed in but is not assigned to any clinic.
          Ask an administrator to grant access.
        </p>
        <Button className="mt-6" variant="secondary" onClick={() => logout()}>
          Sign out
        </Button>
      </Card>
    </div>
  );
}
