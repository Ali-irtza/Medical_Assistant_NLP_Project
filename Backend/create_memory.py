# Libraries: pip install langchain langchain_community langchain_huggingface faiss-cpu pypdf langchain-text-splitters python-dotenv
from langchain_community.document_loaders import PyPDFLoader, DirectoryLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
import os
from dotenv import load_dotenv

load_dotenv()

# Step 1: Load Raw PDF's
DATA_PATH = './data'

def load_pdf_files(path):
    loader = DirectoryLoader(path, 
                             glob="*.pdf",
                             loader_cls=PyPDFLoader)
    documents = loader.load()
    return documents

documents = load_pdf_files(DATA_PATH)
print(f"Loaded {len(documents)} pages/documents from {DATA_PATH}")

# Step 2: Create chunks
def create_chunks(extracted_data):
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=50,
    )
    text_chunks = text_splitter.split_documents(extracted_data)
    return text_chunks

text_chunks = create_chunks(extracted_data=documents)
print("Length of text chunks:", len(text_chunks))

# Step 3: Create Embeddings
def get_embedding_model():
    embedding_model = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
    return embedding_model

embedding_model = get_embedding_model()

# Step 4: Store in vector DB
DB_FAISS_PATH = 'vectorstore/db_faiss'

if not os.path.exists('vectorstore'):
    os.makedirs('vectorstore')

print("Generating FAISS index... this may take a few minutes for 7,000 chunks.")
db = FAISS.from_documents(text_chunks, embedding_model)
db.save_local(DB_FAISS_PATH)
print(f"Vector Store saved at {DB_FAISS_PATH}")