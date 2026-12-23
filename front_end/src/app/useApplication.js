import useChatSession from "../features/chat/hooks/useChatSession.js";
import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import useFeedback from "../shared/hooks/useFeedback.js";
import useAuthSession from "../features/auth/hooks/useAuthSession.js";
import useProjectCatalog from "../features/events/hooks/useProjectCatalog.js";
import useParticipation from "../features/enrollments/hooks/useParticipation.js";
const ORGANIZER_ROLES = ["organizador", "admin"];
const PARTICIPANT_ROLES = ["comum"];

export default function useApplication() {
  const navigate = useNavigate();
  const location = useLocation();

  const [minhasInscricoes, setMinhasInscricoes] = useState([]);
  const [recommendationsVersion, setRecommendationsVersion] = useState(0);
  const { displayedToastMessage, setToastMessage } = useFeedback(
    location,
    navigate,
  );
  const auth = useAuthSession({
    navigate,
    setToastMessage,
    setMinhasInscricoes,
    setRecommendationsVersion,
  });
  const {
    authStatus,
    isAuthenticated,
    userName,
    userId,
    userRole,
    canManageClosure,
    sessionValidationId,
    loginError,
    loginSuccess,
    registerError,
    registerSuccess,
    handleLogin,
    handleLogout,
    handleRegister,
  } = auth;
  const catalog = useProjectCatalog();
  const {
    eventos,
    isLoadingEventos,
    searchValue,
    setSearchValue,
    refreshEventos,
    handleSearch,
    handleCategoryFilter,
  } = catalog;
  const handleParticipar = useParticipation({
    isAuthenticated,
    userRole,
    navigate,
    sessionValidationId,
    minhasInscricoes,
    setMinhasInscricoes,
    setRecommendationsVersion,
    setToastMessage,
    refreshEventos,
  });
  const displayName = userName || "Usuário";
  const firstName = displayName.trim().split(/\s+/)[0] || "Usuário";
  const canManageEvents = ORGANIZER_ROLES.includes(userRole);
  const canParticipate =
    authStatus === "anonymous" || (isAuthenticated && userRole === "comum");
  const {
    chatSessionKey,
    eventoSelecionado,
    setEventoSelecionado,
    openChatRecommendation,
  } = useChatSession({
    authStatus,
    userId,
    userRole,
    navigate,
    setToastMessage,
  });

  return {
    ORGANIZER_ROLES,
    PARTICIPANT_ROLES,
    authStatus,
    canManageClosure,
    canManageEvents,
    canParticipate,
    chatSessionKey,
    displayedToastMessage,
    eventoSelecionado,
    eventos,
    firstName,
    handleCategoryFilter,
    handleLogin,
    handleLogout,
    handleParticipar,
    handleRegister,
    handleSearch,
    isAuthenticated,
    isLoadingEventos,
    location,
    loginError,
    loginSuccess,
    minhasInscricoes,
    navigate,
    openChatRecommendation,
    recommendationsVersion,
    refreshEventos,
    registerError,
    registerSuccess,
    searchValue,
    setEventoSelecionado,
    setSearchValue,
    setToastMessage,
    userName,
    userRole,
  };
}
