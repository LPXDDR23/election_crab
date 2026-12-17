import duckdb,os
db=r"d:\Codes\BOTSandbox\data\raw\mirrors\terryds_pemilu2024-kpu_20240311.duckdb"
out=r"d:\Codes\BOTSandbox\data\processed"
c=duckdb.connect(db,read_only=True)
p=out.replace("\\","/")
c.execute(f"copy (select * from suara_detailed_view order by id) to '{p}/sirekap_pilpres_tps_20240311.csv' (header, delimiter ',')")
c.execute(f"copy (select * from suara_detailed_view order by id) to '{p}/sirekap_pilpres_tps_20240311.parquet' (format parquet)")
print(c.execute("select count(*), sum(jumlah_suara_pasangan01_anies_imin), sum(jumlah_suara_pasangan02_prabowo_gibran), sum(jumlah_suara_pasangan03_ganjar_mahfud), count(*) filter (where jumlah_suara_pasangan02_prabowo_gibran is null) from suara_data").fetchall())
