"""Compare published activity grades across tests and inspect the evidence."""
import altair as alt
import pandas as pd
import streamlit as st


def test_grades(activities, tests, grades, plain_only):
    per_test = []
    for test, label in tests.items():
        grade = activities[f"{test}_grade"]
        included = grade.isin(grades)
        if plain_only:
            included &= activities[f"{test}_fit"].eq("plain")
        per_test.append(pd.DataFrame({
            "Activity ID": activities.loc[included, "activity_id"],
            "Test": f"{test} · {label}",
            "Grade": grade.loc[included],
        }))
    return pd.concat(per_test, ignore_index=True)


def show_analysis(activities, evidence, tests, grades):
    st.subheader("Which tests have more done than proposed activities?")
    plain_only = st.toggle("Plain fits only", key="eda-plain")
    records = test_grades(activities, tests, grades, plain_only)
    test_order = [f"{code} · {label}" for code, label in tests.items()]
    labels = {name: name.split(" · ", 1)[0] for name in test_order}

    counts = (records.groupby(["Test", "Grade"])["Activity ID"].nunique()
              .reindex(pd.MultiIndex.from_product([test_order, grades], names=["Test", "Grade"]), fill_value=0)
              .rename("Activities").reset_index())
    counts["Grade order"] = counts["Grade"].map({name: index for index, name in enumerate(grades)})
    st.caption(
        "Counts use the published grade for each test. An activity can appear under multiple tests. "
        "The toggle keeps plain fits for the specific test being counted."
    )

    segment = alt.selection_point(name="segment", fields=["Test", "Grade"], toggle=False)
    chart = (
        alt.Chart(counts).mark_bar(cursor="pointer").encode(
            x=alt.X("Activities:Q", stack="zero"),
            y=alt.Y("Test:N", sort=test_order, title=None),
            color=alt.Color("Grade:N", sort=grades, scale=alt.Scale(
                domain=grades, range=["#275b96", "#198779", "#b86a1b", "#737889"],
            )),
            order=alt.Order("Grade order:Q"),
            opacity=alt.condition(segment, alt.value(1), alt.value(0.35)),
            tooltip=[alt.Tooltip("Test:N"), alt.Tooltip("Grade:N"), alt.Tooltip("Activities:Q")],
        ).add_params(segment).properties(height=255)
    )
    event = st.altair_chart(
        chart, width="stretch", key=f"eda-chart-{plain_only}", on_select="rerun", selection_mode="segment",
    )

    with st.expander("See exact counts and done–proposed differences"):
        comparison = counts.pivot(index="Test", columns="Grade", values="Activities")
        comparison = comparison.reindex(index=test_order, columns=grades).reset_index()
        comparison["Done minus proposed"] = comparison["done"] - comparison["proposed"]
        st.dataframe(comparison, hide_index=True, width="stretch")
        st.download_button("Download counts as CSV", comparison.to_csv(index=False), "test-grade-counts.csv", "text/csv")

    st.subheader("Read the evidence")
    st.caption("Click a bar segment, or choose a test and grade below.")
    selections = event.selection.get("segment", [])
    if selections:
        test_name = selections[0]["Test"]
        grade_name = selections[0]["Grade"]
        st.write(f"**{test_name} · {grade_name.capitalize()}**")
    else:
        test_control, grade_control = st.columns(2)
        test_name = test_control.selectbox("Test to inspect", test_order)
        grade_name = grade_control.selectbox("Grade to inspect", ["done", "proposed", "paid for", "discussed"])
    matches = records.loc[records["Test"].eq(test_name) & records["Grade"].eq(grade_name), "Activity ID"]
    if matches.empty:
        st.info("No activities match this test and grade.")
        return

    selected_activities = activities.loc[activities["activity_id"].isin(matches), ["activity_id", "label", "countries"]]
    display = selected_activities.rename(columns={"activity_id": "ID", "label": "Activity", "countries": "Places"})
    st.caption(f"{len(display):,} activities. Select a row to read its supporting quotations.")
    test = labels[test_name]
    event = st.dataframe(
        display, hide_index=True, width="stretch", key=f"eda-activities-{test}-{grade_name}-{plain_only}",
        on_select="rerun", selection_mode="single-row",
    )
    if not event.selection.rows:
        return

    activity = display.iloc[event.selection.rows[0]]
    st.subheader(activity["Activity"])
    rows = evidence.loc[evidence["activity_id"].eq(activity["ID"])]
    supporting = rows.loc[rows["tests"].str.split().map(lambda codes: test in codes)]
    if supporting.empty:
        st.caption("The catalogue links these passages to the activity.")
        supporting = rows
    for row in supporting.itertuples():
        with st.expander(f"{row.document_title} · p. {row.page} · {row.row}"):
            st.text(row.quote)
            st.caption(f"{row.document} · {row.grade} · {row.tests}")
            if row.address.startswith(("https://", "http://")):
                st.link_button("Open original document", row.address, key=f"eda-source-{row.Index}")
