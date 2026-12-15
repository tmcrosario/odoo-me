from odoo import SUPERUSER_ID, api

XMLIDS = (
    "tmc",
    "me",
    "voc",
    "sec",
    "fc",
    "cf",
    "dal",
    "dat",
    "dcd",
    "daf",
    "dic",
    "afc",
    "arch",
    "leg",
)


def migrate(cr, version):
    # dependence_data.xml is noupdate: a DB that already had the dependences
    # (created by tmc_data in the same upgrade) never gets is_internal from it
    env = api.Environment(cr, SUPERUSER_ID, {})
    for abbr in XMLIDS:
        dependence = env.ref(
            f"tmc_data.tmc_dependence_{abbr}", raise_if_not_found=False
        )
        if dependence and not dependence.is_internal:
            dependence.is_internal = True
