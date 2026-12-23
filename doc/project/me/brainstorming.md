# Brainstorming ME (Mesa de Entradas)

Documento vivo para ideas, dudas y posibles tareas del módulo `me`.

## Uso

- No es canónico.
- No reemplaza épicas, specs ni task cards.
- Sirve para capturar ideas sueltas y convertirlas después en tareas formales.
- Cuando algo se cierre, se mueve a épica/task y se deja acá solo como referencia.

## IDEA 1 - Búsqueda DEM por jurisdicción / procedencia (post-EPIC-004)

> **IMPLEMENTADO** (parte jurisdicción) → ver **EPIC-003/TASK-004** (Done, 2026-08-05):
> campo buscable + group-by por Jurisdicción en la lista (se descartó el searchpanel por
> cardinalidad). Queda como referencia. La parte "procedencia/source" no se pidió; se
> puede sumar igual si aparece.

### Resumen

Tras EPIC-004, en los expedientes **DEM** los campos `jurisdiction_dependence_id` y
`source_dependence_id` ya no se cargan en ME (los completa JUNCO al vincular; en la UI
quedan **ocultos si vacíos / readonly si cargados**). Queda la duda de si hay que poder
**buscar** expedientes por esos dos campos en ME aunque estén ocultos en la carga.

Técnicamente sería chico (S): son campos **stored**, igual que los filtros por poseedor
(`current_holder_id`) y por oficina de destino (`current_location_dependence_id`) que ya
se hicieron en EPIC-003. Lo bloqueante **no es técnico sino de negocio**: ¿esa búsqueda
vive en ME o en JUNCO (que ahora gestiona esos datos para DEM)?

### Puntos a explorar

- [x] ¿El uso real de "buscar por jurisdicción/procedencia" es frecuente en ME? →
      **Cerrado (2026-11-03):** ya no hace falta contestarla; la función existe (campo
      buscable + group-by).
- [x] Si se agrega, ¿confunde mostrar como filtro un campo que se ocultó en la carga? →
      **Resuelto (EPIC-003/TASK-004):** se muestra igual; para compras queda en el grupo
      _None_ hasta que JUNCO carga la jurisdicción.
- [x] ¿Alcanza con un campo buscable, o se quiere group-by / searchpanel? → **Resuelto
      (EPIC-003/TASK-004):** campo buscable + group-by; el searchpanel se descartó por
      cardinalidad.

### Preguntas abiertas

- [x] (a) ¿Alguien busca expedientes por jurisdicción/procedencia en ME? → **Cerrado
      (2026-11-03):** ídem; la búsqueda quedó implementada (EPIC-003/TASK-004).
- [x] (b) Si sí, ¿se agrega el buscable/filtro aunque el campo esté oculto en el form? →
      **Resuelto (EPIC-003/TASK-004):** sí, buscable y group-by aunque el campo no se
      cargue en el form.
- [x] (c) ¿O esa búsqueda se hace en JUNCO, que ahora gestiona esos datos para DEM? →
      **Resuelto (EPIC-003/TASK-004):** se resolvió en ME. Para compras el filtro sirve
      recién cuando JUNCO carga la jurisdicción; para Notas es dato de ME desde el
      ingreso.

### Relación con otras ideas / reglas

- EPIC-003 (filtros de la search view: poseedor + oficina de destino, ya entregados).
- EPIC-004 (cesión de carga DEM a JUNCO).
- Siguiente paso cuando se retome: `/product-spec` para cerrar (a)/(b)/(c) antes de
  task.

## IDEA 2 - Subtema de Licitación: 25 hijos que mezclan subtipo con etapas del proceso

> *Barrido 2026-12-22: se quitaron los números de línea de `odoo-junco` (el código se movió con el paso a 19.0); quedan solo los nombres.*

> **IMPLEMENTADO** (opción B1) → ver **EPIC-004/TASK-004** (Done, 2026-07-30).
> Licitación acotada a Privada/Pública del lado de ME (domain de vista, sin tocar
> `tmc_data`), coordinado y confirmado con junco. Se deja acá como referencia (el
> análisis de abajo es el registro original + corrección).

### Resumen

Al elegir el tema **Licitación**, el subtema (`secondary_topic_id`, "Specification")
ofrece **25 opciones** cuando el usuario espera **solo `Privada` / `Pública`** (el
subtipo de licitación).

**No es un bug del código** (verificado 2026-07-24 en me2): el domain filtra bien a los
hijos del tema (`[('parent_id','=', main_topic_id)]`). El problema son los **datos**: el
nomenclador `tmc_data` le cuelga a `Licitación` 25 hijos directos que **mezclan dos
dimensiones**:

- **Subtipo** (lo esperado): `Privada`, `Pública` (2).
- **Subtemas de clasificación documental** (23): `Adjudicación`, `Apertura de Sobres`,
  `Desierta`, `Deja Sin Efecto`, `Desestima Oferta`, `Llamado`, `Impugnación`,
  `Prórroga Contrato/Llamado`, `Rescisión - Extinción`, `Multa - Sanción`,
  `Recepción de Obra…`, etc.

Además `Concurso de Precios` **no tiene hijos** → su subtema queda vacío (mismo tema que
la pregunta "¿ocultar subtema si el tema no tiene hijos?").

### ⚠️ Corrección importante (revisado en repos, 2026-07-30)

El encuadre original de arriba ("las 23 son eventos del proceso, territorio de JUNCO")
**es falso** — corregido tras revisar los repos con el usuario:

- Los 25 hijos son **temas de la taxonomía de Gestión Documental (GD)**, definidos en
  `tmc_data` (`tmc_document_topic_licitacion_*`). GD los usa para **clasificar
  DOCUMENTOS** (resoluciones, decretos, convenios, etc.) relacionados con una licitación
  (ej. una _Resolución de Adjudicación_ → tema `Licitación` / subtema `Adjudicación`).
  **No son eventos de JUNCO**: JUNCO tiene su propio modelo `junco.process_event`,
  aparte.
- El árbol `tmc.document_topic` es **general y grande** (62 raíces / 201 temas); ME solo
  usa 4 raíces (`_EXP_ROOT_TOPIC_XMLIDS`). `tmc.document` ofrece tema/subtema para todo
  tipo de documento, filtrado por dependencia (`document_topic_ids`).
- **El dato NO está mal** y **no se puede tocar en `tmc_data`** sin romper la
  clasificación documental de GD. Descarta el "reestructurar el árbol" del planteo
  original.
- Los 25 hijos **no tienen `dependence_ids`** → el filtro por dependencia de GD no ayuda
  (los vaciaría). Ese camino tampoco sirve.

