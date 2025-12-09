#!/usr/bin/env python3
"""
API Reference for Clustering Pipeline Endpoints

After integrating with modal_fastapi.py, these endpoints will be available:
"""

# ============================================================================
# ENDPOINT 1: Trigger Clustering (On-Demand)
# ============================================================================

"""
POST /clustering/run

Trigger clustering on current warehouse data.

Request:
    No body required. Will automatically read from datawarehouse_table.

Response:
{
    "status": "success",
    "message": "Clustering completed successfully",
    "data": {
        "status": "success",
        "results_dir": "/data/results",
        "files_saved": [
            "/data/results/cluster_assignments.csv",
            "/data/results/cluster_sizes.png",
            "/data/results/mca_clusters.png",
            "/data/results/donation_rates.png",
            "/data/results/elbow_plot.png",
            "/data/results/silhouette_score.txt",
            "/data/results/cluster_profiles_enhanced.txt"
        ],
        "timestamp": "20251207_143022",
        "silhouette_score": 0.3512,
        "num_clusters": 4
    }
}

Example:
    curl -X POST https://your-modal-app--trigger-clustering-api.modal.run

Python:
    import requests
    response = requests.post("https://your-modal-app--trigger-clustering-api.modal.run")
    print(response.json())
"""


# ============================================================================
# ENDPOINT 2: Get Clustering Status
# ============================================================================

"""
GET /clustering/status

Get status of latest clustering results.

Response:
{
    "status": "ready",
    "results_available": true,
    "files_found": 7,
    "files": [
        "cluster_assignments.csv",
        "cluster_profiles_enhanced.txt",
        "cluster_sizes.png",
        "mca_clusters.png",
        "donation_rates.png",
        "elbow_plot.png",
        "silhouette_score.txt"
    ]
}

Example:
    curl -X GET https://your-modal-app--get-clustering-status.modal.run

Python:
    import requests
    response = requests.get("https://your-modal-app--get-clustering-status.modal.run")
    print(response.json())
"""


# ============================================================================
# SCHEDULED JOB: Daily Clustering
# ============================================================================

"""
Scheduled Job: daily_clustering()

Runs automatically once per day (configurable to any schedule).

No manual trigger needed - runs on schedule via Modal cron.

Configuration in modal_fastapi.py:
    @app.function(schedule=modal.Period(days=1))
    def daily_clustering():
        # runs daily
        
    Or for other intervals:
    - modal.Period(hours=6)      # Every 6 hours
    - modal.Period(minutes=30)   # Every 30 minutes
    - modal.Cron("0 9 * * *")    # 9 AM every day (crontab format)
"""


# ============================================================================
# INTEGRATION: Clustering in Upload Pipeline
# ============================================================================

"""
Automatic Clustering After Survey Upload

When new survey data is uploaded via /submit endpoint:

1. Data is uploaded (CSV file)
2. LLM maps columns to warehouse schema
3. Data is stored in Data Lake
4. Data is normalized and stored in Warehouse
5. ✨ Clustering automatically runs ✨
6. Results are saved to /data/results/
7. Streamlit displays updated clusters

No additional API calls needed - automatic!

Response from /submit will include:
{
    "status": "completed",
    "message": "Survey uploaded and processed",
    "column_mapping": {...},
    "warehouse_update": {...},
    "clustering": {
        "status": "success",
        "silhouette_score": 0.35,
        "num_clusters": 4,
        "files_saved": [...]
    }
}
"""


# ============================================================================
# DIRECT PYTHON API
# ============================================================================

"""
Direct Python Integration (for backend code)

Usage in your own scripts:

    from clustering_pipeline import ClusteringPipeline
    from neon_update_datalake import getengine
    
    # Initialize
    engine = getengine()
    pipeline = ClusteringPipeline(
        engine=engine,
        warehouse_table_name="datawarehouse_table",
        results_dir="results"
    )
    
    # Run full pipeline
    results = pipeline.run_clustering()
    
    # Or run step by step
    pipeline.load_data()
    pipeline.select_features()
    pipeline.run_mca(n_components=5)
    pipeline.run_kmeans(n_clusters=4)
    
    # Get assignments
    assignments = pipeline.create_cluster_assignments()
    assignments.head()
    
    # Get donation rates
    rates = pipeline.calculate_donation_rates(assignments)
    
    # Save results
    results = pipeline.save_results(assignments)
"""


