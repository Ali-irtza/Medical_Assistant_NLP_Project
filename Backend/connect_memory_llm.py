import os
from dotenv import load_dotenv
from langchain_huggingface import HuggingFaceEndpoint, HuggingFaceEmbeddings, ChatHuggingFace
from langchain_core.prompts import PromptTemplate
from langchain_classic.chains import RetrievalQA
from langchain_community.vectorstores import FAISS

load_dotenv()

# Step 1: Setup LLM
HF_TOKEN = os.environ.get("HF_TOKEN")
HUGGINGFACE_REPO_ID = "mistralai/Mistral-7B-Instruct-v0.2" #Model 

def load_llm(huggingface_repository_id):
    llm = HuggingFaceEndpoint(
        repo_id=huggingface_repository_id,
        max_new_tokens=512,
        temperature=0.5,
        huggingfacehub_api_token=HF_TOKEN,
        task="text-generation" 
    )
    return ChatHuggingFace(llm=llm)

# Step 2: Connect LLM with FAISS
DB_FAISS_PATH = 'vectorstore/db_faiss'

CUSTOM_PROMPT_TEMPLATE = """
Use the pieces of information provided in the context to answer the user's question.
If you don't know the answer, just say that you don't know, don't try to make up an answer.
Don't provide anything out of the given context.

Context: {context}
Question: {question}

Start the answer directly with no small talk please.
"""

def set_custom_prompt(custom_prompt_template):
    return PromptTemplate(
        template=custom_prompt_template,
        input_variables=["context", "question"]
    )

embedding_model = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")

db = FAISS.load_local(
    DB_FAISS_PATH, 
    embedding_model, 
    allow_dangerous_deserialization=True
)

qa_chain = RetrievalQA.from_chain_type(
    llm=load_llm(HUGGINGFACE_REPO_ID),
    chain_type="stuff",
    retriever=db.as_retriever(search_kwargs={"k": 3}),
    return_source_documents=True,
    chain_type_kwargs={"prompt": set_custom_prompt(CUSTOM_PROMPT_TEMPLATE)}
)

if __name__ == "__main__":
    user_query = input("Write Query here: ")
    response = qa_chain.invoke(user_query)

    print("\n" + "="*50)
    print("ANSWER:")
    
    # Check if the result is a string or a Message object
    result = response['result']
    if hasattr(result, 'content'):
        print(result.content)
    else:
        print(result)
        
    print("="*50)

    print("\nSOURCE DOCUMENTS USED:")
    for i, doc in enumerate(response['source_documents']):
        print(f"\n--- Source {i+1} ---")
        print(f"Content Snippet: {doc.page_content[:200]}...") 
        print(f"Metadata: {doc.metadata}")
    print("="*50)