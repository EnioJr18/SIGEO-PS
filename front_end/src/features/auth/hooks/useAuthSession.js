import { useEffect, useRef, useState } from "react";
import { getProfile } from "../../profile/service.js";
import { loginUser, registerUser, logoutUser } from "../service.js";
import { clearSession, readSession, saveLoginSession } from "../authSession.js";
function hasStoredAuthToken() {
  const session = readSession();
  return Boolean(session.access || session.refresh);
}

function retrySessionValidation(error, isActive) {
  const retryAfter = Number(error?.retryAfter);
  const delay =
    Number.isFinite(retryAfter) && retryAfter > 0
      ? Math.max(30000, retryAfter * 1000)
      : 30000;
  window.setTimeout(() => {
    if (isActive()) window.dispatchEvent(new Event("sigeo:session-recheck"));
  }, delay);
}

export default function useAuthSession({
  navigate,
  setToastMessage,
  setMinhasInscricoes,
  setRecommendationsVersion,
}) {
  const [authStatus, setAuthStatus] = useState(() =>
    hasStoredAuthToken() ? "checking" : "anonymous",
  );
  const isAuthenticated = authStatus === "authenticated";
  const [userName, setUserName] = useState(
    localStorage.getItem("userName") || "",
  );
  const [userId, setUserId] = useState(null);
  const [userRole, setUserRole] = useState("");
  const [canManageClosure, setCanManageClosure] = useState(false);
  const sessionValidationId = useRef(0);

  // Estados de erro/sucesso dos formulários
  const [loginError, setLoginError] = useState("");
  const [loginSuccess, setLoginSuccess] = useState("");
  const [registerError, setRegisterError] = useState("");
  const [registerSuccess, setRegisterSuccess] = useState("");
  useEffect(() => {
    let active = true;
    const hasToken = hasStoredAuthToken();

    if (!hasToken) {
      return () => {
        active = false;
      };
    }

    const validationId = ++sessionValidationId.current;
    getProfile()
      .then((profileInfo) => {
        if (!active || validationId !== sessionValidationId.current) return;
        setUserId(profileInfo.id ?? null);
        setUserName(
          profileInfo.username || profileInfo.first_name || "Usuário",
        );
        setUserRole(profileInfo.role || "");
        setCanManageClosure(Boolean(profileInfo.can_manage_closure));
        localStorage.setItem(
          "userName",
          profileInfo.username || profileInfo.first_name || "Usuário",
        );
        localStorage.setItem("userRole", profileInfo.role || "");
        setAuthStatus("authenticated");
      })
      .catch((error) => {
        if (!active || validationId !== sessionValidationId.current) return;
        if (error.status === 401 || error.status === 403)
          clearSession(readSession().id);
        setUserId(null);
        setUserRole("");
        setCanManageClosure(false);
        setUserName("");
        setMinhasInscricoes([]);
        if (error.status === 401 || error.status === 403) {
          setAuthStatus("anonymous");
        } else {
          setAuthStatus("checking");
          setToastMessage(
            "Não foi possível validar sua sessão agora. Tentaremos novamente.",
          );
          retrySessionValidation(
            error,
            () => active && validationId === sessionValidationId.current,
          );
        }
      });

    return () => {
      active = false;
    };
  }, [setMinhasInscricoes, setToastMessage]);

  useEffect(() => {
    let active = true;
    const syncUserFromStorage = () => {
      const validationId = ++sessionValidationId.current;
      const hasToken = hasStoredAuthToken();
      setRecommendationsVersion((version) => version + 1);
      setMinhasInscricoes([]);
      if (!hasToken) {
        setUserId(null);
        setUserRole("");
        setCanManageClosure(false);
        setUserName("");
        setAuthStatus("anonymous");
        return;
      }

      setAuthStatus("checking");
      setUserId(null);
      setUserRole("");
      setCanManageClosure(false);
      getProfile()
        .then((profileInfo) => {
          if (!active || validationId !== sessionValidationId.current) return;
          const profileName =
            profileInfo.username || profileInfo.first_name || "Usuário";
          setUserId(profileInfo.id ?? null);
          setUserName(profileName);
          setUserRole(profileInfo.role || "");
          setCanManageClosure(Boolean(profileInfo.can_manage_closure));
          localStorage.setItem("userName", profileName);
          localStorage.setItem("userRole", profileInfo.role || "");
          setAuthStatus("authenticated");
        })
        .catch((error) => {
          if (!active || validationId !== sessionValidationId.current) return;
          if (error.status === 401 || error.status === 403)
            clearSession(readSession().id);
          setUserId(null);
          setUserName("");
          setUserRole("");
          setCanManageClosure(false);
          if (error.status === 401 || error.status === 403) {
            setAuthStatus("anonymous");
          } else {
            setAuthStatus("checking");
            setToastMessage(
              "Não foi possível validar sua sessão agora. Tentaremos novamente.",
            );
            retrySessionValidation(
              error,
              () => active && validationId === sessionValidationId.current,
            );
          }
        });
    };
    const syncUserNameFromProfile = () => {
      if (!hasStoredAuthToken()) {
        syncUserFromStorage();
        return;
      }
      setUserName(localStorage.getItem("userName") || "");
    };

    const onStorage = (event) => {
      if (event.key === "sigeoSessionId" || event.key === null)
        syncUserFromStorage();
    };
    window.addEventListener("storage", onStorage);
    window.addEventListener("sigeo:session-changed", syncUserFromStorage);
    window.addEventListener("sigeo:session-recheck", syncUserFromStorage);
    window.addEventListener("sigeo:profile-updated", syncUserNameFromProfile);

    return () => {
      active = false;
      window.removeEventListener("storage", onStorage);
      window.removeEventListener("sigeo:session-changed", syncUserFromStorage);
      window.removeEventListener("sigeo:session-recheck", syncUserFromStorage);
      window.removeEventListener(
        "sigeo:profile-updated",
        syncUserNameFromProfile,
      );
    };
  }, [setMinhasInscricoes, setRecommendationsVersion, setToastMessage]);

  // ==========================================
  // AUTENTICAÇÃO (LOGIN, REGISTRO E LOGOUT)
  // ==========================================
  const handleLogout = async (event) => {
    if (event) event.preventDefault();
    const validationId = ++sessionValidationId.current;
    setAuthStatus("anonymous");
    setUserId(null);
    setUserRole("");
    setCanManageClosure(false);
    setUserName("");
    setMinhasInscricoes([]);
    setRecommendationsVersion((version) => version + 1);
    navigate("/");
    const result = await logoutUser();
    if (validationId === sessionValidationId.current && !result.revoked) {
      setToastMessage(
        "Sessão local encerrada. Não foi possível confirmar a revogação no servidor.",
      );
    }
  };

  const handleLogin = async ({ identifier, password }) => {
    setLoginError("");
    setLoginSuccess("");
    const validationId = ++sessionValidationId.current;
    const previousSessionId = readSession().id;
    let loginSessionId = null;
    try {
      const data = await loginUser({ username: identifier.trim(), password });
      if (
        validationId !== sessionValidationId.current ||
        previousSessionId !== readSession().id
      )
        return;
      if (!data?.access || !data?.refresh)
        throw new Error("O login não retornou tokens válidos.");
      loginSessionId = saveLoginSession(data, { notify: false });
      setAuthStatus("checking");
      setUserId(null);
      setRecommendationsVersion((version) => version + 1);

      const profileInfo = await getProfile();
      if (validationId !== sessionValidationId.current) return;
      const profileName =
        profileInfo.username || profileInfo.first_name || identifier;
      setUserId(profileInfo.id ?? null);
      localStorage.setItem("userName", profileName);
      localStorage.setItem("userRole", profileInfo.role || "");
      setUserName(profileName);
      setUserRole(profileInfo.role || "");
      setCanManageClosure(Boolean(profileInfo.can_manage_closure));
      setAuthStatus("authenticated");

      setLoginSuccess("Entrada realizada com sucesso. Redirecionando...");
      setTimeout(() => navigate("/"), 800);
    } catch (error) {
      if (validationId !== sessionValidationId.current) return;
      if (loginSessionId) clearSession(loginSessionId);
      setAuthStatus("anonymous");
      setUserId(null);
      setUserRole("");
      setCanManageClosure(false);
      setMinhasInscricoes([]);
      setRecommendationsVersion((version) => version + 1);
      setLoginError(
        error.message || "Não foi possível entrar. Confira seus dados.",
      );
    }
  };

  const handleRegister = async ({
    username,
    email,
    password,
    confirmPassword,
    role,
  }) => {
    setRegisterError("");
    setRegisterSuccess("");
    if (password !== confirmPassword) {
      setRegisterError("As senhas precisam ser iguais.");
      return;
    }
    try {
      await registerUser({
        username: username.trim(),
        email: email.trim(),
        password,
        role,
      });
      setRegisterSuccess(
        "Cadastro criado com sucesso. Agora você já pode entrar.",
      );
      setToastMessage("Cadastro criado com sucesso.");
      setTimeout(() => navigate("/login"), 1500);
    } catch (error) {
      setRegisterError(error.message || "Não foi possível criar sua conta.");
    }
  };
  return {
    authStatus,
    isAuthenticated,
    userName,
    userId,
    userRole,
    canManageClosure,
    sessionValidationId,
    loginError,
    loginSuccess,
    registerError,
    registerSuccess,
    handleLogin,
    handleLogout,
    handleRegister,
  };
}
