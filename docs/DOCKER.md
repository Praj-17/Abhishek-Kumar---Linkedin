# Docker Setup for GetGSA

This document provides instructions for running the GetGSA application using Docker.

## Prerequisites

- Docker installed on your system
- Docker Compose (optional, for easier management)
- OpenAI API key
- Python 3.11+ (for local development)
- UV package manager (handled automatically in Docker)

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

**Note**: The application uses `text-embedding-3-small` for vector embeddings by default, which is automatically configured.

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
  -e OPENAI_MODEL=gpt-3.5-turbo \
  -e LOG_LEVEL=INFO \
  -v $(pwd)/logs:/app/logs \
  -v $(pwd)/data:/app/data \
  getgsa-app
```

**Security Note**: The container runs as a non-root user (`appuser`) for enhanced security.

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
| `LOG_LEVEL` | `INFO` | Logging level (DEBUG, INFO, WARNING, ERROR) |
| `MAX_INPUT_SIZE` | `100000` | Maximum input size in characters |
| `RATE_LIMIT_PER_MINUTE` | `60` | Rate limit per minute |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | OpenAI embedding model |
| `MAX_CHUNKS_TO_RETRIEVE` | `5` | Maximum RAG chunks to retrieve |

## Volume Mounts

The Docker setup includes the following volume mounts:

- `./logs:/app/logs` - Persistent log storage with Loguru rotation
- `./data:/app/data` - Persistent data storage (vector store and embeddings)
- `./static:/app/static` - Static files for the web interface

## Health Checks

The application includes comprehensive health checks:

- **Container Health Check**: Checks `/healthz` endpoint every 30 seconds
- **Docker Compose Health Check**: Monitors container health status with proper start period
- **FastAPI Health Endpoint**: Returns application status and version information
- **Startup Validation**: Ensures RAG index is built before accepting requests

## Troubleshooting

### Common Issues

1. **Permission Denied**: Ensure the logs and data directories exist and are writable:
   ```bash
   mkdir -p logs data/vector_store static
   chmod 755 logs data static
   ```

2. **OpenAI API Key**: Make sure your API key is correctly set in the `.env` file and has sufficient credits

3. **Port Conflicts**: If port 8000 is already in use, modify the port mapping:
   ```bash
   docker run -p 8080:8000 getgsa-app
   ```

4. **Vector Index Issues**: If the RAG index fails to build, check OpenAI API connectivity:
   ```bash
   docker logs getgsa-container | grep "vector index"
   ```

5. **Memory Issues**: The application requires at least 512MB RAM for the embedding model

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

- The application runs as a non-root user (`appuser`) inside the container
- Environment variables are used for sensitive configuration
- PII redaction is applied before any document processing
- Nginx configuration includes security headers and rate limiting
- Health checks ensure the application is running properly
- All OpenAI API calls use only redacted document content
- Logs exclude sensitive information and PII

## Performance Optimization

- The Dockerfile uses UV package manager for faster dependency installation
- Vector embeddings are cached and persisted to disk
- Static files are served with appropriate cache headers
- Nginx reverse proxy provides load balancing capabilities
- Health checks include proper start periods to avoid premature failures
- Log rotation prevents disk space issues in long-running deployments
