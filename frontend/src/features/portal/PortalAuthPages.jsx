import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "@/lib/apiClient";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Label } from "@/components/ui/Label";
import { Alert } from "@/components/ui/Alert";
import { Spinner } from "@/components/ui/Spinner";

export function PortalRegisterPage() {
  const [form, setForm] = useState({ email: "", phone: "", password: "" });
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const navigate = useNavigate();

  async function onSubmit(e) {
    e.preventDefault();
    setError("");
    try {
      await api.post("/api/portal/register/", form, { skipClinic: true });
      setMessage("Registered. Continue to verification.");
      setTimeout(() => navigate("/portal/login"), 800);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <Card className="max-w-md">
      <h1 className="text-xl font-semibold">Portal register</h1>
      {error ? <Alert tone="error" className="mt-3">{error}</Alert> : null}
      {message ? <Alert tone="success" className="mt-3">{message}</Alert> : null}
      <form className="mt-4 space-y-3" onSubmit={onSubmit}>
        <div>
          <Label>Email</Label>
          <Input value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
        </div>
        <div>
          <Label>Phone</Label>
          <Input value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
        </div>
        <div>
          <Label>Password</Label>
          <Input
            type="password"
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
          />
        </div>
        <Button type="submit">Create account</Button>
      </form>
    </Card>
  );
}

export function PortalLoginPage() {
  const [step, setStep] = useState(1);
  const [channel, setChannel] = useState({ email: "", phone: "" });
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const navigate = useNavigate();

  async function startVerify(e) {
    e.preventDefault();
    setError("");
    try {
      await api.post("/api/portal/verify/", channel, { skipClinic: true });
      setStep(2);
    } catch (err) {
      setError(err.message);
    }
  }

  async function confirm(e) {
    e.preventDefault();
    setError("");
    try {
      await api.post(
        "/api/portal/verify/confirm/",
        { ...channel, code },
        { skipClinic: true },
      );
      navigate("/portal/me");
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <Card className="max-w-md">
      <h1 className="text-xl font-semibold">Portal verification</h1>
      <p className="mt-1 text-sm text-slate-500">
        OTP may not arrive in demo mode (fake notification provider).
      </p>
      {error ? <Alert tone="error" className="mt-3">{error}</Alert> : null}
      {step === 1 ? (
        <form className="mt-4 space-y-3" onSubmit={startVerify}>
          <div>
            <Label>Email</Label>
            <Input value={channel.email} onChange={(e) => setChannel({ ...channel, email: e.target.value })} />
          </div>
          <div>
            <Label>Phone</Label>
            <Input value={channel.phone} onChange={(e) => setChannel({ ...channel, phone: e.target.value })} />
          </div>
          <Button type="submit">Send code</Button>
        </form>
      ) : (
        <form className="mt-4 space-y-3" onSubmit={confirm}>
          <div>
            <Label>Verification code</Label>
            <Input value={code} onChange={(e) => setCode(e.target.value)} />
          </div>
          <Button type="submit">Confirm</Button>
        </form>
      )}
    </Card>
  );
}

export function PortalMePage() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  async function load() {
    setError("");
    setLoading(true);
    try {
      const me = await api.get("/api/portal/me/", { skipClinic: true });
      setData(me);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, []);

  return (
    <Card>
      <h1 className="text-xl font-semibold">My portal</h1>
      {error ? <Alert tone="error" className="mt-3">{error}</Alert> : null}
      {loading ? (
        <div className="flex justify-center py-8">
          <Spinner />
        </div>
      ) : data ? (
        <pre className="mt-4 overflow-auto rounded-lg bg-slate-50 p-3 text-xs">
          {JSON.stringify(data, null, 2)}
        </pre>
      ) : null}
      <Button
        className="mt-4"
        variant="secondary"
        onClick={async () => {
          try {
            await api.post("/api/portal/consents/withdraw/", {}, { skipClinic: true });
            await load();
          } catch (err) {
            setError(err.message);
          }
        }}
      >
        Withdraw consent
      </Button>
    </Card>
  );
}
