# EPIC-007 / TASK-004 — Período del wizard de RAA calculado al abrirlo

Estado: Done Modo: S Riesgo: bajo/medio (default de un wizard que crea documentos y
registros RAA) Módulo: `raa` Responsable: dev de `raa` (código y test)

## Asignación

- Estado de toma: resuelta por el dev de `raa` (código en `9857b32`, test en `7ee0917`)
- Responsable: dev de `raa`
- Fecha de cierre: 2026-12-23
- Notas de coordinación: surgió de la auditoría de documentación (2026-09-24);
  registrado en `brainstorming.md` IDEA 7. **Conviene resolverlo antes del 31/12.**

## Objetivo

Que el período propuesto por el wizard de RAA sea el año **actual al abrirlo**, no el
del momento en que arrancó el servidor.

## Alcance

Incluye:

- `raa.entry.period` (`raa/wizards/entry.py`): hoy `default=str(date.today().year)`, que
  se evalúa **una sola vez al importar el módulo**. Después de Año Nuevo, y hasta
  reiniciar Odoo, propone el año anterior. Lo comparten el wizard de carga y el de
  búsqueda de faltantes (ambas vistas son de `raa.entry`);
- con ese período, `create_registry_aa()` busca o **crea** `tmc.document` y registra el
  RAA: si el usuario no mira el campo, carga los actos en el año equivocado.

No incluye: cambiar la lógica de carga ni de búsqueda de faltantes.

## Acceptance criteria (propuestos — a confirmar antes de implementar)

- [x] El default de `period` se calcula cada vez que se abre el wizard (no al importar
      el módulo). *(Hecho en el código: commit `9857b32`, verificado leyendo 2026-12-22.)*
- [x] Criterio de "año actual": *(resuelto en el código: fecha local del usuario, `context_today`)*. Texto original: a confirmar con el usuario (fecha del servidor, que es
      UTC, o fecha local del usuario, como ya hace `entry_date` con `context_today`).
- [x] Test que fije el default con una fecha simulada: `test_default_period_is_the_local_year` en
      `raa/tests/test_entry.py` (commit `7ee0917` del dev de `raa`, traído a `develop-19` en `e4716f1`): con
      `freezegun` en `2027-01-01 01:00 UTC` y tz Buenos Aires, el período propuesto es `2026`.

## Validación

Suite `/raa` en `me_test` (con el `--addons-path` completo de `develop.yml`, contra `tmc` 19.0.1.7.0):
`odoo.tests.result: 0 failed, 0 error(s) of 10 tests` (2026-12-23), que incluye el test del período.

## Bloqueos

N/A

## Resultado

Cerrada (2026-12-23). El default de `period` se calcula al abrir el wizard con la fecha local del usuario y
el test del dev de `raa` lo protege.
