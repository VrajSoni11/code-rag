"""Phase 5: Streamlit UI. Run with: streamlit run app.py"""
import json
from pathlib import Path

import streamlit as st

from src.answer import answer
from src.bug import locate
from src.chunker import chunk_repo
from src.search import build_index

st.title("Codebase Guide")

folder = st.text_input("Project folder")
st.caption("Indexing sends this code to Google's Gemini API.")
if st.button("Index project") and folder:
    try:
        with st.spinner("Indexing..."):
            chunks = chunk_repo(folder.strip().strip('"'))
            if not chunks:
                st.warning("No supported code found in that folder.")
            else:
                Path("chunks.json").write_text(json.dumps(chunks), encoding="utf-8")
                build_index()
                st.success(f"Indexed {len(chunks)} chunks")
    except Exception as error:
        st.error(str(error))

question = st.text_input("Your question about the code")
if st.button("Ask") and question:
    try:
        with st.spinner("Searching..."):
            text, sources = answer(question)
        st.markdown(text)
        st.subheader("Code searched")
        for c in sources:
            with st.expander(f"{c['file']}:{c['start']}-{c['end']}  {c['name']}"):
                st.code(c["code"], language=Path(c["file"]).suffix[1:])
    except FileNotFoundError:
        st.error("Index a project first.")
    except Exception as error:
        st.error(str(error))

st.divider()
st.subheader("Bug locator")
error_text = st.text_area("Paste an error or traceback")
if st.button("Find the bug") and error_text:
    try:
        with st.spinner("Looking..."):
            text, sources = locate(error_text)
        st.markdown(text)
        for c in sources:
            with st.expander(f"{c['file']}:{c['start']}-{c['end']}  {c['name']}"):
                st.code(c["code"], language=Path(c["file"]).suffix[1:])
    except FileNotFoundError:
        st.error("Index a project first.")
    except Exception as error:
        st.error(str(error))