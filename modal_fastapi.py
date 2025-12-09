#!/usr/bin/env python3
"""
FastAPI with async background task processing using Modal spawn().
"""
import modal
import pandas as pd
import json
import os
from datetime import datetime
from typing import Dict, Any, Optional
from pathlib import Path

# Create Modal app
app = modal.App("survey-fastapi-fixed")

# Reference existing volume
vol = modal.Volume.from_name("Riverkeeper-Surveys-Volume", create_if_missing=True)

# Image with FastAPI and dependencies (v3 - uses Groq, with multipart support)
image = (modal.Image.debian_slim().pip_install(
    "fastapi", 
    "pandas", 
    "uvicorn",
    "requests",
    "python-multipart",
    "sqlalchemy",
    "psycopg2-binary",
    "scikit-learn",
    "prince",
    "matplotlib",
    "seaborn",
    "numpy"  # Required for file uploads and clustering
).add_local_file("neon_update_datalake.py", remote_path="/root/neon_update_datalake.py")
.add_local_file("clustering_pipeline.py", remote_path="/root/clustering/clustering_pipeline.py")
.add_local_file("llm_functions.py", remote_path="/root/llm_functions.py")
)  

# Groq API settings
GROQ_API_KEY = modal.Secret.from_name("groq-api-key")
GROQ_MODEL = "llama-3.1-8b-instant"


# Job tracking using Modal Dict for persistence across functions
from modal import Dict as ModalDict
job_store = ModalDict.from_name("survey-job-store", create_if_missing=True)

# Concurrency settings for background processing
CONCURRENCY_CONFIG = {
    "max_inputs": 10,        # Maximum concurrent jobs per container
    "target_inputs": 3,     # Target concurrent jobs (allows burst to max)
    "timeout": 600,         # Function timeout in seconds (10 minutes)
    "memory": 1024,         # Memory in MB per container
    "cpu": 2.0,            # CPU cores per container
}

# Base schema for standardized column mapping
# Currently, there are 24 columns
BASE_SCHEMA_COLUMNS = [
    'why_pollution',
    'why_heal_hudson',
    'why_clean_water',
    'why_protect_future',
    'why_volunteered',
    'why_wildlife',
    'why_oppto_advocate',
    'why_legal',
    'pers_timein_water',
    'pers_Riv_incomm',
    'pers_drink_tap',
    'pers_superfund_site',
    'pers_fishing',
    'pers_dontlivenear',
    'toadd_water_qual',
    'toadd_restore_habitat',
    'toadd_safe_water',
    'toadd_climate_change',
    'future_will',
    'future_monthly_dons',
    'toadd_restore_nature',
    'toadd_fish_decline',
    'toadd_extinction',
    'toadd_dam_control'
]

# LLM functions are now imported from external file

