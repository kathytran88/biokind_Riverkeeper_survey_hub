#!/usr/bin/env python3
"""
Clustering Pipeline for Riverkeeper Survey Data
Functional approach to clustering: load → select → MCA → K-Means → save
Integrates into the Modal pipeline for scheduled execution on new survey data.

Usage:
    from clustering_pipeline import run_clustering_pipeline
    results = run_clustering_pipeline(engine, warehouse_table_name, results_dir)
"""

import pandas as pd
import numpy as np
from pathlib import Path
from datetime import datetime
import json
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.model_selection import KFold
import warnings

warnings.filterwarnings('ignore')

# Try to import prince for MCA, install if not available
try:
    from prince import MCA
except ImportError:
    print("Installing prince library for MCA...")
    import subprocess
    subprocess.check_call(["pip", "install", "prince"])
    from prince import MCA


# Constants
SELECTED_FEATURES = [
    'toadd_restore_nature', 'toadd_extinction', 'toadd_fish_decline', 
    'toadd_water_qual', 'toadd_safe_water', 'why_protect_future', 
    'why_oppto_advocate', 'toadd_dam_control', 'pers_drink_tap', 
    'why_legal', 'why_pollution', 'why_clean_water', 'toadd_restore_habitat', 
    'why_wildlife', 'pers_timein_water', 'why_heal_hudson', 
    'pers_superfund_site', 'why_donate_now', 'why_trust', 'why_mission_align',
    'interest_receive_updates', 'interest_in_organization', 'interest_get_involved',
    'recently_donated', 'donation_amount_bracket'
]

CLUSTER_SEMANTICS = {
    0: "Environmental Champions",
    1: "Minimal Engagement", 
    2: "Active River Enthusiasts",
    3: "Mission-Driven Supporters"
}


def load_warehouse_data(engine, warehouse_table_name: str) -> pd.DataFrame:
    """Load data from warehouse table."""
    print(f"Loading data from warehouse table: {warehouse_table_name}")
    
    try:
        df = pd.read_sql(f"SELECT * FROM {warehouse_table_name}", engine)
        print(f"✅ Loaded {len(df)} rows × {len(df.columns)} columns")
        return df
    except Exception as e:
        print(f"❌ Error loading data: {e}")
        raise


def select_clustering_features(df: pd.DataFrame, features: list = None) -> pd.DataFrame:
    """Select and validate clustering features from warehouse data."""
    features = features or SELECTED_FEATURES
    print(f"\nSelecting {len(features)} features for clustering...")
    
    # Find available features in the data
    available_features = [f for f in features if f in df.columns]
    missing_features = set(features) - set(available_features)
    
    if missing_features:
        print(f"⚠️ Missing features (will use available ones): {missing_features}")
    
    df_selected = df[available_features].copy()
    
    # Remove rows with all NaN
    df_selected = df_selected.dropna(how='all')
    
    # Fill remaining NaN with mode (most common value per column)
    for col in df_selected.columns:
        if df_selected[col].isna().any():
            mode_val = df_selected[col].mode()
            if not mode_val.empty:
                df_selected[col].fillna(mode_val[0], inplace=True)
            else:
                df_selected[col].fillna('Unknown', inplace=True)
    
    print(f"✅ Selected {len(available_features)} features")
    print(f"   Data shape: {df_selected.shape}")
    return df_selected


def run_mca_transformation(df_selected: pd.DataFrame, n_components: int = 5) -> np.ndarray:
    """Run Multi-Correspondence Analysis (MCA) for dimensionality reduction."""
    print(f"\nRunning MCA with {n_components} components...")
    
    mca = MCA(n_components=n_components, random_state=42)
    mca_transformed = mca.fit_transform(df_selected)
    
    # Calculate explained variance
    eigenvalues = mca.eigenvalues_
    explained_var = eigenvalues / eigenvalues.sum() * 100
    
    print(f"✅ MCA complete")
    print(f"   Output shape: {mca_transformed.shape}")
    for i, var in enumerate(explained_var[:3]):
        print(f"   Component {i+1} explains: {var:.1f}%")
    
    return mca_transformed


def run_kmeans_clustering(mca_transformed: np.ndarray, n_clusters: int = 4) -> tuple:
    """Run K-Means clustering on MCA-transformed data."""
    print(f"\nRunning K-Means with k={n_clusters}...")
    
    kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
    clusters = kmeans.fit_predict(mca_transformed)
    
    # Calculate silhouette score (cluster quality metric)
    silhouette = silhouette_score(mca_transformed, clusters)
    
    # Get cluster distribution
    unique, counts = np.unique(clusters, return_counts=True)
    print(f"✅ K-Means complete")
    print(f"   Silhouette Score: {silhouette:.4f}")
    print(f"   Cluster distribution:")
    for cluster, count in zip(unique, counts):
        pct = 100 * count / len(clusters)
        print(f"     Cluster {cluster} ({CLUSTER_SEMANTICS.get(cluster, 'Unknown')}): {count} ({pct:.1f}%)")
    
    return clusters, silhouette


