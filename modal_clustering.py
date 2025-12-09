#!/usr/bin/env python3
"""
Modal app for clustering analysis endpoints.
Separated from main FastAPI app for better organization.
"""
import modal
from pathlib import Path

# Create separate Modal app for clustering
clustering_app = modal.App("clustering-api")

# Reference existing volume
vol = modal.Volume.from_name("Riverkeeper-Surveys-Volume", create_if_missing=True)

# Image with clustering dependencies
clustering_image = modal.Image.debian_slim().pip_install(
    "fastapi", 
    "pandas", 
    "uvicorn",
    "requests",
    "sqlalchemy",
    "psycopg2-binary",
    "scikit-learn",
    "prince",
    "matplotlib",
    "seaborn",
    "numpy"
).add_local_file("neon_update_datalake.py", remote_path="/root/neon_update_datalake.py").add_local_file("clustering/clustering_pipeline.py", remote_path="/root/clustering/clustering_pipeline.py")

@clustering_app.function(
    volumes={"/data": vol}, 
    image=clustering_image,
    timeout=1800,  # 30 minutes for clustering
    memory=2048,   # More memory for ML operations
    cpu=2.0
)
def run_clustering():
    """
    Trigger clustering on current warehouse data.
    
    Reads all respondents from warehouse, performs MCA + K-Means clustering,
    and saves results (visualizations, profiles, assignments).
    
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
        print("Starting clustering analysis...")
        
        # Import clustering module and dependencies
        import sys
        sys.path.insert(0, "/root")
        from clustering.clustering_pipeline import ClusteringPipeline
        from neon_update_datalake import getengine
        
        # Get database engine
        engine = getengine()
        
        # Create and run clustering pipeline
        pipeline = ClusteringPipeline(
            engine=engine,
            warehouse_table_name="datawarehouse_table",
            results_dir="/data/results"
        )
        
        results = pipeline.run_clustering()
        
        # Commit volume to persist results
        vol.commit()
        
        if results['status'] == 'success':
            print(f"Clustering completed: silhouette score {results['silhouette_score']}")
            return {
                "status": "success",
                "message": "Clustering completed successfully",
                "data": results
            }
        else:
            raise Exception(results.get('error', 'Unknown error'))
    
    except Exception as e:
        print(f"Clustering error: {e}")
        import traceback
        traceback.print_exc()
        return {"status": "error", "error": str(e)}


@clustering_app.function(
    volumes={"/data": vol}, 
    image=clustering_image
)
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


@clustering_app.function(
    volumes={"/data": vol}, 
    image=clustering_image
)
def get_clustering_file(filename: str):
    """
    Download a specific clustering result file.
    
    Args:
        filename: Name of the file to download
        
    Returns:
        File contents or error message
    """
    try:
        from pathlib import Path
        file_path = Path("/data/results") / filename
        
        if not file_path.exists():
            return {"status": "error", "message": f"File {filename} not found"}
        
        # Read file content
        if file_path.suffix == ".csv":
            import pandas as pd
            df = pd.read_csv(file_path)
            return {
                "status": "success",
                "filename": filename,
                "content_type": "csv",
                "data": df.to_dict(orient="records")
            }
        elif file_path.suffix == ".txt":
            with open(file_path, 'r') as f:
                content = f.read()
            return {
                "status": "success",
                "filename": filename,
                "content_type": "text",
                "data": content
            }
        else:
            return {"status": "error", "message": f"Unsupported file type: {file_path.suffix}"}
    
    except Exception as e:
        return {"status": "error", "message": str(e)}


@clustering_app.function(volumes={"/data": vol}, image=clustering_image)
@modal.asgi_app()
def clustering_fastapi_app():
    """FastAPI app specifically for clustering endpoints."""
    from fastapi import FastAPI, HTTPException
    from typing import Dict, Any
    
    web_app = FastAPI(title="Clustering Analysis API", description="Clustering endpoints for survey analysis")
    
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
        """Clustering API health check."""
        return {
            "status": "ok",
            "message": "Clustering Analysis API is running",
            "endpoints": ["/run", "/status", "/file/{filename}"]
        }
    
    @web_app.post("/run")
    def trigger_clustering():
        """Trigger clustering analysis."""
        try:
            result = run_clustering.remote()
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    
    @web_app.get("/status")
    def clustering_status():
        """Get clustering results status."""
        try:
            result = get_clustering_status.remote()
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    
    @web_app.get("/file/{filename}")
    def download_file(filename: str):
        """Download a clustering result file."""
        try:
            result = get_clustering_file.remote(filename)
            if result["status"] == "error":
                raise HTTPException(status_code=404, detail=result["message"])
            return result
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))
    
    return web_app


if __name__ == "__main__":
    print("Deploy clustering API with: modal deploy modal_clustering.py")