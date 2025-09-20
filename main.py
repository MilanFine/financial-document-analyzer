from fastapi import FastAPI, File, UploadFile, Form, HTTPException, BackgroundTasks, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import os
import uuid
import asyncio
import logging
import time
from typing import Dict, Any, Optional, List
from pydantic import BaseModel
import mimetypes
from datetime import datetime, timedelta
import hashlib
import json

# Database imports
from sqlalchemy import create_engine, Column, String, DateTime, Text, Integer, Float, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.dialects.postgresql import UUID
import sqlalchemy.dialects.postgresql as postgresql

# Queue imports
import redis
from celery import Celery
from celery.result import AsyncResult

# Import CrewAI components
from crewai import Crew, Process

# Import our agents and tasks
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
Base = declarative_base()

# Redis Configuration
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
redis_client = redis.from_url(REDIS_URL)

# Celery Configuration
celery_app = Celery(
    "financial_analyzer",
    broker=REDIS_URL,
    backend=REDIS_URL,
    include=['worker']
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
)

# Database Models
class User(Base):
    __tablename__ = "users"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String, unique=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    last_active = Column(DateTime, default=datetime.utcnow)
    analysis_count = Column(Integer, default=0)
    api_key = Column(String, unique=True, index=True)

class AnalysisJob(Base):
    __tablename__ = "analysis_jobs"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), nullable=True)
    job_id = Column(String, unique=True, index=True)  # Celery task ID
    filename = Column(String)
    query = Column(Text)
    analysis_type = Column(String)
    status = Column(String, default="pending")  # pending, processing, completed, failed
    created_at = Column(DateTime, default=datetime.utcnow)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    processing_time = Column(Float, nullable=True)
    file_size = Column(Integer, nullable=True)
    error_message = Column(Text, nullable=True)

class AnalysisResult(Base):
    __tablename__ = "analysis_results"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    job_id = Column(UUID(as_uuid=True), index=True)
    result_data = Column(JSON)
    document_verification = Column(JSON, nullable=True)
    financial_analysis = Column(JSON, nullable=True)
    market_analysis = Column(JSON, nullable=True)
    investment_research = Column(JSON, nullable=True)
    risk_assessment = Column(JSON, nullable=True)
    comprehensive_report = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

# Create tables
Base.metadata.create_all(bind=engine)

# Security
security = HTTPBearer(auto_error=False)

# Dependency to get DB session
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security), db: Session = Depends(get_db)):
    if not credentials:
        return None
    
    user = db.query(User).filter(User.api_key == credentials.credentials).first()
    if user:
        user.last_active = datetime.utcnow()
        db.commit()
    return user

# FastAPI app initialization
app = FastAPI(
    title="Professional Financial Document Analyzer",
    description="AI-powered financial document analysis with comprehensive investment insights and risk assessment",
    version="3.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Pydantic models
class UserCreate(BaseModel):
    email: str

class UserResponse(BaseModel):
    id: str
    email: str
    api_key: str
    created_at: datetime
    analysis_count: int

class AnalysisRequest(BaseModel):
    query: str
    analysis_type: str = "comprehensive"

class JobResponse(BaseModel):
    job_id: str
    status: str
    created_at: datetime
    estimated_completion: Optional[datetime] = None

class AnalysisResponse(BaseModel):
    job_id: str
    status: str
    query: str
    analysis_type: str
    result: Optional[Dict[str, Any]] = None
    created_at: datetime
    completed_at: Optional[datetime] = None
    processing_time: Optional[float] = None
    error_message: Optional[str] = None

class JobStatusResponse(BaseModel):
    job_id: str
    status: str
    progress: Optional[int] = None
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None

# Configuration
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB
ALLOWED_EXTENSIONS = {'.pdf'}
UPLOAD_DIR = "data"

def ensure_upload_directory():
    """Ensure upload directory exists"""
    try:
        os.makedirs(UPLOAD_DIR, exist_ok=True)
        logger.info(f"Upload directory '{UPLOAD_DIR}' is ready")
    except Exception as e:
        logger.error(f"Failed to create upload directory: {e}")
        raise HTTPException(status_code=500, detail="Server configuration error")

def validate_uploaded_file(file: UploadFile) -> None:
    """Validate uploaded file format and size"""
    file_ext = os.path.splitext(file.filename.lower())[1] if file.filename else ""
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400, 
            detail=f"Invalid file format. Only PDF files are supported. Received: {file_ext}"
        )
    
    if file.content_type and not file.content_type.startswith('application/pdf'):
        raise HTTPException(
            status_code=400,
            detail=f"Invalid content type. Expected application/pdf, got: {file.content_type}"
        )

