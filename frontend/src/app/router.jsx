import { createBrowserRouter, Navigate } from "react-router-dom";
import { RequireAuth } from "@/features/auth/RequireAuth";
import { LoginPage } from "@/features/auth/LoginPage";
import { NoClinicPage } from "@/features/auth/NoClinicPage";
import { StaffLayout } from "@/layouts/StaffLayout";
import { DashboardPage } from "@/features/dashboard/DashboardPage";
import { PatientsPage } from "@/features/patients/PatientsPage";
import { PatientDetailPage } from "@/features/patients/PatientDetailPage";
import { AppointmentsPage } from "@/features/appointments/AppointmentsPage";
import { EncountersPage } from "@/features/encounters/EncountersPage";
import { EncounterDetailPage } from "@/features/encounters/EncounterDetailPage";
import { PrescriptionsPage } from "@/features/prescriptions/PrescriptionsPage";
import { LabPage } from "@/features/lab/LabPage";
import { BillingPage } from "@/features/billing/BillingPage";
import { PharmacyPage } from "@/features/pharmacy/PharmacyPage";
import { InventoryPage } from "@/features/inventory/InventoryPage";
import { StaffPage } from "@/features/staff/StaffPage";
import { ReportsPage } from "@/features/reports/ReportsPage";
import { NotificationsPage } from "@/features/notifications/NotificationsPage";
import { AiAssistantPage } from "@/features/ai/AiAssistantPage";
import { PortalLayout } from "@/features/portal/PortalLayout";
import { PortalHomePage } from "@/features/portal/PortalHomePage";
import {
  PortalLoginPage,
  PortalMePage,
  PortalRegisterPage,
} from "@/features/portal/PortalAuthPages";
import { NotFoundPage } from "@/pages/NotFoundPage";

export const router = createBrowserRouter([
  { path: "/", element: <Navigate to="/app" replace /> },
  { path: "/login", element: <LoginPage /> },
  { path: "/no-clinic", element: <NoClinicPage /> },
  {
    path: "/app",
    element: (
      <RequireAuth>
        <StaffLayout />
      </RequireAuth>
    ),
    children: [
      { index: true, element: <DashboardPage /> },
      { path: "patients", element: <PatientsPage /> },
      { path: "patients/:patientId", element: <PatientDetailPage /> },
      { path: "appointments", element: <AppointmentsPage /> },
      { path: "encounters", element: <EncountersPage /> },
      { path: "encounters/:encounterId", element: <EncounterDetailPage /> },
      { path: "prescriptions", element: <PrescriptionsPage /> },
      { path: "lab", element: <LabPage /> },
      { path: "billing", element: <BillingPage /> },
      { path: "pharmacy", element: <PharmacyPage /> },
      { path: "inventory", element: <InventoryPage /> },
      { path: "staff", element: <StaffPage /> },
      { path: "reports", element: <ReportsPage /> },
      { path: "notifications", element: <NotificationsPage /> },
      { path: "ai", element: <AiAssistantPage /> },
    ],
  },
  {
    path: "/portal",
    element: <PortalLayout />,
    children: [
      { index: true, element: <PortalHomePage /> },
      { path: "register", element: <PortalRegisterPage /> },
      { path: "login", element: <PortalLoginPage /> },
      { path: "me", element: <PortalMePage /> },
    ],
  },
  { path: "*", element: <NotFoundPage /> },
]);