**JUNCO consume el subtema (riesgo de correctitud, no solo UX):**
`junco.purchase_process` (`purchase_process.py`) lee `exp.secondary_topic_id`
y compara por XML ID contra `tmc_document_topic_licitacion_publica` / `_privada` para
derivar el subtipo del proceso. Si al cargar la Licitación el usuario elige una de las
**23 etapas** en vez de Privada/Pública, **la derivación de JUNCO no matchea** →
comportamiento por defecto/incorrecto. Es decir: mostrar 25 opciones **invita a un error
de carga que rompe el downstream**. Privada/Pública son un **contrato de facto** (JUNCO
ya las hardcodea por xmlid).

**Reencuadre:** no es un bug de dato, es un **desajuste de concepto en ME**. ME reusa el
subtema-de-documento de GD como "subtipo del expediente", y son cosas distintas: GD
quiere una clasificación rica (25); el expediente/JUNCO quieren un subtipo angosto
(Privada/Pública). La decisión de fondo: **¿qué debe ser `secondary_topic_id` en un
expediente de Licitación?**

- **(A) Aceptarlo:** el subtema ES el subtema documental de GD → 25 opciones "por
  diseño". **Contra:** deja abierto el error de carga que rompe la derivación de JUNCO
  (ver arriba). Riesgoso.
- **(B) Acotar el subtema del expediente al subtipo real (Privada/Pública) para
  Licitación.** Alinea la carga con lo que JUNCO consume. Dos caminos, ninguno rompe GD:
  - **(B1) ME referencia los dos xmlids** (`_licitacion_publica` / `_privada`) para el
    subtema de Licitación — **mismo patrón que JUNCO ya usa** (no inventa regla: reusa
    el contrato de facto). Todo en ME, sin tocar `tmc_data`. Pragmático. Ojo: acopla ME
    a esos xmlids (como junco).
  - **(B2) Discriminador aditivo en `tmc_data`** (flag "es subtipo" en Privada/Pública)
    → ME filtra por el flag, genérico. Más limpio y general, pero toca repo externo +
    coordinar.
- **(C) descartadas:** filtro por dependencia (vaciaría — los hijos no tienen
  `dependence_ids`); lista hardcodeada arbitraria (pero B1 no es arbitraria: son los
  xmlids del contrato con JUNCO).
- **Aparte:** ocultar el subtema cuando el tema no tiene hijos (Concurso de Precios →
  subtema vacío).

### Puntos a explorar

- [x] ¿Las 23 "etapas" son subtemas del expediente en Mesa de Entradas, o son eventos
      del proceso que gestiona JUNCO? Si es lo segundo, no deberían colgar de
      `Licitación` como subtema. → **Resuelto (EPIC-004/TASK-004):** no son eventos de
      JUNCO ni un dato mal modelado: son la taxonomía documental de GD (ver la
      corrección de arriba).
- [x] ¿El fix es de **datos** (reestructurar el árbol en `tmc_data`: subtipo vs etapas
      en nodos/niveles distintos) o hace falta un **discriminador** (flag "es subtipo"
      vs "es etapa") para que `me` filtre? → **Resuelto (EPIC-004/TASK-004):** de vista
      (domain en ME); no se tocó `tmc_data`.
- [x] Ocultar el subtema cuando el tema no tiene hijos (caso Concurso de Precios). →
      **Hecho (EPIC-004/TASK-004).**

### Preguntas abiertas

- [x] ¿Quién es dueño de la decisión del árbol de temas? El fix probablemente vive en
      `tmc_data` (repo externo, no se toca desde este flujo) — igual que el nomenclador
      del #033. → **Resuelto (EPIC-004/TASK-004):** se resolvió del lado de ME, sin
      tocar `tmc_data`.
- [x] ¿El subtema debería tener enforcement backend (`@api.constrains`) o seguir siendo
      solo ayuda de carga por `domain`? (mismo dilema que los temas raíz). → **Resuelto
      (EPIC-004/TASK-005):** sí para Licitación (validación en `create()`/`write()`, no
      `@api.constrains`); el acote de los 4 temas raíz sigue siendo solo de vista.

### Verificado en junco (revisión de código, 2026-07-30)

Investigación adversarial de 2 lentes sobre `odoo-junco` (consumo real + impacto del
recorte):

- **JUNCO lee el subtema en UN solo lugar de producción:**
  `_derive_process_type_from_exp` (`purchase_process.py`) —
  `publica→public_tender`, `privada→private_tender`, cualquier otra cosa
  (etapa/vacío)→`False`. **No escribe** el subtema en ningún lado (solo
  `_persist_dem_origin` escribe jurisdicción/origen). Ninguna vista de junco pone domain
  sobre el campo.
- **JUNCO ya exige Privada/Pública hoy:** el gate `_set_current_expediente_id`
  lanza `UserError` ("Correct the classification in ME first") si la
  derivación da `False`. → El recorte de ME (B1) **alinea con un requisito que ya
  existe** y vuelve ese error **inalcanzable** para expedientes nuevos. **Sin regresión,
  sin migrar dato** (los preexistentes con subtema "etapa" junco ya los tolera/rechaza
  igual). La elegibilidad del picker filtra por **tema principal, no por subtema** → no
  cambia.
- **⚠️ Guardrail (único riesgo, condicional):** junco depende de que las "etapas" sigan
  siendo **hijos de `tmc_document_topic_licitacion`**, pero vía **otro campo** —
  `junco.process_event.document_topic_id`, cuyo dropdown de "Actos" sale de
  `licitacion.child_ids` (`process_event.py`). Por eso el recorte **DEBE ser B1
  (domain de vista en ME)** y **NO tocar `tmc_data`**. Reestructurar el árbol rompería
  el dropdown de Actos y la derivación de estado/`call_document` de junco. (Refuerza
  descartar B2-reestructuración; un flag aditivo sería inocuo, pero B1 es más simple y
  ya alcanza).
- Gap menor (de junco, informativo): ningún test de junco cubre el fallback "licitación
  sin subtipo → False → UserError".

**Confirmado por junco (chat, 2026-07-30):** ambos puntos SÍ — Privada/Pública son los
únicos subtipos reconocidos, ningún flujo necesita otro, adelante con B1, sin regresión,
no requieren cambios. Cerraron el gap: agregaron
`test_licitacion_without_subtype_rejected` (`d3497c8`, suite junco 175/0) que blinda el
camino ORM/import que el recorte de vista no cubre. **→ B1 habilitado para implementar**
(domain de vista en ME, sin tocar `tmc_data`).

### Relación con otras ideas / reglas

- #033 (nomenclador mal modelado en `tmc_data`) — misma clase de problema.
- junco:EPIC-011 (temas raíz) y el `process_type` que JUNCO deriva del tema.
- `business_rules.md` → "Subtema acotado al tema" + Limitaciones conocidas (caso
  Licitación).
- Siguiente paso cuando se retome: `/product-spec` (define subtipo vs etapa antes de
  cualquier cambio de datos o código).

## IDEA 3 - Botón "Save" textual visible solo cuando el form está dirty (portable de junco)

