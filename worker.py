import os
import logging
import time
from typing import Dict, Any
from datetime import datetime
import uuid

# Celery imports
from celery import Celery
from celery.signals import task_prerun, task_postrun, task_failure

# Database imports
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from main import Base, AnalysisJob, AnalysisResult, User

# CrewAI imports
from crewai import Crew, Process
from agents import (
    financial_analyst, 
    document_verifier, 
    investment_researcher, 
    risk_assessor, 
    market_analyst
)
from tasks import (
    document_verification,
    analyze_financial_document,
    market_context_analysis,
    investment_research,
    risk_assessment,
    compile_comprehensive_report
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Database Configuration
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://user:password@localhost:5432/financial_analyzer")
engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Redis Configuration
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# Celery Configuration
celery_app = Celery(
    "financial_analyzer",
    broker=REDIS_URL,
    backend=REDIS_URL,
)

celery_app.conf.update(
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    task_track_started=True,
    task_time_limit=30 * 60,  # 30 minutes
    task_soft_time_limit=25 * 60,  # 25 minutes
    worker_max_tasks_per_child=1000,
    worker_prefetch_multiplier=1,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
)

def get_db_session():
    """Get database session"""
    return SessionLocal()

def cleanup_file(file_path: str) -> None:
    """Clean up uploaded file"""
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
            logger.info(f"Cleaned up file: {file_path}")
    except Exception as e:
        logger.warning(f"Failed to cleanup file {file_path}: {e}")

def run_comprehensive_analysis(query: str, file_path: str) -> Dict[str, Any]:
    """Run comprehensive financial analysis using all agents and tasks"""
    try:
        logger.info("Starting comprehensive financial analysis")
        
        # Create comprehensive analysis crew
        financial_crew = Crew(
            agents=[
                document_verifier,
                financial_analyst,
                market_analyst,
                investment_researcher,
                risk_assessor
            ],
            tasks=[
                document_verification,
                analyze_financial_document,
                market_context_analysis,
                investment_research,
                risk_assessment,
                compile_comprehensive_report
            ],
            process=Process.sequential,
            verbose=True,
            memory=True,
            max_rpm=5
        )
        
        # Execute analysis
        inputs = {
            'query': query,
            'file_path': file_path
        }
        
        logger.info("Executing CrewAI analysis...")
        result = financial_crew.kickoff(inputs=inputs)
        
        logger.info("Analysis completed successfully")
        
        # Structure the response
        analysis_result = {
            'comprehensive_report': str(result),
            'analysis_type': 'comprehensive',
            'agents_used': len(financial_crew.agents),
            'tasks_completed': len(financial_crew.tasks),
            'file_analyzed': file_path,
            'status': 'completed',
            'processing_details': {
                'agents': [agent.role for agent in financial_crew.agents],
                'tasks': [task.description[:100] + "..." for task in financial_crew.tasks]
            }
        }
        
        return analysis_result
        
    except Exception as e:
        logger.error(f"Error in comprehensive analysis: {e}")
        return {
            'comprehensive_report': f"Analysis encountered an error: {str(e)}. Please try with a different document or contact support.",
            'analysis_type': 'error',
            'agents_used': 0,
            'tasks_completed': 0,
            'file_analyzed': file_path,
            'status': 'error',
            'error_details': str(e)
        }

def run_quick_analysis(query: str, file_path: str) -> Dict[str, Any]:
    """Run quick financial analysis with core agents only"""
    try:
        logger.info("Starting quick financial analysis")
        
        # Create quick analysis crew (fewer agents/tasks)
        financial_crew = Crew(
            agents=[document_verifier, financial_analyst],
            tasks=[document_verification, analyze_financial_document],
            process=Process.sequential,
            verbose=True,
            memory=True
        )
        
        # Execute analysis
        inputs = {
            'query': query,
            'file_path': file_path
        }
        
        result = financial_crew.kickoff(inputs=inputs)
        
        analysis_result = {
            'analysis_report': str(result),
            'analysis_type': 'quick',
            'agents_used': len(financial_crew.agents),
            'tasks_completed': len(financial_crew.tasks),
            'file_analyzed': file_path,
            'status': 'completed',
            'processing_details': {
                'agents': [agent.role for agent in financial_crew.agents],
                'tasks': [task.description[:100] + "..." for task in financial_crew.tasks]
            }
        }
        
        return analysis_result
        
    except Exception as e:
        logger.error(f"Error in quick analysis: {e}")
        return {
            'analysis_report': f"Quick analysis failed: {str(e)}",
            'analysis_type': 'error',
            'agents_used': 0,
            'tasks_completed': 0,
            'file_analyzed': file_path,
            'status': 'error',
            'error_details': str(e)
        }

@celery_app.task(bind=True, name='process_financial_analysis')
def process_financial_analysis(self, file_path: str, query: str, analysis_type: str, user_id: str = None):
    """
    Background task to process financial document analysis
    
    Args:
        file_path (str): Path to the uploaded document
        query (str): Analysis query from user
        analysis_type (str): Type of analysis ('comprehensive' or 'quick')
        user_id (str): Optional user ID
        
    Returns:
        Dict: Analysis results
    """
    task_id = self.request.id
    start_time = time.time()
    
    # Get database session
    db = get_db_session()
    
    try:
        logger.info(f"Starting analysis task {task_id} for file: {file_path}")
        
        # Update job status to processing
        job = db.query(AnalysisJob).filter(AnalysisJob.job_id == task_id).first()
        if job:
            job.status = "processing"
            job.started_at = datetime.utcnow()
            db.commit()
        
        # Update task progress
        self.update_state(state='PROGRESS', meta={'progress': 10, 'status': 'Starting analysis'})
        
        # Verify file exists
        if not os.path.exists(file_path):
            raise Exception(f"File not found: {file_path}")
        
        # Update progress
        self.update_state(state='PROGRESS', meta={'progress': 30, 'status': 'Running analysis'})
        
        # Run appropriate analysis
        if analysis_type == "comprehensive":
            analysis_result = run_comprehensive_analysis(query, file_path)
        elif analysis_type == "quick":
            analysis_result = run_quick_analysis(query, file_path)
        else:
            raise ValueError(f"Invalid analysis type: {analysis_type}")
        
        # Update progress
        self.update_state(state='PROGRESS', meta={'progress': 90, 'status': 'Saving results'})
        
        # Calculate processing time
        processing_time = time.time() - start_time
        analysis_result['processing_time'] = processing_time
        
        # Save results to database
        if job:
            # Create analysis result record
            result = AnalysisResult(
                job_id=job.id,
                result_data=analysis_result,
                comprehensive_report=analysis_result.get('comprehensive_report') or analysis_result.get('analysis_report')
            )
            db.add(result)
            
            # Update job status
            job.status = "completed"
            job.completed_at = datetime.utcnow()
            job.processing_time = processing_time
            
            db.commit()
        
        logger.info(f"Analysis task {task_id} completed successfully in {processing_time:.2f} seconds")
        
        return analysis_result
        
    except Exception as e:
        error_message = f"Analysis failed: {str(e)}"
        logger.error(f"Task {task_id} failed: {error_message}")
        
        # Update job status to failed
        if 'job' in locals() and job:
            job.status = "failed"
            job.error_message = error_message
            job.completed_at = datetime.utcnow()
            db.commit()
        
        # Update task state
        self.update_state(
            state='FAILURE',
            meta={'error': error_message, 'traceback': str(e)}
        )
        
        raise Exception(error_message)
        
    finally:
        # Clean up file and database session
        cleanup_file(file_path)
        db.close()

# Celery signal handlers
@task_prerun.connect
def task_prerun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, **kwds):
    """Handle task start"""
    logger.info(f"Task {task_id} started: {task.name}")

