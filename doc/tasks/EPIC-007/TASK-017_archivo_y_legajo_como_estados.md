# EPIC-007 / TASK-017 — Archivo y Adjunto a Legajo como estados del expediente

Estado: Done
Modo: L (cerca de XL: cambia el modelo de pases, el flujo de estados, vistas y datos)
Riesgo: alto (campos persistentes nuevos, `destination_dependence_id` deja de ser obligatorio, migración de datos,
contrato con `junco` vía `is_currently_internal`)
Módulo: `me`
Responsable: sin asignar

## Asignación

- Estado de toma: sin tomar
- Notas de coordinación: origen en IDEA 16 del brainstorming (análisis con Opus, 2026-12-22). La implementación se
  hace con Sonnet (pedido del usuario). `junco` lee `is_currently_internal` (filtro del proceso): su significado se
  conserva; avisar a las sesiones de `junco` y de migración al cerrar. El nomenclador (`tmc_data`) no se toca.

## Objetivo

Que archivar un expediente o adjuntarlo a un legajo sea un **pase que setea un estado**, sin usar las dependencias
`ARCH` / `LEG` del clasificador como destino.

## Decisiones del usuario (2026-12-22)

- Se usa el **pase** y el pase **setea el estado** (opción A de IDEA 16).
- **No usar el clasificador** para Archivo ni Adjunto a Legajo.
- **Cuatro estados**: *En el Tribunal*, *Fuera del Tribunal*, *Archivado*, *Adjunto a Legajo*.
- Se **desarchiva** (o se saca del legajo) **con un pase**; su origen es **la última oficina en la que estuvo antes**
  de archivarse/adjuntarse.
- Archivado o adjunto: **sin poseedor**; queda en el Tribunal. Solo el **Responsable** puede desarchivar o sacar del
  legajo (como el reingreso desde una oficina externa).
- Archivar o adjuntar lo hace el **poseedor actual**, como cualquier pase.
- **"En el Tribunal" (el filtro de hoy) incluye** archivados y adjuntos.
- El expediente **vive físicamente en un legajo**, pero puede estar **relacionado con uno o varios**: se reusa la
  relación de documentos de `tmc` (`related_document_ids`), mostrando solo los de tipo Legajo.

## Alcance

Incluye:

- `me.document_movement`:
  - campo `movement_type` (selección, obligatorio, default *Pase*): `transfer` (Pase), `archive` (Archivo),
    `legajo` (Adjunto a Legajo);
  - `destination_dependence_id` obligatorio **solo** para `transfer` (deja de ser `required` en la base; validación
    en Python);
  - `archive` / `legajo`: sin destino y sin poseedor (`user_id` vacío, como un pase externo);
  - `legajo`: exige `legajo_id` (legajo físico, documento tipo LEG; reemplaza la regla actual "destino = LEG");
  - el origen precargado de un pase nuevo es el destino del **último pase con destino** (la última oficina);
  - `ARCH` y `LEG` dejan de ofrecerse como destino (dominio de vista y validación).
- `tmc.document_exp` (extensión de `me`):
  - campo `state` (selección, almacenado, calculado desde el último pase): `at_tribunal` (En el Tribunal),
    `outside` (Fuera del Tribunal), `archived` (Archivado), `in_legajo` (Adjunto a Legajo);
  - `is_currently_internal` = True para archivado y adjunto (se conserva el contrato con `junco`);
  - `current_location_dependence_id` vacío si está archivado o adjunto;
  - `has_reentry`: archivar/adjuntar no cuenta como salida;
  - `current_legajo_id`: el legajo físico del último pase si es `legajo`;
  - al registrar un pase `legajo`, su `legajo_id` se agrega a los documentos relacionados si no estaba;
- Vistas: tipo de pase en la lista y el popup de movimientos (destino y poseedor ocultos para archivo/legajo); estado
  en el form como **barra de estados** y en la lista como columna **oculta por defecto**; filtros y agrupamiento por
  estado; los legajos relacionados se ven y editan en la pestaña "Related Documents" (solo Responsable).
- Migración versionada: los pases existentes con destino `ARCH` pasan a `archive` y los de `LEG` a `legajo` (sin
  destino ni poseedor; el legajo se conserva y se agrega a los relacionados). En `migracion` hay 4.
- Traducciones es_AR, tests y docs (`models.md`, `business_rules.md`, `workflows.md`, `security.md`,
  `tests_plan.md`).

No incluye:

- tocar el nomenclador de `tmc_data` (`ARCH` / `LEG` no se borran);
- cambiar `junco`;
- botones propios de "Archivar" / "Adjuntar" (se usa el tipo de pase, nativo);
- historial ni otros estados.

## Decisiones de vista (usuario, 2026-12-22)

- **Filtro "En el Tribunal" de hoy:** se **saca** de la vista de ME (lo reemplazan los filtros por estado); el campo
  `is_currently_internal` queda intacto para `junco`.
