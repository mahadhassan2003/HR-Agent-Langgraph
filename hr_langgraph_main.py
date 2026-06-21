"""
LangGraph HR Agent Main Workflow
Complete workflow graph construction and execution
"""

from langgraph.graph import StateGraph, END, START
from hr_langgraph_workflow import HRAgentState, HRWorkflowNodes
from hr_langgraph_workflow_part2 import HRScoringNodes
from hr_langgraph_workflow_part3 import HRCommunicationNodes, load_offer_template
from langchain_groq import ChatGroq
import time
import logging
from typing import Dict, List, Any

class HRLangGraphWorkflow:
    """Main LangGraph workflow for HR Agent"""
    
    def __init__(self):
        self.workflow = None
        self.app = None
        self._build_workflow()
    
    def _build_workflow(self):
        """Build the complete LangGraph workflow"""
        # Create the workflow graph
        workflow = StateGraph(HRAgentState)
        
        # Add all workflow nodes
        workflow.add_node("initialize_email", HRWorkflowNodes.initialize_email_connection)
        workflow.add_node("search_emails", HRWorkflowNodes.search_and_fetch_emails)
        workflow.add_node("extract_attachments", HRWorkflowNodes.extract_resume_attachments)
        workflow.add_node("process_content", HRWorkflowNodes.process_resume_content)
        workflow.add_node("extract_data", HRWorkflowNodes.extract_candidate_data)
        workflow.add_node("build_index", HRScoringNodes.build_vector_index)
        workflow.add_node("score_candidates", HRScoringNodes.calculate_candidate_scores)
        workflow.add_node("rank_candidates", HRScoringNodes.rank_and_select_candidates)
        workflow.add_node("generate_explanation", HRScoringNodes.generate_explanation)
        workflow.add_node("prepare_results", HRScoringNodes.prepare_final_results)
        
        # Define the workflow edges
        workflow.add_edge(START, "initialize_email")
        workflow.add_edge("initialize_email", "search_emails")
        workflow.add_edge("search_emails", "extract_attachments")
        workflow.add_edge("extract_attachments", "process_content")
        workflow.add_edge("process_content", "extract_data")
        workflow.add_edge("extract_data", "build_index")
        workflow.add_edge("build_index", "score_candidates")
        workflow.add_edge("score_candidates", "rank_candidates")
        workflow.add_edge("rank_candidates", "generate_explanation")
        workflow.add_edge("generate_explanation", "prepare_results")
        workflow.add_edge("prepare_results", END)
        
        # Compile the workflow
        self.app = workflow.compile()
        self.workflow = workflow
    
    def process_resumes(self, job_description: str, keywords: str, required_frameworks: str,
                       batch_size: int = 100, days: int = 7, top_candidates: int = 2) -> Dict[str, Any]:
        """Execute the complete resume processing workflow"""
        try:
            # Parse required frameworks
            required_frameworks_list = [fw.strip().lower() for fw in required_frameworks.split(",")]
            
            # Initialize state
            initial_state = {
                "job_description": job_description,
                "keywords": keywords,
                "required_frameworks": required_frameworks_list,
                "batch_size": batch_size,
                "days": days,
                "top_candidates": top_candidates,
                "email_connection": None,
                "message_numbers": [],
                "processed_emails": [],
                "candidate_profiles": [],
                "resume_texts": [],
                "resume_metadata": [],
                "faiss_index": None,
                "scored_candidates": [],
                "top_selected_candidates": [],
                "rejected_candidates": [],
                "interview_invitations_sent": [],
                "offer_letters_sent": [],
                "rejection_emails_sent": [],
                "errors": [],
                "status": "initializing",
                "processing_time": time.time(),
                "total_emails_processed": 0,
                "results": {}
            }
            
            # Execute the workflow
            final_state = self.app.invoke(initial_state)
            
            return final_state.get("results", {"status": "error", "message": "No results generated"})
            
        except Exception as e:
            error_msg = f"Workflow execution error: {e}"
            logging.error(error_msg)
            return {"status": "error", "message": error_msg}
    
    def generate_keywords(self, job_description: str) -> Dict[str, Any]:
        """Generate keywords for job description using LLM"""
        try:
            llm = ChatGroq(model="llama-3.3-70b-versatile", api_key=os.getenv("GROQ_API_KEY_KEYWORDS"))
            prompt = f"""
            You are an HR expert. Based on the following job description, generate a list of 5-10 relevant keywords (comma-separated) that capture the essential skills, technologies, and qualifications needed for the role. Focus on specific, job-relevant terms, avoiding overly generic words like 'skills' or 'experience'. Do not include frameworks like TensorFlow or PyTorch unless explicitly mentioned.

            Job Description: {job_description}

            Example output: python, machine learning, data analysis, sql, statistics
            """
            response = llm.invoke(prompt).content
            keywords = response.strip()
            
            if not keywords or ',' not in keywords:
                logging.warning(f"Invalid keyword format returned by LLM: {keywords}")
                return {"status": "error", "message": "Failed to generate valid keywords"}
            
            logging.info(f"Generated keywords: {keywords}")
            return {"status": "success", "keywords": keywords}
            
        except Exception as e:
            error_msg = f"Error generating keywords: {e}"
            logging.error(error_msg)
            return {"status": "error", "message": error_msg}
    
    def send_interview_invitation(self, email: str, candidate_name: str, position: str = "Data Scientist",
                                 date: str = "July 25, 2025", time: str = "10:00 AM PKT",
                                 location: str = "https://zoom.us/j/1234567890") -> Dict[str, Any]:
        """Send individual interview invitation"""
        return HRCommunicationNodes.send_interview_invitation(
            email, candidate_name, position, date, time, location
        )
    
    def send_bulk_interview_invitations(self, candidates: List[Dict], position: str = "Data Scientist",
                                       date: str = "July 25, 2025", time: str = "10:00 AM PKT",
                                       location: str = "https://zoom.us/j/1234567890") -> Dict[str, Any]:
        """Send interview invitations to all selected candidates"""
        return HRCommunicationNodes.send_bulk_interview_invitations(
            candidates, position, date, time, location
        )
    
    def send_offer_letter(self, candidate_name: str, candidate_email: str,
                         position: str = "Data Scientist", department: str = "Data Science",
                         start_date: str = "August 1, 2025", employment_type: str = "Full-time",
                         location: str = "Remote", monthly_salary: str = "PKR 150,000",
                         benefits: str = "Health insurance, 20 days paid leave, performance bonuses",
                         acceptance_deadline: str = "July 30, 2025") -> Dict[str, Any]:
        """Generate and send offer letter"""
        offer_details = {
            "position": position,
            "department": department,
            "start_date": start_date,
            "employment_type": employment_type,
            "location": location,
            "monthly_salary": monthly_salary,
            "benefits": benefits,
            "acceptance_deadline": acceptance_deadline
        }
        
        return HRCommunicationNodes.send_offer_letter(candidate_name, candidate_email, offer_details)
    
    def send_rejection_emails(self, rejected_candidates: List[Dict], position: str = "Data Scientist") -> Dict[str, Any]:
        """Send rejection emails to rejected candidates"""
        return HRCommunicationNodes.send_bulk_rejection_emails(rejected_candidates, position)

