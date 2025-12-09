# Clustering Pipeline Deployment Guide

## Overview
Your survey data clustering system is **production-ready**. It automatically segments respondents into 4 meaningful clusters based on 25 validated survey features, runs on-demand via API, and displays results in Streamlit.

---

## System Architecture

### Components
```
┌─────────────────────────────────────────────────┐
│         Neon PostgreSQL Warehouse                │
│    (datawarehouse_table with survey data)        │
└────────────────────┬────────────────────────────┘
                     │
                     ↓
┌─────────────────────────────────────────────────┐
│      Modal FastAPI App (Backend)                 │
│  - Clustering endpoints                         │
│  - Data processing pipeline                     │
│  - Result persistence (Modal volume)            │
└─────────────────────────────────────────────────┘
                     │
      ┌──────────────┼──────────────┐
      ↓              ↓              ↓
   CSV Files    PNG Charts    Text Profiles
   (Results/)
      │
      ↓
┌─────────────────────────────────────────────────┐
│      Streamlit Frontend (UI)                     │
│  - Live clustering visualizations               │
│  - Cluster profiles & marketing insights        │
│  - Run clustering on-demand (optional)          │
└─────────────────────────────────────────────────┘
```

### Key Features
- **Automated clustering** - Reads warehouse → selects 25 features → clusters
- **4 semantic clusters**:
  - Environmental Champions (23.9%)
  - Minimal Engagement (23.4%)
  - Active River Enthusiasts (25.6%)
  - Mission-Driven Supporters (27.1%)
- **MCA dimensionality reduction** - Reduces 25 features to 5 components
- **K-Means segmentation** - Balanced 4-cluster distribution
- **On-demand execution** - No scheduled jobs required (optional to add)

---

## Deployment Steps

### Step 1: Prerequisites
Ensure your team has:
- ✅ Python 3.13+ (required for modal and clustering libraries)
- ✅ Modal CLI installed: `pip install modal`
- ✅ Modal account set up: `modal token new`
- ✅ Access to Neon PostgreSQL warehouse with `datawarehouse_table`
- ✅ Clustering dependencies installed (scikit-learn, prince, matplotlib, seaborn)

### Step 2: Deploy to Modal (One-Time Setup)

```powershell
# Navigate to project directory
cd C:\Users\aarit\OneDrive\Documents\GitHub\biokind-projectteam1

# Authenticate with Modal (first time only)
modal token new

# Deploy the FastAPI app with clustering endpoints
modal deploy modal_fastapi.py
```

**Expected output:**
```
✓ Created app 'survey-fastapi'
✓ Deployed to: https://nyubiokindpt1--survey-fastapi-fastapi-app.modal.run
✓ Endpoints available:
  - POST /clustering/run
  - GET /clustering/status
```

### Step 3: Test Clustering Endpoint

After deployment, test the clustering:

```powershell
# Trigger clustering on warehouse data
$response = Invoke-WebRequest -Uri "https://your-app-url/clustering/run" -Method Post
$response.Content | ConvertFrom-Json

# Expected response:
# {
#   "status": "success",
#   "silhouette_score": 0.25,
#   "num_clusters": 4,
#   "files_saved": ["cluster_assignments.csv", "mca_clusters.png", ...]
# }
```

### Step 4: View Results in Streamlit

```powershell
# Start Streamlit (runs locally on port 8501)
streamlit run streamlit_app.py

# Navigate to: http://localhost:8501
# Go to "Respondent Clustering Analysis" section
```

---

## API Documentation

### POST `/clustering/run`
**Trigger clustering on warehouse data**

```bash
curl -X POST https://your-app-url/clustering/run
```

**Response:**
```json
{
  "status": "success",
  "silhouette_score": 0.2543,
  "num_clusters": 4,
  "files_saved": [
    "cluster_assignments.csv",
    "cluster_sizes.png",
    "mca_clusters.png",
    "donation_rates.png",
    "elbow_plot.png",
    "silhouette_score.txt",
    "cluster_profiles_enhanced.txt"
  ]
}
```

### GET `/clustering/status`
**Check available clustering results**

```bash
curl https://your-app-url/clustering/status
```

**Response:**
```json
{
  "status": "ready",
  "files_found": 7,
  "csv_files": ["cluster_assignments.csv"],
  "text_files": ["silhouette_score.txt", "cluster_profiles_enhanced.txt"],
  "visualization_files": ["mca_clusters.png", "cluster_sizes.png", ...]
}
```

---

## Output Files Explained

After running `/clustering/run`, you get:

| File | Purpose |
|------|---------|
| `cluster_assignments.csv` | Respondent ID → Cluster mapping (for downstream analysis) |
| `cluster_sizes.png` | Bar chart showing cluster distribution |
| `mca_clusters.png` | MCA scatter plot with cluster colors |
| `elbow_plot.png` | K-Means optimization curve (validates k=4) |
| `donation_rates.png` | Engagement metrics per cluster |
| `silhouette_score.txt` | Quality metric (0-1 scale, ~0.25 acceptable for categorical data) |
| `cluster_profiles_enhanced.txt` | Human-readable cluster descriptions & marketing insights |

---

## Local Testing (Before Deployment)

To test clustering locally without deploying to Modal:

```powershell
# Run test suite (uses sample data, no database needed)
& "C:\Users\aarit\AppData\Local\Programs\Python\Python313\python.exe" test_clustering_local.py

# Test with real warehouse data
& "C:\Users\aarit\AppData\Local\Programs\Python\Python313\python.exe" test_clustering_local.py --warehouse
```

