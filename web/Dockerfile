FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY index.html ./
USER node
CMD ["npm", "run", "dev"]
