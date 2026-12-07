
import json
from pathlib import Path

import pandas as pd
import pydeck as pdk
import streamlit as st


# ==================================================
# PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Data Centre Water Intelligence",
    page_icon="💧",
    layout="wide"
)

DATA_DIR = Path(__file__).parent / "data"


# ==================================================
# LOAD DATA
# ==================================================

@st.cache_data
def load_data():

    facilities = pd.read_csv(
        DATA_DIR / "facility_screening.csv"
    )

    groundwater = pd.read_csv(
        DATA_DIR / "groundwater_districts.csv"
    )

    with open(
        DATA_DIR / "tamil_nadu_districts.geojson",
        encoding="utf-8"
    ) as file:
        geojson = json.load(file)

    return facilities, groundwater, geojson


try:
    facilities, groundwater, geojson = load_data()

except Exception as error:
    st.error(f"Data loading error: {error}")
    st.stop()


# ==================================================
# DATA CLEANING
# ==================================================

facilities.columns = facilities.columns.str.strip()
groundwater.columns = groundwater.columns.str.strip()

for column in ["latitude", "longitude", "it_load_mw",
               "extraction_stage_pct"]:

    if column in facilities.columns:
        facilities[column] = pd.to_numeric(
            facilities[column],
            errors="coerce"
        )

if "extraction_stage_pct" in groundwater.columns:

    groundwater["extraction_stage_pct"] = pd.to_numeric(
        groundwater["extraction_stage_pct"],
        errors="coerce"
    )


# Support alternate coordinate column names
if "latitude" not in facilities.columns and "lat" in facilities.columns:
    facilities["latitude"] = facilities["lat"]

if "longitude" not in facilities.columns and "lng" in facilities.columns:
    facilities["longitude"] = facilities["lng"]


# Ensure expected text columns exist
text_columns = [
    "name",
    "operator",
    "district",
    "status",
    "investigation_priority",
    "groundwater_signal",
    "district_match_confidence",
    "coordinate_note",
    "next_action",
    "decision_reason"
]

for column in text_columns:

    if column not in facilities.columns:
        facilities[column] = "Not available"


# ==================================================
# HELPER FUNCTIONS
# ==================================================

def get_priority_color(priority):

    priority = str(priority).upper()

    if priority.startswith("P1"):
        return [210, 55, 55]

    elif priority.startswith("P2"):
        return [235, 145, 45]

    elif priority.startswith("P3"):
        return [230, 195, 65]

    elif priority.startswith("P4"):
        return [55, 155, 100]

    return [130, 130, 130]


def format_stage(value):

    if pd.isna(value):
        return "Unavailable"

    return f"{value:.2f}%"


# ==================================================
# SIDEBAR
# ==================================================

st.sidebar.title("💧 Water Intelligence")

page = st.sidebar.radio(
    "Navigation",
    [
        "Overview",
        "Water Risk Map",
        "Facility Screening",
        "Compare Locations",
        "Methodology"
    ]
)

st.sidebar.divider()

st.sidebar.caption(
    "Tamil Nadu Prototype | CGWB 2025"
)


# ==================================================
# OVERVIEW
# ==================================================

if page == "Overview":

    st.title(
        "Data Centre Water Sustainability Intelligence"
    )

    st.write(
        """
        An evidence-based decision-support system for
        screening groundwater pressure around data-centre
        locations and comparing potential development sites.
        """
    )

    total_facilities = len(facilities)

    operational = (
        facilities["status"]
        .astype(str)
        .str.lower()
        .eq("operational")
        .sum()
    )

    construction = (
        facilities["status"]
        .astype(str)
        .str.lower()
        .eq("under_construction")
        .sum()
    )

    districts_count = groundwater["district"].nunique()

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Tracked facilities", total_facilities)

    col2.metric("Operational", int(operational))

    col3.metric("Under construction", int(construction))

    col4.metric("Districts covered", int(districts_count))

    st.divider()

    st.subheader("Project objective")

    st.write(
        """
        Evaluate the available groundwater evidence around
        data-centre locations and identify where further
        water-resource investigation is required.
        """
    )

    st.subheader("Core capabilities")

    a, b = st.columns(2)

    with a:
        st.markdown(
            """
            **1. Interactive Water Risk Map**

            Visualise district groundwater extraction stages
            and data-centre locations.

            **2. Facility Screening**

            Examine individual facilities, their district
            groundwater indicators and investigation priorities.
            """
        )

    with b:
        st.markdown(
            """
            **3. Alternative Location Comparison**

            Compare groundwater indicators between two districts.

            **4. Explainable Decision Engine**

            Understand why a location receives a particular
            investigation priority.
            """
        )

    st.warning(
        "Groundwater pressure does not prove that a data centre "
        "caused water scarcity. Facility-level water consumption "
        "and withdrawal data are not currently available."
    )


