import { useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { AlertTriangle, CheckCircle, Eye, EyeOff, Home } from "lucide-react";
import Button from "../../../shared/ui/Button.jsx";
import Input from "../../../shared/ui/Input.jsx";

export default function Login({ onSubmit, loginError, loginSuccess }) {
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();

  const handleSubmit = async (event) => {
    event.preventDefault();
    setIsSubmitting(true);
    try {
      await onSubmit({ identifier, password });
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 to-emerald-900 flex items-center justify-center p-4">
      <div className="bg-white w-full max-w-md rounded-3xl shadow-2xl p-8 md:p-10">
        {/* Cabeçalho do Card */}
        <div className="text-center mb-8">
          <div className="flex justify-center mb-4">
            <span className="w-14 h-14 bg-emerald-100 text-emerald-600 rounded-full flex items-center justify-center">
              <Home aria-hidden="true" className="w-7 h-7" />
            </span>
          </div>
          <h1 className="text-2xl font-extrabold text-slate-900 tracking-tight">
            Bem-vindo de volta
          </h1>
          <p className="text-slate-500 mt-2 text-sm">
            Entre para acompanhar projetos perto de você
          </p>
        </div>

        {/* Formulário */}
        <form onSubmit={handleSubmit} className="space-y-5">
          {location.state?.passwordChanged && (
            <p
              role="status"
              className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm font-semibold text-emerald-800"
            >
              Senha alterada. Entre novamente com sua nova senha.
            </p>
          )}
          <Input
            id="login-identifier"
            label="E-mail ou usuário"
            type="text"
            value={identifier}
            onChange={(e) => setIdentifier(e.target.value)}
            placeholder="você@email.com"
            autoComplete="username"
            required
            aria-describedby={loginError ? "login-error" : undefined}
          />

          <Input
            id="login-password"
            label="Senha"
            type={showPassword ? "text" : "password"}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Digite sua senha"
            autoComplete="current-password"
            required
            aria-describedby={loginError ? "login-error" : undefined}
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

          {/* Feedbacks de Erro e Sucesso */}
          {loginError && (
            <div
              id="login-error"
              className="p-4 bg-red-50 border border-red-200 text-red-700 rounded-xl text-sm font-medium flex items-start gap-2"
              role="alert"
            >
              <AlertTriangle aria-hidden="true" className="w-5 h-5 shrink-0" />
              {loginError}
            </div>
          )}
          {loginSuccess && (
            <div
              className="p-4 bg-emerald-50 border border-emerald-200 text-emerald-700 rounded-xl text-sm font-medium flex items-start gap-2"
              role="status"
              aria-live="polite"
            >
              <CheckCircle aria-hidden="true" className="w-5 h-5 shrink-0" />
              {loginSuccess}
            </div>
          )}

          <Button
            type="submit"
            disabled={isSubmitting}
            size="full"
            className="mt-2"
          >
            {isSubmitting ? "Entrando..." : "Entrar na plataforma"}
          </Button>
        </form>

        {/* Links de Rodapé */}
        <div className="mt-8 text-center space-y-4">
          <p className="text-slate-500 text-sm">
            Não tem uma conta?{" "}
            <button
              onClick={() => navigate("/cadastro")}
              className="text-emerald-600 font-bold hover:underline focus:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 rounded"
            >
              Criar conta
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
