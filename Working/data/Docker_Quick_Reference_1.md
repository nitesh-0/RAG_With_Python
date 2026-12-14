Docker Quick Reference 

# Docker Quick Reference — FastAPI + SQLAlchemy + Postgres 

Oct 23, 2026 

A reusable, standard Docker setup for any backend built with FastAPI, SQLAlchemy, and Postgres — the three files to copy into a new project, and the commands you'll actually type day to day, with no theory, just what to use and when. 

## Dockerfile (standard, `uv` -based) 

```
FROM python:3.12-slim
```

```
WORKDIR /app
```

```
RUN pip install --no-cache-dir uv
```

```
# Dependencies first — this layer stays cached unless these two files change
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-install-project --no-dev
```

```
# Now the actual code
COPY src ./src
RUN uv sync --frozen --no-dev
```

```
EXPOSE 8000
```

```
CMD ["uv", "run", "uvicorn", "<package_name>.main:app", "--host", "0.0.0.0",
"--port", "8000"]
```

Swap in your real values: 

`python:3.12-slim` → match your project's actual Python version 

`<package_name>` → your package's import name (e.g. `inventory_2` , `carpet_shop` ) 

**If you're not using a** **`src` layout with a locally-built package** (plain `pip` + 

`requirements.txt` , or a flat project with no `uv_build` ), skip the two-step sync — one `COPY . .` then one install step is enough, since there's no local package to build separately from its dependencies: 

Page 1 of 7 

Docker Quick Reference 

```
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

## .dockerignore (standard) 

```
.venv/
__pycache__/
**/__pycache__/
*.pyc
.env
.git/
.gitignore
.pytest_cache/
tests/
```

`.env` is the one line to never forget — without it, a plain `COPY . .` bakes your real secrets into the image. 

## docker-compose.yml (standard) 

```
services:
  web:
    build: .
    ports:
      - "8000:8000"
    environment:
      DATABASE_URL: postgresql+psycopg2://app_user:app_pass@db:5432/app_db
    depends_on:
      - db
  db:
    image: postgres:16
    environment:
      POSTGRES_USER: app_user
      POSTGRES_PASSWORD: app_pass
```

Page 2 of 7 

Docker Quick Reference 

```
      POSTGRES_DB: app_db
    ports:
      - "5432:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data
```

```
volumes:
  pgdata:
```

Swap `app_user` / `app_pass` / `app_db` for real values. `DATABASE_URL` uses the hostname `db` — that's the service name, not `localhost` , because Compose gives every service a DNS name equal to its own name on its private network. 

## Image and container commands (without compose) 

`--` In the commands below, everything typed exactly as shown ( `docker` , `run` , `-d` , `-p` , `name` , and so on) is a fixed keyword — type it exactly, every time. Anything written as `<like_this>` is a placeholder — your own value goes there instead; it's never typed literally. The Example column shows each command fully filled in with real values, so you can see exactly which part is which. 

|Command|Meaning|Example|
|---|---|---|
|`docker build -t`|build an image|`docker build -t fastapi-app:1.0 .`|
|`<image_name>:`|from the||
|`<tag> .`|Dockerfile in<br>this folder||
|`docker images`|list images on<br>this machine<br>(no<br>placeholders)|`docker images`|
|`docker rmi`|delete an|`docker rmi fastapi-app:1.0`|
|`<image_name>:`<br>`<tag>`|image||



Page 3 of 7 

Docker Quick Reference 

|Command|Meaning|Example|
|---|---|---|
|`docker run -d -p`|create and|`docker run -d -p 8000:8000 -e`|
|`<host_port>:`<br>`<container_port>`<br>`-e <KEY>=<value>`<br>`--name`|start a**new**<br>container|`DATABASE_URL=postgresql://user:pass@host/db`<br>`--name fastapi-app fastapi-app:1.0`|
|`<container_name>`<br>`<image_name>:`<br>`<tag>`|||
|`docker ps`|list running<br>containers (no<br>placeholders)|`docker ps`|
|`docker ps -a`|list all<br>containers,<br>including<br>stopped (no<br>placeholders)|`docker ps -a`|
|`docker logs -f`<br>`<container_name>`|follow a<br>container's<br>output|`docker logs -f fastapi-app`|
|`docker exec -it`<br>`<container_name>`<br>`<shell>`|open a shell<br>inside a<br>running<br>container|`docker exec -it fastapi-app bash`|
|`docker stop`<br>`<container_name>`|stop the<br>process;<br>container<br>object stays|`docker stop fastapi-app`|
|`docker start`<br>`<container_name>`|resume that<br>same, already-<br>existing<br>container|`docker start fastapi-app`|
|`docker rm`<br>`<container_name>`|delete the<br>container<br>object and its<br>writable layer|`docker rm fastapi-app`|



Page 4 of 7 

Docker Quick Reference 

