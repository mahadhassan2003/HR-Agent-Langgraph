"""
LangGraph HR Agent Workflow - Part 3
Communication workflow nodes and main graph construction
"""

from hr_langgraph_workflow import HRAgentState, EMAIL, PASSWORD, SMTP_SERVER, SMTP_PORT, RESUME_DIR, LOGO_PATH
from typing import Dict, List
import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.application import MIMEApplication
import os
import json
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet
import re

class HRCommunicationNodes:
    """Communication workflow nodes for interviews, offers, and rejections"""

    @staticmethod
    def send_interview_invitation(email: str, candidate_name: str, position: str, 
                                date: str, time: str, location: str) -> Dict:
        """Send individual interview invitation"""
        try:
            smtp = smtplib.SMTP("smtp.gmail.com", 587)
            smtp.starttls()
            smtp.login("hassanmahad770@gmail.com", "eskp xilc cscm mkon")

            email_body = f"""
Dear {candidate_name},

We are pleased to inform you that you have been shortlisted for the {position} position at TechCorp.

We would like to invite you for an interview:

🗓️ Date: {date}
🕒 Time: {time}
📌 Location / Link: {location}

Please confirm your availability.

Best regards,
Hassan Mahad
"""
            msg = MIMEText(email_body)
            msg['Subject'] = f"Invitation to Interview for {position} at TechCorp"
            msg['From'] = "hassanmahad770@gmail.com"
            msg['To'] = email

            smtp.sendmail("hassanmahad770@gmail.com", email, msg.as_string())
            smtp.quit()

            logging.info(f"Interview invitation sent to {email} for {position}")
            return {"status": "success", "message": f"Interview invitation sent to {email}"}

        except Exception as e:
            error_msg = f"Error sending interview invitation to {email}: {e}"
            logging.error(error_msg)
            return {"status": "error", "message": error_msg}

    @staticmethod
    def send_bulk_interview_invitations(candidates: List[Dict], position: str = "Data Scientist",
                                      date: str = "July 25, 2025", time: str = "10:00 AM PKT",
                                      location: str = "https://zoom.us/j/1234567890") -> Dict:
        """Send interview invitations to multiple candidates"""
        try:
            smtp = smtplib.SMTP("smtp.gmail.com", 587)
            smtp.starttls()
            smtp.login("hassanmahad770@gmail.com", "eskp xilc cscm mkon")

            sent_count = 0
            failed_emails = []

            for candidate in candidates:
                try:
                    candidate_name = candidate.get("name", "Candidate")
                    candidate_email = candidate.get("email", "")

                    if not candidate_email:
                        continue

                    email_body = f"""
Dear {candidate_name},

We are pleased to inform you that you have been shortlisted for the {position} position at TechCorp.

We would like to invite you for an interview:

🗓️ Date: {date}
🕒 Time: {time}
📌 Location / Link: {location}

Please confirm your availability.

Best regards,
Hassan Mahad
"""
                    msg = MIMEText(email_body)
                    msg['Subject'] = f"Invitation to Interview for {position} at TechCorp"
                    msg['From'] = "hassanmahad770@gmail.com"
                    msg['To'] = candidate_email

                    smtp.sendmail("hassanmahad770@gmail.com", candidate_email, msg.as_string())
                    sent_count += 1
                    logging.info(f"Interview invitation sent to {candidate_email} for {position}")

                except Exception as e:
                    failed_emails.append(candidate_email)
                    logging.error(f"Error sending interview invitation to {candidate_email}: {e}")

            smtp.quit()

            result = {
                "status": "success",
                "message": f"Interview invitations sent to {sent_count} candidate(s)",
                "sent_count": sent_count
            }

            if failed_emails:
                result["failed_emails"] = failed_emails

            return result

        except Exception as e:
            error_msg = f"Error sending bulk interview invitations: {e}"
            logging.error(error_msg)
            return {"status": "error", "message": error_msg}

    @staticmethod
    def send_offer_letter(candidate_name: str, candidate_email: str, offer_details: Dict) -> Dict:
        """Generate and send offer letter"""
        try:
            # Validate offer details
            validated_details = {
                "position": offer_details.get("position", "Data Scientist"),
                "department": offer_details.get("department", "Data Science"),
                "start_date": HRCommunicationNodes._validate_date(offer_details.get("start_date")) or "August 1, 2025",
                "employment_type": offer_details.get("employment_type", "Full-time"),
                "location": offer_details.get("location", "Remote"),
                "monthly_salary": HRCommunicationNodes._validate_salary(offer_details.get("monthly_salary")) or "PKR 150,000",
                "benefits": offer_details.get("benefits", "Health insurance, 20 days paid leave, performance bonuses"),
                "acceptance_deadline": HRCommunicationNodes._validate_date(offer_details.get("acceptance_deadline")) or "July 30, 2025"
            }

            smtp = smtplib.SMTP("smtp.gmail.com", 587)
            smtp.starttls()
            smtp.login("hassanmahad770@gmail.com", "eskp xilc cscm mkon")

            offer_body = f"""
Dear {candidate_name},

We are pleased to offer you the position of {validated_details['position']} at TechCorp.

📄 Offer Details:
Position: {validated_details['position']}
Department: {validated_details['department']}
Start Date: {validated_details['start_date']}
Employment Type: {validated_details['employment_type']}
Location: {validated_details['location']}

💰 Compensation & Benefits:
Monthly Salary: {validated_details['monthly_salary']}
Other Benefits: {validated_details['benefits']}

Please find the attached offer letter. Confirm acceptance by {validated_details['acceptance_deadline']}.

Best regards,
Hassan Mahad
HR Manager
TechCorp
"""

            msg = MIMEMultipart()
            msg['Subject'] = "Job Offer from TechCorp"
            msg['From'] = "hassanmahad770@gmail.com"
            msg['To'] = candidate_email
            msg.attach(MIMEText(offer_body, 'plain'))

            # Generate PDF offer letter
            safe_candidate_name = candidate_name.replace(' ', '_').replace(',', '').replace('.', '')
            offer_pdf_path = os.path.join(RESUME_DIR, f"offer_letter_{safe_candidate_name}.pdf")

            if HRCommunicationNodes._generate_offer_letter_pdf(candidate_name, validated_details, offer_pdf_path):
                try:
                    with open(offer_pdf_path, 'rb') as f:
                        pdf_attachment = MIMEApplication(f.read(), _subtype='pdf')
                        pdf_attachment.add_header('Content-Disposition', 'attachment', 
                                                filename=f'offer_letter_{safe_candidate_name}.pdf')
                        msg.attach(pdf_attachment)
                except Exception as e:
                    logging.warning(f"Could not attach PDF: {e}")

            smtp.sendmail("hassanmahad770@gmail.com", candidate_email, msg.as_string())
            smtp.quit()

            logging.info(f"Offer letter sent to {candidate_email}")
            return {"status": "success", "message": f"Offer letter sent to {candidate_email}"}

        except Exception as e:
            error_msg = f"Error sending offer letter to {candidate_email}: {e}"
            logging.error(error_msg)
            return {"status": "error", "message": error_msg}

    @staticmethod
    def send_bulk_rejection_emails(candidates: List[Dict], position: str = "Data Scientist") -> Dict:
        """Send rejection emails to multiple candidates"""
        try:
            smtp = smtplib.SMTP("smtp.gmail.com", 587)
            smtp.starttls()
            smtp.login("hassanmahad770@gmail.com", "eskp xilc cscm mkon")

            sent_count = 0

            for candidate in candidates:
                try:
                    candidate_name = candidate.get("name", "Candidate")
                    candidate_email = candidate.get("email", "")

                    if not candidate_email:
                        continue

                    rejection_body = f"""
Dear {candidate_name},

Thank you for your interest in the {position} position at TechCorp and for taking the time to apply.

After careful consideration of all applications using our comprehensive evaluation criteria, we have decided to move forward with other candidates whose qualifications more closely match our current requirements.

We appreciate the time and effort you invested in the application process. We encourage you to continue monitoring our career opportunities as we frequently have new openings that might be a better fit for your skills and experience.

We wish you the best of luck in your job search and future career endeavors.

Best regards,
Hassan Mahad
HR Manager
TechCorp
"""
                    msg = MIMEText(rejection_body)
                    msg['Subject'] = f"Application Status Update - {position} Position at TechCorp"
                    msg['From'] = "hassanmahad770@gmail.com"
                    msg['To'] = candidate_email

                    smtp.sendmail("hassanmahad770@gmail.com", candidate["email"], msg.as_string())
                    sent_count += 1
                    logging.info(f"Rejection email sent to {candidate_email} for {position}")

                except Exception as e:
                    logging.error(f"Error sending rejection email to {candidate_email}: {e}")

            smtp.quit()
            return {"status": "success", "message": f"Rejection emails sent to {sent_count} candidate(s)", "sent_count": sent_count}

        except Exception as e:
            error_msg = f"Error sending rejection emails: {e}"
            logging.error(error_msg)
            return {"status": "error", "message": error_msg}

    @staticmethod
    def _validate_date(date_str):
        """Validate date format"""
        if not date_str:
            return None
        try:
            datetime.strptime(date_str, "%B %d, %Y")
            return date_str
        except ValueError:
            try:
                datetime.strptime(date_str, "%Y-%m-%d")
                return datetime.strptime(date_str, "%Y-%m-%d").strftime("%B %d, %Y")
            except ValueError:
                logging.warning(f"Invalid date format '{date_str}'. Using default.")
                return None

    @staticmethod
    def _validate_salary(salary_str):
        """Validate salary format"""
        if not salary_str:
            return None
        cleaned_salary = re.sub(r'[^\d.]', '', salary_str.replace(',', ''))
        try:
            salary = float(cleaned_salary)
            if salary <= 0:
                raise ValueError
            return salary_str
        except ValueError:
            logging.warning(f"Invalid salary format '{salary_str}'. Using default.")
            return None

    @staticmethod
    def _generate_offer_letter_pdf(candidate_name: str, offer_details: Dict, output_path: str) -> bool:
        """Generate offer letter PDF"""
        try:
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            doc = SimpleDocTemplate(output_path, pagesize=letter)
            styles = getSampleStyleSheet()
            normal = styles['Normal']
            heading = styles['Heading1']
            content = []

            # Add logo if exists
            if os.path.exists(LOGO_PATH):
                try:
                    logo = Image(LOGO_PATH, width=100, height=50)
                    logo.hAlign = 'CENTER'
                    content.append(logo)
                    content.append(Spacer(1, 12))
                except Exception as e:
                    logging.warning(f"Failed to add logo: {e}")

            content.extend([
                Paragraph("TechCorp Offer Letter", heading),
                Spacer(1, 12),
                Paragraph(f"Dear {candidate_name},", normal),
                Spacer(1, 12),
                Paragraph("We are pleased to offer you the position described below at TechCorp.", normal),
                Spacer(1, 12),
                Paragraph("Offer Details:", normal),
                Paragraph(f"Position: {offer_details['position']}", normal),
                Paragraph(f"Department: {offer_details['department']}", normal),
                Paragraph(f"Start Date: {offer_details['start_date']}", normal),
                Paragraph(f"Employment Type: {offer_details['employment_type']}", normal),
                Paragraph(f"Location: {offer_details['location']}", normal),
                Paragraph(f"Monthly Salary: {offer_details['monthly_salary']}", normal),
                Paragraph(f"Other Benefits: {offer_details['benefits']}", normal),
                Spacer(1, 12),
                Paragraph(f"Please confirm your acceptance by signing and returning this letter by {offer_details['acceptance_deadline']}.", normal),
                Spacer(1, 12),
                Paragraph("Best regards,", normal),
                Paragraph("Hassan Mahad", normal),
                Paragraph("HR Manager", normal),
                Paragraph("TechCorp", normal),
            ])

            doc.build(content)
            return os.path.exists(output_path)

        except Exception as e:
            logging.error(f"Error generating offer letter PDF: {e}")
            return False

# Load offer template function
def load_offer_template():
    """Load offer template from file"""
    default_template = {
        "position": "Data Scientist",
        "department": "Data Science",
        "start_date": "August 1, 2025",
        "employment_type": "Full-time",
        "location": "Remote",
        "monthly_salary": "PKR 150,000",
        "benefits": "Health insurance, 20 days paid leave, performance bonuses",
        "acceptance_deadline": "July 30, 2025"
    }

    template_file = "offer_template.json"
    if os.path.exists(template_file):
        try:
            with open(template_file, 'r') as f:
                return json.load(f)
        except Exception as e:
            logging.error(f"Error loading template file {template_file}: {e}")
    return default_template