from datetime import timedelta
from unittest.mock import patch

from psycopg2 import errors as pg_errors

from odoo import fields
from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestDocumentMovement(TransactionCase):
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

        self.dep_jur = self.env["tmc.dependence"].search(
            [("name", "=", "Jurisdiccion MOV Test")], limit=1
        )
        if not self.dep_jur:
            self.dep_jur = self.env["tmc.dependence"].create(
                {
                    "name": "Jurisdiccion MOV Test",
                    "abbreviation": "MOVT",
                }
            )

        self.dep_other = self.env["tmc.dependence"].search(
            [("name", "=", "Otra Dependencia MOV Test")], limit=1
        )
        if not self.dep_other:
            self.dep_other = self.env["tmc.dependence"].create(
                {
                    "name": "Otra Dependencia MOV Test",
                    "abbreviation": "MOVT2",
                }
            )

        self.current_year = str(fields.Date.today().year)
        self.today = fields.Date.today()
        self.now = fields.Datetime.now()

        self.document_exp = self.env["tmc.document_exp"].create(
            {
                "dependence_id": self.dep_dem.id,
                "document_type_id": self.doc_type_exp.id,
                "number": 88881,
                "period": self.current_year,
                "jurisdiction_dependence_id": self.dep_jur.id,
                "intake_date": self.today,
                "date": self.today,
            }
        )

    def _make_movement(self, **kwargs):
        """Create a movement with overridable defaults."""
        vals = {
            "document_exp_id": self.document_exp.id,
            "date": self.now,
            "origin_dependence_id": self.dep_dem.id,
            "destination_dependence_id": self.dep_other.id,
        }
        vals.update(kwargs)
        return self.env["me.document_movement"].create(vals)

    def test_movement_without_origin_raises(self):
        with self.assertRaises(pg_errors.NotNullViolation):
            self.env["me.document_movement"].create(
                {
                    "document_exp_id": self.document_exp.id,
                    "date": self.now,
                    "destination_dependence_id": self.dep_other.id,
                }
            )

    def test_movement_without_destination_raises(self):
        with self.assertRaises(pg_errors.NotNullViolation):
            self.env["me.document_movement"].create(
                {
                    "document_exp_id": self.document_exp.id,
                    "date": self.now,
                    "origin_dependence_id": self.dep_dem.id,
                }
            )

    def test_duplicate_movement_raises(self):
        fixed_date = fields.Datetime.now()
        self._make_movement(date=fixed_date)
        with self.assertRaises(pg_errors.UniqueViolation):
            self._make_movement(date=fixed_date)

    def test_same_path_different_date_does_not_raise(self):
        # Start of the UTC day: never future nor before intake_date
        date1 = fields.Datetime.from_string(str(self.today) + " 00:00:00")
        date2 = fields.Datetime.from_string(str(self.today) + " 00:00:01")
        self._make_movement(date=date1)
        mov2 = self._make_movement(date=date2)
        self.assertTrue(mov2.id)

    def test_future_date_raises(self):
        future = fields.Datetime.now() + timedelta(days=1)
        with self.assertRaises(ValidationError):
            self._make_movement(date=future)

    def test_now_movement_tolerates_clock_step_back(self):
        moment = fields.Datetime.now()
        with patch.object(
            fields.Datetime, "now", return_value=moment - timedelta(seconds=5)
        ):
            movement = self._make_movement(date=moment)
        self.assertTrue(movement.id)

    def test_date_at_tolerance_boundary_does_not_raise(self):
        moment = fields.Datetime.now()
        with patch.object(fields.Datetime, "now", return_value=moment):
            movement = self._make_movement(date=moment + timedelta(seconds=60))
        self.assertTrue(movement.id)

    def test_date_beyond_tolerance_raises(self):
        moment = fields.Datetime.now()
        with patch.object(fields.Datetime, "now", return_value=moment):
            with self.assertRaises(ValidationError):
                self._make_movement(date=moment + timedelta(seconds=61))

    def test_date_before_intake_raises(self):
        before_intake = fields.Datetime.from_string(
            str(self.today - timedelta(days=1)) + " 00:00:00"
        )
        with self.assertRaises(ValidationError):
            self._make_movement(date=before_intake)

    def test_date_equal_intake_does_not_raise(self):
        same_as_intake = fields.Datetime.from_string(str(self.today) + " 00:00:00")
        mov = self._make_movement(date=same_as_intake)
        self.assertTrue(mov.id)

    def test_valid_movement_creates_successfully(self):
        mov = self._make_movement()
        self.assertTrue(mov.id)
        self.assertEqual(mov.document_exp_id, self.document_exp)
        self.assertEqual(mov.origin_dependence_id, self.dep_dem)
        self.assertEqual(mov.destination_dependence_id, self.dep_other)


