import json,re,requests
from bs4 import BeautifulSoup
from datetime import datetime,timezone
BASE="https://www.iihf.com/tournaments/2027/iihf-world-junior-championship-2027"
def page(path):
 r=requests.get(BASE+path,headers={"User-Agent":"Mozilla/5.0"},timeout=30);r.raise_for_status()
 return BeautifulSoup(r.text,"html.parser")
s=page("/standings")
tables=s.find_all("table")
groups={"groupA":[],"groupB":[]}
for idx,letter in enumerate(("A","B")):
 if idx>=len(tables): continue
 rows=tables[idx].find_all("tr")
 for row in rows[1:]:
  cells=[c.get_text(" ",strip=True) for c in row.find_all(["td","th"])]
  if len(cells)>=10:
   groups["group"+letter].append(dict(zip(["pos","team","gp","pts","w","otw","otl","l","gfga","gd"],cells[:10])))
groups["updatedAt"]=datetime.now(timezone.utc).isoformat()
g=page("/games")
results={}
pat=re.compile(r"\b([A-Z]{3})\s+(\d+)\s+Final(?:\s+(OT))?\s+(\d+)\s+([A-Z]{3})\b")
for node in g.find_all(["a","li","div"]):
 txt=" ".join(node.get_text(" ",strip=True).split())
 m=pat.search(txt)
 if m:
  home,hs,ot,as_,away=m.groups()
  results[home+"-"+away]={"home":home,"away":away,"homeScore":int(hs),"awayScore":int(as_),"overtime":bool(ot),"status":"FINAL"}
medal={}
for node in g.find_all("a"):
 txt=" ".join(node.get_text(" ",strip=True).split())
 codes=re.findall(r"\\b(?:CAN|CZE|SUI|NOR|LAT|USA|FIN|SWE|SVK|GER)\\b",txt)
 if "Gold Medal Game" in txt and len(codes)>=2: medal["gold"]=codes[-2:]
 if "Bronze Medal Game" in txt and len(codes)>=2: medal["bronze"]=codes[-2:]
payload={"updatedAt":datetime.now(timezone.utc).isoformat(),"results":results,"medalGames":medal}
import os
os.makedirs("out/data",exist_ok=True)
with open("out/data/standings.json","w") as f: json.dump(groups,f,ensure_ascii=False,indent=2)
with open("out/data/results.json","w") as f: json.dump(payload,f,ensure_ascii=False,indent=2)
if not groups["groupA"] or not groups["groupB"]: raise SystemExit("IIHF standings tables not detected; refusing to publish empty data")
print("Parsed",len(groups["groupA"]),len(groups["groupB"]),"teams and",len(results),"final results")
