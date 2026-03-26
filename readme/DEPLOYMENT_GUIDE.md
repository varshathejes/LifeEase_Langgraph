# Async Orchestrator - Deployment Guide

Complete step-by-step guide for deploying the async orchestrator system.

## 📋 Pre-Deployment Checklist

- [ ] Python 3.8+ installed
- [ ] All dependencies installed (`pip install -r requirements.txt`)
- [ ] Environment variables configured
- [ ] DeepInfra API key obtained
- [ ] Tests passing (`python test_async_orchestrator.py`)

## 🚀 Deployment Steps

### Step 1: Environment Setup

```bash
# Navigate to project directory
cd langgraph_version

# Create virtual environment (if not exists)
python -m venv .venv

# Activate virtual environment
# Windows:
.venv\Scripts\activate
# Linux/Mac:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Step 2: Configure Environment Variables

Create or update `.env` file:

```bash
# Required for async orchestrator
DEEPINFRA_API_KEY=your_deepinfra_api_key_here

# Existing keys
SARVAM_API_KEY=your_sarvam_key
MAPBOX_API_KEY=your_mapbox_key
OPENAI_API_KEY=your_openai_key
SECRET_KEY=your_secret_key

# Optional
LOG_LEVEL=INFO
```

**Get DeepInfra API Key:**
1. Visit https://deepinfra.com/
2. Sign up / Log in
3. Go to API Keys section
4. Create new API key
5. Copy and paste into `.env`

### Step 3: Run Tests

```bash
# Test async orchestrator
python test_async_orchestrator.py

# Expected output:
# ✅ TEST 1: Parallel Execution - PASSED
# ✅ TEST 2: Sequential Execution - PASSED
# ✅ TEST 3: Context Awareness - PASSED
# ✅ TEST 4: Error Handling - PASSED
# ✅ ALL TESTS PASSED
```

### Step 4: Choose Deployment Option

#### Option A: Replace Existing App (Recommended)

Use the new async orchestrator as the main application:

```bash
# Backup existing app
cp app_langgraph.py app_langgraph_backup.py

# Use async orchestrator app
python app_async_orchestrator.py
```

#### Option B: Parallel Deployment

Run both apps on different ports:

```bash
# Terminal 1: Original app
python app_langgraph.py  # Port 5000

# Terminal 2: Async orchestrator app
python app_async_orchestrator.py  # Port 5001 (modify in code)
```

#### Option C: Gradual Migration

Keep original endpoint and add new async endpoint:

```python
# In app_langgraph.py, add:
from async_orchestrator.orchestrator import AsyncOrchestrator, run_orchestrator_sync

@app.route("/process_text_async", methods=["POST"])
def process_text_async():
    # Use async orchestrator
    result = run_orchestrator_sync(...)
    return jsonify(result)
```

### Step 5: Start Application

```bash
# Development mode
python app_async_orchestrator.py

# Production mode (with Gunicorn)
gunicorn -w 4 -b 0.0.0.0:5000 app_async_orchestrator:app
```

### Step 6: Verify Deployment

```bash
# Test health endpoint
curl http://localhost:5000/health

# Expected response:
# {
#   "status": "ok",
#   "orchestrator_enabled": true
# }

# Test text processing
curl -X POST http://localhost:5000/process_text \
  -H "Content-Type: application/json" \
  -d '{"text": "What is the weather?"}'
```

## 🔧 Production Configuration

### Gunicorn Configuration

Create `gunicorn.conf.py`:

```python
# gunicorn.conf.py
import multiprocessing

# Server socket
bind = "0.0.0.0:5000"
backlog = 2048

# Worker processes
workers = multiprocessing.cpu_count() * 2 + 1
worker_class = "sync"
worker_connections = 1000
timeout = 60
keepalive = 5

# Logging
accesslog = "/var/log/gunicorn/access.log"
errorlog = "/var/log/gunicorn/error.log"
loglevel = "info"

# Process naming
proc_name = "async_orchestrator"

# Server mechanics
daemon = False
pidfile = "/var/run/gunicorn.pid"
user = None
group = None
tmp_upload_dir = None

# SSL (if needed)
# keyfile = "/path/to/key.pem"
# certfile = "/path/to/cert.pem"
```

Run with Gunicorn:

```bash
gunicorn -c gunicorn.conf.py app_async_orchestrator:app
```

### Systemd Service (Linux)

Create `/etc/systemd/system/async-orchestrator.service`:

```ini
[Unit]
Description=Async Orchestrator Service
After=network.target

[Service]
Type=notify
User=www-data
Group=www-data
WorkingDirectory=/path/to/langgraph_version
Environment="PATH=/path/to/langgraph_version/.venv/bin"
ExecStart=/path/to/langgraph_version/.venv/bin/gunicorn \
    -c gunicorn.conf.py \
    app_async_orchestrator:app
ExecReload=/bin/kill -s HUP $MAINPID
KillMode=mixed
TimeoutStopSec=5
PrivateTmp=true

