from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestRaaEntry(TransactionCase):
    """Smoke tests for the RAA entry wizard and its number ranges."""

    def setUp(self):
        super().setUp()
        self.dependence = self.env["tmc.dependence"].create(
            {"name": "RAA Test Dependence", "abbreviation": "RAAT"}
        )
        self.document_type = self.env["tmc.document_type"].create(
            {"name": "RAA Test Type", "abbreviation": "RTT"}
        )
        self.entry = self.env["raa.entry"].create(
            {
                "period": "2026",
                "dependence_id": self.dependence.id,
                "document_type_id": self.document_type.id,
            }
        )

    def _add_range(self, number_from, number_to):
        return self.env["raa.number_range"].create(
            {
                "registry_aa_id": self.entry.id,
                "number_from": number_from,
                "number_to": number_to,
            }
        )

    def test_range_rejects_inverted_bounds(self):
        with self.assertRaises(ValidationError):
            self._add_range(5, 3)

    def test_range_rejects_numbers_below_one(self):
        with self.assertRaises(ValidationError):
            self._add_range(0, 3)

    def test_range_rejects_numbers_above_limit(self):
        with self.assertRaises(ValidationError):
            self._add_range(1, 10000)

    def test_create_registry_without_ranges_fails(self):
        with self.assertRaises(UserError):
            self.entry.create_registry_aa()

    def test_create_registry_creates_documents_once(self):
        self._add_range(1, 3)
        self.entry.create_registry_aa()
        registries = self.env["raa.registry_aa"].search(
            [
                ("document_id.dependence_id", "=", self.dependence.id),
                ("document_id.document_type_id", "=", self.document_type.id),
            ]
        )
        self.assertEqual(sorted(registries.mapped("document_id.number")), [1, 2, 3])
        # Running it again must not duplicate anything
        self.entry.create_registry_aa()
        self.assertEqual(
            self.env["raa.registry_aa"].search_count([("id", "in", registries.ids)]),
            3,
        )

    def test_search_missing_reports_gaps(self):
        self._add_range(1, 1)
        self._add_range(3, 3)
        self.entry.create_registry_aa()
        result = self.entry.search_missing()
        self.assertEqual(result["last"], 3)
        self.assertEqual(result["missing"], ["000002"])

    def test_dependence_filter_context_keeps_current_classifier_only(self):
        classifier = self.env["tmc.classifier"].search(
            [("kind", "=", "institutional"), ("due_date", "=", False)], limit=1
        ) or self.env["tmc.classifier"].create(
            {"kind": "institutional", "period": "2026"}
        )
        order = self.env["tmc.dependence_order"].create(
            {
                "code": "9.98.01",
                "dependence_id": self.dependence.id,
                "classifier_ids": [(4, classifier.id)],
            }
        )
        self.assertTrue(order.in_current_classifier)
        other = self.env["tmc.dependence"].create({"name": "RAA Out Of Classifier"})
        Dependence = self.env["tmc.dependence"].with_context(
            search_default_filter_current_classifier=True
        )
        names = [name for _id, name in Dependence.name_search("RAA")]
        self.assertIn(self.dependence.display_name, names)
        self.assertNotIn(other.display_name, names)
