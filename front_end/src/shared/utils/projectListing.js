import { isUpcomingEvent } from "./eventos.js";

export const PAGE_SIZE = 10;

const dateValue = (event) => {
  const value = Date.parse(event.data_hora);
  return Number.isFinite(value) ? value : null;
};

export function orderProjects(events, order = "date-asc") {
  return [...events].sort((a, b) => {
    const group = Number(isUpcomingEvent(b)) - Number(isUpcomingEvent(a));
    if (group) return group;
    let comparison;
    if (order.startsWith("name")) {
      comparison = String(a.titulo || "").localeCompare(
        String(b.titulo || ""),
        "pt-BR",
      );
      if (order === "name-desc") comparison *= -1;
    } else {
      const left = dateValue(a);
      const right = dateValue(b);
      comparison =
        left === null
          ? right === null
            ? 0
            : 1
          : right === null
            ? -1
            : left - right;
      if (order === "date-desc" && left !== null && right !== null)
        comparison *= -1;
    }
    return (
      comparison ||
      String(a.id).localeCompare(String(b.id), "pt-BR", { numeric: true })
    );
  });
}

export function projectPage(events, page) {
  const totalPages = Math.max(1, Math.ceil(events.length / PAGE_SIZE));
  const current = Math.min(Math.max(1, page), totalPages);
  const start = (current - 1) * PAGE_SIZE;
  return {
    current,
    totalPages,
    items: events.slice(start, start + PAGE_SIZE),
    first: events.length ? start + 1 : 0,
    last: Math.min(start + PAGE_SIZE, events.length),
  };
}
