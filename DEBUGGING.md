# Debugging log and AI usage

> Отредактируйте под свою команду: здесь должны быть ТОЛЬКО реальные проблемы, с которыми вы столкнулись.

## Problems found and fixed
| Problem | Tool / how it was found | Fix |
|---|---|---|
| `pip install uvicorn[standard]` failed building `pyyaml` | pip error output | Removed the `[standard]` extra (not needed) |
| `psql` not recognized in PowerShell | PowerShell error | Used SQL Shell (psql) / full path to `psql.exe` |
| Commands typed into psql connection prompts | psql prompts (`Server`, `Database`…) | Entered commands only after the `postgres=#` prompt |
| `401 Unauthorized` on Swagger login | Swagger response + `/auth/login` test | Registered the user first / used the correct email and password |

## Tools used
- Swagger UI (`/docs`) for manual API testing, browser DevTools (Network / Console) for the frontend
- `pytest` for automated tests, server logs (uvicorn / Render logs)

## AI usage statement
AI assistant (Claude) was used for: generating the initial structure of the backend and frontend, explaining concepts
(JWT, migrations, transactions), and troubleshooting errors. All generated code was run, tested through Swagger and pytest,
and reviewed by the team; we can explain every part of it.
