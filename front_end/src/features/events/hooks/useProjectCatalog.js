import { useCallback, useEffect, useState } from "react";
import { listEventos } from "../service.js";
export default function useProjectCatalog() {
  const [eventos, setEventos] = useState([]);
  const [isLoadingEventos, setIsLoadingEventos] = useState(true);
  const [searchValue, setSearchValue] = useState("");
  const refreshEventos = useCallback(async (filters = {}) => {
    try {
      setIsLoadingEventos(true);
      const data = await listEventos(filters);
      setEventos(Array.isArray(data) ? data : []);
    } catch (error) {
      console.error("Erro ao buscar projetos:", error);
    } finally {
      setIsLoadingEventos(false);
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => {
      refreshEventos();
    }, 0);

    return () => clearTimeout(timer);
  }, [refreshEventos]);

  const handleCategoryFilter = async (categoria) => {
    try {
      const paramCategoria =
        categoria === "todas" || categoria === "Todos" ? "" : categoria;
      await refreshEventos({ categoria: paramCategoria });
      setTimeout(
        () =>
          document
            .getElementById("eventos")
            ?.scrollIntoView({ behavior: "smooth", block: "start" }),
        100,
      );
    } catch (error) {
      console.error("Erro ao filtrar projetos:", error);
    }
  };

  const handleSearch = async (event) => {
    if (event) event.preventDefault();
    try {
      await refreshEventos({ search: searchValue });
      setTimeout(
        () =>
          document
            .getElementById("eventos")
            ?.scrollIntoView({ behavior: "smooth", block: "start" }),
        200,
      );
    } catch (error) {
      console.error("Erro ao buscar projetos:", error);
    }
  };

  return {
    eventos,
    isLoadingEventos,
    searchValue,
    setSearchValue,
    refreshEventos,
    handleSearch,
    handleCategoryFilter,
  };
}
