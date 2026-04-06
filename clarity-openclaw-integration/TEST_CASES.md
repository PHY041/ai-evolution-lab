# Clarity × OpenClaw Integration — Test Cases

**Created:** 2026-03-21
**Goal:** Replace direct Gemini API calls with OpenClaw Gateway as agent backend
**Server:** 101.47.22.5 (Bot-factory)

---

## Phase 1: Gateway Infrastructure

### T1.1 — OpenClaw Gateway starts and listens
```bash
# Expected: Gateway running on ws://localhost:18789
ssh root@101.47.22.5 "ss -tlnp | grep 18789"
# PASS: LISTEN on 18789
```

### T1.2 — Gateway health endpoint responds
```bash
curl -s http://101.47.22.5:18789/health
# PASS: 200 OK or JSON status
```

### T1.3 — Gateway /v1/chat/completions responds (OpenAI-compatible)
```bash
curl -s http://localhost:18789/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $GATEWAY_TOKEN" \
  -d '{"model":"gemini-2.5-flash","messages":[{"role":"user","content":"Hello"}]}'
# PASS: JSON response with choices[0].message.content
```

### T1.4 — Gateway streaming works
```bash
curl -s http://localhost:18789/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"gemini-2.5-flash","messages":[{"role":"user","content":"Hello"}],"stream":true}'
# PASS: SSE chunks with data: {"choices":[...]}
```

---

## Phase 2: Clarity Agent Configuration

### T2.1 — Clarity Thinker agent exists in OpenClaw
```bash
openclaw agent list | grep -i clarity
# PASS: Agent "clarity-thinker" found
```

### T2.2 — Agent has correct system prompt (Socratic protocol)
```bash
cat /root/.openclaw/agents/clarity-thinker/AGENTS.md | head -20
# PASS: Contains "Socratic" / "think before you decide" / question-asking protocol
```

### T2.3 — Agent responds in-character
```bash
# Send: "Should I quit my job?"
# PASS: Agent asks a clarifying question, does NOT give direct advice
```

### T2.4 — Agent memory persists across messages
```bash
# Message 1: "I'm a 30-year-old software engineer"
# Message 2: "What should I consider for my career?"
# PASS: Response references "software engineer" or age context from message 1
```

---

## Phase 3: Clarity FastAPI ↔ Gateway Integration

### T3.1 — /api/chat routes through Gateway
```bash
curl -s http://101.47.22.5/api/chat \
  -H "Content-Type: application/json" \
  -H "X-Clarity-UID: test_user" \
  -d '{"session_id":"test","message":"Hello"}'
# PASS: Streaming response from OpenClaw (not direct Gemini)
```

### T3.2 — SSE streaming format preserved
```
# Browser opens SSE connection
# PASS: Tokens arrive progressively (not all at once)
# PASS: [DONE] sentinel received at end
```

### T3.3 — Session history passed to Gateway
```
# Multiple messages in same session
# PASS: Gateway receives full conversation history
# PASS: Agent maintains context across messages
```

### T3.4 — Usage limit still enforced
```
# Free user sends 6th message
# PASS: Paywall triggered (not bypassed by Gateway change)
```

### T3.5 — Thinking Map still generated
```
# After AI response completes
# PASS: /api/map still returns valid map data
# (Map generation may need to stay in FastAPI or become a skill)
```

---

## Phase 4: OpenClaw Skills (Clarity-specific)

### T4.1 — Decision Tracker skill works
```
# User: "I decided to accept the job offer from Google"
# PASS: Agent calls decision_tracker tool to record the decision
# PASS: Decision appears in /api/sessions/{id} data
```

### T4.2 — Thinking DNA skill works
```
# After 5+ sessions
# PASS: /api/profile returns updated patterns
# PASS: Agent can reference user's thinking patterns
```

### T4.3 — Related Past Decisions skill works
```
# User discusses career topic
# PASS: Agent surfaces related past career decisions
```

### T4.4 — Emotional Pulse skill works
```
# During conversation
# PASS: /api/pulse returns confidence/clarity/state scores
```

---

## Phase 5: End-to-End User Experience

### T5.1 — New user onboarding flow works
```
# Fresh UID, no history
# PASS: Onboarding prompts appear
# PASS: First conversation works through Gateway
```

### T5.2 — Existing user sessions preserved
```
# Login with existing UID
# PASS: All previous sessions visible
# PASS: New messages go through Gateway
# PASS: Old messages (pre-migration) still readable
```

### T5.3 — Mobile swipe navigation works
```
# On mobile browser
# PASS: Swipe between panels still works
# PASS: No regression from backend change
```

### T5.4 — Performance acceptable
```
# Time to first token (TTFT)
# PASS: < 2 seconds (comparable to direct Gemini)
# Gateway overhead should be < 200ms
```

### T5.5 — Error handling
```
# Kill Gateway, send message
# PASS: User sees friendly error, not stack trace
# PASS: Clarity stays up (FastAPI doesn't crash)
```

---

## Monitoring (Loop Check every 20 min)

### M1 — Services alive
```bash
systemctl is-active clarity && systemctl is-active openclaw-gateway
```

### M2 — Response time
```bash
time curl -s http://101.47.22.5/ -o /dev/null
# PASS: < 500ms
```

### M3 — Gateway latency
```bash
time curl -s http://localhost:18789/v1/chat/completions \
  -d '{"messages":[{"role":"user","content":"ping"}],"max_tokens":5}'
# PASS: < 3 seconds
```

### M4 — No error logs
```bash
journalctl -u clarity --since "20 min ago" | grep -i error | wc -l
journalctl -u openclaw-gateway --since "20 min ago" | grep -i error | wc -l
# PASS: 0 errors
```
