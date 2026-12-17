import duckdb
c=duckdb.connect(r"d:\Codes\BOTSandbox\data\raw\mirrors\terryds_pemilu2024-kpu_20240311.duckdb",read_only=True)
for (t,) in c.execute("select table_name from information_schema.tables").fetchall():
    n=c.execute(f'select count(*) from "{t}"').fetchone()[0]
    print("==",t,n)
    print(c.execute(f'describe "{t}"').fetchall())
    for r in c.execute(f'select * from "{t}" limit 2').fetchall(): print("  ",r)