@app.function(
    volumes={"/data": vol}, 
    image=image,
    timeout=CONCURRENCY_CONFIG["timeout"],
    memory=CONCURRENCY_CONFIG["memory"],
    cpu=CONCURRENCY_CONFIG["cpu"]
)
@modal.concurrent(
    max_inputs=CONCURRENCY_CONFIG["max_inputs"], 
    target_inputs=CONCURRENCY_CONFIG["target_inputs"]
)
def populate_data_lake(job_id: str, csv_data: str, filename: str):
    """Async task 1: Populate raw data lake (no LLM needed)"""
    import io
    
    try:
        print(f"[{job_id}] Populating data lake for {filename}")
        
        # Update job status
        current_job = job_store.get(job_id, {})
        current_job.update({
            "status": "processing_datalake",
            "message": "Inserting raw data into data lake...",
            "progress": 20
        })
        job_store[job_id] = current_job
        
        # Parse CSV
        df = pd.read_csv(io.StringIO(csv_data))
        if df.empty:
            raise ValueError("CSV file is empty")
            
        # Extract metadata
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base_name = filename.replace('.csv', '') if filename else "survey"
        survey_id = f"{base_name}_{timestamp}"
        
        # Add survey_name column for data lake identification
        df_with_survey = df.copy()
        df_with_survey['survey_name'] = base_name
        
        
        # Import Neon functions
        import sys
        sys.path.insert(0, "/root")
        from neon_update_datalake import (
            update_neon_table, 
            getengine, 
            getdatalakename
        )
        
        # Insert raw data into datalake (runs in parallel with LLM)
        engine = getengine()
        datalake_name = getdatalakename()
        neon_result = update_neon_table(
            engine=engine,
            name_of_neon_table=datalake_name,
            new_df=df_with_survey.copy(),
            survey_name=None  
        )
        print(f"[{job_id}] Data lake insert: {neon_result}")
        
        # Update status - both tasks now running in parallel
        current_job = job_store.get(job_id, {})
        current_job.update({
            "status": "datalake_complete",
            "message": "Data lake populated, LLM processing in parallel...",
            "progress": 40,
            "survey_id": survey_id,
            "rows_processed": len(df)
        })
        job_store[job_id] = current_job
        
        print(f"[{job_id}] Data lake task completed, LLM task spawned")
        
    except Exception as e:
        error_msg = f"Data lake error: {str(e)}"
        current_job = job_store.get(job_id, {})
        current_job.update({
            "status": "failed",
            "progress": 0,
            "message": error_msg,
            "error": str(e)
        })
        job_store[job_id] = current_job
        print(f"[{job_id}] Error: {error_msg}")


@app.function(
    volumes={"/data": vol}, 
    image=image, 
    secrets=[GROQ_API_KEY],
    timeout=CONCURRENCY_CONFIG["timeout"],
    memory=CONCURRENCY_CONFIG["memory"],
    cpu=CONCURRENCY_CONFIG["cpu"]
)
@modal.concurrent(
    max_inputs=CONCURRENCY_CONFIG["max_inputs"], 
    target_inputs=CONCURRENCY_CONFIG["target_inputs"]
)
def process_with_llm(job_id: str, csv_data: str, filename: str, survey_id: str, timestamp: str):
    """Async task 2: LLM column mapping"""
    import io
    
    try:
        print(f"[{job_id}] Starting LLM processing for {filename}")
        
        # Update job status
        current_job = job_store.get(job_id, {})
        current_job.update({
            "status": "processing_llm",
            "message": "Running LLM column mapping...",
            "progress": 50
        })
        job_store[job_id] = current_job
        
        # Parse CSV again (could optimize by passing DataFrame)
        df = pd.read_csv(io.StringIO(csv_data))
        
        # Import LLM functions
        import sys
        sys.path.insert(0, "/root")
        from llm_functions import map_columns_with_llm
        
        # Real LLM Column Mapping
        source_cols = df.columns.tolist()
        target_cols = BASE_SCHEMA_COLUMNS
        
        print(f"[{job_id}] Starting LLM mapping: {len(source_cols)} -> {len(target_cols)} columns")
        column_mapping = map_columns_with_llm(source_cols, target_cols, model="llama-3.1-8b-instant")
        
        # Update status and spawn warehouse task
        current_job = job_store.get(job_id, {})
        current_job.update({
            "status": "llm_complete",
            "message": "LLM mapping complete, updating warehouse...",
            "progress": 70,
            "column_mapping": column_mapping
        })
        job_store[job_id] = current_job
        
        # Spawn async warehouse update task
        update_warehouse_task.spawn(job_id, csv_data, filename, survey_id, timestamp, column_mapping)
        
        print(f"[{job_id}] LLM task completed, warehouse task spawned")
        
    except Exception as e:
        error_msg = f"LLM processing error: {str(e)}"
        current_job = job_store.get(job_id, {})
        current_job.update({
            "status": "failed",
            "progress": 0,
            "message": error_msg,
            "error": str(e)
        })
        job_store[job_id] = current_job
        print(f"[{job_id}] Error: {error_msg}")


