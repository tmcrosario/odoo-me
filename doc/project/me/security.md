# Seguridad — módulo `me` (Mesa de Entradas)

Baseline verificado contra `me/security/*` y el código (EPIC-001/TASK-002, 2026-06-19);
**revalidado tras `junco:EPIC-015`** — permisos cross-sistema (`bfb1926` + `181d2e6`),
escalera estructural TASK-004 (`372fdd0`) y apertura del menú GD a lectores TASK-005
(externo, `odoo-tmc`) — **2026-07-23.**

**Insight central — la seguridad de `me` NO se lee del CSV.** Hay dos ejes distintos:

- **`write()`**: el ACL del CSV es deliberadamente **permisivo** (el operativo tiene
  `write`/`create`), pero la frontera real la imponen **guards imperativos en Python**,
  más estrictos que el CSV. Quien lea solo el CSV **sobrestima** lo que puede hacer un
  operativo.
- **`create()`**: **no tiene guard de grupo** — la frontera es el **ACL**, y como el
  `create()` corre **elevado** (`sudo()`, ver más abajo) ese ACL **debe chequearse
  explícitamente antes de elevar** (`self.check_access('create')`). Sin eso, la
  elevación lo saltea por completo.

> **Regla durable (aprendida en `junco:EPIC-015/TASK-003`):** _la elevación no exime del
> ACL del propio sistema_. Al elevar para escribir en otro sistema, hay que chequear
> primero el ACL del modelo propio contra el llamador real.

## Grupos (`me/security/me_groups.xml`)

Categoría `module_category_me` ("ME") + privilege `res_groups_privilege_me` (patrón Odoo
19).

**Postura (junco:EPIC-015, opción 1): ME edita ME y solo LEE GD (`tmc`).**

| Grupo (xmlid)        | Nombre    | Hereda (`implied_ids`)                                               | Cmd     | Notas                                                                                                                                 |
| -------------------- | --------- | -------------------------------------------------------------------- | ------- | ------------------------------------------------------------------------------------------------------------------------------------- |
| `me.group_user`      | User      | `base.group_user` + `tmc.group_read_only` + **`me.group_read_only`** | `(6,0)` | Edita ME; **solo lee GD**. Antes heredaba `tmc.group_user` (escribía GD). Implica `me.group_read_only` (cadena estructural, TASK-004) |
| `me.group_manager`   | Manager   | `me.group_user` + `tmc.group_manager`                                | `(4,)`  | Full-stack, sin cambios. `implied_by_ids = base.group_erp_manager`                                                                    |
| `me.group_read_only` | Read Only | `base.group_user` + `tmc.group_read_only`                            | `(6,0)` | **No es standalone.** Es la base de lectura de la que cuelga `junco.group_user`                                                       |

**Por qué `(6,0)` y no `(4,)`:** `(6,0)` **reemplaza** el set de herencias — es lo que
remueve `tmc.group_user` de `me.group_user` al correr `-u me`. `(4,)` es **aditivo**: en
un update dejaría el grant viejo pegado (Odoo no revoca grupos ya materializados).
`me.group_manager` sigue en `(4,)` porque **no se le quita nada** (es inocuo, no es un
defecto). `base.group_user` va explícito porque los grupos read-only no encadenan a él.

**La escalera es estructural (`junco:EPIC-015/TASK-004`, opción b — cadena real).** El
orden del dropdown lo fija `res_groups.py` con la clave `(rank, sequence, id)`, donde
`rank = |all_implied_ids ∩ grupos del privilegio|`. Como `group_user` implica
`group_read_only` y `group_manager` implica `group_user`, los ranks son **1 < 2 < 3** y
el orden (**Read Only < User < Manager**) **no depende del desempate por `id`**.

