from django.db import migrations


def protect_ledger(apps, schema_editor):

    vendor = schema_editor.connection.vendor

    Ledger = apps.get_model(
        "academy_finance",
        "LedgerEntry"
    )

    table = schema_editor.quote_name(
        Ledger._meta.db_table
    )

    if vendor == "postgresql":

        schema_editor.execute("""
            CREATE FUNCTION fta_protect_ledger_entry()
            RETURNS trigger
            LANGUAGE plpgsql
            AS $$
            BEGIN
                RAISE EXCEPTION
                    'Financial ledger entries are immutable';
            END;
            $$;
        """)

        schema_editor.execute(f"""
            CREATE TRIGGER fta_ledger_no_mutation
            BEFORE UPDATE OR DELETE ON {table}
            FOR EACH ROW
            EXECUTE FUNCTION fta_protect_ledger_entry();
        """)

        schema_editor.execute(f"""
            CREATE TRIGGER fta_ledger_no_truncate
            BEFORE TRUNCATE ON {table}
            FOR EACH STATEMENT
            EXECUTE FUNCTION fta_protect_ledger_entry();
        """)

    elif vendor == "sqlite":

        schema_editor.execute(f"""
            CREATE TRIGGER fta_ledger_no_update
            BEFORE UPDATE ON {table}
            BEGIN
                SELECT RAISE(
                    ABORT,
                    'Financial ledger entries are immutable'
                );
            END;
        """)

        schema_editor.execute(f"""
            CREATE TRIGGER fta_ledger_no_delete
            BEFORE DELETE ON {table}
            BEGIN
                SELECT RAISE(
                    ABORT,
                    'Financial ledger entries are immutable'
                );
            END;
        """)

    else:
        raise RuntimeError(
            f"Unsupported financial database: {vendor}"
        )


def remove_protection(apps, schema_editor):

    vendor = schema_editor.connection.vendor

    Ledger = apps.get_model(
        "academy_finance",
        "LedgerEntry"
    )

    table = schema_editor.quote_name(
        Ledger._meta.db_table
    )

    if vendor == "postgresql":

        schema_editor.execute(f"""
            DROP TRIGGER IF EXISTS
            fta_ledger_no_mutation ON {table};
        """)

        schema_editor.execute(f"""
            DROP TRIGGER IF EXISTS
            fta_ledger_no_truncate ON {table};
        """)

        schema_editor.execute("""
            DROP FUNCTION IF EXISTS
            fta_protect_ledger_entry();
        """)

    elif vendor == "sqlite":

        schema_editor.execute("""
            DROP TRIGGER IF EXISTS
            fta_ledger_no_update;
        """)

        schema_editor.execute("""
            DROP TRIGGER IF EXISTS
            fta_ledger_no_delete;
        """)


class Migration(migrations.Migration):

    dependencies = [
        ("academy_finance", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(
            protect_ledger,
            remove_protection
        ),
    ]
