"""In-memory history, kept separately for each visitor (browser session).

IMPORTANT LIMITS
* Everything lives in this Python process's RAM. Restarting the app erases it.
* We keep at most HISTORY_LIMIT results per visitor and MAX_SESSIONS visitors,
  so memory use is bounded. Oldest visitors are forgotten first.
* No database, no files, no customer text written to disk.
"""
import secrets
import threading
from collections import OrderedDict, deque

SENTIMENTS = ("positive", "neutral", "negative")


def get_or_create_sid(flask_session):
    """Return this visitor's id, creating one in the signed session cookie if needed."""
    sid = flask_session.get("sid")
    if not sid:
        sid = secrets.token_hex(16)
        flask_session["sid"] = sid
    return sid


def _empty_stats():
    return {"total": 0, "rating_sum": 0, "sentiment": {s: 0 for s in SENTIMENTS}}


class HistoryStore:
    def __init__(self, history_limit=50, max_sessions=200):
        self.history_limit = history_limit
        self.max_sessions = max_sessions
        self._buckets = OrderedDict()
        self._lock = threading.Lock()

    def _bucket(self, sid):
        bucket = self._buckets.get(sid)
        if bucket is None:
            bucket = {
                "history": deque(maxlen=self.history_limit),
                "latest": {"results": [], "rejected": [], "source": None, "total_rows": 0},
                "stats": _empty_stats(),
            }
            self._buckets[sid] = bucket
            while len(self._buckets) > self.max_sessions:
                self._buckets.popitem(last=False)  # forget the longest-idle visitor
        else:
            self._buckets.move_to_end(sid)
        return bucket

    def add_results(self, sid, results, source, rejected=None, total_rows=None):
        """Record a finished analysis. `source` is 'single' or 'bulk'."""
        with self._lock:
            bucket = self._bucket(sid)
            for item in results:
                bucket["history"].append(dict(item))
                stats = bucket["stats"]
                stats["total"] += 1
                stats["rating_sum"] += int(item["rating"])
                if item["sentiment"] in stats["sentiment"]:
                    stats["sentiment"][item["sentiment"]] += 1
            bucket["latest"] = {
                "results": [dict(item) for item in results],
                "rejected": list(rejected or []),
                "source": source,
                "total_rows": total_rows if total_rows is not None else len(results),
            }

    def history(self, sid):
        """Newest first."""
        with self._lock:
            return [dict(item) for item in reversed(self._bucket(sid)["history"])]

    def latest(self, sid):
        with self._lock:
            latest = self._bucket(sid)["latest"]
            return {
                "results": [dict(item) for item in latest["results"]],
                "rejected": list(latest["rejected"]),
                "source": latest["source"],
                "total_rows": latest["total_rows"],
            }

    def stats(self, sid):
        with self._lock:
            stats = self._bucket(sid)["stats"]
            total = stats["total"]
            return {
                "total": total,
                "sentiment": dict(stats["sentiment"]),
                "average_rating": round(stats["rating_sum"] / total, 2) if total else None,
            }

    def clear(self, sid):
        with self._lock:
            self._buckets.pop(sid, None)