@app.function(
    volumes={"/data": vol}, 
    image=image,
    timeout=CONCURRENCY_CONFIG["timeout"],
    memory=CONCURRENCY_CONFIG["memory"],
    cpu=CONCURRENCY_CONFIG["cpu"]
)
@modal.concurrent(
    max_inputs=CONCURRENCY_CONFIG["max_inputs"], 
    target_inputs=CONCURRENCY_CONFIG["target_inputs"]
)
def update_warehouse_task(job_id: str, csv_data: str, filename: str, survey_id: str, timestamp: str, column_mapping: dict):
    """Async task 3: Update data warehouse with mapped data"""
    import io
    import os
    import json
    
    try:
        print(f"[{job_id}] Updating data warehouse for {filename}")
        
        # Update job status
        current_job = job_store.get(job_id, {})
        current_job.update({
            "status": "processing_warehouse", 
            "message": "Updating data warehouse...",
            "progress": 80
        })
        job_store[job_id] = current_job
        
        # Parse CSV
        df = pd.read_csv(io.StringIO(csv_data))
        
        # Import Neon functions
        import sys
        sys.path.insert(0, "/root")
        from neon_update_datalake import (
            update_warehouse,
            getengine, 
            getwarehousename
        )
        
        # Apply column mapping for warehouse insertion
        if column_mapping and not df.empty:
            # Only keep source columns that have mappings, then rename to targets
            mapped_source_cols = [col for col in df.columns if col in column_mapping]
            mapped_df = df[mapped_source_cols].rename(columns=column_mapping)
            
            # Ensure all target columns exist (fill missing with None)
            for target_col in BASE_SCHEMA_COLUMNS:
                if target_col not in mapped_df.columns:
                    mapped_df[target_col] = None
            
            # Select only target columns in correct order
            mapped_df = mapped_df[BASE_SCHEMA_COLUMNS].copy()
            
            # Convert data types for database compatibility
            for col in BASE_SCHEMA_COLUMNS:
                if col in mapped_df.columns:
                    # Try to convert to numeric first, then handle specific cases
                    def clean_value(val):
                        if pd.isna(val) or val is None or val == '':
                            return None
                        
                        # Convert string to string type first
                        str_val = str(val).strip()
                        
                        # Handle clear boolean patterns
                        if str_val.lower() in ['yes', 'y', 'true', '1']:
                            return 1
                        elif str_val.lower() in ['no', 'n', 'false', '0']:
                            return 0
                        
                        # Try to extract numeric rating from text like "1 - but WHY a paper survey"
                        import re
                        numeric_match = re.match(r'^(\d+)', str_val)
                        if numeric_match:
                            try:
                                return int(numeric_match.group(1))
                            except ValueError:
                                pass

                        # Sometimes the final row has summary statistics, so ignore all of them
                        if str_val.lower() in ['average', 'avg', 'mean', 'total', 'sum'] or re.match(r'^(average|avg|mean|total|sum)', str_val.lower()):
                            return None
      
                        # If it's already numeric, use it. Right now, we are only taking integers below 10.
                        if numeric_match and int(numeric_match.group(1)) > 10:
                            return float(str_val)
                        else:
                            return None
                        

                    mapped_df[col] = mapped_df[col].apply(clean_value)  
            
            # Add metadata to mapped DataFrame  
            mapped_df["survey_id"] = survey_id
            mapped_df["timestamp"] = timestamp
            
            # Insert into Neon WAREHOUSE
            engine = getengine()
            warehouse_name = getwarehousename()
            warehouse_result = update_warehouse(
                engine=engine,
                warehouse_table_name=warehouse_name,
                mapped_df=mapped_df,
                base_schema_columns=BASE_SCHEMA_COLUMNS
            )
            print(f"[{job_id}] Warehouse insert: {warehouse_result}")
        
        # Backup to Modal volume
        print(f"[{job_id}] Backing up to Modal volume...")
        json_file = f"/data/surveys/{survey_id}_{timestamp}.json"
        os.makedirs("/data/surveys", exist_ok=True)
        
        with open(json_file, "w") as f:
            json.dump({
                "original_csv_data": csv_data,
                "survey_id": survey_id,
                "timestamp": timestamp,
                "filename": filename,
                "column_mapping": column_mapping,
                "rows_processed": len(df)
            }, f, indent=2)
        
        vol.commit()
        
        # Mark job as completed
        current_job = job_store.get(job_id, {})
        current_job.update({
            "status": "completed",
            "progress": 100,
            "message": f"Successfully processed {len(df)} survey responses",
            "result": {
                "survey_id": survey_id,
                "original_rows": len(df),
                "original_columns": len(df.columns),
                "mapped_columns": len(column_mapping),
                "column_mapping": column_mapping
            }
        })
        job_store[job_id] = current_job
        
        # Automatically spawn clustering after warehouse update
        auto_cluster_warehouse.spawn(job_id)
        
        print(f"[{job_id}] All processing completed successfully, clustering spawned")
        
    except Exception as e:
        error_msg = f"Warehouse processing error: {str(e)}"
        current_job = job_store.get(job_id, {})
        current_job.update({
            "status": "failed",
            "progress": 0,
            "message": error_msg,
            "error": str(e)
        })
        job_store[job_id] = current_job
        print(f"[{job_id}] Error: {error_msg}")


