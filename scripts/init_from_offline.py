import glob
import json
import os
import re
import sys

ADVISORY_UI = """
<style>
  .ai-advisory-wrap { max-width: 1590px; margin: 18px auto 0; padding: 0 clamp(18px,3.3vw,55px); }
  .ai-advisory { background: #fff; border: 1px solid #d7e2da; border-top: 4px solid #086356; border-radius: 12px; padding: 18px 22px; color: #182b2a; box-shadow: 0 2px 10px #12463e0a; }
  .ai-adv-head { display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px; border-bottom: 1px solid #e8ece6; padding-bottom: 12px; margin-bottom: 14px; }
  .ai-adv-head h2 { margin: 0; font-size: 19px; color: #12463e; }
  .ai-risk { padding: 3px 10px; border-radius: 99px; font-size: 12px; font-weight: 700; }
  .ai-risk.red { background: #fbe9e7; color: #b71c1c; }
  .ai-risk.yellow { background: #f9f0db; color: #795817; }
  .ai-risk.green { background: #e2f0e8; color: #125a46; }
  .ai-adv-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; margin-top: 14px; }
  .ai-adv-card { background: #f5f8f4; border: 1px solid #dce5df; border-radius: 8px; padding: 12px 14px; font-size: 14px; line-height: 1.55; }
  .ai-adv-card strong { display: block; color: #086356; margin-bottom: 4px; font-size: 13px; }
  @media (max-width: 860px) { .ai-adv-grid { grid-template-columns: 1fr; } }
</style>
<div class="ai-advisory-wrap">
  <section id="ai-advisory-box" class="ai-advisory" hidden></section>
</div>
"""

ADVISORY_LOADER_JS = """
  const [__radarRes, __advRes] = await Promise.all([
    fetch('./data/radar_data.json?t=' + Date.now()),
    fetch('./data/daily_advisory.json?t=' + Date.now()).catch(() => null)
  ]);
  var ee = await __radarRes.json();
  if (__advRes && __advRes.ok) {
    try {
      const __d = await __advRes.json();
      const __a = __d.advisory || {};
      const __rc = __a.risk_level === '红' ? 'red' : __a.risk_level === '黄' ? 'yellow' : 'green';
      const __box = document.getElementById('ai-advisory-box');
      if (__box) {
        __box.innerHTML = `
          <div class="ai-adv-head">
            <div>
              <h2>每日政策研判与行动建议</h2>
              <small style="color:#627470">更新日期：${__d.updated_at || ee.asOf} · 本次新增线索：${__d.added_events_count ?? 0} 条</small>
            </div>
            <span class="ai-risk ${__rc}">风险等级：${__a.risk_level || '常规跟踪'}</span>
          </div>
          <p style="margin:0;font-size:15px;line-height:1.6">${__a.core_assessment || '系统已就绪，等待首次自动采集与研判。'}</p>
          <div class="ai-adv-grid">
            <div class="ai-adv-card"><strong>法务与合规</strong>${__a.actions?.legal || '维持现有监控基线。'}</div>
            <div class="ai-adv-card"><strong>政府关系 (匈/斯/克)</strong>${__a.actions?.gr || '持续跟踪三国代表团及政府最新表态。'}</div>
            <div class="ai-adv-card"><strong>供应链与采购</strong>${__a.actions?.supply_chain || '关注第四编高风险供应商与退出期条款变化。'}</div>
          </div>
        `;
        __box.hidden = false;
      }
    } catch (e) { console.warn('Advisory render skipped:', e); }
  }
"""


