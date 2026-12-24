# 火斗云智AIOS AgentOS 本地骨架示例镜像
#
# 边界声明：
# - 本 Dockerfile 仅用于本地构建骨架示例；未推送任何镜像仓库，不含远端部署动作。
# - 容器共享宿主内核，只隔离用户态 rootfs；不裁剪、不替换内核。
# - 骨架运行时仅依赖 Python 标准库；pytest 仅作为构建阶段健康检查工具。
# - 不暴露付费 / 远端服务；不写入任何凭据明文。

FROM python:3.12-slim

# 元数据（作者标识使用 DID，不含真实个人信息）
LABEL org.opencontainers.image.title="huodou-aios-agentos-skeleton"
LABEL org.opencontainers.image.version="0.1.0-local"
LABEL org.opencontainers.image.vendor="ZONGYUAN-ROOT"
LABEL org.opencontainers.image.licenses="Apache-2.0"
LABEL did="DID-BR-000002"
LABEL node="ZR-NODE-DC2E51C0"

WORKDIR /app

# 仅安装测试工具；运行时无第三方依赖。
RUN pip install --no-cache-dir "pytest>=7.0"

# 复制工程源码与配置（不含远端制品、不含凭据）。
COPY pyproject.toml requirements-dev.txt ./
COPY agentos/ ./agentos/
COPY config/ ./config/
COPY registry_seed/ ./registry_seed/
COPY dataset/ ./dataset/
COPY examples/ ./examples/
COPY tests/ ./tests/
COPY conftest.py ./conftest.py

# 构建健康检查：先跑测试套件，再执行注册表拓扑校验。
RUN python -m pytest -q && python -m agentos.cli validate

# 默认以健康检查命令启动；生产编排与外部通道接入属授权后事项。
CMD ["python", "-m", "agentos.cli", "health"]
