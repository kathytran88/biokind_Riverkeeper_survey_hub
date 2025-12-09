# Clustering Pipeline Integration Guide

## Architecture Overview

Your pipeline now has a new **Scheduled Clustering Job** component that sits between the Data Warehouse and the Results output:

```
New Survey Data
    ↓
Orchestration (Modal) → [LLM Column Mapping]
    ↓
RAW DATA LAKE (preserves all columns)
    ↓
DATA WAREHOUSE (normalized to 25 standard columns)
    ↓
✨ Scheduled Job: CLUSTERING ALGO ✨  ← YOUR NEW MODULE
    ↓
CLUSTERING RESULTS (cluster assignments, visualizations, profiles)
```

## How It Works

### 1. **Clustering Pipeline Module** (`clustering_pipeline.py`)

The new `ClusteringPipeline` class:
- **Reads** normalized data from the warehouse (Neon database)
- **Selects** 25 pre-validated survey features
- **Runs MCA** (Multi-Correspondence Analysis) for dimensionality reduction
- **Performs K-Means** clustering with k=4
- **Generates** 4 cluster semantic profiles
- **Saves** results to `results/` folder:
  - `cluster_assignments.csv` - Respondent → Cluster mapping
  - `cluster_profiles_enhanced.txt` - Detailed cluster descriptions
  - `cluster_sizes.png` - Distribution chart
  - `mca_clusters.png` - MCA scatter plot
  - `donation_rates.png` - Engagement rates
  - `elbow_plot.png` - K selection validation
  - `silhouette_score.txt` - Cluster quality metric

### 2. **Modal Integration** (Scheduled Job)

The clustering can run as a **scheduled Modal function** that:
- Is triggered after new data is stored in the warehouse
- Automatically clusters the new respondents
- Updates the results folder with fresh visualizations
- Persists cluster assignments to the warehouse

## Three Usage Modes

### Mode 1: Local Python Module (Development)

```python
from clustering_pipeline import ClusteringPipeline
from neon_update_datalake import getengine

# Get database engine
engine = getengine()

# Create and run clustering pipeline
pipeline = ClusteringPipeline(
    engine=engine,
    warehouse_table_name="datawarehouse_table",
    results_dir="results"
)

results = pipeline.run_clustering()
print(results)
```

### Mode 2: Via Modal (Production - Scheduled)

```bash
# Run the clustering job via Modal (deployed to cloud)
modal run clustering_pipeline.py
```

This can be scheduled to run:
- After each new survey upload
- Daily/Weekly batch clustering
- On-demand via API endpoint

### Mode 3: As API Endpoint (Via Modal FastAPI)

Add to `modal_fastapi.py`:

```python
@app.function(volumes={"/data": vol}, image=image, timeout=600)
@modal.web_endpoint(method="POST")
def trigger_clustering():
    """API endpoint to trigger clustering job on new warehouse data."""
    from clustering_pipeline import ClusteringPipeline
    import sys
    sys.path.insert(0, "/root")
    from neon_update_datalake import getengine
    
    engine = getengine()
    pipeline = ClusteringPipeline(
        engine=engine,
        warehouse_table_name="datawarehouse_table",
        results_dir="/data/results"
    )
    
    results = pipeline.run_clustering()
    
    return {
        "status": "success",
        "message": "Clustering completed",
        "results": results
    }
```

Then call via:
```bash
curl -X POST https://your-modal-app--trigger-clustering.modal.run
```

## Integration Steps

### Step 1: Verify Database Connection
```python
from neon_update_datalake import getengine
engine = getengine()

# Test connection
df = pd.read_sql("SELECT COUNT(*) FROM datawarehouse_table", engine)
print(f"Warehouse has {df.iloc[0,0]} rows")
```

### Step 2: Run Clustering Locally First
```bash
cd biokind-projectteam1
python -m pip install prince scikit-learn matplotlib seaborn
python clustering_pipeline.py --test
```

### Step 3: Deploy to Modal
```bash
modal deploy clustering_pipeline.py
```

### Step 4: Add to FastAPI for API Access
Integrate the `trigger_clustering()` endpoint into `modal_fastapi.py`

### Step 5: Add Scheduled Job (Optional)
```python
# In modal_fastapi.py
@app.function(schedule=modal.Period(days=1))  # Run daily
def scheduled_clustering():
    """Daily clustering job."""
    return trigger_clustering()
```

## Data Assumptions

The clustering pipeline assumes:
1. **Warehouse table exists** with standardized 25-column schema
2. **Data is normalized** (LLM has already mapped columns)
3. **Columns contain categorical data** (compatible with MCA)
4. **Constituent ID available** (for tracking respondent assignments)

## Customization

### Change Number of Clusters
In `ClusteringPipeline.run_kmeans()`:
```python
# Change from k=4 to k=5
self.run_kmeans(n_clusters=5)
```

### Add/Remove Features
In `ClusteringPipeline.SELECTED_FEATURES`:
```python
SELECTED_FEATURES = [
    # Add or remove feature names
    'new_feature_1',
    'new_feature_2',
    # ... etc
]
```

### Update Cluster Names
In `ClusteringPipeline.CLUSTER_SEMANTICS`:
```python
CLUSTER_SEMANTICS = {
    0: "Your Custom Name 1",
    1: "Your Custom Name 2",
    2: "Your Custom Name 3",
    3: "Your Custom Name 4"
}
```

## Expected Output

When clustering completes, you'll see:

```
======================================================================
CLUSTERING PIPELINE START
======================================================================
Loading data from warehouse table: datawarehouse_table
✅ Loaded 1200 rows × 25 columns

Selecting 25 features for clustering...
✅ Selected 25 features
   Data shape: (1200, 25)

Running MCA with 5 components...
✅ MCA complete
   Output shape: (1200, 5)
   Component 1 explains: 21.0%
   Component 2 explains: 20.4%
   Component 3 explains: 20.2%

Running K-Means with k=4...
✅ K-Means complete
   Silhouette Score: 0.3512
   Cluster distribution:
     Cluster 0 (Environmental Champions): 287 (23.9%)
     Cluster 1 (Minimal Engagement): 293 (24.4%)
     Cluster 2 (Active River Enthusiasts): 326 (27.2%)
     Cluster 3 (Mission-Driven Supporters): 294 (24.5%)

Saving results to results/...
✅ Saved: cluster_assignments.csv
✅ Saved: cluster_sizes.png
✅ Saved: mca_clusters.png
✅ Saved: donation_rates.png
✅ Saved: elbow_plot.png
✅ Saved: silhouette_score.txt
✅ Saved: cluster_profiles_enhanced.txt

All results saved to results

======================================================================
CLUSTERING PIPELINE COMPLETE
======================================================================

{
    "status": "success",
    "results_dir": "results",
    "files_saved": [...],
    "timestamp": "20251207_143022",
    "silhouette_score": 0.3512,
    "num_clusters": 4
}
```

## Next Steps

1. ✅ Test locally with `python clustering_pipeline.py --test`
2. ✅ Integrate with your Modal FastAPI app
3. ✅ Add scheduled job trigger
4. ✅ Update Streamlit to display live clustering results
5. ✅ Monitor cluster quality metrics over time
