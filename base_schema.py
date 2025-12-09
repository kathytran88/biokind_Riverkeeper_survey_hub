"""
Base schema definition for standardized survey column mapping.

This schema covers common environmental/water quality survey themes
based on analysis of historical Riverkeeper survey data (2019-2021).
"""

BASE_SCHEMA_COLUMNS = [
    # Core Motivation & Connection (4 columns)
    "environmental_concern_motivation",
    "local_water_body_connection", 
    "drinking_water_protection_interest",
    "future_generations_concern",
    
    # Environmental Threats & Issues (5 columns)
    "pollution_concern_level",
    "water_quality_threats_awareness",
    "climate_change_concern", 
    "habitat_wildlife_concern",
    "industrial_contamination_concern",
    
    # Engagement & Advocacy (4 columns)
    "legal_advocacy_support",
    "community_involvement_interest",
    "educational_event_participation",
    "volunteer_activity_interest",
    
    # Satisfaction & Loyalty (3 columns)
    "organization_satisfaction_rating",
    "mission_alignment_strength",
    "recommendation_likelihood",
    
    # Demographics & Contact (3 columns)
    "geographic_proximity_to_waterway",
    "age_group",
    "communication_preference",
    
    # Donation & Support (3 columns)
    "current_donation_frequency",
    "estate_planning_consideration", 
    "monthly_giving_interest"
]

def get_base_schema():
    """Return the standard base schema column list."""
    return BASE_SCHEMA_COLUMNS.copy()

def get_schema_description():
    """Return human-readable description of the schema categories."""
    return {
        "motivation_connection": BASE_SCHEMA_COLUMNS[0:4],
        "environmental_threats": BASE_SCHEMA_COLUMNS[4:9], 
        "engagement_advocacy": BASE_SCHEMA_COLUMNS[9:13],
        "satisfaction_loyalty": BASE_SCHEMA_COLUMNS[13:16],
        "demographics_contact": BASE_SCHEMA_COLUMNS[16:19],
        "donation_support": BASE_SCHEMA_COLUMNS[19:22]
    }