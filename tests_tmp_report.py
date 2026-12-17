import json
d = json.load(open(r"C:\UVIE\uvie\benchmarks\report.json"))
for r in d["results"]:
    print(r["case_id"], r["passed"], r.get("error"), r.get("metrics"))
