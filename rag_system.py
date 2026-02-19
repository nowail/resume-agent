"""
RAG System: Vector store and embedding management for resume indexing
"""

import os
from typing import List, Dict, Optional
from pathlib import Path
import chromadb
from chromadb.config import Settings

try:
    # LangChain 0.2.x - use new dedicated packages
    from langchain_huggingface import HuggingFaceEmbeddings
    from langchain_chroma import Chroma
    from langchain_openai import OpenAIEmbeddings
    from langchain_text_splitters import RecursiveCharacterTextSplitter
except ImportError:
    # Fallback to deprecated community imports
    try:
        from langchain_community.embeddings import HuggingFaceEmbeddings
        from langchain_community.vectorstores import Chroma
        from langchain_openai import OpenAIEmbeddings
        from langchain_text_splitters import RecursiveCharacterTextSplitter
    except ImportError:
        # Fallback to older versions
        try:
            from langchain.embeddings import HuggingFaceEmbeddings
            from langchain_community.vectorstores import Chroma
            from langchain_openai import OpenAIEmbeddings
            from langchain.text_splitter import RecursiveCharacterTextSplitter
        except ImportError:
            try:
                from langchain.embeddings.huggingface import HuggingFaceEmbeddings
                from langchain.vectorstores import Chroma
                from langchain.embeddings.openai import OpenAIEmbeddings
                from langchain.text_splitter import RecursiveCharacterTextSplitter
            except ImportError:
                HuggingFaceEmbeddings = None
                Chroma = None
                OpenAIEmbeddings = None
                RecursiveCharacterTextSplitter = None

from sentence_transformers import SentenceTransformer


