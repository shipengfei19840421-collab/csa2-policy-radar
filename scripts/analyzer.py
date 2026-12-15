import json
import os
from datetime import datetime, timezone
from google import genai

DELTA_FILE = "data/raw_delta.json"
ADVISORY_FILE = "data/daily_advisory.json"

PROMPT_TEMPLATE = """
你是欧盟网络安全与电信政策首席分析师，正在维护《CSA2 政策雷达》。
请阅读以下最新抓取的原始增量数据，严格按要求筛选、结构化，并给出面向管理层的每日研判与行动建议。

【重点关注范围】
1. 立法进程：CSA2 (2026/0011(COD)) 在欧委会、欧盟理事会(网安工作组 HWPCI / Coreper I / TTE 电信部长会)、欧洲议会(ITRE / IMCO)的最新进展、妥协文本(WK/ST/CM)、修正案与投票。
2. 核心条款：第四编(Title IV) ICT 供应链安全、高风险供应商认定机制(第100/104条)、关键资产范围(RAN/固网/卫星网，第110条及附件II)、退出期限(如36个月)与远程运维限制。
3. 重点欧盟成员国：**仅重点跟踪匈牙利(HU)、斯洛文尼亚(SI)、克罗地亚(HR)** 的政府立场、议会意见及代表团动向。

【输出要求】
严格输出合法的 JSON 对象，包含以下字段：
{
  "new_events": [
    {
      "id": "auto-YYYYMMDD-序号",
      "date": "YYYY-MM-DD",
      "zh": "中文简明标题",
      "en": "English concise title",
      "summaryZh": "中文核心摘要（客观严谨，区分已确认事实与待核实信息）",
      "summaryEn": "English summary",
      "track": "commission | council | parliament | national | other",
      "kind": "document | meeting | milestone",
      "level": "outcome | document | agenda | metadata",
      "ref": "文号或信源简称（如 WK 18205/26 或 Euractiv）",
      "url": "原始链接",
      "gapZh": "待核实或待补证缺口",
      "scope": "dossier",
      "bodyCode": "hwpc | coreper | tte | itre | imco | other"
    }
  ],
  "country_updates": [
    {
      "code": "HU | SI | HR",
      "noteZh": "如有该国实质性新动态，简述要点；无则不输出该国"
    }
  ],
  "advisory": {
    "risk_level": "红 | 黄 | 绿",
    "core_assessment": "150字以内的今日核心研判，直击立法节奏与关键分歧变化",
    "actions": {
      "legal": "法务与合规条线：1句具体可执行建议",
      "gr": "政府关系条线（聚焦匈/斯/克三国）：1句具体可执行建议",
      "supply_chain": "供应链与采购条线：1句具体可执行建议"
    }
  }
}

如果原始数据中没有与 CSA2 直接相关的实质性新增线索，new_events 返回空数组 []，并在 advisory 中给出“常规跟踪”状态说明。

原始增量数据如下：
{raw_delta}
"""

def main():
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("未检测到环境变量 GEMINI_API_KEY，请在 GitHub Secrets 中配置。")

    with open(DELTA_FILE, "r", encoding="utf-8") as f:
        raw_delta = f.read()

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model="gemini-3.1-flash-lite",
        contents=PROMPT_TEMPLATE.replace("{raw_delta}", raw_delta[:80000]),
        config={"response_mime_type": "application/json"}
    )

    result = json.loads(response.text)
    result["generated_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    with open(ADVISORY_FILE, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"AI 研判完成：提取 {len(result.get('new_events', []))} 条有效新事件。")

if __name__ == "__main__":
    main()
