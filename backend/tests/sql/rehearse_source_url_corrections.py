from pathlib import Path

import psycopg


REPO_ROOT = Path(__file__).resolve().parents[3]
SQL_DIR = REPO_ROOT / "docs" / "evaluation" / "sql"
FIXTURE_DIR = Path(__file__).resolve().parent


def execute_file(connection, path: Path) -> None:
    connection.execute(path.read_text(encoding="utf-8"), prepare=False)


def main() -> None:
    with psycopg.connect("", autocommit=True) as connection:
        execute_file(
            connection,
            FIXTURE_DIR / "source_registry_url_corrections_fixture.sql",
        )
        execute_file(
            connection,
            SQL_DIR / "source_registry_url_corrections_forward_2026-12-03.sql",
        )
        execute_file(
            connection,
            FIXTURE_DIR / "assert_source_url_forward.sql",
        )

        connection.execute(
            "UPDATE private.source_registry "
            "SET status = 'active' "
            "WHERE source_key = 'rta-driver-licensing'",
            prepare=False,
        )
        try:
            execute_file(
                connection,
                SQL_DIR / "source_registry_url_corrections_rollback_2026-12-03.sql",
            )
        except psycopg.errors.RaiseException as exc:
            if "Rollback requires all 11 rows to remain unchanged and held" not in str(exc):
                raise
        else:
            raise AssertionError(
                "Rollback unexpectedly succeeded after a source left pending_review"
            )

        # The failed script intentionally leaves its explicit transaction aborted.
        connection.execute("ROLLBACK", prepare=False)
        connection.execute(
            "UPDATE private.source_registry "
            "SET status = 'pending_review' "
            "WHERE source_key = 'rta-driver-licensing'",
            prepare=False,
        )
        execute_file(
            connection,
            SQL_DIR / "source_registry_url_corrections_rollback_2026-12-03.sql",
        )
        execute_file(
            connection,
            FIXTURE_DIR / "assert_source_url_rollback.sql",
        )

    print(
        "Disposable PostgreSQL rehearsal passed: forward update, audit controls, "
        "rollback refusal after state drift, and complete rollback restoration."
    )


if __name__ == "__main__":
    main()
