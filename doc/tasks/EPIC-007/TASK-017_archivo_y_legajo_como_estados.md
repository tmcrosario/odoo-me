# EPIC-007 / TASK-017 — Archivo y Adjunto a Legajo como estados del expediente

Estado: Draft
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
  - campo de lectura "Legajos relacionados" (los `related_document_ids` de tipo LEG).
- Vistas: tipo de pase en la lista y el popup de movimientos (destino y poseedor ocultos para archivo/legajo); estado
  en el form (badge) y en la lista; filtros y agrupamiento por estado; legajos relacionados en el form.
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

- [ ] Un pase de tipo *Archivo* deja el expediente en estado *Archivado*, sin destino ni poseedor.
- [ ] Un pase de tipo *Adjunto a Legajo* exige el legajo, deja el estado *Adjunto a Legajo*, sin destino ni poseedor,
      y agrega el legajo a los relacionados.
- [ ] Un pase normal a una oficina interna deja *En el Tribunal*; a una externa, *Fuera del Tribunal*.
- [ ] Un expediente archivado o adjunto: `is_currently_internal` = True, sin oficina actual, sin reingreso.
- [ ] Desarchivar: el pase nuevo precarga como origen la última oficina; solo un Responsable lo puede registrar
      (el operativo recibe `AccessError`).
- [ ] Archivar/adjuntar lo puede registrar el poseedor actual.
- [ ] `ARCH` y `LEG` no se ofrecen ni se aceptan como destino de un pase.
- [ ] Un pase *Pase* sin destino falla; un *Archivo* o *Adjunto a Legajo* con destino falla.
- [ ] La migración convierte los pases existentes a `ARCH` / `LEG` y recalcula el estado; es idempotente.
- [ ] El filtro de `junco` sobre `is_currently_internal` sigue devolviendo lo mismo.
- [ ] Traducciones es_AR de estados, tipos, filtros y mensajes.
- [ ] Suite `/me` verde, con evidencia (`... of N tests`, N > 0).
- [ ] Prueba manual de UI en `practica` (archivar, desarchivar, adjuntar con legajos relacionados).

## Riesgos y preguntas abiertas

- `destination_dependence_id` deja de ser `required`: revisar todo el código que lo asume (cálculos, dominios,
  `UNIQUE(document_exp_id, origin, destination, date)` —con destino NULL no colisiona—, reportes, `junco`).
- `origin_dependence_id` sigue obligatorio en todos los pases (el de archivo sale de la oficina donde estaba).
- Datos de `migracion` (otra sesión): el `-u me` lo aplica esa sesión.

## Tests evidenciados

PENDIENTE USER-RUN.

## Estado / próximo paso

Draft, criterios y decisiones de vista **aprobados por el usuario (2026-12-22)**. Lista para implementar con Sonnet.

## Resultado

(pendiente)
