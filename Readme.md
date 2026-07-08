# 🤖 SyntaxDIS Premium Agent v1.0 (Enterprise Suite)

SyntaxDIS is a professional-grade, autonomous AI Discord Agent. It features a **RAG (Retrieval-Augmented Generation)** brain, a sophisticated UI-based ticketing system, autonomous AI moderation with strike tracking, and a full social ecosystem.

## 🚀 Key Features

- **🧠 AI RAG Brain:** Context-aware responses using local PDF/Text files from your knowledge base.
- **🌐 Live Web Search:** Deep-research fallback via Tavily if local documents don't have the answer.
- **🛡️ AI Auto-Guard:** Autonomous moderation that analyzes message intent, deletes toxicity, and issues automated warnings.
- **⚖️ Strike System:** Persistent SQLite-backed infraction tracking. Auto-mutes at 2 strikes and auto-bans at 3 strikes.
- **🎫 Smart AI Tickets:** Professional UI Modals (pop-ups) for support. Includes AI pre-screening and automated **Text Transcripts** sent to logs upon closing.
- **📊 Leveling System:** SQLite-backed XP system with visual progress bars and competitive leaderboards.
- **📸 Dynamic Welcomer:** Generates custom welcome cards for new members via PIL.
- **📜 Staff Audit Logs:** Real-time logging of deleted messages, edits, AI queries, and moderation actions.
- **🏷️ Auto-Role:** Instant role assignment for new members (configured via .env).
- **🖱️ Modern UI:** Frictionless experience using Discord Buttons and Modals for high-end server feel.

## 🛠️ Installation

1.  **Clone the Repository** and place your knowledge files (.txt, .pdf) in the `/knowledge_base` folder.
2.  **Configure Environment:** Create a `.env` file in the root directory:
    ```env
    DISCORD_TOKEN=your_discord_bot_token
    GROQ_API_KEY=your_groq_api_key
    TAVILY_API_KEY=your_tavily_search_key
    LOG_CHANNEL_ID=your_log_channel_id
    WELCOME_CHANNEL_ID=your_welcome_channel_id
    AUTO_ROLE_ID=your_role_id_here
    ```
3.  **Deploy:**
    - **Windows:** Double-click `start.bat` to install dependencies and launch.
    - **Docker:** Ensure Docker is running, then run `docker-compose up -d`.

## 🎮 Commands Reference

### 🧠 AI & Support

| Command          | Usage             | Description                                   | Permission    |
| :--------------- | :---------------- | :-------------------------------------------- | :------------ |
| `!ask`           | `!ask <question>` | Consult the AI Brain (Docs + Web)             | Everyone      |
| `!ticket`        | `!ticket`         | Opens the Support Modal (Pop-up Form)         | Everyone      |
| `!rules`         | `!rules`          | Displays server rules from the knowledge base | Everyone      |
| `!setup_tickets` | `!setup_tickets`  | Deploys a permanent "Open Ticket" button hub  | Administrator |
| `!sync`          | `!sync`           | Refresh AI memory with new local files        | Administrator |

### 🛡️ Moderation & Strikes

| Command     | Usage                  | Description                            | Permission      |
| :---------- | :--------------------- | :------------------------------------- | :-------------- |
| `!strikes`  | `!strikes [@user]`     | View a user's current infraction count | Manage Members  |
| `!unstrike` | `!unstrike @user`      | Resets a user's strike count to 0      | Manage Members  |
| `!mute`     | `!mute @user [mins]`   | Native Discord Timeout (Default: 60m)  | Manage Members  |
| `!unmute`   | `!unmute @user`        | Instantly removes an active timeout    | Manage Members  |
| `!clear`    | `!clear <qty>`         | Mass-deletes recent messages           | Manage Messages |
| `!kick`     | `!kick @user [reason]` | Kicks a member from the server         | Kick Members    |
| `!ban`      | `!ban @user [reason]`  | Permanently bans a member              | Ban Members     |

### 📊 Social & Utility

| Command        | Usage                 | Description                             | Permission    |
| :------------- | :-------------------- | :-------------------------------------- | :------------ |
| `!rank`        | `!rank [@user]`       | View level, XP, and progress bar        | Everyone      |
| `!leaderboard` | `!leaderboard`        | See the top 5 most active members       | Everyone      |
| `!serverinfo`  | `!serverinfo`         | Displays server stats and owner details | Everyone      |
| `!announce`    | `!announce #ch <msg>` | Posts a branded Embed announcement      | Administrator |
| `!help`        | `!` or `!help`        | Displays this premium command menu      | Everyone      |

---

_Built with ❤️ for high-performance Discord communities._
