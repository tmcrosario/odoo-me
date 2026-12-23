# EPIC-007 / TASK-016 — La fecha de ingreso del expediente se refleja en el registro RAA

Estado: Done
Modo: L
Riesgo: medio (escribe en un modelo de otro módulo, `raa`; incluye alinear datos existentes)
Módulo: `me`
Responsable: Ale Gallo

## Asignación

- Estado de toma: tomada
- Fecha de toma: 2026-12-22
- Notas de coordinación: origen en IDEA 17 del brainstorming (pregunta del dev de `tmc`: por qué no usar `entry_date`
  como fecha de ingreso). El dev de `tmc` confirmó (2026-12-22) que `entry_date` en RAA es "cuándo ingresó al
  Tribunal". Decisión del usuario: camino A (sincronizar), no unificar.

## Objetivo

Que la fecha de ingreso de un expediente sea **la misma** en ME (`intake_date`), en su registro RAA
(`raa.registry_aa.entry_date`) y en la lista de documentos de `tmc` (`tmc.document.entry_date`, que se calcula desde
el registro RAA). Hoy se contradicen: el registro RAA se crea con el día de carga, no el de recepción.

## Datos hoy (2026-12-22)

| Base | Expedientes | Con registro RAA | Con `entry_date` ≠ `intake_date` |
| --- | --- | --- | --- |
| `practica` | 45 | 39 | 26 (todas con `entry_date` posterior); **0 tras aplicar la migración (2026-12-22)** |
| `migracion` | 150 | 150 | 149 (todas con `entry_date` posterior) |

## Alcance

Incluye:

- `create()` de `me.document_exp`: el registro RAA se crea con `entry_date = intake_date` (hoy no recibe fecha y toma
  "hoy");
- `write()` de `me.document_exp`: si cambia `intake_date`, se actualiza el `entry_date` de su registro RAA;
- ambos solo si `raa.registry_aa` está instalado (ya es así hoy, `"raa.registry_aa" in env`), con `sudo()` acotado como
  en el alta actual;
- alinear los registros RAA de expedientes ya cargados (`entry_date = intake_date`) con una migración versionada
  (`migrations/<versión>/post-migration.py`) y subida de versión del módulo;
- tests (alta, corrección de `intake_date`, sin `raa` instalado, migración), docs (`workflows.md`,
  `business_rules.md`, `models.md`, `tests_plan.md`).

No incluye:

- unificar los campos ni cambiar `tmc.document.entry_date` (camino B, entre repos; descartado por ahora);
- cambiar `intake_date` ni sus validaciones;
- tocar el código de `raa` ni agregar `raa` como dependencia de `me`;
- registros RAA de actos (sin expediente): no se tocan.

## Reglas decididas (usuario, 2026-12-22)

- Se mantiene `intake_date` como fuente; `entry_date` del registro RAA lo sigue.
- La relación es de ME hacia RAA, no al revés.

## Acceptance criteria

- [x] Al crear un expediente con `intake_date` D, su registro RAA queda con `entry_date` = D.
- [x] Al cambiar `intake_date` de un expediente, su registro RAA queda con la fecha nueva.
- [x] `tmc.document.entry_date` del expediente coincide con `intake_date`.
- [x] Sin `raa` instalado, crear y corregir expedientes no falla. *(Verificado por lectura: la escritura va detrás del mismo `"raa.registry_aa" in self.env` que ya usaba el alta; sin test, porque `raa` está instalado en la suite.)*
- [x] La migración alinea los registros RAA de los expedientes existentes y es idempotente (re-correrla no cambia
      nada).
- [x] Un expediente sin registro RAA no falla (se omite). *(Verificado por lectura: el `search` devuelve vacío y el `write` sobre vacío no hace nada; la migración usa `UPDATE ... FROM`.)*
- [x] Suite `/me` verde, con evidencia (`... of N tests`, N > 0).
- [x] Prueba manual de UI en `practica` (OK del usuario, 2026-12-22):: un expediente nuevo con `intake_date` anterior a hoy muestra esa fecha como
      fecha de ingreso en la lista de documentos de `tmc`.

## Riesgos y preguntas abiertas

- Si alguien edita el `entry_date` de un registro RAA de un expediente a mano, queda distinto de `intake_date` hasta
  que se vuelva a guardar el expediente. Decidir si importa.
- La migración escribe en datos de `raa` desde `me`: confirmar con el dev de `raa`/`tmc` que no hay inconveniente.
- `migracion` es una base de otra sesión: el `-u me` ahí lo gestiona esa sesión (ver nota de coordinación).
- `junco` usa `intake_date` (no cambia); verificar que ningún test de `junco` asuma el `entry_date` actual.

## Tests evidenciados

- Suite `/me` en `me_test` (reconstruida: dropdb + `-i me,junco,raa`, con el `--addons-path` de `develop.yml`, que ahora incluye `odoo-tmc-customizations`): `0 failed, 0 error(s) of 317 tests` (4 nuevos en `TestIntakeDateMirroredInRaa`).
- Migración 19.0.1.0.3 aplicada en `practica`: desalineados 26 → 0.
- Prueba manual de UI: OK del usuario (2026-12-22). Caso 6966-DEM: `date` 29/11, `intake_date` 17/12, `entry_date` 17/12.

## Estado / próximo paso

Cerrada. Pendiente fuera de la task: la sesión de migración aplica `-u me` (19.0.1.0.3) sobre `migracion`.

## Resultado

El registro RAA de cada expediente refleja su `intake_date` (alta, corrección y migración de los existentes).
