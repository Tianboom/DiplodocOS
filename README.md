# DiplodocOS

DiplodocOS 是一个面向 Windows 的可视化桌面自动化工具。你可以导入账号、安排课程表，通过蓝图编程点击流程。程序按北京时间调度，在当前桌面模拟操作。

适合需要在自己设备上反复执行固定登录流程的场景。

## 使用流程

### 账号导入

点击「导入 txt 账号文件」导入账号。可手动添加、编辑或删除。下图中的号码为展示用示例。

![账号管理页面](docs/images/accounts.png)

### 课程表设置

可导入课程表，细节调整局部/整体时间，保证特殊情况。重复课程跳过登录。

### 蓝图设置

在「流程编辑」中编辑蓝图。也可以录制点击和键盘操作，再调整生成的节点，灵活根据具体情况调整登录。图片识别建议只截取目标本身的小范围，提高匹配准确率，且可调节相似度。

![流程编辑页面](docs/images/flow-editor.png)

流程画布由开源项目 [NodeGraphQt](https://github.com/jchanvfx/NodeGraphQt) 提供节点界面支持。DiplodocOS 在其上实现登录步骤、条件判断和执行逻辑。感谢 [Johnny Chan](https://github.com/jchanvfx) 及 NodeGraphQt 的贡献者。

## 文档导入格式

### 账号导入

格式：
- 号码：数字（如 12345678）
- 科目：中文（如 数学），科目内不要有空格
- 空行忽略

示例（每行一个）：
12345678 数学
87654321 英语
11223344 语文

### 课程表导入
格式：
按行（推荐）：星期 科目1 科目2 ... 科目9
  （按第1~9节顺序写科目；「空白」或 - 或 ... 表示该节没课；不足 9 个的后面为空）

示例：
星期一  数学 语文 化学 ...
星期二  语文 语文 空白 数学
星期六B  数学 ....

## 快速开始

### 下载运行

适用于 Windows 10/11。从 [最新 Release](https://github.com/Tianboom/DiplodocOS/releases/latest) 下载 `DiplodocOS_portable.exe`，放在有写入权限的文件夹中双击运行。

首次运行会在 exe 同目录创建 `data/` 和 `logs/`。迁移已有配置时，请先备份再复制原来的 `data/` 文件夹。

### 从源码运行

建议使用 Python 3.12。在 PowerShell 中执行。

```powershell
git clone https://github.com/Tianboom/DiplodocOS.git
cd DiplodocOS
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

如需自行生成 Windows exe，请按 [开发与打包指南](docs/开发指南.md) 操作。


## 常见问题

**关闭窗口后为什么还在运行？** 窗口通常会隐藏到系统托盘。要结束程序，请从托盘菜单选择「退出」。

**图片识别失败怎么办？** 检查 `data/templates/` 中的图片、目标窗口位置和屏幕缩放。识别失败时步骤会报错。

**配置保存在哪里？** 源码运行时位于项目目录的 `data/`，exe 运行时位于 exe 同目录。配置可能包含账号和输入文本，分享前请检查。

## 更多文档

- [完整使用指南](docs/使用指南.md)
- [开发与打包指南](docs/开发指南.md)
- [配置与安全说明](docs/安全说明.md)
- [贡献指南](CONTRIBUTING.md)
- [素材及第三方组件说明](THIRD_PARTY_NOTICES.md)

## 许可证

项目代码和项目文档使用 [MIT 许可证](LICENSE)。第三方依赖及素材的授权信息见 [第三方说明](THIRD_PARTY_NOTICES.md)。
