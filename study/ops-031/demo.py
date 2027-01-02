"""Simulate a single-user rotation with labels only. No credentials or AWS calls."""
from dataclasses import dataclass


@dataclass
class Rotation:
    current: str = "v1"
    accepted: str = "v1"
    previous: str = ""

    def rotate(self, candidate):
        if not candidate or candidate == self.current:
            raise ValueError("Use a distinct version label")
        self.previous = self.current
        self.accepted = candidate
        self.current = candidate


@dataclass
class Task:
    injected: str
    connected: bool = False

    @classmethod
    def start(cls, rotation, pinned=None):
        # Model the single snapshot at ECS task startup.
        return cls(rotation.current if pinned is None else pinned)

    def checkout(self, rotation, force_fresh=False):
        # One database session models one slot in a connection pool.
        if self.connected and not force_fresh:
            return "reused session"
        self.connected = self.injected == rotation.accepted
        return "new login OK" if self.connected else "authentication failed"


if __name__ == "__main__":
    db = Rotation()
    old = Task.start(db)
    print("09:55 Original task", old.checkout(db))
    db.rotate("v2")
    print("10:01 Existing request", old.checkout(db))
    print("10:15 Old task reconnects", old.checkout(db, force_fresh=True))
    new = Task.start(db)
    print("10:16 New task", new.checkout(db))
    print("10:31 New task reconnects", new.checkout(db, force_fresh=True))
    print("Pinned to old version", Task.start(db, pinned="v1").checkout(db))
    db.current = db.previous
    print("Label-only rollback", Task.start(db).checkout(db))