class PureJSParser:
    """纯 Python 解析 JS 对象字面量（无需 Node.js），支持无引号键名、!0/!1、\\xHH 转义等。"""

    def __init__(self, text):
        self.s = text
        self.n = len(text)
        self.i = 0

    def skip_ws(self):
        while self.i < self.n and self.s[self.i] in " \t\r\n":
            self.i += 1

    def parse(self):
        self.skip_ws()
        val = self.parse_value()
        self.skip_ws()
        return val

    def parse_value(self):
        self.skip_ws()
        if self.i >= self.n:
            raise ValueError("意外的文本结束")
        ch = self.s[self.i]
        if ch == "{":
            return self.parse_object()
        if ch == "[":
            return self.parse_array()
        if ch in ('"', "'"):
            return self.parse_string()
        if ch == "!":
            if self.s[self.i : self.i + 2] == "!0":
                self.i += 2
                return True
            if self.s[self.i : self.i + 2] == "!1":
                self.i += 2
                return False
            raise ValueError(f"不支持的一元表达式位置 {self.i}")
        if self.s.startswith("true", self.i):
            self.i += 4
            return True
        if self.s.startswith("false", self.i):
            self.i += 5
            return False
        if self.s.startswith("null", self.i):
            self.i += 4
            return None
        if self.s.startswith("undefined", self.i):
            self.i += 9
            return None
        if self.s.startswith("void 0", self.i):
            self.i += 6
            return None
        if ch in "-+0123456789.":
            return self.parse_number()
        raise ValueError(f"无法解析的值，位置 {self.i}: {self.s[self.i:self.i+30]!r}")

    def parse_string(self):
        quote = self.s[self.i]
        self.i += 1
        out = []
        while self.i < self.n:
            ch = self.s[self.i]
            if ch == quote:
                self.i += 1
                return "".join(out)
            if ch == "\\":
                self.i += 1
                if self.i >= self.n:
                    raise ValueError("字符串转义未闭合")
                esc = self.s[self.i]
                self.i += 1
                if esc == "n":
                    out.append("\n")
                elif esc == "r":
                    out.append("\r")
                elif esc == "t":
                    out.append("\t")
                elif esc == "b":
                    out.append("\b")
                elif esc == "f":
                    out.append("\f")
                elif esc == "x":
                    hex_str = self.s[self.i : self.i + 2]
                    self.i += 2
                    out.append(chr(int(hex_str, 16)))
                elif esc == "u":
                    if self.i < self.n and self.s[self.i] == "{":
                        end = self.s.index("}", self.i)
                        hex_str = self.s[self.i + 1 : end]
                        self.i = end + 1
                        out.append(chr(int(hex_str, 16)))
                    else:
                        hex_str = self.s[self.i : self.i + 4]
                        self.i += 4
                        code = int(hex_str, 16)
                        # 处理 UTF-16 代理对 (surrogate pair)
                        if 0xD800 <= code <= 0xDBFF and self.s[self.i : self.i + 2] == "\\u":
                            low_hex = self.s[self.i + 2 : self.i + 6]
                            low = int(low_hex, 16)
                            if 0xDC00 <= low <= 0xDFFF:
                                self.i += 6
                                code = 0x10000 + ((code - 0xD800) << 10) + (low - 0xDC00)
                        out.append(chr(code))
                elif esc in ("\n", "\r"):
                    pass
                else:
                    out.append(esc)
            else:
                out.append(ch)
                self.i += 1
        raise ValueError("字符串未闭合")

    def parse_number(self):
        m = re.match(r"[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?", self.s[self.i :])
        if not m:
            raise ValueError(f"无效数字，位置 {self.i}")
        num_str = m.group(0)
        self.i += len(num_str)
        if "." in num_str or "e" in num_str or "E" in num_str:
            return float(num_str)
        return int(num_str)

    def parse_identifier(self):
        m = re.match(r"[A-Za-z_$][A-Za-z0-9_$]*", self.s[self.i :])
        if not m:
            raise ValueError(f"无效键名，位置 {self.i}: {self.s[self.i:self.i+20]!r}")
        key = m.group(0)
        self.i += len(key)
        return key

    def parse_array(self):
        self.i += 1  # skip '['
        arr = []
        self.skip_ws()
        if self.i < self.n and self.s[self.i] == "]":
            self.i += 1
            return arr
        while self.i < self.n:
            self.skip_ws()
            if self.s[self.i] == "]":
                self.i += 1
                return arr
            arr.append(self.parse_value())
            self.skip_ws()
            if self.s[self.i] == ",":
                self.i += 1
            elif self.s[self.i] == "]":
                self.i += 1
                return arr
            else:
                raise ValueError(f"数组语法错误，位置 {self.i}: {self.s[self.i:self.i+20]!r}")
        raise ValueError("数组未闭合")

    def parse_object(self):
        self.i += 1  # skip '{'
        obj = {}
        self.skip_ws()
        if self.i < self.n and self.s[self.i] == "}":
            self.i += 1
            return obj
        while self.i < self.n:
            self.skip_ws()
            if self.s[self.i] == "}":
                self.i += 1
                return obj
            ch = self.s[self.i]
            if ch in ('"', "'"):
                key = self.parse_string()
            elif ch in "0123456789":
                key = str(self.parse_number())
            else:
                key = self.parse_identifier()
            self.skip_ws()
            if self.s[self.i] != ":":
                raise ValueError(f"期望 ':'，位置 {self.i}: {self.s[self.i:self.i+20]!r}")
            self.i += 1
            val = self.parse_value()
            obj[key] = val
            self.skip_ws()
            if self.s[self.i] == ",":
                self.i += 1
            elif self.s[self.i] == "}":
                self.i += 1
                return obj
            else:
                raise ValueError(f"对象语法错误，位置 {self.i}: {self.s[self.i:self.i+20]!r}")
        raise ValueError("对象未闭合")


