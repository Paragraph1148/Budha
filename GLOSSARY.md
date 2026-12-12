# Budha

Budha is a GNOME app for talking to Hermes Agent. This glossary names the things a Budha user sees and works with.

## Hermes

**Hermes**:
The Hermes Agent program from Nous Research, installed on the user's computer. Budha is a window onto it, not a replacement for it.
_Avoid_: the backend, the server, the AI

**Gateway**:
The long-running part of **Hermes** that Budha connects to. When no gateway is running, Budha can do nothing but say so.
_Avoid_: daemon, service, server

**Agent**:
One configured identity within **Hermes**, with its own settings, memory and **conversations**. Budha 0.1 uses only the user's default agent.
_Avoid_: profile, persona, assistant

**Model**:
The language model an **agent** uses to write its **replies**, chosen from the ones **Hermes** offers.
_Avoid_: LLM, provider, engine

## Conversations

**Conversation**:
An ongoing exchange between the user and an **agent**, made of **turns** and kept by **Hermes** so it can be resumed later.
_Avoid_: session, chat, thread

**Turn**:
One **message** from the user and everything the **agent** does in response, up to its finished **reply**.
_Avoid_: exchange, round, run

**Message**:
The text the user sends to the **agent**.
_Avoid_: prompt, query, input

**Reply**:
The text the **agent** writes back to the user within a **turn**.
_Avoid_: response, answer, completion, output

**Reasoning**:
The thinking an **agent** shows before or between its actions in a **turn**, apart from its **reply**.
_Avoid_: thoughts, chain of thought, thinking

**Tool call**:
One action the **agent** takes during a **turn**, such as reading a file or running a command, together with its result.
_Avoid_: function call, tool use, action, step

## Asking the user

**Approval**:
A request from the **agent** for the user's permission before a **tool call** runs. It comes in three kinds: running a command, accessing a folder, and using the network.
_Avoid_: permission prompt, confirmation, consent

**Clarification**:
A question the **agent** asks the user mid-**turn** because it needs an answer to continue.
_Avoid_: clarify prompt, follow-up question

**Activity**:
The side panel that lists a **turn**'s **reasoning** and **tool calls** in order, for users who want to watch what the **agent** is doing.
_Avoid_: log, trace, timeline