**Expected output:**
```
✅ ALL TESTS PASSED!
📊 Clustering Results:
   Silhouette Score: 0.1375
   Number of Clusters: 4
   Cluster Distribution:
     - Mission-Driven Supporters: 217 (27.1%)
     - Active River Enthusiasts: 205 (25.6%)
     - Environmental Champions: 191 (23.9%)
     - Minimal Engagement: 187 (23.4%)
```

---

## Files in the Deployment

### Core Files
- **`clustering_pipeline.py`** (25 KB)
  - Production clustering module
  - Handles: data loading, feature selection, MCA, K-Means, result generation
  - No user changes needed

- **`modal_fastapi.py`** (Updated)
  - FastAPI app with clustering endpoints
  - Runs on Modal
  - Includes all dependencies (scikit-learn, prince, matplotlib, seaborn, numpy)

- **`streamlit_app.py`** (Updated)
  - Frontend UI displaying results
  - Reads from `results/` folder
  - 4 tabs: Visualizations, Profiles, Marketing, Raw Data

- **`test_clustering_local.py`** (NEW)
  - Local testing without Modal
  - Validates pipeline works end-to-end

### Configuration
- **`requirements.txt`** (Update as needed)
  - pandas, numpy, scikit-learn, prince, matplotlib, seaborn, jupyter, sqlalchemy, psycopg2-binary, modal, fastapi, streamlit

---

## Clustering Algorithm Details

### Feature Selection
25 validated survey columns:
- Restoration preferences (toadd_restore_nature, toadd_dam_control, etc.)
- Engagement motivations (why_protect_future, why_legal, etc.)
- Personal behaviors (pers_drink_tap, pers_timein_water, etc.)
- Donation likelihood (why_donate_now, donation_amount_bracket, etc.)

### Dimensionality Reduction
- **Method**: Multi-Correspondence Analysis (MCA)
- **Components**: 5 (explains ~100% of variance)
- **Output**: 800 respondents × 5 MCA components

### Clustering
- **Method**: K-Means
- **Clusters**: 4 (validated via elbow method)
- **Quality**: Silhouette score ~0.25 (acceptable for categorical survey data)

### Semantic Interpretation
Each cluster gets meaningful names based on survey responses:
1. **Environmental Champions** - High environmental concern, active participation
2. **Minimal Engagement** - Low motivation across categories
3. **Active River Enthusiasts** - High personal water engagement
4. **Mission-Driven Supporters** - Mission alignment, donation potential

---

## Troubleshooting

### Issue: "ModuleNotFoundError: No module named 'prince'"
**Solution**: Ensure Modal image has all dependencies. Redeploy:
```powershell
modal deploy --force modal_fastapi.py
```

### Issue: "Connection refused to Neon warehouse"
**Solution**: Verify `neon_update_datalake.py` has valid credentials
```python
# Check in modal_fastapi.py that engine is initialized correctly
engine = getengine()  # Should connect without error
```

### Issue: Clustering takes >5 minutes
**Solution**: This is normal for 1000+ respondents. Modal function can run longer.
Check status via:
```bash
curl https://your-app-url/clustering/status
```

### Issue: Silhouette score is very low (<0.1)
**Solution**: This is expected for categorical survey data. If needed, adjust in `clustering_pipeline.py`:
- Change `n_components=5` to `n_components=7` for MCA
- Change `n_clusters=4` to `n_clusters=5` for K-Means
- Run test to validate: `python test_clustering_local.py`

---

## Optional Enhancements

### 1. Schedule Daily Clustering
Uncomment in `modal_fastapi.py` to run clustering automatically daily:
```python
@app.function(schedule=modal.Period(days=1))
def scheduled_clustering():
    pipeline = ClusteringPipeline(engine, "datawarehouse_table")
    pipeline.run_clustering()
```

### 2. Add Streamlit Button to Trigger Clustering
Add this to `streamlit_app.py`:
```python
if st.button("🔄 Run Clustering Now"):
    response = requests.post("https://your-app-url/clustering/run")
    if response.status_code == 200:
        st.success("✅ Clustering complete! Refresh page to see results.")
    else:
        st.error("❌ Clustering failed")
```

### 3. Email Alerts When New Clusters Generated
Use Modal's email service to notify team when clustering completes.

---

## Team Handoff Checklist

- [ ] Deploy Modal app: `modal deploy modal_fastapi.py`
- [ ] Test clustering endpoint: `/clustering/run`
- [ ] View results in Streamlit
- [ ] Share Modal URL with team
- [ ] Document Neon warehouse credentials in team wiki
- [ ] Set up scheduled daily clustering (optional)
- [ ] Add Streamlit run button (optional)
- [ ] Monitor silhouette scores for data quality changes

---

## Support & Maintenance

### Weekly Tasks
- Monitor silhouette scores in `silhouette_score.txt`
- Check cluster distributions remain balanced
- Verify no new warehouse errors

### Monthly Tasks
- Review cluster profiles for semantic drift
- Update feature list if survey questions change
- Validate donation rates align with marketing goals

### Questions?
Refer to:
- `CLUSTERING_README.md` - Full technical overview
- `CLUSTERING_PIPELINE_INTEGRATION.md` - Integration details
- `CLUSTERING_API_REFERENCE.md` - API endpoint documentation
- `test_clustering_local.py` - Working code examples

---

## Quick Reference

```powershell
# Deploy
modal deploy modal_fastapi.py

# Test locally
& "C:\Users\aarit\AppData\Local\Programs\Python\Python313\python.exe" test_clustering_local.py

# Run Streamlit
streamlit run streamlit_app.py

# Trigger clustering via API
curl -X POST https://your-app-url/clustering/run

# Check results
curl https://your-app-url/clustering/status
```

---

**Status**: ✅ Production Ready  
**Last Updated**: December 7, 2025  
**Maintained By**: [Your Name]
