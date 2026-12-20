import { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  ArrowUpRight,
  Bot,
  CalendarClock,
  Send,
  X,
} from "lucide-react";
import { sendChatMessage } from "./service.js";
import { buildChatRequestPayload } from "./chatHistory.js";

const INITIAL_MESSAGE = {
  role: "assistant",
  text: "Olá! Eu sou a inteligência artificial do SIGEO-PS. Posso ajudar com dúvidas sobre voluntariado, projetos sociais e uso da plataforma.",
};

function formatEventDate(value) {
  if (!value) return "";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return "";
  return parsed.toLocaleString("pt-BR", {
    dateStyle: "short",
    timeStyle: "short",
  });
}

function getChatErrorMessage(error) {
  if (error?.status === 401)
    return "Sua sessão expirou. Entre novamente para continuar.";
  if ([400, 429, 503].includes(error?.status) && error.message)
    return error.message;
  return "Não foi possível falar com a IA agora. Tente novamente em instantes.";
}

const Chatbot = ({ onOpenEvent }) => {
  const [isOpen, setIsOpen] = useState(false);
  const [message, setMessage] = useState("");
  const [messages, setMessages] = useState([INITIAL_MESSAGE]);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState("");
  const requestController = useRef(null);
  const requestInFlight = useRef(false);

  useEffect(() => () => requestController.current?.abort(), []);

  const handleSubmit = async (event) => {
    event.preventDefault();
    const text = message.trim();
    if (!text || requestInFlight.current) return;

    const controller = new AbortController();
    requestController.current = controller;
    requestInFlight.current = true;
    const payload = buildChatRequestPayload(text, messages);

    setMessages((current) => [...current, { role: "user", text }]);
    setMessage("");
    setErrorMessage("");
    setIsLoading(true);

    try {
      const data = await sendChatMessage(payload.message, {
        history: payload.history,
        signal: controller.signal,
      });
      if (controller.signal.aborted) return;

      setMessages((current) => [
        ...current,
        {
          role: "assistant",
          text: data?.response || "Não consegui gerar uma resposta agora.",
          origem: data?.origem,
          recomendacoes: Array.isArray(data?.recomendacoes)
            ? data.recomendacoes
            : [],
        },
      ]);
    } catch (error) {
      if (controller.signal.aborted) return;
      setErrorMessage(getChatErrorMessage(error));
    } finally {
      if (!controller.signal.aborted) {
        requestInFlight.current = false;
        requestController.current = null;
        setIsLoading(false);
      }
    }
  };

  return (
    <div className="fixed bottom-5 right-4 left-4 sm:left-auto sm:bottom-6 sm:right-6 z-[200] pointer-events-none">
      {isOpen ? (
        <div className="bg-white w-full sm:w-96 h-[min(560px,calc(100vh-7rem))] rounded-2xl shadow-2xl flex flex-col overflow-hidden border border-slate-200 animate-[translate-y-0_0.2s_ease-out] motion-reduce:animate-none pointer-events-auto">
          <div className="bg-gradient-to-r from-slate-900 to-emerald-900 text-white p-4 flex justify-between items-center shadow-md z-10">
            <div>
              <span className="font-bold flex items-center gap-2">
                <Bot aria-hidden="true" className="w-5 h-5" /> Assistente de IA
              </span>
              <p className="text-xs text-emerald-100 mt-1">
                Ajuda rápida sobre projetos e voluntariado
              </p>
            </div>
            <button
              type="button"
              onClick={() => setIsOpen(false)}
              className="text-slate-400 hover:text-white transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-300 rounded-lg"
              aria-label="Fechar chat"
            >
              <X aria-hidden="true" className="w-5 h-5" />
            </button>
          </div>

          <div
            className="flex-1 p-4 bg-slate-50 overflow-y-auto flex flex-col gap-3"
            aria-live="polite"
            aria-relevant="additions"
          >
            {messages.map((item, index) => (
              <div
                key={`${item.role}-${index}`}
                className={`p-3 rounded-2xl shadow-sm text-sm max-w-[90%] border ${
                  item.role === "user"
                    ? "bg-emerald-600 text-white border-emerald-600 rounded-tr-none self-end"
                    : "bg-white text-slate-700 border-slate-100 rounded-tl-none self-start"
                }`}
              >
                <p className="whitespace-pre-line">{item.text}</p>

                {item.role === "assistant" && item.origem && (
                  <p className="mt-2 text-[11px] font-semibold text-slate-500">
                    {item.origem === "gemini"
                      ? "Gemini"
                      : "Resposta alternativa (fallback)"}
                  </p>
                )}

                {item.role === "assistant" &&
                  item.recomendacoes?.length > 0 && (
                    <div className="mt-3 space-y-2">
                      {item.recomendacoes.map((recommendation) => (
                        <article
                          key={recommendation.evento_id}
                          className="rounded-xl border border-emerald-100 bg-emerald-50/70 p-3"
                        >
                          <div className="flex items-start justify-between gap-2">
                            <div className="min-w-0">
                              <h3 className="font-bold leading-5 text-slate-800">
                                {recommendation.titulo}
                              </h3>
                              <p className="mt-1 text-xs text-slate-600">
                                {recommendation.categoria}
                              </p>
                            </div>
                            {Number.isFinite(
                              Number(recommendation.pontuacao),
                            ) && (
                              <span className="shrink-0 rounded-full bg-white px-2 py-1 text-xs font-extrabold text-emerald-800">
                                {Number(
                                  recommendation.pontuacao,
                                ).toLocaleString("pt-BR", {
                                  maximumFractionDigits: 2,
                                })}
                                %
                              </span>
                            )}
                          </div>
                          {formatEventDate(recommendation.data_hora) && (
                            <p className="mt-2 flex items-center gap-1 text-xs text-slate-600">
                              <CalendarClock
                                aria-hidden="true"
                                className="h-3.5 w-3.5 shrink-0"
                              />
                              {formatEventDate(recommendation.data_hora)}
                            </p>
                          )}
                          {recommendation.justificativas?.length > 0 && (
                            <ul className="mt-2 space-y-1 text-xs leading-4 text-slate-600">
                              {recommendation.justificativas
                                .slice(0, 2)
                                .map((fact, factIndex) => (
                                  <li
                                    key={`${recommendation.evento_id}-fact-${factIndex}`}
                                  >
                                    {fact}
                                  </li>
                                ))}
                            </ul>
                          )}
                          <button
                            type="button"
                            onClick={() =>
                              onOpenEvent?.(recommendation.evento_id)
                            }
                            className="mt-3 inline-flex items-center gap-1 rounded-full bg-white px-3 py-1.5 text-xs font-bold text-emerald-800 transition-colors hover:bg-emerald-100 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600 motion-reduce:transition-none"
                            aria-label={`Ver projeto ${recommendation.titulo}`}
                          >
                            Ver projeto{" "}
                            <ArrowUpRight
                              aria-hidden="true"
                              className="h-3.5 w-3.5"
                            />
                          </button>
                        </article>
                      ))}
                    </div>
                  )}
              </div>
            ))}

            {isLoading && (
              <div className="bg-white p-3 rounded-2xl rounded-tl-none shadow-sm text-sm text-slate-500 max-w-[85%] border border-slate-100 self-start">
                Pensando...
              </div>
            )}

            {errorMessage && (
              <div
                className="flex items-start gap-2 text-sm text-red-700 bg-red-50 border border-red-100 p-3 rounded-2xl"
                role="alert"
              >
                <AlertCircle
                  aria-hidden="true"
                  className="w-4 h-4 mt-0.5 shrink-0"
                />
                <span>{errorMessage}</span>
              </div>
            )}
          </div>

          <p className="border-t border-slate-100 bg-white px-4 pt-2 text-xs text-slate-600">
            Suas mensagens e o histórico recente podem ser enviados ao Gemini
            para gerar respostas. Evite incluir dados pessoais sensíveis.
          </p>
          <form
            onSubmit={handleSubmit}
            className="p-3 bg-white flex gap-2 items-center"
          >
            <input
              type="text"
              value={message}
              onChange={(event) => setMessage(event.target.value)}
              placeholder="Digite sua dúvida..."
              aria-label="Mensagem para o assistente de IA"
              maxLength={1000}
              className="flex-1 bg-slate-100 rounded-full px-4 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500 disabled:opacity-60 disabled:cursor-not-allowed"
              disabled={isLoading}
            />
            <button
              type="submit"
              className="bg-emerald-600 hover:bg-emerald-500 text-white p-2 rounded-full w-10 h-10 flex items-center justify-center disabled:cursor-not-allowed disabled:opacity-50 transition-colors focus:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-emerald-500 motion-reduce:transition-none"
              disabled={isLoading || !message.trim()}
              aria-label="Enviar mensagem"
            >
              <Send
                aria-hidden="true"
                className="w-4 h-4 transform rotate-45 mb-1 mr-1"
              />
            </button>
          </form>
        </div>
      ) : (
        <button
          type="button"
          onClick={() => setIsOpen(true)}
          className="ml-auto bg-slate-900 hover:bg-slate-800 text-white w-14 h-14 rounded-full shadow-2xl flex items-center justify-center transition-transform hover:scale-110 hover:-translate-y-1 pointer-events-auto focus:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 focus-visible:ring-emerald-500 motion-reduce:transition-none"
          aria-label="Abrir assistente virtual"
        >
          <Bot aria-hidden="true" className="w-8 h-8 drop-shadow-md" />
        </button>
      )}
    </div>
  );
};

export default Chatbot;
