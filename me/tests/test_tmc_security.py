from odoo import exceptions, fields
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged("post_install", "-at_install")
class TestTmcSecurity(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        ref = cls.env.ref
        cls.exp = cls.env["tmc.document_exp"].create(
            {
                "dependence_id": ref("tmc_data.tmc_dependence_tmc").id,
                "document_type_id": ref("tmc_data.tmc_document_type_exp").id,
                "number": 88801,
                "period": str(fields.Date.today().year),
                "date": fields.Date.today(),
                "intake_date": fields.Date.today(),
            }
        )
        cls.gd_manager = new_test_user(
            cls.env, "gd_manager_me_user", groups="tmc.group_manager,me.group_user"
        )
        cls.gd_user = new_test_user(cls.env, "gd_only", groups="tmc.group_user")

    def test_gd_manager_cannot_delete_expediente(self):
        with self.assertRaises(exceptions.AccessError):
            self.exp.with_user(self.gd_manager).unlink()

    def test_gd_manager_cannot_delete_parent_document(self):
        with self.assertRaises(exceptions.AccessError):
            self.exp.document_id.with_user(self.gd_manager).unlink()
        self.assertTrue(self.exp.exists())

    def test_gd_only_user_reads_document_but_not_expediente(self):
        document = self.exp.document_id.with_user(self.gd_user)
        self.assertEqual(document.reference_document, self.exp.id)
        with self.assertRaises(exceptions.AccessError):
            self.exp.with_user(self.gd_user).read(["intake_date"])

    def test_document_type_must_stay_exp(self):
        res_type = self.env.ref("tmc_data.tmc_document_type_res")
        with self.assertRaises(exceptions.ValidationError):
            self.exp.document_id.write({"document_type_id": res_type.id})

    def test_subject_outside_allowed_list_is_rejected(self):
        topic = self.env["tmc.document_topic"].create({"name": "Not for EXP"})
        with self.assertRaises(exceptions.ValidationError):
            self.exp.write({"main_topic_id": topic.id})

    def test_routing_settings_need_me_manager(self):
        dependence = self.env.ref("tmc_data.tmc_dependence_tmc")
        with self.assertRaises(exceptions.AccessError):
            dependence.with_user(self.gd_manager).write({"is_internal": False})

    def test_gd_manager_cannot_edit_expediente_document(self):
        with self.assertRaises(exceptions.AccessError):
            self.exp.document_id.with_user(self.gd_manager).write({"number": 88802})

    def test_gd_manager_edits_other_documents(self):
        document = self.env["tmc.document"].create(
            {
                "dependence_id": self.env.ref("tmc_data.tmc_dependence_tmc").id,
                "document_type_id": self.env.ref("tmc_data.tmc_document_type_res").id,
                "number": 5003,
                "period": str(fields.Date.today().year),
            }
        )
        document.with_user(self.gd_manager).write({"number": 5004})
        self.assertEqual(document.number, 5004)

    def test_me_manager_is_not_gd_manager(self):
        me_manager = new_test_user(
            self.env, "me_manager_only", groups="me.group_manager"
        )
        self.assertFalse(me_manager.has_group("tmc.group_manager"))
        self.assertFalse(me_manager.has_group("tmc.group_user"))
        self.exp.with_user(me_manager).write({"number": 88805})
        self.assertEqual(self.exp.number, 88805)
        self.exp.with_user(me_manager).unlink()
        self.assertFalse(self.exp.exists())
