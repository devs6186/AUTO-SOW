# Auto-SOW Deployment Guide

This guide covers deployment options and best practices for Auto-SOW.

## Table of Contents

1. [Local Development](#local-development)
2. [Docker Deployment](#docker-deployment)
3. [Cloud Deployment](#cloud-deployment)
4. [Production Checklist](#production-checklist)
5. [Monitoring & Maintenance](#monitoring--maintenance)

## Local Development

### Prerequisites

- Python 3.11 or higher
- pip package manager
- OpenAI API key (or compatible)

### Setup

1. **Clone the repository**
```bash
git clone <repository-url>
cd autosow
```

2. **Create virtual environment**
```bash
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate.bat
```

3. **Install dependencies**
```bash
pip install -r requirements.txt
```

4. **Configure environment**
```bash
cp .env.example .env
# Edit .env and add your API key
```

5. **Run the application**
```bash
python main.py
```

The API will be available at `http://localhost:8000`

## Docker Deployment

### Build and Run

#### Using Docker Compose (Recommended)

```bash
# Build and start the container
docker-compose up -d

# View logs
docker-compose logs -f autosow

# Stop the container
docker-compose down
```

#### Using Docker CLI

```bash
# Build the image
docker build -t autosow:latest .

# Run the container
docker run -d \
  --name autosow \
  -p 8000:8000 \
  -e OPENAI_API_KEY=your-api-key \
  -e OPENAI_API_BASE=https://api.openai.com/v1 \
  -e OPENAI_MODEL=gpt-4o \
  -v $(pwd)/logs:/app/logs \
  autosow:latest
```

### Environment Variables

Required variables:
- `OPENAI_API_KEY` - Your OpenAI API key
- `OPENAI_API_BASE` - API base URL (default: https://api.openai.com/v1)
- `OPENAI_MODEL` - Model to use (default: gpt-4o)

Optional variables:
- `OPENAI_API_VERSION` - API version (for Azure)
- `LOG_LEVEL` - Logging level (default: INFO)

### Docker Compose Configuration

```yaml
version: '3.8'

services:
  autosow:
    build:
      context: .
      dockerfile: Dockerfile
    ports:
      - "8000:8000"
    environment:
      - OPENAI_API_KEY=${OPENAI_API_KEY}
      - OPENAI_API_BASE=${OPENAI_API_BASE}
      - OPENAI_MODEL=${OPENAI_MODEL}
    volumes:
      - ./logs:/app/logs
    restart: unless-stopped
```

## Cloud Deployment

### AWS Deployment

#### Option 1: AWS App Runner

1. **Push code to AWS CodeCommit or GitHub**

2. **Create App Runner service:**
   - Source: GitHub/CodeCommit
   - Build configuration: Managed
   - Runtime: Python 3.11
   - Start command: `uvicorn app.api:app --host 0.0.0.0 --port 8080`
   - Port: 8080

3. **Add environment variables:**
   - `OPENAI_API_KEY`
   - `OPENAI_API_BASE`
   - `OPENAI_MODEL`

#### Option 2: AWS ECS/Fargate

1. **Push Docker image to ECR:**
```bash
# Login to ECR
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin <account-id>.dkr.ecr.us-east-1.amazonaws.com

# Build image
docker build -t autosow .

# Tag image
docker tag autosow:latest <account-id>.dkr.ecr.us-east-1.amazonaws.com/autosow:latest

# Push image
docker push <account-id>.dkr.ecr.us-east-1.amazonaws.com/autosow:latest
```

2. **Create ECS task definition:**
```json
{
  "family": "autosow",
  "networkMode": "awsvpc",
  "requiresCompatibilities": ["FARGATE"],
  "cpu": "512",
  "memory": "1024",
  "containerDefinitions": [
    {
      "name": "autosow",
      "image": "<account-id>.dkr.ecr.us-east-1.amazonaws.com/autosow:latest",
      "portMappings": [
        {
          "containerPort": 8000,
          "protocol": "tcp"
        }
      ],
      "environment": [
        {
          "name": "OPENAI_API_KEY",
          "value": "your-key"
        }
      ],
      "logConfiguration": {
        "logDriver": "awslogs",
        "options": {
          "awslogs-group": "/ecs/autosow",
          "awslogs-region": "us-east-1",
          "awslogs-stream-prefix": "ecs"
        }
      }
    }
  ]
}
```

3. **Create ECS service and load balancer**

#### Option 3: AWS Lambda

Requires adaptation for serverless - contact support for implementation guide.

### Google Cloud Deployment

#### Cloud Run

```bash
# Build and push image
gcloud builds submit --tag gcr.io/PROJECT_ID/autosow

# Deploy to Cloud Run
gcloud run deploy autosow \
  --image gcr.io/PROJECT_ID/autosow \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars OPENAI_API_KEY=your-key,OPENAI_MODEL=gpt-4o
```

#### Google Cloud Run (YAML)

```yaml
apiVersion: serving.knative.dev/v1
kind: Service
metadata:
  name: autosow
spec:
  template:
    spec:
      containers:
        - image: gcr.io/PROJECT_ID/autosow
          ports:
            - containerPort: 8000
          env:
            - name: OPENAI_API_KEY
              value: "your-key"
```

### Azure Deployment

#### Azure Container Instances

```bash
# Create resource group
az group create --name autosow-rg --location eastus

# Create container
az container create \
  --resource-group autosow-rg \
  --name autosow \
  --image <image-name> \
  --dns-name-label autosow-unique \
  --ports 8000 \
  --environment-variables \
    OPENAI_API_KEY=your-key \
    OPENAI_MODEL=gpt-4o
```

#### Azure Container Apps

```bash
# Create container app
az containerapp create \
  --resource-group autosow-rg \
  --name autosow \
  --image <image-name> \
  --environment autosow-env \
  --target-port 8000 \
  --ingress external \
  --env-vars OPENAI_API_KEY=secretref:openai-key
```

### Kubernetes Deployment

#### Deployment YAML

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: autosow
spec:
  replicas: 3
  selector:
    matchLabels:
      app: autosow
  template:
    metadata:
      labels:
        app: autosow
    spec:
      containers:
        - name: autosow
          image: autosow:latest
          ports:
            - containerPort: 8000
          env:
            - name: OPENAI_API_KEY
              valueFrom:
                secretKeyRef:
                  name: autosow-secrets
                  key: openai-api-key
          resources:
            requests:
              memory: "512Mi"
              cpu: "250m"
            limits:
              memory: "1Gi"
              cpu: "500m"
          livenessProbe:
            httpGet:
              path: /health
              port: 8000
            initialDelaySeconds: 30
            periodSeconds: 10
          readinessProbe:
            httpGet:
              path: /health
              port: 8000
            initialDelaySeconds: 5
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: autosow
spec:
  selector:
    app: autosow
  ports:
    - port: 80
      targetPort: 8000
  type: LoadBalancer
---
apiVersion: v1
kind: Secret
metadata:
  name: autosow-secrets
type: Opaque
stringData:
  openai-api-key: "your-api-key"
```

#### Helm Chart

Create `helm/autosow/values.yaml`:

```yaml
replicaCount: 3

image:
  repository: autosow
  pullPolicy: IfNotPresent
  tag: "latest"

service:
  type: LoadBalancer
  port: 80

env:
  openaiApiKey: ""  # Set via --set or secrets
  openaiModel: "gpt-4o"
  logLevel: "INFO"

resources:
  limits:
    cpu: 500m
    memory: 1Gi
  requests:
    cpu: 250m
    memory: 512Mi
```

Install:
```bash
helm install autosow ./helm/autosow \
  --set env.openaiApiKey=your-key
```

## Production Checklist

### Security

- [ ] Use environment variables for sensitive data
- [ ] Restrict CORS origins (don't use `*` in production)
- [ ] Enable HTTPS/TLS
- [ ] Implement rate limiting
- [ ] Add API authentication (API keys, OAuth)
- [ ] Use secrets management (AWS Secrets Manager, etc.)
- [ ] Enable firewall rules
- [ ] Regular security updates

### Performance

- [ ] Configure appropriate instance size
- [ ] Enable auto-scaling
- [ ] Use load balancer
- [ ] Configure health checks
- [ ] Monitor response times
- [ ] Optimize LLM model choice
- [ ] Implement caching where appropriate

### Reliability

- [ ] Multiple replicas (min 2-3)
- [ ] Health checks configured
- [ ] Automatic restarts enabled
- [ ] Logging and monitoring
- [ ] Alert notifications
- [ ] Backup strategy (if using database)
- [ ] Disaster recovery plan

### Observability

- [ ] Structured logging
- [ ] Metrics collection (Prometheus, CloudWatch)
- [ ] Distributed tracing (if microservices)
- [ ] Log aggregation (ELK, CloudWatch Logs)
- [ ] Error tracking (Sentry, etc.)
- [ ] Performance monitoring
- [ ] Uptime monitoring

### Compliance

- [ ] Data retention policy
- [ ] Privacy policy
- [ ] Terms of service
- [ ] GDPR compliance (if applicable)
- [ ] SOC2 compliance (if applicable)
- [ ] Audit logging
- [ ] Data encryption at rest/transit

### Documentation

- [ ] API documentation updated
- [ ] Deployment guide
- [ ] Runbooks for incidents
- [ ] Architecture diagrams
- [ ] Contact information
- [ ] Change management process

## Monitoring & Maintenance

### Health Checks

**Endpoint:** `GET /health`

```bash
curl http://localhost:8000/health
# Response: {"status": "ok"}
```

### Log Monitoring

**Key Logs to Monitor:**

1. **Error logs:**
```bash
grep "ERROR" logs/app.log
```

2. **Failed requests:**
```bash
grep "status_code: [45]" logs/app.api.log
```

3. **Insufficient evidence warnings:**
```bash
grep "Insufficient evidence" logs/app.agent.log
```

### Metrics to Track

- Request rate (RPS)
- Response time (p50, p95, p99)
- Error rate
- LLM API latency
- Memory usage
- CPU usage
- Disk I/O

### Alerting

**Critical Alerts:**
- Error rate > 5%
- Response time > 10s
- Service down
- API quota exceeded
- Security breaches

**Warning Alerts:**
- Response time > 5s
- Memory usage > 80%
- API usage near quota

### Regular Maintenance

**Daily:**
- Review error logs
- Check alert notifications
- Verify service health

**Weekly:**
- Review performance metrics
- Check API usage/costs
- Update dependencies (if needed)

**Monthly:**
- Security audit
- Performance review
- Capacity planning
- Backup verification

**Quarterly:**
- Major dependency updates
- Architecture review
- Cost optimization
- Compliance review

### Troubleshooting

**High latency:**
1. Check LLM API response time
2. Review server resources
3. Check network connectivity
4. Consider model downgrade (faster but less accurate)

**High error rate:**
1. Check API key validity
2. Review LLM quota limits
3. Check input validation
4. Review application logs

**Service down:**
1. Check health endpoint
2. Review container logs
3. Verify resource allocation
4. Check dependencies

**Memory issues:**
1. Review memory usage patterns
2. Check for memory leaks
3. Increase memory allocation
4. Implement rate limiting

### Scaling

**Vertical Scaling:**
- Increase CPU/memory
- Better for smaller deployments
- Simpler to manage

**Horizontal Scaling:**
- Add more replicas
- Better for high availability
- Requires load balancer

**Recommended Configurations:**

**Small (10-100 req/day):**
- 1 instance, 512MB RAM, 0.5 CPU

**Medium (100-1000 req/day):**
- 2 instances, 1GB RAM, 1 CPU each

**Large (1000+ req/day):**
- 3+ instances, 2GB RAM, 1 CPU each
- Auto-scaling enabled
- Load balancer

## Cost Optimization

1. **Choose right model:** gpt-4o-mini for cost-sensitive use cases
2. **Optimize prompts:** Concise, focused prompts
3. **Batch processing:** Process multiple requests together
4. **Caching:** Cache repeated requests (if privacy allows)
5. **Right-sized instances:** Don't over-provision
6. **Spot instances:** Use spot instances for non-critical workloads

## Support & Contact

For issues or questions:
- Documentation: `/docs`
- API endpoint: `/docs` (Swagger UI)
- Health check: `/health`
- Logs: Check `logs/` directory
