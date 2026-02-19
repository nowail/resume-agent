"""
Resume Parser: Extracts text and structured information from resumes
Supports PDF and DOCX formats
"""

import os
import re
from typing import Dict, List, Optional
from pathlib import Path

try:
    import pdfplumber
    from pypdf import PdfReader
except ImportError:
    pdfplumber = None
    PdfReader = None

try:
    from docx import Document
except ImportError:
    Document = None


class ResumeParser:
    """Parse resumes from PDF and DOCX files"""
    
    def __init__(self):
        self.supported_formats = ['.pdf', '.docx']
    
    def parse(self, file_path: str) -> Dict:
        """
        Parse a resume file and extract structured information
        
        Args:
            file_path: Path to the resume file
            
        Returns:
            Dictionary with parsed resume data
        """
        file_path = Path(file_path)
        
        if not file_path.exists():
            raise FileNotFoundError(f"Resume file not found: {file_path}")
        
        ext = file_path.suffix.lower()
        
        if ext == '.pdf':
            return self._parse_pdf(file_path)
        elif ext == '.docx':
            return self._parse_docx(file_path)
        else:
            raise ValueError(f"Unsupported file format: {ext}. Supported: {self.supported_formats}")
    
    def _parse_pdf(self, file_path: Path) -> Dict:
        """Parse PDF resume"""
        text_content = []
        
        # Try pdfplumber first (better for tables and structured content)
        if pdfplumber:
            try:
                with pdfplumber.open(file_path) as pdf:
                    for page in pdf.pages:
                        text = page.extract_text()
                        if text:
                            text_content.append(text)
            except Exception:
                pass
        
        # Fallback to pypdf
        if not text_content and PdfReader:
            try:
                reader = PdfReader(file_path)
                for page in reader.pages:
                    text = page.extract_text()
                    if text:
                        text_content.append(text)
            except Exception:
                pass
        
        full_text = "\n".join(text_content)
        
        if not full_text.strip():
            raise ValueError(f"Could not extract text from PDF: {file_path}")
        
        return self._extract_structure(full_text, file_path.name)
    
    def _parse_docx(self, file_path: Path) -> Dict:
        """Parse DOCX resume"""
        if not Document:
            raise ImportError("python-docx is required for DOCX parsing. Install with: pip install python-docx")
        
        doc = Document(file_path)
        text_content = []
        
        for paragraph in doc.paragraphs:
            text_content.append(paragraph.text)
        
        # Also extract text from tables
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join([cell.text.strip() for cell in row.cells if cell.text.strip()])
                if row_text:
                    text_content.append(row_text)
        
        full_text = "\n".join(text_content)
        
        if not full_text.strip():
            raise ValueError(f"Could not extract text from DOCX: {file_path}")
        
        return self._extract_structure(full_text, file_path.name)
    
    def _extract_structure(self, text: str, filename: str) -> Dict:
        """
        Extract structured information from resume text
        
        Args:
            text: Full text content of the resume
            filename: Name of the resume file
            
        Returns:
            Dictionary with structured resume data
        """
        # Extract name (usually first line or after "Name:")
        name = self._extract_name(text, filename)
        
        # Extract email
        email = self._extract_email(text)
        
        # Extract phone
        phone = self._extract_phone(text)
        
        # Extract skills
        skills = self._extract_skills(text)
        
        # Extract experience
        experience = self._extract_experience(text)
        
        # Extract education
        education = self._extract_education(text)
        
        return {
            "name": name,
            "email": email,
            "phone": phone,
            "skills": skills,
            "experience": experience,
            "education": education,
            "full_text": text,
            "filename": filename
        }
    
    def _extract_name(self, text: str, filename: str) -> str:
        """Extract candidate name from resume"""
        lines = text.split('\n')
        
        # Check for "Name:" pattern
        for line in lines[:10]:  # Check first 10 lines
            if re.search(r'name\s*:', line, re.IGNORECASE):
                name = re.sub(r'name\s*:\s*', '', line, flags=re.IGNORECASE).strip()
                if name and len(name) > 2:
                    return name
        
        # Use first substantial line as name
        for line in lines[:5]:
            line = line.strip()
            if line and len(line) > 2 and len(line) < 50:
                # Skip common headers
                if not any(keyword in line.lower() for keyword in ['resume', 'cv', 'curriculum', 'phone', 'email', '@']):
                    return line
        
        # Fallback to filename
        return Path(filename).stem.replace('_', ' ').replace('-', ' ').title()
    
    def _extract_email(self, text: str) -> Optional[str]:
        """Extract email address"""
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        matches = re.findall(email_pattern, text)
        return matches[0] if matches else None
    
    def _extract_phone(self, text: str) -> Optional[str]:
        """Extract phone number"""
        phone_patterns = [
            r'\+?1?[-.\s]?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}',  # US format
            r'\+?\d{1,3}[-.\s]?\d{1,4}[-.\s]?\d{1,4}[-.\s]?\d{1,9}',  # International
        ]
        
        for pattern in phone_patterns:
            matches = re.findall(pattern, text)
            if matches:
                return matches[0]
        
        return None
    
    def _extract_skills(self, text: str) -> List[str]:
        """Extract skills from resume"""
        # Common skill keywords
        common_skills = [
            'python', 'java', 'javascript', 'typescript', 'c++', 'c#', 'go', 'rust',
            'react', 'angular', 'vue', 'node.js', 'django', 'flask', 'spring',
            'aws', 'azure', 'gcp', 'docker', 'kubernetes', 'terraform',
            'sql', 'mongodb', 'postgresql', 'mysql', 'redis',
            'machine learning', 'deep learning', 'tensorflow', 'pytorch',
            'agile', 'scrum', 'git', 'ci/cd', 'jenkins', 'github actions'
        ]
        
        text_lower = text.lower()
        found_skills = []
        
        for skill in common_skills:
            if skill in text_lower:
                found_skills.append(skill)
        
        # Also look for "Skills:" section
        skills_section = self._extract_section(text, ['skills', 'technical skills', 'core competencies'])
        if skills_section:
            # Extract words/phrases from skills section
            skill_words = re.findall(r'\b[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\b', skills_section)
            found_skills.extend([s.lower() for s in skill_words if len(s) > 2])
        
        return list(set(found_skills))  # Remove duplicates
    
    def _extract_experience(self, text: str) -> List[Dict]:
        """Extract work experience"""
        experience = []
        
        # Look for experience section
        exp_section = self._extract_section(text, ['experience', 'work experience', 'employment', 'professional experience'])
        
        if exp_section:
            # Try to extract job entries
            # Pattern: Job Title, Company, Date range
            lines = exp_section.split('\n')
            current_entry = {}
            
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                
                # Check for date patterns (years)
                year_match = re.search(r'(19|20)\d{2}', line)
                if year_match:
                    if current_entry:
                        experience.append(current_entry)
                    current_entry = {"description": line}
                elif current_entry:
                    current_entry["description"] += " " + line
        
        if current_entry:
            experience.append(current_entry)
        
        return experience
    
    def _extract_education(self, text: str) -> List[Dict]:
        """Extract education information"""
        education = []
        
        # Look for education section
        edu_section = self._extract_section(text, ['education', 'academic', 'qualifications'])
        
        if edu_section:
            lines = edu_section.split('\n')
            for line in lines:
                line = line.strip()
                if line and len(line) > 5:
                    # Look for degree patterns
                    degree_keywords = ['bachelor', 'master', 'phd', 'doctorate', 'degree', 'diploma', 'certificate']
                    if any(keyword in line.lower() for keyword in degree_keywords):
                        education.append({"description": line})
        
        return education
    
    def _extract_section(self, text: str, section_names: List[str]) -> Optional[str]:
        """Extract a specific section from resume text"""
        text_lower = text.lower()
        
        for section_name in section_names:
            # Find section header
            pattern = rf'\b{re.escape(section_name)}\s*:?\s*\n'
            match = re.search(pattern, text_lower)
            
            if match:
                start = match.end()
                # Find next major section (usually all caps or has colon)
                next_section = re.search(r'\n\s*[A-Z][A-Z\s]{3,}:?\s*\n', text[start:])
                end = start + (next_section.start() if next_section else len(text) - start)
                return text[start:end].strip()
        
        return None
