"""SQLite persistence with an audit trail. Product templates are stored as JSON documents
(stages, spec versions, BPCR versions live inside), the test library and vendors as rows.
Nothing is hard-deleted: records are marked inactive."""
import json
import sqlite3
import getpass
import datetime as _dt

SCHEMA = """
CREATE TABLE IF NOT EXISTS tests   (name TEXT PRIMARY KEY, body TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS vendors (name TEXT PRIMARY KEY, body TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS products(code TEXT PRIMARY KEY, body TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, user TEXT, action TEXT,
                                  entity TEXT, key TEXT, old TEXT, new TEXT, reason TEXT);
"""


def _now():
    return _dt.datetime.now().replace(microsecond=0).isoformat(sep=" ")


class Store(object):
    def __init__(self, path=":memory:", user=None):
        self.path = path
        self.user = user or getpass.getuser()
        self.db = sqlite3.connect(path)
        self.db.executescript(SCHEMA)
        self.db.commit()

    # -- generic -------------------------------------------------------------
    def _audit(self, action, entity, key, old, new, reason=""):
        self.db.execute("INSERT INTO audit(ts,user,action,entity,key,old,new,reason) VALUES (?,?,?,?,?,?,?,?)",
                        (_now(), self.user, action, entity, key,
                         None if old is None else json.dumps(old, sort_keys=True),
                         None if new is None else json.dumps(new, sort_keys=True), reason))

    def _put(self, table, entity, key, body, reason=""):
        row = self.db.execute("SELECT body FROM %s WHERE %s=?" % (table, "code" if table == "products" else "name"), (key,)).fetchone()
        old = json.loads(row[0]) if row else None
        if old == body:
            return
        col = "code" if table == "products" else "name"
        self.db.execute("INSERT OR REPLACE INTO %s(%s,body,active) VALUES (?,?,1)" % (table, col), (key, json.dumps(body, sort_keys=True)))
        self._audit("update" if old else "create", entity, key, old, body, reason)
        self.db.commit()

    def _get(self, table, key):
        col = "code" if table == "products" else "name"
        row = self.db.execute("SELECT body FROM %s WHERE %s=? AND active=1" % (table, col), (key,)).fetchone()
        return json.loads(row[0]) if row else None

    def _list(self, table):
        return [json.loads(r[0]) for r in self.db.execute("SELECT body FROM %s WHERE active=1 ORDER BY 1" % table)]

    def _retire(self, table, entity, key, reason=""):
        col = "code" if table == "products" else "name"
        self.db.execute("UPDATE %s SET active=0 WHERE %s=?" % (table, col), (key,))
        self._audit("retire", entity, key, None, None, reason)
        self.db.commit()

    # -- test library ----------------------------------------------------------
    def save_test(self, t, reason=""):
        self._put("tests", "test", t["name"], t, reason)

    def get_test(self, name):
        return self._get("tests", name)

    def list_tests(self):
        return self._list("tests")

    def retire_test(self, name, reason=""):
        self._retire("tests", "test", name, reason)

    # -- vendors -----------------------------------------------------------------
    def save_vendor(self, v, reason=""):
        self._put("vendors", "vendor", v["name"], v, reason)

    def list_vendors(self):
        return self._list("vendors")

    # -- products ------------------------------------------------------------------
    def save_product(self, p, reason=""):
        self._put("products", "product", p["code"], p, reason)

    def get_product(self, code):
        return self._get("products", code)

    def list_products(self):
        return self._list("products")

    def retire_product(self, code, reason=""):
        self._retire("products", "product", code, reason)

    # -- settings ----------------------------------------------------------------------
    def get_setting(self, key, default=None):
        row = self.db.execute("SELECT body FROM settings WHERE key=?", (key,)).fetchone()
        return json.loads(row[0]) if row else default

    def set_setting(self, key, value):
        old = self.get_setting(key)
        self.db.execute("INSERT OR REPLACE INTO settings(key,body) VALUES (?,?)", (key, json.dumps(value, sort_keys=True)))
        self._audit("update", "setting", key, old, value)
        self.db.commit()

    def audit_log(self, entity=None, key=None):
        q, a = "SELECT ts,user,action,entity,key,reason FROM audit", []
        if entity:
            q += " WHERE entity=?"; a.append(entity)
            if key:
                q += " AND key=?"; a.append(key)
        return self.db.execute(q + " ORDER BY id", a).fetchall()

    def close(self):
        self.db.commit(); self.db.close()
