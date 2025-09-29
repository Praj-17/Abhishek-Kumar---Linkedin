# Docker Setup for GetGSA

This document provides instructions for running the GetGSA application using Docker.

## Prerequisites

- Docker installed on your system
- Docker Compose (optional, for easier management)
- OpenAI API key

## Quick Start

### 1. Environment Setup

Create a `.env` file in the project root:

```bash
cp env.example .env
```

Edit the `.env` file and add your OpenAI API key:

```env
OPENAI_API_KEY=your_openai_api_key_here
OPENAI_MODEL=gpt-3.5-turbo
LOG_LEVEL=INFO
MAX_INPUT_SIZE=100000
RATE_LIMIT_PER_MINUTE=60
```

### 2. Build and Run

#### Option A: Using Docker Compose (Recommended)

```bash
# Build and start the application
docker-compose up --build

# Run in detached mode
docker-compose up -d --build

# View logs
docker-compose logs -f

# Stop the application
docker-compose down
```

#### Option B: Using Docker directly

```bash
# Build the image
docker build -t getgsa-app .

# Run the container
docker run -d \
  --name getgsa-container \
  -p 8000:8000 \
  -e OPENAI_API_KEY=your_api_key_here \
  -v $(pwd)/logs:/app/logs \
  -v $(pwd)/data:/app/data \
  getgsa-app
```

### 3. Access the Application

- **API Documentation**: http://localhost:8000/docs
- **ReDoc Documentation**: http://localhost:8000/redoc
- **Health Check**: http://localhost:8000/healthz
- **Main Application**: http://localhost:8000/

## Production Deployment

### With Nginx Reverse Proxy

For production deployment with nginx reverse proxy:

```bash
# Start with nginx profile
docker-compose --profile production up -d --build
```

This will start:
- GetGSA application on port 8000 (internal)
- Nginx reverse proxy on port 80 (external)

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | Required | Your OpenAI API key |
| `OPENAI_MODEL` | `gpt-3.5-turbo` | OpenAI model to use |
| `LOG_LEVEL` | `INFO` | Logging level |
| `MAX_INPUT_SIZE` | `100000` | Maximum input size in characters |
| `RATE_LIMIT_PER_MINUTE` | `60` | Rate limit per minute |

## Volume Mounts

The Docker setup includes the following volume mounts:

- `./logs:/app/logs` - Persistent log storage
- `./data:/app/data` - Persistent data storage (vector store)

## Health Checks

The application includes health checks:

- **Container Health Check**: Checks `/healthz` endpoint every 30 seconds
- **Docker Compose Health Check**: Monitors container health status

## Troubleshooting

### Common Issues

1. **Permission Denied**: Ensure the logs and data directories exist and are writable:
   ```bash
   mkdir -p logs data/vector_store
   chmod 755 logs data
   ```

2. **OpenAI API Key**: Make sure your API key is correctly set in the `.env` file

3. **Port Conflicts**: If port 8000 is already in use, modify the port mapping:
   ```bash
   docker run -p 8080:8000 getgsa-app
   ```

### Viewing Logs

```bash
# Docker Compose
docker-compose logs -f getgsa-app

# Docker
docker logs -f getgsa-container
```

### Debugging

To run the container in interactive mode for debugging:

```bash
docker run -it --rm \
  -p 8000:8000 \
  -e OPENAI_API_KEY=your_api_key_here \
  -v $(pwd)/logs:/app/logs \
  -v $(pwd)/data:/app/data \
  getgsa-app /bin/bash
```

## Security Considerations

- The application runs as a non-root user inside the container
- Environment variables are used for sensitive configuration
- Nginx configuration includes security headers and rate limiting
- Health checks ensure the application is running properly

## Performance Optimization

- The Dockerfile uses multi-stage caching for faster builds
- Static files are served with appropriate cache headers
- Nginx reverse proxy provides load balancing capabilities
