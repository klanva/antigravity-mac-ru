# Antigravity Mac Patch 1.1.0 RU

Неофициальная русская локализация [версии 1.1.0](https://github.com/sklpxxc-lgtm/antigravity-mac-patch/releases/tag/v1.1.0). Переведены стартовое меню и основной режим. Резервный режим сохранён в оригинале. Логика патчера не изменена.

[Скачать ZIP](https://github.com/klanva/antigravity-mac-ru/releases/download/v1.1.0-ru.1/Antigravity-Mac-1.1.0-RU.zip) · [Контрольная сумма SHA-256](https://github.com/klanva/antigravity-mac-ru/releases/download/v1.1.0-ru.1/SHA256SUMS.txt)

Утилита меняет файлы и подпись приложения для снятия локальной проверки региона. Совместимость с Antigravity 2.42.0 на Apple Silicon не подтверждена. Проверка перевода выполнена на тестовых данных без запуска на Mac. Это стороннее ПО. Перед запуском изучите исходники и сохраните резервную копию. Не отключайте защиту macOS.

Распакуйте архив целиком. В папке есть ПАМЯТКА.txt и файл fix-antigravity.command. Для проверки состояния без применения патча выберите 1 в стартовом меню, затем 6 в основном меню.

Исходный проект распространяется под GPL-3.0-or-later. Сведения об авторах и лицензиях содержатся в LICENSE, NOTICE и vendor/THIRD_PARTY_LICENSES.


---

## Оригинальная документация

# Antigravity macOS 补丁工具（非官方） / Antigravity macOS Patch (Unofficial)

让 Google Antigravity 在 macOS 上跳过本地的「地区 / 资格」校验，解决登录后提示 `ineligible`、进不去、用不了的问题。
A macOS tool that lets Google Antigravity skip its local region/eligibility check, fixing the `ineligible` error that blocks sign-in.

> ⚠️ **非官方项目**，与 Google、AvenCores 均无隶属关系。工具只修改本机文件，不改服务器；可能违反 Google 服务条款，账号风险自负。
> ⚠️ **Unofficial project**, not affiliated with Google or AvenCores. It only modifies local files, never the server; it may violate Google's Terms of Service — use at your own risk.

---

## 一、它改什么 / What it patches

| 目标 / Target | 改动 / Change | 解决的现象 / Symptom fixed |
|---|---|---|
| **Antigravity IDE** | `main.js`: `isGoogleInternal` → `true` | IDE 登录后提示地区不支持 / IDE says the region is unsupported |
| **Antigravity 2.0** | `language_server`: `hasValidAuth` → `true` | 桌面版登录后被判 `ineligible` / Desktop app marks the account `ineligible` |
| **Antigravity CLI (`agy`)** | Go 二进制里关闭 Eligibility Check / Disables the Eligibility Check in the Go binary | 终端里 `agy` 卡在资格校验 / `agy` stuck at the eligibility screen |
| **VS Code 扩展 / Extension** | `extension.js` 注入 + `isChannelChanged=false` | 扩展反复重下二进制、补丁被覆盖 / Extension keeps re-downloading and overwriting the patched binary |

**自动适配版本**：旧版本用固定机器码特征，2.40+ 自动切换到 `gopclntab` 函数级扫描并补字段重命名（2.41.x 已验证）。 / **Auto-detected**: legacy versions use fixed signatures; 2.40+ switches to `gopclntab` scanning plus field renames (verified on 2.41.x).

只改 8 个字节或一段字符串，**文件长度不变**，全部可还原；用字节特征码定位，不依赖固定偏移。
Only 8 bytes or one string are changed, the file size stays the same, and everything is reversible. Patches are located by byte signatures, not hard-coded offsets.

---

## 二、三分钟上手 / Quick start in 3 minutes

### 第 1 步：下载 / Step 1: Download

从本仓库的 **Releases** 页面下载 `antigravity-mac-patch-vX.Y.Z.zip`，解压到任意目录。
Download `antigravity-mac-patch-vX.Y.Z.zip` from the **Releases** page and unzip it anywhere.

### 第 2 步：安装命令行工具（只需一次）/ Step 2: Install Command Line Tools (once)

```bash
xcode-select --install
```

弹出窗口点「安装」，等它装完。已装过会提示 `already installed`。
Click "Install" in the dialog and wait. If already installed, it prints `already installed`.

### 第 3 步：给终端开「App 管理」权限（只需一次，**最关键**）/ Step 3: Grant "App Management" to Terminal (once, **critical**)

1. 系统设置 → 隐私与安全性 → **App 管理** / System Settings → Privacy & Security → **App Management**
2. 点左下角 **`+`** / Click **`+`** at the bottom
3. 选择 `/System/Applications/Utilities/Terminal.app` / Choose `Terminal.app`
4. 把「终端」的开关**打开** / Toggle **Terminal** on

> 不开这个，打补丁时会报 `Operation not permitted`；`sudo` 也没用，因为这是按 App 授权的。
> Without it, patching fails with `Operation not permitted`. `sudo` does not help — the permission is granted per app.

### 第 4 步：关掉 Antigravity / Step 4: Quit Antigravity

`Cmd+Q` 退出，确认 Dock 里图标下面的小点消失。
Press `Cmd+Q` and make sure the dot under the Dock icon is gone.

### 第 5 步：运行 / Step 5: Run it

在解压出来的目录里**双击 `fix-antigravity.command`**。
**Double-click `fix-antigravity.command`** in the unzipped folder.

如果提示「无法打开，因为无法验证开发者」，右键点它 → 打开 → 再点「打开」；或者执行：
If macOS says it cannot verify the developer, right-click → Open → Open again, or run:

```bash
xattr -dr com.apple.quarantine fix-antigravity.command
```

### 第 6 步：按菜单选 / Step 6: Pick from the menu

```
1) 快速版 — 4 个功能（推荐）    / Fast edition — all 4 patches (recommended)
2) 完整版 — 上游原版（备用）    / Full edition — upstream original (fallback)
```

选 `1` 之后 / After choosing `1`:

```
1) 打补丁 IDE                      / Patch IDE
2) 打补丁 Antigravity 2.0          / Patch Antigravity 2.0   ← most people
3) 打补丁 CLI (agy)                / Patch CLI (agy)
4) 打补丁 VS Code 扩展             / Patch VS Code extension
5) 全部打一遍                      / Patch everything
6) 检查状态                        / Check status
7~10) 还原                         / Restore
```

打完会自动启动应用，看到 `✓` 就成功了。
The app is relaunched automatically; a `✓` means success.

---

## 三、我该选哪个？/ Which one do I need?

| 你的情况 / Your situation | 选 / Choose |
|---|---|
| 桌面版提示 ineligible、进不去 / Desktop app says ineligible | **2) Antigravity 2.0** |
| 用的是 Antigravity IDE / Using Antigravity IDE | 1) IDE |
| 在终端里用 `agy` / Using `agy` in a terminal | 3) CLI (agy) |
| VS Code 装了 Google Antigravity 扩展 / VS Code extension installed | 4) VS Code |
| 不确定 / Not sure | 先选 **6) 检查状态** / Run **6) Check status** first |

