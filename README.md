# 💊 MediBot - RAG-based Medical Assistant

An AI-driven medical chatbot that uses **Retrieval-Augmented Generation (RAG)** to provide answers from authorized medical encyclopedias.

### 🚀 Features
- **Fact-Grounded Answers:** Uses a FAISS vector database to ensure accuracy.
- **Source Verification:** Every answer includes a toggle to view the original text and page number.
- **Modern UI:** Built with Streamlit for a responsive chat experience.

### 🛠️ Tech Stack
- **LLM:** Mistral-7B-Instruct-v0.2
- **Framework:** LangChain
- **Vector Store:** FAISS
- **Frontend:** Streamlit

### ⚙️ Installation
1. Clone the repo: `git clone  https://github.com/Ali-irtza/Medical_Assistant_NLP_Project.git`
2. Install libraries: `pip install -r requirements.txt`
3. Add your `HF_TOKEN` to a `.env` file.
4. Run the app: `streamlit run app.py`
