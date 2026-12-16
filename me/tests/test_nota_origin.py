from odoo import exceptions, fields
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from .common import current_classifier


@tagged("post_install", "-at_install")
class TestNotaOrigin(TransactionCase):
    """DEM Notas load jurisdiction and source in ME."""

    def setUp(self):
        super().setUp()
        self.topic_nota = self.env.ref(
            "tmc_data.tmc_document_topic_nota", raise_if_not_found=False
        )
        self.topic_licitacion = self.env.ref(
            "tmc_data.tmc_document_topic_licitacion", raise_if_not_found=False
        )
        self.publica = self.env.ref(
            "tmc_data.tmc_document_topic_licitacion_publica", raise_if_not_found=False
        )
        if not self.topic_nota or not self.topic_licitacion:
            self.fail("Temas de tmc_data no disponibles en esta DB")

        Dep = self.env["tmc.dependence"]
        self.doc_type_exp = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        ) or self.env["tmc.document_type"].create(
            {
                "name": "Expediente Test",
                "abbreviation": "EXP",
            }
        )
        self.dep_dem = Dep.search(
            [("abbreviation", "=", "DEM")], limit=1
        ) or Dep.create({"name": "Dependencia DEM Test", "abbreviation": "DEM"})
        self.dep_tmc = Dep.search(
            [("abbreviation", "=", "TMC")], limit=1
        ) or Dep.create({"name": "TMC", "abbreviation": "TMC"})
        self.dep_mesa = Dep.search(
            [("abbreviation", "=", "ME")], limit=1
        ) or Dep.create({"name": "Mesa de Entradas", "abbreviation": "ME"})

        adm = self.env.ref("tmc_data.tmc_dependence_adm", raise_if_not_found=False)
        if not adm:
            self.fail("tmc_data.tmc_dependence_adm no disponible en esta DB")
        self.jur = Dep.create({"name": "Jur Nota Test", "abbreviation": "JURNT"})
        self.env["tmc.dependence_order"].create(
            {
                "code": "TEST-JURNT",
                "dependence_id": self.jur.id,
                "parent_id": adm.id,
                "classifier_ids": [(4, current_classifier(self.env).id)],
            }
        )

        self.base_vals = {
            "dependence_id": self.dep_dem.id,
            "document_type_id": self.doc_type_exp.id,
            "period": str(fields.Date.today().year),
            "intake_date": fields.Date.today(),
            "date": fields.Date.today(),
        }

    def _vals(self, number, topic=None, **extra):
        vals = dict(self.base_vals, number=number, **extra)
        if topic:
            vals["main_topic_ids"] = [(4, topic.id)]
            if topic == self.topic_licitacion and self.publica:
                vals["secondary_topic_ids"] = [(4, self.publica.id)]
        return vals

    def test_is_nota_true_for_nota_topic(self):
        exp = self.env["tmc.document_exp"].create(
            self._vals(99801, self.topic_nota, jurisdiction_dependence_id=self.jur.id)
        )
        self.assertTrue(exp.is_nota)
        self.assertFalse(exp.is_licitacion)

    def test_is_nota_reacts_to_form_proxy_before_save(self):
        record = self.env["tmc.document_exp"].new(self._vals(99811))
        self.assertFalse(record.is_nota)
        record.main_topic_id = self.topic_nota
        self.assertTrue(record.is_nota)

    def test_is_nota_false_for_purchase_topic(self):
        exp = self.env["tmc.document_exp"].create(
            self._vals(99802, self.topic_licitacion)
        )
        self.assertFalse(exp.is_nota)

    def test_dem_nota_can_load_jurisdiction(self):
        exp = self.env["tmc.document_exp"].create(
            self._vals(99803, self.topic_nota, jurisdiction_dependence_id=self.jur.id)
        )
        self.assertEqual(exp.jurisdiction_dependence_id, self.jur)

    def test_dem_nota_without_jurisdiction_raises(self):
        with self.assertRaises(exceptions.ValidationError) as ctx:
            self.env["tmc.document_exp"].create(self._vals(99804, self.topic_nota))
        self.assertIn("Nota", str(ctx.exception))

    def test_dem_purchase_topic_still_allows_empty_origin(self):
        exp = self.env["tmc.document_exp"].create(
            self._vals(99805, self.topic_licitacion)
        )
        self.assertFalse(exp.jurisdiction_dependence_id)

    def test_dem_without_topic_still_allows_empty_origin(self):
        exp = self.env["tmc.document_exp"].create(self._vals(99806))
        self.assertFalse(exp.jurisdiction_dependence_id)

    def test_junco_can_still_set_origin_on_purchase_topic(self):
        exp = self.env["tmc.document_exp"].create(
            self._vals(99807, self.topic_licitacion)
        )
        exp._set_origin_from_junco(self.jur.id)
        self.assertEqual(exp.jurisdiction_dependence_id, self.jur)

    def test_junco_cannot_set_origin_on_nota(self):
        otra_jur = self.env["tmc.dependence"].create(
            {"name": "Otra Jur Test", "abbreviation": "OJURT"}
        )
        self.env["tmc.dependence_order"].create(
            {
                "code": "TEST-OJURT",
                "dependence_id": otra_jur.id,
                "parent_id": self.env.ref("tmc_data.tmc_dependence_adm").id,
                "classifier_ids": [(4, current_classifier(self.env).id)],
            }
        )
        exp = self.env["tmc.document_exp"].create(
            self._vals(99808, self.topic_nota, jurisdiction_dependence_id=self.jur.id)
        )
        with self.assertRaises(exceptions.UserError) as ctx:
            exp._set_origin_from_junco(otra_jur.id)
        self.assertIn("Nota", str(ctx.exception))
        self.assertEqual(exp.jurisdiction_dependence_id, self.jur)

    def test_setting_nota_topic_after_save_requires_jurisdiction(self):
        exp = self.env["tmc.document_exp"].create(self._vals(99812))
        self.assertFalse(exp.is_nota)
        with self.assertRaises(exceptions.ValidationError) as ctx:
            exp.write({"main_topic_id": self.topic_nota.id})
        self.assertIn("Nota", str(ctx.exception))

    def test_setting_nota_topic_after_save_with_jurisdiction_ok(self):
        exp = self.env["tmc.document_exp"].create(self._vals(99813))
        exp.write(
            {
                "main_topic_id": self.topic_nota.id,
                "jurisdiction_dependence_id": self.jur.id,
            }
        )
        self.assertTrue(exp.is_nota)
        self.assertEqual(exp.jurisdiction_dependence_id, self.jur)

    def test_changing_topic_away_from_nota_after_save_is_allowed(self):
        exp = self.env["tmc.document_exp"].create(
            self._vals(99814, self.topic_nota, jurisdiction_dependence_id=self.jur.id)
        )
        exp.write(
            {
                "main_topic_id": self.topic_licitacion.id,
                "secondary_topic_id": self.publica.id,
            }
        )
        self.assertFalse(exp.is_nota)

    def test_duplicate_warning_does_not_match_itself(self):
        exp = self.env["tmc.document_exp"].create(
            self._vals(99815, self.topic_nota, jurisdiction_dependence_id=self.jur.id)
        )
        exp.flush_recordset()
        spec = {
            f: {}
            for f in (
                "dependence_id",
                "document_type_id",
                "number",
                "period",
                "jurisdiction_dependence_id",
            )
        }
        res = exp.onchange(
            {
                "id": exp.id,
                "dependence_id": self.dep_dem.id,
                "document_type_id": self.doc_type_exp.id,
                "number": 99815,
                "period": self.base_vals["period"],
                "jurisdiction_dependence_id": self.jur.id,
            },
            ["jurisdiction_dependence_id"],
            spec,
        )
        self.assertFalse(
            res.get("warning"),
            f"no debe avisar duplicado contra sí mismo: {res.get('warning')}",
        )

    def test_operator_cannot_change_nota_origin_after_save(self):
        exp = self.env["tmc.document_exp"].create(
            self._vals(99816, self.topic_nota, jurisdiction_dependence_id=self.jur.id)
        )
        operador = self.env["res.users"].create(
            {
                "name": "Operador Nota Test",
                "login": "operador_nota_test",
                "group_ids": [(6, 0, [self.env.ref("me.group_user").id])],
            }
        )
        otra = self.env["tmc.dependence"].create(
            {"name": "Otra Jur Post Test", "abbreviation": "OJPT"}
        )
        with self.assertRaises(exceptions.AccessError):
            exp.with_user(operador).write({"jurisdiction_dependence_id": otra.id})

    def _first_auto_movement_to_tmc(self, exp):
        return exp.document_movement_ids.filtered(
            lambda m: m.is_automatic and m.destination_dependence_id == self.dep_tmc
        )[:1]

    def test_nota_first_movement_origin_is_jurisdiction(self):
        exp = self.env["tmc.document_exp"].create(
            self._vals(99820, self.topic_nota, jurisdiction_dependence_id=self.jur.id)
        )
        first = self._first_auto_movement_to_tmc(exp)
        self.assertTrue(first, "debe existir el 1er movimiento origen→TMC")
        self.assertEqual(first.origin_dependence_id, self.jur)

    def test_purchase_first_movement_origin_is_purchasing_not_jurisdiction(self):
        purchasing = self.env.ref("tmc_data.tmc_dependence_comp")
        exp = self.env["tmc.document_exp"].create(
            self._vals(99821, self.topic_licitacion)
        )
        first = self._first_auto_movement_to_tmc(exp)
        self.assertTrue(first)
        self.assertEqual(first.origin_dependence_id, purchasing)
        self.assertEqual(exp.dependence_id, self.dep_dem)

    def test_legacy_dem_nota_without_jurisdiction_survives_recompute(self):
        exp = self.env["tmc.document_exp"].create(
            self._vals(99810, self.topic_licitacion)
        )
        self.assertFalse(exp.jurisdiction_dependence_id)
        exp.document_id.sudo().write({"main_topic_ids": [(6, 0, [self.topic_nota.id])]})
        exp.flush_recordset()
        self.assertTrue(exp.is_nota)
        self.assertFalse(exp.jurisdiction_dependence_id)

    def test_onchange_topic_away_from_nota_clears_origin(self):
        record = self.env["tmc.document_exp"].new(
            self._vals(99809, self.topic_nota, jurisdiction_dependence_id=self.jur.id)
        )
        record.main_topic_id = self.topic_licitacion
        record._onchange_main_topic_id()
        self.assertFalse(record.jurisdiction_dependence_id)
