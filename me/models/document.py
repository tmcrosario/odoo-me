from odoo import api, exceptions, models

from .context_flags import DOCUMENT_WRITE


class Document(models.Model):
    _inherit = "tmc.document"

    # A constraint, not write(): auditlog may patch write before me is loaded
    @api.constrains(
        "dependence_id",
        "document_type_id",
        "number",
        "period",
        "date",
        "main_topic_ids",
        "secondary_topic_ids",
        "document_object",
    )
    def _check_expediente_edited_from_me(self):
        # Constraints always run with sudo, so env.su cannot tell ME writes apart
        if self.env.context.get(
            "me_document_write"
        ) is DOCUMENT_WRITE or self.env.user.has_group("me.group_manager"):
            return
        linked = self.env["tmc.document_exp"].sudo()
        if linked.search_count([("document_id", "in", self.ids)], limit=1):
            raise exceptions.AccessError(
                self.env._(
                    "A document that has an expediente can only be edited "
                    "from the Intake Register."
                )
            )

    @api.constrains("date")
    def _check_expediente_intake_date(self):
        # ME writes validate once both dates are saved
        if self.env.context.get("me_document_write") is DOCUMENT_WRITE:
            return
        linked = self.env["tmc.document_exp"].sudo()
        linked.search(
            [("document_id", "in", self.ids)]
        )._validate_intake_not_before_document_date()

    @api.constrains("document_type_id")
    def _check_document_exp_type(self):
        expedientes = self.env["tmc.document_exp"].sudo()
        expedientes.search([("document_id", "in", self.ids)])._validate_document_type()

    # ondelete, not unlink(): auditlog may patch unlink before me is loaded
    @api.ondelete(at_uninstall=False)
    def _unlink_except_linked_expediente(self):
        # The DB cascade would delete the expediente, skipping its ACL
        if not self.env.su and not self.env.user.has_group("me.group_manager"):
            linked = self.env["tmc.document_exp"].sudo()
            if linked.search_count([("document_id", "in", self.ids)], limit=1):
                raise exceptions.AccessError(
                    self.env._(
                        "Only an Intake Register manager can delete a document "
                        "that has an expediente."
                    )
                )
