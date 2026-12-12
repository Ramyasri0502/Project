import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { DashboardLayout } from "./components/DashboardLayout";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { AuthProvider } from "./context/AuthContext";
import { AuditLogsPage } from "./pages/AuditLogsPage";
import { DashboardOverview } from "./pages/DashboardOverview";
import { LandingPage } from "./pages/LandingPage";
import { LoginPage } from "./pages/LoginPage";
import { MyDocumentsPage } from "./pages/MyDocumentsPage";
import { ProfilePage } from "./pages/ProfilePage";
import { RegisterPage } from "./pages/RegisterPage";
import { SharedByMePage } from "./pages/SharedByMePage";
import { SharedWithMePage } from "./pages/SharedWithMePage";
import { UploadDocumentPage } from "./pages/UploadDocumentPage";

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />

          <Route
            path="/dashboard"
            element={
              <ProtectedRoute>
                <DashboardLayout />
              </ProtectedRoute>
            }
          >
            <Route index element={<DashboardOverview />} />
            <Route path="upload" element={<UploadDocumentPage />} />
            <Route path="documents" element={<MyDocumentsPage />} />
            <Route path="shared-with-me" element={<SharedWithMePage />} />
            <Route path="shared-by-me" element={<SharedByMePage />} />
            <Route path="audit" element={<AuditLogsPage />} />
            <Route path="profile" element={<ProfilePage />} />
          </Route>

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
