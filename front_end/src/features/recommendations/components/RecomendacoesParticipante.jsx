import { useEffect, useState } from "react";
import { AlertTriangle, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";
import Button from "../../../shared/ui/Button.jsx";
import EmptyState from "../../../shared/ui/EmptyState.jsx";
import LoadingState from "../../../shared/ui/LoadingState.jsx";
import { getRecommendedEvents } from "../service.js";
import RecomendacaoCard from "./RecomendacaoCard.jsx";

function linkToPreferences() {
  return (
    <Link
      to="/perfil#preferencias"
      className="inline-flex rounded-full bg-blue-600 px-5 py-2.5 text-sm font-bold text-white transition-colors hover:bg-blue-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 focus-visible:ring-offset-2"
    >
      Acessar minhas preferências
    </Link>
  );
}

function getLoadErrorMessage(error) {
  if (error.status === 401)
    return "Sua sessão expirou. Entre novamente para ver recomendações pessoais.";
  if (error.status === 403)
    return "As recomendações personalizadas estão disponíveis somente para participantes.";
  if (error.status === 400)
    return "Não foi possível calcular as recomendações. Confira suas preferências.";
  if (error.status === 404)
    return "As recomendações não estão disponíveis no momento. Atualize para tentar novamente.";
  if (error.status === 429)
    return "Muitas consultas em pouco tempo. Aguarde um pouco antes de atualizar.";
  if (error.status === 503)
    return "O serviço está temporariamente indisponível. Tente novamente mais tarde.";
  return "Não foi possível carregar as recomendações agora.";
}

export default function RecomendacoesParticipante({
  authStatus,
  userRole,
  refreshVersion,
  onDetails,
}) {
  const [loadResult, setLoadResult] = useState(null);
  const [reloadVersion, setReloadVersion] = useState(0);
  const [notice, setNotice] = useState("");
  const authorized = authStatus === "authenticated" && userRole === "comum";
  const requestKey = `${refreshVersion}:${reloadVersion}`;
  const isLoading = !loadResult || loadResult.requestKey !== requestKey;
  const recommendationData =
    !isLoading && loadResult.status === "success" ? loadResult.data : null;
  const error =
    !isLoading && loadResult.status === "error" ? loadResult.error : null;

  useEffect(() => {
    let active = true;
    if (!authorized)
      return () => {
        active = false;
      };
    const controller = new AbortController();
    getRecommendedEvents({ signal: controller.signal })
      .then((data) => {
        if (active) setLoadResult({ requestKey, status: "success", data });
      })
      .catch((requestError) => {
        if (!active) return;
        setLoadResult({
          requestKey,
          status: "error",
          error: {
            status: requestError.status,
            retryAfter: requestError.retryAfter,
            message: getLoadErrorMessage(requestError),
          },
        });
      });

    return () => {
      active = false;
      controller.abort();
    };
  }, [authorized, refreshVersion, reloadVersion, requestKey]);

  if (!authorized) return null;

  return (
    <section
      id="recomendados"
      className="mb-10 scroll-mt-24"
      aria-labelledby="recomendacoes-heading"
    >
      <div className="mb-5 rounded-3xl border border-blue-100 bg-gradient-to-br from-blue-50 via-white to-emerald-50 p-5 md:p-7">
        <div className="flex items-start gap-3">
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-blue-100 text-blue-700">
            <Sparkles aria-hidden="true" className="h-5 w-5" />
          </span>
          <div>
            <h2
              id="recomendacoes-heading"
              className="text-xl font-extrabold text-slate-900 md:text-2xl"
            >
              Projetos recomendados para você
            </h2>
            <p className="mt-1 text-sm leading-6 text-slate-600">
              Usamos as preferências que você escolheu para destacar
              oportunidades. Elas podem ser alteradas a qualquer momento.
            </p>
          </div>
        </div>
      </div>

      {notice && (
        <p
          className="mb-4 rounded-xl border border-blue-200 bg-blue-50 p-3 text-sm text-blue-900"
          role="status"
          aria-live="polite"
        >
          {notice}
        </p>
      )}

      {isLoading ? (
        <div
          className="rounded-3xl border border-slate-200 bg-white p-6"
          role="status"
          aria-live="polite"
        >
          <LoadingState text="Buscando projetos compatíveis..." />
        </div>
      ) : error ? (
        <div
          className="rounded-3xl border border-amber-200 bg-amber-50 p-6"
          role="alert"
        >
          <p className="flex items-start gap-3 text-sm leading-6 text-amber-950">
            <AlertTriangle
              aria-hidden="true"
              className="mt-0.5 h-5 w-5 shrink-0"
            />
            {error.message}
            {error.retryAfter &&
              error.status === 429 &&
              ` Aguarde ${error.retryAfter} segundo(s) antes de tentar novamente.`}
          </p>
          {error.status === 400 && (
            <Link
              to="/perfil#preferencias"
              className="mt-3 inline-block font-bold text-amber-950 underline underline-offset-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-amber-800 rounded"
            >
              Revisar minhas preferências
            </Link>
          )}
          <Button
            type="button"
            variant="secondary"
            className="mt-4"
            onClick={() => setReloadVersion((version) => version + 1)}
          >
            Tentar novamente
          </Button>
        </div>
      ) : recommendationData?.estado === "sem_preferencias" ||
        recommendationData?.estado === "personalizacao_desativada" ? (
        <EmptyState
          icon={Sparkles}
          title="Ative suas preferências para personalizar"
          description="Ative suas preferências para receber recomendações de projetos compatíveis com seus interesses."
          action={linkToPreferences()}
        />
      ) : recommendationData?.estado === "criterios_insuficientes" ? (
        <EmptyState
          icon={Sparkles}
          title="Conte um pouco sobre o que você procura"
          description="Preencha algumas preferências para comparar oportunidades. Categorias, habilidades e disponibilidade são opcionais; você não precisa preencher todos os campos."
          action={linkToPreferences()}
        />
      ) : recommendationData?.estado === "sem_eventos_elegiveis" ? (
        <EmptyState
          icon={AlertTriangle}
          title="Nenhuma oportunidade elegível por enquanto"
          description="No momento, não encontramos projetos que correspondam aos critérios de recomendação. Você ainda pode consultar todos os projetos abaixo."
          action={
            <a
              href="#eventos"
              className="font-bold text-blue-700 underline underline-offset-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 rounded"
            >
              Ver todos os projetos
            </a>
          }
        />
      ) : (
        <div>
          <p className="mb-4 text-sm text-slate-600" aria-live="polite">
            {recommendationData?.resultados?.length || 0}{" "}
            {recommendationData?.resultados?.length === 1
              ? "oportunidade encontrada"
              : "oportunidades encontradas"}{" "}
            com base nos seus critérios.
          </p>
          {recommendationData?.resultados?.length ? (
            <div className="grid grid-cols-1 gap-6 md:grid-cols-2 lg:grid-cols-3">
              {recommendationData.resultados.map((resultado) => (
                <RecomendacaoCard
                  key={resultado.evento.id}
                  resultado={resultado}
                  onDetails={onDetails}
                  onEventUnavailable={() => {
                    setNotice(
                      "Uma oportunidade deixou de estar elegível e a lista está sendo atualizada.",
                    );
                    setReloadVersion((version) => version + 1);
                  }}
                />
              ))}
            </div>
          ) : (
            <EmptyState
              icon={AlertTriangle}
              title="Nenhum projeto recomendado neste momento"
              description="No momento, não encontramos projetos que correspondam aos critérios de recomendação. Você ainda pode consultar todos os projetos abaixo."
              action={
                <a
                  href="#eventos"
                  className="font-bold text-blue-700 underline underline-offset-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-blue-500 rounded"
                >
                  Ver todos os projetos
                </a>
              }
            />
          )}
        </div>
      )}
    </section>
  );
}
