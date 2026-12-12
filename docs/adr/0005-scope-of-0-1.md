# 0.1 is a chat client for the default agent only

Budha 0.1 does five things:

- lists and resumes conversations
- sends messages and streams replies, with reasoning and tool calls
- answers approvals (command, folder, network) and clarifications
- picks a model
- shows a page when no gateway is running

All of that is for the user's default agent on the local machine. Everything else is deliberately left out.

Out of scope for 0.1:

- other agents
- remote Hermes hosts
- cron, skills, memory, usage and cost, subagents
- Hermes' `device.*` requests and sudo password prompts

Budha turns the last two down as unsupported. Asking for a sudo password in a chat window is risky. A small, polished first version also stands a better chance with Circle reviewers. When an approval Budha turns down makes a task fail, Budha says why.

Decided 2026-12-12 by recommendation; the user delegated the grilling answers.
