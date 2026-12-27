"""Supervise the loopback Worker privately. No administrative HTTP routes."""

import json
import os
import re
import select
import subprocess
import time
from pathlib import Path

from . import StudyError, require
from .records import INTAKE_LIMIT, unique_fields

BRIDGE = Path(__file__).with_name("bridge.mjs")


class NodeQueue:
    def __init__(self, key, tickets):
        try:
            self._child = subprocess.Popen(
                ["node", str(BRIDGE)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, start_new_session=True,
            )
        except OSError:
            raise StudyError("Local Worker unavailable") from None
        try:
            self.url = self._request("start", key=key, tickets=tickets)["url"]
            require(re.fullmatch(r"http://127\.0\.0\.1:[0-9]{1,5}", self.url))
        except BaseException:
            self.close()
            raise

    def _request(self, op, **args):
        try:
            child = self._child
            child.stdin.write(json.dumps(dict(op=op, **args)).encode() + b"\n")
            child.stdin.flush()
            deadline = time.monotonic() + 20
            data = bytearray()
            while not data.endswith(b"\n"):
                timeout = max(deadline - time.monotonic(), 0)
                require(select.select([child.stdout], [], [], timeout)[0])
                chunk = os.read(child.stdout.fileno(), 65536)
                require(chunk and len(data) < 1024 * 1024)
                data.extend(chunk)
            reply = json.loads(data)
            require(type(reply) is dict and reply.keys() == {"result"})
            return reply["result"]
        except (OSError, ValueError, TypeError):
            raise StudyError("Local Worker unavailable") from None

    def expire(self):
        return self._request("expire")

    def snapshot(self):
        return self._request("snapshot")

    def purge(self, digests):
        self._request("purge", digests=digests)

    def revoke_unused(self, digest, *, attempted=True):
        # The disposable Worker never receives offline attempt information.
        return self._request("revoke_unused", digest=digest) is True

    def close(self):
        child = self._child
        if not child.stdin.closed:
            try:
                child.stdin.close()  # EOF drains any outstanding command before disposal.
            except BrokenPipeError:
                pass
        try:
            child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        finally:
            child.stdout.close()
        require(child.returncode == 0)


class DiskQueue:
    """Private, on-machine D1-format copy. No hosted credentials or transport."""

    def __init__(self, db, remember):
        self.db = db
        self.remember = remember

    def expire(self):
        now = int(time.time())
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            expired = self.db.execute("""
                SELECT digest,receipt FROM redemptions LEFT JOIN quality USING(receipt)
                WHERE received_at IS NULL OR received_at <= ?
                UNION ALL
                SELECT digest,NULL FROM tickets WHERE valid_until <= ?
                AND NOT EXISTS (SELECT 1 FROM redemptions WHERE digest=tickets.digest)
            """, (now - INTAKE_LIMIT, now)).fetchall()
            if expired:
                self.remember({r["digest"]: r["receipt"] is not None for r in expired})
                self.db.executemany("DELETE FROM tickets WHERE digest=?", [(r["digest"],) for r in expired])
        return expired

    def snapshot(self):
        def rows(table):
            return [dict(row) for row in self.db.execute("SELECT * FROM " + table)]

        with self.db:
            self.db.execute("BEGIN")
            packet = dict(joins=rows("redemptions"), evidence=rows("evidence"),
                          quality=rows("quality"), consents=rows("consents"))
        for row in packet["evidence"]:
            row["observation"] = json.loads(row["observation"], object_pairs_hook=unique_fields)
        for row in packet["consents"]:
            require(row["canvas"] in (0, 1))
            row["canvas"] = bool(row["canvas"])
        return packet

    def purge(self, digests):
        # Keep the verified receipt closed even if only older copies survive
        # a crash immediately after this purge.
        self.remember()
        with self.db:
            self.db.executemany("DELETE FROM tickets WHERE digest=?", [(d,) for d in digests])
            require(not self.db.execute("""
                SELECT 1 FROM tickets WHERE digest IN (SELECT value FROM json_each(?))
            """, (json.dumps(digests),)).fetchone())
            require(not self.db.execute("PRAGMA foreign_key_check").fetchone())

    def revoke_unused(self, digest, *, attempted=True):
        with self.db:
            removed = self.db.execute("""
                DELETE FROM tickets WHERE digest=? AND NOT EXISTS (
                    SELECT 1 FROM redemptions WHERE digest=tickets.digest)
            """, (digest,)).rowcount == 1
            if removed:
                # The independent guard must commit before the queue transaction.
                self.remember({digest: attempted})
            return removed