# ==================================================
# WATER RISK MAP
# ==================================================

elif page == "Water Risk Map":

    st.title("Tamil Nadu Groundwater Pressure Map")

    st.write(
        "District-level groundwater indicators and "
        "tracked data-centre locations."
    )

    valid_facilities = facilities.dropna(
        subset=["latitude", "longitude"]
    ).copy()

    # District polygons
    district_layer = pdk.Layer(
        "GeoJsonLayer",
        data=geojson,
        stroked=True,
        filled=True,
        get_line_color=[70, 70, 70],
        get_line_width=1,
        line_width_min_pixels=1,
        get_fill_color="""
        properties.extraction_stage_pct > 100
        ? [210, 55, 55, 125]
        : properties.extraction_stage_pct >= 90
        ? [235, 145, 45, 125]
        : properties.extraction_stage_pct >= 70
        ? [230, 195, 65, 125]
        : properties.extraction_stage_pct == null
        ? [150, 150, 150, 100]
        : [55, 155, 100, 125]
        """,
        pickable=True,
        auto_highlight=True
    )

    # Facility markers
    facility_layer = pdk.Layer(
        "ScatterplotLayer",
        data=valid_facilities,
        get_position="[longitude, latitude]",
        get_radius=3000,
        radius_min_pixels=4,
        radius_max_pixels=12,
        get_fill_color="[220, 40, 40, 220]",
        get_line_color=[255, 255, 255],
        line_width_min_pixels=1,
        pickable=True,
        auto_highlight=True
    )

    view = pdk.ViewState(
        latitude=11.0,
        longitude=78.5,
        zoom=6.2,
        pitch=0
    )

    tooltip = {
        "html": """
        <b>{name}</b><br/>
        District: {district}<br/>
        Operator: {operator}<br/>
        Status: {status}<br/>
        Priority: {investigation_priority}
        """,
        "style": {
            "backgroundColor": "white",
            "color": "black"
        }
    }

    deck = pdk.Deck(
        layers=[
            district_layer,
            facility_layer
        ],
        initial_view_state=view,
        tooltip=tooltip,
        map_style=None
    )

    st.pydeck_chart(
        deck,
        use_container_width=True
    )

    st.markdown(
        """
        **District legend**

        - 🔴 Above 100%: extraction exceeds annual extractable resource
        - 🟠 90–100%: high extraction
        - 🟡 70–90%: elevated extraction
        - 🟢 Below 70%: lower extraction ratio
        - ⚪ Grey: unavailable
        """
    )

    st.caption(
        "District colours represent screening bands, not "
        "plot-level groundwater conditions. Facility coordinates "
        "may be approximate."
    )


# ==================================================
# FACILITY SCREENING
# ==================================================

elif page == "Facility Screening":

    st.title("Facility Investigation Screening")

    search = st.text_input(
        "Search facility or operator",
        placeholder="Example: STT, NTT, Chennai"
    )

    filtered = facilities.copy()

    if search:

        mask = (
            filtered["name"]
            .astype(str)
            .str.contains(search, case=False, na=False)
            |
            filtered["operator"]
            .astype(str)
            .str.contains(search, case=False, na=False)
        )

        filtered = filtered[mask]

    st.dataframe(
        filtered,
        use_container_width=True,
        hide_index=True
    )

    if not filtered.empty:

        selected = st.selectbox(
            "Select a facility for detailed screening",
            filtered["name"].astype(str).tolist()
        )

        record = filtered[
            filtered["name"].astype(str) == selected
        ].iloc[0]

        st.divider()

        st.subheader(selected)

        col1, col2, col3 = st.columns(3)

        col1.metric(
            "District",
            str(record["district"])
        )

        col2.metric(
            "Extraction stage",
            format_stage(record.get("extraction_stage_pct"))
        )

        col3.metric(
            "Investigation priority",
            str(record["investigation_priority"])
        )

        st.write(
            "**Groundwater signal:**",
            record["groundwater_signal"]
        )

        st.write(
            "**District match confidence:**",
            record["district_match_confidence"]
        )

        st.write(
            "**Coordinate quality:**",
            record["coordinate_note"]
        )

        st.write(
            "**Decision reason:**",
            record["decision_reason"]
        )

        st.info(
            "Recommended action: "
            + str(record["next_action"])
        )