Key thing to remember: `docker run` always creates a brand-new container, even with identical flags. To resume the same one, use `docker start` , not `docker run` again. 

## Compose commands 

`<service_name>` is the only placeholder here — it's whatever you named the service in `docker-compose.yml` (e.g. `web` , `db` ). Everything else is typed exactly as shown. 

|Command|Meaning|Exampl|e|
|---|---|---|---|
|`docker compose up -d`|start all services; resumes<br>existing containers if nothing<br>changed, recreates only what<br>changed|`docker`<br>`-d`|`compose up`|
|`docker compose up -d --`<br>`build`|same, but rebuild images first|`docker`<br>`-d --bu`|`compose up`<br>`ild`|
|`docker compose ps`|list this project's containers and<br>their status|`docker`|`compose ps`|
|`docker compose logs -f`|follow logs for one service|`docker`|`compose`|
|`<service_name>`||`logs -f`|`web`|
|`docker compose exec`|open a shell inside a service's|`docker`|`compose`|
|`<service_name> <shell>`|container|`exec we`|`b bash`|
|`docker compose stop`|stop all containers, keep them|`docker`<br>`stop`|`compose`|
|`docker compose start`|resume stopped containers, no<br>config check|`docker`<br>`start`|`compose`|
|`docker compose down`|stop**and remove**containers<br>(volumes stay)|`docker`<br>`down`|`compose`|
|`docker compose down -v`|stop and remove containers<br>**and delete volumes**|`docker`<br>`down -v`|`compose`<br>|
|`docker compose build`|build/rebuild images without<br>starting anything|`docker`<br>`build`|`compose`|



Page 5 of 7 

Docker Quick Reference 

`down -v` is the one command here that actually deletes your database data — use it only when you mean to start completely fresh. 

## Volumes 

`<volume_name>` is the placeholder here — whatever name you gave it in `dockercompose.yml` 's `volumes:` block, or chose yourself with `docker volume create` . 

|Command|Meaning|Exampl|e|
|---|---|---|---|
|`docker volume ls`|list all volumes on this machine|`docker`|`volume ls`|
|`docker volume create`|create a named volume manually|`docker`|`volume`|
|`<volume_name>`|(Compose does this for you from<br>the<br>`volumes:`block)|`create`|`pgdata`|
|`docker volume inspect`|see where it actually lives on disk,|`docker`|`volume`|
|`<volume_name>`|and what's using it|`inspect`|`pgdata`|
|`docker volume rm`<br>`<volume_name>`|delete it —**permanently deletes**<br>**the data inside**|`docker`<br>`pgdata`|`volume rm`|
|`docker volume prune`|delete every volume not currently<br>used by any container — check<br>first, it deletes a lot at once|`docker`<br>`prune`|`volume`|



**Named volume** ( `pgdata:/var/lib/postgresql/data` ) — Docker manages where it physically lives; you don't browse it directly day to day. **Bind mount** ( `/home/you/pgdata:/var/lib/postgresql/data` ) — points at a folder you chose; same persistence, but you can open it in a file explorer. Important notes: 

- No volume on the `db` service → data lives in the container's writable layer → `docker rm` / `docker compose down` deletes it permanently. 

- Volume attached → data survives removing and recreating the container, as long as the new container mounts the _same_ volume name. 

- Deleting the image ( `docker rmi` ) never affects data — images, containers, and volumes are independent objects. 

Page 6 of 7 

Docker Quick Reference 

Two containers must never point at the same volume _at the same time_ — Postgres locks its own data directory, so the second one will fail to start rather than corrupt anything. 

## Compose vs plain docker commands 

Use **compose** for anything you'll come back to and restart — which is almost everything, including a single-service project. It writes down your run config once instead of retyping flags, resumes containers unchanged when nothing's different, and recreates only what actually changed. 

Use **plain** **`docker run` /** **`docker build`** only for a genuinely one-off, throwaway container — quickly testing someone else's image, poking at something interactively, a command you'll run once and never repeat. 

## Bonus: live-reload in development 

Rebuilding the image on every code change is slow for day-to-day development. Bindmount your source code into the container and run with `--reload` , so edits on your machine show up instantly without a rebuild: 

```
  web:
    build: .
    ports:
      - "8000:8000"
    environment:
      DATABASE_URL: postgresql+psycopg2://app_user:app_pass@db:5432/app_db
    volumes:
      - ./src:/app/src
    command: uv run uvicorn <package_name>.main:app --host 0.0.0.0 --port
8000 --reload
    depends_on:
      - db
```

This bind mount overlays your real, local `src` folder onto the container's `/app/src` — the container still runs the same way, but now reads your actual files live instead of the copy baked in at build time. You still need to rebuild ( `docker compose up -d --build` ) whenever you change `pyproject.toml` / `uv.lock` , since that's a dependency change, not a code change. 

Page 7 of 7 

