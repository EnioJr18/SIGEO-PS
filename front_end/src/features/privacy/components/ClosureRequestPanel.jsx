import { useEffect, useRef, useState } from "react";
import {
  cancelClosureRequest,
  createClosureRequest,
  getClosureRequests,
} from "../service.js";
import { isCurrentSession, readSession } from "../../auth/authSession.js";
import Button from "../../../shared/ui/Button.jsx";
import { presentClosureRequest } from "./closurePresentation.js";
import {
  closurePanelErrorMessage,
  loadClosureList,
  refreshClosureAfterConflict,
} from "./closurePanelFlow.js";

export function ClosureRequestContent({
  latest,
  loading,
  busy,
  onCancel,
  onSubmit,
}) {
  const presentation = presentClosureRequest(latest);
  return loading ? (
    <p className="mt-4 text-sm text-slate-600">Consultando solicitação...</p>
  ) : (
    <div className="mt-5 space-y-4">
      {latest && (
        <p className="text-sm text-slate-800" role="status">
          Estado: <strong>{presentation.label}</strong>. Registrada em{" "}
          {new Date(latest.requested_at).toLocaleString("pt-BR")}.
        </p>
      )}
      {latest && (
        <p className="text-sm text-slate-700">{presentation.message}</p>
      )}
      {presentation.canCancel ? (
        <Button
          type="button"
          variant="secondary"
          onClick={onCancel}
          disabled={busy}
        >
          Cancelar solicitação
        </Button>
      ) : presentation.canRequest ? (
        <Button
          type="button"
          variant="secondary"
          onClick={onSubmit}
          disabled={busy}
        >
          Solicitar encerramento
        </Button>
      ) : null}
    </div>
  );
}

export default function ClosureRequestPanel() {
  const [requests, setRequests] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState({ type: "", text: "" });
  const busyRef = useRef(false);
  const latest = requests[0];

  useEffect(() => {
    let current = true;
    async function load() {
      const session = readSession();
      setRequests([]);
      setMessage({ type: "", text: "" });
      if (!session.access && !session.refresh) {
        setLoading(false);
        return;
      }
      setLoading(true);
      try {
        const data = await loadClosureList(getClosureRequests);
        if (current && isCurrentSession(session)) setRequests(data);
      } catch (error) {
        if (current && isCurrentSession(session))
          setMessage({
            type: "error",
            text: closurePanelErrorMessage(error, "load"),
          });
      } finally {
        if (current && isCurrentSession(session)) setLoading(false);
      }
    }
    load();
    window.addEventListener("sigeo:session-changed", load);
    return () => {
      current = false;
      window.removeEventListener("sigeo:session-changed", load);
    };
  }, []);

  async function submit() {
    if (busyRef.current) return;
    busyRef.current = true;
    setBusy(true);
    setMessage({ type: "", text: "" });
    const session = readSession();
    try {
      const result = await createClosureRequest();
      if (isCurrentSession(session)) {
        setRequests((current) => [
          result,
          ...current.filter((item) => item.id !== result.id),
        ]);
        setMessage({
          type: "success",
          text: "Solicitação registrada para análise.",
        });
      }
    } catch (error) {
      if (isCurrentSession(session))
        setMessage({
          type: "error",
          text: closurePanelErrorMessage(error, "create"),
        });
    } finally {
      busyRef.current = false;
      setBusy(false);
    }
  }

  async function cancel() {
    if (!latest || busyRef.current) return;
    busyRef.current = true;
    setBusy(true);
    setMessage({ type: "", text: "" });
    const session = readSession();
    try {
      const result = await cancelClosureRequest(latest.id);
      if (isCurrentSession(session)) {
        setRequests((current) =>
          current.map((item) => (item.id === result.id ? result : item)),
        );
        setMessage({
          type: "success",
          text: "Solicitação cancelada. Sua conta permanece ativa.",
        });
      }
    } catch (error) {
      if (isCurrentSession(session)) {
        setMessage({
          type: "error",
          text: closurePanelErrorMessage(error, "cancel"),
        });
        const updated = await refreshClosureAfterConflict(
          error,
          getClosureRequests,
          () => isCurrentSession(session),
        );
        if (updated !== null && isCurrentSession(session)) setRequests(updated);
      }
    } finally {
      busyRef.current = false;
      setBusy(false);
    }
  }

  return (
    <section
      id="encerramento"
      className="rounded-3xl border border-amber-200 bg-amber-50 p-6 md:p-8 scroll-mt-24"
      aria-labelledby="encerramento-title"
    >
      <h2 id="encerramento-title" className="text-xl font-bold text-slate-900">
        Solicitação de encerramento
      </h2>
      <p className="mt-2 text-sm text-slate-700">
        Você pode solicitar análise para encerrar sua conta. O pedido não
        desativa seu acesso, cancela inscrições ou exclui dados.
      </p>
      <ClosureRequestContent
        latest={latest}
        loading={loading}
        busy={busy}
        onCancel={cancel}
        onSubmit={submit}
      />
      {message.text && (
        <p
          className={`mt-4 text-sm ${message.type === "error" ? "text-red-700" : "text-emerald-800"}`}
          role="alert"
          aria-live="polite"
        >
          {message.text}
        </p>
      )}
      <p className="mt-4 text-xs text-slate-600">
        A exclusão direta abaixo é um fluxo separado e só é permitida para
        contas sem registros associados ou solicitações registradas.
      </p>
    </section>
  );
}
