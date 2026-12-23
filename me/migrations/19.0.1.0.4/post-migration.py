from odoo import SUPERUSER_ID, api

from odoo.addons.me.models.context_flags import CREATE_IN_PROGRESS


def migrate(cr, version):
    # Archive and Legajo stop being destinations: their movements become typed
    env = api.Environment(cr, SUPERUSER_ID, {})
    env = env(context=dict(env.context, me_create_in_progress=CREATE_IN_PROGRESS))
    Movement = env["me.document_movement"]
    for abbreviation, movement_type in (("ARCH", "archive"), ("LEG", "legajo")):
        movements = Movement.search(
            [("destination_dependence_id.abbreviation", "=", abbreviation)]
        )
        movements.write(
            {
                "movement_type": movement_type,
                "destination_dependence_id": False,
                "user_id": False,
            }
        )
