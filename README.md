# GitHub Digital Twin

一个可 7x24 无人值守运行的 GitHub 增长代理：自动发现热点仓库、评分选题、生成可发布开源项目骨架，并自动发布到你的账号。

## 核心能力

- 热点发现：调用 GitHub Search API 抓取近窗口期高热仓库
- 智能选题：LLM 基于趋势数据动态生成高传播潜力项目 idea（规则引擎兜底）
- 智能产出：LLM 动态生成 README/代码/测试文件（模板兜底）
- 自动发布：创建仓库并提交初始化内容（支持 dry-run）
- 影响力动作：自动发现热点 repo 中 `good-first-issue/help-wanted` 并执行贡献评论（可 dry-run）
- 远端状态校验：发布配额与重名检测基于 GitHub 实时仓库状态，不依赖本地状态文件
- 增长指标：周期性采集自有仓库 stars/forks/watchers 快照，形成反馈数据
- 运行闭环：SQLite 状态持久化 + 循环执行 + 日志记录 + 可选告警

## 快速开始

1. 创建虚拟环境并安装：

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
```

2. 配置环境变量：

```bash
cp .env.example .env
```

然后编辑 `.env`，至少设置：

- `GITHUB_TOKEN`：你的 GitHub PAT（必须）
- `OPENAI_API_KEY`：你的 OpenAI/Codex API Key（建议，启用智能决策）
- `OPENAI_BASE_URL`：可选，自定义 OpenAI 兼容网关地址
- `GDT_DRY_RUN=true`（建议先保持 true）

3. 单次运行（验证链路）：

```bash
source .env
python scripts/run_once.py
```

4. 7x24 运行：

```bash
source .env
github-digital-twin
```

## GitHub Actions 无人值守

仓库内已提供 `.github/workflows/digital-twin.yml`，每 30 分钟执行一次 `run_once`。

你需要在仓库 `Settings -> Secrets and variables -> Actions` 配置：

- `GDT_GITHUB_TOKEN`（必须）
- `GDT_GITHUB_EMAIL`（可选）
- `GDT_GITHUB_OWNER`（可选）
- `GDT_SOCIAL_WEBHOOK_URL`（可选）

建议额外配置：

- `OPENAI_API_KEY`（启用 LLM 脑）
- `GDT_CONTRIBUTION_DRY_RUN`（建议先 `true`，稳定后改 `false`）
- `GDT_REMOTE_STATE_REPO`（建议设为专用状态仓库，如 `github-digital-twin-state`）

### 一键上线（自动创建仓库+推送+配置Secrets+触发工作流）

```bash
DEPLOY_GITHUB_TOKEN=your_github_pat \
bash scripts/deploy_online.sh
```

可选环境变量：

- `DEPLOY_OPENAI_API_KEY`（可选；不填则线上自动回退规则模式）
- `DEPLOY_OPENAI_BASE_URL`（可选；配置自定义 OpenAI 兼容网关）
- `DEPLOY_REPO_NAME`（默认 `github-digital-twin-agent`）
- `DEPLOY_REPO_VISIBILITY`（默认 `public`）
- `DEPLOY_DEFAULT_BRANCH`（默认 `main`）
- `DEPLOY_REMOTE_STATE_REPO`（默认 `github-digital-twin-state`）

## Docker 运行

```bash
cp .env.example .env
docker compose up -d --build
docker logs -f github-digital-twin
```

健康检查：

```bash
source .env
python scripts/healthcheck.py
```

## systemd 运行

- 参考 `docs/systemd.service.example`
- 修改路径后放到 `/etc/systemd/system/github-digital-twin.service`
- 启动：

```bash
sudo systemctl daemon-reload
sudo systemctl enable github-digital-twin
sudo systemctl start github-digital-twin
sudo systemctl status github-digital-twin
```

## 环境变量说明

- `GITHUB_TOKEN`：GitHub PAT（repo 权限）
- `OPENAI_API_KEY`：OpenAI API Key（用于 LLM 决策）
- `OPENAI_BASE_URL`：可选，自定义 OpenAI 兼容网关地址
- `GITHUB_EMAIL`：可选，操作者邮箱
- `GITHUB_OWNER`：可选，默认使用 token 对应账号
- `GDT_DRY_RUN`：默认 true；false 时会真实创建仓库
- `GDT_POLL_INTERVAL_SECONDS`：轮询间隔（秒）
- `GDT_SEARCH_WINDOW_HOURS`：热点搜索窗口
- `GDT_PER_PAGE`：每轮抓取数量（<=100）
- `GDT_TOP_K_CANDIDATES`：评分候选数
- `GDT_CREATE_REPOS_PER_CYCLE`：每轮最多发布数
- `GDT_MAX_DAILY_REPOS`：每日最大发布数
- `GDT_MIN_SCORE_TO_PUBLISH`：最低发布分数
- `GDT_REPO_NAME_PREFIX`：仓库名前缀
- `GDT_DEFAULT_LICENSE`：默认许可证模板
- `GDT_DEFAULT_VISIBILITY`：`public` 或 `private`
- `GDT_ALERT_CHANNEL`：`none` 或 `telegram`
- `GDT_TELEGRAM_BOT_TOKEN` / `GDT_TELEGRAM_CHAT_ID`：Telegram 告警配置
- `GDT_SOCIAL_WEBHOOK_URL`：发布后自动分发 webhook（可对接你自己的发帖服务）
- `GDT_OPENAI_MODEL`：模型名，默认 `gpt-5.5`
- `GDT_BRAIN_MODE`：`auto`(LLM失败回退规则) / `llm`(只用LLM) / `rules`(只用规则)
- `GDT_CONTRIBUTION_ENABLED`：是否启用热点仓库贡献动作
- `GDT_CONTRIBUTION_QUERY_LIMIT`：每次 issue 搜索上限
- `GDT_CONTRIBUTION_ACTIONS_PER_CYCLE`：每轮贡献动作上限
- `GDT_CONTRIBUTION_DRY_RUN`：贡献动作 dry-run（建议先 true）
- `GDT_GROWTH_WATCH_LIMIT`：每轮采集增长指标的仓库数
- `GDT_REMOTE_STATE_ENABLED`：是否启用远端状态持久化
- `GDT_REMOTE_STATE_REPO`：用于存储状态文件的仓库名（建议单独 ops 仓库）
- `GDT_REMOTE_STATE_PATH`：远端状态文件路径
- `GDT_RUNTIME_DIR`：运行目录（默认 `runtime`）

无人值守建议参数：

- 初始 7 天：`GDT_DRY_RUN=false`，`GDT_CONTRIBUTION_DRY_RUN=true`（只真实发仓库，不真实评论）
- 稳定后：`GDT_CONTRIBUTION_DRY_RUN=false`
- 持续保持 `GDT_CREATE_REPOS_PER_CYCLE=1` 和 `GDT_MAX_DAILY_REPOS=1`，先控频再放量

## 安全建议

- 不要把 Token 明文提交到仓库
- 建议使用最小权限 PAT，仅保留必要 repo 权限
- 如果 Token 已暴露，请立即在 GitHub 后台撤销并重建
- 建议每 30 天轮换一次 PAT

## 重要提醒

你在聊天里发过的 GitHub Token 已经视为泄露，请立即撤销并更换新 Token，再写入 `.env` 和 GitHub Secrets。
