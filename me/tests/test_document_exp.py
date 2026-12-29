from datetime import date, datetime, timedelta

from freezegun import freeze_time

from odoo import fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from ..models.context_flags import CREATE_IN_PROGRESS
from .common import current_classifier


def _make_legajo(env, number):
    return env["tmc.document"].create(
        {
            "dependence_id": env.ref("tmc_data.tmc_dependence_tmc").id,
            "document_type_id": env.ref("tmc_data.tmc_document_type_leg").id,
            "number": number,
            "period": str(fields.Date.today().year),
        }
    )


@tagged("post_install", "-at_install")
class TestDocumentExp(TransactionCase):
    def setUp(self):
        super().setUp()

        self.doc_type_exp = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        )
        if not self.doc_type_exp:
            self.doc_type_exp = self.env["tmc.document_type"].create(
                {
                    "name": "Expediente Test",
                    "abbreviation": "EXP",
                }
            )

        self.dep_dem = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "DEM")], limit=1
        )
        if not self.dep_dem:
            self.dep_dem = self.env["tmc.dependence"].create(
                {
                    "name": "Dependencia DEM Test",
                    "abbreviation": "DEM",
                }
            )

        self.dep_jur = self.env["tmc.dependence"].search(
            [("name", "=", "Jurisdiccion ME Test")], limit=1
        )
        if not self.dep_jur:
            self.dep_jur = self.env["tmc.dependence"].create(
                {
                    "name": "Jurisdiccion ME Test",
                    "abbreviation": "JURME",
                }
            )

        self.dep_tmc = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "TMC")], limit=1
        )
        if not self.dep_tmc:
            self.dep_tmc = self.env["tmc.dependence"].create(
                {
                    "name": "TMC",
                    "abbreviation": "TMC",
                }
            )

        self.dep_mesa = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "ME")], limit=1
        )
        if not self.dep_mesa:
            self.dep_mesa = self.env["tmc.dependence"].create(
                {
                    "name": "Mesa de Entradas",
                    "abbreviation": "ME",
                }
            )

        self.current_year = str(fields.Date.today().year)

        # High number to avoid clashes with real data
        self.valid_vals = {
            "dependence_id": self.dep_dem.id,
            "document_type_id": self.doc_type_exp.id,
            "number": 99991,
            "period": self.current_year,
            "jurisdiction_dependence_id": self.dep_jur.id,
            "intake_date": fields.Date.today(),
            "date": fields.Date.today(),
        }

    def test_allowed_exp_root_topics(self):
        allowed = (
            self.env["tmc.document_exp"].create(self.valid_vals).allowed_exp_topic_ids
        )
        for xmlid in (
            "tmc_data.tmc_document_topic_licitacion",
            "tmc_data.tmc_document_topic_nota",
            "tmc_data.tmc_document_topic_contratacion_directa",
            "tmc_data.tmc_document_topic_concurso_precios",
        ):
            topic = self.env.ref(xmlid, raise_if_not_found=False)
            self.assertTrue(topic and topic in allowed, f"{xmlid} debe estar permitido")

    def test_document_date_cannot_pass_the_intake(self):
        self.valid_vals["date"] = "2020-01-10"
        self.valid_vals["intake_date"] = "2020-01-15"
        self.valid_vals["period"] = "2020"
        document_exp = self.env["tmc.document_exp"].create(self.valid_vals)
        with self.assertRaises(ValidationError):
            document_exp.document_id.write({"date": "2020-01-20"})

    def test_date_and_intake_move_together(self):
        self.valid_vals["date"] = "2020-01-10"
        self.valid_vals["intake_date"] = "2020-01-15"
        self.valid_vals["period"] = "2020"
        document_exp = self.env["tmc.document_exp"].create(self.valid_vals)
        document_exp.write({"date": "2020-01-20", "intake_date": "2020-01-25"})
        self.assertEqual(str(document_exp.date), "2020-01-20")

    def test_intake_cannot_pass_the_movements(self):
        self.valid_vals["date"] = "2020-01-10"
        self.valid_vals["intake_date"] = "2020-01-15"
        self.valid_vals["period"] = "2020"
        document_exp = self.env["tmc.document_exp"].create(self.valid_vals)
        document_exp.document_movement_ids.write({"date": "2020-01-16 12:00:00"})
        with self.assertRaises(ValidationError):
            document_exp.write({"intake_date": "2020-01-18"})

    def test_create_document_exp_basic(self):
        document_exp = self.env["tmc.document_exp"].create(self.valid_vals)

        self.assertTrue(document_exp.id)
        self.assertTrue(document_exp.document_id.id)
        self.assertEqual(document_exp.document_id.dependence_id, self.dep_dem)
        self.assertEqual(document_exp.document_id.number, 99991)
        self.assertEqual(document_exp.document_id.period, self.current_year)
        self.assertTrue(document_exp.is_valid)

    def test_create_generates_two_movements(self):
        document_exp = self.env["tmc.document_exp"].create(self.valid_vals)
        movements = document_exp.document_movement_ids

        self.assertEqual(len(movements), 2)

        origins = movements.mapped("origin_dependence_id")
        destinations = movements.mapped("destination_dependence_id")

        self.assertIn(self.dep_dem, origins)
        self.assertIn(self.dep_tmc, origins)
        self.assertIn(self.dep_tmc, destinations)
        self.assertIn(self.dep_mesa, destinations)
        self.assertNotIn(self.dep_jur, origins)

    def test_create_tmc_generates_one_movement(self):
        tmc_vals = dict(
            self.valid_vals,
            number=99992,
            dependence_id=self.dep_tmc.id,
            jurisdiction_dependence_id=self.dep_tmc.id,
            source_dependence_id=self.dep_mesa.id,
        )
        document_exp = self.env["tmc.document_exp"].create(tmc_vals)
        movements = document_exp.document_movement_ids

        self.assertEqual(len(movements), 1)
        mov = movements[0]
        self.assertEqual(mov.origin_dependence_id, self.dep_tmc)
        self.assertEqual(mov.destination_dependence_id, self.dep_mesa)

    def test_create_tmc_no_self_movement(self):
        tmc_vals = dict(
            self.valid_vals,
            number=99993,
            dependence_id=self.dep_tmc.id,
            jurisdiction_dependence_id=self.dep_tmc.id,
            source_dependence_id=self.dep_mesa.id,
        )
        document_exp = self.env["tmc.document_exp"].create(tmc_vals)
        self_movements = document_exp.document_movement_ids.filtered(
            lambda m: m.origin_dependence_id == m.destination_dependence_id
        )
        self.assertFalse(self_movements)

    def test_invalid_number_raises(self):
        vals_numero_invalido = dict(self.valid_vals, number=0)
        with self.assertRaises(UserError):
            self.env["tmc.document_exp"].create(vals_numero_invalido)

    def test_create_registers_in_raa(self):
        document_exp = self.env["tmc.document_exp"].create(self.valid_vals)
        raa = self.env["raa.registry_aa"].search(
            [("document_id", "=", document_exp.document_id.id)]
        )
        self.assertEqual(len(raa), 1)
        self.assertEqual(raa.document_id, document_exp.document_id)

    def test_unlink_cascades_to_tmc_document(self):
        document_exp = self.env["tmc.document_exp"].create(self.valid_vals)
        doc_id = document_exp.document_id.id
        document_exp.unlink()
        doc_still_exists = self.env["tmc.document"].search([("id", "=", doc_id)])
        self.assertFalse(doc_still_exists)

    def test_is_valid_false_without_jurisdiction(self):
        record = self.env["tmc.document_exp"].new(
            {
                "dependence_id": self.dep_dem.id,
                "document_type_id": self.doc_type_exp.id,
                "number": 1,
                "period": self.current_year,
            }
        )
        self.assertFalse(record.is_valid)

    def _create_dem_without_origin(self, number):
        """Create a DEM expediente with no jurisdiction or source."""
        vals = dict(self.valid_vals, number=number)
        vals.pop("jurisdiction_dependence_id", None)
        vals.pop("source_dependence_id", None)
        return self.env["tmc.document_exp"].create(vals)

    def _wire_classifier(self):
        """Create valid DEM jurisdictions, return (with_sub, source, without_sub)."""
        adm = self.env.ref("tmc_data.tmc_dependence_adm", raise_if_not_found=False)
        if not adm:
            self.fail("tmc_data.tmc_dependence_adm no disponible en esta DB")
        Dep = self.env["tmc.dependence"]
        Order = self.env["tmc.dependence_order"]
        current = [(4, current_classifier(self.env).id)]
        jur = Dep.create({"name": "Jur Con Sub Test", "abbreviation": "JURW"})
        Order.create(
            {
                "code": "TEST-JURW",
                "dependence_id": jur.id,
                "parent_id": adm.id,
                "classifier_ids": current,
            }
        )
        src = Dep.create({"name": "Source Test", "abbreviation": "SRCW"})
        Order.create(
            {
                "code": "TEST-SRCW",
                "dependence_id": src.id,
                "parent_id": jur.id,
                "classifier_ids": current,
            }
        )
        jur_nosub = Dep.create({"name": "Jur Sin Sub Test", "abbreviation": "JURN"})
        Order.create(
            {
                "code": "TEST-JURN",
                "dependence_id": jur_nosub.id,
                "parent_id": adm.id,
                "classifier_ids": current,
            }
        )
        return jur, src, jur_nosub

    def test_create_dem_without_origin_ok(self):
        exp = self._create_dem_without_origin(99994)
        self.assertFalse(exp.jurisdiction_dependence_id)
        self.assertFalse(exp.source_dependence_id)
        movements = exp.document_movement_ids
        self.assertEqual(len(movements), 2)
        self.assertIn(self.dep_dem, movements.mapped("origin_dependence_id"))
        self.assertIn(self.dep_mesa, movements.mapped("destination_dependence_id"))

    def test_set_origin_from_junco_sets_fields(self):
        jur, src, _ = self._wire_classifier()
        exp = self._create_dem_without_origin(99995)
        exp._set_origin_from_junco(jur.id, src.id)
        self.assertEqual(exp.jurisdiction_dependence_id, jur)
        self.assertEqual(exp.source_dependence_id, src)

    def test_set_origin_from_junco_source_optional(self):
        _, _, jur_nosub = self._wire_classifier()
        exp = self._create_dem_without_origin(99996)
        exp._set_origin_from_junco(jur_nosub.id)
        self.assertEqual(exp.jurisdiction_dependence_id, jur_nosub)
        self.assertFalse(exp.source_dependence_id)

    def test_set_origin_from_junco_non_dem_raises(self):
        tmc_vals = dict(
            self.valid_vals,
            number=99997,
            dependence_id=self.dep_tmc.id,
            jurisdiction_dependence_id=self.dep_tmc.id,
            source_dependence_id=self.dep_mesa.id,
        )
        exp = self.env["tmc.document_exp"].create(tmc_vals)
        with self.assertRaises(UserError):
            exp._set_origin_from_junco(self.dep_jur.id)

    def test_set_origin_from_junco_invalid_jurisdiction_raises(self):
        self._wire_classifier()
        exp = self._create_dem_without_origin(99998)
        bogus = self.env["tmc.dependence"].create(
            {"name": "Bogus Jur", "abbreviation": "BOGUS"}
        )
        with self.assertRaises(UserError):
            exp._set_origin_from_junco(bogus.id)

    def test_set_origin_from_junco_invalid_source_raises(self):
        jur, _, _ = self._wire_classifier()
        exp = self._create_dem_without_origin(99999)
        bogus_src = self.env["tmc.dependence"].create(
            {"name": "Bogus Src", "abbreviation": "BSRC"}
        )
        with self.assertRaises(UserError):
            exp._set_origin_from_junco(jur.id, bogus_src.id)

    def test_set_origin_from_junco_idempotent(self):
        jur, src, _ = self._wire_classifier()
        exp = self._create_dem_without_origin(99980)
        exp._set_origin_from_junco(jur.id, src.id)
        exp._set_origin_from_junco(jur.id, src.id)
        self.assertEqual(exp.jurisdiction_dependence_id, jur)
        self.assertEqual(exp.source_dependence_id, src)

    def _closed_classifier_order(self, jur):
        """Move the orders of a jurisdiction to a closed classifier."""
        closed = self.env["tmc.classifier"].create(
            {"kind": "institutional", "period": "2015", "due_date": "2015-06-30"}
        )
        orders = self.env["tmc.dependence_order"].search(
            [("dependence_id", "=", jur.id)]
        )
        orders.write({"classifier_ids": [(6, 0, [closed.id])]})
        self.assertFalse(any(orders.mapped("in_current_classifier")))

    def test_set_origin_from_junco_rejects_closed_classifier_jurisdiction(self):
        jur, _, jur_nosub = self._wire_classifier()
        self._closed_classifier_order(jur_nosub)
        exp = self._create_dem_without_origin(99979)
        self.assertNotIn(jur_nosub, exp.allowed_jurisdiction_ids)
        self.assertIn(jur, exp.allowed_jurisdiction_ids)
        with self.assertRaises(UserError):
            exp._set_origin_from_junco(jur_nosub.id)

    def test_set_origin_from_junco_unchanged_origin_survives_rollover(self):
        jur, src, _ = self._wire_classifier()
        exp = self._create_dem_without_origin(99978)
        exp._set_origin_from_junco(jur.id, src.id)
        self._closed_classifier_order(jur)
        self.assertTrue(exp._set_origin_from_junco(jur.id, src.id))
        self.assertEqual(exp.jurisdiction_dependence_id, jur)

    def test_set_origin_from_junco_callable_by_non_manager(self):
        jur, src, _ = self._wire_classifier()
        exp = self._create_dem_without_origin(99981)
        user = self.env["res.users"].create(
            {
                "name": "ME User Test",
                "login": "me_user_test",
                "group_ids": [(6, 0, [self.env.ref("me.group_user").id])],
            }
        )
        with self.assertRaises(AccessError):
            exp.with_user(user).write({"jurisdiction_dependence_id": jur.id})
        exp.with_user(user)._set_origin_from_junco(jur.id, src.id)
        exp.invalidate_recordset(["jurisdiction_dependence_id", "source_dependence_id"])
        self.assertEqual(exp.jurisdiction_dependence_id, jur)
        self.assertEqual(exp.source_dependence_id, src)

    def test_is_origin_complete_true(self):
        record = self.env["tmc.document_exp"].new(
            {
                "dependence_id": self.dep_dem.id,
                "number": 1,
                "period": self.current_year,
            }
        )
        self.assertTrue(record.is_origin_complete)

    def test_is_origin_complete_false_missing_number(self):
        record = self.env["tmc.document_exp"].new(
            {
                "dependence_id": self.dep_dem.id,
                "period": self.current_year,
            }
        )
        self.assertFalse(record.is_origin_complete)

    def test_is_origin_complete_false_missing_period(self):
        record = self.env["tmc.document_exp"].new(
            {
                "dependence_id": self.dep_dem.id,
                "number": 1,
            }
        )
        self.assertFalse(record.is_origin_complete)

    def test_is_origin_complete_false_missing_dependence(self):
        record = self.env["tmc.document_exp"].new(
            {
                "number": 1,
                "period": self.current_year,
            }
        )
        self.assertFalse(record.is_origin_complete)

    def test_intake_date_future_raises(self):
        future_date = fields.Date.today() + timedelta(days=1)
        vals = dict(self.valid_vals, number=99992, intake_date=future_date)
        with self.assertRaises(ValidationError):
            self.env["tmc.document_exp"].create(vals)

    def test_intake_date_accepts_later_year_than_period(self):
        later_year_date = date(2024, 1, 15)
        vals = dict(
            self.valid_vals,
            number=99993,
            period="2023",
            intake_date=later_year_date,
            date=date(2023, 12, 20),
        )
        document_exp = self.env["tmc.document_exp"].create(vals)
        self.assertEqual(document_exp.intake_date, later_year_date)

    def test_intake_date_before_period_raises(self):
        vals = dict(
            self.valid_vals,
            number=99986,
            period=str(date.today().year),
            intake_date=date(2024, 3, 10),
        )
        with self.assertRaises(ValidationError):
            self.env["tmc.document_exp"].create(vals)

    def test_intake_date_before_period_raises_on_write(self):
        document_exp = self.env["tmc.document_exp"].create(
            dict(self.valid_vals, number=99985, period=str(date.today().year))
        )
        with self.assertRaises(ValidationError):
            document_exp.write({"intake_date": date(2024, 3, 10)})

    def _future_date_in_period(self):
        future_date = fields.Date.today() + timedelta(days=1)
        if future_date.year != fields.Date.today().year:
            self.skipTest("No future date left in the current period")
        return future_date

    def test_document_date_future_raises(self):
        vals = dict(self.valid_vals, number=99987, date=self._future_date_in_period())
        with self.assertRaises(ValidationError):
            self.env["tmc.document_exp"].create(vals)

    def test_document_date_future_raises_on_write(self):
        document_exp = self.env["tmc.document_exp"].create(
            dict(self.valid_vals, number=99988)
        )
        with self.assertRaises(ValidationError):
            document_exp.write({"date": self._future_date_in_period()})

    def test_document_date_must_match_period(self):
        with self.assertRaises(UserError):
            self.env["tmc.document_exp"].create(
                dict(self.valid_vals, number=99989, date=date(2023, 5, 4))
            )

    def test_document_date_must_match_period_on_write(self):
        document_exp = self.env["tmc.document_exp"].create(
            dict(self.valid_vals, number=99981)
        )
        with self.assertRaises(UserError):
            document_exp.write({"date": date(2023, 5, 4)})

    def test_intake_date_before_document_date_raises(self):
        today = fields.Date.today()
        vals = dict(
            self.valid_vals,
            number=99984,
            date=today,
            intake_date=today - timedelta(days=5),
        )
        with self.assertRaises(ValidationError):
            self.env["tmc.document_exp"].create(vals)

    def test_intake_date_equal_to_document_date_ok(self):
        today = fields.Date.today()
        document_exp = self.env["tmc.document_exp"].create(
            dict(self.valid_vals, number=99983, date=today, intake_date=today)
        )
        self.assertEqual(document_exp.intake_date, today)

    def test_document_date_after_intake_raises_on_write(self):
        today = fields.Date.today()
        document_exp = self.env["tmc.document_exp"].create(
            dict(
                self.valid_vals,
                number=99982,
                date=today - timedelta(days=10),
                intake_date=today - timedelta(days=10),
            )
        )
        with self.assertRaises(ValidationError):
            document_exp.write({"date": today})

    def test_list_default_order_by_intake_desc(self):
        today = fields.Date.today()
        older = self.env["tmc.document_exp"].create(
            dict(
                self.valid_vals,
                number=99979,
                intake_date=today - timedelta(days=3),
                date=today - timedelta(days=3),
            )
        )
        newer = self.env["tmc.document_exp"].create(
            dict(self.valid_vals, number=99978, intake_date=today, date=today)
        )
        found = self.env["tmc.document_exp"].search(
            [("id", "in", [older.id, newer.id])]
        )
        self.assertEqual(
            found[0], newer, "el expediente de ingreso más reciente debe venir primero"
        )

    def test_intake_date_stored_correctly(self):
        today = fields.Date.today()
        document_exp = self.env["tmc.document_exp"].create(
            dict(self.valid_vals, number=99994, intake_date=today)
        )
        self.assertEqual(document_exp.intake_date, today)

    def test_computed_name_after_phase1_complete(self):
        record = self.env["tmc.document_exp"].new(
            {
                "dependence_id": self.dep_dem.id,
                "number": 42,
                "period": self.current_year,
            }
        )
        expected = f"EXP-{str(42).zfill(6)}-DEM/{self.current_year}"
        self.assertEqual(record.computed_name, expected)

    def test_computed_name_empty_when_phase1_incomplete(self):
        record = self.env["tmc.document_exp"].new(
            {
                "dependence_id": self.dep_dem.id,
                "number": 42,
            }
        )
        self.assertEqual(record.computed_name, "Unnamed Document")

    def test_tmc_has_thirteen_internal_dependences_in_classifier(self):
        dep_tmc = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "TMC")], limit=1
        )
        self.assertTrue(dep_tmc, "La dependencia TMC debe existir")

        internal_orders = self.env["tmc.dependence_order"].search(
            [
                ("parent_id", "=", dep_tmc.id),
                ("code", ">=", "1.13.02"),
                ("code", "<=", "1.13.14"),
            ]
        )
        self.assertEqual(
            len(internal_orders),
            13,
            f"Se esperan 13 dependencias internas de TMC, encontradas: {len(internal_orders)}",
        )

    def test_source_dependence_optional_on_create(self):
        document_exp = self.env["tmc.document_exp"].create(self.valid_vals)
        self.assertFalse(document_exp.source_dependence_id)

    def test_dependence_invalid_abbreviation_raises(self):
        dep_invalid = self.env["tmc.dependence"].create(
            {
                "name": "Dependencia Invalida Test",
                "abbreviation": "INV",
            }
        )
        vals = dict(self.valid_vals, number=99990, dependence_id=dep_invalid.id)
        with self.assertRaises(ValidationError):
            self.env["tmc.document_exp"].create(vals)

    def test_dependence_valid_abbreviations_accepted(self):
        dep_tmc = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "TMC")], limit=1
        )
        dep_cm = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "CM")], limit=1
        )
        if not dep_cm:
            dep_cm = self.env["tmc.dependence"].create(
                {
                    "name": "Concejo Municipal Test",
                    "abbreviation": "CM",
                }
            )

        for number, dep in [(99988, self.dep_dem), (99989, dep_tmc), (99987, dep_cm)]:
            exp = self.env["tmc.document_exp"].create(
                dict(self.valid_vals, number=number, dependence_id=dep.id)
            )
            self.assertTrue(exp.id)

    def test_tmc_internal_dependences_include_expected_abbreviations(self):
        dep_tmc = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "TMC")], limit=1
        )
        self.assertTrue(dep_tmc, "La dependencia TMC debe existir")

        internal_orders = self.env["tmc.dependence_order"].search(
            [
                ("parent_id", "=", dep_tmc.id),
                ("code", ">=", "1.13.02"),
                ("code", "<=", "1.13.14"),
            ]
        )
        found_abbreviations = set(internal_orders.mapped("dependence_id.abbreviation"))
        expected_abbreviations = {
            "ME",
            "VOC",
            "SEC",
            "FC",
            "CF",
            "DIC",
            "DAL",
            "DAT",
            "DCD",
            "DAF",
            "AFC",
            "ARCH",
            "LEG",
        }
        self.assertEqual(found_abbreviations, expected_abbreviations)


