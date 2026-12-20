import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AlertTriangle, CheckCircle, Eye, EyeOff } from "lucide-react";
import Button from "../../../shared/ui/Button.jsx";
import Input from "../../../shared/ui/Input.jsx";

export default function Cadastro({ onSubmit, registerError, registerSuccess }) {
  const navigate = useNavigate();
  const [form, setForm] = useState({
    username: "",
    email: "",
    password: "",
    confirmPassword: "",
    role: "comum",
  });

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [localError, setLocalError] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  const handleChange = (event) => {
    let { name, value } = event.target;

    // UX: Remove espaços automaticamente no username
    if (name === "username") {
      value = value.replace(/\s/g, "");
    }

    setForm((current) => ({ ...current, [name]: value }));
    setLocalError("");
  };

  const handleSubmit = async (event) => {
    event.preventDefault();

    if (form.username.includes(" ")) {
      setLocalError("O nome de usuário não pode conter espaços. Ex: Entony_QA");
      return;
    }

    if (form.password.length < 10) {
      setLocalError("A senha deve ter pelo menos 10 caracteres.");
      return;
    }

    if (form.password !== form.confirmPassword) {
      setLocalError("As senhas não coincidem.");
      return;
    }

    setIsSubmitting(true);
    try {
      await onSubmit(form);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 to-emerald-900 flex items-center justify-center p-4">
      <div className="bg-white w-full max-w-xl rounded-3xl shadow-2xl p-8 md:p-10">
        {/* Cabeçalho */}
        <div className="text-center mb-8">
          <h1 className="text-2xl font-extrabold text-slate-900 tracking-tight">
            Criar conta
          </h1>
          <p className="text-slate-500 mt-2 text-sm">
            Cadastre-se para participar da rede SIGEO
          </p>
        </div>

        {/* Formulário */}
        <form onSubmit={handleSubmit} className="space-y-5">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <Input
              label="Usuário"
              name="username"
              type="text"
              value={form.username}
              onChange={handleChange}
              required
              placeholder="seu.usuario"
              autoComplete="username"
            />

            <Input
              label="E-mail"
              name="email"
              type="email"
              value={form.email}
              onChange={handleChange}
              required
              placeholder="voce@email.com"
              autoComplete="email"
            />

            <div className="md:col-span-2">
              <label
                htmlFor="cadastro-role"
                className="block text-sm font-bold text-slate-700 mb-2"
              >
                Tipo de conta
              </label>
              <select
                id="cadastro-role"
                name="role"
                value={form.role}
                onChange={handleChange}
                required
                className="w-full px-4 py-3 rounded-xl border border-slate-200 focus:ring-2 focus:ring-emerald-500 outline-none transition-all text-slate-700 bg-slate-50 focus:bg-white cursor-pointer"
              >
                <option value="comum">
                  Participante (Quero me voluntariar)
                </option>
                <option value="organizador">
                  Organizador (Quero criar eventos)
                </option>
              </select>
            </div>

            <Input
              label="Senha"
              name="password"
              type={showPassword ? "text" : "password"}
              value={form.password}
              onChange={handleChange}
              required
              placeholder="Crie uma senha"
              minLength={10}
              aria-describedby={localError ? "cadastro-error" : undefined}
              rightAction={
                <button
                  type="button"
                  onClick={() => setShowPassword((current) => !current)}
                  className="rounded-lg p-1 text-slate-400 transition-colors hover:text-slate-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500"
                  aria-label={showPassword ? "Ocultar senha" : "Mostrar senha"}
                >
                  {showPassword ? (
                    <EyeOff aria-hidden="true" className="h-5 w-5" />
                  ) : (
                    <Eye aria-hidden="true" className="h-5 w-5" />
                  )}
                </button>
              }
            />

            <Input
              label="Confirmar senha"
              name="confirmPassword"
              type={showConfirmPassword ? "text" : "password"}
              value={form.confirmPassword}
              onChange={handleChange}
              required
              placeholder="Repita a senha"
              minLength={10}
              aria-describedby={localError ? "cadastro-error" : undefined}
              rightAction={
                <button
                  type="button"
                  onClick={() => setShowConfirmPassword((current) => !current)}
                  className="rounded-lg p-1 text-slate-400 transition-colors hover:text-slate-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500"
                  aria-label={
                    showConfirmPassword
                      ? "Ocultar confirmação de senha"
                      : "Mostrar confirmação de senha"
                  }
                >
                  {showConfirmPassword ? (
                    <EyeOff aria-hidden="true" className="h-5 w-5" />
                  ) : (
                    <Eye aria-hidden="true" className="h-5 w-5" />
                  )}
                </button>
              }
            />
          </div>

          <p className="text-xs text-slate-600">
            A senha deve ter pelo menos 10 caracteres. Ao se inscrever em um
            projeto, seu nome de usuário e e-mail podem ser exibidos ao
            organizador.
          </p>
          <p className="text-xs text-slate-600">
            Antes de criar sua conta, consulte os{" "}
            <Link
              className="font-semibold text-blue-700 underline"
              to="/termos"
            >
              Termos de Serviço
            </Link>{" "}
            e a{" "}
            <Link
              className="font-semibold text-blue-700 underline"
              to="/privacidade"
            >
              Política de Privacidade
            </Link>
            . Ambos são rascunhos em revisão.
          </p>

          {/* Avisos de Erro / Sucesso */}
          {(localError || registerError) && (
            <div
              id="cadastro-error"
              className="p-4 bg-red-50 border border-red-200 text-red-700 rounded-xl text-sm font-medium flex items-start gap-2"
              role="alert"
            >
              <AlertTriangle aria-hidden="true" className="w-5 h-5 shrink-0" />
              {localError || registerError}
            </div>
          )}
          {registerSuccess && (
            <div
              className="p-4 bg-emerald-50 border border-emerald-200 text-emerald-700 rounded-xl text-sm font-medium flex items-start gap-2"
              role="status"
              aria-live="polite"
            >
              <CheckCircle aria-hidden="true" className="w-5 h-5 shrink-0" />
              {registerSuccess}
            </div>
          )}

          <Button
            type="submit"
            disabled={isSubmitting}
            size="full"
            className="mt-2"
          >
            {isSubmitting ? "Criando conta..." : "Criar minha conta"}
          </Button>
        </form>

        {/* Links de Rodapé */}
        <div className="mt-8 text-center space-y-4">
          <p className="text-slate-500 text-sm">
            Já tem uma conta?{" "}
            <button
              onClick={() => navigate("/login")}
              className="text-emerald-600 font-bold hover:underline focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 rounded"
            >
              Entrar
            </button>
          </p>
          <button
            onClick={() => navigate("/")}
            className="text-slate-400 text-sm hover:text-slate-600 transition-colors font-medium focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 rounded"
          >
            &larr; Voltar para o início
          </button>
        </div>
      </div>
    </div>
  );
}
