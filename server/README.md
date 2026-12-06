# DuoClean Energy - Server

IoT platform backend: MQTT ingestion, REST API and web frontend for monitoring gas cylinder weight sensors.

## Architecture

```
devices --MQTT/TLS:8883--> HiveMQ --> mqtt-ingestor --> Postgres/TimescaleDB <-- web-api <--/api-- frontend (nginx)
```

- **HiveMQ** - self-hosted MQTT broker, TLS only, one shared user. Deployed and managed separately from the app stack (`deploy/03-hivemq.yml`). Devices publish to `sensors/<device_id>/data`.
- **mqtt-ingestor** - subscribes to all device topics, writes readings to Postgres. Drops readings for any `device_id` not already registered via web-api.
- **web-api** - FastAPI REST API: auth, device management, calibration, pairing, readings.
- **frontend** - Vue 3 SPA, built to static files and served by nginx; proxies `/api` to web-api.
- **Postgres + TimescaleDB** - sensor readings (hypertable + continuous aggregates), devices, users.

The app stack (database, mqtt-ingestor, web-api, frontend) is one `docker-compose.yml`. HiveMQ is a separate deployment (own compose file under `deploy/hivemq/`), shared between the app stack and field devices.

## Local deployment

1. `cp .env.example .env`, fill in `POSTGRES_PASSWORD`, `JWT_SECRET`. For MQTT, either point at the real broker (`MQTT_USERNAME`/`PASSWORD` from `hivemq_mqtt_credentials.txt`) or any other broker you control.
2. Keep `MQTT_CLIENT_ID` different from production's (`duoclean-ingestor`) if testing against the real broker - the example's default (`duoclean-ingestor-local`) is already safe. Two clients with the same ID repeatedly kick each other off.
3. `docker compose up -d --build`
4. Frontend: http://localhost:3000 - Web API docs: http://localhost:8000/docs
5. Log in with the seeded admin (`admin` / `admin123`, see `database/init.sql`) and change the password.
6. `register_device.py` and `test_mqtt_publisher.py` (repo root) provision a test device and publish a fake reading, to exercise the full pipeline end to end.

## Remote deployment

Broker and app stack run on the same server (`mqtt.nessie-circuits.de`). Playbooks live in `deploy/`, run in order:

1. `01-bootstrap.yml` / `02-lock-root.yml` - one-time server setup (sudo user, lock down SSH).
2. `firewall.yml` - opens 22, 443, 8883, 80. Re-run whenever `group_vars/all.yml`'s `allowed_tcp_ports` changes.
3. `03-hivemq.yml` - deploys HiveMQ (Let's Encrypt TLS, one MQTT user from `hivemq_mqtt_credentials.txt`).
4. `04-app-stack.yml` - deploys database + mqtt-ingestor + web-api + frontend. Needs `deploy/app-secrets.yml` (copy from `app-secrets.yml.example`, fill in). Also reuses HiveMQ's Let's Encrypt cert (same domain) to terminate TLS on the frontend - see the "TLS" tasks in that playbook and `frontend/docker-entrypoint.sh`.

```bash
cd deploy
ansible-galaxy install -r requirements.yml
ansible-playbook firewall.yml
ansible-playbook 04-app-stack.yml
```

- Frontend (and, via its `/api/` proxy, web-api): https://mqtt.nessie-circuits.de
- web-api and the frontend's plain-http listener are no longer publicly reachable (both bind `127.0.0.1` only in `docker-compose.yml`, mirroring Postgres below) - for direct access (Swagger `/docs`, `register_device.py --api-url`), tunnel first: `ssh -L 8000:localhost:8000 kai@v2202610438770540225.happysrv.de`, then use `http://localhost:8000`.
- HiveMQ Control Center is loopback-only - tunnel with `ssh -L 8080:localhost:8080 kai@v2202610438770540225.happysrv.de`, then browse http://localhost:8080
- Redeploy after a code change: re-run `04-app-stack.yml`.
