# DiplodocOS

面向 Windows 的可视化定时自动化工具。通过课程表选择科目，用节点图配置鼠标、键盘和屏幕识别步骤，按北京时间执行。

## 功能

- 账号管理及 UTF-8、GBK 文本导入
- 课程表编辑、导入、单选执行课表和定时调度
- 节点编辑、条件分支、操作录制、F8 坐标采集
- 固定坐标、文本输入、组合键、等待、图片和颜色识别
- 完整流程模板导入导出，包含引用的图片
- 执行前鼠标活动检查、延后重试、系统托盘和运行日志
- 配置原子写入、备份和启动恢复

## 快速开始

环境为 Windows 10/11，建议使用 Python 3.12。在项目目录打开 PowerShell。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

首次使用先配置账号、课程表和流程，再选择执行课表。流程会操作当前桌面的鼠标和键盘，请先在自己的设备和账号上验证。

## 文档

- [使用指南](docs/使用指南.md)
- [开发与打包指南](docs/开发指南.md)
- [配置与安全说明](docs/安全说明.md)
- [贡献指南](CONTRIBUTING.md)
- [素材及第三方组件说明](THIRD_PARTY_NOTICES.md)

## 测试

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## 许可证

项目代码及项目文档使用 [MIT 许可证](LICENSE)。第三方依赖和素材的权利归属见 [第三方说明](THIRD_PARTY_NOTICES.md)。
