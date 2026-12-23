import test from "node:test";
import assert from "node:assert/strict";
import {
  orderProjects,
  projectPage,
} from "../../src/shared/utils/projectListing.js";

const future = (id, day = 20, category = "educacao") => ({
  id,
  titulo: `Projeto ${id}`,
  data_hora: `2026-12-${day}T12:00:00Z`,
  categoria: category,
});

test("limites de paginação e ajuste de página", () => {
  for (const [count, pages, last] of [
    [0, 1, 0],
    [1, 1, 1],
    [10, 1, 10],
    [11, 2, 1],
    [24, 3, 4],
  ]) {
    const items = Array.from({ length: count }, (_, i) => future(i + 1));
    assert.equal(projectPage(items, 1).totalPages, pages);
    assert.equal(projectPage(items, pages).items.length, last);
    assert.equal(projectPage(items.slice(0, 3), 99).current, 1);
  }
});

test("busca e categoria combinadas antes da ordenação e paginação", (t) => {
  t.mock.timers.enable({ apis: ["Date"], now: new Date("2026-12-01T12:00:00Z") });
  const events = [future(1, 20), future(2, 21, "saude"), future(3, 22)];
  const selected = events.filter(
    (e) => e.titulo.includes("Projeto") && e.categoria === "educacao",
  );
  assert.deepEqual(
    projectPage(orderProjects(selected), 1).items.map((e) => e.id),
    [1, 3],
  );
});

test("futuros antecedem históricos e ordenações têm desempate por ID", (t) => {
  t.mock.timers.enable({ apis: ["Date"], now: new Date("2026-12-01T12:00:00Z") });
  const events = [
    future(2),
    future(1),
    { ...future(3), data_hora: "2020-01-01" },
    { ...future(4), data_hora: "inválida" },
  ];
  assert.deepEqual(
    orderProjects(events, "date-asc").map((e) => e.id),
    [1, 2, 3, 4],
  );
  assert.deepEqual(
    orderProjects(events, "date-desc")
      .slice(0, 2)
      .map((e) => e.id),
    [1, 2],
  );
  assert.deepEqual(
    orderProjects(events, "name-desc")
      .slice(0, 2)
      .map((e) => e.id),
    [2, 1],
  );
});
