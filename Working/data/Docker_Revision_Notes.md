Docker Revision Notes 

# Docker Revision Notes 

Oct 22, 2026 

This note covers Docker from first principles: why it exists, how images and containers work, Dockerfiles, Docker Compose, and how running a real database (Postgres) inside Docker actually works end to end, including where data physically lives on disk. 

## Why Docker — what uv/venv doesn't solve 

A tool like `uv` with `pyproject.toml` and `uv.lock` guarantees one thing: the same Python packages, at the same versions, installed for your Python interpreter. It does not touch anything below that layer. 

What it leaves unsolved: 

- **System-level libraries.** Packages like `psycopg2` (needs `libpq` ), `Pillow` (needs `libjpeg` ), `cryptography` (needs OpenSSL) are thin wrappers around C libraries that 

- must already exist on the OS. A lock file has no way to describe these. The same `uv sync` can succeed on one machine and fail on another for this reason alone. 

- **The operating system itself.** Case sensitivity, line endings, process signals, and file permissions differ between Linux, macOS, and Windows. None of this is a Python package problem, so venv can't fix it. 

- **Non-Python dependencies.** A real backend usually needs Postgres, Redis, etc. `uv` manages Python packages only — each teammate still installs and configures these services separately, with their own versions and configs. 

- **Matching the production server.** Your laptop's OS is not the production server's OS. A package might need to be compiled from source on the server if no prebuilt binary exists for that OS/architecture, and that build can fail there even though it worked locally. 

- **Isolation from the host.** A process in a `.venv` is a normal process on your machine — same filesystem, same network, same environment variables as everything else. No isolation boundary exists. 

Docker's role: it packages the OS filesystem, system libraries, language runtime, and app together into one unit, so none of the above can vary between machines. `uv` still does exactly what it always did — Docker just guarantees everything _underneath_ `uv` is identical too. 

Page 1 of 9 

Docker Revision Notes 

## Containers vs virtual machines 

A virtual machine emulates an entire computer, including its own guest operating system kernel, via a hypervisor. Each VM carries a full OS, so VMs are heavy, slow to start, and large in disk/memory use. 

A container does **not** do this. It is a regular process running on the host's own OS kernel, given an isolated view of the system using two Linux kernel features: 

- **Namespaces** — control what a process can see: its own filesystem view, process list, network interfaces, hostname. From inside, it looks like nothing else exists on the machine. 

**Cgroups** — limit how much CPU and memory a process can use. 

Because of this, a container doesn't boot a separate OS — it starts as fast as a normal process, and only carries the files it actually needs (the app + its own copies of libraries), not a whole OS. 

Note for macOS/Windows: a Linux container needs a Linux kernel, so Docker Desktop runs one lightweight Linux VM in the background, and every container shares that one VM's kernel — still one VM total, not one per container. 

## Images vs containers 

**An image** is a read-only file containing a filesystem: application code, language runtime, system libraries/tools, and configuration — everything needed to run the app except the kernel. It is a static artifact; it does not run by itself. 

**A container** is what you get when you run an image. Docker takes the read-only image, adds a writable layer on top, creates isolated namespaces and cgroup limits, and starts the app as a process inside that isolated environment. 

One image can start many containers. Run the same image three times and you get three independent containers, each with its own writable layer, unaware of each other, even though they share the same starting filesystem. 

Images are built in **layers** — each Dockerfile instruction adds one layer on top of the previous one, and Docker caches layers so unchanged steps don't need to be rebuilt. 

## The Dockerfile 

A text file with step-by-step instructions for building an image. 

Page 2 of 9 

Docker Revision Notes 

```
FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN pip install uv && uv sync --frozen --no-dev
COPY . .
EXPOSE 8000
```

```
CMD ["uv", "run", "uvicorn", "main:app", "--host", "0.0.0.0", "--port",
"8000"]
```

- `FROM` — the starting image (here, Python 3.12 on a minimal Debian filesystem). Every 

- Dockerfile starts from something. 

- `WORKDIR` — sets the current directory inside the image for every instruction after it. `COPY source dest` — copies files from your project into the image's filesystem. 

- `RUN` — executes a command during the build; its filesystem changes are saved as a 

- layer. This is how you install things. 

- `EXPOSE` — documentation that the container listens on a port; doesn't publish 

- anything by itself. 

- `CMD` — the command that runs when a container _starts_ (not during build). Can be 

- overridden at `docker run` time. 

- `ENTRYPOINT` — similar to `CMD` but not meant to be overridden; often paired with `CMD` 

- as its default arguments. 

A `.dockerignore` file (next to the Dockerfile) lists files to never copy into the image — `.venv/` , `.git/` , `__pycache__/` — keeping the image smaller. 

## Building images 

```
docker build -t myapp:1.0 .
```

- `-t myapp:1.0` tags the image with a name and version. Without it, you get an 

- unhelpful random ID. 