@tagged("post_install", "-at_install")
class TestSourceDependence(TransactionCase):
    """Source dependence and allowed sub-dependences."""

    def setUp(self):
        super().setUp()

        self.doc_type_exp = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        )
        if not self.doc_type_exp:
            self.doc_type_exp = self.env["tmc.document_type"].create(
                {
                    "name": "Expediente Test",
                    "abbreviation": "EXP",
                }
            )

        self.dep_dem = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "DEM")], limit=1
        )
        if not self.dep_dem:
            self.dep_dem = self.env["tmc.dependence"].create(
                {
                    "name": "Dependencia DEM Test",
                    "abbreviation": "DEM",
                }
            )

        self.dep_jur_test = self.env["tmc.dependence"].create(
            {
                "name": "Jurisdiccion Source Test",
                "abbreviation": "JSRC",
            }
        )
        self.dep_jur_alt = self.env["tmc.dependence"].create(
            {
                "name": "Jurisdiccion Alt Test",
                "abbreviation": "JALT",
            }
        )

        self.dep_child_a = self.env["tmc.dependence"].create(
            {
                "name": "Reparticion Child A",
                "abbreviation": "RCA",
            }
        )
        self.dep_child_b = self.env["tmc.dependence"].create(
            {
                "name": "Reparticion Child B",
                "abbreviation": "RCB",
            }
        )
        self.dep_unrelated = self.env["tmc.dependence"].create(
            {
                "name": "Reparticion Unrelated",
                "abbreviation": "RCU",
            }
        )

        classifier = current_classifier(self.env)
        self.env["tmc.dependence_order"].create(
            {
                "code": "9.99.01",
                "parent_id": self.dep_jur_test.id,
                "dependence_id": self.dep_child_a.id,
                "classifier_ids": [(4, classifier.id)],
            }
        )
        self.env["tmc.dependence_order"].create(
            {
                "code": "9.99.02",
                "parent_id": self.dep_jur_test.id,
                "dependence_id": self.dep_child_b.id,
                "classifier_ids": [(4, classifier.id)],
            }
        )

        self.current_year = str(fields.Date.today().year)

        self.base_vals = {
            "dependence_id": self.dep_dem.id,
            "document_type_id": self.doc_type_exp.id,
            "number": 99995,
            "period": self.current_year,
            "jurisdiction_dependence_id": self.dep_jur_test.id,
            "intake_date": fields.Date.today(),
            "date": fields.Date.today(),
            "source_dependence_id": self.dep_child_a.id,
        }

    def test_allowed_sub_dependence_ids_returns_children(self):
        document_exp = self.env["tmc.document_exp"].create(self.base_vals)
        self.assertIn(self.dep_child_a, document_exp.allowed_sub_dependence_ids)
        self.assertIn(self.dep_child_b, document_exp.allowed_sub_dependence_ids)
        self.assertNotIn(self.dep_unrelated, document_exp.allowed_sub_dependence_ids)

    def test_allowed_sub_dependence_ids_excludes_non_current_classifier(self):
        order = self.env["tmc.dependence_order"].create(
            {
                "code": "9.99.03",
                "parent_id": self.dep_jur_test.id,
                "dependence_id": self.dep_unrelated.id,
            }
        )
        self.assertFalse(order.in_current_classifier)
        document_exp = self.env["tmc.document_exp"].create(self.base_vals)
        self.assertIn(self.dep_child_a, document_exp.allowed_sub_dependence_ids)
        self.assertNotIn(self.dep_unrelated, document_exp.allowed_sub_dependence_ids)

    def test_allowed_sub_dependence_ids_empty_without_jurisdiction(self):
        record = self.env["tmc.document_exp"].new({})
        self.assertFalse(record.allowed_sub_dependence_ids)

    def test_source_dependence_cleared_on_jurisdiction_change(self):
        record = self.env["tmc.document_exp"].new(
            {
                "jurisdiction_dependence_id": self.dep_jur_test.id,
                "source_dependence_id": self.dep_child_a.id,
            }
        )
        self.assertEqual(record.source_dependence_id, self.dep_child_a)

        record.jurisdiction_dependence_id = self.dep_jur_alt
        record._onchange_jurisdiction_dependence()

        self.assertFalse(record.source_dependence_id)

    def test_create_with_source_dependence_persists(self):
        vals = dict(self.base_vals, source_dependence_id=self.dep_child_a.id)
        document_exp = self.env["tmc.document_exp"].create(vals)
        self.assertEqual(document_exp.source_dependence_id, self.dep_child_a)


@tagged("post_install", "-at_install")
class TestSecondaryTopics(TransactionCase):
    """Subtopic selection through secondary_topic_ids."""

    def setUp(self):
        super().setUp()

        self.doc_type_exp = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        )
        if not self.doc_type_exp:
            self.doc_type_exp = self.env["tmc.document_type"].create(
                {
                    "name": "Expediente Test",
                    "abbreviation": "EXP",
                }
            )

        self.dep_dem = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "DEM")], limit=1
        )
        if not self.dep_dem:
            self.dep_dem = self.env["tmc.dependence"].create(
                {
                    "name": "Dependencia DEM Test",
                    "abbreviation": "DEM",
                }
            )

        self.dep_jur = self.env["tmc.dependence"].create(
            {
                "name": "Jurisdiccion Topics Test",
                "abbreviation": "JTOP",
            }
        )

        self.topic_root = self.env["tmc.document_topic"].create(
            {
                "name": "Tema Raiz Test",
                "important": True,
            }
        )
        self.topic_sub = self.env["tmc.document_topic"].create(
            {
                "name": "Subtema Test A",
                "parent_id": self.topic_root.id,
            }
        )
        self.topic_root_no_sub = self.env["tmc.document_topic"].create(
            {
                "name": "Tema Sin Subtemas",
                "important": True,
            }
        )

        self.current_year = str(fields.Date.today().year)

        self.base_vals = {
            "dependence_id": self.dep_dem.id,
            "document_type_id": self.doc_type_exp.id,
            "number": 99996,
            "period": self.current_year,
            "jurisdiction_dependence_id": self.dep_jur.id,
            "intake_date": fields.Date.today(),
            "date": fields.Date.today(),
        }

    def test_create_without_secondary_topic_does_not_fail(self):
        document_exp = self.env["tmc.document_exp"].create(self.base_vals)
        self.assertFalse(document_exp.secondary_topic_ids)

    def test_create_with_secondary_topic_persists(self):
        vals = dict(
            self.base_vals,
            number=99997,
            main_topic_ids=[(4, self.topic_root.id)],
            secondary_topic_ids=[(4, self.topic_sub.id)],
        )
        document_exp = self.env["tmc.document_exp"].create(vals)
        self.assertIn(self.topic_sub, document_exp.secondary_topic_ids)

    def test_secondary_topic_filters_to_children_of_main(self):
        self.assertEqual(self.topic_sub.parent_id, self.topic_root)

    def test_onchange_main_topic_clears_unrelated_secondary(self):
        doc = self.env["tmc.document"].new(
            {
                "main_topic_ids": [(4, self.topic_root.id)],
                "secondary_topic_ids": [(4, self.topic_sub.id)],
            }
        )
        self.assertTrue(doc.secondary_topic_ids)

        doc.main_topic_ids = self.env["tmc.document_topic"]
        doc._onchange_main_topic_ids()

        self.assertFalse(doc.secondary_topic_ids)

    def test_secondary_topic_empty_when_no_subtopics_exist(self):
        record = self.env["tmc.document_exp"].new(
            {
                "main_topic_ids": [(4, self.topic_root_no_sub.id)],
            }
        )
        self.assertFalse(record.secondary_topic_ids)


@tagged("post_install", "-at_install")
class TestTopicProxyFields(TransactionCase):
    """Proxy fields main_topic_id and secondary_topic_id."""

    def setUp(self):
        super().setUp()

        self.doc_type_exp = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        )
        if not self.doc_type_exp:
            self.doc_type_exp = self.env["tmc.document_type"].create(
                {
                    "name": "Expediente Test",
                    "abbreviation": "EXP",
                }
            )

        self.dep_dem = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "DEM")], limit=1
        )
        if not self.dep_dem:
            self.dep_dem = self.env["tmc.dependence"].create(
                {
                    "name": "Dependencia DEM Test",
                    "abbreviation": "DEM",
                }
            )

        self.dep_jur = self.env["tmc.dependence"].create(
            {
                "name": "Jurisdiccion Proxy Test",
                "abbreviation": "JPXY",
            }
        )

        self.topic_root = self.env["tmc.document_topic"].create(
            {
                "name": "Tema Proxy Test",
                "important": True,
            }
        )
        self.topic_sub = self.env["tmc.document_topic"].create(
            {
                "name": "Subtema Proxy A",
                "parent_id": self.topic_root.id,
            }
        )
        self.topic_root_alt = self.env["tmc.document_topic"].create(
            {
                "name": "Tema Alt Proxy",
                "important": True,
            }
        )

        self.current_year = str(fields.Date.today().year)

        self.base_vals = {
            "dependence_id": self.dep_dem.id,
            "document_type_id": self.doc_type_exp.id,
            "number": 99998,
            "period": self.current_year,
            "jurisdiction_dependence_id": self.dep_jur.id,
            "intake_date": fields.Date.today(),
            "date": fields.Date.today(),
        }

    def test_main_topic_id_computes_from_main_topic_ids(self):
        document_exp = self.env["tmc.document_exp"].create(
            dict(
                self.base_vals,
                main_topic_ids=[(6, 0, [self.topic_root.id])],
            )
        )
        self.assertEqual(document_exp.main_topic_id, self.topic_root)

    def test_secondary_topic_id_computes_from_secondary_topic_ids(self):
        document_exp = self.env["tmc.document_exp"].create(
            dict(
                self.base_vals,
                number=99999,
                main_topic_ids=[(6, 0, [self.topic_root.id])],
                secondary_topic_ids=[(6, 0, [self.topic_sub.id])],
            )
        )
        self.assertEqual(document_exp.secondary_topic_id, self.topic_sub)

    def test_set_main_topic_id_writes_to_main_topic_ids(self):
        document_exp = self.env["tmc.document_exp"].create(self.base_vals)
        topic = self.env.ref("tmc_data.tmc_document_topic_concurso_precios")
        document_exp.main_topic_id = topic
        self.assertIn(topic, document_exp.main_topic_ids)

    def test_set_secondary_topic_id_writes_to_secondary_topic_ids(self):
        document_exp = self.env["tmc.document_exp"].create(
            dict(
                self.base_vals,
                main_topic_ids=[(6, 0, [self.topic_root.id])],
            )
        )
        document_exp.secondary_topic_id = self.topic_sub
        self.assertIn(self.topic_sub, document_exp.secondary_topic_ids)

    def test_onchange_main_topic_id_clears_secondary(self):
        record = self.env["tmc.document_exp"].new(
            {
                "main_topic_ids": [(4, self.topic_root.id)],
                "secondary_topic_ids": [(4, self.topic_sub.id)],
            }
        )
        self.assertTrue(record.secondary_topic_id)

        record.main_topic_id = self.topic_root_alt
        record._onchange_main_topic_id()

        self.assertFalse(record.secondary_topic_id)

    def test_secondary_topic_id_empty_when_no_main(self):
        record = self.env["tmc.document_exp"].new({})
        self.assertFalse(record.main_topic_id)
        self.assertFalse(record.secondary_topic_id)

    def test_allowed_exp_topic_ids_contains_licitacion_and_nota(self):
        record = self.env["tmc.document_exp"].new({})
        topic_names = record.allowed_exp_topic_ids.mapped("name")
        self.assertIn("Licitación", topic_names)
        self.assertIn("Nota", topic_names)

    def test_allowed_exp_topic_ids_excludes_other_root_topics(self):
        record = self.env["tmc.document_exp"].new({})
        self.assertNotIn(self.topic_root, record.allowed_exp_topic_ids)


@tagged("post_install", "-at_install")
class TestRequiredFields017(TransactionCase):
    """Required fields of the second form phase."""

    def setUp(self):
        super().setUp()

        self.doc_type_exp = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        )
        if not self.doc_type_exp:
            self.doc_type_exp = self.env["tmc.document_type"].create(
                {
                    "name": "Expediente Test",
                    "abbreviation": "EXP",
                }
            )

        self.dep_dem = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "DEM")], limit=1
        )
        if not self.dep_dem:
            self.dep_dem = self.env["tmc.dependence"].create(
                {
                    "name": "Dependencia DEM Test",
                    "abbreviation": "DEM",
                }
            )

        self.dep_jur_no_children = self.env["tmc.dependence"].create(
            {
                "name": "Jurisdiccion Sin Hijos 017",
                "abbreviation": "JSH017",
            }
        )

        self.dep_jur_with_children = self.env["tmc.dependence"].create(
            {
                "name": "Jurisdiccion Con Hijos 017",
                "abbreviation": "JCH017",
            }
        )
        self.dep_sub = self.env["tmc.dependence"].create(
            {
                "name": "Sub Dependencia 017",
                "abbreviation": "SUB017",
            }
        )
        self.env["tmc.dependence_order"].create(
            {
                "code": "9.98.01",
                "parent_id": self.dep_jur_with_children.id,
                "dependence_id": self.dep_sub.id,
                "classifier_ids": [(4, current_classifier(self.env).id)],
            }
        )

        self.topic_root = self.env["tmc.document_topic"].create(
            {
                "name": "Tema Root 017",
                "important": True,
            }
        )

        self.current_year = str(fields.Date.today().year)
        self.today = fields.Date.today()

        self.base_vals = {
            "dependence_id": self.dep_dem.id,
            "document_type_id": self.doc_type_exp.id,
            "number": 88890,
            "period": self.current_year,
            "jurisdiction_dependence_id": self.dep_jur_no_children.id,
            "intake_date": self.today,
            "date": self.today,
        }

    def test_create_without_date_raises(self):
        vals = dict(self.base_vals, number=88891)
        del vals["date"]
        with self.assertRaises(ValidationError):
            self.env["tmc.document_exp"].create(vals)

    def test_create_with_date_does_not_raise(self):
        exp = self.env["tmc.document_exp"].create(dict(self.base_vals, number=88892))
        self.assertTrue(exp.id)

    def test_date_persists_after_create(self):
        exp = self.env["tmc.document_exp"].create(dict(self.base_vals, number=88897))
        self.assertEqual(exp.date, self.today)

    def test_create_with_fojas_zero_does_not_raise(self):
        exp = self.env["tmc.document_exp"].create(
            dict(self.base_vals, number=88893, fojas=0)
        )
        self.assertTrue(exp.id)
        self.assertEqual(exp.fojas, 0)

    def test_create_jurisdiction_with_children_without_source_raises(self):
        vals = dict(
            self.base_vals,
            number=88894,
            jurisdiction_dependence_id=self.dep_jur_with_children.id,
        )
        with self.assertRaises(ValidationError):
            self.env["tmc.document_exp"].create(vals)

    def test_create_jurisdiction_without_children_no_source_does_not_raise(self):
        exp = self.env["tmc.document_exp"].create(dict(self.base_vals, number=88895))
        self.assertTrue(exp.id)
        self.assertFalse(exp.source_dependence_id)

    def test_create_jurisdiction_with_children_and_source_does_not_raise(self):
        exp = self.env["tmc.document_exp"].create(
            dict(
                self.base_vals,
                number=88896,
                jurisdiction_dependence_id=self.dep_jur_with_children.id,
                source_dependence_id=self.dep_sub.id,
            )
        )
        self.assertTrue(exp.id)
        self.assertEqual(exp.source_dependence_id, self.dep_sub)

    def test_main_topic_id_available_regardless_of_dependence(self):
        dep_tmc = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "TMC")], limit=1
        )
        dep_cm = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "CM")], limit=1
        )
        if not dep_cm:
            dep_cm = self.env["tmc.dependence"].create(
                {
                    "name": "Concejo Municipal Test",
                    "abbreviation": "CM",
                }
            )

        for dep in (self.dep_dem, dep_tmc, dep_cm):
            document_exp = self.env["tmc.document_exp"].create(
                dict(
                    self.base_vals,
                    dependence_id=dep.id,
                    main_topic_ids=[(6, 0, [self.topic_root.id])],
                )
            )
            self.assertEqual(
                document_exp.main_topic_id,
                self.topic_root,
                f"El tema debe ser seleccionable para dependencia {dep.abbreviation}",
            )


