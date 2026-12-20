import { Sparkles } from "lucide-react";

export default function FeedbackToast({ message }) {
  if (!message) return null;
  return (
    <div
      className="fixed bottom-4 left-4 right-4 sm:bottom-10 sm:left-1/2 sm:right-auto sm:-translate-x-1/2 z-[200]"
      role="status"
      aria-live="polite"
    >
      <div className="bg-slate-900 text-white px-6 py-3.5 rounded-full shadow-2xl flex items-center gap-3 border border-slate-700">
        <Sparkles aria-hidden="true" className="w-5 h-5 text-emerald-400" />
        <span className="font-bold text-sm tracking-wide">{message}</span>
      </div>
    </div>
  );
}
