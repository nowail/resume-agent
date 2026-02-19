"""
Ranking System: Scores and ranks candidates based on multiple factors
"""

import re
from typing import Dict, List, Optional
from collections import defaultdict


class CandidateRanker:
    """Rank candidates based on multiple scoring factors"""
    
    def __init__(
        self,
        skills_weight: float = 0.4,
        experience_weight: float = 0.3,
        education_weight: float = 0.2,
        keywords_weight: float = 0.1
    ):
        """
        Initialize ranker with scoring weights
        
        Args:
            skills_weight: Weight for skills matching (0-1)
            experience_weight: Weight for experience matching (0-1)
            education_weight: Weight for education matching (0-1)
            keywords_weight: Weight for keyword matching (0-1)
        """
        self.skills_weight = skills_weight
        self.experience_weight = experience_weight
        self.education_weight = education_weight
        self.keywords_weight = keywords_weight
        
        # Normalize weights to sum to 1
        total_weight = skills_weight + experience_weight + education_weight + keywords_weight
        if total_weight > 0:
            self.skills_weight /= total_weight
            self.experience_weight /= total_weight
            self.education_weight /= total_weight
            self.keywords_weight /= total_weight
    
    def rank_candidates(
        self,
        candidates: List[Dict],
        job_requirements: Dict,
        semantic_scores: Optional[Dict[str, float]] = None
    ) -> List[Dict]:
        """
        Rank candidates based on job requirements
        
        Args:
            candidates: List of candidate resume data with RAG search results
            job_requirements: Extracted job requirements from JobMatcher
            semantic_scores: Optional dictionary mapping resume_id to semantic similarity score
            
        Returns:
            List of candidates sorted by score (highest first)
        """
        scored_candidates = []
        
        for candidate in candidates:
            resume_data = candidate.get("resume_data", {})
            resume_id = candidate.get("resume_id", "")
            
            # Calculate individual scores
            skills_score = self._calculate_skills_score(
                resume_data.get("skills", []),
                job_requirements.get("required_skills", [])
            )
            
            experience_score = self._calculate_experience_score(
                resume_data.get("experience", []),
                resume_data.get("full_text", ""),
                job_requirements.get("experience_years", 0)
            )
            
            education_score = self._calculate_education_score(
                resume_data.get("education", []),
                resume_data.get("full_text", ""),
                job_requirements.get("education_requirements", [])
            )
            
            keywords_score = self._calculate_keywords_score(
                resume_data.get("full_text", ""),
                job_requirements.get("keywords", [])
            )
            
            # Get semantic similarity score (from RAG search)
            semantic_score = 0.0
            if semantic_scores and resume_id in semantic_scores:
                semantic_score = semantic_scores[resume_id]
            elif candidate.get("distance") is not None:
                # Convert distance to similarity
                # ChromaDB uses cosine distance (0 = identical, 2 = opposite)
                # For cosine similarity: similarity = 1 - (distance / 2)
                distance = candidate.get("distance", 2.0)
                # Normalize: distance 0-2 maps to similarity 1-0
                semantic_score = max(0.0, min(1.0, 1.0 - (distance / 2.0)))
            
            # Calculate weighted total score
            total_score = (
                self.skills_weight * skills_score +
                self.experience_weight * experience_score +
                self.education_weight * education_score +
                self.keywords_weight * keywords_score +
                0.2 * semantic_score  # Add semantic score with 20% weight
            )
            
            # Normalize to 0-1 range
            total_score = min(1.0, max(0.0, total_score))
            
            scored_candidates.append({
                "resume_id": resume_id,
                "name": resume_data.get("name", "Unknown"),
                "email": resume_data.get("email", ""),
                "phone": resume_data.get("phone", ""),
                "filename": resume_data.get("filename", ""),
                "score": total_score,
                "scores": {
                    "skills": skills_score,
                    "experience": experience_score,
                    "education": education_score,
                    "keywords": keywords_score,
                    "semantic": semantic_score
                },
                "resume_data": resume_data,
                "match_details": {
                    "matched_skills": self._get_matched_skills(
                        resume_data.get("skills", []),
                        job_requirements.get("required_skills", [])
                    ),
                    "experience_years": self._extract_experience_years(
                        resume_data.get("experience", []),
                        resume_data.get("full_text", "")
                    )
                }
            })
        
        # Sort by score (descending)
        scored_candidates.sort(key=lambda x: x["score"], reverse=True)
        
        return scored_candidates
    
    def _calculate_skills_score(
        self,
        resume_skills: List[str],
        required_skills: List[str]
    ) -> float:
        """Calculate skills matching score"""
        if not required_skills:
            return 0.0  # No requirements extracted = no skill match (rely on other factors)
        
        if not resume_skills:
            return 0.0
        
        resume_skills_lower = [s.lower() for s in resume_skills]
        required_skills_lower = [s.lower() for s in required_skills]
        
        # Count exact matches
        matches = sum(1 for skill in required_skills_lower if skill in resume_skills_lower)
        
        # Also check for partial matches (e.g., "python" matches "python developer")
        partial_matches = 0
        for req_skill in required_skills_lower:
            if req_skill not in resume_skills_lower:
                # Check if any resume skill contains the required skill
                for res_skill in resume_skills_lower:
                    if req_skill in res_skill or res_skill in req_skill:
                        partial_matches += 0.5
                        break
        
        total_score = (matches + partial_matches) / len(required_skills)
        return min(1.0, total_score)
    
    def _calculate_experience_score(
        self,
        experience: List[Dict],
        full_text: str,
        required_years: int
    ) -> float:
        """Calculate experience matching score"""
        if required_years == 0:
            return 0.5  # No requirement extracted = neutral score (0.5), not perfect match
        
        # Extract years of experience from resume
        resume_years = self._extract_experience_years(experience, full_text)
        
        if resume_years >= required_years:
            return 1.0  # Meets or exceeds requirement
        elif resume_years > 0:
            # Partial credit based on ratio
            return resume_years / required_years
        else:
            return 0.0
    
    def _extract_experience_years(
        self,
        experience: List[Dict],
        full_text: str
    ) -> int:
        """Extract total years of experience from resume"""
        # Look for year patterns in experience section
        years_found = []
        
        # Check experience descriptions
        for exp in experience:
            exp_text = exp.get("description", "")
            # Look for patterns like "5 years", "2018-2023" (5 years)
            year_patterns = [
                r'(\d+)\+?\s*years?',
                r'(\d+)[-\s](\d+)\s*years?',  # Range
                r'(19|20)\d{2}.*?(19|20)\d{2}',  # Date range
            ]
            
            for pattern in year_patterns:
                matches = re.findall(pattern, exp_text, re.IGNORECASE)
                for match in matches:
                    if isinstance(match, tuple):
                        if len(match) == 2:
                            # Date range - calculate years
                            try:
                                year1 = int(match[0])
                                year2 = int(match[1])
                                if 1900 <= year1 <= 2100 and 1900 <= year2 <= 2100:
                                    years_found.append(abs(year2 - year1))
                            except ValueError:
                                pass
                    elif match.isdigit():
                        years_found.append(int(match))
        
        # Also check full text for overall experience statements
        overall_patterns = [
            r'(\d+)\+?\s*years?\s*(?:of\s*)?(?:experience|exp)',
            r'(?:over|more\s*than)\s*(\d+)\s*years?',
        ]
        
        for pattern in overall_patterns:
            matches = re.findall(pattern, full_text, re.IGNORECASE)
            for match in matches:
                if match.isdigit():
                    years_found.append(int(match))
        
        # Return maximum years found (or sum if multiple roles)
        if years_found:
            # Could sum for multiple roles, but max is safer
            return max(years_found)
        
        # Fallback: estimate from number of experience entries
        if experience:
            return len(experience) * 2  # Rough estimate: 2 years per role
        
        return 0
    
    def _calculate_education_score(
        self,
        education: List[Dict],
        full_text: str,
        required_education: List[str]
    ) -> float:
        """Calculate education matching score"""
        if not required_education:
            return 1.0  # No requirement = perfect match
        
        # Check education section
        education_text = " ".join([edu.get("description", "") for edu in education]).lower()
        education_text += " " + full_text.lower()
        
        # Check if resume mentions required education
        matches = 0
        for req_edu in required_education:
            pattern = r'\b' + re.escape(req_edu.lower()) + r'\b'
            if re.search(pattern, education_text):
                matches += 1
        
        return matches / len(required_education) if required_education else 1.0
    
    def _calculate_keywords_score(
        self,
        resume_text: str,
        keywords: List[str]
    ) -> float:
        """Calculate keyword matching score"""
        if not keywords:
            return 1.0
        
        resume_lower = resume_text.lower()
        matches = sum(1 for keyword in keywords if keyword.lower() in resume_lower)
        
        return matches / len(keywords) if keywords else 0.0
    
    def _get_matched_skills(
        self,
        resume_skills: List[str],
        required_skills: List[str]
    ) -> List[str]:
        """Get list of skills that match between resume and requirements"""
        if not resume_skills or not required_skills:
            return []
        
        resume_skills_lower = [s.lower() for s in resume_skills]
        required_skills_lower = [s.lower() for s in required_skills]
        
        matched = []
        for skill in required_skills_lower:
            if skill in resume_skills_lower:
                # Get original case from resume
                idx = resume_skills_lower.index(skill)
                matched.append(resume_skills[idx])
        
        return matched