@app.function(
    volumes={"/data": vol}, 
    image=image,
    timeout=1800,  # 30 minutes for clustering
    memory=2048,   # More memory for ML operations
    cpu=2.0
)
@modal.concurrent(
    max_inputs=3,  # Lower concurrency for memory-intensive clustering
    target_inputs=1
)
def auto_cluster_warehouse(job_id: str):
    """Automatically trigger clustering after warehouse update."""
    try:
        print(f"[{job_id}] Auto-clustering triggered after warehouse update")
        
        # Import clustering module
        import sys
        sys.path.insert(0, "/root")
        from clustering.clustering_pipeline import run_clustering_pipeline
        from neon_update_datalake import getengine
        
        # Get database engine
        engine = getengine()
        
        # Run functional clustering pipeline
        results = run_clustering_pipeline(
            engine=engine,
            warehouse_table_name="datawarehouse_table",
            results_dir="/data/results"
        )
        
        # Commit volume to persist results
        vol.commit()
        
        # Update job store with clustering results
        if job_id in job_store:
            current_job = job_store.get(job_id, {})
            current_job.update({
                "clustering_status": "completed" if results['status'] == 'success' else "failed",
                "clustering_results": results
            })
            job_store[job_id] = current_job
        
        print(f"[{job_id}] Auto-clustering completed: {results.get('silhouette_score', 'N/A')}")
        
    except Exception as e:
        print(f"[{job_id}] Auto-clustering error: {e}")
        if job_id in job_store:
            current_job = job_store.get(job_id, {})
            current_job.update({
                "clustering_status": "failed",
                "clustering_error": str(e)
            })
            job_store[job_id] = current_job