@tagged("post_install", "-at_install")
class TestFojasMovimiento(TransactionCase):
    """Page count of movements."""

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

        self.dep_jur = self.env["tmc.dependence"].create(
            {
                "name": "Jurisdiccion Fojas Test",
                "abbreviation": "JFOJ",
            }
        )

        self.dep_other = self.env["tmc.dependence"].create(
            {
                "name": "Otra Dep Fojas Test",
                "abbreviation": "OFOJ",
            }
        )

        self.current_year = str(fields.Date.today().year)
        self.today = fields.Date.today()
        self.now = fields.Datetime.now()

    def _make_document_exp(self, fojas=0, number=77770):
        return self.env["tmc.document_exp"].create(
            {
                "dependence_id": self.dep_dem.id,
                "document_type_id": self.doc_type_exp.id,
                "number": number,
                "period": self.current_year,
                "jurisdiction_dependence_id": self.dep_jur.id,
                "intake_date": self.today,
                "date": self.today,
                "fojas": fojas,
            }
        )

    def test_automatic_movements_have_is_automatic_true(self):
        exp = self._make_document_exp(number=77771)
        for mov in exp.document_movement_ids:
            self.assertTrue(
                mov.is_automatic,
                f"Movimiento {mov.id} debería tener is_automatic=True",
            )

    def test_automatic_movements_snapshot_fojas_nonzero(self):
        exp = self._make_document_exp(fojas=5, number=77772)
        for mov in exp.document_movement_ids:
            self.assertEqual(
                mov.fojas,
                5,
                f"Movimiento {mov.id} debería tener fojas=5 (snapshot)",
            )

    def test_automatic_movements_fojas_zero_when_not_loaded(self):
        exp = self._make_document_exp(fojas=0, number=77773)
        for mov in exp.document_movement_ids:
            self.assertEqual(mov.fojas, 0)

    def test_manual_movement_has_is_automatic_false(self):
        exp = self._make_document_exp(number=77774)
        mov = self.env["me.document_movement"].create(
            {
                "document_exp_id": exp.id,
                "date": self.now,
                "origin_dependence_id": self.dep_dem.id,
                "destination_dependence_id": self.dep_other.id,
            }
        )
        self.assertFalse(mov.is_automatic)

    def test_manual_movement_fojas_zero_by_default(self):
        exp = self._make_document_exp(fojas=5, number=77775)
        mov = self.env["me.document_movement"].create(
            {
                "document_exp_id": exp.id,
                "date": self.now,
                "origin_dependence_id": self.dep_dem.id,
                "destination_dependence_id": self.dep_other.id,
            }
        )
        self.assertEqual(mov.fojas, 0)

    def test_manual_movement_fojas_explicit_zero_does_not_raise(self):
        exp = self._make_document_exp(number=77776)
        mov = self.env["me.document_movement"].create(
            {
                "document_exp_id": exp.id,
                "date": self.now,
                "origin_dependence_id": self.dep_dem.id,
                "destination_dependence_id": self.dep_other.id,
                "fojas": 0,
            }
        )
        self.assertEqual(mov.fojas, 0)

    def test_default_get_preloads_fojas_from_context(self):
        exp = self._make_document_exp(fojas=7, number=77777)
        defaults = (
            self.env["me.document_movement"]
            .with_context(default_document_exp_id=exp.id)
            .default_get(["fojas"])
        )
        self.assertEqual(defaults.get("fojas"), 7)


@tagged("post_install", "-at_install")
class TestResponsibleUser011(TransactionCase):
    """Responsible user at the destination."""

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
                "name": "Jurisdiccion Resp Test",
                "abbreviation": "JRSP",
            }
        )
        self.dep_other = self.env["tmc.dependence"].create(
            {
                "name": "Otra Dep Resp Test",
                "abbreviation": "ORSP",
            }
        )

        self.today = fields.Date.today()
        self.now = fields.Datetime.now()
        self.current_year = str(fields.Date.today().year)

        self.document_exp = self.env["tmc.document_exp"].create(
            {
                "dependence_id": self.dep_dem.id,
                "document_type_id": self.doc_type_exp.id,
                "number": 99990,
                "period": self.current_year,
                "jurisdiction_dependence_id": self.dep_jur.id,
                "intake_date": self.today,
                "date": self.today,
            }
        )

    def test_user_id_default_is_session_user(self):
        internal = self.env["tmc.dependence"].create(
            {
                "name": "Interna 011 Default Test",
                "abbreviation": "ID011",
                "is_internal": True,
            }
        )
        mov = self.env["me.document_movement"].create(
            {
                "document_exp_id": self.document_exp.id,
                "date": self.now,
                "origin_dependence_id": self.dep_dem.id,
                "destination_dependence_id": internal.id,
            }
        )
        self.assertEqual(mov.user_id, self.env.user)

    def test_user_id_can_be_different_from_session(self):
        other_user = self.env.ref("base.user_demo", raise_if_not_found=False)
        if not other_user:
            other_user = self.env["res.users"].search(
                [("id", "!=", self.env.user.id)], limit=1
            )
        if not other_user:
            self.skipTest("No hay otro usuario disponible para este test")

        internal = self.env["tmc.dependence"].create(
            {"name": "Interna 011 Test", "abbreviation": "IN011", "is_internal": True}
        )
        mov = self.env["me.document_movement"].create(
            {
                "document_exp_id": self.document_exp.id,
                "date": self.now,
                "origin_dependence_id": self.dep_dem.id,
                "destination_dependence_id": internal.id,
                "user_id": other_user.id,
            }
        )
        self.assertEqual(mov.user_id, other_user)

    def test_automatic_movements_have_user_id(self):
        for mov in self.document_exp.document_movement_ids:
            self.assertTrue(
                mov.is_automatic,
                f"Movimiento {mov.id} debería ser automático",
            )
            self.assertTrue(
                mov.user_id,
                f"Movimiento automático {mov.id} debería tener user_id asignado",
            )

    def test_create_uid_set_on_movement_create(self):
        mov = self.env["me.document_movement"].create(
            {
                "document_exp_id": self.document_exp.id,
                "date": self.now,
                "origin_dependence_id": self.dep_dem.id,
                "destination_dependence_id": self.dep_other.id,
            }
        )
        self.assertEqual(mov.create_uid, self.env.user)


