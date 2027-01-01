"""Version links and append-only, per-suggestion field reviews for local workspaces."""
import json
import uuid

from reference_identity import study_pairs

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS study_links (
        preprint_id TEXT PRIMARY KEY REFERENCES records(record_id),
        publication_id TEXT NOT NULL UNIQUE REFERENCES records(record_id),
        state TEXT NOT NULL CHECK(state IN ('suggested','confirmed','dismissed')),
        revision TEXT NOT NULL, updated_at TEXT NOT NULL,
        CHECK (preprint_id <> publication_id)
    )""",
    """CREATE TABLE IF NOT EXISTS field_reviews (
        revision TEXT PRIMARY KEY,
        decision_id TEXT NOT NULL REFERENCES decisions(decision_id) ON DELETE CASCADE,
        field_name TEXT NOT NULL,
        state TEXT NOT NULL CHECK(state IN ('pending','approved','corrected','rejected')),
        value TEXT NOT NULL, evidence_json TEXT NOT NULL, note TEXT NOT NULL,
        reviewer_id TEXT REFERENCES reviewers(reviewer_id),
        created_at TEXT NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS idx_field_reviews ON field_reviews(decision_id,field_name)",
]


def suggest_links(conn, now):
    active = [dict(r) for r in conn.execute("""SELECT record_id,title,authors,year,journal,doi
        FROM records WHERE is_active_for_screening=1""")]
    pairs = set(study_pairs(active))
    for row in conn.execute("SELECT preprint_id,publication_id FROM study_links WHERE state='suggested'").fetchall():
        if tuple(row) not in pairs:
            conn.execute("DELETE FROM study_links WHERE preprint_id=?", (row[0],))
    for pre, pub in sorted(pairs):
        conn.execute("INSERT OR IGNORE INTO study_links VALUES (?,?,?,?,?)",
                     (pre, pub, "suggested", uuid.uuid4().hex, now))


def links(root):
    import workspace_store as store
    with store.workspace_connection(root) as conn:
        return [dict(row) for row in conn.execute("""
            SELECT s.*, a.title AS preprint, a.doi AS preprint_doi, a.year AS preprint_year,
                   b.title AS publication, b.doi AS publication_doi, b.year AS publication_year,
                   b.journal, a.authors AS preprint_authors, b.authors AS publication_authors
            FROM study_links s JOIN records a ON a.record_id=s.preprint_id
            JOIN records b ON b.record_id=s.publication_id
            WHERE a.is_active_for_screening=1 AND b.is_active_for_screening=1
            ORDER BY a.title, s.preprint_id""")]


def decide_link(root, revision, state):
    import workspace_store as store
    if state not in ("confirmed", "dismissed"):
        raise store.WorkspaceError("Choose confirm or dismiss.")
    with store.workspace_connection(root) as conn:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("""SELECT * FROM study_links WHERE revision=?
            AND preprint_id IN (SELECT record_id FROM records WHERE is_active_for_screening=1)
            AND publication_id IN (SELECT record_id FROM records WHERE is_active_for_screening=1)""",
                           (revision,)).fetchone()
        if not row:
            raise store.ReviewConflict("This link changed. Refresh and check the latest version.")
        conn.execute("UPDATE study_links SET state=?,revision=?,updated_at=? WHERE revision=?",
                     (state, uuid.uuid4().hex, store.utc_now(), revision))
        store._insert_audit_event(conn, event_type="study_link_reviewed", entity_type="record",
                                  entity_id=row["preprint_id"], summary="Study link " + state,
                                  actor_type=store.ACTOR_HUMAN, actor_id=store.DEFAULT_REVIEWER_ID,
                                  metadata={"publication_id": row["publication_id"], "state": state})


def insert_field(conn, decision_id, name, value, evidence, note="", state="pending", reviewer=None):
    import workspace_store as store
    revision = uuid.uuid4().hex
    conn.execute("""INSERT INTO field_reviews
        (revision,decision_id,field_name,state,value,evidence_json,note,reviewer_id,created_at)
        VALUES(?,?,?,?,?,?,?,?,?)""",
                 (revision, decision_id, name, state, value, store.json_dumps(evidence),
                  note, reviewer, store.utc_now()))
    return revision


def field_value(result, name):
    values = result.get("fields") or {}
    value = values.get(name, "") if result.get("status") != "failed" else ""
    evidence = {k: values.get(name+"_"+k, "") for k in ("quote","offset","page","section","context","passage_id")}
    if name in result.get("definitions", {}):
        evidence["field_definition"] = result["definitions"][name]
    return value, evidence, "" if value else result.get("error") or "No verified value"


