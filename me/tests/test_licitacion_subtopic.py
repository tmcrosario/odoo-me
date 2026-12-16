from odoo import exceptions, fields
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestLicitacionSubtopic(TransactionCase):
    """Subtypes of Licitación, required on new records."""

    def setUp(self):
        super().setUp()
        ref = self.env.ref
        self.licitacion = ref(
            "tmc_data.tmc_document_topic_licitacion", raise_if_not_found=False
        )
        self.publica = ref(
            "tmc_data.tmc_document_topic_licitacion_publica", raise_if_not_found=False
        )
        self.privada = ref(
            "tmc_data.tmc_document_topic_licitacion_privada", raise_if_not_found=False
        )
        self.concurso = ref(
            "tmc_data.tmc_document_topic_concurso_precios", raise_if_not_found=False
        )
        self.directa = ref(
            "tmc_data.tmc_document_topic_contratacion_directa", raise_if_not_found=False
        )
        if not (self.licitacion and self.publica and self.privada):
            self.fail("Temas de licitación de tmc_data no disponibles en esta DB")
        Dep = self.env["tmc.dependence"]
        self.doc_type_exp = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        ) or self.env["tmc.document_type"].create(
            {"name": "EXP Test", "abbreviation": "EXP"}
        )
        self.dep_dem = Dep.search(
            [("abbreviation", "=", "DEM")], limit=1
        ) or Dep.create({"name": "DEM Test", "abbreviation": "DEM"})
        self.base = {
            "dependence_id": self.dep_dem.id,
            "document_type_id": self.doc_type_exp.id,
            "period": str(fields.Date.today().year),
            "intake_date": fields.Date.today(),
            "date": fields.Date.today(),
        }

    def _new_with_topic(self, topic):
        record = self.env["tmc.document_exp"].new({})
        record.main_topic_id = topic
        return record

    def _create(self, number, topic=None, subtopic=None):
        vals = dict(self.base, number=number)
        if topic:
            vals["main_topic_ids"] = [(4, topic.id)]
        if subtopic:
            vals["secondary_topic_ids"] = [(4, subtopic.id)]
        return self.env["tmc.document_exp"].create(vals)

    def test_licitacion_allows_only_publica_privada(self):
        record = self._new_with_topic(self.licitacion)
        # ._origin: a .new() record returns NewId
        self.assertEqual(
            record.allowed_secondary_topic_ids._origin, self.publica | self.privada
        )
        self.assertEqual(
            len(record.allowed_secondary_topic_ids),
            2,
            "Licitación debe ofrecer solo 2 subtemas, no los 25 de GD",
        )

    def test_licitacion_excludes_etapas(self):
        record = self._new_with_topic(self.licitacion)
        adj = self.env.ref(
            "tmc_data.tmc_document_topic_licitacion_adjudicacion",
            raise_if_not_found=False,
        )
        if adj:
            self.assertNotIn(
                adj,
                record.allowed_secondary_topic_ids,
                'una "etapa" no debe ofrecerse como subtema del expediente',
            )
            self.assertEqual(adj.parent_id, self.licitacion)

    def test_reacts_to_form_proxy_before_save(self):
        record = self.env["tmc.document_exp"].new({})
        record.main_topic_id = self.licitacion
        self.assertEqual(
            record.allowed_secondary_topic_ids._origin, self.publica | self.privada
        )

    def test_non_licitacion_topic_keeps_children(self):
        root = self.env["tmc.document_topic"].create(
            {"name": "Tema NoLic Test", "important": True}
        )
        child = self.env["tmc.document_topic"].create(
            {"name": "Sub NoLic Test", "parent_id": root.id}
        )
        record = self._new_with_topic(root)
        self.assertEqual(record.allowed_secondary_topic_ids._origin, child)

    def test_concurso_precios_empty_subtema(self):
        if not self.concurso:
            self.fail("Concurso de Precios no disponible en esta DB")
        record = self._new_with_topic(self.concurso)
        self.assertFalse(record.allowed_secondary_topic_ids)

    def test_new_licitacion_without_subtema_raises(self):
        with self.assertRaises(exceptions.ValidationError) as ctx:
            self._create(95001, topic=self.licitacion)
        self.assertIn("licitaci", str(ctx.exception).lower())

    def test_new_licitacion_with_subtema_ok(self):
        exp = self._create(95002, topic=self.licitacion, subtopic=self.publica)
        self.assertTrue(exp.is_licitacion)
        self.assertEqual(exp.secondary_topic_id, self.publica)

    def test_contratacion_directa_offers_no_subtema(self):
        if not self.directa:
            self.fail("Contratación directa no disponible en esta DB")
        self.assertTrue(
            self.directa.child_ids, "tmc_data debe seguir teniendo sus hijos"
        )
        record = self._new_with_topic(self.directa)
        self.assertFalse(record.allowed_secondary_topic_ids)

    def test_concurso_without_subtema_ok(self):
        if not self.concurso:
            self.fail("Concurso de Precios no disponible")
        exp = self._create(95003, topic=self.concurso)
        self.assertFalse(exp.secondary_topic_id)

    def test_contratacion_directa_without_subtema_ok(self):
        if not self.directa:
            self.fail("Contratación directa no disponible")
        exp = self._create(95004, topic=self.directa)
        self.assertFalse(exp.secondary_topic_id)

    def test_reclassify_to_licitacion_requires_subtema(self):
        exp = self._create(95005)
        with self.assertRaises(exceptions.ValidationError):
            exp.write({"main_topic_id": self.licitacion.id})

    def test_removing_subtema_from_licitacion_raises(self):
        exp = self._create(95006, topic=self.licitacion, subtopic=self.publica)
        with self.assertRaises(exceptions.ValidationError):
            exp.write({"secondary_topic_id": False})

    def test_legacy_licitacion_without_subtema_survives_and_is_editable(self):
        exp = self._create(95007, topic=self.licitacion, subtopic=self.publica)
        exp.document_id.sudo().write({"secondary_topic_ids": [(5, 0, 0)]})
        exp.invalidate_recordset()
        self.assertTrue(exp.is_licitacion)
        self.assertFalse(exp.secondary_topic_id)
        exp.write({"fojas": 3})
        self.assertEqual(exp.fojas, 3)