> **IMPLEMENTADO** en `me` → ver **EPIC-006/TASK-001** (Done, 2026-07-27). Se deja acá
> solo como referencia (convención: idea cerrada → épica/task). Lo de abajo es el
> registro original.

Viene de **junco:EPIC-008/TASK-004** (commit `f4f7aae`, repo `odoo-junco`). Patrón
**100% cosmético/UX, portable**.

### Resumen

En Odoo 19 el guardado del form es la nube/check del breadcrumb, que a algunos
operativos les cuesta encontrar. La idea es un botón **"Save" explícito en el
`<header>`** que aparece **solo cuando el registro está "dirty"** (modificado sin
persistir) y desaparece al guardar. **Cero JS**: es un botón nativo `special="save"` +
una regla **SCSS** que lo muestra/oculta según la clase `o_form_dirty` que el renderer
de Odoo ya pone. Es el **mismo guardado nativo**, solo hecho visible; convive con la
nube del breadcrumb (redundancia a favor del usuario).

### Qué haría falta en `me` (si se adopta) — 3 piezas

1. **Botón** en el `<header>` del form (antes del statusbar):
   `<button string="Save" special="save" class="btn-outline-primary o_me_form_save_button" data-hotkey="s"/>`
   (clase renombrada `o_me_form_save_button` para no depender de assets de junco).
2. **SCSS nuevo** (`me/static/src/scss/…`): oculto por defecto (`display:none`), visible
   con `.o_form_view:has(.o_form_renderer.o_form_dirty) … { display:inline-flex }`,
   estilo outline (fondo blanco en reposo, como el botón "New").
3. **Registrar el SCSS** en `__manifest__.py` →
   `"assets": {"web.assets_backend": [...]}`.

### Grounding en `me` (verificado 2026-07-24)

- ✅ **`me` NO usa `boolean_toggle`** en sus forms → la trampa que avisaron (los toggles
  autoguardan en Odoo 19 y rompen el "dirty + Save") **no aplica hoy**. Si se agrega un
  toggle a esos forms, pasarle `options="{'autosave': false}"`.
- ✅ **(al implementar)** `me` **ahora sí** tiene `me/static/src/scss/` + sección
  `assets` en el manifest — fue su **primer asset de frontend**. El grounding original
  decía "no tiene assets": cierto al 2026-07-24, ya no tras EPIC-006/TASK-001.

### Puntos a explorar

- [x] ¿En qué form(s)? Criterio de junco: SÍ en forms de carga/edición operativa donde
      se tipean varios campos antes de guardar; **arrancar por el form principal de
      `document_exp`** y ver con el usuario si suma antes de esparcirlo. NO en wizards,
      solo-lectura, o forms con toggles de acción inmediata. → **Resuelto
      (EPIC-006/TASK-001):** solo el form de `document_exp`.
- [x] ¿Conviene un asset backend global o acotarlo? (define la superficie del SCSS). →
      **Resuelto (EPIC-006/TASK-001):** acotado: todas las reglas del SCSS cuelgan de
      `.o_me_form_save_button`.

### Preguntas abiertas

- [x] ¿Lo adopta `me`? **Sí** — EPIC-006/TASK-001, solo `document_exp` por ahora.
- [x] ¿Esparcir a otros forms (movimiento, raa)? Diferido; se evalúa caso por caso
      (nueva task en EPIC-006). → **Cerrado (2026-11-03):** no se pidió; si aparece la
      necesidad, va en una task nueva de EPIC-006.

### Relación con otras ideas / reglas

- Fuente: `junco:EPIC-008/TASK-004` (`odoo-junco`, commit `f4f7aae`; suite junco
  100/100 + UI OK en me2 al commit). **No se toca junco desde acá**; esto es solo para
  replicar en `me` si se ve útil.
- Riesgo bajo: sin modelo, sin ACL, sin JS. Regla Odoo 19 de `me`: `<list>` no `<tree>`,
  sin `attrs`.
- Estado: **cerrada** (EPIC-006/TASK-001, Done). Para esparcir a otros forms, abrir
  nueva task en EPIC-006.

## IDEA 4 - 1er movimiento de una Nota: origen = jurisdicción (no "Departamento Ejecutivo")

> **IMPLEMENTADO** → ver **EPIC-004/TASK-003** (Done, 2026-07-30). Se deja acá como
> referencia (convención: idea cerrada → épica/task). El análisis de abajo es el
> registro original.

### Resumen

