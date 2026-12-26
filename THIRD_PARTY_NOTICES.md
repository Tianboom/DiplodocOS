# 素材与第三方组件

## 项目素材

为保留项目原有界面，仓库保留 `app/ui/assets/` 中原有的图片、图标及界面素材。其原始来源和授权信息尚未完整记录。MIT 许可不对第三方素材授予额外权利。使用或再分发这些素材前，请核实相应权利。欢迎通过 Issue 补充来源及许可信息。

## 软件依赖

依赖通过 Python 包管理器安装，具体版本由 `requirements.txt` 约束。各组件分别遵循其上游许可证。

- PySide6 Essentials 与 Qt
- [NodeGraphQt](https://github.com/jchanvfx/NodeGraphQt)，由 Johnny Chan 及贡献者维护，提供节点图界面，采用 MIT 许可证。
- Qt.py
- OpenCV、NumPy、MSS
- PyAutoGUI、Pyperclip、pynput
- tzdata、setuptools
- 打包时使用 PyInstaller

发布二进制分发物时，请检查所采用版本的上游许可和分发要求，并随包提供适用的声明。
