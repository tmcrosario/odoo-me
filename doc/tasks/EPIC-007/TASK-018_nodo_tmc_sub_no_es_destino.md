# EPIC-007 / TASK-018 — El nodo `tmc_dependence_tmc_sub` no se ofrece como destino de un pase

Estado: Done
Modo: L (regla de validación sobre datos persistentes; chica)
Riesgo: bajo (el nodo no tiene ningún pase ni documento)
Módulo: `me`
Responsable: sin asignar

## Asignación

- Estado de toma: tomada por la sesión de ME
- Notas de coordinación: origen en IDEA 12 del brainstorming (análisis 2026-12-23). El nomenclador de
  `tmc_data` no se toca.

## Objetivo

Que el nodo 1.13.01 "Tribunal Municipal de Cuentas" (`tmc_data.tmc_dependence_tmc_sub`) no pueda elegirse como
destino de un pase.

## Contexto (verificado)

- Es el subnivel obligatorio del clasificador institucional municipal (el mismo patrón `.00` / `.01` de todas las
  jurisdicciones), no una oficina del Tribunal: sin abreviatura, `is_internal` vacío.
- Uso real: 0 pases (origen y destino) y 0 documentos en `migracion` y `practica`; la conciliación 2026 le cuenta 0
  documentos.
- Riesgo si se elige por error: el expediente queda "Fuera del Tribunal", sin poseedor, y el pase siguiente cuenta
  como reingreso.

## Decisión del usuario (2026-12-23)

- **Opción B:** no se ofrece ni se acepta como destino. No se marca interno (descartado) y no hace falta migración.
- No se hacen pases "al Tribunal" como unidad, distinto de TMC y de las oficinas.

## Alcance

Incluye: el dominio del destino y la validación de `me.document_movement` excluyen el nodo (junto con `ARCH` y
`LEG`); traducción es_AR; tests; docs.

No incluye: tocar `tmc_data`, marcar internos otros nodos, cambiar el origen de los pases.

## Acceptance criteria

- [x] El destino de un pase no ofrece el nodo (dominio del campo).
- [x] Un pase tipo *Pase* con ese nodo como destino falla con `ValidationError`.
- [x] `ARCH` y `LEG` siguen excluidos, y el resto de las dependencias siguen aceptándose.
- [x] Sin migración de datos (0 usos).
- [x] Traducción es_AR del mensaje nuevo.
- [x] Suite `/me` verde con evidencia.
- [x] Prueba manual de UI en `practica`: OK del usuario, 2026-12-23.

## Tests evidenciados

Suite `/me` en `me_test` (con el `--addons-path` completo de `develop.yml`): `odoo.tests.result: 0 failed, 0 error(s) of 336 tests` (334 previos + 2 nuevos). Aplicado a `practica` (`-u me --i18n-overwrite`, odoo reiniciado). Prueba manual de UI: OK del usuario (2026-12-23).

## Estado / próximo paso

Cerrada (2026-12-23).

## Resultado

(pendiente)