@tagged("post_install", "-at_install")
class TestDocumentTopicsTMC(TransactionCase):
    """Topics and subtopics that tmc_data defines for TMC."""

    def setUp(self):
        super().setUp()
        self.dep_tmc = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "TMC")], limit=1
        )

    def test_tmc_has_licitacion_and_nota_topics(self):
        self.assertTrue(self.dep_tmc, "La dependencia TMC debe existir")
        topic_names = self.dep_tmc.document_topic_ids.mapped("name")
        self.assertIn("Licitación", topic_names)
        self.assertIn("Nota", topic_names)

    def test_licitacion_subtopics_include_expected(self):
        licitacion = self.env["tmc.document_topic"].search(
            [("name", "=", "Licitación"), ("parent_id", "=", False)], limit=1
        )
        self.assertTrue(licitacion, "El tema raíz 'Licitación' debe existir")
        subtopic_names = licitacion.child_ids.mapped("name")
        for expected in (
            "Pública",
            "Privada",
            "Documentación",
            "Descargo",
            "Impugnación",
        ):
            self.assertIn(
                expected,
                subtopic_names,
                f"El subtema '{expected}' debe existir bajo Licitación",
            )

    def test_nota_subtopics_include_all_four(self):
        nota = self.env["tmc.document_topic"].search(
            [("name", "=", "Nota"), ("parent_id", "=", False)], limit=1
        )
        self.assertTrue(nota, "El tema raíz 'Nota' debe existir")
        subtopic_names = nota.child_ids.mapped("name")
        for expected in ("Externa", "Interna", "Originada en el TMC", "Informe"):
            self.assertIn(
                expected,
                subtopic_names,
                f"El subtema '{expected}' debe existir bajo Nota",
            )

    def test_nota_is_root_topic(self):
        nota = self.env["tmc.document_topic"].search(
            [("name", "=", "Nota"), ("parent_id", "=", False)], limit=1
        )
        self.assertTrue(nota, "El tema raíz 'Nota' debe existir sin parent")
        self.assertFalse(nota.parent_id)

    def test_nota_subtopics_have_nota_as_parent(self):
        nota = self.env["tmc.document_topic"].search(
            [("name", "=", "Nota"), ("parent_id", "=", False)], limit=1
        )
        self.assertTrue(nota)
        for subtopic_name in ("Externa", "Interna", "Originada en el TMC", "Informe"):
            subtopic = self.env["tmc.document_topic"].search(
                [("name", "=", subtopic_name), ("parent_id", "=", nota.id)], limit=1
            )
            self.assertTrue(
                subtopic,
                f"El subtema '{subtopic_name}' debe existir con parent_id = Nota",
            )


@tagged("post_install", "-at_install")
class TestFojasLock(TransactionCase):
    """Permission matrix and page count lock."""

    def setUp(self):
        super().setUp()

        self.doc_type_exp = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        )
        if not self.doc_type_exp:
            self.doc_type_exp = self.env["tmc.document_type"].create(
                {
                    "name": "Expediente Test",
                    "abbreviation": "EXP",
                }
            )

        self.dep_dem = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "DEM")], limit=1
        )
        if not self.dep_dem:
            self.dep_dem = self.env["tmc.dependence"].create(
                {
                    "name": "Dependencia DEM Test",
                    "abbreviation": "DEM",
                }
            )

        self.dep_jur = self.env["tmc.dependence"].create(
            {
                "name": "Jurisdiccion Fojas Lock Test",
                "abbreviation": "JFLK",
            }
        )

        self.current_year = str(fields.Date.today().year)
        self.today = fields.Date.today()

        self.document_exp = self.env["tmc.document_exp"].create(
            {
                "dependence_id": self.dep_dem.id,
                "document_type_id": self.doc_type_exp.id,
                "number": 66661,
                "period": self.current_year,
                "jurisdiction_dependence_id": self.dep_jur.id,
                "intake_date": self.today,
                "date": self.today,
                "fojas": 3,
            }
        )

        self.manager_user = (
            self.env["res.users"]
            .with_context(no_reset_password=True)
            .create(
                {
                    "name": "Gestor ME Test",
                    "login": "manager_fojas_lock_test@test.com",
                    "group_ids": [(6, 0, [self.env.ref("me.group_manager").id])],
                }
            )
        )

        self.operator_user = (
            self.env["res.users"]
            .with_context(no_reset_password=True)
            .create(
                {
                    "name": "Operador ME Test",
                    "login": "operator_fojas_lock_test@test.com",
                    "group_ids": [(6, 0, [self.env.ref("me.group_user").id])],
                }
            )
        )

    def test_create_with_fojas_works(self):
        self.assertEqual(self.document_exp.fojas, 3)

    def test_manager_can_write_fojas(self):
        self.document_exp.with_user(self.manager_user).write({"fojas": 10})
        self.assertEqual(self.document_exp.fojas, 10)

    def test_admin_can_write_fojas(self):
        self.document_exp.write({"fojas": 10})
        self.assertEqual(self.document_exp.fojas, 10)

    def test_manager_can_write_other_fields(self):
        self.document_exp.with_user(self.manager_user).write(
            {
                "document_object": "Referencia de prueba",
            }
        )
        self.assertEqual(self.document_exp.document_object, "Referencia de prueba")

    def test_operator_cannot_write_fojas(self):
        with self.assertRaises(AccessError):
            self.document_exp.with_user(self.operator_user).write({"fojas": 10})

    def _automatic_fojas(self):
        return self.document_exp.document_movement_ids.filtered("is_automatic").mapped(
            "fojas"
        )

    def test_fojas_correction_updates_both_automatic_movements(self):
        self.assertEqual(self._automatic_fojas(), [3, 3])
        self.document_exp.with_user(self.manager_user).write({"fojas": 10})
        self.assertEqual(self._automatic_fojas(), [10, 10])
        self.assertEqual(self.document_exp.current_fojas, 10)

    def test_fojas_correction_keeps_manual_movements(self):
        office = self.env["tmc.dependence"].create(
            {
                "name": "Oficina Fojas Corr Test",
                "abbreviation": "OFC",
                "is_internal": True,
            }
        )
        manual = self.env["me.document_movement"].create(
            {
                "document_exp_id": self.document_exp.id,
                "date": fields.Datetime.now(),
                "origin_dependence_id": self.env["tmc.dependence"]
                .search([("abbreviation", "=", "ME")], limit=1)
                .id,
                "destination_dependence_id": office.id,
                "fojas": 40,
                "user_id": self.manager_user.id,
            }
        )
        self.document_exp.with_user(self.manager_user).write({"fojas": 10})
        self.assertEqual(manual.fojas, 40)
        self.assertEqual(self._automatic_fojas(), [10, 10])
        self.assertEqual(self.document_exp.current_fojas, 40)

    def test_save_without_changing_fojas_does_not_rewrite_movements(self):
        auto = self.document_exp.document_movement_ids.filtered("is_automatic")
        auto.sudo().write({"fojas": 7})
        self.document_exp.with_user(self.manager_user).write(
            {"fojas": 3, "document_object": "Sin cambio de fojas"}
        )
        self.assertEqual(self._automatic_fojas(), [7, 7])

    def test_operator_still_cannot_change_fojas_or_movements_through_it(self):
        with self.assertRaises(AccessError):
            self.document_exp.with_user(self.operator_user).write({"fojas": 10})
        self.assertEqual(self._automatic_fojas(), [3, 3])

    def test_form_shows_intake_fojas_only_to_managers(self):
        Exp = self.env["tmc.document_exp"]
        manager_arch = Exp.with_user(self.manager_user).get_view(view_type="form")[
            "arch"
        ]
        operator_arch = Exp.with_user(self.operator_user).get_view(view_type="form")[
            "arch"
        ]
        self.assertIn("Intake Page Count", manager_arch)
        self.assertNotIn("Intake Page Count", operator_arch)

    def test_operator_can_create_document_exp(self):
        new_exp = (
            self.env["tmc.document_exp"]
            .with_user(self.operator_user)
            .create(
                {
                    "dependence_id": self.dep_dem.id,
                    "document_type_id": self.doc_type_exp.id,
                    "number": 77771,
                    "period": self.current_year,
                    "jurisdiction_dependence_id": self.dep_jur.id,
                    "intake_date": self.today,
                    "date": self.today,
                    "fojas": 5,
                }
            )
        )
        self.assertEqual(new_exp.fojas, 5)

    def test_operator_can_create_new_document_exp(self):
        new_exp = (
            self.env["tmc.document_exp"]
            .with_user(self.operator_user)
            .create(
                {
                    "dependence_id": self.dep_dem.id,
                    "document_type_id": self.doc_type_exp.id,
                    "number": 77772,
                    "period": self.current_year,
                    "jurisdiction_dependence_id": self.dep_jur.id,
                    "intake_date": self.today,
                    "date": self.today,
                    "fojas": 5,
                }
            )
        )
        self.assertEqual(new_exp.fojas, 5)

    def test_operator_cannot_edit_existing_document_exp(self):
        with self.assertRaises(AccessError):
            self.document_exp.with_user(self.operator_user).write(
                {"document_object": "Intento de edición"}
            )

    def test_operator_holder_can_create_new_movement(self):
        self.document_exp.sudo().document_movement_ids.sorted("id")[
            -1
        ].user_id = self.operator_user
        dep_me = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "ME")], limit=1
        )
        dep_dest = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "DAF")], limit=1
        )
        if not dep_dest:
            dep_dest = dep_me
        movement = (
            self.env["me.document_movement"]
            .with_user(self.operator_user)
            .create(
                {
                    "document_exp_id": self.document_exp.id,
                    "date": fields.Datetime.now(),
                    "origin_dependence_id": dep_me.id if dep_me else self.dep_dem.id,
                    "destination_dependence_id": dep_dest.id
                    if dep_dest
                    else self.dep_dem.id,
                    "fojas": 3,
                }
            )
        )
        self.assertTrue(movement.id)

    def test_operator_cannot_edit_existing_movement(self):
        existing_movement = self.document_exp.document_movement_ids[:1]
        self.assertTrue(
            existing_movement,
            "El expediente debe tener al menos un movimiento automático",
        )
        with self.assertRaises(AccessError):
            existing_movement.with_user(self.operator_user).write({"fojas": 99})

    def test_create_in_progress_flag_allows_internal_write(self):
        self.document_exp.with_user(self.operator_user).with_context(
            me_create_in_progress=CREATE_IN_PROGRESS
        ).write({"fojas": 99})
        self.document_exp.invalidate_recordset(["fojas"])
        self.assertEqual(self.document_exp.fojas, 99)

        with self.assertRaises(AccessError):
            self.document_exp.with_user(self.operator_user).write({"fojas": 10})

    def test_operator_write_delegated_fields_during_create_flow(self):
        self.document_exp.with_user(self.operator_user).with_context(
            me_create_in_progress=CREATE_IN_PROGRESS
        ).write({"document_object": "Referencia asignada durante alta"})
        self.document_exp.invalidate_recordset(["document_object"])
        self.assertEqual(
            self.document_exp.document_object, "Referencia asignada durante alta"
        )

    def test_operator_cannot_write_delegated_fields_without_flag(self):
        with self.assertRaises(AccessError):
            self.document_exp.with_user(self.operator_user).write(
                {"document_object": "Intento directo"}
            )

    def test_manager_can_write_delegated_fields_without_flag(self):
        self.document_exp.with_user(self.manager_user).write(
            {"document_object": "Edición de manager"}
        )
        self.document_exp.invalidate_recordset(["document_object"])
        self.assertEqual(self.document_exp.document_object, "Edición de manager")

    def test_operator_create_with_main_topic_id(self):
        topic = self.env.ref(
            "tmc_data.tmc_document_topic_contratacion_directa", raise_if_not_found=False
        )
        if not topic:
            topic = self.env["tmc.document_topic"].create(
                {
                    "name": "Topic Test Operator Create",
                }
            )
        new_exp = (
            self.env["tmc.document_exp"]
            .with_user(self.operator_user)
            .create(
                {
                    "dependence_id": self.dep_dem.id,
                    "document_type_id": self.doc_type_exp.id,
                    "number": 77774,
                    "period": self.current_year,
                    "jurisdiction_dependence_id": self.dep_jur.id,
                    "intake_date": self.today,
                    "date": self.today,
                    "fojas": 2,
                    "main_topic_id": topic.id,
                }
            )
        )
        self.assertEqual(new_exp.main_topic_id.id, topic.id)

    def test_operator_create_with_secondary_topic_id(self):
        parent_topic = self.env.ref("tmc_data.tmc_document_topic_licitacion")
        child_topic = self.env.ref("tmc_data.tmc_document_topic_licitacion_publica")
        new_exp = (
            self.env["tmc.document_exp"]
            .with_user(self.operator_user)
            .create(
                {
                    "dependence_id": self.dep_dem.id,
                    "document_type_id": self.doc_type_exp.id,
                    "number": 77775,
                    "period": self.current_year,
                    "jurisdiction_dependence_id": self.dep_jur.id,
                    "intake_date": self.today,
                    "date": self.today,
                    "fojas": 2,
                    "main_topic_id": parent_topic.id,
                    "secondary_topic_id": child_topic.id,
                }
            )
        )
        self.assertEqual(new_exp.secondary_topic_id.id, child_topic.id)

    def test_operator_cannot_edit_main_topic_on_existing(self):
        topic = self.env.ref(
            "tmc_data.tmc_document_topic_licitacion", raise_if_not_found=False
        )
        if not topic:
            topic = self.env["tmc.document_topic"].create({"name": "Topic Block Test"})
        with self.assertRaises(AccessError):
            self.document_exp.with_user(self.operator_user).write(
                {"main_topic_id": topic.id}
            )

    def test_manager_can_edit_main_topic_on_existing(self):
        topic = self.env.ref(
            "tmc_data.tmc_document_topic_contratacion_directa", raise_if_not_found=False
        )
        if not topic:
            topic = self.env["tmc.document_topic"].create(
                {"name": "Topic Manager Test"}
            )
        self.document_exp.with_user(self.manager_user).write(
            {"main_topic_id": topic.id}
        )
        self.document_exp.invalidate_recordset(["main_topic_id", "main_topic_ids"])
        self.assertEqual(self.document_exp.main_topic_id.id, topic.id)

    def test_clear_main_topic_id_does_not_raise(self):
        topic = self.env.ref(
            "tmc_data.tmc_document_topic_contratacion_directa", raise_if_not_found=False
        )
        if not topic:
            topic = self.env["tmc.document_topic"].create(
                {"name": "Clear Main Topic Test"}
            )
        self.document_exp.with_user(self.manager_user).write(
            {"main_topic_id": topic.id}
        )
        self.document_exp.with_user(self.manager_user).write({"main_topic_id": False})
        self.document_exp.invalidate_recordset(["main_topic_id", "main_topic_ids"])
        self.assertFalse(self.document_exp.main_topic_id)

    def test_clear_secondary_topic_id_does_not_raise(self):
        parent_topic = self.env.ref("tmc_data.tmc_document_topic_concurso_precios")
        child_topic = self.env["tmc.document_topic"].create(
            {
                "name": "Clear Secondary Child",
                "parent_id": parent_topic.id,
            }
        )
        self.document_exp.with_user(self.manager_user).write(
            {
                "main_topic_id": parent_topic.id,
                "secondary_topic_id": child_topic.id,
            }
        )
        self.document_exp.with_user(self.manager_user).write(
            {"secondary_topic_id": False}
        )
        self.document_exp.invalidate_recordset(
            ["secondary_topic_id", "secondary_topic_ids"]
        )
        self.assertFalse(self.document_exp.secondary_topic_id)

    def test_manager_can_create_and_edit_without_tmc_manual_assignment(self):
        new_exp = (
            self.env["tmc.document_exp"]
            .with_user(self.manager_user)
            .create(
                {
                    "dependence_id": self.dep_dem.id,
                    "document_type_id": self.doc_type_exp.id,
                    "number": 88881,
                    "period": self.current_year,
                    "jurisdiction_dependence_id": self.dep_jur.id,
                    "intake_date": self.today,
                    "date": self.today,
                    "fojas": 2,
                }
            )
        )
        new_exp.with_user(self.manager_user).write({"document_object": "Test objeto"})
        self.assertEqual(new_exp.document_object, "Test objeto")


