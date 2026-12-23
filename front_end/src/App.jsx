import { lazy, Suspense } from "react";
import FeedbackToast from "./shared/ui/FeedbackToast.jsx";

import LoadingState from "./shared/ui/LoadingState.jsx";
import RouteErrorBoundary from "./shared/ui/RouteErrorBoundary.jsx";
const Chatbot = lazy(() => import("./features/chat/Chatbot.jsx"));

import useApplication from "./app/useApplication.js";
import Header from "./layouts/Header.jsx";
import Footer from "./layouts/Footer.jsx";
import AppRoutes from "./app/AppRoutes.jsx";
export default function App() {
  const state = useApplication();
  const {
    chatSessionKey,
    displayedToastMessage,
    location,
    openChatRecommendation,
  } = state;
  return (
    <div className="flex flex-col min-h-screen">
      <a
        href="#conteudo-principal"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[400] focus:rounded-xl focus:bg-white focus:px-4 focus:py-3 focus:font-bold focus:text-slate-900 focus:shadow-xl"
      >
        Pular para o conteúdo
      </a>

      <Header {...state} />

      <main id="conteudo-principal" tabIndex="-1" className="flex-grow">
        <RouteErrorBoundary key={location.pathname}>
          <Suspense
            fallback={
              <div className="mx-auto max-w-6xl px-4 py-16" role="status">
                <LoadingState text="Abrindo página..." />
              </div>
            }
          >
            <AppRoutes {...state} />
          </Suspense>
        </RouteErrorBoundary>

        <RouteErrorBoundary>
          <Suspense fallback={null}>
            <Chatbot
              key={chatSessionKey}
              sessionKey={chatSessionKey}
              onOpenEvent={openChatRecommendation}
            />
          </Suspense>
        </RouteErrorBoundary>

        <FeedbackToast message={displayedToastMessage} />
      </main>

      <Footer {...state} />
    </div>
  );
}
