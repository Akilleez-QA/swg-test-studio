"""Avoid repeated full JSON scans in the queue's existing SQLite conflict guard.

For the owner of a quiescent board only, inside its explicit maintenance
transaction, call install(connection) and commit through the normal owner.
Requires SQLite 3.35+. Does not open a database or change any queue rows.
Existing CREATE TRIGGER IF NOT EXISTS calls preserve the optimized guard.
"""
import sqlite3

ORIGINAL = """CREATE TRIGGER IF NOT EXISTS fresh_766_protection BEFORE UPDATE OF body ON board
      WHEN EXISTS (
        SELECT 1 FROM json_each(NEW.body,'$.fresh766') f
        JOIN json_each(NEW.body,'$.jobs') j
        WHERE json_extract(f.value,'$.status') IN ('assigned','running','quarantined')
          AND (
            json_extract(NEW.body,'$.epoch') IS NOT json_extract(OLD.body,'$.epoch')
            OR json_extract(NEW.body,'$.realm.generation') IS NOT json_extract(OLD.body,'$.realm.generation')
            OR (j.key=f.key AND j.value IS NOT json_extract(OLD.body,'$.jobs.'||j.key))
            OR (json_extract(j.value,'$.status') IN ('running','assigned','claimed','quarantined','recovering','reconciled')
                AND (
                  (json_extract(f.value,'$.tester')=json_extract(j.value,'$.tester')
                   AND json_type(j.value,'$.tester_detached') IS NOT 'object'
                   AND json_type(f.value,'$.tester_detached') IS NOT 'object')
                  OR json_type(j.value,'$.pending')='object'
                  OR (json_extract(j.value,'$.plan.kind')='maintenance'
                      AND json_type(j.value,'$.service_check')='object')
                  OR EXISTS (SELECT 1 FROM json_each(j.value,'$.locks') a
                             JOIN json_each(f.value,'$.locks') b ON a.value=b.value)))))
    BEGIN SELECT RAISE(ABORT,'Fresh tester, assignment or service conflict'); END"""

OPTIMIZED = """CREATE TRIGGER IF NOT EXISTS fresh_766_protection BEFORE UPDATE OF body ON board
      WHEN EXISTS (
        WITH owners AS MATERIALIZED (
          SELECT key,value FROM json_each(NEW.body,'$.fresh766')
          WHERE json_extract(value,'$.status') IN ('assigned','running','quarantined')
        ), jobs AS MATERIALIZED (
          SELECT key,value,json_extract(value,'$.status') AS status FROM json_each(NEW.body,'$.jobs')
        ), changed AS MATERIALIZED (
          SELECT json_extract(NEW.body,'$.epoch') IS NOT json_extract(OLD.body,'$.epoch')
              OR json_extract(NEW.body,'$.realm.generation') IS NOT json_extract(OLD.body,'$.realm.generation') AS flag
        )
        SELECT 1 FROM owners f CROSS JOIN changed CROSS JOIN jobs j
        WHERE (changed.flag
            OR (j.key=f.key AND j.value IS NOT json_extract(OLD.body,'$.jobs.'||j.key))
            OR (j.status IN ('running','assigned','claimed','quarantined','recovering','reconciled')
                AND (
                  (json_extract(f.value,'$.tester')=json_extract(j.value,'$.tester')
                   AND json_type(j.value,'$.tester_detached') IS NOT 'object'
                   AND json_type(f.value,'$.tester_detached') IS NOT 'object')
                  OR json_type(j.value,'$.pending')='object'
                  OR (json_extract(j.value,'$.plan.kind')='maintenance'
                      AND json_type(j.value,'$.service_check')='object')
                  OR EXISTS (SELECT 1 FROM json_each(j.value,'$.locks') a
                             JOIN json_each(f.value,'$.locks') b ON a.value=b.value)))))
    BEGIN SELECT RAISE(ABORT,'Fresh tester, assignment or service conflict'); END"""


def _stored(sql):
    return sql.replace("CREATE TRIGGER IF NOT EXISTS ", "CREATE TRIGGER ", 1)


def _definition(connection):
    return connection.execute(
        "SELECT sql FROM main.sqlite_master WHERE type='trigger' "
        "AND tbl_name='board' AND name='fresh_766_protection'"
    ).fetchone()


def install(connection):
    """Replace only the exact stock definition. Never commit the caller's work."""
    if sqlite3.sqlite_version_info < (3, 35) or not connection.in_transaction:
        raise ValueError("Require SQLite 3.35+ and explicit transaction")
    connection.execute("SAVEPOINT optimize_queue_guard")
    try:
        old = _definition(connection)
        if old is None or old[0] not in (_stored(ORIGINAL), _stored(OPTIMIZED)):
            raise ValueError("Missing or changed queue guard")
        if old[0] == _stored(ORIGINAL):
            connection.execute("DROP TRIGGER main.fresh_766_protection")
            connection.execute(OPTIMIZED)
        if _definition(connection)[0] != _stored(OPTIMIZED):
            raise ValueError("Guard replacement not verified")
    except BaseException:
        connection.execute("ROLLBACK TO optimize_queue_guard")
        connection.execute("RELEASE optimize_queue_guard")
        raise
    connection.execute("RELEASE optimize_queue_guard")
