
import logging
import psycopg2
import json
from typing import Dict, Any, Optional
from psycopg2.extras import RealDictCursor

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

class DatabaseManager:
    def __init__(self, dbname="TempResume", user="postgres", password="Mahad@6225425", host="localhost", port="5432"):
        self.dbname = dbname
        self.user = user
        self.password = password
        self.host = host
        self.port = port
        self.connection = None
        try:
            self.connection = psycopg2.connect(
                dbname=self.dbname,
                user=self.user,
                password=self.password,
                host=self.host,
                port=self.port
            )
            logging.info("Database connection established successfully.")
            # Test the connection
            cursor = self.connection.cursor()
            cursor.execute("SELECT 1")
            cursor.close()
        except Exception as e:
            logging.error(f"Error establishing database connection: {e}")
            self.connection = None

    def close_connection(self):
        if self.connection:
            self.connection.close()
            logging.info("Database connection closed.")

    def create_tables(self):
        """Create necessary database tables if they don't exist."""
        if not self.connection:
            logging.warning("Database connection not available. Skipping table creation.")
            return
        try:
            cursor = self.connection.cursor()
            create_table_sql = """
                CREATE TABLE IF NOT EXISTS temp_resumes (
                    id SERIAL PRIMARY KEY,
                    name VARCHAR(255),
                    email VARCHAR(255),
                    phone VARCHAR(50),
                    location VARCHAR(255),
                    raw_text TEXT,
                    status VARCHAR(50) DEFAULT 'pending',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """
            
            cursor.execute(create_table_sql)
            
            # Check if status column exists and add it if it doesn't
            cursor.execute("""
                SELECT column_name 
                FROM information_schema.columns 
                WHERE table_name='temp_resumes' AND column_name='status'
            """)
            
            if not cursor.fetchone():
                logging.info("Adding status column to existing temp_resumes table")
                cursor.execute("""
                    ALTER TABLE temp_resumes 
                    ADD COLUMN status VARCHAR(50) DEFAULT 'pending'
                """)
            
            self.connection.commit()
            cursor.close()
            logging.info("Tables created successfully or already exist.")
        except Exception as e:
            logging.error(f"Error creating tables: {e}")
            self.connection.rollback()

    def store_resume(self, name: str, email: str, phone: Optional[str] = None, 
                    location: Optional[str] = None, raw_text: Optional[str] = None, 
                    status: str = 'pending') -> Optional[int]:
        """Store resume data temporarily in the database"""
        if not self.connection:
            logging.warning("Database connection not available. Cannot store resume.")
            return None
        try:
            cursor = self.connection.cursor()
            cursor.execute("""
                INSERT INTO temp_resumes (name, email, phone, location, raw_text, status)
                VALUES (%s, %s, %s, %s, %s, %s) RETURNING id
            """, (name, email, phone, location, raw_text, status))

            resume_id = cursor.fetchone()[0]
            self.connection.commit()
            cursor.close()
            return resume_id

        except Exception as e:
            logging.error(f"Error storing resume: {e}")
            self.connection.rollback()
            return None

    def get_stored_resumes(self):
        """Get all stored resumes"""
        if not self.connection:
            logging.warning("Database connection not available. Returning empty list.")
            return []
        try:
            cursor = self.connection.cursor(cursor_factory=RealDictCursor)
            cursor.execute("SELECT * FROM temp_resumes ORDER BY created_at DESC")
            resumes = cursor.fetchall()
            cursor.close()
            return resumes
        except Exception as e:
            logging.error(f"Error getting resumes: {e}")
            return []

    def clear_old_resumes(self, days=30):
        """Clear resumes older than specified days"""
        if not self.connection:
            logging.warning("Database connection not available. Cannot clear resumes.")
            return 0
        try:
            cursor = self.connection.cursor()
            cursor.execute("""
                DELETE FROM temp_resumes 
                WHERE created_at < NOW() - INTERVAL '%s days'
            """, (days,))
            deleted_count = cursor.rowcount
            self.connection.commit()
            cursor.close()
            logging.info(f"Cleared {deleted_count} old resumes")
            return deleted_count
        except Exception as e:
            logging.error(f"Error clearing old resumes: {e}")
            self.connection.rollback()
            return 0

    def update_resume_status(self, resume_id: int, status: str) -> bool:
        """Update the status of a resume"""
        if not self.connection:
            logging.warning("Database connection not available. Cannot update resume status.")
            return False
        try:
            cursor = self.connection.cursor()
            cursor.execute("""
                UPDATE temp_resumes 
                SET status = %s 
                WHERE id = %s
            """, (status, resume_id))
            self.connection.commit()
            cursor.close()
            logging.info(f"Updated resume {resume_id} status to {status}")
            return True
        except Exception as e:
            logging.error(f"Error updating resume status: {e}")
            self.connection.rollback()
            return False

    def get_resumes_by_status(self, status: str):
        """Get resumes by status"""
        if not self.connection:
            logging.warning("Database connection not available. Returning empty list.")
            return []
        try:
            cursor = self.connection.cursor(cursor_factory=RealDictCursor)
            cursor.execute("SELECT * FROM temp_resumes WHERE status = %s ORDER BY created_at DESC", (status,))
            resumes = cursor.fetchall()
            cursor.close()
            return resumes
        except Exception as e:
            logging.error(f"Error getting resumes by status: {e}")
            return []

# Global database instance
db_manager = DatabaseManager(
    dbname="TempResume",
    user="postgres", 
    password="Mahad@6225425",
    host="localhost",
    port="5432"
)
