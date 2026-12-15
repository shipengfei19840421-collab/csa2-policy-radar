import json
import os
from datetime import datetime, timezone

RADAR_FILE = "data/radar_data.json"
ADVISORY_FILE = "data/daily_advisory.json"

def main():
    if not os.path.exists(RADAR_FILE):
        raise FileNotFoundError(f"未找到 {RADAR_FILE}，请先运行 python scripts/init_from_offline.py 初始化数据。")

    with open(RADAR_FILE, "r", encoding="utf-8") as f:
        radar = json.load(f)
    with open(ADVISORY_FILE, "r", encoding="utf-8") as f:
        daily = json.load(f)

    # 1. 合并去重事件
    existing_urls = {e.get("url") for e in radar.get("events", []) if e.get("url")}
    added_count = 0
    for ev in daily.get("new_events", []):
        url = ev.get("url", "").strip()
        if url and url not in existing_urls:
            ev.setdefault("scope", "dossier")
            ev.setdefault("related", [])
            ev.setdefault("time", "")
            radar.setdefault("events", []).append(ev)
            existing_urls.add(url)
            added_count += 1

    radar["events"].sort(key=lambda x: x.get("date", ""), reverse=True)

    # 2. 更新重点三国 (HU / SI / HR) 动态备注（追加到 summaryZh，不覆盖历史证据）
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    updates_by_code = {u["code"]: u["noteZh"] for u in daily.get("country_updates", []) if u.get("code") and u.get("noteZh")}
    if updates_by_code:
        for c in radar.get("countries", []):
            code = c.get("code")
            if code in updates_by_code:
                note = f" [{today_str}更新] {updates_by_code[code]}"
                if updates_by_code[code] not in c.get("summaryZh", ""):
                    c["summaryZh"] = (c.get("summaryZh", "") + note).strip()
                    c["date"] = today_str

    radar["asOf"] = today_str

    with open(RADAR_FILE, "w", encoding="utf-8") as f:
        json.dump(radar, f, ensure_ascii=False, indent=2)

    daily["updated_at"] = today_str
    daily["added_events_count"] = added_count
    with open(ADVISORY_FILE, "w", encoding="utf-8") as f:
        json.dump(daily, f, ensure_ascii=False, indent=2)

    print(f"合并完成：新增 {added_count} 条事件，当前基线日期 {today_str}。")

if __name__ == "__main__":
    main()
