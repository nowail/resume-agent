# AI-Powered Resume Screen Agent

A RAG-based (Retrieval-Augmented Generation) agent that reads resumes and matches them against job descriptions to rank candidates.

## Features

- **Resume Parsing**: Extracts text and structured information from PDF and DOCX resumes
- **RAG System**: Uses vector embeddings and retrieval to understand resume content
- **Job Matching**: Matches resumes against job descriptions using semantic similarity
- **Candidate Ranking**: Ranks candidates based on multiple factors (skills, experience, education, keywords)
- **Configurable Scoring**: Adjustable weights for different matching criteria

## Installation

1. Navigate to the project directory:
```bash
cd resume_agent
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Copy `.env.example` to `.env` and configure:
```bash
cp .env.example .env
```

4. Edit `.env` and add your OpenAI API key (optional - defaults to local embeddings)

## Usage

### Command Line Interface

```bash
# Index resumes from a directory
python -m cli index ./resumes

# Screen candidates against a job description
python -m cli screen --job-description "Software Engineer with 5+ years Python experience..."

# Or use the interactive CLI
python -m cli interactive
```

### Python API

```python
from resume_agent import ResumeScreenAgent

# Initialize the agent
agent = ResumeScreenAgent()

# Index resumes
agent.index_resumes("./resumes")

# Screen candidates
results = agent.screen_candidates(
    job_description="Software Engineer with Python, Django, and AWS experience...",
    top_k=10
)

# Print ranked results
for rank, candidate in enumerate(results, 1):
    print(f"{rank}. {candidate['name']} - Score: {candidate['score']:.2f}")
    print(f"   Matched Skills: {', '.join(candidate['match_details']['matched_skills'])}")
```

### Streamlit Web Interface

```bash
streamlit run app.py
```

## Project Structure

```
resume_agent/
├── __init__.py
├── agent.py           # Main agent interface
├── app.py             # Streamlit web interface
├── cli.py             # Command-line interface
├── parser.py          # Resume parsing utilities
├── rag_system.py      # RAG implementation with vector store
├── matcher.py         # Job description matching logic
├── ranker.py          # Candidate ranking system
├── requirements.txt
├── .env.example
└── README.md
```

## Configuration

Edit `.env` to customize:
- Embedding model (OpenAI or local)
- Vector store path
- Scoring weights for different criteria

## How It Works

1. **Resume Indexing**: Resumes are parsed and embedded into a vector database
2. **Job Description Processing**: Job descriptions are analyzed and embedded
3. **Semantic Matching**: Vector similarity search finds relevant resumes
4. **Multi-factor Ranking**: Candidates are scored on skills, experience, education, and keyword matches
5. **Results**: Ranked list of candidates with scores and match details

## Requirements

- Python 3.8+
- See `requirements.txt` for Python dependencies

## AWS deployment – tech stack

| Layer | Option A (simplest) | Option B (scalable) | Option C (DIY) |
|-------|---------------------|----------------------|----------------|
| **Compute** | AWS App Runner | ECS Fargate | EC2 (e.g. t3.small) |
| **Container** | Docker (this repo’s Dockerfile) | Same | Same |
| **Registry** | Amazon ECR | ECR | ECR |
| **Storage** | App Runner ephemeral + S3 for backups | EFS for `vector_store` + `resumes` | EBS volume or EFS |
| **Secrets** | App Runner env / Secrets Manager | Secrets Manager or SSM Parameter Store | Same |
| **Networking** | App Runner URL | ALB + ECS service | ALB + EC2 or Nginx |
| **CI/CD** | GitHub Actions → ECR → App Runner | CodePipeline or GitHub Actions → ECR → ECS | Same |

**Suggested for production:** ECS Fargate + EFS (persistent ChromaDB and resume files), Secrets Manager for `OPENAI_API_KEY`, ALB for HTTPS.

**Application stack:** Python 3.12, Streamlit, ChromaDB (file-backed), LangChain, sentence-transformers or OpenAI embeddings. No separate database required for the app; vector store is file-based (ChromaDB SQLite + vectors on disk).

**Docker:** Build and run with the project root as context; the image runs `streamlit run app.py` on port 8501.

## License

MIT
