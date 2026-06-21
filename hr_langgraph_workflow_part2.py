"""
LangGraph HR Agent Workflow - Part 2
Continuation of workflow nodes for scoring, ranking, and communication
"""

from hr_langgraph_workflow import HRAgentState, CandidateProfile, HRWorkflowNodes
from typing import Dict, List
import logging
from datetime import datetime
import os
import time
import json
import numpy as np

# Constants (assuming these are defined elsewhere or should be here)
GROQ_API_KEY_KEYWORDS = os.getenv("GROQ_API_KEY_KEYWORDS")

# Placeholder for database manager and other potential imports if not in hr_langgraph_workflow
try:
    from database import db_manager
except ImportError:
    logging.warning("Database manager not found. Database operations will be skipped.")
    # Define a mock db_manager if not available
    class MockDBManager:
        def __init__(self):
            self.connection = None
        def update_resume_status(self, resume_id, status):
            logging.info(f"MockDB: Updating status for resume {resume_id} to {status}")
    db_manager = MockDBManager()


# Import necessary modules
try:
    from langchain_community.vectorstores import FAISS
    from langchain_huggingface import HuggingFaceEmbeddings
    from langchain_groq import ChatGroq
    from fuzzywuzzy import process
except ImportError as e:
    logging.warning(f"Missing LangChain or fuzzywuzzy dependency: {e}. Some features may not work.")
    # Define dummy classes/functions if imports fail to prevent runtime errors
    class FAISS: pass
    class HuggingFaceEmbeddings: pass
    class ChatGroq: pass
    class process:
        @staticmethod
        def extractOne(*args, **kwargs): return None


