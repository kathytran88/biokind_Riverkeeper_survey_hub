"""
Example code snippets for integrating the clustering pipeline into modal_fastapi.py

Add these functions to the existing modal_fastapi.py file to enable:
1. On-demand clustering via API endpoint
2. Scheduled clustering job (e.g., daily)
3. Clustering status tracking
"""

# ============================================================================
# ADD TO modal_fastapi.py - Import the clustering module
# ============================================================================

# At the top of modal_fastapi.py, add:
"""
import sys
sys.path.insert(0, "/root")
from clustering_pipeline import ClusteringPipeline
"""


# ============================================================================
# OPTION 1: On-Demand Clustering API Endpoint
# ============================================================================

# Add this function to modal_fastapi.py (after existing FastAPI routes):

def add_clustering_endpoint_to_fastapi():
    """
    This shows how to add a clustering endpoint to the existing FastAPI app.
    Copy the code into modal_fastapi.py within the FastAPI app definition.
    """
    
    code = """
@app.function(
    volumes={"/data": vol},
    image=image,
    secrets=[GROQ_API_KEY],
    timeout=600,  # 10 minute timeout
    memory=2048,  # 2GB memory for clustering
    cpu=2.0
)
@modal.asgi_app()
def web_app():
    from fastapi import FastAPI, HTTPException
    from clustering_pipeline import ClusteringPipeline
    from neon_update_datalake import getengine
    
    web = FastAPI()
    
    # Mount existing FastAPI endpoints here...
    
    @web.post("/clustering/run")
    async def trigger_clustering():
        '''
        Trigger clustering on current warehouse data.
        
        Returns:
            {
                "status": "success",
                "silhouette_score": 0.35,
                "num_clusters": 4,
                "timestamp": "20251207_143022",
                "files_saved": [...]
            }
        '''
        try:
            print("🔵 Clustering request received")
            
            engine = getengine()
            pipeline = ClusteringPipeline(
                engine=engine,
                warehouse_table_name="datawarehouse_table",
                results_dir="/data/results"
            )
            
            results = pipeline.run_clustering()
            
            if results['status'] == 'success':
                print(f"🟢 Clustering completed: {results['silhouette_score']}")
                return {
                    "status": "success",
                    "message": "Clustering completed successfully",
                    "data": results
                }
            else:
                raise HTTPException(status_code=500, detail=results.get('error', 'Unknown error'))
        
        except Exception as e:
            print(f"🔴 Clustering error: {e}")
            raise HTTPException(status_code=500, detail=str(e))
    
    @web.get("/clustering/status")
    async def clustering_status():
        '''
        Get status of latest clustering run.
        
        Returns:
            {
                "status": "ready",
                "last_run": "20251207_143022",
                "results_available": true,
                "cluster_count": 4
            }
        '''
        import os
        results_dir = Path("/data/results")
        
        if not results_dir.exists():
            return {"status": "no_results", "message": "Results directory not found"}
        
        files = list(results_dir.glob("*.csv")) + list(results_dir.glob("*.txt"))
        
        return {
            "status": "ready",
            "results_available": len(files) > 0,
            "files_found": len(files),
            "files": [f.name for f in files]
        }
    
    return web
"""
    
    return code


# ============================================================================
# OPTION 2: Scheduled Daily Clustering Job
# ============================================================================

def add_scheduled_clustering():
    """
    This shows how to add a scheduled clustering job that runs daily.
    Add this to modal_fastapi.py after the existing functions.
    """
    
    code = """
@app.function(
    volumes={"/data": vol},
    image=image,
    schedule=modal.Period(days=1),  # Run once per day
    timeout=600
)
def scheduled_daily_clustering():
    '''
    Scheduled job that runs clustering on warehouse data once per day.
    This automatically clusters any new survey respondents added since the last run.
    '''
    from clustering_pipeline import ClusteringPipeline
    from neon_update_datalake import getengine
    import time
    
    print("=" * 70)
    print("SCHEDULED CLUSTERING JOB STARTED")
    print("=" * 70)
    print(f"Time: {datetime.now().isoformat()}")
    
    try:
        engine = getengine()
        pipeline = ClusteringPipeline(
            engine=engine,
            warehouse_table_name="datawarehouse_table",
            results_dir="/data/results"
        )
        
        results = pipeline.run_clustering()
        
        print("=" * 70)
        print("SCHEDULED CLUSTERING JOB COMPLETED")
        print("=" * 70)
        print(f"Status: {results['status']}")
        print(f"Silhouette Score: {results.get('silhouette_score', 'N/A')}")
        print(f"Files saved: {len(results.get('files_saved', []))}")
        
        return results
    
    except Exception as e:
        print(f"ERROR in scheduled clustering: {e}")
        return {"status": "error", "error": str(e)}
"""
    
    return code