@tagged("post_install", "-at_install")
class TestJurisdictionConditional012(TransactionCase):
    """Conditional jurisdiction and source dependence."""

    def setUp(self):
        super().setUp()

        self.doc_type_exp = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        )
        if not self.doc_type_exp:
            self.doc_type_exp = self.env["tmc.document_type"].create(
                {
                    "name": "Expediente Test",
                    "abbreviation": "EXP",
                }
            )

        self.dep_dem = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "DEM")], limit=1
        )
        if not self.dep_dem:
            self.dep_dem = self.env["tmc.dependence"].create(
                {
                    "name": "Departamento Ejecutivo Test",
                    "abbreviation": "DEM",
                }
            )

        self.dep_tmc = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "TMC")], limit=1
        )
        if not self.dep_tmc:
            self.dep_tmc = self.env["tmc.dependence"].create(
                {
                    "name": "TMC Test",
                    "abbreviation": "TMC",
                }
            )

        self.dep_cm = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "CM")], limit=1
        )
        if not self.dep_cm:
            self.dep_cm = self.env["tmc.dependence"].create(
                {
                    "name": "Concejo Municipal Test",
                    "abbreviation": "CM",
                }
            )

        self.dep_mesa = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "ME")], limit=1
        )
        if not self.dep_mesa:
            self.dep_mesa = self.env["tmc.dependence"].create(
                {
                    "name": "Mesa de Entradas Test",
                    "abbreviation": "ME",
                }
            )

        self.dep_jur_test = self.env["tmc.dependence"].create(
            {
                "name": "Jurisdiccion 012 Test",
                "abbreviation": "J012",
            }
        )

        self.current_year = str(fields.Date.today().year)
        self.today = fields.Date.today()

    def _make_vals(self, number, dep_id, **extra):
        vals = {
            "dependence_id": dep_id,
            "document_type_id": self.doc_type_exp.id,
            "number": number,
            "period": self.current_year,
            "intake_date": self.today,
            "date": self.today,
        }
        vals.update(extra)
        return vals

    def test_allowed_jurisdiction_ids_includes_major_bodies(self):
        record = self.env["tmc.document_exp"].new({})
        jur_ids = record.allowed_jurisdiction_ids
        abbrs = jur_ids.mapped("abbreviation")
        self.assertIn("DEM", abbrs)
        self.assertIn("TMC", abbrs)
        self.assertIn("CM", abbrs)
        self.assertGreater(len(jur_ids), 3)

    def test_create_tmc_auto_assigns_jurisdiction(self):
        exp = self.env["tmc.document_exp"].create(
            self._make_vals(55552, self.dep_tmc.id)
        )
        self.assertEqual(exp.jurisdiction_dependence_id, self.dep_tmc)

    def test_create_cm_auto_assigns_jurisdiction(self):
        exp = self.env["tmc.document_exp"].create(
            self._make_vals(55553, self.dep_cm.id)
        )
        self.assertEqual(exp.jurisdiction_dependence_id, self.dep_cm)

    def test_create_cm_generates_cm_tmc_and_tmc_me_movements(self):
        exp = self.env["tmc.document_exp"].create(
            self._make_vals(55554, self.dep_cm.id)
        )
        movements = exp.document_movement_ids
        self.assertEqual(len(movements), 2)
        origins = movements.mapped("origin_dependence_id")
        destinations = movements.mapped("destination_dependence_id")
        self.assertIn(self.dep_cm, origins)
        self.assertIn(self.dep_tmc, destinations)
        self.assertIn(self.dep_tmc, origins)
        self.assertIn(self.dep_mesa, destinations)

    def test_create_dem_without_jurisdiction_succeeds(self):
        exp = self.env["tmc.document_exp"].create(
            self._make_vals(55555, self.dep_dem.id)
        )
        self.assertTrue(exp.id)
        self.assertFalse(exp.jurisdiction_dependence_id)

    def test_create_dem_with_jurisdiction_succeeds(self):
        exp = self.env["tmc.document_exp"].create(
            self._make_vals(
                55556, self.dep_dem.id, jurisdiction_dependence_id=self.dep_jur_test.id
            )
        )
        self.assertEqual(exp.jurisdiction_dependence_id, self.dep_jur_test)

    def test_onchange_dependence_tmc_sets_jurisdiction(self):
        record = self.env["tmc.document_exp"].new(
            {
                "dependence_id": self.dep_tmc.id,
            }
        )
        record._onchange_dependence()
        self.assertEqual(record.jurisdiction_dependence_id, self.dep_tmc)

    def test_onchange_dependence_tmc_to_dem_clears_jurisdiction(self):
        record = self.env["tmc.document_exp"].new(
            {
                "dependence_id": self.dep_tmc.id,
                "jurisdiction_dependence_id": self.dep_tmc.id,
            }
        )
        record.dependence_id = self.dep_dem
        record._onchange_dependence()
        self.assertFalse(record.jurisdiction_dependence_id)


@tagged("post_install", "-at_install")
class TestHasReentry021(TransactionCase):
    """Detection of institutional reentry."""

    def setUp(self):
        super().setUp()

        self.doc_type_exp = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        )
        if not self.doc_type_exp:
            self.doc_type_exp = self.env["tmc.document_type"].create(
                {
                    "name": "Expediente Test",
                    "abbreviation": "EXP",
                }
            )

        self.dep_dem = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "DEM")], limit=1
        )
        if not self.dep_dem:
            self.dep_dem = self.env["tmc.dependence"].create(
                {
                    "name": "Dependencia DEM Test",
                    "abbreviation": "DEM",
                }
            )

        self.dep_int = self.env["tmc.dependence"].create(
            {
                "name": "Dependencia Interna 021 Test",
                "abbreviation": "INT021",
                "is_internal": True,
            }
        )

        self.dep_ext = self.env["tmc.dependence"].create(
            {
                "name": "Dependencia Externa 021 Test",
                "abbreviation": "EXT021",
                "is_internal": False,
            }
        )

        self.dep_jur = self.env["tmc.dependence"].create(
            {
                "name": "Jurisdiccion 021 Test",
                "abbreviation": "J021",
            }
        )

        self.today = fields.Date.today()
        self.now = fields.Datetime.now()
        self.current_year = str(self.today.year)

    def _make_document_exp(self, number):
        return self.env["tmc.document_exp"].create(
            {
                "dependence_id": self.dep_dem.id,
                "document_type_id": self.doc_type_exp.id,
                "number": number,
                "period": self.current_year,
                "jurisdiction_dependence_id": self.dep_jur.id,
                "intake_date": self.today,
                "date": self.today,
            }
        )

    def _add_movement(self, exp, origin, destination):
        return self.env["me.document_movement"].create(
            {
                "document_exp_id": exp.id,
                "date": self.now,
                "origin_dependence_id": origin.id,
                "destination_dependence_id": destination.id,
            }
        )

    def test_secretaria_vocalia_is_internal(self):
        sec = self.env.ref("tmc_data.tmc_dependence_sec", raise_if_not_found=False)
        if not sec:
            self.fail("Secretaría de Vocalía no disponible en esta DB")
        self.assertTrue(sec.is_internal)

    def test_contadores_fiscales_is_internal(self):
        cf = self.env.ref("tmc_data.tmc_dependence_cf", raise_if_not_found=False)
        if not cf:
            self.fail("Contadores Fiscales no disponible en esta DB")
        self.assertTrue(cf.is_internal)

    def test_pass_through_secretaria_vocalia_is_not_reentry(self):
        r = self.env.ref
        dcd = r("tmc_data.tmc_dependence_dcd", raise_if_not_found=False)
        sec = r("tmc_data.tmc_dependence_sec", raise_if_not_found=False)
        voc = r("tmc_data.tmc_dependence_voc", raise_if_not_found=False)
        if not (dcd and sec and voc):
            self.fail("Dependencias del Tribunal no disponibles en esta DB")
        exp = self._make_document_exp(33010)
        exp.document_movement_ids.unlink()
        self._add_movement(exp, dcd, sec)
        self._add_movement(exp, sec, voc)
        self.assertFalse(exp.has_reentry)

    def test_no_movements_has_no_reentry(self):
        exp = self._make_document_exp(33001)
        exp.document_movement_ids.unlink()
        self.assertFalse(exp.has_reentry)

    def test_only_internal_movements_no_reentry(self):
        exp = self._make_document_exp(33002)
        for mov in exp.document_movement_ids:
            mov.destination_dependence_id.is_internal = True
        self.assertFalse(exp.has_reentry)

    def test_exit_without_reentry_is_false(self):
        exp = self._make_document_exp(33003)
        exp.document_movement_ids.unlink()
        self._add_movement(exp, self.dep_int, self.dep_ext)
        self.assertFalse(exp.has_reentry)

    def test_exit_followed_by_reentry_is_true(self):
        exp = self._make_document_exp(33004)
        exp.document_movement_ids.unlink()
        self._add_movement(exp, self.dep_int, self.dep_ext)
        self._add_movement(exp, self.dep_ext, self.dep_int)
        self.assertTrue(exp.has_reentry)

    def test_internal_before_exit_does_not_count(self):
        exp = self._make_document_exp(33005)
        exp.document_movement_ids.unlink()
        self._add_movement(exp, self.dep_ext, self.dep_int)
        self._add_movement(exp, self.dep_int, self.dep_ext)
        self.assertFalse(exp.has_reentry)

    def test_multiple_exits_then_reentry_is_true(self):
        exp = self._make_document_exp(33006)
        exp.document_movement_ids.unlink()
        self._add_movement(exp, self.dep_int, self.dep_ext)
        self._add_movement(exp, self.dep_ext, self.dep_ext)
        self._add_movement(exp, self.dep_ext, self.dep_int)
        self.assertTrue(exp.has_reentry)

    def test_is_internal_change_triggers_recompute(self):
        exp = self._make_document_exp(33007)
        exp.document_movement_ids.unlink()
        self._add_movement(exp, self.dep_int, self.dep_ext)
        self._add_movement(exp, self.dep_ext, self.dep_int)
        self.assertTrue(exp.has_reentry)

        self.dep_ext.is_internal = True
        exp.invalidate_recordset(["has_reentry"])
        exp._compute_has_reentry()
        self.assertFalse(exp.has_reentry)


@tagged("post_install", "-at_install")
class TestSearchFilters022023024(TransactionCase):
    """Search filters: location, Licitación and TMC origin."""

    def setUp(self):
        super().setUp()

        self.doc_type_exp = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        )
        if not self.doc_type_exp:
            self.doc_type_exp = self.env["tmc.document_type"].create(
                {
                    "name": "Expediente Test",
                    "abbreviation": "EXP",
                }
            )

        self.dep_dem = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "DEM")], limit=1
        )
        if not self.dep_dem:
            self.dep_dem = self.env["tmc.dependence"].create(
                {
                    "name": "DEM Test",
                    "abbreviation": "DEM",
                }
            )

        self.dep_tmc = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "TMC")], limit=1
        )
        if not self.dep_tmc:
            self.dep_tmc = self.env["tmc.dependence"].create(
                {
                    "name": "TMC Test",
                    "abbreviation": "TMC",
                }
            )

        self.dep_int = self.env["tmc.dependence"].create(
            {
                "name": "Dependencia Interna 022 Test",
                "abbreviation": "INT022",
                "is_internal": True,
            }
        )
        self.dep_ext = self.env["tmc.dependence"].create(
            {
                "name": "Dependencia Externa 022 Test",
                "abbreviation": "EXT022",
                "is_internal": False,
            }
        )

        self.dep_jur = self.env["tmc.dependence"].create(
            {
                "name": "Jurisdiccion 022 Test",
                "abbreviation": "J022",
            }
        )

        self.today = fields.Date.today()
        self.now = fields.Datetime.now()
        self.current_year = str(self.today.year)

    def _make_document_exp(self, number, dependence=None):
        dep = dependence or self.dep_dem
        return self.env["tmc.document_exp"].create(
            {
                "dependence_id": dep.id,
                "document_type_id": self.doc_type_exp.id,
                "number": number,
                "period": self.current_year,
                "jurisdiction_dependence_id": self.dep_jur.id,
                "intake_date": self.today,
                "date": self.today,
            }
        )

    def _add_movement(self, exp, origin, destination):
        return self.env["me.document_movement"].create(
            {
                "document_exp_id": exp.id,
                "date": self.now,
                "origin_dependence_id": origin.id,
                "destination_dependence_id": destination.id,
            }
        )

    def test_no_movements_is_not_currently_internal(self):
        exp = self._make_document_exp(34001)
        exp.document_movement_ids.unlink()
        self.assertFalse(exp.is_currently_internal)

    def test_last_movement_to_internal_is_true(self):
        exp = self._make_document_exp(34002)
        exp.document_movement_ids.unlink()
        self._add_movement(exp, self.dep_int, self.dep_ext)
        self._add_movement(exp, self.dep_ext, self.dep_int)
        self.assertTrue(exp.is_currently_internal)

    def test_last_movement_to_external_is_false(self):
        exp = self._make_document_exp(34003)
        exp.document_movement_ids.unlink()
        self._add_movement(exp, self.dep_ext, self.dep_int)
        self._add_movement(exp, self.dep_int, self.dep_ext)
        self.assertFalse(exp.is_currently_internal)

    def test_only_automatic_movements_last_destination_internal(self):
        exp = self._make_document_exp(34004)
        last_auto = exp.document_movement_ids.sorted("id")[-1:]
        if last_auto:
            last_auto.destination_dependence_id.is_internal = True
        self.assertTrue(exp.is_currently_internal)

    def test_is_currently_internal_updates_on_new_movement(self):
        exp = self._make_document_exp(34005)
        exp.document_movement_ids.unlink()
        self._add_movement(exp, self.dep_int, self.dep_int)
        self.assertTrue(exp.is_currently_internal)

        self._add_movement(exp, self.dep_int, self.dep_ext)
        self.assertFalse(exp.is_currently_internal)

    def test_no_topic_is_not_licitacion(self):
        exp = self._make_document_exp(34010)
        self.assertFalse(exp.is_licitacion)

    def test_unclassified_filter_finds_topicless(self):
        sin_tema = self._make_document_exp(34901)
        con_tema = self._make_document_exp(34902)
        topic = self.env["tmc.document_topic"].create(
            {"name": "Tema Test Unclassified"}
        )
        con_tema.write({"main_topic_ids": [(6, 0, [topic.id])]})
        found = self.env["tmc.document_exp"].search(
            [("id", "in", [sin_tema.id, con_tema.id]), ("main_topic_ids", "=", False)]
        )
        self.assertEqual(found, sin_tema)

    def test_licitacion_topic_sets_is_licitacion(self):
        licitacion = self.env.ref(
            "tmc_data.tmc_document_topic_licitacion", raise_if_not_found=False
        )
        publica = self.env.ref(
            "tmc_data.tmc_document_topic_licitacion_publica", raise_if_not_found=False
        )
        if not (licitacion and publica):
            self.fail("temas de licitación de tmc_data no disponibles")
        exp = self._make_document_exp(34011)
        exp.write(
            {
                "main_topic_ids": [(6, 0, [licitacion.id])],
                "secondary_topic_ids": [(6, 0, [publica.id])],
            }
        )
        self.assertTrue(exp.is_licitacion)

    def test_other_topic_is_not_licitacion(self):
        nota = self.env.ref(
            "tmc_data.tmc_document_topic_nota", raise_if_not_found=False
        )
        if not nota:
            self.fail("tmc_data.tmc_document_topic_nota not found")
        exp = self._make_document_exp(34012)
        exp.main_topic_ids = [(6, 0, [nota.id])]
        self.assertFalse(exp.is_licitacion)

    def test_origin_tmc_appears_in_tmc_filter(self):
        exp_tmc = self.env["tmc.document_exp"].create(
            {
                "dependence_id": self.dep_tmc.id,
                "document_type_id": self.doc_type_exp.id,
                "number": 34020,
                "period": self.current_year,
                "jurisdiction_dependence_id": self.dep_tmc.id,
                "intake_date": self.today,
                "date": self.today,
            }
        )
        result = self.env["tmc.document_exp"].search(
            [
                ("dependence_id.abbreviation", "=", "TMC"),
                ("id", "=", exp_tmc.id),
            ]
        )
        self.assertEqual(result, exp_tmc)

    def test_origin_dem_excluded_from_tmc_filter(self):
        exp_dem = self._make_document_exp(34021, dependence=self.dep_dem)
        result = self.env["tmc.document_exp"].search(
            [
                ("dependence_id.abbreviation", "=", "TMC"),
                ("id", "=", exp_dem.id),
            ]
        )
        self.assertFalse(result)

    def test_tmc_filter_does_not_confuse_current_location_with_origin(self):
        exp_dem = self._make_document_exp(34022, dependence=self.dep_dem)
        exp_dem.document_movement_ids.unlink()
        self._add_movement(exp_dem, self.dep_ext, self.dep_int)
        self.assertTrue(exp_dem.is_currently_internal)
        result = self.env["tmc.document_exp"].search(
            [
                ("dependence_id.abbreviation", "=", "TMC"),
                ("id", "=", exp_dem.id),
            ]
        )
        self.assertFalse(result)


