import { useEffect, useState } from "react";
export default function useFeedback(location, navigate) {
  const [toastMessage, setToastMessage] = useState("");
  const displayedToastMessage = location.state?.accessDenied
    ? "Seu perfil não tem acesso a esta página."
    : toastMessage;
  useEffect(() => {
    if (!location.state?.accessDenied) return undefined;
    const timer = setTimeout(() => {
      navigate(location.pathname, { replace: true, state: null });
    }, 3500);
    return () => clearTimeout(timer);
  }, [location.pathname, location.state, navigate]);

  useEffect(() => {
    if (toastMessage) {
      const timer = setTimeout(() => setToastMessage(""), 3500);
      return () => clearTimeout(timer);
    }
  }, [toastMessage]);

  return { setToastMessage, displayedToastMessage };
}
