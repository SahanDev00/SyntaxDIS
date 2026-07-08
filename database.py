import os
import sqlite3

class SyntaxDB:
    def __init__(self, db_path="db/syntax.db"): 
        os.makedirs(os.path.dirname(db_path), exist_ok=True)       
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.cursor = self.conn.cursor()
        self._create_tables()

    def _create_tables(self):
        """Creates the necessary tables for leveling and user stats."""
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                xp INTEGER DEFAULT 0,
                level INTEGER DEFAULT 1,
                messages_sent INTEGER DEFAULT 0,
                strikes INTEGER DEFAULT 0
            )
        ''')
        self.conn.commit()
        
    def add_strike(self, user_id):
        """Increments strike count and returns the new total"""
        # Ensure user exists first
        self.get_user(user_id) 
        
        self.cursor.execute("UPDATE users SET strikes = strikes + 1 WHERE user_id = ?", (user_id,))
        self.conn.commit()
        
        self.cursor.execute("SELECT strikes FROM users WHERE user_id = ?", (user_id,))
        return self.cursor.fetchone()[0]

    def reset_strikes(self, user_id):
        """Clears all strikes for a user"""
        self.cursor.execute("UPDATE users SET strikes = 0 WHERE user_id = ?", (user_id,))
        self.conn.commit()

    def get_user(self, user_id):
        self.cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        user = self.cursor.fetchone()
        if not user: 
            self.cursor.execute("INSERT INTO users (user_id, xp, level, messages_sent, strikes) VALUES (?, 0, 1, 0, 0)", (user_id,))
            self.conn.commit()
            return (user_id, 0, 1, 0, 0) # Return all 5 values
        return user

    def add_xp(self, user_id, amount):
        user = self.get_user(user_id)
        new_xp = user[1] + amount
        new_msgs = user[3] + 1
         
        new_level = (new_xp // 100) + 1
        
        self.cursor.execute('''
            UPDATE users SET xp = ?, level = ?, messages_sent = ? WHERE user_id = ?
        ''', (new_xp, new_level, new_msgs, user_id))
        self.conn.commit()
        
        return new_level > user[2]  # Returns True if they leveled up