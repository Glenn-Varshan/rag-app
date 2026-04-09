import streamlit as st
import requests

API = "http://localhost:8000"

SUPPORTED = ["txt", "md", "pdf", "csv", "json"]

st.set_page_config(page_title="RAG App", page_icon="🔍")
st.title("🔍 RAG App")

tab1, tab2, tab3 = st.tabs(["📤 Upload File", "📥 Paste Text", "❓ Ask"])

with tab1:
    st.header("Upload a Document")
    st.info("✅ Supported: .txt, .md, .pdf, .csv, .json\n\n❌ Not supported: .docx, .pptx, .xlsx, .html, .epub")
    uploaded = st.file_uploader("Choose a file", type=SUPPORTED)

    if st.button("Upload & Ingest") and uploaded:
        with st.spinner("Processing file..."):
            res = requests.post(
                f"{API}/upload",
                files={"file": (uploaded.name, uploaded.read(), "application/octet-stream")}
            )
        if res.ok:
            st.success(f"✅ {res.json()['message']}")
        else:
            st.error(f"❌ {res.json().get('error', 'Upload failed')}")

with tab2:
    st.header("Paste Text")
    title = st.text_input("Title (e.g. 'Meeting Notes')")
    text = st.text_area("Paste your document text here", height=300)

    if st.button("Save Document") and title and text:
        with st.spinner("Ingesting..."):
            res = requests.post(f"{API}/ingest", json={"title": title, "text": text})
        if res.ok:
            st.success(f"✅ {res.json()['message']}")
        else:
            st.error("❌ Failed to ingest document.")

with tab3:
    st.header("Ask a Question")
    question = st.text_input("Your question")

    if st.button("Ask") and question:
        with st.spinner("Thinking..."):
            res = requests.post(f"{API}/ask", json={"question": question})
        
        #st.write("Status code:", res.status_code)  # debug line
        #st.write("Raw response:", res.text)         # debug line

        if res.ok:
            data = res.json()
            st.markdown("### Answer")
            st.write(data["answer"])
            with st.expander("📚 Source chunks used"):
                for i, chunk in enumerate(data["sources"]):
                    st.markdown(f"**Chunk {i+1}:**")
                    st.text(chunk)
        else:
            st.error(f"❌ Error: {res.text}")