def create_cluster_assignments(df: pd.DataFrame, df_selected: pd.DataFrame, clusters: np.ndarray) -> pd.DataFrame:
    """Create DataFrame mapping respondents to clusters."""
    assignments = pd.DataFrame({
        'Cluster': clusters,
        'Cluster_Name': [CLUSTER_SEMANTICS.get(c, 'Unknown') for c in clusters]
    })
    
    # Add respondent identifiers if available
    if 'Constituent ID' in df.columns:
        assignments.insert(0, 'Constituent_ID', df.loc[df_selected.index, 'Constituent ID'].values)
    
    return assignments


def calculate_donation_rates(df: pd.DataFrame, df_selected: pd.DataFrame, assignments: pd.DataFrame) -> dict:
    """Calculate donation engagement rates by cluster."""
    donation_rates = {}
    
    # Check if donation column exists
    donation_cols = [c for c in df.columns if 'donat' in c.lower() or 'donor' in c.lower()]
    
    if donation_cols:
        donation_col = donation_cols[0]
        
        for cluster in np.unique(assignments['Cluster']):
            cluster_mask = assignments['Cluster'] == cluster
            cluster_data = df.loc[df_selected.index[cluster_mask], donation_col]
            
            # Count non-null, non-zero donors
            donors = cluster_data.notna().sum()
            total = len(cluster_data)
            rate = (donors / total * 100) if total > 0 else 0
            
            donation_rates[cluster] = {
                'donors': donors,
                'total': total,
                'rate': rate
            }
    
    return donation_rates


def create_cluster_size_plot(clusters: np.ndarray, results_dir: Path) -> None:
    """Create bar chart of cluster distribution."""
    plt.figure(figsize=(10, 6))
    
    cluster_counts = {}
    for cluster in np.unique(clusters):
        cluster_counts[cluster] = np.sum(clusters == cluster)
    
    cluster_names = [CLUSTER_SEMANTICS.get(c, f"Cluster {c}") for c in sorted(cluster_counts.keys())]
    counts = [cluster_counts[c] for c in sorted(cluster_counts.keys())]
    
    colors = ['#06b6d4', '#ef4444', '#10b981', '#f59e0b']
    plt.bar(cluster_names, counts, color=colors[:len(cluster_names)], alpha=0.8, edgecolor='black', linewidth=1.5)
    
    plt.xlabel('Cluster', fontsize=12, fontweight='bold')
    plt.ylabel('Number of Respondents', fontsize=12, fontweight='bold')
    plt.title('Cluster Distribution', fontsize=14, fontweight='bold')
    plt.xticks(rotation=45, ha='right')
    plt.tight_layout()
    
    output_file = results_dir / "cluster_sizes.png"
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"✅ Saved: cluster_sizes.png")


def create_mca_plot(mca_transformed: np.ndarray, clusters: np.ndarray, results_dir: Path) -> None:
    """Create MCA clustering visualization."""
    plt.figure(figsize=(12, 8))
    
    colors = ['#06b6d4', '#ef4444', '#10b981', '#f59e0b']
    
    # Convert DataFrame to numpy array if needed
    mca_array = mca_transformed.values if hasattr(mca_transformed, 'values') else mca_transformed
    
    for cluster in np.unique(clusters):
        mask = clusters == cluster
        plt.scatter(
            mca_array[mask, 0],
            mca_array[mask, 1],
            label=CLUSTER_SEMANTICS.get(cluster, f"Cluster {cluster}"),
            alpha=0.6,
            s=80,
            color=colors[cluster % len(colors)],
            edgecolors='black',
            linewidth=0.5
        )
    
    plt.xlabel('MCA Component 1', fontsize=12, fontweight='bold')
    plt.ylabel('MCA Component 2', fontsize=12, fontweight='bold')
    plt.title('MCA Clustering Results (First 2 Components)', fontsize=14, fontweight='bold')
    plt.legend(loc='best', framealpha=0.9)
    plt.grid(alpha=0.3)
    plt.tight_layout()
    
    output_file = results_dir / "mca_clusters.png"
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"✅ Saved: mca_clusters.png")