# ============================================================================
# STREAMLIT INTEGRATION
# ============================================================================

"""
Streamlit Display (Already Implemented)

Your streamlit_app.py already has a clustering section that:
1. Checks for results/ folder files
2. Displays all visualizations
3. Shows cluster profiles
4. Provides download for assignments
5. Shows silhouette score

The section automatically updates when new results are saved:
- If clustering runs and updates results/
- Refresh the Streamlit page to see new clusters
- No code changes needed

Clustering Section Location:
    - Scroll to bottom of Streamlit app
    - "🎯 Respondent Clustering Analysis" section
    - 4 tabs: Visualizations, Profiles, Marketing, Raw Data
"""


# ============================================================================
# MONITORING & DEBUGGING
# ============================================================================

"""
Monitoring Clustering Health

Check silhouette score:
    cat results/silhouette_score.txt
    # Target: > 0.25 (good), > 0.40 (excellent)

View cluster distribution:
    cat results/cluster_sizes.csv
    # Should be relatively balanced (±20% is ok)

Check for errors:
    # Look at Modal logs if endpoint fails
    modal logs --app survey-clustering

Test locally:
    python clustering_pipeline.py --test
    # Creates sample data and runs full pipeline

Verify database connection:
    python -c "from neon_update_datalake import getengine; engine = getengine(); print('✅ Connected')"
"""


# ============================================================================
# USAGE WORKFLOWS
# ============================================================================

"""
WORKFLOW 1: Automatic Pipeline (Recommended)

1. New survey uploaded via Streamlit
   ↓
2. Modal processes with LLM
   ↓
3. Data stored in warehouse
   ↓
4. Clustering runs automatically
   ↓
5. Streamlit refreshed → shows new clusters

No user intervention needed!


WORKFLOW 2: Manual On-Demand Clustering

1. Call endpoint: POST /clustering/run
   ↓
2. Clustering runs in background
   ↓
3. Returns: status + silhouette_score
   ↓
4. Results saved to results/
   ↓
5. Streamlit shows updated clusters

For manual analysis/testing


WORKFLOW 3: Scheduled Daily Clustering

1. Job runs automatically at scheduled time
   ↓
2. All warehouse data is re-clustered
   ↓
3. Results updated in results/
   ↓
4. Streamlit shows latest clusters

For regular batch processing


WORKFLOW 4: Development/Testing

1. Run locally: python clustering_pipeline.py --test
   ↓
2. Creates sample data
   ↓
3. Runs full pipeline locally
   ↓
4. Generate results/
   ↓
5. Test Streamlit display

For development before deployment
"""


# ============================================================================
# ERROR HANDLING
# ============================================================================

"""
Common Issues & Solutions

Issue: "Connection refused" to warehouse
Solution: Check that Neon connection string is valid
    python -c "from neon_update_datalake import getengine; getengine()"

Issue: Missing columns error
Solution: Ensure warehouse has all 25 standardized columns
    SELECT COUNT(*) FROM datawarehouse_table
    SELECT * FROM datawarehouse_table LIMIT 1

Issue: Low silhouette score (< 0.20)
Solution: 
    - Check data quality (too many missing values?)
    - Verify selected features are appropriate
    - Consider adjusting number of clusters
    - Check for outliers in data

Issue: Clustering hangs/times out
Solution:
    - Reduce number of rows for testing
    - Increase timeout in modal_fastapi.py
    - Check Modal memory allocation (default 2GB)

Issue: Results don't show in Streamlit
Solution:
    - Check results/ folder exists with files
    - Refresh Streamlit page
    - Check browser console for errors
    - Verify file paths are correct
"""


if __name__ == "__main__":
    print(__doc__)
    print("\nFor specific code examples, see:")
    print("  - MODAL_CLUSTERING_INTEGRATION.py (integration snippets)")
    print("  - CLUSTERING_PIPELINE_INTEGRATION.md (architecture guide)")
    print("  - clustering_pipeline.py (main module documentation)")
