"""
Streamlit Web Interface for Resume Screen Agent
"""
import logging
import warnings

# Suppress noisy logs before any heavy imports (pypdf/cryptography, torch, Streamlit watcher)
logging.getLogger("torch").setLevel(logging.WARNING)
logging.getLogger("streamlit.watcher").setLevel(logging.ERROR)
logging.getLogger("streamlit.watcher.local_sources_watcher").setLevel(logging.ERROR)
try:
    from cryptography.utils import CryptographyDeprecationWarning
    warnings.filterwarnings("ignore", category=CryptographyDeprecationWarning)
except ImportError:
    warnings.filterwarnings("ignore", message=".*ARC4.*")

import streamlit as st
import pandas as pd
from pathlib import Path
import json
import os

from agent import ResumeScreenAgent

# Default resume directory: project's resumes folder (works regardless of cwd)
_DEFAULT_RESUME_DIR = str(Path(__file__).resolve().parent / "resumes")


def main():
    st.set_page_config(
        page_title="AI-Powered Resume Screen Agent",
        page_icon="📄",
        layout="wide"
    )
    
    st.title("📄 AI-Powered Resume Screen Agent")
    st.markdown("A RAG-based system for matching resumes against job descriptions")
    
    # Initialize agent (cached)
    @st.cache_resource
    def get_agent():
        return ResumeScreenAgent()
    
    agent = get_agent()
    
    # Sidebar for configuration
    with st.sidebar:
        st.header("Configuration")
        
        st.subheader("Index Resumes")
        resume_dir = st.text_input("Resume Directory", value=_DEFAULT_RESUME_DIR)
        
        if st.button("Index Resumes"):
            path = Path(resume_dir).expanduser().resolve()
            if path.exists():
                with st.spinner("Indexing resumes..."):
                    try:
                        indexed = agent.index_resumes(str(path))
                        st.success(f"✓ Indexed {len(indexed)} resumes")
                        # Do not clear cache: the same agent must be reused so Screen Candidates
                        # sees the indexed resumes on the first click
                    except Exception as e:
                        st.error(f"Error: {str(e)}")
            else:
                st.error(f"Directory not found: {path}")
        
        st.divider()
        
        st.subheader("Scoring Weights")
        st.caption("Adjust weights for different matching criteria")
        
        skills_weight = st.slider("Skills Weight", 0.0, 1.0, 0.4, 0.1)
        experience_weight = st.slider("Experience Weight", 0.0, 1.0, 0.3, 0.1)
        education_weight = st.slider("Education Weight", 0.0, 1.0, 0.2, 0.1)
        keywords_weight = st.slider("Keywords Weight", 0.0, 1.0, 0.1, 0.1)
    
    # Main content area
    tab1, tab2 = st.tabs(["Screen Candidates", "Resume Details"])
    
    with tab1:
        st.header("Screen Candidates")
        
        # Job description input
        job_description = st.text_area(
            "Job Description",
            height=200,
            placeholder="Paste the job description here...",
            help="Enter the full job description to match against resumes"
        )
        
        col1, col2, col3 = st.columns(3)
        with col1:
            top_k = st.number_input("Top K Candidates", min_value=1, max_value=50, value=10)
        with col2:
            min_score = st.slider("Minimum Score", 0.0, 1.0, 0.0, 0.05)
        with col3:
            st.write("")  # Spacer
            screen_button = st.button("Screen Candidates", type="primary", use_container_width=True)
        
        if screen_button and job_description:
            with st.spinner("Screening candidates..."):
                try:
                    results = agent.screen_candidates(
                        job_description=job_description,
                        top_k=top_k,
                        min_score=min_score
                    )
                    
                    if results:
                        st.success(f"Found {len(results)} matching candidates")
                        
                        # Display results in a table
                        results_data = []
                        for i, candidate in enumerate(results, 1):
                            results_data.append({
                                "Rank": i,
                                "Name": candidate["name"],
                                "Email": candidate.get("email", "N/A"),
                                "Total Score": f"{candidate['score']:.2%}",
                                "Skills": f"{candidate['scores'].get('skills', 0):.2%}",
                                "Experience": f"{candidate['scores'].get('experience', 0):.2%}",
                                "Education": f"{candidate['scores'].get('education', 0):.2%}",
                                "Keywords": f"{candidate['scores'].get('keywords', 0):.2%}",
                                "Semantic": f"{candidate['scores'].get('semantic', 0):.2%}"
                            })
                        
                        df = pd.DataFrame(results_data)
                        st.dataframe(df, use_container_width=True, hide_index=True)
                        
                        # Detailed view
                        st.subheader("Detailed Results")
                        
                        for i, candidate in enumerate(results, 1):
                            with st.expander(f"{i}. {candidate['name']} - Score: {candidate['score']:.2%}"):
                                col1, col2 = st.columns(2)
                                
                                with col1:
                                    st.write("**Contact Information**")
                                    st.write(f"Email: {candidate.get('email', 'N/A')}")
                                    st.write(f"Phone: {candidate.get('phone', 'N/A')}")
                                
                                with col2:
                                    st.write("**Score Breakdown**")
                                    scores = candidate.get('scores', {})
                                    st.metric("Skills", f"{scores.get('skills', 0):.2%}")
                                    st.metric("Experience", f"{scores.get('experience', 0):.2%}")
                                    st.metric("Education", f"{scores.get('education', 0):.2%}")
                                    st.metric("Keywords", f"{scores.get('keywords', 0):.2%}")
                                    st.metric("Semantic", f"{scores.get('semantic', 0):.2%}")
                                
                                match_details = candidate.get('match_details', {})
                                if match_details.get('matched_skills'):
                                    st.write("**Matched Skills**")
                                    st.write(", ".join(match_details['matched_skills']))
                                
                                # Download button for individual result
                                result_json = json.dumps(candidate, indent=2, default=str)
                                st.download_button(
                                    label=f"Download {candidate['name']} Details",
                                    data=result_json,
                                    file_name=f"{candidate['name'].replace(' ', '_')}_details.json",
                                    mime="application/json",
                                    key=f"download_{i}"
                                )
                        
                        # Download all results
                        all_results_json = json.dumps(results, indent=2, default=str)
                        st.download_button(
                            label="Download All Results (JSON)",
                            data=all_results_json,
                            file_name="screening_results.json",
                            mime="application/json"
                        )
                    else:
                        indexed_count = len(agent.list_all_resumes())
                        if indexed_count == 0:
                            st.warning("No resumes indexed yet. Please click **Index Resumes** in the sidebar first (use the correct Resume Directory), then try screening again.")
                        else:
                            st.warning("No candidates found matching the criteria")
                
                except Exception as e:
                    st.error(f"Error screening candidates: {str(e)}")
        
        elif screen_button:
            st.warning("Please enter a job description")
    
    with tab2:
        st.header("Resume Details")
        
        # Get list of all indexed resumes
        try:
            all_resumes = agent.list_all_resumes()
            
            if all_resumes:
                # Search by name
                st.subheader("Search Resume")
                search_query = st.text_input(
                    "Search by name or email:",
                    help="Type a name or email to search for resumes",
                    key="resume_search"
                )
                
                # Filter resumes based on search
                filtered_resumes = all_resumes
                if search_query:
                    search_lower = search_query.lower()
                    filtered_resumes = [
                        r for r in all_resumes
                        if search_lower in r['name'].lower() or search_lower in r.get('email', '').lower()
                    ]
                
                if filtered_resumes:
                    st.caption(f"Found {len(filtered_resumes)} resume(s)")
                    
                    # Create a dropdown with filtered resume names
                    resume_options = {f"{r['name']} - {r.get('email', 'No email')}": r['resume_id'] for r in filtered_resumes}
                    selected_display = st.selectbox(
                        "Select a resume to view:",
                        options=list(resume_options.keys()),
                        help="Choose a resume from the list",
                        key="resume_selectbox"
                    )
                    
                    resume_id = resume_options[selected_display] if selected_display else None
                    
                    # Show resume ID for reference
                    if resume_id:
                        with st.expander("Resume ID (for reference)"):
                            st.code(resume_id, language=None)
                else:
                    st.warning(f"No resumes found matching '{search_query}'")
                    st.info("Available resumes:\n" + "\n".join([f"- {r['name']}" for r in all_resumes]))
                    resume_id = None
                
                # Also allow manual entry
                st.divider()
                st.caption("Or enter Resume ID manually:")
                manual_id = st.text_input("Resume ID", key="manual_resume_id", help="Enter the resume ID to view details")
                
                # Use manual ID if provided, otherwise use selected
                resume_id = manual_id if manual_id else resume_id
                
                if resume_id:
                    if st.button("Load Resume"):
                        try:
                            resume_details = agent.get_resume_details(resume_id)
                            
                            if resume_details:
                                st.success("Resume found")
                                
                                col1, col2 = st.columns(2)
                                with col1:
                                    st.write("**Name:**", resume_details.get("name", "Unknown"))
                                    st.write("**Email:**", resume_details.get("email", "N/A"))
                                    st.write("**Filename:**", resume_details.get("filename", "N/A"))
                                
                                with col2:
                                    if resume_details.get("skills"):
                                        st.write("**Skills:**")
                                        st.write(", ".join(resume_details["skills"][:10]))
                                
                                st.divider()
                                st.subheader("Full Resume Data")
                                st.json(resume_details)
                            else:
                                st.error("Resume not found")
                                st.info(f"Available resume IDs:\n" + "\n".join([f"- {r['resume_id']}" for r in all_resumes[:5]]))
                        
                        except Exception as e:
                            st.error(f"Error: {str(e)}")
            else:
                st.warning("No resumes indexed yet. Please index resumes first.")
                st.info("Go to the sidebar and click 'Index Resumes' to add resumes to the system.")
        
        except Exception as e:
            st.error(f"Error loading resume list: {str(e)}")
            # Fallback to manual entry
            resume_id = st.text_input("Resume ID", help="Enter the resume ID to view details")
            
            if resume_id:
                if st.button("Load Resume"):
                    try:
                        resume_details = agent.get_resume_details(resume_id)
                        
                        if resume_details:
                            st.success("Resume found")
                            st.subheader("Resume Information")
                            st.json(resume_details)
                        else:
                            st.error("Resume not found")
                    
                    except Exception as e:
                        st.error(f"Error: {str(e)}")


if __name__ == '__main__':
    main()
