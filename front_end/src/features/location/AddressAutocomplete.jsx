import { useRef, useState } from "react";
import { geocodificarEndereco } from "./service.js";

function AddressAutocomplete({
  value,
  onChange,
  onSelect,
  placeholder = "Rua, Bairro, Cidade, Estado",
}) {
  const [suggestions, setSuggestions] = useState([]);
  const [isOpen, setIsOpen] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [hasSearched, setHasSearched] = useState(false);
  const [searchError, setSearchError] = useState("");
  const requestIdRef = useRef(0);
  const cacheRef = useRef(new Map());

  const handleSearch = async () => {
    const query = value.trim();
    const normalizedQuery = query
      .toLocaleLowerCase("pt-BR")
      .replace(/\s+/g, " ");
    if (query.length < 3) {
      setSearchError("Digite pelo menos três caracteres antes de buscar.");
      setSuggestions([]);
      setHasSearched(true);
      setIsOpen(true);
      return;
    }

    const requestId = requestIdRef.current + 1;
    requestIdRef.current = requestId;
    setIsOpen(true);
    setHasSearched(true);
    setSearchError("");

    if (cacheRef.current.has(normalizedQuery)) {
      setSuggestions(cacheRef.current.get(normalizedQuery));
      setIsLoading(false);
      return;
    }

    setIsLoading(true);
    try {
      const data = await geocodificarEndereco(query);
      if (requestIdRef.current !== requestId) return;

      const normalizedSuggestions = Array.isArray(data)
        ? data
            .map((item) => ({
              id: item.place_id || `${item.latitude}-${item.longitude}`,
              label: item.label || item.display_name || item.name || "",
              latitude: Number(item.latitude ?? item.lat),
              longitude: Number(item.longitude ?? item.lon),
            }))
            .filter(
              (item) =>
                item.label &&
                Number.isFinite(item.latitude) &&
                Number.isFinite(item.longitude),
            )
        : [];

      cacheRef.current.set(normalizedQuery, normalizedSuggestions);
      setSuggestions(normalizedSuggestions);
    } catch (error) {
      if (requestIdRef.current === requestId) {
        setSuggestions([]);
        setSearchError(
          error.message || "Não foi possível buscar endereços agora.",
        );
      }
    } finally {
      if (requestIdRef.current === requestId) setIsLoading(false);
    }
  };

  const handleSelect = (suggestion) => {
    onChange(suggestion.label);
    onSelect?.(suggestion);
    setSuggestions([]);
    setSearchError("");
    setHasSearched(false);
    setIsLoading(false);
    setIsOpen(false);
  };

  const query = value.trim();
  const visibleSuggestions = query.length >= 3 ? suggestions : [];
  const showSuggestions = isOpen && visibleSuggestions.length > 0;
  const showEmptyState =
    isOpen &&
    hasSearched &&
    !isLoading &&
    !searchError &&
    visibleSuggestions.length === 0;

  return (
    <div className="address-autocomplete">
      <div className="address-input-shell">
        <input
          type="text"
          placeholder={placeholder}
          aria-label="Endereço do projeto"
          value={value}
          onChange={(event) => {
            onChange(event.target.value);
            setSuggestions([]);
            setSearchError("");
            setHasSearched(false);
            setIsOpen(true);
          }}
          onKeyDown={(event) => {
            if (event.key === "Enter") {
              event.preventDefault();
              void handleSearch();
            }
          }}
          onFocus={() => setIsOpen(true)}
          onBlur={() => window.setTimeout(() => setIsOpen(false), 150)}
          autoComplete="off"
        />
        <button
          type="button"
          className="address-search-button"
          aria-label="Buscar endereços no OpenStreetMap"
          onMouseDown={(event) => event.preventDefault()}
          onClick={() => void handleSearch()}
          disabled={isLoading}
        >
          {isLoading ? "Buscando…" : "Buscar endereço"}
        </button>
        {isLoading && (
          <small className="form-note" role="status" aria-live="polite">
            Consultando sugestões de endereço...
          </small>
        )}
      </div>

      {showSuggestions && (
        <ul
          className="address-suggestions"
          role="listbox"
          aria-label="Sugestões de endereço"
        >
          {visibleSuggestions.map((suggestion) => (
            <li key={`${suggestion.id}-${suggestion.label}`}>
              <button
                type="button"
                className="address-suggestion"
                aria-label={`Selecionar endereço ${suggestion.label}`}
                onMouseDown={(event) => event.preventDefault()}
                onClick={() => handleSelect(suggestion)}
              >
                <strong>{suggestion.label}</strong>
              </button>
            </li>
          ))}
        </ul>
      )}

      {searchError && (
        <small className="form-note" role="alert">
          {searchError}
        </small>
      )}
      {showEmptyState && (
        <small className="form-note">
          Nenhum endereço encontrado. Tente buscar por cidade, bairro ou rua
          próxima.
        </small>
      )}
      <small className="form-note">
        O texto pesquisado é enviado ao{" "}
        <a
          href="https://www.openstreetmap.org/copyright"
          target="_blank"
          rel="noreferrer"
        >
          OpenStreetMap
        </a>{" "}
        / Nominatim para sugerir endereços. Evite informar endereço residencial.
      </small>
    </div>
  );
}

export default AddressAutocomplete;
