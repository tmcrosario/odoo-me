from odoo import api, exceptions, models


class Document(models.Model):
    _inherit = "tmc.document"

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
