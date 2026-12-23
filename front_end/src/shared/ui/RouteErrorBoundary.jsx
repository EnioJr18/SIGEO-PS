import { Component } from "react";

export default class RouteErrorBoundary extends Component {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    if (this.state.failed) {
      return (
        <div
          role="alert"
          className="mx-auto my-12 max-w-xl rounded-3xl border border-amber-200 bg-amber-50 p-6 text-slate-900 shadow-sm"
        >
          <h2 className="text-xl font-bold">
            Não foi possível abrir esta parte da página
          </h2>
          <p className="mt-2 text-sm text-slate-700">
            Verifique sua conexão e tente novamente.
          </p>
          <button
            type="button"
            onClick={() => window.location.reload()}
            className="mt-5 rounded-xl bg-slate-900 px-5 py-3 font-semibold text-white hover:bg-slate-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-600"
          >
            Recarregar página
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}
