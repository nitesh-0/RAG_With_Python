MinIO Revision Notes 

# MinIO Revision Notes 

Oct 23, 2026 

MinIO is open-source software that implements the real Amazon S3 API on your own server (including locally, in Docker) — not a simplified substitute, the same request format. This note covers the model it's built on, how to run it, and exactly how a backend uploads and later serves a file through it. 

## Why object storage exists 

An image file is just raw bytes — it doesn't fit a database's row-and-column shape. The older answer was: save it on a server's disk at some path, like 

`/uploads/carpets/123/image.jpg` . That has real limits: one disk has a fixed size, the server going down makes the files unreachable, and running two app servers side by side means they'd both need access to the same disk. 

Amazon S3 ("Simple Storage Service") was Amazon's 2006 answer: a storage _service_ you talk to over the network with plain HTTP, built on a much simpler model than a filesystem. It became so widely used that its request format turned into an industry standard — other storage systems (MinIO included) implement the exact same format, which is why existing S3 code can point at them with just a different address. 

## The core model: objects, buckets, keys 

- **Object** — the file's raw bytes plus a little metadata (size, content type). Stored and fetched as one whole unit; you replace it entirely, never edit part of it. 

- **Bucket** — a named container that holds objects. 

- **Key** — a single string that names one object inside a bucket. A key like `carpets/123/image.jpg` _looks_ like nested folders, but it isn't — there's no real `carpets` folder containing a real `123` folder. There is one bucket holding a flat list of 

- objects, and this one's entire name happens to be that string. Tools display keys as folders purely for human convenience; underneath, it's a flat key → object store, much closer to a giant dictionary than to a filesystem tree. 

Page 1 of 5 

MinIO Revision Notes 

## Talking to it: a REST API over HTTP 

S3 is a set of plain HTTP requests, nothing special: 

- `PUT` to a bucket+key → upload an object 

- `GET` from a bucket+key → download an object 

- `DELETE` a bucket+key → remove an object 

- `LIST` (a `GET` on the bucket) with a prefix → see which keys exist 

Because it's just HTTP, any language can talk to it with an ordinary HTTP client — no special driver needed. Once thousands of developers had code written against "the S3 API," other companies realized that implementing that exact same request format meant all that existing code and all those client libraries would work against their service too, just with a different endpoint URL. That's what **S3-compatible** means, and it's the category MinIO belongs to. 

## What MinIO actually is 

MinIO implements the real S3 API on a server you control — including your own laptop — instead of on Amazon's infrastructure. It is not a fake or simplified S3; it's a real, independent implementation of the same request format. This is the exact same relationship as Postgres running in Docker: code written to talk to AWS S3 can talk to MinIO instead by changing one setting (the endpoint URL) — nothing else about how the code is written changes. 

## Running MinIO in Docker 

```
  minio:
    image: minio/minio:latest
    command: server /data --console-address ":9001"
    ports:
      - "9000:9000"
      - "9001:9001"
    environment:
      MINIO_ROOT_USER: minio_admin
      MINIO_ROOT_PASSWORD: minio_password
    volumes:
      - miniodata:/data
```

Page 2 of 5 

MinIO Revision Notes 

- **Two ports.** `9000` is the real S3 API port — what your backend's code talks to. `9001` is a separate web console (a visual bucket/file browser) you open yourself in a browser, unrelated to API traffic. 

- **Root user/password** work like Postgres credentials — they're the access key and secret key your app authenticates with, not a human login. 

- **The volume matters for the same reason it did for Postgres.** MinIO writes every object to `/data` inside the container. No volume → that's the container's writable layer → remove the container, lose every uploaded file, permanently. With the volume, objects survive container recreation. 

## How the backend connects 

```
s3_client.put_object(Bucket="carpets", Key="carpets/123/image.jpg",
Body=file_bytes)
```

