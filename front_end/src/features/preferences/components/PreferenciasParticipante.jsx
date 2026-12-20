import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import { CheckCircle, MapPin, Sparkles, Trash2 } from "lucide-react";
import {
  deletePreferencias,
  getPreferencias,
  updatePreferencias,
} from "../service.js";
import Button from "../../../shared/ui/Button.jsx";
import ConfirmDialog from "../../../shared/ui/ConfirmDialog.jsx";
import Input from "../../../shared/ui/Input.jsx";
import LoadingState from "../../../shared/ui/LoadingState.jsx";
import {
  savedPreferenceLabel,
  savedPreferenceState,
} from "./preferenceState.js";

const CATEGORIES = [
  ["saude", "Saúde"],
  ["educacao", "Educação"],
  ["cultura", "Cultura"],
  ["esporte", "Esporte"],
  ["assistencia_social", "Assistência social"],
  ["meio_ambiente", "Meio ambiente"],
  ["tecnologia", "Tecnologia"],
  ["outro", "Outro"],
];
const WEEKDAYS = [
  ["segunda", "Segunda-feira"],
  ["terca", "Terça-feira"],
  ["quarta", "Quarta-feira"],
  ["quinta", "Quinta-feira"],
  ["sexta", "Sexta-feira"],
  ["sabado", "Sábado"],
  ["domingo", "Domingo"],
];
const PERIODS = [
  ["manha", "Manhã"],
  ["tarde", "Tarde"],
  ["noite", "Noite"],
];

const EMPTY_PREFERENCES = {
  categorias_interesse: [],
  habilidades: [],
  dias_disponiveis: [],
  periodos_disponiveis: [],
  regiao_interesse: "",
  localizacao_referencia: null,
  raio_km: null,
  personalizacao_ativa: false,
};

function ChoiceGroup({ title, options, selected, onChange, name }) {
  return (
    <fieldset>
      <legend className="mb-3 text-sm font-bold text-slate-700">{title}</legend>
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        {options.map(([value, label]) => (
          <label
            key={value}
            className="flex min-h-11 items-center gap-3 rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-700 hover:bg-slate-50"
          >
            <input
              type="checkbox"
              name={name}
              value={value}
              checked={selected.includes(value)}
              onChange={() => onChange(value)}
              className="h-4 w-4 accent-emerald-600"
            />
            <span>{label}</span>
          </label>
        ))}
      </div>
    </fieldset>
  );
}