# ============================================================================
# OPTION 3: Clustering After New Survey Upload
# ============================================================================

def add_post_upload_clustering():
    """
    Modify the existing process_survey_background function to trigger clustering
    after data is stored in the warehouse.
    
    Add this after the warehouse update in process_survey_background():
    """
    
    code = """
# At the end of process_survey_background(), after warehouse update:

# ✨ TRIGGER CLUSTERING ✨
print(f"[{job_id}] Survey processed. Triggering clustering on updated warehouse...")

current_job = job_store.get(job_id, {})
current_job.update({
    "progress": 90,
    "message": "Running clustering on updated warehouse data..."
})
job_store[job_id] = current_job

try:
    from clustering_pipeline import ClusteringPipeline
    
    pipeline = ClusteringPipeline(
        engine=engine,
        warehouse_table_name="datawarehouse_table",
        results_dir="/data/results"
    )
    
    clustering_results = pipeline.run_clustering()
    
    print(f"[{job_id}] Clustering complete: {clustering_results['status']}")
    
    final_result["clustering"] = clustering_results
    
except Exception as clustering_error:
    print(f"[{job_id}] Clustering failed: {clustering_error}")
    final_result["clustering"] = {"status": "error", "error": str(clustering_error)}

# Update final progress
current_job = job_store.get(job_id, {})
current_job.update({
    "progress": 100,
    "status": "completed",
    "message": "Survey uploaded, normalized, and clustered successfully!",
    "results": final_result
})
job_store[job_id] = current_job
"""
    
    return code


# ============================================================================
# COMPLETE INTEGRATION EXAMPLE
# ============================================================================

def full_integration_example():
    """
    Shows a complete integration of clustering into the Modal pipeline.
    This is what the modified modal_fastapi.py would look like.
    """
    
    example = """
# In modal_fastapi.py, after existing imports:

import sys
sys.path.insert(0, "/root")
from clustering_pipeline import ClusteringPipeline
from neon_update_datalake import getengine

# ... existing app configuration ...

# ============================================================================
# EXISTING FUNCTIONS (process_survey_background, etc.)
# ============================================================================

@app.function(...)
def process_survey_background(job_id: str, csv_data: str, filename: str):
    # ... existing code ...
    
    # After warehouse update:
    print(f"[{job_id}] Triggering clustering...")
    
    try:
        engine = getengine()
        pipeline = ClusteringPipeline(engine, "datawarehouse_table", "/data/results")
        clustering_results = pipeline.run_clustering()
        final_result["clustering"] = clustering_results
    except Exception as e:
        final_result["clustering"] = {"status": "error", "error": str(e)}


# ============================================================================
# NEW CLUSTERING ENDPOINTS
# ============================================================================

@app.function(volumes={"/data": vol}, image=image, timeout=600, memory=2048)
@modal.web_endpoint(method="POST")
def trigger_clustering_api():
    '''On-demand clustering endpoint'''
    engine = getengine()
    pipeline = ClusteringPipeline(engine, "datawarehouse_table", "/data/results")
    return pipeline.run_clustering()


@app.function(volumes={"/data": vol}, image=image, timeout=600, memory=2048)
@modal.web_endpoint(method="GET")
def get_clustering_status():
    '''Get clustering status and available results'''
    results_dir = Path("/data/results")
    files = list(results_dir.glob("*.csv")) + list(results_dir.glob("*.txt"))
    return {
        "status": "ready",
        "files_found": len(files),
        "files": [f.name for f in files]
    }


@app.function(volumes={"/data": vol}, image=image, schedule=modal.Period(days=1))
def daily_clustering():
    '''Scheduled daily clustering job'''
    engine = getengine()
    pipeline = ClusteringPipeline(engine, "datawarehouse_table", "/data/results")
    return pipeline.run_clustering()
"""
    
    return example


if __name__ == "__main__":
    print("=" * 70)
    print("CLUSTERING PIPELINE INTEGRATION GUIDE")
    print("=" * 70)
    print()
    print("Option 1: Add on-demand clustering endpoint")
    print(add_clustering_endpoint_to_fastapi())
    print()
    print("Option 2: Add scheduled daily clustering")
    print(add_scheduled_clustering())
    print()
    print("Option 3: Trigger clustering after survey upload")
    print(add_post_upload_clustering())
    print()
    print("Full integration example:")
    print(full_integration_example())
