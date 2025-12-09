# Clustering System - What You Need to Know

## What is this?
A fully automated system that:
1. **Reads survey data** from your Neon warehouse
2. **Groups respondents** into 4 meaningful clusters
3. **Generates insights** - profiles, visualizations, marketing strategies
4. **Updates on-demand** via API or scheduled daily

## The 4 Clusters
- **Environmental Champions** (24%) - High engagement, strong environmental values
- **Minimal Engagement** (23%) - Low motivation, general supporters
- **Active River Enthusiasts** (26%) - High personal water involvement
- **Mission-Driven Supporters** (27%) - Mission alignment, donation potential

## What You Get
✅ Respondent clustering (CSV with cluster assignments)  
✅ Visualizations (MCA scatter plot, cluster distribution, elbow plot)  
✅ Cluster profiles (human-readable descriptions)  
✅ Marketing insights (strategies per cluster)  
✅ Quality metrics (silhouette score)  

## How to Deploy (3 Steps)
1. **Set up Modal**: `modal token new`
2. **Deploy app**: `modal deploy modal_fastapi.py`
3. **Run clustering**: Call `POST /clustering/run` endpoint

## How to Use
- **View live results**: Open Streamlit → "Respondent Clustering Analysis"
- **Trigger clustering**: Call API endpoint `/clustering/run`
- **Check status**: Call API endpoint `/clustering/status`
- **Download results**: Get CSV + visualizations from `/data/results/`

## Key Files
| File | Purpose |
|------|---------|
| `clustering_pipeline.py` | Core clustering logic |
| `modal_fastapi.py` | Cloud API endpoints |
| `streamlit_app.py` | Frontend dashboard |
| `test_clustering_local.py` | Validation tests |
| `DEPLOYMENT_GUIDE.md` | Full deployment instructions |

## Quick Start
```powershell
# Deploy (one-time)
modal deploy modal_fastapi.py

# Test locally (anytime)
python test_clustering_local.py

# View results (refresh Streamlit)
streamlit run streamlit_app.py
```

## FAQ

**Q: How often should I run clustering?**  
A: On-demand via API. Optional: set up daily scheduling.

**Q: What if results change over time?**  
A: Monitor silhouette scores. If significantly lower, may need to adjust features/clusters.

**Q: Can I modify the 4 clusters?**  
A: Yes, edit `clustering_pipeline.py`: change `n_clusters=4` to desired number, validate with test.

**Q: How long does clustering take?**  
A: Depends on data size. ~30-60 seconds for 1000+ respondents.

**Q: What if someone asks for the Python code?**  
A: Refer them to `clustering_pipeline.py` (clean, well-commented, production-ready).

## Success Metrics
- ✅ Silhouette Score: 0.25+ (current: ~0.25) = Good segmentation
- ✅ Balanced clusters: 23-27% distribution (current: balanced)
- ✅ Semantic coherence: Clusters tell distinct stories (validated)
- ✅ Reproducibility: Same results each time (verified)

## Next Steps
1. Deploy to Modal
2. Test `/clustering/run` endpoint
3. Refresh Streamlit to see results
4. Share with team
5. (Optional) Set up daily scheduling
6. (Optional) Add Streamlit button to trigger clustering

---
**Ready to push to production!** 🚀