- The trailing `.` is the **build context** — the folder Docker reads from for `COPY` instructions. 

**Layer caching in practice:** each instruction produces one cached layer, reused if that step and everything before it hasn't changed. This is why the Dockerfile copies `pyproject.toml` / `uv.lock` and runs `uv sync` _before_ copying the rest of the code: 

Page 3 of 9 

Docker Revision Notes 

dependency files change rarely, app code changes often. If `COPY . .` came before `uv sync` , every code change would invalidate the dependency-install layer too, forcing a full reinstall on every build. 

**Tags:** an image name is really `name:tag` (e.g. `postgres:16` ). Omitting the tag defaults to `:latest` , which is just a label pointing at whatever was last pushed — not a guarantee of the newest version. Pinning a specific tag is what makes a build reproducible. 

## Running containers 

```
docker run -d -p 8000:8000 -e DATABASE_URL=postgresql://... --name myapp-
container myapp:1.0
```

- `-d` — runs detached (background), doesn't block the terminal. 

- `-p host:container` — maps a port on your real machine to a port inside the 

- container's isolated network namespace. Without this, the container's port is unreachable from outside. 

- `-e KEY=value` — sets an environment variable inside the container; the standard way 

- to pass config/secrets in. 

- `--name` — a name to refer to the container by, instead of its generated ID. 

|Comma|nd|What it does|
|---|---|---|
|`docker`|`ps`|list running containers|
|`docker`|`ps -a`|list all containers, running or stopped|
|`docker`|`logs <name>`|view stdout/stderr|
|`docker`|`exec -it <name> bash`|open a shell inside a running container|
|`docker`|`stop <name>`|stop the process; container object stays|
|`docker`|`rm <name>`|delete the container object and its writable layer|



`docker exec` runs a new command inside an _already running_ container's namespaces — useful for debugging without creating a new container. 

Page 4 of 9 

Docker Revision Notes 

## Docker Compose 

Compose describes several containers in one YAML file so they can be brought up/down together, instead of typing many long `docker run` commands by hand. 

```
services:
  web:
    build: .
    ports:
      - "8000:8000"
    environment:
      DATABASE_URL: postgresql://postgres:pass@db:5432/mydb
      REDIS_URL: redis://cache:6379
    depends_on:
      - db
      - cache
  db:
    image: postgres:16
    environment:
      POSTGRES_PASSWORD: pass
      POSTGRES_DB: mydb
    volumes:
      - pgdata:/var/lib/postgresql/data
  cache:
    image: redis:7
volumes:
  pgdata:
```

- `services` lists each container; each key ( `web` , `db` , `cache` ) becomes that service's 

- name. 

- `build: .` means "build this one from the Dockerfile here"; `image:` means "pull this 

- already-built image" — no Dockerfile needed for images that already exist (Postgres, Redis, nginx). You only write a Dockerfile for your own app, since nobody has published an image of it. 

- `environment` sets variables the same way `docker run -e` does. Note `DATABASE_URL` 

- uses the hostname `db` , not `localhost` — Compose creates a private network and gives every service a DNS name equal to its service name, so `web` can resolve `db` directly. 

Page 5 of 9 

Docker Revision Notes 

- `depends_on` controls start order only (not readiness) — Postgres' container may start 

- before it's actually ready to accept connections. 

- `volumes` (bottom) declares a named volume Docker manages; `db` mounts it at 

- Postgres' data directory so data survives container recreation. 

**Common commands:** `docker compose up -d` (start everything in the background, building if needed) · `docker compose ps` · `docker compose logs -f web` · `docker compose exec web bash` · `docker compose down` (stop + remove containers; volumes stay) · `docker compose down -v` (also deletes volumes — this is the one that deletes data) · `docker compose up -d --build` (force rebuild). 

## Running a real database (Postgres) in Docker 

Postgres is a compiled program: a server binary ( `postgres` ) that reads/writes a **data directory** on disk and listens on a TCP port (5432), speaking the Postgres wire protocol. Traditionally, "installing Postgres" means getting that binary onto your OS, running `initdb` to create a data directory, and starting the server. 

The official `postgres` image is a Linux filesystem that already contains the real, compiled Postgres binaries — its maintainers wrote a Dockerfile, built it, and published the result. Nothing about the database engine is Docker-specific or simulated. 

**What happens on** **`docker run -e POSTGRES_PASSWORD=pass -p 5432:5432 -v pgdata:/var/lib/postgresql/data postgres:16` :** 

1. Docker pulls the image if not already present. 

2. Docker creates a container: new isolated filesystem + writable layer, new network namespace. 

3. The image's startup script checks the data directory; if empty (first run), it runs the real `initdb` to create one, using the env vars to set up the admin account. 

4. The real `postgres` process starts, listening on port 5432 inside the container's own network namespace. 

5. `-p 5432:5432` forwards connections from your real machine's port 5432 into the container. 