@app.function(volumes={"/data": vol}, image=image, secrets=[GROQ_API_KEY])
@modal.concurrent(
    max_inputs=CONCURRENCY_CONFIG["max_inputs"], 
    target_inputs=CONCURRENCY_CONFIG["target_inputs"]
)
def process_survey_background(job_id: str, csv_data: str, filename: str):
    """
    Background task for processing survey data with LLM column mapping.
    """
    import uuid
    import time
    import io
    
    # Import LLM functions from external file
    import sys
    sys.path.insert(0, "/root")
    from llm_functions import map_columns_with_llm
    
    try:
        print(f"[{job_id}] Starting background processing for {filename}")
        
        current_job = job_store.get(job_id, {})
        current_job.update({
            "status": "processing",
            "message": "Starting LLM column mapping...",
            "progress": 10
        })
        job_store[job_id] = current_job
        
        # Parse CSV
        df = pd.read_csv(io.StringIO(csv_data))
        if df.empty:
            raise ValueError("CSV file is empty")
        
        print(f"[{job_id}] Parsed CSV: {len(df)} rows, {len(df.columns)} columns")
        
        # Extract metadata
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base_name = filename.replace('.csv', '') if filename else "survey"
        survey_id = f"{base_name}_{timestamp}"
        
        # Update progress
        current_job = job_store.get(job_id, {})
        current_job.update({
            "progress": 20,
            "message": "Processing column mapping with LLM..."
        })
        job_store[job_id] = current_job
        
        # Real LLM Column Mapping
        source_cols = df.columns.tolist()
        target_cols = BASE_SCHEMA_COLUMNS
        
        print(f"[{job_id}] Starting LLM mapping: {len(source_cols)} -> {len(target_cols)} columns")
        
        # Use real Groq LLM for column mapping
        column_mapping = map_columns_with_llm(source_cols, target_cols, model="llama-3.1-8b-instant")
        
        # Update progress  
        current_job = job_store.get(job_id, {})
        current_job.update({
            "progress": 60,
            "message": "Storing processed data..."
        })
        job_store[job_id] = current_job
        
        print(f"[{job_id}] Column mapping completed: {len(column_mapping)} mappings")
                
        # Add survey_name column for data lake identification
        df_with_survey = df.copy()
        df_with_survey['survey_name'] = base_name
        
        # Import Neon functions
        import sys
        sys.path.insert(0, "/root")
        from neon_update_datalake import (
            update_neon_table, 
            update_warehouse,
            getengine, 
            getdatalakename,
            getwarehousename
        )
        
        print(f"[{job_id}] Inserting raw data into Neon data lake...")
        try:
            engine = getengine()
            datalake_name = getdatalakename()
            
            # Insert raw data into datalake (no prefixing, survey_name column identifies surveys)
            neon_result = update_neon_table(
                engine=engine,
                name_of_neon_table=datalake_name,
                new_df=df_with_survey.copy(),
                survey_name=None  
            )
            print(f"[{job_id}] Neon datalake insert: {neon_result}")
        except Exception as neon_err:
            print(f"[{job_id}] Neon datalake insert failed: {neon_err}")
            # Continue processing even if Neon fails
        
        # Update progress
        current_job = job_store.get(job_id, {})
        current_job.update({
            "progress": 80,
            "message": "Updating data warehouse..."
        })
        job_store[job_id] = current_job
        
        print(f"[{job_id}] Mapping data and inserting into warehouse...")
        # Apply column mapping for warehouse insertion
        if column_mapping and not df.empty:
            # Only keep source columns that have mappings, then rename to targets
            mapped_source_cols = [col for col in df.columns if col in column_mapping]
            mapped_df = df[mapped_source_cols].rename(columns=column_mapping)
            
            # Ensure all target columns exist (fill missing with None)
            for target_col in target_cols:
                if target_col not in mapped_df.columns:
                    mapped_df[target_col] = None
            
            # Select only target columns in correct order
            mapped_df = mapped_df[target_cols].copy()
            
            # Convert boolean strings to integers for database compatibility
            for col in target_cols:
                if col in mapped_df.columns:
                    mapped_df[col] = mapped_df[col].map({
                        'Yes': 1, 'yes': 1, 'YES': 1, 'Y': 1, 'y': 1, True: 1, '1': 1, 1: 1,
                        'No': 0, 'no': 0, 'NO': 0, 'N': 0, 'n': 0, False: 0, '0': 0, 0: 0,
                        None: None, '': None, 'nan': None, 'NaN': None
                    }).fillna(mapped_df[col])  
            
            # Add metadata to mapped DataFrame  
            mapped_df["survey_id"] = survey_id
            mapped_df["timestamp"] = timestamp
            
            # Insert into Neon WAREHOUSE with fixed schema (AFTER processing)
            try:
                warehouse_name = getwarehousename()
                warehouse_result = update_warehouse(
                    engine=engine,
                    warehouse_table_name=warehouse_name,
                    mapped_df=mapped_df,
                    base_schema_columns=target_cols
                )
                print(f"[{job_id}] Neon warehouse insert: {warehouse_result}")
            except Exception as warehouse_err:
                print(f"[{job_id}] Neon warehouse insert failed: {warehouse_err}")
        
        # Backup to Modal volume (JSON for raw data lake)
        print(f"[{job_id}] Backing up to Modal volume...")
        json_file = f"/data/surveys/{survey_id}_{timestamp}.json"
        os.makedirs("/data/surveys", exist_ok=True)
        
        with open(json_file, "w") as f:
            json.dump({
                "original_csv_data": csv_data,
                "survey_id": survey_id,
                "timestamp": timestamp,
                "filename": filename,
                "column_mapping": column_mapping,
                "rows_processed": len(df)
            }, f, indent=2)
        
        # Commit volume changes
        vol.commit()
        print(f"[{job_id}] All data operations completed successfully")
        
        # Mark job as completed
        current_job = job_store.get(job_id, {})
        current_job.update({
            "status": "completed",
            "progress": 100,
            "message": f"Successfully processed {len(df)} survey responses",
            "result": {
                "survey_id": survey_id,
                "original_rows": len(df),
                "original_columns": len(source_cols),
                "mapped_columns": len(column_mapping),
                "column_mapping": column_mapping
            }
        })
        job_store[job_id] = current_job
        
        print(f"[{job_id}] Background processing completed successfully")
        
    except Exception as e:
        error_msg = f"Error processing survey: {str(e)}"
        current_job = job_store.get(job_id, {})
        current_job.update({
            "status": "failed",
            "progress": 0,
            "message": error_msg,
            "error": str(e)
        })
        job_store[job_id] = current_job
        print(f"[{job_id}] Error: {error_msg}")

