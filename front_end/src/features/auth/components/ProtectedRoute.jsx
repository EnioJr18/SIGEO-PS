import { Navigate, useLocation } from "react-router-dom";
import LoadingState from "../../../shared/ui/LoadingState.jsx";

export default function ProtectedRoute({
  authStatus,
  userRole,
  allowedRoles,
  children,
}) {
  const location = useLocation();

  if (authStatus === "checking") {
    return (
      <div
        className="min-h-[50vh] flex items-center justify-center"
        role="status"
        aria-live="polite"
      >
        <LoadingState text="Validando sua sessão..." />
      </div>
    );
  }

  if (authStatus !== "authenticated") {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }

  if (!allowedRoles.includes(userRole)) {
    return <Navigate to="/" replace state={{ accessDenied: true }} />;
  }

  return children;
}
