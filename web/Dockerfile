FROM node:22-alpine
WORKDIR /app
# Vite writes temp and cache files into /app, so the non-root user must own it.
RUN chown node:node /app
USER node
COPY --chown=node:node package.json package-lock.json ./
RUN npm ci
COPY --chown=node:node . .
CMD ["npm", "run", "dev"]
