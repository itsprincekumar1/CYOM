FROM node:22-bookworm-slim AS js
WORKDIR /opt/cyom
COPY package*.json ./
RUN npm ci --omit=dev

FROM python:3.13-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends clamav ca-certificates && rm -rf /var/lib/apt/lists/* && useradd -m cyom
WORKDIR /opt/cyom
COPY --from=js /usr/local/bin/node /usr/local/bin/node
COPY --from=js /opt/cyom/node_modules ./node_modules
COPY package-lock.json requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY cyom ./cyom
USER cyom
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
CMD ["python","-m","uvicorn","cyom.api:app","--host","0.0.0.0","--port","8000","--no-access-log"]