def record_fields(conn, decision_id, result, names):
    for name in names:
        insert_field(conn, decision_id, name, *field_value(result, name))


_CURRENT_FIELDS = """
    SELECT f.*, r.title, r.record_id, p.pdf_id, p.display_name, d.model, d.automation_run_id,
           ri.status AS screening_status, d.review_item_id
    FROM field_reviews f JOIN decisions d ON d.decision_id=f.decision_id
    JOIN review_items ri ON ri.item_id=d.review_item_id
    JOIN records r ON ri.record_id=r.record_id
    JOIN pdfs p ON p.pdf_id=ri.pdf_id
    WHERE r.is_active_for_screening=1 AND d.actor_type='ai'
      AND d.decision_id=(SELECT decision_id FROM decisions x
          WHERE x.review_item_id=ri.item_id AND x.actor_type='ai'
          ORDER BY x.created_at DESC, x.rowid DESC LIMIT 1)
      AND f.rowid=(SELECT MAX(rowid) FROM field_reviews y
          WHERE y.decision_id=f.decision_id AND y.field_name=f.field_name)
"""


def _public(row):
    data = dict(row)
    data.update(json.loads(data.pop("evidence_json")))
    data["approved_value"] = data["value"] if data["state"] in ("corrected", "approved") else ""
    return data


def fields(root, *, offset=0, limit=None):
    import workspace_store as store
    with store.workspace_connection(root) as conn:
        sql = _CURRENT_FIELDS + " ORDER BY r.title, r.record_id, p.pdf_id, f.field_name"
        if limit is None:
            return [_public(row) for row in conn.execute(sql)]
        rows = conn.execute(sql + " LIMIT ? OFFSET ?", (limit+1, offset)).fetchall()
        return {"items": [_public(row) for row in rows[:limit]], "more": len(rows) > limit}


def current(conn, revision):
    import workspace_store as store
    row = conn.execute(_CURRENT_FIELDS + " AND f.revision=?", (revision,)).fetchone()
    if not row:
        raise store.ReviewConflict("The field or paper has changed. Reload the current review.")
    return _public(row)


def history(root, revision):
    import workspace_store as store
    with store.workspace_connection(root) as conn:
        item = current(conn, revision)
        return [_public(x) for x in conn.execute("""SELECT * FROM field_reviews
                WHERE field_name=? AND decision_id=? ORDER BY rowid DESC""",
                (item["field_name"], item["decision_id"]))]


def review_field(root, revision, action, *, value="", note="", retry=None):
    import workspace_store as store
    if action not in ("approve", "correct", "reject", "retry"):
        raise store.WorkspaceError("Unknown field review action.")
    if not all(isinstance(v, str) and len(v) <= 12000 for v in (value, note)):
        raise store.WorkspaceError("Use text up to 12,000 characters.")
    with store.workspace_connection(root) as conn:
        conn.execute("BEGIN IMMEDIATE")
        item = current(conn, revision)
        reviewer = store.DEFAULT_REVIEWER_ID
        value = value.strip() if action == "correct" else item["value"]
        evidence = {key: item.get(key, "") for key in ("quote","offset","page","section","context","passage_id")}
        if item.get("field_definition"):
            evidence["field_definition"] = item["field_definition"]
        if action == "correct":
            if not note.strip():
                raise store.WorkspaceError("Give a page or source note for the correction.")
            evidence = {}  # An AI citation must not be attributed to the corrected value.
        if action in ("approve", "correct") and not value:
            raise store.WorkspaceError("A blank field cannot be approved.")
        if action == "retry":
            if not retry or item["state"] in ("approved","corrected"):
                raise store.WorkspaceError("Retry requires an unresolved field.")
            value, evidence, note = field_value(retry, item["field_name"])
            evidence["retry_model"] = retry["model"]
            reviewer = None
        elif action == "approve" and item["state"] != "pending":
            raise store.WorkspaceError("Only pending values can be approved.")
        state = {"approve":"approved", "reject":"rejected", "correct":"corrected", "retry":"pending"}[action]
        new_id = insert_field(conn, item["decision_id"], item["field_name"], value,
                              evidence, note.strip(), state, reviewer)
        store._insert_audit_event(conn, event_type="field_review_" + action, entity_type="field_review",
                                  entity_id=new_id, summary="Field review " + action,
                                  metadata={"previous_revision": revision, "decision_id": item["decision_id"]},
                                  actor_type=store.ACTOR_HUMAN, actor_id=store.DEFAULT_REVIEWER_ID)
        return current(conn, new_id)
