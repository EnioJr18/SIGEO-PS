import { lazy } from "react";

import { Routes, Route } from "react-router-dom";

const Home = lazy(() => import("../pages/Home.jsx"));
const Projetos = lazy(() => import("../features/events/pages/Projetos.jsx"));
const CriarEvento = lazy(
  () => import("../features/events/pages/CriarEvento.jsx"),
);
const Login = lazy(() => import("../features/auth/pages/Login.jsx"));
const Cadastro = lazy(() => import("../features/auth/pages/Cadastro.jsx"));
const DocumentosLegais = lazy(
  () => import("../features/privacy/pages/DocumentosLegais.jsx"),
);
const DashboardImpacto = lazy(
  () => import("../features/impact/pages/DashboardImpacto.jsx"),
);
const EncerramentosAdmin = lazy(
  () => import("../features/privacy/pages/EncerramentosAdmin.jsx"),
);
const PainelOrganizador = lazy(
  () => import("../features/events/pages/PainelOrganizador.jsx"),
);
const ListaInscritos = lazy(
  () => import("../features/events/pages/ListaInscritos.jsx"),
);
const PainelParticipante = lazy(
  () => import("../features/enrollments/pages/PainelParticipante.jsx"),
);
const Perfil = lazy(() => import("../features/profile/pages/Perfil.jsx"));

import ProtectedRoute from "../features/auth/components/ProtectedRoute.jsx";

export default function AppRoutes({
  ORGANIZER_ROLES,
  PARTICIPANT_ROLES,
  authStatus,
  canManageClosure,
  canManageEvents,
  canParticipate,
  eventoSelecionado,
  eventos,
  handleCategoryFilter,
  handleLogin,
  handleParticipar,
  handleRegister,
  handleSearch,
  isLoadingEventos,
  loginError,
  loginSuccess,
  minhasInscricoes,
  recommendationsVersion,
  refreshEventos,
  registerError,
  registerSuccess,
  searchValue,
  setEventoSelecionado,
  setSearchValue,
  setToastMessage,
  userRole,
}) {
  return (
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
  );
}