@tagged("post_install", "-at_install")
class TestArchivoDependence025(TransactionCase):
    """The Archive dependence as a movement destination."""

    def setUp(self):
        super().setUp()

        self.doc_type_exp = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        )
        if not self.doc_type_exp:
            self.doc_type_exp = self.env["tmc.document_type"].create(
                {
                    "name": "Expediente Test",
                    "abbreviation": "EXP",
                }
            )

        self.dep_dem = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "DEM")], limit=1
        )
        if not self.dep_dem:
            self.dep_dem = self.env["tmc.dependence"].create(
                {
                    "name": "DEM Test",
                    "abbreviation": "DEM",
                }
            )

        self.dep_arch = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "ARCH")], limit=1
        )

        self.dep_ext = self.env["tmc.dependence"].create(
            {
                "name": "Dependencia Externa 025 Test",
                "abbreviation": "EXT025",
                "is_internal": False,
            }
        )
        self.dep_int = self.env["tmc.dependence"].create(
            {
                "name": "Dependencia Interna 025 Test",
                "abbreviation": "INT025",
                "is_internal": True,
            }
        )
        self.dep_int2 = self.env["tmc.dependence"].create(
            {
                "name": "Dependencia Interna 025 Test B",
                "abbreviation": "INT25B",
                "is_internal": True,
            }
        )

        self.dep_jur = self.env["tmc.dependence"].create(
            {
                "name": "Jurisdiccion 025 Test",
                "abbreviation": "J025",
            }
        )

        self.today = fields.Date.today()
        self.now = fields.Datetime.now()
        self.current_year = str(self.today.year)

    def _make_document_exp(self, number):
        return self.env["tmc.document_exp"].create(
            {
                "dependence_id": self.dep_dem.id,
                "document_type_id": self.doc_type_exp.id,
                "number": number,
                "period": self.current_year,
                "jurisdiction_dependence_id": self.dep_jur.id,
                "intake_date": self.today,
                "date": self.today,
            }
        )

    def _add_movement(self, exp, origin, destination=None, movement_type="transfer"):
        return self.env["me.document_movement"].create(
            {
                "document_exp_id": exp.id,
                "date": self.now,
                "origin_dependence_id": origin.id,
                "destination_dependence_id": destination.id if destination else False,
                "movement_type": movement_type,
            }
        )

    def test_archivo_dependence_exists(self):
        self.assertTrue(
            self.dep_arch, "La dependencia ARCH debe existir en el clasificador"
        )
        self.assertEqual(self.dep_arch.name, "Archivo")

    def test_archivo_is_internal(self):
        self.assertTrue(self.dep_arch, "La dependencia ARCH debe existir")
        self.assertTrue(self.dep_arch.is_internal)

    def test_archivo_is_child_of_tmc_in_classifier(self):
        self.assertTrue(self.dep_arch, "La dependencia ARCH debe existir")
        dep_tmc = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "TMC")], limit=1
        )
        order = self.env["tmc.dependence_order"].search(
            [
                ("dependence_id", "=", self.dep_arch.id),
            ],
            limit=1,
        )
        self.assertTrue(order, "ARCH debe tener entrada en tmc.dependence_order")
        self.assertEqual(order.code, "1.13.13")
        self.assertEqual(order.parent_id, dep_tmc)

    def test_archivo_not_accepted_as_transfer_destination(self):
        exp = self._make_document_exp(35001)
        exp.document_movement_ids.unlink()
        with self.assertRaises(ValidationError):
            self._add_movement(exp, self.dep_dem, self.dep_arch)

    def test_classifier_node_not_accepted_as_transfer_destination(self):
        node = self.env.ref("tmc_data.tmc_dependence_tmc_sub")
        exp = self._make_document_exp(35009)
        exp.document_movement_ids.unlink()
        with self.assertRaises(ValidationError):
            self._add_movement(exp, self.dep_dem, node)

    def test_destination_domain_excludes_non_offices(self):
        domain = self.env["me.document_movement"]._destination_domain()
        offered = self.env["tmc.dependence"].search(domain)
        node = self.env.ref("tmc_data.tmc_dependence_tmc_sub")
        self.assertNotIn(node, offered)
        self.assertNotIn(self.dep_arch, offered)
        self.assertIn(self.dep_int, offered)

    def test_archive_movement_has_no_destination_nor_holder(self):
        exp = self._make_document_exp(35004)
        exp.document_movement_ids.unlink()
        mov = self._add_movement(exp, self.dep_dem, movement_type="archive")
        self.assertFalse(mov.destination_dependence_id)
        self.assertFalse(mov.user_id)

    def test_archive_movement_rejects_destination(self):
        exp = self._make_document_exp(35005)
        exp.document_movement_ids.unlink()
        with self.assertRaises(ValidationError):
            self._add_movement(exp, self.dep_dem, self.dep_ext, movement_type="archive")

    def test_transfer_requires_destination(self):
        exp = self._make_document_exp(35006)
        exp.document_movement_ids.unlink()
        with self.assertRaises(ValidationError):
            self._add_movement(exp, self.dep_dem)

    def test_archive_sets_archived_state_and_stays_at_tribunal(self):
        exp = self._make_document_exp(35007)
        exp.document_movement_ids.unlink()
        self._add_movement(exp, self.dep_dem, movement_type="archive")
        self.assertEqual(exp.state, "archived")
        self.assertTrue(exp.is_currently_internal)
        self.assertFalse(exp.current_location_dependence_id)

    def test_movement_to_archivo_does_not_generate_reentry(self):
        exp = self._make_document_exp(35002)
        exp.document_movement_ids.unlink()
        self._add_movement(exp, self.dep_dem, movement_type="archive")
        self.assertFalse(exp.has_reentry)

    def test_exit_then_archivo_is_reentry(self):
        exp = self._make_document_exp(35003)
        exp.document_movement_ids.unlink()
        self._add_movement(exp, self.dep_dem, self.dep_ext)
        self._add_movement(exp, self.dep_ext, movement_type="archive")
        self.assertTrue(exp.has_reentry)

    def test_unarchive_with_transfer_uses_last_office_as_origin(self):
        exp = self._make_document_exp(35008)
        exp.document_movement_ids.unlink()
        self._add_movement(exp, self.dep_dem, self.dep_int)
        self._add_movement(exp, self.dep_int, movement_type="archive")
        defaults = (
            self.env["me.document_movement"]
            .with_context(default_document_exp_id=exp.id)
            .default_get(["origin_dependence_id", "fojas"])
        )
        self.assertEqual(defaults["origin_dependence_id"], self.dep_int.id)
        self._add_movement(exp, self.dep_int, self.dep_int2)
        self.assertEqual(exp.state, "at_tribunal")
        self.assertEqual(exp.current_location_dependence_id, self.dep_int2)


@tagged("post_install", "-at_install")
class TestLegajoDependence026(TransactionCase):
    """Movements to a Legajo and the file number."""

    def setUp(self):
        super().setUp()

        self.doc_type_exp = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        )
        if not self.doc_type_exp:
            self.doc_type_exp = self.env["tmc.document_type"].create(
                {
                    "name": "Expediente Test",
                    "abbreviation": "EXP",
                }
            )

        self.dep_dem = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "DEM")], limit=1
        )
        if not self.dep_dem:
            self.dep_dem = self.env["tmc.dependence"].create(
                {
                    "name": "DEM Test",
                    "abbreviation": "DEM",
                }
            )

        self.dep_leg = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "LEG")], limit=1
        )

        self.dep_ext = self.env["tmc.dependence"].create(
            {
                "name": "Dependencia Externa 026 Test",
                "abbreviation": "EXT026",
                "is_internal": False,
            }
        )

        self.dep_int = self.env["tmc.dependence"].create(
            {
                "name": "Dependencia Interna 026 Test",
                "abbreviation": "INT026",
                "is_internal": True,
            }
        )

        self.dep_jur = self.env["tmc.dependence"].create(
            {
                "name": "Jurisdiccion 026 Test",
                "abbreviation": "J026",
            }
        )

        self.today = fields.Date.today()
        self.now = fields.Datetime.now()
        self.current_year = str(self.today.year)

    def _make_document_exp(self, number):
        return self.env["tmc.document_exp"].create(
            {
                "dependence_id": self.dep_dem.id,
                "document_type_id": self.doc_type_exp.id,
                "number": number,
                "period": self.current_year,
                "jurisdiction_dependence_id": self.dep_jur.id,
                "intake_date": self.today,
                "date": self.today,
            }
        )

    def _add_movement(self, exp, origin, destination=None, legajo=None, attach=False):
        vals = {
            "document_exp_id": exp.id,
            "date": self.now,
            "origin_dependence_id": origin.id,
            "destination_dependence_id": destination.id if destination else False,
            "movement_type": "legajo" if attach else "transfer",
        }
        if legajo is not None:
            vals["legajo_id"] = legajo.id
        return self.env["me.document_movement"].create(vals)

    def test_leg_dependence_exists(self):
        self.assertTrue(
            self.dep_leg, "La dependencia LEG debe existir en el clasificador"
        )
        self.assertEqual(self.dep_leg.name, "Adjunto a Legajo")

    def test_leg_is_internal(self):
        self.assertTrue(self.dep_leg, "La dependencia LEG debe existir")
        self.assertTrue(self.dep_leg.is_internal)

    def test_leg_is_child_of_tmc_in_classifier(self):
        self.assertTrue(self.dep_leg, "La dependencia LEG debe existir")
        dep_tmc = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "TMC")], limit=1
        )
        order = self.env["tmc.dependence_order"].search(
            [
                ("dependence_id", "=", self.dep_leg.id),
            ],
            limit=1,
        )
        self.assertTrue(order, "LEG debe tener entrada en tmc.dependence_order")
        self.assertEqual(order.code, "1.13.14")
        self.assertEqual(order.parent_id, dep_tmc)

    def test_leg_not_accepted_as_transfer_destination(self):
        exp = self._make_document_exp(36008)
        exp.document_movement_ids.unlink()
        with self.assertRaises(ValidationError):
            self._add_movement(exp, self.dep_dem, self.dep_leg)

    def test_attach_to_legajo_requires_legajo(self):
        exp = self._make_document_exp(36001)
        exp.document_movement_ids.unlink()
        with self.assertRaises(ValidationError):
            self._add_movement(exp, self.dep_dem, attach=True)

    def test_legajo_must_be_leg_document(self):
        exp = self._make_document_exp(36007)
        exp.document_movement_ids.unlink()
        with self.assertRaises(ValidationError):
            self._add_movement(exp, self.dep_dem, legajo=exp.document_id, attach=True)

    def test_attach_to_legajo_succeeds_without_destination_nor_holder(self):
        exp = self._make_document_exp(36002)
        exp.document_movement_ids.unlink()
        legajo = _make_legajo(self.env, 1)
        mov = self._add_movement(exp, self.dep_dem, legajo=legajo, attach=True)
        self.assertEqual(mov.legajo_id, legajo)
        self.assertFalse(mov.destination_dependence_id)
        self.assertFalse(mov.user_id)

    def test_attach_to_legajo_sets_state_and_related_legajo(self):
        exp = self._make_document_exp(36016)
        exp.document_movement_ids.unlink()
        legajo = _make_legajo(self.env, 5)
        self._add_movement(exp, self.dep_dem, legajo=legajo, attach=True)
        self.assertEqual(exp.state, "in_legajo")
        self.assertTrue(exp.is_currently_internal)
        self.assertFalse(exp.current_location_dependence_id)
        self.assertIn(legajo, exp.related_document_ids)

    def test_related_legajos_accumulate_and_do_not_duplicate(self):
        exp = self._make_document_exp(36017)
        exp.document_movement_ids.unlink()
        first = _make_legajo(self.env, 6)
        second = _make_legajo(self.env, 7)
        self._add_movement(exp, self.dep_dem, legajo=first, attach=True)
        self._add_movement(exp, self.dep_dem, self.dep_int)
        self._add_movement(exp, self.dep_int, legajo=second, attach=True)
        self._add_movement(exp, self.dep_int, self.dep_int)
        self._add_movement(exp, self.dep_int, legajo=second, attach=True)
        self.assertEqual(exp.related_document_ids, first | second)

    def test_movement_to_other_destination_has_no_legajo(self):
        exp = self._make_document_exp(36003)
        exp.document_movement_ids.unlink()
        mov = self._add_movement(exp, self.dep_dem, self.dep_int)
        self.assertFalse(mov.legajo_id)
        self.assertEqual(mov.movement_type, "transfer")

    def test_current_legajo_when_attached(self):
        exp = self._make_document_exp(36010)
        exp.document_movement_ids.unlink()
        legajo = _make_legajo(self.env, 4521)
        self._add_movement(exp, self.dep_dem, legajo=legajo, attach=True)
        self.assertEqual(exp.current_legajo_id, legajo)

    def test_current_legajo_empty_when_last_is_transfer(self):
        exp = self._make_document_exp(36011)
        exp.document_movement_ids.unlink()
        legajo = _make_legajo(self.env, 4522)
        self._add_movement(exp, self.dep_dem, legajo=legajo, attach=True)
        self._add_movement(exp, self.dep_dem, self.dep_int)
        self.assertFalse(exp.current_legajo_id)
        self.assertEqual(exp.state, "at_tribunal")

    def test_current_legajo_uses_last_attach(self):
        exp = self._make_document_exp(36012)
        exp.document_movement_ids.unlink()
        self._add_movement(
            exp, self.dep_dem, legajo=_make_legajo(self.env, 111), attach=True
        )
        legajo = _make_legajo(self.env, 222)
        self._add_movement(exp, self.dep_int, legajo=legajo, attach=True)
        self.assertEqual(exp.current_legajo_id, legajo)

    def test_current_legajo_empty_without_legajo(self):
        exp = self._make_document_exp(36013)
        self.assertFalse(exp.current_legajo_id)

    def test_in_legajo_state_filter_finds_attached_exp(self):
        domain = [("state", "=", "in_legajo")]
        en_legajo = self._make_document_exp(36014)
        en_legajo.document_movement_ids.unlink()
        self._add_movement(
            en_legajo, self.dep_dem, legajo=_make_legajo(self.env, 777), attach=True
        )
        movido = self._make_document_exp(36015)
        movido.document_movement_ids.unlink()
        self._add_movement(
            movido, self.dep_dem, legajo=_make_legajo(self.env, 888), attach=True
        )
        self._add_movement(movido, self.dep_dem, self.dep_int)
        found = self.env["tmc.document_exp"].search(
            [("id", "in", [en_legajo.id, movido.id])] + domain
        )
        self.assertEqual(found, en_legajo)

    def test_attach_to_legajo_does_not_generate_reentry(self):
        exp = self._make_document_exp(36004)
        exp.document_movement_ids.unlink()
        self._add_movement(
            exp, self.dep_dem, legajo=_make_legajo(self.env, 123), attach=True
        )
        self.assertFalse(exp.has_reentry)

    def test_exit_then_attach_to_legajo_is_reentry(self):
        exp = self._make_document_exp(36005)
        exp.document_movement_ids.unlink()
        self._add_movement(exp, self.dep_dem, self.dep_ext)
        self._add_movement(
            exp, self.dep_ext, legajo=_make_legajo(self.env, 456), attach=True
        )
        self.assertTrue(exp.has_reentry)

    def test_outside_state_for_external_destination(self):
        exp = self._make_document_exp(36018)
        exp.document_movement_ids.unlink()
        self._add_movement(exp, self.dep_dem, self.dep_ext)
        self.assertEqual(exp.state, "outside")
        self.assertFalse(exp.is_currently_internal)


@tagged("post_install", "-at_install")
class TestMovementDefaultGet(TransactionCase):
    """Values preloaded by default_get on a new movement."""

    def setUp(self):
        super().setUp()

        self.doc_type_exp = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        )
        if not self.doc_type_exp:
            self.doc_type_exp = self.env["tmc.document_type"].create(
                {
                    "name": "Expediente Test",
                    "abbreviation": "EXP",
                }
            )

        self.dep_dem = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "DEM")], limit=1
        )
        if not self.dep_dem:
            self.dep_dem = self.env["tmc.dependence"].create(
                {
                    "name": "DEM Test",
                    "abbreviation": "DEM",
                }
            )

        self.dep_a = self.env["tmc.dependence"].create(
            {
                "name": "Dep A DefaultGet Test",
                "abbreviation": "DA_DG",
            }
        )
        self.dep_b = self.env["tmc.dependence"].create(
            {
                "name": "Dep B DefaultGet Test",
                "abbreviation": "DB_DG",
            }
        )

        self.dep_jur = self.env["tmc.dependence"].create(
            {
                "name": "Jurisdiccion DefaultGet Test",
                "abbreviation": "J_DG",
            }
        )

        self.today = fields.Date.today()
        self.now = fields.Datetime.now()
        self.current_year = str(self.today.year)

        self.document_exp = self.env["tmc.document_exp"].create(
            {
                "dependence_id": self.dep_dem.id,
                "document_type_id": self.doc_type_exp.id,
                "number": 37001,
                "period": self.current_year,
                "jurisdiction_dependence_id": self.dep_jur.id,
                "intake_date": self.today,
                "date": self.today,
                "fojas": 5,
            }
        )

    def _call_default_get(self, document_exp_id):
        """Call default_get with the context of the one2many popup."""
        Movement = self.env["me.document_movement"].with_context(
            default_document_exp_id=document_exp_id
        )
        return Movement.default_get(
            [
                "document_exp_id",
                "date",
                "origin_dependence_id",
                "destination_dependence_id",
                "fojas",
                "user_id",
                "is_automatic",
                "legajo_id",
            ]
        )

    def test_fojas_preloaded_from_last_movement_not_document_exp(self):
        self.assertEqual(self.document_exp.fojas, 5)

        self.document_exp.document_movement_ids.unlink()
        self.env["me.document_movement"].create(
            {
                "document_exp_id": self.document_exp.id,
                "date": self.now,
                "origin_dependence_id": self.dep_dem.id,
                "destination_dependence_id": self.dep_a.id,
                "fojas": 30,
            }
        )

        defaults = self._call_default_get(self.document_exp.id)

        self.assertEqual(
            defaults.get("fojas"),
            30,
            "fojas debe pre-cargarse desde el último movimiento, no desde expediente.fojas",
        )

    def test_fojas_zero_when_no_movements(self):
        self.document_exp.document_movement_ids.unlink()
        defaults = self._call_default_get(self.document_exp.id)
        self.assertEqual(defaults.get("fojas"), 0)

    def test_origin_preloaded_from_last_movement_destination(self):
        self.document_exp.document_movement_ids.unlink()
        self.env["me.document_movement"].create(
            {
                "document_exp_id": self.document_exp.id,
                "date": self.now,
                "origin_dependence_id": self.dep_dem.id,
                "destination_dependence_id": self.dep_b.id,
                "fojas": 10,
            }
        )

        defaults = self._call_default_get(self.document_exp.id)

        self.assertEqual(
            defaults.get("origin_dependence_id"),
            self.dep_b.id,
            "origin_dependence_id debe pre-cargarse con el destino del último movimiento",
        )

    def test_fojas_and_origin_use_same_last_movement(self):
        self.document_exp.document_movement_ids.unlink()
        self.env["me.document_movement"].create(
            {
                "document_exp_id": self.document_exp.id,
                "date": self.now,
                "origin_dependence_id": self.dep_dem.id,
                "destination_dependence_id": self.dep_a.id,
                "fojas": 10,
            }
        )
        self.env["me.document_movement"].create(
            {
                "document_exp_id": self.document_exp.id,
                "date": self.now,
                "origin_dependence_id": self.dep_a.id,
                "destination_dependence_id": self.dep_b.id,
                "fojas": 25,
            }
        )

        defaults = self._call_default_get(self.document_exp.id)

        self.assertEqual(defaults.get("fojas"), 25)
        self.assertEqual(defaults.get("origin_dependence_id"), self.dep_b.id)


