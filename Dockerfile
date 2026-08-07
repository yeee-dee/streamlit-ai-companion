# ============================================
# AI Chat Bot 镜像：多 Agent 智能客服
# 多阶段构建：编译阶段安装 ODBC + 构建依赖，运行阶段仅保留运行时
# 同时运行 FastAPI（8000）+ Streamlit（8501），由 supervisord 管理
# ============================================

# ---- 构建阶段：安装编译依赖 + ODBC Driver ----
FROM python:3.11-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# 安装系统依赖：gcc 编译 + ODBC Driver 18 for SQL Server
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc g++ curl gnupg unixodbc unixodbc-dev \
    && curl -fsSL https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor -o /usr/share/keyrings/microsoft-prod.gpg \
    && echo "deb [signed-by=/usr/share/keyrings/microsoft-prod.gpg] https://packages.microsoft.com/debian/$(. /etc/os-release && echo $VERSION_CODENAME)/prod bookworm main" > /etc/apt/sources.list.d/mssql-release.list \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y --no-install-recommends msodbcsql18 \
    && rm -rf /var/lib/apt/lists/*

# 安装 Python 依赖到虚拟环境
COPY requirements.txt .
RUN python -m venv /opt/venv \
    && . /opt/venv/bin/activate \
    && pip install --no-cache-dir -r requirements.txt

# ---- 运行阶段：仅保留运行时依赖 ----
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

# 从构建阶段复制 ODBC 运行时和 Python 虚拟环境
COPY --from=builder /opt/venv /opt/venv
COPY --from=builder /usr/lib/x86_64-linux-gnu/libodbc* /usr/lib/x86_64-linux-gnu/
COPY --from=builder /usr/lib/x86_64-linux-gnu/odbc /usr/lib/x86_64-linux-gnu/odbc
COPY --from=builder /opt/microsoft /opt/microsoft
COPY --from=builder /etc/odbc* /etc/
COPY --from=builder /usr/bin/odbc* /usr/bin/

# 运行时系统依赖（无编译工具）
RUN apt-get update && apt-get install -y --no-install-recommends \
    unixodbc curl supervisor \
    && rm -rf /var/lib/apt/lists/*

# 复制项目代码
COPY backend/ /app/backend/
COPY api/ /app/api/
COPY frontend/ /app/frontend/
COPY alembic/ /app/alembic/
COPY alembic.ini /app/
COPY config.py /app/

# supervisord 配置：同时管理 FastAPI + Streamlit 两个进程
RUN mkdir -p /var/log/supervisor
COPY supervisord.conf /etc/supervisor/conf.d/supervisord.conf

# Streamlit 配置
ENV STREAMLIT_SERVER_ADDRESS=0.0.0.0 \
    STREAMLIT_SERVER_PORT=8501 \
    STREAMLIT_SERVER_HEADLESS=true \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

EXPOSE 8000 8501

CMD ["supervisord", "-c", "/etc/supervisor/conf.d/supervisord.conf"]
