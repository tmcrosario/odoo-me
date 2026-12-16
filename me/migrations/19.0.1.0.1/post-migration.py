from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    # noupdate data: an upgrade does not mark already installed databases
    env = api.Environment(cr, SUPERUSER_ID, {})
    for xmlid in ("tmc_data.tmc_dependence_sec", "tmc_data.tmc_dependence_cf"):
        dependence = env.ref(xmlid, raise_if_not_found=False)
        if dependence and not dependence.is_internal:
            dependence.is_internal = True
