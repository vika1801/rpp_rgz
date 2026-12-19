from sqlalchemy import Sequence, text

from app.db import Base, engine


def main():
    with engine.begin() as conn:
        Sequence("application_number").create(conn, checkfirst=True)
        Base.metadata.create_all(conn)
        conn.execute(
            text("""
            CREATE OR REPLACE FUNCTION prevent_history_change() RETURNS trigger
            LANGUAGE plpgsql AS $$ BEGIN
                RAISE EXCEPTION 'History is append-only';
            END; $$
        """)
        )
        conn.execute(text("DROP TRIGGER IF EXISTS history_append_only ON history"))
        conn.execute(
            text("""
            CREATE TRIGGER history_append_only BEFORE UPDATE OR DELETE OR TRUNCATE ON history
            FOR EACH STATEMENT EXECUTE FUNCTION prevent_history_change()
        """)
        )


if __name__ == "__main__":
    main()