class HRScoringNodes:
    """Extended workflow nodes for scoring, ranking, and communication"""

    @staticmethod
    def _convert_numpy_types(data):
        """Recursively convert numpy types to native Python types."""
        if isinstance(data, dict):
            return {k: HRScoringNodes._convert_numpy_types(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [HRScoringNodes._convert_numpy_types(item) for item in data]
        elif isinstance(data, np.ndarray):
            return data.tolist()
        elif isinstance(data, np.generic):
            return float(data) if np.issubdtype(data, np.number) else data.item()
        else:
            return data

    @staticmethod
    def build_vector_index(state: HRAgentState) -> HRAgentState:
        """Build FAISS vector index for semantic similarity"""
        if state.get("status") != "data_extracted":
            return state

        try:
            if not state.get("resume_texts"):
                state["status"] = "no_resumes_to_index"
                return state

            # Try to use HuggingFace embeddings if available, otherwise skip vector indexing
            try:
                embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
                vectorstore = FAISS.from_texts(state["resume_texts"], embeddings)

                state["faiss_index"] = vectorstore
                state["status"] = "vector_index_built"

                logging.info("FAISS vector index built successfully")

            except (ImportError, NameError) as ie:
                # Fallback: Skip vector indexing and proceed with other scoring methods
                logging.warning(f"Vector embeddings not available ({ie}), proceeding with alternative scoring")
                state["faiss_index"] = None
                state["status"] = "vector_index_skipped"

        except Exception as e:
            error_msg = f"Error building vector index: {e}"
            state.setdefault("errors", []).append(error_msg)
            # Don't fail the workflow - proceed without vector similarity
            state["faiss_index"] = None
            state["status"] = "vector_index_skipped"
            logging.warning(f"Vector index failed, proceeding without semantic similarity: {e}")

        return state

    @staticmethod
    def calculate_candidate_scores(state: HRAgentState) -> HRAgentState:
        """Calculate multi-dimensional scores for all candidates"""
        if state.get("status") not in ["vector_index_built", "no_resumes_to_index", "vector_index_skipped"]:
            return state

        try:
            scored_candidates = []
            job_description = state.get("job_description")
            required_frameworks = state.get("required_frameworks", [])
            candidate_profiles_dicts = state.get("candidate_profiles", [])
            resume_texts = state.get("resume_texts", [])
            faiss_index = state.get("faiss_index")

            for i, profile_dict in enumerate(candidate_profiles_dicts):
                # Convert dict back to CandidateProfile for processing
                profile = CandidateProfile()
                for key, value in profile_dict.items():
                    setattr(profile, key, value)

                # Calculate FAISS similarity if index exists
                faiss_similarity = 0.0
                if faiss_index and job_description and resume_texts:
                    try:
                        docs_and_scores = faiss_index.similarity_search_with_score(
                            job_description, k=len(resume_texts)
                        )
                        # Find the score for this specific resume
                        for doc, score in docs_and_scores:
                            if doc.page_content == resume_texts[i]:
                                faiss_similarity = score
                                break
                    except Exception as e:
                        logging.warning(f"FAISS similarity calculation failed: {e}")

                # Calculate advanced scores
                scores = HRScoringNodes._calculate_advanced_scores(
                    profile, job_description, required_frameworks, faiss_similarity
                )

                # Calculate final weighted score
                final_score = HRScoringNodes._calculate_final_score(scores)

                scored_candidate = {
                    "profile": profile_dict,
                    "scores": scores,
                    "final_score": final_score,
                    "faiss_similarity": faiss_similarity
                }

                scored_candidates.append(scored_candidate)

            # Sort candidates by final score (descending)
            scored_candidates = sorted(scored_candidates, key=lambda x: x["final_score"], reverse=True)

            # Convert numpy types to native Python types for JSON serialization
            scored_candidates = HRScoringNodes._convert_numpy_types(scored_candidates)

            state["scored_candidates"] = scored_candidates
            state["status"] = "candidates_scored"

            logging.info(f"Successfully scored {len(scored_candidates)} candidates")

        except Exception as e:
            error_msg = f"Error calculating candidate scores: {e}"
            state.setdefault("errors", []).append(error_msg)
            state["status"] = "scoring_failed"
            logging.error(error_msg)

        return state

    @staticmethod
    def rank_and_select_candidates(state: HRAgentState) -> HRAgentState:
        """Rank candidates and select top performers"""
        if state.get("status") != "candidates_scored":
            return state

        try:
            scored_candidates = state.get("scored_candidates", [])
            
            # Sort candidates by final score (descending) - already done in previous step, but good for safety
            sorted_candidates = sorted(
                scored_candidates, 
                key=lambda x: x["final_score"], 
                reverse=True
            )

            # Select top candidates
            top_count = min(state.get("top_candidates", 3), len(sorted_candidates)) # Default to top 3 if not specified
            top_selected = sorted_candidates[:top_count]
            rejected = sorted_candidates[top_count:]

            # Update database status for selected candidates
            if db_manager.connection:
                for candidate in top_selected:
                    resume_id = candidate.get("profile", {}).get("resume_id")
                    if resume_id:
                        db_manager.update_resume_status(resume_id, "selected")

                # Update database status for rejected candidates
                for candidate in rejected:
                    resume_id = candidate.get("profile", {}).get("resume_id")
                    if resume_id:
                        db_manager.update_resume_status(resume_id, "rejected")
            else:
                logging.warning("Database connection not available. Skipping resume status updates.")


            # Convert numpy types to native Python types for JSON serialization
            top_selected_converted = HRScoringNodes._convert_numpy_types(top_selected)
            rejected_converted = HRScoringNodes._convert_numpy_types(rejected)

            state["top_selected_candidates"] = top_selected_converted
            state["rejected_candidates"] = rejected_converted
            state["status"] = "candidates_ranked"

            logging.info(f"Selected {len(top_selected_converted)} top candidates, rejected {len(rejected_converted)}")

        except Exception as e:
            error_msg = f"Error ranking candidates: {e}"
            state.setdefault("errors", []).append(error_msg)
            state["status"] = "ranking_failed"
            logging.error(error_msg)

        return state

    @staticmethod
    def generate_explanation(state: HRAgentState) -> HRAgentState:
        """Generate AI explanation of the selection process"""
        if state.get("status") != "candidates_ranked":
            return state

        try:
            llm = ChatGroq(model="llama-3.3-70b-versatile", api_key=GROQ_API_KEY_KEYWORDS)

            # Prepare candidate summary for explanation
            top_candidates_summary = []
            top_selected_candidates = state.get("top_selected_candidates", [])
            
            for candidate in top_selected_candidates:
                profile = candidate.get("profile", {})
                scores = candidate.get("scores", {})

                summary = f"""
                Candidate: {profile.get('name', 'N/A')}
                Experience: {profile.get('experience_years', 'N/A')} years
                Skills: {', '.join(profile.get('skills', [])[:5])}
                Final Score: {candidate.get('final_score', 0.0):.2f}
                Key Strengths: Semantic Similarity ({scores.get('semantic_similarity', 0):.2f}), 
                Skills Match ({scores.get('skills_matching', 0):.2f}), 
                Experience ({scores.get('experience_level', 0):.2f})
                """
                top_candidates_summary.append(summary)

            prompt = f"""
            Analyze the following candidate selection results and provide a clear explanation of why these candidates were chosen.

            Job Requirements:
            {state.get('job_description', 'Not specified')}

            Required Frameworks: {', '.join(state.get('required_frameworks', []))}

            Selected Candidates:
            {chr(10).join(top_candidates_summary)}

            Explain in 2-3 paragraphs:
            1. The key factors that made these candidates stand out
            2. How they align with the job requirements
            3. The scoring methodology used (semantic similarity, skills matching, experience, education)

            Keep the explanation professional and data-driven.
            """

            explanation = llm.invoke(prompt).content

            # Store explanation in results
            state.setdefault("results", {})["explanation"] = explanation

            state["status"] = "explanation_generated"

        except Exception as e:
            error_msg = f"Error generating explanation: {e}"
            state.setdefault("errors", []).append(error_msg)
            logging.error(error_msg)
            # Don't fail the workflow for explanation errors
            state["status"] = "candidates_ranked" # Revert status to allow continuation if needed

        return state

    @staticmethod
    def prepare_final_results(state: HRAgentState) -> HRAgentState:
        """Prepare final results for API response"""
        try:
            processing_time = time.time() - state.get("processing_time", time.time())

            # Format top candidates for response
            candidates_data = []
            top_selected_candidates = state.get("top_selected_candidates", [])
            for candidate in top_selected_candidates:
                profile = candidate.get("profile", {})
                scores = candidate.get("scores", {})

                candidate_data = {
                    "name": profile.get("name", "Unknown"),
                    "email": profile.get("email", ""),
                    "phone": profile.get("phone", ""),
                    "location": profile.get("location", ""),
                    "skills": profile.get("skills", []),
                    "experience_years": profile.get("experience_years", 0),
                    "education": profile.get("education", []),
                    "certifications": profile.get("certifications", []),
                    "languages": profile.get("languages", []),
                    "final_score": round(candidate.get("final_score", 0.0), 3),
                    "semantic_similarity": round(scores.get("semantic_similarity", 0.0), 3),
                    "skills_matching": round(scores.get("skills_matching", 0.0), 3),
                    "experience_level": round(scores.get("experience_level", 0.0), 3),
                    "education_score": round(scores.get("education", 0.0), 3),  # Renamed to avoid conflict with profile education
                    "profile_completeness": round(scores.get("profile_completeness", 0.0), 3),
                    "bonus_factors": round(scores.get("bonus_factors", 0.0), 3),
                    # Additional fields for better frontend display
                    "skills_count": len(profile.get("skills", [])),
                    "certifications_count": len(profile.get("certifications", [])),
                    "education_count": len(profile.get("education", [])),
                    "profile_completeness_percentage": round(profile.get("profile_completeness", 0.0) * 100, 1)
                }
                candidates_data.append(candidate_data)

            # Format rejected candidates
            rejected_data = []
            rejected_candidates = state.get("rejected_candidates", [])
            for candidate in rejected_candidates:
                profile = candidate.get("profile", {})
                rejected_data.append({
                    "name": profile.get("name"),
                    "email": profile.get("email"),
                    "final_score": round(candidate.get("final_score", 0.0), 3)
                })

            state["results"] = {
                "status": "success",
                "candidates": candidates_data,
                "rejected_candidates": rejected_data,
                "total_processed": len(state.get("candidate_profiles", [])),
                "total_emails": state.get("total_emails_processed", 0),
                "processing_time": round(processing_time, 2),
                "explanation": state.get("results", {}).get("explanation", "Analysis completed successfully."),
                "errors": state.get("errors", None)
            }

            state["status"] = "completed"

        except Exception as e:
            error_msg = f"Error preparing final results: {e}"
            state.setdefault("errors", []).append(error_msg)
            state["status"] = "results_preparation_failed"
            logging.error(error_msg)

        return state

    @staticmethod
    def _calculate_advanced_scores(profile: CandidateProfile, job_description: str, required_frameworks: List[str], faiss_similarity: float) -> Dict[str, float]:
        """Calculate multi-dimensional scoring (same logic as original)"""
        scores = {}

        # 1. Semantic Similarity (30%) - from FAISS
        scores["semantic_similarity"] = min(1.0, 1 - (faiss_similarity / 2))  # Normalize FAISS distance

        # 2. Skills Matching (25%) with Fuzzy Logic
        required_skills_lower = [skill.lower().strip() for skill in required_frameworks]
        candidate_skills_lower = [skill.lower().strip() for skill in profile.skills]

        matched_skills = 0
        fuzzy_threshold = 80  # 80% similarity threshold

        for required_skill in required_skills_lower:
            # First check for exact/substring matches
            if any(required_skill in cs for cs in candidate_skills_lower):
                matched_skills += 1
            else:
                # Use fuzzy matching for partial matches
                best_match = process.extractOne(required_skill, candidate_skills_lower)
                if best_match and best_match[1] >= fuzzy_threshold:
                    matched_skills += (best_match[1] / 100.0)  # Weight by similarity score

        total_required = max(len(required_skills_lower), 1)
        scores["skills_matching"] = min(1.0, matched_skills / total_required)

        # 3. Experience Level (20%)
        if profile.experience_years >= 5:
            scores["experience_level"] = 1.0
        elif profile.experience_years >= 3:
            scores["experience_level"] = 0.8
        elif profile.experience_years >= 1:
            scores["experience_level"] = 0.6
        else:
            scores["experience_level"] = 0.3

        # 4. Education (15%)
        education_score = 0.0
        if profile.education:
            for edu in profile.education:
                degree = edu.get("degree", "").lower() if isinstance(edu, dict) else str(edu).lower()
                if any(term in degree for term in ["phd", "doctorate", "ph.d"]):
                    education_score = max(education_score, 1.0)
                elif any(term in degree for term in ["master", "ms", "mba", "m.sc"]):
                    education_score = max(education_score, 0.8)
                elif any(term in degree for term in ["bachelor", "bs", "ba", "b.sc", "b.tech"]):
                    education_score = max(education_score, 0.6)
                else:
                    education_score = max(education_score, 0.4)
        scores["education"] = education_score

        # 5. Profile Completeness (10%)
        scores["profile_completeness"] = profile.profile_completeness

        # 6. Bonus Factors
        bonus_score = 0.0
        text_lower = profile.raw_text.lower()

        # Certifications bonus
        if profile.certifications:
            bonus_score += 0.3

        # Premium institutions bonus
        premium_institutions = ["stanford", "mit", "harvard", "berkeley", "google", "microsoft", "amazon"]
        if any(inst in text_lower for inst in premium_institutions):
            bonus_score += 0.2

        # Programming languages diversity
        prog_languages = ["python", "java", "javascript", "c++", "r", "scala", "go"]
        lang_count = sum(1 for lang in prog_languages if lang in text_lower)
        if lang_count >= 3:
            bonus_score += 0.2
        elif lang_count >= 2:
            bonus_score += 0.1

        scores["bonus_factors"] = min(bonus_score, 0.5)  # Cap at 0.5

        return scores

    @staticmethod
    def _calculate_final_score(scores: Dict[str, float]) -> float:
        """Calculate weighted final score (same logic as original)"""
        weights = {
            "semantic_similarity": 0.30,
            "skills_matching": 0.25,
            "experience_level": 0.20,
            "education": 0.15,
            "profile_completeness": 0.10
        }

        weighted_score = sum(scores.get(key, 0.0) * weight for key, weight in weights.items())
        bonus = scores.get("bonus_factors", 0.0) * 0.1  # 10% bonus weight

        return min(weighted_score + bonus, 1.0)

# Placeholder for HRWorkflowNodes and HRAgentState if not imported correctly
try:
    from hr_langgraph_workflow import HRAgentState, CandidateProfile, HRWorkflowNodes
except ImportError:
    logging.warning("hr_langgraph_workflow not found. Using placeholder classes.")
    class HRAgentState(dict): pass
    class CandidateProfile:
        def __init__(self):
            self.name = ""
            self.email = ""
            self.phone = ""
            self.location = ""
            self.skills = []
            self.experience_years = 0
            self.education = []
            self.certifications = []
            self.raw_text = ""
            self.profile_completeness = 0.0
    # HRWorkflowNodes is assumed to be the class containing static methods
    # We'll use HRScoringNodes as the actual implementation class.
    class HRWorkflowNodes: pass # Placeholder