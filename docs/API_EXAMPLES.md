# API examples

Register:
```bash
curl -X POST http://localhost:8000/api/v1/auth/register -H 'Content-Type: application/json' -d '{"email":"you@example.com","password":"a-long-password-123"}'
```

Create workspace:
```bash
curl -X POST http://localhost:8000/api/v1/workspaces -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"name":"Enterprise Knowledge Base"}'
```

Upload:
```bash
curl -X POST http://localhost:8000/api/v1/workspaces/$WORKSPACE_ID/documents -H "Authorization: Bearer $TOKEN" -F 'file=@architecture.pdf'
```

Ask:
```bash
curl -X POST http://localhost:8000/api/v1/workspaces/$WORKSPACE_ID/chat -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{"question":"Summarize the architecture decisions","top_k":6}'
```
