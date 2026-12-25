FROM node:22-bookworm-slim
WORKDIR /opt/web
ENV NEXT_TELEMETRY_DISABLED=1
COPY package*.json ./
RUN npm ci
COPY app ./app
COPY tsconfig.json next.config.mjs ./
ARG API_URL=http://api:8000
RUN npm run build && npm prune --omit=dev && chown -R node:node .next
USER node
ENV NODE_ENV=production
CMD ["node","node_modules/next/dist/bin/next","start","-H","0.0.0.0"]
