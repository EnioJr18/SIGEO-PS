import { useState } from "react";

import { Home as HomeIcon, Menu, UserRound, X } from "lucide-react";

export default function Header({
  canManageClosure,
  canManageEvents,
  firstName,
  handleLogout,
  isAuthenticated,
  navigate,
  userName,
  userRole,
}) {
  const [isMobileMenuOpen, setIsMobileMenuOpen] = useState(false);
  const toggleMenu = () => setIsMobileMenuOpen((value) => !value);
  return (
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
        <div
          id="menu-principal"
          className="absolute top-full right-0 w-full lg:w-96 lg:right-4 max-h-[calc(100dvh-4rem)] overflow-y-auto bg-slate-900 border-t lg:border border-slate-800 shadow-2xl lg:rounded-b-2xl flex flex-col px-6 py-6 gap-2 transition-colors"
        >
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
  );
}
