# Codebase RAG: onboarding guide for Python repos

## Phases
1. **Chunk:** split a repo into functions and classes (no API key, no installs).
2. **Search:** embeddings plus keyword search over the chunks.
3. **Answer:** LLM answers with file names and line numbers.
4. **Evaluate:** 20 questions about a repo you know, checked by hand.
5. **UI:** Streamlit app.
6. **Bug locator:** paste a traceback, get the likely files.

## Run phase 1
    python -m src.chunker "PATH_TO_REPO"