You never install Postgres on your host at all — the binary and its files live only inside the image's filesystem. 

Page 6 of 9 

Docker Revision Notes 

**Connecting:** a database is always client + server. The server is the real `postgres` process (now run by Docker). The client is anything that opens a TCP connection to it — `psql` , a GUI, or your app via `psycopg2` / `asyncpg` . Clients don't know or care whether the server is in a container; the connection string looks the same either way ( `localhost:5432` because of the port mapping). Note: to use `psql` from your own terminal you still need a Postgres _client_ installed on your host (or run it via `docker exec -it <container> psql` ); your own app's container separately needs the `libpq` client library inside _its_ image to connect out. 

**Docker does not provide a database** — it provides a way to run the real database engine as an isolated process you didn't have to install. 

## Data persistence — volumes, bind mounts, and what actually deletes data 

A container has no disk of its own — there is one physical disk, and namespaces only isolate the _view_ a process gets of the filesystem. What matters is which real folder a path points to, and who controls that folder's lifetime. 

**Without a volume** , `/var/lib/postgresql/data` resolves to the container's own writable layer, stored in Docker's internal storage (e.g. `/var/lib/docker/overlay2/...` on Linux). `docker rm` deletes that layer — and the data with it, permanently. 

**With a volume** ( `-v pgdata:/var/lib/postgresql/data` ), that path is redirected to a separate location Docker manages independently (e.g. 

`/var/lib/docker/volumes/pgdata/_data` ). Postgres just writes to the path it's given — it doesn't know about the redirection. A volume's lifetime is independent of any one container: removing the container leaves the volume untouched, and a brand-new container that mounts the same volume finds all the same data. 

A **bind mount** ( `-v /home/you/pgdata:/var/lib/postgresql/data` ) is functionally the same, but points at a folder you chose yourself, which you can browse directly in your file explorer. 

**Deleting an image** ( `docker rmi` ) has no effect on data at all — an image is only read once, to build a container's starting filesystem; containers, images, and volumes are independent objects with independent lifecycles. 

Page 7 of 9 

Docker Revision Notes 

|Action||Effect on data|
|---|---|---|
|`docker`|`stop`|none — files untouched|
|`docker`|`rm`(no volume used)|**permanently deleted**|
|`docker`|`rm`(volume was used)|survives|
|`docker`|`rmi`(delete image)|no effect|
|`docker`|`volume rm pgdata`|**permanently deleted**|
|`docker`|`compose down -v`|**permanently deleted**(plain<br>`down`keeps volumes)|



## Running multiple containers of the same image 

Two Postgres containers with identical credentials can run at the same time on one machine without conflict — credentials only configure the internal authentication catalog of that one container's own Postgres instance; there's no machine-wide credential registry they'd compete over. 

Two things genuinely must differ, because the host has only one real network stack and the two containers would otherwise collide on a shared resource: 

- **Host-side port** — the container-side port can be `5432` for both (each has its own network namespace), but the host-side port must differ: `-p 5432:5432` for one, `-p 5433:5432` for the other. 

- **Volume** — each container needs its _own_ volume ( `pgdata1` , `pgdata2` ). Using the same volume name for both points two separate Postgres server processes at the same real data files simultaneously; Postgres takes a file lock on its data directory, so the second one would typically fail to start rather than corrupt data. 

With distinct ports and distinct volumes, the data genuinely lands in two separate folders on disk, fully independent — deleting one volume doesn't affect the other. 

## Container lifecycle — docker run vs docker start 

`docker run` always means "create a **new** container, then start it" — never "find a matching existing container and start it." Two containers from the same image are fully independent: each gets its own fresh writable layer on top of the same shared read-only image layers, its own ID, its own network namespace. Running `docker run` again, even 

Page 8 of 9 

Docker Revision Notes 

with identical flags, creates a brand-new container object — it does not look for or reuse a prior one. Stopped containers aren't gone: `docker ps -a` (note the `-a` ) lists them, running or not. 

|Command|Effect on the container object|
|---|---|
|`docker run ...`|always creates a brand-new container|
|`docker start <name>`|reuses an existing stopped container as-is|
|`docker stop <name>`|pauses the process; container + writable layer<br>intact|
|`docker rm <name>`|deletes the container object and its writable layer<br>permanently|



To resume the _same_ container, use `docker start <name>` , not `docker run` again. **How a new container sees old data:** the data was never inside any container's writable layer to begin with — it lives in a volume. As long as a new container is launched with the same volume attached, Docker redirects the data path to that same real folder regardless of how many successive containers have mounted it. Postgres has no concept of "a different container wrote this" — it just finds an already-initialized data directory and continues. Mental model: **the container is disposable, the volume is durable.** The one rule: don't run two containers against the same volume _at the same time_ — run them one at a time, sequentially, and it works exactly as intended. 

Page 9 of 9 