- **Filtro "Adjuntos a Legajo" de hoy** (por oficina `LEG`): se **reemplaza** por el filtro de estado *Adjunto a
  Legajo*.
- **Legajos relacionados:** los edita **solo el Responsable**.
- **Tipo de pase en el popup:** `widget="radio"` horizontal, con *Pase* elegido por defecto. Al elegir *Archivo* se
  ocultan destino y poseedor; *Adjunto a Legajo* además muestra el legajo (obligatorio). Los pases automáticos son
  siempre *Pase* (solo lectura).
- **Columna "Tipo" en la grilla de movimientos:** **oculta por defecto** (`optional="hide"`; cada usuario puede
  mostrarla). En los pases de archivo/legajo, destino y poseedor quedan vacíos.

## Acceptance criteria

- [x] Un pase de tipo *Archivo* deja el expediente en estado *Archivado*, sin destino ni poseedor.
- [x] Un pase de tipo *Adjunto a Legajo* exige el legajo, deja el estado *Adjunto a Legajo*, sin destino ni poseedor,
      y agrega el legajo a los relacionados.
- [x] Un pase normal a una oficina interna deja *En el Tribunal*; a una externa, *Fuera del Tribunal*.
- [x] Un expediente archivado o adjunto: `is_currently_internal` = True, sin oficina actual, sin reingreso.
- [x] Desarchivar: el pase nuevo precarga como origen la última oficina; solo un Responsable lo puede registrar
      (el operativo recibe `AccessError`).
- [x] Archivar/adjuntar lo puede registrar el poseedor actual.
- [x] `ARCH` y `LEG` no se ofrecen ni se aceptan como destino de un pase.
- [x] Un pase *Pase* sin destino falla; un *Archivo* o *Adjunto a Legajo* con destino falla.
- [x] La migración convierte los pases existentes a `ARCH` / `LEG` y recalcula el estado; es idempotente.
- [x] El filtro de `junco` sobre `is_currently_internal` sigue devolviendo lo mismo.
- [x] Traducciones es_AR de estados, tipos, filtros y mensajes.
- [x] Suite `/me` verde, con evidencia (`... of N tests`, N > 0).
- [x] Prueba manual de UI en `practica` (archivar, desarchivar, adjuntar con legajos relacionados): OK del usuario, 2026-12-23.

## Riesgos y preguntas abiertas

- `destination_dependence_id` deja de ser `required`: revisar todo el código que lo asume (cálculos, dominios,
  `UNIQUE(document_exp_id, origin, destination, date)` —con destino NULL no colisiona—, reportes, `junco`).
- `origin_dependence_id` sigue obligatorio en todos los pases (el de archivo sale de la oficina donde estaba).
- Datos de `migracion` (otra sesión): el `-u me` lo aplica esa sesión.

## Tests evidenciados

- Suite `/me` en `me_test` (con el `--addons-path` completo de `develop.yml`):
  `odoo.tests.result: 0 failed, 0 error(s) of 334 tests` (317 previos − 3 tests reemplazados + 20 nuevos).
- Suite `/junco` en `me_test`: `0 failed, 0 error(s) of 1165 tests` (el contrato `is_currently_internal` se conserva).
- Migración 19.0.1.0.4 aplicada a `practica` (`-u me --i18n-overwrite`, odoo reiniciado): 32 en el Tribunal, 13 fuera,
  1 sin movimientos (sin estado); `movement_type = transfer` en los 145 pases (no había `ARCH`/`LEG` ahí).
- `migracion` (otra sesión): 2 pases a `ARCH` y 2 a `LEG`; los convierte el `-u me` que aplica esa sesión.
- Prueba manual de UI: OK del usuario (2026-12-23). Ajustes pedidos en la prueba: barra de estados en el form, columna Estado oculta en la lista, sin campo de legajos relacionados, ancho de la columna de fecha de ingreso.

## Estado / próximo paso

Cerrada (2026-12-23). Pendiente fuera de la task: la sesión de migración aplica `-u me` (19.0.1.0.4) sobre
`migracion`, y la sesión de `junco` anota el cambio en sus hallazgos.

Decisiones tomadas al implementar (**confirmadas por el usuario, 2026-12-23**):

- Sin poseedor en un movimiento *Adjunto a Legajo*, un operador **no puede corregir** su `legajo_id` (la regla de
  corrección exige ser el poseedor del movimiento): lo corrige el Responsable.
- Pasar de afuera del Tribunal a Archivo / Adjunto a Legajo cuenta como **reingreso** (el expediente vuelve al
  Tribunal).
- `destination_abbreviation` (campo auxiliar de vista) se eliminó: ya nadie lo usaba.
- La pestaña "Related Documents" (antes siempre oculta) queda visible solo para el Responsable, que edita así los
  legajos relacionados. Ajuste posterior (usuario): sin campo "Legajos relacionados" en el form; el estado se ve como
  barra de estados y la columna de la lista queda oculta por defecto.
- Un expediente sin movimientos queda con estado vacío.

## Resultado

(pendiente)