@tagged("post_install", "-at_install")
class TestMovementPoseedor027(TransactionCase):
    """Only the current holder registers new movements."""

    def setUp(self):
        super().setUp()
        self.doc_type_exp = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        )
        if not self.doc_type_exp:
            self.doc_type_exp = self.env["tmc.document_type"].create(
                {
                    "name": "Expediente Test 027",
                    "abbreviation": "EXP",
                }
            )
        self.dep_dem = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "DEM")], limit=1
        )
        if not self.dep_dem:
            self.dep_dem = self.env["tmc.dependence"].create(
                {
                    "name": "Dependencia DEM Test 027",
                    "abbreviation": "DEM",
                }
            )
        self.dep_me = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "ME")], limit=1
        )
        if not self.dep_me:
            self.dep_me = self.dep_dem
        self.dep_jur = self.env["tmc.dependence"].create(
            {
                "name": "Jurisdiccion Test 027",
                "abbreviation": "JT027",
            }
        )
        self.today = fields.Date.today()
        self.current_year = str(self.today.year)

        self.manager_user = (
            self.env["res.users"]
            .with_context(no_reset_password=True)
            .create(
                {
                    "name": "Manager 027",
                    "login": "manager_027@test.com",
                    "group_ids": [(6, 0, [self.env.ref("me.group_manager").id])],
                }
            )
        )
        self.operator_a = (
            self.env["res.users"]
            .with_context(no_reset_password=True)
            .create(
                {
                    "name": "Operador A 027",
                    "login": "operator_a_027@test.com",
                    "group_ids": [(6, 0, [self.env.ref("me.group_user").id])],
                }
            )
        )
        self.operator_b = (
            self.env["res.users"]
            .with_context(no_reset_password=True)
            .create(
                {
                    "name": "Operador B 027",
                    "login": "operator_b_027@test.com",
                    "group_ids": [(6, 0, [self.env.ref("me.group_user").id])],
                }
            )
        )

        self.document_exp = (
            self.env["tmc.document_exp"]
            .with_user(self.operator_a)
            .create(
                {
                    "dependence_id": self.dep_dem.id,
                    "document_type_id": self.doc_type_exp.id,
                    "number": 88801,
                    "period": self.current_year,
                    "jurisdiction_dependence_id": self.dep_jur.id,
                    "intake_date": self.today,
                    "date": self.today,
                    "fojas": 1,
                }
            )
        )

    def _movement_cmd(self):
        return (
            0,
            0,
            {
                "date": fields.Datetime.now(),
                "origin_dependence_id": self.dep_me.id,
                "destination_dependence_id": self.dep_dem.id,
                "fojas": 1,
            },
        )

    def test_poseedor_can_add_movement_via_o2m_write(self):
        count_before = len(self.document_exp.document_movement_ids)
        self.document_exp.with_user(self.operator_a).write(
            {
                "document_movement_ids": [self._movement_cmd()],
            }
        )
        self.assertEqual(len(self.document_exp.document_movement_ids), count_before + 1)

    def test_non_poseedor_cannot_add_movement_via_o2m_write(self):
        with self.assertRaises(AccessError):
            self.document_exp.with_user(self.operator_b).write(
                {
                    "document_movement_ids": [self._movement_cmd()],
                }
            )

    def test_operator_cannot_update_movement_via_o2m(self):
        existing_mov = self.document_exp.document_movement_ids[:1]
        self.assertTrue(existing_mov)
        with self.assertRaises(AccessError):
            self.document_exp.with_user(self.operator_a).write(
                {
                    "document_movement_ids": [(1, existing_mov.id, {"fojas": 99})],
                }
            )

    def test_no_movements_any_operator_can_add(self):
        # sudo: self.expediente env is operator_a, without unlink
        self.document_exp.sudo().document_movement_ids.unlink()
        self.assertFalse(self.document_exp.document_movement_ids)
        self.document_exp.with_user(self.operator_b).write(
            {
                "document_movement_ids": [self._movement_cmd()],
            }
        )
        self.assertTrue(self.document_exp.document_movement_ids)

    def test_manager_can_always_add_movement(self):
        count_before = len(self.document_exp.document_movement_ids)
        self.document_exp.with_user(self.manager_user).write(
            {
                "document_movement_ids": [self._movement_cmd()],
            }
        )
        self.assertEqual(len(self.document_exp.document_movement_ids), count_before + 1)

    def _direct_movement_vals(self):
        return {
            "document_exp_id": self.document_exp.id,
            "date": fields.Datetime.now(),
            "origin_dependence_id": self.dep_me.id,
            "destination_dependence_id": self.dep_dem.id,
            "fojas": 1,
        }

    def test_external_destination_clears_holder_on_create(self):
        external = self.env["tmc.dependence"].create(
            {"name": "Externa 027 Test", "abbreviation": "EX027", "is_internal": False}
        )
        vals = dict(
            self._direct_movement_vals(),
            destination_dependence_id=external.id,
            user_id=self.operator_a.id,
        )
        movement = (
            self.env["me.document_movement"].with_user(self.operator_a).create(vals)
        )
        self.assertFalse(movement.user_id)
        self.assertFalse(self.document_exp.current_holder_id)

    def test_operator_cannot_create_automatic_movement(self):
        vals = dict(self._direct_movement_vals(), is_automatic=True)
        with self.assertRaises(AccessError):
            self.env["me.document_movement"].with_user(self.operator_a).create(vals)

    def test_external_destination_without_user_id_does_not_default_to_session_user(
        self,
    ):
        external = self.env["tmc.dependence"].create(
            {"name": "Externa 027 Test", "abbreviation": "EX027", "is_internal": False}
        )
        vals = dict(self._direct_movement_vals(), destination_dependence_id=external.id)
        self.assertNotIn("user_id", vals)
        movement = (
            self.env["me.document_movement"].with_user(self.operator_a).create(vals)
        )
        self.assertFalse(movement.user_id)

    def test_external_destination_via_form_write_has_no_holder(self):
        external = self.env["tmc.dependence"].create(
            {"name": "Externa 027 Test", "abbreviation": "EX027", "is_internal": False}
        )
        cmd = self._movement_cmd()
        cmd[2]["destination_dependence_id"] = external.id
        self.document_exp.with_user(self.operator_a).write(
            {"document_movement_ids": [cmd]}
        )
        self.assertFalse(self.document_exp.current_holder_id)

    def test_external_destination_clears_holder_on_write(self):
        external = self.env["tmc.dependence"].create(
            {"name": "Externa 027 Test", "abbreviation": "EX027", "is_internal": False}
        )
        movement = (
            self.env["me.document_movement"]
            .with_user(self.operator_a)
            .create(
                dict(
                    self._direct_movement_vals(),
                    origin_dependence_id=self.dep_dem.id,
                    destination_dependence_id=self.dep_me.id,
                )
            )
        )
        self.assertEqual(movement.user_id, self.operator_a)
        movement.with_user(self.manager_user).write(
            {"destination_dependence_id": external.id}
        )
        self.assertFalse(movement.user_id)
        movement.with_user(self.manager_user).write({"user_id": self.operator_b.id})
        self.assertFalse(movement.user_id)

    def test_internal_destination_keeps_holder(self):
        movement = (
            self.env["me.document_movement"]
            .with_user(self.operator_a)
            .create(
                dict(
                    self._direct_movement_vals(),
                    origin_dependence_id=self.dep_dem.id,
                    destination_dependence_id=self.dep_me.id,
                )
            )
        )
        self.assertTrue(movement.destination_is_internal)
        self.assertEqual(movement.user_id, self.operator_a)

    def test_non_poseedor_cannot_create_movement_directly(self):
        count_before = len(self.document_exp.document_movement_ids)
        with self.assertRaises(AccessError):
            self.env["me.document_movement"].with_user(self.operator_b).create(
                self._direct_movement_vals()
            )
        self.assertEqual(len(self.document_exp.document_movement_ids), count_before)

    def test_poseedor_can_create_movement_directly(self):
        movement = (
            self.env["me.document_movement"]
            .with_user(self.operator_a)
            .create(self._direct_movement_vals())
        )
        self.assertTrue(movement.id)

    def test_manager_can_create_movement_directly_without_being_poseedor(self):
        movement = (
            self.env["me.document_movement"]
            .with_user(self.manager_user)
            .create(self._direct_movement_vals())
        )
        self.assertTrue(movement.id)

    def test_no_movements_any_operator_can_create_directly(self):
        self.document_exp.sudo().document_movement_ids.unlink()
        movement = (
            self.env["me.document_movement"]
            .with_user(self.operator_b)
            .create(self._direct_movement_vals())
        )
        self.assertTrue(movement.id)

    def _two_movement_cmds(self):
        first = self._movement_cmd()
        first[2]["user_id"] = self.operator_b.id
        second = self._movement_cmd()
        second[2]["destination_dependence_id"] = self.dep_jur.id
        return [first, second]

    def test_poseedor_cannot_add_several_movements_in_one_save(self):
        count_before = len(self.document_exp.document_movement_ids)
        with self.assertRaises(ValidationError):
            self.document_exp.with_user(self.operator_a).write(
                {
                    "document_movement_ids": self._two_movement_cmds(),
                }
            )
        self.assertEqual(len(self.document_exp.document_movement_ids), count_before)

    def test_manager_can_add_several_movements_in_one_save(self):
        count_before = len(self.document_exp.document_movement_ids)
        self.document_exp.with_user(self.manager_user).write(
            {
                "document_movement_ids": self._two_movement_cmds(),
            }
        )
        self.assertEqual(len(self.document_exp.document_movement_ids), count_before + 2)

    def test_operator_editing_document_exp_field_still_blocked(self):
        with self.assertRaises(AccessError):
            self.document_exp.with_user(self.operator_a).write(
                {"document_object": "test"}
            )


@tagged("post_install", "-at_install")
class TestMovementCorrection028(TransactionCase):
    """The holder corrects the last manual movement."""

    def setUp(self):
        super().setUp()
        self.doc_type_exp = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        )
        if not self.doc_type_exp:
            self.doc_type_exp = self.env["tmc.document_type"].create(
                {
                    "name": "Expediente Test 028",
                    "abbreviation": "EXP",
                }
            )
        self.dep_dem = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "DEM")], limit=1
        )
        if not self.dep_dem:
            self.dep_dem = self.env["tmc.dependence"].create(
                {
                    "name": "DEM Test 028",
                    "abbreviation": "DEM",
                }
            )
        self.dep_me = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "ME")], limit=1
        )
        if not self.dep_me:
            self.dep_me = self.dep_dem
        self.dep_jur = self.env["tmc.dependence"].create(
            {
                "name": "Jurisdiccion Test 028",
                "abbreviation": "JT028",
            }
        )
        self.today = fields.Date.today()
        self.current_year = str(self.today.year)

        self.manager_user = (
            self.env["res.users"]
            .with_context(no_reset_password=True)
            .create(
                {
                    "name": "Manager 028",
                    "login": "manager_028@test.com",
                    "group_ids": [(6, 0, [self.env.ref("me.group_manager").id])],
                }
            )
        )
        self.operator_a = (
            self.env["res.users"]
            .with_context(no_reset_password=True)
            .create(
                {
                    "name": "Operador A 028",
                    "login": "operator_a_028@test.com",
                    "group_ids": [(6, 0, [self.env.ref("me.group_user").id])],
                }
            )
        )
        self.operator_b = (
            self.env["res.users"]
            .with_context(no_reset_password=True)
            .create(
                {
                    "name": "Operador B 028",
                    "login": "operator_b_028@test.com",
                    "group_ids": [(6, 0, [self.env.ref("me.group_user").id])],
                }
            )
        )

        self.document_exp = (
            self.env["tmc.document_exp"]
            .with_user(self.operator_a)
            .create(
                {
                    "dependence_id": self.dep_dem.id,
                    "document_type_id": self.doc_type_exp.id,
                    "number": 88901,
                    "period": self.current_year,
                    "jurisdiction_dependence_id": self.dep_jur.id,
                    "intake_date": self.today,
                    "date": self.today,
                    "fojas": 1,
                }
            )
        )

        self.manual_mov = self.env["me.document_movement"].create(
            {
                "document_exp_id": self.document_exp.id,
                "date": fields.Datetime.now(),
                "origin_dependence_id": self.dep_dem.id,
                "destination_dependence_id": self.dep_me.id,
                "fojas": 2,
                "user_id": self.operator_a.id,
            }
        )

    def test_holder_can_correct_fojas_on_last_manual(self):
        self.manual_mov.with_user(self.operator_a).write({"fojas": 10})
        self.assertEqual(self.manual_mov.fojas, 10)

    def test_holder_can_correct_user_id_on_last_manual(self):
        self.manual_mov.with_user(self.operator_a).write(
            {"user_id": self.operator_b.id}
        )
        self.assertEqual(self.manual_mov.user_id, self.operator_b)

    def test_manager_can_correct_legajo_on_attach_movement(self):
        leg_mov = self.env["me.document_movement"].create(
            {
                "document_exp_id": self.document_exp.id,
                "date": fields.Datetime.now(),
                "origin_dependence_id": self.dep_dem.id,
                "movement_type": "legajo",
                "fojas": 2,
                "legajo_id": _make_legajo(self.env, 1).id,
            }
        )
        legajo = _make_legajo(self.env, 2)
        leg_mov.with_user(self.manager_user).write({"legajo_id": legajo.id})
        self.assertEqual(leg_mov.legajo_id, legajo)
        self.assertIn(legajo, self.document_exp.related_document_ids)

    def test_operator_cannot_correct_legajo_without_holder(self):
        leg_mov = self.env["me.document_movement"].create(
            {
                "document_exp_id": self.document_exp.id,
                "date": fields.Datetime.now(),
                "origin_dependence_id": self.dep_dem.id,
                "movement_type": "legajo",
                "fojas": 2,
                "legajo_id": _make_legajo(self.env, 1).id,
            }
        )
        with self.assertRaises(AccessError):
            leg_mov.with_user(self.operator_a).write(
                {"legajo_id": _make_legajo(self.env, 2).id}
            )

    def test_holder_cannot_correct_origin_dependence(self):
        with self.assertRaises(AccessError):
            self.manual_mov.with_user(self.operator_a).write(
                {
                    "origin_dependence_id": self.dep_dem.id,
                }
            )

    def test_holder_cannot_correct_destination_dependence(self):
        with self.assertRaises(AccessError):
            self.manual_mov.with_user(self.operator_a).write(
                {
                    "destination_dependence_id": self.dep_me.id,
                }
            )

    def test_holder_cannot_correct_date(self):
        with self.assertRaises(AccessError):
            self.manual_mov.with_user(self.operator_a).write(
                {
                    "date": fields.Datetime.now(),
                }
            )

    def test_holder_cannot_correct_legajo_when_not_attach_movement(self):
        legajo = _make_legajo(self.env, 3)
        with self.assertRaises(AccessError):
            self.manual_mov.with_user(self.operator_a).write({"legajo_id": legajo.id})

    def test_holder_cannot_correct_non_last_movement(self):
        self.env["me.document_movement"].create(
            {
                "document_exp_id": self.document_exp.id,
                "date": fields.Datetime.now(),
                "origin_dependence_id": self.dep_me.id,
                "destination_dependence_id": self.dep_me.id,
                "fojas": 3,
                "user_id": self.operator_b.id,
            }
        )
        with self.assertRaises(AccessError):
            self.manual_mov.with_user(self.operator_a).write({"fojas": 99})

    def test_non_holder_cannot_correct_last_manual(self):
        with self.assertRaises(AccessError):
            self.manual_mov.with_user(self.operator_b).write({"fojas": 99})

    def test_automatic_movement_not_correctable_by_operator(self):
        auto_mov = self.document_exp.document_movement_ids.filtered("is_automatic")[:1]
        self.assertTrue(auto_mov, "Debe existir al menos un movimiento automático")
        with self.assertRaises(AccessError):
            auto_mov.with_user(self.operator_a).write({"fojas": 99})

    def test_manager_can_correct_any_movement(self):
        auto_mov = self.document_exp.document_movement_ids.filtered("is_automatic")[:1]
        self.manual_mov.with_user(self.manager_user).write({"fojas": 77})
        self.assertEqual(self.manual_mov.fojas, 77)
        auto_mov.with_user(self.manager_user).write({"fojas": 55})
        self.assertEqual(auto_mov.fojas, 55)

    def _o2m_update(self, movement, field_vals):
        """Build the one2many update command of the web client."""
        return {"document_movement_ids": [(1, movement.id, field_vals)]}

    def test_o2m_holder_can_correct_fojas(self):
        self.document_exp.with_user(self.operator_a).write(
            self._o2m_update(self.manual_mov, {"fojas": 20})
        )
        self.assertEqual(self.manual_mov.fojas, 20)

    def test_o2m_holder_cannot_correct_origin_dependence(self):
        with self.assertRaises(AccessError):
            self.document_exp.with_user(self.operator_a).write(
                self._o2m_update(
                    self.manual_mov, {"origin_dependence_id": self.dep_dem.id}
                )
            )

    def test_o2m_holder_cannot_correct_destination_dependence(self):
        with self.assertRaises(AccessError):
            self.document_exp.with_user(self.operator_a).write(
                self._o2m_update(
                    self.manual_mov, {"destination_dependence_id": self.dep_me.id}
                )
            )

    def test_o2m_holder_cannot_correct_date(self):
        with self.assertRaises(AccessError):
            self.document_exp.with_user(self.operator_a).write(
                self._o2m_update(self.manual_mov, {"date": fields.Datetime.now()})
            )

    def test_o2m_non_holder_cannot_correct_last_manual(self):
        with self.assertRaises(AccessError):
            self.document_exp.with_user(self.operator_b).write(
                self._o2m_update(self.manual_mov, {"fojas": 99})
            )

    def test_o2m_holder_cannot_correct_non_last_movement(self):
        self.env["me.document_movement"].create(
            {
                "document_exp_id": self.document_exp.id,
                "date": fields.Datetime.now(),
                "origin_dependence_id": self.dep_me.id,
                "destination_dependence_id": self.dep_me.id,
                "fojas": 3,
                "user_id": self.operator_b.id,
            }
        )
        with self.assertRaises(AccessError):
            self.document_exp.with_user(self.operator_a).write(
                self._o2m_update(self.manual_mov, {"fojas": 99})
            )

    def test_o2m_automatic_movement_not_correctable(self):
        auto_mov = self.document_exp.document_movement_ids.filtered("is_automatic")[:1]
        self.assertTrue(auto_mov)
        with self.assertRaises(AccessError):
            self.document_exp.with_user(self.operator_a).write(
                self._o2m_update(auto_mov, {"fojas": 99})
            )

    def test_o2m_manager_can_correct_any_movement(self):
        self.document_exp.with_user(self.manager_user).write(
            self._o2m_update(self.manual_mov, {"fojas": 88})
        )
        self.assertEqual(self.manual_mov.fojas, 88)