---

## 四、怎么确认成功 / How to verify

```bash
grep 'auth-status' ~/Library/Logs/Antigravity/language_server.log | tail -3
```

看到 `rpc=get_auth_status valid=true` 就成功了（打之前是 `valid=false reason=ineligible`）。
Seeing `rpc=get_auth_status valid=true` means success (before patching it was `valid=false reason=ineligible`).

CLI 的话，重新运行 `agy`，不再出现 `Eligibility check failed` 即可。
For the CLI, just run `agy` again — the `Eligibility check failed` screen should be gone.

---

## 五、常见问题 / FAQ

| 症状 / Symptom | 原因与解决 / Cause & fix |
|---|---|
| 双击 `.command` 没反应 / Double-click does nothing | 右键 → 打开，或 `xattr -dr com.apple.quarantine fix-antigravity.command` / Right-click → Open, or run the `xattr` command |
| `Operation not permitted` | 没开「App 管理」权限，见第 3 步；改完要**完全退出终端重开** / Missing App Management permission — see step 3; fully quit and reopen Terminal |
| 提示 `sealed resource is missing or invalid`，应用打不开 / App won't open | 重新跑一次（会重新签名）；仍不行用菜单 8 还原 / Re-run the tool to re-sign; if it persists, restore with menu 8 |
| 应用一启动就退出、日志没内容 / App exits instantly with no logs | 环境里有 `ELECTRON_RUN_AS_NODE=1`，用 `env -u ELECTRON_RUN_AS_NODE open /Applications/Antigravity.app` / Unset that variable when launching |
| 打完还是 `ineligible` / Still ineligible after patching | 拦截在服务端（账号资格/订阅），本地补丁解决不了 / The block is server-side (account eligibility or subscription) — local patching cannot fix it |
| 更新后又不能用了 / Breaks again after an update | 自动更新会覆盖整个 app，重跑一次补丁 / Auto-update replaces the whole app — just re-run the patch |
| `pattern not found` / `signature not found` | 版本太新，特征码未适配；**文件不会被改动** / Unsupported version, **no files are modified** |
| Mac 是 Intel / Intel Mac | 可以用，脚本 arm64 / x86-64 都支持 / Works — the script supports both arm64 and x86-64 |

---

## 六、还原 / Restore

菜单里选对应还原项（7~10），或命令行：
Use the restore entries in the menu (7–10), or the command line:

```bash
python3 patch_antigravity.py --restore --target manager   # 2.0
python3 patch_antigravity.py --restore --target ide
python3 patch_antigravity.py --restore --target agy
python3 patch_antigravity.py --restore --target vscode
```

备份都在原地 / Backups are kept in place: `main.js.bak`、`language_server.agybak`、`agy.agybak`、`extension.js.vscodebak`。

---

## 七、命令行用法 / CLI usage

```bash
python3 patch_antigravity.py --list             # 检测装了什么 / list detected targets
python3 patch_antigravity.py --check            # 查看状态 / show status
python3 patch_antigravity.py --target manager   # 只补 2.0 / patch 2.0 only
python3 patch_antigravity.py --target all       # 全部补一遍 / patch everything
python3 patch_antigravity.py --menu             # 菜单模式 / interactive menu
python3 patch_antigravity.py --version          # 版本 / version
```

---

## 八、许可证与致谢 / License & credits

- 本项目 / This project: **GPL-3.0**（见 [LICENSE](LICENSE)）
- 补丁逻辑来自 / Patch logic from [AvenCores/open-antigravity-patcher](https://github.com/trustybird/AvenCores-open-antigravity-patcher)（GPL-3.0），源码收录在 `vendor/` / source vendored in `vendor/`
- 上游声明参考了 / Upstream credits [QNIX-Dev/eligibility-antigravity-patcher](https://github.com/QNIX-Dev/eligibility-antigravity-patcher)（MIT，`vendor/qnix_manager.py` 直接内置其扫描逻辑）
- 内置依赖 / Vendored dependency [packaging](https://github.com/pypa/packaging)（Apache-2.0 OR BSD-2-Clause）

完整归属见 [NOTICE](NOTICE)。 / Full attribution in [NOTICE](NOTICE).