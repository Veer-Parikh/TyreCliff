"""TyreCliff Streamlit frontend.

Run from the repository root:

    streamlit run src/tyrecliff/frontend/app.py

The app is a presentation layer over pipeline artifacts and pure model code:
it reads data/processed and artifacts/ and never mutates them or the dataset.
"""

import streamlit as st

from tyrecliff.frontend.pages import dashboard, explorer, overview, playground, predictions

PAGES = {
    "Overview": overview.render,
    "Race explorer": explorer.render,
    "Results dashboard": dashboard.render,
    "Strategy playground": playground.render,
    "Prediction browser": predictions.render,
}


def main() -> None:
    st.set_page_config(page_title="TyreCliff", page_icon="🏎️", layout="wide")
    st.sidebar.title("🏎️ TyreCliff")
    st.sidebar.caption("F1 tyre-degradation forecasting and pit-strategy replay")
    choice = st.sidebar.radio("Page", list(PAGES), label_visibility="collapsed")
    try:
        PAGES[choice]()
    except FileNotFoundError as error:
        st.error(str(error))
        st.stop()


main()
