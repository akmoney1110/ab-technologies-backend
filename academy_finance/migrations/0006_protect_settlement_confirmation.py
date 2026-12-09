from django.db import migrations


def protect_confirmation(apps, schema_editor):

    model = apps.get_model(
        "academy_finance",
        "SettlementConfirmation",
    )

    table = schema_editor.quote_name(
        model._meta.db_table
    )

    vendor = schema_editor.connection.vendor

    if vendor == "postgresql":

        schema_editor.execute("""
            CREATE FUNCTION fta_block_settlement_change()
            RETURNS trigger AS $$
            BEGIN
                RAISE EXCEPTION
                    'Settlement confirmations are immutable';
            END;
            $$ LANGUAGE plpgsql;
        """)

        schema_editor.execute(f"""
            CREATE TRIGGER fta_settlement_immutable
            BEFORE UPDATE OR DELETE ON {table}
            FOR EACH ROW
            EXECUTE FUNCTION fta_block_settlement_change();
        """)

        schema_editor.execute(f"""
            CREATE TRIGGER fta_settlement_no_truncate
            BEFORE TRUNCATE ON {table}
            FOR EACH STATEMENT
            EXECUTE FUNCTION fta_block_settlement_change();
        """)

    elif vendor == "sqlite":

        schema_editor.execute(f"""
            CREATE TRIGGER fta_settlement_no_update
            BEFORE UPDATE ON {table}
            BEGIN
                SELECT RAISE(
                    ABORT,
                    'Settlement confirmations are immutable'
                );
            END;
        """)

        schema_editor.execute(f"""
            CREATE TRIGGER fta_settlement_no_delete
            BEFORE DELETE ON {table}
            BEGIN
                SELECT RAISE(
                    ABORT,
                    'Settlement confirmations are immutable'
                );
            END;
        """)

    else:

        raise RuntimeError(
            "Unsupported financial database."
        )


def remove_protection(apps, schema_editor):

    model = apps.get_model(
        "academy_finance",
        "SettlementConfirmation",
    )

    table = schema_editor.quote_name(
        model._meta.db_table
    )

    vendor = schema_editor.connection.vendor

    if vendor == "postgresql":

        schema_editor.execute(f"""
            DROP TRIGGER IF EXISTS
            fta_settlement_immutable ON {table};
        """)

        schema_editor.execute(f"""
            DROP TRIGGER IF EXISTS
            fta_settlement_no_truncate ON {table};
        """)

        schema_editor.execute("""
            DROP FUNCTION IF EXISTS
            fta_block_settlement_change();
        """)

    elif vendor == "sqlite":

        schema_editor.execute("""
            DROP TRIGGER IF EXISTS
            fta_settlement_no_update;
        """)

        schema_editor.execute("""
            DROP TRIGGER IF EXISTS
            fta_settlement_no_delete;
        """)


class Migration(migrations.Migration):

    dependencies = [
        (
            "academy_finance",
            "0005_settlementconfirmation",
        ),
    ]

    operations = [
        migrations.RunPython(
            protect_confirmation,
            remove_protection,
        ),
    ]