> **Por qué importa (defecto que esto cerró):** antes `User` y `Read Only` empataban en
> rank y en `sequence`, y desempataba el `id` → _Read Only_ quedaba arriba. El widget
> (`res_user_group_ids_field.js`) **trunca las opciones de menor nivel cuando una está
> implicada desde OTRO privilegio** (`options.slice(i)`), y `junco.group_user` implica
> `me.group_read_only` ⇒ «ME: User» **desaparecía** del dropdown de cualquier usuario
> con grupos de JUNCO. Lo detectó un humano mirando la ficha: **ninguna suite lo veía**.
> Ahora lo fija `TestMeSecurity.test_me_privilege_ladder_order` — **no reordenar los
> grupos ni sacar la cadena**.

> **NO es un defecto (consecuencia de BR-016):** en la ficha de un operativo de
> **JUNCO**, el dropdown de ME **no ofrece «No»** (sin acceso). Es correcto:
> `junco.group_user` hereda `me.group_read_only`, así que "sin acceso a ME" es imposible
> para ese usuario. El widget omite la opción "false" del truncado (`i > 0`) y el
> `slice` la borra. No reportarlo como bug.

### Acoplamiento cross-sistema (entrante y saliente)

- **Saliente (ME → GD):** el operativo **lee** GD; **no escribe**. Las únicas escrituras
  a GD son **elevadas y acotadas** (tabla de `sudo()`).
- **Entrante (JUNCO → ME):** `junco.group_user` cuelga de **`me.group_read_only`** con
  `(6,0)` (registro `group_user` en `odoo-junco/junco/security/junco_groups.xml`) y
  `junco.group_manager` de `me.group_manager`. ⇒ **`me.group_read_only` es contrato
  cross-repo**: cambiarlo impacta a JUNCO — coordinar.
