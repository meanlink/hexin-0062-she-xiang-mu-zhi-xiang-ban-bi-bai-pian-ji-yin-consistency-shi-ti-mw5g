from random import Random


def seed(conn):
    marker = conn.execute("INSERT INTO wood_plates(serial,hand,lug_mm) VALUES ('OLD-L','left',12) "
                          "ON CONFLICT DO NOTHING RETURNING id").fetchone()
    if not marker:
        return
    with conn.cursor() as cursor:
        cursor.executemany("INSERT INTO wood_plates(serial,hand,lug_mm) VALUES (%s,%s,%s)",
                           [("OLD-R","right",12),("CAND-L","left",12),("CAND-R","right",12),("ODD-R","right",13)])
    original = conn.execute("SELECT id FROM wood_plates WHERE serial='OLD-R'").fetchone()["id"]
    conn.execute("INSERT INTO clapper_sets(code,left_plate,right_plate,lug_mm,bass_limit) VALUES ('WOOD-CLASS-12',%s,%s,12,.08)",
                 (marker["id"],original))
    examples = {
        "clear": [.05,.4,.98,.73,.47,.28,.17,.11,.07,.04,.03,.02],
        "rattle":[.10,.61,.91,.74,.26,.7,.24,.58,.17,.39,.13,.23],
        "damped":[.01,.15,.37,.21,.12,.07,.04,.02,.01,.01,.01,.01],
    }
    rng = Random(62)
    with conn.cursor() as cursor:
        cursor.executemany("INSERT INTO training_strikes(code,bass_ratio,envelope,label) VALUES (%s,%s,%s,%s)",
                           [(f"REF-{group}-{i}", rng.uniform(.20,.65),
                             [min(1.0,max(0.0,k+rng.uniform(-.025,.025))) for k in vec],group)
                            for group,vec in examples.items() for i in range(24)])
