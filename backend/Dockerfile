# Dùng chung cho API và chương trình chạy mô phỏng
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /bin/uv
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PYTHONUNBUFFERED=1 EVAC_DATA=/data PATH=/app/.venv/bin:$PATH
WORKDIR /app
# Cài thư viện trước, sửa code thì không phải cài lại
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev
# Thiếu thư viện hệ thống thì báo ngay lúc build
RUN python -c "import jupedsim, pedpy, ezdxf, psycopg, fastapi"
COPY . .
# Không chạy bằng root
RUN useradd --create-home evac && mkdir -p /data && chown evac /data
USER evac
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8001", "--proxy-headers", "--forwarded-allow-ips", "*"]