#!/usr/bin/env python3
"""Fetch official IIHF World Juniors results and standings."""
import json, os, re, sys
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from html.parser import HTMLParser

BASE = "https://www.iihf.com/tournaments/2027/iihf-world-junior-championship-2027"
HYDRA = "https://stats.iihf.com/Hydra/781/index.html"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; WorldJuniorsFanSite/1.0)"}
CODES = {"CAN","CZE","FIN","GER","LAT","NOR","SUI","SVK","SWE","USA"}

def fetch(url):
    req = Request(url, headers=HEADERS)
    with urlopen(req, timeout=25) as r:
        return r.read().decode("utf-8", "replace")

class Tables(HTMLParser):
    def __init__(self):
        super().__init__(); self.tables=[]; self.table=None; self.row=None; self.cell=None
    def handle_starttag(self, tag, attrs):
        if tag=="table": self.table=[]
        elif tag=="tr" and self.table is not None: self.row=[]
        elif tag in ("td","th") and self.row is not None: self.cell=[]
    def handle_data(self, data):
        if self.cell is not None: self.cell.append(data)
    def handle_endtag(self, tag):
        if tag in ("td","th") and self.cell is not None:
            self.row.append(" ".join(" ".join(self.cell).split())); self.cell=None
        elif tag=="tr" and self.row is not None:
            if self.table is not None and self.row: self.table.append(self.row)
            self.row=None
        elif tag=="table" and self.table is not None:
            self.tables.append(self.table); self.table=None

def parse_standings(html):
    p=Tables(); p.feed(html)
    found=[]
    for table in p.tables:
        rows=[[re.sub(r"\\s+"," ",c).strip() for c in row] for row in table]
        header=next((i for i,r in enumerate(rows) if any("TEAM"==x.upper() for x in r) and any("PTS"==x.upper() for x in r)),None)
        if header is None: continue
        hdr=[x.upper() for x in rows[header]]
        def idx(*names):
            return next((hdr.index(n) for n in names if n in hdr),None)
        mapping={"pos":idx("POS"),"team":idx("TEAM"),"gp":idx("GP"),"pts":idx("PTS"),"w":idx("W"),"otw":idx("OTW"),"otl":idx("OTL"),"l":idx("L"),"gfga":idx("GF:GA"),"gd":idx("GD")}
        entries=[]
        for row in rows[header+1:]:
            if mapping["team"] is None or len(row)<=mapping["team"]: continue
            team=row[mapping["team"]]
            if not team or team.upper() in ("TEAM","TOTAL") or len(team)>35: continue
            item={k:(row[v] if v is not None and len(row)>v else "") for k,v in mapping.items()}
            if not item["team"]: continue
            entries.append(item)
        if len(entries)>=3: found.append(entries)
    if len(found)>=2: return found[0],found[1]
    # IIHF page text fallback: parse its rendered table text.
    text=re.sub(r"<[^>]+>"," ",html)
    text=re.sub(r"\\s+"," ",text)
    raise RuntimeError("Could not locate the official IIHF Group A and Group B standings tables.")

def parse_results(html):
    p=Tables(); p.feed(html)
    results={}
    medal={"gold":[],"bronze":[]}
    for table in p.tables:
        for row in table:
            line=" ".join(row).upper()
            codes=re.findall(r"\\b[A-Z]{3}\\b",line)
            phase=next((x for x in ("BMG","GMG","PRE","QF","SF","REL") if re.search(r"\\b"+x+r"\\b",line)),None)
            if not phase: continue
            # Official Hydra table row includes team abbreviations, score, and status.
            pair=[c for c in codes if c in CODES]
            if phase in ("BMG","GMG") and len(pair)>=2:
                medal["bronze" if phase=="BMG" else "gold"]=[pair[0],pair[1]]
            m=re.search(r"(\\d+)\\s*[-–]\\s*(\\d+)",line)
            if len(pair)>=2 and m and re.search(r"COMPLETED|FINAL",line):
                overtime=bool(re.search(r"\\bOT\\b|OVERTIME|SHOOTOUT",line))
                results[pair[0]+"-"+pair[1]]={"homeScore":int(m.group(1)),"awayScore":int(m.group(2)),"overtime":overtime,"status":"FINAL"}
    return results, medal

def main():
    standings_html=fetch(BASE+"/standings")
    games_html=fetch(HYDRA)
    group_a,group_b=parse_standings(standings_html)
    results,medal=parse_results(games_html)
    payload={"updatedAt":datetime.now(timezone.utc).isoformat(),"source":BASE+"/standings","groupA":group_a,"groupB":group_b}
    scores={"updatedAt":payload["updatedAt"],"source":HYDRA,"results":results,"medalGames":medal}
    out=sys.argv[1] if len(sys.argv)>1 else "sync-output"
    os.makedirs(out,exist_ok=True)
    with open(os.path.join(out,"standings.json"),"w",encoding="utf-8") as f: json.dump(payload,f,ensure_ascii=False,indent=2)
    with open(os.path.join(out,"results.json"),"w",encoding="utf-8") as f: json.dump(scores,f,ensure_ascii=False,indent=2)
    print("Fetched",len(results),"completed games; standings:",len(group_a),"Group A and",len(group_b),"Group B teams.")

if __name__=="__main__": main()