Your app uses a normal S3 client library ( `boto3` , the same one used for real AWS S3, or MinIO's own SDK), configured with: 

- **Endpoint URL** — `http://minio:9000` inside Docker Compose (the service name, same hostname-resolution idea as `db` ), or `http://localhost:9000` from your own machine. 

- **Access key / secret key** — the root user/password set in the compose file. **Bucket name** — created ahead of time, or on first use. 

The **key is always chosen by your own backend code** — not by MinIO, not by S3. You decide the string (often `carpet id + filename` , or a random id), and the storage service just stores whatever bytes you sent under that exact string. 

## Keys vs URLs vs presigned URLs 

||Public bucket|Private bucket|
|---|---|---|
|What's stored in|the key (a stable full URL also|the key only|
|Postgres|works)||



Page 3 of 5 

MinIO Revision Notes 

||Public bucket|Private bucket|
|---|---|---|
|Where the usable|built by string concatenation:|signed locally by the backend|
|URL comes from|`endpoint + bucket + key`— no<br>MinIO contact needed|using the secret key — still no<br>MinIO contact at generation<br>time|
|Why not just store<br>the URL|not a hard requirement here, but<br>the endpoint can change (moving<br>hosts/providers) while the key<br>doesn't|a presigned URL**expires**—<br>one saved in the database<br>would stop working after its<br>time window, while the key<br>never expires|
|Typical use|product photos, anything fine to<br>be world-readable|private documents, anything<br>needing access control|



**Correction worth remembering:** generating a presigned URL is a local cryptographic computation (an HMAC signature) done entirely inside the backend process using the secret key — it is _not_ a network request to MinIO. MinIO only gets involved later, when someone actually uses that URL to fetch the object, and checks the signature and expiry itself at that point. 

A key by itself is never directly fetchable — a browser needs a full URL to make any HTTP request. The key is the backend's internal, stable reference; something (the backend, or MinIO via signing) always turns it into an actual URL first. 

## Uploading an image, step by step 

1. The admin selects a file in the browser; the browser sends an HTTP `POST` to the backend (e.g. `POST /carpets/123/image` ) with the image bytes in the body. 

2. The backend's `uploads` service decides the key (e.g. `carpets/123/image.jpg` ) and calls the S3 client's upload function with that key and the bytes. 

3. That call sends a real HTTP `PUT` to MinIO's API port, body = the bytes. MinIO writes them to disk and responds `200 OK` . 

4. Only after that succeeds, the backend writes to Postgres: `UPDATE` setting `Carpet.image_key = "carpets/123/image.jpg"` . 

5. The backend responds `200 OK` to the browser. 

The key is decided once, in step 2, by the backend — nowhere in this sequence does MinIO invent or return a key of its own. 

Page 4 of 5 

MinIO Revision Notes 

## Viewing an image, step by step 

1. A customer's browser sends `GET /carpets/123` to the backend. 

2. The backend reads that carpet's row from Postgres and gets `image_key` . 

3. The backend turns the key into a usable URL — concatenation for a public bucket, local signing for a private one. Either way, no call to MinIO happens at this step. 

4. The backend returns the carpet's JSON to the browser, image URL included. 

5. The browser makes its own, separate `GET` straight to that URL — going directly to MinIO, not through the backend. MinIO serves the bytes (checking the signature first, if it's a presigned URL), and the browser renders the image. 

The backend is only in the loop for steps 1–4; step 5 bypasses it entirely — that's the point of handing out a usable URL instead of proxying every image byte through the app server. 

## Updating an image 

Same upload sequence, with one difference: call `put_object` again using the **same key** ( `carpets/123/image.jpg` ) and the new bytes. This overwrites the existing object in place — no need to delete the old one first. Postgres doesn't even need to change, since the key never changed, only the bytes behind it did. 

## Moving from MinIO to real AWS S3 

Switching your app's configuration from MinIO to AWS S3 does **not** bring your existing files along automatically — they're real bytes on your local disk, inside MinIO's Docker volume, and AWS has never seen them. A key is a name, not a transport mechanism. 

What the key does buy you: your database rows don't need to change. Migrating the actual files is a separate, real action — a script or tool (MinIO's own `mc mirror` , or 

`rclone` ) that copies every object's bytes from MinIO to a new AWS S3 bucket **using the identical key for each one** . Once that copy finishes, your Postgres rows (which only ever stored the key) are still valid — you change one line of config (the endpoint) and every row's key still resolves. Had you stored full URLs instead, every row would point at a nowdead address and need rewriting; the actual file-copying step is unavoidable either way. 

Page 5 of 5 

