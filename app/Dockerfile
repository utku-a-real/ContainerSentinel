FROM python:3.13-slim@sha256:8ecf205d1da0963036b80808e1d91b2a92c6eb305ecf9e663b5b4934e33d0f1f
WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY --chmod=644 requirements.lock .

RUN python -m pip --isolated install \
    --no-cache-dir --require-hashes --only-binary=:all: \
    --index-url https://pypi.org/simple -r requirements.lock && \
    python -m pip check && python -m pip uninstall -y pip

RUN groupadd --gid 10001 appgroup && \
    useradd --uid 10001 --gid appgroup --no-create-home appuser

COPY --chmod=644 main.py database.py models.py auth.py events.py ./

USER 10001:10001

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