# Global workflow instance
hr_workflow = HRLangGraphWorkflow()

# Utility functions for backward compatibility
def get_workflow_instance():
    """Get the global workflow instance"""
    return hr_workflow

def process_resumes_langgraph(job_description: str, keywords: str, required_frameworks: str,
                             batch_size: int = 100, days: int = 7, top_candidates: int = 2) -> Dict[str, Any]:
    """Process resumes using LangGraph workflow"""
    return hr_workflow.process_resumes(
        job_description, keywords, required_frameworks, batch_size, days, top_candidates
    )

def generate_keywords_langgraph(job_description: str) -> Dict[str, Any]:
    """Generate keywords using LangGraph workflow"""
    return hr_workflow.generate_keywords(job_description)

def send_interview_langgraph(email: str, candidate_name: str, position: str = "Data Scientist",
                            date: str = "July 25, 2025", time: str = "10:00 AM PKT",
                            location: str = "https://zoom.us/j/1234567890") -> Dict[str, Any]:
    """Send interview invitation using LangGraph workflow"""
    return hr_workflow.send_interview_invitation(email, candidate_name, position, date, time, location)

def send_bulk_interviews_langgraph(candidates: List[Dict], position: str = "Data Scientist") -> Dict[str, Any]:
    """Send bulk interview invitations using LangGraph workflow"""
    return hr_workflow.send_bulk_interview_invitations(candidates, position)

def send_offer_langgraph(candidate_name: str, candidate_email: str, **kwargs) -> Dict[str, Any]:
    """Send offer letter using LangGraph workflow"""
    return hr_workflow.send_offer_letter(candidate_name, candidate_email, **kwargs)

def send_rejections_langgraph(rejected_candidates: List[Dict], position: str = "Data Scientist") -> Dict[str, Any]:
    """Send rejection emails using LangGraph workflow"""
    return hr_workflow.send_rejection_emails(rejected_candidates, position)