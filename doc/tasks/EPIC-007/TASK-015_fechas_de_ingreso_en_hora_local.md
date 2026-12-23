# EPIC-007 / TASK-015 — Validaciones de fecha de ingreso en hora local

Estado: Done Modo: L Riesgo: medio (cambia dos validaciones de fechas; sin modelos, ACL
ni datos nuevos) Módulo: `me` Responsable: sin asignar

## Asignación

- Estado de toma: tomada por la sesión de ME (2026-12-23). Estuvo en pausa desde 2026-11-27 hasta que el dev de
  `tmc` la analizó; el usuario dio el OK el 2026-12-23 tras el pedido del dev (vía la sesión de `junco`).
- Notas de coordinación: origen en IDEA 7 del brainstorming (hallazgos de la revisión
  del margen de 60 s, 2026-09-15). El tercer hallazgo de esa idea (`raa.entry.period`)
  es de `raa`: se deriva a su dev, no entra acá.

## Objetivo

Que dos validaciones comparen contra la **fecha local del usuario** y no contra la fecha
UTC. El proceso Odoo corre en UTC, que va 3 horas adelante de Argentina: entre las 21:00
y las 24:00 la fecha UTC ya es "mañana".

## Prioridad (usuario, 2026-11-27)

Baja. El Tribunal trabaja de 7:00 a 14:00 hora local (UTC-3), es decir de 10:00 a 17:00
UTC: en ese rango la fecha UTC y la local coinciden, así que los problemas solo aparecen
si se carga entre las 21:00 y las 24:00 locales (fuera de horario, scripts de migración,
reloj mal configurado). Decisión: opción A (hacerla igual por coherencia, es un cambio
chico), pero **sin implementar** hasta que el dev de `tmc` la analice.

## Problemas verificados en el código (2026-11-27)

1. `_check_intake_date_not_future` (`document_exp.py:479-483`) compara `intake_date` con
   `fields.Date.today()` (UTC). Entre las 21:00 y las 24:00 locales se acepta un ingreso
   con fecha de **mañana**. (Barrido 2026-12-22: `me` ya no tiene un chequeo de la fecha del
   documento con `context_today`; el de `tmc` también usa `today()`, ver más abajo.)
2. `_check_date_not_before_intake` (`document_movement.py:113-125`) compara
   `record.date.date()` (fecha UTC del pase) con `intake_date` (fecha local). Un pase
   cargado entre las 21:00 y las 24:00 locales del día anterior al ingreso tiene fecha
   UTC igual al ingreso y se acepta. Como UTC va adelantado, no hay rechazos indebidos:
   solo se acepta algo que debería rechazarse.

`_check_date_not_future` del pase (`document_movement.py:104-111`) compara `Datetime` con
`Datetime.now()` en UTC: es correcto y no se toca.

## Alcance

Incluye:

- (1) `intake_date` no futura: comparar con `fields.Date.context_today(record)`;
- (2) pase no anterior al ingreso: convertir la fecha del pase a la del usuario
  (`fields.Date.context_today(record, record.date)`) antes de comparar con
  `intake_date`;
- tests con reloj fijo (`freezegun`, disponible en el contenedor) y zona horaria del
  usuario, docs (`business_rules.md`, `tests_plan.md`).

No incluye:

- `raa.entry.period` (de `raa`);
- el margen de 60 s ni la validación de fecha futura del pase;
- cambiar datos existentes ni agregar migración (las validaciones corren al crear o
  escribir).

## Reglas

- La fecha de referencia es la del usuario que guarda, según su zona horaria (`tz` del
  contexto o del usuario); sin zona horaria, cae a UTC (comportamiento actual).
- No cambian mensajes ni traducciones.

## Acceptance criteria

- [x] Con el reloj a las 01:00 UTC y un usuario en `America/Argentina/Buenos_Aires`
      (22:00 del día anterior), un `intake_date` igual a la fecha UTC (mañana,
      localmente) se **rechaza**.
- [x] Con el mismo reloj, un `intake_date` igual a la fecha local (hoy) se acepta.
- [x] Con ese reloj, un pase con fecha local anterior al ingreso (misma fecha UTC que el
      ingreso) se **rechaza**.
- [x] Un pase con fecha local igual o posterior al ingreso se acepta.
- [x] Sin zona horaria (UTC) el comportamiento es igual al de hoy.
- [x] Los pases automáticos del alta (con `Datetime.now()`) siguen creándose sin error
      cerca de la medianoche.
