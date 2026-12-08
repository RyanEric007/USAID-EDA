import os
import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

from analysis_view import show_analysis

BASE = Path(os.environ.get("USAID_ROOT", "~/Desktop/Playground/USAID")).expanduser()
ANALYSIS = BASE / "usaid-files-analysis" / "activities"
DATABASE = BASE / "usaid-files-data" / "usaid_files.sqlite"
TESTS = {
    "T1": "Platform restrictions",
    "T2": "Monitoring",
    "T3": "Messaging",
    "T4": "Support to political actors",
    "T5": "Promoting USAID’s image",
    "T6": "U.S. audiences",
}
GRADES = ["paid for", "done", "proposed", "discussed"]

st.set_page_config(page_title="USAID Files Explorer", layout="wide")
st.title("USAID Files Explorer")
st.caption("Browse the published activity catalogue and search the companion repository’s recorded quotations.")
status = os.environ.get("USAID_UPDATE_STATUS")
if status:
    st.caption(status)
st.caption(
    "Data and analysis by Kevin Bass ([analysis](https://github.com/kevinnbass/usaid-files-analysis) · "
    "[data](https://github.com/kevinnbass/usaid-files-data)), "
    "[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). "
    "This dashboard filters, summarizes and displays the published data."
)


@st.cache_data
def load_table(path, modified):
    return pd.read_csv(path, sep="\t", dtype=str, keep_default_na=False)


def show_table(frame):
    st.dataframe(frame, hide_index=True, width="stretch")


def download(frame, filename):
    st.download_button("Download CSV", frame.to_csv(index=False), filename, "text/csv")


def activity_catalogue():
    activity_path = ANALYSIS / "activities.tsv"
    evidence_path = ANALYSIS / "activity_rows.tsv"
    if not activity_path.is_file() or not evidence_path.is_file():
        st.error(f"Activity tables were not found in {ANALYSIS}. Set USAID_ROOT to the folder containing both clones.")
        return

    activities = load_table(activity_path, activity_path.stat().st_mtime_ns)
    evidence = load_table(evidence_path, evidence_path.stat().st_mtime_ns)
    places = activities["countries"].map(
        lambda value: {place.strip() for place in value.split(";") if place.strip()}
    )
    search_column, place_column, grade_column = st.columns([2, 1, 1])
    query = search_column.text_input("Search activity labels, IDs or quotations").strip()
    place = place_column.selectbox("Place", ["All places", *sorted(set().union(*places))])
    grades = grade_column.multiselect("Strongest grade", GRADES)
    test_column, fit_column = st.columns(2)
    tests = test_column.multiselect("Tests (match any)", list(TESTS), format_func=lambda code: f"{code} · {TESTS[code]}")
    plain = fit_column.checkbox("Require a plain fit", help="Applies to any selected test, or any of the six tests when none are selected.")

    filtered = activities
    if query:
        matching_rows = evidence["quote"].str.contains(query, case=False, regex=False)
        matches = activities["label"].str.contains(query, case=False, regex=False)
        matches |= activities["activity_id"].str.contains(query, case=False, regex=False)
        matches |= activities["activity_id"].isin(evidence.loc[matching_rows, "activity_id"])
        filtered = filtered[matches.reindex(filtered.index)]
    if place != "All places":
        filtered = filtered.loc[places.loc[filtered.index].map(lambda values: place in values).astype(bool)]
    if grades:
        filtered = filtered[filtered["strongest_grade"].isin(grades)]
    if tests or plain:
        selected = tests or list(TESTS)
        if plain:
            mask = filtered[[f"{code}_fit" for code in selected]].eq("plain")
        else:
            mask = filtered[[f"{code}_grade" for code in selected]].ne("")
        filtered = filtered[mask.any(axis=1)]

    linked = evidence[evidence["activity_id"].isin(filtered["activity_id"])]
    for column, label, value in zip(
        st.columns(3), ["Activities", "Linked passages", "Source documents"],
        [len(filtered), linked["row"].nunique(), linked["document"].nunique()],
    ):
        column.metric(label, f"{value:,}")

    if filtered.empty:
        st.info("No activities match these filters.")
        return

    table_column, chart_column = st.columns([3, 2])
    display = filtered[["activity_id", "label", "strongest_grade", "countries"]].rename(columns={
        "activity_id": "ID", "label": "Activity", "strongest_grade": "Strongest grade", "countries": "Places",
    })
    with table_column:
        show_table(display)
        download(filtered, "usaid-activities.csv")
    with chart_column:
        st.subheader("Activities by test")
        counts = {code: int(filtered[f"{code}_grade"].ne("").sum()) for code in TESTS}
        st.bar_chart(pd.Series(counts, name="Activities"), horizontal=True, sort=False)
        st.caption("Activities can count toward more than one test.")

    st.subheader("Read the evidence")
    labels = filtered.set_index("activity_id")["label"]
    activity_id = st.selectbox("Activity", labels.index, format_func=lambda key: f"{key} · {labels[key]}")
    for row in linked[linked["activity_id"] == activity_id].itertuples():
        with st.expander(f"{row.document_title} · p. {row.page} · {row.row}"):
            st.text(row.quote)
            st.caption(f"{row.document} · {row.grade} · {row.tests}")
            if row.address.startswith(("https://", "http://")):
                st.link_button("Open original document", row.address)


@st.cache_data
def search_passages(database, modified, query):
    escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    with sqlite3.connect(f"{database.resolve().as_uri()}?mode=ro", uri=True) as connection:
        return pd.read_sql_query(
            """
            SELECT uid, doc_id, page, grade, quote
            FROM rows
            WHERE quote LIKE ? ESCAPE '\\'
            ORDER BY doc_id, page, uid
            """,
            connection,
            params=(f"%{escaped}%",),
        )


def passage_search():
    if not DATABASE.is_file():
        st.error(f"Companion database was not found at {DATABASE}.")
        return
    query = st.text_input("Find words in recorded quotations", placeholder="e.g. Ukraine").strip()
    if not query:
        return
    matches = search_passages(DATABASE, DATABASE.stat().st_mtime_ns, query)
    st.metric("Matching passages", len(matches))
    if matches.empty:
        st.info("No recorded quotations contain that text.")
        return
    st.bar_chart(matches["grade"].value_counts().rename("Passages"), horizontal=True)
    show_table(matches)
    download(matches, "usaid-quotation-matches.csv")
    st.caption("These counts describe recorded passages. Use the document ID and page to check the original context.")


analysis, catalogue, passages = st.tabs(["Test and grade analysis", "Activity catalogue", "Quotation search"])
with analysis:
    activity_path = ANALYSIS / "activities.tsv"
    evidence_path = ANALYSIS / "activity_rows.tsv"
    if activity_path.is_file() and evidence_path.is_file():
        show_analysis(
            load_table(activity_path, activity_path.stat().st_mtime_ns),
            load_table(evidence_path, evidence_path.stat().st_mtime_ns),
            TESTS, GRADES,
        )
    else:
        st.error(f"Activity tables were not found in {ANALYSIS}.")
with catalogue:
    activity_catalogue()
with passages:
    passage_search()