@tagged("post_install", "-at_install")
class TestCurrentHolder029(TransactionCase):
    """The current_holder_id field."""

    def setUp(self):
        super().setUp()
        self.doc_type_exp = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        )
        if not self.doc_type_exp:
            self.doc_type_exp = self.env["tmc.document_type"].create(
                {
                    "name": "Expediente Test 029",
                    "abbreviation": "EXP",
                }
            )
        self.dep_dem = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "DEM")], limit=1
        )
        if not self.dep_dem:
            self.dep_dem = self.env["tmc.dependence"].create(
                {
                    "name": "Dependencia DEM Test 029",
                    "abbreviation": "DEM",
                }
            )
        self.dep_me = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "ME")], limit=1
        )
        if not self.dep_me:
            self.dep_me = self.dep_dem
        self.dep_jur = self.env["tmc.dependence"].create(
            {
                "name": "Jurisdiccion Test 029",
                "abbreviation": "JT029",
            }
        )
        self.today = fields.Date.today()
        self.current_year = str(self.today.year)

        self.user_a = (
            self.env["res.users"]
            .with_context(no_reset_password=True)
            .create(
                {
                    "name": "Usuario A 029",
                    "login": "user_a_029@test.com",
                    "group_ids": [(6, 0, [self.env.ref("me.group_user").id])],
                }
            )
        )
        self.user_b = (
            self.env["res.users"]
            .with_context(no_reset_password=True)
            .create(
                {
                    "name": "Usuario B 029",
                    "login": "user_b_029@test.com",
                    "group_ids": [(6, 0, [self.env.ref("me.group_user").id])],
                }
            )
        )

        self.document_exp = (
            self.env["tmc.document_exp"]
            .with_user(self.user_a)
            .create(
                {
                    "dependence_id": self.dep_dem.id,
                    "document_type_id": self.doc_type_exp.id,
                    "number": 88901,
                    "period": self.current_year,
                    "jurisdiction_dependence_id": self.dep_jur.id,
                    "intake_date": self.today,
                    "date": self.today,
                    "fojas": 1,
                }
            )
        )

    def test_holder_after_create_is_creator(self):
        self.assertEqual(self.document_exp.current_holder_id, self.user_a)

    def test_holder_changes_after_new_movement(self):
        self.env["me.document_movement"].create(
            {
                "document_exp_id": self.document_exp.id,
                "date": fields.Datetime.now(),
                "origin_dependence_id": self.dep_dem.id,
                "destination_dependence_id": self.dep_me.id,
                "fojas": 2,
                "user_id": self.user_b.id,
            }
        )
        self.assertEqual(self.document_exp.current_holder_id, self.user_b)

    def test_holder_updates_when_user_id_corrected(self):
        last_mov = self.document_exp.document_movement_ids.sorted("id")[-1:]
        last_mov.with_context(me_create_in_progress=CREATE_IN_PROGRESS).write(
            {"user_id": self.user_b.id}
        )
        self.assertEqual(self.document_exp.current_holder_id, self.user_b)

    def test_holder_follows_last_movement_not_first(self):
        internal = self.env["tmc.dependence"].create(
            {"name": "Interna 029 Test", "abbreviation": "IN029", "is_internal": True}
        )
        self.env["me.document_movement"].create(
            {
                "document_exp_id": self.document_exp.id,
                "date": fields.Datetime.now(),
                "origin_dependence_id": self.dep_me.id,
                "destination_dependence_id": internal.id,
                "fojas": 3,
                "user_id": self.user_b.id,
            }
        )
        self.assertEqual(self.document_exp.current_holder_id, self.user_b)
        self.env["me.document_movement"].create(
            {
                "document_exp_id": self.document_exp.id,
                "date": fields.Datetime.now(),
                "origin_dependence_id": internal.id,
                "destination_dependence_id": self.dep_me.id,
                "fojas": 4,
                "user_id": self.user_a.id,
            }
        )
        self.assertEqual(self.document_exp.current_holder_id, self.user_a)

    def test_no_movements_holder_is_false(self):
        self.document_exp.sudo().document_movement_ids.unlink()
        self.assertFalse(self.document_exp.current_holder_id)

    def test_search_filter_in_my_possession(self):
        results = (
            self.env["tmc.document_exp"]
            .with_user(self.user_a)
            .search([("current_holder_id", "=", self.user_a.id)])
        )
        self.assertIn(self.document_exp, results)
        results_b = (
            self.env["tmc.document_exp"]
            .with_user(self.user_b)
            .search([("current_holder_id", "=", self.user_b.id)])
        )
        self.assertNotIn(self.document_exp, results_b)


@tagged("post_install", "-at_install")
class TestCurrentLocation(TransactionCase):
    """Current location: internal destination of the last movement."""

    def setUp(self):
        super().setUp()
        self.doc_type_exp = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        )
        if not self.doc_type_exp:
            self.doc_type_exp = self.env["tmc.document_type"].create(
                {
                    "name": "Expediente Test Loc",
                    "abbreviation": "EXP",
                }
            )
        self.dep_dem = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "DEM")], limit=1
        )
        if not self.dep_dem:
            self.dep_dem = self.env["tmc.dependence"].create(
                {
                    "name": "DEM Test Loc",
                    "abbreviation": "DEM",
                }
            )
        self.dep_jur = self.env["tmc.dependence"].create(
            {
                "name": "Jurisdiccion Test Loc",
                "abbreviation": "JTLOC",
            }
        )
        self.office_a = self.env["tmc.dependence"].create(
            {
                "name": "Oficina A Test",
                "abbreviation": "OFA",
                "is_internal": True,
            }
        )
        self.office_b = self.env["tmc.dependence"].create(
            {
                "name": "Oficina B Test",
                "abbreviation": "OFB",
                "is_internal": True,
            }
        )
        self.office_ext = self.env["tmc.dependence"].create(
            {
                "name": "Oficina Externa Test",
                "abbreviation": "OFEXT",
                "is_internal": False,
            }
        )
        self.today = fields.Date.today()
        self.exp = self.env["tmc.document_exp"].create(
            {
                "dependence_id": self.dep_dem.id,
                "document_type_id": self.doc_type_exp.id,
                "number": 87701,
                "period": str(self.today.year),
                "jurisdiction_dependence_id": self.dep_jur.id,
                "intake_date": self.today,
                "date": self.today,
                "fojas": 1,
            }
        )

    def _move_to(self, office, origin, fojas):
        return self.env["me.document_movement"].create(
            {
                "document_exp_id": self.exp.id,
                "date": fields.Datetime.now(),
                "origin_dependence_id": origin.id,
                "destination_dependence_id": office.id,
                "fojas": fojas,
                "user_id": self.env.uid,
            }
        )

    def test_location_is_internal_destination(self):
        self._move_to(self.office_a, self.dep_dem, 2)
        self.assertEqual(self.exp.current_location_dependence_id, self.office_a)

    def test_location_false_when_left_tribunal(self):
        self._move_to(self.office_a, self.dep_dem, 2)
        self.assertEqual(self.exp.current_location_dependence_id, self.office_a)
        self._move_to(self.office_ext, self.office_a, 3)
        self.assertFalse(self.exp.current_location_dependence_id)

    def test_location_follows_last_movement_not_first(self):
        self._move_to(self.office_a, self.dep_dem, 2)
        self.assertEqual(self.exp.current_location_dependence_id, self.office_a)
        self._move_to(self.office_b, self.office_a, 3)
        self.assertEqual(self.exp.current_location_dependence_id, self.office_b)

    def test_no_movements_location_is_false(self):
        self.exp.sudo().document_movement_ids.unlink()
        self.assertFalse(self.exp.current_location_dependence_id)

    def test_search_filter_by_location(self):
        self._move_to(self.office_a, self.dep_dem, 2)
        results = self.env["tmc.document_exp"].search(
            [("current_location_dependence_id", "=", self.office_a.id)]
        )
        self.assertIn(self.exp, results)


@tagged("post_install", "-at_install")
class TestNumberRange032(TransactionCase):
    """Expediente number range, 1 to 999999."""

    def setUp(self):
        super().setUp()
        self.doc_type_exp = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        )
        if not self.doc_type_exp:
            self.doc_type_exp = self.env["tmc.document_type"].create(
                {
                    "name": "Expediente Test 032",
                    "abbreviation": "EXP",
                }
            )
        self.dep_dem = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "DEM")], limit=1
        )
        if not self.dep_dem:
            self.dep_dem = self.env["tmc.dependence"].create(
                {
                    "name": "Dependencia DEM Test 032",
                    "abbreviation": "DEM",
                }
            )
        self.dep_jur = self.env["tmc.dependence"].create(
            {
                "name": "Jurisdiccion Test 032",
                "abbreviation": "JT032",
            }
        )
        self.today = fields.Date.today()
        self.current_year = str(self.today.year)

    def _make_exp(self, number):
        return self.env["tmc.document_exp"].create(
            {
                "dependence_id": self.dep_dem.id,
                "document_type_id": self.doc_type_exp.id,
                "number": number,
                "period": self.current_year,
                "jurisdiction_dependence_id": self.dep_jur.id,
                "intake_date": self.today,
                "date": self.today,
                "fojas": 1,
            }
        )

    def test_number_1_is_valid(self):
        exp = self._make_exp(1)
        self.assertEqual(exp.number, 1)

    def test_number_999999_is_valid(self):
        exp = self._make_exp(999999)
        self.assertEqual(exp.number, 999999)

    def test_number_typical_is_valid(self):
        exp = self._make_exp(123456)
        self.assertEqual(exp.number, 123456)

    def test_number_1000000_raises(self):
        with self.assertRaises(ValidationError):
            self._make_exp(1000000)

    def test_number_0_raises(self):
        with self.assertRaises(ValidationError):
            self._make_exp(0)

    def test_number_negative_raises(self):
        with self.assertRaises(ValidationError):
            self._make_exp(-1)

    def test_write_invalid_number_raises(self):
        exp = self._make_exp(100)
        with self.assertRaises(ValidationError):
            exp.sudo().write({"number": 9999999})

    def test_write_valid_number_passes(self):
        exp = self._make_exp(100)
        exp.sudo().write({"number": 500})
        self.assertEqual(exp.number, 500)


@tagged("post_install", "-at_install")
class TestDefaultResponsible030(TransactionCase):
    """Default responsible onchange on the destination."""

    def setUp(self):
        super().setUp()
        self.dep_internal = self.env["tmc.dependence"].search(
            [("is_internal", "=", True)], limit=1
        )
        if not self.dep_internal:
            self.dep_internal = self.env["tmc.dependence"].create(
                {
                    "name": "Dependencia Interna Test 030",
                    "abbreviation": "INT030",
                    "is_internal": True,
                }
            )
        self.dep_external = self.env["tmc.dependence"].search(
            [("is_internal", "=", False)], limit=1
        )
        if not self.dep_external:
            self.dep_external = self.env["tmc.dependence"].create(
                {
                    "name": "Dependencia Externa Test 030",
                    "abbreviation": "EXT030",
                    "is_internal": False,
                }
            )
        self.dep_internal_no_config = self.env["tmc.dependence"].create(
            {
                "name": "Interna sin responsable 030",
                "abbreviation": "INT030B",
                "is_internal": True,
            }
        )
        self.responsible_user = (
            self.env["res.users"]
            .with_context(no_reset_password=True)
            .create(
                {
                    "name": "Responsable por Defecto 030",
                    "login": "responsible_030@test.com",
                    "group_ids": [(6, 0, [self.env.ref("me.group_user").id])],
                }
            )
        )
        self.dep_internal.default_responsible_id = self.responsible_user

    def _new_movement(self, destination_id=None):
        """Build an in-memory movement to run onchanges."""
        vals = {}
        if destination_id:
            vals["destination_dependence_id"] = destination_id
        return self.env["me.document_movement"].new(vals)

    def test_internal_with_config_prefills_user_id(self):
        mov = self._new_movement()
        mov.destination_dependence_id = self.dep_internal
        mov._onchange_destination_dependence_id()
        self.assertEqual(mov.user_id, self.responsible_user)

    def test_internal_without_config_does_not_change_user_id(self):
        mov = self._new_movement()
        other_user = self.env.ref("base.user_admin")
        mov.user_id = other_user
        mov.destination_dependence_id = self.dep_internal_no_config
        mov._onchange_destination_dependence_id()
        self.assertEqual(mov.user_id, other_user)

    def test_external_destination_clears_user_id(self):
        mov = self._new_movement()
        mov.user_id = self.responsible_user
        mov.destination_dependence_id = self.dep_external
        mov._onchange_destination_dependence_id()
        self.assertFalse(mov.user_id)

    def test_no_destination_clears_user_id(self):
        mov = self._new_movement()
        mov.user_id = self.responsible_user
        mov.destination_dependence_id = False
        mov._onchange_destination_dependence_id()
        self.assertFalse(mov.user_id)

    def test_changing_to_internal_overrides_previous_user(self):
        mov = self._new_movement()
        mov.destination_dependence_id = self.dep_external
        mov._onchange_destination_dependence_id()
        self.assertFalse(mov.user_id)
        mov.destination_dependence_id = self.dep_internal
        mov._onchange_destination_dependence_id()
        self.assertEqual(mov.user_id, self.responsible_user)

    def test_default_responsible_field_on_dependence(self):
        self.assertEqual(
            self.dep_internal.default_responsible_id, self.responsible_user
        )
        self.assertFalse(self.dep_external.default_responsible_id)

    def test_poseedor_logic_unaffected(self):
        doc_type = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        )
        dep_dem = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "DEM")], limit=1
        )
        dep_jur = self.env["tmc.dependence"].create(
            {
                "name": "Jurisdiccion Test 030",
                "abbreviation": "JT030",
            }
        )
        operator = (
            self.env["res.users"]
            .with_context(no_reset_password=True)
            .create(
                {
                    "name": "Operador Test 030",
                    "login": "op_030@test.com",
                    "group_ids": [(6, 0, [self.env.ref("me.group_user").id])],
                }
            )
        )
        today = fields.Date.today()
        exp = (
            self.env["tmc.document_exp"]
            .with_user(operator)
            .create(
                {
                    "dependence_id": dep_dem.id,
                    "document_type_id": doc_type.id,
                    "number": 89001,
                    "period": str(today.year),
                    "jurisdiction_dependence_id": dep_jur.id,
                    "intake_date": today,
                    "date": today,
                    "fojas": 1,
                }
            )
        )
        # Not TMC, or the manual movement collides with the automatic one
        self.env["me.document_movement"].create(
            {
                "document_exp_id": exp.id,
                "date": fields.Datetime.now(),
                "origin_dependence_id": dep_dem.id,
                "destination_dependence_id": self.dep_internal_no_config.id,
                "fojas": 2,
                "user_id": self.responsible_user.id,
            }
        )
        self.assertEqual(exp.current_holder_id, self.responsible_user)


@tagged("post_install", "-at_install")
class TestPurchaseFirstMovement(TransactionCase):
    """DEM purchases start at the purchasing office."""

    def setUp(self):
        super().setUp()
        Dep = self.env["tmc.dependence"]
        self.dem = Dep.search([("abbreviation", "=", "DEM")], limit=1)
        self.cm = Dep.search([("abbreviation", "=", "CM")], limit=1)
        self.tmc = Dep.search([("abbreviation", "=", "TMC")], limit=1)
        self.mesa = Dep.search([("abbreviation", "=", "ME")], limit=1)
        self.comp = self.env.ref(
            "tmc_data.tmc_dependence_comp", raise_if_not_found=False
        )
        if not (self.dem and self.cm and self.tmc and self.mesa and self.comp):
            self.fail("Faltan dependencias del clasificador en esta DB")
        self.doc_type = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        )
        self.number = 77000

    def _topic(self, name):
        return self.env.ref(f"tmc_data.tmc_document_topic_{name}")

    def _create(self, origin, topic=None, **extra):
        self.number += 1
        vals = {
            "dependence_id": origin.id,
            "document_type_id": self.doc_type.id,
            "number": self.number,
            "period": str(fields.Date.today().year),
            "intake_date": fields.Date.today(),
            "date": fields.Date.today(),
        }
        if topic:
            vals["main_topic_ids"] = [(4, topic.id)]
        vals.update(extra)
        return self.env["tmc.document_exp"].create(vals)

    def _pairs(self, exp):
        return [
            (m.origin_dependence_id, m.destination_dependence_id)
            for m in exp.document_movement_ids.sorted("id")
        ]

    def _assert_from_purchasing(self, exp):
        self.assertEqual(
            self._pairs(exp), [(self.comp, self.tmc), (self.tmc, self.mesa)]
        )
        self.assertTrue(all(exp.document_movement_ids.mapped("is_automatic")))
        self.assertEqual(exp.dependence_id, self.dem)

    def test_licitacion_dem_first_pass_from_purchasing(self):
        exp = self._create(
            self.dem,
            self._topic("licitacion"),
            secondary_topic_ids=[(4, self._topic("licitacion_publica").id)],
        )
        self._assert_from_purchasing(exp)

    def test_concurso_precios_dem_first_pass_from_purchasing(self):
        self._assert_from_purchasing(
            self._create(self.dem, self._topic("concurso_precios"))
        )

    def test_contratacion_directa_dem_first_pass_from_purchasing(self):
        self._assert_from_purchasing(
            self._create(self.dem, self._topic("contratacion_directa"))
        )

    def test_purchase_from_cm_keeps_cm_first_pass(self):
        exp = self._create(self.cm, self._topic("concurso_precios"))
        self.assertEqual(self._pairs(exp), [(self.cm, self.tmc), (self.tmc, self.mesa)])

    def test_purchase_from_tmc_only_creates_tmc_to_mesa(self):
        exp = self._create(self.tmc, self._topic("concurso_precios"))
        self.assertEqual(self._pairs(exp), [(self.tmc, self.mesa)])

    def test_dem_without_topic_keeps_dem_first_pass(self):
        exp = self._create(self.dem)
        self.assertEqual(
            self._pairs(exp), [(self.dem, self.tmc), (self.tmc, self.mesa)]
        )

    def test_dem_nota_keeps_jurisdiction_first_pass(self):
        jurisdiction = self.env["tmc.dependence"].create(
            {"name": "Jurisdiccion Nota Test", "abbreviation": "JNT"}
        )
        exp = self._create(
            self.dem,
            self._topic("nota"),
            jurisdiction_dependence_id=jurisdiction.id,
        )
        self.assertEqual(self._pairs(exp)[0], (jurisdiction, self.tmc))

    def test_changing_topic_after_intake_keeps_first_pass(self):
        exp = self._create(self.dem)
        exp.write({"main_topic_ids": [(6, 0, [self._topic("concurso_precios").id])]})
        self.assertEqual(self._pairs(exp)[0], (self.dem, self.tmc))

    def test_purchase_first_pass_does_not_flag_reentry_or_holder_out_of_chain(self):
        exp = self._create(self.dem, self._topic("contratacion_directa"))
        self.assertFalse(exp.has_reentry)
        self.assertEqual(exp.current_holder_id, self.env.user)