async def save_uploaded_file(file: UploadFile, file_path: str) -> int:
    """Save uploaded file and return file size"""
    try:
        file_size = 0
        with open(file_path, "wb") as f:
            while chunk := await file.read(8192):
                file_size += len(chunk)
                if file_size > MAX_FILE_SIZE:
                    raise HTTPException(
                        status_code=413,
                        detail=f"File too large. Maximum size allowed: {MAX_FILE_SIZE // (1024*1024)}MB"
                    )
                f.write(chunk)
        
        logger.info(f"File saved successfully: {file_path} ({file_size} bytes)")
        return file_size
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error saving file: {e}")
        raise HTTPException(status_code=500, detail="Failed to save uploaded file")

def cleanup_file(file_path: str) -> None:
    """Clean up uploaded file"""
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
            logger.info(f"Cleaned up file: {file_path}")
    except Exception as e:
        logger.warning(f"Failed to cleanup file {file_path}: {e}")

# API Endpoints

@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "message": "Professional Financial Document Analyzer API is running",
        "version": "3.0.0",
        "status": "healthy",
        "features": {
            "queue_processing": True,
            "database_storage": True,
            "user_management": True,
            "concurrent_analysis": True
        },
        "endpoints": {
            "analyze": "/analyze - Queue financial analysis",
            "status": "/jobs/{job_id} - Check job status",
            "results": "/results/{job_id} - Get analysis results",
            "user_create": "/users - Create user account",
            "health": "/health - Detailed health check"
        }
    }

@app.get("/health")
async def health_check():
    """Detailed health check endpoint"""
    try:
        ensure_upload_directory()
        
        # Check Redis connection
        redis_status = "operational"
        try:
            redis_client.ping()
        except:
            redis_status = "error"
        
        # Check database connection
        db_status = "operational"
        try:
            db = SessionLocal()
            db.execute("SELECT 1")
            db.close()
        except:
            db_status = "error"
        
        # Check Celery worker status
        celery_status = "operational"
        try:
            inspect = celery_app.control.inspect()
            active = inspect.active()
            if not active:
                celery_status = "no_workers"
        except:
            celery_status = "error"
        
        return {
            "status": "healthy",
            "upload_directory": UPLOAD_DIR,
            "max_file_size_mb": MAX_FILE_SIZE // (1024*1024),
            "allowed_formats": list(ALLOWED_EXTENSIONS),
            "services": {
                "file_upload": "operational",
                "database": db_status,
                "redis_queue": redis_status,
                "celery_workers": celery_status,
                "ai_analysis": "operational"
            }
        }
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail="Service unavailable")