@app.function(volumes={"/data": vol}, image=image)
@modal.concurrent(max_inputs=15)
@modal.asgi_app()
def fastapi_app():
    from fastapi import FastAPI, HTTPException, File, UploadFile
    from pydantic import BaseModel, Field
    import uuid
    
    # Response models
    class JobResponse(BaseModel):
        job_id: str
        status: str
        message: str
        
    class JobStatus(BaseModel):
        job_id: str
        status: str
        progress: int
        message: str
        result: Optional[Dict[str, Any]] = None
        error: Optional[str] = None
    
    # Create FastAPI instance
    web_app = FastAPI(title="Async Survey API", description="Survey processing with background tasks")
    
    # Add CORS middleware
    from fastapi.middleware.cors import CORSMiddleware
    web_app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    @web_app.get("/")
    def root():
        """API health check."""
        return {
            "status": "ok", 
            "message": "Async Survey API is running",
            "concurrency_config": CONCURRENCY_CONFIG
        }
    
    @web_app.post("/submit", response_model=JobResponse)
    async def submit_survey(file: UploadFile = File(...)):
        """Submit survey for background processing."""
        try:
            # Generate job ID
            job_id = str(uuid.uuid4())
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            
            # Read file data
            contents = await file.read()
            csv_data = contents.decode('utf-8')
            
            # Quick validation
            import io
            df_check = pd.read_csv(io.StringIO(csv_data))
            if df_check.empty:
                raise ValueError("CSV file is empty")
            
            # Create survey_id upfront for parallel spawning
            base_name = file.filename.replace('.csv', '') if file.filename else "survey"
            survey_id = f"{base_name}_{timestamp}"
            
            # Initialize job status
            job_store[job_id] = {
                "job_id": job_id,
                "status": "queued",
                "progress": 0,
                "message": "Job queued for background processing",
                "filename": file.filename,
                "created_at": datetime.now().isoformat()
            }
            
            # Spawn both tasks in parallel
            populate_data_lake.spawn(job_id, csv_data, file.filename)
            process_with_llm.spawn(job_id, csv_data, file.filename, survey_id, timestamp)
            
            print(f"Spawned background task for job {job_id}")
            
            return JobResponse(
                job_id=job_id,
                status="queued",
                message="Survey submitted for background processing"
            )
            
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Error submitting survey: {str(e)}")
    
    @web_app.get("/status/{job_id}", response_model=JobStatus)
    def get_job_status(job_id: str):
        """Get status of a background job."""
        if job_id not in job_store:
            raise HTTPException(status_code=404, detail="Job not found")
        
        job_data = job_store[job_id]
        return JobStatus(**job_data)
    
    @web_app.get("/jobs")
    def list_jobs():
        """List all jobs (for debugging)."""
        return {
            "jobs": list(job_store.keys()), 
            "total": len(job_store),
            "concurrency_config": CONCURRENCY_CONFIG
        }
        
    @web_app.get("/neon/summary")
    def get_neon_summary():
        """Get summary of Neon datalake table."""
        try:
            # Import neon functions
            import sys
            sys.path.insert(0, "/root")
            from neon_update_datalake import display_datalake_summary, getengine, getdatalakename
            
            # Get engine and table name
            engine = getengine()
            table_name = getdatalakename()
            
            # Get summary from Neon
            summary = display_datalake_summary(engine, table_name)
            
            # Handle NaN values in sample_data if present
            if summary.get("status") == "success" and "sample_data" in summary:
                clean_sample = []
                for record in summary["sample_data"]:
                    clean_record = {}
                    for key, val in record.items():
                        # Convert NaN to None for JSON
                        if pd.isna(val):
                            clean_record[key] = None
                        elif isinstance(val, (pd.Int64Dtype, pd.Float64Dtype)) or hasattr(val, 'item'):
                            try:
                                clean_record[key] = val.item()
                            except:
                                clean_record[key] = str(val)
                        else:
                            clean_record[key] = val
                    clean_sample.append(clean_record)
                
                summary["sample_data"] = clean_sample
            
            return summary
            
        except Exception as e:
            import traceback
            return {
                "status": "error",
                "error": str(e),
                "traceback": traceback.format_exc()
            }
    
    @web_app.get("/warehouse_summary")
    def get_warehouse_summary():
        """Get summary of warehouse with fixed schema."""
        try:
            import sys
            sys.path.insert(0, "/root")
            from neon_update_datalake import display_warehouse_summary, getengine, getwarehousename
            
            engine = getengine()
            warehouse_name = getwarehousename()
            
            result = display_warehouse_summary(engine, warehouse_name)
            
            # Clean NaN values for JSON serialization
            if result.get("status") == "success" and "sample_data" in result:
                cleaned_sample = []
                for row in result["sample_data"]:
                    cleaned_row = {}
                    for key, value in row.items():
                        if pd.isna(value):
                            cleaned_row[key] = None
                        elif hasattr(value, 'item'):
                            try:
                                cleaned_row[key] = value.item()
                            except:
                                cleaned_row[key] = str(value)
                        else:
                            cleaned_row[key] = value
                    cleaned_sample.append(cleaned_row)
                result["sample_data"] = cleaned_sample
                result["unique_constituents"] = int(result.get("unique_constituents", 0))
            
            return result
        
        except Exception as e:
            import traceback
            return {
                "status": "error",
                "error": str(e),
                "traceback": traceback.format_exc()
            }
    
    @web_app.get("/warehouse/constituent/{constituent_id}")
    def get_by_constituent(constituent_id: str):
        """Query warehouse by Constituent ID (canonical key)."""
        try:
            import sys
            sys.path.insert(0, "/root")
            from neon_update_datalake import query_warehouse_by_constituent, getengine, getwarehousename
            
            engine = getengine()
            warehouse_name = getwarehousename()
            
            result = query_warehouse_by_constituent(engine, warehouse_name, constituent_id)
            
            # Clean NaN values
            if result.get("status") == "success" and "data" in result:
                cleaned_data = []
                for row in result["data"]:
                    cleaned_row = {k: (None if pd.isna(v) else v) for k, v in row.items()}
                    cleaned_data.append(cleaned_row)
                result["data"] = cleaned_data
            
            return result
        
        except Exception as e:
            return {"status": "error", "error": str(e)}

    @web_app.post("/clustering/run")
    def trigger_clustering():
        """
        Manually trigger clustering on current warehouse data.
        
        Returns:
            {
                "status": "success",
                "silhouette_score": 0.35,
                "num_clusters": 4,
                "timestamp": "20251207_143022",
                "files_saved": [...]
            }
        """
        try:
            print("Manual clustering request received")
            
            # Import clustering module and dependencies
            import sys
            sys.path.insert(0, "/root")
            from clustering.clustering_pipeline import run_clustering_pipeline
            from neon_update_datalake import getengine
            
            # Get database engine
            engine = getengine()
            
            # Run functional clustering pipeline
            results = run_clustering_pipeline(
                engine=engine,
                warehouse_table_name="datawarehouse_table",
                results_dir="/data/results"
            )
            
            # Commit volume to persist results
            vol.commit()
            
            if results['status'] == 'success':
                print(f"Manual clustering completed: {results['silhouette_score']}")
                return {
                    "status": "success",
                    "message": "Clustering completed successfully",
                    "data": results
                }
            else:
                raise Exception(results.get('error', 'Unknown error'))
        
        except Exception as e:
            print(f"Manual clustering error: {e}")
            import traceback
            traceback.print_exc()
            raise HTTPException(status_code=500, detail=str(e))
    
    @web_app.get("/clustering/status")
    def get_clustering_status():
        """
        Get status of latest clustering results.
        
        Returns:
            {
                "status": "ready",
                "results_available": true,
                "files_found": 7,
                "files": ["cluster_assignments.csv", ...]
            }
        """
        try:
            from pathlib import Path
            results_dir = Path("/data/results")
            
            if not results_dir.exists():
                return {
                    "status": "no_results",
                    "message": "Results directory not found - clustering has not been run yet",
                    "results_available": False
                }
            
            # Find all result files
            csv_files = list(results_dir.glob("*.csv"))
            txt_files = list(results_dir.glob("*.txt"))
            png_files = list(results_dir.glob("*.png"))
            
            all_files = csv_files + txt_files + png_files
            
            return {
                "status": "ready",
                "results_available": len(all_files) > 0,
                "files_found": len(all_files),
                "csv_files": [f.name for f in csv_files],
                "text_files": [f.name for f in txt_files],
                "visualization_files": [f.name for f in png_files]
            }
        
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }
   

    @web_app.get("/summary")
    def get_summary():
        """Get summary of stored data."""
        try:
            # Reload volume to see latest changes
            vol.reload()
            
            csv_file = "/data/surveys_processed.csv"
            
            if os.path.exists(csv_file):
                df = pd.read_csv(csv_file)
                # Replace NaN with None for JSON serialization
                df = df.where(pd.notnull(df), None)
                sample_data = df.head(10).to_dict("records") if len(df) > 0 else []
                # Also handle any remaining NaN/inf values
                import math
                def clean_value(v):
                    if v is None:
                        return None
                    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                        return None
                    return v
                sample_data = [{k: clean_value(v) for k, v in row.items()} for row in sample_data]
                
                return {
                    "status": "success",
                    "total_responses": len(df),
                    "unique_surveys": df["survey_id"].nunique() if "survey_id" in df.columns else 0,
                    "columns": list(df.columns),
                    "sample_data": sample_data
                }
            else:
                return {
                    "status": "success", 
                    "total_responses": 0,
                    "message": "No data found"
                }
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    @web_app.delete("/jobs/{job_id}")
    def delete_job(job_id: str):
        """Delete a job from the store."""
        if job_id in job_store:
            del job_store[job_id]
            return {"message": f"Job {job_id} deleted"}

    
    @web_app.delete("/jobs")
    def clear_all_jobs():
        """Clear all jobs (for testing)."""
        job_store.clear()
        return {"message": "All jobs cleared"}
    
    return web_app

if __name__ == "__main__":
    print("Deploy with: modal deploy modal_fastapi.py")
    print(f"Concurrency config: {CONCURRENCY_CONFIG}")