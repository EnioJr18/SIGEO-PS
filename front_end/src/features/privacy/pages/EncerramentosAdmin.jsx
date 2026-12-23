import { useCallback, useEffect, useRef, useState } from "react";
import { isCurrentSession, readSession } from "../../auth/authSession.js";
import {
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
} from "../service.js";
import {
  canRegisterPreparation,
  closureAdminError,
  communicationStatusLabel,
  projectCategoryLabel,
} from "./closureAdminPresentation.js";

const card =
  "min-w-0 rounded-3xl border border-slate-200 bg-white p-4 shadow-sm sm:p-6";
const button =
  "min-h-11 rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-slate-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-600 disabled:cursor-not-allowed disabled:opacity-50";

export default function EncerramentosAdmin() {
  const [session, setSession] = useState(() => readSession());
  const [page, setPage] = useState(1);
  const [requests, setRequests] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [plan, setPlan] = useState(null);
  const [pending, setPending] = useState(null);
  const [affected, setAffected] = useState(null);
  const [communications, setCommunications] = useState(null);
  const [eligibility, setEligibility] = useState(null);
  const [confirmation, setConfirmation] = useState("");
  const [affectedPage, setAffectedPage] = useState(1);
  const [communicationsPage, setCommunicationsPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const selectedRef = useRef(null);

  useEffect(() => {
    const changed = () => {
      setSession(readSession());
      selectedRef.current = null;
      setRequests(null);
      setSelectedId(null);
      setPlan(null);
      setPending(null);
      setAffected(null);
      setCommunications(null);
      setEligibility(null);
      setConfirmation("");
      setAffectedPage(1);
      setCommunicationsPage(1);
      setError("");
      setNotice("");
      setLoading(true);
    };
    window.addEventListener("sigeo:session-changed", changed);
    return () => window.removeEventListener("sigeo:session-changed", changed);
  }, []);

  useEffect(() => {
    if (!session?.access && !session?.refresh) return;
    const controller = new AbortController();
    const snapshot = session;
    getAdminClosureRequests({ page, signal: controller.signal })
      .then((data) => {
        if (isCurrentSession(snapshot)) setRequests(data);
      })
      .catch((cause) => {
        if (!controller.signal.aborted && isCurrentSession(snapshot))
          setError(closureAdminError(cause));
      })
      .finally(() => {
        if (isCurrentSession(snapshot)) setLoading(false);
      });
    return () => controller.abort();
  }, [page, session]);

  const refreshDetail = useCallback(
    async (requestId = selectedId) => {
      if (!requestId) return;
      const snapshot = readSession();
      const [
        nextPlan,
        nextPending,
        nextAffected,
        nextCommunications,
        nextEligibility,
      ] = await Promise.all([
        getAdminClosurePlan(requestId),
        getAdminClosurePending(requestId),
        getAdminClosureAffected(requestId, { page: affectedPage }),
        getAdminClosureCommunications(requestId, { page: communicationsPage }),
        getAdminClosureEligibility(requestId),
      ]);
      if (isCurrentSession(snapshot) && selectedRef.current === requestId) {
        setPlan(nextPlan);
        setPending(nextPending);
        setAffected(nextAffected);
        setCommunications(nextCommunications);
        setEligibility(nextEligibility);
      }
    },
    [selectedId, affectedPage, communicationsPage],
  );

  useEffect(() => {
    if (!selectedId) return;
    let active = true;
    refreshDetail(selectedId).catch((cause) => {
      if (active) setError(closureAdminError(cause));
    });
    return () => {
      active = false;
    };
  }, [selectedId, refreshDetail]);

  function selectRequest(requestId) {
    selectedRef.current = requestId;
    setSelectedId(requestId);
    setPlan(null);
    setPending(null);
    setAffected(null);
    setCommunications(null);
    setEligibility(null);
    setConfirmation("");
    setAffectedPage(1);
    setCommunicationsPage(1);
    setError("");
    setNotice("");
  }

  async function runAction(action, successMessage) {
    if (busy || !selectedId) return;
    const snapshot = readSession();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await action();
      if (!isCurrentSession(snapshot)) return;
      await refreshDetail();
      const refreshedList = await getAdminClosureRequests({ page });
      if (!isCurrentSession(snapshot)) return;
      setRequests(refreshedList);
      setConfirmation("");
      setNotice(successMessage);
    } catch (cause) {
      if (!isCurrentSession(snapshot)) return;
      setError(closureAdminError(cause));
      if (cause?.status === 409) {
        try {
          await refreshDetail();
        } catch {
          /* Preserve the conflict message. */
        }
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="min-h-screen bg-slate-50">
      <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 text-slate-800 sm:py-12">
        <header className="rounded-3xl bg-gradient-to-r from-slate-950 to-emerald-900 p-6 text-white shadow-lg sm:p-8">
          <p className="text-sm font-semibold uppercase tracking-wide text-emerald-200">
            Administração · encerramentos
          </p>
          <h1 className="mt-2 text-3xl font-extrabold tracking-tight sm:text-4xl">
            Preparação operacional
          </h1>
          <p className="mt-3 max-w-3xl text-sm leading-6 text-slate-100 sm:text-base">
            A autorização e a execução exigem permissões distintas, preparação
            atual e comunicação verificável.
          </p>
        </header>
        {error && (
          <p role="alert" className="rounded-lg bg-red-50 p-3 text-red-800">
            {error}
          </p>
        )}
        {notice && (
          <p
            role="status"
            className="rounded-lg bg-green-50 p-3 text-green-800"
          >
            {notice}
          </p>
        )}
        <section className={card} aria-label="Solicitações">
          <h2 className="mb-3 text-xl font-bold">Solicitações</h2>
          {loading && <p role="status">Carregando solicitações...</p>}
          {!loading && requests?.count === 0 && (
            <p>Nenhuma solicitação encontrada.</p>
          )}
          <div className="space-y-2">
            {requests?.results?.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => selectRequest(item.id)}
                aria-pressed={selectedId === item.id}
                className="block w-full min-w-0 rounded-xl border border-slate-200 p-3 text-left hover:bg-emerald-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-600 aria-pressed:border-emerald-600 aria-pressed:bg-emerald-50"
              >
                <span className="block break-all font-semibold">
                  Solicitação {item.id}
                </span>
                <span className="block text-sm text-slate-600">
                  Titular #{item.subject_id} · {item.status} · versão{" "}
                  {item.version}
                </span>
              </button>
            ))}
          </div>
          {requests && (
            <div className="mt-4 flex flex-wrap items-center gap-3 text-sm">
              <button
                type="button"
                disabled={page === 1}
                onClick={() => {
                  setLoading(true);
                  setPage(page - 1);
                }}
              >
                Anterior
              </button>
              <span>Página {page}</span>
              <button
                type="button"
                disabled={!requests.next}
                onClick={() => {
                  setLoading(true);
                  setPage(page + 1);
                }}
              >
                Próxima
              </button>
            </div>
          )}
        </section>
        {selectedId && !plan && !error && (
          <p role="status">Carregando prévia...</p>
        )}
        {plan && (
          <>
            <section className={card} aria-label="Plano operacional">
              <h2 className="text-xl font-bold">Prévia do plano</h2>
              <p className="mt-2 text-sm">
                Titular #{plan.titular_id} · {plan.solicitacao_status} · versão{" "}
                {plan.versao_solicitacao}
              </p>
              <p className="text-sm text-slate-600">
                Gerada em {new Date(plan.gerado_em).toLocaleString("pt-BR")}
              </p>
              <p className="mt-3">
                {plan.projetos.length} projetos ·{" "}
                {plan.inscricoes_afetadas_total} inscrições afetadas ·{" "}
                {plan.avaliacoes_total} avaliações
              </p>
              <p className="mt-2 font-semibold text-amber-800">
                {eligibility?.pode_executar
                  ? "Execução elegível após confirmação explícita."
                  : "A execução permanece bloqueada enquanto houver pendências."}
              </p>
              <div className="mt-4 flex flex-wrap gap-2">
                {plan.bloqueios.map((code) => (
                  <span
                    key={code}
                    className="rounded-full bg-amber-50 px-3 py-1 text-sm text-amber-900"
                  >
                    {code.replaceAll("_", " ")}
                  </span>
                ))}
              </div>
              <button
                type="button"
                className={`${button} mt-5`}
                disabled={busy || !canRegisterPreparation(plan)}
                onClick={() =>
                  runAction(
                    () =>
                      registerAdminClosurePreparation(
                        selectedId,
                        plan.versao_solicitacao,
                      ),
                    "Preparação registrada. As comunicações continuam pendentes de procedimento aprovado.",
                  )
                }
              >
                {busy ? "Registrando..." : "Registrar preparação"}
              </button>
              {!canRegisterPreparation(plan) && (
                <p className="mt-2 text-sm text-slate-600">
                  Ação bloqueada neste estado da solicitação.
                </p>
              )}
            </section>
            <section className={card} aria-label="Autorização e execução">
              <h2 className="text-xl font-bold">Autorização e execução</h2>
              <p className="mt-2 text-sm">
                {eligibility?.pode_autorizar
                  ? "A autorização pode ser registrada."
                  : "Autorização indisponível para sua conta ou para este pedido."}
              </p>
              <p className="text-sm">
                {eligibility?.pode_executar
                  ? "A execução pode desativar a conta e cancelar projetos futuros sem participantes afetados."
                  : "Execução indisponível."}
              </p>
              <p className="text-sm">
                {eligibility?.comunicacao_verificada
                  ? "Nenhuma comunicação de participante é necessária nesta preparação."
                  : "Comunicação sem entrega comprovada; a operação está bloqueada."}
              </p>
              <ul className="mt-3 list-inside list-disc text-sm text-amber-900">
                {eligibility?.bloqueios?.map((code) => (
                  <li key={code}>{code.replaceAll("_", " ")}</li>
                ))}
              </ul>
              <label
                className="mt-4 block text-sm font-semibold"
                htmlFor="closure-confirmation"
              >
                Digite a confirmação da ação desejada
              </label>
              <input
                id="closure-confirmation"
                value={confirmation}
                onChange={(event) => setConfirmation(event.target.value)}
                className="mt-1 w-full rounded-xl border border-slate-300 bg-white p-3 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-600 md:max-w-md"
                autoComplete="off"
              />
              <div className="mt-3 flex flex-wrap gap-3">
                <button
                  type="button"
                  className={button}
                  disabled={
                    busy ||
                    !eligibility?.pode_autorizar ||
                    confirmation !== "AUTORIZAR ENCERRAMENTO"
                  }
                  onClick={() =>
                    runAction(
                      () =>
                        authorizeAdminClosure(
                          selectedId,
                          eligibility.versao_solicitacao,
                        ),
                      "Autorização registrada. O titular não pode mais cancelar o pedido.",
                    )
                  }
                >
                  Autorizar encerramento
                </button>
                <button
                  type="button"
                  className={button}
                  disabled={
                    busy ||
                    !eligibility?.pode_executar ||
                    confirmation !== "DESATIVAR CONTA"
                  }
                  onClick={() =>
                    runAction(
                      () =>
                        executeAdminClosure(
                          selectedId,
                          eligibility.versao_solicitacao,
                        ),
                      "Conta desativada. Os registros foram preservados.",
                    )
                  }
                >
                  Desativar conta
                </button>
                {eligibility?.pode_reativar && (
                  <button
                    type="button"
                    className={button}
                    disabled={busy || confirmation !== "REATIVAR CONTA"}
                    onClick={() =>
                      runAction(
                        () =>
                          reactivateAdminClosure(
                            selectedId,
                            eligibility.versao_solicitacao,
                          ),
                        "Conta reativada administrativamente.",
                      )
                    }
                  >
                    Reativar conta
                  </button>
                )}
                {eligibility?.pode_reabrir_analise && (
                  <button
                    type="button"
                    className={button}
                    disabled={busy || confirmation !== "REABRIR ANALISE"}
                    onClick={() =>
                      runAction(
                        () =>
                          resetAdminClosureAuthorization(
                            selectedId,
                            eligibility.versao_solicitacao,
                          ),
                        "Autorização devolvida para nova análise. O titular continua sem poder cancelar o pedido.",
                      )
                    }
                  >
                    Reabrir análise
                  </button>
                )}
              </div>
            </section>
            <section className={card} aria-label="Projetos e inscrições">
              <h2 className="text-xl font-bold">Projetos e inscrições</h2>
              {plan.projetos.length === 0 && (
                <p className="mt-2">Nenhum projeto vinculado.</p>
              )}
              <div className="mt-3 grid gap-3 md:grid-cols-2">
                {plan.projetos.map((project) => (
                  <article
                    key={project.id}
                    className="rounded-xl border border-slate-200 p-4"
                  >
                    <h3 className="font-semibold">Projeto #{project.id}</h3>
                    <p className="text-sm text-slate-600">
                      {projectCategoryLabel[project.categoria_operacional] ||
                        project.categoria_operacional}
                    </p>
                    <p className="text-sm">
                      {new Date(project.data_hora).toLocaleString("pt-BR")}
                    </p>
                    <p className="text-sm">
                      Confirmadas: {project.inscricoes.confirmada} · Pendentes:{" "}
                      {project.inscricoes.pendente} · Canceladas:{" "}
                      {project.inscricoes.cancelada}
                    </p>
                    <p className="text-sm">
                      Sem e-mail válido: {project.contatos_sem_email_valido}
                    </p>
                  </article>
                ))}
              </div>
              <p className="mt-4 text-sm">
                Inscrições ativas do titular:{" "}
                {plan.inscricoes_titular.confirmadas_futuras} confirmadas,{" "}
                {plan.inscricoes_titular.pendentes_futuras} pendentes.
              </p>
              <p className="text-sm">
                Inscrições relacionadas: {affected?.count ?? 0}
              </p>
              <ul className="mt-2 list-inside list-disc break-words text-sm">
                {affected?.results?.map((entry) => (
                  <li key={entry.id}>
                    Inscrição #{entry.id} · projeto #{entry.project_id} ·
                    participante #{entry.participant_id} · {entry.status} ·
                    contato{" "}
                    {entry.contato_email_disponivel
                      ? "disponível"
                      : "indisponível"}
                  </li>
                ))}
              </ul>
              {affected && (
                <div className="mt-3 flex gap-3 text-sm">
                  <button
                    type="button"
                    disabled={affectedPage === 1}
                    onClick={() => setAffectedPage(affectedPage - 1)}
                  >
                    Anterior
                  </button>
                  <span>Página {affectedPage}</span>
                  <button
                    type="button"
                    disabled={!affected.next}
                    onClick={() => setAffectedPage(affectedPage + 1)}
                  >
                    Próxima
                  </button>
                </div>
              )}
            </section>
            <section className={card} aria-label="Pendências de comunicação">
              <h2 className="text-xl font-bold">Pendências de comunicação</h2>
              {pending?.preparacao_desatualizada && (
                <p className="text-amber-800">
                  Preparação desatualizada. Registre nova preparação após
                  revisar a prévia.
                </p>
              )}
              {!pending?.preparacao_id && (
                <p className="mt-2">Nenhuma preparação registrada.</p>
              )}
              {pending?.preparacao_id && (
                <p className="mt-2 text-sm">
                  Preparação #{pending.preparacao_id} ·{" "}
                  {communications?.count ?? 0} registros de comunicação
                </p>
              )}
              {communications?.count === 0 && pending?.preparacao_id && (
                <p className="mt-2">Nenhuma comunicação necessária.</p>
              )}
              <div className="mt-3 space-y-3">
                {communications?.results?.map((item) => (
                  <article
                    key={item.id}
                    className="rounded-lg border border-slate-200 p-3 text-sm"
                  >
                    <p className="font-semibold">
                      Inscrição #{item.enrollment_id} · projeto #
                      {item.project_id} · participante #{item.participant_id}
                    </p>
                    <p>
                      {communicationStatusLabel[item.status] || item.status} ·
                      versão {item.version}
                    </p>
                    <p className="text-slate-600">
                      Motivo: {item.reason_code || "não registrado"}
                    </p>
                    <div className="mt-2 flex flex-wrap gap-2">
                      {[
                        [
                          "registrada",
                          "tentativa_manual_registrada",
                          "Registrar tentativa manual",
                        ],
                        ["falha", "tentativa_falhou", "Registrar falha"],
                        [
                          "impossivel",
                          "contato_indisponivel",
                          "Registrar impossibilidade",
                        ],
                        [
                          "pendente",
                          "nova_tentativa_pendente",
                          "Marcar para nova tentativa",
                        ],
                      ].map(([status, reason_code, label]) => (
                        <button
                          key={status}
                          type="button"
                          disabled={
                            busy ||
                            !canRegisterPreparation(plan) ||
                            pending?.preparacao_desatualizada
                          }
                          className="rounded-lg border border-blue-700 px-3 py-1 text-blue-800 disabled:opacity-50"
                          onClick={() =>
                            runAction(
                              () =>
                                updateAdminClosureCommunication(
                                  selectedId,
                                  item.id,
                                  {
                                    expected_version: item.version,
                                    status,
                                    reason_code,
                                  },
                                ),
                              "Acompanhamento atualizado. Nenhuma entrega foi confirmada.",
                            )
                          }
                        >
                          {label}
                        </button>
                      ))}
                    </div>
                  </article>
                ))}
              </div>
              {communications && (
                <div className="mt-3 flex flex-wrap gap-3 text-sm">
                  <button
                    type="button"
                    disabled={communicationsPage === 1}
                    onClick={() =>
                      setCommunicationsPage(communicationsPage - 1)
                    }
                  >
                    Anterior
                  </button>
                  <span>Página {communicationsPage}</span>
                  <button
                    type="button"
                    disabled={!communications.next}
                    onClick={() =>
                      setCommunicationsPage(communicationsPage + 1)
                    }
                  >
                    Próxima
                  </button>
                </div>
              )}
              <p className="mt-4 text-sm text-slate-600">
                Tentativas manuais não comprovam entrega. Casos com
                participantes afetados permanecem bloqueados.
              </p>
            </section>
          </>
        )}
      </div>
    </div>
  );
}