@task_postrun.connect  
def task_postrun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, retval=None, state=None, **kwds):
    """Handle task completion"""
    logger.info(f"Task {task_id} finished with state: {state}")

@task_failure.connect
def task_failure_handler(sender=None, task_id=None, exception=None, einfo=None, **kwargs):
    """Handle task failure"""
    logger.error(f"Task {task_id} failed: {exception}")

# Health check task
@celery_app.task(name='health_check')
def health_check():
    """Health check task for monitoring worker status"""
    return {
        'status': 'healthy',
        'timestamp': datetime.utcnow().isoformat(),
        'worker': 'financial_analyzer_worker'
    }

# Periodic cleanup task
@celery_app.task(name='cleanup_old_files')
def cleanup_old_files():
    """Clean up old temporary files"""
    import glob
    from datetime import datetime, timedelta
    
    upload_dir = "data"
    if not os.path.exists(upload_dir):
        return {"message": "Upload directory does not exist"}
    
    # Clean files older than 24 hours
    cutoff_time = time.time() - (24 * 60 * 60)  # 24 hours ago
    cleaned_files = 0
    
    for file_path in glob.glob(os.path.join(upload_dir, "financial_document_*.pdf")):
        try:
            if os.path.getmtime(file_path) < cutoff_time:
                os.remove(file_path)
                cleaned_files += 1
                logger.info(f"Cleaned up old file: {file_path}")
        except Exception as e:
            logger.warning(f"Failed to clean up file {file_path}: {e}")
    
    return {
        'message': f'Cleanup completed. Removed {cleaned_files} old files.',
        'cleaned_files': cleaned_files,
        'timestamp': datetime.utcnow().isoformat()
    }

# Periodic task to update job statuses
@celery_app.task(name='update_stale_jobs')
def update_stale_jobs():
    """Update stale job statuses that might be stuck in processing"""
    db = get_db_session()
    
    try:
        # Find jobs that have been processing for more than 1 hour
        cutoff_time = datetime.utcnow() - timedelta(hours=1)
        stale_jobs = db.query(AnalysisJob).filter(
            AnalysisJob.status == "processing",
            AnalysisJob.started_at < cutoff_time
        ).all()
        
        updated_jobs = 0
        for job in stale_jobs:
            job.status = "failed"
            job.error_message = "Job timed out - processing took too long"
            job.completed_at = datetime.utcnow()
            updated_jobs += 1
        
        db.commit()
        logger.info(f"Updated {updated_jobs} stale jobs")
        
        return {
            'message': f'Updated {updated_jobs} stale jobs',
            'updated_jobs': updated_jobs,
            'timestamp': datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error updating stale jobs: {e}")
        return {
            'error': str(e),
            'timestamp': datetime.utcnow().isoformat()
        }
    finally:
        db.close()

# Configure periodic tasks
celery_app.conf.beat_schedule = {
    'cleanup-old-files': {
        'task': 'cleanup_old_files',
        'schedule': 3600.0,  # Run every hour
    },
    'update-stale-jobs': {
        'task': 'update_stale_jobs',
        'schedule': 1800.0,  # Run every 30 minutes
    },
    'health-check': {
        'task': 'health_check',
        'schedule': 300.0,  # Run every 5 minutes
    },
}

if __name__ == '__main__':
    celery_app.start()