from datetime import timedelta

from odoo import api, exceptions, fields, models

from .context_flags import CREATE_IN_PROGRESS


class Movement(models.Model):
    _name = "me.document_movement"
    _description = "Expediente Movement"

    _unique_movement = models.Constraint(
        "UNIQUE(document_exp_id, origin_dependence_id, destination_dependence_id, date)",
        "An identical movement already exists for this expediente "
        "(same origin, destination and exact date).",
    )

    document_exp_id = fields.Many2one(
        "tmc.document_exp", string="Expediente", required=True, ondelete="cascade"
    )
    date = fields.Datetime(default=fields.Datetime.now, required=True)
    origin_dependence_id = fields.Many2one(
        "tmc.dependence", string="Origin Dependence", required=True
    )
    destination_dependence_id = fields.Many2one(
        "tmc.dependence", string="Destination Dependence", required=True
    )
    fojas = fields.Integer(
        string="Page Count",
        default=0,
        help="Total page count of the expediente at the time of this movement (snapshot)",
    )
    is_automatic = fields.Boolean(
        default=False,
        help="True when the movement was automatically generated upon expediente creation",
    )
    # notes = fields.Text(string="Notes")
    user_id = fields.Many2one(
        "res.users",
        string="Holder",
        default=lambda self: self.env.user,
        help="Odoo user responsible for the expediente at the destination of this movement",
    )
    destination_abbreviation = fields.Char(
        compute="_compute_destination_abbreviation",
    )
    destination_is_internal = fields.Boolean(
        related="destination_dependence_id.is_internal",
        string="Destination Is Internal",
    )
    legajo_number = fields.Char(string="File Number")

    @api.onchange("destination_dependence_id")
    def _onchange_destination_dependence_id(self):
        dest = self.destination_dependence_id
        if not dest or not dest.is_internal:
            self.user_id = False
        elif dest.default_responsible_id:
            self.user_id = dest.default_responsible_id

    @api.depends("destination_dependence_id")
    def _compute_destination_abbreviation(self):
        for record in self:
            record.destination_abbreviation = (
                record.destination_dependence_id.abbreviation or ""
            )

    @api.model
    def default_get(self, fields_list):
        defaults = super().default_get(fields_list)
        # La vista pasa {'default_document_exp_id': id}. super() lo resuelve en
        # defaults['document_exp_id'] solo si 'document_exp_id' está en fields_list.
        # El form popup de un One2many no incluye document_exp_id en fields_list,
        # por lo que se lee directamente del contexto como fallback.
        document_exp_id = defaults.get("document_exp_id") or self.env.context.get(
            "default_document_exp_id"
        )
        if document_exp_id:
            need_fojas = "fojas" in fields_list
            need_origin = "origin_dependence_id" in fields_list
            if need_fojas or need_origin:
                last_movement = self.search(
                    [("document_exp_id", "=", document_exp_id)],
                    order="id desc",
                    limit=1,
                )
                if need_fojas:
                    # Pre-load fojas from the last movement snapshot, not from
                    # expediente.fojas (which reflects only the creation value).
                    defaults["fojas"] = last_movement.fojas if last_movement else 0
                if (
                    need_origin
                    and last_movement
                    and last_movement.destination_dependence_id
                ):
                    defaults["origin_dependence_id"] = (
                        last_movement.destination_dependence_id.id
                    )
        return defaults

    # Absorbs wall-clock steps between setting a movement to "now" and validating it.
    _FUTURE_DATE_TOLERANCE = timedelta(seconds=60)

    @api.constrains("date")
    def _check_date_not_future(self):
        limit = fields.Datetime.now() + self._FUTURE_DATE_TOLERANCE
        for record in self:
            if record.date and record.date > limit:
                raise exceptions.ValidationError(
                    self.env._("Movement date cannot be in the future.")
                )

    @api.constrains("date", "document_exp_id")
    def _check_date_not_before_intake(self):
        for record in self:
            if (
                record.date
                and record.document_exp_id
                and record.document_exp_id.intake_date
                and record.date.date() < record.document_exp_id.intake_date
            ):
                raise exceptions.ValidationError(
                    self.env._(
                        "Movement date cannot be earlier than "
                        "the expediente intake date (%(intake)s).",
                        intake=record.document_exp_id.intake_date,
                    )
                )

    @api.constrains("destination_dependence_id", "legajo_number")
    def _check_legajo_number_required(self):
        for record in self:
            if (
                record.destination_dependence_id
                and record.destination_dependence_id.abbreviation == "LEG"
                and not record.legajo_number
            ):
                raise exceptions.ValidationError(
                    self.env._(
                        "File number is required when the destination is 'Adjunto a Legajo'."
                    )
                )

    @api.model_create_multi
    def create(self, vals_list):
        ctx = self.env.context
        if ctx.get(
            "me_create_in_progress"
        ) is not CREATE_IN_PROGRESS and not self.env.user.has_group("me.group_manager"):
            # Automatic movements are system-generated and escape later corrections
            if any(v.get("is_automatic") for v in vals_list):
                raise exceptions.AccessError(
                    self.env._("Automatic movements cannot be created manually.")
                )
            document_exp_ids = [v.get("document_exp_id") for v in vals_list]
            if len(document_exp_ids) != len(set(document_exp_ids)):
                raise exceptions.ValidationError(
                    self.env._(
                        "Only one new movement per expediente can be registered at a time."
                    )
                )
            for document_exp_id in set(document_exp_ids):
                last = self.search(
                    [("document_exp_id", "=", document_exp_id)],
                    order="id desc",
                    limit=1,
                )
                if last and last.user_id.id != self.env.user.id:
                    raise exceptions.AccessError(
                        self.env._(
                            "Only the current holder of the expediente can register a new movement."
                        )
                    )
        Dependence = self.env["tmc.dependence"]
        normalized = []
        for vals in vals_list:
            destination = Dependence.browse(vals.get("destination_dependence_id"))
            # Sin la clave, el default (usuario de sesión) llenaría el poseedor: un campo
            # readonly en la vista no viaja en el guardado.
            if destination and not destination.is_internal:
                vals = dict(vals, user_id=False)
            normalized.append(vals)
        return super().create(normalized)

    _OPERATOR_EDITABLE_FIELDS = frozenset({"fojas", "user_id", "legajo_number"})

    def _is_last_manual_movement(self):
        """True if self is the last non-automatic movement of its expediente."""
        self.ensure_one()
        if self.is_automatic:
            return False
        last = self.search(
            [
                ("document_exp_id", "=", self.document_exp_id.id),
                ("is_automatic", "=", False),
            ],
            order="id desc",
            limit=1,
        )
        return last.id == self.id

    def write(self, vals):
        if self.env.context.get(
            "me_create_in_progress"
        ) is not CREATE_IN_PROGRESS and not self.env.user.has_group("me.group_manager"):
            written_fields = set(vals.keys())
            for record in self:
                if not record._is_last_manual_movement():
                    raise exceptions.AccessError(
                        self.env._(
                            "Existing movements can only be modified by an Intake Register manager."
                        )
                    )
                if record.user_id.id != self.env.user.id:
                    raise exceptions.AccessError(
                        self.env._(
                            "Only the current holder of the expediente can correct a movement."
                        )
                    )
                if not written_fields <= self._OPERATOR_EDITABLE_FIELDS:
                    raise exceptions.AccessError(
                        self.env._(
                            "Existing movements can only be modified by an Intake Register manager."
                        )
                    )
                if (
                    "legajo_number" in written_fields
                    and record.destination_abbreviation != "LEG"
                ):
                    raise exceptions.AccessError(
                        self.env._(
                            "File number can only be set on movements with destination 'Adjunto a Legajo'."
                        )
                    )
        res = super().write(vals)
        if "user_id" in vals or "destination_dependence_id" in vals:
            outside = self.filtered(
                lambda r: r.user_id and not r.destination_dependence_id.is_internal
            )
            if outside:
                super(Movement, outside).write({"user_id": False})
        return res