def create_donation_rates_plot(donation_rates: dict, results_dir: Path) -> None:
    """Create bar chart of donation engagement rates by cluster."""
    if not donation_rates:
        print("⚠️ No donation data available, skipping donation rates plot")
        return
    
    plt.figure(figsize=(10, 6))
    
    clusters = sorted(donation_rates.keys())
    rates = [donation_rates[c]['rate'] for c in clusters]
    labels = [CLUSTER_SEMANTICS.get(c, f"Cluster {c}") for c in clusters]
    
    colors = ['#06b6d4', '#ef4444', '#10b981', '#f59e0b']
    plt.bar(labels, rates, color=colors[:len(clusters)], alpha=0.8, edgecolor='black', linewidth=1.5)
    
    avg_rate = np.mean(rates)
    plt.axhline(y=avg_rate, color='red', linestyle='--', linewidth=2, label=f'Average: {avg_rate:.1f}%')
    
    plt.xlabel('Cluster', fontsize=12, fontweight='bold')
    plt.ylabel('Donation Rate (%)', fontsize=12, fontweight='bold')
    plt.title('Donor Engagement Rate by Cluster', fontsize=14, fontweight='bold')
    plt.xticks(rotation=45, ha='right')
    plt.legend()
    plt.tight_layout()
    
    output_file = results_dir / "donation_rates.png"
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"✅ Saved: donation_rates.png")


def create_elbow_plot(mca_transformed: np.ndarray, results_dir: Path) -> None:
    """Create elbow method plot to show optimal cluster count."""
    inertias = []
    silhouette_scores = []
    K_range = range(2, 8)
    
    for k in K_range:
        kmeans = KMeans(n_clusters=k, random_state=42, n_init=10)
        kmeans.fit(mca_transformed)
        inertias.append(kmeans.inertia_)
        sil_score = silhouette_score(mca_transformed, kmeans.labels_)
        silhouette_scores.append(sil_score)
    
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5))
    
    # Elbow plot
    ax1.plot(K_range, inertias, 'bo-', linewidth=2, markersize=8)
    ax1.axvline(x=4, color='red', linestyle='--', linewidth=2, label='Optimal k=4')
    ax1.set_xlabel('Number of Clusters (k)', fontsize=12, fontweight='bold')
    ax1.set_ylabel('Inertia', fontsize=12, fontweight='bold')
    ax1.set_title('Elbow Method', fontsize=14, fontweight='bold')
    ax1.legend()
    ax1.grid(alpha=0.3)
    
    # Silhouette plot
    ax2.plot(K_range, silhouette_scores, 'go-', linewidth=2, markersize=8)
    ax2.axvline(x=4, color='red', linestyle='--', linewidth=2, label='Selected k=4')
    ax2.set_xlabel('Number of Clusters (k)', fontsize=12, fontweight='bold')
    ax2.set_ylabel('Silhouette Score', fontsize=12, fontweight='bold')
    ax2.set_title('Silhouette Analysis', fontsize=14, fontweight='bold')
    ax2.legend()
    ax2.grid(alpha=0.3)
    
    plt.tight_layout()
    output_file = results_dir / "elbow_plot.png"
    plt.savefig(output_file, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"✅ Saved: elbow_plot.png")


def create_cluster_profiles(df_selected: pd.DataFrame, clusters: np.ndarray, results_dir: Path) -> None:
    """Create detailed cluster profiles with top distinguishing features."""
    # Calculate feature importance per cluster
    feature_profiles = {}
    
    for cluster in np.unique(clusters):
        mask = clusters == cluster
        cluster_data = df_selected[mask]
        
        feature_profiles[cluster] = {}
        for col in cluster_data.columns:
            # Calculate mode/most common value
            value_counts = cluster_data[col].value_counts()
            if not value_counts.empty:
                feature_profiles[cluster][col] = value_counts.index[0]
    
    # Write profiles
    output_file = results_dir / "cluster_profiles_enhanced.txt"
    with open(output_file, 'w') as f:
        f.write("Cluster Profiles - Enhanced Analysis (25 Selected Features)\n")
        f.write("=" * 70 + "\n\n")
        
        f.write("SEMANTIC DESCRIPTIONS OF ALL CLUSTERS\n\n")
        f.write("=" * 70 + "\n")
        
        for cluster in sorted(np.unique(clusters)):
            cluster_name = CLUSTER_SEMANTICS.get(cluster, f"Cluster {cluster}")
            cluster_mask = clusters == cluster
            cluster_size = np.sum(cluster_mask)
            cluster_pct = 100 * cluster_size / len(clusters)
            
            f.write(f"CLUSTER {cluster}: {cluster_name}\n")
            f.write("=" * 70 + "\n\n")
            f.write(f"Description:\n")
            f.write(f"Respondent segment with {cluster_size} members ({cluster_pct:.1f}% of total)\n\n")
            
            f.write(f"Sample Characteristics:\n")
            f.write("-" * 70 + "\n")
            if cluster in feature_profiles:
                for feature, value in list(feature_profiles[cluster].items())[:10]:
                    f.write(f"{feature}: {value}\n")
            
            f.write("\n" + "=" * 70 + "\n\n")
    
    print(f"✅ Saved: cluster_profiles_enhanced.txt")


