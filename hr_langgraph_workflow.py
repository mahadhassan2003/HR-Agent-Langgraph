"""
LangGraph-based HR Agent Workflow
Rewritten implementation of the HR Agent using LangGraph for better workflow management
"""

from typing import Dict, List, Optional, Any, TypedDict, Annotated
from langgraph.graph import StateGraph, END, START
from langgraph.graph.message import add_messages
from langchain_core.messages import BaseMessage
import imaplib
import email
from email.header import decode_header
from email.utils import parseaddr
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
from datetime import datetime, timedelta
from langchain_community.document_loaders import PyPDFLoader
from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_groq import ChatGroq
from fuzzywuzzy import process
import re
import json
import logging
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet
import spacy
import docx2txt
import time
import psycopg2

# Import existing configurations and classes
from database import db_manager

# Email and API configuration - hardcoded
EMAIL = "hassanmahad770@gmail.com"
PASSWORD = "eskp xilc cscm mkon"
IMAP_SERVER = "imap.gmail.com"
SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587
RESUME_DIR = "temp_resumes/"
TEMPLATE_FILE = "offer_template.json"
LOGO_PATH = "static/techcrop_logo.png"

# API keys - loaded from environment variables
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_API_KEY_KEYWORDS = os.getenv("GROQ_API_KEY_KEYWORDS")

# Load spaCy model
try:
    nlp = spacy.load("en_core_web_sm")
except OSError:
    nlp = None
    logging.warning("spaCy model not found. Using regex fallback only.")

class CandidateProfile:
    """Candidate profile class (same as original)"""
    def __init__(self):
        self.name = ""
        self.email = ""
        self.phone = ""
        self.location = ""
        self.skills = []
        self.experience_years = 0
        self.education = []
        self.certifications = []
        self.languages = []
        self.profile_completeness = 0.0
        self.raw_text = ""
        self.resume_id = None

    def to_dict(self):
        """Convert to dictionary for JSON serialization"""
        return {
            "name": self.name,
            "email": self.email,
            "phone": self.phone,
            "location": self.location,
            "skills": self.skills,
            "experience_years": self.experience_years,
            "education": self.education,
            "certifications": self.certifications,
            "languages": self.languages,
            "profile_completeness": self.profile_completeness,
            "raw_text": self.raw_text,
            "resume_id": self.resume_id
        }

class HRAgentState(TypedDict):
    """State management for HR Agent workflow"""
    # Input parameters
    job_description: str
    keywords: str
    required_frameworks: List[str]
    batch_size: int
    days: int
    top_candidates: int
    
    # Email processing state
    email_connection: Optional[Any]
    message_numbers: List[str]
    processed_emails: List[Dict]
    
    # Resume processing state
    candidate_profiles: List[Dict]  # Will store CandidateProfile.to_dict()
    resume_texts: List[str]
    resume_metadata: List[Dict]
    faiss_index: Optional[Any]
    
    # Scoring and ranking state
    scored_candidates: List[Dict]
    top_selected_candidates: List[Dict]
    rejected_candidates: List[Dict]
    
    # Communication state
    interview_invitations_sent: List[str]
    offer_letters_sent: List[str]
    rejection_emails_sent: List[str]
    
    # Workflow control
    errors: List[str]
    status: str
    processing_time: float
    total_emails_processed: int
    
    # Results for API response
    results: Dict[str, Any]

