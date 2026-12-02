# Switched Cloud Keeper

自动守护你的 Switched Cloud VPS：每天签到、刷广告攒点、快到期自动续期、够点自动开 Plus，全程无人值守。

> ⚠️ 仅供学习和自用。请遵守 Switched Cloud / Zaleris / Linkvertise 的服务条款，账号密码只保存在你自己的 `.env` 或 GitHub Secrets 里，不要提交到仓库。

## 核心特性

- **Zaleris SSO 自动过 Turnstile 盾**：账号密码登录，自动等待并点击 Turnstile 验证，登录失败会截图保存到 `data/screenshots/1_login.png`。
- **每日签到**：自动打开 `/tokens/streak`，点击 Claim 领取每日签到奖励。
- **Linkvertise 自动跳过三段广告回调**：自动点击 `Earn with Linkvertise`，依次处理 `Get access` / `Watch Ads` / `Continue`，自动点 `Skip Ad`，直到回调回 Switched 面板，每天默认刷 3 条（`DAILY_ADS` 可调）。
- **满 15 点自动开通 Plus**：`AUTO_PLUS=true` 时，余额 ≥ 15 点且未开通 Plus，自动提交开通表单。
- **留底续期**：剩余时长低于 `EMERGENCY_HOURS`（默认 24 小时）且余额 ≥ 1 点时自动续期 1 点；已开 Plus 且剩余低于 `PLUS_KEEP_HOURS`（默认 72 小时）、余额 > 15 点时也会续期，多余点数继续囤着保号。
- **状态推送**：每次运行结束通过 Telegram Bot 或 PushPlus 推送一条汇总：签到、广告进度、点数、剩余时长、Plus 状态、执行策略；异常也会推送。
- **截图留痕**：登录、签到、广告、开通 Plus、续期等关键步骤都会截图到 `data/screenshots/`，方便排查。

## 方式一：Docker Compose 部署（推荐，适合 VPS）

### 1A. 预编译镜像一键部署

镜像由 GitHub Actions 在每次推送到 `main` 后自动构建并推送到 GHCR，支持 `linux/amd64` 和 `linux/arm64`。

```bash
git clone https://github.com/a3974892-cmd/switched-cloud-keeper.git
cd switched-cloud-keeper
cp .env.example .env
nano .env
```

填好 `.env`（见下方环境变量表），然后：

```bash
cp docker-compose.example.yml docker-compose.yml
docker compose up -d
docker compose logs -f
```

### 1B. 源码本地构建

如果你改了 `bot.py`，或想自己构建镜像：

```bash
git clone https://github.com/a3974892-cmd/switched-cloud-keeper.git
cd switched-cloud-keeper
cp .env.example .env
nano .env
docker compose up -d --build
docker compose logs -f
```

本方式使用仓库根目录的 `docker-compose.yml`（`build: .`），其余配置与 1A 完全一致：容器名 `vps-keeper`，`restart: unless-stopped`，`shm_size: 1gb`，浏览器数据持久化到 `./data`。

常用命令：

```bash
docker compose logs -f          # 看实时日志
docker compose restart          # 改完 .env 后重启生效
docker compose down             # 停止并删除容器（./data 保留）
```

## 方式二：Fork 后用 GitHub Actions 免费定时运行（零服务器）

不想自己跑 VPS，也可以完全用 GitHub Actions 的免费额度跑：

1. Fork 本仓库到你自己的账号。
2. 在 Fork 后的仓库依次打开 **Settings → Secrets and variables → Actions**：
   - **Secrets**（点 New repository secret）：`ACCOUNT_USERNAME`、`ACCOUNT_PASSWORD`，可选 `RAW_COOKIE`、`TG_BOT_TOKEN`、`TG_CHAT_ID`、`PUSHPLUS_TOKEN`、`DAILY_ADS`。
   - **Variables**（点 New repository variable）：新建 `ENABLE_ACTIONS`，值为 `true`。这是总开关，不建这个变量定时任务不会运行。
