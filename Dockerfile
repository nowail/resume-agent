# Resume Agent - Docker image for AWS (ECS Fargate / App Runner / EC2)
FROM python:3.12-slim

# System deps for PDF/image handling
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY setup.py README.md ./
COPY __init__.py agent.py app.py cli.py parser.py rag_system.py matcher.py ranker.py ./
RUN pip install -e .

# Directories for persistent data (mount EBS/EFS in production)
RUN mkdir -p /app/vector_store /app/resumes

ENV STREAMLIT_SERVER_PORT=8501
ENV STREAMLIT_SERVER_HEADLESS=true
EXPOSE 8501

# Run Streamlit (override CMD in ECS/App Runner if using EFS paths)
CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
