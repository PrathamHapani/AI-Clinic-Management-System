import { describe, expect, it, beforeEach, vi } from "vitest";
import { apiClient, setClinicId, ApiError } from "./apiClient";

describe("apiClient", () => {
  beforeEach(() => {
    setClinicId("clinic-1");
    document.cookie = "csrftoken=test-csrf";
    global.fetch = vi.fn();
  });

  it("sends credentials, CSRF, and clinic header on POST", async () => {
    global.fetch.mockResolvedValue({
      ok: true,
      status: 200,
      headers: { get: () => "application/json" },
      json: async () => ({ ok: true }),
    });

    await apiClient("/api/patients/", { method: "POST", body: { first_name: "A" } });

    expect(global.fetch).toHaveBeenCalled();
    const [, options] = global.fetch.mock.calls.at(-1);
    expect(options.credentials).toBe("include");
    expect(options.headers["X-CSRFToken"]).toBe("test-csrf");
    expect(options.headers["X-Clinic-ID"]).toBe("clinic-1");
    expect(options.headers["Content-Type"]).toBe("application/json");
  });

  it("throws ApiError on non-OK responses", async () => {
    global.fetch.mockResolvedValue({
      ok: false,
      status: 400,
      headers: { get: () => "application/json" },
      json: async () => ({ detail: "bad request" }),
    });

    await expect(apiClient("/api/patients/")).rejects.toBeInstanceOf(ApiError);
  });
});
