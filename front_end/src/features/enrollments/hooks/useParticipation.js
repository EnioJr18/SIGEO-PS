import { useEffect } from "react";
import {
  cancelarInscricao,
  inscreverEvento,
  getMinhasInscricoes,
} from "../service.js";
export default function useParticipation({
  isAuthenticated,
  userRole,
  navigate,
  sessionValidationId,
  minhasInscricoes,
  setMinhasInscricoes,
  setRecommendationsVersion,
  setToastMessage,
  refreshEventos,
}) {
  // ==========================================
  // EFEITOS (CARREGAMENTO INICIAL)
  // ==========================================
  useEffect(() => {
    let active = true;
    if (isAuthenticated && userRole === "comum") {
      getMinhasInscricoes()
        .then((data) => {
          if (active) setMinhasInscricoes(Array.isArray(data) ? data : []);
        })
        .catch((error) => console.error("Erro ao puxar inscrições:", error));
    }
    return () => {
      active = false;
    };
  }, [isAuthenticated, userRole, setMinhasInscricoes]);

  const handleParticipar = async (eventoId) => {
    if (!isAuthenticated) {
      setToastMessage("Você precisa entrar na sua conta!");
      setTimeout(() => navigate("/login"), 1500);
      return;
    }
    const validationId = sessionValidationId.current;
    let actionSucceeded = false;
    try {
      const inscricaoAtual = minhasInscricoes.find(
        (inscricao) => String(inscricao.evento) === String(eventoId),
      );
      if (inscricaoAtual && inscricaoAtual.status !== "cancelada") {
        await cancelarInscricao(eventoId);
        if (validationId !== sessionValidationId.current) return;
        actionSucceeded = true;
        setRecommendationsVersion((version) => version + 1);
        setToastMessage("Inscrição cancelada com sucesso.");
      } else {
        const resultado = await inscreverEvento(eventoId);
        if (validationId !== sessionValidationId.current) return;
        actionSucceeded = true;
        setRecommendationsVersion((version) => version + 1);
        setToastMessage(
          resultado?.status === "pendente"
            ? "Você entrou na lista de espera."
            : "Inscrição confirmada com sucesso! 🎉",
        );
      }
      if (validationId !== sessionValidationId.current) return;
      const atualizadas = await getMinhasInscricoes();
      if (validationId !== sessionValidationId.current) return;
      setMinhasInscricoes(Array.isArray(atualizadas) ? atualizadas : []);
      await refreshEventos();
    } catch (error) {
      if (validationId !== sessionValidationId.current) return;
      setToastMessage(
        actionSucceeded
          ? "A ação foi concluída, mas não foi possível atualizar todos os dados."
          : error.message || "Erro ao processar sua solicitação.",
      );
    }
  };

  return handleParticipar;
}