@tagged("post_install", "-at_install")
class TestAutoOriginPreload020(TransactionCase):
    """Origin preloaded by default_get."""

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
                "name": "Jurisdiccion Origin Test",
                "abbreviation": "JORG",
            }
        )
        self.dep_a = self.env["tmc.dependence"].create(
            {
                "name": "Dependencia A Origin Test",
                "abbreviation": "DORG_A",
            }
        )
        self.dep_b = self.env["tmc.dependence"].create(
            {
                "name": "Dependencia B Origin Test",
                "abbreviation": "DORG_B",
            }
        )

        self.today = fields.Date.today()
        self.now = fields.Datetime.now()
        self.current_year = str(fields.Date.today().year)

        self.document_exp = self.env["tmc.document_exp"].create(
            {
                "dependence_id": self.dep_dem.id,
                "document_type_id": self.doc_type_exp.id,
                "number": 55550,
                "period": self.current_year,
                "jurisdiction_dependence_id": self.dep_jur.id,
                "intake_date": self.today,
                "date": self.today,
            }
        )

    def _defaults_for_new_movement(self, document_exp=None):
        """Call default_get with the fields_list of the UI."""
        exp = document_exp or self.document_exp
        return (
            self.env["me.document_movement"]
            .with_context(default_document_exp_id=exp.id)
            .default_get(
                [
                    "is_automatic",
                    "date",
                    "origin_dependence_id",
                    "destination_dependence_id",
                    "fojas",
                    "user_id",
                ]
            )
        )

    def test_preloads_origin_from_last_movement_by_id(self):
        mov1 = self.env["me.document_movement"].create(
            {
                "document_exp_id": self.document_exp.id,
                "date": self.now,
                "origin_dependence_id": self.dep_dem.id,
                "destination_dependence_id": self.dep_a.id,
            }
        )
        mov2 = self.env["me.document_movement"].create(
            {
                "document_exp_id": self.document_exp.id,
                "date": self.now,
                "origin_dependence_id": self.dep_a.id,
                "destination_dependence_id": self.dep_b.id,
            }
        )
        self.assertGreater(mov2.id, mov1.id)

        defaults = self._defaults_for_new_movement()
        self.assertEqual(defaults.get("origin_dependence_id"), self.dep_b.id)

    def test_automatic_movements_count_as_last(self):
        automatic_movements = self.document_exp.document_movement_ids.filtered(
            "is_automatic"
        )
        if not automatic_movements:
            self.fail("No hay movimientos automáticos — TMC o ME ausentes en la DB")

        last_auto = automatic_movements.sorted("id", reverse=True)[0]
        defaults = self._defaults_for_new_movement()
        self.assertEqual(
            defaults.get("origin_dependence_id"),
            last_auto.destination_dependence_id.id,
        )

    def test_no_origin_preloaded_when_no_prior_movements(self):
        dep_jur2 = self.env["tmc.dependence"].create(
            {
                "name": "Jurisdiccion sin movs Test",
                "abbreviation": "JNOAUTO",
            }
        )
        exp_bare = self.env["tmc.document_exp"].create(
            {
                "dependence_id": self.dep_dem.id,
                "document_type_id": self.doc_type_exp.id,
                "number": 55551,
                "period": self.current_year,
                "jurisdiction_dependence_id": dep_jur2.id,
                "intake_date": self.today,
                "date": self.today,
            }
        )
        exp_bare.document_movement_ids.unlink()
        self.assertFalse(exp_bare.document_movement_ids)

        defaults = (
            self.env["me.document_movement"]
            .with_context(default_document_exp_id=exp_bare.id)
            .default_get(["origin_dependence_id"])
        )
        self.assertFalse(defaults.get("origin_dependence_id"))

    def test_no_origin_preloaded_without_context(self):
        defaults = self.env["me.document_movement"].default_get(
            ["origin_dependence_id"]
        )
        self.assertFalse(defaults.get("origin_dependence_id"))

    def test_preload_does_not_alter_fojas_or_is_automatic(self):
        defaults = self._defaults_for_new_movement()
        self.assertIn("fojas", defaults)
        self.assertFalse(defaults.get("is_automatic"))
