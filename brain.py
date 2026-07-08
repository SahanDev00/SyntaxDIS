import os
import shutil
import gc
import time
from langchain_chroma import Chroma
from langchain_community.embeddings import FastEmbedEmbeddings
from langchain_groq import ChatGroq
from langchain_classic.chains import RetrievalQA
from langchain_classic.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.document_loaders import DirectoryLoader, TextLoader, PyPDFLoader
from langchain_core.prompts import PromptTemplate
from langchain_community.tools.tavily_search import TavilySearchResults

class SyntaxBrain:
    def __init__(self):
        self.memory = {}
        self.embeddings = FastEmbedEmbeddings()
        self.llm = ChatGroq(
            model_name="llama-3.1-8b-instant", 
            groq_api_key=os.getenv("GROQ_API_KEY")
        )
        self.base_db_path = "./db" 
        self.current_session = int(time.time())
         
        self.rules_db_path = f"{self.base_db_path}/rules_{self.current_session}"
        self.support_db_path = f"{self.base_db_path}/support_{self.current_session}"
        
        self.web_search = TavilySearchResults(api_key=os.getenv("TAVILY_API_KEY"), max_results=3)

    # --- MEMORY HELPERS ---
    def get_history(self, user_id):
        if user_id not in self.memory:
            return ""
        history = self.memory[user_id]
        return "\n".join([f"{m['role']}: {m['content']}" for m in history[-10:]])

    def save_to_memory(self, user_id, role, content):
        if user_id not in self.memory:
            self.memory[user_id] = []
        self.memory[user_id].append({"role": role, "content": content})
        if len(self.memory[user_id]) > 20:
            self.memory[user_id] = self.memory[user_id][-20:]

    def clear_memory(self, user_id):
        if user_id in self.memory:
            del self.memory[user_id]

    # --- KNOWLEDGE SYNC ---
    def sync_knowledge(self):
        for folder in ['./knowledge_base', './rules']:
            if not os.path.exists(folder):
                os.makedirs(folder)
        
        kb_docs = self._load_from_folder('./knowledge_base')
        if kb_docs: self._create_store(kb_docs, self.support_db_path)

        rules_docs = self._load_from_folder('./rules')
        if rules_docs: self._create_store(rules_docs, self.rules_db_path)
        
        return True

    def _load_from_folder(self, path):
        txt_loader = DirectoryLoader(path, glob="./*.txt", loader_cls=TextLoader)
        pdf_loader = DirectoryLoader(path, glob="./*.pdf", loader_cls=PyPDFLoader)
        return txt_loader.load() + pdf_loader.load()

    def _create_store(self, docs, path):
        splitter = RecursiveCharacterTextSplitter(chunk_size=800, chunk_overlap=100)
        chunks = splitter.split_documents(docs)
        Chroma.from_documents(documents=chunks, embedding=self.embeddings, persist_directory=path)

    # --- AI CORE LOGIC ---
    def ask_ai(self, question, user_id, use_rules=False):
        history_text = self.get_history(user_id)

        if use_rules:
            return self._query_vector_db(question, self.rules_db_path, history_text, is_rules=True)

        intent_prompt = f"History:\n{history_text}\n\nInput: '{question}'. Categorize as 'chat' or 'query' (one word)."
        intent = self.llm.invoke(intent_prompt).content.strip().lower()

        if "chat" in intent:
            chat_response = self.llm.invoke(f"System: You are Syntax-AI.\nHistory:\n{history_text}\nUser: {question}").content
            self.save_to_memory(user_id, "user", question)
            self.save_to_memory(user_id, "assistant", chat_response)
            return chat_response

        answer = self._query_vector_db(question, self.support_db_path, history_text)
        self.save_to_memory(user_id, "user", question)
        self.save_to_memory(user_id, "assistant", answer)
        return answer

    def _query_vector_db(self, question, db_path, history, is_rules=False):
        # FIX: Check if path exists, but allow fallback for support
        if not os.path.exists(db_path):
            if is_rules:
                return "⚠️ Rules database not initialized. Please run !sync."
            else:
                # If support DB is missing, go straight to web
                return self._web_fallback(question, history)

        vectorstore = Chroma(persist_directory=db_path, embedding_function=self.embeddings)
        retriever = vectorstore.as_retriever(search_kwargs={"k": 3})
        docs = retriever.invoke(question)
        context_text = "\n".join([d.page_content for d in docs])

        # If we have documents and they are relevant
        if docs and (is_rules or self._is_context_sufficient(question, context_text)):
            template = f"""
            You are Syntax-AI, a helpful Discord assistant. 
            Use the chat history and context below to answer.
            
            STRICT RULES:
            - ONLY use the "CONTEXT FROM FILES" provided below.
            - DO NOT add standard Discord rules, boilerplate, or made-up rules. Only use rules that were provided.
            
            CHAT HISTORY: {history}
            CONTEXT FROM FILES: {{context}}
            USER QUESTION: {{question}}
            ANSWER:"""
            
            prompt = PromptTemplate(input_variables=["context", "question"], template=template)
            qa = RetrievalQA.from_chain_type(
                llm=self.llm,
                chain_type="stuff",
                retriever=retriever,
                chain_type_kwargs={"prompt": prompt}
            )
            return qa.invoke({"query": question})["result"]

        # If context wasn't sufficient and it's not a rules check, use web
        return self._web_fallback(question, history) if not is_rules else "No matching rule found."

    def _is_context_sufficient(self, question, context):
        if not context.strip(): return False
        grader_prompt = f"Context: {context}\nQuestion: {question}\nIs the context enough? Answer 'yes' or 'no'."
        return "yes" in self.llm.invoke(grader_prompt).content.strip().lower()

    def _web_fallback(self, question, history):
        try:
            search_results = self.web_search.invoke(question)
            context = "\n".join([res['content'] for res in search_results])
            web_prompt = f"History:\n{history}\nWeb Data: {context}\nQuestion: {question}\nAnswer:"
            return f"🌐 **(Web Result):** {self.llm.invoke(web_prompt).content}"
        except Exception as e:
            return "I'm sorry, I couldn't find an answer in my database or on the web."
        
        
    # --- clear db ---
    def clear_rules(self):
        try: 
            # Capture the old path so we can delete ONLY this one
            old_path = self.rules_db_path
            
            self.rules_db = None 
            self.embeddings = None
            gc.collect()
            time.sleep(2)  

            # 1. Clear text files from the source folder
            if os.path.exists('./rules'):
                for f in os.listdir('./rules'):
                    os.remove(os.path.join('./rules', f))
            
            # 2. ROTATE: Get a brand new path name
            self.current_session = int(time.time())
            self.rules_db_path = f"{self.base_db_path}/rules_{self.current_session}"

            # 3. PRECISION DELETE: Only delete the old rules folder, NOT the whole ./db
            if os.path.exists(old_path):
                shutil.rmtree(old_path, ignore_errors=True)

            self.memory.clear()
            self.embeddings = FastEmbedEmbeddings() 
            return True
        except Exception as e:
            print(f"Error: {e}")
            return False

    def clear_support_kb(self):
        try:
            # Capture the old path
            old_path = self.support_db_path
            
            self.support_db = None 
            self.embeddings = None
            gc.collect()
            time.sleep(2) 

            # 1. Clear source files
            if os.path.exists('./knowledge_base'):
                for file in os.listdir('./knowledge_base'):
                    file_path = os.path.join('./knowledge_base', file)
                    if os.path.isfile(file_path):
                        os.remove(file_path)

            # 2. ROTATE: Get a brand new path name
            self.current_session = int(time.time())
            self.support_db_path = f"{self.base_db_path}/support_{self.current_session}"
            
            # 3. PRECISION DELETE: Only delete the old support folder
            if os.path.exists(old_path):
                shutil.rmtree(old_path, ignore_errors=True)

            self.memory.clear()
            self.embeddings = FastEmbedEmbeddings()
            return True
        except Exception as e:
            print(f"Error: {e}")
            return False