class HRWorkflowNodes:
    """Collection of workflow nodes for LangGraph"""
    
    @staticmethod
    def initialize_email_connection(state: HRAgentState) -> HRAgentState:
        """Initialize IMAP connection for email processing"""
        try:
            mail = imaplib.IMAP4_SSL("imap.gmail.com")
            mail.login("hassanmahad770@gmail.com", "eskp xilc cscm mkon")
            mail.select("inbox")
            
            state["email_connection"] = mail
            state["status"] = "email_connected"
            logging.info("Email connection established successfully")
            
        except Exception as e:
            error_msg = f"Error connecting to email server: {e}"
            state["errors"].append(error_msg)
            state["status"] = "email_connection_failed"
            logging.error(error_msg)
            
        return state
    
    @staticmethod
    def search_and_fetch_emails(state: HRAgentState) -> HRAgentState:
        """Search for and fetch resume emails"""
        if state["status"] == "email_connection_failed":
            return state
            
        try:
            mail = state["email_connection"]
            since_date = (datetime.now() - timedelta(days=state["days"])).strftime("%d-%b-%Y")
            
            _, message_numbers = mail.search(None, f'(SINCE "{since_date}" SUBJECT "Application")')
            message_numbers = message_numbers[0].split()
            
            state["message_numbers"] = [num.decode() if isinstance(num, bytes) else num for num in message_numbers]
            state["total_emails_processed"] = len(state["message_numbers"])
            state["status"] = "emails_found"
            
            logging.info(f"Found {len(state['message_numbers'])} emails from past {state['days']} days.")
            
        except Exception as e:
            error_msg = f"Error searching emails: {e}"
            state["errors"].append(error_msg)
            state["status"] = "email_search_failed"
            logging.error(error_msg)
            
        return state
    
    @staticmethod
    def extract_resume_attachments(state: HRAgentState) -> HRAgentState:
        """Extract resume attachments from emails"""
        if state["status"] in ["email_connection_failed", "email_search_failed"]:
            return state
            
        try:
            if not os.path.exists(RESUME_DIR):
                os.makedirs(RESUME_DIR)
                
            mail = state["email_connection"]
            processed_emails = []
            message_numbers = state["message_numbers"]
            batch_size = state["batch_size"]
            
            # Process emails in batches
            for i in range(0, len(message_numbers), batch_size):
                batch = message_numbers[i:i + batch_size]
                for num in batch:
                    try:
                        _, msg_data = mail.fetch(num, "(RFC822)")
                        email_message = email.message_from_bytes(msg_data[0][1])
                        subject, _ = decode_header(email_message["subject"])[0]
                        subject = subject.decode('utf-8', errors='ignore') if isinstance(subject, bytes) else subject
                        _, sender_email = parseaddr(email_message.get("from"))
                        
                        safe_sender = sender_email.replace('<', '_').replace('>', '_').replace(' ', '_').replace('@', '_').replace('.', '_')
                        
                        for part in email_message.walk():
                            if part.get_content_maintype() == "multipart":
                                continue
                            if part.get("Content-Disposition") is None:
                                continue
                                
                            filename = part.get_filename()
                            if filename and (filename.lower().endswith('.pdf') or filename.lower().endswith('.docx')):
                                filename = filename.replace(' ', '_').replace(',', '').replace('(', '').replace(')', '')
                                filepath = os.path.join(RESUME_DIR, f"resume_{safe_sender}_{num}.{filename.split('.')[-1]}")
                                
                                with open(filepath, 'wb') as f:
                                    f.write(part.get_payload(decode=True))
                                
                                processed_emails.append({
                                    "email": sender_email,
                                    "subject": subject,
                                    "filepath": filepath,
                                    "message_num": num
                                })
                                
                                logging.info(f"Saved resume: {filepath}")
                                break
                                
                    except Exception as e:
                        logging.error(f"Error processing email {num}: {e}")
                        continue
            
            state["processed_emails"] = processed_emails
            state["status"] = "attachments_extracted"
            
            # Close email connection
            if state["email_connection"]:
                state["email_connection"].logout()
                
        except Exception as e:
            error_msg = f"Error extracting attachments: {e}"
            state["errors"].append(error_msg)
            state["status"] = "attachment_extraction_failed"
            logging.error(error_msg)
            
        return state
    
    @staticmethod
    def process_resume_content(state: HRAgentState) -> HRAgentState:
        """Extract text content from resume files"""
        if state["status"] in ["email_connection_failed", "email_search_failed", "attachment_extraction_failed"]:
            return state
            
        try:
            resume_texts = []
            resume_metadata = []
            
            for email_data in state["processed_emails"]:
                filepath = email_data["filepath"]
                
                try:
                    if filepath.lower().endswith('.pdf'):
                        loader = PyPDFLoader(filepath)
                        docs = loader.load()
                        text = docs[0].page_content if docs else ""
                    elif filepath.lower().endswith('.docx'):
                        text = docx2txt.process(filepath)
                    else:
                        text = ""
                    
                    if text.strip():
                        resume_texts.append(text)
                        resume_metadata.append({
                            "email": email_data["email"],
                            "filepath": filepath,
                            "text_length": len(text)
                        })
                        
                except Exception as e:
                    logging.error(f"Error processing file {filepath}: {e}")
                    continue
            
            state["resume_texts"] = resume_texts
            state["resume_metadata"] = resume_metadata
            state["status"] = "content_extracted"
            
            logging.info(f"Successfully extracted content from {len(resume_texts)} resumes")
            
        except Exception as e:
            error_msg = f"Error processing resume content: {e}"
            state["errors"].append(error_msg)
            state["status"] = "content_extraction_failed"
            logging.error(error_msg)
            
        return state
    
    @staticmethod
    def extract_candidate_data(state: HRAgentState) -> HRAgentState:
        """Extract structured data from resumes using LLM, regex, and spaCy"""
        if state["status"] != "content_extracted":
            return state
            
        try:
            candidate_profiles = []
            
            for i, text in enumerate(state["resume_texts"]):
                sender_email = state["resume_metadata"][i]["email"]  # Email from which resume was sent
                
                # Create comprehensive profile using multiple extraction methods
                profile = HRWorkflowNodes._create_comprehensive_profile(text, sender_email)
                
                # Override the email with the sender's email to ensure we send replies to the correct address
                profile.email = sender_email
                
                candidate_profiles.append(profile.to_dict())
                
                # Store in database if available
                if db_manager.connection:
                    resume_id = db_manager.store_resume(
                        name=profile.name,
                        email=profile.email,
                        phone=profile.phone,
                        location=profile.location,
                        raw_text=profile.raw_text,
                        status='processed'
                    )
                    candidate_profiles[-1]["resume_id"] = resume_id
            
            state["candidate_profiles"] = candidate_profiles
            state["status"] = "data_extracted"
            
            logging.info(f"Successfully extracted data for {len(candidate_profiles)} candidates")
            
        except Exception as e:
            error_msg = f"Error extracting candidate data: {e}"
            state["errors"].append(error_msg)
            state["status"] = "data_extraction_failed"
            logging.error(error_msg)
            
        return state
    
    @staticmethod
    def _create_comprehensive_profile(text: str, email_addr: str) -> CandidateProfile:
        """Create comprehensive candidate profile using multiple extraction methods"""
        profile = CandidateProfile()
        profile.raw_text = text
        
        # Try LLM extraction first
        llm_data = HRWorkflowNodes._extract_candidate_data_with_llm(text)
        
        # Fallback to regex extraction
        regex_data = HRWorkflowNodes._extract_candidate_data_regex(text)
        
        # Fallback to spaCy extraction
        spacy_data = HRWorkflowNodes._extract_candidate_data_spacy(text) if nlp else {}
        
        # Merge data with priority: LLM > regex > spaCy > email_addr
        profile.name = llm_data.get("name") or regex_data.get("name") or spacy_data.get("name") or "Candidate"
        # Use sender email address instead of extracted email to ensure replies go to correct address
        profile.email = email_addr
        profile.phone = llm_data.get("phone") or regex_data.get("phone") or ""
        profile.location = llm_data.get("location") or regex_data.get("location") or spacy_data.get("location") or ""
        
        # Properly combine and deduplicate skills
        all_skills = []
        all_skills.extend(llm_data.get("skills", []))
        all_skills.extend(regex_data.get("skills", []))
        
        cleaned_skills = []
        seen_skills = set()
        for skill in all_skills:
            if skill and isinstance(skill, str):
                skill_clean = skill.strip().lower()
                if skill_clean and skill_clean not in seen_skills:
                    seen_skills.add(skill_clean)
                    cleaned_skills.append(skill.strip())
        
        profile.skills = cleaned_skills
        profile.experience_years = llm_data.get("experience_years") or regex_data.get("experience_years") or 0
        profile.education = llm_data.get("education", [])
        
        # Properly combine and deduplicate certifications
        all_certs = []
        all_certs.extend(llm_data.get("certifications", []))
        all_certs.extend(regex_data.get("certifications", []))
        
        cleaned_certs = []
        seen_certs = set()
        for cert in all_certs:
            if cert and isinstance(cert, str):
                cert_clean = cert.strip().lower()
                if cert_clean and cert_clean not in seen_certs:
                    seen_certs.add(cert_clean)
                    cleaned_certs.append(cert.strip())
        
        profile.certifications = cleaned_certs
        profile.languages = llm_data.get("languages", [])
        
        # Calculate profile completeness
        completeness_score = 0
        if profile.name and profile.name != "Candidate": completeness_score += 20
        if profile.email: completeness_score += 15
        if profile.phone: completeness_score += 10
        if profile.skills: completeness_score += 20
        if profile.experience_years > 0: completeness_score += 15
        if profile.education: completeness_score += 10
        if profile.certifications: completeness_score += 5
        if profile.languages: completeness_score += 5
        
        profile.profile_completeness = min(completeness_score / 100.0, 1.0)
        
        return profile
    
    @staticmethod
    def _extract_candidate_data_with_llm(text: str) -> Dict:
        """Extract structured candidate data using LLM"""
        try:
            llm = ChatGroq(model="llama-3.3-70b-versatile", api_key=GROQ_API_KEY)
            prompt = f"""
            Extract the following information from this resume text and return as JSON:
            {{
                "name": "Full name",
                "email": "Email address",
                "phone": "Phone number",
                "location": "City, Country or location",
                "skills": ["list of technical skills"],
                "experience_years": number (extract years of experience as integer),
                "education": [
                    {{
                        "degree": "Degree name",
                        "institution": "Institution name",
                        "year": "Graduation year"
                    }}
                ],
                "certifications": ["list of certifications"],
                "languages": ["programming languages and spoken languages"]
            }}

            Resume text:
            {text[:4000]}...

            Return only valid JSON, no additional text.
            """
            response = llm.invoke(prompt).content
            # Clean the response to extract JSON
            response = response.strip()
            if response.startswith("```json"):
                response = response[7:-3]
            elif response.startswith("```"):
                response = response[3:-3]

            return json.loads(response)
        except Exception as e:
            logging.warning(f"LLM extraction failed: {e}")
            return {}
    
    @staticmethod
    def _extract_candidate_data_regex(text: str) -> Dict:
        """Fallback extraction using regex patterns"""
        data = {
            "name": "",
            "email": "",
            "phone": "",
            "location": "",
            "skills": [],
            "experience_years": 0,
            "education": [],
            "certifications": [],
            "languages": []
        }

        # Extract email
        email_match = re.search(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', text)
        if email_match:
            data["email"] = email_match.group()

        # Extract phone
        phone_match = re.search(r'(\+?\d{1,4}?[-.\s]?\(?\d{1,3}?\)?[-.\s]?\d{1,4}[-.\s]?\d{1,4}[-.\s]?\d{1,9})', text)
        if phone_match:
            data["phone"] = phone_match.group()

        # Extract name (first line, typically)
        lines = text.split('\n')
        for line in lines[:5]:
            line = line.strip()
            if len(line.split()) >= 2 and not '@' in line and not any(char.isdigit() for char in line):
                data["name"] = line
                break

        # Extract experience years
        exp_patterns = [
            r'(\d+)\+?\s*years?\s*of\s*experience',
            r'(\d+)\+?\s*yrs?\s*experience',
            r'experience\s*[:\-]\s*(\d+)\+?\s*years?'
        ]
        for pattern in exp_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                data["experience_years"] = int(match.group(1))
                break

        # Extract skills
        skill_keywords = ['python', 'java', 'javascript', 'react', 'node', 'sql', 'mongodb',
                         'machine learning', 'tensorflow', 'pytorch', 'scikit-learn', 'pandas']
        found_skills = []
        for skill in skill_keywords:
            if skill.lower() in text.lower():
                found_skills.append(skill)
        data["skills"] = found_skills

        # Extract certifications
        cert_patterns = [
            r'certified?\s+[\w\s]+',
            r'certificate\s+in\s+[\w\s]+',
            r'certification\s*[:\-]\s*[\w\s]+'
        ]
        for pattern in cert_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            data["certifications"].extend([match.strip() for match in matches])

        return data
    
    @staticmethod
    def _extract_candidate_data_spacy(text: str) -> Dict:
        """Extract data using spaCy NLP"""
        if not nlp:
            return {}

        doc = nlp(text)
        data = {
            "name": "",
            "location": "",
            "skills": [],
            "languages": []
        }

        # Extract person names
        persons = [ent.text for ent in doc.ents if ent.label_ == "PERSON"]
        if persons:
            data["name"] = persons[0]

        # Extract locations
        locations = [ent.text for ent in doc.ents if ent.label_ in ["GPE", "LOC"]]
        if locations:
            data["location"] = locations[0]

        return data

# Continue in next part due to length limits...