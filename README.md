# RoomCheck — AI-Powered Property Inspection and Damage Detection

FYP (BS Artificial Intelligence, PAF-IAST). Staff record a short guided video of a hotel / guest-house room before
check-in and after check-out. The system picks one sharp keyframe per reference viewpoint, compares before vs after,
and reports **missing, moved and new items** and **visible damage**, each with a confidence score and severity.
Staff confirm or reject every finding, then download a PDF report.
AI output is decision support, never proof of guest responsibility.

## Layout

| Path | What |
|---|---|
| `vision/` | `roomcheck` Python package: all AI logic + `roomcheck` CLI |
| `backend/` | FastAPI API: rooms, uploads, background jobs, review, PDF report |
| `scripts/` | autolabel, detector / damage-classifier training, synthetic pairs |
| `docs/superpowers/plans/` | roadmap and per-phase plans |

## Command line (no server)

```bash
cd vision && python -m venv .venv && . .venv/bin/activate
pip install -e '.[dev,ml]'          # ml = torch, ultralytics, timm (large)
pytest -q

roomcheck keyframes --video room.mp4 --refs refs/ --out kf/          # one keyframe per refs/<view>.jpg
roomcheck inspect --before-video before.mp4 --after-video after.mp4 \
                  --refs refs/ --weights yolov8s-worldv2.pt --open-vocab --out results/
```

`results/findings.json` lists every finding; exit code 2 means some views were not captured.

## API — local development (SQLite, no Redis, jobs run in-process)

```bash
cd backend && python -m venv .venv && . .venv/bin/activate
pip install -e ../vision[ml] && pip install -e '.[dev]'
pytest -q
STAFF_PASSWORD=change-me SECRET_KEY=$(openssl rand -hex 16) uvicorn --factory app.main:create_app --reload
```

Open http://localhost:8000/docs. Flow: `POST /auth/login` → `POST /rooms` → `PUT /rooms/{id}/references/{view}` (one
photo per viewpoint) → `POST /rooms/{id}/inspections` (stage `before`, video) → same for `after` →
`POST /comparisons` → `GET /comparisons/{id}/findings` → `PATCH /findings/{id}` (confirm/reject each) →
`GET /comparisons/{id}/report.pdf`.

## API — Docker (PostgreSQL + Redis + GPU-free worker)

```bash
STAFF_PASSWORD=change-me SECRET_KEY=$(openssl rand -hex 16) docker compose up --build
```

Set `FRONTEND_ORIGIN` (e.g. `http://localhost:3000`) if the web app runs on another origin.
Put fine-tuned weights in `./models/` and set e.g. `RC_WEIGHTS=models/best.pt RC_OPEN_VOCAB=0`.

| Env var | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./roomcheck.db` | SQLAlchemy URL |
| `MEDIA_ROOT` | `./media` | uploaded videos, references, keyframes |
| `STAFF_PASSWORD`, `SECRET_KEY` | required | staff login, cookie signing |
| `REDIS_URL` | unset | set = jobs go to the RQ worker |
| `RC_WEIGHTS` / `RC_OPEN_VOCAB` | `yolov8s-worldv2.pt` / `1` | object detector |
| `RC_CHANGE` | `dino` | damage change model (`pixel` = no-ML baseline, ablations only) |
| `RC_DAMAGE_WEIGHTS` | unset | damage classifier (`classes.json` beside it); unset = type `unknown` |
| `RC_EMBED` | `0` | DINOv2 appearance matching for objects |

## Training data

```bash
python scripts/autolabel.py --images data/images/train --out data/labels/train   # then correct boxes by hand
python scripts/train_detector.py --data data/data.yaml --epochs 100
python scripts/synth_pairs.py --images data/images/train --labels data/labels/train --out data/synth --n 500
python scripts/train_damage.py --data data/damage --out models
```