- La **regla del stack** ("cada `*.group_user` edita SU sistema y hereda solo LECTURA
  del de abajo") es **BR-016, gobernada en `odoo-junco`**
  (`odoo-junco/doc/project/security.md`). Acá se documenta **el lado ME**, no la regla
  entera.

> **Menú GD para lectores (resuelto, `junco:EPIC-015/TASK-005`):** `tmc_menu` ahora
> incluye `tmc.group_read_only` en su gating (`odoo-tmc/tmc/views/tmc_menus.xml`) ⇒ un
> operativo de ME (que hereda `tmc.group_read_only`, BR-016) **ve la app GD** en modo
> lectura. El fix vive en `odoo-tmc` (repo que ME no gobierna); antes estaba diferido,
> se aplicó el 2026-07-20.

## ACL — `me/security/ir.model.access.csv` (matriz CRUD)

El CSV **existe** y cubre los 2 modelos propios × 3 grupos.

| Modelo                 | Grupo             | read | write | create | unlink |
| ---------------------- | ----------------- | :--: | :---: | :----: | :----: |
| `tmc.document_exp`     | `group_manager`   |  ✅  |  ✅   |   ✅   |   ✅   |
| `tmc.document_exp`     | `group_user`      |  ✅  |  ✅   |   ✅   |   ❌   |
| `tmc.document_exp`     | `group_read_only` |  ✅  |  ❌   |   ❌   |   ❌   |
| `me.document_movement` | `group_manager`   |  ✅  |  ✅   |   ✅   |   ✅   |
| `me.document_movement` | `group_user`      |  ✅  |  ✅   |   ✅   |   ❌   |
| `me.document_movement` | `group_read_only` |  ✅  |  ❌   |   ❌   |   ❌   |

`group_user` tiene `write`/`create` a nivel ORM pero **acotado por los guards de
abajo**. `unlink` solo para manager en ambos modelos.

`tmc` no da ACL sobre `tmc.document_exp`: estas líneas de `me` son todo el acceso al
modelo, y los grupos de GD no suman permisos.

## Record rules

**No hay `ir.rule` en `me`.** La seguridad a nivel de fila/operación NO se hace con
record rules: se hace con **guards imperativos en `write()`** (ver abajo). Es una
decisión de diseño a tener en cuenta al razonar la postura de seguridad.

**Tampoco hay regla de visibilidad por área (decisión, 2026-12-15):** todo usuario de ME
ve todos los expedientes. Es intencional: Mesa de Entradas busca y rastrea expedientes
de cualquier dependencia, y una regla por área rompería esa búsqueda cruzada. Lo que se
restringe es la escritura (guards de abajo), no la lectura. Si cambia el requisito, la
regla se agrega como `ir.rule` sobre `tmc.document_exp` y `me.document_movement`.

## Guards de backend (la frontera real)

### `tmc.document_exp.write()` — guard al inicio del método (`me/models/document_exp.py`)

Si el usuario **no** es `me.group_manager` y **no** hay contexto
`me_create_in_progress`:

- solo se permiten escrituras que sean **comandos de `document_movement_ids`**
  (alta/edición de movimientos, con sus propias reglas); cualquier otro campo →
  `AccessError` ("Existing expedientes can only be modified by an Intake Register
  manager.").
- **Canal EPIC-004 (`me_origin_from_junco`):** excepción restringida a exactamente
  `jurisdiction_dependence` / `source_dependence_id`, para que JUNCO complete el origen
  de un DEM vía `_set_origin_from_junco()` (valida DEM-only + clasificador vigente,
  eleva con `sudo()`). También **rechaza con `UserError` los expedientes con tema Nota**
  (defensa en profundidad: lo que impide llegar desde JUNCO es solo un domain de vista).
  No referencia grupos de `junco` (evita dependencia inversa); seguridad = validación
  interna + superficie mínima.

### `tmc.document_exp.create()` (`me/models/document_exp.py`)

**No tiene guard de grupo**: la frontera es el **ACL**, chequeado explícitamente
(`self.check_access('create')`) **antes** de elevar — ver la tabla de `sudo()` y la
regla durable del encabezado.

### `tmc.document_exp.unlink()` (`me/models/document_exp.py`)

Solo `me.group_manager` tiene `perm_unlink` sobre el expediente. El método borra primero
el registro `raa.registry_aa` y recién después el `tmc.document` padre, y lo hace **sin
`sudo()`**: el usuario necesita además permiso sobre `raa.registry_aa`. **Verificado
2026-10-02 en `me_test`:** un usuario que solo tiene `me.group_manager` recibe
`AccessError` ("You are not allowed to access 'Administrative Act Registry'") al borrar
un expediente; con `raa.group_manager` además, el borrado funciona. `me.group_manager`
implica `tmc.group_manager` pero **no** ningún grupo de RAA. Es la contracara de la
tabla de `sudo()`: el alta en RAA va elevada, el borrado no.

### `me.document_movement.write()` (`me/models/document_movement.py`)

Si el usuario **no** es manager (y no `me_create_in_progress`), al corregir un
movimiento:

- debe ser el **último movimiento manual** (`_is_last_manual_movement()`) — si no,
  `AccessError`;
- debe ser el **poseedor** (`record.user_id == env.user`) — si no, `AccessError`;
- solo campos en `_OPERATOR_EDITABLE_FIELDS = {fojas, user_id, legajo_number}` — si no,
  `AccessError`;
- `legajo_number` solo si el destino es `LEG` — si no, `AccessError`.

### Reglas de poseedor (resumen #027/#028/#029)

- Solo el poseedor (`user_id` del último movimiento) registra un pase nuevo **desde el
  formulario del expediente**: el alta por no-poseedor se rechaza con `AccessError`
  ("Only the current holder of the expediente can register a new movement.") en el guard
  de `tmc.document_exp.write()`, rama `is_only_create_cmds`. Managers sin restricción.
- La regla también se hace cumplir en **`me.document_movement.create()`**
  (EPIC-007/TASK-006, IDEA 8): un no-poseedor que crea un movimiento por ORM/RPC recibe
  el mismo `AccessError`. Se eximen los managers, los movimientos del alta
  (`me_create_in_progress`) y el primer movimiento de un expediente sin movimientos. Un
  no-manager registra **un solo pase por expediente por guardado** (`ValidationError`
  "Only one new movement per expediente can be registered at a time."): tras el primer
  pase la posesión cambia, así que un segundo pase del mismo guardado sería de alguien
  que ya no es poseedor y saldría con el origen equivocado. Antes, un `create()` directo
  de un no-poseedor se aceptaba y lo hacía poseedor sin pase.
- **Ser poseedor no da permisos** (decisión del usuario, 2026-10-26). El poseedor
  (`user_id` del pase) se elige entre todos los usuarios, sin filtro por grupo: el
  manager que carga el pase elige al usuario del área de destino. Pero registrar un pase
  exige además el permiso de escritura (`me.group_user`): un poseedor con solo
  `me.group_read_only` figura como poseedor y no puede registrar su pase (no ve "Add a
  line"; solo un manager puede moverlo). Por eso el usuario de cada área de destino debe
  tener **ME / User**: es una condición de alta de usuarios, no de código. No se eleva
  el permiso por ser poseedor.
- **Destino externo → sin poseedor** (EPIC-007/TASK-011). Un pase a una dependencia no
  interna (`is_internal=False`) nunca lleva poseedor: el formulario deja `user_id` de
  solo lectura y vacío, y `me.document_movement.create()` / `write()` lo vacían aunque
  se lo pase por ORM/RPC. Ningún no-manager puede registrar el pase siguiente: el
  reingreso lo carga un manager (el encargado de Mesa de Entradas). Los pases anteriores
  a esta regla conservan el `user_id` que tenían.
- Corrección del último movimiento manual restringida por poseedor + campos editables
  (#028).
- `fojas` de ingreso queda bloqueado post-creación para el operativo; el **Responsable**
  (`me.group_manager`) lo ve y lo corrige con el expediente guardado y el cambio se
  copia a los 2 pases automáticos (EPIC-007/TASK-014). Sigue vigente: el poseedor
  corrige la `fojas` de su último pase manual (#018).

### Borrado y campos compartidos con GD

- `tmc.document_exp.unlink()` exige además `me.group_manager`, sobre el ACL.
- Un `tmc.document` con expediente solo lo borra `me.group_manager`: el `ondelete` de la
  base borraría el expediente sin pasar por su ACL. Se implementa con `@api.ondelete`
  porque `auditlog` puede parchear `unlink()` antes de que cargue `me`.
- El tipo de un documento con expediente no puede dejar de ser EXP.
- `is_internal` y `default_responsible_id` de `tmc.dependence` los escribe solo
  `me.group_manager`. La lectura queda abierta: los pases la necesitan.
- El tema y la especificación se validan contra los permitidos antes del `write()` con
  `sudo()`.

## `sudo()` — elevaciones deliberadas (fronteras de privilegio)

| Lugar                                                                                                                                                | Por qué                                                                                                                                                                                                                                                                                                                                                                                                                                         |
| ---------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **`create()` → `super(... .sudo()).create()`** (`check_access('create')` antes del `super()`; des-elevación con `records.sudo(self.env.su)` después) | **junco:EPIC-015**: el operativo ya solo lee GD, pero el `_inherits` crea el `tmc.document` padre **dentro** de este `super()`. Se eleva para permitir el alta; se **des-eleva** de inmediato (`records.sudo(self.env.su)`) para que movimientos y demás corran con los permisos del usuario. **Precedido por `self.check_access('create')`**: la elevación saltearía el ACL de `tmc.document_exp` (`ir.model.access.check` corta por `env.su`) |
| `create()` → `raa.registry_aa.sudo().create()`                                                                                                       | el alta en RAA es un efecto interno del sistema; el operador no necesita permisos en `raa`                                                                                                                                                                                                                                                                                                                                                      |
| `_set_main_topic_id()` / `_set_secondary_topic_id()` / `write()` → `document_id.sudo().write()`                                                      | campos delegados van a `tmc.document`; el operativo hereda `tmc.group_read_only` (solo `read` sobre `tmc.document`), así que sin `sudo` no podría. El guard de ME es la frontera                                                                                                                                                                                                                                                                |
| `_set_origin_from_junco()` → `sudo().write()`                                                                                                        | da permiso ORM para escribir los 2 campos de origen; el canal `me_origin_from_junco` los acota en `write()`                                                                                                                                                                                                                                                                                                                                     |
| `create()` → `record.sudo()._update_document_date()`                                                                                                 | el seteo de fecha del padre es parte de la creación elevada (arriba); sin `sudo` el `check_access('write')` que ahora impone el método cortaría el alta del operativo (read-only sobre GD). El camino gobernado por ACL real es `write()` (manager-only, sin `sudo`)                                                                                                                                                                            |

Todas son `sudo()` **acotadas**: a una operación puntual (las 3 últimas) o a un tramo
con des-elevación inmediata + chequeo previo de ACL (el `create()`).

## Caminos negativos (cubiertos por tests — ver `tests_plan.md`)

- **Permisos cross-sistema (junco:EPIC-015)** → `TestMeSecurity`
  (`me/tests/test_security.py`): el operativo hereda `tmc.group_read_only` y **no**
  `tmc.group_user`; crea expedientes (el padre se crea con el `create` elevado); **lee**
  `tmc.document` pero no lo escribe ni lo crea.
- **ACL del expediente bajo elevación** →
  `TestMeSecurity.test_me_read_only_cannot_create_expediente`: un lector no puede crear
  expedientes, y el test **discrimina** que el `AccessError` venga del ACL de
  `tmc.document_exp` (no del de `me.document_movement`, que lo enmascaraba).
- **Escritura de fecha de GD por SQL crudo gobernada** →
  `TestMeSecurity.test_gd_read_only_cannot_update_document_date`: un lector de GD que
  llega a `_update_document_date` recibe `AccessError` (antes el SQL directo pasaba en
  silencio); el test **discrimina** que el corte venga de `tmc.document`.
- No-poseedor no puede registrar/corregir movimiento (por formulario ni por `create()`
  directo) → `TestMovementPoseedor027`, `TestMovementCorrection028`.
- Operador no puede escribir campos arbitrarios del expediente / movimiento → guards
  (arriba); EPIC-004 verifica que un `me.group_user` no puede escribir
  `jurisdiction_dependence` por write crudo pero sí vía el método controlado
  (`TestDocumentExp`, bloque EPIC-004).
- Bloqueo de `fojas` y matriz de permisos → `TestFojasLock` (#018).

## ACL de modelos externos que `me` usa

- **`tmc.document`** (vía `_inherits`): el operativo hereda **`tmc.group_read_only`** →
  `1,0,0,0` (entrada `access_tmc_document_read_only` de
  `odoo-tmc/tmc/security/ir.model.access.csv`): **solo lectura**. Toda escritura de ME
  sobre `tmc.document` (campos delegados y alta del padre) va por **`sudo()` acotado**.
  Solo `me.group_manager` alcanza `tmc.group_manager` (`1,1,1,1`) por herencia directa.
- Resto de `tmc.*` (`tmc.dependence` extendido, `tmc.document_type`,
  `tmc.dependence_order`): lectura cubierta por `tmc.group_read_only`.
- `raa.registry_aa`: el alta la hace `me` con `sudo()`; el operador no requiere ACL en
  `raa`.

> **Bypass gobernado (deuda cerrada, 2026-08-14):** `_update_document_date()`
> (`document_exp.py`) escribe `tmc.document` **por SQL directo** (a propósito: escapa la
> regla año==período de `tmc.document` para archivar un documento viejo en un expediente
> del período actual — **el SQL se mantiene**). El SQL esquiva ORM y ACL, así que la
> escritura de la fecha quedaba **no gobernada**. Cerrada re-imponiendo el ACL a mano
> **justo antes del `cr.execute`**: `self.document_id.check_access('write')` (mismo
> patrón que el `check_access('create')` del alta). El alta legítima corre este método
> bajo `sudo()` (el seteo de fecha es parte de la creación elevada del padre — ver tabla
> de `sudo()`), así que el operativo (read-only sobre GD) sigue pudiendo dar de alta; el
> camino **gobernado por ACL real es `write()`**, que solo alcanzan los managers (con
> `write` sobre `tmc.document`). Detectada por la auditoría de junco:EPIC-015; **no la
> causó** esa épica ni se rompía bajo la opción 1. Cubierta por
> `TestMeSecurity.test_gd_read_only_cannot_update_document_date`.