Hoy el **1er movimiento automático** de un DEM usa `dependence_id` (DEM / "Departamento
Ejecutivo") como origen → `DEM → TMC`. Fue **decisión de EPIC-004** (opción A): usar
`dependence_id` y **no** la jurisdicción, para que el movimiento exista **aunque la
jurisdicción esté vacía** (caso compras, donde JUNCO la completa después).

Para **Notas** ese bloqueo **no aplica**: la jurisdicción es **obligatoria y siempre
está** al ingreso (EPIC-004/TASK-002). Entonces el 1er movimiento podría reflejar la
**secretaría real** que originó el expediente: `jurisdicción → TMC` en vez del genérico
`DEM → TMC`.

### Viabilidad (verificada en código, 2026-07-29)

- ✅ **Ningún constraint del movimiento** restringe el origen (solo valida fecha no
  futura, fecha ≥ ingreso, y legajo). Una jurisdicción es un origen válido.
- ✅ **Nada computa sobre `origin.is_internal`**: `has_reentry` /
  `is_currently_internal` miran el **destino**. Cambiar el origen del 1er movimiento
  **no** afecta el rastreo interno.
- El cambio sería acotado en `create()` (bloque de movimientos automáticos): para Notas
  con jurisdicción, usar `jurisdiction_dependence_id` como origen del 1er movimiento.

### Puntos a explorar

- [x] **¿Jurisdicción o repartición?** `source_dependence_id` (la repartición) es **más
      específica** que la jurisdicción. ¿El origen del movimiento debería ser la
      repartición cuando existe, y la jurisdicción si no? (el usuario pidió
      "jurisdicción"). → **Resuelto (EPIC-004/TASK-003):** la jurisdicción.
- [x] **Consistencia con compras:** las compras seguirían con `DEM → TMC` (jurisdicción
      vacía al ingreso). ¿Está bien que Notas y compras difieran en el 1er origen?
      (parece sí: Notas tienen el dato, compras no). → **Resuelto (EPIC-004/TASK-003):**
      las compras siguen con `dependence_id`. _(Actualizado 2026-11-03: las compras DEM
      con tema Licitación / Concurso / Contratación Directa ya no salen de
      `dependence_id` sino de Compras y Suministros — EPIC-007/TASK-012.)_
- [x] **`is_internal` de las jurisdicciones** está inconsistente en el dato (en me2: 3
      con `true`, 31 con `NULL`) — no bloquea (nada computa sobre origin.is_internal),
      pero conviene entender qué significa antes de mostrarla como origen. → **Cerrado
      (2026-11-03):** descartado; nada en `me` calcula sobre el `is_internal` del origen
      (solo el del destino), así que la inconsistencia no afecta.
- [x] Defensivo: si una Nota no tuviera jurisdicción (no debería, es obligatoria), caer
      a `dependence_id`. → **Hecho (EPIC-004/TASK-003):** si falta la jurisdicción, cae
      a `dependence_id`.

### Preguntas abiertas

- [x] ¿El origen del 1er movimiento de una Nota debe ser la **jurisdicción** o la
      **repartición** (source)? Decisión de negocio/usuario. → **Resuelto
      (EPIC-004/TASK-003):** la jurisdicción.
- [x] ¿Solo Notas, o esto también aplicaría a compras el día que JUNCO complete la
      jurisdicción? → **Resuelto (EPIC-004/TASK-003):** solo Notas; las compras no
      cambian (el origen es un snapshot al crear).

### Relación con otras ideas / reglas

- Habilitado por **EPIC-004/TASK-002** (Notas cargan jurisdicción obligatoria al
  ingreso).
- Toca la regla "Movimientos iniciales automáticos" de `business_rules.md` (workflow) →
  cambio de regla de negocio, requiere AC antes de implementar. Modo estimado: **S**.
- Siguiente paso si se retoma: cerrar jurisdicción-vs-repartición y `/new-task` en
  EPIC-004.

### Cómo funciona HOY (verificado en dato real, 2026-07-29)

El origen del 1er movimiento es un **snapshot al crear**; **no** sigue cambios
posteriores de la jurisdicción. Corte temporal limpio en me2:

- **Antes de EPIC-004** (creados 2026-06-10/11, 12 exps): origen = **jurisdicción** de
  ese momento (todos "SECRETARÍA DE HACIENDA Y ECONOMÍA", el valor de entonces).
- **Desde EPIC-004** (2026-06-17+, 25 exps): origen = **`dependence_id`** ("DEPARTAMENTO
  EJECUTIVO"), fijo.

**El caso que reportó el usuario (EXP-039310):** licitación pre-EPIC-004; su movimiento
congeló origen="Hacienda", y **JUNCO después le cambió la jurisdicción a
"Planeamiento"** vía `_set_origin_from_junco` — que actualiza
`jurisdiction_dependence_id` pero **no toca el movimiento ya creado**. Por eso
jurisdicción≠origen-del-movimiento. Es **dato legacy**, no un bug del código actual, y
**JUNCO no escribe movimientos de ME** (verificado por grep).

**Implicación para esta idea (buena):** poner origen = jurisdicción para **Notas** es
seguro justo porque el desfase que se ve arriba es un fenómeno de **compras+JUNCO**
(jurisdicción seteada DESPUÉS del alta). En Notas la jurisdicción se carga **al
ingreso**, es obligatoria y **JUNCO nunca las toca** → el snapshot queda siempre
consistente con la jurisdicción. La idea es, en esencia, **recuperar el
origen=jurisdicción de pre-EPIC-004, pero solo para Notas** (donde es estable). Compras
siguen con "Departamento Ejecutivo".

## IDEA 5 - Indicar "En Legajo Nº XXXX" cuando el expediente está adjunto a un legajo

> *Barrido 2026-12-22: el análisis de abajo habla de `legajo_number` / `current_legajo_number`; en 19.0 son `legajo_id` (un `tmc.document` de tipo LEG) y `current_legajo_id`.*

> **IMPLEMENTADO** → ver **EPIC-006/TASK-002** (Done, 2026-08-05). Label en el form
> (estado actual, del último movimiento) + filtro "Adjuntos a Legajo" en la lista. Se
> deja acá como referencia.

### Resumen

Cuando un expediente tiene un pase a **Legajo** (`Adjunto a Legajo`, abbr `LEG`), el
número de legajo (`me.document_movement.legajo_number`) hoy **solo se ve** habilitando
una columna opcional de la lista de movimientos. El usuario quiere una **indicación
visible** — un label/badge tipo "En Legajo Nº XXXX" — sin tener que habilitar nada.

### Enfoque propuesto (reusa patrón existente)

Un computed sobre el expediente calcado de `current_location_dependence_id` /
`current_holder_id` (que ya derivan del **último movimiento**): `current_legajo_number`
= el `legajo_number` del último movimiento **si su destino es LEG**. Mostrarlo como
label/ribbon en el form (`invisible` cuando no está en legajo) y, opcional, como columna
visible en la lista.

### Preguntas abiertas (dominio — no asumir)

- [x] **¿Estado actual o histórico?** ¿"En legajo" = el **último** movimiento va a LEG
      (estado actual, como `current_location`), o **alguna vez** pasó a LEG aunque
      después se haya movido? → **Resuelto (EPIC-006/TASK-002, decisión del usuario):**
      estado actual (último movimiento).
- [x] **¿Legajo es terminal o puede volver?** ¿Un expediente adjuntado a un legajo se
      queda ahí, o puede tener un pase posterior a otro lado? (define si "actual" e
      "histórico" divergen). → **Cubierto (EPIC-006/TASK-002):** al mostrar el estado
      actual, si el expediente se mueve después de Legajo el label deja de aparecer.
- [x] **¿Puede haber varios legajos?** ¿Varios pases a LEG con distinto número?
      (mostraríamos el último). → **Resuelto (EPIC-006/TASK-002):** se muestra el del
      último pase.
- [x] **¿Dónde mostrarlo?** Label bajo el nombre del expediente / ribbon en la esquina /
      columna visible en la lista / varias. → **Resuelto (EPIC-006/TASK-002, decisión
      del usuario):** label bajo el nombre en el form; sin columna en la lista.

### Relación con otras ideas / reglas

- Reusa el patrón "último movimiento" (`_compute_current_location_dependence_id` y
  afines).
- `legajo_number` vive en el movimiento (#026); el fix `[FIX] no perder legajo_number`
  (1547b8a) es el que dejó que se cargue bien.
- Modo estimado: **S** (computed + label en vista + tests). Toca campo
  persistente/computed → AC antes de código.

## IDEA 6 - Revisión de comentarios de código de `me` vs. la convención

> Registrada 2026-09-15. Convención definida por el usuario, **cross-repo con
> `odoo-junco`** (allá: commit `e9e2a4c`). La regla vive en
> `doc/framework/odoo_development_rules.md` → General Principles.

### Resumen

La convención ("comentar solo lógica no obvia o una decisión deliberada: el porqué, no
el qué") aplica **de acá en adelante**. El código existente de `me` tiene comentarios
que no la cumplen.

### Pendiente

- [ ] Revisión de comentarios de código de `me` vs. la convención (algún momento).
      Barrido de los comentarios existentes para sacar etiquetas / meta-notas /
      comentarios que repiten el "qué", y conservar solo los "por qué no obvio" +
      punteros a BR. No urgente (higiene, sin valor de usuario). Cross-repo con junco.

## IDEA 7 - Fechas "hoy" en UTC vs. hora local (hallazgos laterales, 2026-09-15)

> Surgieron en la revisión adversarial del margen de 60 s de `_check_date_not_future`.
> **No se tocaron** (fuera de alcance); verificados leyendo el código. El proceso Odoo
> corre en UTC.

> **2026-11-27:** los dos primeros ítems de `me` pasaron a **EPIC-007/TASK-015**. En horario
> laboral (7:00-14:00 locales) no se disparan.
> **2026-12-23:** el dev de `tmc` ya lo corrigió en `tmc` con `context_today` y pidió lo mismo en `me`; el
> usuario dio el OK y la TASK-015 está Done.

### Pendiente

- [x] **`intake_date` no futura se chequea contra la fecha UTC** → **Resuelto (TASK-015, `7e7f8e0`):** usa `context_today`.
      Texto original: (`document_exp.py:481`,
      `fields.Date.today()`; ya no hay en `me` un chequeo de la fecha del documento con
      `context_today`: el de `tmc`, `document.py:130`, también usa `today()`). Entre las 21:00 y las 24:00 (Argentina,
      UTC-3) la fecha UTC ya es "mañana" → se puede cargar un ingreso con la fecha de
      **mañana** y pasa. Candidato: usar `context_today`. Toca una validación → AC antes
      de código.
- [x] **`raa.entry.period` se calcula al levantar el servidor** (de `raa`).
  → **Corregido en el código (verificado 2026-12-22):** `raa/wizards/entry.py` ya usa
  `default=lambda self: str(fields.Date.context_today(self).year)`. El test lo agregó el dev
  de `raa` (`test_default_period_is_the_local_year`, `7ee0917`); EPIC-007/TASK-004 Done (2026-12-23).
- [x] **`_check_date_not_before_intake` compara la fecha UTC del pase con
      `intake_date`** (que es una fecha local). UTC va 3 horas adelante de Argentina: un
      pase cargado entre las 21:00 y las 24:00 del día anterior al ingreso ya tiene
      fecha UTC igual al ingreso y se acepta. Sale de leer el código; no se reprodujo en
      vivo. Candidato: convertir la fecha del pase a la del usuario antes de comparar.
      **Resuelto (TASK-015, `7e7f8e0`).**

## IDEA 8 - Regla de poseedor: ¿también al crear un movimiento directo?

> Registrada 2026-10-02 (hallazgo de la auditoría de doc, verificado en `me_test`).
> **Resuelta 2026-10-26: opción (a)**, implementada en EPIC-007/TASK-006.

### Resumen

La regla "solo el poseedor registra un pase nuevo" (#027) se hace cumplir únicamente
cuando el pase se agrega desde el formulario del expediente (`me.document_exp.write()`,
rama `is_only_create_cmds`). `me.document_movement` no tiene `create()` propio y
`me.group_user` tiene `create=1`: un `create()` directo (ORM/RPC) de un no-poseedor se
acepta. No hay menú ni acción propia de movimientos, así que hoy no es alcanzable desde
la UI. Detalle y evidencia en `security.md` (Reglas de poseedor).

### Opciones

- **(a) Hacerla cumplir también en `me.document_movement.create()`**: mismo chequeo de
  poseedor, eximiendo a los managers y a los movimientos automáticos del alta
  (`me_create_in_progress`). Toca seguridad → escala a L: criterios de aceptación antes
  de código, y revisar el test `TestFojasLock.test_operator_can_create_new_movement`,
  que hoy afirma lo contrario.
- **(b) Dejarlo como está**, documentado: la frontera real es la UI y el ACL de
  `create`.

### Pendiente

- [x] Decidido (a). Implementada en `EPIC-007/TASK-006`; el test que afirmaba lo
      contrario se reemplazó por `test_operator_holder_can_create_new_movement`.

## IDEA 9 - Poseedor no clickeable en la grilla de movimientos

> Registrada 2026-10-26 (pedido del usuario). **Resuelta 2026-10-26**, implementada en
> EPIC-007/TASK-008.

En la solapa Movements del expediente, la columna del poseedor (`user_id`) es un
Many2one y se puede abrir como link al usuario. La idea es que no sea clickeable
(`options="{'no_open': True}"`, como ya tienen los campos de dependencia de la misma
grilla). Es solo de vista (S).

### Pendiente

- [x] Aplicada a la lista y al popup de movimiento del formulario del expediente. Las
      vistas propias de `me.document_movement` (`movement_views.xml`) no se tocaron: no
      tienen menú ni acción.

## IDEA 10 - Textos de UI cuyo original está en español (hallazgo, 2026-10-26)

> Registrada 2026-10-26 en la revisión de traducciones (EPIC-007/TASK-007). **Sin
> decidir ni implementar.**

### Resumen

La convención es que todo string de UI va en **inglés** en el código y se traduce a
es_AR por `.po`. Estos quedaron con el original en español: en es_AR se ven bien, pero
en una instancia en inglés se verían en español.

### Pendiente

- [ ] **`me`:** `string="Nota"` del campo `is_nota` (`document_exp.py:155`) y
      `string="Origen"` del panel de búsqueda (`document_exp_views.xml:221`). Pasar el
      original a inglés (`Note`, `Origin`) y ajustar el `.po`; revisar tests que busquen
      esas cadenas. *(Barrido 2026-12-22: el tercer texto, `Mesa de Entrada` en
      `me_groups.xml`, ya no está; la categoría se llama `ME`.)*
- [ ] **`raa`** (derivar al dev de `raa`): `string="Dependencia"` y `string="Período"`
      en `registry_aa_views.xml`. *(Barrido 2026-12-22: `"Buscar por Numeración Máxima"`
      sigue con original en español en `search_missing_views.xml`, pero ya tiene entrada
      en el `.po` de `raa`.)*

## IDEA 11 - Aviso al elegir un poseedor sin permiso ME / User (mejora posible, 2026-10-26)

> Registrada 2026-10-26. Descartada la validación dura (decisión del usuario,
> EPIC-007/TASK-009); queda como mejora opcional. **Sin decidir ni implementar.**

### Resumen

El poseedor de un pase se elige entre todos los usuarios, sin filtro. Si se elige a
alguien sin ME / User, el expediente queda a su nombre y solo un manager puede moverlo.
Hoy nada avisa en el momento de elegir.

### Pendiente

- [ ] ¿Un aviso **no bloqueante** al elegir un poseedor sin permiso de escritura en ME
      (por ejemplo un `warning` en el onchange de `user_id`)? Es solo de vista/onchange,
      sin ACL ni validación backend.

## IDEA 12 - Nodo `tmc_dependence_tmc_sub` sin marcar como interno (2026-10-30)

> Registrada 2026-10-30 al revisar el nomenclador (EPIC-007/TASK-010). **RESUELTA 2026-12-23** → **EPIC-007/TASK-018**
> (Done): el nodo no se marca interno, simplemente no se ofrece ni se acepta como destino.

### Análisis y resolución (2026-12-23)

- `tmc_dependence_tmc_sub` es el nodo 1.13.01 del clasificador institucional municipal: el subnivel `.01` que repite
  la jurisdicción (mismo patrón que 1.05.01, 1.08.01, etc.), no una oficina del Tribunal. Las oficinas reales
  (1.13.02 a 1.13.14) son agregados propios del Tribunal, fuera del clasificador oficial.
- Uso real: 0 pases y 0 documentos en `migracion` y `practica`; la conciliación 2026 le cuenta 0 documentos.
- Riesgo: elegido por error como destino dejaba el expediente "Fuera del Tribunal", sin poseedor, y el pase siguiente
  contaba como reingreso.
- Decisión del usuario: no se hacen pases "al Tribunal" como unidad; **opción B** (no ofrecerlo ni aceptarlo como
  destino), sin marcarlo interno y sin migración.

## IDEA 13 - Licitación: el 1er pase sale de Compras y Suministros (pedido del usuario, 2026-11-03)

> Registrada 2026-11-03. **IMPLEMENTADO** → ver **EPIC-007/TASK-012** (Done, 2026-11-03,
> commit `fdb32ab`). Se deja acá como referencia (el análisis de abajo es el registro de
> las decisiones).

### Resumen

Pedido: si el expediente es una **Licitación**, el primer movimiento debería tener como
origen **Dir. Gral. de Compras y Suministros** del nomenclador, porque todo lo que es
compras viene directo de ahí, más allá de la jurisdicción que lo solicite.

Hoy el 1er pase automático (EPIC-004) sale de la dependencia de origen del expediente
(`dependence_id`, en una compra DEM), o de la jurisdicción en una Nota. La dependencia
existe como `tmc_data.tmc_dependence_comp`.

### Preguntas abiertas (dominio — no asumir)

- [x] ¿Solo **Licitación**, o también Concurso de Precios y Contratación Directa ("todo
      lo que es compras")? → **Resuelto (usuario, 2026-11-03):** los **3 tipos**
      (Licitación, Concurso de Precios y Contratación Directa).
- [x] ¿Se aplica al pase automático DEM → TMC del alta? ¿Reemplaza el origen DEM? →
      **Resuelto (usuario, 2026-11-03):** reemplaza al DEM como origen del 1er pase.
- [x] ¿Qué dice el circuito real (PRO-11, Decreto 438)? Revisado: el 438 ubica la
      apertura de la pública en el Despacho de la Secretaría solicitante (Anexo V.3) y
      solo la privada central en Compras y Suministros (Anexo II), pero eso habla del
      lugar de apertura, no de quién remite al TMC. → **Resuelto (usuario,
      2026-11-03):** en la práctica **todas** vienen desde Compras y Suministros, más
      allá de lo que dice el 438.
- [x] ¿Y si la compra no viene del DEM (CM, TMC)? Hoy CM y TMC tienen su propio 1er
      pase. → **Resuelto (usuario, 2026-11-03):** aplica **solo al DEM**; CM y TMC
      quedan como están.
- [x] El tema se elige en la vista, pero no es obligatorio en el backend: si el alta no
      trae tema, el 1er pase sale de la dependencia de origen como hoy. ¿Está bien? ¿Y
      si el tema se carga o cambia después del alta? → **Resuelto (usuario,
      2026-11-03):** la regla se evalúa una sola vez, al ingreso, con el tema que haya
      en ese momento. Sin tema el pase sale como hoy; si el tema cambia después, el pase
      existente no se toca (corrección manual de Mesa de Entradas).
- [x] ¿Los expedientes ya cargados no cambian (el pase ya existe)? → **Resuelto
      (usuario, 2026-11-03):** la regla corre solo en el alta de expedientes nuevos; los
      pases ya existentes quedan con DEM como origen, sin migración.
- [x] Interacción con JUNCO: hoy cede jurisdicción y repartición (EPIC-004) y deriva el
      tipo de proceso del tema; el origen del 1er pase es un snapshot. Coordinar con
      `odoo-junco`. → **Resuelto (usuario, 2026-11-03):** JUNCO lee `exp.dependence_id`
      (no el origen del 1er pase) y `_set_origin_from_junco()` exige `dependence_id`
      DEM. La regla cambia **solo el origen del 1er pase**; `dependence_id` del
      expediente sigue siendo DEM. Confirmado por `demo-junco` (2026-11-03): ningún
      código, vista ni reporte de junco usa el origen del primer movimiento ni asume que
      sea DEM (solo un test arma movimientos a mano, y no se ve afectado).

## IDEA 14 - Historial de cambios de fojas del expediente (pedido del usuario, 2026-11-17)

> Registrada 2026-11-17. **Solo idea: el usuario no quiere implementarla por ahora.**

### Resumen

Cuando el Responsable corrija las fojas de ingreso (EPIC-007/TASK-014) no queda rastro
de quién cambió qué. La idea es un registro de cambios, tipo historial, en una pestaña
del formulario del expediente, como el _Process History_ de junco, visible solo para el
Responsable de ME (`me.group_manager`).

### Cómo se haría (lo más simple)

- Modelo propio de solo lectura, como `junco.process_log` (no `mail.thread`, no
  `auditlog`): expediente, fecha, usuario y un mensaje de texto libre (valor viejo →
  valor nuevo).
- Solo cambios de fojas; el mensaje de texto libre permite sumar otros después.
- Pestaña con `groups="me.group_manager"`; entradas inmutables (sin ACL de escritura).
- Se registra por backend (en el `write()` de `me.document_exp`), así que también queda
  si el cambio viene por ORM/API.

### Preguntas abiertas

- [ ] ¿Se implementa? (decisión pendiente del usuario; por ahora no)
- [ ] Si se hace: ¿solo fojas o todos los cambios del expediente? (hoy: solo fojas)

## IDEA 15 - No admitir el ingreso de un expediente con 0 fojas (2026-11-18)

> Registrada 2026-11-18. **Solo idea: el usuario prefiere dejarla así; quizás no sea un
> problema.**

### Resumen

Probando EPIC-007/TASK-013 en `practica` se pudo crear un expediente con `fojas` en 0:
el campo es obligatorio en la vista pero 0 cuenta como valor, y no hay validación de
mínimo en el backend. El usuario dijo que no debería poder cargarse con 0, y después
decidió dejarlo como idea.

### Alternativas vistas

- **Estricta:** `fojas` ≤ 0 falla siempre. Rompe los tests de `odoo-junco` (20 archivos,
  25 altas por ORM que omiten `fojas`, default 0) y las cargas por script / migración;
  exige coordinar con junco.
- **Solo lo enviado:** se rechaza `fojas` ≤ 0 únicamente cuando viene explícito (la
  pantalla siempre lo envía). Cubre el caso de la UI sin romper a junco; un alta por ORM
  que omite el campo queda en 0.
- Validar en `create()`/`write()` y no con `@api.constrains`, para que un expediente
  viejo con 0 siga editable.

### Preguntas abiertas

- [ ] ¿Se hace? (decisión pendiente del usuario)
- [ ] Si se hace: ¿estricta o solo lo enviado?

## IDEA 16 - Archivo y Adjunto a Legajo como estados y no como dependencias (pedido del usuario, 2026-12-15)

> Registrada 2026-12-15. **En diseño (2026-12-22)** → **EPIC-007/TASK-017** (Done, 2026-12-23).

### Resumen

Pensar que los movimientos **Archivo** (`ARCH`) y **Adjunto a Legajo** (`LEG`) sean **estados** del expediente y no
dependencias del clasificador (nomenclador): hoy se registran como pases cuyo destino es una `tmc.dependence`.

### Qué hay hoy (referencia, sin decidir nada)

- `LEG` y `ARCH` son dependencias internas del nomenclador (1.13.xx) elegibles como destino de un pase.
- Un pase a `LEG` exige `legajo_id` (un `tmc.document` de tipo LEG; `document_movement.py:141`), y solo ahí se
  puede cargar (`:232`); `current_legajo_id` (`document_exp.py:136`) y el filtro "Adjuntos a Legajo" salen del
  último pase (IDEA 5). *(Referencias actualizadas el 2026-12-21, rama `develop-19`: antes era `legajo_number`.)*
- Ni `ARCH` ni `LEG` generan reingreso (tests `test_movement_to_archivo...` / `..._to_leg_does_not_generate_reentry`).

### Análisis (2026-12-22)

- Hoy `ARCH` (1.13.13) y `LEG` (1.13.14) son dependencias internas de `tmc_data`: un pase a ellas lleva poseedor, el
  expediente figura "en" Archivo/Legajo como oficina actual, cuenta como "En el Tribunal" (filtro que también usa
  `junco`) y no genera reingreso. El pase a `LEG` exige `legajo_id` (documento tipo LEG).
- Datos: en `migracion` 2 expedientes con último pase a `ARCH` y 2 a `LEG`, sin pases posteriores; `practica`, ninguno.
- Sistema viejo: el Archivo **era un destino** ("Archivo TMC", 1.13.01.99); el legajo **no**: era una relación aparte
  (tabla `expalegajos`, 686 vínculos expediente → legajo, 2012-2017).

### Decisiones del usuario (2026-12-22)

- Ir por la opción **A**: se sigue usando el **pase**, y el pase **setea un estado** del expediente.
- **No usar el clasificador** (las dependencias `ARCH` / `LEG` del nomenclador) para Archivo ni Adjunto a Legajo.
- Se **desarchiva con un pase**.
- El expediente **vive físicamente en un legajo**, pero puede estar **relacionado con uno o varios legajos**.
- Archivado o adjunto: **sin poseedor**; queda en el Tribunal.
- **"En el Tribunal" incluye** los archivados y adjuntos.

### Diseño acordado (2026-12-22) → EPIC-007/TASK-017 (Draft)

- Cuatro estados: *En el Tribunal*, *Fuera del Tribunal*, *Archivado*, *Adjunto a Legajo* (el usuario descartó
  "En trámite").
- Pase con tipo (*Pase*, *Archivo*, *Adjunto a Legajo*); los dos últimos sin destino ni poseedor.
- Desarchivar/sacar del legajo: un pase cuyo origen es la última oficina; solo lo registra el Responsable.
- Archivar/adjuntar: el poseedor actual.
- Legajos relacionados: se reusa `related_document_ids` de `tmc` (solo los de tipo LEG).
- Detalle, criterios y propuestas pendientes de validar: en la card.

### Preguntas originales (2026-12-15), ya respondidas arriba

- [x] Qué significa "estado" y si se sigue registrando el pase → el pase sigue y setea el estado.
- [x] Pases históricos y nomenclador → se migran los pases; el nomenclador no se toca, solo se deja de ofrecer.
- [x] Impacto en ubicación, reingreso, poseedor y filtros → ver propuesta.
- [x] Impacto en `junco` → sigue con `is_currently_internal`, que conserva el significado.
- [x] Consultar la práctica → respondido por el usuario.

## IDEA 17 - ¿Usar `entry_date` en vez de `intake_date`? (pedido del usuario, 2026-12-21)

> Registrada 2026-12-21. **RESUELTA 2026-12-22** → **EPIC-007/TASK-016** (Done, commit `1ae6227`): se mantiene
> `intake_date` y el registro RAA del expediente copia esa fecha (camino A). Se deja acá como referencia.

### Resumen

Ver si conviene usar `entry_date` en lugar de `intake_date` como fecha de ingreso del expediente, y entender por qué
hoy no se usa.

### Qué hay hoy (punto de partida del análisis, sin conclusiones)

- `intake_date` (`me.document_exp`): fecha que carga el operador, obligatoria; "cuándo se recibió físicamente el
  expediente". Ordena la lista y alimenta las validaciones de fecha (no futura, no anterior al período ni al
  documento, y el pase no puede ser anterior).
- `entry_date` existe en otros dos lugares: `tmc.document.entry_date` (calculado, no almacenado, solo lectura:
  toma la de `raa.registry_aa` y, si no hay registro, la fecha de creación; `odoo-tmc` `document.py:436`) y
  `raa.registry_aa.entry_date` (default = hoy al crear, se puede cambiar en el wizard de RAA). Es la fecha de alta en
  el Registro de Actos Administrativos, no la de recepción: `raa` no recibe `intake_date` (decisión aceptada en
  `_legacy_backlog.md`).

### Análisis (2026-12-22)

**Por qué no se usa: fue una decisión de diseño explícita**, documentada en `_legacy_backlog.md` (sección
"Arquitectura de fechas", task que creó `intake_date`):

- "La fecha de ingreso físico es un atributo del circuito, no del documento. `tmc.document` no debe tener campo de
  ingreso físico." Cada circuito tiene la suya: ME → `intake_date` (recepción física en Mesa de Entradas); RAA →
  `entry_date` (alta en el Registro de Actos Administrativos); Gestión Documental → no aplica.
- Semánticas distintas: `date` = la del papel; `create_date` = alta técnica; `intake_date` = recepción física
  (editable, obligatoria, sin default, "el operador la carga conscientemente"). Ejemplo del backlog: llega el martes
  2/4, se carga el miércoles 3/4 → `intake_date` = 2/4, `create_date` = 3/4.
- En ese momento el `entry_date` de `tmc.document` estaba **comentado** y la decisión decía "no debe descomentarse:
  mezclaría circuitos distintos en el modelo base" (el `_compute_entry_date` era deuda técnica).

**Qué cambió desde entonces:** en `tmc` 19.0 `tmc.document.entry_date` está **activo** (calculado, no almacenado; toma
la fecha del registro RAA o, si no hay, la de creación) y se muestra en la lista de documentos de `tmc`
(`document_views.xml`). Lo reactivó el dev de `tmc` (commits `761c516`, `17d94d1`, `6a25c6f`). Ningún código de `me`
ni de `junco` lo lee.

**Por qué no sirve como reemplazo de `intake_date`:**

- No es la recepción física: en un expediente de ME vale "hoy" al crear (el registro RAA se crea en el `create()` de
  ME sin recibir `intake_date`, decisión aceptada en el backlog), es decir, es prácticamente `create_date`.
- No se puede cargar ni corregir desde ME (es calculado en `tmc` y depende de `raa`, que `me` no declara).
- `junco` usa `exp.intake_date` como fuente canónica ("hand-entered intake, the canonical source",
  `purchase_process.py`), y las validaciones de fecha y el orden de la lista de ME dependen de ella.

**Resolución (usuario, 2026-12-22):** el dev de `tmc` preguntó por qué no usar `entry_date` como fecha de ingreso, ya que
RAA hace lo mismo con los actos. Confirmó que en RAA `entry_date` es "cuándo ingresó al Tribunal". Se eligió el camino
**A (sincronizar)**: `intake_date` sigue siendo la fuente y el registro RAA del expediente copia esa fecha →
**EPIC-007/TASK-016** (Done, 2026-12-22). Unificar los campos en `tmc` (camino B) queda descartado por ahora. Hoy hay 26 de 39
registros desalineados en `practica` y 149 de 150 en `migracion`.

**Análisis previo (antes de esa respuesta):** no conviene reemplazar `intake_date` por `entry_date`; son
fechas distintas. Lo que sí podría revisarse es el **sentido inverso**: que el registro RAA de un expediente use
`intake_date` como `entry_date` (hoy usa "hoy"), pero eso es una decisión de `raa`/`tmc` y cambia una decisión
aceptada.

### Preguntas (resueltas)

- [x] ¿Por qué no se usó `entry_date` al diseñar `intake_date`? → Decisión de diseño documentada: fecha de
      ingreso por circuito (ver el análisis de arriba).
- [x] ¿Son la misma fecha en la práctica? → **No**: en `migracion` 149 de 150 registros estaban desalineados
      (el registro RAA tomaba el día de carga); ahora se sincronizan (TASK-016).
- [x] Si se unifican, ¿cuál manda y dónde vive? → **No se unifican**: manda `intake_date` (camino A). Unificar en
      `tmc` queda descartado por ahora.
- [x] Impacto en validaciones, orden de la lista, `junco` y datos → sin cambios en `junco` ni en las validaciones;
      la migración 19.0.1.0.3 alinea los datos existentes.

## IDEA 18 - Qué pasa con un expediente que vuelve a entrar (pedido del usuario, 2026-12-21)

> Registrada 2026-12-21. **CERRADA 2026-12-22 (decisión del usuario): el pase alcanza y es lo correcto.** No se
> agrega campo ni task. Se deja acá como referencia.

### Resumen

Qué pasa con un expediente que **ya existe y vuelve a ingresar** al Tribunal: ¿se carga la fecha nueva con el
movimiento?

### Qué hay hoy (punto de partida, sin conclusiones)

- El expediente tiene **una sola** `intake_date` (la del primer ingreso); no se crea otro expediente ni se pisa la
  fecha.
- Cada movimiento tiene su propia `date`. Un reingreso hoy es un pase a una dependencia interna después de uno a una
  externa (`has_reentry`, calculado desde `is_internal` del destino; lo carga un Responsable). La fecha del
  reingreso queda en la `date` de ese pase.
- Al cargar un expediente con los mismos datos, el alta solo muestra un aviso ("An expediente with this data already
  exists"); no lo bloquea ni lo vincula al existente.

### Análisis (2026-12-22)

- **No se puede dar de alta otra vez el mismo expediente:** `tmc.document` tiene `UNIQUE(name)` y el nombre es
  `EXP-<número>-<dependencia>/<período>`. El aviso del alta ("An expediente with this data already exists") es solo
  el adelanto; al guardar, la base lo rechaza ("Document already exists"). El reingreso, entonces, **solo puede
  registrarse como pase** en el expediente existente.
- **La fecha del reingreso es la `date` del pase de reingreso.** `intake_date` queda con el primer ingreso. Es
  coherente con su definición ("recepción física en Mesa de Entradas" del expediente).
- **Fue una decisión diferida, no un olvido:** el diseño de `has_reentry` (`_legacy_backlog.md`, decisión C) dice "No
  se modelan `reentry_count` ni `last_reentry_date` por ahora. El caso de uso actual es identificar y filtrar.
  Pueden agregarse en task futura."
- Hoy, para saber cuándo reingresó, hay que mirar los pases: el primero con destino interno después de uno externo.
  No hay campo ni columna con esa fecha.
- `junco` lee `intake_date` (fecha del primer ingreso), no la del reingreso.

**Conclusión del análisis (a confirmar por el usuario):** la respuesta a "¿se carga la fecha nueva con el
movimiento?" es **sí, en la `date` del pase**, y no hay forma de cargarlo como alta nueva. Si hace falta ver esa
fecha sin abrir los pases, la opción natural es la que el diseño dejó prevista: un campo calculado
`last_reentry_date` (fecha del último pase de reingreso), sin tocar `intake_date`. Sería una task chica (campo
calculado, columna o filtro opcional), modo L por campo nuevo.

### Resolución (usuario, 2026-12-22)

El modelo actual cubre el caso: el reingreso se registra como un pase en el expediente existente, con su propia `date`,
y `intake_date` conserva el primer ingreso. No se modela `last_reentry_date` (queda como estaba previsto en el diseño de
`has_reentry`: "pueden agregarse en task futura", si algún día hace falta).

### Preguntas (resueltas)

- [x] ¿La fecha del reingreso es la `date` del pase o debería haber una fecha propia? → Es la `date` del pase.
- [x] ¿Se carga como pase al expediente existente o como alta nueva con el mismo número? → Como pase: el alta nueva
      la rechaza la base (`UNIQUE(name)`).
- [x] ¿Qué rige para `intake_date` en un reingreso? → Se mantiene la original; `junco` sigue leyéndola.
- [x] Relación con la IDEA 17 y con los reingresos por oficina externa → sin cambios; la 17 se resolvió aparte.
- [x] Consulta al Decreto 438 y la práctica → el usuario confirmó que el pase es lo correcto.