[Install]
WantedBy=multi-user.target
```

Enable and start:

```bash
sudo systemctl enable async-orchestrator
sudo systemctl start async-orchestrator
sudo systemctl status async-orchestrator
```

### Nginx Configuration

Create `/etc/nginx/sites-available/async-orchestrator`:

```nginx
upstream async_orchestrator {
    server 127.0.0.1:5000;
}

server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://async_orchestrator;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # Timeouts
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }

    # Static files (if needed)
    location /static {
        alias /path/to/langgraph_version/static;
        expires 30d;
    }
}
```

Enable and restart:

```bash
sudo ln -s /etc/nginx/sites-available/async-orchestrator /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

## 📊 Monitoring

### Application Logging

```python
# In app_async_orchestrator.py
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("/var/log/orchestrator/app.log"),
        logging.StreamHandler()
    ]
)
```

### Performance Monitoring

```python
# Add timing middleware
import time
from flask import g

@app.before_request
def before_request():
    g.start_time = time.time()

@app.after_request
def after_request(response):
    if hasattr(g, 'start_time'):
        elapsed = time.time() - g.start_time
        logger.info(f"Request took {elapsed:.2f}s")
    return response
```

### Error Monitoring (Sentry)

```python
import sentry_sdk
from sentry_sdk.integrations.flask import FlaskIntegration

sentry_sdk.init(
    dsn="your_sentry_dsn",
    integrations=[FlaskIntegration()],
    traces_sample_rate=0.1
)
```

## 🔒 Security

### Environment Variables

```bash
# Never commit .env file
echo ".env" >> .gitignore

# Use secrets management in production
# AWS Secrets Manager, Azure Key Vault, etc.
```

### API Key Rotation

```bash
# Rotate DeepInfra API key regularly
# Update .env file
# Restart application
sudo systemctl restart async-orchestrator
```

### Rate Limiting

```python
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

limiter = Limiter(
    app,
    key_func=get_remote_address,
    default_limits=["100 per hour"]
)

@app.route("/process_text", methods=["POST"])
@limiter.limit("10 per minute")
def process_text():
    # ...
```

## 🐛 Troubleshooting

### Issue: "DEEPINFRA_API_KEY not found"

```bash
# Check .env file
cat .env | grep DEEPINFRA

# Verify environment variable
python -c "import os; print(os.getenv('DEEPINFRA_API_KEY'))"

# Set manually
export DEEPINFRA_API_KEY=your_key_here
```

### Issue: Orchestrator not initialized

```bash
# Check logs
tail -f /var/log/orchestrator/app.log

# Verify dependencies
pip list | grep -E "requests|asyncio"

# Test import
python -c "from async_orchestrator import AsyncOrchestrator; print('OK')"
```

### Issue: Slow response times

```bash
# Enable debug logging
export LOG_LEVEL=DEBUG

# Check execution type
# Should be "parallel" for independent queries

# Monitor agent execution times
# Check logs for timing information
```

### Issue: JSON parse errors

```bash
# Check DeepInfra API status
curl https://api.deepinfra.com/v1/openai/models

# Verify API key
curl -H "Authorization: Bearer $DEEPINFRA_API_KEY" \
  https://api.deepinfra.com/v1/openai/models

# Check LLM response format in logs
```

## 📈 Performance Tuning

### Optimize Worker Count

```python
# gunicorn.conf.py
import multiprocessing

# CPU-bound: workers = CPU cores
workers = multiprocessing.cpu_count()

# I/O-bound: workers = 2-4 × CPU cores
workers = multiprocessing.cpu_count() * 2 + 1
```

### Connection Pooling

```python
# Use session for HTTP requests
import requests

session = requests.Session()
adapter = requests.adapters.HTTPAdapter(
    pool_connections=10,
    pool_maxsize=20
)
session.mount('https://', adapter)
```

### Caching

```python
from functools import lru_cache

@lru_cache(maxsize=100)
def get_cached_classification(query_hash):
    """Cache intent classifications"""
    pass
```

## 🔄 Rollback Plan

If issues occur:

```bash
# Stop async orchestrator
sudo systemctl stop async-orchestrator

# Restore original app
cp app_langgraph_backup.py app_langgraph.py

# Start original app
python app_langgraph.py

# Or with systemd
sudo systemctl start langgraph-original
```

## ✅ Post-Deployment Checklist

- [ ] Application running without errors
- [ ] Health endpoint responding
- [ ] Test queries working
- [ ] Logs being written
- [ ] Monitoring configured
- [ ] Error tracking enabled
- [ ] Performance metrics collected
- [ ] Backup plan tested

## 📞 Support

For deployment issues:
- Check logs: `tail -f /var/log/orchestrator/app.log`
- Run tests: `python test_async_orchestrator.py`
- Enable debug: `export LOG_LEVEL=DEBUG`
- Review documentation: `async_orchestrator/README.md`

---

**Deployment Status:** Ready for Production ✅  
**Last Updated:** 2026-03-02
