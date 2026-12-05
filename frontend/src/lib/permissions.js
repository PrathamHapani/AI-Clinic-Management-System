export const ROLES = {
  OWNER: "OWNER",
  ADMIN: "ADMIN",
  DOCTOR: "DOCTOR",
  NURSE: "NURSE",
  RECEPTION: "RECEPTION",
  BILLING: "BILLING",
  PHARMACY: "PHARMACY",
  LAB: "LAB",
};

export function hasAnyRole(roles, allowed) {
  if (!roles?.length || !allowed?.length) return false;
  const set = new Set(roles);
  return allowed.some((r) => set.has(r));
}

export function canAccessNav(roles, key) {
  const map = {
    dashboard: true,
    patients: true,
    appointments: true,
    encounters: [ROLES.DOCTOR, ROLES.NURSE, ROLES.ADMIN, ROLES.OWNER],
    prescriptions: [ROLES.DOCTOR, ROLES.PHARMACY, ROLES.ADMIN, ROLES.OWNER],
    lab: [ROLES.LAB, ROLES.DOCTOR, ROLES.ADMIN, ROLES.OWNER],
    billing: [ROLES.BILLING, ROLES.ADMIN, ROLES.OWNER, ROLES.RECEPTION],
    pharmacy: [ROLES.PHARMACY, ROLES.ADMIN, ROLES.OWNER],
    inventory: [ROLES.PHARMACY, ROLES.ADMIN, ROLES.OWNER],
    staff: [ROLES.ADMIN, ROLES.OWNER],
    reports: [ROLES.ADMIN, ROLES.OWNER, ROLES.BILLING],
    notifications: true,
    ai: [ROLES.DOCTOR, ROLES.ADMIN, ROLES.OWNER],
  };
  const rule = map[key];
  if (rule === true) return true;
  if (Array.isArray(rule)) return hasAnyRole(roles, rule);
  return false;
}
