import { useState, useEffect } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  Calendar,
  CalendarDays,
  CalendarX,
  CheckCircle,
  Clock3,
  History,
  Settings,
  Sprout,
  Star,
} from "lucide-react";
import {
  avaliarEvento,
  cancelarInscricao,
  getMinhasAvaliacoes,
  getMinhasInscricoes,
} from "../service.js";
import Button from "../../../shared/ui/Button.jsx";
import ConfirmDialog from "../../../shared/ui/ConfirmDialog.jsx";
import EmptyState from "../../../shared/ui/EmptyState.jsx";
import LoadingState from "../../../shared/ui/LoadingState.jsx";
import useDialogFocus from "../../../shared/ui/useDialogFocus.js";

const statusStyles = {
  confirmada: "bg-emerald-50 text-emerald-700 border-emerald-200",
  pendente: "bg-amber-50 text-amber-700 border-amber-200",
  cancelada: "bg-red-50 text-red-700 border-red-200",
};

const statusLabels = {
  confirmada: "Inscrição confirmada",
  pendente: "Lista de espera",
  cancelada: "Inscrição cancelada",
};

function separarInscricoes(inscricoes) {
  const agora = Date.now();
  const futuras = [];
  const passadas = [];

  inscricoes.forEach((inscricao) => {
    if (new Date(inscricao.evento_data).getTime() >= agora) {
      futuras.push(inscricao);
    } else {
      passadas.push(inscricao);
    }
  });

  futuras.sort((a, b) => new Date(a.evento_data) - new Date(b.evento_data));
  passadas.sort((a, b) => new Date(b.evento_data) - new Date(a.evento_data));
  return { futuras, passadas };
}

