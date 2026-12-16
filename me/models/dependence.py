from odoo import api, exceptions, fields, models


class Dependence(models.Model):
    _inherit = "tmc.dependence"

    is_internal = fields.Boolean(
        string="Internal",
        default=False,
        help=(
            "True when this dependence belongs to the Tribunal "
            "(internal routing unit). Used to detect institutional reentry "
            "in expediente movement sequences."
        ),
    )

    default_responsible_id = fields.Many2one(
        comodel_name="res.users",
        string="Default Responsible",
        help=(
            "User pre-filled as responsible (user_id) when this internal dependence "
            "is selected as destination in a new movement. Editable before saving. "
            "Only applies to internal dependences (is_internal=True)."
        ),
    )

    _ME_FIELDS = ("is_internal", "default_responsible_id")

    def _check_me_fields_access(self):
        if not self.env.su and not self.env.user.has_group("me.group_manager"):
            raise exceptions.AccessError(
                self.env._(
                    "Only an Intake Register manager can change the routing settings."
                )
            )

    @api.model_create_multi
    def create(self, vals_list):
        # The web client sends empty defaults for hidden fields on create
        if any(vals.get(name) for vals in vals_list for name in self._ME_FIELDS):
            self._check_me_fields_access()
        return super().create(vals_list)

    def write(self, vals):
        if any(name in vals for name in self._ME_FIELDS):
            self._check_me_fields_access()
        return super().write(vals)
