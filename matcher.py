"""
Job Description Matcher: Matches resumes against job descriptions
"""

import re
from typing import Dict, List, Set
from collections import Counter


class JobMatcher:
    """Match resumes against job descriptions"""
    
    def __init__(self):
        self.common_skills = self._load_common_skills()
    
    def _load_common_skills(self) -> Set[str]:
        """Load common technical skills for matching"""
        return {
            # Programming languages
            'python', 'java', 'javascript', 'typescript', 'c++', 'c#', 'go', 'rust', 'kotlin', 'swift',
            'php', 'ruby', 'scala', 'r', 'matlab', 'perl', 'bash', 'shell', 'powershell',
            
            # Web frameworks
            'react', 'angular', 'vue', 'next.js', 'nuxt', 'svelte',
            'node.js', 'express', 'django', 'flask', 'fastapi', 'spring', 'laravel', 'rails',
            
            # Cloud & DevOps
            'aws', 'azure', 'gcp', 'docker', 'kubernetes', 'terraform', 'ansible', 'jenkins',
            'github actions', 'gitlab ci', 'circleci', 'travis ci',
            
            # Databases
            'sql', 'mongodb', 'postgresql', 'mysql', 'redis', 'elasticsearch', 'cassandra',
            'dynamodb', 'oracle', 'sqlite',
            
            # ML/AI
            'machine learning', 'deep learning', 'tensorflow', 'pytorch', 'scikit-learn',
            'keras', 'opencv', 'numpy', 'pandas',
            
            # Tools & Methodologies
            'git', 'agile', 'scrum', 'ci/cd', 'microservices', 'rest api', 'graphql',
            'api development', 'test driven development', 'tdd'
        }
    
    def extract_job_requirements(self, job_description: str) -> Dict:
        """
        Extract requirements from job description
        
        Args:
            job_description: Full job description text
            
        Returns:
            Dictionary with extracted requirements
        """
        job_lower = job_description.lower()
        
        # Extract skills mentioned in job description
        required_skills = self._extract_skills_from_text(job_description)
        
        # Extract experience requirements (years)
        experience_years = self._extract_experience_requirement(job_description)
        
        # Extract education requirements
        education_requirements = self._extract_education_requirements(job_description)
        
        # Extract keywords
        keywords = self._extract_keywords(job_description)
        
        return {
            "required_skills": required_skills,
            "experience_years": experience_years,
            "education_requirements": education_requirements,
            "keywords": keywords,
            "full_text": job_description
        }
    
    def _extract_skills_from_text(self, text: str) -> List[str]:
        """Extract technical skills from text"""
        text_lower = text.lower()
        found_skills = []
        
        # Check against common skills
        for skill in self.common_skills:
            # Use word boundaries to avoid partial matches
            pattern = r'\b' + re.escape(skill) + r'\b'
            if re.search(pattern, text_lower, re.IGNORECASE):
                found_skills.append(skill)
        
        # Also look for skills section
        skills_section = self._extract_section(text, ['requirements', 'skills', 'qualifications', 'must have'])
        if skills_section:
            for skill in self.common_skills:
                pattern = r'\b' + re.escape(skill) + r'\b'
                if re.search(pattern, skills_section.lower(), re.IGNORECASE):
                    if skill not in found_skills:
                        found_skills.append(skill)
        
        return found_skills
    
    def _extract_experience_requirement(self, text: str) -> int:
        """Extract required years of experience"""
        # Patterns like "5+ years", "3-5 years", "minimum 2 years"
        patterns = [
            r'(\d+)\+?\s*years?\s*(?:of\s*)?(?:experience|exp)',
            r'minimum\s*(\d+)\s*years?',
            r'at\s*least\s*(\d+)\s*years?',
            r'(\d+)[-\s](\d+)\s*years?',  # Range like "3-5 years"
            r'(\d+)\+?\s*years?\s*(?:of\s*)?(?:teaching|working|professional)',  # "3+ years teaching"
        ]
        
        years_found = []
        for pattern in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            for match in matches:
                if isinstance(match, tuple):
                    # For range patterns, take the higher number
                    years_found.extend([int(m) for m in match if m.isdigit()])
                elif match.isdigit():
                    years_found.append(int(match))
        
        return max(years_found) if years_found else 0
    
    def _extract_education_requirements(self, text: str) -> List[str]:
        """Extract education requirements"""
        education_keywords = [
            'bachelor', "bachelor's", 'bs', 'bsc', 'ba',
            'master', "master's", 'ms', 'msc', 'ma', 'mba',
            'phd', 'doctorate', 'doctoral',
            'degree', 'diploma', 'certification'
        ]
        
        found_requirements = []
        text_lower = text.lower()
        
        for keyword in education_keywords:
            pattern = r'\b' + re.escape(keyword) + r'\b'
            if re.search(pattern, text_lower):
                found_requirements.append(keyword)
        
        return found_requirements
    
    def _extract_keywords(self, text: str) -> List[str]:
        """Extract important keywords from job description"""
        # Remove common stop words
        stop_words = {
            'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
            'of', 'with', 'by', 'from', 'as', 'is', 'are', 'was', 'were', 'be',
            'been', 'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will',
            'would', 'should', 'could', 'may', 'might', 'must', 'can', 'this',
            'that', 'these', 'those', 'we', 'you', 'they', 'he', 'she', 'it'
        }
        
        # Extract words (3+ characters, not stop words)
        words = re.findall(r'\b[a-z]{3,}\b', text.lower())
        keywords = [w for w in words if w not in stop_words]
        
        # Count frequency and return top keywords
        word_counts = Counter(keywords)
        top_keywords = [word for word, count in word_counts.most_common(20)]
        
        return top_keywords
    
    def _extract_section(self, text: str, section_names: List[str]) -> str:
        """Extract a specific section from text"""
        text_lower = text.lower()
        
        for section_name in section_names:
            pattern = rf'\b{re.escape(section_name)}\s*:?\s*\n?'
            match = re.search(pattern, text_lower)
            
            if match:
                start = match.end()
                # Find next section or end
                next_section = re.search(r'\n\s*[A-Z][A-Z\s]{3,}:?\s*\n', text[start:])
                end = start + (next_section.start() if next_section else len(text) - start)
                return text[start:end].strip()
        
        return ""
    
    def calculate_skill_match(self, resume_skills: List[str], required_skills: List[str]) -> float:
        """
        Calculate skill match score
        
        Args:
            resume_skills: Skills from resume
            required_skills: Skills required by job
            
        Returns:
            Match score between 0 and 1
        """
        if not required_skills:
            return 1.0  # No requirements = perfect match
        
        if not resume_skills:
            return 0.0
        
        resume_skills_lower = [s.lower() for s in resume_skills]
        required_skills_lower = [s.lower() for s in required_skills]
        
        # Count matches
        matches = sum(1 for skill in required_skills_lower if skill in resume_skills_lower)
        
        # Score = matches / total required
        return matches / len(required_skills) if required_skills else 0.0
    
    def calculate_keyword_match(self, resume_text: str, keywords: List[str]) -> float:
        """
        Calculate keyword match score
        
        Args:
            resume_text: Full resume text
            required_keywords: Keywords from job description
            
        Returns:
            Match score between 0 and 1
        """
        if not keywords:
            return 1.0
        
        resume_lower = resume_text.lower()
        matches = sum(1 for keyword in keywords if keyword.lower() in resume_lower)
        
        return matches / len(keywords) if keywords else 0.0
