import os
from langchain_chroma import Chroma

class SyntaxGuard:
    def __init__(self, ai_engine, db):
        self.ai = ai_engine
        self.db = db

    async def analyze_message(self, message):
        """Uses the specialized Rules Vector DB to check for violations"""
        
        # 1. Path to the Rules Database
        rules_db_path = self.ai.rules_db_path
        
        # 2. SAFETY CHECK: If the Rules DB folder doesn't exist, everything is CLEAN
        if not os.path.exists(rules_db_path): 
            return "CLEAN"

        try: 
            rules_store = Chroma(
                persist_directory=rules_db_path, 
                embedding_function=self.ai.embeddings
            )
            
            # Look for rules that match the user's message
            relevant_rules = rules_store.similarity_search(message.content, k=3)
            
            # If the vector search finds absolutely nothing related to the message, it's CLEAN
            if not relevant_rules:
                return "CLEAN"

            rules_context = "\n".join([doc.page_content for doc in relevant_rules])

            # 4. ANALYZE: High-precision prompt
            prompt = f"""
            You are an AI Safety Guard for a Discord server. 
            Analyze the user's message using ONLY the retrieved rules context below.
            
            --- RETRIEVED RULES CONTEXT ---
            {rules_context}
            
            --- USER MESSAGE ---
            "{message.content}"

            TASK:
            - If the message violates a specific rule, respond: 'VIOLATION: [Rule Name] - [Short Reason]'
            - If it's a severe threat (scams, raids, malware), respond: 'CRITICAL: [Reason]'
            - If the message is a greeting (hi, hello), a harmless question, or does NOT break a specific rule, respond: 'CLEAN'
            - Be lenient. Do not flag unless a clear rule is broken. Do not hallucinate rules.
            """
            
            response = self.ai.llm.invoke(prompt).content.strip()
            return response

        except Exception as e:
            print(f"⚠️ Guard Error: {e}")
            return "CLEAN"  