@tagged("post_install", "-at_install")
class TestCurrentFojas(TransactionCase):
    """Current page count comes from the last movement."""

    def setUp(self):
        super().setUp()
        Dep = self.env["tmc.dependence"]
        self.dem = Dep.search([("abbreviation", "=", "DEM")], limit=1)
        self.mesa = Dep.search([("abbreviation", "=", "ME")], limit=1)
        if not (self.dem and self.mesa):
            self.fail("Faltan dependencias del clasificador en esta DB")
        self.office = Dep.create(
            {"name": "Oficina Fojas Test", "abbreviation": "OFT", "is_internal": True}
        )
        self.exp = self.env["tmc.document_exp"].create(
            {
                "dependence_id": self.dem.id,
                "document_type_id": self.env["tmc.document_type"]
                .search([("abbreviation", "=", "EXP")], limit=1)
                .id,
                "number": 78001,
                "period": str(fields.Date.today().year),
                "intake_date": fields.Date.today(),
                "date": fields.Date.today(),
                "fojas": 100,
            }
        )

    def _move(self, fojas):
        return self.env["me.document_movement"].create(
            {
                "document_exp_id": self.exp.id,
                "date": fields.Datetime.now(),
                "origin_dependence_id": self.mesa.id,
                "destination_dependence_id": self.office.id,
                "fojas": fojas,
                "user_id": self.env.user.id,
            }
        )

    def test_equals_intake_value_after_creation(self):
        self.assertEqual(self.exp.current_fojas, 100)

    def test_follows_last_movement_without_touching_intake_value(self):
        self._move(130)
        self.assertEqual(self.exp.current_fojas, 130)
        self.assertEqual(self.exp.fojas, 100)

    def test_correcting_last_movement_updates_current_fojas(self):
        move = self._move(130)
        move.write({"fojas": 128})
        self.assertEqual(self.exp.current_fojas, 128)

    def test_without_movements_falls_back_to_intake_value(self):
        self.exp.document_movement_ids.unlink()
        self.assertFalse(self.exp.document_movement_ids)
        self.assertEqual(self.exp.current_fojas, 100)

    def test_is_not_stored(self):
        self.assertFalse(self.env["tmc.document_exp"]._fields["current_fojas"].store)

    def test_form_shows_current_fojas_only_when_saved(self):
        arch = self.env["tmc.document_exp"].get_view(view_type="form")["arch"]
        self.assertIn('name="current_fojas"', arch)
        self.assertIn('invisible="not id"', arch)


@tagged("post_install", "-at_install")
class TestIntakeDateMirroredInRaa(TransactionCase):
    """EPIC-007/TASK-016: el registro RAA del expediente refleja su fecha de ingreso."""

    def setUp(self):
        super().setUp()
        self.dem = self.env["tmc.dependence"].search(
            [("abbreviation", "=", "DEM")], limit=1
        )
        if not self.dem or "raa.registry_aa" not in self.env:
            self.skipTest("Faltan DEM o el módulo raa en esta DB")
        self.doc_type = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        )
        self.today = fields.Date.today()
        self.number = 79000

    def _create(self, intake_date):
        self.number += 1
        return self.env["tmc.document_exp"].create(
            {
                "dependence_id": self.dem.id,
                "document_type_id": self.doc_type.id,
                "number": self.number,
                "period": str(self.today.year),
                "intake_date": intake_date,
                "date": self.today - timedelta(days=10),
                "fojas": 1,
            }
        )

    def _registry(self, exp):
        return self.env["raa.registry_aa"].search(
            [("document_id", "=", exp.document_id.id)]
        )

    def test_registry_is_created_with_the_intake_date(self):
        intake = self.today - timedelta(days=3)
        exp = self._create(intake)
        self.assertEqual(self._registry(exp).entry_date, intake)
        self.assertEqual(exp.document_id.entry_date, intake)

    def test_correcting_intake_date_updates_the_registry(self):
        exp = self._create(self.today - timedelta(days=3))
        new_intake = self.today - timedelta(days=5)
        exp.write({"intake_date": new_intake})
        self.assertEqual(self._registry(exp).entry_date, new_intake)
        self.assertEqual(exp.document_id.entry_date, new_intake)

    def test_writing_other_fields_keeps_the_registry_date(self):
        exp = self._create(self.today - timedelta(days=3))
        self._registry(exp).write({"entry_date": self.today})
        exp.write({"document_object": "Sin cambio de ingreso"})
        self.assertEqual(self._registry(exp).entry_date, self.today)

    def test_migration_aligns_existing_registries_and_is_idempotent(self):
        import importlib.util
        import os

        intake = self.today - timedelta(days=3)
        exp = self._create(intake)
        registry = self._registry(exp)
        registry.write({"entry_date": self.today})
        path = os.path.join(
            os.path.dirname(__file__),
            "..",
            "migrations",
            "19.0.1.0.3",
            "post-migration.py",
        )
        spec = importlib.util.spec_from_file_location(
            "me_post_migration_19_0_1_0_3", path
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.env.flush_all()
        module.migrate(self.env.cr, None)
        registry.invalidate_recordset()
        self.assertEqual(registry.entry_date, intake)
        module.migrate(self.env.cr, None)
        registry.invalidate_recordset()
        self.assertEqual(registry.entry_date, intake)


@tagged("post_install", "-at_install")
class TestArchiveLegajoPermissions(TransactionCase):
    """EPIC-007/TASK-017: who can archive, attach to legajo and bring back."""

    def setUp(self):
        super().setUp()
        Dependence = self.env["tmc.dependence"]
        self.doc_type_exp = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        ) or self.env["tmc.document_type"].create(
            {"name": "Expediente Test", "abbreviation": "EXP"}
        )
        self.dep_dem = Dependence.search([("abbreviation", "=", "DEM")], limit=1) or (
            Dependence.create({"name": "DEM Test", "abbreviation": "DEM"})
        )
        self.dep_int = Dependence.create(
            {"name": "Interna 017", "abbreviation": "INT017", "is_internal": True}
        )
        self.dep_jur = Dependence.create({"name": "Jur 017", "abbreviation": "J017"})
        Users = self.env["res.users"].with_context(no_reset_password=True)
        user_group = self.env.ref("me.group_user")
        self.operator_a = Users.create(
            {
                "name": "Op A 017",
                "login": "op_a_017@test.com",
                "group_ids": [(6, 0, [user_group.id])],
            }
        )
        self.operator_b = Users.create(
            {
                "name": "Op B 017",
                "login": "op_b_017@test.com",
                "group_ids": [(6, 0, [user_group.id])],
            }
        )
        self.manager = Users.create(
            {
                "name": "Manager 017",
                "login": "mgr_017@test.com",
                "group_ids": [(6, 0, [self.env.ref("me.group_manager").id])],
            }
        )
        today = fields.Date.today()
        self.exp = self.env["tmc.document_exp"].create(
            {
                "dependence_id": self.dep_dem.id,
                "document_type_id": self.doc_type_exp.id,
                "number": 37001,
                "period": str(today.year),
                "jurisdiction_dependence_id": self.dep_jur.id,
                "intake_date": today,
                "date": today,
            }
        )
        self.exp.document_movement_ids.unlink()
        self.env["me.document_movement"].create(
            {
                "document_exp_id": self.exp.id,
                "date": fields.Datetime.now(),
                "origin_dependence_id": self.dep_dem.id,
                "destination_dependence_id": self.dep_int.id,
                "user_id": self.operator_a.id,
            }
        )

    def _archive(self, user, movement_type="archive", **extra):
        vals = {
            "document_exp_id": self.exp.id,
            "date": fields.Datetime.now(),
            "origin_dependence_id": self.dep_int.id,
            "movement_type": movement_type,
        }
        vals.update(extra)
        return self.env["me.document_movement"].with_user(user).create(vals)

    def test_holder_can_archive(self):
        mov = self._archive(self.operator_a)
        self.assertFalse(mov.user_id)
        self.assertEqual(self.exp.state, "archived")

    def test_holder_can_attach_to_legajo(self):
        legajo = _make_legajo(self.env, 901)
        mov = self._archive(self.operator_a, "legajo", legajo_id=legajo.id)
        self.assertFalse(mov.user_id)
        self.assertEqual(self.exp.state, "in_legajo")

    def test_non_holder_cannot_archive(self):
        with self.assertRaises(AccessError):
            self._archive(self.operator_b)

    def test_operator_cannot_bring_back_archived(self):
        self._archive(self.operator_a)
        with self.assertRaises(AccessError):
            self.env["me.document_movement"].with_user(self.operator_a).create(
                {
                    "document_exp_id": self.exp.id,
                    "date": fields.Datetime.now(),
                    "origin_dependence_id": self.dep_int.id,
                    "destination_dependence_id": self.dep_int.id,
                    "user_id": self.operator_a.id,
                }
            )

    def test_manager_can_bring_back_archived(self):
        self._archive(self.operator_a)
        mov = (
            self.env["me.document_movement"]
            .with_user(self.manager)
            .create(
                {
                    "document_exp_id": self.exp.id,
                    "date": fields.Datetime.now(),
                    "origin_dependence_id": self.dep_int.id,
                    "destination_dependence_id": self.dep_int.id,
                    "user_id": self.operator_b.id,
                }
            )
        )
        self.assertEqual(self.exp.state, "at_tribunal")
        self.assertEqual(self.exp.current_holder_id, self.operator_b)
        self.assertEqual(mov.origin_dependence_id, self.dep_int)

    def test_archived_expediente_has_no_holder(self):
        self._archive(self.operator_a)
        self.assertFalse(self.exp.current_holder_id)


@tagged("post_install", "-at_install")
class TestArchiveLegajoMigration(TransactionCase):
    """EPIC-007/TASK-017: legacy movements to ARCH / LEG become typed movements."""

    def setUp(self):
        super().setUp()
        Dependence = self.env["tmc.dependence"]
        self.dep_arch = Dependence.search([("abbreviation", "=", "ARCH")], limit=1)
        self.dep_leg = Dependence.search([("abbreviation", "=", "LEG")], limit=1)
        self.dep_dem = Dependence.search([("abbreviation", "=", "DEM")], limit=1) or (
            Dependence.create({"name": "DEM Test", "abbreviation": "DEM"})
        )
        self.dep_jur = Dependence.create({"name": "Jur 017M", "abbreviation": "J017M"})
        doc_type = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        ) or self.env["tmc.document_type"].create(
            {"name": "Expediente Test", "abbreviation": "EXP"}
        )
        today = fields.Date.today()
        self.exp = self.env["tmc.document_exp"].create(
            {
                "dependence_id": self.dep_dem.id,
                "document_type_id": doc_type.id,
                "number": 37002,
                "period": str(today.year),
                "jurisdiction_dependence_id": self.dep_jur.id,
                "intake_date": today,
                "date": today,
            }
        )
        self.exp.document_movement_ids.unlink()

    def _legacy_movement(self, destination, legajo=None):
        movement = self.env["me.document_movement"].create(
            {
                "document_exp_id": self.exp.id,
                "date": fields.Datetime.now(),
                "origin_dependence_id": self.dep_dem.id,
                "movement_type": "legajo" if legajo else "archive",
                "legajo_id": legajo.id if legajo else False,
            }
        )
        self.env.flush_all()
        self.env.cr.execute(
            "UPDATE me_document_movement SET movement_type = %s, "
            "destination_dependence_id = %s, user_id = %s WHERE id = %s",
            ("transfer", destination.id, self.env.user.id, movement.id),
        )
        self.env.invalidate_all()
        return movement

    def _migrate(self):
        import importlib.util
        import os

        path = os.path.join(
            os.path.dirname(__file__),
            "..",
            "migrations",
            "19.0.1.0.4",
            "post-migration.py",
        )
        spec = importlib.util.spec_from_file_location(
            "me_post_migration_19_0_1_0_4", path
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.env.flush_all()
        module.migrate(self.env.cr, None)
        self.env.invalidate_all()

    def test_migration_converts_archive_and_legajo_movements(self):
        archive = self._legacy_movement(self.dep_arch)
        legajo = _make_legajo(self.env, 910)
        attach = self._legacy_movement(self.dep_leg, legajo=legajo)
        self._migrate()
        self.assertEqual(archive.movement_type, "archive")
        self.assertFalse(archive.destination_dependence_id)
        self.assertFalse(archive.user_id)
        self.assertEqual(attach.movement_type, "legajo")
        self.assertFalse(attach.destination_dependence_id)
        self.assertEqual(attach.legajo_id, legajo)
        self.assertIn(legajo, self.exp.related_document_ids)

    def test_migration_recalculates_state_and_is_idempotent(self):
        self._legacy_movement(self.dep_arch)
        self._migrate()
        self.assertEqual(self.exp.state, "archived")
        self.assertTrue(self.exp.is_currently_internal)
        self._migrate()
        self.assertEqual(self.exp.state, "archived")


@tagged("post_install", "-at_install")
class TestIntakeDatesInLocalTime(TransactionCase):
    """EPIC-007/TASK-015: intake validations use the user's local date, not UTC."""

    # 01:00 UTC is 22:00 of the previous day in Buenos Aires
    NOW_UTC = "2026-06-15 01:00:00"
    LOCAL_TODAY = date(2026, 6, 14)
    UTC_TODAY = date(2026, 6, 15)

    def setUp(self):
        super().setUp()
        Dependence = self.env["tmc.dependence"]
        self.doc_type_exp = self.env["tmc.document_type"].search(
            [("abbreviation", "=", "EXP")], limit=1
        ) or self.env["tmc.document_type"].create(
            {"name": "Expediente Test", "abbreviation": "EXP"}
        )
        self.dep_dem = Dependence.search([("abbreviation", "=", "DEM")], limit=1) or (
            Dependence.create({"name": "DEM Test", "abbreviation": "DEM"})
        )
        self.dep_int = Dependence.create(
            {"name": "Interna 015", "abbreviation": "INT015", "is_internal": True}
        )
        self.dep_jur = Dependence.create({"name": "Jur 015", "abbreviation": "J015"})
        self.number = 38000

    def _env_tz(self, tz):
        return self.env(context=dict(self.env.context, tz=tz))

    def _create_exp(self, env, intake_date):
        self.number += 1
        return env["tmc.document_exp"].create(
            {
                "dependence_id": self.dep_dem.id,
                "document_type_id": self.doc_type_exp.id,
                "number": self.number,
                "period": "2026",
                "jurisdiction_dependence_id": self.dep_jur.id,
                "intake_date": intake_date,
                "date": date(2026, 6, 1),
            }
        )

    def _create_movement(self, env, exp, when):
        return env["me.document_movement"].create(
            {
                "document_exp_id": exp.id,
                "date": when,
                "origin_dependence_id": self.dep_dem.id,
                "destination_dependence_id": self.dep_int.id,
            }
        )

    def test_intake_date_of_local_tomorrow_is_rejected(self):
        env = self._env_tz("America/Argentina/Buenos_Aires")
        with freeze_time(self.NOW_UTC), self.assertRaises(ValidationError):
            self._create_exp(env, self.UTC_TODAY)

    def test_intake_date_of_local_today_is_accepted(self):
        env = self._env_tz("America/Argentina/Buenos_Aires")
        with freeze_time(self.NOW_UTC):
            exp = self._create_exp(env, self.LOCAL_TODAY)
        self.assertEqual(exp.intake_date, self.LOCAL_TODAY)

    def test_movement_with_local_date_before_intake_is_rejected(self):
        env = self._env_tz("America/Argentina/Buenos_Aires")
        with freeze_time(self.NOW_UTC):
            exp = self._create_exp(env, self.LOCAL_TODAY)
            exp.document_movement_ids.unlink()
            # 01:00 UTC of the 14th is 22:00 of the 13th in Buenos Aires
            with self.assertRaises(ValidationError):
                self._create_movement(env, exp, datetime(2026, 6, 14, 1, 0, 0))

    def test_movement_with_local_date_equal_to_intake_is_accepted(self):
        env = self._env_tz("America/Argentina/Buenos_Aires")
        with freeze_time(self.NOW_UTC):
            exp = self._create_exp(env, self.LOCAL_TODAY)
            exp.document_movement_ids.unlink()
            movement = self._create_movement(env, exp, datetime(2026, 6, 14, 5, 0, 0))
        self.assertTrue(movement)

    def test_automatic_movements_are_created_near_local_midnight(self):
        env = self._env_tz("America/Argentina/Buenos_Aires")
        with freeze_time("2026-06-15 02:59:59"):
            exp = self._create_exp(env, self.LOCAL_TODAY)
        self.assertEqual(len(exp.document_movement_ids), 2)

    def test_utc_user_keeps_the_utc_date(self):
        env = self._env_tz("UTC")
        with freeze_time(self.NOW_UTC):
            exp = self._create_exp(env, self.UTC_TODAY)
        self.assertEqual(exp.intake_date, self.UTC_TODAY)
