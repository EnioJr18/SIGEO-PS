import { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  LoaderCircle,
  Sparkles,
} from "lucide-react";
import { Link } from "react-router-dom";
import EventCard from "../../events/components/EventCard.jsx";
import Button from "../../../shared/ui/Button.jsx";
import { getRecommendationExplanation } from "../service.js";

const dimensionLabels = {
  categorias: "Categorias",
  habilidades: "Habilidades",
  disponibilidade: "Disponibilidade",
  localizacao: "Localização aproximada",
};

function formatScore(value) {
  return new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 2 }).format(
    value,
  );
}

function getExplanationError(error) {
  if (error.status === 400) {
    return "Confira se a personalização está ativa e se suas preferências têm critérios preenchidos.";
  }
  if (error.status === 401)
    return "Sua sessão expirou. Entre novamente para solicitar uma explicação.";
  if (error.status === 403)
    return "Esta explicação está disponível somente para participantes.";
  if (error.status === 404)
    return "Este projeto não está mais entre as oportunidades elegíveis.";
  if (error.status === 429) return "O limite de solicitações foi atingido.";
  if (error.status === 503)
    return "O serviço está temporariamente indisponível. Tente novamente mais tarde.";
  return "Não foi possível gerar a explicação agora. Tente novamente.";
}

