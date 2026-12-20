// Compatibility facade for existing consumers; new code imports its feature service.
export { API_BASE } from "./shared/http/client.js";
export {
  registerUser,
  loginUser,
  logoutUser,
  changePassword,
} from "./features/auth/service.js";
export { sendChatMessage } from "./features/chat/service.js";
export {
  inscreverEvento,
  getInscricoesRecebidas,
  cancelarInscricao,
  getMinhasInscricoes,
  avaliarEvento,
  getMinhasAvaliacoes,
} from "./features/enrollments/service.js";
export {
  listEventos,
  createEvento,
  sugerirDescricaoEvento,
  deleteEvento,
  updateEvento,
  getEvento,
} from "./features/events/service.js";
export { getImpactoSocial } from "./features/impact/service.js";
export { geocodificarEndereco } from "./features/location/service.js";
export {
  getPreferencias,
  updatePreferencias,
  deletePreferencias,
} from "./features/preferences/service.js";
export {
  deletePerfil,
  getClosureRequests,
  createClosureRequest,
  cancelClosureRequest,
  getAdminClosureRequests,
  getAdminClosurePlan,
  getAdminClosurePending,
  getAdminClosureAffected,
  getAdminClosureCommunications,
  registerAdminClosurePreparation,
  updateAdminClosureCommunication,
  getAdminClosureEligibility,
  authorizeAdminClosure,
  executeAdminClosure,
  reactivateAdminClosure,
  resetAdminClosureAuthorization,
} from "./features/privacy/service.js";
export {
  getProfile,
  getPerfil,
  updatePerfil,
} from "./features/profile/service.js";
export {
  getRecommendedEvents,
  getRecommendationExplanation,
} from "./features/recommendations/service.js";
