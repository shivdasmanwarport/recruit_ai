                    Recruit-AI
                        │
             ┌──────────┴──────────┐
             │                     │
          RAG/Resume            Agents
             │                     │
        Shortlisting       ┌───────┼────────┐
                           │       │        │
                        Research  Email  Calendar
                           │
                    ┌──────┴──────┐
                    │             │
                  GitHub       LeetCode



                    Checkpointer
                         ↑
                         │
Recruiter ──→ Supervisor ──→ Specialist Agent
                ↑                  ↑
                │                  │
                └── conversation ─┘
                      history



                    ┌───────────────┐
                    │   Supervisor  │
                    └───────┬───────┘
                            │
              ┌─────────────┼─────────────┐
              ↓             ↓             ↓
        Resume Agent   Research Agent  Action Agent
              │             │             │
              └─────────────┼─────────────┘
                            ↓
                    Conversation State
                            ↓
                       Checkpointer
                            ↓
                      session_id



Recruiter
   │
   │ candidate_id + question
   ▼
Supervisor
   │
   │ research_agent
   ▼
Research Service
   │
   ▼
Candidate Workspace
   │
   ├── name
   ├── skills
   ├── experience
   ├── github_username
   └── leetcode_username
   │
   ▼
Research Agent
   │
   ├── GitHub Tool
   └── LeetCode Tool
   │
   ▼
Answer