def extract_js_object(text, start_idx):
    depth = 0
    in_str = None
    escaped = False
    for i in range(start_idx, len(text)):
        ch = text[i]
        if in_str:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == in_str:
                in_str = None
        else:
            if ch in ('"', "'"):
                in_str = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return text[start_idx : i + 1], i + 1
    raise ValueError("未能完整匹配 var ee = {...} 的结束花括号")


def main():
    candidates = sorted(glob.glob("CSA2_Policy_Radar_Offline_*.html"))
    if len(sys.argv) > 1:
        src_html = sys.argv[1]
    elif candidates:
        src_html = candidates[-1]
    else:
        print("请将离线 HTML 文件（如 CSA2_Policy_Radar_Offline_2026-11-29.html）放到当前目录后重试。")
        sys.exit(1)

    with open(src_html, "r", encoding="utf-8") as f:
        html = f.read()

    # 1. 移除离线 CSP 限制
    html = re.sub(r'<meta\s+http-equiv="Content-Security-Policy"[^>]*>', "", html, flags=re.IGNORECASE)

    # 2. 提取并解析 var ee = {...}（纯 Python，无需 Node.js）
    marker = "var ee={"
    pos = html.find(marker)
    if pos == -1:
        raise ValueError("未在 HTML 中找到 var ee={ 起始标记")
    obj_start = pos + len("var ee=")
    js_obj_str, obj_end = extract_js_object(html, obj_start)

    data = PureJSParser(js_obj_str).parse()
    os.makedirs("data", exist_ok=True)
    with open("data/radar_data.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    # 3. 替换为异步在线加载
    html = html.replace("<script>(()=>{", "<script>(async()=>{", 1)
    html = html[:pos] + ADVISORY_LOADER_JS + html[obj_end:]

    # 4. 注入顶部 AI 研判看板容器
    html = html.replace('<div id="radar"></div>', ADVISORY_UI + '<div id="radar"></div>', 1)
    html = html.replace("离线快照", "在线自动雷达")

    with open("index.html", "w", encoding="utf-8") as f:
        f.write(html)

    # 5. 生成初始研判占位文件
    if not os.path.exists("data/daily_advisory.json"):
        init_adv = {
            "updated_at": data.get("asOf", "2026-11-29"),
            "added_events_count": 0,
            "advisory": {
                "risk_level": "绿",
                "core_assessment": "在线雷达已初始化完成，基线数据已同步。请在 GitHub Actions 中点击 Run workflow 触发首次全网采集与 AI 研判。",
                "actions": {
                    "legal": "等待首次采集后生成合规研判。",
                    "gr": "重点跟踪匈牙利(HU)、斯洛文尼亚(SI)、克罗地亚(HR)最新动向。",
                    "supply_chain": "等待首次采集后更新第四编条款影响评估。",
                },
            },
        }
        with open("data/daily_advisory.json", "w", encoding="utf-8") as f:
            json.dump(init_adv, f, ensure_ascii=False, indent=2)

    print(f"转换成功！已生成 index.html 与 data/radar_data.json（源自 {src_html}）")


if __name__ == "__main__":
    main()
