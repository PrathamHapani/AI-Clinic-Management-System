import { describe, expect, it } from "vitest";
import { canAccessNav, hasAnyRole, ROLES } from "./permissions";

describe("permissions", () => {
  it("checks role membership", () => {
    expect(hasAnyRole([ROLES.DOCTOR], [ROLES.DOCTOR, ROLES.ADMIN])).toBe(true);
    expect(hasAnyRole([ROLES.RECEPTION], [ROLES.DOCTOR])).toBe(false);
  });

  it("gates navigation keys", () => {
    expect(canAccessNav([ROLES.RECEPTION], "patients")).toBe(true);
    expect(canAccessNav([ROLES.RECEPTION], "staff")).toBe(false);
    expect(canAccessNav([ROLES.ADMIN], "staff")).toBe(true);
  });
});
