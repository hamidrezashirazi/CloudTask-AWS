# CloudTask 🪶

**CloudTask** is a lightweight to-do list web app, deployed on AWS in cloud configuration, hosting, and security hardening.

## Features

- Tasks with categories, due dates, and a notes field
- Views for overdue, today, this week, the next 30 days, or all tasks
- Fast as-you-type search
- Light and dark themes
- Keyboard shortcuts:
  - `Ctrl/Cmd + /` focuses search
  - `Ctrl/Cmd + K` focuses the open task's title
  - `Ctrl/Cmd + Shift + K` creates a new task

## Running locally

Requires the [Oak](https://oaklang.org/) interpreter.

```sh
make build        # compile src/app.js.oak into static/js/bundle.js
oak src/main.oak  # start the server at http://localhost:9888
```

Rebuild with `make build` after any change to the frontend `.oak` files.

## Configuration

The server is configured with environment variables:

| Variable | Default | Purpose |
|---|---|---|
| `CLOUDTASK_PORT` | `9888` | Port to listen on |
| `CLOUDTASK_STATIC_DIR` | `./static` | Static assets directory |
| `CLOUDTASK_DATA_FILE` | `./data/db.json` | JSON database file |
| `CLOUDTASK_MAX_BODY` | `1048576` | Max save request size in bytes |
| `CLOUDTASK_AUTH` | unset | Base64 of `user:password`; enables HTTP Basic auth |

Generate an auth token with:

```sh
echo -n 'user:password' | base64
```

When `CLOUDTASK_AUTH` is unset, authentication is disabled. Only run it that way on localhost.

## API

| Method | Path | Description |
|---|---|---|
| `GET` | `/` | App page, with tasks preloaded |
| `GET` | `/tasks` | Returns the task database as JSON |
| `PUT` | `/tasks` | Replaces the task database (validated JSON) |
| `GET` | `/health` | Health check, no auth required |

## Deployment (AWS)

CloudTask stores its data in a single JSON file, so it runs on an EC2 instance with persistent EBS storage:

- The app runs as a systemd service (`albatross.service`) with its settings provided as environment variables
- Nginx serves as a reverse proxy on ports 80/443 with HTTPS; port 9888 is not exposed publicly
- The security group restricts SSH access to trusted IPs
- `data/db.json` is backed up regularly (e.g. to S3)

## Security changes from the original

- Fixed a path traversal vulnerability in static file serving
- Added optional HTTP Basic authentication
- Added validation and a size limit for task saves
- Escaped preloaded data to prevent script injection
- Added an automatic one-step backup (`db.json.bak`) before each save
- Added a `/health` endpoint for monitoring