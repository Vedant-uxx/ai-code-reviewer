import asyncio

from reviewer import review_file

PATCH = """@@ -0,0 +1,7 @@
+import sqlite3
+
+def get_user(user_id):
+    conn = sqlite3.connect("app.db")
+    query = "SELECT * FROM users WHERE id = " + user_id
+    return conn.execute(query).fetchall()
+PASSWORD = "admin123"
"""


async def main():
    found = await review_file("buggy.py", PATCH)
    print("FINDINGS:", len(found))
    for f in found:
        print(f)


asyncio.run(main())