3. 打开 **Actions** 标签页，点 **Daily VPS Keepalive (Serverless)**，点 **Run workflow** 手动跑一次，确认能正常登录、签到、刷广告。
4. 之后每天 01:25 UTC（09:25 北京时间）自动运行一次，无需任何服务器。

> 注意：方式二每次运行都是全新环境，浏览器数据不持久化；登录优先用账号密码，`RAW_COOKIE` 可作为备用。定时频率不要改得太频繁，以免触发风控。

## 环境变量

| 变量 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `PANEL_URL` | 否 | `https://panel.switched.cloud` | 面板地址，一般不用改 |
| `ACCOUNT_USERNAME` | 是* | — | Zaleris 账号用户名（也可用 `ACCOUNT_EMAIL`） |
| `ACCOUNT_PASSWORD` | 是* | — | Zaleris 账号密码 |
| `RAW_COOKIE` | 否 | — | 已登录的 Cookie（`k=v; k2=v2` 格式），填了会先尝试用 Cookie 登录，失败再走账号密码 |
| `PROXY_URL` | 否 | — | 代理地址，留空为直连 |
| `DAILY_ADS` | 否 | `3` | 每天刷几条 Linkvertise 广告 |
| `AUTO_PLUS` | 否 | `true` | 余额 ≥ 15 点时是否自动开通 Plus |
| `EMERGENCY_HOURS` | 否 | `24` | 剩余时长低于多少小时时自动续期 1 点 |
| `PLUS_KEEP_HOURS` | 否 | `72` | 已开 Plus 时，剩余低于多少小时且余额 > 15 点时续期 |
| `RUN_HOUR` | 否 | `9` | 每天几点执行（容器内本地时间，默认 9 点） |
| `RUN_ON_START` | 否 | `true` | 容器启动时是否立即跑一次 |
| `ONCE_ONLY` | 否 | `false` | 只跑一次就退出（GitHub Actions 方式使用，日常部署不要开） |
| `TG_BOT_TOKEN` | 否 | — | Telegram Bot Token，留空不推送 |
| `TG_CHAT_ID` | 否 | — | Telegram Chat ID，留空不推送 |
| `PUSHPLUS_TOKEN` | 否 | — | PushPlus Token，留空不推送 |

\* `ACCOUNT_USERNAME` + `ACCOUNT_PASSWORD` 与 `RAW_COOKIE` 至少填一组；建议账号密码为主，Cookie 为辅。

## 目录说明

```
.
├── bot.py                              # 主程序
├── Dockerfile                          # Python 3.11 + Chromium + Xvfb 镜像
├── docker-compose.yml                  # 源码本地构建
├── docker-compose.example.yml          # 预编译镜像（ghcr.io/a3974892-cmd/switched-cloud-keeper:latest）
├── .env.example                        # 环境变量模板，复制为 .env 后填写
├── .github/workflows/
│   ├── docker-publish.yml              # 推送 main 后自动构建多架构镜像到 GHCR
│   └── daily-keepalive.yml             # 每天定时在 GitHub Actions 上跑一次
├── data/                               # 运行时生成（浏览器数据 + 截图），已加入 .gitignore，不会提交
└── README.md
```

## 常见问题

- **登录失败**：先看 `data/screenshots/1_login.png`，确认账号密码是否正确、Turnstile 是否被挡；也可以填 `RAW_COOKIE` 绕过登录。
- **广告刷不满**：Linkvertise 偶尔会换页面结构或限流，程序最多重试 2 次，失败会记日志并推送，不会死循环。
- **容器启动后没反应**：`RUN_ON_START=true` 时启动会立即跑一次，用 `docker compose logs -f` 看日志；否则等到每天 `RUN_HOUR` 点执行。
- **改了 `.env` 不生效**：环境变量只在容器启动时读取，改完要 `docker compose restart`。

## License

MIT License，见 [LICENSE](LICENSE)。
