"""
Main Resume Screen Agent: Orchestrates the entire screening process
"""

import logging
import os
import warnings
from pathlib import Path
from typing import List, Dict, Optional
from dotenv import load_dotenv

# Suppress noisy dependency logs (pypdf/cryptography, torch, Streamlit watcher)
logging.getLogger("torch").setLevel(logging.WARNING)
logging.getLogger("streamlit.watcher.local_sources_watcher").setLevel(logging.ERROR)
try:
    from cryptography.utils import CryptographyDeprecationWarning
    warnings.filterwarnings("ignore", category=CryptographyDeprecationWarning)
except ImportError:
    warnings.filterwarnings("ignore", message=".*ARC4.*")

from parser import ResumeParser
from rag_system import RAGSystem
from matcher import JobMatcher
from ranker import CandidateRanker


class ResumeScreenAgent:
    """Main agent for screening resumes against job descriptions"""
    
    def __init__(
        self,
        embedding_model: Optional[str] = None,
        vector_store_path: Optional[str] = None,
        collection_name: Optional[str] = None,
        openai_api_key: Optional[str] = None,
        skills_weight: Optional[float] = None,
        experience_weight: Optional[float] = None,
        education_weight: Optional[float] = None,
        keywords_weight: Optional[float] = None
    ):
        """
        Initialize the Resume Screen Agent
        
        Args:
            embedding_model: 'local' or 'openai' (defaults to env var or 'local')
            vector_store_path: Path for vector store (defaults to env var or './vector_store')
            collection_name: ChromaDB collection name (defaults to env var or 'resumes')
            openai_api_key: OpenAI API key (defaults to env var)
            skills_weight: Weight for skills scoring (defaults to env var or 0.4)
            experience_weight: Weight for experience scoring (defaults to env var or 0.3)
            education_weight: Weight for education scoring (defaults to env var or 0.2)
            keywords_weight: Weight for keywords scoring (defaults to env var or 0.1)
        """
        # Load environment variables
        load_dotenv()
        
        # Initialize components
        self.parser = ResumeParser()
        
        # Get configuration from args or env
        embedding_model = embedding_model or os.getenv("EMBEDDING_MODEL", "local")
        vector_store_path = vector_store_path or os.getenv("VECTOR_STORE_PATH", "./vector_store")
        collection_name = collection_name or os.getenv("CHROMA_COLLECTION_NAME", "resumes")
        openai_api_key = openai_api_key or os.getenv("OPENAI_API_KEY")
        
        self.rag_system = RAGSystem(
            embedding_model=embedding_model,
            vector_store_path=vector_store_path,
            collection_name=collection_name,
            openai_api_key=openai_api_key
        )
        
        self.matcher = JobMatcher()
        
        # Get scoring weights
        skills_weight = skills_weight or float(os.getenv("SKILLS_WEIGHT", "0.4"))
        experience_weight = experience_weight or float(os.getenv("EXPERIENCE_WEIGHT", "0.3"))
        education_weight = education_weight or float(os.getenv("EDUCATION_WEIGHT", "0.2"))
        keywords_weight = keywords_weight or float(os.getenv("KEYWORDS_WEIGHT", "0.1"))
        
        self.ranker = CandidateRanker(
            skills_weight=skills_weight,
            experience_weight=experience_weight,
            education_weight=education_weight,
            keywords_weight=keywords_weight
        )
        
        # Cache for indexed resumes
        self._resume_cache: Dict[str, Dict] = {}
    
    def index_resumes(self, resume_dir: str, recursive: bool = True) -> List[str]:
        """
        Index all resumes from a directory
        
        Args:
            resume_dir: Directory containing resume files
            recursive: Whether to search subdirectories
            
        Returns:
            List of indexed resume IDs
        """
        resume_dir = Path(resume_dir)
        if not resume_dir.exists():
            raise FileNotFoundError(f"Resume directory not found: {resume_dir}")
        
        # Find all resume files
        resume_files = []
        extensions = ['.pdf', '.docx']
        
        if recursive:
            for ext in extensions:
                resume_files.extend(resume_dir.rglob(f"*{ext}"))
        else:
            for ext in extensions:
                resume_files.extend(resume_dir.glob(f"*{ext}"))
        
        indexed_ids = []
        
        for resume_file in resume_files:
            try:
                # Parse resume
                resume_data = self.parser.parse(str(resume_file))
                
                # Index in vector store
                resume_id = self.rag_system.index_resume(resume_data)
                
                # Cache resume data
                self._resume_cache[resume_id] = resume_data
                
                indexed_ids.append(resume_id)
                
                print(f"✓ Indexed: {resume_data.get('name', 'Unknown')} ({resume_file.name})")
                
            except Exception as e:
                print(f"✗ Failed to index {resume_file.name}: {str(e)}")
                continue
        
        return indexed_ids
    
    def index_resume(self, resume_path: str) -> str:
        """
        Index a single resume
        
        Args:
            resume_path: Path to resume file
            
        Returns:
            Resume ID
        """
        resume_data = self.parser.parse(resume_path)
        resume_id = self.rag_system.index_resume(resume_data)
        self._resume_cache[resume_id] = resume_data
        return resume_id
    
    def screen_candidates(
        self,
        job_description: str,
        top_k: int = 10,
        min_score: float = 0.0
    ) -> List[Dict]:
        """
        Screen candidates against a job description
        
        Args:
            job_description: Full job description text
            top_k: Number of top candidates to return
            min_score: Minimum score threshold (0-1)
            
        Returns:
            List of ranked candidates with scores
        """
        # Extract job requirements
        job_requirements = self.matcher.extract_job_requirements(job_description)
        is_short_query = len(job_description.strip()) < 50 or len(job_description.split()) <= 4
        
        # Search for matching resumes using RAG
        search_results = self.rag_system.search(job_description, top_k=top_k * 2)  # Get more for filtering
        
        # Group results by resume_id
        resume_groups: Dict[str, List[Dict]] = {}
        semantic_scores: Dict[str, float] = {}
        
        for result in search_results:
            resume_id = result.get("metadata", {}).get("resume_id", result.get("id", ""))
            
            if not resume_id:
                continue
            
            # Extract resume_id from chunk_id if needed
            if "_chunk_" in resume_id:
                resume_id = resume_id.split("_chunk_")[0]
            
            if resume_id not in resume_groups:
                resume_groups[resume_id] = []
            
            resume_groups[resume_id].append(result)
            
            # Track best semantic score for this resume
            distance = result.get("distance", 1.0)
            similarity = max(0.0, 1.0 - distance)
            if resume_id not in semantic_scores or similarity > semantic_scores[resume_id]:
                semantic_scores[resume_id] = similarity
        
        # Prepare candidates for ranking
        candidates = []
        for resume_id, results in resume_groups.items():
            # Get resume data from cache or fetch
            if resume_id in self._resume_cache:
                resume_data = self._resume_cache[resume_id]
            else:
                # Try to get from vector store
                stored = self.rag_system.get_resume_by_id(resume_id)
                if stored and stored.get("metadata"):
                    # Reconstruct resume data from metadata
                    first_meta = stored["metadata"][0] if stored["metadata"] else {}
                    full_text = " ".join(stored.get("chunks", []))
                    
                    # Extract structured data from full_text using parser
                    # This is a fallback when cache is not available
                    try:
                        # Use parser's extraction methods to get skills, experience, education
                        skills = self.parser._extract_skills(full_text)
                        experience = self.parser._extract_experience(full_text)
                        education = self.parser._extract_education(full_text)
                    except Exception:
                        # If extraction fails, use empty lists (will rely on keyword/semantic matching)
                        skills = []
                        experience = []
                        education = []
                    
                    resume_data = {
                        "name": first_meta.get("name", "Unknown"),
                        "email": first_meta.get("email", ""),
                        "filename": first_meta.get("filename", ""),
                        "full_text": full_text,
                        "skills": skills,
                        "experience": experience,
                        "education": education
                    }
                else:
                    continue
            
            candidates.append({
                "resume_id": resume_id,
                "resume_data": resume_data,
                "search_results": results,
                "distance": min([r.get("distance", 1.0) for r in results])
            })
        
        # For short/keyword queries (e.g. "react"), always include ALL indexed resumes so we
        # can rank by skills/keywords even when RAG returns nothing or few results.
        candidate_ids = {c["resume_id"] for c in candidates}
        if is_short_query:
            for r in self.rag_system.list_all_resume_ids():
                resume_id = r["resume_id"]
                if resume_id not in candidate_ids:
                    resume_data = self.get_resume_details(resume_id)
                    if resume_data:
                        candidates.append({
                            "resume_id": resume_id,
                            "resume_data": resume_data,
                            "search_results": [],
                            "distance": 1.0
                        })
                        semantic_scores[resume_id] = 0.0
                        candidate_ids.add(resume_id)
        
        # Rank candidates
        ranked_candidates = self.ranker.rank_candidates(
            candidates,
            job_requirements,
            semantic_scores
        )
        
        # For short/keyword queries, rely on ranker's skills/keyword scores; don't require semantic.
        semantic_min = 0.0 if is_short_query else 0.1
        
        # Filter by minimum score and limit to top_k
        filtered_candidates = [
            c for c in ranked_candidates
            if c["score"] >= min_score
            and c.get("scores", {}).get("semantic", 0.0) >= semantic_min
        ]
        
        # For short queries: show only candidates who have at least one requested skill or keyword match
        has_skill_requirements = bool(job_requirements.get("required_skills") or job_requirements.get("keywords"))
        if is_short_query and has_skill_requirements:
            filtered_candidates = [
                c for c in filtered_candidates
                if c.get("scores", {}).get("skills", 0) > 0 or c.get("scores", {}).get("keywords", 0) > 0
            ]
        
        return filtered_candidates[:top_k]
    
    def list_all_resumes(self) -> List[Dict[str, str]]:
        """Get list of all indexed resumes"""
        return self.rag_system.list_all_resume_ids()
    
    def get_resume_details(self, resume_id: str) -> Optional[Dict]:
        """Get full details for a specific resume"""
        if resume_id in self._resume_cache:
            return self._resume_cache[resume_id]
        
        stored = self.rag_system.get_resume_by_id(resume_id)
        if stored:
            # Reconstruct full resume data
            first_meta = stored["metadata"][0] if stored.get("metadata") else {}
            full_text = " ".join(stored.get("chunks", []))
            
            # Extract structured data
            try:
                skills = self.parser._extract_skills(full_text)
                experience = self.parser._extract_experience(full_text)
                education = self.parser._extract_education(full_text)
            except Exception:
                skills = []
                experience = []
                education = []
            
            return {
                "name": first_meta.get("name", "Unknown"),
                "email": first_meta.get("email", ""),
                "filename": first_meta.get("filename", ""),
                "skills": skills,
                "experience": experience,
                "education": education,
                "full_text": full_text,
                "chunks": stored.get("chunks", []),
                "metadata": stored.get("metadata", [])
            }
        
        return None
    
    def delete_resume(self, resume_id: str):
        """Delete a resume from the index"""
        self.rag_system.delete_resume(resume_id)
        if resume_id in self._resume_cache:
            del self._resume_cache[resume_id]
