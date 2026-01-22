import streamlit as st
import os
from dotenv import load_dotenv

# Core LangChain & HuggingFace imports
from langchain_huggingface import HuggingFaceEndpoint, HuggingFaceEmbeddings, ChatHuggingFace
from langchain_core.prompts import PromptTemplate
from langchain_classic.chains import RetrievalQA
from langchain_community.vectorstores import FAISS

# 1. SETUP & CONFIGURATION
load_dotenv()
DB_FAISS_PATH = 'vectorstore/db_faiss'
HUGGINGFACE_REPO_ID = "mistralai/Mistral-7B-Instruct-v0.2"
HF_TOKEN = os.getenv("HF_TOKEN")

st.set_page_config(page_title="MediBot Assistant", page_icon="💊")

# 2. CACHING HEAVY ASSETS
@st.cache_resource
def load_knowledge_base():
    """Loads the vector database and embedding model once."""
    embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
    db = FAISS.load_local(DB_FAISS_PATH, embeddings, allow_dangerous_deserialization=True)
    return db

@st.cache_resource
def load_ai_model():
    """Initializes the Mistral LLM via HuggingFace Endpoint."""
    llm = HuggingFaceEndpoint(
        repo_id=HUGGINGFACE_REPO_ID,
        max_new_tokens=512,
        temperature=0.5,
        huggingfacehub_api_token=HF_TOKEN,
        task="text-generation"
    )
    return ChatHuggingFace(llm=llm)

# 3. MAIN CHAT LOGIC
def main():
    st.title("MediBot - Medical Knowledge Chat")
    st.markdown("---")

    if "messages" not in st.session_state:
        st.session_state.messages = []

    # Initialize the QA Chain once per session
    if "qa_chain" not in st.session_state:
        db = load_knowledge_base()
        llm = load_ai_model()
        
        template = """Use the provided context to answer the question. 
        If you don't know, say you don't know. 
        Context: {context}
        Question: {question}
        Answer directly:"""
        
        prompt = PromptTemplate(template=template, input_variables=["context", "question"])
        
        st.session_state.qa_chain = RetrievalQA.from_chain_type(
            llm=llm,
            chain_type="stuff",
            retriever=db.as_retriever(search_kwargs={"k": 3}),
            return_source_documents=True,
            chain_type_kwargs={"prompt": prompt}
        )

    # Display chat history with their respective sources
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            # If it's the assistant and sources exist, show the toggle
            if message["role"] == "assistant" and "sources" in message:
                with st.expander("View Evidence Sources"):
                    for i, doc in enumerate(message["sources"]):
                        st.markdown(f"**Source {i+1}:**")
                        st.caption(doc.page_content[:400] + "...")
                        st.markdown(f"*Reference: {os.path.basename(doc.metadata['source'])}, Page {doc.metadata['page']}*")

    # Handle user input
    if user_query := st.chat_input("Ask a medical question..."):
        st.chat_message("user").markdown(user_query)
        st.session_state.messages.append({"role": "user", "content": user_query})

        # Process Response
        with st.chat_message("assistant"):
            with st.spinner("Consulting Medical Encyclopedia..."):
                try:
                    # Run the RAG chain
                    response = st.session_state.qa_chain.invoke({"query": user_query})
                    
                    # Handle ChatMessage object or string result
                    raw_result = response["result"]
                    answer = raw_result.content if hasattr(raw_result, 'content') else raw_result
                    sources = response["source_documents"]

                    # Display the answer
                    st.markdown(answer)
                    
                    # Display the toggle/expander for current answer
                    with st.expander("View Evidence Sources"):
                        for i, doc in enumerate(sources):
                            st.markdown(f"**Source {i+1}:**")
                            st.caption(doc.page_content[:400] + "...")
                            st.markdown(f"*Reference: {os.path.basename(doc.metadata['source'])}, Page {doc.metadata['page']}*")

                    # Save to history for persistence
                    st.session_state.messages.append({
                        "role": "assistant", 
                        "content": answer, 
                        "sources": sources
                    })

                except Exception as e:
                    st.error(f"Error: {e}")

if __name__ == "__main__":
    main()