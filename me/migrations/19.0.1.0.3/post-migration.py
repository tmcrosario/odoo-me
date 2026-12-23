def migrate(cr, version):
    # Registries created before the intake date was mirrored carry the load day
    cr.execute("SELECT to_regclass('raa_registry_aa')")
    if not cr.fetchone()[0]:
        return
    cr.execute(
        """
        UPDATE raa_registry_aa r
           SET entry_date = e.intake_date
          FROM tmc_document_exp e
         WHERE e.document_id = r.document_id
           AND e.intake_date IS NOT NULL
           AND r.entry_date IS DISTINCT FROM e.intake_date
        """
    )
