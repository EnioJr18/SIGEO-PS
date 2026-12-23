import { Home as HomeIcon } from "lucide-react";

export default function Footer({ canManageEvents, isAuthenticated, navigate }) {
  return (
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
            <button
              type="button"
              onClick={() => navigate("/privacidade")}
              className="rounded text-slate-300 hover:text-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-400"
            >
              Privacidade
            </button>
            <button
              type="button"
              onClick={() => navigate("/termos")}
              className="rounded text-slate-300 hover:text-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-400"
            >
              Termos
            </button>
          </nav>
        </div>

        <div className="footer-bottom mt-8 flex flex-col gap-2 border-t border-slate-800 pt-5 pr-14 text-xs text-slate-400 sm:flex-row sm:items-center sm:justify-between sm:gap-8 sm:pr-20">
          <p>© 2026 SIGEO-PS. Todos os direitos reservados.</p>
          <p>Projetos sociais com dados, localização e participação cidadã.</p>
        </div>
      </div>
    </footer>
  );
}
