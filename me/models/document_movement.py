from datetime import timedelta

from odoo import api, exceptions, fields, models

from .context_flags import CREATE_IN_PROGRESS, DOCUMENT_WRITE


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
    movement_type = fields.Selection(
        [
            ("transfer", "Transfer"),
            ("archive", "Archive"),
            ("legajo", "Attach to Legajo"),
        ],
        string="Movement Type",
        default="transfer",
        required=True,
        help=(
            "Transfer: moves the expediente to a destination dependence. "
            "Archive and Attach to Legajo keep it in the Tribunal with no destination "
            "dependence and no holder."
        ),
    )
    destination_dependence_id = fields.Many2one(
        "tmc.dependence",
        string="Destination Dependence",
        domain=lambda self: self._destination_domain(),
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
    user_id = fields.Many2one(
        "res.users",
        string="Holder",
        default=lambda self: self.env.user,
        help="Odoo user responsible for the expediente at the destination of this movement",
    )
    destination_is_internal = fields.Boolean(
        related="destination_dependence_id.is_internal",
        string="Destination Is Internal",
    )
    legajo_id = fields.Many2one(
        "tmc.document",
        string="Legajo",
        domain=[("document_type_id.abbreviation", "=", "LEG")],
    )

    @api.model
    def _non_destination_dependences(self):
        """Dependences that are not offices: typed movements and a classifier node."""
        Dependence = self.env["tmc.dependence"]
        nodes = Dependence.search([("abbreviation", "in", ("ARCH", "LEG"))])
        classifier_node = self.env.ref(
            "tmc_data.tmc_dependence_tmc_sub", raise_if_not_found=False
        )
        return nodes | classifier_node if classifier_node else nodes

    @api.model
    def _destination_domain(self):
        return [("id", "not in", self._non_destination_dependences().ids)]

    @api.onchange("movement_type")
    def _onchange_movement_type(self):
        if self.movement_type != "transfer":
            self.destination_dependence_id = False
            self.user_id = False
        if self.movement_type != "legajo":
            self.legajo_id = False

    @api.onchange("destination_dependence_id")
    def _onchange_destination_dependence_id(self):
        dest = self.destination_dependence_id
        if not dest or not dest.is_internal:
            self.user_id = False
        elif dest.default_responsible_id:
            self.user_id = dest.default_responsible_id

    @api.model
    def default_get(self, fields_list):
        defaults = super().default_get(fields_list)
        # A one2many popup omits document_exp_id from fields_list, use the context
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
                    # Page count comes from the last movement, not from the intake value
                    defaults["fojas"] = last_movement.fojas if last_movement else 0
                if need_origin:
                    # Archive and legajo movements have no destination: the origin is
                    # the last office the expediente was in
                    last_office = self.search(
                        [
                            ("document_exp_id", "=", document_exp_id),
                            ("destination_dependence_id", "!=", False),
                        ],
                        order="id desc",
                        limit=1,
                    )
                    if last_office:
                        defaults["origin_dependence_id"] = (
                            last_office.destination_dependence_id.id
                        )
        return defaults

    # Tolerate clock steps between setting a date to now and validating it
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
                and fields.Date.context_today(record, record.date)
                < record.document_exp_id.intake_date
            ):
                raise exceptions.ValidationError(
                    self.env._(
                        "Movement date cannot be earlier than "
                        "the expediente intake date (%(intake)s).",
                        intake=record.document_exp_id.intake_date,
                    )
                )

    @api.constrains("legajo_id")
    def _check_legajo_type(self):
        leg_type = self.env.ref("tmc_data.tmc_document_type_leg")
        for record in self:
            if record.legajo_id and record.legajo_id.document_type_id != leg_type:
                raise exceptions.ValidationError(
                    self.env._("The legajo must be a Legajo document.")
                )

    @api.constrains("movement_type", "destination_dependence_id", "legajo_id")
    def _check_movement_type(self):
        for record in self:
            destination = record.destination_dependence_id
            if record.movement_type == "transfer":
                if not destination:
                    raise exceptions.ValidationError(
                        self.env._("The destination dependence is required.")
                    )
                if destination.abbreviation in ("ARCH", "LEG"):
                    raise exceptions.ValidationError(
                        self.env._(
                            "Archive and Legajo are not destinations: use the "
                            "corresponding movement type."
                        )
                    )
                if destination in self._non_destination_dependences():
                    raise exceptions.ValidationError(
                        self.env._(
                            "This dependence is a classifier node, not an office, "
                            "and cannot be a destination."
                        )
                    )
            else:
                if destination:
                    raise exceptions.ValidationError(
                        self.env._(
                            "Archive and Attach to Legajo movements have no "
                            "destination dependence."
                        )
                    )
                if record.movement_type == "legajo" and not record.legajo_id:
                    raise exceptions.ValidationError(
                        self.env._(
                            "The legajo is required when the movement is "
                            "'Attach to Legajo'."
                        )
                    )

    def _sync_related_legajo(self):
        """Keep the legajo of an attach movement among the related documents."""
        for record in self.filtered(lambda r: r.movement_type == "legajo" and r.legajo_id):
            # System-driven: the movement holder may not edit the expediente itself
            exp = record.document_exp_id.sudo().with_context(
                me_create_in_progress=CREATE_IN_PROGRESS,
                me_document_write=DOCUMENT_WRITE,
            )
            if record.legajo_id not in exp.related_document_ids:
                exp.related_document_ids = [(4, record.legajo_id.id)]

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
            # Send user_id=False, or the default would set a holder outside the Tribunal
            # (archive and legajo movements have no destination nor holder)
            if (destination and not destination.is_internal) or vals.get(
                "movement_type", "transfer"
            ) != "transfer":
                vals = dict(vals, user_id=False)
            normalized.append(vals)
        records = super().create(normalized)
        records._sync_related_legajo()
        return records

    _OPERATOR_EDITABLE_FIELDS = frozenset({"fojas", "user_id", "legajo_id"})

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
                if "legajo_id" in written_fields and record.movement_type != "legajo":
                    raise exceptions.AccessError(
                        self.env._(
                            "The legajo can only be set on 'Attach to Legajo' movements."
                        )
                    )
        res = super().write(vals)
        if "legajo_id" in vals or "movement_type" in vals:
            self._sync_related_legajo()
        if (
            "user_id" in vals
            or "destination_dependence_id" in vals
            or "movement_type" in vals
        ):
            outside = self.filtered(
                lambda r: r.user_id and not r.destination_dependence_id.is_internal
            )
            if outside:
                super(Movement, outside).write({"user_id": False})
        return res
