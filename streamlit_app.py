"""
Riverkeeper Survey Data Hub - Streamlit Frontend
Upload, transform, and merge survey data with AI-powered column mapping
"""
import streamlit as st
import requests
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from io import StringIO
import os
from pathlib import Path

# Configuration
API_BASE = "https://nyubiokindpt1--survey-fastapi-fixed-fastapi-app.modal.run"
RESULTS_DIR = Path(__file__).parent / "results"


# Page config
st.set_page_config(
    page_title="Riverkeeper Survey Hub",
    page_icon="🌊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: 700;
        background: linear-gradient(135deg, #06b6d4, #3b82f6);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        text-align: center;
        margin-bottom: 0.5rem;
    }
    .subtitle {
        text-align: center;
        color: #64748b;
        margin-bottom: 2rem;
    }
    .stat-box {
        background: linear-gradient(135deg, #1e3a5f, #0f172a);
        padding: 1.5rem;
        border-radius: 12px;
        text-align: center;
        border: 1px solid #2d3748;
    }
    .stat-value {
        font-size: 2rem;
        font-weight: 700;
        color: #06b6d4;
    }
    .stat-label {
        color: #94a3b8;
        font-size: 0.875rem;
        text-transform: uppercase;
    }
    .success-box {
        background: rgba(16, 185, 129, 0.1);
        border: 1px solid rgba(16, 185, 129, 0.3);
        border-radius: 8px;
        padding: 1rem;
        color: #10b981;
    }
    .mapping-item {
        background: #1a2332;
        padding: 0.75rem;
        border-radius: 8px;
        margin: 0.5rem 0;
        font-family: monospace;
    }
</style>
""", unsafe_allow_html=True)

# Header
st.markdown('<h1 class="main-header">🌊 Riverkeeper Survey Hub</h1>', unsafe_allow_html=True)
st.markdown('<p class="subtitle">Upload, transform, and merge survey data with AI-powered column mapping</p>', unsafe_allow_html=True)

# Initialize session state for page navigation
if 'current_page' not in st.session_state:
    st.session_state.current_page = "warehouse"

# Sidebar
with st.sidebar:
    if st.button("🏠 Home", use_container_width=True, type="primary" if st.session_state.current_page == "warehouse" else "secondary"):
        st.session_state.current_page = "warehouse"
        st.rerun()
    
    if st.button("🎯 Clustering Analysis", use_container_width=True, type="primary" if st.session_state.current_page == "clustering" else "secondary"):
        st.session_state.current_page = "clustering"
        st.rerun()
        
    if st.button("💧Complete Survey Data", use_container_width=True, type="primary" if st.session_state.current_page == "complete" else "secondary" ):
        st.session_state.current_page = "complete"
        st.rerun()
    
    st.divider()
    st.header("⚙️ Settings")
    
    if st.button("🔄 Refresh Data", use_container_width=True):
        st.rerun()
    
    st.divider()
    

# =============================================================================
# PAGE: DATA WAREHOUSE PREVIEW
# =============================================================================
if st.session_state.current_page == "warehouse":
    # Main content
    col1, col2 = st.columns([1, 2])

    # Left column - Upload
    with col1:
        st.subheader("📤 Upload Survey Data")
        
        uploaded_file = st.file_uploader(
            "Choose a CSV file",
            type=["csv"],
            help="Upload a survey CSV file to process and merge with existing data"
        )
        
        if uploaded_file is not None:
            # Show file info
            st.info(f"📁 **{uploaded_file.name}** ({uploaded_file.size / 1024:.1f} KB)")
            
            # Preview uploaded data
            try:
                df_preview = pd.read_csv(uploaded_file)
                uploaded_file.seek(0)  # Reset file pointer
                
                with st.expander("👀 Preview uploaded data", expanded=False):
                    st.dataframe(df_preview.head(5), use_container_width=True)
                    st.caption(f"{len(df_preview)} rows × {len(df_preview.columns)} columns")
            except Exception as e:
                st.error(f"Error reading CSV: {e}")
            
            # Process button
            if st.button("🚀 Process & Merge Data", type="primary", use_container_width=True):
                with st.spinner("🤖 Processing with LLM column mapping..."):
                    try:
                        # Upload to API
                        files = {"file": (uploaded_file.name, uploaded_file.getvalue(), "text/csv")}
                        response = requests.post(f"{API_BASE}/submit", files=files, timeout=120)
                        
                        if response.status_code == 200:
                            result = response.json()
                            st.markdown(f"""
                            <div class="success-box">
                                ✅ <strong>Success!</strong><br>
                                {result.get('message', 'Data processed successfully')}
                            </div>
                            """, unsafe_allow_html=True)
                            
                            # Store result in session state for display
                            st.session_state['last_result'] = result
                            st.rerun()
                        else:
                            st.error(f"Error: {response.text}")
                            
                    except requests.exceptions.Timeout:
                        st.error("⏰ Request timed out. The LLM processing may take longer for large files.")
                    except Exception as e:
                        st.error(f"Error: {e}")

    # Right column - Data Preview
    with col2:
        st.subheader("🏠 Home")
        
        # Fetch summary data
        try:
            response = requests.get(f"{API_BASE}/warehouse_summary", timeout=30)
            summary = response.json()
            
            if summary.get("status") == "success" and summary.get("num_rows", 0) > 0:
                # Stats row
                stat_cols = st.columns(3)
                with stat_cols[0]:
                    st.metric("Total Rows", summary.get("num_rows", 0))
                with stat_cols[1]:
                    st.metric("Columns", summary.get("num_columns", 0))
                with stat_cols[2]:
                    st.metric("Surveys", summary.get("unique_constituents", 0))
                
                st.divider()
                
                # Tabs for different views
                tab1, tab2 = st.tabs(["📋 Data Preview", "🔗 Column Mapping"])
                
                with tab1:
                    # Data preview
                    sample_data = summary.get("sample_data", [])
                    if sample_data:
                        df = pd.DataFrame(sample_data)
                        st.dataframe(df, use_container_width=True, height=400)
                        st.caption(f"Showing {len(sample_data)} of {summary.get('num_rows', 0)} rows (max 10)")
                    else:
                        st.info("No sample data available")
                
                with tab2:
                    # Column mapping from last upload
                    if 'last_result' in st.session_state and st.session_state['last_result'].get('column_mapping'):
                        mapping = st.session_state['last_result']['column_mapping']
                        st.markdown("**Last upload's column mapping:**")
                        for source, target in mapping.items():
                            st.markdown(f"""
                            <div class="mapping-item">
                                <span style="color: #94a3b8;">{source}</span>
                                <span style="color: #10b981;"> → </span>
                                <span style="color: #06b6d4;">{target}</span>
                            </div>
                            """, unsafe_allow_html=True)
                    else:
                        st.info("Upload a CSV file to see column mapping results")
                        
                    # Show base schema
                    with st.expander("📐 Target Schema (24 columns)"):
                        schema_cols = [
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
                        for col in schema_cols:
                            st.code(col, language=None)
            else:
                st.info("📭 No data in warehouse yet. Upload a CSV file to get started!")
                
        except requests.exceptions.ConnectionError:
            st.error("❌ Cannot connect to API. Make sure the Modal app is deployed.")
        except Exception as e:
            st.error(f"Error loading data: {e}")

# ============================================================================
# CLUSTERING ANALYSIS SECTION
# ============================================================================
elif st.session_state.current_page == "clustering":
    st.markdown('<h2 style="text-align: center; color: #06b6d4;">🎯 Clustering Analysis</h2>', unsafe_allow_html=True)

    # Check if clustering results exist
    clustering_results_available = (RESULTS_DIR / "cluster_sizes.png").exists()

    if clustering_results_available:
        st.markdown("""
        <div style="background: rgba(16, 185, 129, 0.1); border: 1px solid rgba(16, 185, 129, 0.3); 
                    border-radius: 8px; padding: 1rem; margin-bottom: 1rem;">
            <strong style="color: #10b981;">✅ Clustering analysis available</strong><br>
            Multi-Correspondence Analysis (MCA) with K-Means clustering identifies 4 distinct respondent segments.
        </div>
        """, unsafe_allow_html=True)
        
        # Create tabs for clustering visualizations
        cluster_tab1, cluster_tab2, cluster_tab3, cluster_tab4 = st.tabs(
            ["📊 Visualizations", "👥 Cluster Profiles", "💡 Marketing Insights", "📈 Raw Data"]
        )
        
        with cluster_tab1:
            st.subheader("Clustering Visualizations")
            
            viz_col1, viz_col2 = st.columns(2)
            
            with viz_col1:
                st.markdown("**Elbow Method Plot**")
                if (RESULTS_DIR / "elbow_plot.png").exists():
                    st.image(str(RESULTS_DIR / "elbow_plot.png"), use_container_width=True)
                    st.caption("Shows optimal cluster count (k=4) using elbow method")
                
                st.markdown("**Cluster Distribution**")
                if (RESULTS_DIR / "cluster_sizes.png").exists():
                    st.image(str(RESULTS_DIR / "cluster_sizes.png"), use_container_width=True)
                    st.caption("Respondent count per cluster segment")
            
            with viz_col2:
                st.markdown("**MCA Cluster Visualization**")
                if (RESULTS_DIR / "mca_clusters.png").exists():
                    st.image(str(RESULTS_DIR / "mca_clusters.png"), use_container_width=True)
                    st.caption("Multi-Correspondence Analysis scatter plot with cluster coloring")
                
                st.markdown("**Donation Engagement Rates**")
                if (RESULTS_DIR / "donation_rates.png").exists():
                    st.image(str(RESULTS_DIR / "donation_rates.png"), use_container_width=True)
                    st.caption("Percentage of donors in each cluster (engagement metric)")
        
        with cluster_tab2:
            st.subheader("Detailed Cluster Profiles")
            
            # Load and display cluster profiles
            if (RESULTS_DIR / "cluster_profiles_enhanced.txt").exists():
                with open(RESULTS_DIR / "cluster_profiles_enhanced.txt", "r") as f:
                    profiles_text = f.read()
                st.markdown(profiles_text)
            else:
                st.info("Cluster profiles not available")
        
        with cluster_tab3:
            st.subheader("Marketing Strategies by Cluster")
            
            # Define marketing insights for each cluster
            marketing_insights = {
                "🌍 Environmental Champions": {
                    "description": "Highly engaged members focused on comprehensive environmental issues.",
                    "size": "237 respondents (18.9%)",
                    "engagement": "36.7% donor rate",
                    "strategy": [
                        "**Leadership Opportunities**: Recruit for advisory boards and advocacy campaigns",
                        "**Advanced Engagement**: Offer specialized conservation education programs",
                        "**Premium Giving**: Focus on major gifts and planned giving programs",
                        "**Content Focus**: In-depth environmental reports and policy analysis",
                        "**Events**: Exclusive conservation summit and expert panel discussions"
                    ]
                },
                "🌱 Minimal Engagement": {
                    "description": "Members with lower engagement levels across most activities.",
                    "size": "313 respondents (25.1%)",
                    "engagement": "6.4% donor rate",
                    "strategy": [
                        "**Onboarding**: Develop beginner-friendly introduction programs",
                        "**Awareness**: Focus on education about local water issues",
                        "**Low-barrier Entry**: Micro-volunteering opportunities and social media engagement",
                        "**Content Focus**: Simple, relatable stories about water conservation",
                        "**Retention**: Regular check-ins and community welcome initiatives"
                    ]
                },
                "🚣 Active River Enthusiasts": {
                    "description": "Active participants who engage in hands-on river activities.",
                    "size": "126 respondents (10.1%)",
                    "engagement": "41.3% donor rate",
                    "strategy": [
                        "**Experience-based**: Offer field trips, water testing, and hands-on restoration projects",
                        "**Community Building**: Create river enthusiast clubs and group outings",
                        "**Mid-level Giving**: Annual fund campaigns and program sponsorships",
                        "**Content Focus**: Adventure stories, field work updates, and ecological impact data",
                        "**Events**: Seasonal river cleanups and ecological monitoring workshops"
                    ]
                },
                "🎯 Mission-Driven Supporters": {
                    "description": "Mission-aligned supporters with strong advocacy focus.",
                    "size": "119 respondents (9.5%)",
                    "engagement": "6.7% donor rate",
                    "strategy": [
                        "**Advocacy Focus**: Legislative updates and policy impact opportunities",
                        "**Deep Dives**: Specialized training on environmental law and regulatory issues",
                        "**Strategic Giving**: Issue-specific donations (e.g., Superfund site remediation)",
                        "**Content Focus**: Policy analysis, regulatory changes, and legal victories",
                        "**Events**: Advocacy workshops and policy briefings with experts"
                    ]
                }
            }
            
            for cluster_name, insights in marketing_insights.items():
                with st.expander(f"### {cluster_name}", expanded=False):
                    st.markdown(f"**Description**: {insights['description']}")
                    st.markdown(f"**Segment Size**: {insights['size']}")
                    st.markdown(f"**Engagement**: {insights['engagement']}")
                    st.markdown("**Marketing Strategy**:")
                    for strategy_point in insights['strategy']:
                        st.markdown(strategy_point)
        
        with cluster_tab4:
            st.subheader("Raw Clustering Data")
            
            col_data1, col_data2 = st.columns(2)
            
            with col_data1:
                st.markdown("**Cluster Assignments (Sample)**")
                if (RESULTS_DIR / "cluster_assignments.csv").exists():
                    df_assignments = pd.read_csv(RESULTS_DIR / "cluster_assignments.csv")
                    st.dataframe(df_assignments.head(20), use_container_width=True)
                    st.caption(f"{len(df_assignments)} total respondents assigned to clusters")
                    
                    # Download button
                    csv_data = df_assignments.to_csv(index=False)
                    st.download_button(
                        label="📥 Download Full Assignment Data",
                        data=csv_data,
                        file_name="cluster_assignments.csv",
                        mime="text/csv"
                    )
            
            with col_data2:
                st.markdown("**Silhouette Score**")
                if (RESULTS_DIR / "silhouette_score.txt").exists():
                    with open(RESULTS_DIR / "silhouette_score.txt", "r") as f:
                        silhouette_text = f.read()
                    st.markdown(f"```\n{silhouette_text}\n```")
                    st.caption("Metric indicating cluster quality (higher is better)")
                
                st.markdown("**Cluster Summary Statistics**")
                if (RESULTS_DIR / "cluster_sizes.csv").exists():
                    df_sizes = pd.read_csv(RESULTS_DIR / "cluster_sizes.csv")
                    st.dataframe(df_sizes, use_container_width=True)

    else:
        st.info("⏳ Clustering analysis results not yet generated. Run the clustering notebook to generate results.")
        st.markdown("""
        To generate clustering analysis:
        1. Run the full clustering notebook in the `Aarit/` directory
        2. Results will be saved to `results/` folder
        3. Refresh this page to view the analysis
        """)

# ============================================================================
# DATA LAKE DISPLAY
# ============================================================================
elif st.session_state.current_page == "complete":
    st.markdown('<h2 style="text-align: center; color: #06b6d4;">💧 Complete Survey Data</h2>', unsafe_allow_html=True)
    
    #accessing datalake 
    try:
        
        response = requests.get(f"{API_BASE}/neon/summary", timeout=30)
        summary = response.json()
        
        if summary.get("status") == "success" and summary.get("num_rows", 0) > 0:
            #get statistics + dataframe
            curr_lake = pd.DataFrame(summary.get("sample_data"))
            
            #TEMPORARY --> ONLY BECAUSE WE NEED TO REDO NEON DATA WAREHOUSE
            curr_lake = curr_lake.iloc[:-2]
            #REMOVE BEFORE FINAL IMPLEMENTATION & FIX BOTH LAKE + WAREHOUSE
            
            
            num_rows = curr_lake.shape[0]
            num_cols = curr_lake.shape[1]
            num_surveys = curr_lake["survey_name"].nunique()
            list_surveys = curr_lake["survey_name"].unique()
        
            #display summary statistics
            # Stats row
            stat_cols = st.columns(3)
            with stat_cols[0]:
                st.metric("Total Rows", num_rows)
            with stat_cols[1]:
                st.metric("Columns", num_cols)
            with stat_cols[2]:
                st.metric("Totals Surveys", num_surveys)
            
            list_temp = np.array(["All Surveys Combined"])
            list_all = np.concatenate([list_temp, list_surveys])
            #create a drop down option with surveys
            surv_choice = st.selectbox("Select a survey:", list_all)
            #create table for whichever survey is selected
            st.write("**Displaying Table For:**", surv_choice)
            
            if (surv_choice == "All Surveys Combined"): 
                curr = curr_lake
                st.dataframe(curr, use_container_width=True, height=400)
            else:
                #isolate rows
                curr = curr_lake[curr_lake["survey_name"] == surv_choice].copy()
                #remove null columns
                curr = curr.dropna(axis = 1, how = "all")
                st.dataframe(curr, use_container_width=True, height=400)
            
                st.write("**Summary Statistics**")
                
                #free response
                #get free responses by if one value is a string with longer than 75 characters
                #also there are more than 7 unique answers
                counts = curr.nunique(dropna = True)
                # compute max string length per column (ignore NaNs)
                max_lengths = curr.fillna("").astype(str).apply(lambda col: col.str.len().max())
                #aren't three diff responses with more than 10 repetitions
                # ---- Condition 3: fewer than 3 responses repeated > 10 times ----
                def too_many_repeated(col):
                    """
                    Returns True if the column should be DROPPED,
                    meaning it has 3 or more values occurring >10 times.
                    """
                    vc = col.dropna().astype(str).value_counts()
                    count_repeated = (vc > 10).sum()
                    return count_repeated >= 2  # drop if 3 or more repeated answers

                repeated_mask = curr.apply(too_many_repeated)
                #Combine 3 conditions
                mask = (
                    (max_lengths > 75) &
                    (counts >= 5) &
                    (~repeated_mask)
                    )
                fr_cols = curr.loc[:, mask].copy()
                fr_options = fr_cols.columns.tolist()
                fr_choice = st.selectbox("Free Response: ", fr_options)
                #now display questions + non null responses
                st.write("*Question:*", fr_choice)
                fr_df = curr[fr_choice].copy()
                fr_df = pd.DataFrame(fr_df) 
                fr_df = fr_df.dropna(axis = 0, how = "all")
                st.dataframe(fr_df, use_container_width=True, height=200)
                
                
                #boolean columns
                #if there are two options
                counts = curr.nunique(dropna = True) 
                bool_q = curr.loc[:, counts == 2].copy()
                bool_options = bool_q.columns.tolist()
                bool_choice = st.selectbox("True/False Response: ", bool_options)
                st.write("*Question:*", bool_choice)
                bool_df = curr[bool_choice].dropna()
                bool_df = pd.DataFrame(bool_df, columns=[bool_choice])
                #drop nulls instead of replace with zeros (in case it's words and not in int version, no way to map)
                #create plot for current choice
                fig, ax = plt.subplots(figsize = (3,2))
                value_counts = bool_df[bool_choice].value_counts()

                ax.bar(value_counts.index.astype(str), value_counts.values)

                ax.set_title(f"Distribution of Responses for: {bool_choice}")
                ax.set_xlabel("Response")
                ax.set_ylabel("Count")
                # rotate labels if needed
                plt.setp(ax.get_xticklabels(), rotation=0)
                st.pyplot(fig)
                
                #boolean distr. stats
                categories = value_counts.index.tolist()
                counts = value_counts.values.tolist()
                num_true = value_counts.get(1,0)
                num_false = value_counts.get(0,0)
                total = num_true + num_false
                percent_true = round((num_true / total) * 100, 1)
                percent_false = round((num_false / total) * 100, 1)
                stat_cols = st.columns(2)
                with stat_cols[0]:
                    st.metric(
                        "True",
                        f"{num_true}",
                        f"{percent_true}%" 
                        )

                with stat_cols[1]:
                    st.metric(
                        "False",
                        f"{num_false}",
                        f"{percent_false}%" 
                        )
                
                
                
                
                
                
                
    
                
            
            
            
        else:
            st.info("📭 No data in warehouse yet. Upload a CSV file to get started!")
    except requests.exceptions.ConnectionError:
        st.error("❌ Cannot connect to API. Make sure the Modal app is deployed.")
    except Exception as e:
        st.error(f"Error loading data: {e}")
    



# Footer
st.divider()
st.markdown("""
<div style="text-align: center; color: #64748b; font-size: 0.875rem;">
    Riverkeeper Survey Data Hub • Powered by Groq LLM & Modal
</div>
""", unsafe_allow_html=True)


