# CSA2 政策雷达 · 在线自动版

基于 GitHub Actions + Python + Gemini API + GitHub Pages 搭建的零运维在线政策雷达。
每日自动抓取欧盟机构（欧委会、理事会、欧洲议会）、重点三国（匈牙利 HU、斯洛文尼亚 SI、克罗地亚 HR）及主流媒体智库的最新动态，自动生成结构化增量与网页端“每日政策研判与行动建议”。

## 5 分钟上线步骤

### 1. 本地一键初始化（抽离离线快照数据并生成在线版 `index.html`）
将你本地的 `CSA2_Policy_Radar_Offline_2026-11-29.html` 放到本目录根路径，运行：
```bash
python scripts/init_from_offline.py
```
运行后会自动生成：
- `index.html`（已移除离线 CSP 限制，顶部嵌入“每日政策研判与行动建议”看板）
- `data/radar_data.json`（完整历史基线数据）
- `data/daily_advisory.json`（初始研判看板数据）

> **注意**：初始化完成后，可将原离线 HTML 文件移出目录，避免重复提交到公有仓库。

### 2. 推送到 GitHub 公有仓库
在 GitHub 新建公有仓（如 `csa2-policy-radar`），将本目录全部文件推送至 `main` 分支。

### 3. 配置 API Key 与写入权限
1. 进入仓库 **Settings → Secrets and variables → Actions → New repository secret**：
   - Name: `GEMINI_API_KEY`
   - Secret: 填入你的 Gemini API Key
2. 进入 **Settings → Actions → General → Workflow permissions**：
   - 勾选 **Read and write permissions**，点击 Save。

### 4. 开启 GitHub Pages
进入 **Settings → Pages**：
- Source 选择 **Deploy from a branch**
- Branch 选择 `main`，目录选择 `/ (root)`，点击 Save。

### 5. 首次手动触发验证
进入仓库 **Actions** 标签页 → 选择 **CSA2 Radar Auto-Update** → 点击 **Run workflow**。
运行完成后，访问 `https://<你的用户名>.github.io/<仓库名>/` 即可查看在线雷达与顶部每日研判看板。
 