# ==================================================
# COMPARE LOCATIONS
# ==================================================

elif page == "Compare Locations":

    st.title("Alternative Site Comparison")

    st.write(
        "Compare groundwater indicators between "
        "two Tamil Nadu districts."
    )

    districts = sorted(
        groundwater["district"]
        .dropna()
        .unique()
        .tolist()
    )

    if len(districts) >= 2:

        col1, col2 = st.columns(2)

        district_a = col1.selectbox(
            "Proposed Location A",
            districts,
            index=0
        )

        district_b = col2.selectbox(
            "Proposed Location B",
            districts,
            index=1
        )

        if district_a == district_b:

            st.warning(
                "Please select two different districts."
            )

        else:

            row_a = groundwater[
                groundwater["district"] == district_a
            ].iloc[0]

            row_b = groundwater[
                groundwater["district"] == district_b
            ].iloc[0]

            indicators = [
                ("Extraction stage (%)", "extraction_stage_pct"),
                ("Annual recharge (Ham)", "total_annual_recharge"),
                ("Annual extraction (Ham)", "total_extraction"),
                ("Future availability (Ham)", "net_future_availability")
            ]

            comparison_rows = []

            for label, column in indicators:

                comparison_rows.append({
                    "Indicator": label,
                    district_a: row_a.get(column),
                    district_b: row_b.get(column)
                })

            comparison = pd.DataFrame(comparison_rows)

            st.dataframe(
                comparison,
                use_container_width=True,
                hide_index=True
            )

            stage_a = row_a["extraction_stage_pct"]
            stage_b = row_b["extraction_stage_pct"]

            if pd.notna(stage_a) and pd.notna(stage_b):

                if stage_a < stage_b:

                    st.success(
                        f"{district_a} has a lower district "
                        "groundwater extraction ratio."
                    )

                elif stage_b < stage_a:

                    st.success(
                        f"{district_b} has a lower district "
                        "groundwater extraction ratio."
                    )

                else:

                    st.info(
                        "Both districts have the same extraction ratio."
                    )

            st.warning(
                "This comparison is preliminary. A lower extraction "
                "ratio does not prove water availability or establish "
                "site suitability. Local water sources, quality, "
                "seasonality, competing demand and proposed facility "
                "water requirements must also be investigated."
            )


# ==================================================
# METHODOLOGY
# ==================================================

elif page == "Methodology":

    st.title("Methodology and Data Sources")

    st.subheader("Groundwater data")

    st.markdown(
        """
        Central Ground Water Board (CGWB).

        National Compilation on Dynamic Ground Water Resources
        of India, 2025.

        Tamil Nadu district-level groundwater assessment.
        """
    )

    st.subheader("Data-centre locations")

    st.markdown(
        """
        India Data Centre Watch community-maintained tracker.

        This is not an official government facility register.
        """
    )

    st.subheader("Screening bands")

    st.markdown(
        """
        | Extraction stage | Interpretation |
        |---|---|
        | Above 100% | Very high extraction signal |
        | 90–100% | High extraction signal |
        | 70–90% | Elevated extraction signal |
        | Below 70% | Lower extraction ratio |
        | Unavailable | Insufficient data |
        """
    )

    st.subheader("Limitations")

    st.markdown(
        """
        1. Groundwater indicators are district-level, not plot-level.
        2. Facility coordinates may be approximate.
        3. Repeated coordinates require verification.
        4. IT load is not equivalent to water consumption.
        5. Facility-level water withdrawal and consumption data
           are currently unavailable.
        6. Investigation priorities are rule-based, not
           machine-learning predictions.
        7. Lower extraction stage does not prove water abundance.
        """
    )

    st.markdown(
        """
        **Official CGWB reference**

        https://cgwb.gov.in/en/ground-water-resource-assessment-0

        **Data-centre tracker**

        https://github.com/Ashwask/india-datacenter-watch
        """
    )


# ==================================================
# FOOTER
# ==================================================

st.divider()

st.caption(
    "Data Centre Water Sustainability Intelligence System | "
    "Tamil Nadu Prototype | Decision Support Tool"
)
