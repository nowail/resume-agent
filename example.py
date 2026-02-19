"""
Example usage of the Resume Screen Agent
"""

from resume_agent import ResumeScreenAgent


def main():
    # Initialize the agent
    print("Initializing Resume Screen Agent...")
    agent = ResumeScreenAgent()
    
    # Example 1: Index resumes
    print("\n" + "="*80)
    print("Example 1: Indexing Resumes")
    print("="*80)
    
    resume_directory = "./resumes"  # Update this path to your resume directory
    print(f"Indexing resumes from: {resume_directory}")
    
    try:
        indexed_ids = agent.index_resumes(resume_directory)
        print(f"✓ Successfully indexed {len(indexed_ids)} resumes")
        print(f"Resume IDs: {indexed_ids[:5]}...")  # Show first 5
    except FileNotFoundError:
        print(f"⚠ Resume directory not found: {resume_directory}")
        print("Please update the 'resume_directory' variable with a valid path")
        return
    except Exception as e:
        print(f"✗ Error indexing resumes: {str(e)}")
        return
    
    # Example 2: Screen candidates
    print("\n" + "="*80)
    print("Example 2: Screening Candidates")
    print("="*80)
    
    job_description = """
    Software Engineer Position
    
    We are looking for an experienced Software Engineer with the following qualifications:
    
    Requirements:
    - 5+ years of experience in software development
    - Strong proficiency in Python and JavaScript
    - Experience with React and Node.js
    - Knowledge of AWS cloud services
    - Experience with Docker and Kubernetes
    - Bachelor's degree in Computer Science or related field
    - Strong problem-solving skills
    - Experience with Agile/Scrum methodologies
    
    Responsibilities:
    - Develop and maintain web applications
    - Design and implement scalable systems
    - Collaborate with cross-functional teams
    - Write clean, maintainable code
    """
    
    print("Screening candidates against job description...")
    print(f"Job: Software Engineer (5+ years, Python, JavaScript, React, AWS)")
    
    try:
        results = agent.screen_candidates(
            job_description=job_description,
            top_k=5,
            min_score=0.3
        )
        
        print(f"\n✓ Found {len(results)} matching candidates\n")
        
        # Display results
        for i, candidate in enumerate(results, 1):
            print(f"{i}. {candidate['name']}")
            print(f"   Email: {candidate.get('email', 'N/A')}")
            print(f"   Total Score: {candidate['score']:.2%}")
            print(f"   Score Breakdown:")
            scores = candidate.get('scores', {})
            print(f"     - Skills: {scores.get('skills', 0):.2%}")
            print(f"     - Experience: {scores.get('experience', 0):.2%}")
            print(f"     - Education: {scores.get('education', 0):.2%}")
            print(f"     - Keywords: {scores.get('keywords', 0):.2%}")
            print(f"     - Semantic: {scores.get('semantic', 0):.2%}")
            
            match_details = candidate.get('match_details', {})
            if match_details.get('matched_skills'):
                print(f"   Matched Skills: {', '.join(match_details['matched_skills'][:5])}")
            
            print()
    
    except Exception as e:
        print(f"✗ Error screening candidates: {str(e)}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
