import { useCallback, useState } from "react";
import { getEvento } from "../../events/service.js";
import { buildChatSessionKey } from "../chatHistory.js";

export default function useChatSession({
  authStatus,
  userId,
  userRole,
  navigate,
  setToastMessage,
}) {
  const [eventoSelecionado, setEventoSelecionado] = useState(null);
  const chatSessionKey = buildChatSessionKey({ authStatus, userId, userRole });
  const openChatRecommendation = useCallback(
    async (eventId) => {
      try {
        const event = await getEvento(eventId);
        setEventoSelecionado(event);
        navigate("/");
      } catch {
        setToastMessage("Esta oportunidade não está mais disponível.");
      }
    },
    [navigate, setToastMessage],
  );
  return {
    chatSessionKey,
    eventoSelecionado,
    setEventoSelecionado,
    openChatRecommendation,
  };
}
