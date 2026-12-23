# EPIC-007 — Índice de tasks

Épica: `doc/epics/EPIC-007_mantenimiento_post_baseline.md`

> Las tasks `Done` son **retroactivas** (se redactaron después de los commits).

| Task     | Título                                                                 | Responsable | Modo | Estado | Notas                                                                                                               |
| -------- | ---------------------------------------------------------------------- | ----------- | ---- | ------ | ------------------------------------------------------------------------------------------------------------------- |
| TASK-001 | Gobernar por ACL la escritura de fecha de GD por SQL crudo             | Ale Gallo   | L    | Done   | `check_access('write')` + `sudo()` en `create()`; a pedido de junco (auditoría EPIC-015). Suite 255/0/0             |
| TASK-002 | Tolerar saltos de reloj en la fecha no futura de movimientos           | Ale Gallo   | S    | Done   | Margen de 60 s; arregla además un test viejo que fallaba de noche. Suite 258/0/0                                    |
| TASK-003 | Formato Odoo 19 de las traducciones `es_AR` de `me` y `raa`            | Ale Gallo   | S    | Done   | `#. module:` faltante (no cargaba es_AR) + `#. odoo-python` en 31 entradas + typo. Suite 258/0/0                    |
| TASK-004 | Período del wizard de RAA calculado al abrirlo                         | sin asignar | S    | Draft  | Código ya corregido (`9857b32`); falta solo el test, derivado al dev de `raa`                                                     |
| TASK-005 | Contratación Directa no ofrece subtemas                                | Ale Gallo   | S    | Done   | Decisión del usuario; solo el dominio del subtema. Suite 259/0/0; UI verificada                                     |
| TASK-006 | Regla de poseedor también al crear un movimiento directo               | Ale Gallo   | L    | Done   | Opción (a) de IDEA 8: `create()` de `me.document_movement`. Suite 265/0/0                                           |
| TASK-007 | Completar las traducciones `es_AR` de `me`                             | Ale Gallo   | S    | Done   | 50 entradas nuevas + prefijo `model_terms` corregido; UI verificada                                                 |
| TASK-008 | Poseedor no clickeable en la grilla de movimientos                     | Ale Gallo   | XS   | Done   | `no_open` en `user_id`; UI verificada                                                                               |
| TASK-009 | Documentar que ser poseedor no da permisos                             | Ale Gallo   | XS   | Done   | Solo doc; decisión del usuario, sin cambios de código                                                               |
| TASK-010 | Secretaría de Vocalía y Contadores Fiscales como dependencias internas | Ale Gallo   | L    | Done   | Reingreso falso por SEC/CF; datos + migración 19.0.1.0.1. Suite 268/0/0                                             |
| TASK-011 | Un pase a una oficina externa no lleva poseedor                        | Ale Gallo   | L    | Done   | Vista readonly + backend vacía `user_id`. Suite 273/0/0; UI verificada                                              |
| TASK-012 | El 1er pase de las compras DEM sale de Compras y Suministros           | Ale Gallo   | L    | Done   | IDEA 13. Suite 282/0/0; UI verificada. Junco confirmó que no se ve afectado                                         |
| TASK-013 | Fojas actuales del expediente                                          | Ale Gallo   | L    | Done   | `current_fojas` calculado, no almacenado. Suite 288/0/0; UI verificada                                              |
| TASK-014 | El Responsable corrige las fojas de ingreso                            | Ale Gallo   | L    | Done   | Suite 293/0/0; UI verificada. Cambia la regla de bloqueo + propaga a los pases automáticos; sin historial (IDEA 14) |
| TASK-015 | Validaciones de fecha de ingreso en hora local                         | sin asignar | L    | Draft  | IDEA 7: comparan contra UTC; prioridad baja; en pausa hasta el análisis del dev de `tmc`                            |
| TASK-016 | La fecha de ingreso del expediente se refleja en el registro RAA | Ale Gallo | L | Done | IDEA 17 (camino A). Suite 317/0/0; migración 19.0.1.0.3; UI verificada |
| TASK-017 | Archivo y Adjunto a Legajo como estados del expediente | sin asignar | L | Done | IDEA 16: tipo de pase + estado; sin usar ARCH/LEG del clasificador. Suite 334/0/0 (me) y 1165/0/0 (junco); migración 19.0.1.0.4 |
| TASK-018 | El nodo tmc_dependence_tmc_sub no se ofrece como destino de un pase | sesión ME | L | Done | IDEA 12, opción B; sin migración |