- [x] Suite `/me` verde, con evidencia (`... of N tests`, N > 0).
- [x] Prueba manual de UI en `practica` (fecha de ingreso de mañana y pase anterior al
      ingreso): rechazados con el mensaje de siempre (OK del usuario, 2026-12-23).

## Contexto para el análisis del dev de `tmc` (solo lectura, sin cambios en `tmc`)

El mismo patrón UTC existe en `tmc`, que es el repo dueño (la regla de `me` debería
quedar alineada):

- `tmc/models/document.py:130` — `_check_date_not_future` compara la fecha del documento
  con `fields.Date.today()` (UTC): mismo problema que el punto 1. (`me` ya evita el
  síntoma en `_update_document_date` con `context_today`: *barrido 2026-12-22: esa función ya
  no existe en `me`, el chequeo de la fecha del documento vive solo en `tmc`*.)
- `tmc/models/document.py:175` — `_check_period` acota el año del período con
  `fields.Date.today().year` (UTC): el 31/12 entre las 21:00 y las 24:00 locales acepta
  el período del año que viene.
- `tmc/models/classifier.py:60` (antes `institutional_classifier.py:19`, renombrado) — el `selection` de `period` es una lista
  armada al importar el módulo (`datetime.now().year`), no una función: tras Año Nuevo
  no ofrece el año nuevo hasta reiniciar Odoo (mismo patrón que `raa.entry.period`). En
  `document.py:35` el `selection` sí es una función.

Preguntas para ese análisis: ¿se corrige en `tmc` y `me` usa lo de `tmc`?, ¿conviene un
helper común de "hoy local"?, ¿se unifica el criterio de zona horaria entre `tmc`, `me`
y `raa`?

### Mensaje para el dev de `tmc` (2026-11-27)

> En `me` queremos que dos validaciones de fecha usen la fecha local del usuario y no la
> UTC (el proceso corre en UTC, 3 horas adelante de Argentina; el Tribunal trabaja de 7
> a 14 locales, así que solo pega fuera de horario). Antes de tocar `me` queremos tu
> análisis, porque el patrón también está en `tmc`: `document.py:130` (fecha del
> documento no futura contra `Date.today()`), `document.py:175` (año del período contra
> el año UTC) y `classifier.py:60` (antes `institutional_classifier.py`; selección de años armada al importar,
> no se actualiza tras Año Nuevo). Preguntas: ¿se corrige en `tmc` y `me` lo reutiliza?,
> ¿conviene un helper común de "hoy local"?, ¿se unifica el criterio de zona horaria
> entre `tmc`, `me` y `raa`? El detalle está en esta card.

**Respuesta del dev de `tmc` (2026-12-23, vía la sesión de `junco`):** lo corrigió en `tmc` con
`fields.Date.context_today` y pidió que `me` haga lo mismo en `_check_intake_date_not_future`. Es decir: se corrige en
cada módulo con la fecha local del usuario, sin helper común. Los cambios del dev (en `origin/19.0`) todavía no se
trajeron a las carpetas locales: `-u tmc_data` 19.0.1.4.0 falla en bases ya instaladas (UniqueViolation por los
nodos CER y GAB sin xmlid) hasta que el dev agregue un pre-migrate.

## Riesgos y preguntas abiertas

- Los tests actuales usan `fields.Date.today()` / `Datetime.now()` sin reloj fijo; de
  noche pueden comportarse distinto (ya pasó con TASK-002). Los nuevos usan reloj fijo
  para no depender de la hora de ejecución.
- No hay fecha de ingreso por defecto: la carga es manual, así que el impacto es acotado
  a la franja nocturna.
- Los pases automáticos usan hora UTC: con el cambio, su fecha local nunca es anterior
  al ingreso salvo que el ingreso sea futuro, caso que (1) ya rechaza.

## Tests evidenciados

Suite `/me` en `me_test` (con el `--addons-path` completo de `develop.yml`): `odoo.tests.result: 0 failed, 0 error(s)
of 342 tests` (336 previos + 6 nuevos, clase `TestIntakeDatesInLocalTime`, con `freezegun`). Comprobación: con el código
anterior, `--test-tags /me:TestIntakeDatesInLocalTime` da `2 failed ... of 6 tests` (los dos de rechazo); con el
arreglo, los 6 pasan. Aplicado a `practica` (`-u me`, odoo reiniciado). Prueba manual de UI: OK del usuario (2026-12-23).

## Estado / próximo paso

Cerrada (2026-12-23).

## Resultado

(pendiente)
