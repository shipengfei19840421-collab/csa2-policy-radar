import json
import os
from datetime import datetime, timezone
import requests
import feedparser

DATA_FILE = "data/radar_data.json"
DELTA_FILE = "data/raw_delta.json"

def fetch_ep_opendata():
    """拉取欧洲议会官方 Open Data API (2026/0011(COD))"""
    url = "https://data.europarl.europa.eu/api/v2/procedures/2026-0011?format=application%2Fld%2Bjson"
    try:
        resp = requests.get(url, timeout=20, headers={"User-Agent": "CSA2-Policy-Radar/1.0"})
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        return {"error": str(e)}

def fetch_rss_sources():
    """抓取欧委会、理事会、重点三国(匈/斯/克)及主流媒体智库 RSS"""
    feeds = {
        # 欧盟官方与立法动态
        "eu_csa2_core": "https://news.google.com/rss/search?q=(%22Cybersecurity+Act%22+OR+%22CSA2%22)+(%22Council%22+OR+%22Parliament%22+OR+%22Commission%22+OR+%22ENISA%22)+when:7d&hl=en-US&gl=US&ceid=US:en",
        "eu_title4_supply_chain": "https://news.google.com/rss/search?q=(%22Title+IV%22+OR+%22high-risk+supplier%22+OR+%22ICT+supply+chain%22)+EU+telecom+when:7d&hl=en-US&gl=US&ceid=US:en",
        # 重点成员国政府与议会动态 (匈牙利 HU / 斯洛文尼亚 SI / 克罗地亚 HR)
        "gov_hu": "https://news.google.com/rss/search?q=(Hungary+OR+kormany.hu)+(%22Cybersecurity+Act%22+OR+%22CSA2%22+OR+kiberbiztons%C3%A1g+EU)+when:14d&hl=en-US&gl=US&ceid=US:en",
        "gov_si": "https://news.google.com/rss/search?q=(Slovenia+OR+gov.si+OR+dz-rs.si)+(%22Cybersecurity+Act%22+OR+%22CSA2%22+OR+%22kibernetska+varnost%22)+when:14d&hl=en-US&gl=US&ceid=US:en",
        "gov_hr": "https://news.google.com/rss/search?q=(Croatia+OR+vlada.gov.hr)+(%22Cybersecurity+Act%22+OR+%22CSA2%22+OR+%22kiberneti%C4%8Dka+sigurnost%22)+when:14d&hl=en-US&gl=US&ceid=US:en",
        # 欧盟政策媒体与智库
        "media_euractiv": "https://www.euractiv.com/sections/cybersecurity/feed/",
        "media_politico": "https://www.politico.eu/tag/cybersecurity/feed/",
        "thinktank_ceps_bruegel": "https://news.google.com/rss/search?q=(site:ceps.eu+OR+site:bruegel.org+OR+site:ecfr.eu)+(%22Cybersecurity+Act%22+OR+%22supply+chain%22+telecom)+when:30d&hl=en-US&gl=US&ceid=US:en"
    }

    items = []
    seen_links = set()
    for source_name, url in feeds.items():
        try:
            feed = feedparser.parse(url)
            for entry in feed.entries[:15]:
                link = entry.get("link", "").strip()
                if not link or link in seen_links:
                    continue
                seen_links.add(link)
                items.append({
                    "source": source_name,
                    "title": entry.get("title", "").strip(),
                    "link": link,
                    "published": entry.get("published", ""),
                    "summary": entry.get("summary", "")[:500]
                })
        except Exception as e:
            print(f"[WARN] 抓取 {source_name} 失败: {e}")
    return items

def load_existing_urls():
    if not os.path.exists(DATA_FILE):
        return set()
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return {e.get("url") for e in data.get("events", []) if e.get("url")}
    except Exception:
        return set()

def main():
    os.makedirs("data", exist_ok=True)
    existing_urls = load_existing_urls()
    raw_rss = fetch_rss_sources()
    new_items = [i for i in raw_rss if i["link"] not in existing_urls]

    delta = {
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "new_rss_count": len(new_items),
        "new_rss_items": new_items[:40],
        "ep_snapshot": fetch_ep_opendata()
    }

    with open(DELTA_FILE, "w", encoding="utf-8") as f:
        json.dump(delta, f, ensure_ascii=False, indent=2)

    print(f"采集完成：共发现 {len(new_items)} 条增量线索，已写入 {DELTA_FILE}")

if __name__ == "__main__":
    main()
