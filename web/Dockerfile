FROM node:22-alpine
WORKDIR /app
# D-029: no usage data sent to Next.js.
ENV NEXT_TELEMETRY_DISABLED=1
# Next.js writes its .next folder into /app, so the non-root user must own it.
RUN chown node:node /app
USER node
COPY --chown=node:node package.json package-lock.json ./
RUN npm ci
COPY --chown=node:node . .
CMD ["npm", "run", "dev"]
