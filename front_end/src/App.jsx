import { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react";
import { Home as HomeIcon, Menu, Sparkles, UserRound, X } from "lucide-react";
import { Routes, Route, useLocation, useNavigate } from "react-router-dom";

import "./App.css";

import {
  inscreverEvento,
  listEventos,
  loginUser,
  registerUser,
  getProfile,
  getEvento,
  cancelarInscricao,
  getMinhasInscricoes,
  logoutUser,
} from "./api";
import { clearSession, readSession, saveLoginSession } from "./authSession.js";

import LoadingState from "./components/ui/LoadingState.jsx";
import RouteErrorBoundary from "./components/ui/RouteErrorBoundary.jsx";
const Home = lazy(() => import("./pages/Home.jsx"));
const Projetos = lazy(() => import("./pages/Projetos.jsx"));
const CriarEvento = lazy(() => import("./pages/CriarEvento.jsx"));
const Login = lazy(() => import("./pages/Login.jsx"));
const Cadastro = lazy(() => import("./pages/Cadastro.jsx"));
const DocumentosLegais = lazy(() => import("./pages/DocumentosLegais.jsx"));
const DashboardImpacto = lazy(() => import("./pages/DashboardImpacto.jsx"));
const EncerramentosAdmin = lazy(() => import("./pages/EncerramentosAdmin.jsx"));
const PainelOrganizador = lazy(() => import("./pages/PainelOrganizador.jsx"));
const ListaInscritos = lazy(() => import("./pages/ListaInscritos.jsx"));
const PainelParticipante = lazy(() => import("./pages/PainelParticipante.jsx"));
const Perfil = lazy(() => import("./pages/Perfil.jsx"));
const Chatbot = lazy(() => import("./Chatbot.jsx"));
import { buildChatSessionKey } from "./chatHistory";
import ProtectedRoute from "./components/auth/ProtectedRoute.jsx";

const ORGANIZER_ROLES = ["organizador", "admin"];
const PARTICIPANT_ROLES = ["comum"];

function hasStoredAuthToken() {
  const session = readSession();
  return Boolean(session.access || session.refresh);
}

function retrySessionValidation(error, isActive) {
  const retryAfter = Number(error?.retryAfter);
  const delay =
    Number.isFinite(retryAfter) && retryAfter > 0
      ? Math.max(30000, retryAfter * 1000)
      : 30000;
  window.setTimeout(() => {
    if (isActive()) window.dispatchEvent(new Event("sigeo:session-recheck"));
  }, delay);
}

export default function App() {
  const navigate = useNavigate();
  const location = useLocation();

  // ==========================================
  // ESTADOS GERAIS DA APLICAÇÃO
  // ==========================================
  const [eventos, setEventos] = useState([]);
  const [isLoadingEventos, setIsLoadingEventos] = useState(true);
  const [searchValue, setSearchValue] = useState("");
  const [toastMessage, setToastMessage] = useState("");
  const [eventoSelecionado, setEventoSelecionado] = useState(null);
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);

  // ==========================================
  // ESTADOS DE AUTENTICAÇÃO E USUÁRIO
  // ==========================================
  const [authStatus, setAuthStatus] = useState(() =>
    hasStoredAuthToken() ? "checking" : "anonymous",
  );
  const isAuthenticated = authStatus === "authenticated";
  const [userName, setUserName] = useState(
    localStorage.getItem("userName") || "",
  );
  const [userId, setUserId] = useState(null);
  const [userRole, setUserRole] = useState("");
  const [canManageClosure, setCanManageClosure] = useState(false);
  const [minhasInscricoes, setMinhasInscricoes] = useState([]);
  const [recommendationsVersion, setRecommendationsVersion] = useState(0);
  const sessionValidationId = useRef(0);

  // Estados de erro/sucesso dos formulários
  const [loginError, setLoginError] = useState("");
  const [loginSuccess, setLoginSuccess] = useState("");
  const [registerError, setRegisterError] = useState("");
  const [registerSuccess, setRegisterSuccess] = useState("");
  const displayName = userName || "Usuário";
  const firstName = displayName.trim().split(/\s+/)[0] || "Usuário";
  const canManageEvents = ORGANIZER_ROLES.includes(userRole);
  const canParticipate =
    authStatus === "anonymous" || (isAuthenticated && userRole === "comum");
  const displayedToastMessage = location.state?.accessDenied
    ? "Seu perfil não tem acesso a esta página."
    : toastMessage;
  const chatSessionKey = buildChatSessionKey({ authStatus, userId, userRole });

  useEffect(() => {
    let active = true;
    const hasToken = hasStoredAuthToken();

    if (!hasToken) {
      return () => {
        active = false;
      };
    }

    const validationId = ++sessionValidationId.current;
    getProfile()
      .then((profileInfo) => {
        if (!active || validationId !== sessionValidationId.current) return;
        setUserId(profileInfo.id ?? null);
        setUserName(
          profileInfo.username || profileInfo.first_name || "Usuário",
        );
        setUserRole(profileInfo.role || "");
        setCanManageClosure(Boolean(profileInfo.can_manage_closure));
        localStorage.setItem(
          "userName",
          profileInfo.username || profileInfo.first_name || "Usuário",
        );
        localStorage.setItem("userRole", profileInfo.role || "");
        setAuthStatus("authenticated");
      })
      .catch((error) => {
        if (!active || validationId !== sessionValidationId.current) return;
        if (error.status === 401 || error.status === 403)
          clearSession(readSession().id);
        setUserId(null);
        setUserRole("");
        setCanManageClosure(false);
        setUserName("");
        setMinhasInscricoes([]);
        if (error.status === 401 || error.status === 403) {
          setAuthStatus("anonymous");
        } else {
          setAuthStatus("checking");
          setToastMessage(
            "Não foi possível validar sua sessão agora. Tentaremos novamente.",
          );
          retrySessionValidation(
            error,
            () => active && validationId === sessionValidationId.current,
          );
        }
      });

    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!location.state?.accessDenied) return undefined;
    const timer = setTimeout(() => {
      navigate(location.pathname, { replace: true, state: null });
    }, 3500);
    return () => clearTimeout(timer);
  }, [location.pathname, location.state, navigate]);

  const refreshEventos = useCallback(async (filters = {}) => {
    try {
      setIsLoadingEventos(true);
      const data = await listEventos(filters);
      setEventos(Array.isArray(data) ? data : []);
    } catch (error) {
      console.error("Erro ao buscar projetos:", error);
    } finally {
      setIsLoadingEventos(false);
    }
  }, []);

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
    [navigate],
  );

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
  }, [isAuthenticated, userRole]);

  useEffect(() => {
    let active = true;
    const syncUserFromStorage = () => {
      const validationId = ++sessionValidationId.current;
      const hasToken = hasStoredAuthToken();
      setRecommendationsVersion((version) => version + 1);
      setMinhasInscricoes([]);
      if (!hasToken) {
        setUserId(null);
        setUserRole("");
        setCanManageClosure(false);
        setUserName("");
        setAuthStatus("anonymous");
        return;
      }

      setAuthStatus("checking");
      setUserId(null);
      setUserRole("");
      setCanManageClosure(false);
      getProfile()
        .then((profileInfo) => {
          if (!active || validationId !== sessionValidationId.current) return;
          const profileName =
            profileInfo.username || profileInfo.first_name || "Usuário";
          setUserId(profileInfo.id ?? null);
          setUserName(profileName);
          setUserRole(profileInfo.role || "");
          setCanManageClosure(Boolean(profileInfo.can_manage_closure));
          localStorage.setItem("userName", profileName);
          localStorage.setItem("userRole", profileInfo.role || "");
          setAuthStatus("authenticated");
        })
        .catch((error) => {
          if (!active || validationId !== sessionValidationId.current) return;
          if (error.status === 401 || error.status === 403)
            clearSession(readSession().id);
          setUserId(null);
          setUserName("");
          setUserRole("");
          setCanManageClosure(false);
          if (error.status === 401 || error.status === 403) {
            setAuthStatus("anonymous");
          } else {
            setAuthStatus("checking");
            setToastMessage(
              "Não foi possível validar sua sessão agora. Tentaremos novamente.",
            );
            retrySessionValidation(
              error,
              () => active && validationId === sessionValidationId.current,
            );
          }
        });
    };
    const syncUserNameFromProfile = () => {
      if (!hasStoredAuthToken()) {
        syncUserFromStorage();
        return;
      }
      setUserName(localStorage.getItem("userName") || "");
    };

    const onStorage = (event) => {
      if (event.key === "sigeoSessionId" || event.key === null)
        syncUserFromStorage();
    };
    window.addEventListener("storage", onStorage);
    window.addEventListener("sigeo:session-changed", syncUserFromStorage);
    window.addEventListener("sigeo:session-recheck", syncUserFromStorage);
    window.addEventListener("sigeo:profile-updated", syncUserNameFromProfile);

    return () => {
      active = false;
      window.removeEventListener("storage", onStorage);
      window.removeEventListener("sigeo:session-changed", syncUserFromStorage);
      window.removeEventListener("sigeo:session-recheck", syncUserFromStorage);
      window.removeEventListener(
        "sigeo:profile-updated",
        syncUserNameFromProfile,
      );
    };
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      refreshEventos();
    }, 0);

    return () => clearTimeout(timer);
  }, [refreshEventos]);

  useEffect(() => {
    if (toastMessage) {
      const timer = setTimeout(() => setToastMessage(""), 3500);
      return () => clearTimeout(timer);
    }
  }, [toastMessage]);

  // ==========================================
  // FUNÇÕES DE NAVEGAÇÃO E INTERAÇÃO
  // ==========================================
  const toggleMenu = () => setIsMobileMenuOpen(!isMobileMenuOpen);

  const handleCategoryFilter = async (categoria) => {
    try {
      const paramCategoria =
        categoria === "todas" || categoria === "Todos" ? "" : categoria;
      await refreshEventos({ categoria: paramCategoria });
      setTimeout(
        () =>
          document
            .getElementById("eventos")
            ?.scrollIntoView({ behavior: "smooth", block: "start" }),
        100,
      );
    } catch (error) {
      console.error("Erro ao filtrar projetos:", error);
    }
  };

  const handleSearch = async (event) => {
    if (event) event.preventDefault();
    try {
      await refreshEventos({ search: searchValue });
      setTimeout(
        () =>
          document
            .getElementById("eventos")
            ?.scrollIntoView({ behavior: "smooth", block: "start" }),
        200,
      );
    } catch (error) {
      console.error("Erro ao buscar projetos:", error);
    }
  };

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

  // ==========================================
  // AUTENTICAÇÃO (LOGIN, REGISTRO E LOGOUT)
  // ==========================================
  const handleLogout = async (event) => {
    if (event) event.preventDefault();
    const validationId = ++sessionValidationId.current;
    setAuthStatus("anonymous");
    setUserId(null);
    setUserRole("");
    setCanManageClosure(false);
    setUserName("");
    setMinhasInscricoes([]);
    setRecommendationsVersion((version) => version + 1);
    navigate("/");
    const result = await logoutUser();
    if (validationId === sessionValidationId.current && !result.revoked) {
      setToastMessage(
        "Sessão local encerrada. Não foi possível confirmar a revogação no servidor.",
      );
    }
  };

  const handleLogin = async ({ identifier, password }) => {
    setLoginError("");
    setLoginSuccess("");
    const validationId = ++sessionValidationId.current;
    const previousSessionId = readSession().id;
    let loginSessionId = null;
    try {
      const data = await loginUser({ username: identifier.trim(), password });
      if (
        validationId !== sessionValidationId.current ||
        previousSessionId !== readSession().id
      )
        return;
      if (!data?.access || !data?.refresh)
        throw new Error("O login não retornou tokens válidos.");
      loginSessionId = saveLoginSession(data, { notify: false });
      setAuthStatus("checking");
      setUserId(null);
      setRecommendationsVersion((version) => version + 1);

      const profileInfo = await getProfile();
      if (validationId !== sessionValidationId.current) return;
      const profileName =
        profileInfo.username || profileInfo.first_name || identifier;
      setUserId(profileInfo.id ?? null);
      localStorage.setItem("userName", profileName);
      localStorage.setItem("userRole", profileInfo.role || "");
      setUserName(profileName);
      setUserRole(profileInfo.role || "");
      setCanManageClosure(Boolean(profileInfo.can_manage_closure));
      setAuthStatus("authenticated");

      setLoginSuccess("Entrada realizada com sucesso. Redirecionando...");
      setTimeout(() => navigate("/"), 800);
    } catch (error) {
      if (validationId !== sessionValidationId.current) return;
      if (loginSessionId) clearSession(loginSessionId);
      setAuthStatus("anonymous");
      setUserId(null);
      setUserRole("");
      setCanManageClosure(false);
      setMinhasInscricoes([]);
      setRecommendationsVersion((version) => version + 1);
      setLoginError(
        error.message || "Não foi possível entrar. Confira seus dados.",
      );
    }
  };

  const handleRegister = async ({
    username,
    email,
    password,
    confirmPassword,
    role,
  }) => {
    setRegisterError("");
    setRegisterSuccess("");
    if (password !== confirmPassword) {
      setRegisterError("As senhas precisam ser iguais.");
      return;
    }
    try {
      await registerUser({
        username: username.trim(),
        email: email.trim(),
        password,
        role,
      });
      setRegisterSuccess(
        "Cadastro criado com sucesso. Agora você já pode entrar.",
      );
      setToastMessage("Cadastro criado com sucesso.");
      setTimeout(() => navigate("/login"), 1500);
    } catch (error) {
      setRegisterError(error.message || "Não foi possível criar sua conta.");
    }
  };

  return (
    <div className="flex flex-col min-h-screen">
      <a href="#conteudo-principal" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[400] focus:rounded-xl focus:bg-white focus:px-4 focus:py-3 focus:font-bold focus:text-slate-900 focus:shadow-xl">Pular para o conteúdo</a>
      {/* ==========================================
          CABEÇALHO (NAVBAR MINIMALISTA UNIVERSAL)
      ========================================== */}
      <header className="sticky top-0 z-50 border-b border-white/10 bg-slate-950/95 text-white shadow-md backdrop-blur transition-colors">
        <nav className="container mx-auto px-4 py-3 flex items-center justify-between">
          <button
            onClick={() => {
              navigate("/");
              setIsMobileMenuOpen(false);
            }}
            className="flex items-center gap-2 rounded-lg text-xl font-bold tracking-tight transition-colors hover:text-emerald-300 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-400"
          >
            <HomeIcon aria-hidden="true" className="w-6 h-6 text-emerald-400" />
            <span>SIGEO-PS</span>
          </button>

          <div className="flex items-center gap-2 sm:gap-4">
            {isAuthenticated && (
              <div className="hidden md:flex items-center gap-3 rounded-full border border-white/10 bg-white/5 px-3 py-1.5 text-sm shadow-sm">
                <span className="flex h-8 w-8 items-center justify-center rounded-full bg-emerald-500/15 text-emerald-200">
                  <UserRound aria-hidden="true" className="h-4 w-4" />
                </span>
                <span className="max-w-32 truncate font-semibold text-slate-100">
                  Olá, {firstName}
                </span>
                {userRole && (
                  <span className="rounded-full bg-slate-800 px-2 py-0.5 text-xs font-bold text-slate-300">
                    {userRole === "admin"
                      ? "Administrador"
                      : canManageEvents
                        ? "Organizador"
                        : "Participante"}
                  </span>
                )}
              </div>
            )}

            {canManageEvents && (
              <button
                onClick={() => navigate("/criar-evento")}
                className="bg-emerald-500 hover:bg-emerald-400 text-slate-950 px-4 py-2 rounded-full text-sm font-bold shadow-md transition-colors flex items-center justify-center whitespace-nowrap focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-300"
              >
                <span className="hidden sm:inline">Cadastrar projeto</span>
                <span className="sm:hidden">+ Criar</span>
              </button>
            )}

            <button
              className="text-slate-300 hover:text-white p-2 focus:outline-none focus:ring-2 focus:ring-blue-500 rounded-lg"
              onClick={toggleMenu}
              aria-label={isMobileMenuOpen ? "Fechar menu" : "Abrir menu"}
              aria-expanded={isMobileMenuOpen}
              aria-controls="menu-principal"
            >
              {isMobileMenuOpen ? (
                <X aria-hidden="true" className="w-7 h-7" />
              ) : (
                <Menu aria-hidden="true" className="w-7 h-7" />
              )}
            </button>
          </div>
        </nav>

        {isMobileMenuOpen && (
          <div id="menu-principal" className="absolute top-full right-0 w-full lg:w-96 lg:right-4 max-h-[calc(100dvh-4rem)] overflow-y-auto bg-slate-900 border-t lg:border border-slate-800 shadow-2xl lg:rounded-b-2xl flex flex-col px-6 py-6 gap-2 transition-colors">
            {isAuthenticated && (
              <div className="flex items-center justify-between pb-6 mb-2 border-b border-slate-800">
                <div>
                  <p className="text-base font-bold text-white">
                    Olá, {userName}!
                  </p>
                  <span
                    className={`text-xs px-2 py-0.5 rounded-full inline-block mt-1 ${canManageEvents ? "bg-teal-900 text-teal-300" : "bg-sky-900 text-sky-300"}`}
                  >
                    {userRole === "admin"
                      ? "Administrador"
                      : canManageEvents
                        ? "Organizador"
                        : "Participante"}
                  </span>
                </div>
              </div>
            )}

            <button
              onClick={() => {
                navigate("/");
                toggleMenu();
              }}
              className="text-left text-slate-300 hover:text-white font-medium py-3 border-b border-slate-800/50"
            >
              Início
            </button>
            <button
              onClick={() => {
                navigate("/projetos");
                toggleMenu();
              }}
              className="text-left text-slate-300 hover:text-white font-medium py-3 border-b border-slate-800/50"
            >
              Eventos
            </button>
            {canManageEvents && (
              <button
                onClick={() => {
                  navigate("/dashboard");
                  toggleMenu();
                }}
                className="text-left text-slate-300 hover:text-white font-medium py-3 border-b border-slate-800/50"
              >
                Impacto Social
              </button>
            )}
            {canManageClosure && (
              <button
                onClick={() => {
                  navigate("/admin/encerramentos");
                  toggleMenu();
                }}
                className="text-left text-slate-300 hover:text-white font-medium py-3 border-b border-slate-800/50"
              >
                Encerramentos
              </button>
            )}

            <div className="flex flex-col gap-4 pt-6 mt-2 border-t border-slate-800">
              {isAuthenticated ? (
                <>
                  {canManageEvents ? (
                    <button
                      onClick={() => {
                        navigate("/painel");
                        toggleMenu();
                      }}
                      className="text-emerald-400 font-bold text-lg text-center"
                    >
                      Meu Painel de Eventos
                    </button>
                  ) : (
                    <button
                      onClick={() => {
                        navigate("/agenda");
                        toggleMenu();
                      }}
                      className="text-emerald-400 font-bold text-lg text-center"
                    >
                      Minha Agenda
                    </button>
                  )}
                  <button
                    onClick={() => {
                      navigate("/perfil");
                      toggleMenu();
                    }}
                    className="text-blue-400 font-bold text-lg text-center"
                  >
                    Perfil e configurações
                  </button>
                  <button
                    onClick={(e) => {
                      toggleMenu();
                      handleLogout(e);
                    }}
                    className="text-center text-red-400 hover:text-red-300 font-bold py-2 mt-2 transition-colors"
                  >
                    Sair da conta
                  </button>
                </>
              ) : (
                <>
                  <button
                    onClick={() => {
                      navigate("/login");
                      toggleMenu();
                    }}
                    className="w-full py-3 bg-slate-800 hover:bg-slate-700 text-white text-center font-bold rounded-xl transition-colors"
                  >
                    Entrar
                  </button>
                  <button
                    onClick={() => {
                      navigate("/cadastro");
                      toggleMenu();
                    }}
                    className="w-full py-3 bg-emerald-600 hover:bg-emerald-500 text-white text-center font-bold rounded-xl shadow-md transition-colors"
                  >
                    Criar conta
                  </button>
                </>
              )}
            </div>
          </div>
        )}
      </header>

      {/* ==========================================
          CORPO PRINCIPAL / ROTAS
      ========================================== */}
      <main id="conteudo-principal" tabIndex="-1" className="flex-grow">
        <RouteErrorBoundary key={location.pathname}>
        <Suspense fallback={<div className="mx-auto max-w-6xl px-4 py-16" role="status"><LoadingState text="Abrindo página..." /></div>}>
        <Routes>
          <Route path="/privacidade" element={<DocumentosLegais />} />
          <Route path="/termos" element={<DocumentosLegais />} />
          <Route
            path="/"
            element={
              <Home
                eventos={eventos}
                isLoading={isLoadingEventos}
                searchValue={searchValue}
                setSearchValue={setSearchValue}
                handleSearch={handleSearch}
                handleParticipar={handleParticipar}
                minhasInscricoes={minhasInscricoes}
                canParticipate={canParticipate}
                setToastMessage={setToastMessage}
                eventoSelecionado={eventoSelecionado}
                setEventoSelecionado={setEventoSelecionado}
                handleCategoryFilter={handleCategoryFilter}
                canManageEvents={canManageEvents}
              />
            }
          />
          <Route
            path="/projetos"
            element={
              <Projetos
                eventos={eventos}
                isLoading={isLoadingEventos}
                handleParticipar={handleParticipar}
                minhasInscricoes={minhasInscricoes}
                canParticipate={canParticipate}
                authStatus={authStatus}
                userRole={userRole}
                recommendationsVersion={recommendationsVersion}
              />
            }
          />
          <Route
            path="/dashboard"
            element={
              <ProtectedRoute
                authStatus={authStatus}
                userRole={userRole}
                allowedRoles={ORGANIZER_ROLES}
              >
                <DashboardImpacto />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/encerramentos"
            element={
              <ProtectedRoute
                authStatus={authStatus}
                userRole={userRole}
                allowedRoles={canManageClosure ? [userRole] : []}
              >
                <EncerramentosAdmin />
              </ProtectedRoute>
            }
          />

          {/* Rotas de Organização e Participação */}
          <Route
            path="/painel"
            element={
              <ProtectedRoute
                authStatus={authStatus}
                userRole={userRole}
                allowedRoles={ORGANIZER_ROLES}
              >
                <PainelOrganizador
                  eventos={eventos}
                  onEventosChanged={refreshEventos}
                />
              </ProtectedRoute>
            }
          />
          <Route
            path="/painel/lista/:id"
            element={
              <ProtectedRoute
                authStatus={authStatus}
                userRole={userRole}
                allowedRoles={["organizador"]}
              >
                <ListaInscritos />
              </ProtectedRoute>
            }
          />
          <Route
            path="/agenda"
            element={
              <ProtectedRoute
                authStatus={authStatus}
                userRole={userRole}
                allowedRoles={PARTICIPANT_ROLES}
              >
                <PainelParticipante />
              </ProtectedRoute>
            }
          />
          <Route
            path="/perfil"
            element={
              <ProtectedRoute
                authStatus={authStatus}
                userRole={userRole}
                allowedRoles={["comum", "organizador", "admin"]}
              >
                <Perfil />
              </ProtectedRoute>
            }
          />

          <Route
            path="/criar-evento"
            element={
              <ProtectedRoute
                authStatus={authStatus}
                userRole={userRole}
                allowedRoles={ORGANIZER_ROLES}
              >
                <CriarEvento onEventoSaved={refreshEventos} />
              </ProtectedRoute>
            }
          />
          <Route
            path="/cadastrar-evento"
            element={
              <ProtectedRoute
                authStatus={authStatus}
                userRole={userRole}
                allowedRoles={ORGANIZER_ROLES}
              >
                <CriarEvento onEventoSaved={refreshEventos} />
              </ProtectedRoute>
            }
          />
          <Route
            path="/editar-evento/:id"
            element={
              <ProtectedRoute
                authStatus={authStatus}
                userRole={userRole}
                allowedRoles={ORGANIZER_ROLES}
              >
                <CriarEvento onEventoSaved={refreshEventos} />
              </ProtectedRoute>
            }
          />

          <Route
            path="/login"
            element={
              <Login
                onSubmit={handleLogin}
                loginError={loginError}
                loginSuccess={loginSuccess}
              />
            }
          />
          <Route
            path="/cadastro"
            element={
              <Cadastro
                onSubmit={handleRegister}
                registerError={registerError}
                registerSuccess={registerSuccess}
              />
            }
          />
        </Routes>
        </Suspense>
        </RouteErrorBoundary>

        <RouteErrorBoundary>
        <Suspense fallback={null}>
        <Chatbot
          key={chatSessionKey}
          sessionKey={chatSessionKey}
          onOpenEvent={openChatRecommendation}
        />
        </Suspense>
        </RouteErrorBoundary>

        {displayedToastMessage && (
          <div className="fixed bottom-4 left-4 right-4 sm:bottom-10 sm:left-1/2 sm:right-auto sm:-translate-x-1/2 z-[200]" role="status" aria-live="polite">
            <div className="bg-slate-900 text-white px-6 py-3.5 rounded-full shadow-2xl flex items-center gap-3 border border-slate-700">
              <Sparkles
                aria-hidden="true"
                className="w-5 h-5 text-emerald-400"
              />
              <span className="font-bold text-sm tracking-wide">
                {displayedToastMessage}
              </span>
            </div>
          </div>
        )}
      </main>

      {/* ==========================================
          RODAPÉ
      ========================================== */}
      <footer className="footer border-t border-slate-800 bg-slate-950 px-4 text-slate-300">
        <div className="container mx-auto max-w-6xl py-10 md:py-12">
          <div className="flex flex-col gap-8 md:flex-row md:items-start md:justify-between md:gap-12">
            <div className="max-w-lg">
              <button
                type="button"
                onClick={() => navigate("/")}
                className="inline-flex items-center gap-2 rounded-md text-lg font-extrabold text-white transition-colors hover:text-emerald-300 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-400"
                aria-label="Voltar para a página inicial do SIGEO-PS"
              >
                <HomeIcon
                  aria-hidden="true"
                  className="w-5 h-5 text-emerald-400"
                />
                <span>SIGEO-PS</span>
              </button>
              <p className="footer-description mt-3 max-w-lg text-sm leading-6 text-slate-300">
                Sistema de Informação Geográfica para conectar projetos sociais,
                participantes e organizadores.
              </p>
            </div>

            <nav
              className="flex flex-wrap items-center gap-x-8 gap-y-3 text-sm md:justify-end"
              aria-label="Links do rodapé"
            >
              <button
                type="button"
                onClick={() => navigate("/")}
                className="rounded text-slate-300 transition-colors hover:text-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-400"
              >
                Início
              </button>
              <button
                type="button"
                onClick={() => navigate("/projetos")}
                className="rounded text-slate-300 transition-colors hover:text-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-400"
              >
                Projetos
              </button>
              {canManageEvents && (
                <button
                  type="button"
                  onClick={() => navigate("/dashboard")}
                  className="rounded text-slate-300 transition-colors hover:text-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-400"
                >
                  Impacto Social
                </button>
              )}
              <button
                type="button"
                onClick={() => navigate(isAuthenticated ? "/perfil" : "/login")}
                className="rounded text-slate-300 transition-colors hover:text-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-400"
              >
                {isAuthenticated ? "Perfil" : "Entrar"}
              </button>
              <button type="button" onClick={() => navigate('/privacidade')} className="rounded text-slate-300 hover:text-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-400">Privacidade</button>
              <button type="button" onClick={() => navigate('/termos')} className="rounded text-slate-300 hover:text-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-400">Termos</button>
            </nav>
          </div>

          <div className="footer-bottom mt-8 flex flex-col gap-2 border-t border-slate-800 pt-5 pr-14 text-xs text-slate-400 sm:flex-row sm:items-center sm:justify-between sm:gap-8 sm:pr-20">
            <p>© 2026 SIGEO-PS. Todos os direitos reservados.</p>
            <p>
              Projetos sociais com dados, localização e participação cidadã.
            </p>
          </div>
        </div>
      </footer>
    </div>
  );
}