@app.post("/users", response_model=UserResponse)
async def create_user(user_data: UserCreate, db: Session = Depends(get_db)):
    """Create a new user account"""
    # Check if user already exists
    existing_user = db.query(User).filter(User.email == user_data.email).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="User with this email already exists")
    
    # Generate API key
    api_key = hashlib.sha256(f"{user_data.email}{uuid.uuid4()}".encode()).hexdigest()
    
    # Create user
    user = User(
        email=user_data.email,
        api_key=api_key
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    
    return UserResponse(
        id=str(user.id),
        email=user.email,
        api_key=user.api_key,
        created_at=user.created_at,
        analysis_count=user.analysis_count
    )

@app.post("/analyze", response_model=JobResponse)
async def queue_analysis(
    file: UploadFile = File(..., description="Financial document in PDF format"),
    query: str = Form(
        default="Provide comprehensive financial analysis including investment insights, risk assessment, and market context",
        description="Specific analysis query or question about the financial document"
    ),
    analysis_type: str = Form(
        default="comprehensive", 
        description="Type of analysis: 'comprehensive' or 'quick'"
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Queue financial document analysis"""
    # Ensure upload directory exists
    ensure_upload_directory()
    
    # Validate file
    validate_uploaded_file(file)
    
    # Generate unique file path
    file_id = str(uuid.uuid4())
    file_path = os.path.join(UPLOAD_DIR, f"financial_document_{file_id}.pdf")
    
    try:
        # Save uploaded file
        file_size = await save_uploaded_file(file, file_path)
        logger.info(f"Processing file: {file.filename} ({file_size} bytes)")
        
        # Validate and clean query
        if not query or query.strip() == "":
            query = "Provide comprehensive financial analysis including investment insights, risk assessment, and market context"
        
        query = query.strip()
        analysis_type = analysis_type.lower().strip()
        
        if analysis_type not in ["comprehensive", "quick"]:
            raise HTTPException(
                status_code=400, 
                detail="Invalid analysis_type. Must be 'comprehensive' or 'quick'"
            )
        
        # Queue the analysis task
        from worker import process_financial_analysis
        task = process_financial_analysis.delay(
            file_path=file_path,
            query=query,
            analysis_type=analysis_type,
            user_id=str(current_user.id) if current_user else None
        )
        
        # Create job record
        job = AnalysisJob(
            job_id=task.id,
            user_id=current_user.id if current_user else None,
            filename=file.filename or "unknown",
            query=query,
            analysis_type=analysis_type,
            status="pending",
            file_size=file_size
        )
        db.add(job)
        
        # Update user analysis count
        if current_user:
            current_user.analysis_count += 1
        
        db.commit()
        
        # Estimate completion time (rough estimate based on analysis type)
        estimated_minutes = 15 if analysis_type == "comprehensive" else 5
        estimated_completion = datetime.utcnow() + timedelta(minutes=estimated_minutes)
        
        logger.info(f"Analysis queued with job ID: {task.id}")
        
        return JobResponse(
            job_id=task.id,
            status="pending",
            created_at=job.created_at,
            estimated_completion=estimated_completion
        )
        
    except HTTPException:
        cleanup_file(file_path)
        raise
    except Exception as e:
        cleanup_file(file_path)
        logger.error(f"Unexpected error queueing analysis: {e}")
        raise HTTPException(
            status_code=500, 
            detail=f"Failed to queue analysis: {str(e)}"
        )

@app.get("/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job_status(job_id: str, db: Session = Depends(get_db)):
    """Get the status of an analysis job"""
    # Get job from database
    job = db.query(AnalysisJob).filter(AnalysisJob.job_id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    # Get Celery task status
    task = AsyncResult(job_id, app=celery_app)
    celery_status = task.status
    
    # Update job status if needed
    if celery_status == "PENDING" and job.status != "pending":
        job.status = "pending"
    elif celery_status == "STARTED" and job.status != "processing":
        job.status = "processing"
        if not job.started_at:
            job.started_at = datetime.utcnow()
    elif celery_status == "SUCCESS" and job.status != "completed":
        job.status = "completed"
        job.completed_at = datetime.utcnow()
        if job.started_at:
            job.processing_time = (job.completed_at - job.started_at).total_seconds()
    elif celery_status == "FAILURE" and job.status != "failed":
        job.status = "failed"
        job.completed_at = datetime.utcnow()
        job.error_message = str(task.info)
    
    db.commit()
    
    # Prepare response
    response = JobStatusResponse(
        job_id=job_id,
        status=job.status,
        error_message=job.error_message
    )
    
    # Add progress if available
    if celery_status == "PROGRESS" and hasattr(task, 'info'):
        response.progress = task.info.get('progress', 0)
    
    # Add result if completed
    if job.status == "completed":
        result = db.query(AnalysisResult).filter(AnalysisResult.job_id == job.id).first()
        if result:
            response.result = result.result_data
    
    return response

@app.get("/results/{job_id}", response_model=AnalysisResponse)
async def get_analysis_results(job_id: str, db: Session = Depends(get_db)):
    """Get the results of a completed analysis"""
    # Get job from database
    job = db.query(AnalysisJob).filter(AnalysisJob.job_id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    if job.status != "completed":
        raise HTTPException(status_code=400, detail=f"Job not completed. Current status: {job.status}")
    
    # Get results
    result = db.query(AnalysisResult).filter(AnalysisResult.job_id == job.id).first()
    if not result:
        raise HTTPException(status_code=404, detail="Results not found")
    
    return AnalysisResponse(
        job_id=job_id,
        status=job.status,
        query=job.query,
        analysis_type=job.analysis_type,
        result=result.result_data,
        created_at=job.created_at,
        completed_at=job.completed_at,
        processing_time=job.processing_time,
        error_message=job.error_message
    )

@app.get("/users/me/jobs", response_model=List[AnalysisResponse])
async def get_user_jobs(
    current_user: User = Depends(get_current_user), 
    db: Session = Depends(get_db),
    skip: int = 0,
    limit: int = 10
):
    """Get user's analysis jobs"""
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    jobs = db.query(AnalysisJob).filter(
        AnalysisJob.user_id == current_user.id
    ).offset(skip).limit(limit).all()
    
    response = []
    for job in jobs:
        result = db.query(AnalysisResult).filter(AnalysisResult.job_id == job.id).first()
        response.append(AnalysisResponse(
            job_id=job.job_id,
            status=job.status,
            query=job.query,
            analysis_type=job.analysis_type,
            result=result.result_data if result else None,
            created_at=job.created_at,
            completed_at=job.completed_at,
            processing_time=job.processing_time,
            error_message=job.error_message
        ))
    
    return response

# Exception handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Custom HTTP exception handler"""
    logger.error(f"HTTP error {exc.status_code}: {exc.detail}")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "status": "error",
            "error_code": exc.status_code,
            "message": exc.detail,
            "timestamp": time.time()
        }
    )

@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """General exception handler"""
    logger.error(f"Unhandled error: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "status": "error",
            "error_code": 500,
            "message": "Internal server error occurred",
            "timestamp": time.time()
        }
    )

# Application startup/shutdown events
@app.on_event("startup")
async def startup_event():
    """Application startup tasks"""
    logger.info("Starting Financial Document Analyzer API v3.0.0...")
    ensure_upload_directory()
    
    # Test Redis connection
    try:
        redis_client.ping()
        logger.info("Redis connection established")
    except Exception as e:
        logger.warning(f"Redis connection failed: {e}")
    
    # Test database connection
    try:
        db = SessionLocal()
        db.execute("SELECT 1")
        db.close()
        logger.info("Database connection established")
    except Exception as e:
        logger.warning(f"Database connection failed: {e}")
    
    logger.info("API startup completed successfully")

@app.on_event("shutdown")
async def shutdown_event():
    """Application shutdown tasks"""
    logger.info("Shutting down Financial Document Analyzer API...")
    logger.info("API shutdown completed")

if __name__ == "__main__":
    import uvicorn
    
    config = {
        "host": "0.0.0.0",
        "port": 8000,
        "reload": True,
        "log_level": "info",
        "access_log": True
    }
    
    logger.info(f"Starting server with config: {config}")
    uvicorn.run(app, **config)