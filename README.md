# 码龙 CodeDrake 1.0

> 代码进入新的规模区间，蛋会孵化，宠物会长大一次。

码龙（CodeDrake）是一个 Windows 本地桌宠，用六个固定成长阶段直观提醒你：当前代码项目已经有多大。它只扫描用户选择的项目文件夹，不执行项目命令、不修改项目文件，也不上传或保存代码内容。

## 成长阶段

| 历史最高估算有效代码量 | 形态 |
|---:|---|
| 0–499 | 蛋 |
| 500–1,999 | 裂纹蛋 |
| 2,000–4,999 | 幼崽 |
| 5,000–14,999 | 小宠物 |
| 15,000–39,999 | 成年宠物 |
| 40,000+ | 巨型宠物 |

当前代码量可以下降，但宠物按历史最高代码量成长，因此重构不会让宠物退化。首次选择已有大型项目时，软件会明确提示“直接解锁”对应阶段，不会假装经历了此前成长。

达到高阶后，可以在“查看项目体积”窗口点击任意已解锁阶段，让桌宠切换回过去的形态。该选择只改变外观和动作，不会降低历史成长进度。

## 1.0 已完成

- 六阶段“蛋 → 巨型宠物”固定档位成长
- 真透明 Alpha 奶康康美术资源
- 启动、双击、菜单手动扫描，以及关闭/15/30/60 分钟自动扫描
- 透明、可拖动、可隐藏、可切换置顶的桌面宠物
- 六阶段独立 `ambient`、`idle`、`tap`、`eat` 真透明动画：随机待机、偶发姿态、单击反馈、代码增加后吃代码，也可从窗口、右键菜单或托盘手动喂一口
- 随机待机动作：蛋轻晃、裂纹蛋探头、幼崽眨眼、小宠物歪头、成年龙舒展、巨型龙摆尾；高阶抬手改为低频偶发
- 已解锁形态可自由切换并持久保存，未解锁形态不可选择
- 成长后与显示器变化后的屏幕边界保护
- 多显示器位置恢复与重置位置
- 单实例：重复启动只唤醒已有宠物
- 当前代码量、历史最高、语言汇总、成长预览与扫描规则说明
- 首次大型项目直接解锁提示
- 本地原子存档、上一版本备份与损坏恢复
- 滚动错误日志：`%APPDATA%\CodeDrake\logs\codedrake.log`
- Windows PyInstaller 打包脚本与打包后 GUI 冒烟测试
- GitHub Actions Windows 构建与 EXE artifact

## 统计规则

这是“估算有效代码行数”，不是复杂度或工作量评分。

- Python 使用语法标记，排除注释和独立文档字符串。
- 常见 C 风格、HTML、CSS、SQL、PowerShell 等语言会排除单行和块注释。
- 排除 `.git`、`node_modules`、虚拟环境、构建产物、缓存、锁文件、source map、压缩文件和常见生成文件。
- 选择项目和扫描前都会检查项目目录及其上级目录。遇到符号链接、Windows 目录联接或其他重解析点时，请直接选择目标目录。扫描时会跳过链接，包括指向其他文件的 `.codehatchignore`。
- 大于 5 MB 的单个源码文件默认跳过。
- 只保存统计数字，不保存源码内容。

项目有特殊生成目录时，可在项目根目录自行创建 `.codehatchignore`：

```text
# 每行一个 glob
src/generated/**
*.generated.ts
legacy/**
```

码龙只读取该文件，不会主动在项目中创建任何内容。

## Windows 运行

需要 Python 3.12：

```powershell
./run.ps1
```

## 测试

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe scripts\validate_assets.py
```

回归测试覆盖项目选择、扫描规则、成长阶段、存档恢复和桌宠交互。

## 打包并验证 EXE

```powershell
./build.ps1
```

脚本会依次：

1. 安装依赖
2. 运行回归测试
3. 校验六张阶段 PNG 与 24 个 animated WebP 动作资源
4. 清理旧构建并运行 PyInstaller
5. 启动打包后的 EXE 做离屏 GUI 冒烟测试

只有全部成功，才会输出：

```text
dist\CodeDrake\CodeDrake.exe
```

单独复测已打包程序：

```powershell
./smoke_test.ps1
```

## 本地数据

```text
%APPDATA%\CodeDrake\state.json
%APPDATA%\CodeDrake\state.backup.json
%APPDATA%\CodeDrake\logs\codedrake.log
```

状态只包含项目路径、统计数字、阶段、偏好和窗口位置。
首次运行时会自动迁移旧版 `%APPDATA%\CodeHatch\state.json`，保留项目、阶段和宠物位置。

## 明确不做

第一版不包含 GitHub 登录、AI 对话、构建/测试监控、多项目同时养成、商店、云同步、自动更新或修改项目文件。

## 发布前最后一步

源码已包含 Windows 自动构建与冒烟测试，但正式发布前仍应在真实 Windows 10/11 设备上人工验证：100%、125%、150% 缩放，多显示器拔插，托盘隐藏/恢复，以及正常桌面模式下的透明与置顶效果。详见 [`WINDOWS_QA.md`](WINDOWS_QA.md)。

## License

MIT
