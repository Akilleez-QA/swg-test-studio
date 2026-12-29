"""Exact, reversible queue guard change under caller-owned maintenance.

Requires the adjacent queue_guard module. The board owner must authenticate,
quiesce writers, open an exclusive transaction, and check the live board
before calling change. No board rows are written. Commit only after checking
the returned definition and the protected state again.
"""
from hashlib import sha256

if __package__:
    from . import queue_guard as guard
else:
    import queue_guard as guard


def definition(connection):
    row = guard._definition(connection)
    for name, sql in (("stock", guard.ORIGINAL), ("optimized", guard.OPTIMIZED)):
        if row and row[0] == guard._stored(sql):
            return name, sha256(row[0].encode()).hexdigest()
    raise ValueError("Unrecognized queue guard")


def change(connection, *, expected, target):
    if not connection.in_transaction:
        raise ValueError("Explicit maintenance transaction required")
    before, digest = definition(connection)
    if digest != expected or (before, target) not in (
            ("stock", "optimized"), ("optimized", "stock")):
        raise ValueError("Unexpected starting guard")
    connection.execute("SAVEPOINT change_queue_guard")
    try:
        if target == "optimized":
            guard.install(connection)
        else:
            connection.execute("DROP TRIGGER main.fresh_766_protection")
            connection.execute(guard.ORIGINAL)
        result = definition(connection)
        if result[0] != target:
            raise ValueError("Queue guard verification failed")
    except BaseException:
        connection.execute("ROLLBACK TO change_queue_guard")
        raise
    finally:
        connection.execute("RELEASE change_queue_guard")
    return result
