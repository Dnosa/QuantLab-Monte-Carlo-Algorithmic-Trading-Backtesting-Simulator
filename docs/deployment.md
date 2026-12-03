# QuantLab Cloud Deployment Guide

## Overview

QuantLab is containerised with Docker and ready for deployment to any cloud provider that supports Docker containers.

## Architecture

```
┌─────────────────────────────────────────────────┐
│                  Load Balancer                   │
│              (nginx / cloud ALB)                 │
├────────────────────┬────────────────────────────┤
│    Frontend        │        Backend             │
│   (Next.js)        │      (FastAPI)             │
│   Port 3000        │      Port 8000             │
├────────────────────┴────────────────────────────┤
│                                                  │
│  ┌──────────────┐  ┌──────────────┐             │
│  │  PostgreSQL   │  │    Redis     │             │
│  │  Port 5432    │  │  Port 6379   │             │
│  └──────────────┘  └──────────────┘             │
│                                                  │
│  ┌──────────────────────────────────┐           │
│  │       Celery Worker(s)           │           │
│  └──────────────────────────────────┘           │
└─────────────────────────────────────────────────┘
```

## Prerequisites

- Docker and Docker Compose installed
- Domain name (optional, for production)
- SSL certificate (optional, for production)

## Deployment Options

### Option 1: Docker Compose (VPS / Single Server)

1. **Clone the repository**
   ```bash
   git clone https://github.com/Dnosa/QuantLab-Monte-Carlo-Algorithmic-Trading-Backtesting-Simulator.git
   cd QuantLab-Monte-Carlo-Algorithmic-Trading-Backtesting-Simulator
   ```

2. **Configure environment**
   ```bash
   cp .env.example .env
   # Edit .env with production values:
   # - Set strong POSTGRES_PASSWORD
   # - Set strong JWT_SECRET_KEY (use: openssl rand -hex 32)
   # - Set DEBUG=false
   # - Update BACKEND_CORS_ORIGINS with your domain
   ```

3. **Build and start**
   ```bash
   docker-compose up -d --build
   ```

4. **Run database migrations**
   ```bash
   docker-compose exec backend alembic upgrade head
   ```

5. **Verify deployment**
   ```bash
   curl http://localhost:8000/api/v1/health
   ```

### Option 2: AWS (ECS / Fargate)

1. Push images to Amazon ECR
2. Create ECS cluster with Fargate launch type
3. Use RDS for PostgreSQL
4. Use ElastiCache for Redis
5. Configure Application Load Balancer
6. Set environment variables in task definitions

### Option 3: Google Cloud (Cloud Run / GKE)

1. Push images to Google Container Registry
2. Deploy backend to Cloud Run or GKE
3. Use Cloud SQL for PostgreSQL
4. Use Memorystore for Redis
5. Configure Cloud Load Balancing

### Option 4: Azure (ACI / AKS)

1. Push images to Azure Container Registry
2. Deploy to Azure Container Instances or AKS
3. Use Azure Database for PostgreSQL
4. Use Azure Cache for Redis

## Security Checklist

- [ ] Change all default passwords
- [ ] Generate strong JWT_SECRET_KEY
- [ ] Set DEBUG=false in production
- [ ] Configure HTTPS/SSL
- [ ] Restrict CORS origins to your domain
- [ ] Set up database backups
- [ ] Configure log aggregation
- [ ] Enable rate limiting
- [ ] Set up monitoring and alerting

## Environment Variables Reference

| Variable | Required | Description |
|----------|----------|-------------|
| `POSTGRES_PASSWORD` | Yes | PostgreSQL password |
| `JWT_SECRET_KEY` | Yes | JWT signing key |
| `DATABASE_URL` | Yes | Full database connection string |
| `REDIS_URL` | Yes | Redis connection string |
| `BACKEND_CORS_ORIGINS` | Yes | Allowed CORS origins (JSON array) |
| `DEBUG` | No | Enable debug mode (default: false) |
| `LOG_LEVEL` | No | Logging level (default: INFO) |

## Scaling

- **Horizontal**: Add more Celery workers for background tasks
- **Vertical**: Increase container resources for backend/frontend
- **Database**: Use read replicas for PostgreSQL
- **Caching**: Configure Redis cluster for high availability

## Monitoring

Recommended monitoring stack:
- **Prometheus** + **Grafana** for metrics
- **ELK Stack** or **Loki** for logs
- **Sentry** for error tracking