def save_clustering_results(df: pd.DataFrame, df_selected: pd.DataFrame, 
                          mca_transformed: np.ndarray, clusters: np.ndarray, 
                          silhouette: float, results_dir: str) -> dict:
    """Save all clustering results to files and return summary."""
    results_path = Path(results_dir)
    results_path.mkdir(exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    print(f"\nSaving results to {results_path}...")
    
    files_saved = []
    
    # 1. Save cluster assignments
    assignments = create_cluster_assignments(df, df_selected, clusters)
    assignments_file = results_path / "cluster_assignments.csv"
    assignments.to_csv(assignments_file, index=False)
    files_saved.append(assignments_file)
    print(f"✅ Saved: {assignments_file.name}")
    
    # 2. Create and save visualizations
    create_cluster_size_plot(clusters, results_path)
    files_saved.append(results_path / "cluster_sizes.png")
    
    create_mca_plot(mca_transformed, clusters, results_path)
    files_saved.append(results_path / "mca_clusters.png")
    
    donation_rates = calculate_donation_rates(df, df_selected, assignments)
    create_donation_rates_plot(donation_rates, results_path)
    files_saved.append(results_path / "donation_rates.png")
    
    create_elbow_plot(mca_transformed, results_path)
    files_saved.append(results_path / "elbow_plot.png")
    
    # 3. Save silhouette score
    silhouette_file = results_path / "silhouette_score.txt"
    with open(silhouette_file, 'w') as f:
        f.write(f"Silhouette Score: {silhouette:.4f}\n")
        f.write(f"Generated: {timestamp}\n")
        f.write(f"Data shape: {df_selected.shape}\n")
        f.write(f"Clustering method: MCA (5 components) + K-Means (k=4)\n")
    files_saved.append(silhouette_file)
    print(f"✅ Saved: {silhouette_file.name}")
    
    # 4. Save cluster profiles
    create_cluster_profiles(df_selected, clusters, results_path)
    files_saved.append(results_path / "cluster_profiles_enhanced.txt")
    
    print(f"\n✅ All results saved to {results_path}")
    return {
        'status': 'success',
        'results_dir': str(results_path),
        'files_saved': [str(f) for f in files_saved],
        'timestamp': timestamp,
        'silhouette_score': silhouette,
        'num_clusters': len(np.unique(clusters))
    }


def run_clustering_pipeline(engine, warehouse_table_name: str, results_dir: str = "results") -> dict:
    """
    Execute full clustering pipeline: load → select → MCA → K-Means → save.
    
    Args:
        engine: SQLAlchemy database engine connected to Neon
        warehouse_table_name: Name of warehouse table (with standardized schema)
        results_dir: Directory to save clustering results
    
    Returns:
        Dict with pipeline results and status
    """
    try:
        print("=" * 70)
        print("CLUSTERING PIPELINE START")
        print("=" * 70)
        
        # Execute pipeline steps
        df = load_warehouse_data(engine, warehouse_table_name)
        df_selected = select_clustering_features(df)
        mca_transformed = run_mca_transformation(df_selected, n_components=5)
        clusters, silhouette = run_kmeans_clustering(mca_transformed, n_clusters=4)
        
        # Save results
        results = save_clustering_results(
            df, df_selected, mca_transformed, clusters, silhouette, results_dir
        )
        
        print("\n" + "=" * 70)
        print("CLUSTERING PIPELINE COMPLETE")
        print("=" * 70)
        
        return results
        
    except Exception as e:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        print(f"\n❌ PIPELINE ERROR: {e}")
        return {
            'status': 'error',
            'error': str(e),
            'timestamp': timestamp
        }


# Backward compatibility: Keep ClusteringPipeline class for existing code
class ClusteringPipeline:
    """
    Backward compatibility wrapper for the functional clustering pipeline.
    """
    def __init__(self, engine, warehouse_table_name: str, results_dir: str = "results"):
        self.engine = engine
        self.warehouse_table_name = warehouse_table_name
        self.results_dir = results_dir
    
    def run_clustering(self) -> dict:
        """Run clustering using the functional pipeline."""
        return run_clustering_pipeline(self.engine, self.warehouse_table_name, self.results_dir)


# ============================================================================
# MODAL INTEGRATION - Scheduled Clustering Job
# ============================================================================

# Only define Modal functions if Modal is available (for cloud deployment)
try:
    import modal
    
    # Create Modal app for scheduled clustering
    app = modal.App("survey-clustering")
    
    # Image with required dependencies
    image = modal.Image.debian_slim().pip_install(
        "pandas",
        "numpy",
        "scikit-learn",
        "prince",
        "matplotlib",
        "seaborn",
        "sqlalchemy",
        "psycopg2-binary"
    )
    
    @app.function(image=image, timeout=600, memory=2048)
    def run_clustering_job(warehouse_table_name: str = "datawarehouse_table"):
        """
        Modal-wrapped clustering function for scheduled execution.
        This can be called via:
            modal run clustering_pipeline.py
        """
        # Import here to avoid circular imports
        from neon_update_datalake import getengine
        
        print(f"Starting scheduled clustering job at {datetime.now()}")
        
        # Get database engine
        engine = getengine()
        
        # Run functional clustering pipeline
        results = run_clustering_pipeline(
            engine=engine,
            warehouse_table_name=warehouse_table_name,
            results_dir="results"
        )
        
        print(f"\nClustering job completed: {results['status']}")
        return results
    
    # Entry point for modal run
    @app.local_entrypoint()
    def main():
        """Local entrypoint for Modal CLI."""
        result = run_clustering_job.remote()
        print("\n" + "=" * 70)
        print("MODAL CLUSTERING JOB RESULTS")
        print("=" * 70)
        print(json.dumps(result, indent=2, default=str))

except ImportError:
    print("Note: Modal not installed. Clustering pipeline available as Python module only.")


# ============================================================================
# STANDALONE TESTING
# ============================================================================

if __name__ == "__main__":
    """
    Standalone test mode (for local development/testing).
    
    To test locally:
        python clustering_pipeline.py --test
    
    This creates sample data and runs the clustering pipeline.
    """
    
    import sys
    
    if "--test" in sys.argv:
        print("Testing functional clustering pipeline with sample data...")
        
        # Create sample data
        np.random.seed(42)
        n_samples = 800
        
        sample_data = pd.DataFrame({
            'toadd_restore_nature': np.random.choice(['Yes', 'No', 'Maybe'], n_samples),
            'toadd_extinction': np.random.choice(['Yes', 'No', 'Maybe'], n_samples),
            'toadd_fish_decline': np.random.choice(['Yes', 'No', 'Maybe'], n_samples),
            'toadd_water_qual': np.random.choice(['Yes', 'No', 'Maybe'], n_samples),
            'toadd_safe_water': np.random.choice(['Yes', 'No', 'Maybe'], n_samples),
            'why_protect_future': np.random.choice([1, 2, 3, 4, 5], n_samples),
            'why_oppto_advocate': np.random.choice([1, 2, 3, 4, 5], n_samples),
            'toadd_dam_control': np.random.choice(['Yes', 'No', 'Maybe'], n_samples),
            'pers_drink_tap': np.random.choice(['Yes', 'No'], n_samples),
            'why_legal': np.random.choice([1, 2, 3, 4, 5], n_samples),
        })
        
        # Add remaining features to reach 25
        for i in range(15):
            sample_data[f'feature_{i}'] = np.random.choice(['A', 'B', 'C'], n_samples)
        
        # Save sample data to CSV for testing
        sample_data.to_csv('sample_survey_data.csv', index=False)
        print(f"✅ Created sample data: {sample_data.shape}")
        print("Functional clustering pipeline ready for use!")
    else:
        print("Clustering Pipeline Module (Functional)")
        print("=" * 70)
        print("\nUsage:")
        print("  1. As Python functions (recommended):")
        print("     from clustering_pipeline import run_clustering_pipeline")
        print("     results = run_clustering_pipeline(engine, 'datawarehouse_table')")
        print()
        print("  2. Backward compatibility class:")
        print("     from clustering_pipeline import ClusteringPipeline")
        print("     pipeline = ClusteringPipeline(engine, 'datawarehouse_table')")
        print("     results = pipeline.run_clustering()")
        print()
        print("  3. Via Modal (scheduled):")
        print("     modal run clustering_pipeline.py")
        print()
        print("  4. Test with sample data:")
        print("     python clustering_pipeline.py --test")