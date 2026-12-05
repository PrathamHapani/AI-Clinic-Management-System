import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Label } from "@/components/ui/Label";
import { Card } from "@/components/ui/Card";
import { Alert } from "@/components/ui/Alert";
import { useAuth } from "./AuthContext";

const schema = z.object({
  login: z.string().min(1, "Email or username is required"),
  password: z.string().min(1, "Password is required"),
});

const twoFaSchema = z.object({
  code: z.string().optional(),
  recovery_code: z.string().optional(),
});

export function LoginPage() {
  const { login, verify2fa, isAuthenticated, bootstrapped } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [requires2fa, setRequires2fa] = useState(false);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const form = useForm({
    resolver: zodResolver(schema),
    defaultValues: { login: "", password: "" },
  });

  const twoFaForm = useForm({
    resolver: zodResolver(twoFaSchema),
    defaultValues: { code: "", recovery_code: "" },
  });

  if (bootstrapped && isAuthenticated && !requires2fa) {
    return <Navigate to={location.state?.from?.pathname || "/app"} replace />;
  }

  async function onSubmit(values) {
    setError("");
    setSubmitting(true);
    try {
      const result = await login(values);
      if (result.requires2fa) {
        setRequires2fa(true);
        return;
      }
      navigate(location.state?.from?.pathname || "/app", { replace: true });
    } catch (e) {
      setError(e.message || "Login failed");
    } finally {
      setSubmitting(false);
    }
  }

  async function onVerify(values) {
    setError("");
    setSubmitting(true);
    try {
      await verify2fa({
        code: values.code || undefined,
        recovery_code: values.recovery_code || undefined,
      });
      navigate("/app", { replace: true });
    } catch (e) {
      setError(e.message || "Verification failed");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-primary-50 via-white to-accent-50 px-4">
      <Card className="w-full max-w-md">
        <div className="mb-6">
          <p className="text-sm font-semibold text-primary-600">AI Clinic</p>
          <h1 className="mt-1 text-2xl font-semibold text-slate-900">
            {requires2fa ? "Two-factor verification" : "Sign in"}
          </h1>
          <p className="mt-1 text-sm text-slate-500">
            Session-based access for clinic staff. No tokens stored in the browser.
          </p>
        </div>

        {error ? <Alert tone="error" className="mb-4">{error}</Alert> : null}

        {!requires2fa ? (
          <form className="space-y-4" onSubmit={form.handleSubmit(onSubmit)} noValidate>
            <div>
              <Label htmlFor="login">Email or username</Label>
              <Input id="login" autoComplete="username" {...form.register("login")} />
              {form.formState.errors.login ? (
                <p className="mt-1 text-xs text-red-600">{form.formState.errors.login.message}</p>
              ) : null}
            </div>
            <div>
              <Label htmlFor="password">Password</Label>
              <Input
                id="password"
                type="password"
                autoComplete="current-password"
                {...form.register("password")}
              />
              {form.formState.errors.password ? (
                <p className="mt-1 text-xs text-red-600">{form.formState.errors.password.message}</p>
              ) : null}
            </div>
            <Button type="submit" className="w-full" disabled={submitting}>
              {submitting ? "Signing in…" : "Sign in"}
            </Button>
          </form>
        ) : (
          <form className="space-y-4" onSubmit={twoFaForm.handleSubmit(onVerify)} noValidate>
            <div>
              <Label htmlFor="code">Authenticator code</Label>
              <Input id="code" inputMode="numeric" autoComplete="one-time-code" {...twoFaForm.register("code")} />
            </div>
            <div>
              <Label htmlFor="recovery_code">Or recovery code</Label>
              <Input id="recovery_code" {...twoFaForm.register("recovery_code")} />
            </div>
            <Button type="submit" className="w-full" disabled={submitting}>
              {submitting ? "Verifying…" : "Verify"}
            </Button>
          </form>
        )}
      </Card>
    </div>
  );
}