class RAGSystem:
    """RAG system for indexing and retrieving resumes"""
    
    def __init__(
        self,
        embedding_model: str = "local",
        vector_store_path: str = "./vector_store",
        collection_name: str = "resumes",
        openai_api_key: Optional[str] = None
    ):
        """
        Initialize RAG system
        
        Args:
            embedding_model: 'local' for sentence-transformers or 'openai' for OpenAI
            vector_store_path: Path to store vector database
            collection_name: Name of the ChromaDB collection
            openai_api_key: OpenAI API key (required if using OpenAI embeddings)
        """
        self.embedding_model_type = embedding_model
        self.vector_store_path = Path(vector_store_path)
        self.collection_name = collection_name
        self.openai_api_key = openai_api_key or os.getenv("OPENAI_API_KEY")
        
        # Initialize embeddings
        self.embeddings = self._initialize_embeddings()
        
        # Initialize vector store
        self.vector_store = self._initialize_vector_store()
        
        # Text splitter for chunking
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1000,
            chunk_overlap=200,
            length_function=len,
        ) if RecursiveCharacterTextSplitter else None
    
    def _initialize_embeddings(self):
        """Initialize embedding model"""
        if self.embedding_model_type == "openai":
            if not self.openai_api_key:
                raise ValueError("OpenAI API key required for OpenAI embeddings")
            if OpenAIEmbeddings:
                return OpenAIEmbeddings(openai_api_key=self.openai_api_key)
            else:
                raise ImportError("langchain-openai not installed. Install with: pip install langchain-openai")
        else:
            # Use local embeddings (sentence-transformers)
            if HuggingFaceEmbeddings:
                return HuggingFaceEmbeddings(
                    model_name="all-MiniLM-L6-v2"  # Lightweight, fast model
                )
            else:
                # Fallback to direct sentence-transformers
                return SentenceTransformer('all-MiniLM-L6-v2')
    
    def _initialize_vector_store(self):
        """Initialize ChromaDB vector store"""
        self.vector_store_path.mkdir(parents=True, exist_ok=True)
        
        if Chroma and isinstance(self.embeddings, (HuggingFaceEmbeddings, OpenAIEmbeddings)):
            # Use LangChain Chroma wrapper
            return Chroma(
                collection_name=self.collection_name,
                embedding_function=self.embeddings,
                persist_directory=str(self.vector_store_path),
            )
        else:
            # Use ChromaDB directly
            client = chromadb.PersistentClient(
                path=str(self.vector_store_path),
                settings=Settings(anonymized_telemetry=False)
            )
            
            # Get or create collection
            collection = client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"}
            )
            
            return collection
    
    def index_resume(self, resume_data: Dict, resume_id: Optional[str] = None) -> str:
        """
        Index a resume in the vector store
        
        Args:
            resume_data: Parsed resume data from ResumeParser
            resume_id: Optional unique ID for the resume
            
        Returns:
            ID of the indexed resume
        """
        if resume_id is None:
            resume_id = f"{resume_data.get('name', 'unknown')}_{resume_data.get('filename', 'resume')}"
            resume_id = resume_id.replace(' ', '_').replace('/', '_')
        
        # Prepare text for embedding
        text_content = self._prepare_resume_text(resume_data)
        
        # Split into chunks if using LangChain
        if self.text_splitter and Chroma:
            chunks = self.text_splitter.split_text(text_content)
        else:
            chunks = [text_content]  # Use full text as single chunk
        
        # Get embeddings
        if isinstance(self.embeddings, SentenceTransformer):
            # Direct sentence-transformers
            embeddings_list = self.embeddings.encode(chunks, convert_to_numpy=True).tolist()
            
            # Store in ChromaDB
            if isinstance(self.vector_store, chromadb.Collection):
                self.vector_store.add(
                    ids=[f"{resume_id}_chunk_{i}" for i in range(len(chunks))],
                    embeddings=embeddings_list,
                    documents=chunks,
                    metadatas=[{
                        "resume_id": resume_id,
                        "name": resume_data.get("name", "Unknown"),
                        "email": resume_data.get("email", ""),
                        "filename": resume_data.get("filename", ""),
                        "chunk_index": i
                    } for i in range(len(chunks))]
                )
        else:
            # LangChain Chroma
            if Chroma:
                self.vector_store.add_texts(
                    texts=chunks,
                    ids=[f"{resume_id}_chunk_{i}" for i in range(len(chunks))],
                    metadatas=[{
                        "resume_id": resume_id,
                        "name": resume_data.get("name", "Unknown"),
                        "email": resume_data.get("email", ""),
                        "filename": resume_data.get("filename", ""),
                        "chunk_index": i
                    } for i in range(len(chunks))]
                )
        
        return resume_id
    
    def _prepare_resume_text(self, resume_data: Dict) -> str:
        """Prepare resume text for embedding"""
        parts = []
        
        # Name
        if resume_data.get("name"):
            parts.append(f"Name: {resume_data['name']}")
        
        # Skills
        if resume_data.get("skills"):
            skills_text = ", ".join(resume_data["skills"])
            parts.append(f"Skills: {skills_text}")
        
        # Experience
        if resume_data.get("experience"):
            exp_text = " | ".join([exp.get("description", "") for exp in resume_data["experience"]])
            parts.append(f"Experience: {exp_text}")
        
        # Education
        if resume_data.get("education"):
            edu_text = " | ".join([edu.get("description", "") for edu in resume_data["education"]])
            parts.append(f"Education: {edu_text}")
        
        # Full text (for comprehensive matching)
        if resume_data.get("full_text"):
            parts.append(resume_data["full_text"])
        
        return "\n\n".join(parts)
    
    def search(self, query: str, top_k: int = 10) -> List[Dict]:
        """
        Search for resumes matching a query
        
        Args:
            query: Search query (typically job description)
            top_k: Number of results to return
            
        Returns:
            List of matching resume chunks with metadata
        """
        if isinstance(self.embeddings, SentenceTransformer):
            # Direct sentence-transformers search
            query_embedding = self.embeddings.encode(query, convert_to_numpy=True).tolist()
            
            if isinstance(self.vector_store, chromadb.Collection):
                results = self.vector_store.query(
                    query_embeddings=[query_embedding],
                    n_results=top_k
                )
                
                # Format results
                matches = []
                if results['ids'] and len(results['ids'][0]) > 0:
                    for i in range(len(results['ids'][0])):
                        matches.append({
                            "id": results['ids'][0][i],
                            "document": results['documents'][0][i] if results['documents'] else "",
                            "metadata": results['metadatas'][0][i] if results['metadatas'] else {},
                            "distance": results['distances'][0][i] if results['distances'] else 0.0
                        })
                
                return matches
        else:
            # LangChain Chroma search
            if Chroma:
                results = self.vector_store.similarity_search_with_score(
                    query,
                    k=top_k
                )
                
                matches = []
                for doc, score in results:
                    matches.append({
                        "id": doc.metadata.get("resume_id", ""),
                        "document": doc.page_content,
                        "metadata": doc.metadata,
                        "distance": float(score)
                    })
                
                return matches
        
        return []
    
    def get_resume_by_id(self, resume_id: str) -> Optional[Dict]:
        """Get all chunks for a specific resume"""
        if isinstance(self.vector_store, chromadb.Collection):
            results = self.vector_store.get(
                where={"resume_id": resume_id}
            )
            
            if results['ids']:
                return {
                    "chunks": results['documents'],
                    "metadata": results['metadatas']
                }
        else:
            # LangChain Chroma - access underlying collection
            try:
                # LangChain Chroma has a _collection attribute
                if hasattr(self.vector_store, '_collection'):
                    collection = self.vector_store._collection
                    results = collection.get(where={"resume_id": resume_id})
                    
                    if results['ids']:
                        return {
                            "chunks": results['documents'],
                            "metadata": results['metadatas']
                        }
                # Alternative: try to get via Chroma client
                elif hasattr(self.vector_store, 'client'):
                    # Get collection from client
                    collection = self.vector_store.client.get_collection(
                        name=self.collection_name
                    )
                    results = collection.get(where={"resume_id": resume_id})
                    
                    if results['ids']:
                        return {
                            "chunks": results['documents'],
                            "metadata": results['metadatas']
                        }
            except Exception as e:
                # If LangChain method fails, return None
                pass
        
        return None
    
    def list_all_resume_ids(self) -> List[Dict[str, str]]:
        """Get list of all resume IDs with their names"""
        resume_list = []
        
        if isinstance(self.vector_store, chromadb.Collection):
            # Get all documents
            all_docs = self.vector_store.get()
            
            # Extract unique resume IDs with names
            seen_ids = set()
            for i, metadata in enumerate(all_docs.get('metadatas', [])):
                if metadata and 'resume_id' in metadata:
                    resume_id = metadata['resume_id']
                    if resume_id not in seen_ids:
                        seen_ids.add(resume_id)
                        resume_list.append({
                            'resume_id': resume_id,
                            'name': metadata.get('name', 'Unknown'),
                            'email': metadata.get('email', '')
                        })
        else:
            # LangChain Chroma
            try:
                if hasattr(self.vector_store, '_collection'):
                    collection = self.vector_store._collection
                elif hasattr(self.vector_store, 'client'):
                    collection = self.vector_store.client.get_collection(name=self.collection_name)
                else:
                    return resume_list
                
                all_docs = collection.get()
                seen_ids = set()
                for i, metadata in enumerate(all_docs.get('metadatas', [])):
                    if metadata and 'resume_id' in metadata:
                        resume_id = metadata['resume_id']
                        if resume_id not in seen_ids:
                            seen_ids.add(resume_id)
                            resume_list.append({
                                'resume_id': resume_id,
                                'name': metadata.get('name', 'Unknown'),
                                'email': metadata.get('email', '')
                            })
            except Exception:
                pass
        
        return resume_list
    
    def delete_resume(self, resume_id: str):
        """Delete a resume from the vector store"""
        if isinstance(self.vector_store, chromadb.Collection):
            # Get all chunks for this resume
            results = self.vector_store.get(
                where={"resume_id": resume_id}
            )
            
            if results['ids']:
                self.vector_store.delete(ids=results['ids'])
        else:
            # LangChain Chroma - would need custom implementation
            pass
