import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { changePassword } from "../service.js";
import { clearSession } from "../authSession.js";
import Button from "../../../shared/ui/Button.jsx";
import Input from "../../../shared/ui/Input.jsx";

const initial = {
  current_password: "",
  new_password: "",
  confirm_password: "",
};

export default function PasswordChangeForm() {
  const navigate = useNavigate();
  const [values, setValues] = useState(initial);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const onChange = (event) => {
    setValues((current) => ({
      ...current,
      [event.target.name]: event.target.value,
    }));
    setError("");
  };

  const onSubmit = async (event) => {
    event.preventDefault();
    if (values.new_password !== values.confirm_password) {
      setError("A confirmação precisa ser igual à nova senha.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await changePassword(values);
      clearSession();
      setValues(initial);
      navigate("/login", { replace: true, state: { passwordChanged: true } });
    } catch (cause) {
      setError(cause.message || "Não foi possível alterar a senha.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section
      id="seguranca"
      className="rounded-3xl border border-slate-200 bg-white p-6 shadow-sm md:p-8"
      aria-labelledby="security-title"
    >
      <h2 id="security-title" className="text-xl font-bold text-slate-900">
        Segurança da conta
      </h2>
      <p className="mt-2 text-sm text-slate-600">
        Ao trocar sua senha, todas as sessões anteriores serão encerradas. Entre
        novamente para continuar.
      </p>
      <form onSubmit={onSubmit} className="mt-6 space-y-4">
        <Input
          label="Senha atual"
          name="current_password"
          type="password"
          autoComplete="current-password"
          value={values.current_password}
          onChange={onChange}
          required
        />
        <Input
          label="Nova senha"
          name="new_password"
          type="password"
          autoComplete="new-password"
          value={values.new_password}
          onChange={onChange}
          minLength={10}
          required
        />
        <Input
          label="Confirmar nova senha"
          name="confirm_password"
          type="password"
          autoComplete="new-password"
          value={values.confirm_password}
          onChange={onChange}
          minLength={10}
          required
        />
        {error && (
          <p
            role="alert"
            className="rounded-xl border border-red-200 bg-red-50 p-3 text-sm font-semibold text-red-800"
          >
            {error}
          </p>
        )}
        <Button type="submit" disabled={busy}>
          {busy ? "Alterando..." : "Alterar senha"}
        </Button>
      </form>
    </section>
  );
}
