from odoo import api, exceptions, fields, models

from .context_flags import CREATE_IN_PROGRESS, DOCUMENT_WRITE, ORIGIN_FROM_JUNCO


class DocumentExp(models.Model):
    _inherit = "tmc.document_exp"
    _description = "Expediente Registry"
    _order = "intake_date desc, id desc"

    allowed_jurisdiction_ids = fields.Many2many(
        "tmc.dependence",
        compute="_compute_allowed_jurisdictions",
        string="Allowed Jurisdictions",
    )

    external_key = fields.Char(help="Used by the municipality to identify expedientes")
    jurisdiction_dependence_id = fields.Many2one(
        "tmc.dependence",
        string="Jurisdiction",
        help=(
            "Jurisdiction dependence for this expediente. For DEM origin it is left "
            "empty at intake and written later by JUNCO via "
            "_set_origin_from_junco(). TMC/CM auto-assign it in create()."
        ),
    )
    source_dependence_id = fields.Many2one(
        "tmc.dependence",
        string="Source Dependence",
        help="Specific dependence within the jurisdiction that originated the expediente",
    )
    allowed_sub_dependence_ids = fields.Many2many(
        "tmc.dependence",
        compute="_compute_allowed_sub_dependences",
        string="Allowed Source Dependences",
    )
    fojas = fields.Integer(
        string="Page Count", default=0, help="Number of pages in the expediente"
    )

    _EXP_ROOT_TOPIC_XMLIDS = (
        "tmc_data.tmc_document_topic_licitacion",
        "tmc_data.tmc_document_topic_nota",
        "tmc_data.tmc_document_topic_contratacion_directa",
        "tmc_data.tmc_document_topic_concurso_precios",
    )

    _PURCHASE_TOPIC_XMLIDS = (
        "tmc_data.tmc_document_topic_licitacion",
        "tmc_data.tmc_document_topic_concurso_precios",
        "tmc_data.tmc_document_topic_contratacion_directa",
    )

    allowed_exp_topic_ids = fields.Many2many(
        comodel_name="tmc.document_topic",
        compute="_compute_allowed_exp_topic_ids",
        string="Allowed EXP Topics",
    )

    # relation= avoids a table name clash with allowed_exp_topic_ids
    allowed_secondary_topic_ids = fields.Many2many(
        comodel_name="tmc.document_topic",
        relation="me_exp_allowed_secondary_topic_rel",
        compute="_compute_allowed_secondary_topic_ids",
        string="Allowed Secondary Topics",
    )

    main_topic_id = fields.Many2one(
        comodel_name="tmc.document_topic",
        string="Subject",
        compute="_compute_main_topic_id",
        inverse="_inverse_main_topic_id",
        domain="[('parent_id', '=', False), ('id', 'in', allowed_exp_topic_ids)]",
    )
    secondary_topic_id = fields.Many2one(
        comodel_name="tmc.document_topic",
        string="Specification",
        compute="_compute_secondary_topic_id",
        inverse="_inverse_secondary_topic_id",
        domain="[('id', 'in', allowed_secondary_topic_ids)]",
    )

    # Do not redeclare number: it breaks _inherits and leaves name unset

    intake_date = fields.Date(
        required=True,
        index=True,
        help="Date when the expediente was physically received at the Intake Register",
    )

    is_valid = fields.Boolean(
        compute="_compute_is_valid",
        string="Valid Expediente",
        help="Indicates whether the expediente has all basic fields filled",
    )

    is_origin_complete = fields.Boolean(
        compute="_compute_is_origin_complete",
        string="Complete Origin",
    )

    dependence_abbreviation = fields.Char(
        compute="_compute_dependence_abbreviation",
        string="Origin Abbreviation",
    )

    computed_name = fields.Char(
        compute="_compute_name",
        string="Expediente Name",
        help="Expediente name computed in real time",
    )

    document_movement_ids = fields.One2many(
        "me.document_movement", "document_exp_id", string="Movements"
    )

    has_reentry = fields.Boolean(
        compute="_compute_has_reentry",
        store=True,
        help=(
            "True when the expediente has left the Tribunal at least once "
            "(movement to an external dependence) and then returned "
            "(subsequent movement to an internal dependence)."
        ),
    )

    is_currently_internal = fields.Boolean(
        string="Currently at Tribunal",
        compute="_compute_is_currently_internal",
        store=True,
        help=(
            "True when the last registered movement of the expediente has a "
            "destination that belongs to the Tribunal (is_internal=True), or is "
            "an archive / attach to legajo movement."
        ),
    )

    state = fields.Selection(
        [
            ("at_tribunal", "At the Tribunal"),
            ("outside", "Outside the Tribunal"),
            ("archived", "Archived"),
            ("in_legajo", "Attached to Legajo"),
        ],
        string="Status",
        compute="_compute_state",
        store=True,
        help="Status given by the last registered movement of the expediente.",
    )

    current_legajo_id = fields.Many2one(
        "tmc.document",
        string="Legajo",
        compute="_compute_current_legajo_id",
        help=(
            "Legajo of the last movement, when it is an 'Attach to Legajo' "
            "movement. Empty otherwise."
        ),
    )

    is_licitacion = fields.Boolean(
        string="Licitación",
        compute="_compute_is_licitacion",
        store=True,
        help="True when the expediente's main topic is Licitación.",
    )

    is_nota = fields.Boolean(
        string="Nota",
        compute="_compute_is_nota",
        store=True,
        help=(
            "True when the expediente's main topic is Nota. Notas never reach JUNCO "
            "(it only offers purchase topics), so for DEM origin ME loads the "
            "jurisdiction/source itself at intake instead of ceding them."
        ),
    )

    current_holder_id = fields.Many2one(
        comodel_name="res.users",
        string="Current Holder",
        compute="_compute_current_holder_id",
        store=True,
        help=(
            "The user designated as responsible in the last registered movement "
            "(movement with the highest id). False when no movements exist."
        ),
    )

    @api.depends("document_movement_ids.user_id")
    def _compute_current_holder_id(self):
        for record in self:
            last = record.document_movement_ids.sorted("id")[-1:]
            record.current_holder_id = last.user_id if last else False

    current_fojas = fields.Integer(
        string="Current Page Count",
        compute="_compute_current_fojas",
        help=(
            "Page count of the last registered movement (movement with the highest id). "
            "Falls back to the intake page count when no movements exist."
        ),
    )

    @api.depends("fojas", "document_movement_ids.fojas")
    def _compute_current_fojas(self):
        for record in self:
            last = record.document_movement_ids.sorted("id")[-1:]
            record.current_fojas = last.fojas if last else record.fojas

    current_location_dependence_id = fields.Many2one(
        comodel_name="tmc.dependence",
        string="Destination Office",
        compute="_compute_current_location_dependence_id",
        store=True,
        help=(
            "Current internal location office: destination dependence of the last "
            "registered movement, only when that destination is internal "
            "(is_internal=True). False when there are no movements or the expediente "
            "has left the Tribunal (last movement to a non-internal dependence)."
        ),
    )

    @api.depends(
        "document_movement_ids.destination_dependence_id",
        "document_movement_ids.destination_dependence_id.is_internal",
        "document_movement_ids.movement_type",
    )
    def _compute_current_location_dependence_id(self):
        for record in self:
            last = record.document_movement_ids.sorted("id")[-1:]
            dest = last.destination_dependence_id if last else False
            record.current_location_dependence_id = (
                dest if (dest and dest.is_internal) else False
            )

    @api.depends(
        "document_movement_ids.destination_dependence_id.is_internal",
        "document_movement_ids.movement_type",
    )
    def _compute_is_currently_internal(self):
        for record in self:
            last = record.document_movement_ids.sorted("id")[-1:]
            record.is_currently_internal = bool(
                last
                and (
                    last.movement_type != "transfer"
                    or last.destination_dependence_id.is_internal
                )
            )

    @api.depends(
        "document_movement_ids.destination_dependence_id.is_internal",
        "document_movement_ids.movement_type",
    )
    def _compute_state(self):
        for record in self:
            last = record.document_movement_ids.sorted("id")[-1:]
            if not last:
                record.state = False
            elif last.movement_type == "archive":
                record.state = "archived"
            elif last.movement_type == "legajo":
                record.state = "in_legajo"
            elif last.destination_dependence_id.is_internal:
                record.state = "at_tribunal"
            else:
                record.state = "outside"

    @api.depends(
        "document_movement_ids.movement_type",
        "document_movement_ids.legajo_id",
    )
    def _compute_current_legajo_id(self):
        for record in self:
            last = record.document_movement_ids.sorted("id")[-1:]
            record.current_legajo_id = (
                last.legajo_id if (last and last.movement_type == "legajo") else False
            )

    # Depends on the form proxy too, to react before saving
    @api.depends("main_topic_ids", "main_topic_id")
    def _compute_is_licitacion(self):
        licitacion = self.env.ref(
            "tmc_data.tmc_document_topic_licitacion", raise_if_not_found=False
        )
        for record in self:
            record.is_licitacion = bool(
                licitacion
                and (
                    licitacion in record.main_topic_ids
                    or record.main_topic_id == licitacion
                )
            )

    # Depends on the form proxy too, to react before saving
    @api.depends("main_topic_ids", "main_topic_id")
    def _compute_is_nota(self):
        nota = self.env.ref(
            "tmc_data.tmc_document_topic_nota", raise_if_not_found=False
        )
        for record in self:
            record.is_nota = bool(
                nota and (nota in record.main_topic_ids or record.main_topic_id == nota)
            )

    @api.depends(
        "document_movement_ids.destination_dependence_id.is_internal",
        "document_movement_ids.movement_type",
    )
    def _compute_has_reentry(self):
        for record in self:
            saw_exit = False
            reentry = False
            for movement in record.document_movement_ids.sorted("id"):
                # Archive and legajo movements keep the expediente in the Tribunal
                if movement.movement_type == "transfer":
                    dest = movement.destination_dependence_id
                    if not dest:
                        continue
                    is_internal = dest.is_internal
                else:
                    is_internal = True
                if not is_internal:
                    saw_exit = True
                elif saw_exit:
                    reentry = True
                    break
            record.has_reentry = reentry

    @api.depends()
    def _compute_allowed_exp_topic_ids(self):
        topics = self.env["tmc.document_topic"]
        for xmlid in self._EXP_ROOT_TOPIC_XMLIDS:
            topic = self.env.ref(xmlid, raise_if_not_found=False)
            if topic:
                topics |= topic
        for record in self:
            record.allowed_exp_topic_ids = topics

    # The form proxy reacts before main_topic_ids is written
    @api.depends("main_topic_id")
    def _compute_allowed_secondary_topic_ids(self):
        Topic = self.env["tmc.document_topic"]
        licitacion = self.env.ref(
            "tmc_data.tmc_document_topic_licitacion", raise_if_not_found=False
        )
        directa = self.env.ref(
            "tmc_data.tmc_document_topic_contratacion_directa", raise_if_not_found=False
        )
        subtipos = Topic.browse()
        if licitacion:
            for xmlid in (
                "tmc_data.tmc_document_topic_licitacion_publica",
                "tmc_data.tmc_document_topic_licitacion_privada",
            ):
                t = self.env.ref(xmlid, raise_if_not_found=False)
                if t:
                    subtipos |= t
        for record in self:
            main = record.main_topic_id
            if licitacion and main == licitacion:
                # Only the two real subtypes, not every GD subtopic
                record.allowed_secondary_topic_ids = subtipos
            elif directa and main == directa:
                record.allowed_secondary_topic_ids = Topic.browse()
            elif main:
                record.allowed_secondary_topic_ids = Topic.search(
                    [("parent_id", "=", main.id)]
                )
            else:
                record.allowed_secondary_topic_ids = Topic.browse()

    @api.depends("main_topic_ids")
    def _compute_main_topic_id(self):
        for record in self:
            record.main_topic_id = record.main_topic_ids[:1]

    def _write_document(self, vals):
        """Write the parent document on behalf of ME."""
        # sudo: operators cannot write tmc.document, the ME write() guard applies
        self.document_id.sudo().with_context(me_document_write=DOCUMENT_WRITE).write(
            vals
        )

    def _inverse_main_topic_id(self):
        for record in self:
            topic = record.main_topic_id
            if topic and topic not in record.allowed_exp_topic_ids:
                raise exceptions.ValidationError(
                    self.env._("This subject is not allowed for an expediente.")
                )
            record._write_document(
                {
                    "main_topic_ids": [(6, 0, [record.main_topic_id.id])]
                    if record.main_topic_id
                    else [(6, 0, [])]
                }
            )

    @api.depends("secondary_topic_ids")
    def _compute_secondary_topic_id(self):
        for record in self:
            record.secondary_topic_id = record.secondary_topic_ids[:1]

    def _inverse_secondary_topic_id(self):
        for record in self:
            topic = record.secondary_topic_id
            if topic and topic not in record.allowed_secondary_topic_ids:
                raise exceptions.ValidationError(
                    self.env._("This specification is not allowed for the subject.")
                )
            record._write_document(
                {
                    "secondary_topic_ids": [(6, 0, [record.secondary_topic_id.id])]
                    if record.secondary_topic_id
                    else [(6, 0, [])]
                }
            )

    @api.onchange("main_topic_id")
    def _onchange_main_topic_id(self):
        self.secondary_topic_id = False
        # Clear the origin typed for a Nota: hidden fields are not saved
        nota = self.env.ref(
            "tmc_data.tmc_document_topic_nota", raise_if_not_found=False
        )
        if self.dependence_id.abbreviation == "DEM" and (
            not nota or self.main_topic_id != nota
        ):
            self.jurisdiction_dependence_id = False
            self.source_dependence_id = False

    @api.model
    def _get_exp_document_type(self):
        return (
            self.env.ref("tmc_data.tmc_document_type_exp", raise_if_not_found=False)
            or self.env["tmc.document_type"].browse()
        )

    def _validate_document_type(self):
        """Reject an expediente whose parent document is not of type EXP."""
        exp_type = self._get_exp_document_type()
        if any(record.document_type_id != exp_type for record in self):
            raise exceptions.ValidationError(
                self.env._("The document type of an expediente must be EXP.")
            )

    @api.model
    def default_get(self, fields_list):
        defaults = super().default_get(fields_list)
        if "document_type_id" not in defaults or not defaults.get("document_type_id"):
            exp_type = self._get_exp_document_type()
            if exp_type:
                defaults["document_type_id"] = exp_type.id
        return defaults

    @api.model
    def _get_allowed_jurisdictions(self):
        """Jurisdictions of the current classifier, children of adm."""
        adm = self.env.ref("tmc_data.tmc_dependence_adm", raise_if_not_found=False)
        if not adm:
            return self.env["tmc.dependence"].browse()
        return (
            self.env["tmc.dependence_order"]
            .search([("parent_id", "=", adm.id), ("in_current_classifier", "=", True)])
            .mapped("dependence_id")
        )

    @api.model
    def _get_valid_sources(self, jurisdiction):
        """Offices of the current classifier under a jurisdiction."""
        if not jurisdiction:
            return self.env["tmc.dependence"].browse()
        return (
            self.env["tmc.dependence_order"]
            .search(
                [
                    ("parent_id", "=", jurisdiction.id),
                    ("in_current_classifier", "=", True),
                ]
            )
            .mapped("dependence_id")
        )

    @api.depends()
    def _compute_allowed_jurisdictions(self):
        jurisdictions = self._get_allowed_jurisdictions()
        for record in self:
            record.allowed_jurisdiction_ids = jurisdictions

    @api.depends("jurisdiction_dependence_id")
    def _compute_allowed_sub_dependences(self):
        """Offices under the selected jurisdiction."""
        for record in self:
            record.allowed_sub_dependence_ids = self._get_valid_sources(
                record.jurisdiction_dependence_id
            )

    _ALLOWED_DEPENDENCE_ABBREVIATIONS = frozenset({"DEM", "TMC", "CM"})

    def _validate_number(self, number):
        """Raise ValidationError if number is outside the valid range 1–999999."""
        if not (1 <= number <= 999999):
            raise exceptions.ValidationError(
                self.env._(
                    "Expediente number must be between 1 and 999,999 (6 digits maximum)."
                )
            )

    def _validate_dependence(self, dependence_id_val):
        """Require the origin dependence to be DEM, TMC or CM."""
        if not dependence_id_val:
            return
        dep = self.env["tmc.dependence"].browse(dependence_id_val)
        if dep.abbreviation not in self._ALLOWED_DEPENDENCE_ABBREVIATIONS:
            raise exceptions.ValidationError(
                self.env._(
                    "The origin dependence '%(dep)s' is not allowed. "
                    "Only DEM, TMC and CM are accepted.",
                    dep=dep.abbreviation,
                )
            )

    @api.constrains("intake_date")
    def _check_intake_date_not_future(self):
        for record in self:
            if record.intake_date and record.intake_date > fields.Date.context_today(
                record
            ):
                raise exceptions.ValidationError(
                    self.env._("Intake date cannot be in the future.")
                )

    # Also called from write(): date is written on the parent document
    def _validate_intake_not_before_document_date(self):
        """Reject an intake date earlier than the document date."""
        for record in self:
            doc = record.date
            if record.intake_date and doc and record.intake_date < doc:
                raise exceptions.ValidationError(
                    self.env._(
                        "The intake date (%(intake)s) cannot be earlier than the document "
                        "date (%(doc)s): the expediente cannot be received before it exists.",
                        intake=record.intake_date,
                        doc=doc,
                    )
                )

    @api.constrains("intake_date")
    def _check_intake_date_not_before_document_date(self):
        self._validate_intake_not_before_document_date()

    @api.constrains("intake_date")
    def _check_intake_date_not_after_movements(self):
        for record in self:
            if record.intake_date and any(
                movement.date
                and fields.Date.context_today(record, movement.date)
                < record.intake_date
                for movement in record.sudo().document_movement_ids
            ):
                raise exceptions.ValidationError(
                    self.env._(
                        "The intake date (%(intake)s) cannot be later than the "
                        "movements of the expediente.",
                        intake=record.intake_date,
                    )
                )

    @api.constrains("intake_date", "period")
    def _check_intake_date_not_before_period(self):
        """Reject an intake year earlier than the expediente period."""
        for record in self:
            if not record.intake_date or not record.period:
                continue
            try:
                period_year = int(record.period)
            except (TypeError, ValueError):
                continue  # Invalid period: tmc.document rejects it
            if record.intake_date.year < period_year:
                raise exceptions.ValidationError(
                    self.env._(
                        "The intake date (%(intake)s) cannot be earlier than the "
                        "expediente period (%(period)s).",
                        intake=record.intake_date,
                        period=record.period,
                    )
                )

    @api.depends("dependence_id", "number", "period")
    def _compute_is_origin_complete(self):
        for record in self:
            record.is_origin_complete = bool(
                record.dependence_id and record.number and record.period
            )

    @api.depends("dependence_id")
    def _compute_dependence_abbreviation(self):
        for record in self:
            record.dependence_abbreviation = record.dependence_id.abbreviation or ""

    @api.depends(
        "dependence_id",
        "document_type_id",
        "number",
        "period",
        "jurisdiction_dependence_id",
    )
    def _compute_is_valid(self):
        """Whether all basic fields are filled."""
        for record in self:
            record.is_valid = bool(
                record.dependence_id
                and record.document_type_id
                and record.number
                and record.period
                and record.jurisdiction_dependence_id
            )

    @api.depends("dependence_id", "number", "period")
    def _compute_name(self):
        """Name shown while the form is being filled."""
        for record in self:
            if record.dependence_id and record.number and record.period:
                dep_abbr = record.dependence_id.abbreviation
                record.computed_name = (
                    f"EXP-{str(record.number).zfill(6)}-{dep_abbr}/{record.period}"
                )
            else:
                record.computed_name = self.env._("Unnamed Document")

    @api.onchange("jurisdiction_dependence_id")
    def _onchange_jurisdiction_dependence(self):
        self.source_dependence_id = False

    def _validate_nota_jurisdiction(self):
        """Require a jurisdiction on DEM Notas, other topics get it from JUNCO."""
        for record in self:
            if (
                record.dependence_id.abbreviation == "DEM"
                and record.is_nota
                and not record.jurisdiction_dependence_id
            ):
                raise exceptions.ValidationError(
                    self.env._(
                        "The jurisdiction is required for DEM expedientes with topic Nota; "
                        "it must be loaded at intake."
                    )
                )

    def _validate_licitacion_subtopic(self):
        """Require a subtype: JUNCO derives the process type from it."""
        for record in self:
            if record.is_licitacion and not record.secondary_topic_id:
                raise exceptions.ValidationError(
                    self.env._(
                        "A Licitación requires a subtype (Public/Private) as its "
                        "specification."
                    )
                )

    # Not constrains('is_nota'): recomputing it on -u would fail old records
    @api.constrains("jurisdiction_dependence_id")
    def _check_nota_jurisdiction_required(self):
        self._validate_nota_jurisdiction()

    @api.constrains("source_dependence_id", "jurisdiction_dependence_id")
    def _check_source_dependence_required(self):
        for record in self:
            if (
                record.allowed_sub_dependence_ids
                and not record.source_dependence_id
                and record.dependence_id.abbreviation not in ("CM", "TMC")
            ):
                raise exceptions.ValidationError(
                    self.env._(
                        "The source dependence is required "
                        "when the selected jurisdiction has sub-dependences available."
                    )
                )

    def _set_origin_from_junco(self, jurisdiction_id, source_id=False):
        """Controlled entry point for JUNCO to set the origin of a DEM expediente."""
        self.ensure_one()
        if self.dependence_id.abbreviation != "DEM":
            raise exceptions.UserError(
                self.env._(
                    "The origin can only be set from JUNCO on DEM expedientes "
                    "(this expediente's origin is %s).",
                    self.dependence_id.abbreviation or self.env._("undefined"),
                )
            )
        # Backend guard: the view domain does not stop RPC writes on a Nota
        if self.is_nota:
            raise exceptions.UserError(
                self.env._(
                    "The origin cannot be set from JUNCO on an expediente with topic Nota: "
                    "its jurisdiction and source are loaded in ME at intake."
                )
            )
        jurisdiction = self.env["tmc.dependence"].browse(jurisdiction_id)
        # Skip validation so a retired jurisdiction does not block later saves
        if (
            self.jurisdiction_dependence_id == jurisdiction
            and self.source_dependence_id.id == (source_id or False)
        ):
            return True
        if jurisdiction not in self._get_allowed_jurisdictions():
            raise exceptions.UserError(
                self.env._(
                    "Invalid jurisdiction: it is not a valid DEM jurisdiction in the "
                    "classifier."
                )
            )
        valid_sources = self._get_valid_sources(jurisdiction)
        if valid_sources:
            if not source_id:
                raise exceptions.UserError(
                    self.env._(
                        "A source dependence is required: the selected jurisdiction has "
                        "sub-dependences."
                    )
                )
            if self.env["tmc.dependence"].browse(source_id) not in valid_sources:
                raise exceptions.UserError(
                    self.env._(
                        "Invalid source dependence: it is not a sub-dependence of the "
                        "selected jurisdiction."
                    )
                )
        elif source_id:
            raise exceptions.UserError(
                self.env._(
                    "The selected jurisdiction has no sub-dependences; a source dependence "
                    "must not be provided."
                )
            )
        self.with_context(me_origin_from_junco=ORIGIN_FROM_JUNCO).sudo().write(
            {
                "jurisdiction_dependence_id": jurisdiction.id,
                "source_dependence_id": source_id or False,
            }
        )
        return True

    @api.onchange("dependence_id")
    def _onchange_dependence(self):
        """Set document_type_id and auto-assign jurisdiction for TMC/CM."""
        self.document_type_id = False
        if self.dependence_id:
            exp_type = self._get_exp_document_type()
            if exp_type:
                self.document_type_id = exp_type
            abbr = self.dependence_id.abbreviation
            if abbr == "TMC":
                self.jurisdiction_dependence_id = self.dependence_id
            elif abbr == "CM":
                self.jurisdiction_dependence_id = self.dependence_id
                self.source_dependence_id = False
            else:
                self.jurisdiction_dependence_id = False
        else:
            self.jurisdiction_dependence_id = False
        return {"domain": {"document_type_id": [("abbreviation", "=", "EXP")]}}

    @api.onchange("number")
    def _onchange_number(self):
        if self.number and not (1 <= self.number <= 999999):
            return {
                "warning": {
                    "title": self.env._("Invalid Number"),
                    "message": self.env._(
                        "Expediente number must be between 1 and 999,999 (6 digits maximum)."
                    ),
                }
            }

    @api.onchange(
        "dependence_id",
        "document_type_id",
        "period",
        "number",
        "jurisdiction_dependence_id",
    )
    def _onchange_document_data(self):
        """Warn when a document with the same data already exists."""
        if (
            self.dependence_id
            and self.document_type_id
            and self.number
            and self.period
            and self.jurisdiction_dependence_id
        ):
            domain = [
                ("dependence_id", "=", self.dependence_id.id),
                ("document_type_id", "=", self.document_type_id.id),
                ("number", "=", self.number),
                ("period", "=", self.period),
            ]
            # Exclude itself, or a saved record is reported as duplicated
            own_document = self._origin.document_id
            if own_document:
                domain.append(("id", "!=", own_document.id))
            existing_doc = self.env["tmc.document"].search(domain)
            if existing_doc:
                return {
                    "warning": {
                        "title": self.env._("Existing Expediente"),
                        "message": self.env._(
                            "An expediente with this data already exists. Please verify the information."
                        ),
                    }
                }

    _CREATE_M2M_COMMANDS = frozenset(
        {fields.Command.LINK, fields.Command.CLEAR, fields.Command.SET}
    )

    @api.model
    def _check_create_vals(self, vals_list):
        """Reject values that would write through the elevated create."""
        if self.env.user.has_group("me.group_manager"):
            return
        for vals in vals_list:
            if vals.get("document_id"):
                raise exceptions.AccessError(
                    self.env._("The parent document cannot be set on create.")
                )
            for key, value in vals.items():
                field = self._fields.get(key)
                if not field or field.type not in ("one2many", "many2many"):
                    continue
                allowed = self._CREATE_M2M_COMMANDS if field.type == "many2many" else ()
                for command in value or []:
                    if (
                        not isinstance(command, list | tuple)
                        or command[0] not in allowed
                    ):
                        raise exceptions.AccessError(
                            self.env._(
                                "The field %s only accepts link commands on create.",
                                field.string,
                            )
                        )

    @api.model_create_multi
    def create(self, vals_list):  # noqa: C901
        for vals in vals_list:
            if not vals.get("date"):
                raise exceptions.ValidationError(
                    self.env._("The document date is required.")
                )
            if "number" in vals:
                self._validate_number(vals["number"])
            if "dependence_id" in vals:
                self._validate_dependence(vals["dependence_id"])
            # Covers API calls, the form uses the onchange
            if not vals.get("jurisdiction_dependence_id"):
                dep_id = vals.get("dependence_id")
                if dep_id:
                    dep = self.env["tmc.dependence"].browse(dep_id)
                    if dep.abbreviation in ("TMC", "CM"):
                        vals["jurisdiction_dependence_id"] = dep.id

        # Elevated to create the parent tmc.document, ACL is checked before
        self.check_access("create")
        self._check_create_vals(vals_list)
        records = super(
            DocumentExp,
            self.with_context(me_create_in_progress=CREATE_IN_PROGRESS).sudo(),
        ).create(vals_list)
        records = records.sudo(self.env.su)

        # Before movements and RAA, so a rejected record leaves no side effects
        records._validate_document_type()
        records._validate_nota_jurisdiction()
        records._validate_licitacion_subtopic()

        env_create = records.env
        tmc_dependence = env_create.ref(
            "tmc_data.tmc_dependence_tmc", raise_if_not_found=False
        )
        mesa_entrada_dependence = env_create.ref(
            "tmc_data.tmc_dependence_me", raise_if_not_found=False
        )
        purchasing_dependence = env_create.ref(
            "tmc_data.tmc_dependence_comp", raise_if_not_found=False
        )
        for record in records:
            # sudo: registering in RAA does not require RAA permissions
            if "raa.registry_aa" in env_create:
                env_create["raa.registry_aa"].sudo().create(
                    {
                        "document_id": record.document_id.id,
                        "entry_date": record.intake_date,
                    }
                )
            # The first movement uses the origin dependence, TMC origin skips it
            origin_is_tmc = tmc_dependence and record.dependence_id == tmc_dependence
            if not origin_is_tmc and tmc_dependence:
                # A Nota starts at its jurisdiction, purchases at the purchasing office
                origin_dependence = (
                    record.jurisdiction_dependence_id
                    if record.is_nota and record.jurisdiction_dependence_id
                    else record.dependence_id
                )
                if record._is_dem_purchase():
                    origin_dependence = purchasing_dependence or origin_dependence
                env_create["me.document_movement"].create(
                    {
                        "document_exp_id": record.id,
                        "date": fields.Datetime.now(),
                        "origin_dependence_id": origin_dependence.id,
                        "destination_dependence_id": tmc_dependence.id,
                        "user_id": self.env.uid,
                        "fojas": record.fojas,
                        "is_automatic": True,
                    }
                )
            if tmc_dependence and mesa_entrada_dependence:
                env_create["me.document_movement"].create(
                    {
                        "document_exp_id": record.id,
                        "date": fields.Datetime.now(),
                        "origin_dependence_id": tmc_dependence.id,
                        "destination_dependence_id": mesa_entrada_dependence.id,
                        "user_id": self.env.uid,
                        "fojas": record.fojas,
                        "is_automatic": True,
                    }
                )

        # Return the caller env, without the create flag
        return records.with_env(self.env)

    def _is_dem_purchase(self):
        self.ensure_one()
        if self.dependence_id.abbreviation != "DEM":
            return False
        topics = self.env["tmc.document_topic"]
        for xmlid in self._PURCHASE_TOPIC_XMLIDS:
            topics |= self.env.ref(xmlid, raise_if_not_found=False) or topics
        return bool(topics & self.main_topic_ids)

    def write(self, vals):  # noqa: C901
        if "number" in vals:
            self._validate_number(vals["number"])
        if self.env.context.get(
            "me_create_in_progress"
        ) is not CREATE_IN_PROGRESS and not self.env.user.has_group("me.group_manager"):
            # The JUNCO flag only allows the two origin fields
            if self.env.context.get("me_origin_from_junco") is ORIGIN_FROM_JUNCO:
                if not set(vals.keys()) <= {
                    "jurisdiction_dependence_id",
                    "source_dependence_id",
                }:
                    raise exceptions.AccessError(
                        self.env._(
                            "The JUNCO origin write may only set the jurisdiction and source."
                        )
                    )
                return super().write(vals)
            movement_cmds = vals.get("document_movement_ids", [])
            _editable = self.env["me.document_movement"]._OPERATOR_EDITABLE_FIELDS
            is_only_create_cmds = (
                set(vals.keys()) == {"document_movement_ids"}
                and movement_cmds
                and all(cmd[0] == 0 for cmd in movement_cmds)
            )
            is_only_update_cmds = (
                set(vals.keys()) == {"document_movement_ids"}
                and movement_cmds
                and all(
                    isinstance(cmd, (list, tuple))
                    and len(cmd) >= 3
                    and cmd[0] == 1
                    and isinstance(cmd[2], dict)
                    and set(cmd[2].keys()) <= _editable
                    for cmd in movement_cmds
                )
            )
            if is_only_create_cmds:
                for record in self:
                    last_mov = self.env["me.document_movement"].search(
                        [("document_exp_id", "=", record.id)],
                        order="id desc",
                        limit=1,
                    )
                    if last_mov and last_mov.user_id.id != self.env.user.id:
                        raise exceptions.AccessError(
                            self.env._(
                                "Only the current holder of the expediente can register a new movement."
                            )
                        )
            elif is_only_update_cmds:
                pass  # me.document_movement.write() enforces the holder rules
            else:
                raise exceptions.AccessError(
                    self.env._(
                        "Existing expedientes can only be modified by an Intake Register manager."
                    )
                )
        if "dependence_id" in vals:
            self._validate_dependence(vals["dependence_id"])
        if "date" in vals and not vals["date"]:
            raise exceptions.ValidationError(
                self.env._("The document date is required.")
            )

        doc_fields = [
            "dependence_id",
            "document_type_id",
            "number",
            "period",
            "date",
            "document_object",
        ]
        document_vals = {
            field: vals.pop(field) for field in doc_fields if field in vals
        }

        if document_vals:
            self._write_document(document_vals)

        fojas_changed = (
            self.filtered(lambda r: r.fojas != vals["fojas"])
            if "fojas" in vals
            else self.browse()
        )

        res = super().write(vals)

        # After both dates are saved, so they can be moved together
        if "date" in document_vals:
            self._validate_intake_not_before_document_date()

        # Automatic movements follow the intake page count, manual ones are kept
        if fojas_changed:
            fojas_changed.document_movement_ids.filtered("is_automatic").write(
                {"fojas": vals["fojas"]}
            )

        # The RAA registry of an expediente mirrors its intake date
        if "intake_date" in vals and "raa.registry_aa" in self.env:
            for record in self:
                self.env["raa.registry_aa"].sudo().search(
                    [("document_id", "=", record.document_id.id)]
                ).write({"entry_date": record.intake_date})

        # Validate only when the topic changes, old records may lack jurisdiction
        touched = set(vals)
        if {"main_topic_id", "main_topic_ids"} & touched:
            self._validate_nota_jurisdiction()
        if {
            "main_topic_id",
            "main_topic_ids",
            "secondary_topic_id",
            "secondary_topic_ids",
        } & touched:
            self._validate_licitacion_subtopic()
        return res

    @api.ondelete(at_uninstall=False)
    def _unlink_except_non_manager(self):
        if not self.env.su and not self.env.user.has_group("me.group_manager"):
            raise exceptions.AccessError(
                self.env._("Only an Intake Register manager can delete expedientes.")
            )

    def unlink(self):
        self.check_access("unlink")
        self._unlink_except_non_manager()
        for record in self:
            # raa.unlink() may cascade-delete the document and this record
            document = record.document_id.sudo()
            # RAA first: its document_id FK is RESTRICT
            if "raa.registry_aa" in self.env:
                self.env["raa.registry_aa"].sudo().search(
                    [("document_id", "=", document.id)]
                ).unlink()
            if document.exists():
                document.unlink()
        return super().unlink()
