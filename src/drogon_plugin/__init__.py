"""drogon-skills — PyPI 发行包（CLI 安装器）.

本包将 drogon 插件的完整资产（skills / hooks / CLAUDE.md / .claude-plugin /
.zcode-plugin）一并打包进 wheel，通过 `drogon-skills` 命令按宿主安装到目标
项目（Claude Code / ZCode 走 .drogon-plugin/ bundle，其余宿主落各自的
skills / rules / 指令文件，共 16 家宿主）。

插件本体仓库: https://github.com/voidvec/drogon-skills
"""

__version__ = "0.6.0"

# 打包进 wheel 的插件资产
PLUGIN_VERSION = "0.6.0"

__all__ = ["__version__", "PLUGIN_VERSION"]