export default function PreferenciasParticipante() {
  const location = useLocation();
  const [preferences, setPreferences] = useState(EMPTY_PREFERENCES);
  const [skillsText, setSkillsText] = useState("");
  const [latitude, setLatitude] = useState("");
  const [longitude, setLongitude] = useState("");
  const [radius, setRadius] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [message, setMessage] = useState({ type: "", text: "" });
  const [savedState, setSavedState] = useState("absent");

  useEffect(() => {
    let active = true;
    getPreferencias()
      .then((data) => {
        if (!active) return;
        setPreferences({ ...EMPTY_PREFERENCES, ...data });
        setSavedState(savedPreferenceState(data));
        setSkillsText((data.habilidades || []).join("\n"));
        setLatitude(data.localizacao_referencia?.latitude?.toString() || "");
        setLongitude(data.localizacao_referencia?.longitude?.toString() || "");
        setRadius(data.raio_km?.toString() || "");
      })
      .catch((error) => {
        if (active)
          setMessage({
            type: "error",
            text:
              error.message || "Não foi possível carregar suas preferências.",
          });
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (loading || location.hash !== "#preferencias") return undefined;
    const frame = window.requestAnimationFrame(() => {
      document
        .getElementById("preferencias")
        ?.scrollIntoView({ block: "start" });
    });
    return () => window.cancelAnimationFrame(frame);
  }, [loading, location.hash]);

  const toggleChoice = (field, value) => {
    setPreferences((current) => ({
      ...current,
      [field]: current[field].includes(value)
        ? current[field].filter((item) => item !== value)
        : [...current[field], value],
    }));
  };

  const handleSave = async (event) => {
    event.preventDefault();
    setMessage({ type: "", text: "" });
    const hasLatitude = latitude.trim() !== "";
    const hasLongitude = longitude.trim() !== "";
    if (hasLatitude !== hasLongitude) {
      setMessage({
        type: "error",
        text: "Informe latitude e longitude juntas ou deixe ambas vazias.",
      });
      return;
    }
    if (radius && !hasLatitude) {
      setMessage({
        type: "error",
        text: "Informe uma localização aproximada para definir o raio.",
      });
      return;
    }

    const skills = skillsText
      .split(/[\n,]/)
      .map((item) => item.trim().replace(/\s+/g, " "))
      .filter(Boolean);
    if (skills.length > 20 || skills.some((skill) => skill.length > 80)) {
      setMessage({
        type: "error",
        text: "Informe no máximo 20 habilidades, com até 80 caracteres cada.",
      });
      return;
    }
    if (hasLatitude) {
      const numericLatitude = Number(latitude);
      const numericLongitude = Number(longitude);
      if (
        !Number.isFinite(numericLatitude) ||
        numericLatitude < -90 ||
        numericLatitude > 90 ||
        !Number.isFinite(numericLongitude) ||
        numericLongitude < -180 ||
        numericLongitude > 180
      ) {
        setMessage({
          type: "error",
          text: "Confira os limites de latitude (-90 a 90) e longitude (-180 a 180).",
        });
        return;
      }
    }
    if (
      radius &&
      (!Number.isInteger(Number(radius)) ||
        Number(radius) < 1 ||
        Number(radius) > 500)
    ) {
      setMessage({
        type: "error",
        text: "O raio deve ser um número inteiro entre 1 e 500 km.",
      });
      return;
    }
    const payload = {
      categorias_interesse: preferences.categorias_interesse,
      dias_disponiveis: preferences.dias_disponiveis,
      periodos_disponiveis: preferences.periodos_disponiveis,
      personalizacao_ativa: preferences.personalizacao_ativa,
      habilidades: skills,
      regiao_interesse: preferences.regiao_interesse.trim(),
      localizacao_referencia: hasLatitude
        ? { latitude: Number(latitude), longitude: Number(longitude) }
        : null,
      raio_km: radius ? Number(radius) : null,
    };

    setSaving(true);
    try {
      const saved = await updatePreferencias(payload);
      setPreferences({ ...EMPTY_PREFERENCES, ...saved });
      setSavedState(savedPreferenceState(saved));
      setSkillsText((saved.habilidades || []).join("\n"));
      setLatitude(saved.localizacao_referencia?.latitude?.toString() || "");
      setLongitude(saved.localizacao_referencia?.longitude?.toString() || "");
      setRadius(saved.raio_km?.toString() || "");
      setMessage({ type: "success", text: "Preferências salvas com sucesso." });
    } catch (error) {
      setMessage({
        type: "error",
        text: error.message || "Não foi possível salvar suas preferências.",
      });
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async () => {
    setDeleting(true);
    try {
      await deletePreferencias();
      setPreferences(EMPTY_PREFERENCES);
      setSavedState("absent");
      setSkillsText("");
      setLatitude("");
      setLongitude("");
      setRadius("");
      setConfirmDelete(false);
      setMessage({
        type: "success",
        text: "Todas as preferências foram excluídas.",
      });
    } catch (error) {
      setMessage({
        type: "error",
        text: error.message || "Não foi possível excluir suas preferências.",
      });
      setConfirmDelete(false);
    } finally {
      setDeleting(false);
    }
  };

  if (loading) return <LoadingState text="Carregando preferências..." />;

  return (
    <section
      id="preferencias"
      className="scroll-mt-24 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm md:p-8"
      aria-labelledby="preferencias-heading"
    >
      <div className="mb-6 flex items-start gap-4">
        <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-emerald-50 text-emerald-700">
          <Sparkles aria-hidden="true" className="h-5 w-5" />
        </div>
        <div>
          <h2
            id="preferencias-heading"
            className="text-xl font-bold text-slate-800"
          >
            Preferências de participação
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            O preenchimento é opcional e ajuda a encontrar oportunidades
            compatíveis na página de projetos.
          </p>
        </div>
      </div>

      <p
        className="mb-5 rounded-xl bg-slate-50 p-3 text-sm text-slate-700"
        role="status"
      >
        {savedPreferenceLabel(savedState)}
      </p>

      {message.text && (
        <div
          className={`mb-5 rounded-xl border p-4 text-sm ${message.type === "error" ? "border-red-200 bg-red-50 text-red-700" : "border-emerald-200 bg-emerald-50 text-emerald-800"}`}
          role="status"
          aria-live="polite"
        >
          {message.type === "success" && (
            <CheckCircle aria-hidden="true" className="mr-2 inline h-4 w-4" />
          )}
          {message.text}
        </div>
      )}

      <form onSubmit={handleSave} className="space-y-7">
        <label className="flex cursor-pointer items-start gap-3 rounded-2xl border border-emerald-100 bg-emerald-50/60 p-4">
          <input
            type="checkbox"
            checked={preferences.personalizacao_ativa}
            onChange={(event) =>
              setPreferences((current) => ({
                ...current,
                personalizacao_ativa: event.target.checked,
              }))
            }
            className="mt-1 h-4 w-4 accent-emerald-600"
          />
          <span>
            <span className="block text-sm font-bold text-slate-800">
              Ativar personalização
            </span>
            <span className="mt-1 block text-sm text-slate-600">
              Você escolhe quando ativar. Desativar mantém suas preferências
              salvas.
            </span>
          </span>
        </label>

        <ChoiceGroup
          title="Categorias de interesse"
          options={CATEGORIES}
          selected={preferences.categorias_interesse}
          name="categoria"
          onChange={(value) => toggleChoice("categorias_interesse", value)}
        />

        <div>
          <label
            htmlFor="preferencias-habilidades"
            className="mb-2 block text-sm font-bold text-slate-700"
          >
            Habilidades que você pode oferecer
          </label>
          <textarea
            id="preferencias-habilidades"
            value={skillsText}
            onChange={(event) => setSkillsText(event.target.value)}
            rows={4}
            maxLength={2000}
            placeholder="Uma habilidade por linha ou separada por vírgula"
            className="w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-slate-700 outline-none focus:border-emerald-500 focus:bg-white focus:ring-2 focus:ring-emerald-500"
          />
          <p className="mt-1 text-xs text-slate-500">
            Até 20 habilidades, com no máximo 80 caracteres cada.
          </p>
        </div>

        <ChoiceGroup
          title="Dias disponíveis"
          options={WEEKDAYS}
          selected={preferences.dias_disponiveis}
          name="dia"
          onChange={(value) => toggleChoice("dias_disponiveis", value)}
        />
        <ChoiceGroup
          title="Períodos disponíveis"
          options={PERIODS}
          selected={preferences.periodos_disponiveis}
          name="periodo"
          onChange={(value) => toggleChoice("periodos_disponiveis", value)}
        />

        <div className="grid gap-5 sm:grid-cols-2">
          <Input
            label="Região de interesse (opcional)"
            name="regiao_interesse"
            value={preferences.regiao_interesse}
            maxLength={120}
            placeholder="Ex.: bairros ou município"
            onChange={(event) =>
              setPreferences((current) => ({
                ...current,
                regiao_interesse: event.target.value,
              }))
            }
          />
          <Input
            label="Raio de interesse em km (opcional)"
            name="raio_km"
            type="number"
            min="1"
            max="500"
            value={radius}
            onChange={(event) => setRadius(event.target.value)}
          />
        </div>

        <div className="rounded-2xl border border-slate-200 p-4 md:p-5">
          <div className="mb-3 flex items-center gap-2 text-slate-800">
            <MapPin aria-hidden="true" className="h-5 w-5 text-emerald-700" />
            <h3 className="font-bold">Coordenadas de referência</h3>
          </div>
          <p className="mb-4 text-sm text-slate-600">
            Opcional. O sistema armazena as coordenadas exatamente como
            informadas. Prefira o centro de um bairro ou município; não informe
            sua residência. A localização não é coletada automaticamente.
          </p>
          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              label="Latitude"
              name="latitude"
              type="number"
              step="any"
              min="-90"
              max="90"
              value={latitude}
              onChange={(event) => setLatitude(event.target.value)}
            />
            <Input
              label="Longitude"
              name="longitude"
              type="number"
              step="any"
              min="-180"
              max="180"
              value={longitude}
              onChange={(event) => setLongitude(event.target.value)}
            />
          </div>
        </div>

        <div className="flex flex-col gap-3 border-t border-slate-100 pt-5 sm:flex-row sm:justify-between">
          <Button
            type="button"
            variant="danger"
            onClick={() => setConfirmDelete(true)}
            className="w-full sm:w-auto"
          >
            <Trash2 aria-hidden="true" className="h-4 w-4" /> Excluir
            preferências
          </Button>
          <Button type="submit" disabled={saving} className="w-full sm:w-auto">
            {saving ? "Salvando..." : "Salvar preferências"}
          </Button>
        </div>
      </form>

      <ConfirmDialog
        open={confirmDelete}
        title="Excluir todas as preferências?"
        description="Esta ação remove somente suas preferências. Sua conta, inscrições, eventos e avaliações serão mantidos."
        confirmLabel="Excluir preferências"
        cancelLabel="Voltar"
        variant="danger"
        isLoading={deleting}
        onCancel={() => setConfirmDelete(false)}
        onConfirm={handleDelete}
      />
    </section>
  );
}
