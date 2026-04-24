from app.database import get_connection

conn = get_connection()
rows = conn.execute(
    "SELECT id, original_name, file_path, sha256_hash, status, ai_risk_score FROM documents WHERE case_id = 1 ORDER BY id"
).fetchall()

for r in rows:
    print(f"Doc #{r['id']}: {r['original_name']}")
    print(f"  Status: {r['status']} | Risk: {r['ai_risk_score']}")
    print(f"  Hash: {r['sha256_hash'][:20]}...")
    print(f"  Stored at: {r['file_path']}")
    print()

conn.close()
