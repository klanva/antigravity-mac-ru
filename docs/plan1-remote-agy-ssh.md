# 方案一部署文档：在远程 macOS 上部署 Antigravity CLI (`agy`) 并通过本地 SSH 远程对话

> **给执行部署的 AI 的说明**：  
> 请先确认你当前运行在 **远程 Mac（Remote Mac，目标工作机）** 还是 **本地 Mac（Local Mac，发起连接的控制机）**，然后只执行对应角色的步骤。遇到需要图形界面权限或人工授权的步骤时，请暂停并明确指引用户操作。

---

## 一、部署目标与架构

- **远程 Mac（Remote Mac）**：开启 SSH 远程登录，安装 Antigravity CLI (`agy`) 和 `tmux`（断线保活），所有代码读写、命令执行、插件/MCP 调用均在此机器运行。
- **本地 Mac（Local Mac）**：配置 SSH 免密登录与连接保活，通过终端 `ssh` 连入远程 Mac，直接与远程 `agy` 对话。

---

## 二、远程 Mac（Remote Mac）部署步骤

### 1. 检查并开启 SSH（远程登录）
运行以下命令检查 SSH 服务状态：
```bash
sudo systemsetup -getremotelogin
```
- 如果返回 `Remote Login: Off`，或在 macOS 上提示权限不足，**请引导用户手动操作**：
  1. 打开 **系统设置 → 通用 → 共享**。
  2. 打开 **远程登录（Remote Login）**。
  3. 建议同时开启 **允许远程用户完全访问磁盘**（避免 Agent 访问桌面/文稿等受保护目录时被拦截）。

### 2. 获取远程连接信息（记录下来交给本地 Mac 配置）
```bash
echo "USER=$(whoami)"
echo "LOCAL_HOSTNAME=$(scutil --get LocalHostName).local"
echo "IP_EN0=$(ipconfig getifaddr en0 2>/dev/null || true)"
echo "IP_EN1=$(ipconfig getifaddr en1 2>/dev/null || true)"
```
> 注：若两台 Mac 不在同一局域网，需额外通过 Tailscale / ZeroTier / 内网穿透获取可达 IP 或域名。

### 3. 安装 Antigravity CLI (`agy`)
```bash
curl -fsSL https://antigravity.google/cli/install.sh | bash
```
加载环境变量并验证安装：
```bash
source ~/.zshrc 2>/dev/null || source ~/.bash_profile 2>/dev/null || true
which agy && agy --version
```
> 若 `which agy` 找不到命令，请检查安装脚本输出的二进制路径，并将其 `export PATH="..."` 写入 `~/.zshrc`（同时建议写入 `~/.zprofile`，确保非交互式 SSH 也能找到 `agy`）。

### 4. 安装 `tmux`（推荐，用于断线保活）
检查是否已安装 `tmux`：
```bash
which tmux || brew install tmux
```
- 如果系统未安装 Homebrew，可提示用户是否安装 `tmux`（不安装也可直接用 `agy`，但 SSH 断网会中断当前会话）。

### 5. （可选）防休眠建议
远程 Mac 如果合盖或进入休眠会导致 SSH 断开。建议提示用户在远程 Mac 的 **系统设置 → 电池 / 锁定屏幕** 中开启「接通电源时防止显示器关闭时自动进入睡眠」，或在运行长任务前执行 `caffeinate -s` 保持唤醒。

---

## 三、本地 Mac（Local Mac）配置步骤

> 开始前，请先向用户确认以下信息（来自第二步）：
> - `REMOTE_USER`：远程 Mac 用户名
> - `REMOTE_HOST`：远程 Mac 的 IP 或局域网主机名（如 `192.168.1.100` 或 `MyMac.local`）

### 1. 检查或生成本地 SSH 密钥
```bash
if [ ! -f ~/.ssh/id_ed25519 ]; then
  ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519 -N ""
fi
```

### 2. 配置免密登录（需要用户输入一次远程 Mac 密码）
```bash
ssh-copy-id -i ~/.ssh/id_ed25519.pub <REMOTE_USER>@<REMOTE_HOST>
```

### 3. 写入 `~/.ssh/config` 别名与断线保活参数
检查 `~/.ssh/config` 是否已有 `Host remote-mac`，若无则追加以下配置（权限保持 `600`）：
```sshconfig
Host remote-mac
    HostName <REMOTE_HOST>
    User <REMOTE_USER>
    IdentityFile ~/.ssh/id_ed25519
    ServerAliveInterval 60
    ServerAliveCountMax 3
```
确保权限正确：
```bash
chmod 700 ~/.ssh
chmod 600 ~/.ssh/config
```

### 4. 验证远程连接与 `agy` 可用性
```bash
ssh remote-mac "whoami && which agy && agy --version"
```
若正常输出远程用户名、`agy` 路径和版本号，说明部署成功。

---

## 四、首次登录授权与日常使用

### 1. 启动远程 `agy` 会话（带断线保活）
在本地 Mac 终端运行：
```bash
ssh -t remote-mac "tmux new -A -s agy"
```
进入远程 `tmux` 会话后，切换到项目目录并启动：
```bash
cd /你的项目路径
agy
```

### 2. 首次 OAuth 登录授权（人工操作）
- `agy` 首次在 SSH 会话中运行时，会自动识别远程环境并在终端打印一个 **授权 URL**。
- 将该 URL 复制到 **本地 Mac 的浏览器** 中打开并完成 Google 账号登录授权，终端内的 `agy` 会自动完成认证并进入对话界面。

### 3. 常用操作速查
- **退出当前对话**：在 `agy` 中输入 `/exit` 或连按两次 `Ctrl + D`。
- **暂时断开但保持远程任务后台运行**：在 `tmux` 中按 `Ctrl + B`，松开后再按 `D`。
- **重新接回上次的远程对话**：在本地终端再次执行 `ssh -t remote-mac "tmux new -A -s agy"`。

---

## 五、部署验收清单（Checklist）

- [ ] 远程 Mac 已开启「远程登录（SSH）」及「允许远程用户完全访问磁盘」
- [ ] 远程 Mac 可执行 `agy --version` 且版本输出正常
- [ ] 远程 Mac 已安装 `tmux`（可选但推荐）
- [ ] 本地 Mac 可免密执行 `ssh remote-mac "whoami && agy --version"`
- [ ] 已完成首次 `agy` 的浏览器 OAuth 授权并能正常对话
