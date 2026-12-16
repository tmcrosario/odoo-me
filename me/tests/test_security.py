from odoo.exceptions import AccessError
from odoo.service.model import get_public_method
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


# post_install: users and expedientes need the full registry
@tagged("post_install", "-at_install")
class TestMeSecurity(TransactionCase):
    """ME users edit ME and only read GD."""

    def setUp(self):
        super().setUp()
        self.me_user = self.env["res.users"].create(
            {
                "name": "me_op",
                "login": "me_op",
                "group_ids": [(6, 0, [self.env.ref("me.group_user").id])],
            }
        )
        self.dem = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "DEM")], limit=1
        )
        self.exp_type = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        )
        self.assertTrue(
            self.dem and self.exp_type, "master data del clasificador requerida"
        )
        self.exp = self.env["tmc.document_exp"].create(
            {
                "dependence_id": self.dem.id,
                "document_type_id": self.exp_type.id,
                "number": 900100,
                "period": "2026",
                "date": "2026-02-10",
                "intake_date": "2026-02-12",
                "document_object": "base seguridad",
            }
        )

    def test_me_privilege_ladder_order(self):
        read_only = self.env.ref("me.group_read_only")
        user = self.env.ref("me.group_user")
        manager = self.env.ref("me.group_manager")
        privilege = user.privilege_id
        self.assertTrue(privilege, "los grupos de ME deben colgar del privilege ME")
        hierarchy = self.env["res.groups"]._get_view_group_hierarchy()
        ladder = hierarchy["privileges"][privilege.id]["group_ids"]
        self.assertEqual(
            ladder,
            [read_only.id, user.id, manager.id],
            "la escalera del privilegio ME debe ordenarse Read Only < User < Manager; "
            "si no, el widget borra las opciones de menor nivel y 'ME: User' desaparece "
            "del dropdown",
        )
        ranks = [
            len(g.all_implied_ids & privilege.group_ids)
            for g in (read_only, user, manager)
        ]
        self.assertEqual(
            ranks,
            sorted(set(ranks)),
            "los ranks deben ser estrictamente crecientes (cadena real), "
            "no empatados y desempatados por sequence/id",
        )

    def test_me_user_implies_read_only_gd(self):
        u = self.me_user
        self.assertTrue(u.has_group("base.group_user"))
        self.assertTrue(u.has_group("tmc.group_read_only"))
        self.assertFalse(u.has_group("tmc.group_user"))

    def test_me_user_can_create_document_exp(self):
        exp = (
            self.env["tmc.document_exp"]
            .with_user(self.me_user)
            .create(
                {
                    "dependence_id": self.dem.id,
                    "document_type_id": self.exp_type.id,
                    "number": 900001,
                    "period": "2026",
                    "date": "2026-02-10",
                    "intake_date": "2026-02-12",
                    "document_object": "Alta como operativo ME",
                }
            )
        )
        self.assertTrue(exp.id)
        self.assertTrue(exp.document_id)

    def test_me_read_only_cannot_create_document_exp(self):
        reader = self.env["res.users"].create(
            {
                "name": "me_reader",
                "login": "me_reader",
                "group_ids": [(6, 0, [self.env.ref("me.group_read_only").id])],
            }
        )
        with self.assertRaises(AccessError) as cm:
            self.env["tmc.document_exp"].with_user(reader).create(
                {
                    "dependence_id": self.dem.id,
                    "document_type_id": self.exp_type.id,
                    "number": 900300,
                    "period": "2026",
                    "date": "2026-02-10",
                    "intake_date": "2026-02-12",
                    "document_object": "Alta como lector ME (debe fallar)",
                }
            )
        # Assert the model: me.document_movement raises AccessError too
        self.assertIn("tmc.document_exp", str(cm.exception))

    def test_me_user_reads_gd_cannot_write_or_create(self):
        parent = self.exp.document_id
        parent.with_user(self.me_user).read(["display_name"])
        with self.assertRaises(AccessError):
            parent.with_user(self.me_user).write({"date": "2026-01-01"})
        with self.assertRaises(AccessError):
            self.env["tmc.document"].with_user(self.me_user).create(
                {
                    "dependence_id": self.dem.id,
                    "document_type_id": self.exp_type.id,
                    "number": 900200,
                    "period": "2026",
                }
            )

    # Valid date, so that only the ACL can reject the raw SQL write
    def test_gd_read_only_cannot_update_document_date(self):
        with self.assertRaises(AccessError) as cm:
            self.exp.with_user(self.me_user)._update_document_date("2026-02-11")
        self.assertIn("tmc.document", str(cm.exception))

    # A JSON context cannot forge the internal flag
    def test_forged_create_flag_does_not_bypass_write_guard(self):
        forged = self.exp.with_user(self.me_user).with_context(
            me_create_in_progress=True
        )
        with self.assertRaises(AccessError):
            forged.write({"fojas": 77})

    def test_forged_origin_flag_does_not_bypass_write_guard(self):
        forged = self.exp.with_user(self.me_user).with_context(
            me_origin_from_junco=True
        )
        with self.assertRaises(AccessError):
            forged.write({"jurisdiction_dependence": self.dem.id})

    def test_forged_create_flag_does_not_bypass_movement_guard(self):
        movement = self.exp.document_movement_ids[:1]
        forged = movement.with_user(self.me_user).with_context(
            me_create_in_progress=True
        )
        with self.assertRaises(AccessError):
            forged.write({"fojas": 77})

    def test_set_origin_is_not_public(self):
        with self.assertRaises(AccessError):
            get_public_method(self.exp, "_set_origin_from_junco")

    def _create_vals(self, **extra):
        vals = {
            "dependence_id": self.dem.id,
            "document_type_id": self.exp_type.id,
            "number": 900300,
            "period": "2026",
            "date": "2026-02-10",
            "intake_date": "2026-02-12",
            "document_object": "intento",
        }
        vals.update(extra)
        return vals

    def test_operator_create_rejects_existing_parent_document(self):
        vals = self._create_vals(document_id=self.exp.document_id.id)
        with self.assertRaises(AccessError):
            self.env["tmc.document_exp"].with_user(self.me_user).create(vals)

    def test_operator_create_rejects_movement_commands(self):
        movement = self.exp.document_movement_ids[:1]
        for command in ((2, movement.id), (1, movement.id, {"fojas": 1})):
            with self.assertRaises(AccessError):
                self.env["tmc.document_exp"].with_user(self.me_user).create(
                    self._create_vals(document_movement_ids=[command])
                )

    def test_operator_create_rejects_topic_creation(self):
        with self.assertRaises(AccessError):
            self.env["tmc.document_exp"].with_user(self.me_user).create(
                self._create_vals(main_topic_ids=[(0, 0, {"name": "Colado"})])
            )

    def test_operator_create_accepts_topic_link(self):
        topic = self.env["tmc.document_topic"].search([], limit=1)
        exp = (
            self.env["tmc.document_exp"]
            .with_user(self.me_user)
            .create(self._create_vals(main_topic_ids=[(6, 0, topic.ids)]))
        )
        self.assertEqual(exp.main_topic_ids, topic)
