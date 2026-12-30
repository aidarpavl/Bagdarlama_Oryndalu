"""raw КТЖ дампын hw_time.csv-ке айналдыру. usage: parse_hw.py raw.txt out.csv"""
import sys, csv
ALIAS = {"Информатика және жасанды интеллект": "Информатика және ЖИ"}
rows = []
for line in open(sys.argv[1], encoding="utf-8"):
    line = line.strip()
    if not line or "#" not in line:
        continue
    key, val = line.split("#", 1)
    cls, subj = key.split("|", 1)
    cls = cls.replace(" ", "")
    subj = ALIAS.get(subj.strip(), subj.strip())
    parts = val.split("|")
    if len(parts) < 2 or not parts[1]:
        continue
    for item in parts[1].split(";"):
        name, nums = item.rsplit(":", 1)
        n, hw, nt = map(int, nums.split("/"))
        rows.append([cls, subj, name.strip(), n, hw, nt])
w = csv.writer(open(sys.argv[2], "w", encoding="utf-8", newline=""))
w.writerow(["class", "subject", "teacher", "lessons", "homework", "homework_no_time"])
w.writerows(rows)
print(len(rows), "rows")