export default function RecomendacaoCard({
  resultado,
  onDetails,
  onEventUnavailable,
}) {
  const [explanation, setExplanation] = useState(null);
  const [explanationError, setExplanationError] = useState("");
  const [explanationErrorStatus, setExplanationErrorStatus] = useState(null);
  const [isRequesting, setIsRequesting] = useState(false);
  const [retryRemainingSeconds, setRetryRemainingSeconds] = useState(0);
  const inFlight = useRef(false);
  const requestController = useRef(null);
  const event = resultado.evento;
  const eventForCard = {
    ...event,
    endereco: event.endereco_texto || "",
  };
  const score = resultado.pontuacao;
  const unevaluated = new Set(resultado.dimensoes_nao_avaliadas || []);

  useEffect(() => {
    if (retryRemainingSeconds <= 0) return undefined;
    const timer = window.setTimeout(() => {
      setRetryRemainingSeconds((remaining) => Math.max(remaining - 1, 0));
    }, 1000);
    return () => window.clearTimeout(timer);
  }, [retryRemainingSeconds]);

  useEffect(() => () => requestController.current?.abort(), []);

  const requestExplanation = async () => {
    if (inFlight.current || retryRemainingSeconds > 0) return;
    inFlight.current = true;
    setIsRequesting(true);
    setExplanationError("");
    setExplanationErrorStatus(null);
    const controller = new AbortController();
    requestController.current = controller;
    try {
      const response = await getRecommendationExplanation(event.id, {
        signal: controller.signal,
      });
      if (!controller.signal.aborted) setExplanation(response);
    } catch (error) {
      if (controller.signal.aborted) return;
      setExplanationError(getExplanationError(error));
      setExplanationErrorStatus(error.status || null);
      if (error.status === 429 && error.retryAfter) {
        const retrySeconds = Number(error.retryAfter);
        if (Number.isFinite(retrySeconds) && retrySeconds > 0) {
          setRetryRemainingSeconds(Math.ceil(retrySeconds));
        }
      }
      if (error.status === 404) onEventUnavailable();
    } finally {
      inFlight.current = false;
      if (!controller.signal.aborted) setIsRequesting(false);
    }
  };

  return (
    <EventCard evento={eventForCard} onDetails={onDetails} tone="blue">
      <div className="mt-4 space-y-4 border-t border-slate-100 pt-4">
        <div className="rounded-2xl border border-blue-100 bg-blue-50/70 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-sm font-bold text-slate-700">
              Compatibilidade
            </span>
            {score === null ? (
              <span className="text-sm font-semibold text-slate-600">
                Ainda não calculada
              </span>
            ) : (
              <span className="rounded-full bg-white px-3 py-1 text-sm font-extrabold text-blue-700">
                {formatScore(score)}% compatível
              </span>
            )}
          </div>

          <div className="mt-4 space-y-3">
            {Object.entries(dimensionLabels).map(([key, label]) => {
              const value = resultado.detalhamento?.[key];
              const isUnevaluated =
                unevaluated.has(key) || value === null || value === undefined;
              if (isUnevaluated) return null;
              const boundedValue = Math.max(0, Math.min(100, Number(value)));
              return (
                <div key={key}>
                  <div className="mb-1 flex items-center justify-between gap-3 text-xs">
                    <span className="font-semibold text-slate-600">
                      {label}
                    </span>
                    <span className="tabular-nums text-slate-500">
                      {formatScore(value)}%
                    </span>
                  </div>
                  <div
                    className="h-2 overflow-hidden rounded-full bg-white"
                    role="meter"
                    aria-label={`Compatibilidade por ${label.toLowerCase()}`}
                    aria-valuemin={0}
                    aria-valuemax={100}
                    aria-valuenow={boundedValue}
                  >
                    <div
                      className="h-full rounded-full bg-emerald-500 transition-[width] duration-300 motion-reduce:transition-none"
                      style={{ width: `${boundedValue}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
          {unevaluated.size > 0 && (
            <p className="mt-3 text-xs leading-5 text-slate-600">
              Não havia dados suficientes para comparar:{" "}
              {[...unevaluated]
                .map((key) => dimensionLabels[key] || key)
                .join(", ")}
              .
            </p>
          )}
        </div>

        {resultado.justificativas?.length > 0 && (
          <div>
            <h4 className="mb-2 text-sm font-bold text-slate-700">
              Por que esta oportunidade combina
            </h4>
            <ul className="space-y-2">
              {resultado.justificativas.map((justification, index) => (
                <li
                  key={`${event.id}-justificativa-${index}`}
                  className="flex items-start gap-2 text-sm leading-5 text-slate-600"
                >
                  <CheckCircle2
                    aria-hidden="true"
                    className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600"
                  />
                  <span>{justification}</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        {event.habilidades_desejadas?.length > 0 && (
          <p className="text-xs leading-5 text-slate-600">
            <span className="font-semibold">Habilidades desejadas: </span>
            {event.habilidades_desejadas.join(", ")}
          </p>
        )}

        <div className="space-y-3">
          <Button
            type="button"
            variant="secondary"
            className="w-full border-blue-200 text-blue-700 hover:bg-blue-50 focus-visible:ring-blue-500"
            onClick={requestExplanation}
            disabled={isRequesting || retryRemainingSeconds > 0}
            aria-busy={isRequesting}
          >
            {isRequesting ? (
              <LoaderCircle
                aria-hidden="true"
                className="h-4 w-4 animate-spin motion-reduce:animate-none"
              />
            ) : (
              <Sparkles aria-hidden="true" className="h-4 w-4" />
            )}
            {isRequesting
              ? "Preparando explicação..."
              : "Por que este projeto combina comigo?"}
          </Button>
          <p className="text-xs text-slate-500">
            Ao solicitar a explicação, um resumo da compatibilidade pode ser
            enviado ao Gemini.
          </p>

          {explanationError && (
            <div
              className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900"
              role="alert"
            >
              <p className="flex items-start gap-2">
                <AlertCircle
                  aria-hidden="true"
                  className="mt-0.5 h-4 w-4 shrink-0"
                />
                <span>
                  {explanationError}
                  {retryRemainingSeconds > 0 &&
                    ` Aguarde ${retryRemainingSeconds} segundo(s) para tentar novamente.`}
                </span>
              </p>
              {errorPreferencesLink(explanationErrorStatus)}
            </div>
          )}

          {explanation && (
            <div
              className="rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm leading-6 text-emerald-950"
              role="status"
              aria-live="polite"
            >
              <p>{explanation.explicacao}</p>
              {explanation.origem === "gemini" && (
                <p className="mt-2 flex items-center gap-1.5 text-xs font-semibold text-emerald-800">
                  <Sparkles aria-hidden="true" className="h-3.5 w-3.5" />{" "}
                  Explicação gerada com IA
                </p>
              )}
            </div>
          )}
        </div>
      </div>
    </EventCard>
  );
}

function errorPreferencesLink(status) {
  if (status !== 400) return null;
  return (
    <Link
      to="/perfil#preferencias"
      className="mt-2 inline-block font-bold text-amber-950 underline underline-offset-2 focus:outline-none focus-visible:ring-2 focus-visible:ring-amber-800 rounded"
    >
      Revisar minhas preferências
    </Link>
  );
}