function StatusBadge({ status }) {
  const normalizedStatus = status || "confirmada";
  const label = statusLabels[normalizedStatus] || statusLabels.confirmada;

  return (
    <span
      className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full border text-xs font-bold ${statusStyles[normalizedStatus] || statusStyles.confirmada}`}
    >
      <span
        className="w-1.5 h-1.5 rounded-full bg-current"
        aria-hidden="true"
      />
      {label}
    </span>
  );
}

export default function PainelParticipante() {
  const [activeTab, setActiveTab] = useState("agenda");
  const [loading, setLoading] = useState(true);
  const [mensagem, setMensagem] = useState({ tipo: "", texto: "" });
  const [confirmDialog, setConfirmDialog] = useState(null);
  const [isConfirmingAction, setIsConfirmingAction] = useState(false);
  const [avaliacaoEvento, setAvaliacaoEvento] = useState(null);
  const [nota, setNota] = useState(5);
  const [comentario, setComentario] = useState("");
  const [isSubmittingAvaliacao, setIsSubmittingAvaliacao] = useState(false);
  const [avaliacaoErro, setAvaliacaoErro] = useState("");
  const [avaliacoes, setAvaliacoes] = useState({});
  const dialogRef = useDialogFocus(Boolean(avaliacaoEvento), () => {
    if (!isSubmittingAvaliacao) setAvaliacaoEvento(null);
  });

  // Estados dos dados
  const [agenda, setAgenda] = useState([]);
  const [historico, setHistorico] = useState([]);

  const carregarDados = async () => {
    try {
      // Busca os dados do perfil e das inscrições ao mesmo tempo
      const [inscricoesResult, avaliacoesResult] = await Promise.allSettled([
        getMinhasInscricoes(),
        getMinhasAvaliacoes(),
      ]);
      if (inscricoesResult.status === "rejected") throw inscricoesResult.reason;
      if (avaliacoesResult.status === "fulfilled") {
        setAvaliacoes(
          Object.fromEntries(
            avaliacoesResult.value.map((avaliacao) => [
              avaliacao.evento,
              avaliacao,
            ]),
          ),
        );
      } else {
        setMensagem({
          tipo: "erro",
          texto:
            "Agenda carregada, mas não foi possível consultar suas avaliações.",
        });
      }

      const { futuras, passadas } = separarInscricoes(inscricoesResult.value);
      setAgenda(futuras);
      setHistorico(passadas);
    } catch (error) {
      console.error("Erro ao carregar dados:", error);
      setMensagem({
        tipo: "erro",
        texto: "Não foi possível carregar as suas informações.",
      });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const timer = setTimeout(carregarDados, 0);
    return () => clearTimeout(timer);
  }, []);

  const handleCancelarInscricao = async (inscricao) => {
    setConfirmDialog({
      title: "Cancelar inscrição?",
      description:
        "Você deixará de participar deste projeto. Essa ação pode ser refeita se ainda houver vagas.",
      confirmLabel: "Sim, cancelar",
      cancelLabel: "Voltar",
      onConfirm: async () => {
        setIsConfirmingAction(true);

        try {
          await cancelarInscricao(inscricao.evento);
          setMensagem({
            tipo: "sucesso",
            texto: "Inscrição cancelada com sucesso.",
          });
          setConfirmDialog(null);
          const inscricoesAtualizadas = await getMinhasInscricoes();
          const { futuras, passadas } = separarInscricoes(
            inscricoesAtualizadas,
          );
          setAgenda(futuras);
          setHistorico(passadas);
        } catch (error) {
          setMensagem({
            tipo: "erro",
            texto: error.message || "Erro ao cancelar inscrição.",
          });
          setConfirmDialog(null);
        } finally {
          setIsConfirmingAction(false);
        }
      },
    });
  };

  const abrirModalAvaliacao = (inscricao) => {
    setAvaliacaoEvento(inscricao);
    setNota(avaliacoes[inscricao.evento]?.nota ?? 5);
    setComentario(avaliacoes[inscricao.evento]?.comentario ?? "");
    setAvaliacaoErro("");
    setMensagem({ tipo: "", texto: "" });
  };

  const fecharModalAvaliacao = () => {
    if (isSubmittingAvaliacao) return;
    setAvaliacaoEvento(null);
    setAvaliacaoErro("");
    setComentario("");
    setNota(5);
  };

  const handleEnviarAvaliacao = async (event) => {
    event.preventDefault();
    if (!avaliacaoEvento) return;
    if (
      !Number.isInteger(nota) ||
      nota < 1 ||
      nota > 5 ||
      comentario.length > 2000
    ) {
      setAvaliacaoErro(
        "Informe uma nota de 1 a 5 e um comentário de até 2.000 caracteres.",
      );
      return;
    }

    setIsSubmittingAvaliacao(true);
    setAvaliacaoErro("");
    setMensagem({ tipo: "", texto: "" });

    try {
      const avaliacao = await avaliarEvento(avaliacaoEvento.evento, {
        nota,
        comentario,
      });
      setAvaliacoes((current) => ({
        ...current,
        [avaliacaoEvento.evento]: avaliacao,
      }));
      setMensagem({ tipo: "sucesso", texto: "Avaliação enviada com sucesso." });
      setAvaliacaoEvento(null);
      setComentario("");
      setNota(5);
    } catch (error) {
      setAvaliacaoErro(
        error.message || "Não foi possível enviar sua avaliação.",
      );
    } finally {
      setIsSubmittingAvaliacao(false);
    }
  };

  if (loading) {
    return (
      <div className="py-16 bg-slate-50 min-h-screen flex items-center justify-center">
        <LoadingState text="Carregando seu painel..." />
      </div>
    );
  }

  return (
    <div className="bg-slate-50 min-h-screen py-12">
      <div className="container mx-auto px-4 max-w-4xl">
        {/* Cabeçalho */}
        <div className="mb-8 rounded-3xl bg-gradient-to-r from-slate-900 to-emerald-900 p-6 md:p-8 text-white shadow-lg">
          <span className="inline-flex items-center gap-2 rounded-full bg-white/10 border border-white/15 px-3 py-1 text-xs font-bold text-blue-100 mb-4">
            <Sprout aria-hidden="true" className="w-4 h-4" />
            Área do participante
          </span>
          <h1 className="text-3xl md:text-4xl font-extrabold mb-2">
            Painel do Voluntário
          </h1>
          <p className="text-blue-100 text-lg max-w-2xl">
            Acompanhe sua agenda, seu histórico de impacto e gerencie sua conta.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-8">
          <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-sm hover:shadow-md transition-shadow">
            <div className="flex items-center justify-between mb-3">
              <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">
                Próximos eventos
              </span>
              <CalendarDays
                aria-hidden="true"
                className="w-5 h-5 text-emerald-600"
              />
            </div>
            <strong className="text-3xl font-extrabold text-slate-900">
              {agenda.length}
            </strong>
          </div>
          <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-sm hover:shadow-md transition-shadow">
            <div className="flex items-center justify-between mb-3">
              <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">
                Histórico
              </span>
              <History aria-hidden="true" className="w-5 h-5 text-blue-600" />
            </div>
            <strong className="text-3xl font-extrabold text-slate-900">
              {historico.length}
            </strong>
          </div>
          <div className="bg-white border border-slate-200 rounded-2xl p-5 shadow-sm hover:shadow-md transition-shadow">
            <div className="flex items-center justify-between mb-3">
              <span className="text-xs font-bold text-slate-500 uppercase tracking-wider">
                Conta
              </span>
              <Settings aria-hidden="true" className="w-5 h-5 text-slate-600" />
            </div>
            <Link
              to="/perfil"
              className="text-sm font-semibold text-blue-700 underline"
            >
              Perfil e configurações
            </Link>
          </div>
        </div>

        {/* Sistema de Abas (Tabs) */}
        <div
          className="flex flex-wrap gap-2 mb-8 border-b border-slate-200 pb-4"
          role="tablist"
          aria-label="Seções do painel do participante"
        >
          <button
            onClick={() => setActiveTab("agenda")}
            role="tab"
            aria-selected={activeTab === "agenda"}
            className={`px-6 py-2.5 rounded-full font-bold transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 ${activeTab === "agenda" ? "bg-emerald-600 text-white shadow-md" : "bg-white text-slate-600 hover:bg-slate-100 border border-slate-200"}`}
          >
            <CalendarDays
              aria-hidden="true"
              className="w-4 h-4 inline-block mr-2"
            />
            Minha Agenda
          </button>
          <button
            onClick={() => setActiveTab("historico")}
            role="tab"
            aria-selected={activeTab === "historico"}
            className={`px-6 py-2.5 rounded-full font-bold transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 ${activeTab === "historico" ? "bg-emerald-600 text-white shadow-md" : "bg-white text-slate-600 hover:bg-slate-100 border border-slate-200"}`}
          >
            <History aria-hidden="true" className="w-4 h-4 inline-block mr-2" />
            Histórico de Impacto
          </button>
        </div>

        {/* Feedback de Mensagens */}
        {mensagem.texto && (
          <div
            className={`mb-6 p-4 rounded-xl flex items-start gap-3 border ${mensagem.tipo === "erro" ? "bg-red-50 border-red-200 text-red-600" : "bg-emerald-50 border-emerald-200 text-emerald-700"}`}
            role="status"
            aria-live="polite"
          >
            {mensagem.tipo === "erro" ? (
              <AlertTriangle aria-hidden="true" className="w-5 h-5 shrink-0" />
            ) : (
              <CheckCircle aria-hidden="true" className="w-5 h-5 shrink-0" />
            )}
            <p className="text-sm font-medium">{mensagem.texto}</p>
          </div>
        )}

        {/* =========================================
            CONTEÚDO DA ABA: AGENDA
        ========================================= */}
        {activeTab === "agenda" && (
          <div className="space-y-4" role="tabpanel">
            {agenda.length === 0 ? (
              <EmptyState
                icon={CalendarX}
                title="Sua agenda está livre"
                description="Você ainda não está inscrito em nenhum evento futuro."
                action={
                  <Button as={Link} to="/projetos">
                    Explorar Projetos
                  </Button>
                }
              />
            ) : (
              agenda.map((insc) => (
                <div
                  key={insc.id}
                  className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4 hover:shadow-md transition-shadow"
                >
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2 mb-2">
                      <span className="inline-flex items-center gap-1.5 px-3 py-1 bg-emerald-50 text-emerald-700 text-xs font-bold rounded-lg">
                        <Clock3 aria-hidden="true" className="w-3.5 h-3.5" />
                        Acontecerá em breve
                      </span>
                      <StatusBadge status={insc.status} />
                    </div>
                    <h3 className="text-xl font-bold text-slate-800">
                      {insc.evento_titulo}
                    </h3>
                    <p className="text-slate-500 mt-1 flex items-center gap-2">
                      <Calendar aria-hidden="true" className="w-4 h-4" />
                      {new Date(insc.evento_data).toLocaleString("pt-BR", {
                        dateStyle: "short",
                        timeStyle: "short",
                      })}
                    </p>
                  </div>
                  {insc.status !== "cancelada" && (
                    <Button
                      onClick={() => handleCancelarInscricao(insc)}
                      variant="secondary"
                      className="border-red-200 hover:bg-red-50 text-red-600"
                    >
                      Cancelar inscrição
                    </Button>
                  )}
                </div>
              ))
            )}
          </div>
        )}

        {/* =========================================
            CONTEÚDO DA ABA: HISTÓRICO
        ========================================= */}
        {activeTab === "historico" && (
          <div className="space-y-4" role="tabpanel">
            {historico.length === 0 ? (
              <EmptyState
                icon={Sprout}
                title="Seu impacto começa aqui"
                description="Quando você participar de eventos, eles ficarão salvos no seu portfólio."
              />
            ) : (
              historico.map((insc) => (
                <div
                  key={insc.id}
                  className="bg-white p-6 rounded-2xl border border-slate-200 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4 opacity-90 hover:opacity-100 transition-opacity"
                >
                  <div className="min-w-0">
                    <div className="mb-2">
                      <StatusBadge status={insc.status} />
                    </div>
                    <h3 className="text-lg font-bold text-slate-800">
                      {insc.evento_titulo}
                    </h3>
                    <p className="text-slate-500 mt-1">
                      Realizado em:{" "}
                      {new Date(insc.evento_data).toLocaleDateString("pt-BR")}
                    </p>
                  </div>
                  {avaliacoes[insc.evento] && (
                    <p className="mt-3 text-sm text-slate-700">
                      Sua avaliação: {avaliacoes[insc.evento].nota} de 5
                      estrelas
                      {avaliacoes[insc.evento].comentario && (
                        <span className="block whitespace-pre-wrap break-words">
                          {avaliacoes[insc.evento].comentario}
                        </span>
                      )}
                    </p>
                  )}
                  {insc.pode_avaliar && (
                    <Button
                      type="button"
                      variant="secondary"
                      className="bg-amber-100 text-amber-700 hover:bg-amber-200 border-amber-100"
                      onClick={() => abrirModalAvaliacao(insc)}
                    >
                      <Star aria-hidden="true" className="w-4 h-4" />
                      {avaliacoes[insc.evento]
                        ? "Editar avaliação"
                        : "Avaliar evento"}
                    </Button>
                  )}
                </div>
              ))
            )}
          </div>
        )}
      </div>
      <ConfirmDialog
        open={Boolean(confirmDialog)}
        title={confirmDialog?.title}
        description={confirmDialog?.description}
        confirmLabel={confirmDialog?.confirmLabel}
        cancelLabel={confirmDialog?.cancelLabel}
        variant="danger"
        isLoading={isConfirmingAction}
        onCancel={() => setConfirmDialog(null)}
        onConfirm={() => confirmDialog?.onConfirm()}
      />

      {avaliacaoEvento && (
        <div className="fixed inset-0 z-[300] flex items-center justify-center bg-slate-950/70 px-4 py-6 backdrop-blur-sm">
          <div
            ref={dialogRef}
            tabIndex={-1}
            className="w-full max-w-lg rounded-3xl border border-slate-200 bg-white shadow-2xl"
            role="dialog"
            aria-modal="true"
            aria-labelledby="avaliacao-evento-titulo"
          >
            <div className="border-b border-slate-100 p-6">
              <h2
                id="avaliacao-evento-titulo"
                className="text-2xl font-extrabold text-slate-900"
              >
                Avaliar evento
              </h2>
              <p className="mt-2 text-sm text-slate-500">
                Conte como foi sua experiência em{" "}
                {avaliacaoEvento.evento_titulo}.
              </p>
            </div>

            <form onSubmit={handleEnviarAvaliacao} className="space-y-6 p-6">
              <div>
                <span className="block text-sm font-bold text-slate-700 mb-3">
                  Nota
                </span>
                <div
                  className="flex flex-wrap gap-2"
                  role="group"
                  aria-label="Nota do evento"
                >
                  {[1, 2, 3, 4, 5].map((value) => (
                    <button
                      key={value}
                      type="button"
                      onClick={() => setNota(value)}
                      className={`inline-flex h-11 w-11 items-center justify-center rounded-full border font-extrabold transition-all focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 ${
                        nota === value
                          ? "border-amber-400 bg-amber-100 text-amber-700 shadow-sm"
                          : "border-slate-200 bg-slate-50 text-slate-500 hover:border-amber-300"
                      }`}
                      aria-label={`${value} ${value === 1 ? "estrela" : "estrelas"}`}
                      aria-pressed={nota === value}
                    >
                      {value}
                    </button>
                  ))}
                </div>
              </div>

              <div>
                <label
                  htmlFor="comentario-avaliacao"
                  className="block text-sm font-bold text-slate-700 mb-2"
                >
                  Comentário opcional
                </label>
                <textarea
                  id="comentario-avaliacao"
                  value={comentario}
                  onChange={(event) => setComentario(event.target.value)}
                  maxLength={2000}
                  rows="4"
                  placeholder="Compartilhe um comentário breve sobre o projeto."
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-slate-700 placeholder-slate-400 outline-none transition-all focus:border-emerald-500 focus:bg-white focus:ring-2 focus:ring-emerald-500"
                />
              </div>

              {avaliacaoErro && (
                <p
                  role="alert"
                  className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm text-red-800"
                >
                  {avaliacaoErro}
                </p>
              )}

              <div className="flex flex-col-reverse gap-3 border-t border-slate-100 pt-5 sm:flex-row sm:justify-end">
                <Button
                  type="button"
                  variant="ghost"
                  onClick={fecharModalAvaliacao}
                  disabled={isSubmittingAvaliacao}
                >
                  Cancelar
                </Button>
                <Button type="submit" disabled={isSubmittingAvaliacao}>
                  {isSubmittingAvaliacao ? "Enviando..." : "Enviar avaliação"}
                </Button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
