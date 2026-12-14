from odoo import fields


def current_classifier(env):
    """Return the current institutional classifier, creating it if missing."""
    Classifier = env["tmc.classifier"]
    classifier = Classifier.search(
        [("kind", "=", "institutional"), ("due_date", "=", False)], limit=1
    )
    return classifier or Classifier.create(
        {
            "kind": "institutional",
            "period": str(fields.Date.today().year),
        }
    )
